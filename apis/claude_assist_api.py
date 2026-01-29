# claude_assist_api.py — Claude CLI integration for Editor (Admin only)
from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, DateTime, JSON, select, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB

from core import Base, get_session, utcnow, User, dep_jwt_user
from core.database import SessionLocal

router = APIRouter(prefix="/editor", tags=["claude-assist"])

# ====== CONFIG ======
CLAUDE_CLI_PATH = os.getenv("CLAUDE_CLI_PATH", "claude")  # Path to claude CLI
CLAUDE_ASSIST_TIMEOUT = int(os.getenv("CLAUDE_ASSIST_TIMEOUT", "300"))  # 5 min default
# Isolated workspace directory - use system temp to avoid triggering dev server reloads
CLAUDE_WORKSPACE_ROOT = Path(os.getenv("CLAUDE_WORKSPACE_ROOT", tempfile.gettempdir())) / "claude_assist_isolated"
CLAUDE_WORKSPACE_ROOT.mkdir(parents=True, exist_ok=True)

# ====== DATABASE MODELS ======
STATE_JSON = JSON().with_variant(JSONB, "postgresql")

class ClaudeAssistSnapshot(Base):
    """Snapshot of project state before Claude modifications"""
    __tablename__ = "claude_assist_snapshot"

    id = Column(String, primary_key=True, default=lambda: uuid4().hex)
    project_id = Column(String, index=True, nullable=False)
    user_id = Column(String, index=True, nullable=False)
    prompt = Column(String, nullable=False)
    files_before = Column(STATE_JSON, nullable=False)  # {path: content}
    files_after = Column(STATE_JSON, nullable=True)    # {path: content} after Claude
    status = Column(String, default="pending")  # pending, running, completed, failed, rolled_back
    claude_output = Column(String, nullable=True)  # Full Claude CLI output
    changes_summary = Column(STATE_JSON, nullable=True)  # [{action, path, diff_preview}]
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime(timezone=True), nullable=True)

# ====== SCHEMAS ======
class ClaudeAssistRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=10000)

class SnapshotOut(BaseModel):
    id: str
    project_id: str
    prompt: str
    status: str
    changes_summary: Optional[List[Dict]] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

class RollbackRequest(BaseModel):
    snapshot_id: str

# ====== HELPERS ======
def _require_admin(user: User):
    """Ensure user is admin"""
    if not getattr(user, "is_admin", False):
        raise HTTPException(status_code=403, detail="Admin access required")

async def _get_project_files(session, user: User, project_id: str) -> Dict[str, str]:
    """Get all files from project state and S3"""
    from apis.editor_api import ensure_owner, _s3_client, _editor_prefix, EDITOR_BUCKET_PRIVATE, _tenant_id

    project = await ensure_owner(session, user.id, project_id)
    t_id = _tenant_id(user)
    prefix = _editor_prefix(tenant_id=t_id, user_id=user.id, project_id=project_id)

    s3 = _s3_client()
    files = {}
    token = None

    try:
        while True:
            kwargs = {"Bucket": EDITOR_BUCKET_PRIVATE, "Prefix": prefix}
            if token:
                kwargs["ContinuationToken"] = token
            resp = s3.list_objects_v2(**kwargs)
            contents = resp.get("Contents", [])
            if not contents:
                break
            for obj in contents:
                key = obj["Key"]
                if key.endswith("/") or key == prefix:
                    continue
                rel = key[len(prefix):]
                if rel.endswith(".keep"):
                    continue
                size = int(obj.get("Size") or 0)
                if size > 0 and size < 1_000_000:  # Skip files > 1MB
                    try:
                        get_resp = s3.get_object(Bucket=EDITOR_BUCKET_PRIVATE, Key=key)
                        data = get_resp["Body"].read()
                        try:
                            files[rel] = data.decode("utf-8")
                        except UnicodeDecodeError:
                            pass  # Skip binary files
                    except Exception:
                        pass
            if resp.get("IsTruncated"):
                token = resp.get("NextContinuationToken")
            else:
                break
    except Exception as e:
        print(f"[CLAUDE-ASSIST] Error listing files: {e}", flush=True)

    # Also include drafts from state
    state = project.state or {}
    drafts = state.get("drafts", {})
    for path, content in drafts.items():
        if isinstance(content, str):
            files[path] = content

    return files

async def _save_files_to_project(session, user: User, project_id: str, files: Dict[str, str]):
    """Save files back to project (S3)"""
    from apis.editor_api import _s3_put_text, _editor_key, EDITOR_BUCKET_PRIVATE, _tenant_id

    t_id = _tenant_id(user)
    for path, content in files.items():
        key = _editor_key(tenant_id=t_id, user_id=user.id, project_id=project_id, rel_path=path)
        _s3_put_text(EDITOR_BUCKET_PRIVATE, key, content)


