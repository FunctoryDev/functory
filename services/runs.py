# services/runs.py
from __future__ import annotations

from typing import Optional, Dict, Any, List, Tuple
from decimal import Decimal
import math
import json
import os
import asyncio

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    get_session, utcnow, seconds_between,
    dep_jwt_user,
    User, Run, ApiKey, FileAsset,
    Function, FunctionVersion, FunctionMonetization,
    TokenTransaction, 
    _normalize_visibility_db_to_api,
    WM_BASE, WM_WS, WM_TOK,  # pour fallback HTTP vers Windmill
)

# Import optionnel: le modèle est défini dans editor_api.py (pas dans core.py)
try:
    from apis.editor_api import EditorProject  # type: ignore
except Exception:  # pragma: no cover
    EditorProject = None

# Tentative d’import des helpers Windmill si présents
try:
    # Fonctions facultatives (si ton projet les expose)
    # - wm_get_job(job_id) -> dict
    # - wm_get_logs(job_id) -> str | list[str] | dict
    # - wm_get_result(job_id) -> Any
    from windmill_client import wm_get_job, wm_get_logs, wm_get_result  # type: ignore
except Exception:  # pragma: no cover
    wm_get_job = None
    wm_get_logs = None
    wm_get_result = None

# HTTP fallback si les helpers ci-dessus ne sont pas dispo
try:
    import httpx
except Exception:  # pragma: no cover
    httpx = None  # on gère proprement plus bas

# S3 / MinIO lecture interne (aligné sur gateway_api)
try:
    import boto3
    from botocore.config import Config as BotoConfig
except Exception:  # pragma: no cover
    boto3 = None
    BotoConfig = None  # type: ignore

router = APIRouter(prefix="/me/runs", tags=["runs"])


# ============================================================================
# Helpers
# ============================================================================

async def _fetch_editor_project_name(
    session: AsyncSession, pid: Optional[str], *, owner_user_id: Optional[str] = None
) -> Optional[str]:
    """
    Renvoie le nom courant du projet d'éditeur si disponible.
    - Si le modèle EditorProject existe → SELECT name
    - Sinon → None (fallback silencieux)
    """
    if not pid:
        return None
    if EditorProject is None:
        return None
    try:
        row = await session.get(EditorProject, pid)
        if not row:
            return None
        if owner_user_id and getattr(row, "user_id", None) and row.user_id != owner_user_id:
            # sécurité: ne pas révéler le nom si le projet n'appartient pas à l'user courant
            return None
        # Nom attendu "name" ou "title" selon ton modèle; on tente "name" d'abord
        name = getattr(row, "name", None) or getattr(row, "title", None)
        return str(name) if name is not None else None
    except Exception:
        return None

async def _count_total(
    session: AsyncSession,
    *,
    user_id: str,
    function_id: Optional[str],
    editor_project_id: Optional[str],
    status: Optional[str],
) -> int:
    conds = [Run.user_id == user_id]
    if function_id:
        conds.append(Run.function_id == function_id)
    if editor_project_id:
        conds.append(Run.editor_project_id == editor_project_id)
    if status:
        conds.append(Run.status == status)

    q = select(func.count(Run.id)).where(*conds)
    return int((await session.scalar(q)) or 0)


def _duration_fields(r: Run) -> Dict[str, Optional[int]]:
    """(conservée si besoin interne; non renvoyée à l'API liste)"""
    submitted_to_start = seconds_between(r.submitted_at, r.started_at)
    start_to_finish = seconds_between(r.started_at, r.finished_at)
    total = seconds_between(r.submitted_at, r.finished_at)
    return {
        "submitted_to_start_seconds": submitted_to_start or None,
        "run_duration_seconds": start_to_finish or None,
        "total_wall_seconds": total or None,
    }


async def _real_billed_seconds(session: AsyncSession, run_id: str) -> int:
    """
    Billed seconds nets pour ce run (en soustrayant la facturation des enfants).
    (utilisé pour 'billed_seconds_net_of_children' côté détail)
    """
    cur = await session.get(Run, run_id)
    if not cur:
        return 0
    own = int(cur.billed_seconds or 0)
    children = (await session.execute(
        select(Run.id).where(Run.parent_run_id == run_id)
    )).scalars().all()
    if not children:
        return own
    subtotal_child = 0
    for cid in children:
        subtotal_child += await _real_billed_seconds(session, cid)
    return max(0, own - subtotal_child)


