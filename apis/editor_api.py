# editor_api.py — Router "Editor Projects" (FastAPI + SQLAlchemy + S3-only + temp boost local)
from __future__ import annotations

from typing import Dict, List, Optional
from datetime import datetime as _dt, datetime, timezone as _tz
from uuid import uuid4
from pathlib import Path
import os
import shutil

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from sqlalchemy import Column, String, DateTime, JSON, select
from sqlalchemy.dialects.postgresql import JSONB

# Imports adaptés à ton projet
from core import Base, get_session, utcnow, User, dep_jwt_user

from sqlalchemy.sql import func

router = APIRouter(prefix="/editor", tags=["editor"])

# ====== MODELES DB ======

STATE_JSON = JSON().with_variant(JSONB, "postgresql")

class EditorProject(Base):
    __tablename__ = "editor_project"

    id = Column(String, primary_key=True, default=lambda: uuid4().hex)
    user_id = Column(String, index=True, nullable=False)
    name = Column(String, nullable=False)
    kind = Column(String, nullable=False, default="multi")  # "single" | "multi"
    state = Column(STATE_JSON, nullable=False, default=dict)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

# ====== SCHEMAS HTTP ======
class SavedFile(BaseModel):
    content: str
    lang: Optional[str] = None
    updatedAt: Optional[str] = None

class ProjectMeta(BaseModel):
    """Métadonnées du projet (requirements, python version, hardware, etc.)"""
    python: Optional[str] = None
    requirements: List[Dict] = Field(default_factory=list)  # [{name, version}, ...]
    hardware: Optional[Dict] = None
    reqPanelOpen: bool = True
    reqUI: Optional[Dict] = None  # {hints: {...}, valid: {...}}

class ProjectState(BaseModel):
    saved: Dict[str, SavedFile] = Field(default_factory=dict)
    drafts: Dict[str, str] = Field(default_factory=dict)
    tabs: List[str] = Field(default_factory=list)
    active: str = ""
    meta: Optional[ProjectMeta] = None  # Métadonnées persistées côté serveur

class ProjectOut(BaseModel):
    id: str
    name: str
    kind: str
    created_at: datetime
    updated_at: datetime

class ProjectCreate(BaseModel):
    name: str
    kind: str = "multi"

class ProjectPatch(BaseModel):
    name: Optional[str] = None

# ---- FS payloads
class FileUpsert(BaseModel):
    path: str
    content: str

class FolderCreate(BaseModel):
    path: str

class MovePayload(BaseModel):
    from_path: str = Field(..., alias="from")
    to_path: str = Field(..., alias="to")
    kind: str = Field("file", pattern="^(file|dir)$")

# ====== HELPERS DB ======
async def ensure_owner(session, user_id: str, pid: str) -> EditorProject:
    row = (
        await session.execute(
            select(EditorProject).where(
                EditorProject.id == pid,
                EditorProject.user_id == user_id,
            )
        )
    ).scalars().first()
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")
    return row

def to_out(p: EditorProject) -> ProjectOut:
    return ProjectOut(
        id=p.id,
        name=p.name,
        kind=p.kind,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )

# ====== PATH / SANITIZE ======
def _safe_rel(p: str) -> str:
    p = (p or "").strip().lstrip("/")
    if not p:
        raise HTTPException(status_code=400, detail="Invalid path")
    parts = [seg for seg in p.split("/") if seg not in ("", ".")]
    if any(seg == ".." for seg in parts):
        raise HTTPException(status_code=400, detail="Invalid path")
    return "/".join(parts)

# ====== TEMP LOCAL BOOST (toujours nettoyé) ==================================
EDITOR_TMP_ROOT = Path(os.getenv("EDITOR_TMP_ROOT", "./data/editor_tmp")).resolve()
EDITOR_TMP_ROOT.mkdir(parents=True, exist_ok=True)

def _tmp_path(user_id: str, project_id: str, rel_path: str) -> Path:
    return (EDITOR_TMP_ROOT / user_id / project_id / _safe_rel(rel_path)).resolve()

def _ensure_parent_dirs(fp: Path):
    fp.parent.mkdir(parents=True, exist_ok=True)

def _cleanup_file_and_dirs(fp: Path):
    try:
        if fp.exists():
            fp.unlink()
    except Exception:
        pass
    try:
        cur = fp.parent
        root = EDITOR_TMP_ROOT
        while str(cur).startswith(str(root)) and cur != root:
            try:
                cur.rmdir()
            except OSError:
                break
            cur = cur.parent
    except Exception:
        pass

# ====== S3 / MinIO HELPERS + LOGS ============================================
import boto3
from botocore.config import Config
from botocore.exceptions import ClientError, EndpointConnectionError

