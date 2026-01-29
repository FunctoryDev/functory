# waitlist.py
from __future__ import annotations
import os, re, secrets, string
from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, HTTPException, Body, Query, Depends, Request
from fastapi.responses import RedirectResponse, HTMLResponse, JSONResponse
from sqlalchemy import select, func, UniqueConstraint, Index, String, Boolean, DateTime, Integer, ForeignKey, text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.ext.mutable import MutableDict
from jose import jwt
from urllib.parse import urlencode

from core import (
    Base, utcnow, SETTINGS,
    AsyncSession, get_session,
)

router = APIRouter(prefix="/waitlist", tags=["waitlist"])

EARLY_ACCESS = {
    e.strip()
    for e in (os.getenv("WAITLIST_EARLY_ACCESS", "aubourgadrien@gmail.com").lower().split(","))
    if e.strip()
}

# ========================== HELPERS ===========================================

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

def _send_via_smtp(host: str, port: int, user: str | None, pwd: str | None, use_tls: bool,
                   sender: str, rcpt: str, subject: str, body_txt: str, stream: str,
                   body_html: str | None = None) -> None:
    """
    Envoi SMTP en multipart/alternative si body_html est fourni,
    sinon en texte simple.
    """
    import smtplib
    from email.mime.text import MIMEText
    from email.mime.multipart import MIMEMultipart

    if body_html:
        msg = MIMEMultipart("alternative")
        msg.attach(MIMEText(body_txt, "plain", "utf-8"))
        msg.attach(MIMEText(body_html, "html", "utf-8"))
    else:
        msg = MIMEText(body_txt, "plain", "utf-8")

    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = rcpt
    if (stream or "").strip():
        msg["X-PM-Message-Stream"] = stream
    msg["X-PM-Tag"] = "waitlist-confirmation"

    if use_tls:
        with smtplib.SMTP(host, port) as s:
            s.starttls()
            if user and pwd:
                s.login(user, pwd)
            s.sendmail(sender, [rcpt], msg.as_string())
    else:
        with smtplib.SMTP(host, port) as s:
            if user and pwd:
                s.login(user, pwd)
            s.sendmail(sender, [rcpt], msg.as_string())

def _slug(n: int = 8) -> str:
    alphabet = string.ascii_lowercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(n))

def _normalize_email(e: str) -> str:
    return (e or "").strip().lower()

def _mask_email(e: str) -> str:
    # foo.bar@domain.com -> f***@domain.com
    try:
        name, dom = e.split("@", 1)
        if not name: return "***@" + dom
        return (name[0] + "***@" + dom)
    except Exception:
        return "***"

def _jwt_encode(payload: dict, minutes: int = 60*24*3) -> str:
    now = utcnow()
    payload = dict(payload)
    payload["iat"] = int(now.timestamp())
    payload["exp"] = int((now + timedelta(minutes=minutes)).timestamp())
    payload["aud"] = "waitlist"
    payload["iss"] = SETTINGS.service_name
    return jwt.encode(payload, SETTINGS.jwt_secret, algorithm="HS256")

def _jwt_decode(tok: str) -> dict:
    return jwt.decode(tok, SETTINGS.jwt_secret, algorithms=["HS256"], audience="waitlist", issuer=SETTINGS.service_name)

from typing import Optional
from fastapi import Request
def _public_base_url(request: Optional[Request] = None) -> str:
    env = os.getenv("WAITLIST_PUBLIC_BASE_URL") or os.getenv("PUBLIC_BASE_URL")
    if env:
        return env.rstrip("/")
    if request:
        xfproto = request.headers.get("x-forwarded-proto")
        xfhost  = request.headers.get("x-forwarded-host")
        if xfproto and xfhost:
            return f"{xfproto}://{xfhost}".rstrip("/")
        origin = request.headers.get("origin")
        if origin:
            return origin.rstrip("/")
        # fallback strict: reconstruire schéma+host sans root_path
        url = request.url
        host = url.hostname or "localhost"
        port = f":{url.port}" if url.port else ""
        return f"{url.scheme}://{host}{port}".rstrip("/")
    return "http://localhost:8000"