async def _fetch_function_summary(
    session: AsyncSession, fn_id: Optional[str], fv_id: Optional[str]
) -> Optional[Dict[str, Any]]:
    """Résumé minimal de la fonction, sans monétisation ni visibilité."""
    if not fn_id:
        return None

    fn = await session.get(Function, fn_id)
    if not fn:
        return None

    fv: Optional[FunctionVersion] = None
    if fv_id:
        fv = await session.get(FunctionVersion, fv_id)

    return {
        "id": fn.id,
        "namespace": fn.namespace,
        "name": fn.name,
        "version_id": fv.id if fv else None,
        "version": fv.version if fv and fv.version else None,
        # pas de visibility, pas de monetization
    }


def _ceil_decimal_to_int(x: Decimal | float | int) -> int:
    try:
        return int(math.ceil(float(x)))
    except Exception:
        return 0


async def _price_total_for_run(session: AsyncSession, r: Run) -> int:
    """
    Renvoie simplement le nombre de tokens réellement facturés pour ce run,
    d'après la colonne Run.billed_tokens (définie lors du débit compute ou prix).
    """
    if not r:
        return 0

    # On relit depuis la DB au cas où le Run a été modifié depuis son chargement
    db_run = await session.get(Run, r.id)
    if not db_run:
        return 0

    billed = db_run.billed_tokens
    return int(billed or 0)


async def _api_key_summary(session: AsyncSession, api_key_id: Optional[str], user_id: str) -> Optional[Dict[str, Any]]:
    """Conservée pour usage futur; non exposée dans l'API détail désormais."""
    if not api_key_id:
        return None
    ak = await session.get(ApiKey, api_key_id)
    if not ak or ak.user_id != user_id:
        return None
    return {
        "id": ak.id,
        "name": ak.name,
        "last4": ak.last4,
        "monthly_seconds": ak.monthly_seconds,
        "active": ak.active,
        "created_at": ak.created_at.isoformat() if ak.created_at else None,
    }


# ---------- Résultat & logs : récupération “best effort” ----------------------

MAX_LOG_BYTES = 200_000  # ~200KB pour éviter les payloads énormes

def _safe_truncate_text(s: Optional[str], limit: int = MAX_LOG_BYTES) -> Tuple[Optional[str], bool]:
    if s is None:
        return None, False
    try:
        if len(s) <= limit:
            return s, False
        return s[:limit], True
    except Exception:
        return None, False


def _jsonify_or_text(x: Any) -> Any:
    """
    Renvoie un objet JSON-serializable si possible,
    sinon une string (repr courte).
    """
    try:
        # Si déjà JSON-like (dict/list/None/bool/num/str), on renvoie tel quel
        json.dumps(x)
        return x
    except Exception:
        try:
            return json.loads(str(x))
        except Exception:
            try:
                return str(x)
            except Exception:
                return None


# ===================== S3 / MinIO (lecture des logs sauvegardés) =====================

def _s3_client_internal():
    """
    Client S3 interne (MinIO) pour lecture serveur->serveur.
    Aligné sur apis/gateway_api._s3_client_internal.
    """
    if not boto3:
        return None
    endpoint = os.getenv("MINIO_INTERNAL_ENDPOINT",
              os.getenv("MINIO_ENDPOINT", "http://127.0.0.1:9000"))
    region   = os.getenv("S3_REGION", "us-east-1")
    ak       = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
    sk       = os.getenv("MINIO_SECRET_KEY", "minioadmin")
    use_ssl  = str(endpoint).lower().startswith("https://")
    verify_tls = (os.getenv("S3_VERIFY", "true").lower() in ("1","true","yes","on")) if use_ssl else False
    cfg = BotoConfig(
        s3={"addressing_style": os.getenv("S3_ADDRESSING_STYLE", "path")},
        retries={"max_attempts": 5, "mode": "standard"},
        connect_timeout=10, read_timeout=300,
    )
    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        region_name=region,
        aws_access_key_id=ak,
        aws_secret_access_key=sk,
        use_ssl=use_ssl,
        verify=verify_tls,
        config=cfg,
    )

MINIO_BUCKET_DEFAULT = os.getenv("MINIO_BUCKET", "private")