EDITOR_BUCKET_PRIVATE = os.getenv("EDITOR_BUCKET_PRIVATE", os.getenv("BUCKET_PRIVATE", "private"))

def _log(msg: str):
    print(f"[EDITOR-S3] {msg}", flush=True)

def _s3_client():
    endpoint = os.getenv("MINIO_ENDPOINT", "http://127.0.0.1:9000")
    _log(f"Using MINIO_ENDPOINT={endpoint}, bucket={EDITOR_BUCKET_PRIVATE}")
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.getenv("MINIO_ACCESS_KEY", "minioadmin"),
        aws_secret_access_key=os.getenv("MINIO_SECRET_KEY", "minioadmin"),
        region_name=os.getenv("S3_REGION", "us-east-1"),
        use_ssl=(os.getenv("S3_SECURE", "false").lower() in ("1","true","yes","on")),
        config=Config(
            s3={"addressing_style": os.getenv("S3_ADDRESSING_STYLE", "path")},
            retries={"max_attempts": 5, "mode": "standard"},
            connect_timeout=5, read_timeout=15,
        ),
        verify=(os.getenv("S3_VERIFY", "true").lower() in ("1","true","yes","on")),
    )

def _tenant_id(user: User) -> str:
    return getattr(user, "tenant_id", "default")

def _editor_key(*, tenant_id: str, user_id: str, project_id: str, rel_path: str) -> str:
    rel = rel_path.strip().lstrip("/")
    return f"{tenant_id}/editor/{user_id}/{project_id}/{rel}"

def _editor_prefix(*, tenant_id: str, user_id: str, project_id: str, rel_prefix: Optional[str] = None) -> str:
    base = f"{tenant_id}/editor/{user_id}/{project_id}"
    if rel_prefix:
        rel = rel_prefix.strip().lstrip("/")
        return f"{base}/{rel}/"   # IMPORTANT: slash final pour les dossiers
    return f"{base}/"             # prefix projet (avec / final)

def _iso_utc(dt: Optional[_dt]) -> Optional[str]:
    """Convertit un datetime en ISO8601 UTC (Z) de manière robuste."""
    if dt is None:
        return None
    # Si naive, on assume UTC
    if getattr(dt, "tzinfo", None) is None:
        dt = dt.replace(tzinfo=_tz.utc)
    return dt.astimezone(_tz.utc).isoformat().replace("+00:00", "Z")

def _s3_put_text(bucket: str, key: str, text: str) -> bool:
    s3 = _s3_client()
    try:
        resp = s3.put_object(
            Bucket=bucket,
            Key=key,
            Body=text.encode("utf-8"),
            ContentType="text/plain; charset=utf-8",
        )
        etag = (resp.get("ETag") or "").strip('"')
        _log(f"PUT ok bucket={bucket} key={key} bytes={len(text.encode('utf-8'))} etag={etag}")
        return True
    except (EndpointConnectionError, ClientError) as e:
        _log(f"[ERROR] PUT failed bucket={bucket} key={key} err={e}")
        return False

def _s3_copy(bucket: str, src_key: str, dst_key: str) -> bool:
    s3 = _s3_client()
    try:
        resp = s3.copy_object(
            Bucket=bucket,
            Key=dst_key,
            CopySource={"Bucket": bucket, "Key": src_key},
            MetadataDirective="COPY",
        )
        etag = (resp.get("CopyObjectResult", {}).get("ETag") or resp.get("ETag") or "").strip('"')
        _log(f"COPY ok bucket={bucket} src={src_key} dst={dst_key} etag={etag}")
        return True
    except (EndpointConnectionError, ClientError) as e:
        _log(f"[ERROR] COPY failed bucket={bucket} src={src_key} dst={dst_key} err={e}")
        return False

def _s3_delete_object(bucket: str, key: str) -> bool:
    s3 = _s3_client()
    try:
        s3.delete_object(Bucket=bucket, Key=key)
        _log(f"DELETE ok bucket={bucket} key={key}")
        return True
    except (EndpointConnectionError, ClientError) as e:
        _log(f"[ERROR] DELETE failed bucket={bucket} key={key} err={e}")
        return False