def _confirm_redirect_path() -> str:
    # Où rediriger l’utilisateur après clic (SPA)
    return os.getenv("WAITLIST_CONFIRM_REDIRECT", "/")  # la page / (Waitlist) par défaut

def _login_redirect_url(request: Optional[Request]) -> str:
    """URL où renvoyer l’utilisateur APRÈS OIDC (ta SPA lit #token dessus)."""
    env = os.getenv("WAITLIST_LOGIN_REDIRECT")
    if env:
        return env
    if request:
        origin = request.headers.get("origin")
        if origin:
            return f"{origin.rstrip('/')}/auth/callback"
    return _public_base_url().rstrip("/") + "/auth/callback"

def _oidc_start_absolute(request: Request, email: str) -> str:
    """Construit l'URL absolue vers /auth/oidc/start avec login_hint."""
    base_api = _public_base_url(request).rstrip("/")
    params = {
        "redirect": _login_redirect_url(request),
        "login_hint": email,
    }
    return f"{base_api}/auth/oidc/start?{urlencode(params)}"

def _wl_cls():
    """Récupère la classe ORM WaitlistEntry depuis le registry SQLAlchemy."""
    cls = Base.registry._class_registry.get("WaitlistEntry")
    if cls is None:
        raise RuntimeError("WaitlistEntry model not registered (import order issue)")
    return cls

async def _compute_position(sess: AsyncSession, entry) -> int:
    """Position = 1 + nb de personnes confirmées qui te 'dépassent' (plus de refs),
       tie-break: plus anciennes."""
    if not getattr(entry, "confirmed_at", None):
        return -1  # pas en file tant que non confirmé
    my_refs = int(getattr(entry, "confirmed_referrals", 0) or 0)

    cls = _wl_cls()
    q = select(func.count(cls.id)).where(
        cls.confirmed_at.isnot(None),
        (
            (cls.confirmed_referrals > my_refs) |
            (
                (cls.confirmed_referrals == my_refs) &
                (cls.created_at < entry.created_at)
            )
        )
    )
    ahead = (await sess.execute(q)).scalar_one() or 0
    return int(ahead) + 1

async def _find_or_create(sess: AsyncSession, email: str, referred_by: Optional[str]):
    from uuid import uuid4
    email = _normalize_email(email)
    cls = _wl_cls()
    row = (await sess.execute(select(cls).where(cls.email == email))).scalars().first()
    if row:
        # Fixe un ref_code s'il manque (compat migration douce)
        if not getattr(row, "ref_code", None):
            row.ref_code = _slug(8)
        # Garde le referred_by_code seulement s'il n'était pas déjà défini
        if referred_by and not getattr(row, "referred_by_code", None) and referred_by != row.ref_code:
            row.referred_by_code = referred_by
        await sess.flush()
        return row
    # Nouveau
    row = cls(
        id=str(uuid4()),
        email=email,
        ref_code=_slug(8),
        referred_by_code=(referred_by if referred_by else None)
    )
    sess.add(row)
    await sess.flush()
    return row

