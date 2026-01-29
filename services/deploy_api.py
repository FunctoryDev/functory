# services/deploy_api.py
"""
API endpoint for deploying functions via API.
Allows authenticated users to deploy Python functions by just sending code.

Usage:
    POST /api/v1/functions/deploy
    Headers:
        Authorization: Bearer <jwt_token>
        Content-Type: application/json
    Body:
        {
            "code": "def search_hackernews(query: str, limit: int = 5) -> list[dict]:\\n    ..."
        }

    Optional overrides in body:
        - name: custom function name
        - description: override docstring
        - requirements: list of pip requirements
        - env_vars: list of required env var names
        - timeout: execution timeout in seconds
        - public: whether function is public (default: false)
"""
from __future__ import annotations

import ast
import re
import uuid
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import os

from fastapi import Header, Request
from jose import JWTError

from core import (
    get_session,
    dep_jwt_user,
    dep_optional_jwt_user,
    User,
    ApiKey,
    Function,
    FunctionVersion,
    FunctionMonetization,
    utcnow,
    hash_api_key,
)
from core.security import jwt_decode

# Public base URL for endpoints
PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "https://functory.dev").rstrip("/")


# ============================================================================
# Authentication helper - accepts both JWT and API keys
# ============================================================================

async def dep_jwt_or_api_key(
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    session: AsyncSession = Depends(get_session),
) -> User:
    """
    Dependency that accepts either:
    - JWT Bearer token (Authorization: Bearer <jwt>)
    - API key (X-API-Key: <key> or Authorization: Bearer <api_key>)

    Returns the associated User.
    """
    key_str = None
    is_jwt = False

    # 1) Check X-API-Key header first
    if x_api_key:
        key_str = x_api_key.strip()

    # 2) Check Authorization header
    elif authorization:
        parts = authorization.split(" ", 1)
        if len(parts) == 2:
            scheme, token = parts[0].strip().lower(), parts[1].strip()
            if scheme == "bearer":
                # Could be JWT or API key - try to distinguish
                if "." in token:
                    # Count segments: JWT has 3, API key has 2
                    segments = token.count(".")
                    if segments >= 2:
                        # Likely JWT
                        is_jwt = True
                        key_str = token
                    else:
                        # API key format: prefix.secret
                        key_str = token
                else:
                    key_str = token
            elif scheme in ("apikey", "api-key", "token"):
                key_str = token

    if not key_str:
        raise HTTPException(401, "Missing authentication. Use 'Authorization: Bearer <token>' or 'X-API-Key: <key>'")

    # 3) Try JWT first if it looks like one
    if is_jwt:
        try:
            claims = jwt_decode(key_str)
            uid = claims.get("sub")
            if uid:
                user = (await session.execute(
                    select(User).where(User.id == uid)
                )).scalars().first()
                if user and user.is_active:
                    return user
        except JWTError:
            pass  # Fall through to API key check

    # 4) Try API key
    if "." in key_str:
        prefix = key_str.split(".", 1)[0]
        api_key_rec = (await session.execute(
            select(ApiKey).where(ApiKey.prefix == prefix)
        )).scalars().first()

        if api_key_rec and api_key_rec.active:
            if api_key_rec.expires_at and api_key_rec.expires_at <= utcnow():
                raise HTTPException(401, "API key expired")
            if api_key_rec.hash == hash_api_key(key_str):
                # Get the user associated with this API key
                if api_key_rec.user_id:
                    user = (await session.execute(
                        select(User).where(User.id == api_key_rec.user_id)
                    )).scalars().first()
                    if user and user.is_active:
                        return user
                raise HTTPException(401, "API key not associated with a user")

    raise HTTPException(401, "Invalid or expired token/API key")

# S3 helpers from publish_func
from services.publish_func import (
    s3_put_text,
    s3_ensure_bucket,
    _S3_BUCKET_PUBLIC,
    _S3_BUCKET_PRIVATE,
    D,
)

router = APIRouter(prefix="/v1/functions", tags=["deploy-api"])


# ============================================================================
# Pydantic models
# ============================================================================

