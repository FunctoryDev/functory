# services/settings.py
from __future__ import annotations

from typing import Any, Dict, List
from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, dep_jwt_user, User, UserProfile, utcnow

# Timezones IANA (toutes)
try:
    from zoneinfo import available_timezones as _available_timezones
    _ALL_TZS = sorted(tz for tz in _available_timezones())
except Exception:
    # Fallback minimal si zoneinfo indisponible (rare).
    _ALL_TZS = [
        "UTC",
        "Europe/Paris",
        "America/New_York",
        "America/Los_Angeles",
        "Asia/Tokyo",
        "Asia/Shanghai",
        "Europe/London",
    ]

router = APIRouter(prefix="/me/settings", tags=["settings"])

# ---------------------------------------------------------------------------
# Schéma JSON pilotant l'UI
# - types supportés: string | number | boolean (+ select via "enum")
# - métadonnées x-ui facultatives: x-section, x-order, x-help, x-placeholder,
#   x-visible-if (ex: {"field":"ui.time_display","equals":"24h"}), x-unit
# - x-enum-labels: libellés affichés en UI
# - x-enum-disabled: valeurs affichées mais non sélectionnables (le back les refuse)
# ---------------------------------------------------------------------------

_SETTINGS_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "title": "User Settings",
    "properties": {
        
        # ===================== UI / General =====================
        "ui.language": {
            "type": "string",
            "title": "Language",
            # On montre EN + FR (bientôt) mais seul EN est accepté
            "enum": ["en", "fr"],
            "x-enum-labels": ["English", "Français (bientôt)"],
            "x-enum-disabled": ["fr"],
            "default": "en",
            "x-section": "UI / General",
            "x-order": 10,
            "x-help": "Interface language. French is coming soon.",
        },
        "ui.timezone": {
            "type": "string",
            "title": "Time zone",
            "enum": _ALL_TZS,
            "default": "Europe/Paris",
            "x-section": "UI / General",
            "x-order": 11,
            "x-format": "timezone",
            "x-placeholder": "Europe/Paris",
            "x-help": "IANA time zone (e.g., Europe/Paris, America/New_York).",
        },
        "ui.time_display": {
            "type": "string",
            "title": "Time display",
            "enum": ["24h", "12h"],
            "default": "24h",
            "x-section": "UI / General",
            "x-order": 12,
        },
        "ui.date_format": {
            "type": "string",
            "title": "Date format",
            "enum": [
                "YYYY-MM-DD",
                "DD/MM/YYYY",
                "MM/DD/YYYY",
                "DD MMM YYYY",
                "YYYY/MM/DD",
            ],
            "default": "YYYY-MM-DD",
            "x-section": "UI / General",
            "x-order": 13,
            "x-help": "Formatting used across the application.",
        },
        "ui.dark_mode": {
            "type": "boolean",
            "title": "Dark theme",
            "default": True,
            "x-section": "UI / General",
            "x-order": 14,
            "x-help": "Enable dark mode for a more comfortable viewing experience.",
            "x-visible-if": {"field": "ui.is_beta_tester", "equals": True},
        },

        # ===================== Prix & Monétisation =====================
        "pricing.display_currency": {
            "type": "string",
            "title": "Display currency",
            "enum": [
                "Tokens",
                "EUR", "USD", "JPY", "GBP", "CNY",
                "AUD", "CAD", "CHF", "HKD", "SGD", "KRW", "INR",
                "NZD", "THB", "IDR", "MYR", "PHP",
                "BRL", "MXN",
                "SEK", "NOK", "DKK", "PLN", "CZK", "HUF", "RON",
                "ILS", "TRY", "ZAR"
            ],
            "x-enum-labels": [
                "Tokens",
                "EUR – Euro",
                "USD – US Dollar",
                "JPY – Japanese Yen",
                "GBP – British Pound",
                "CNY – Chinese Yuan",
                "AUD – Australian Dollar",
                "CAD – Canadian Dollar",
                "CHF – Swiss Franc",
                "HKD – Hong Kong Dollar",
                "SGD – Singapore Dollar",
                "KRW – South Korean Won",
                "INR – Indian Rupee",
                "NZD – New Zealand Dollar",
                "THB – Thai Baht",
                "IDR – Indonesian Rupiah",
                "MYR – Malaysian Ringgit",
                "PHP – Philippine Peso",
                "BRL – Brazilian Real",
                "MXN – Mexican Peso",
                "SEK – Swedish Krona",
                "NOK – Norwegian Krone",
                "DKK – Danish Krone",
                "PLN – Polish Zloty",
                "CZK – Czech Koruna",
                "HUF – Hungarian Forint",
                "RON – Romanian Leu",
                "ILS – Israeli New Shekel",
                "TRY – Turkish Lira",
                "ZAR – South African Rand"
            ],
            "default": "USD",
            "x-section": "Price & Monetization",
            "x-order": 30,
            "x-help": "How prices are displayed to both buyers and creators."
        },
        # ===================== Developer Mode =====================
        "ui.is_developer": {
            "type": "boolean",
            "title": "Developer mode",
            "default": False,
            "x-section": "Developer Mode",
            "x-order": 100,
            "x-help": "Enable the developer experience: editor, console, advanced features.",
        },
        "ui.is_beta_tester": {
            "type": "boolean",
            "title": "Beta Tester",
            "default": False,
            "x-section": "Developer Mode",
            "x-order": 101,
            "x-help": "Join the beta program to access experimental features before everyone else.",
            "x-visible-if": {"field": "ui.is_developer", "equals": True},
        },

    },
}