def _send_confirmation_email(email: str, confirm_url: str) -> None:
    """
    Envoi d'email de confirmation.
    Ordre de préférence:
      1) POSTMARK via API si POSTMARK_SERVER_TOKEN est présent
      2) SMTP si SMTP_HOST est présent (Postmark SMTP possible aussi)
      3) Fallback console (print) en dev
    Variables supportées:
      - POSTMARK_SERVER_TOKEN, POSTMARK_MESSAGE_STREAM (default: outbound)
      - WAITLIST_FROM_EMAIL (ex: "Functory <noreply@functory.dev>")
      - SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, SMTP_TLS (1/0)
    """
    import os
    import ssl
    import smtplib
    from email.mime.multipart import MIMEMultipart
    from email.mime.text import MIMEText

    sender = (os.getenv("WAITLIST_FROM_EMAIL") or "no-reply@localhost").strip()
    stream = (os.getenv("POSTMARK_MESSAGE_STREAM") or "outbound").strip() or "outbound"

    subject = "Confirm your email — Functory Waitlist"

    # ---------- Plain text (friendly + motivating) ----------
    body_txt = (
        "Hey there — welcome to Functory! \n\n"
        "You’re on the waitlist. One quick step to lock your spot:\n"
        f"Confirm your email here:\n{confirm_url}\n\n"
        "After you confirm:\n"
        "- You’ll get early updates and the first invites.\n"
        "- You can jump the line by sharing Functory — your personal link and all details "
        "are on the page right after you confirm.\n\n"
        "If you didn’t request this, just ignore this email.\n\n"
        "— Team Functory\n"
    )

    # ---------- HTML (simple, robust, CTA + “share to get early access”) ----------
    body_html = f"""<!doctype html>
<html>
  <body style="margin:0;padding:0;background:#f6f8fa;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f6f8fa;">
      <tr>
        <td align="center" style="padding:24px;">
          <table role="presentation" width="560" cellspacing="0" cellpadding="0"
                 style="background:#ffffff;border-radius:12px;padding:32px;
                        font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#111;">
            <tr>
              <td style="font-size:20px;font-weight:700;">Confirm your email</td>
            </tr>
            <tr>
              <td style="padding-top:8px;color:#555;line-height:1.6;">
                Thanks for joining the Functory waitlist. Confirm your email to secure your spot.
              </td>
            </tr>
            <tr>
              <td style="padding-top:16px;color:#555;line-height:1.6;">
                After you confirm, you’ll get early updates & first invites. You can also
                <strong>move up the line by sharing Functory</strong> — your personal link and
                all details are shown on the page right after confirmation.
              </td>
            </tr>
            <tr>
              <td style="padding-top:24px;padding-bottom:24px;">
                <a href="{confirm_url}" style="display:inline-block;padding:12px 20px;border-radius:8px;
                   text-decoration:none;background:#0ea5e9;color:#ffffff;font-weight:600;">
                  Confirm email
                </a>
              </td>
            </tr>
            <tr>
              <td style="color:#8a8f98;font-size:12px;line-height:1.5;">
                If the button doesn’t work, copy and paste this URL into your browser:<br>
                <a href="{confirm_url}" style="color:#0ea5e9;">{confirm_url}</a>
              </td>
            </tr>
            <tr>
              <td style="padding-top:24px;color:#8a8f98;font-size:12px;">— The Functory team</td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>"""

    # 1) Postmark API si token dispo
    pm_token = (os.getenv("POSTMARK_SERVER_TOKEN") or "").strip()
    if pm_token:
        try:
            import httpx
            r = httpx.post(
                "https://api.postmarkapp.com/email",
                headers={
                    "Accept": "application/json",
                    "X-Postmark-Server-Token": pm_token,
                },
                json={
                    "From": sender,
                    "To": email,
                    "Subject": subject,
                    "TextBody": body_txt,
                    "HtmlBody": body_html,
                    "MessageStream": stream,
                    "Tag": "waitlist-confirmation",
                },
                timeout=httpx.Timeout(6.0, connect=3.0, read=6.0),
            )
            try:
                r.raise_for_status()
            except Exception:
                print(f"[WAITLIST] Postmark HTTP {r.status_code}: {r.text}", flush=True)
                raise
            return
        except httpx.HTTPStatusError as e:
            body = getattr(e.response, "text", "")
            print(f"[WAITLIST] Postmark status error: {e.response.status_code} | {body}", flush=True)
        except httpx.RequestError as e:
            print(f"[WAITLIST] Postmark network error: {e}", flush=True)
        except Exception as e:
            print(f"[WAITLIST] Postmark unknown error: {e}", flush=True)

    # 2) SMTP : si configuré explicitement, on l'utilise
    host = (os.getenv("SMTP_HOST") or "").strip()
    if host:
        port = int((os.getenv("SMTP_PORT") or "587").strip() or "587")
        user = (os.getenv("SMTP_USER") or "").strip() or None
        pwd  = (os.getenv("SMTP_PASS") or "").strip() or None
        use_tls = (os.getenv("SMTP_TLS") or "1").lower() in ("1","true","yes","on")
        _send_via_smtp(host, port, user, pwd, use_tls, sender, email, subject, body_txt, stream, body_html)
        print(f"[WAITLIST] Email sent via SMTP ({host}:{port})", flush=True)
        return

    # 2bis) Auto-fallback SMTP Postmark si l'API a échoué mais qu'on a un token
    if pm_token:
        try:
            _send_via_smtp("smtp.postmarkapp.com", 587, pm_token, pm_token, True,
                           sender, email, subject, body_txt, stream, body_html)
            print("[WAITLIST] Email sent via Postmark SMTP (auto-fallback)", flush=True)
            return
        except Exception as e:
            print(f"[WAITLIST] Postmark SMTP fallback error: {e}", flush=True)

    # 3) Fallback dev: console
    print("[WAITLIST] No email transport succeeded (API/SMTP). Printing link:", flush=True)
    print(f"[WAITLIST] Confirm {email} -> {confirm_url}", flush=True)

