# core/security.py
"""
Sécurité : JWT, hashing, encryption, génération de clés API.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import secrets
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Tuple

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from jose import jwt
from passlib.hash import bcrypt

from core.config import SETTINGS, UTC, utcnow

__all__ = [
    # JWT
    "JWT_ALGO",
    "jwt_create",
    "jwt_decode",
    "_claims_exp_to_dt",
    # Password
    "hash_password",
    "verify_password",
    # API Key
    "generate_api_key",
    "hash_api_key",
    "encrypt_full_api_key",
    "decrypt_full_api_key",
    "_enc_key_bytes",
    # IP/UA hashing
    "stable_hash",
    "hash_ip",
    "hash_ua",
    "_salt_bytes",
]

# ============================= JWT =================================

JWT_ALGO = "HS256"


def jwt_create(
    user_id: str,
    tenant_id: str,
    is_admin: bool,
    minutes: Optional[int] = None,
) -> str:
    """Crée un token JWT."""
    now = utcnow()
    expm = minutes or SETTINGS.jwt_expire_minutes
    payload = {
        "sub": user_id,
        "tenant": tenant_id,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expm)).timestamp()),
        "iss": SETTINGS.service_name,
        "aud": SETTINGS.service_name,
        "is_admin": bool(is_admin),
        "jti": str(uuid.uuid4()),
    }
    return jwt.encode(payload, SETTINGS.jwt_secret, algorithm=JWT_ALGO)


def jwt_decode(token: str) -> Dict[str, Any]:
    """Décode et valide un token JWT."""
    return jwt.decode(
        token,
        SETTINGS.jwt_secret,
        algorithms=[JWT_ALGO],
        audience=SETTINGS.service_name,
        issuer=SETTINGS.service_name,
    )


def _claims_exp_to_dt(exp: Optional[int]) -> Optional[datetime]:
    """Convertit un timestamp exp en datetime."""
    try:
        if exp is None:
            return None
        return datetime.fromtimestamp(int(exp), tz=UTC)
    except Exception:
        return None


# ============================= PASSWORD ===============================


def hash_password(pw: str) -> str:
    """Hash un mot de passe avec bcrypt."""
    return bcrypt.hash(pw)


def verify_password(pw: str, h: str) -> bool:
    """Vérifie un mot de passe contre son hash."""
    return bcrypt.verify(pw, h)


# ============================= API KEY ================================


def generate_api_key(prefix_len: int = 8) -> Tuple[str, str, str, str]:
    """
    Génère une clé API.

    Returns:
        Tuple (full_key, prefix, last4, hash_b64)
    """
    rnd = secrets.token_urlsafe(32)
    prefix = secrets.token_hex(prefix_len // 2)
    full = f"{prefix}.{rnd}"
    last4 = full[-4:]
    h = hashlib.sha256(full.encode()).digest()
    h_b64 = base64.urlsafe_b64encode(h).decode()
    return full, prefix, last4, h_b64


def hash_api_key(full_key: str) -> str:
    """Hash une clé API pour stockage."""
    return base64.urlsafe_b64encode(hashlib.sha256(full_key.encode()).digest()).decode()


# ============================= API KEY ENCRYPTION (AES-GCM) ===========


def _enc_key_bytes() -> bytes:
    """Retourne la clé AES pour chiffrer les clés API."""
    if SETTINGS.api_key_enc_secret:
        try:
            return base64.urlsafe_b64decode(SETTINGS.api_key_enc_secret + "===")
        except Exception:
            pass
    # Fallback: SHA-256(jwt_secret)
    return hashlib.sha256(SETTINGS.jwt_secret.encode()).digest()


def encrypt_full_api_key(full_key: str) -> str:
    """Chiffre une clé API complète avec AES-GCM."""
    key = _enc_key_bytes()
    aes = AESGCM(key)
    nonce = os.urandom(12)
    ct = aes.encrypt(nonce, full_key.encode(), None)
    blob = nonce + ct
    return base64.urlsafe_b64encode(blob).decode()


def decrypt_full_api_key(enc_blob_b64: Optional[str]) -> Optional[str]:
    """Déchiffre une clé API chiffrée."""
    if not enc_blob_b64:
        return None
    key = _enc_key_bytes()
    aes = AESGCM(key)
    blob = base64.urlsafe_b64decode(enc_blob_b64 + "===")
    nonce, ct = blob[:12], blob[12:]
    return aes.decrypt(nonce, ct, None).decode()


# ============================= IP/UA HASHING ==========================


def _salt_bytes() -> bytes:
    """Retourne le sel pour le hashing HMAC."""
    raw = (SETTINGS.ip_hash_salt or SETTINGS.jwt_secret or "functory").encode()
    return hashlib.sha256(raw).digest()


def stable_hash(value: str) -> str:
    """HMAC-SHA256 hex - anonymise sans stocker en clair (RGPD-friendly)."""
    return hmac.new(_salt_bytes(), (value or "").encode(), hashlib.sha256).hexdigest()


def hash_ip(ip: str) -> str:
    """Hash une adresse IP."""
    return stable_hash(ip or "unknown")


def hash_ua(ua: str | None) -> str:
    """Hash un User-Agent."""
    return stable_hash(ua or "")