async def _apply_patches_to_project(
    session,
    user: User,
    project_id: str,
    files_before: Dict[str, str],
    files_after: Dict[str, str]
) -> List[Dict]:
    """
    Apply only the changed files to the project (patch mode).
    Returns list of applied changes.
    """
    from apis.editor_api import _s3_put_text, _s3_delete_object, _editor_key, EDITOR_BUCKET_PRIVATE, _tenant_id

    t_id = _tenant_id(user)
    applied_changes = []

    all_paths = set(files_before.keys()) | set(files_after.keys())

    for path in all_paths:
        old_content = files_before.get(path)
        new_content = files_after.get(path)
        key = _editor_key(tenant_id=t_id, user_id=user.id, project_id=project_id, rel_path=path)

        if old_content is None and new_content is not None:
            # New file created by Claude
            _s3_put_text(EDITOR_BUCKET_PRIVATE, key, new_content)
            applied_changes.append({"action": "created", "path": path})
            print(f"[CLAUDE-ASSIST] Created: {path}", flush=True)

        elif old_content is not None and new_content is None:
            # File deleted by Claude
            _s3_delete_object(EDITOR_BUCKET_PRIVATE, key)
            applied_changes.append({"action": "deleted", "path": path})
            print(f"[CLAUDE-ASSIST] Deleted: {path}", flush=True)

        elif old_content != new_content:
            # File modified by Claude - only update if actually changed
            _s3_put_text(EDITOR_BUCKET_PRIVATE, key, new_content)
            applied_changes.append({"action": "modified", "path": path})
            print(f"[CLAUDE-ASSIST] Modified: {path}", flush=True)
        # else: file unchanged, do nothing

    return applied_changes

def _compute_changes(before: Dict[str, str], after: Dict[str, str]) -> List[Dict]:
    """Compute list of changes between two file states"""
    changes = []

    all_paths = set(before.keys()) | set(after.keys())
    for path in sorted(all_paths):
        old_content = before.get(path)
        new_content = after.get(path)

        if old_content is None and new_content is not None:
            # New file
            preview = new_content[:500] + ("..." if len(new_content) > 500 else "")
            changes.append({
                "action": "created",
                "path": path,
                "preview": preview,
                "lines_added": len(new_content.splitlines()),
            })
        elif old_content is not None and new_content is None:
            # Deleted file
            changes.append({
                "action": "deleted",
                "path": path,
                "lines_removed": len(old_content.splitlines()),
            })
        elif old_content != new_content:
            # Modified file
            old_lines = set(old_content.splitlines())
            new_lines = set(new_content.splitlines())
            added = len(new_lines - old_lines)
            removed = len(old_lines - new_lines)
            changes.append({
                "action": "modified",
                "path": path,
                "lines_added": added,
                "lines_removed": removed,
            })

    return changes

# ====== SSE STREAMING HELPERS ======
def _sse_event(event_type: str, data: dict) -> str:
    """Format SSE event"""
    return f"data: {json.dumps({'type': event_type, 'data': data})}\n\n"