# ========================== ROUTES ============================================

@router.post("/register")
async def register(
    payload: dict = Body(..., example={"email":"alice@example.com","ref": "abc123"}),
    session: AsyncSession = Depends(get_session),
    request: Request = None,
):
    email = _normalize_email(payload.get("email", ""))
    # priorité: body.ref → ?r= → cookie wl_r
    raw_ref = (
        (payload.get("ref") if payload else None)
        or (request.query_params.get("r") if request else None)
        or (request.headers.get("x-referral") if request else None)
        or (request.cookies.get("wl_r") if request else None)
        or ""
    )
    ref = (raw_ref or "").strip() or None
    try:
        print(
          f"[WAITLIST] /register email={email} ref={ref} "
          f"(src body={payload.get('ref') if payload else None} "
          f"query={request.query_params.get('r') if request else None} "
          f"hdr={request.headers.get('x-referral') if request else None} "
          f"cookie={request.cookies.get('wl_r') if request else None})",
          flush=True
        )
    except Exception:
        pass
    if not email or not EMAIL_RE.match(email):
        raise HTTPException(400, "Email invalide")

    entry = await _find_or_create(session, email, ref)
    await session.flush()

    # Bypass si déjà activé OU whitelisted (inclut 'aubourgadrien@gmail.com')
    is_whitelisted = (email in EARLY_ACCESS) or (email == "aubourgadrien@gmail.com")
    is_activated = bool(getattr(entry, "activated_at", None))
    if is_activated or is_whitelisted:
        # Assure un wl_token
        if not getattr(entry, "wl_token", None):
            entry.wl_token = secrets.token_urlsafe(32)

        # NEW: auto-confirm + crédit parrain si première confirmation
        first_confirmation = (getattr(entry, "confirmed_at", None) is None)
        if first_confirmation:
            entry.confirmed_at = utcnow()
            if getattr(entry, "referred_by_code", None):
                cls = _wl_cls()
                ref = (await session.execute(
                    select(cls).where(cls.ref_code == entry.referred_by_code)
                )).scalars().first()
                if ref and ref.id != entry.id:
                    ref.confirmed_referrals = int(getattr(ref, "confirmed_referrals", 0) or 0) + 1
                    # (optionnel) print debug
                    print(f"[WAITLIST] Referral credited: ref={ref.email} +1 (whitelisted/activated path)", flush=True)

        await session.commit()

        # Redirige vers ranking (plus cohérent que forcer OIDC ici)
        redirect_url = _confirm_redirect_path() + f"#wl={entry.wl_token}&ref={entry.ref_code}"
        accept = (request.headers.get("accept") or "").lower() if request else ""
        wants_html = ("text/html" in accept) and ("application/json" not in accept)
        if wants_html:
            return RedirectResponse(redirect_url, status_code=302)
        return {
            "ok": True,
            "redirect_ranking_url": redirect_url,
            "reason": "allowed_direct_login",
            "already_confirmed": True,
        }

    # Déjà confirmé mais pas activé/whitelisted : ne renvoie PAS d'email
    if getattr(entry, "confirmed_at", None):
        # S'assurer d'avoir un wl_token pour permettre /waitlist/profile
        if not getattr(entry, "wl_token", None):
            entry.wl_token = secrets.token_urlsafe(32)
        await session.flush()
        pos = await _compute_position(session, entry)
        share_url = f"{_public_base_url(request).rstrip('/')}/?r={entry.ref_code}"
        await session.commit()

        # NEW: si le client veut du HTML, on redirige direct vers la page ranking/profil
        redirect_url = _confirm_redirect_path() + f"#wl={entry.wl_token}&ref={entry.ref_code}"
        accept = (request.headers.get("accept") or "").lower() if request else ""
        wants_html = ("text/html" in accept) and ("application/json" not in accept)
        if wants_html:
            return RedirectResponse(redirect_url, status_code=302)

        if getattr(entry, "developer", None) is None:
            # Demander l'info "developer" côté front (avec wl_token)
            return {
                "ok": True,
                "status": "confirmed_needs_profile",
                "ask_developer": True,
                "wl_token": entry.wl_token,
                "ref_code": entry.ref_code,
                "confirmed": True,
                "position": pos,
                "share_url": share_url,
                "redirect_ranking_url": redirect_url,
                "message": "You're confirmed. Tell us if you are a developer to tailor your experience.",
            }
        else:
            # Profil déjà complet : afficher seulement le ranking
            return {
                "ok": True,
                "status": "confirmed_profile_complete",
                "developer": bool(getattr(entry, "developer", False)),
                "ref_code": entry.ref_code,
                "confirmed": True,
                "confirmed_referrals": int(getattr(entry, "confirmed_referrals", 0) or 0),
                "position": pos,
                "share_url": share_url,
                "redirect_ranking_url": redirect_url,
                "message": "You're confirmed. Here's your current ranking.",
            }

    # Flux normal: envoi du mail de confirmation (double opt-in)
    tok = _jwt_encode({"purpose":"confirm","wl_id": entry.id, "email": entry.email})
    base = _public_base_url(request).rstrip("/")
    confirm_url = f"{base}/waitlist/confirm?token={tok}"

    await session.commit()

    _send_confirmation_email(entry.email, confirm_url)

    return {
        "ok": True,
        "message": "Vérifie tes emails pour confirmer ton inscription.",
        "ref_code": entry.ref_code,
        "already_confirmed": bool(getattr(entry, "confirmed_at", None)),
    }