async def _s3_read_text(bucket: str, key: str) -> Optional[str]:
    """
    Lit un objet S3 et renvoie du texte UTF-8 (ignore errors).
    """
    s3 = _s3_client_internal()
    if not s3 or not bucket or not key:
        return None

    loop = asyncio.get_running_loop()

    def _do() -> Optional[bytes]:
        try:
            obj = s3.get_object(Bucket=bucket, Key=key)
            try:
                return obj["Body"].read()
            finally:
                try:
                    obj["Body"].close()
                except Exception:
                    pass
        except Exception:
            return None

    raw = await loop.run_in_executor(None, _do)
    if raw is None:
        return None
    try:
        return raw.decode("utf-8", "ignore")
    except Exception:
        return None


async def _fetch_saved_logs_for_run(session: AsyncSession, r: Run) -> Optional[str]:
    """
    Cherche un FileAsset (asset_kind='run_log') pour ce run, et lit le contenu
    depuis MinIO/S3 à l'endroit exact où gateway_api l'a sauvegardé :
      - tags_json.s3_bucket / tags_json.s3_key (si présents)
      - sinon fallback: (MINIO_BUCKET_DEFAULT, object_key)
    Retourne None si rien trouvé / non lisible.
    """
    # On cible UNIQUEMENT les assets de CE run.
    # Plusieurs stratégies de match :
    #  - object_key qui inclut le run_id (chemin canonique)
    #  - tags_json.s3_key qui inclut le run_id
    #  - (optionnel) tags_json.run_id / metadata_json.run_id == r.id si c'est tagué à l'écriture
    from sqlalchemy import cast, String
    candidates_q = (
        select(FileAsset)
        .where(
            FileAsset.tenant_id == r.tenant_id,
            FileAsset.asset_kind == "run_log",
            or_(
                FileAsset.object_key.like(f"%/{r.id}/%"),
                cast((FileAsset.tags_json["s3_key"]).as_string(), String).like(f"%/{r.id}/%"),
                cast((FileAsset.tags_json["run_id"]).as_string(), String) == r.id,
                cast((FileAsset.metadata_json["run_id"]).as_string(), String) == r.id,
            ),
        )
        .order_by(FileAsset.completed_at.desc())
        .limit(10)
    )
    fa: Optional[FileAsset] = (await session.execute(candidates_q)).scalars().first()
    if not fa:
        return None

    # S3 infos prioritaire via tags_json
    tags = fa.tags_json or {}
    s3_bucket = (tags.get("s3_bucket") if isinstance(tags, dict) else None) or MINIO_BUCKET_DEFAULT
    s3_key = (tags.get("s3_key") if isinstance(tags, dict) else None) or fa.object_key

    text = await _s3_read_text(s3_bucket, s3_key)
    return text


# ===================== Windmill helpers / HTTP (fallback) =====================

async def _fetch_artifacts_via_windmill_helpers(job_id: str) -> Tuple[Optional[Any], Optional[str]]:
    """Utilise les helpers Python si disponibles (meilleure source)."""
    if not job_id:
        return (None, None)
    if not (wm_get_job or wm_get_logs or wm_get_result):
        return (None, None)

    res_obj: Any = None
    logs_text: Optional[str] = None

    # result
    try:
        if wm_get_result:
            res_obj = await wm_get_result(job_id)  # type: ignore
        elif wm_get_job:
            job = await wm_get_job(job_id)  # type: ignore
            # Certains clients renvoient result directement dans l'objet job
            if isinstance(job, dict):
                res_obj = job.get("result") or job.get("output") or job.get("data")
    except Exception:
        res_obj = None

    # logs
    try:
        if wm_get_logs:
            raw = await wm_get_logs(job_id)  # type: ignore
            if isinstance(raw, str):
                logs_text = raw
            elif isinstance(raw, (list, tuple)):
                logs_text = "\n".join(str(x) for x in raw if x is not None)
            elif isinstance(raw, dict) and "logs" in raw:
                l = raw.get("logs")
                if isinstance(l, str):
                    logs_text = l
                elif isinstance(l, (list, tuple)):
                    logs_text = "\n".join(str(x) for x in l if x is not None)
    except Exception:
        logs_text = None

    return (res_obj, logs_text)


