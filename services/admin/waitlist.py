# services/admin/waitlist.py
from __future__ import annotations

import uuid
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, Query, HTTPException, Body
from fastapi.responses import PlainTextResponse
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel

from core import (
    get_session, utcnow, dep_admin,
    WaitlistEntry, User,
)

# 🔒 Toutes les routes de ce module nécessitent un utilisateur admin authentifié
router = APIRouter(
    prefix="/admin/waitlist",
    tags=["admin:waitlist"],
    dependencies=[Depends(dep_admin)],
)

# ---------------------------- Helpers -----------------------------------------

def _normalize_status(status: Optional[str]) -> Optional[str]:
    if not status:
        return None
    s = status.strip().lower()
    if s in {"pending", "confirmed", "activated"}:
        return s
    return None


def _status_conditions(status: Optional[str]):
    """
    pending    : confirmed_at IS NULL AND activated_at IS NULL
    confirmed  : confirmed_at IS NOT NULL AND activated_at IS NULL
    activated  : activated_at IS NOT NULL
    None       : no extra filter
    """
    if status == "pending":
        return and_(
            WaitlistEntry.confirmed_at.is_(None),
            WaitlistEntry.activated_at.is_(None),
        )
    if status == "confirmed":
        return and_(
            WaitlistEntry.confirmed_at.is_not(None),
            WaitlistEntry.activated_at.is_(None),
        )
    if status == "activated":
        return WaitlistEntry.activated_at.is_not(None)
    return None


def _build_search_condition(q: Optional[str]):
    if not q:
        return None
    # LIKE case-insensitive (portable via lower())
    pattern = f"%{q.strip().lower()}%"
    return or_(
        func.lower(WaitlistEntry.email).like(pattern),
        func.lower(func.coalesce(WaitlistEntry.ref_code, "")).like(pattern),
        func.lower(func.coalesce(WaitlistEntry.wl_token, "")).like(pattern),
    )


def _entry_to_dict(w: WaitlistEntry) -> Dict[str, Any]:
    return {
        "id": w.id,
        "email": w.email,
        "created_at": w.created_at.isoformat() if w.created_at else None,
        "confirmed_at": w.confirmed_at.isoformat() if w.confirmed_at else None,
        "activated_at": w.activated_at.isoformat() if w.activated_at else None,
        "developer": bool(w.developer) if hasattr(w, "developer") else None,
        "ref_code": w.ref_code,
        "referred_by_code": w.referred_by_code,
        "confirmed_referrals": int(w.confirmed_referrals or 0),
        "wl_token": w.wl_token,
    }


# ---------------------------- Search / List -----------------------------------