@router.get("/confirm")
async def confirm(token: str = Query(...), session: AsyncSession = Depends(get_session)):
    try:
        claims = _jwt_decode(token)
    except Exception as e:
        raise HTTPException(400, f"Token invalide: {e}")

    if claims.get("purpose") != "confirm":
        raise HTTPException(400, "Mauvais token")

    wl_id = claims.get("wl_id")
    email = _normalize_email(claims.get("email") or "")
    cls = _wl_cls()
    row = await session.get(cls, wl_id)
    if not row or row.email != email:
        raise HTTPException(404, "Inscription introuvable")

    first_confirmation = (getattr(row, "confirmed_at", None) is None)
    if first_confirmation:
        row.confirmed_at = utcnow()

    # Provision WL session token (retourné au front pour MAJ developer, voir /me)
    row.wl_token = secrets.token_urlsafe(32)

    # Si parrainage, incrémente le compteur du parrain *lorsque le filleul se confirme*
    if first_confirmation and getattr(row, "referred_by_code", None):
        ref = (await session.execute(
            select(cls).where(cls.ref_code == row.referred_by_code)
        )).scalars().first()
        if ref and ref.id != row.id:
            ref.confirmed_referrals = int(getattr(ref, "confirmed_referrals", 0) or 0) + 1

    await session.commit()

    # Redirige vers la SPA avec wl_token + ref_code dans le hash (facile à lire côté front)
    redir = _confirm_redirect_path()
    frag  = f"#wl={row.wl_token}&ref={row.ref_code}"
    return RedirectResponse(redir + frag, status_code=302)


@router.post("/profile")
async def update_profile(
    wl_token: str = Body(...),
    developer: Optional[bool] = Body(None),
    session: AsyncSession = Depends(get_session),
):
    cls = _wl_cls()
    row = (await session.execute(select(cls).where(cls.wl_token == wl_token))).scalars().first()
    if not row:
        raise HTTPException(401, "Session waitlist invalide")
    if developer is not None:
        row.developer = bool(developer)
        await session.flush()
        await session.commit()
    pos = await _compute_position(session, row) if getattr(row, "confirmed_at", None) else -1
    return {
        "ok": True,
        "developer": getattr(row, "developer", None),
        "ref_code": row.ref_code,
        "confirmed": bool(getattr(row, "confirmed_at", None)),
        "position": pos,
        "confirmed_referrals": int(getattr(row, "confirmed_referrals", 0) or 0),
    }