# ---------------------------------------------------------------------------
# Helpers validation + defaults
# ---------------------------------------------------------------------------

def _schema_keys(schema: Dict[str, Any]) -> List[str]:
    return list((schema.get("properties") or {}).keys())

def _defaults_from_schema(schema: Dict[str, Any]) -> Dict[str, Any]:
    props = schema.get("properties") or {}
    out: Dict[str, Any] = {}
    for k, d in props.items():
        if "default" in d:
            out[k] = d["default"]
        else:
            t = (d.get("type") or "string").lower()
            out[k] = (t == "boolean" and False) or (t == "number" and 0) or ""
    return out

# ---------------------------------------------------------------------------
# Defaults "intelligents" à l'inscription
# ---------------------------------------------------------------------------

# Pays -> devise (major currencies seulement)
_COUNTRY_TO_CCY: Dict[str, str] = {
    # Europe
    "FR": "EUR", "DE": "EUR", "ES": "EUR", "IT": "EUR", "PT": "EUR", "NL": "EUR",
    "BE": "EUR", "LU": "EUR", "IE": "EUR", "FI": "EUR", "AT": "EUR", "GR": "EUR",
    "EE": "EUR", "LV": "EUR", "LT": "EUR", "SK": "EUR", "SI": "EUR", "MT": "EUR",
    "CY": "EUR",
    "GB": "GBP", "CH": "CHF", "PL": "PLN", "CZ": "CZK", "SE": "SEK",
    "NO": "NOK", "DK": "DKK", "HU": "HUF", "RO": "RON",
    # Amériques
    "US": "USD", "CA": "CAD", "MX": "MXN", "BR": "BRL",
    # Asie / Océanie / Afrique / ME
    "JP": "JPY", "CN": "CNY", "KR": "KRW", "IN": "INR", "SG": "SGD", "HK": "HKD",
    "AU": "AUD", "NZ": "NZD", "ZA": "ZAR", "TR": "TRY", "IL": "ILS", "AE": "AED",
}

