# services/public_functions_by_slug.py
from __future__ import annotations

from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy.ext.asyncio import AsyncSession

from datetime import datetime
from sqlalchemy import select, and_, or_, func

import json

# --- Core / Models / Helpers --------------------------------------------------
from core import (
    get_session,
    dep_optional_jwt_user, dep_jwt_user,
    User, Function, FunctionVersion, FunctionMonetization,
    _normalize_visibility_db_to_api, _is_public,
    Run, FunctionRating, utcnow, emit_event
)

# Utilitaires S3 / Decimal importés du module de publish
from .publish_func import (
    s3_list_keys, _S3_BUCKET_PUBLIC, _slugify, D, _USD_TO_TOKENS
)

# ==============================================================================
# Schémas d'I/O
# ==============================================================================

class MonetizationOut(BaseModel):
    price_fixed_tokens: float | None = None
    price_per_second_tokens: float | None = None
    creator_share_pct: int | None = None
    platform_share_pct: int | None = None
    # Dynamic pricing fields
    pricing_mode: str | None = None  # "fixed" or "dynamic"
    pricing_summary: str | None = None  # e.g. "$0.01/row"
    pricing_description: str | None = None  # Detailed explanation
    pricing_code: str | None = None  # Python code for local price calculation

class VersionLiteOut(BaseModel):
    id: str
    version: str
    created_at: str
    entrypoint: str
    wm_path: Optional[str] = None
    manifest: Dict[str, Any] = Field(default_factory=dict)

class PublicFunctionOut(BaseModel):
    id: str
    namespace: str
    name: str
    created_at: str
    created_by: Optional[str] = None
    created_by_username: Optional[str] = None
    tenant_id: str
    visibility: str
    description: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)
    monetization: Optional[MonetizationOut] = None
    latest_version: Optional[VersionLiteOut] = None

# --- Updates (owner/admin only) ----------------------------------------------

