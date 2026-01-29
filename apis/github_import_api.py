# github_import_api.py — Router pour import GitHub via Claude CLI
from __future__ import annotations

import os
import json
import subprocess
import tempfile
import shutil
import asyncio
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
import httpx
from sqlalchemy import select, func

from core import get_session, User, dep_jwt_user, AIUsageLog, utcnow
from core.database import AsyncSession

router = APIRouter(prefix="/github", tags=["github-import"])

# ====== QUOTA CONFIG ======
GITHUB_IMPORT_DAILY_LIMIT = 5  # 5 appels par jour par utilisateur
GITHUB_IMPORT_FEATURE_KEY = "github_import_claude_cli"

# ====== CONFIG ======
# Use system temp directory to avoid triggering dev server reloads
GITHUB_WORKSPACE = Path(tempfile.gettempdir()) / "functory_github_workspace"
GITHUB_WORKSPACE.mkdir(parents=True, exist_ok=True)

FUNCTORY_PROMPT = """You are an expert Python engineer. Create a production-ready Functory function that strictly follows the rules below. Read EVERYTHING carefully and obey all constraints. If a rule seems ambiguous, choose the safest interpretation and proceed.

# GOAL
I will describe what the function should do in the section "MY SPEC" below. You will produce:
1) A single Python script containing a `main()` function (this is what Functory executes).
2) An exact Python version (full patch version, e.g., 3.11.11).
3) A requirements list with each dependency pinned to an exact version, one per line.
4) A short "How to run on Functory" note (concise).
5) (If applicable) Describe what file(s) the function returns and why.

# PLATFORM RULES (MANDATORY)
- Language: **Python only**.
- You must specify the **exact** Python version (full: e.g., `3.11.11`). Partial versions like `3.11` or `3.11.x` are **NOT** allowed.
- In the Functory UI **requirements** field, list **every** dependency with its **exact** version, one per line. Example:
  numpy==2.1.1
  pandas==2.2.3
  requests==2.32.3
- Functory runs `main()` directly. **Do not** include `if __name__ == "__main__":`.
- Parameters of `main()` become the UI inputs automatically.
- Supported parameter types are exactly:
  - `str`
  - `int`
  - `float`
  - `FilePath` (represents a user-uploaded file; your code receives a path-like object)
- Use `print()` for logs; they appear in the Functory logs panel.
- If `main()` returns a **path-like value**, Functory exposes it as a downloadable result file.

# SCRIPT FORMAT REQUIREMENTS
- Provide a single `main(...)` function only (no top-level code that assumes CLI).
- Keep imports minimal and pinned in requirements.
- Add short docstrings and inline comments for clarity.
- Validate inputs defensively (e.g., file exists for `FilePath`, reasonable ranges for numbers).
- Fail with clear exceptions and messages if inputs are invalid (they will show in logs).

# EXAMPLES FROM FUNCTORY TUTORIAL (FOR REFERENCE — FOLLOW THE SAME PATTERNS)

QuickStart minimal:
```python
def main(name: str):
    print(f"Hello {name}!")
```

File input (Path):
```python
from pathlib import Path

def main(csv_path: Path):
    \"\"\"Process an uploaded CSV file.\"\"\"
    if not csv_path.exists():
        raise FileNotFoundError(f"File not found: {csv_path}")
    print(f"Processing {csv_path.name}")
```

Returning a file:
```python
import tempfile

def main(content: str):
    \"\"\"Generate a file and return it for download.\"\"\"
    out_path = f"{tempfile.gettempdir()}/output.txt"
    with open(out_path, "w") as f:
        f.write(content)
    return out_path  # Functory exposes as download
```

# OPTIONAL: ADVANCED FIELD CONFIGURATION WITH fields()

If your function needs advanced input fields (dropdowns, dependent dropdowns, etc.), you can OPTIONALLY add a `fields()` function that returns a configuration dict. This is NOT required for simple functions.

Use `fields()` when you need:
- Dropdown menus with predefined options
- Dependent dropdowns (list B options depend on list A selection)
- Custom labels, descriptions, or placeholders

## fields() Configuration Options

| Property | Type | Description |
|----------|------|-------------|
| `type` | `"select"` | Makes the field a dropdown menu |
| `options` | `list` or `dict` | Static options list OR dynamic options by parent value |
| `dependsOn` | `str` | Name of parent field for dependent dropdowns |
| `description` | `str` | Help text displayed as tooltip |
| `title` / `label` | `str` | Custom field label |
| `placeholder` | `str` | Placeholder text |
| `min` / `max` | `number` | Min/max limits for numeric fields |
| `default` | `any` | Default value override |

## Example: Static dropdown
```python
def fields():
    return {
        "language": {
            "type": "select",
            "options": ["English", "French", "Spanish", "German"],
            "description": "Output language for translation"
        }
    }

def main(text: str, language: str):
    \"\"\"Translate text to the selected language.\"\"\"
    # language will be one of: English, French, Spanish, German
    print(f"Translating to {language}...")
    return translated_text
```

## Example: Dependent dropdowns (dynamic options)
```python
def fields():
    return {
        "category": {
            "type": "select",
            "options": ["Fruits", "Vegetables", "Meats"],
            "description": "Select a food category"
        },
        "product": {
            "type": "select",
            "dependsOn": "category",  # Options depend on category value
            "options": {
                "Fruits": ["Apple", "Banana", "Orange", "Mango"],
                "Vegetables": ["Carrot", "Tomato", "Onion", "Lettuce"],
                "Meats": ["Beef", "Chicken", "Pork", "Fish"]
            },
            "description": "Select a product from the category"
        }
    }

def main(category: str, product: str):
    \"\"\"Process the selected product.\"\"\"
    # When user selects "Fruits", product dropdown shows: Apple, Banana, Orange, Mango
    # When user selects "Vegetables", product dropdown shows: Carrot, Tomato, Onion, Lettuce
    print(f"Processing {product} from {category}")
    return f"{product} is a {category.lower()[:-1]}"
```

## Example: Multiple dependent levels
```python
def fields():
    return {
        "country": {
            "type": "select",
            "options": ["France", "USA", "Japan"]
        },
        "city": {
            "type": "select",
            "dependsOn": "country",
            "options": {
                "France": ["Paris", "Lyon", "Marseille"],
                "USA": ["New York", "Los Angeles", "Chicago"],
                "Japan": ["Tokyo", "Osaka", "Kyoto"]
            }
        }
    }

def main(country: str, city: str):
    return f"Selected: {city}, {country}"
```

IMPORTANT: The `fields()` function is OPTIONAL. Only use it when you need dropdowns or dependent fields. For simple text/number inputs, just use the regular `main()` parameters with type hints.
"""