# Pays -> timezone (choix par capitale/common case, sans GeoIP)
_COUNTRY_TO_TZ: Dict[str, str] = {
    "FR": "Europe/Paris", "BE": "Europe/Brussels", "LU": "Europe/Luxembourg",
    "DE": "Europe/Berlin", "ES": "Europe/Madrid", "IT": "Europe/Rome", "PT": "Europe/Lisbon",
    "NL": "Europe/Amsterdam", "CH": "Europe/Zurich", "GB": "Europe/London",
    "PL": "Europe/Warsaw", "CZ": "Europe/Prague", "SE": "Europe/Stockholm",
    "NO": "Europe/Oslo", "DK": "Europe/Copenhagen", "HU": "Europe/Budapest",
    "RO": "Europe/Bucharest",
    "US": "America/New_York", "CA": "America/Toronto", "MX": "America/Mexico_City",
    "BR": "America/Sao_Paulo",
    "JP": "Asia/Tokyo", "KR": "Asia/Seoul", "CN": "Asia/Shanghai", "IN": "Asia/Kolkata",
    "SG": "Asia/Singapore", "HK": "Asia/Hong_Kong",
    "AU": "Australia/Sydney", "NZ": "Pacific/Auckland",
    "ZA": "Africa/Johannesburg", "TR": "Europe/Istanbul", "IL": "Asia/Jerusalem",
    "AE": "Asia/Dubai",
}

def _parse_accept_language(h: Optional[str]) -> Optional[str]:
    """
    Retourne le code langue primaire le mieux scoré ('fr'/'en'/...).
    """
    if not h:
        return None
    parts = [p.strip() for p in h.split(",") if p.strip()]
    scored: List[Tuple[float, str]] = []
    for p in parts:
        lang, q = p, 1.0
        if ";q=" in p:
            lang, qv = p.split(";q=", 1)
            try:
                q = float(qv)
            except Exception:
                q = 1.0
        lang = lang.split("-")[0].lower()
        if lang:
            scored.append((q, lang))
    if not scored:
        return None
    scored.sort(reverse=True)
    return scored[0][1]

def _first_present(*vals: Optional[str]) -> Optional[str]:
    for v in vals:
        if v:
            s = str(v).strip()
            if s:
                return s
    return None

def _enum_ok(key: str, val: Optional[str]) -> Optional[str]:
    if not val:
        return None
    prop = (_SETTINGS_SCHEMA.get("properties") or {}).get(key) or {}
    opts = prop.get("enum") or []
    return val if val in opts else None

def _tz_ok(tz: Optional[str]) -> Optional[str]:
    if tz and tz in _ALL_TZS:
        return tz
    return None