class UpdateMetaIn(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    description: Optional[str] = Field(default=None, max_length=6000)
    tags: Optional[List[str]] = None  # remplace Function.keywords
    input_ui: Optional[Dict[str, "InputUiEntry"]] = None

    @field_validator("tags", mode="after")
    @classmethod
    def _v_tags(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return v
        out = []
        for t in v:
            t = (t or "").strip()
            if not t:
                continue
            out.append(t[:32])
        return out[:20]
    
# ---- Nouveau: shape côté backend aligné sur le front ----
class InputUiEntry(BaseModel):
    title: Optional[str] = Field(default=None, max_length=64)
    hint: Optional[str] = Field(default=None, max_length=200)
    placeholder: Optional[str] = Field(default=None, max_length=120)

    @model_validator(mode="after")
    def _trim_empty(self):
        # trim + convertit "" -> None pour éviter de stocker du vide
        for k in ("title", "hint", "placeholder"):
            v = getattr(self, k)
            if v is None:
                continue
            v2 = (v or "").strip()
            setattr(self, k, v2 or None)
        return self

class UpdateVisibilityIn(BaseModel):
    visibility: str = Field(pattern=r"^(public|private)$")

class UpdatePricingIn(BaseModel):
    # cible « nouvelle »
    price_fixed_tokens: Optional[float] = Field(default=None, ge=0)
    price_per_second_tokens: Optional[float] = Field(default=None, ge=0)
    creator_share_pct: Optional[int] = Field(default=None, ge=0, le=100)
    platform_share_pct: Optional[int] = Field(default=None, ge=0, le=100)

    # rétro-compat
    margin_per_sec: Optional[float] = Field(default=None, ge=0)
    fixed_fee: Optional[float] = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _normalize(self):
        # IMPORTANT : margin_per_sec et fixed_fee sont en DOLLARS
        # Conversion : 1$ = 1 000 000 000 micro-tokens (système interne)
        if self.price_per_second_tokens is None and self.margin_per_sec is not None:
            self.price_per_second_tokens = float(D(self.margin_per_sec) * _USD_TO_TOKENS)
        if self.price_fixed_tokens is None and self.fixed_fee is not None:
            self.price_fixed_tokens = float(D(self.fixed_fee) * _USD_TO_TOKENS)

        if self.creator_share_pct is None and self.platform_share_pct is None:
            self.creator_share_pct = 70
            self.platform_share_pct = 30
        elif self.creator_share_pct is None:
            self.creator_share_pct = max(0, 100 - int(self.platform_share_pct or 0))
        elif self.platform_share_pct is None:
            self.platform_share_pct = max(0, 100 - int(self.creator_share_pct or 0))

        if int(self.creator_share_pct or 0) + int(self.platform_share_pct or 0) != 100:
            raise ValueError("creator_share_pct + platform_share_pct doit faire 100.")
        return self

# ==============================================================================
# UI signature updates (owner/admin) — display-only metadata for inputs
# ==============================================================================

class InputUiMeta(BaseModel):
    name: str = Field(min_length=1, max_length=64, description="Technical input name to target")
    display_name: Optional[str] = Field(default=None, max_length=64, description="Optional UI label; empty to unset")
    hint: Optional[str] = Field(default=None, max_length=200, description="Optional helper text; empty to unset")

class UpdateInputsUIIn(BaseModel):
    """
    Patch display-only metadata on inputs of a function version's signature.
    Match inputs by their technical 'name'. If 'display_name' or 'hint' is an
    empty string, the field is removed.
    """
    inputs: List[InputUiMeta] = Field(default_factory=list)


# ==============================================================================
# Routers
#   - router_public  : endpoints de lecture (visibles si public ou même tenant)
#   - router_private : endpoints d'update (owner ou admin uniquement)
# ==============================================================================

router_public = APIRouter(prefix="/f_page", tags=["public-functions"])
router_private = APIRouter(prefix="/f_page", tags=["functions-update"])

# ==============================================================================
# Helpers
# ==============================================================================

async def _get_by_id(session: AsyncSession, function_id: str) -> Function:
    fid = (function_id or "").strip()
    if not fid:
        raise HTTPException(400, "function_id requis")
    f = await session.get(Function, fid)
    if not f:
        raise HTTPException(404, "Function not found")
    return f

async def _get_latest_version(session: AsyncSession, function_id: str) -> Optional[FunctionVersion]:
    stmt = (
        select(FunctionVersion)
        .where(FunctionVersion.function_id == function_id)
        .order_by(FunctionVersion.created_at.desc())
        .limit(1)
    )
    return (await session.execute(stmt)).scalars().first()

async def _get_by_slug(session: AsyncSession, namespace: str, name_or_slug: str) -> Function:
    """
    Résout une fonction par (namespace, name) en tolérant le 'slug' côté URL.
    - Match exact sur name
    - OU match sur _slugify(name) == param
    """
    ns = (namespace or "").strip()
    target = (name_or_slug or "").strip()
    if not ns or not target:
        raise HTTPException(400, "namespace et name sont requis")

    rows = (await session.execute(
        select(Function).where(Function.namespace == ns)
    )).scalars().all()
    # cherche d'abord match exact
    for f in rows:
        if f.name == target:
            return f
    # sinon match slugifié
    tgt_slug = _slugify(target)
    matches = [f for f in rows if _slugify(f.name) == tgt_slug]
    if not matches:
        raise HTTPException(404, "Function not found")
    if len(matches) > 1:
        # très rare: plusieurs noms différents mènent au même slug
        raise HTTPException(409, "Ambiguïté sur le slug: plusieurs fonctions correspondent")
    return matches[0]

def _ensure_can_view(f: Function, caller: Optional[User]):
    if _is_public(f):
        return
    if caller and caller.tenant_id == f.tenant_id:
        return
    raise HTTPException(403, "Not allowed")

def _ensure_owner_or_admin(f: Function, caller: User):
    if caller.is_admin and caller.tenant_id == f.tenant_id:
        return
    if f.created_by and caller.id == f.created_by:
        return
    raise HTTPException(403, "Owner or admin required")

def _fn_to_public_out(
    f: Function,
    latest: Optional[FunctionVersion],
    monet: Optional[FunctionMonetization],
    *,
    created_by_username: Optional[str] = None,
) -> PublicFunctionOut:
    mon = None
    if monet:
        mon = MonetizationOut(
            price_fixed_tokens=float(monet.price_fixed_tokens) if monet.price_fixed_tokens is not None else None,
            price_per_second_tokens=float(monet.price_per_second_tokens) if monet.price_per_second_tokens is not None else None,
            creator_share_pct=monet.creator_share_pct,
            platform_share_pct=monet.platform_share_pct,
            # Dynamic pricing fields
            pricing_mode=monet.pricing_mode or "fixed",
            pricing_summary=monet.pricing_summary,
            pricing_description=monet.pricing_description,
            pricing_code=monet.pricing_code,  # For local price calculation on frontend
        )
    lv = None
    if latest:
        # ⬇️ ICI: manifest public sanitisé
        safe_manifest = _build_public_manifest(f, latest=latest, monet=monet)
        lv = VersionLiteOut(
            id=latest.id,
            version=latest.version,
            created_at=latest.created_at.isoformat(),
            entrypoint=latest.entrypoint,
            wm_path=latest.wm_path,
            manifest=safe_manifest,
        )
    return PublicFunctionOut(
        id=f.id,
        namespace=f.namespace,
        name=f.name,
        created_at=f.created_at.isoformat(),
        created_by=f.created_by,
        created_by_username=created_by_username,
        tenant_id=f.tenant_id,
        visibility=_normalize_visibility_db_to_api(f.visibility),
        description=f.description,
        keywords=list(f.keywords or []),
        monetization=mon,
        latest_version=lv,
    )

async def _username_for(session: AsyncSession, user_id: Optional[str]) -> Optional[str]:
    if not user_id:
        return None
    return (await session.execute(
        select(User.username).where(User.id == user_id)
    )).scalar_one_or_none()

# ==============================================================================
# LECTURE (PUBLIC) — via ID
# ==============================================================================

@router_public.get("/{function_id}", response_model=PublicFunctionOut)
async def get_function_by_id(
    function_id: str,
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    f = await _get_by_id(session, function_id)
    _ensure_can_view(f, current)
    latest = await _get_latest_version(session, f.id)
    monet = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == f.id)
    )).scalars().first()

    creator_username = await _username_for(session, f.created_by)  # 👈 NEW
    return _fn_to_public_out(f, latest, monet, created_by_username=creator_username)  # 👈 NEW