async def _fetch_artifacts_via_http(job_id: str) -> Tuple[Optional[Any], Optional[str]]:
    """
    Fallback HTTPx vers l’API Windmill si WM_BASE/WM_WS/WM_TOK sont configurés.
    Les endpoints exacts varient selon versions; on fait au mieux:
      - GET {WM_BASE}/api/w/{WS}/jobs/get?id={job_id}  -> result potentiel
      - GET {WM_BASE}/api/w/{WS}/jobs/logs?id={job_id} -> logs
    """
    if not (httpx and WM_BASE and WM_WS and WM_TOK and job_id):
        return (None, None)

    base = str(WM_BASE).rstrip("/")
    ws = str(WM_WS).strip("/")
    headers = {"Authorization": f"Bearer {WM_TOK}"}

    res_obj: Any = None
    logs_text: Optional[str] = None

    # result via /jobs/get
    try:
        url = f"{base}/api/w/{ws}/jobs/get"
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(url, params={"id": job_id}, headers=headers)
            if r.status_code == 200:
                data = r.json()
                if isinstance(data, dict):
                    res_obj = data.get("result") or data.get("output") or data.get("data")
    except Exception:
        res_obj = None

    # logs via /jobs/logs
    try:
        url = f"{base}/api/w/{ws}/jobs/logs"
        async with httpx.AsyncClient(timeout=15) as c:
            r = await c.get(url, params={"id": job_id}, headers=headers)
            if r.status_code == 200:
                data = r.json()
                # Certains renvoient {"logs":[...]}, d'autres une string
                if isinstance(data, dict) and "logs" in data:
                    l = data.get("logs")
                    if isinstance(l, str):
                        logs_text = l
                    elif isinstance(l, (list, tuple)):
                        logs_text = "\n".join(str(x) for x in l if x is not None)
                elif isinstance(data, (list, tuple)):
                    logs_text = "\n".join(str(x) for x in data if x is not None)
                else:
                    # Dernier recours: texte brut
                    try:
                        logs_text = r.text
                    except Exception:
                        logs_text = None
    except Exception:
        logs_text = None

    return (res_obj, logs_text)


async def _fetch_run_artifacts_for_detail(r: Run, session: AsyncSession) -> Tuple[Optional[Any], Optional[str], bool]:
    """
    Récupère (result, logs, logs_truncated) pour un run.
    Priorité:
      1) Logs sauvegardés (MinIO/S3) par gateway_api → TELS QUELs
      2) Fallback Windmill helpers (result+logs si logs non trouvés)
      3) Fallback HTTP Windmill (result+logs si logs non trouvés)
    Les logs sont ensuite tronqués au besoin.
    """
    result_obj: Any = None

    # 1) Tenter de lire les logs persistés par gateway_api
    logs_text: Optional[str] = None
    try:
        logs_text = await _fetch_saved_logs_for_run(session, r)
    except Exception:
        logs_text = None

    # 2) Windmill (helpers) — pour le result; logs seulement si pas déjà trouvés
    job_id = r.prefect_flow_run_id or ""
    if job_id:
        try:
            res1, log1 = await _fetch_artifacts_via_windmill_helpers(job_id)
            if res1 is not None:
                result_obj = res1
            if logs_text is None and log1 is not None:
                logs_text = log1
        except Exception:
            pass

    # 3) Fallback HTTP vers Windmill si rien encore
    if job_id and (result_obj is None or logs_text is None):
        try:
            res2, log2 = await _fetch_artifacts_via_http(job_id)
            if result_obj is None and res2 is not None:
                result_obj = res2
            if logs_text is None and log2 is not None:
                logs_text = log2
        except Exception:
            pass

    # Finalise
    result_jsonable = _jsonify_or_text(result_obj)
    logs_text, truncated = _safe_truncate_text(logs_text, MAX_LOG_BYTES)
    return (result_jsonable, logs_text, truncated)