# ====== SCHEMAS ======
class AnalyzeRequest(BaseModel):
    repo_url: str = Field(..., description="GitHub repository URL")

class FunctionSuggestion(BaseModel):
    id: str
    name: str
    description: str
    complexity: str  # "simple", "medium", "complex"
    category: str = "partial"  # "complete" or "partial"
    parameters: List[Dict[str, str]]  # [{name, type, description}]

class AnalyzeResponse(BaseModel):
    repo_name: str
    repo_description: str
    functions: List[FunctionSuggestion]
    readme_summary: str

class GenerateRequest(BaseModel):
    repo_url: str
    function_id: str
    function_name: str
    function_description: str
    parameters: List[Dict[str, str]]

class GenerateResponse(BaseModel):
    project_name: str
    main_py: str
    python_version: str
    requirements: List[Dict[str, str]]  # [{name, version}]
    description: str


class QuotaResponse(BaseModel):
    used: int
    limit: int
    remaining: int
    resets_at: str  # ISO datetime


# ====== QUOTA HELPERS ======
def _get_day_start() -> datetime:
    """Get the start of today (UTC)."""
    now = datetime.now(timezone.utc)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def _get_day_end() -> datetime:
    """Get the end of today (UTC) - start of tomorrow."""
    return _get_day_start() + timedelta(days=1)


async def _get_user_usage_today(db: AsyncSession, user_id: str) -> int:
    """Get the number of GitHub imports used by the user today."""
    day_start = _get_day_start()

    result = await db.execute(
        select(func.count(AIUsageLog.id))
        .where(AIUsageLog.user_id == user_id)
        .where(AIUsageLog.feature_key == GITHUB_IMPORT_FEATURE_KEY)
        .where(AIUsageLog.created_at >= day_start)
        .where(AIUsageLog.status == "success")
    )
    return result.scalar() or 0


