# services/feedback_api.py
from __future__ import annotations

import base64
import re
from datetime import datetime
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Body, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    get_session, utcnow,
    Tenant, User,
    dep_optional_jwt_user, dep_jwt_user, dep_admin,
)
# ⚠️ Feedback est défini dans core.py
from core import Feedback

router = APIRouter(prefix="/feedback", tags=["feedback"])

# ==============================================================================
# Pydantic I/O
# ==============================================================================

class FeedbackIn(BaseModel):
    page: Optional[str] = Field(default=None, max_length=200)
    feature: Optional[str] = Field(default=None, max_length=120)
    message: str = Field(min_length=1)
    logs: Optional[str] = None
    # data URL complète (ex: "data:image/png;base64,....") — optionnelle
    screenshot_base64: Optional[str] = None

class FeedbackOut(BaseModel):
    id: str
    tenant_id: str
    user_id: Optional[str]
    page: Optional[str]
    feature: Optional[str]
    message: str
    # on n'inclut pas la capture par défaut pour éviter de surcharger la liste
    has_screenshot: bool
    screenshot_len: Optional[int]
    logs_len: Optional[int]
    created_at: str

class FeedbackDetailOut(BaseModel):
    id: str
    tenant_id: str
    user_id: Optional[str]
    page: Optional[str]
    feature: Optional[str]
    message: str
    logs: Optional[str]
    screenshot_base64: Optional[str]
    created_at: str

# ==============================================================================
# Helpers
# ==============================================================================

_DATA_URL_RX = re.compile(r"^data:(?P<ctype>[-a-z0-9./+]+);base64,(?P<data>[A-Za-z0-9+/=\n\r]+)$", re.IGNORECASE)

def _parse_data_url(data_url: str) -> tuple[str, bytes]:
    """
    Décode une data URL "data:<ctype>;base64,<payload>" → (content_type, bytes)
    Lève HTTPException 400 si invalide.
    """
    m = _DATA_URL_RX.match(data_url or "")
    if not m:
        raise HTTPException(400, "screenshot_base64: data URL invalide (attendu data:<type>;base64,...)")
    ctype = m.group("ctype").lower()
    raw = m.group("data")
    try:
        blob = base64.b64decode(raw, validate=True)
    except Exception:
        raise HTTPException(400, "screenshot_base64: base64 invalide")
    # petite garde-fou: ~3 Mo max (texte base64 ≈ 4/3)
    if len(blob) > 3_000_000:
        raise HTTPException(413, "screenshot trop volumineux (>3 MB)")
    return ctype, blob

async def _resolve_tenant_id(session: AsyncSession, user: Optional[User]) -> str:
    """
    Détermine le tenant_id:
      - si user connecté → son tenant
      - sinon → 1er tenant existant (dev/mono-tenant)
    """
    if user:
        return user.tenant_id
    res = await session.execute(
        select(Tenant.id).order_by(Tenant.created_at.asc()).limit(1)
    )
    tid = res.scalars().first()
    if not tid:
        raise HTTPException(503, "Aucun tenant configuré")
    return tid

def _feedback_to_out(r: Feedback) -> FeedbackOut:
    has = bool(r.screenshot_base64)
    return FeedbackOut(
        id=r.id,
        tenant_id=r.tenant_id,
        user_id=r.user_id,
        page=r.page,
        feature=r.feature,
        message=r.message,
        has_screenshot=has,
        screenshot_len=len(r.screenshot_base64) if r.screenshot_base64 else None,
        logs_len=len(r.logs) if r.logs else None,
        created_at=(r.created_at or utcnow()).isoformat(),
    )

def _feedback_to_detail(r: Feedback, *, include_screenshot: bool = True) -> FeedbackDetailOut:
    return FeedbackDetailOut(
        id=r.id,
        tenant_id=r.tenant_id,
        user_id=r.user_id,
        page=r.page,
        feature=r.feature,
        message=r.message,
        logs=r.logs,
        screenshot_base64=(r.screenshot_base64 if include_screenshot else None),
        created_at=(r.created_at or utcnow()).isoformat(),
    )

# ==============================================================================
# Routes
# ==============================================================================

@router.post("/", response_model=dict)
async def submit_feedback(
    data: FeedbackIn,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Soumission libre de feedback (auth facultative).
    - Stocke message + contexte + (optionnel) logs + capture base64 (inline)
    - Affecte le tenant courant (user.tenant_id, sinon 1er tenant existant)
    """
    # Trim simple & anti-spam trivial
    msg = (data.message or "").strip()
    if not msg:
        raise HTTPException(400, "Message requis")

    tenant_id = await _resolve_tenant_id(session, current)

    # Valide la data URL si fournie (on refuse si invalide)
    if data.screenshot_base64:
        # Valide + limite taille (mais on garde la data URL telle quelle en DB)
        _parse_data_url(data.screenshot_base64)

    # Logs: tronque pour éviter des payloads géants par inadvertance
    logs = data.logs
    if logs and len(logs) > 200_000:
        logs = logs[:200_000]

    rec = Feedback(
        tenant_id=tenant_id,
        user_id=current.id,
        page=(data.page or None),
        feature=(data.feature or None),
        message=msg,
        logs=logs,
        screenshot_base64=(data.screenshot_base64 or None),
        created_at=utcnow(),
    )
    session.add(rec)
    await session.commit()
    return {"ok": True, "id": rec.id}

@router.get("/mine", response_model=Dict[str, Any])
async def list_my_feedback(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Liste paginée des feedbacks soumis par l'utilisateur courant (plus léger que /feedback pour admin).
    """
    total = await session.scalar(
        select(func.count()).select_from(Feedback).where(
            Feedback.user_id == current.id
        )
    ) or 0

    q = (
        select(Feedback)
        .where(Feedback.user_id == current.id)
        .order_by(Feedback.created_at.desc())
        .limit(limit).offset(offset)
    )
    rows = (await session.scalars(q)).all()
    items = [_feedback_to_out(r) for r in rows]

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + limit) < total,
        "next_offset": (offset + limit) if (offset + limit) < total else None,
    }

