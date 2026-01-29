# rbac.py
from __future__ import annotations
from typing import Set, Dict
from fastapi import Depends, HTTPException, APIRouter
from core import dep_jwt_user, User  # ← déjà existants chez toi

# 1) Catalogue de permissions (atomiques)
PERMISSIONS: Set[str] = {
    # feedback
    "feedback.read", "feedback.create", "feedback.moderate",
    # functions & versions
    "functions.create", "functions.visibility",
    "versions.publish",
    # examples
    "examples.add",
    # profiles
    "profiles.read", "profiles.edit.self", "profiles.edit.any",
    # super
    "admin.all",
}

# 2) Rôles
ROLE_PERMS: Dict[str, Set[str]] = {
    "user": {
        "feedback.read", "feedback.create",
        "functions.create",
        "versions.publish",
        "examples.add",
        "profiles.read", "profiles.edit.self",
    },
    "moderator": {
        "feedback.*",
        "profiles.read",
        # Optionnel si tu veux qu’un modérateur puisse éditer n’importe quel profil :
        # "profiles.edit.any",
    },
    "admin": {
        "admin.all",
        # (admin.all suffit, pas besoin d'ajouter profiles.*)
    },
}

def _expand_wildcards(perms: Set[str], catalog: Set[str]) -> Set[str]:
    out: Set[str] = set()
    for p in perms:
        if p.endswith(".*"):
            prefix = p[:-2]
            out |= {c for c in catalog if c.startswith(prefix + ".")}
        else:
            out.add(p)
    return out

def _user_roles(u: User) -> Set[str]:
    # Par défaut tout le monde est "user"
    roles: Set[str] = {"user"}
    # Booleans rapides (compat avec ton modèle)
    if getattr(u, "is_admin", False):
        roles.add("admin")
    if getattr(u, "is_moderator", False):
        roles.add("moderator")
    # Si tu as un champ JSON "roles" en DB, on les fusionne
    try:
        if getattr(u, "roles", None):
            roles |= set(u.roles or [])
    except Exception:
        pass
    return roles

def effective_permissions(u: User) -> Set[str]:
    roles = _user_roles(u)
    perms: Set[str] = set()
    for r in roles:
        perms |= _expand_wildcards(set(ROLE_PERMS.get(r, set())), PERMISSIONS)
    if "admin" in roles:
        perms.add("admin.all")
    return perms

def require(*needed_codes: str):
    """Guard FastAPI: refuse 403 si l'utilisateur n'a pas les permissions requises."""
    async def _dep(current: User = Depends(dep_jwt_user)):
        eff = effective_permissions(current)
        if "admin.all" in eff:
            return
        missing = [c for c in needed_codes if c not in eff]
        if missing:
            raise HTTPException(403, f"Missing permissions: {', '.join(missing)}")
    return _dep

# Petit router debug pour introspecter ses droits
router = APIRouter()
@router.get("/me/permissions", include_in_schema=False)
async def my_permissions(current: User = Depends(dep_jwt_user)):
    return {"roles": sorted(_user_roles(current)),
            "permissions": sorted(effective_permissions(current))}

__all__ = ["PERMISSIONS", "ROLE_PERMS", "require", "effective_permissions", "router"]