async def _check_quota(db: AsyncSession, user: User) -> tuple[bool, int, int]:
    """Check if user has remaining quota. Returns (has_quota, used, remaining)."""
    used = await _get_user_usage_today(db, user.id)
    remaining = max(0, GITHUB_IMPORT_DAILY_LIMIT - used)
    return remaining > 0, used, remaining


async def _log_usage(
    db: AsyncSession,
    user: User,
    repo_url: str,
    action: str,  # "analyze" or "generate"
    status: str = "success",
    error_message: Optional[str] = None,
    latency_ms: Optional[int] = None,
):
    """Log a GitHub import usage."""
    log = AIUsageLog(
        tenant_id=user.tenant_id,
        user_id=user.id,
        feature_key=GITHUB_IMPORT_FEATURE_KEY,
        provider="anthropic",
        model="claude-cli",
        tokens_input=0,
        tokens_output=0,
        tokens_total=0,
        cost_usd=Decimal("0"),
        latency_ms=latency_ms,
        status=status,
        error_message=error_message,
        metadata_json={
            "repo_url": repo_url,
            "action": action,
        },
    )
    db.add(log)
    await db.commit()


# ====== HELPERS ======
def _parse_github_url(url: str) -> tuple[str, str]:
    """Parse GitHub URL to get owner and repo name."""
    url = url.strip().rstrip("/")
    # Handle various GitHub URL formats
    if url.startswith("git@github.com:"):
        path = url.replace("git@github.com:", "").replace(".git", "")
    elif "github.com" in url:
        path = url.split("github.com/")[-1].replace(".git", "")
    else:
        raise HTTPException(status_code=400, detail="Invalid GitHub URL")

    parts = path.split("/")
    if len(parts) < 2:
        raise HTTPException(status_code=400, detail="Invalid GitHub URL format")

    return parts[0], parts[1]