@router.get("/", response_model=Dict[str, Any])
async def admin_list_feedback(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    q: Optional[str] = Query(None, description="texte à chercher dans message/feature/page"),
    feature: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    page_contains: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None, description="ISO date (inclusive)"),
    date_to: Optional[str] = Query(None, description="ISO date (exclusive)"),
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """
    Liste paginée ADMIN (par tenant) avec filtres :
      - q: recherche plein-texte simple (message/feature/page)
      - feature, user_id, page_contains
      - date_from/date_to (ISO8601)
    """
    conds = [Feedback.tenant_id == admin.tenant_id]

    if feature:
        conds.append(Feedback.feature == feature)
    if user_id:
        conds.append(Feedback.user_id == user_id)
    if page_contains:
        conds.append(Feedback.page.ilike(f"%{page_contains}%"))
    if q:
        like = f"%{q.strip()}%"
        from sqlalchemy import or_
        conds.append(or_(Feedback.message.ilike(like), Feedback.feature.ilike(like), Feedback.page.ilike(like)))
    if date_from:
        try:
            dtf = datetime.fromisoformat(date_from)
            conds.append(Feedback.created_at >= dtf)
        except Exception:
            raise HTTPException(400, "date_from invalide (ISO8601)")
    if date_to:
        try:
            dtt = datetime.fromisoformat(date_to)
            conds.append(Feedback.created_at < dtt)
        except Exception:
            raise HTTPException(400, "date_to invalide (ISO8601)")

    total = await session.scalar(
        select(func.count()).select_from(Feedback).where(*conds)
    ) or 0

    qsel = (
        select(Feedback)
        .where(*conds)
        .order_by(Feedback.created_at.desc())
        .limit(limit).offset(offset)
    )
    rows = (await session.scalars(qsel)).all()
    items = [_feedback_to_out(r) for r in rows]

    return {
        "items": items,
        "total": total,
        "limit": limit,
        "offset": offset,
        "has_more": (offset + limit) < total,
        "next_offset": (offset + limit) if (offset + limit) < total else None,
    }

@router.get("/{feedback_id}", response_model=FeedbackDetailOut)
async def get_feedback(
    feedback_id: str,
    include_screenshot: bool = Query(False),
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Lecture d’un feedback.
    - Admin du tenant concerné → accès total
    - Auteur connecté → accès à ses propres feedbacks
    - Sinon 404
    """
    rec = await session.get(Feedback, feedback_id)
    if not rec:
        raise HTTPException(404, "Feedback introuvable")

    # Autorisation: admin du tenant OU auteur
    if current and current.id == rec.user_id:
        return _feedback_to_detail(rec, include_screenshot=include_screenshot)

    # Si pas l'auteur, il faut être admin du même tenant
    if not current:
        raise HTTPException(404, "Feedback introuvable")
    if not getattr(current, "is_admin", False) or current.tenant_id != rec.tenant_id:
        raise HTTPException(404, "Feedback introuvable")

    return _feedback_to_detail(rec, include_screenshot=include_screenshot)

@router.get("/{feedback_id}/screenshot", response_model=None)
async def get_feedback_screenshot(
    feedback_id: str,
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Sert la capture d’écran du feedback en binaire (image/*).
    Autorisations identiques à GET /feedback/{id}.
    """
    rec = await session.get(Feedback, feedback_id)
    if not rec:
        raise HTTPException(404, "Feedback introuvable")
    if not rec.screenshot_base64:
        raise HTTPException(404, "Pas de capture pour ce feedback")

    # Authz: auteur OU admin du tenant
    is_author = bool(current and current.id == rec.user_id)
    is_tenant_admin = bool(current and getattr(current, "is_admin", False) and current.tenant_id == rec.tenant_id)
    if not (is_author or is_tenant_admin):
        raise HTTPException(404, "Feedback introuvable")

    ctype, blob = _parse_data_url(rec.screenshot_base64)
    return Response(content=blob, media_type=ctype)

@router.delete("/{feedback_id}", response_model=dict)
async def delete_feedback(
    feedback_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """
    Suppression ADMIN (par tenant).
    """
    rec = await session.get(Feedback, feedback_id)
    if not rec or rec.tenant_id != admin.tenant_id:
        raise HTTPException(404, "Feedback introuvable")
    await session.delete(rec)
    await session.commit()
    return {"ok": True}

@router.get("/_stats/count", response_model=dict)
async def feedback_count(
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """
    Petit compteur (ADMIN) de feedbacks par tenant (utile pour badges).
    """
    total = await session.scalar(
        select(func.count()).select_from(Feedback).where(Feedback.tenant_id == admin.tenant_id)
    ) or 0
    with_shot = await session.scalar(
        select(func.count()).select_from(Feedback).where(
            Feedback.tenant_id == admin.tenant_id, Feedback.screenshot_base64.isnot(None)
        )
    ) or 0
    return {"tenant_id": admin.tenant_id, "total": int(total), "with_screenshot": int(with_shot)}