@router.get("/me")
async def me(wl_token: str = Query(...), session: AsyncSession = Depends(get_session)):
    cls = _wl_cls()
    row = (await session.execute(select(cls).where(cls.wl_token == wl_token))).scalars().first()
    if not row:
        raise HTTPException(401, "Session waitlist invalide")
    pos = await _compute_position(session, row) if getattr(row, "confirmed_at", None) else -1
    return {
        "email": row.email,
        "developer": getattr(row, "developer", None),
        "ref_code": row.ref_code,
        "confirmed": bool(getattr(row, "confirmed_at", None)),
        "confirmed_referrals": int(getattr(row, "confirmed_referrals", 0) or 0),
        "position": pos,
        "share_url": f"{_public_base_url().rstrip('/')}/?r={row.ref_code}",
    }

# --- AJOUTER CI-DESSOUS (p. ex. juste après /me) -----------------------------

from sqlalchemy import select
from sqlalchemy.sql import func

@router.get("/around")
async def around(
    wl_token: str = Query(...),
    k: int = Query(2, ge=1, le=10),                      # k=2 -> 5 visibles max
    session: AsyncSession = Depends(get_session),
):
    cls = _wl_cls()
    me_row = (await session.execute(
        select(cls).where(cls.wl_token == wl_token)
    )).scalars().first()
    if not me_row:
        raise HTTPException(401, "Session waitlist invalide")
    if not getattr(me_row, "confirmed_at", None):
        raise HTTPException(400, "Inscription non confirmée")

    # Rang global (1-based) = row_number() over (refs desc, created_at asc)
    subq = (
        select(
            cls.id.label("id"),
            cls.email.label("email"),
            cls.confirmed_referrals.label("count"),
            func.row_number().over(
                order_by=(cls.confirmed_referrals.desc(), cls.created_at.asc())
            ).label("pos"),
        )
        .where(cls.confirmed_at.isnot(None))
        .subquery("w")
    )

    # Position de l'utilisateur
    my_pos = (await session.execute(
        select(subq.c.pos).where(subq.c.id == me_row.id)
    )).scalar_one()

    lo = max(1, int(my_pos) - k)
    hi = int(my_pos) + k

    rows = (await session.execute(
        select(subq.c.pos, subq.c.email, subq.c.count)
        .where(subq.c.pos.between(lo, hi))
        .order_by(subq.c.pos.asc())
    )).all()

    window = []
    for pos, email, cnt in rows:
        is_me = (int(pos) == int(my_pos))
        window.append({
            "pos": int(pos),
            "who": ("You" if is_me else _mask_email(email)),
            "count": int(cnt or 0),
            "is_me": bool(is_me),
        })

    return {
        "position": int(my_pos),
        "window": window,      # toujours <= 2 au-dessus + me + <= 2 en dessous
    }

@router.get("/leaderboard")
async def leaderboard(limit: int = 10, session: AsyncSession = Depends(get_session)):
    cls = _wl_cls()
    q = (
        select(cls.email, cls.confirmed_referrals)
        .where(cls.confirmed_at.isnot(None))
        .order_by(cls.confirmed_referrals.desc(), cls.created_at.asc())
        .limit(max(1, min(limit, 50)))
    )
    rows = (await session.execute(q)).all()
    return [
        {"who": _mask_email(email), "count": int(count or 0)} for (email, count) in rows
    ]

# « statut complet » (NB: ce path duplique /status ; gardé pour compat)
@router.get("/status")
async def waitlist_status(
    email: str = Query(..., description="email à tester"),
    session: AsyncSession = Depends(get_session),
):
    e = _normalize_email(email)
    allowed = e in EARLY_ACCESS

    cls = _wl_cls()
    row = (await session.execute(select(cls).where(cls.email == e))).scalars().first()

    exists = bool(row)
    confirmed = bool(row and getattr(row, "confirmed_at", None))
    activated = bool(row and getattr(row, "activated_at", None))

    return {
        "email": e,
        "exists": exists,
        "confirmed": confirmed,
        "activated": activated,
        "allowed_login": bool(allowed or activated),
        "ref_code": (row.ref_code if row else None),
    }