async def seed_initial_settings(
    session: AsyncSession,
    user: User,
    *,
    request: Optional[Request] = None,
    oidc_locale: Optional[str] = None,
    oidc_zoneinfo: Optional[str] = None,
    override_if_empty_only: bool = True,
) -> Dict[str, Any]:
    """
    Déduit quelques réglages par défaut selon la provenance et les stocke si le
    profil n'a pas déjà de valeurs (sauf si override_if_empty_only=False).
    - Langue: claims.locale -> Accept-Language -> 'en' (FR est encore désactivé côté schéma)
    - Timezone: claims.zoneinfo -> header X-Timezone -> pays -> fallback schéma
    - Devise: pays -> fallback 'Tokens'
    - On respecte le schéma (enum) pour ne jamais écrire une valeur invalide.
    """
    # 1) Pays depuis headers proxy/CDN si dispo
    country = None
    if request is not None:
        H = request.headers
        country = _first_present(
            H.get("cf-ipcountry"),             # Cloudflare
            H.get("x-vercel-ip-country"),      # Vercel
            H.get("x-appengine-country"),      # GAE
            H.get("x-geo-country"),
            H.get("x-country"),
        )
        if country:
            country = country.upper()
            if country == "XX":
                country = None

    # 2) Langue
    lang = None
    if oidc_locale:
        lang = str(oidc_locale).split("-")[0].lower()
    if not lang and request is not None:
        lang = _parse_accept_language(request.headers.get("accept-language"))
    # ⚠️ 'fr' est désactivé dans le schéma → on force 'en' tant que fr est off
    if lang != "en":
        lang = "en"

    # 3) Timezone
    tz = _tz_ok(oidc_zoneinfo) or None
    if not tz and request is not None:
        tz = _tz_ok(_first_present(
            request.headers.get("x-timezone"),
            request.headers.get("x-geo-timezone"),
        ))
    if not tz and country:
        tz = _tz_ok(_COUNTRY_TO_TZ.get(country))
    if not tz:
        tz = _SETTINGS_SCHEMA["properties"]["ui.timezone"]["default"]

    # 4) Devise
    ccy = None
    if country:
        ccy = _COUNTRY_TO_CCY.get(country)
    if not _enum_ok("pricing.display_currency", ccy):
        ccy = _SETTINGS_SCHEMA["properties"]["pricing.display_currency"]["default"]

    # 5) Appliquer si vide (ou forcer)
    prof = await _get_or_create_profile(session, user)
    prefs = dict(prof.prefs_json or {})
    cur = dict(prefs.get("settings") or {})
    payload = {
        "ui.language": lang,
        "ui.timezone": tz,
        "ui.time_display": cur.get("ui.time_display") or "24h",
        "ui.date_format": cur.get("ui.date_format") or "YYYY-MM-DD",
        "pricing.display_currency": ccy,
        "ui.is_developer": cur.get("ui.is_developer", False),
        "ui.is_beta_tester": cur.get("ui.is_beta_tester", False),
    }
    if override_if_empty_only and cur:
        # On n'écrase rien d'existant; on complète seulement les manquants
        for k, v in list(payload.items()):
            if k in cur:
                payload.pop(k, None)
    # Nettoyage via _validate_partial pour respecter le schéma
    valid = _validate_partial(_SETTINGS_SCHEMA, payload)
    if not valid:
        return {}
    new_settings = dict(cur)
    new_settings.update(valid)
    prefs["settings"] = new_settings
    prof.prefs_json = prefs
    prof.updated_at = utcnow()
    # pas de commit ici: laissé à l'appelant
    await session.flush()
    return valid

def _coerce_and_validate_one(key: str, val: Any, defn: Dict[str, Any]) -> Any:
    t = (defn.get("type") or "string").lower()

    # --- coercions souples
    if t == "boolean":
        if isinstance(val, bool):
            pass
        elif isinstance(val, (int, float)):
            val = bool(val)
        elif isinstance(val, str):
            v = val.strip().lower()
            if v in ("1", "true", "yes", "on"):
                val = True
            elif v in ("0", "false", "no", "off"):
                val = False
            else:
                raise HTTPException(422, f"{key}: invalid boolean")
        else:
            raise HTTPException(422, f"{key}: invalid boolean")

    elif t == "number":
        if isinstance(val, (int, float)):
            pass
        elif isinstance(val, str):
            try:
                val = float(val) if "." in val else int(val)
            except Exception:
                raise HTTPException(422, f"{key}: invalid number")
        else:
            raise HTTPException(422, f"{key}: invalid number")

        if "minimum" in defn and val < defn["minimum"]:
            raise HTTPException(422, f"{key}: must be >= {defn['minimum']}")
        if "maximum" in defn and val > defn["maximum"]:
            raise HTTPException(422, f"{key}: must be <= {defn['maximum']}")

    else:  # string
        if not isinstance(val, str):
            val = str(val)

    # --- enum → select
    if "enum" in defn:
        opts = list(defn["enum"])
        if val not in opts:
            raise HTTPException(422, f"{key}: not in enum {opts}")
        # valeurs désactivées (affichées mais refusées côté back)
        disabled = set(defn.get("x-enum-disabled") or [])
        if val in disabled:
            raise HTTPException(422, f"{key}: '{val}' is not available yet")

    # pattern éventuel (optionnel)
    pat = defn.get("pattern")
    if pat and isinstance(val, str):
        import re as _re
        if not _re.fullmatch(pat, val or ""):
            raise HTTPException(422, f"{key}: does not match pattern")

    return val