@router_public.get("/{function_id}/versions", response_model=List[VersionLiteOut])
async def list_versions_by_id(
    function_id: str,
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    f = await _get_by_id(session, function_id)
    _ensure_can_view(f, current)
    vers = (await session.execute(
        select(FunctionVersion)
        .where(FunctionVersion.function_id == f.id)
        .order_by(FunctionVersion.created_at.desc())
    )).scalars().all()
    monet = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == f.id)
    )).scalars().first()
    out: List[VersionLiteOut] = []
    for v in vers:
        safe_manifest = _build_public_manifest(f, latest=v, monet=monet)
        out.append(VersionLiteOut(
            id=v.id,
            version=v.version,
            created_at=v.created_at.isoformat(),
            entrypoint=v.entrypoint,
            wm_path=v.wm_path,
            manifest=safe_manifest,
        ))
    return out

@router_public.get("/{function_id}/versions/{version}", response_model=VersionLiteOut)
async def get_version_by_id(
    function_id: str, version: str,
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    f = await _get_by_id(session, function_id)
    _ensure_can_view(f, current)
    v = (await session.execute(
        select(FunctionVersion)
        .where(FunctionVersion.function_id == f.id, FunctionVersion.version == version)
        .limit(1)
    )).scalars().first()
    if not v:
        raise HTTPException(404, "Version not found")
    monet = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == f.id)
    )).scalars().first()
    safe_manifest = _build_public_manifest(f, latest=v, monet=monet)
    return VersionLiteOut(
        id=v.id,
        version=v.version,
        created_at=v.created_at.isoformat(),
        entrypoint=v.entrypoint,
        wm_path=v.wm_path,
        manifest=safe_manifest,
    )