def _s3_delete_prefix(bucket: str, prefix: str) -> bool:
    s3 = _s3_client()
    token = None
    deleted_total = 0
    try:
        while True:
            kwargs = {"Bucket": bucket, "Prefix": prefix}
            if token:
                kwargs["ContinuationToken"] = token
            resp = s3.list_objects_v2(**kwargs)
            contents = resp.get("Contents", [])
            if not contents:
                break
            to_delete = [{"Key": obj["Key"]} for obj in contents]
            s3.delete_objects(Bucket=bucket, Delete={"Objects": to_delete, "Quiet": True})
            deleted_total += len(to_delete)
            if resp.get("IsTruncated"):
                token = resp.get("NextContinuationToken")
            else:
                break
        _log(f"DELETE-PREFIX ok bucket={bucket} prefix={prefix} objects={deleted_total}")
        return True
    except (EndpointConnectionError, ClientError) as e:
        _log(f"[ERROR] DELETE-PREFIX failed bucket={bucket} prefix={prefix} err={e}")
        return False

def _s3_head(bucket: str, key: str) -> bool:
    s3 = _s3_client()
    try:
        s3.head_object(Bucket=bucket, Key=key)
        return True
    except ClientError as e:
        code = str(e.response.get("Error", {}).get("Code") or "")
        if code in ("404", "NoSuchKey", "NotFound"):
            return False
        raise

# ====== ROUTES PROJETS ======
@router.get("/projects", response_model=List[ProjectOut])
async def list_projects(session = Depends(get_session), user: User = Depends(dep_jwt_user)):
    rows = (
        await session.execute(
            select(EditorProject)
            .where(EditorProject.user_id == user.id)
            .order_by(EditorProject.updated_at.desc())
        )
    ).scalars().all()
    return [to_out(r) for r in rows]