async def _clone_repo(repo_url: str, workspace: Path) -> Path:
    """Clone a GitHub repository to the workspace."""
    owner, repo = _parse_github_url(repo_url)
    repo_path = workspace / f"{owner}_{repo}_{uuid4().hex[:8]}"

    if repo_path.exists():
        shutil.rmtree(repo_path)

    # Clone with shallow depth for speed
    process = await asyncio.create_subprocess_exec(
        "git", "clone", "--depth", "1", repo_url, str(repo_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await process.communicate()

    if process.returncode != 0:
        raise HTTPException(
            status_code=400,
            detail=f"Failed to clone repository: {stderr.decode()}"
        )

    return repo_path


async def _run_claude_cli(prompt: str, cwd: Path, timeout: int = 300, model: str = "sonnet") -> str:
    """Run Claude CLI with a prompt and return the response."""
    # Use claude CLI in non-interactive mode with --print flag
    process = await asyncio.create_subprocess_exec(
        "claude",
        "-p", prompt,
        "--allowedTools", "Read,Glob,Grep,Bash",
        "--output-format", "text",
        "--model", model,
        cwd=str(cwd),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={**os.environ, "CLAUDE_CODE_ENTRYPOINT": "cli"}
    )

    try:
        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=timeout
        )
    except asyncio.TimeoutError:
        process.kill()
        raise HTTPException(status_code=504, detail="Analysis timed out")

    if process.returncode != 0:
        print(f"[GITHUB-IMPORT] Claude CLI stderr: {stderr.decode()}", flush=True)

    return stdout.decode()


async def _run_claude_cli_streaming(prompt: str, cwd: Path, timeout: int = 300, model: str = "sonnet"):
    """Run Claude CLI and return the process."""
    process = await asyncio.create_subprocess_exec(
        "claude",
        "-p", prompt,
        "--allowedTools", "Read,Glob,Grep,Bash",
        "--output-format", "text",
        "--model", model,
        cwd=str(cwd),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={**os.environ, "CLAUDE_CODE_ENTRYPOINT": "cli"}
    )

    return process


def _cleanup_workspace(repo_path: Path):
    """Clean up the cloned repository."""
    try:
        if repo_path.exists():
            shutil.rmtree(repo_path)
    except Exception as e:
        print(f"[GITHUB-IMPORT] Cleanup failed: {e}", flush=True)


# ====== ROUTES ======
@router.get("/quota", response_model=QuotaResponse)
async def get_quota(
    user: User = Depends(dep_jwt_user),
    db: AsyncSession = Depends(get_session),
):
    """Get the user's GitHub import quota status."""
    used = await _get_user_usage_today(db, user.id)
    remaining = max(0, GITHUB_IMPORT_DAILY_LIMIT - used)
    resets_at = _get_day_end()

    return QuotaResponse(
        used=used,
        limit=GITHUB_IMPORT_DAILY_LIMIT,
        remaining=remaining,
        resets_at=resets_at.isoformat(),
    )


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_repo(
    payload: AnalyzeRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(dep_jwt_user),
):
    """Analyze a GitHub repository and suggest Functory functions."""
    print(f"[GITHUB-IMPORT] Analyzing repo: {payload.repo_url}", flush=True)

    # Clone the repository
    repo_path = await _clone_repo(payload.repo_url, GITHUB_WORKSPACE)

    try:
        owner, repo_name = _parse_github_url(payload.repo_url)

        # Build prompt for Claude to analyze the repo
        analyze_prompt = f"""Analyze this GitHub repository and suggest functions that could be adapted for Functory (a serverless Python function platform).

IMPORTANT: Your response must be ONLY valid JSON, no markdown, no explanation before or after.

Explore the codebase to understand what it does, then suggest 3-5 functions that this repo could provide on Functory.

Each function should:
- Be a useful, standalone operation that the repo can perform
- Have clear input parameters (only str, int, float, or FilePath for file uploads)
- Return useful results (text, JSON, or file paths)

Return your response as a JSON object with this EXACT structure:
{{
  "repo_name": "{repo_name}",
  "repo_description": "Brief description of what this repo does",
  "readme_summary": "Summary of the README if present",
  "functions": [
    {{
      "id": "unique_id_1",
      "name": "function_name",
      "description": "What this function does",
      "complexity": "simple|medium|complex",
      "parameters": [
        {{"name": "param_name", "type": "str|int|float|FilePath", "description": "param description"}}
      ]
    }}
  ]
}}

Respond with ONLY the JSON, nothing else."""

        # Run Claude CLI to analyze
        response = await _run_claude_cli(analyze_prompt, repo_path, timeout=180)

        # Parse JSON response - extract JSON from potential markdown
        response = response.strip()
        if response.startswith("```"):
            # Extract JSON from markdown code block
            lines = response.split("\n")
            json_lines = []
            in_block = False
            for line in lines:
                if line.startswith("```") and not in_block:
                    in_block = True
                    continue
                elif line.startswith("```") and in_block:
                    break
                elif in_block:
                    json_lines.append(line)
            response = "\n".join(json_lines)

        # Try to find JSON object in response
        start_idx = response.find("{")
        end_idx = response.rfind("}") + 1
        if start_idx != -1 and end_idx > start_idx:
            response = response[start_idx:end_idx]

        try:
            result = json.loads(response)
        except json.JSONDecodeError as e:
            print(f"[GITHUB-IMPORT] JSON parse error: {e}", flush=True)
            print(f"[GITHUB-IMPORT] Raw response: {response[:500]}", flush=True)
            raise HTTPException(
                status_code=500,
                detail="Failed to parse Claude response as JSON"
            )

        return AnalyzeResponse(
            repo_name=result.get("repo_name", repo_name),
            repo_description=result.get("repo_description", ""),
            readme_summary=result.get("readme_summary", ""),
            functions=[
                FunctionSuggestion(
                    id=f.get("id", uuid4().hex[:8]),
                    name=f.get("name", "unknown"),
                    description=f.get("description", ""),
                    complexity=f.get("complexity", "medium"),
                    parameters=f.get("parameters", [])
                )
                for f in result.get("functions", [])
            ]
        )

    finally:
        # Schedule cleanup
        background_tasks.add_task(_cleanup_workspace, repo_path)


@router.post("/analyze-stream")
async def analyze_repo_stream(
    payload: AnalyzeRequest,
    user: User = Depends(dep_jwt_user),
    db: AsyncSession = Depends(get_session),
):
    """Analyze a GitHub repository with streaming logs."""
    print(f"[GITHUB-IMPORT] Streaming analysis for: {payload.repo_url}", flush=True)

    # Check quota BEFORE starting the stream
    has_quota, used, remaining = await _check_quota(db, user)
    if not has_quota:
        resets_at = _get_day_end().isoformat()
        raise HTTPException(
            status_code=429,
            detail={
                "message": "Daily GitHub import limit reached",
                "used": used,
                "limit": GITHUB_IMPORT_DAILY_LIMIT,
                "resets_at": resets_at,
            }
        )

    # Log usage immediately (to "reserve" the slot)
    await _log_usage(db, user, payload.repo_url, action="analyze", status="success")

    # Capture user info for the generator (db session may not be available later)
    repo_url = payload.repo_url

    async def generate():
        repo_path = None

        try:
            # Send initial status
            yield json.dumps({"type": "status", "message": "Cloning repository..."}) + "\n"

            # Clone the repository
            repo_path = await _clone_repo(repo_url, GITHUB_WORKSPACE)
            owner, repo_name = _parse_github_url(repo_url)

            yield json.dumps({"type": "status", "message": "Starting analysis..."}) + "\n"

            # Build prompt for analysis
            analyze_prompt = f"""Analyze this GitHub repository and suggest functions that could be adapted for Functory (a serverless Python function platform).

IMPORTANT: Your response must be ONLY valid JSON, no markdown, no explanation before or after.

Quickly explore the codebase to understand what it does, then suggest functions at MULTIPLE LEVELS:

1. **Complete/Main functions** (category: "complete"): The full workflow or main purpose of the repo. These do everything the repo is designed to do end-to-end.

2. **Partial/Sub-functions** (category: "partial"): Smaller, focused operations that are part of the repo's functionality. These are individual steps or utilities that can be useful on their own.

Suggest between 4-8 functions total, mixing both complete workflows and smaller focused operations.

Each function should:
- Be a useful, standalone operation
- Have clear input parameters (only str, int, float, or FilePath for file uploads)
- Return useful results (text, JSON, or file paths)

Return your response as a JSON object with this EXACT structure:
{{
  "repo_name": "{repo_name}",
  "repo_description": "Brief description of what this repo does",
  "readme_summary": "Summary of the README if present",
  "functions": [
    {{
      "id": "unique_id_1",
      "name": "function_name",
      "description": "What this function does",
      "complexity": "simple|medium|complex",
      "category": "complete|partial",
      "parameters": [
        {{"name": "param_name", "type": "str|int|float|FilePath", "description": "param description"}}
      ]
    }}
  ]
}}

Respond with ONLY the JSON, nothing else."""

            # Run Claude CLI with streaming - use haiku for speed
            process = await _run_claude_cli_streaming(analyze_prompt, repo_path, timeout=120, model="haiku")

            full_response = ""
            line_count = 0
            try:
                while True:
                    line = await asyncio.wait_for(
                        process.stdout.readline(),
                        timeout=180  # 3 minutes max per line
                    )
                    if not line:
                        break

                    line_str = line.decode()
                    full_response += line_str
                    line_count += 1

                    # Send periodic progress updates
                    if line_count % 10 == 1:
                        yield json.dumps({"type": "log", "message": f"Processing... ({line_count} lines)"}) + "\n"

            except asyncio.TimeoutError:
                process.kill()
                yield json.dumps({"type": "error", "message": "Analysis timed out"}) + "\n"
                return

            # Wait for process to complete
            try:
                await asyncio.wait_for(process.wait(), timeout=10)
            except asyncio.TimeoutError:
                process.kill()

            # Check for errors
            stderr_output = ""
            if process.stderr:
                stderr_data = await process.stderr.read()
                stderr_output = stderr_data.decode() if stderr_data else ""
                if stderr_output:
                    print(f"[GITHUB-IMPORT] Stderr: {stderr_output[:500]}", flush=True)

            # Check return code
            if process.returncode != 0 and not full_response.strip():
                yield json.dumps({"type": "error", "message": f"Analysis failed: {stderr_output[:200] if stderr_output else 'Unknown error'}"}) + "\n"
                return

            yield json.dumps({"type": "log", "message": "Building suggestions..."}) + "\n"

            # Debug: log what we got
            print(f"[GITHUB-IMPORT] Full response length: {len(full_response)}", flush=True)
            print(f"[GITHUB-IMPORT] Full response preview: {full_response[:500] if full_response else 'EMPTY'}", flush=True)

            # Check if response is empty
            if not full_response.strip():
                yield json.dumps({"type": "error", "message": "No response from analysis"}) + "\n"
                return

            # Parse the final JSON response
            response = full_response.strip()
            if response.startswith("```"):
                lines = response.split("\n")
                json_lines = []
                in_block = False
                for line in lines:
                    if line.startswith("```") and not in_block:
                        in_block = True
                        continue
                    elif line.startswith("```") and in_block:
                        break
                    elif in_block:
                        json_lines.append(line)
                response = "\n".join(json_lines)

            start_idx = response.find("{")
            end_idx = response.rfind("}") + 1
            if start_idx != -1 and end_idx > start_idx:
                response = response[start_idx:end_idx]

            try:
                result = json.loads(response)
                yield json.dumps({
                    "type": "complete",
                    "result": {
                        "repo_name": result.get("repo_name", repo_name),
                        "repo_description": result.get("repo_description", ""),
                        "readme_summary": result.get("readme_summary", ""),
                        "functions": [
                            {
                                "id": f.get("id", uuid4().hex[:8]),
                                "name": f.get("name", "unknown"),
                                "description": f.get("description", ""),
                                "complexity": f.get("complexity", "medium"),
                                "category": f.get("category", "partial"),
                                "parameters": f.get("parameters", [])
                            }
                            for f in result.get("functions", [])
                        ]
                    }
                }) + "\n"
            except json.JSONDecodeError as e:
                print(f"[GITHUB-IMPORT] JSON parse error: {e}", flush=True)
                print(f"[GITHUB-IMPORT] Attempted to parse: {response[:1000]}", flush=True)
                yield json.dumps({"type": "error", "message": f"Failed to parse analysis results. The AI response was not valid JSON."}) + "\n"

        except Exception as e:
            yield json.dumps({"type": "error", "message": str(e)}) + "\n"

        finally:
            if repo_path:
                _cleanup_workspace(repo_path)

    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson",
        headers={"X-Accel-Buffering": "no"}
    )


