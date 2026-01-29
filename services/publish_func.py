# services/publish_func.py
from __future__ import annotations
import os, re, uuid, asyncio, mimetypes, json
from typing import Optional, List, Literal, Dict, Any
from decimal import Decimal, ROUND_HALF_UP

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession



from core import (
    get_session,
    dep_jwt_user, User,
    Function, FunctionVersion, FunctionMonetization,
    utcnow,
)
from services.ai_usage import check_limits, log_ai_usage, LimitCheckResult

router = APIRouter(prefix="/functions", tags=["publish"])

# ---------------- S3 / MinIO client ------------------------------------------

def _env_any(*keys: str, default: Optional[str] = None) -> Optional[str]:
    for k in keys:
        v = os.getenv(k)
        if v:
            return v
    return default

_S3_ENDPOINT       = _env_any("S3_ENDPOINT", "MINIO_ENDPOINT", "AWS_S3_ENDPOINT_URL")
_S3_REGION         = _env_any("S3_REGION", "AWS_REGION", default="us-east-1")
_S3_ACCESS_KEY     = _env_any("S3_ACCESS_KEY", "AWS_ACCESS_KEY_ID")
_S3_SECRET_KEY     = _env_any("S3_SECRET_KEY", "AWS_SECRET_ACCESS_KEY")
_S3_SECURE         = (_env_any("S3_SECURE", default="true") or "true").lower() in ("1","true","yes","on")
_S3_BUCKET_PUBLIC  = _env_any("S3_BUCKET_PUBLIC", default="public")
_S3_BUCKET_PRIVATE = _env_any("S3_BUCKET_PRIVATE", default="private")
_S3_FORCE_PATH     = (_env_any("S3_FORCE_PATH_STYLE", default="true") or "true").lower() in ("1","true","yes","on")

_boto_session = boto3.session.Session()
_s3_client = _boto_session.client(
    "s3",
    endpoint_url=_S3_ENDPOINT,
    region_name=_S3_REGION,
    aws_access_key_id=_S3_ACCESS_KEY,
    aws_secret_access_key=_S3_SECRET_KEY,
    use_ssl=_S3_SECURE,
    config=BotoConfig(s3={"addressing_style": "path" if _S3_FORCE_PATH else "auto"})
)

# ---------------- S3 helpers --------------------------------------------------

def _ensure_slash(p: str) -> str:
    p = (p or "").lstrip("/")
    return p if p.endswith("/") else p + "/"

async def s3_put_text(bucket: str, key: str, content: str, content_type: Optional[str] = None):
    if content_type is None:
        content_type = mimetypes.guess_type(key)[0] or "text/plain; charset=utf-8"
    body = content.encode("utf-8")
    loop = asyncio.get_running_loop()
    await loop.run_in_executor(
        None,
        lambda: _s3_client.put_object(  # type: ignore
            Bucket=bucket, Key=key, Body=body, ContentType=content_type
        )
    )

async def s3_head_exists(bucket: str, key: str) -> bool:
    loop = asyncio.get_running_loop()
    def _head() -> bool:
        try:
            _s3_client.head_object(Bucket=bucket, Key=key)
            return True
        except ClientError as e:
            code = e.response.get("Error", {}).get("Code", "")
            if code in ("404", "NoSuchKey", "NotFound"):
                return False
            # Autres erreurs → on remonte
            raise
    return await loop.run_in_executor(None, _head)

async def s3_list_keys(bucket: str, prefix: str) -> List[str]:
    """Liste *toutes* les clés sous un prefix (pagination incluse)."""
    loop = asyncio.get_running_loop()
    def _list_all() -> List[str]:
        paginator = _s3_client.get_paginator("list_objects_v2")
        keys: List[str] = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for c in page.get("Contents", []):
                k = c.get("Key")
                if k:
                    keys.append(k)
        return keys
    return await loop.run_in_executor(None, _list_all)

async def s3_list_objects(bucket: str, prefix: str) -> List[Dict[str, Any]]:
    """Comme s3_list_keys mais renvoie Size/ETag/LastModified aussi."""
    loop = asyncio.get_running_loop()
    def _list_all() -> List[Dict[str, Any]]:
        paginator = _s3_client.get_paginator("list_objects_v2")
        rows: List[Dict[str, Any]] = []
        for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
            for c in page.get("Contents", []):
                rows.append({
                    "Key": c.get("Key"),
                    "Size": int(c.get("Size", 0)),
                    "ETag": (c.get("ETag") or "").strip('"'),
                    "LastModified": c.get("LastModified").isoformat() if c.get("LastModified") else None,
                })
        return rows
    return await loop.run_in_executor(None, _list_all)

async def s3_delete_prefix(bucket: str, prefix: str) -> int:
    """Supprime tous les objets sous prefix. Renvoie le nb d'objets supprimés."""
    keys = await s3_list_keys(bucket, prefix)
    if not keys:
        return 0
    loop = asyncio.get_running_loop()
    deleted = 0

    def _delete_chunk(chunk: List[str]) -> int:
        if not chunk:
            return 0
        res = _s3_client.delete_objects(
            Bucket=bucket,
            Delete={"Objects": [{"Key": k} for k in chunk], "Quiet": True},
        )
        return len(res.get("Deleted", []))

    tasks = []
    for i in range(0, len(keys), 1000):
        chunk = keys[i:i+1000]
        tasks.append(loop.run_in_executor(None, _delete_chunk, chunk))
    results = await asyncio.gather(*tasks)
    for n in results:
        deleted += int(n or 0)
    return deleted

async def s3_copy_prefix(src_bucket: str, src_prefix: str, dst_bucket: str, dst_prefix: str, *, replace: bool = False) -> int:
    """
    Copie tous les objets src_prefix → dst_prefix.
    - replace=True : on efface d'abord la destination pour éviter les fichiers obsolètes.
    Renvoie le nombre d'objets copiés.
    """
    src_prefix = _ensure_slash(src_prefix)
    dst_prefix = _ensure_slash(dst_prefix)

    keys = await s3_list_keys(src_bucket, src_prefix)
    if not keys:
        return 0

    if replace:
        await s3_delete_prefix(dst_bucket, dst_prefix)

    await s3_ensure_bucket(dst_bucket)

    sem = asyncio.Semaphore(16)
    loop = asyncio.get_running_loop()
    copied = 0

    async def _copy_one(key: str):
        nonlocal copied
        if not key.startswith(src_prefix):
            return
        rel = key[len(src_prefix):]
        if not rel or rel.endswith("/"):
            return
        dst_key = dst_prefix + rel

        def _do():
            _s3_client.copy_object(
                CopySource={"Bucket": src_bucket, "Key": key},
                Bucket=dst_bucket,
                Key=dst_key,
            )
        async with sem:
            await loop.run_in_executor(None, _do)
            copied += 1

    await asyncio.gather(*[_copy_one(k) for k in keys])
    return copied