class DeployRequest(BaseModel):
    """Request body for deploying a function."""
    code: str = Field(..., min_length=10, description="Python code containing a function to deploy")
    name: Optional[str] = Field(None, max_length=80, description="Custom function name (auto-detected from code if not provided)")
    description: Optional[str] = Field(None, max_length=6000, description="Custom description (auto-detected from docstring if not provided)")
    requirements: Optional[List[str]] = Field(None, description="Pip requirements (auto-detected from imports if not provided)")
    env_vars: Optional[List[str]] = Field(None, description="Required environment variable names")
    timeout: Optional[int] = Field(None, ge=1, le=600, description="Execution timeout in seconds (default: 30)")
    public: bool = Field(False, description="Whether the function is publicly visible")


class DeployResponse(BaseModel):
    """Response for successful deployment."""
    success: bool
    function_id: str
    endpoints: Dict[str, str]


class DeployErrorResponse(BaseModel):
    """Response for failed deployment."""
    success: bool = False
    error: str
    code: str


# ============================================================================
# Code analysis utilities
# ============================================================================

def extract_function_name(code: str) -> Optional[str]:
    """
    Extract the name of the main function from Python code.
    Looks for the first top-level function definition.
    """
    try:
        tree = ast.parse(code)
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                return node.name
            if isinstance(node, ast.AsyncFunctionDef):
                return node.name
    except SyntaxError:
        pass

    # Fallback: regex
    match = re.search(r"^(?:async\s+)?def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(", code, re.MULTILINE)
    if match:
        return match.group(1)
    return None


def extract_docstring(code: str) -> Optional[str]:
    """
    Extract the docstring from the main function.
    """
    try:
        tree = ast.parse(code)
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                docstring = ast.get_docstring(node)
                if docstring:
                    return docstring.strip()
    except SyntaxError:
        pass
    return None


def extract_imports(code: str) -> List[str]:
    """
    Extract import statements and return a list of top-level package names.
    """
    imports = set()

    try:
        tree = ast.parse(code)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    # Get the top-level module (e.g., "requests" from "requests.auth")
                    top_module = alias.name.split('.')[0]
                    imports.add(top_module)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    top_module = node.module.split('.')[0]
                    imports.add(top_module)
    except SyntaxError:
        pass

    # Filter out standard library modules
    STDLIB = {
        'abc', 'aifc', 'argparse', 'array', 'ast', 'asyncio', 'atexit',
        'base64', 'bdb', 'binascii', 'binhex', 'bisect', 'builtins',
        'calendar', 'cgi', 'cgitb', 'chunk', 'cmath', 'cmd', 'code',
        'codecs', 'codeop', 'collections', 'colorsys', 'compileall',
        'concurrent', 'configparser', 'contextlib', 'contextvars', 'copy',
        'copyreg', 'cProfile', 'crypt', 'csv', 'ctypes', 'curses',
        'dataclasses', 'datetime', 'dbm', 'decimal', 'difflib', 'dis',
        'distutils', 'doctest', 'email', 'encodings', 'enum', 'errno',
        'faulthandler', 'fcntl', 'filecmp', 'fileinput', 'fnmatch',
        'fractions', 'ftplib', 'functools', 'gc', 'getopt', 'getpass',
        'gettext', 'glob', 'graphlib', 'grp', 'gzip', 'hashlib', 'heapq',
        'hmac', 'html', 'http', 'imaplib', 'imghdr', 'imp', 'importlib',
        'inspect', 'io', 'ipaddress', 'itertools', 'json', 'keyword',
        'lib2to3', 'linecache', 'locale', 'logging', 'lzma', 'mailbox',
        'mailcap', 'marshal', 'math', 'mimetypes', 'mmap', 'modulefinder',
        'multiprocessing', 'netrc', 'nis', 'nntplib', 'numbers', 'operator',
        'optparse', 'os', 'pathlib', 'pdb', 'pickle', 'pickletools', 'pipes',
        'pkgutil', 'platform', 'plistlib', 'poplib', 'posix', 'posixpath',
        'pprint', 'profile', 'pstats', 'pty', 'pwd', 'py_compile', 'pyclbr',
        'pydoc', 'queue', 'quopri', 'random', 're', 'readline', 'reprlib',
        'resource', 'rlcompleter', 'runpy', 'sched', 'secrets', 'select',
        'selectors', 'shelve', 'shlex', 'shutil', 'signal', 'site', 'smtpd',
        'smtplib', 'sndhdr', 'socket', 'socketserver', 'spwd', 'sqlite3',
        'ssl', 'stat', 'statistics', 'string', 'stringprep', 'struct',
        'subprocess', 'sunau', 'symtable', 'sys', 'sysconfig', 'syslog',
        'tabnanny', 'tarfile', 'telnetlib', 'tempfile', 'termios', 'test',
        'textwrap', 'threading', 'time', 'timeit', 'tkinter', 'token',
        'tokenize', 'tomllib', 'trace', 'traceback', 'tracemalloc', 'tty',
        'turtle', 'turtledemo', 'types', 'typing', 'unicodedata', 'unittest',
        'urllib', 'uu', 'uuid', 'venv', 'warnings', 'wave', 'weakref',
        'webbrowser', 'winreg', 'winsound', 'wsgiref', 'xdrlib', 'xml',
        'xmlrpc', 'zipapp', 'zipfile', 'zipimport', 'zlib', 'zoneinfo',
        # Also filter internal modules
        '__future__', '_thread', '_io',
    }

    third_party = [pkg for pkg in imports if pkg not in STDLIB]
    return sorted(third_party)