async def _run_claude_cli_stream(
    workdir: Path,
    prompt: str,
    snapshot_id: str,
):
    """Run Claude CLI and yield SSE events"""
    from apis.github_import_api import FUNCTORY_PROMPT

    yield _sse_event("start", {"snapshot_id": snapshot_id, "message": "Starting Claude assistant..."})

    # Build the full prompt with system instructions and Functory context
    system_instructions = f"""You are working on a Functory project. Functory is a serverless Python function platform.

# FUNCTORY PLATFORM CONTEXT
{FUNCTORY_PROMPT}

# IMPORTANT INSTRUCTIONS FOR THIS TASK
- You MUST apply all changes directly to the files. Do not ask for confirmation.
- Use the Edit, Write, or Bash tools to modify files immediately.
- Do not just describe what you would do - actually do it.
- After making changes, briefly summarize what was modified.
- If you need to create new files, use Write. If you need to modify existing files, use Edit.
- Always apply the changes, never just suggest them.
- Follow Functory conventions: main() function, proper type hints, pinned dependencies.

# USER REQUEST
"""
    full_prompt = system_instructions + prompt

    # Prepare Claude CLI command
    # Using same syntax as github_import_api.py
    cmd = [
        CLAUDE_CLI_PATH,
        "-p", full_prompt,  # The prompt with system instructions
        "--allowedTools", "Read,Write,Edit,Glob,Grep,Bash",  # Allow file operations
        "--output-format", "text",  # Text output
        "--model", "sonnet",  # Use sonnet model
    ]

    yield _sse_event("log", {"message": "Running Claude CLI..."})

    try:
        process = await asyncio.create_subprocess_exec(
            *cmd,
            cwd=str(workdir),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env={**os.environ, "CLAUDE_CODE_ENTRYPOINT": "cli"},
        )

        full_output = []
        line_count = 0

        # Stream stdout line by line
        try:
            while True:
                line = await asyncio.wait_for(
                    process.stdout.readline(),
                    timeout=60  # 60 seconds per line max
                )
                if not line:
                    break
                text = line.decode("utf-8", errors="replace").rstrip()
                full_output.append(text)
                line_count += 1

                # Send output as log events
                if text.strip():
                    yield _sse_event("log", {"message": text})

                # Send periodic progress updates
                if line_count % 20 == 0:
                    yield _sse_event("log", {"message": f"... processing ({line_count} lines)"})

        except asyncio.TimeoutError:
            yield _sse_event("warning", {"message": "Waiting for Claude response..."})

        # Wait for process to complete
        try:
            await asyncio.wait_for(process.wait(), timeout=CLAUDE_ASSIST_TIMEOUT)
        except asyncio.TimeoutError:
            process.kill()
            yield _sse_event("error", {"message": f"Claude CLI timed out after {CLAUDE_ASSIST_TIMEOUT}s"})
            return

        # Check stderr
        stderr = await process.stderr.read()
        if stderr:
            stderr_text = stderr.decode("utf-8", errors="replace")
            if stderr_text.strip():
                yield _sse_event("stderr", {"message": stderr_text})

        if process.returncode == 0:
            yield _sse_event("complete", {
                "success": True,
                "message": "Claude completed successfully",
                "output": "\n".join(full_output),
            })
        else:
            # Include stderr in error message for debugging
            error_detail = stderr.decode("utf-8", errors="replace") if stderr else ""
            yield _sse_event("error", {
                "success": False,
                "message": f"Claude exited with code {process.returncode}. {error_detail[:500]}",
                "output": "\n".join(full_output),
            })

    except asyncio.TimeoutError:
        yield _sse_event("error", {"message": f"Claude CLI timed out after {CLAUDE_ASSIST_TIMEOUT}s"})
        try:
            process.kill()
        except:
            pass
    except FileNotFoundError:
        yield _sse_event("error", {"message": f"Claude CLI not found at: {CLAUDE_CLI_PATH}"})
    except Exception as e:
        yield _sse_event("error", {"message": f"Error running Claude: {str(e)}"})

# ====== ROUTES ======