@router.get("/search")
async def search_waitlist(
    q: Optional[str] = Query(None, description="Recherche email/ref_code/wl_token"),
    status: Optional[str] = Query(None, description="pending|confirmed|activated"),
    developer: Optional[bool] = Query(None, description="Filtrer les profils dev"),
    order: str = Query("asc", pattern="^(asc|desc)$", description="Ordre par created_at"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    session: AsyncSession = Depends(get_session),
):
    status = _normalize_status(status)
    conds = []
    st = _status_conditions(status)
    if st is not None:
        conds.append(st)
    if developer is not None and hasattr(WaitlistEntry, "developer"):
        conds.append(WaitlistEntry.developer == developer)
    sc = _build_search_condition(q)
    if sc is not None:
        conds.append(sc)

    base = select(WaitlistEntry).where(*conds) if conds else select(WaitlistEntry)

    total = await session.scalar(
        select(func.count(WaitlistEntry.id)).where(*conds)
        if conds else select(func.count(WaitlistEntry.id))
    )

    ordering = WaitlistEntry.created_at.asc() if order == "asc" else WaitlistEntry.created_at.desc()
    rows: List[WaitlistEntry] = (
        await session.execute(base.order_by(ordering).limit(limit).offset(offset))
    ).scalars().all()

    return {
        "items": [_entry_to_dict(w) for w in rows],
        "total": int(total or 0),
        "limit": limit,
        "offset": offset,
        "has_more": (offset + limit) < int(total or 0),
        "next_offset": (offset + limit) if (offset + limit) < int(total or 0) else None,
    }


@router.get("/next")
async def preview_next_to_activate(
    count: int = Query(20, ge=1, le=500),
    only_confirmed: bool = Query(True, description="Ne proposer que les personnes confirmées"),
    session: AsyncSession = Depends(get_session),
):
    conds = [WaitlistEntry.activated_at.is_(None)]
    if only_confirmed:
        conds.append(WaitlistEntry.confirmed_at.is_not(None))

    # ✅ Ordre correct pour PG: "ASC NULLS LAST"
    order_primary = WaitlistEntry.confirmed_at.asc().nulls_last()
    order_secondary = WaitlistEntry.created_at.asc()

    rows: List[WaitlistEntry] = (await session.execute(
        select(WaitlistEntry)
        .where(*conds)
        .order_by(order_primary, order_secondary)
        .limit(count)
    )).scalars().all()

    return {"items": [_entry_to_dict(w) for w in rows], "count": len(rows)}


# ---------------------------- Mutations ---------------------------------------

@router.post("/activate-next")
async def activate_next(
    count: int = Query(20, ge=1, le=500),
    only_confirmed: bool = Query(True, description="N'activer que si confirmed_at NON NULL"),
    session: AsyncSession = Depends(get_session),
):
    conds = [WaitlistEntry.activated_at.is_(None)]
    if only_confirmed:
        conds.append(WaitlistEntry.confirmed_at.is_not(None))

    order_primary = WaitlistEntry.confirmed_at.asc().nulls_last()
    order_secondary = WaitlistEntry.created_at.asc()

    rows: List[WaitlistEntry] = (await session.execute(
        select(WaitlistEntry)
        .where(*conds)
        .order_by(order_primary, order_secondary)
        .limit(count)
        .with_for_update()  # no-op en SQLite, lock en PG
    )).scalars().all()

    now = utcnow()
    activated: List[Dict[str, Any]] = []
    for w in rows:
        if w.activated_at:
            continue
        w.activated_at = now
        if not w.wl_token:
            w.wl_token = uuid.uuid4().hex
        activated.append(_entry_to_dict(w))

    if not activated:
        return {"activated": [], "count": 0}

    await session.commit()
    return {"activated": activated, "count": len(activated)}


class ActivateOneIn(BaseModel):
    """Payload pour activer/désactiver une entrée (par id OU email)."""
    id: Optional[str] = None
    email: Optional[str] = None


@router.post("/activate-one")
async def activate_one(
    payload: ActivateOneIn = Body(..., description="{'id': '...', OR 'email': '...'}"),
    session: AsyncSession = Depends(get_session),
):
    id_ = (payload.id or "").strip()
    email = (payload.email or "").strip().lower()

    if not id_ and not email:
        raise HTTPException(400, "Fournis 'id' ou 'email'.")

    if id_:
        row: WaitlistEntry | None = await session.get(WaitlistEntry, id_)
    else:
        row = (await session.execute(
            select(WaitlistEntry).where(func.lower(WaitlistEntry.email) == email)
        )).scalars().first()

    if not row:
        raise HTTPException(404, "Waitlist entry introuvable.")

    if not row.activated_at:
        row.activated_at = utcnow()
    if not row.wl_token:
        row.wl_token = uuid.uuid4().hex

    await session.commit()
    return {"entry": _entry_to_dict(row)}


@router.post("/deactivate-one")
async def deactivate_one(
    payload: ActivateOneIn = Body(..., description="{'id': '...', OR 'email': '...'}"),
    session: AsyncSession = Depends(get_session),
):
    id_ = (payload.id or "").strip()
    email = (payload.email or "").strip().lower()

    if not id_ and not email:
        raise HTTPException(400, "Fournis 'id' ou 'email'.")

    if id_:
        row: WaitlistEntry | None = await session.get(WaitlistEntry, id_)
    else:
        row = (await session.execute(
            select(WaitlistEntry).where(func.lower(WaitlistEntry.email) == email)
        )).scalars().first()

    if not row:
        raise HTTPException(404, "Waitlist entry introuvable.")

    # Annule l'activation (utile en cas d'erreur)
    row.activated_at = None
    row.wl_token = None
    await session.commit()
    return {"entry": _entry_to_dict(row)}


# ---------------------------- Emails export -----------------------------------

@router.get("/emails", response_class=PlainTextResponse)
async def export_emails(
    status: Optional[str] = Query(None, description="pending|confirmed|activated (filtre)"),
    developer: Optional[bool] = Query(None, description="Filtrer dev"),
    sep: str = Query(",", description="Séparateur CSV (par défaut ,)"),
    header: bool = Query(False, description="Inclure entête email"),
    session: AsyncSession = Depends(get_session),
):
    status = _normalize_status(status)
    conds = []
    st = _status_conditions(status)
    if st is not None:
        conds.append(st)
    if developer is not None and hasattr(WaitlistEntry, "developer"):
        conds.append(WaitlistEntry.developer == developer)

    rows = (await session.execute(
        select(WaitlistEntry.email)
        .where(*conds)
        .order_by(WaitlistEntry.created_at.asc())
    )).scalars().all()

    emails = [e for e in rows if e]
    if header:
        content = "email\n" + "\n".join(emails)
    else:
        content = sep.join(emails)

    return PlainTextResponse(content, media_type="text/csv; charset=utf-8")


# ---------------------------- Detail ------------------------------------------

@router.get("/{entry_id}")
async def waitlist_detail(
    entry_id: str,
    session: AsyncSession = Depends(get_session),
):
    row: WaitlistEntry | None = await session.get(WaitlistEntry, entry_id)
    if not row:
        raise HTTPException(404, "Waitlist entry introuvable.")
    return _entry_to_dict(row)
