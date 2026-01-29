# services/user_profiles.py
from __future__ import annotations

import re
from typing import Any, Dict, Optional, List

from fastapi import APIRouter, Depends, HTTPException, Body, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from botocore.exceptions import ClientError

from core import (
    get_session, utcnow,
    User, UserProfile, FileAsset, Function, FunctionMonetization,
    dep_jwt_user, dep_optional_jwt_user,
    UserFollow,
    emit_event,
    _normalize_visibility_db_to_api,
)
from rbac import require, effective_permissions  # ← RBAC
from apis.s3_api import _s3_client, _ensure_bucket, _build_object_key, BUCKET_PUBLIC
import re

router = APIRouter(prefix="/profiles", tags=["profiles"])

# ---------------------------------------------------------------------------
# UPLOAD AVATAR (one-shot blob depuis le front)
# ---------------------------------------------------------------------------
@router.post("/upload/avatar")
async def upload_profile_avatar(
    request: Request,
    user_id: Optional[str] = Query(None, description="Cible du profil; défaut = utilisateur courant"),
    filename_hdr: Optional[str] = Query(None, alias="X-Filename"),  # fallback si header indisponible
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Reçoit un blob image (body brut) et crée un FileAsset public (profile_image).
    Attendu côté client :
      - Header: Authorization: Bearer <jwt>
      - Header: Content-Type: image/png|jpeg|webp|avif
      - Header: X-Filename: avatar.png (optionnel)
      - Body: <bytes>
    Réponse: { file_id, bucket, object_key, etag }
    """
    # 1) Résout la cible (par défaut soi-même) + permissions
    target_id = user_id or current.id
    target = await session.get(User, target_id)
    if not target or target.tenant_id != current.tenant_id:
        raise HTTPException(404, "Utilisateur introuvable.")
    eff = effective_permissions(current)
    can_edit = (
        current.is_admin
        or ("profiles.edit.any" in eff)
        or (("profiles.edit.self" in eff) and (current.id == target.id))
    )
    if not can_edit:
        raise HTTPException(403, "Permissions insuffisantes pour mettre à jour ce profil.")

    # 2) Lit le body (taille raisonnable: 8 Mo max)
    raw = await request.body()
    if not raw:
        raise HTTPException(400, "Corps de requête vide.")
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(413, "Fichier trop volumineux (max 8 Mo).")

    # 3) Détecte/valide le type MIME
    ctype = request.headers.get("Content-Type", "").strip().lower() or "application/octet-stream"
    if not re.match(r"^image/(png|jpe?g|webp|avif)$", ctype, flags=re.I):
        raise HTTPException(415, "Content-Type invalide (attendu: image/png|jpeg|webp|avif).")

    # 4) Prépare S3 (bucket public + clé normalisée)
    s3 = _s3_client("internal")
    bucket = BUCKET_PUBLIC
    _ensure_bucket(s3, bucket)
    filename = (request.headers.get("X-Filename") or filename_hdr or "avatar.png").split("/")[-1][:180]
    object_key = _build_object_key(
        tenant_id=target.tenant_id,
        owner_id=target.id,
        asset_kind="profile_image",
        filename=filename,
    )

    # 5) Push one-shot
    try:
        put = s3.put_object(Bucket=bucket, Key=object_key, Body=raw, ContentType=ctype)
    except ClientError as e:
        raise HTTPException(502, f"S3 put_object error: {e.response.get('Error', {})}")
    etag = (put.get("ETag") or "").strip('"') or None

    # 6) Persist FileAsset (déjà "completed")
    fa = FileAsset(
        tenant_id=target.tenant_id,
        user_id=target.id,                     # le fichier appartient au profil cible
        bucket=bucket,
        object_key=object_key,
        asset_kind="profile_image",
        visibility="public",
        content_type=ctype,
        size_bytes=len(raw),
        etag=etag,
        status="completed",
        completed_at=utcnow(),
        metadata_json={"filename": filename, "owner_id": target.id},
    )
    session.add(fa)
    await session.flush()
    await session.commit()

    return {
        "file_id": fa.id,
        "bucket": bucket,
        "object_key": object_key,
        "etag": etag,
    }

# ---------------------------------------------------------------------------
# Utils
# ---------------------------------------------------------------------------

_UUID_RE = re.compile(r"^[0-9a-fA-F-]{36}$")


def _is_uuid(s: str) -> bool:
    return bool(_UUID_RE.match(s or ""))


def _normalize_username_value(s: str) -> str:
    # même logique que côté main: minification + garde uniquement [a-z0-9_]
    s = (s or "").strip().lower()
    s = re.sub(r"[^a-z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    return s[:64]


def _sanitize_url(s: Optional[str]) -> Optional[str]:
    if not s:
        return None
    s = s.strip()
    if not s:
        return None
    # Autorise http(s) uniquement
    if re.match(r"^https?://", s, flags=re.I):
        return s[:200]
    return None


async def _get_user_by_handle(session: AsyncSession, handle: str) -> Optional[User]:
    if _is_uuid(handle):
        u = await session.get(User, handle)
        return u
    uname = _normalize_username_value(handle)
    if not uname:
        return None
    q = select(User).where(User.username == uname)
    return (await session.execute(q)).scalars().first()


async def _get_or_empty_profile(session: AsyncSession, user_id: str) -> UserProfile:
    prof = await session.get(UserProfile, user_id)
    if prof:
        return prof
    # Ne crée pas en lecture: renvoie un "profil vide" en mémoire (non persisté)
    tmp = UserProfile(
        user_id=user_id,
        display_name=None,
        bio=None,
        website_url=None,
        location=None,
        avatar_file_id=None,
        banner_file_id=None,
        links_json={},
        prefs_json={},
        followers_count=0,
        following_count=0,
    )
    return tmp


def _can_edit_by_perms(target: User, viewer: Optional[User]) -> bool:
    """
    Construit le booléen can_edit exposé au front en combinant ownership, admin et RBAC.
    """
    if not viewer:
        return False
    if viewer.is_admin or (viewer.id == target.id):
        return True
    try:
        eff = effective_permissions(viewer)
        return ("profiles.edit.any" in eff) or ("admin.all" in eff)
    except Exception:
        return False


async def _assert_file_ownership_or_admin(
    session: AsyncSession,
    *,
    file_id: Optional[str],
    current: User,
) -> None:
    """Vérifie que le FileAsset appartient au même user (sauf admin)."""
    if not file_id:
        return
    fa = await session.get(FileAsset, file_id)
    if not fa:
        raise HTTPException(400, "Fichier introuvable (avatar/banner).")
    if current.is_admin:
        return
    if fa.user_id != current.id:
        raise HTTPException(403, "Vous ne pouvez pas utiliser un fichier qui ne vous appartient pas.")


# Guard RBAC contextualisé sur la cible
async def _dep_profile_edit_guard(
    user_id: str,  # ← récupéré depuis le path param
    current: User = Depends(dep_jwt_user),
):
    eff = effective_permissions(current)
    if ("admin.all" in eff) or ("profiles.edit.any" in eff):
        return current
    if ("profiles.edit.self" in eff) and (current.id == user_id):
        return current
    raise HTTPException(403, "Missing permissions: profiles.edit.self or profiles.edit.any")


# ---------------------------------------------------------------------------
# Functions summary for profile
# ---------------------------------------------------------------------------

class MonetizationLiteOut(BaseModel):
    price_fixed_tokens: Optional[float] = None
    price_per_second_tokens: Optional[float] = None
    creator_share_pct: Optional[int] = None
    platform_share_pct: Optional[int] = None
    # Dynamic pricing fields
    pricing_mode: str = "fixed"
    pricing_summary: Optional[str] = None
    pricing_description: Optional[str] = None


class FunctionLiteOut(BaseModel):
    id: str
    namespace: str
    name: str
    visibility: str
    description: Optional[str] = None
    keywords: List[str] = []
    created_at: Optional[str] = None
    monetization: Optional[MonetizationLiteOut] = None
    rating_avg_all: Optional[float] = None
    rating_count_all: int = 0


# Étend la réponse de profil
# (tu peux déplacer ce bloc pour garder l’ordre, mais le plus simple est d’ajouter les champs)

# ⚠️ Remplace la définition de PublicProfileOut par celle-ci (mêmes champs + 2 nouveaux)



# Helper pour compter et récupérer les dernières fonctions
# ⇢ On ne considère plus que la visibilité DB STRICTE "monetized"
_PUBLIC_VIS = ("monetized",)

def _monet_lite_out(fm: Optional[FunctionMonetization]) -> Optional[MonetizationLiteOut]:
    if not fm:
        return None
    return MonetizationLiteOut(
        price_fixed_tokens=float(fm.price_fixed_tokens) if fm.price_fixed_tokens is not None else None,
        price_per_second_tokens=float(fm.price_per_second_tokens) if fm.price_per_second_tokens is not None else None,
        creator_share_pct=fm.creator_share_pct,
        platform_share_pct=fm.platform_share_pct,
        pricing_mode=fm.pricing_mode or "fixed",
        pricing_summary=fm.pricing_summary,
        pricing_description=fm.pricing_description,
    )


async def _count_and_latest_functions_for_user(
    session: AsyncSession,
    *,
    owner_user_id: str,
    include_private: bool,
    limit: int = 6,
) -> tuple[int, List[FunctionLiteOut]]:
    conds = [Function.created_by == owner_user_id]
    if not include_private:
        # visiteur: on expose uniquement les fonctions publiques/monétisées
        from sqlalchemy import or_
        conds.append(Function.visibility.in_(_PUBLIC_VIS))

    total = int(
        (await session.execute(
            select(func.count(Function.id)).where(*conds)
        )).scalar_one() or 0
    )

    # Join with FunctionMonetization to get pricing data
    rows = (await session.execute(
        select(Function, FunctionMonetization)
        .join(FunctionMonetization, FunctionMonetization.function_id == Function.id, isouter=True)
        .where(*conds)
        .order_by(Function.created_at.desc())
        .limit(limit)
    )).all()

    lites = [
        FunctionLiteOut(
            id=f.id,
            namespace=f.namespace,
            name=f.name,
            visibility=_normalize_visibility_db_to_api(f.visibility),
            description=f.description,
            keywords=list(f.keywords or []),
            created_at=(f.created_at.isoformat() if getattr(f, "created_at", None) else None),
            monetization=_monet_lite_out(fm),
        )
        for f, fm in rows
    ]
    return total, lites

# --- NEW: pagination pour la page profil ------------------------------------
class FunctionsPageOut(BaseModel):
    total: int
    items: List[FunctionLiteOut]
    next_offset: Optional[int] = None

async def _paged_functions_for_user(
    session: AsyncSession,
    *,
    owner_user_id: str,
    include_private: bool,
    offset: int,
    limit: int,
) -> tuple[int, List[FunctionLiteOut], Optional[int]]:
    conds = [Function.created_by == owner_user_id]
    if not include_private:
        conds.append(Function.visibility.in_(_PUBLIC_VIS))

    total = int(
        (await session.execute(
            select(func.count(Function.id)).where(*conds)
        )).scalar_one() or 0
    )

    # Join with FunctionMonetization to get pricing data
    rows = (await session.execute(
        select(Function, FunctionMonetization)
        .join(FunctionMonetization, FunctionMonetization.function_id == Function.id, isouter=True)
        .where(*conds)
        .order_by(Function.created_at.desc())
        .offset(max(0, int(offset)))
        .limit(max(1, int(limit)))
    )).all()

    lites = [
        FunctionLiteOut(
            id=f.id,
            namespace=f.namespace,
            name=f.name,
            visibility=_normalize_visibility_db_to_api(f.visibility),
            description=f.description,
            keywords=list(f.keywords or []),
            created_at=(f.created_at.isoformat() if getattr(f, "created_at", None) else None),
            monetization=_monet_lite_out(fm),
        )
        for f, fm in rows
    ]
    new_offset = int(offset) + len(lites)
    next_offset = new_offset if new_offset < total else None
    return total, lites, next_offset

# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class PublicProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: str
    username: Optional[str] = None
    display_name: Optional[str] = None
    bio: Optional[str] = None
    website_url: Optional[str] = None
    location: Optional[str] = None

    avatar_file_id: Optional[str] = None
    banner_file_id: Optional[str] = None

    links: Dict[str, str] = {}
    prefs: Dict[str, Any] = {}

    verified: bool = False
    verified_reason: Optional[str] = None

    followers_count: int = 0
    following_count: int = 0

    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    can_edit: bool = False
    is_following: bool | None = None

    # --- NEW ---
    functions_count: int = 0
    latest_functions: List[FunctionLiteOut] = Field(default_factory=list)


class ProfileUpdateIn(BaseModel):
    """
    Tous les champs sont optionnels (PATCH).
    """
    display_name: Optional[str] = Field(None, max_length=80)
    bio: Optional[str] = Field(None, max_length=600)
    website_url: Optional[str] = Field(None, max_length=200)
    location: Optional[str] = Field(None, max_length=120)

    avatar_file_id: Optional[str] = None
    banner_file_id: Optional[str] = None

    # Liens et préférences libres (clés/valeurs string simples recommandées)
    links: Optional[Dict[str, str]] = None
    prefs: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Mapping ORM -> API
# ---------------------------------------------------------------------------

def _profile_out(user: User, prof: UserProfile, can_edit: bool) -> PublicProfileOut:
    return PublicProfileOut(
        user_id=user.id,
        username=user.username,
        display_name=prof.display_name,
        bio=prof.bio,
        website_url=prof.website_url,
        location=prof.location,
        avatar_file_id=prof.avatar_file_id,
        banner_file_id=prof.banner_file_id,
        links=dict(prof.links_json or {}),
        prefs=dict(prof.prefs_json or {}),
        verified=bool(getattr(prof, "verified", False)),
        verified_reason=(getattr(prof, "verified_reason", None) or None),
        followers_count=int(prof.followers_count or 0),
        following_count=int(prof.following_count or 0),
        created_at=(prof.created_at.isoformat() if getattr(prof, "created_at", None) else None),
        updated_at=(prof.updated_at.isoformat() if getattr(prof, "updated_at", None) else None),
        can_edit=bool(can_edit),
    )


# ---------------------------------------------------------------------------
# READ: par user_id (publique)
# ---------------------------------------------------------------------------

@router.get("/{user_id}", response_model=PublicProfileOut)
async def get_profile_by_id(
    user_id: str,
    viewer: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    u = await session.get(User, user_id)
    if not u:
        raise HTTPException(404, "Utilisateur introuvable.")
    prof = await _get_or_empty_profile(session, u.id)
    out = _profile_out(u, prof, _can_edit_by_perms(u, viewer))
    # --- NEW: flag is_following
    if viewer and viewer.id != u.id:
        exists = (await session.execute(
            select(UserFollow).where(
                UserFollow.follower_user_id == viewer.id,
                UserFollow.followed_user_id == u.id,
            )
        )).scalars().first()
        out.is_following = bool(exists)
    else:
        out.is_following = None

    # Public endpoint → n'expose JAMAIS les privées
    cnt, lites = await _count_and_latest_functions_for_user(
        session, owner_user_id=u.id, include_private=False, limit=6
    )
    out.functions_count = cnt
    out.latest_functions = lites

    return out


# ---------------------------------------------------------------------------
# READ: par username (publique)
# ---------------------------------------------------------------------------
@router.get("/by-username/{username}", response_model=PublicProfileOut)
async def get_profile_by_username(
    username: str,
    viewer: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    uname = _normalize_username_value(username)
    if not uname:
        raise HTTPException(400, "Username invalide.")
    q = select(User).where(User.username == uname)
    u = (await session.execute(q)).scalars().first()
    if not u:
        raise HTTPException(404, "Utilisateur introuvable.")
    prof = await _get_or_empty_profile(session, u.id)
    out = _profile_out(u, prof, _can_edit_by_perms(u, viewer))
    # --- NEW
    if viewer and viewer.id != u.id:
        exists = (await session.execute(
            select(UserFollow).where(
                UserFollow.follower_user_id == viewer.id,
                UserFollow.followed_user_id == u.id,
            )
        )).scalars().first()
        out.is_following = bool(exists)
    else:
        out.is_following = None

    # Public endpoint → n'expose JAMAIS les privées
    cnt, lites = await _count_and_latest_functions_for_user(
        session, owner_user_id=u.id, include_private=False, limit=6
    )
    out.functions_count = cnt
    out.latest_functions = lites

    return out





# ---------------------------------------------------------------------------
# READ: /profiles/handle (uuid ou username) — publique
# ---------------------------------------------------------------------------

@router.get("/handle/{handle}", response_model=PublicProfileOut)
async def get_profile_by_handle(
    handle: str,
    viewer: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    u = await _get_user_by_handle(session, handle)
    if not u:
        raise HTTPException(404, "Utilisateur introuvable.")
    prof = await _get_or_empty_profile(session, u.id)
    out = _profile_out(u, prof, _can_edit_by_perms(u, viewer))
    # --- NEW (c’est cette route que ton front appelle)
    if viewer and viewer.id != u.id:
        exists = (await session.execute(
            select(UserFollow).where(
                UserFollow.follower_user_id == viewer.id,
                UserFollow.followed_user_id == u.id,
            )
        )).scalars().first()
        out.is_following = bool(exists)
    else:
        out.is_following = None

    # Public endpoint → n'expose JAMAIS les privées
    cnt, lites = await _count_and_latest_functions_for_user(
        session, owner_user_id=u.id, include_private=False, limit=6
    )
    out.functions_count = cnt
    out.latest_functions = lites


    return out


# ---------------------------------------------------------------------------
# READ/EDIT: profil de l'utilisateur courant
# ---------------------------------------------------------------------------

@router.get("/me", response_model=PublicProfileOut)
async def get_my_profile(
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    # pour l'utilisateur courant, on crée le profil s'il n'existe pas
    prof = await session.get(UserProfile, current.id)
    if not prof:
        prof = UserProfile(user_id=current.id)
        prof.created_at = utcnow()
        prof.updated_at = utcnow()
        session.add(prof)
        await session.commit()
        
    return _profile_out(current, prof, True)


@router.patch(
    "/me",
    response_model=PublicProfileOut,
    dependencies=[Depends(require("profiles.edit.self"))],  # ← RBAC
)
async def update_my_profile(
    payload: ProfileUpdateIn = Body(...),
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    # validations ownership sur fichiers potentiels
    await _assert_file_ownership_or_admin(session, file_id=payload.avatar_file_id, current=current)
    await _assert_file_ownership_or_admin(session, file_id=payload.banner_file_id, current=current)

    prof = await session.get(UserProfile, current.id)
    if not prof:
        prof = UserProfile(user_id=current.id)
        prof.created_at = utcnow()
        session.add(prof)

    # champs simples
    if payload.display_name is not None:
        prof.display_name = (payload.display_name or "").strip() or None
    if payload.bio is not None:
        prof.bio = (payload.bio or "").strip() or None
    if payload.website_url is not None:
        prof.website_url = _sanitize_url(payload.website_url)
    if payload.location is not None:
        loc = (payload.location or "").strip()
        prof.location = (loc[:120] if loc else None)

    # médias
    if payload.avatar_file_id is not None:
        prof.avatar_file_id = payload.avatar_file_id or None
    if payload.banner_file_id is not None:
        prof.banner_file_id = payload.banner_file_id or None

    # json libres
    if payload.links is not None:
        cleaned: Dict[str, str] = {}
        for k, v in (payload.links or {}).items():
            k2 = _normalize_username_value(str(k))
            if not k2:
                continue
            val = (str(v or "").strip())[:200]
            if val:
                cleaned[k2] = val
        prof.links_json = cleaned

    if payload.prefs is not None:
        prof.prefs_json = dict(payload.prefs or {})

    prof.updated_at = utcnow()
    await session.commit()
    out = _profile_out(current, prof, True)

    # le propriétaire voit tout
    cnt, lites = await _count_and_latest_functions_for_user(
        session, owner_user_id=current.id, include_private=True, limit=6
    )
    out.functions_count = cnt
    out.latest_functions = lites
    return out

# --- NEW: liste paginée des fonctions d'un profil (pour "Load more") --------
@router.get("/handle/{handle}/functions", response_model=FunctionsPageOut)
async def list_user_functions(
    handle: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(24, ge=1, le=100),
    viewer: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    u = await _get_user_by_handle(session, handle)
    if not u:
        raise HTTPException(404, "Utilisateur introuvable.")
    total, items, next_offset = await _paged_functions_for_user(
        session,
        owner_user_id=u.id,
        include_private=False,
        offset=offset,
        limit=limit,
    )
    return FunctionsPageOut(total=total, items=items, next_offset=next_offset)


# ---------------------------------------------------------------------------
# EDIT: par user_id — propriétaire, profiles.edit.any ou admin
# ---------------------------------------------------------------------------

@router.patch(
    "/{user_id}",
    response_model=PublicProfileOut,
)
async def update_profile_by_id(
    user_id: str,
    payload: ProfileUpdateIn = Body(...),
    # Guard RBAC + ownership combinés:
    current: User = Depends(_dep_profile_edit_guard),
    session: AsyncSession = Depends(get_session),
):
    u = await session.get(User, user_id)
    if not u:
        raise HTTPException(404, "Utilisateur introuvable.")

    # validations ownership sur fichiers potentiels (admin bypass implicite via _dep_profile_edit_guard)
    # NB: on laisse le bypass si current.is_admin True
    if not current.is_admin:
        await _assert_file_ownership_or_admin(session, file_id=payload.avatar_file_id, current=current)
        await _assert_file_ownership_or_admin(session, file_id=payload.banner_file_id, current=current)

    prof = await session.get(UserProfile, u.id)
    if not prof:
        prof = UserProfile(user_id=u.id)
        prof.created_at = utcnow()
        session.add(prof)

    # champs simples
    if payload.display_name is not None:
        prof.display_name = (payload.display_name or "").strip() or None
    if payload.bio is not None:
        prof.bio = (payload.bio or "").strip() or None
    if payload.website_url is not None:
        prof.website_url = _sanitize_url(payload.website_url)
    if payload.location is not None:
        loc = (payload.location or "").strip()
        prof.location = (loc[:120] if loc else None)

    # médias
    if payload.avatar_file_id is not None:
        prof.avatar_file_id = payload.avatar_file_id or None
    if payload.banner_file_id is not None:
        prof.banner_file_id = payload.banner_file_id or None

    # json
    if payload.links is not None:
        cleaned: Dict[str, str] = {}
        for k, v in (payload.links or {}).items():
            k2 = _normalize_username_value(str(k))
            if not k2:
                continue
            val = (str(v or "").strip())[:200]
            if val:
                cleaned[k2] = val
        prof.links_json = cleaned

    if payload.prefs is not None:
        prof.prefs_json = dict(payload.prefs or {})

    prof.updated_at = utcnow()
    await session.commit()
    return _profile_out(u, prof, _can_edit_by_perms(u, current))


# ---------------------------------------------------------------------------
# Follow / Unfollow
# ---------------------------------------------------------------------------

class FollowOut(BaseModel):
    ok: bool = True
    target_user_id: str
    following: bool     # True si l'utilisateur courant suit la cible après l'opération
    followers_count: int
    following_count: int

async def _ensure_persisted_profile(session: AsyncSession, user_id: str) -> UserProfile:
    prof = await session.get(UserProfile, user_id)
    if not prof:
        prof = UserProfile(user_id=user_id)
        prof.created_at = utcnow()
        session.add(prof)
        await session.flush()
    return prof

async def _recompute_follow_counters(
    session: AsyncSession, *, target_id: str, actor_id: str
) -> tuple[int, int]:
    followers_cnt = int(
        (await session.execute(
            select(func.count()).where(UserFollow.followed_user_id == target_id)
        )).scalar_one() or 0
    )
    following_cnt = int(
        (await session.execute(
            select(func.count()).where(UserFollow.follower_user_id == actor_id)
        )).scalar_one() or 0
    )
    # upsert caches
    tprof = await _ensure_persisted_profile(session, target_id)
    aprof = await _ensure_persisted_profile(session, actor_id)
    tprof.followers_count = followers_cnt
    aprof.following_count = following_cnt
    tprof.updated_at = utcnow()
    aprof.updated_at = utcnow()
    await session.flush()
    return followers_cnt, following_cnt

@router.post("/handle/{handle}/follow", response_model=FollowOut)
async def follow_user(
    handle: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    target = await _get_user_by_handle(session, handle)
    if not target:
        raise HTTPException(404, "Utilisateur introuvable.")
    if target.id == current.id:
        raise HTTPException(400, "Vous ne pouvez pas vous suivre vous-même.")

    # idempotent: si déjà suivi, ne rien recréer
    existing = (await session.execute(
        select(UserFollow).where(
            UserFollow.follower_user_id == current.id,
            UserFollow.followed_user_id == target.id,
        )
    )).scalars().first()

    if not existing:
        edge = UserFollow(follower_user_id=current.id, followed_user_id=target.id)
        session.add(edge)
        # analytics
        try:
            await emit_event(
                session,
                tenant_id=current.tenant_id,
                kind="follow",
                actor_user_id=current.id,
                value={"target_user_id": target.id},
            )
        except Exception:
            # on n'échoue pas la route si l'analytics plante
            pass

    followers_cnt, following_cnt = await _recompute_follow_counters(
        session, target_id=target.id, actor_id=current.id
    )
    await session.commit()

    return FollowOut(
        ok=True,
        target_user_id=target.id,
        following=True,
        followers_count=followers_cnt,
        following_count=following_cnt,
    )

@router.delete("/handle/{handle}/follow", response_model=FollowOut)
async def unfollow_user(
    handle: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    target = await _get_user_by_handle(session, handle)
    if not target:
        raise HTTPException(404, "Utilisateur introuvable.")
    if target.id == current.id:
        # idempotent: "ne pas suivre soi-même" équivaut déjà à unfollow
        followers_cnt, following_cnt = await _recompute_follow_counters(
            session, target_id=target.id, actor_id=current.id
        )
        await session.commit()
        return FollowOut(
            ok=True,
            target_user_id=target.id,
            following=False,
            followers_count=followers_cnt,
            following_count=following_cnt,
        )

    existing = (await session.execute(
        select(UserFollow).where(
            UserFollow.follower_user_id == current.id,
            UserFollow.followed_user_id == target.id,
        )
    )).scalars().first()

    if existing:
        await session.delete(existing)
        try:
            await emit_event(
                session,
                tenant_id=current.tenant_id,
                kind="unfollow",
                actor_user_id=current.id,
                value={"target_user_id": target.id},
            )
        except Exception:
            pass

    followers_cnt, following_cnt = await _recompute_follow_counters(
        session, target_id=target.id, actor_id=current.id
    )
    await session.commit()

    return FollowOut(
        ok=True,
        target_user_id=target.id,
        following=False,
        followers_count=followers_cnt,
        following_count=following_cnt,
    )