@router.post("/generate")
async def generate_function(
    payload: GenerateRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(dep_jwt_user),
):
    """Generate a Functory function from a GitHub repository."""
    print(f"[GITHUB-IMPORT] Generating function: {payload.function_name}", flush=True)

    # Clone the repository
    repo_path = await _clone_repo(payload.repo_url, GITHUB_WORKSPACE)

    try:
        # Build parameters description
        params_desc = "\n".join([
            f"- {p['name']} ({p['type']}): {p.get('description', '')}"
            for p in payload.parameters
        ])

        # Build prompt for Claude to generate the function
        generate_prompt = f"""{FUNCTORY_PROMPT}

# MY SPEC

Based on this GitHub repository, create a Functory function called "{payload.function_name}" that does the following:

{payload.function_description}

Expected parameters:
{params_desc}

IMPORTANT:
1. Analyze the repository code to understand how to implement this functionality
2. Adapt the code to work as a standalone Functory function
3. Include all necessary imports and dependencies
4. Your response must be ONLY valid JSON with this EXACT structure:

{{
  "project_name": "{payload.function_name.lower().replace(' ', '_')}",
  "main_py": "# The complete Python code for main.py\\ndef main(...): ...",
  "python_version": "3.11.11",
  "requirements": [
    {{"name": "package_name", "version": "1.0.0"}}
  ],
  "description": "Brief description of what this function does"
}}

The main_py field should contain the COMPLETE, ready-to-use Python code.
Include proper error handling and input validation.

Respond with ONLY the JSON, nothing else."""

        # Run Claude CLI to generate - use streaming for progress
        response = await _run_claude_cli(generate_prompt, repo_path, timeout=300)

        # Parse JSON response
        response = response.strip()
        if response.startswith("```"):
            lines = response.split("\n")
            json_lines = []
            in_block = False
            for line in lines:
                if line.startswith("```") and not in_block:
                    in_block = True
                    continue
                elif line.startswith("```") and in_block:
                    break
                elif in_block:
                    json_lines.append(line)
            response = "\n".join(json_lines)

        # Try to find JSON object in response
        start_idx = response.find("{")
        end_idx = response.rfind("}") + 1
        if start_idx != -1 and end_idx > start_idx:
            response = response[start_idx:end_idx]

        try:
            result = json.loads(response)
        except json.JSONDecodeError as e:
            print(f"[GITHUB-IMPORT] JSON parse error: {e}", flush=True)
            print(f"[GITHUB-IMPORT] Raw response: {response[:1000]}", flush=True)
            raise HTTPException(
                status_code=500,
                detail="Failed to parse Claude response as JSON"
            )

        return GenerateResponse(
            project_name=result.get("project_name", payload.function_name.lower().replace(" ", "_")),
            main_py=result.get("main_py", ""),
            python_version=result.get("python_version", "3.11.11"),
            requirements=[
                {"name": r.get("name", ""), "version": r.get("version", "")}
                for r in result.get("requirements", [])
            ],
            description=result.get("description", payload.function_description)
        )

    finally:
        background_tasks.add_task(_cleanup_workspace, repo_path)