@router_public.get("/{function_id}/files")
async def list_bundle_files_by_id(
    function_id: str,
    version: Optional[str] = Query(None, description="Version cible ; sinon dernière"),
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Liste les fichiers stockés pour la version (storage.kind == 's3').
    Retourne les chemins *relatifs* (sécurité).
    """
    f = await _get_by_id(session, function_id)
    _ensure_can_view(f, current)

    if version:
        v = (await session.execute(
            select(FunctionVersion).where(FunctionVersion.function_id == f.id, FunctionVersion.version == version)
        )).scalars().first()
    else:
        v = await _get_latest_version(session, f.id)

    if not v:
        raise HTTPException(404, "Version not found")

    st = (v.manifest or {}).get("storage") or {}
    if (st.get("kind") != "s3") or not st.get("bucket") or not st.get("prefix"):
        raise HTTPException(400, "Cette version n'utilise pas un stockage S3 listable.")

    bucket = st["bucket"]
    prefix = st["prefix"]
    if bucket != _S3_BUCKET_PUBLIC:
        # On ne liste que le bucket public via cet endpoint
        raise HTTPException(403, "Listing non autorisé sur ce bucket.")

    keys = await s3_list_keys(bucket, prefix)
    rel = [k[len(prefix):] for k in keys if len(k) > len(prefix)]
    return {"bucket": bucket, "prefix": prefix, "files": rel}

# ==============================================================================
# LECTURE (PUBLIC) — via SLUG (namespace + name ou slug)
# ==============================================================================

@router_public.get("/by-slug/{namespace}/{name}", response_model=PublicFunctionOut)
async def get_function_by_slug(
    namespace: str,
    name: str,
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    f = await _get_by_slug(session, namespace, name)
    _ensure_can_view(f, current)
    latest = await _get_latest_version(session, f.id)
    monet = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == f.id)
    )).scalars().first()
    creator_username = await _username_for(session, f.created_by)
    return _fn_to_public_out(f, latest, monet, created_by_username=creator_username)


# ==============================================================================
# MISE À JOUR (OWNER / ADMIN) — via ID
# ==============================================================================

@router_private.patch("/{function_id}", response_model=PublicFunctionOut)
async def update_meta_by_id(
    function_id: str,
    payload: UpdateMetaIn,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    f = await _get_by_id(session, function_id)
    _ensure_owner_or_admin(f, current)

    changed = False
    ui_changed = False
    if payload.description is not None:
        f.description = (payload.description or "").strip() or None
        changed = True
    if payload.tags is not None:
        f.keywords = list(payload.tags or [])
        changed = True
    if payload.name is not None:
        new_name = (payload.name or "").strip()
        if new_name != f.name:
            # Unicité par namespace+name, sans slugifier
            exists = (await session.execute(
                select(Function.id).where(
                    Function.namespace == f.namespace,
                    Function.name == new_name,
                    Function.id != f.id
                )
            )).scalars().first()
            if exists:
                raise HTTPException(409, "Une fonction avec ce nom existe déjà dans ce namespace.")
            f.name = new_name
            changed = True

    # --- NEW: patch meta.input_ui sur la dernière version ---
    if payload.input_ui is not None:
        latest = await _get_latest_version(session, f.id)
        if not latest:
            raise HTTPException(status_code=400, detail="No version to patch input_ui on.")

        manifest = dict(latest.manifest or {})
        meta = dict((manifest.get("meta") or {}))
        cur_ui = dict((meta.get("input_ui") or {}))

        def _clean_map(d: dict) -> dict:
            out = {}
            for k, v in (d or {}).items():
                if not isinstance(v, dict):
                    continue
                rec = {}
                for kk in ("title", "hint", "placeholder"):
                    vv = v.get(kk)
                    if vv is None:
                        continue
                    s = str(vv).strip()
                    if s:
                        # petits plafonds pour éviter les abus
                        rec[kk] = s[:64] if kk == "title" else s[:200 if kk == "hint" else 120]
                if rec:
                    out[str(k)[:64]] = rec
            return out

        # supporte BaseModel (Pydantic) ou dict natif
        patch_ui = _clean_map({k: (v.model_dump() if hasattr(v, "model_dump") else v)
                               for k, v in (payload.input_ui or {}).items()})

        merged = {**cur_ui}
        for key in set(cur_ui.keys()).union(patch_ui.keys()):
            if key not in patch_ui:
                continue  # inchangé
            rec = patch_ui.get(key) or {}
            if not rec:
                merged.pop(key, None)     # suppression si vide
            else:
                merged[key] = rec         # remplacement

        if merged:
            meta["input_ui"] = merged
        else:
            meta.pop("input_ui", None)
        manifest["meta"] = meta
        latest.manifest = manifest
        session.add(latest)
        ui_changed = True

    if changed or ui_changed:
        await session.commit()

    latest = await _get_latest_version(session, f.id)
    monet = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == f.id)
    )).scalars().first()

    creator_username = await _username_for(session, f.created_by)  # 👈 NEW
    return _fn_to_public_out(f, latest, monet, created_by_username=creator_username)  # 👈 NEW

@router_private.patch("/{function_id}/visibility", response_model=PublicFunctionOut)
async def update_visibility_by_id(
    function_id: str,
    payload: UpdateVisibilityIn,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    f = await _get_by_id(session, function_id)
    _ensure_owner_or_admin(f, current)

    # mapping API -> DB
    vis_db = "monetized" if payload.visibility == "public" else "private"
    f.visibility = vis_db
    await session.commit()

    latest = await _get_latest_version(session, f.id)
    monet = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == f.id)
    )).scalars().first()

    creator_username = await _username_for(session, f.created_by)  # 👈 NEW
    return _fn_to_public_out(f, latest, monet, created_by_username=creator_username)  # 👈 NEW

@router_private.patch("/{function_id}/pricing", response_model=PublicFunctionOut)
async def update_pricing_by_id(
    function_id: str,
    payload: UpdatePricingIn,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    f = await _get_by_id(session, function_id)
    _ensure_owner_or_admin(f, current)

    fm = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == f.id)
    )).scalars().first()

    # Création si manquant
    if not fm:
        fm = FunctionMonetization(
            function_id=f.id,
            price_fixed_tokens=D(payload.price_fixed_tokens or 0),
            price_per_second_tokens=D(payload.price_per_second_tokens or 0),
            creator_share_pct=int(payload.creator_share_pct or 70),
            platform_share_pct=int(payload.platform_share_pct or 30),
        )
        session.add(fm)
    else:
        if payload.price_fixed_tokens is not None:
            fm.price_fixed_tokens = D(payload.price_fixed_tokens)
        if payload.price_per_second_tokens is not None:
            fm.price_per_second_tokens = D(payload.price_per_second_tokens)
        if payload.creator_share_pct is not None:
            fm.creator_share_pct = int(payload.creator_share_pct)
        if payload.platform_share_pct is not None:
            fm.platform_share_pct = int(payload.platform_share_pct)

        # invariant 100%
        if int(fm.creator_share_pct or 0) + int(fm.platform_share_pct or 0) != 100:
            raise HTTPException(400, "creator_share_pct + platform_share_pct doit faire 100.")

    await session.commit()

    latest = await _get_latest_version(session, f.id)

    creator_username = await _username_for(session, f.created_by)  # 👈 NEW
    return _fn_to_public_out(f, latest, fm, created_by_username=creator_username)  # 👈 NEW

@router_private.patch("/{function_id}/signature/ui", response_model=VersionLiteOut)
async def update_inputs_ui_by_id(
    function_id: str,
    payload: UpdateInputsUIIn,
    version: Optional[str] = Query(
        None, description="If provided, update this version; otherwise updates the latest."
    ),
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Met à jour **uniquement** les méta UI des inputs (display_name / hint).
    - N'affecte pas le nom technique ni les types : purement front/UX.
    - Édite la version demandée via ?version=..., sinon la dernière.
    - Idempotent : unset si chaîne vide.
    """
    f = await _get_by_id(session, function_id)
    _ensure_owner_or_admin(f, current)

    # Cible version (spécifique ou dernière)
    if version:
        v = (await session.execute(
            select(FunctionVersion).where(
                FunctionVersion.function_id == f.id,
                FunctionVersion.version == version
            ).limit(1)
        )).scalars().first()
        if not v:
            raise HTTPException(404, "Version not found")
    else:
        v = await _get_latest_version(session, f.id)
        if not v:
            raise HTTPException(404, "No version to update")

    m = dict(v.manifest or {})

    # Localiser la signature (top-level 'signature' prioritaire, sinon runtime.signature)
    sig_ref: Optional[dict] = None
    if isinstance(m.get("signature"), dict):
        sig_ref = m["signature"]
    elif isinstance((m.get("runtime") or {}).get("signature"), dict):
        # ensure runtime exists
        if "runtime" not in m or not isinstance(m["runtime"], dict):
            m["runtime"] = {}
        sig_ref = m["runtime"]["signature"]
    if not sig_ref or not isinstance(sig_ref.get("inputs"), list):
        raise HTTPException(400, "Aucune signature d'inputs trouvée sur cette version.")

    # Index par nom technique
    idx: Dict[str, dict] = {}
    for it in sig_ref.get("inputs", []):
        if isinstance(it, dict) and "name" in it:
            idx[str(it["name"])] = it

    # Appliquer patch UI
    for upd in payload.inputs:
        if upd.name not in idx:
            raise HTTPException(400, f"Input inconnu: {upd.name}")
        row = idx[upd.name]
        # display_name
        if upd.display_name is not None:
            dn = (upd.display_name or "").strip()
            if dn:
                row["display_name"] = dn[:64]
            else:
                row.pop("display_name", None)
        # hint
        if upd.hint is not None:
            h = (upd.hint or "").strip()
            if h:
                row["hint"] = h[:200]
            else:
                row.pop("hint", None)

    # Persister
    v.manifest = m
    await session.flush()
    await session.commit()

    # Retourne la version mise à jour (manifest brut côté owner)
    return VersionLiteOut(
        id=v.id,
        version=v.version,
        created_at=v.created_at.isoformat(),
        entrypoint=v.entrypoint,
        wm_path=v.wm_path,
        manifest=v.manifest or {},
    )

@router_private.post("/{function_id}/visibility/unlisted", response_model=PublicFunctionOut)
async def set_visibility_unlisted_by_id(
    function_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Passe la fonction en 'unlisted' (non répertoriée).
    - Accès: owner OU admin (même tenant)
    - Effet: f.visibility = 'unlisted'
    - Retour: PublicFunctionOut (comme les autres endpoints)
    """
    # Récupération + autorisations
    f = await _get_by_id(session, function_id)
    _ensure_owner_or_admin(f, current)

    # Application
    if (f.visibility or "").lower() != "unlisted":
        f.visibility = "unlisted"
        await session.commit()  # commit uniquement si un changement est nécessaire

    # Construction de la réponse
    latest = await _get_latest_version(session, f.id)
    monet = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == f.id)
    )).scalars().first()

    creator_username = await _username_for(session, f.created_by)
    return _fn_to_public_out(f, latest, monet, created_by_username=creator_username)

# -------------------- LES ROUTES POUR LES REVIEWS ----------------

class ReviewCreateIn(BaseModel):
    rating: float = Field(ge=0.5, le=5, description="Nombre d'étoiles (0.5..5, par pas de 0.5)")
    comment: str | None = Field(default=None, max_length=600, description="Commentaire optionnel (<=600)")

    @field_validator("comment", mode="after")
    @classmethod
    def _v_comment(cls, v: str | None) -> str | None:
        if v is None:
            return None
        t = (v or "").strip()
        return t or None

class ReviewOut(BaseModel):
    id: str
    function_id: str
    function_version_id: str | None = None
    user_id: str
    username: str | None = None 
    rating: float
    comment: str | None = None
    created_at: str

class ReviewsListOut(BaseModel):
    items: List[ReviewOut]
    total_count: int
    next_cursor: str | None = None

# --- AJOUTER : petits helpers -------------------------------------------------

async def _user_has_run_on_function(
    session: AsyncSession, *, user_id: str, function_id: str
) -> bool:
    q = (
        select(Run.id)
        .where(Run.user_id == user_id, Run.function_id == function_id)
        .limit(1)
    )
    return (await session.execute(q)).scalars().first() is not None

async def _get_my_review_row_for_function(
    session: AsyncSession, *, tenant_id: str, user_id: str, function_id: str
) -> FunctionRating | None:
    """
    Politique: un seul avis par user et par fonction (peu importe la version).
    On recherche n'importe quel avis existant pour (user,function).
    """
    q = (
        select(FunctionRating)
        .where(
            FunctionRating.tenant_id == tenant_id,
            FunctionRating.user_id == user_id,
            FunctionRating.function_id == function_id,
        )
        .order_by(FunctionRating.created_at.desc())
        .limit(1)
    )
    return (await session.execute(q)).scalars().first()

def _row_to_review_out(
    r: FunctionRating,
    *,
    user_username: str | None = None     # 👈 NEW
) -> ReviewOut:
    val = round(float(r.rating or 0) * 2) / 2
    return ReviewOut(
        id=r.id,
        function_id=r.function_id,
        function_version_id=r.function_version_id,
        user_id=r.user_id,
        username=user_username,           # 👈 NEW
        rating=val,
        comment=r.comment or None,
        created_at=(r.created_at or utcnow()).isoformat(),
    )

def _encode_cursor(dt: datetime, review_id: str) -> str:
    return f"{dt.isoformat()}|{review_id}"

def _decode_cursor(cur: str) -> tuple[datetime | None, str | None]:
    try:
        ts, rid = cur.split("|", 1)
        return datetime.fromisoformat(ts), rid
    except Exception:
        return None, None

# --- AJOUTER : ROUTES (sur router_public pour garder le prefix /f/...) --------

@router_public.post("/{function_id}/reviews", response_model=ReviewOut, status_code=201)
async def create_review_for_function(
    function_id: str,
    payload: ReviewCreateIn,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Crée un avis (note obligatoire, commentaire optionnel) pour une fonction.
    Condition: l'utilisateur doit avoir au moins 1 run sur cette fonction.
    Politique: un seul avis par (user,function). Erreur 409 si déjà présent.
    """
    f = await _get_by_id(session, function_id)
    # Visibilité: si non public, seule la même tenant peut voir / interagir
    _ensure_can_view(f, current)

    # 🚫 Le propriétaire ne peut pas noter/commenter sa propre fonction
    if f.created_by and current.id == f.created_by:
        raise HTTPException(403, "Le propriétaire ne peut pas noter/commenter sa propre fonction.")

    # Eligibilité: au moins un run de ce user sur cette fonction (peu importe le statut)
    if not await _user_has_run_on_function(session, user_id=current.id, function_id=f.id):
        raise HTTPException(403, "Vous devez avoir exécuté cette fonction au moins une fois pour laisser un avis.")

    # Unicité applicative par (user,function)
    existing = await _get_my_review_row_for_function(
        session, tenant_id=f.tenant_id, user_id=current.id, function_id=f.id
    )
    if existing:
        raise HTTPException(409, "Un avis existe déjà pour cette fonction. Utilisez la route de mise à jour.")

    # On attache la dernière version si disponible (facultatif, pour contexte)
    latest = await _get_latest_version(session, f.id)

    step = round(float(payload.rating) * 2) / 2
    r = FunctionRating(
        tenant_id=f.tenant_id,           # avis rattaché au tenant de la fonction
        user_id=current.id,
        function_id=f.id,
        function_version_id=latest.id if latest else None,
        rating=D(step),
        comment=payload.comment or None,
    )
    session.add(r)
    await session.flush()

    # Analytics (on ne compte QUE la création, pas les updates pour éviter le double comptage)
    try:
        await emit_event(
            session,
            tenant_id=f.tenant_id,
            kind="rate",
            actor_user_id=current.id,
            function_id=f.id,
            function_version_id=latest.id if latest else None,
            value={"rating": step},
        )
    except Exception:
        # on évite de faire échouer la route pour de l'analytics
        pass

    await session.commit()
    uname = await _username_for(session, current.id)
    return _row_to_review_out(r, user_username=uname)


@router_public.patch("/{function_id}/reviews/me", response_model=ReviewOut)
async def update_my_review_for_function(
    function_id: str,
    payload: ReviewCreateIn,  # rating toujours obligatoire, commentaire optionnel
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Met à jour l'avis de l'utilisateur courant pour cette fonction.
    La note est toujours obligatoire, le commentaire reste optionnel.
    """
    f = await _get_by_id(session, function_id)
    _ensure_can_view(f, current)

    # 🚫 Même règle côté update (au cas où un avis existerait déjà)
    if f.created_by and current.id == f.created_by:
        raise HTTPException(403, "Le propriétaire ne peut pas modifier un avis sur sa propre fonction.")

    # On retrouve "mon" avis (peu importe la version attachée précédemment)
    existing = await _get_my_review_row_for_function(
        session, tenant_id=f.tenant_id, user_id=current.id, function_id=f.id
    )
    if not existing:
        raise HTTPException(404, "Aucun avis trouvé pour cette fonction. Créez d'abord un avis.")

    # Update des champs
    step = round(float(payload.rating) * 2) / 2
    existing.rating = D(step)
    existing.comment = payload.comment or None
    # (Optionnel) on pourrait ré-attacher la dernière version si besoin:
    # latest = await _get_latest_version(session, f.id)
    # existing.function_version_id = latest.id if latest else existing.function_version_id

    await session.commit()
    uname = await _username_for(session, current.id)
    return _row_to_review_out(existing, user_username=uname)

@router_public.get("/{function_id}/reviews", response_model=ReviewsListOut)
async def list_reviews_for_function(
    function_id: str,
    limit: int = Query(10, ge=1, le=100),
    cursor: str | None = Query(None),
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    f = await _get_by_id(session, function_id)
    _ensure_can_view(f, current)

    # Pagination par curseur (created_at DESC, id DESC)
    cur_dt, cur_id = _decode_cursor(cursor) if cursor else (None, None)
    cond = [FunctionRating.function_id == f.id, FunctionRating.tenant_id == f.tenant_id]
    if cur_dt and cur_id:
        cond.append(
            or_(
                FunctionRating.created_at < cur_dt,
                and_(
                    FunctionRating.created_at == cur_dt,
                    FunctionRating.id < cur_id,
                ),
            )
        )

    q = (
        select(FunctionRating)
        .where(*cond)
        .order_by(FunctionRating.created_at.desc(), FunctionRating.id.desc())
        .limit(limit + 1)  # +1 pour savoir s’il y a une page suivante
    )
    rows = (await session.execute(q)).scalars().all()

    # Total (pour l’info — coût OK car indexé par function_id)
    total_q = select(func.count()).where(
        FunctionRating.function_id == f.id,
        FunctionRating.tenant_id == f.tenant_id,
    )
    total_count = int((await session.execute(total_q)).scalar() or 0)

    # usernames en batch
    uids = list({r.user_id for r in rows})
    uname_map = {}
    if uids:
        pairs = (await session.execute(
            select(User.id, User.username).where(User.id.in_(uids))
        )).all()
        uname_map = {uid: uname for uid, uname in pairs}

    # Items + next_cursor
    page = rows[:limit]
    items = [
        _row_to_review_out(r, user_username=uname_map.get(r.user_id))
        for r in page
    ]
    next_cursor = None
    if len(rows) > limit:
        last = page[-1]
        next_cursor = _encode_cursor(last.created_at or utcnow(), last.id)

    return ReviewsListOut(items=items, total_count=total_count, next_cursor=next_cursor)

@router_public.delete("/{function_id}/reviews/{review_id}", status_code=204)
async def delete_my_review_for_function(
    function_id: str,
    review_id: str,
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    f = await _get_by_id(session, function_id)
    _ensure_can_view(f, current)

    r = await session.get(FunctionRating, review_id)
    if not r or r.function_id != f.id or r.tenant_id != f.tenant_id:
        raise HTTPException(404, "Review not found")

    # Politique simple : l’auteur peut supprimer son avis
    # (option : autoriser admin/owner à modérer si besoin)
    if r.user_id != current.id and not current.is_admin:
        raise HTTPException(403, "You can only delete your own review.")

    await session.delete(r)
    await session.commit()
    return



def _prune_none(x: Any) -> Any:
    """Nettoie récursivement les None/{} et listes vides."""
    if isinstance(x, dict):
        out = {}
        for k, v in x.items():
            pv = _prune_none(v)
            if pv in (None, {}, []):
                continue
            out[k] = pv
        return out
    if isinstance(x, list):
        out = [_prune_none(v) for v in x]
        return [v for v in out if v not in (None, {}, [])]
    return x

def _build_public_manifest(
    f: Function,
    *,
    latest: Optional[FunctionVersion],
    monet: Optional[FunctionMonetization] = None,
) -> Dict[str, Any]:
    """
    Manifest PUBLIC sanitisé pour le front :
    - ❌ pas de schema_version
    - ❌ pas de artifacts
    - ❌ pas de links
    - ❌ pas de creator_share_pct / platform_share_pct
    - ✅ garde function/version/runtime/pricing (prix seulement)
    """
    m = (latest.manifest or {}) if (latest and latest.manifest) else {}
    storage = m.get("storage") or {}

    # runtime logique (pas de détails S3)
    entrypoint = (
        storage.get("entrypoint")
        or m.get("entrypoint")
        or (latest.entrypoint if latest else None)
    )
    language = m.get("language") or "python"
    requires_python = m.get("requires_python") or m.get("python")
    # ✅ Compat: accepter signature au top-level OU dans runtime.signature
    signature = (
        (m.get("signature"))
        or ((m.get("runtime") or {}).get("signature"))
    )
    # 🆕 Configuration des fields pour les inputs dynamiques
    fields_config = m.get("fields_config")

    # --- UI enrichissement (display-only): expose 'label' et 'hint' propres
    def _with_ui_defaults(sig: Any) -> Any:
        if not isinstance(sig, dict):
            return sig
        inputs = []
        for it in (sig.get("inputs") or []):
            if not isinstance(it, dict):
                continue
            # copie superficielle pour ne pas muter l'original
            item = dict(it)
            name = str(item.get("name", "")).strip()
            display = str(item.get("display_name") or "").strip() or name
            # Injecte un alias 'label' pour le front si différent
            if display and display != name:
                item["label"] = display
            # Nettoie hint vide
            if "hint" in item and (item.get("hint") in (None, "", "null")):
                item.pop("hint", None)
            inputs.append(item)
        out_sig = dict(sig)
        out_sig["inputs"] = inputs
        return out_sig

    signature = _with_ui_defaults(signature)

    # --- NEW: expose (sanitisé) meta.input_ui au front public ---
    raw_ui = ((m.get("meta") or {}).get("input_ui")) or None
    def _clean_ui_map(d: dict) -> dict:
        out = {}
        for k, rec in (d or {}).items():
            if not isinstance(rec, dict):
                continue
            entry = {}
            title = str(rec.get("title") or "").strip()
            hint = str(rec.get("hint") or "").strip()
            placeholder = str(rec.get("placeholder") or "").strip()
            if title:
                entry["title"] = title[:64]
            if hint:
                entry["hint"] = hint[:200]
            if placeholder:
                entry["placeholder"] = placeholder[:120]
            if entry:
                out[str(k)[:64]] = entry
        return out
    ui_map = _clean_ui_map(raw_ui)
    ui_block = {"input_ui": ui_map} if ui_map else None

    # pricing – prix + dynamic pricing info (avec le code pour calcul local)
    pricing = None
    if monet:
        pricing = {}
        if monet.price_fixed_tokens is not None:
            pricing["price_fixed_tokens"] = float(monet.price_fixed_tokens)
        if monet.price_per_second_tokens is not None:
            pricing["price_per_second_tokens"] = float(monet.price_per_second_tokens)
        # Dynamic pricing fields (exposed for frontend display)
        pricing["pricing_mode"] = monet.pricing_mode or "fixed"
        if monet.pricing_summary:
            pricing["pricing_summary"] = monet.pricing_summary
        if monet.pricing_description:
            pricing["pricing_description"] = monet.pricing_description
        # Expose pricing_code for local calculation on frontend
        if monet.pricing_code:
            pricing["pricing_code"] = monet.pricing_code

    public_manifest: Dict[str, Any] = {
        "function": {
            "id": f.id,
            "name": f.name,
            "description": f.description,
            "keywords": list(f.keywords or []),
            "visibility": _normalize_visibility_db_to_api(f.visibility),
        },
        "version": {
            "id": latest.id if latest else None,
            "created_at": latest.created_at.isoformat() if (latest and latest.created_at) else None,
        },
        "signature": signature,
        "fields_config": fields_config,  # 🆕 Configuration des fields pour inputs dynamiques
        "runtime": {
            "language": language,
            "requires_python": requires_python,
            "signature": signature,
        },
        "pricing": pricing,
        "ui": ui_block,
    }

    print("[DEBUG][public_functions_by_slug] returning manifest:", json.dumps(_prune_none(public_manifest), ensure_ascii=False, sort_keys=True))

    return _prune_none(public_manifest)


# ==============================================================================
# DYNAMIC PRICING: Calculate price based on inputs
# ==============================================================================

class CalculatePriceIn(BaseModel):
    """Input schema for dynamic price calculation."""
    inputs: Dict[str, Any] = Field(default_factory=dict, description="Function inputs for price calculation")

class CalculatePriceOut(BaseModel):
    """Output schema for dynamic price calculation."""
    price_usd: float = Field(description="Calculated price in USD")
    price_tokens: int = Field(description="Calculated price in tokens")
    pricing_mode: str = Field(description="Pricing mode: 'fixed' or 'dynamic'")
    pricing_summary: Optional[str] = Field(default=None, description="Price summary (e.g. '$0.01/row')")
    pricing_description: Optional[str] = Field(default=None, description="Pricing explanation")
    success: bool = Field(description="Whether calculation succeeded")
    error: Optional[str] = Field(default=None, description="Error message if calculation failed")


@router_public.post("/{function_id}/calculate-price", response_model=CalculatePriceOut)
async def calculate_price_for_function(
    function_id: str,
    payload: CalculatePriceIn,
    current: Optional[User] = Depends(dep_optional_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Calculate the price for running a function with the given inputs.

    For fixed pricing: returns the fixed + variable costs.
    For dynamic pricing: executes the pricing script with the provided inputs.

    This endpoint does NOT charge the user - it only calculates the expected price.
    """
    from services.dynamic_pricing import calculate_dynamic_price

    f = await _get_by_id(session, function_id)
    _ensure_can_view(f, current)

    monet = (await session.execute(
        select(FunctionMonetization).where(FunctionMonetization.function_id == f.id)
    )).scalars().first()

    if not monet:
        # No monetization configured - free function
        return CalculatePriceOut(
            price_usd=0.0,
            price_tokens=0,
            pricing_mode="fixed",
            pricing_summary=None,
            pricing_description=None,
            success=True,
            error=None,
        )

    pricing_mode = monet.pricing_mode or "fixed"

    if pricing_mode == "dynamic" and monet.pricing_code:
        # Dynamic pricing: execute pricing script
        print(f"[DEBUG][calculate-price] Received inputs: {json.dumps(payload.inputs, default=str, ensure_ascii=False)}", flush=True)
        print(f"[DEBUG][calculate-price] Pricing code (first 200 chars): {(monet.pricing_code or '')[:200]}", flush=True)
        result = await calculate_dynamic_price(
            pricing_code=monet.pricing_code,
            inputs=payload.inputs,
            pricing_description=monet.pricing_description,
        )
        print(f"[DEBUG][calculate-price] Result: {result}", flush=True)
        return CalculatePriceOut(
            price_usd=result["price_usd"],
            price_tokens=result["price_tokens"],
            pricing_mode="dynamic",
            pricing_summary=monet.pricing_summary,
            pricing_description=monet.pricing_description,
            success=result["success"],
            error=result.get("error"),
        )
    else:
        # Fixed pricing: calculate from fixed + per-second costs
        # Note: For pre-execution price estimation, we only use fixed cost
        # Variable (per-second) cost is determined after execution
        fixed_tokens = float(monet.price_fixed_tokens or 0)
        # Convert tokens to USD (1$ = 1,000,000 tokens)
        price_usd = fixed_tokens / 1_000_000

        return CalculatePriceOut(
            price_usd=price_usd,
            price_tokens=int(fixed_tokens),
            pricing_mode="fixed",
            pricing_summary=monet.pricing_summary,
            pricing_description=monet.pricing_description,
            success=True,
            error=None,
        )


# ==============================================================================
# Export attendu par main.py
# ==============================================================================

# main.py fait:
#   from services.public_functions_by_slug import router as router_public
#   try: from services.public_functions_by_slug import router_private
#   except: router_private = router_public
router = router_public