def extract_signature(code: str) -> Optional[str]:
    """
    Extract the function signature as a string.
    """
    match = re.search(
        r"^(?:async\s+)?def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(([\s\S]*?)\)\s*(->\s*[^:]+)?\s*:",
        code,
        re.MULTILINE
    )
    if match:
        name = match.group(1)
        args = re.sub(r"\s+", " ", (match.group(2) or "").strip())
        ret = (match.group(3) or "").strip()
        sig = f"def {name}({args})"
        if ret:
            sig += f" {ret}"
        return sig
    return None


def slugify(s: str, max_len: int = 80) -> str:
    """Convert a string to a URL-friendly slug."""
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s[:max_len] or "fn"


def generate_pyproject(func_name: str, requirements: List[str]) -> str:
    """Generate a minimal pyproject.toml for the function."""
    deps = "\n".join([f'    "{r}",' for r in requirements]) if requirements else ""
    return f'''[project]
name = "{func_name}"
version = "0.1.0"
dependencies = [
{deps}
]

[tool.functory]
entrypoint = "main.py"
'''


# ============================================================================
# Deploy endpoint
# ============================================================================

@router.post(
    "/deploy",
    response_model=DeployResponse,
    responses={
        201: {"model": DeployResponse, "description": "Function deployed successfully"},
        400: {"model": DeployErrorResponse, "description": "Invalid code or missing function"},
        401: {"description": "Authentication required"},
    },
    status_code=status.HTTP_201_CREATED,
)
async def deploy_function(
    payload: DeployRequest,
    user: User = Depends(dep_jwt_or_api_key),
    session: AsyncSession = Depends(get_session),
):
    """
    Deploy a Python function via API.

    Automatically detects:
    - name: from `def function_name(...)`
    - description: from function docstring
    - requirements: from import statements
    - timeout: defaults to 30s
    - public: defaults to false

    All auto-detected values can be overridden via the request body.
    """
    code = payload.code.strip()

    # ========== 1. Validate Python syntax ==========
    try:
        ast.parse(code)
    except SyntaxError as e:
        raise HTTPException(
            status_code=400,
            detail={
                "success": False,
                "error": f"Invalid Python syntax: {e}",
                "code": "SYNTAX_ERROR"
            }
        )

    # ========== 2. Extract function name ==========
    func_name = payload.name or extract_function_name(code)
    if not func_name:
        raise HTTPException(
            status_code=400,
            detail={
                "success": False,
                "error": "No function found in code. Define a function with `def function_name(...)`",
                "code": "NO_FUNCTION"
            }
        )

    # Validate function name
    if not re.match(r"^[a-zA-Z_][a-zA-Z0-9_]*$", func_name):
        raise HTTPException(
            status_code=400,
            detail={
                "success": False,
                "error": f"Invalid function name: {func_name}",
                "code": "INVALID_NAME"
            }
        )

    # ========== 3. Extract/override metadata ==========
    description = payload.description or extract_docstring(code)
    requirements = payload.requirements or extract_imports(code)
    timeout = payload.timeout or 30
    env_vars = payload.env_vars or []
    visibility = "monetized" if payload.public else "private"

    # ========== 4. Build unique identifiers ==========
    namespace = f"user:{user.id}"
    version_str = utcnow().strftime("%Y%m%d-%H%M%S")

    # Check if function with same name exists for this user
    existing_fn: Optional[Function] = (
        await session.execute(
            select(Function).where(
                Function.tenant_id == user.tenant_id,
                Function.namespace == namespace,
                Function.name == func_name,
            )
        )
    ).scalars().first()

    if existing_fn:
        fn = existing_fn
        fn.visibility = visibility
        fn.description = description
        await session.flush()
    else:
        fn = Function(
            tenant_id=user.tenant_id,
            namespace=namespace,
            name=func_name,
            visibility=visibility,
            description=description,
            keywords=[],
            created_by=user.id,
        )
        session.add(fn)
        await session.flush()

    # ========== 5. Upload code to S3 ==========
    dst_repo_id = f"{fn.id}-{version_str}"
    bucket = _S3_BUCKET_PUBLIC if payload.public else _S3_BUCKET_PRIVATE
    prefix = f"functions/{dst_repo_id}/"

    await s3_ensure_bucket(bucket)

    # Main code file
    await s3_put_text(bucket, f"{prefix}main.py", code, "text/x-python")

    # Generate pyproject.toml
    pyproject_content = generate_pyproject(func_name, requirements)
    await s3_put_text(bucket, f"{prefix}pyproject.toml", pyproject_content, "text/plain; charset=utf-8")

    # ========== 6. Create monetization record (minimal) ==========
    fm: Optional[FunctionMonetization] = (
        await session.execute(
            select(FunctionMonetization).where(FunctionMonetization.function_id == fn.id)
        )
    ).scalars().first()

    if not fm:
        fm = FunctionMonetization(
            function_id=fn.id,
            price_fixed_tokens=D(0),
            price_per_second_tokens=D(0),
            creator_share_pct=70,
            platform_share_pct=30,
            pricing_mode="fixed",
        )
        session.add(fm)
        await session.flush()

    # ========== 7. Create version ==========
    signature = extract_signature(code)

    manifest: Dict[str, Any] = {
        "language": "python",
        "repo_id": dst_repo_id,
        "storage": {
            "kind": "s3",
            "bucket": bucket,
            "prefix": prefix,
            "entrypoint": "main.py",
        },
        "keywords": [],
        "pricing": {
            "mode": "fixed",
            "price_fixed_tokens": 0,
            "price_per_second_tokens": 0,
            "creator_share_pct": 70,
            "platform_share_pct": 30,
        },
        "pyproject_present": True,
        "files_count": 2,
        "files": [
            {"path": "main.py", "size": len(code.encode("utf-8"))},
            {"path": "pyproject.toml", "size": len(pyproject_content.encode("utf-8"))},
        ],
        "timeout": timeout,
        "env_vars": env_vars,
        "requirements": requirements,
        "deployed_via": "api",
    }

    if signature:
        manifest["signature"] = signature

    fv = FunctionVersion(
        function_id=fn.id,
        version=version_str,
        manifest=manifest,
        entrypoint="bundle:s3",
        code_inline=None,
        wm_path=None,
    )
    session.add(fv)
    await session.flush()

    # ========== 8. Commit and respond ==========
    await session.commit()

    # Build username slug for URL
    username_slug = user.username or f"usr_{user.id[:8]}"
    function_slug = slugify(func_name)

    # Build response URLs
    base_url = PUBLIC_BASE_URL

    return DeployResponse(
        success=True,
        function_id=f"{username_slug}_{function_slug}",
        endpoints={
            "api": f"{base_url}/api/f/{username_slug}/{function_slug}",
            "mcp": f"{base_url}/mcp/{username_slug}",
            "ui": f"{base_url}/f/{username_slug}/{function_slug}",
        }
    )