@router.post("/generate-stream")
async def generate_function_stream(
    payload: GenerateRequest,
    background_tasks: BackgroundTasks,
    user: User = Depends(dep_jwt_user),
):
    """Generate a Functory function with streaming output for progress updates."""
    print(f"[GITHUB-IMPORT] Streaming generation: {payload.function_name}", flush=True)

    async def generate():
        repo_path = None
        try:
            # Send initial status
            yield json.dumps({"status": "cloning", "message": "Cloning repository..."}) + "\n"

            # Clone the repository
            repo_path = await _clone_repo(payload.repo_url, GITHUB_WORKSPACE)

            yield json.dumps({"status": "analyzing", "message": "Analyzing repository..."}) + "\n"

            # Build parameters description
            params_desc = "\n".join([
                f"- {p['name']} ({p['type']}): {p.get('description', '')}"
                for p in payload.parameters
            ])

            generate_prompt = f"""{FUNCTORY_PROMPT}

# MY SPEC

Based on this GitHub repository, create a Functory function called "{payload.function_name}" that does the following:

{payload.function_description}

Expected parameters:
{params_desc}

IMPORTANT:
1. Analyze the repository code to understand how to implement this functionality
2. Adapt the code to work as a standalone Functory function
3. Include all necessary imports and dependencies
4. Your response must be ONLY valid JSON with this EXACT structure:

{{
  "project_name": "{payload.function_name.lower().replace(' ', '_')}",
  "main_py": "# The complete Python code for main.py\\ndef main(...): ...",
  "python_version": "3.11.11",
  "requirements": [
    {{"name": "package_name", "version": "1.0.0"}}
  ],
  "description": "Brief description of what this function does"
}}

The main_py field should contain the COMPLETE, ready-to-use Python code.
Include proper error handling and input validation.

Respond with ONLY the JSON, nothing else."""

            yield json.dumps({"status": "generating", "message": "Generating Functory function..."}) + "\n"

            # Run Claude CLI
            response = await _run_claude_cli(generate_prompt, repo_path, timeout=300)

            yield json.dumps({"status": "parsing", "message": "Processing response..."}) + "\n"

            # Parse JSON response
            response = response.strip()
            if response.startswith("```"):
                lines = response.split("\n")
                json_lines = []
                in_block = False
                for line in lines:
                    if line.startswith("```") and not in_block:
                        in_block = True
                        continue
                    elif line.startswith("```") and in_block:
                        break
                    elif in_block:
                        json_lines.append(line)
                response = "\n".join(json_lines)

            start_idx = response.find("{")
            end_idx = response.rfind("}") + 1
            if start_idx != -1 and end_idx > start_idx:
                response = response[start_idx:end_idx]

            try:
                result = json.loads(response)
                yield json.dumps({
                    "status": "complete",
                    "message": "Function generated successfully!",
                    "result": {
                        "project_name": result.get("project_name", payload.function_name.lower().replace(" ", "_")),
                        "main_py": result.get("main_py", ""),
                        "python_version": result.get("python_version", "3.11.11"),
                        "requirements": [
                            {"name": r.get("name", ""), "version": r.get("version", "")}
                            for r in result.get("requirements", [])
                        ],
                        "description": result.get("description", payload.function_description)
                    }
                }) + "\n"
            except json.JSONDecodeError as e:
                yield json.dumps({
                    "status": "error",
                    "message": f"Failed to parse response: {str(e)}"
                }) + "\n"

        except Exception as e:
            yield json.dumps({
                "status": "error",
                "message": str(e)
            }) + "\n"

        finally:
            if repo_path:
                _cleanup_workspace(repo_path)

    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson",
        headers={"X-Accel-Buffering": "no"}
    )
