# services/admin/ghost_accounts.py
"""
Gestion des comptes fantômes (ghost accounts) pour créer de la vie sur la plateforme.
Endpoints strictement réservés aux admins.
"""
from __future__ import annotations

import os
import random
import secrets
import string
import httpx
import json
from datetime import timedelta
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, Query, HTTPException, Body
from sqlalchemy import select, func, and_, or_, delete
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel, EmailStr, Field

from core import (
    get_session, utcnow, dep_admin,
    User, UserProfile, Tenant,
)
from core.models.ghost import (
    GhostAccountMeta,
    GhostAutomation,
    GhostAutomationLog,
)
from core.security import hash_password

# OpenAI API key
_OPENAI_API_KEY = os.getenv("OPEN_AI_API")

router = APIRouter(
    prefix="/ghost-accounts",
    tags=["admin:ghost-accounts"],
)


# ============================================================================
# Helpers
# ============================================================================

# Prénoms réalistes pour génération naturelle
FIRST_NAMES = [
    "alex", "jordan", "taylor", "morgan", "casey", "riley", "jamie", "drew",
    "sam", "charlie", "max", "leo", "emma", "lucas", "noah", "mia", "liam",
    "olivia", "ethan", "ava", "mason", "sophia", "logan", "isabella", "james",
    "amelia", "benjamin", "harper", "elijah", "evelyn", "william", "abigail",
    "oliver", "emily", "jack", "ella", "henry", "scarlett", "theo", "grace",
    "daniel", "chloe", "matthew", "victoria", "david", "lily", "joseph", "zoey",
    "thomas", "penelope", "anthony", "layla", "mark", "riley", "paul", "nora",
    "steven", "camila", "kevin", "aurora", "brian", "savannah", "eric", "audrey",
    "adam", "claire", "jason", "skylar", "ryan", "bella", "gary", "lucy",
    "nick", "anna", "chris", "leah", "mike", "natalie", "tim", "hannah",
    "pierre", "marie", "jean", "sophie", "marc", "julie", "louis", "camille",
    "hugo", "lea", "lucas", "chloe", "nathan", "emma", "theo", "manon",
    "tom", "clara", "raphael", "sarah", "antoine", "laura", "maxime", "alice",
]

LAST_NAME_SUFFIXES = [
    "dev", "tech", "code", "build", "labs", "works", "studio", "hq",
    "io", "app", "sys", "net", "pro", "hub", "cloud", "data",
    "ai", "ml", "js", "py", "eng", "sw", "api", "web",
]


def _generate_username_from_name(name: Optional[str] = None) -> str:
    """Génère un username naturel basé sur un nom ou aléatoire."""
    if name:
        # Nettoie le nom: enlève accents, espaces -> underscore
        import unicodedata
        clean = unicodedata.normalize('NFKD', name.lower())
        clean = clean.encode('ascii', 'ignore').decode('ascii')
        clean = ''.join(c if c.isalnum() else '_' for c in clean)
        clean = '_'.join(filter(None, clean.split('_')))  # Remove multiple underscores
        if clean:
            suffix = ''.join(random.choices(string.digits, k=random.randint(2, 4)))
            return f"{clean}_{suffix}"

    # Sinon génère un username style "prénom_suffixe" ou "prénom_chiffres"
    first = random.choice(FIRST_NAMES)

    if random.random() < 0.3:  # 30% chance d'avoir un suffixe tech
        suffix = random.choice(LAST_NAME_SUFFIXES)
    else:
        suffix = ''.join(random.choices(string.digits, k=random.randint(2, 4)))

    return f"{first}_{suffix}"


def _generate_persona_name() -> str:
    """Génère un nom de persona réaliste."""
    first = random.choice(FIRST_NAMES).capitalize()
    # Parfois juste le prénom, parfois avec une initiale
    if random.random() < 0.4:
        return first
    else:
        initial = random.choice(string.ascii_uppercase)
        return f"{first} {initial}."


def _generate_email(username: str, domain: str = "users.functory.io") -> str:
    """Génère un email basé sur le username."""
    # Utilise le username comme base pour l'email (plus naturel)
    suffix = secrets.token_hex(4)
    return f"{username}.{suffix}@{domain}"


def _generate_password() -> str:
    """Génère un mot de passe sécurisé."""
    return secrets.token_urlsafe(16)


def _ghost_to_dict(user: User, meta: Optional[GhostAccountMeta] = None) -> Dict[str, Any]:
    """Convertit un compte fantôme en dictionnaire."""
    result = {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "is_active": user.is_active,
        "is_ghost": user.is_ghost,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }
    if meta:
        result["meta"] = {
            "persona_name": meta.persona_name,
            "persona_bio": meta.persona_bio,
            "persona_avatar_url": meta.persona_avatar_url,
            "automation_enabled": meta.automation_enabled,
            "enabled_actions": meta.enabled_actions,
            "max_actions_per_day": meta.max_actions_per_day,
            "actions_today": meta.actions_today,
            "total_actions_performed": meta.total_actions_performed,
            "last_action_at": meta.last_action_at.isoformat() if meta.last_action_at else None,
            "extra_config": meta.extra_config,
        }
    return result


def _automation_to_dict(auto: GhostAutomation) -> Dict[str, Any]:
    """Convertit une automatisation en dictionnaire."""
    return {
        "id": auto.id,
        "action_type": auto.action_type,
        "name": auto.name,
        "description": auto.description,
        "config": auto.config,
        "is_active": auto.is_active,
        "frequency_minutes": auto.frequency_minutes,
        "ghost_count": auto.ghost_count,
        "randomize_delay_minutes": auto.randomize_delay_minutes,
        "next_run_at": auto.next_run_at.isoformat() if auto.next_run_at else None,
        "last_run_at": auto.last_run_at.isoformat() if auto.last_run_at else None,
        "total_runs": auto.total_runs,
        "successful_runs": auto.successful_runs,
        "failed_runs": auto.failed_runs,
        "created_at": auto.created_at.isoformat() if auto.created_at else None,
    }