@router.post("/projects/{pid}/claude-assist")
async def claude_assist(
    pid: str,
    payload: ClaudeAssistRequest,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    """
    Start Claude CLI assistance for a project.
    Admin only. Creates a snapshot, runs Claude, streams output.
    """
    _require_admin(user)

    from apis.editor_api import ensure_owner
    project = await ensure_owner(session, user.id, pid)

    # Get current project files
    files_before = await _get_project_files(session, user, pid)

    # Create snapshot
    snapshot = ClaudeAssistSnapshot(
        project_id=pid,
        user_id=user.id,
        prompt=payload.prompt,
        files_before=files_before,
        status="running",
    )
    session.add(snapshot)
    await session.commit()
    await session.refresh(snapshot)

    # Create isolated temp directory for Claude to work in
    # This is completely separate from the project directory to:
    # 1. Avoid triggering dev server reloads
    # 2. Isolate Claude's changes until we apply them as patches
    workdir = CLAUDE_WORKSPACE_ROOT / f"{pid}_{snapshot.id}"
    try:
        if workdir.exists():
            shutil.rmtree(workdir)
        workdir.mkdir(parents=True, exist_ok=True)

        for path, content in files_before.items():
            file_path = workdir / path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(content, encoding="utf-8")

        print(f"[CLAUDE-ASSIST] Created isolated workspace: {workdir}", flush=True)
    except Exception as e:
        shutil.rmtree(workdir, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Failed to prepare workspace: {e}")

    async def stream_generator():
        try:
            async for event in _run_claude_cli_stream(workdir, payload.prompt, snapshot.id):
                yield event

            # After Claude completes, read back the files
            files_after = {}
            for file_path in workdir.rglob("*"):
                if file_path.is_file():
                    rel_path = str(file_path.relative_to(workdir))
                    # Skip hidden files and common non-code files
                    if rel_path.startswith(".") or rel_path.startswith("__"):
                        continue
                    try:
                        files_after[rel_path] = file_path.read_text(encoding="utf-8")
                    except:
                        pass

            # Compute changes (only files that actually changed)
            changes = _compute_changes(files_before, files_after)

            # Only proceed if there are actual changes
            if changes:
                # Apply only the patches (changed files) to the project
                # This avoids rewriting unchanged files and triggering unnecessary reloads
                await _apply_patches_to_project(session, user, pid, files_before, files_after)
                print(f"[CLAUDE-ASSIST] Applied {len(changes)} patch(es) to project", flush=True)
            else:
                print(f"[CLAUDE-ASSIST] No changes detected", flush=True)

            # Update snapshot in DB
            async with SessionLocal() as db_session:
                snap = (await db_session.execute(
                    select(ClaudeAssistSnapshot).where(ClaudeAssistSnapshot.id == snapshot.id)
                )).scalars().first()
                if snap:
                    snap.files_after = files_after
                    snap.changes_summary = changes
                    snap.status = "completed"
                    snap.completed_at = datetime.now(timezone.utc)
                    await db_session.commit()

            yield _sse_event("changes", {"changes": changes, "snapshot_id": snapshot.id})
            yield _sse_event("done", {"snapshot_id": snapshot.id})

        except Exception as e:
            yield _sse_event("error", {"message": str(e)})
            # Mark snapshot as failed
            async with SessionLocal() as db_session:
                snap = (await db_session.execute(
                    select(ClaudeAssistSnapshot).where(ClaudeAssistSnapshot.id == snapshot.id)
                )).scalars().first()
                if snap:
                    snap.status = "failed"
                    snap.completed_at = datetime.now(timezone.utc)
                    await db_session.commit()
        finally:
            # Cleanup temp directory
            shutil.rmtree(workdir, ignore_errors=True)

    return StreamingResponse(
        stream_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )

@router.get("/projects/{pid}/claude-assist/snapshots", response_model=List[SnapshotOut])
async def list_snapshots(
    pid: str,
    limit: int = Query(20, le=100),
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    """List Claude assist snapshots for a project"""
    _require_admin(user)

    from apis.editor_api import ensure_owner
    await ensure_owner(session, user.id, pid)

    rows = (await session.execute(
        select(ClaudeAssistSnapshot)
        .where(
            ClaudeAssistSnapshot.project_id == pid,
            ClaudeAssistSnapshot.user_id == user.id,
        )
        .order_by(ClaudeAssistSnapshot.created_at.desc())
        .limit(limit)
    )).scalars().all()

    return [
        SnapshotOut(
            id=s.id,
            project_id=s.project_id,
            prompt=s.prompt,
            status=s.status,
            changes_summary=s.changes_summary,
            created_at=s.created_at,
            completed_at=s.completed_at,
        )
        for s in rows
    ]

@router.get("/projects/{pid}/claude-assist/snapshots/{snapshot_id}")
async def get_snapshot(
    pid: str,
    snapshot_id: str,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    """Get detailed snapshot info including file diffs"""
    _require_admin(user)

    snapshot = (await session.execute(
        select(ClaudeAssistSnapshot).where(
            ClaudeAssistSnapshot.id == snapshot_id,
            ClaudeAssistSnapshot.project_id == pid,
            ClaudeAssistSnapshot.user_id == user.id,
        )
    )).scalars().first()

    if not snapshot:
        raise HTTPException(status_code=404, detail="Snapshot not found")

    return {
        "id": snapshot.id,
        "project_id": snapshot.project_id,
        "prompt": snapshot.prompt,
        "status": snapshot.status,
        "files_before": snapshot.files_before,
        "files_after": snapshot.files_after,
        "changes_summary": snapshot.changes_summary,
        "claude_output": snapshot.claude_output,
        "created_at": snapshot.created_at,
        "completed_at": snapshot.completed_at,
    }

@router.post("/projects/{pid}/claude-assist/rollback")
async def rollback_snapshot(
    pid: str,
    payload: RollbackRequest,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    """Rollback project to a previous snapshot state"""
    _require_admin(user)

    from apis.editor_api import ensure_owner
    await ensure_owner(session, user.id, pid)

    snapshot = (await session.execute(
        select(ClaudeAssistSnapshot).where(
            ClaudeAssistSnapshot.id == payload.snapshot_id,
            ClaudeAssistSnapshot.project_id == pid,
            ClaudeAssistSnapshot.user_id == user.id,
        )
    )).scalars().first()

    if not snapshot:
        raise HTTPException(status_code=404, detail="Snapshot not found")

    if not snapshot.files_before:
        raise HTTPException(status_code=400, detail="Snapshot has no files_before state")

    # Restore files from snapshot
    await _save_files_to_project(session, user, pid, snapshot.files_before)

    # Mark snapshot as rolled back
    snapshot.status = "rolled_back"
    await session.commit()

    return {
        "ok": True,
        "message": "Project rolled back to snapshot state",
        "snapshot_id": snapshot.id,
        "files_restored": list(snapshot.files_before.keys()),
    }