@router.post("/projects", response_model=ProjectOut)
async def create_project(
    payload: ProjectCreate,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    now = utcnow()
    init_state = ProjectState(
        saved={},
        drafts={
            "main.py": (
                '# New Python file\n\n'
                'def main(name: str = "world"):\n'
                '    print("Hello", name)\n'
                '    return {"greeted": name}\n'
            )
        },
        tabs=["main.py"],
        active="main.py",
    ).model_dump()

    obj = EditorProject(
        user_id=user.id,
        name=(payload.name or "").strip() or "Untitled",
        kind=payload.kind if payload.kind in ("single", "multi") else "multi",
        state=init_state,
        created_at=now,
        updated_at=now,
    )
    session.add(obj)
    await session.commit()
    await session.refresh(obj)

    # S3: main.py initial
    default_main = (
        '# New Python file\n\n'
        'def main(name: str = "world"):\n'
        '    print("Hello", name)\n'
        '    return {"greeted": name}\n'
    )
    t_id = _tenant_id(user)
    key = _editor_key(tenant_id=t_id, user_id=user.id, project_id=obj.id, rel_path="main.py")
    _log(f"INIT main.py to S3: bucket={EDITOR_BUCKET_PRIVATE} key={key}")
    _s3_put_text(EDITOR_BUCKET_PRIVATE, key, default_main)

    return to_out(obj)

@router.patch("/projects/{pid}", response_model=ProjectOut)
async def patch_project(
    pid: str,
    payload: ProjectPatch,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    obj = await ensure_owner(session, user.id, pid)
    if payload.name:
        obj.name = (payload.name or "").strip() or obj.name
    obj.updated_at = utcnow()
    await session.commit()
    await session.refresh(obj)
    return to_out(obj)

@router.delete("/projects/{pid}")
async def delete_project(
    pid: str,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    obj = await ensure_owner(session, user.id, pid)
    await session.delete(obj)
    await session.commit()

    t_id = _tenant_id(user)
    prefix = _editor_prefix(tenant_id=t_id, user_id=user.id, project_id=pid)
    _s3_delete_prefix(EDITOR_BUCKET_PRIVATE, prefix)

    # purge cache temp éventuel
    tmp_root = EDITOR_TMP_ROOT / user.id / pid
    try:
        if tmp_root.exists():
            shutil.rmtree(tmp_root, ignore_errors=True)
            _log(f"TEMP CLEAN project cache removed: {tmp_root}")
    except Exception:
        pass

    return {"ok": True}

@router.get("/projects/{pid}/state", response_model=ProjectState)
async def get_state(
    pid: str,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    obj = await ensure_owner(session, user.id, pid)
    return obj.state or ProjectState().model_dump()

@router.put("/projects/{pid}/state")
async def put_state(
    pid: str,
    state: ProjectState,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    obj = await ensure_owner(session, user.id, pid)
    obj.state = state.model_dump()
    obj.updated_at = utcnow()
    await session.commit()
    return {"ok": True}

# ====== ROUTES FS (S3-only, buffer local temporaire sur save) ================

@router.put("/projects/{pid}/fs/file")
async def upsert_file(
    pid: str,
    payload: FileUpsert,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    _ = await ensure_owner(session, user.id, pid)
    rel = _safe_rel(payload.path)

    # boost local temporaire (toujours supprimé)
    tmp_fp = _tmp_path(user.id, pid, rel)
    _ensure_parent_dirs(tmp_fp)
    try:
        tmp_fp.write_text(payload.content, encoding="utf-8")
        print(f"[EDITOR] TEMP WRITE {tmp_fp} bytes={len(payload.content.encode('utf-8'))}", flush=True)
    except Exception as e:
        print(f"[EDITOR][WARN] TEMP WRITE failed {tmp_fp}: {e}", flush=True)

    t_id = _tenant_id(user)
    key = _editor_key(tenant_id=t_id, user_id=user.id, project_id=pid, rel_path=rel)
    _log(f"UPSERT to S3: bucket={EDITOR_BUCKET_PRIVATE} key={key}")
    ok = _s3_put_text(EDITOR_BUCKET_PRIVATE, key, payload.content)

    _cleanup_file_and_dirs(tmp_fp)
    print(f"[EDITOR] TEMP CLEAN {tmp_fp}", flush=True)

    if not ok:
        raise HTTPException(status_code=502, detail="Failed to save to object store")
    return {"ok": True, "path": rel}

@router.get("/projects/{pid}/fs/file")
async def read_file(
    pid: str,
    path: str = Query(..., description="Chemin relatif du fichier à lire"),
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    _ = await ensure_owner(session, user.id, pid)
    rel = _safe_rel(path)
    t_id = _tenant_id(user)
    key = _editor_key(tenant_id=t_id, user_id=user.id, project_id=pid, rel_path=rel)

    s3 = _s3_client()
    try:
        resp = s3.get_object(Bucket=EDITOR_BUCKET_PRIVATE, Key=key)
        data = resp["Body"].read()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = None
        lm = resp.get("LastModified")
        return {
            "path": rel,
            "size": len(data),
            "mtime": _iso_utc(lm),
            "content": text,
        }
    except ClientError as e:
        code = str(e.response.get("Error", {}).get("Code") or "")
        if code in ("404", "NoSuchKey", "NotFound"):
            raise HTTPException(status_code=404, detail="File not found")
        raise HTTPException(status_code=502, detail=f"S3 read error: {e}")

@router.post("/projects/{pid}/fs/folder")
async def create_folder(
    pid: str,
    payload: FolderCreate,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    _ = await ensure_owner(session, user.id, pid)
    rel = _safe_rel(payload.path)
    t_id = _tenant_id(user)
    keep_key = _editor_key(tenant_id=t_id, user_id=user.id, project_id=pid, rel_path=f"{rel}/.keep")
    _log(f"MKDIR (keep) on S3: bucket={EDITOR_BUCKET_PRIVATE} key={keep_key}")
    ok = _s3_put_text(EDITOR_BUCKET_PRIVATE, keep_key, "")
    if not ok:
        raise HTTPException(status_code=502, detail="Failed to create folder in object store")
    return {"ok": True, "path": rel}

@router.post("/projects/{pid}/fs/move")
async def move_path(
    pid: str,
    payload: MovePayload,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    _ = await ensure_owner(session, user.id, pid)
    src_rel = _safe_rel(payload.from_path)
    dst_rel = _safe_rel(payload.to_path)

    t_id = _tenant_id(user)
    if payload.kind == "dir":
        s3 = _s3_client()
        src_prefix = _editor_prefix(tenant_id=t_id, user_id=user.id, project_id=pid, rel_prefix=src_rel)
        dst_prefix = _editor_prefix(tenant_id=t_id, user_id=user.id, project_id=pid, rel_prefix=dst_rel)
        _log(f"MOVE DIR S3: src_prefix={src_prefix} -> dst_prefix={dst_prefix}")
        token = None
        moved = 0
        any_found = False
        try:
            while True:
                kwargs = {"Bucket": EDITOR_BUCKET_PRIVATE, "Prefix": src_prefix}
                if token:
                    kwargs["ContinuationToken"] = token
                resp = s3.list_objects_v2(**kwargs)
                contents = resp.get("Contents", [])
                if contents:
                    any_found = True
                if not contents:
                    break
                for obj in contents:
                    key_src = obj["Key"]
                    suffix = key_src[len(src_prefix):]
                    key_dst = f"{dst_prefix}{suffix}"
                    if _s3_copy(EDITOR_BUCKET_PRIVATE, key_src, key_dst):
                        moved += 1
                to_delete = [{"Key": obj["Key"]} for obj in contents]
                try:
                    s3.delete_objects(Bucket=EDITOR_BUCKET_PRIVATE, Delete={"Objects": to_delete, "Quiet": True})
                    _log(f"MOVE DIR cleanup: deleted {len(to_delete)} from prefix={src_prefix}")
                except (EndpointConnectionError, ClientError) as e:
                    _log(f"[ERROR] MOVE DIR delete batch failed prefix={src_prefix} err={e}")
                if resp.get("IsTruncated"):
                    token = resp.get("NextContinuationToken")
                else:
                    break
        except (EndpointConnectionError, ClientError) as e:
            _log(f"[ERROR] MOVE DIR listing/copy failed err={e}")
        if not any_found:
            raise HTTPException(status_code=404, detail="Source folder not found")
        _log(f"MOVE DIR S3 done: moved={moved}")
    else:
        key_src = _editor_key(tenant_id=t_id, user_id=user.id, project_id=pid, rel_path=src_rel)
        key_dst = _editor_key(tenant_id=t_id, user_id=user.id, project_id=pid, rel_path=dst_rel)
        if not _s3_head(EDITOR_BUCKET_PRIVATE, key_src):
            raise HTTPException(status_code=404, detail="Source not found")
        _log(f"MOVE FILE S3: {key_src} -> {key_dst}")
        ok_copy = _s3_copy(EDITOR_BUCKET_PRIVATE, key_src, key_dst)
        ok_del = _s3_delete_object(EDITOR_BUCKET_PRIVATE, key_src) if ok_copy else False
        if not ok_copy:
            raise HTTPException(status_code=502, detail="Failed to copy in object store")
        if not ok_del:
            _log("[WARN] MOVE FILE: source delete failed after copy")

    return {"ok": True, "from": src_rel, "to": dst_rel, "kind": payload.kind}

@router.delete("/projects/{pid}/fs")
async def delete_path(
    pid: str,
    path: str = Query(..., description="Chemin relatif à supprimer"),
    kind: str = Query("file", pattern="^(file|dir)$"),
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    _ = await ensure_owner(session, user.id, pid)
    rel = _safe_rel(path)
    t_id = _tenant_id(user)

    if kind == "dir":
        prefix = _editor_prefix(tenant_id=t_id, user_id=user.id, project_id=pid, rel_prefix=rel)
        ok = _s3_delete_prefix(EDITOR_BUCKET_PRIVATE, prefix)
        if not ok:
            raise HTTPException(status_code=502, detail="Failed to delete folder in object store")
    else:
        key = _editor_key(tenant_id=t_id, user_id=user.id, project_id=pid, rel_path=rel)
        existed = _s3_head(EDITOR_BUCKET_PRIVATE, key)
        ok = _s3_delete_object(EDITOR_BUCKET_PRIVATE, key)
        if not ok and existed:
            raise HTTPException(status_code=502, detail="Failed to delete file in object store")

    # purge éventuel du cache temp correspondant
    tmp_fp = _tmp_path(user.id, pid, rel)
    _cleanup_file_and_dirs(tmp_fp)

    return {"ok": True, "path": rel, "deleted": True}

# ====== SNAPSHOT S3 ===========================================================
@router.get("/projects/{pid}/fs/snapshot")
async def fs_snapshot(
    pid: str,
    include_content: bool = True,
    max_bytes: int = 2_000_000,
    session = Depends(get_session),
    user: User = Depends(dep_jwt_user),
):
    _ = await ensure_owner(session, user.id, pid)
    t_id = _tenant_id(user)
    prefix = _editor_prefix(tenant_id=t_id, user_id=user.id, project_id=pid)  # avec trailing '/'

    s3 = _s3_client()
    token = None
    total = 0
    out: Dict[str, Dict[str, object]] = {}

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
                size = int(obj.get("Size") or 0)
                lm = obj.get("LastModified")
                entry = {
                    "size": size,
                    "mtime": _iso_utc(lm),
                    "content": None,
                }
                if include_content and size > 0 and (total + size) <= max_bytes:
                    try:
                        get_resp = s3.get_object(Bucket=EDITOR_BUCKET_PRIVATE, Key=key)
                        data = get_resp["Body"].read()
                        total += len(data)
                        try:
                            entry["content"] = data.decode("utf-8")
                        except UnicodeDecodeError:
                            entry["content"] = None
                    except Exception as e:
                        _log(f"[WARN] snapshot read failed key={key} err={e}")
                out[rel] = entry

            if resp.get("IsTruncated"):
                token = resp.get("NextContinuationToken")
            else:
                break
    except (EndpointConnectionError, ClientError) as e:
        raise HTTPException(status_code=502, detail=f"S3 list error: {e}")

    return {"files": out, "bytes": total}