def _log_to_dict(log: GhostAutomationLog) -> Dict[str, Any]:
    """Convertit un log en dictionnaire."""
    return {
        "id": log.id,
        "ghost_user_id": log.ghost_user_id,
        "automation_id": log.automation_id,
        "action_type": log.action_type,
        "action_details": log.action_details,
        "status": log.status,
        "error_message": log.error_message,
        "created_at": log.created_at.isoformat() if log.created_at else None,
    }


# ============================================================================
# Pydantic Models
# ============================================================================

class CreateGhostAccountIn(BaseModel):
    """Payload pour créer un compte fantôme."""
    email: Optional[EmailStr] = Field(None, description="Email (généré si non fourni)")
    username: Optional[str] = Field(None, description="Username (généré si non fourni)")
    password: Optional[str] = Field(None, description="Password (généré si non fourni)")
    persona_name: Optional[str] = Field(None, description="Nom d'affichage du persona")
    persona_bio: Optional[str] = Field(None, description="Bio du persona")
    persona_avatar_url: Optional[str] = Field(None, description="URL de l'avatar")
    enabled_actions: Optional[List[str]] = Field(default_factory=list, description="Actions activées")
    max_actions_per_day: int = Field(10, ge=1, le=100, description="Max actions par jour")


class BulkCreateGhostAccountsIn(BaseModel):
    """Payload pour créer plusieurs comptes fantômes en masse."""
    count: int = Field(..., ge=1, le=50, description="Nombre de comptes à créer")
    enabled_actions: Optional[List[str]] = Field(default_factory=list, description="Actions activées")
    max_actions_per_day: int = Field(10, ge=1, le=100, description="Max actions par jour")


class UpdateGhostAccountIn(BaseModel):
    """Payload pour modifier un compte fantôme."""
    username: Optional[str] = None
    is_active: Optional[bool] = None
    persona_name: Optional[str] = None
    persona_bio: Optional[str] = None
    persona_avatar_url: Optional[str] = None
    automation_enabled: Optional[bool] = None
    enabled_actions: Optional[List[str]] = None
    max_actions_per_day: Optional[int] = Field(None, ge=1, le=100)
    extra_config: Optional[Dict[str, Any]] = None


class CreateAutomationIn(BaseModel):
    """Payload pour créer une automatisation."""
    action_type: str = Field(..., description="Type: like_function, comment_article, follow_user, run_function")
    name: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = None
    config: Dict[str, Any] = Field(default_factory=dict)
    frequency_minutes: int = Field(60, ge=0, le=10080, description="0 = une seule fois")
    ghost_count: int = Field(1, ge=1, le=20, description="Nombre de ghosts à utiliser")
    randomize_delay_minutes: int = Field(15, ge=0, le=120)


class UpdateAutomationIn(BaseModel):
    """Payload pour modifier une automatisation."""
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    description: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None
    frequency_minutes: Optional[int] = Field(None, ge=0, le=10080)
    ghost_count: Optional[int] = Field(None, ge=1, le=20)
    randomize_delay_minutes: Optional[int] = Field(None, ge=0, le=120)


# ============================================================================
# PARTIE 0: Génération de noms via IA
# ============================================================================

class GenerateNamesIn(BaseModel):
    """Payload pour générer des suggestions de noms."""
    count: int = Field(5, ge=1, le=20, description="Nombre de noms à générer")
    style: Optional[str] = Field("mixed", description="Style: tech, casual, professional, mixed")
    language: Optional[str] = Field("mixed", description="Langue: fr, en, mixed")


class GeneratedAccount(BaseModel):
    """Un compte généré avec son nom et username."""
    persona_name: str
    username: str
    bio: Optional[str] = None


@router.post("/generate-names")
async def generate_account_names(
    payload: GenerateNamesIn,
    admin: User = Depends(dep_admin),
):
    """
    Génère des suggestions de noms de comptes via GPT.
    L'admin peut ensuite valider et modifier avant création.
    """
    if not _OPENAI_API_KEY:
        raise HTTPException(503, "OpenAI API key not configured")

    prompt = f"""Génère {payload.count} profils d'utilisateurs fictifs pour une plateforme tech de type marketplace de fonctions/APIs.

Style souhaité: {payload.style}
Langue: {payload.language}

Pour chaque profil, génère:
- persona_name: Un prénom réaliste (parfois avec initiale du nom, ex: "Alex R." ou juste "Emma")
- username: Un username naturel style développeur (ex: "alex_dev", "emma_42", "lucas_tech", "sophie.io"). PAS de préfixe "ghost" ou "bot" ou "fake".
- bio: Une courte bio (1-2 phrases) qui semble authentique pour un dev/tech enthusiast

Réponds UNIQUEMENT avec un JSON valide, format:
{{"accounts": [{{"persona_name": "...", "username": "...", "bio": "..."}}]}}

Important:
- Les usernames doivent sembler naturels et variés (avec chiffres, underscores, points)
- Les bios doivent être crédibles et variées
- Mélange de styles et personnalités
"""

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
                            "content": "Tu es un assistant qui génère des profils d'utilisateurs fictifs réalistes. Tu réponds uniquement en JSON valide."
                        },
                        {
                            "role": "user",
                            "content": prompt
                        }
                    ],
                    "temperature": 0.9,
                    "max_tokens": 2000,
                },
            )

            if response.status_code != 200:
                error_data = response.json() if response.headers.get("content-type", "").startswith("application/json") else {}
                raise HTTPException(
                    502,
                    f"OpenAI API error: {response.status_code} - {error_data.get('error', {}).get('message', 'Unknown')}"
                )

            data = response.json()
            content = data.get("choices", [{}])[0].get("message", {}).get("content", "")

            # Nettoyer le contenu (enlever les backticks markdown si présents)
            content = content.strip()
            if content.startswith("```json"):
                content = content[7:]
            if content.startswith("```"):
                content = content[3:]
            if content.endswith("```"):
                content = content[:-3]
            content = content.strip()

            # Parser le JSON
            try:
                parsed = json.loads(content)
                accounts = parsed.get("accounts", [])
            except json.JSONDecodeError as e:
                raise HTTPException(500, f"Failed to parse GPT response: {e}")

            # Valider et formater les comptes
            result = []
            for acc in accounts:
                if not acc.get("persona_name") or not acc.get("username"):
                    continue
                # Nettoyer le username (lowercase, pas d'espaces)
                username = acc["username"].lower().replace(" ", "_").replace("-", "_")
                result.append({
                    "persona_name": acc["persona_name"],
                    "username": username,
                    "bio": acc.get("bio", ""),
                })

            return {
                "success": True,
                "accounts": result,
                "count": len(result),
            }

    except httpx.TimeoutException:
        raise HTTPException(504, "OpenAI API timeout")
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error generating names: {str(e)}")