async def s3_get_text(bucket: str, key: str, *, max_bytes: int = 256_000) -> Optional[str]:
    """Lit un petit fichier texte depuis S3 (limité à max_bytes)."""
    loop = asyncio.get_running_loop()
    def _get() -> Optional[str]:
        try:
            obj = _s3_client.get_object(Bucket=bucket, Key=key)
            body = obj["Body"].read(max_bytes)
            try:
                return body.decode("utf-8", errors="replace")
            finally:
                obj["Body"].close()
        except Exception:
            return None
    return await loop.run_in_executor(None, _get)

async def s3_ensure_bucket(bucket: str):
    loop = asyncio.get_running_loop()
    def _create():
        try:
            _s3_client.head_bucket(Bucket=bucket)
        except Exception:
            kwargs = {"Bucket": bucket}
            if _S3_REGION and (_S3_ENDPOINT is None):  # cas AWS “vrai” uniquement
                kwargs["CreateBucketConfiguration"] = {"LocationConstraint": _S3_REGION}
            try:
                _s3_client.create_bucket(**kwargs)
            except Exception:
                pass
    await loop.run_in_executor(None, _create)

# ---------------- Utils -------------------------------------------------------

_Q = Decimal("0.000001")
# ⚠️ Tokens internes : on travaille maintenant en "micro-tokens"
# → 1 ancien token = 1000 nouveaux micro-tokens
_TOKEN_SCALE = Decimal("1000")
# Conversion dollars → micro-tokens :
# 1$ = 1 000 000 anciens tokens = 1 000 000 000 micro-tokens
_USD_TO_TOKENS = Decimal("1000000") * _TOKEN_SCALE

def D(x: Any) -> Decimal:
    """Force un Decimal quantifié à 6 décimales (ou 0 si None)."""
    if x is None:
        return Decimal("0").quantize(_Q)
    if isinstance(x, Decimal):
        return x.quantize(_Q, rounding=ROUND_HALF_UP)
    return Decimal(str(x)).quantize(_Q, rounding=ROUND_HALF_UP)

def _slugify(s: str, max_len: int = 80) -> str:
    s = s.lower().strip()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    s = re.sub(r"-{2,}", "-", s).strip("-")
    return s[:max_len] or "fn"

def _sanitize_path(p: str) -> str:
    p = (p or "").replace("\\", "/").strip()
    p = p.lstrip("/")
    if not p or p.endswith("/"):
        raise HTTPException(400, f"Invalid path: {p!r}")
    if ".." in p.split("/"):
        raise HTTPException(400, f"Invalid path traversal: {p!r}")
    parts = [seg for seg in p.split("/") if seg not in ("", ".")]
    return "/".join(parts)

# ---------------- Pydantic payload -------------------------------------------