def _validate_partial(schema: Dict[str, Any], partial: Dict[str, Any]) -> Dict[str, Any]:
    props = schema.get("properties") or {}
    allowed = set(props.keys())
    out: Dict[str, Any] = {}
    for k, v in (partial or {}).items():
        if k not in allowed:
            # on ignore silencieusement les clés inconnues (forward-compatible)
            continue
        out[k] = _coerce_and_validate_one(k, v, props[k])
    return out

# ---------------------------------------------------------------------------
# DB helpers
# ---------------------------------------------------------------------------

async def _get_or_create_profile(session: AsyncSession, user: User) -> UserProfile:
    row = await session.get(UserProfile, user.id)
    if row:
        return row
    row = UserProfile(user_id=user.id)
    session.add(row)
    await session.flush()
    return row

def _get_settings_from_profile(p: UserProfile) -> Dict[str, Any]:
    base = p.prefs_json or {}
    st = base.get("settings") or {}
    # on ne garde que les clés du schéma pour éviter les vieilles clés
    allowed = set(_schema_keys(_SETTINGS_SCHEMA))
    return {k: v for k, v in st.items() if k in allowed}

def _merge_defaults_with_user(schema: Dict[str, Any], user_vals: Dict[str, Any]) -> Dict[str, Any]:
    defaults = _defaults_from_schema(schema)
    out = dict(defaults)
    out.update(user_vals or {})
    return out

# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/schema")
async def get_schema(current: User = Depends(dep_jwt_user)) -> Dict[str, Any]:
    """
    Retourne le schéma JSON pilotant la page de réglages.
    """
    return {
        "schema": _SETTINGS_SCHEMA,
        "updated_at": utcnow().isoformat(),
    }

@router.get("")
async def get_my_settings(
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
) -> Dict[str, Any]:
    prof = await _get_or_create_profile(session, current)
    user_vals = _get_settings_from_profile(prof)
    effective = _merge_defaults_with_user(_SETTINGS_SCHEMA, user_vals)
    return {
        "settings": effective,
        "updated_at": (prof.updated_at or utcnow()).isoformat(),  # ← version pour le cache
    }

@router.patch("")
async def patch_my_settings(
    payload: Dict[str, Any] = Body(..., description="Partial settings object (key→value)"),
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    PATCH partiel:
      - valide chaque clé/valeur selon le schéma
      - fusionne dans prefs_json.settings
    """
    valid = _validate_partial(_SETTINGS_SCHEMA, payload or {})
    if not valid:
        return {"ok": True, "updated": {}}

    prof = await _get_or_create_profile(session, current)
    prefs = dict(prof.prefs_json or {})
    settings = dict((prefs.get("settings") or {}))
    settings.update(valid)
    prefs["settings"] = settings
    prof.prefs_json = prefs  # MutableDict: assign pour trigger dirty checking
    prof.updated_at = utcnow()
    await session.commit()

    effective = _merge_defaults_with_user(_SETTINGS_SCHEMA, settings)
    return {"ok": True, "updated": valid, "settings": effective}

@router.post("/reset")
async def reset_my_settings(
    current: User = Depends(dep_jwt_user),
    session: AsyncSession = Depends(get_session),
):
    """
    Réinitialise toutes les valeurs aux defaults du schéma.
    """
    prof = await _get_or_create_profile(session, current)
    prefs = dict(prof.prefs_json or {})
    prefs["settings"] = {}  # vide → tout repasse sur default
    prof.prefs_json = prefs
    prof.updated_at = utcnow()
    await session.commit()
    return {"ok": True, "settings": _defaults_from_schema(_SETTINGS_SCHEMA)}