class BulkCreateFromSuggestionsIn(BaseModel):
    """Payload pour créer des comptes à partir de suggestions validées."""
    accounts: List[GeneratedAccount]
    max_actions_per_day: int = Field(10, ge=1, le=100)
    enabled_actions: Optional[List[str]] = Field(default_factory=list)


@router.post("/bulk-create-from-suggestions")
async def bulk_create_from_suggestions(
    payload: BulkCreateFromSuggestionsIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Crée des comptes à partir de suggestions validées par l'admin."""
    created = []
    errors = []

    for acc in payload.accounts:
        username = acc.username.lower().replace(" ", "_")
        email = _generate_email(username)
        password = _generate_password()

        # Vérifie unicité
        existing = await session.scalar(
            select(User.id).where(
                or_(
                    func.lower(User.email) == email.lower(),
                    func.lower(User.username) == username.lower()
                )
            )
        )
        if existing:
            # Essaie avec un suffix
            username = f"{username}_{random.randint(10, 99)}"
            email = _generate_email(username)
            existing = await session.scalar(
                select(User.id).where(func.lower(User.username) == username.lower())
            )
            if existing:
                errors.append({"username": acc.username, "error": "Username collision"})
                continue

        user = User(
            tenant_id=admin.tenant_id,
            email=email.lower(),
            username=username,
            password_hash=hash_password(password),
            is_admin=False,
            is_active=True,
            is_ghost=True,
        )
        session.add(user)
        await session.flush()

        profile = UserProfile(
            user_id=user.id,
            display_name=acc.persona_name,
            bio=acc.bio,
        )
        session.add(profile)

        meta = GhostAccountMeta(
            user_id=user.id,
            persona_name=acc.persona_name,
            persona_bio=acc.bio,
            automation_enabled=True,
            enabled_actions=payload.enabled_actions or [],
            max_actions_per_day=payload.max_actions_per_day,
        )
        session.add(meta)

        created.append({
            "id": user.id,
            "persona_name": acc.persona_name,
            "username": username,
            "email": email,
            "password": password,
        })

    await session.commit()

    return {
        "success": True,
        "created_count": len(created),
        "accounts": created,
        "errors": errors,
    }


# ============================================================================
# PARTIE 1: Création de comptes
# ============================================================================

@router.post("/create")
async def create_ghost_account(
    payload: CreateGhostAccountIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Crée un nouveau compte fantôme."""
    # Génère les valeurs par défaut si non fournies
    # Username basé sur le persona_name si fourni, sinon généré naturellement
    username = payload.username or _generate_username_from_name(payload.persona_name)
    email = payload.email or _generate_email(username)
    password = payload.password or _generate_password()
    persona_name = payload.persona_name or _generate_persona_name()

    # Vérifie unicité email
    existing_email = await session.scalar(
        select(User.id).where(func.lower(User.email) == email.lower())
    )
    if existing_email:
        raise HTTPException(400, f"Email déjà utilisé: {email}")

    # Vérifie unicité username (avec retry si collision)
    for attempt in range(5):
        existing_username = await session.scalar(
            select(User.id).where(func.lower(User.username) == username.lower())
        )
        if not existing_username:
            break
        # Collision, regénère
        username = _generate_username_from_name(payload.persona_name)
        email = payload.email or _generate_email(username)
    else:
        raise HTTPException(400, f"Username déjà utilisé: {username}")

    # Crée le user
    user = User(
        tenant_id=admin.tenant_id,
        email=email.lower(),
        username=username,
        password_hash=hash_password(password),
        is_admin=False,
        is_active=True,
        is_ghost=True,
    )
    session.add(user)
    await session.flush()

    # Crée le profil utilisateur
    profile = UserProfile(
        user_id=user.id,
        display_name=persona_name,
        bio=payload.persona_bio,
    )
    session.add(profile)

    # Crée les métadonnées ghost
    meta = GhostAccountMeta(
        user_id=user.id,
        persona_name=persona_name,
        persona_bio=payload.persona_bio,
        persona_avatar_url=payload.persona_avatar_url,
        automation_enabled=True,
        enabled_actions=payload.enabled_actions or [],
        max_actions_per_day=payload.max_actions_per_day,
    )
    session.add(meta)

    await session.commit()

    return {
        "success": True,
        "account": _ghost_to_dict(user, meta),
        "credentials": {
            "email": email,
            "username": username,
            "password": password,  # Retourné uniquement à la création
        }
    }


@router.post("/bulk-create")
async def bulk_create_ghost_accounts(
    payload: BulkCreateGhostAccountsIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Crée plusieurs comptes fantômes en masse avec des noms réalistes."""
    created = []

    for i in range(payload.count):
        # Génère un persona et username naturels
        persona_name = _generate_persona_name()
        username = _generate_username_from_name(None)  # Génère aléatoirement
        email = _generate_email(username)
        password = _generate_password()

        # Vérifie unicité (avec retry si collision)
        for attempt in range(3):
            existing = await session.scalar(
                select(User.id).where(
                    or_(
                        func.lower(User.email) == email.lower(),
                        func.lower(User.username) == username.lower()
                    )
                )
            )
            if not existing:
                break
            # Collision, regénère
            username = _generate_username_from_name(None)
            email = _generate_email(username)
        else:
            continue  # Skip si toujours en collision après 3 essais

        user = User(
            tenant_id=admin.tenant_id,
            email=email.lower(),
            username=username,
            password_hash=hash_password(password),
            is_admin=False,
            is_active=True,
            is_ghost=True,
        )
        session.add(user)
        await session.flush()

        profile = UserProfile(
            user_id=user.id,
            display_name=persona_name,
        )
        session.add(profile)

        meta = GhostAccountMeta(
            user_id=user.id,
            persona_name=persona_name,
            automation_enabled=True,
            enabled_actions=payload.enabled_actions or [],
            max_actions_per_day=payload.max_actions_per_day,
        )
        session.add(meta)

        created.append({
            "id": user.id,
            "email": email,
            "username": username,
            "persona_name": persona_name,
            "password": password,
        })

    await session.commit()

    return {
        "success": True,
        "created_count": len(created),
        "accounts": created,
    }


# ============================================================================
# PARTIE 2: Management des comptes
# ============================================================================

@router.get("/list")
async def list_ghost_accounts(
    q: Optional[str] = Query(None, description="Recherche email/username"),
    is_active: Optional[bool] = Query(None, description="Filtrer par statut actif"),
    automation_enabled: Optional[bool] = Query(None, description="Filtrer par automation"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Liste tous les comptes fantômes."""
    conds = [
        User.tenant_id == admin.tenant_id,
        User.is_ghost == True,
    ]

    if is_active is not None:
        conds.append(User.is_active == is_active)

    if q:
        pattern = f"%{q.strip().lower()}%"
        conds.append(
            or_(
                func.lower(User.email).like(pattern),
                func.lower(User.username).like(pattern),
            )
        )

    # Total count
    total = await session.scalar(
        select(func.count(User.id)).where(*conds)
    )

    # Récupère les users
    users_result = await session.execute(
        select(User)
        .where(*conds)
        .order_by(User.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    users = users_result.scalars().all()

    # Récupère les métadonnées associées
    user_ids = [u.id for u in users]
    metas_result = await session.execute(
        select(GhostAccountMeta).where(GhostAccountMeta.user_id.in_(user_ids))
    )
    metas_map = {m.user_id: m for m in metas_result.scalars().all()}

    # Filtre par automation_enabled si demandé
    items = []
    for user in users:
        meta = metas_map.get(user.id)
        if automation_enabled is not None:
            if meta and meta.automation_enabled != automation_enabled:
                continue
            if not meta and automation_enabled:
                continue
        items.append(_ghost_to_dict(user, meta))

    return {
        "items": items,
        "total": int(total or 0),
        "limit": limit,
        "offset": offset,
        "has_more": (offset + limit) < int(total or 0),
    }


@router.get("/stats")
async def ghost_accounts_stats(
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Statistiques des comptes fantômes."""
    base_cond = and_(User.tenant_id == admin.tenant_id, User.is_ghost == True)

    total = await session.scalar(select(func.count(User.id)).where(base_cond))
    active = await session.scalar(
        select(func.count(User.id)).where(base_cond, User.is_active == True)
    )
    inactive = await session.scalar(
        select(func.count(User.id)).where(base_cond, User.is_active == False)
    )

    # Automatisations
    automation_enabled_count = await session.scalar(
        select(func.count(GhostAccountMeta.user_id)).where(
            GhostAccountMeta.automation_enabled == True
        )
    )

    # Actions totales effectuées
    total_actions = await session.scalar(
        select(func.sum(GhostAccountMeta.total_actions_performed))
    )

    # Automatisations actives
    active_automations = await session.scalar(
        select(func.count(GhostAutomation.id)).where(GhostAutomation.is_active == True)
    )

    return {
        "accounts": {
            "total": int(total or 0),
            "active": int(active or 0),
            "inactive": int(inactive or 0),
            "automation_enabled": int(automation_enabled_count or 0),
        },
        "actions": {
            "total_performed": int(total_actions or 0),
        },
        "automations": {
            "active": int(active_automations or 0),
        },
    }


@router.get("/{user_id}")
async def get_ghost_account(
    user_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Récupère les détails d'un compte fantôme."""
    user = await session.get(User, user_id)
    if not user or not user.is_ghost or user.tenant_id != admin.tenant_id:
        raise HTTPException(404, "Compte fantôme introuvable.")

    meta = await session.get(GhostAccountMeta, user_id)
    return _ghost_to_dict(user, meta)


@router.patch("/{user_id}")
async def update_ghost_account(
    user_id: str,
    payload: UpdateGhostAccountIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Met à jour un compte fantôme."""
    user = await session.get(User, user_id)
    if not user or not user.is_ghost or user.tenant_id != admin.tenant_id:
        raise HTTPException(404, "Compte fantôme introuvable.")

    # Met à jour le user
    if payload.username is not None:
        existing = await session.scalar(
            select(User.id).where(
                func.lower(User.username) == payload.username.lower(),
                User.id != user_id
            )
        )
        if existing:
            raise HTTPException(400, "Username déjà utilisé.")
        user.username = payload.username

    if payload.is_active is not None:
        user.is_active = payload.is_active

    # Met à jour les métadonnées
    meta = await session.get(GhostAccountMeta, user_id)
    if not meta:
        meta = GhostAccountMeta(user_id=user_id)
        session.add(meta)

    if payload.persona_name is not None:
        meta.persona_name = payload.persona_name
    if payload.persona_bio is not None:
        meta.persona_bio = payload.persona_bio
    if payload.persona_avatar_url is not None:
        meta.persona_avatar_url = payload.persona_avatar_url
    if payload.automation_enabled is not None:
        meta.automation_enabled = payload.automation_enabled
    if payload.enabled_actions is not None:
        meta.enabled_actions = payload.enabled_actions
    if payload.max_actions_per_day is not None:
        meta.max_actions_per_day = payload.max_actions_per_day
    if payload.extra_config is not None:
        meta.extra_config = payload.extra_config

    meta.updated_at = utcnow()

    await session.commit()
    return {"success": True, "account": _ghost_to_dict(user, meta)}


@router.delete("/{user_id}")
async def delete_ghost_account(
    user_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Supprime un compte fantôme."""
    user = await session.get(User, user_id)
    if not user or not user.is_ghost or user.tenant_id != admin.tenant_id:
        raise HTTPException(404, "Compte fantôme introuvable.")

    # Supprime les métadonnées
    await session.execute(
        delete(GhostAccountMeta).where(GhostAccountMeta.user_id == user_id)
    )

    # Supprime les logs associés
    await session.execute(
        delete(GhostAutomationLog).where(GhostAutomationLog.ghost_user_id == user_id)
    )

    # Supprime le profil
    await session.execute(
        delete(UserProfile).where(UserProfile.user_id == user_id)
    )

    # Supprime l'utilisateur
    await session.delete(user)
    await session.commit()

    return {"success": True, "deleted_user_id": user_id}


@router.post("/{user_id}/toggle-active")
async def toggle_ghost_active(
    user_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Active/désactive un compte fantôme."""
    user = await session.get(User, user_id)
    if not user or not user.is_ghost or user.tenant_id != admin.tenant_id:
        raise HTTPException(404, "Compte fantôme introuvable.")

    user.is_active = not user.is_active
    await session.commit()

    return {"success": True, "is_active": user.is_active}


@router.post("/{user_id}/toggle-automation")
async def toggle_ghost_automation(
    user_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Active/désactive l'automatisation pour un compte fantôme."""
    user = await session.get(User, user_id)
    if not user or not user.is_ghost or user.tenant_id != admin.tenant_id:
        raise HTTPException(404, "Compte fantôme introuvable.")

    meta = await session.get(GhostAccountMeta, user_id)
    if not meta:
        meta = GhostAccountMeta(user_id=user_id, automation_enabled=True)
        session.add(meta)
    else:
        meta.automation_enabled = not meta.automation_enabled

    await session.commit()

    return {"success": True, "automation_enabled": meta.automation_enabled}


# ============================================================================
# PARTIE 3: Automatisations
# ============================================================================

@router.get("/automations/list")
async def list_automations(
    is_active: Optional[bool] = Query(None),
    action_type: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Liste toutes les automatisations."""
    conds = []

    if is_active is not None:
        conds.append(GhostAutomation.is_active == is_active)
    if action_type:
        conds.append(GhostAutomation.action_type == action_type)

    total = await session.scalar(
        select(func.count(GhostAutomation.id)).where(*conds)
        if conds else select(func.count(GhostAutomation.id))
    )

    result = await session.execute(
        (select(GhostAutomation).where(*conds) if conds else select(GhostAutomation))
        .order_by(GhostAutomation.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    automations = result.scalars().all()

    return {
        "items": [_automation_to_dict(a) for a in automations],
        "total": int(total or 0),
        "limit": limit,
        "offset": offset,
    }


@router.post("/automations/create")
async def create_automation(
    payload: CreateAutomationIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Crée une nouvelle automatisation."""
    now = utcnow()
    next_run = now + timedelta(minutes=payload.frequency_minutes) if payload.frequency_minutes > 0 else None

    automation = GhostAutomation(
        action_type=payload.action_type,
        name=payload.name,
        description=payload.description,
        config=payload.config,
        is_active=True,
        frequency_minutes=payload.frequency_minutes,
        ghost_count=payload.ghost_count,
        randomize_delay_minutes=payload.randomize_delay_minutes,
        next_run_at=next_run,
    )
    session.add(automation)
    await session.commit()

    return {"success": True, "automation": _automation_to_dict(automation)}


@router.get("/automations/{automation_id}")
async def get_automation(
    automation_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Récupère les détails d'une automatisation."""
    automation = await session.get(GhostAutomation, automation_id)
    if not automation:
        raise HTTPException(404, "Automatisation introuvable.")

    return _automation_to_dict(automation)


@router.patch("/automations/{automation_id}")
async def update_automation(
    automation_id: str,
    payload: UpdateAutomationIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Met à jour une automatisation."""
    automation = await session.get(GhostAutomation, automation_id)
    if not automation:
        raise HTTPException(404, "Automatisation introuvable.")

    if payload.name is not None:
        automation.name = payload.name
    if payload.description is not None:
        automation.description = payload.description
    if payload.config is not None:
        automation.config = payload.config
    if payload.is_active is not None:
        automation.is_active = payload.is_active
    if payload.frequency_minutes is not None:
        automation.frequency_minutes = payload.frequency_minutes
    if payload.ghost_count is not None:
        automation.ghost_count = payload.ghost_count
    if payload.randomize_delay_minutes is not None:
        automation.randomize_delay_minutes = payload.randomize_delay_minutes

    automation.updated_at = utcnow()
    await session.commit()

    return {"success": True, "automation": _automation_to_dict(automation)}


@router.delete("/automations/{automation_id}")
async def delete_automation(
    automation_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Supprime une automatisation."""
    automation = await session.get(GhostAutomation, automation_id)
    if not automation:
        raise HTTPException(404, "Automatisation introuvable.")

    # Supprime les logs associés
    await session.execute(
        delete(GhostAutomationLog).where(GhostAutomationLog.automation_id == automation_id)
    )

    await session.delete(automation)
    await session.commit()

    return {"success": True, "deleted_automation_id": automation_id}


@router.post("/automations/{automation_id}/toggle")
async def toggle_automation(
    automation_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Active/désactive une automatisation."""
    automation = await session.get(GhostAutomation, automation_id)
    if not automation:
        raise HTTPException(404, "Automatisation introuvable.")

    automation.is_active = not automation.is_active
    automation.updated_at = utcnow()

    if automation.is_active and automation.frequency_minutes > 0:
        automation.next_run_at = utcnow() + timedelta(minutes=automation.frequency_minutes)

    await session.commit()

    return {"success": True, "is_active": automation.is_active}


# ============================================================================
# PARTIE 4: Logs des actions
# ============================================================================

@router.get("/logs/list")
async def list_action_logs(
    ghost_user_id: Optional[str] = Query(None),
    automation_id: Optional[str] = Query(None),
    action_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None, pattern="^(pending|success|failed)$"),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Liste les logs des actions effectuées."""
    conds = []

    if ghost_user_id:
        conds.append(GhostAutomationLog.ghost_user_id == ghost_user_id)
    if automation_id:
        conds.append(GhostAutomationLog.automation_id == automation_id)
    if action_type:
        conds.append(GhostAutomationLog.action_type == action_type)
    if status:
        conds.append(GhostAutomationLog.status == status)

    total = await session.scalar(
        select(func.count(GhostAutomationLog.id)).where(*conds)
        if conds else select(func.count(GhostAutomationLog.id))
    )

    result = await session.execute(
        (select(GhostAutomationLog).where(*conds) if conds else select(GhostAutomationLog))
        .order_by(GhostAutomationLog.created_at.desc())
        .limit(limit)
        .offset(offset)
    )
    logs = result.scalars().all()

    return {
        "items": [_log_to_dict(log) for log in logs],
        "total": int(total or 0),
        "limit": limit,
        "offset": offset,
    }


@router.get("/action-types")
async def get_action_types(
    admin: User = Depends(dep_admin),
):
    """Retourne les types d'actions disponibles pour l'automatisation."""
    return {
        "action_types": [
            {
                "id": "like_function",
                "name": "Liker une fonction",
                "description": "Ajoute un like/favori sur une fonction",
                "config_schema": {
                    "function_id": "ID de la fonction (optionnel, sinon aléatoire)",
                    "function_slug": "Slug de la fonction (optionnel)",
                }
            },
            {
                "id": "rate_function",
                "name": "Noter une fonction",
                "description": "Ajoute une note sur une fonction",
                "config_schema": {
                    "function_id": "ID de la fonction",
                    "min_rating": "Note minimum (1-5)",
                    "max_rating": "Note maximum (1-5)",
                }
            },
            {
                "id": "follow_user",
                "name": "Suivre un utilisateur",
                "description": "Suit un utilisateur de la plateforme",
                "config_schema": {
                    "target_user_id": "ID de l'utilisateur à suivre (optionnel)",
                    "random": "Sélection aléatoire si true",
                }
            },
            {
                "id": "run_function",
                "name": "Exécuter une fonction",
                "description": "Lance une exécution de fonction",
                "config_schema": {
                    "function_slug": "Slug de la fonction",
                    "input_templates": "Templates d'inputs possibles (array)",
                }
            },
            {
                "id": "comment_article",
                "name": "Commenter un article",
                "description": "Ajoute un commentaire sur un article",
                "config_schema": {
                    "article_id": "ID de l'article (optionnel)",
                    "comment_templates": "Templates de commentaires (array)",
                }
            },
        ]
    }


# ============================================================================
# PARTIE 5: Execution des actions automatiques
# ============================================================================

from core.models.social import UserFollow, FunctionFavorite, FunctionRating
from core.models.functions import Function


class ExecuteLikeRuleIn(BaseModel):
    """Règle pour liker des fonctions automatiquement."""
    ghost_count: int = Field(5, ge=1, le=50, description="Nombre de ghosts à utiliser")
    target_type: str = Field("popular", description="popular, recent, random, specific")
    target_function_ids: Optional[List[str]] = Field(None, description="IDs spécifiques si target_type=specific")
    min_runs: Optional[int] = Field(None, description="Minimum de runs pour filtrer (popular)")
    exclude_already_liked: bool = Field(True, description="Exclure les fonctions déjà likées")


class ExecuteFollowRuleIn(BaseModel):
    """Règle pour suivre des utilisateurs automatiquement."""
    ghost_count: int = Field(5, ge=1, le=50, description="Nombre de ghosts à utiliser")
    target_type: str = Field("active", description="active, creators, random, specific")
    target_user_ids: Optional[List[str]] = Field(None, description="IDs spécifiques si target_type=specific")
    exclude_ghosts: bool = Field(True, description="Ne pas suivre d'autres ghosts")
    exclude_already_followed: bool = Field(True, description="Exclure les utilisateurs déjà suivis")


@router.post("/actions/execute-likes")
async def execute_like_actions(
    payload: ExecuteLikeRuleIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """
    Exécute des actions de like selon les règles définies.
    Sélectionne des ghosts et des fonctions cibles, puis crée les likes.
    """
    # 1. Récupérer les ghosts disponibles
    ghosts_result = await session.execute(
        select(User)
        .where(
            User.tenant_id == admin.tenant_id,
            User.is_ghost == True,
            User.is_active == True,
        )
        .order_by(func.random())
        .limit(payload.ghost_count)
    )
    ghosts = ghosts_result.scalars().all()

    if not ghosts:
        raise HTTPException(400, "Aucun compte ghost actif disponible")

    # 2. Sélectionner les fonctions cibles selon la règle
    if payload.target_type == "specific" and payload.target_function_ids:
        functions_result = await session.execute(
            select(Function)
            .where(
                Function.id.in_(payload.target_function_ids),
                Function.visibility == "public",
            )
        )
    elif payload.target_type == "popular":
        # Fonctions les plus utilisées
        functions_result = await session.execute(
            select(Function)
            .where(
                Function.visibility == "public",
                Function.total_runs >= (payload.min_runs or 1),
            )
            .order_by(Function.total_runs.desc())
            .limit(payload.ghost_count * 2)
        )
    elif payload.target_type == "recent":
        # Fonctions récentes
        functions_result = await session.execute(
            select(Function)
            .where(Function.visibility == "public")
            .order_by(Function.created_at.desc())
            .limit(payload.ghost_count * 2)
        )
    else:  # random
        functions_result = await session.execute(
            select(Function)
            .where(Function.visibility == "public")
            .order_by(func.random())
            .limit(payload.ghost_count * 2)
        )

    functions = functions_result.scalars().all()

    if not functions:
        raise HTTPException(400, "Aucune fonction cible trouvée")

    # 3. Créer les likes
    created_likes = []
    errors = []

    for ghost in ghosts:
        # Choisir une fonction aléatoire parmi les cibles
        target_func = random.choice(functions)

        # Vérifier si déjà liké
        if payload.exclude_already_liked:
            existing = await session.scalar(
                select(FunctionFavorite.user_id).where(
                    FunctionFavorite.user_id == ghost.id,
                    FunctionFavorite.function_id == target_func.id,
                )
            )
            if existing:
                # Essayer une autre fonction
                for alt_func in functions:
                    existing = await session.scalar(
                        select(FunctionFavorite.user_id).where(
                            FunctionFavorite.user_id == ghost.id,
                            FunctionFavorite.function_id == alt_func.id,
                        )
                    )
                    if not existing:
                        target_func = alt_func
                        break
                else:
                    errors.append({"ghost": ghost.username, "error": "Toutes les fonctions déjà likées"})
                    continue

        # Créer le like
        try:
            fav = FunctionFavorite(
                user_id=ghost.id,
                function_id=target_func.id,
            )
            session.add(fav)

            # Logger l'action
            log = GhostAutomationLog(
                ghost_user_id=ghost.id,
                action_type="like_function",
                action_details={"function_id": target_func.id, "function_slug": target_func.slug},
                status="success",
            )
            session.add(log)

            # Mettre à jour les stats du ghost
            meta = await session.get(GhostAccountMeta, ghost.id)
            if meta:
                meta.total_actions_performed += 1
                meta.last_action_at = utcnow()

            created_likes.append({
                "ghost_username": ghost.username,
                "function_slug": target_func.slug,
                "function_name": target_func.name,
            })
        except Exception as e:
            errors.append({"ghost": ghost.username, "error": str(e)})

    await session.commit()

    return {
        "success": True,
        "likes_created": len(created_likes),
        "likes": created_likes,
        "errors": errors,
    }


@router.post("/actions/execute-follows")
async def execute_follow_actions(
    payload: ExecuteFollowRuleIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """
    Exécute des actions de follow selon les règles définies.
    Sélectionne des ghosts et des utilisateurs cibles, puis crée les follows.
    """
    # 1. Récupérer les ghosts disponibles
    ghosts_result = await session.execute(
        select(User)
        .where(
            User.tenant_id == admin.tenant_id,
            User.is_ghost == True,
            User.is_active == True,
        )
        .order_by(func.random())
        .limit(payload.ghost_count)
    )
    ghosts = ghosts_result.scalars().all()

    if not ghosts:
        raise HTTPException(400, "Aucun compte ghost actif disponible")

    ghost_ids = [g.id for g in ghosts]

    # 2. Sélectionner les utilisateurs cibles selon la règle
    target_conds = [
        User.tenant_id == admin.tenant_id,
        User.is_active == True,
    ]

    if payload.exclude_ghosts:
        target_conds.append(User.is_ghost == False)

    if payload.target_type == "specific" and payload.target_user_ids:
        target_conds.append(User.id.in_(payload.target_user_ids))
        targets_result = await session.execute(
            select(User).where(*target_conds)
        )
    elif payload.target_type == "creators":
        # Utilisateurs qui ont créé des fonctions
        from sqlalchemy import exists
        targets_result = await session.execute(
            select(User)
            .where(
                *target_conds,
                exists(select(Function.id).where(Function.owner_user_id == User.id))
            )
            .order_by(func.random())
            .limit(payload.ghost_count * 2)
        )
    elif payload.target_type == "active":
        # Utilisateurs actifs récemment (avec des fonctions ou runs)
        targets_result = await session.execute(
            select(User)
            .where(*target_conds)
            .order_by(User.created_at.desc())
            .limit(payload.ghost_count * 2)
        )
    else:  # random
        targets_result = await session.execute(
            select(User)
            .where(*target_conds)
            .order_by(func.random())
            .limit(payload.ghost_count * 2)
        )

    targets = [u for u in targets_result.scalars().all() if u.id not in ghost_ids]

    if not targets:
        raise HTTPException(400, "Aucun utilisateur cible trouvé")

    # 3. Créer les follows
    created_follows = []
    errors = []

    for ghost in ghosts:
        # Choisir un utilisateur aléatoire parmi les cibles
        target_user = random.choice(targets)

        # Vérifier si déjà suivi
        if payload.exclude_already_followed:
            existing = await session.scalar(
                select(UserFollow.follower_user_id).where(
                    UserFollow.follower_user_id == ghost.id,
                    UserFollow.followed_user_id == target_user.id,
                )
            )
            if existing:
                # Essayer un autre utilisateur
                found = False
                for alt_user in targets:
                    if alt_user.id == ghost.id:
                        continue
                    existing = await session.scalar(
                        select(UserFollow.follower_user_id).where(
                            UserFollow.follower_user_id == ghost.id,
                            UserFollow.followed_user_id == alt_user.id,
                        )
                    )
                    if not existing:
                        target_user = alt_user
                        found = True
                        break
                if not found:
                    errors.append({"ghost": ghost.username, "error": "Tous les utilisateurs déjà suivis"})
                    continue

        # Ne pas se suivre soi-même
        if ghost.id == target_user.id:
            continue

        # Créer le follow
        try:
            follow = UserFollow(
                follower_user_id=ghost.id,
                followed_user_id=target_user.id,
            )
            session.add(follow)

            # Logger l'action
            log = GhostAutomationLog(
                ghost_user_id=ghost.id,
                action_type="follow_user",
                action_details={"followed_user_id": target_user.id, "followed_username": target_user.username},
                status="success",
            )
            session.add(log)

            # Mettre à jour les stats du ghost
            meta = await session.get(GhostAccountMeta, ghost.id)
            if meta:
                meta.total_actions_performed += 1
                meta.last_action_at = utcnow()

            created_follows.append({
                "ghost_username": ghost.username,
                "followed_username": target_user.username,
            })
        except Exception as e:
            errors.append({"ghost": ghost.username, "error": str(e)})

    await session.commit()

    return {
        "success": True,
        "follows_created": len(created_follows),
        "follows": created_follows,
        "errors": errors,
    }


# ============================================================================
# PARTIE 6: Règles automatiques sauvegardées
# ============================================================================

class AutoRuleIn(BaseModel):
    """Règle automatique pour les actions."""
    name: str = Field(..., min_length=1, max_length=120)
    action_type: str = Field(..., description="like_function ou follow_user")
    is_active: bool = Field(True)
    # Paramètres communs
    ghost_count: int = Field(5, ge=1, le=50)
    frequency_hours: int = Field(24, ge=1, le=168, description="Fréquence en heures")
    # Paramètres spécifiques selon action_type
    config: Dict[str, Any] = Field(default_factory=dict)


@router.get("/rules/list")
async def list_auto_rules(
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Liste toutes les règles automatiques configurées."""
    result = await session.execute(
        select(GhostAutomation)
        .where(GhostAutomation.action_type.in_(["like_function", "follow_user"]))
        .order_by(GhostAutomation.created_at.desc())
    )
    rules = result.scalars().all()

    return {
        "rules": [_automation_to_dict(r) for r in rules],
        "count": len(rules),
    }


@router.post("/rules/create")
async def create_auto_rule(
    payload: AutoRuleIn,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Crée une nouvelle règle automatique."""
    if payload.action_type not in ["like_function", "follow_user"]:
        raise HTTPException(400, "action_type doit être 'like_function' ou 'follow_user'")

    now = utcnow()
    next_run = now + timedelta(hours=payload.frequency_hours)

    rule = GhostAutomation(
        action_type=payload.action_type,
        name=payload.name,
        description=f"Règle auto: {payload.action_type}",
        config={
            **payload.config,
            "ghost_count": payload.ghost_count,
        },
        is_active=payload.is_active,
        frequency_minutes=payload.frequency_hours * 60,
        ghost_count=payload.ghost_count,
        next_run_at=next_run,
    )
    session.add(rule)
    await session.commit()

    return {"success": True, "rule": _automation_to_dict(rule)}


@router.post("/rules/{rule_id}/execute")
async def execute_rule_now(
    rule_id: str,
    admin: User = Depends(dep_admin),
    session: AsyncSession = Depends(get_session),
):
    """Exécute une règle immédiatement."""
    rule = await session.get(GhostAutomation, rule_id)
    if not rule:
        raise HTTPException(404, "Règle introuvable")

    config = rule.config or {}
    ghost_count = config.get("ghost_count", rule.ghost_count)

    if rule.action_type == "like_function":
        # Construire le payload pour execute-likes
        payload = ExecuteLikeRuleIn(
            ghost_count=ghost_count,
            target_type=config.get("target_type", "popular"),
            target_function_ids=config.get("target_function_ids"),
            min_runs=config.get("min_runs"),
            exclude_already_liked=config.get("exclude_already_liked", True),
        )
        result = await execute_like_actions(payload, admin, session)

    elif rule.action_type == "follow_user":
        payload = ExecuteFollowRuleIn(
            ghost_count=ghost_count,
            target_type=config.get("target_type", "active"),
            target_user_ids=config.get("target_user_ids"),
            exclude_ghosts=config.get("exclude_ghosts", True),
            exclude_already_followed=config.get("exclude_already_followed", True),
        )
        result = await execute_follow_actions(payload, admin, session)

    else:
        raise HTTPException(400, f"Action type non supporté: {rule.action_type}")

    # Mettre à jour les stats de la règle
    rule.last_run_at = utcnow()
    rule.total_runs += 1
    if result.get("success"):
        rule.successful_runs += 1
    else:
        rule.failed_runs += 1
    rule.next_run_at = utcnow() + timedelta(minutes=rule.frequency_minutes)

    await session.commit()

    return {
        "success": True,
        "rule_id": rule_id,
        "execution_result": result,
    }
