# services/admin/function_transfer.py
"""
Endpoint admin pour transférer la propriété d'une fonction à un autre utilisateur.
STRICTEMENT réservé aux admins.
"""
from __future__ import annotations

from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, Field

from core import get_session, utcnow, dep_admin, User
from core.models.functions import Function


router = APIRouter(
    prefix="/functions",
    tags=["admin:functions"],
)


# ============================================================================
# Pydantic Models
# ============================================================================

class TransferFunctionIn(BaseModel):
    """Payload pour transférer une fonction."""
    function_id: str = Field(..., description="ID de la fonction à transférer")
    new_owner_user_id: str = Field(..., description="ID du nouvel owner")
    update_namespace: bool = Field(True, description="Mettre à jour le namespace vers user:username")


class SearchUsersOut(BaseModel):
    """Résultat de recherche d'utilisateurs."""
    id: str
    username: Optional[str]
    email: str
    is_ghost: bool
    is_active: bool


# ============================================================================
# Endpoints
# ============================================================================

@router.get("/search-users")
async def search_users_for_transfer(
    q: str = Query(..., min_length=1, description="Recherche par email ou username"),
    include_ghosts: bool = Query(True, description="Inclure les comptes ghost"),
    limit: int = Query(20, ge=1, le=100),
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """
    Recherche des utilisateurs pour le transfert de fonction.
    Permet de chercher par email ou username.
    """
    pattern = f"%{q.strip().lower()}%"

    conds = [
        User.tenant_id == admin.tenant_id,
        User.is_active == True,
        or_(
            func.lower(User.email).like(pattern),
            func.lower(User.username).like(pattern),
        ),
    ]

    if not include_ghosts:
        conds.append(User.is_ghost == False)

    result = await session.execute(
        select(User)
        .where(*conds)
        .order_by(User.username)
        .limit(limit)
    )
    users = result.scalars().all()

    return {
        "users": [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "is_ghost": u.is_ghost,
                "is_active": u.is_active,
            }
            for u in users
        ],
        "count": len(users),
    }


@router.get("/{function_id}/info")
async def get_function_admin_info(
    function_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """
    Récupère les infos admin d'une fonction (owner actuel, etc.)
    """
    fn = await session.get(Function, function_id)
    if not fn:
        raise HTTPException(404, "Fonction introuvable")

    # Récupérer l'owner actuel
    owner = await session.get(User, fn.created_by) if fn.created_by else None

    return {
        "id": fn.id,
        "name": fn.name,
        "namespace": fn.namespace,
        "visibility": fn.visibility,
        "created_at": fn.created_at.isoformat() if fn.created_at else None,
        "owner": {
            "id": owner.id if owner else None,
            "username": owner.username if owner else None,
            "email": owner.email if owner else None,
            "is_ghost": owner.is_ghost if owner else False,
        } if owner else None,
    }


@router.post("/transfer")
async def transfer_function_ownership(
    payload: TransferFunctionIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """
    Transfère la propriété d'une fonction à un autre utilisateur.

    ADMIN UNIQUEMENT - Cette action:
    1. Change le created_by de la fonction
    2. Optionnellement met à jour le namespace vers user:new_username
    """
    # Vérifier que la fonction existe
    fn = await session.get(Function, payload.function_id)
    if not fn:
        raise HTTPException(404, "Fonction introuvable")

    # Vérifier que le nouvel owner existe
    new_owner = await session.get(User, payload.new_owner_user_id)
    if not new_owner:
        raise HTTPException(404, "Utilisateur cible introuvable")

    if new_owner.tenant_id != admin.tenant_id:
        raise HTTPException(400, "L'utilisateur cible n'appartient pas au même tenant")

    # Récupérer l'ancien owner pour le log
    old_owner = await session.get(User, fn.created_by) if fn.created_by else None
    old_owner_info = {
        "id": old_owner.id if old_owner else None,
        "username": old_owner.username if old_owner else None,
    }

    # Effectuer le transfert
    fn.created_by = new_owner.id

    # Mettre à jour le namespace si demandé
    old_namespace = fn.namespace
    if payload.update_namespace and new_owner.username:
        fn.namespace = f"user:{new_owner.username}"

    await session.commit()

    return {
        "success": True,
        "function": {
            "id": fn.id,
            "name": fn.name,
            "namespace": fn.namespace,
            "old_namespace": old_namespace,
        },
        "transfer": {
            "from": old_owner_info,
            "to": {
                "id": new_owner.id,
                "username": new_owner.username,
                "is_ghost": new_owner.is_ghost,
            },
        },
    }


@router.get("/list-all")
async def list_all_functions_admin(
    q: Optional[str] = Query(None, description="Recherche par nom ou namespace"),
    owner_id: Optional[str] = Query(None, description="Filtrer par owner"),
    visibility: Optional[str] = Query(None, description="Filtrer par visibilité"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """
    Liste toutes les fonctions avec filtres (admin only).
    """
    conds = [Function.tenant_id == admin.tenant_id]

    if q:
        pattern = f"%{q.strip().lower()}%"
        conds.append(
            or_(
                func.lower(Function.name).like(pattern),
                func.lower(Function.namespace).like(pattern),
            )
        )

    if owner_id:
        conds.append(Function.created_by == owner_id)

    if visibility:
        conds.append(Function.visibility == visibility)

    # Total count
    total = await session.scalar(
        select(func.count(Function.id)).where(*conds)
    )

    # Récupérer les fonctions
    result = await session.execute(
        select(Function)
        .where(*conds)
        .order_by(Function.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    functions = result.scalars().all()

    # Récupérer les owners
    owner_ids = list(set(f.created_by for f in functions if f.created_by))
    owners_result = await session.execute(
        select(User).where(User.id.in_(owner_ids))
    ) if owner_ids else None
    owners_map = {u.id: u for u in (owners_result.scalars().all() if owners_result else [])}

    items = []
    for fn in functions:
        owner = owners_map.get(fn.created_by)
        items.append({
            "id": fn.id,
            "name": fn.name,
            "namespace": fn.namespace,
            "visibility": fn.visibility,
            "created_at": fn.created_at.isoformat() if fn.created_at else None,
            "owner": {
                "id": owner.id if owner else None,
                "username": owner.username if owner else None,
                "is_ghost": owner.is_ghost if owner else False,
            } if owner else None,
        })

    return {
        "items": items,
        "total": int(total or 0),
        "limit": limit,
        "offset": offset,
    }