class PublishPricing(BaseModel):
    # Mode de pricing: "fixed" = prix fixe+variable, "dynamic" = script de pricing personnalisé
    pricing_mode: Literal["fixed", "dynamic"] = "fixed"

    # 🆕 Prix fixe + variable (mode "fixed")
    price_fixed_tokens: Optional[Decimal] = Field(default=None, ge=0)
    price_per_second_tokens: Optional[Decimal] = Field(default=None, ge=0)
    creator_share_pct: Optional[int] = Field(default=None, ge=0, le=100)
    platform_share_pct: Optional[int] = Field(default=None, ge=0, le=100)

    # 🎯 Pricing dynamique (mode "dynamic")
    # Script Python qui reçoit les mêmes inputs que la fonction et retourne le prix
    pricing_code: Optional[str] = Field(default=None, max_length=50000)
    # 📝 Résumé synthétique du pricing (ex: "$0.01/row", "$0.1/page") - affiché dans les cards
    pricing_summary: Optional[str] = Field(default=None, max_length=100)
    # Description détaillée de la méthode de pricing pour l'utilisateur
    pricing_description: Optional[str] = Field(default=None, max_length=2000)

    # 🔙 rétro-compat (anciens champs)
    margin_per_sec: Optional[float] = Field(default=None, ge=0)
    fixed_fee: Optional[float] = Field(default=None, ge=0)

    @staticmethod
    def _validate_pricing_code_security(code: str) -> None:
        """
        Valide la sécurité du code de pricing.
        Vérifie la syntaxe, la présence de calculate_price, et les patterns dangereux.
        """
        import ast

        # 1) Vérifier la syntaxe Python
        try:
            tree = ast.parse(code)
        except SyntaxError as e:
            raise ValueError(f"Invalid Python syntax in pricing_code: {e}")

        # 2) Vérifier que calculate_price est défini
        function_names = [
            node.name for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef)
        ]
        if "calculate_price" not in function_names:
            raise ValueError("pricing_code must define a 'calculate_price(...)' function")

        # 3) Liste des imports/attributs dangereux à bloquer
        DANGEROUS_IMPORTS = {
            "os", "sys", "subprocess", "shutil", "socket", "requests",
            "urllib", "http", "ftplib", "telnetlib", "smtplib", "poplib",
            "imaplib", "nntplib", "pickle", "shelve", "marshal", "dbm",
            "sqlite3", "multiprocessing", "threading", "concurrent",
            "asyncio", "signal", "pty", "tty", "termios", "fcntl",
            "resource", "syslog", "logging", "ctypes", "cffi",
            "importlib", "builtins", "__builtins__", "code", "codeop",
            "compile", "exec", "eval", "open", "input", "breakpoint",
            "globals", "locals", "vars", "dir", "help", "exit", "quit",
        }

        DANGEROUS_ATTRS = {
            "__class__", "__bases__", "__subclasses__", "__mro__",
            "__code__", "__globals__", "__builtins__", "__import__",
            "__dict__", "__module__", "__name__", "__qualname__",
            "__self__", "__func__", "__closure__", "__annotations__",
            "gi_frame", "gi_code", "f_globals", "f_locals", "f_builtins",
        }

        # 4) Parcourir l'AST pour détecter les patterns dangereux
        for node in ast.walk(tree):
            # Bloquer les imports dangereux
            if isinstance(node, ast.Import):
                for alias in node.names:
                    module_base = alias.name.split('.')[0]
                    if module_base in DANGEROUS_IMPORTS:
                        raise ValueError(f"Import of '{alias.name}' is not allowed in pricing scripts")

            if isinstance(node, ast.ImportFrom):
                if node.module:
                    module_base = node.module.split('.')[0]
                    if module_base in DANGEROUS_IMPORTS:
                        raise ValueError(f"Import from '{node.module}' is not allowed in pricing scripts")

            # Bloquer les appels à des fonctions dangereuses
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name):
                    if node.func.id in DANGEROUS_IMPORTS:
                        raise ValueError(f"Call to '{node.func.id}()' is not allowed in pricing scripts")

            # Bloquer l'accès aux attributs dangereux
            if isinstance(node, ast.Attribute):
                if node.attr in DANGEROUS_ATTRS:
                    raise ValueError(f"Access to '{node.attr}' attribute is not allowed in pricing scripts")

            # Bloquer exec/eval explicites
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in ("exec", "eval", "compile"):
                    raise ValueError(f"'{node.func.id}()' is not allowed in pricing scripts")

    @model_validator(mode="after")
    def _normalize_and_validate(self):
        # Si mode dynamique, on vérifie qu'il y a un pricing_code
        if self.pricing_mode == "dynamic":
            if not self.pricing_code or not self.pricing_code.strip():
                raise ValueError("pricing_code is required when pricing_mode is 'dynamic'")
            # 🔒 Valider la sécurité du code de pricing
            self._validate_pricing_code_security(self.pricing_code)
            # En mode dynamique, les prix fixes sont à 0 (le prix sera calculé dynamiquement)
            self.price_fixed_tokens = D(0)
            self.price_per_second_tokens = D(0)

        # Si mode fixed : conversion legacy + multiplication par 1000 (existant)
        elif self.pricing_mode == "fixed":
            # Map legacy -> nouveau si les nouveaux ne sont pas fournis
            # IMPORTANT : margin_per_sec et fixed_fee sont en DOLLARS
            # Conversion : entrée × 1 000 000
            if self.margin_per_sec is not None:
                self.price_per_second_tokens = D(self.margin_per_sec) * Decimal("1000000")

            if self.fixed_fee is not None:
                self.price_fixed_tokens = D(self.fixed_fee) * Decimal("1000000")

            # ⚠️ NO MORE MULTIPLICATION BY 1000
            if self.price_fixed_tokens is None:
                self.price_fixed_tokens = D(0)
            else:
                self.price_fixed_tokens = D(self.price_fixed_tokens)

            if self.price_per_second_tokens is None:
                self.price_per_second_tokens = D(0)
            else:
                self.price_per_second_tokens = D(self.price_per_second_tokens)

        # Defaults doux pour les parts (commun aux deux modes)
        if self.creator_share_pct is None and self.platform_share_pct is None:
            self.creator_share_pct = 70
            self.platform_share_pct = 30
        elif self.creator_share_pct is None:
            self.creator_share_pct = max(0, 100 - int(self.platform_share_pct))
        elif self.platform_share_pct is None:
            self.platform_share_pct = max(0, 100 - int(self.creator_share_pct))

        # Invariants
        if (self.creator_share_pct or 0) + (self.platform_share_pct or 0) != 100:
            raise ValueError("creator_share_pct + platform_share_pct doit faire 100.")

        # 🔍 DEBUG — Afficher ce qui arrive réellement dans le validator
        print(
            "\n===== [DEBUG PublishPricing] =====",
            f"\npricing_mode               = {self.pricing_mode}",
            f"\nprice_fixed_tokens (raw)   = {self.price_fixed_tokens}",
            f"\nprice_per_second_tokens    = {self.price_per_second_tokens}",
            f"\nmargin_per_sec (legacy)    = {self.margin_per_sec}",
            f"\nfixed_fee (legacy)         = {self.fixed_fee}",
            f"\ncreator_share_pct          = {self.creator_share_pct}",
            f"\nplatform_share_pct         = {self.platform_share_pct}",
            "\n=================================\n"
        )

        return self