# ============================================================================
# GET /me/runs : liste paginée (payload épuré)
# ============================================================================
@router.get("")
async def list_my_runs(
    limit: int = Query(50, ge=1, le=200, description="Taille de page"),
    offset: int = Query(0, ge=0, description="Décalage (pagination)"),
    function_id: Optional[str] = Query(None, description="Filtre: id de fonction"),
    editor_project_id: Optional[str] = Query(None, description="Filtre: id de projet éditeur"),
    status: Optional[str] = Query(None, description="Filtre: statut du run"),
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Liste paginée des runs de l'utilisateur connecté.
    - Trie: plus récents d'abord (submitted_at DESC)
    - Filtres: function_id (optionnel), editor_project_id (optionnel), status (optionnel)
    - Payload épuré pour l'UI compacte.
    """
    conds = [Run.user_id == current.id]
    if function_id:
        conds.append(Run.function_id == function_id)
    if editor_project_id:
        conds.append(Run.editor_project_id == editor_project_id)
    if status:
        conds.append(Run.status == status)

    total = await _count_total(
        session, user_id=current.id, function_id=function_id, editor_project_id=editor_project_id, status=status
    )

    q = (
        select(
            Run,
            Function.namespace,
            Function.name,
            Function.visibility,
            Function.created_by,
        )
        .outerjoin(Function, Function.id == Run.function_id)
        .where(*conds)
        .order_by(Run.submitted_at.desc())
        .limit(limit)
        .offset(offset)
    )
    rows = (await session.execute(q)).all()

    items: List[Dict[str, Any]] = []
    for r, fn_ns, fn_name, fn_visibility, fn_created_by in rows:
        editor_name = await _fetch_editor_project_name(session, r.editor_project_id, owner_user_id=current.id)

        # Éligibilité à la réduction: fonction publique (monetized) + owner
        is_public = _normalize_visibility_db_to_api(fn_visibility) == "monetized" if r.function_id else False
        is_owner = (fn_created_by == current.id) if r.function_id else False
        eligible_owner_discount = bool(is_public and is_owner)

        # Snapshots (colonnes), avec fallback legacy sur parameters._price_*
        def _as_int(x):
            try:
                return int(x) if x is not None else None
            except Exception:
                return None
        ppt = _as_int(getattr(r, "price_public_tokens", None))
        ppaid = _as_int(getattr(r, "price_public_paid_tokens", None))
        disc = _as_int(getattr(r, "owner_discount_tokens", None))
        if ppt is None or ppaid is None or disc is None:
            p = r.parameters or {}
            if ppt is None:   ppt   = _as_int(p.get("_price_public_tokens"))
            if ppaid is None: ppaid = _as_int(p.get("_price_public_paid_tokens"))
            if disc is None:  disc  = _as_int(p.get("_owner_discount_tokens"))
        discount_applied = bool(eligible_owner_discount and ((disc or 0) > 0 or (ppt is not None and ppaid is not None and ppt != ppaid)))


        items.append({
            "id": r.id,
            "status": r.status,  # utile pour badge si besoin
            "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
            "editor_project_id": r.editor_project_id,
            "editor_project_name": editor_name,
            "function": (
                {
                    "id": r.function_id,
                    "namespace": fn_ns,
                    "name": fn_name,
                    "path": f"{fn_ns}/{fn_name}" if fn_ns and fn_name else None,
                } if r.function_id else None
            ),
            "pricing": {
                # Prix total débité (compute + prix public, selon ta logique)
                "total_price_tokens": int(r.billed_tokens or 0),
                # NEW: bloc réduction si éligible (sinon None)
                "owner_discount": {
                    "eligible": eligible_owner_discount,
                    "applied": discount_applied,
                    "price_public_tokens": ppt,
                    "price_public_paid_tokens": ppaid,
                    "owner_discount_tokens": disc,
                } if eligible_owner_discount else None,
            },
            # champs supprimés du payload liste:
            # deployment_name, error, started_at, finished_at, duration,
            # billed_seconds, billed_tokens, parent_run_id, prefect_flow_run_id
        })

    has_more = offset + limit < total
    return {
        "items": items,
        "offset": offset,
        "limit": limit,
        "total": total,
        "has_more": has_more,
        "next_offset": offset + limit if has_more else None,
        "filters": {
            "function_id": function_id,
            "editor_project_id": editor_project_id,
            "status": status,
        },
        "user_id": current.id,
    }


# ============================================================================
# GET /me/runs/{run_id} : détail (payload étendu avec result + logs)
# ============================================================================
@router.get("/{run_id}")
async def get_my_run_detail(
    run_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Détail d'un run appartenant à l'utilisateur connecté.
    Payload pensé pour l'UI:
    - status, submitted_at, started_at, finished_at
    - parameters
    - billed_seconds_net_of_children (net seconds)
    - function (id/ns/name/version)
    - pricing { total_price_tokens }
    - error (si présent)
    - NEW: result (objet JSON-ifiable si possible) + logs (texte), logs_truncated (bool)
    """
    r: Run | None = await session.get(Run, run_id)
    if not r or r.user_id != current.id or r.tenant_id != current.tenant_id:
        raise HTTPException(404, "Run introuvable")

    function = await _fetch_function_summary(session, r.function_id, r.function_version_id)
    total_price = await _price_total_for_run(session, r)
    real_net_seconds = await _real_billed_seconds(session, r.id)

    # Éligibilité et valeurs de réduction (fonction publique + owner)
    eligible_owner_discount = False
    ppt = ppaid = disc = None
    if r.function_id:
        fn_row = await session.get(Function, r.function_id)
        if fn_row:
            is_public = _normalize_visibility_db_to_api(fn_row.visibility) == "monetized"
            is_owner = (fn_row.created_by == current.id)
            eligible_owner_discount = bool(is_public and is_owner)
    # Lire snapshots + fallback parameters
    def _as_int(x):
        try:
            return int(x) if x is not None else None
        except Exception:
            return None
    ppt   = _as_int(getattr(r, "price_public_tokens", None))
    ppaid = _as_int(getattr(r, "price_public_paid_tokens", None))
    disc  = _as_int(getattr(r, "owner_discount_tokens", None))
    if ppt is None or ppaid is None or disc is None:
        p = r.parameters or {}
        if ppt is None:   ppt   = _as_int(p.get("_price_public_tokens"))
        if ppaid is None: ppaid = _as_int(p.get("_price_public_paid_tokens"))
        if disc is None:  disc  = _as_int(p.get("_owner_discount_tokens"))
    discount_applied = bool(eligible_owner_discount and ((disc or 0) > 0 or (ppt is not None and ppaid is not None and ppt != ppaid)))

    # Récupère résultat + logs si possible (ne jette pas d'erreur si indisponible)
    result_obj: Any = None
    logs_text: Optional[str] = None
    logs_truncated: bool = False
    try:
        result_obj, logs_text, logs_truncated = await _fetch_run_artifacts_for_detail(r, session)
    except Exception:
        # On n'échoue pas la route détail si les artefacts sont indispo
        result_obj, logs_text, logs_truncated = None, None, False

    editor_name = await _fetch_editor_project_name(session, r.editor_project_id, owner_user_id=current.id)
    out = {
        "id": r.id,
        "status": r.status,
        "error": r.error,
        "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "finished_at": r.finished_at.isoformat() if r.finished_at else None,
        "editor_project_id": r.editor_project_id,
        "editor_project_name": editor_name,
        "parameters": r.parameters or {},
        "billed_seconds_net_of_children": real_net_seconds,
        "function": function,
        "pricing": {
            "total_price_tokens": total_price,
            # NEW: bloc réduction si éligible (sinon None)
            "owner_discount": {
                "eligible": eligible_owner_discount,
                "applied": discount_applied,
                "price_public_tokens": ppt,
                "price_public_paid_tokens": ppaid,
                "owner_discount_tokens": disc,
            } if eligible_owner_discount else None,
        },
        # NEW
        "result": result_obj,            # Any | None
        "logs": logs_text,               # str | None
        "logs_truncated": logs_truncated # bool
        # champs supprimés du payload détail:
        # deployment_name, idempotency_key, prefect_flow_run_id,
        # billed_seconds, billed_tokens_compute, relations, api_key,
        # tenant_id, user_id, visibility_hint, now, duration,
        # breakdown prix (fixed/variable/share/etc.)
    }

    return out


# ============================================================================
# POST /me/runs/{run_id}/cancel : annulation d'un run en cours
# ============================================================================
@router.post("/{run_id}/cancel")
async def cancel_my_run(
    run_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Cancel a running job owned by the current user.

    Returns:
    - success: bool
    - message: str
    - run_id: str
    - status: str (new status after cancellation)
    """
    from apis.gateway.services.cancel import cancel_run

    r: Run | None = await session.get(Run, run_id)
    if not r:
        raise HTTPException(404, "Run not found")

    # Verify ownership
    if r.user_id != current.id or r.tenant_id != current.tenant_id:
        raise HTTPException(404, "Run not found")

    # Check if run is cancellable
    if r.status in ("succeeded", "failed", "cancelled", "stopped"):
        return {
            "success": False,
            "message": f"Run already {r.status}",
            "run_id": run_id,
            "status": r.status,
        }

    # Perform cancellation
    success, error = await cancel_run(
        session,
        run_id,
        reason="user",
        user_id=current.id,
        force=True,
    )

    if success:
        # Refresh run to get updated status
        await session.refresh(r)
        return {
            "success": True,
            "message": "Run stopped successfully",
            "run_id": run_id,
            "status": r.status,
            "cancelled_at": r.cancelled_at.isoformat() if r.cancelled_at else None,
            "billed_seconds": r.billed_seconds,
            "billed_tokens": r.billed_tokens,
        }
    else:
        return {
            "success": False,
            "message": error or "Failed to cancel run",
            "run_id": run_id,
            "status": r.status,
        }