class PublishMeta(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    description: Optional[str] = Field(default=None, max_length=6000)
    tags: List[str] = Field(default_factory=list)
    visibility: Literal["public", "private"] = "private"
    pricing: PublishPricing = Field(default_factory=PublishPricing)

    @field_validator("tags", mode="after")
    @classmethod
    def _clean_tags(cls, v: List[str]) -> List[str]:
        out = []
        for t in v or []:
            t = (t or "").strip()
            if not t:
                continue
            if len(t) > 32:
                t = t[:32]
            out.append(t)
        return out[:20]

class FileItem(BaseModel):
    path: str
    content: str

    @field_validator("path")
    @classmethod
    def _v_path(cls, v: str) -> str:
        _ = _sanitize_path(v)
        return v

class PublishProjectIn(BaseModel):
    repo_id: Optional[str] = None
    entrypoint: str = "main.py"
    files: Optional[List[FileItem]] = None
    code: Optional[str] = None
    pyproject: Optional[str] = None
    publish_meta: PublishMeta

    @field_validator("entrypoint")
    @classmethod
    def _v_entrypoint(cls, v: str) -> str:
        return _sanitize_path(v)

    @field_validator("files")
    @classmethod
    def _v_files_unique(cls, v: Optional[List[FileItem]]) -> Optional[List[FileItem]]:
        if not v:
            return v
        seen = set()
        for it in v:
            norm = _sanitize_path(it.path)
            if norm in seen:
                raise ValueError(f"Duplicate path in bundle: {norm}")
            seen.add(norm)
        return v

class PublishOut(BaseModel):
    id: str
    function_id: str
    function_version_id: str
    repo_id: str
    slug: str
    storage: Dict[str, Any]
    visibility: Literal["private", "monetized"]
    name: str
    description: Optional[str]
    keywords: List[str]

# ---------------- Route -------------------------------------------------------

@router.post("/publish", response_model=PublishOut, status_code=status.HTTP_201_CREATED)
async def publish_project(
    payload: PublishProjectIn,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Publie un projet :
    - Upload (files/code/pyproject) → S3 'public/functions/<repo_id>/...'
    - ID-only → toujours promouvoir depuis 'private/<tenant>/editor/<user>/<repo_id>/' vers public (replace)
    - Upsert Function + FunctionMonetization + crée FunctionVersion (manifest avec snapshot de fichiers)
    """
    print("🔥 PUBLISH PROJECT CALLED")

    # 1) Normalisation des métadonnées
    meta = payload.publish_meta
    # Conserver le nom tel quel (sans slugify)
    raw_name = (meta.name or "").strip()[:80] or "Untitled"
    namespace = f"user:{user.id}"
    vis_db = "monetized" if meta.visibility == "public" else "private"
    keywords = [t for t in meta.tags if t]

    # 2) Upsert Function
    fn: Function | None = (
        (await session.execute(
            select(Function).where(
                Function.tenant_id == user.tenant_id,
                Function.namespace == namespace,
                Function.name == raw_name,
            )
        ))
        .scalars().first()
    )
    if not fn:
        fn = Function(
            tenant_id=user.tenant_id,
            namespace=namespace,
            name=raw_name,
            visibility=vis_db,
            description=(meta.description or None),
            keywords=keywords,
            created_by=user.id,
        )
        session.add(fn)
        await session.flush()
    else:
        fn.visibility = vis_db
        fn.description = (meta.description or None)
        fn.keywords = keywords
        await session.flush()

    # 3) Détermine les IDs source/destination et crée une DEST unique
    is_upload_mode = bool(payload.files) or bool(payload.code)
    # L'ID fourni (s'il existe) ne sert que de **source privée** (éditeur) en mode ID-only
    src_repo_id: Optional[str] = (str(payload.repo_id).strip() or None) if payload.repo_id else None

    # Version immuable + dossier public unique (ex: 20251017-084512)
    version_str = utcnow().strftime("%Y%m%d-%H%M%S")
    dst_repo_id = f"{fn.id}-{version_str}"  # <== UNIQUE PAR PUBLICATION
    bucket = _S3_BUCKET_PUBLIC
    prefix = _ensure_slash(f"functions/{dst_repo_id}")  # <== nouveau dossier public immuable

    # 4) S3 — Upload ou promotion
    await s3_ensure_bucket(bucket)
    uploaded_paths: List[str] = []

    if is_upload_mode:
        # a) multi-fichiers
        if payload.files:
            sem = asyncio.Semaphore(16)

            async def _put_one(it: FileItem):
                key = prefix + _sanitize_path(it.path)
                async with sem:
                    await s3_put_text(bucket, key, it.content)
                uploaded_paths.append(_sanitize_path(it.path))

            await asyncio.gather(*[_put_one(it) for it in payload.files])

            if payload.pyproject and not any(p.endswith("pyproject.toml") for p in uploaded_paths):
                await s3_put_text(bucket, prefix + "pyproject.toml", payload.pyproject, "text/plain; charset=utf-8")
                uploaded_paths.append("pyproject.toml")

        # b) single-file
        if payload.code and not payload.files:
            ep = _sanitize_path(payload.entrypoint or "main.py")
            await s3_put_text(bucket, prefix + ep, payload.code, mimetypes.guess_type(ep)[0] or "text/x-python")
            uploaded_paths.append(ep)
            if payload.pyproject:
                await s3_put_text(bucket, prefix + "pyproject.toml", payload.pyproject, "text/plain; charset=utf-8")
                uploaded_paths.append("pyproject.toml")

        if not uploaded_paths:
            raise HTTPException(400, "Nothing uploaded: empty bundle/code.")

    else:
        # ID-only → on promeut **depuis** l'éditeur privé (src_repo_id) **vers** un dossier public unique (prefix)
        if not src_repo_id:
            raise HTTPException(400, "Missing repo_id for ID-only publish (source editor repo).")
        src_bucket = _S3_BUCKET_PRIVATE
        src_prefix = _ensure_slash(f"{user.tenant_id}/editor/{user.id}/{src_repo_id}")
        src_keys = await s3_list_keys(src_bucket, src_prefix)
        if src_keys:
            ep_key_src = src_prefix + payload.entrypoint
            if not await s3_head_exists(src_bucket, ep_key_src):
                raise HTTPException(400, f"Entrypoint {payload.entrypoint!r} not found in private editor repo {src_repo_id!r}.")
            promoted = await s3_copy_prefix(src_bucket, src_prefix, bucket, prefix, replace=True)
            if promoted == 0:
                raise HTTPException(500, "Promotion from private editor storage failed.")
        else:
            # Plus de fallback vers un ancien public : on exige la présence de la source privée.
            raise HTTPException(400, f"Source editor repo {src_repo_id!r} not found under {src_prefix!r}.")

    # (re)liste ce qui est VRAIMENT présent en public après l'opération
    objects = await s3_list_objects(bucket, prefix)
    uploaded_paths = [o["Key"][len(prefix):] for o in objects if o.get("Key", "").startswith(prefix)]

    ep_key = prefix + payload.entrypoint
    if not await s3_head_exists(bucket, ep_key):
        raise HTTPException(400, f"Entrypoint {payload.entrypoint!r} not found in repo {dst_repo_id!r}.")

    # 5) Monetization — fixe + variable (Decimal) + parts + pricing dynamique
    pricing = meta.pricing  # déjà normalisé par le validator

    # --- BASE VALUES (déjà convertis par le validator Pydantic) ---
    price_fixed_tokens = D(pricing.price_fixed_tokens)
    price_per_second_tokens = D(pricing.price_per_second_tokens)

    print("\n===== [DEBUG PRICE] =====")
    print("mode:", pricing.pricing_mode)
    print("price_fixed_tokens    :", price_fixed_tokens)
    print("price_per_second_tokens:", price_per_second_tokens)
    print("=========================\n")


    # Récupérer pricing_code, pricing_summary et pricing_description si mode dynamique
    pricing_code = pricing.pricing_code if pricing.pricing_mode == "dynamic" else None
    pricing_summary = pricing.pricing_summary if pricing.pricing_mode == "dynamic" else None
    pricing_description = pricing.pricing_description if pricing.pricing_mode == "dynamic" else None

    fm: FunctionMonetization | None = (
        (await session.execute(
            select(FunctionMonetization).where(FunctionMonetization.function_id == fn.id)
        ))
        .scalars().first()
    )
    if not fm:
        fm = FunctionMonetization(
            function_id=fn.id,
            price_fixed_tokens=price_fixed_tokens,
            price_per_second_tokens=price_per_second_tokens,
            creator_share_pct=int(pricing.creator_share_pct),
            platform_share_pct=int(pricing.platform_share_pct),
            pricing_mode=pricing.pricing_mode,
            pricing_code=pricing_code,
            pricing_summary=pricing_summary,
            pricing_description=pricing_description,
        )
        session.add(fm)
    else:
        fm.price_fixed_tokens = price_fixed_tokens
        fm.price_per_second_tokens = price_per_second_tokens
        fm.creator_share_pct = int(pricing.creator_share_pct)
        fm.platform_share_pct = int(pricing.platform_share_pct)
        fm.pricing_mode = pricing.pricing_mode
        fm.pricing_code = pricing_code
        fm.pricing_summary = pricing_summary
        fm.pricing_description = pricing_description
    await session.flush()

    # 6) EXTRAIRE ET SAUVER LA SIGNATURE DE main(...)
    signature: Optional[str] = None
    fields_config: Optional[Dict[str, Any]] = None
    entry_rel = payload.entrypoint  # already sanitized earlier
    entry_content = None

    # a) single-file mode
    if payload.code and not payload.files and entry_rel:
        entry_content = payload.code

    # b) multi-file upload mode
    if entry_content is None and payload.files:
        try:
            # 1) match exact
            for it in payload.files:
                if _sanitize_path(it.path) == entry_rel:
                    entry_content = it.content
                    break
            # 2) fallback: se termine par l’entrypoint (ex: src/main.py vs main.py)
            if entry_content is None:
                for it in payload.files:
                    norm = _sanitize_path(it.path)
                    if norm.endswith("/" + entry_rel) or norm == entry_rel:
                        entry_content = it.content
                        break
        except Exception:
            pass

    # c) S3 fallback (ID-only / upload sans code inline)
    if entry_content is None:
        entry_content = await s3_get_text(bucket, prefix + entry_rel, max_bytes=256_000)

    if isinstance(entry_content, str):
        signature = _extract_main_signature(entry_content)
        # Extraire aussi la configuration des fields si présente
        fields_config = _extract_fields_config(entry_content)

    # 7) Crée la version (manifest inclut un snapshot lisible côté front)

    # snapshot des fichiers présents (path, size, etag, last_modified)
    files_snapshot = [
        {
            "path": o["Key"][len(prefix):],
            "size": o.get("Size", 0),
            "etag": o.get("ETag"),
            "last_modified": o.get("LastModified"),
        }
        for o in objects
        if isinstance(o.get("Key"), str) and o["Key"].startswith(prefix)
    ]

    manifest: Dict[str, Any] = {
        "language": "python",
        "repo_id": dst_repo_id,
        "storage": {
            "kind": "s3",
            "bucket": bucket,
            "prefix": prefix,
            "entrypoint": payload.entrypoint,
        },
        "keywords": keywords,
        "pricing": {
            "mode": pricing.pricing_mode,
            "price_fixed_tokens": float(price_fixed_tokens),
            "price_per_second_tokens": float(price_per_second_tokens),
            "creator_share_pct": int(pricing.creator_share_pct),
            "platform_share_pct": int(pricing.platform_share_pct),
        },
        "pyproject_present": any(p.endswith("pyproject.toml") for p in uploaded_paths),
        "files_count": len(files_snapshot),
        "files": files_snapshot,
    }
    # (optionnel mais utile pour traçabilité)
    if src_repo_id:
        manifest["source_editor_repo_id"] = src_repo_id

    if signature:
        manifest["signature"] = signature

    # Stocker la configuration des fields si présente
    if fields_config:
        manifest["fields_config"] = fields_config

    # Stocker les infos de pricing dynamique si présentes
    if pricing.pricing_mode == "dynamic":
        manifest["pricing"]["pricing_code"] = pricing_code
        manifest["pricing"]["pricing_summary"] = pricing_summary
        manifest["pricing"]["pricing_description"] = pricing_description

    fv = FunctionVersion(
        function_id=fn.id,
        version=version_str,
        manifest=manifest,
        entrypoint="bundle:s3",  # l'exécuteur sait lire manifest.storage
        code_inline=None,
        wm_path=None,
    )
    session.add(fv)
    await session.flush()

    # 8) Commit final
    print(f"[PUBLISH ✅] Saved dst_repo_id={dst_repo_id} → s3://{bucket}/{prefix} (files={len(uploaded_paths)})")
    await session.commit()

    # 9) Réponse
    # Garder un "slug" pour compat, mais basé sur l'ID (pas de slugify)
    # ex: "user-<user_uuid>-<function_uuid>"
    slug = f"{namespace.replace(':','-')}-{fn.id}"
    return PublishOut(
        id=fn.id,
        function_id=fn.id,
        function_version_id=fv.id,
        repo_id=dst_repo_id,
        slug=slug,
        storage={"bucket": bucket, "prefix": prefix, "entrypoint": payload.entrypoint},
        visibility=fn.visibility,  # "private" | "monetized"
        name=fn.name,
        description=fn.description,
        keywords=fn.keywords,
    )


# ---------------- Generate Pricing with OpenAI --------------------------------

_OPENAI_API_KEY = os.getenv("OPEN_AI_API")

class GeneratePricingIn(BaseModel):
    code: str = Field(..., min_length=1, description="Le code de la fonction à analyser")
    function_name: str = Field(default="", description="Nom de la fonction (optionnel)")
    function_description: str = Field(default="", description="Description de la fonction (optionnel)")
    user_pricing_prompt: str = Field(default="", description="Instructions personnalisées de l'utilisateur pour le pricing (optionnel)")


class GeneratePricingOut(BaseModel):
    pricing_summary: str      # Ex: "$0.01/row", "$0.1/page"
    pricing_description: str  # Description détaillée
    pricing_code: str
    success: bool
    error: Optional[str] = None
    rate_limited: bool = False  # Indique si c'est une erreur de rate limit


@router.post("/pricing/generate", response_model=GeneratePricingOut)
async def generate_pricing_with_ai(
    payload: GeneratePricingIn,
    user: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Génère automatiquement un script de pricing, un résumé synthétique et sa description
    en analysant le code de la fonction avec GPT-4o-mini.
    Limité à 5 requêtes par jour par utilisateur.
    """
    import httpx
    import time

    # 1) Vérifier les limites d'utilisation IA
    limit_check = await check_limits(
        session,
        tenant_id=user.tenant_id,
        user_id=user.id,
        feature_key="publish_pricing",
    )

    if not limit_check.allowed:
        # Log the rate limit event for admin metrics tracking
        await log_ai_usage(
            session,
            tenant_id=user.tenant_id,
            user_id=user.id,
            feature_key="publish_pricing",
            provider="openai",
            model="gpt-4o-mini",
            tokens_input=0,
            tokens_output=0,
            latency_ms=0,
            status="rate_limited",
            error_message=limit_check.message,
        )
        await session.commit()

        return GeneratePricingOut(
            pricing_summary="",
            pricing_description="",
            pricing_code="",
            success=False,
            error=f"Rate limit reached: {limit_check.message}. Try again tomorrow.",
            rate_limited=True,
        )

    if not _OPENAI_API_KEY:
        return GeneratePricingOut(
            pricing_summary="",
            pricing_description="",
            pricing_code="",
            success=False,
            error="OpenAI API key not configured (OPEN_AI_API environment variable)",
        )

    # Extraire la signature de main() du code
    main_signature = _extract_main_signature(payload.code)
    if not main_signature:
        # Pas d'arguments = pas de pricing dynamique possible, retourner une erreur claire
        return GeneratePricingOut(
            pricing_summary="",
            pricing_description="",
            pricing_code="",
            success=False,
            error="No arguments detected in main() function. Dynamic pricing requires function arguments.",
        )

    # Extraire uniquement les paramètres (sans 'def main(' et ')' et le return type)
    # main_signature est de la forme: "def main(arg1: Type1, arg2: Type2) -> ReturnType"
    params_only = main_signature
    if params_only.startswith("def main("):
        params_only = params_only[9:]
    # Enlever le return type s'il existe (tout après la dernière parenthèse fermante)
    if ")" in params_only:
        params_only = params_only[:params_only.rfind(")")]
    params_only = params_only.strip()

    # Build custom user instruction if provided
    user_instruction = ""
    if payload.user_pricing_prompt and payload.user_pricing_prompt.strip():
        user_instruction = f"""
🎯 PRIORITY USER INSTRUCTION:
"{payload.user_pricing_prompt.strip()}"
→ You MUST follow this instruction for pricing. Adapt the pricing_summary, pricing_description and pricing_code accordingly.

"""

    # Build the prompt
    prompt = f"""You are an expert in SaaS pricing. Generate SIMPLE and COMMERCIAL pricing for this function.

⚠️ IMPORTANT: All outputs (pricing_summary, pricing_description, pricing_code) MUST be in ENGLISH.

SIGNATURE: def main({params_only})

⚠️ ABSOLUTE RULE: The script MUST use EXACTLY this signature:
`def calculate_price({params_only}) -> float:`
{user_instruction}
🔍 STEP 1 - IDENTIFY THE VARIABLE ELEMENT THAT IMPACTS THE COST:

Look in the signature and code for the element that VARIES and determines the computation cost:

| File/data type         | Variable element to use     | Pricing example    |
|------------------------|-----------------------------|--------------------|
| PDF, Word Document     | Number of PAGES             | "$0.05/page"       |
| CSV, Excel, data       | Number of ROWS              | "$0.01/row" or "$0.05/10 rows" |
| Audio (mp3, wav...)    | DURATION in minutes         | "$0.10/min"        |
| Video (mp4, avi...)    | DURATION in minutes         | "$0.15/min"        |
| Single image           | FIXED price (not /image!)   | "$0.10/run"        |
| List of images         | Number of images            | "$0.08/image"      |
| Long text              | Number of PAGES or /1K words| "$0.02/page"       |
| List of elements       | Number of items             | "$0.02/item"       |
| Simple API, 1 request  | FIXED price per execution   | "$0.05/run"        |

⚠️ CRITICAL RULE - SINGULAR vs LIST:
- `param: UploadFile` = ALWAYS 1 file → Base on CONTENT (pages, duration, size)
- `param: List[UploadFile]` = N files → OK to charge per file

📊 STEP 2 - CHOOSE A METRIC UNDERSTANDABLE BY THE BUYER:

The buyer must be able to ESTIMATE the price BEFORE using the function:
✅ "I have a 20-page PDF → 20 × $0.05 = $1.00" (CLEAR)
✅ "I have a CSV with 500 rows → 500 × $0.01 = $5.00" (CLEAR)
✅ "I have a 5-min audio → 5 × $0.10 = $0.50" (CLEAR)
❌ "My file is 2.3 MB → ???" (NOT CLEAR, user doesn't know)

💰 STEP 3 - SET A FAIR PRICE:

RECOMMENDED RANGES:
- Per PAGE (PDF, doc): $0.03 to $0.10/page
- Per ROW (CSV, Excel): $0.005 to $0.02/row, or $0.05 to $0.20 per 10 rows
- Per MINUTE (audio/video): $0.05 to $0.20/min
- Per IMAGE (list): $0.05 to $0.15/image
- Per EXECUTION (simple): $0.05 to $0.15/run
- AI/ML processing: $0.10 to $0.50/run

Minimum price: $0.03/unit

📝 GENERATE:
1. pricing_summary: MAX 12 characters! Ex: "$0.05/page", "$0.10/min", "$0.01/row"
2. pricing_description: 1 sentence clearly explaining how the price is calculated (IN ENGLISH)
3. pricing_code: Python script that calculates the price by analyzing the content

EXAMPLES OF GOOD pricing_code:

For a PDF (count pages):
```python
def calculate_price(pdf: UploadFile) -> float:
    import base64, fitz
    pdf_bytes = base64.b64decode(pdf.file_b64)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    num_pages = len(doc)
    return max(0.05, num_pages * 0.05)  # $0.05/page, min $0.05
```

For a CSV (count rows):
```python
def calculate_price(csv_file: UploadFile) -> float:
    import base64
    content = base64.b64decode(csv_file.file_b64).decode('utf-8')
    num_rows = len(content.strip().split('\\n')) - 1  # -1 for header
    return max(0.05, num_rows * 0.01)  # $0.01/row, min $0.05
```

For an audio (calculate duration):
```python
def calculate_price(audio: UploadFile) -> float:
    import base64, io
    from pydub import AudioSegment
    audio_bytes = base64.b64decode(audio.file_b64)
    audio_segment = AudioSegment.from_file(io.BytesIO(audio_bytes))
    duration_min = len(audio_segment) / 60000
    return max(0.05, duration_min * 0.10)  # $0.10/min, min $0.05
```

CODE TO ANALYZE:
```python
{payload.code}
```

{f"NAME: {payload.function_name}" if payload.function_name else ""}
{f"DESCRIPTION: {payload.function_description}" if payload.function_description else ""}

RESPOND IN JSON ONLY:
{{
  "pricing_summary": "$X.XX/unit",
  "pricing_description": "Simple description in English",
  "pricing_code": "def calculate_price({params_only}) -> float:\\n    ..."
}}"""

    start_time = time.time()
    tokens_input = 0
    tokens_output = 0
    status = "success"
    error_message = None

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {_OPENAI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "gpt-4o-mini",
                    "messages": [
                        {
                            "role": "system",
                            "content": "You are an expert assistant in cloud service pricing. You respond only in valid JSON. IMPORTANT: All your responses (pricing_summary, pricing_description, pricing_code) MUST be in English."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "temperature": 0.7,
                    "max_tokens": 1500,
                },
            )

            latency_ms = int((time.time() - start_time) * 1000)

            if response.status_code != 200:
                error_data = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
                status = "error"
                error_message = f"OpenAI API error: {response.status_code}"

                # Logger l'erreur
                await log_ai_usage(
                    session,
                    tenant_id=user.tenant_id,
                    user_id=user.id,
                    feature_key="publish_pricing",
                    provider="openai",
                    model="gpt-4o-mini",
                    tokens_input=0,
                    tokens_output=0,
                    latency_ms=latency_ms,
                    status=status,
                    error_message=error_message,
                )
                await session.commit()

                return GeneratePricingOut(
                    pricing_summary="",
                    pricing_description="",
                    pricing_code="",
                    success=False,
                    error=f"OpenAI API error: {response.status_code} - {error_data.get('error', {}).get('message', 'Unknown error')}",
                )

            data = response.json()

            # Extraire les tokens utilisés
            usage = data.get("usage", {})
            tokens_input = usage.get("prompt_tokens", 0)
            tokens_output = usage.get("completion_tokens", 0)

            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")

            # Parser le JSON de la réponse
            # Nettoyer le contenu (enlever les backticks markdown si présents)
            content = content.strip()
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()

            try:
                result = json.loads(content)

                # Logger le succès
                await log_ai_usage(
                    session,
                    tenant_id=user.tenant_id,
                    user_id=user.id,
                    feature_key="publish_pricing",
                    provider="openai",
                    model="gpt-4o-mini",
                    tokens_input=tokens_input,
                    tokens_output=tokens_output,
                    latency_ms=latency_ms,
                    status="success",
                )
                await session.commit()

                return GeneratePricingOut(
                    pricing_summary=result.get("pricing_summary", ""),
                    pricing_description=result.get("pricing_description", ""),
                    pricing_code=result.get("pricing_code", ""),
                    success=True,
                    error=None,
                )
            except json.JSONDecodeError as e:
                # Logger l'erreur de parsing
                await log_ai_usage(
                    session,
                    tenant_id=user.tenant_id,
                    user_id=user.id,
                    feature_key="publish_pricing",
                    provider="openai",
                    model="gpt-4o-mini",
                    tokens_input=tokens_input,
                    tokens_output=tokens_output,
                    latency_ms=latency_ms,
                    status="error",
                    error_message=f"JSON parse error: {str(e)[:100]}",
                )
                await session.commit()

                return GeneratePricingOut(
                    pricing_summary="",
                    pricing_description="",
                    pricing_code="",
                    success=False,
                    error=f"Failed to parse OpenAI response: {e}. Content: {content[:200]}",
                )

    except httpx.TimeoutException:
        latency_ms = int((time.time() - start_time) * 1000)
        await log_ai_usage(
            session,
            tenant_id=user.tenant_id,
            user_id=user.id,
            feature_key="publish_pricing",
            provider="openai",
            model="gpt-4o-mini",
            tokens_input=0,
            tokens_output=0,
            latency_ms=latency_ms,
            status="timeout",
            error_message="OpenAI API timeout (30s)",
        )
        await session.commit()

        return GeneratePricingOut(
            pricing_summary="",
            pricing_description="",
            pricing_code="",
            success=False,
            error="OpenAI API timeout (30s)",
        )
    except Exception as e:
        latency_ms = int((time.time() - start_time) * 1000)
        await log_ai_usage(
            session,
            tenant_id=user.tenant_id,
            user_id=user.id,
            feature_key="publish_pricing",
            provider="openai",
            model="gpt-4o-mini",
            tokens_input=0,
            tokens_output=0,
            latency_ms=latency_ms,
            status="error",
            error_message=str(e)[:500],
        )
        await session.commit()

        return GeneratePricingOut(
            pricing_summary="",
            pricing_description="",
            pricing_code="",
            success=False,
            error=f"Unexpected error: {str(e)}",
        )


# ---------------- Signature helpers & (legacy) inputs_schema helpers ----------
import ast

_PYTYPE_MAP = {
    "str": "string",
    "int": "integer",
    "float": "number",
    "bool": "boolean",
    "dict": "object",
    "list": "array",
    "bytes": "string",  # could add contentEncoding later
}

def _annotation_to_json_type(ann: ast.AST) -> Dict[str, Any]:
    """
    Very small mapper: str->string, int->integer, float->number, bool->boolean,
    List[T]->array { items:{type:...} }, Optional[T]->like T (no required).
    Falls back to string if unknown.
    """
    # Plain name: str / int / float / bool / dict / list
    if isinstance(ann, ast.Name):
        t = _PYTYPE_MAP.get(ann.id, "string")
        return {"type": t}

    # Subscript: List[str], Optional[int], dict[str,int], etc.
    if isinstance(ann, ast.Subscript):
        # get base name (e.g. "List", "Optional", "Dict")
        base = ""
        if isinstance(ann.value, ast.Name):
            base = ann.value.id
        elif isinstance(ann.value, ast.Attribute):
            base = ann.value.attr  # typing.List / typing.Optional → attr

        # Optional[T] → unwrap
        if base.lower() in ("optional", "union"):
            # Optional[T] or Union[T, None]
            # Try take first non-None arg
            elts = []
            if isinstance(ann.slice, ast.Tuple):
                elts = list(ann.slice.elts)
            else:
                elts = [ann.slice]
            # pick first non-None arg
            for e in elts:
                if isinstance(e, ast.Constant) and e.value is None:
                    continue
                if isinstance(e, ast.Name) and e.id == "None":
                    continue
                return _annotation_to_json_type(e)
            return {"type": "string"}

        # List[T] / list[T]
        if base.lower() in ("list",):
            inner = _annotation_to_json_type(
                ann.slice.elts[0] if isinstance(ann.slice, ast.Tuple) and ann.slice.elts else ann.slice
            )
            return {"type": "array", "items": inner or {"type": "string"}}

        # Dict[...] / Mapping[...] → object
        if base.lower() in ("dict", "mapping", "dictstrany", "dictstrstr"):
            return {"type": "object"}

        # Fallback
        return {"type": "string"}

    # Constant None / Any, etc. → string fallback
    return {"type": "string"}

def _inputs_schema_from_code(py_code: str) -> Optional[Dict[str, Any]]:
    """
    Parse the entrypoint code, find def main(...): and build a JSON Schema for its parameters.
    Only handles simple positional/keyword arguments (no *args/**kwargs).
    (Conservé pour compatibilité, plus utilisé par la route.)
    """
    try:
        mod = ast.parse(py_code)
    except Exception:
        return None

    fn = None
    for node in mod.body:
        if isinstance(node, ast.FunctionDef) and node.name == "main":
            fn = node
            break
    if not fn:
        return None

    props: Dict[str, Any] = {}
    required: List[str] = []

    for arg in fn.args.args:  # skip *args/**kwargs for simplicity
        name = arg.arg
        ann = arg.annotation
        js = _annotation_to_json_type(ann) if ann is not None else {"type": "string"}
        props[name] = {"title": name, **js}
        # mark required unless a default exists for this param
        required.append(name)

    # Remove required flags for args that have defaults
    # Defaults align to the last N positional args
    if fn.args.defaults:
        n_defaults = len(fn.args.defaults)
        # indices of args with defaults
        for idx in range(len(fn.args.args) - n_defaults, len(fn.args.args)):
            nm = fn.args.args[idx].arg
            if nm in required:
                required.remove(nm)

    schema = {"type": "object", "properties": props}
    if required:
        schema["required"] = required
    return schema if props else None

def _extract_main_signature(py_code: str) -> Optional[str]:
    """
    Retourne une signature normalisée de `def main(...)` (une seule ligne),
    ex: 'def main(example: str, oui: int) -> dict'
    Gère les signatures multi-lignes.
    """
    if not isinstance(py_code, str):
        return None
    m = re.search(r"def\s+main\s*\(([\s\S]*?)\)\s*(->\s*[^:]+)?\s*:", py_code)
    if not m:
        return None
    args = re.sub(r"\s+", " ", (m.group(1) or "").strip())
    ret  = (m.group(2) or "").strip()
    sig  = f"def main({args})"
    if ret:
        sig += f" {ret}"
    return sig

def _extract_fields_config(py_code: str) -> Optional[Dict[str, Any]]:
    """
    Extrait la configuration des champs depuis une fonction fields() dans le code Python.
    La fonction fields() doit retourner un dictionnaire définissant les types et options des inputs.

    Exemple:
    def fields():
        return {
            "categorie": {
                "type": "select",
                "options": ["Fruits", "Légumes", "Viandes"]
            },
            "produit": {
                "type": "select",
                "dependsOn": "categorie",
                "options": {
                    "Fruits": ["Pomme", "Banane", "Orange"],
                    "Légumes": ["Carotte", "Tomate", "Oignon"],
                    "Viandes": ["Boeuf", "Poulet", "Porc"]
                }
            }
        }
    """
    if not isinstance(py_code, str):
        return None

    try:
        import ast

        # Parse le code Python
        tree = ast.parse(py_code)

        # Chercher la fonction fields()
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "fields":
                # Chercher un return avec une valeur dict
                for stmt in node.body:
                    if isinstance(stmt, ast.Return) and stmt.value:
                        try:
                            # Compiler et évaluer l'expression retournée
                            # Note: ast.literal_eval est sûr car il n'évalue que les littéraux
                            # (strings, numbers, tuples, lists, dicts, booleans, None)
                            compiled = compile(ast.Expression(stmt.value), '<fields>', 'eval')
                            # Utiliser ast.literal_eval pour une évaluation sûre
                            # On doit d'abord convertir l'AST en string puis le parser à nouveau
                            # car ast.literal_eval ne prend que des strings
                            import ast as ast_module
                            code_str = ast_module.unparse(stmt.value)
                            # Remplacer les True/False/None Python par leurs équivalents
                            code_str = code_str.replace('True', 'true').replace('False', 'false').replace('None', 'null')
                            # Puis reconvertir pour ast.literal_eval
                            code_str = code_str.replace('true', 'True').replace('false', 'False').replace('null', 'None')
                            fields_config = ast.literal_eval(code_str)
                            return fields_config
                        except Exception as e:
                            print(f"[WARNING] Could not evaluate fields() return value: {e}")
                            return None

        return None
    except Exception as e:
        print(f"[WARNING] Could not extract fields() config: {e}")
        return None
