# apis/filter_rules.py
import re
import os
import mimetypes
import asyncio
from typing import Any, Optional, Tuple, List
from urllib.parse import urlencode
import traceback

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from core import SessionLocal, FileAsset, utcnow

# ---------- Config pour la génération de download_url ----------
S3_DOWNLOAD_PREFIX = (os.getenv("S3_DOWNLOAD_PREFIX") or "/s3").rstrip("/")
S3_DOWNLOAD_BASE = (os.getenv("S3_DOWNLOAD_BASE") or "").rstrip("/")  # facultatif (pour URL absolue)

# ---------------- S3 URL parsing ----------------
_S3_RX = re.compile(r'^s3://([^/]+)/(.+)$')


def _parse_s3_url(u: str) -> Optional[Tuple[str, str]]:
    if not isinstance(u, str):
        return None
    m = _S3_RX.match(u.strip())
    if not m:
        return None
    bucket, key = m.group(1), m.group(2)
    return bucket, key


# ---------------- Small helpers (tenant/user/content-type) ----------------
def _guess_tenant_user_from_key(object_key: str) -> Optional[Tuple[str, str]]:
    parts = (object_key or "").split("/")
    if len(parts) >= 5 and parts[1] == "function_upload":
        tenant_id = parts[0]
        user_id = parts[4]
        if tenant_id and user_id:
            return tenant_id, user_id
    return None


def _guess_content_type_from_key(object_key: str) -> str:
    fname = os.path.basename(object_key or "")
    ctype, _ = mimetypes.guess_type(fname)
    return ctype or "application/octet-stream"


def _build_download_url(file_id: str, filename: Optional[str]) -> str:
    """
    Construit l'URL de download vers la route `/{file_id}/content`
    (appel de apis/s3_api.py: stream_file_content),
    en respectant S3_DOWNLOAD_PREFIX et éventuellement S3_DOWNLOAD_BASE.
    Ajoute ?disposition=attachment&filename=... si filename est disponible.
    """
    path = f"{S3_DOWNLOAD_PREFIX}/{file_id}/content"
    url = f"{S3_DOWNLOAD_BASE}{path}" if S3_DOWNLOAD_BASE else path

    qs = {}
    if filename:
        qs["disposition"] = "attachment"
        qs["filename"] = filename
    if qs:
        url = f"{url}?{urlencode(qs)}"
    return url


# ------------- Resolve (bucket,key) -> FileAsset.id -------------
async def _resolve_fileasset_id_async(
    bucket: str,
    object_key: str,
    session: Optional[AsyncSession] = None
) -> Optional[str]:
    owns_sess = False
    if session is None:
        session = SessionLocal()
        owns_sess = True

    try:
        # 1) Lookup strict (bucket, object_key)
        q_strict = select(FileAsset.id).where(
            FileAsset.bucket == bucket,
            FileAsset.object_key == object_key
        )
        row = (await session.execute(q_strict)).scalars().first()
        if row:
            return row

        # 2) Fallback: même object_key quel que soit le bucket
        q_loose = select(FileAsset.id).where(FileAsset.object_key == object_key)
        row2 = (await session.execute(q_loose)).scalars().first()
        if row2:
            return row2

        # 3) Pas trouvé → auto-création si on peut déduire tenant/user
        guess = _guess_tenant_user_from_key(object_key)
        if not guess:
            return None

        tenant_id, user_id = guess
        content_type = _guess_content_type_from_key(object_key)

        # Bucket applicatif autorisé en DB : {'public','private','tmp'}
        bucket_db = bucket if bucket in ("public", "private", "tmp") else "private"

        fa = FileAsset(
            tenant_id=tenant_id,
            user_id=user_id,
            bucket=bucket_db,
            object_key=object_key,
            asset_kind="user_upload",
            visibility="private",
            content_type=content_type,
            size_bytes=0,
            status="completed",
            metadata_json={"source": "auto_register_from_filter"},
            tags_json={"s3_bucket": bucket, "s3_key": object_key},
            completed_at=utcnow(),
        )
        session.add(fa)
        try:
            await session.flush()
        except IntegrityError:
            await session.rollback()
            row_retry = (await session.execute(q_strict)).scalars().first()
            if row_retry:
                if owns_sess:
                    await session.commit()
                return row_retry
            # Très rare: retenter avec clé fallback
            alt_key = f"{object_key}.dup-{asyncio.get_running_loop().time():.6f}"
            fa = FileAsset(
                tenant_id=tenant_id,
                user_id=user_id,
                bucket=bucket_db,
                object_key=alt_key,
                asset_kind="user_upload",
                visibility="private",
                content_type=content_type,
                size_bytes=0,
                status="completed",
                metadata_json={"source": "auto_register_from_filter", "note": "dedupe-fallback"},
                tags_json={"s3_bucket": bucket, "s3_key": object_key},
                completed_at=utcnow(),
            )
            session.add(fa)
            await session.flush()

        if owns_sess:
            await session.commit()
        return fa.id

    except Exception:
        traceback.print_exc()
        return None
    finally:
        if owns_sess:
            try:
                await session.close()
            except Exception:
                pass


def _resolve_fileasset_id_blocking(bucket: str, object_key: str) -> Optional[str]:
    try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
            return None
    except RuntimeError:
        pass
    try:
        out = asyncio.run(_resolve_fileasset_id_async(bucket, object_key))
        return out
    except Exception:
        traceback.print_exc()
        return None


# ------------- Regex (allow fields between url & presigned_url) -------------
# Contrainte « même objet » : pas de '{' ou '}' entre les deux clés.
_PAIR_URL_THEN_PSU = re.compile(
    r'("url"\s*:\s*")(?P<url>[^"]+)(")(?P<mid>[^{}]*?)("presigned_url"\s*:\s*")(?P<psu>[^"]*)(")',
    re.IGNORECASE | re.DOTALL,
)
_PAIR_PSU_THEN_URL = re.compile(
    r'("presigned_url"\s*:\s*")(?P<psu>[^"]*)(")(?P<mid>[^{}]*?)("url"\s*:\s*")(?P<url>[^"]+)(")',
    re.IGNORECASE | re.DOTALL,
)

# NEW: mono-champ 'url' s3://… (utile quand presigned_url n'est pas dans le même chunk)
_SINGLE_URL = re.compile(
    r'("url"\s*:\s*")(?P<url>s3://[^"]+)(")',
    re.IGNORECASE | re.DOTALL,
)

# Extraction opportuniste d’un nom de fichier depuis le segment intermédiaire
def _extract_filename_from_mid(mid: str) -> Optional[str]:
    try:
        m = re.search(r'"filename"\s*:\s*"([^"]+)"', mid)
        if m:
            return m.group(1)
        m = re.search(r'"name"\s*:\s*"([^"]+)"', mid)
        if m:
            return m.group(1)
        m = re.search(r'"object_key"\s*:\s*"([^"]+)"', mid)
        if m:
            fn = os.path.basename(m.group(1))
            return fn
        m = re.search(r'"key"\s*:\s*"([^"]+)"', mid)
        if m:
            fn = os.path.basename(m.group(1))
            return fn
    except Exception:
        traceback.print_exc()
    return None


def _sub_url_then_psu_sync(m: re.Match) -> str:
    url = m.group("url"); psu_before = m.group("psu"); mid = m.group("mid")
    parsed = _parse_s3_url(url)
    rep_psu = psu_before
    rep_url = url
    if parsed:
        bkt, key = parsed
        file_id = _resolve_fileasset_id_blocking(bkt, key)
        if file_id:
            rep_psu = file_id
            rep_url = _build_download_url(file_id, None)
    out = f'"url": "{rep_url}"{mid}"presigned_url": "{rep_psu}"'
    return out


def _sub_psu_then_url_sync(m: re.Match) -> str:
    url = m.group("url"); psu_before = m.group("psu"); mid = m.group("mid")
    parsed = _parse_s3_url(url)
    rep_psu = psu_before
    rep_url = url
    if parsed:
        bkt, key = parsed
        file_id = _resolve_fileasset_id_blocking(bkt, key)
        if file_id:
            rep_psu = file_id
            rep_url = _build_download_url(file_id, None)
    out = f'"presigned_url": "{rep_psu}"{mid}"url": "{rep_url}"'
    return out


# NEW: remplacement sync mono-champ url
def _sub_single_url_sync(m: re.Match) -> str:
    s3url = m.group("url")
    rep_url = s3url
    parsed = _parse_s3_url(s3url)
    if parsed:
        bkt, key = parsed
        file_id = _resolve_fileasset_id_blocking(bkt, key)
        if file_id:
            rep_url = _build_download_url(file_id, None)
    out = f'"url": "{rep_url}"'
    return out


async def _replace_pairs_async(txt: str, session: Optional[AsyncSession] = None) -> str:
    async def _replace_one(text: str, pat: re.Pattern, order: str) -> str:
        out: List[str] = []
        last = 0
        for m in pat.finditer(text):
            out.append(text[last:m.start()])
            url = m.group("url")
            psu_before = m.group("psu")
            mid = m.group("mid")

            rep_psu = psu_before
            rep_url = url

            parsed = _parse_s3_url(url)
            if parsed:
                bkt, key = parsed
                file_id = await _resolve_fileasset_id_async(bkt, key, session=session)
                if file_id:
                    rep_psu = file_id
                    filename = _extract_filename_from_mid(mid)
                    rep_url = _build_download_url(file_id, filename)

            if order == "URL_THEN_PSU":
                out.append(f'"url": "{rep_url}"{mid}"presigned_url": "{rep_psu}"')
            else:
                out.append(f'"presigned_url": "{rep_psu}"{mid}"url": "{rep_url}"')
            last = m.end()
        out.append(text[last:])
        res = "".join(out)
        return res

    # (ligne inchangée fonctionnellement)
    txt = await _replace_pairs_async._replace_one(txt, _PAIR_URL_THEN_PSU, "URL_THEN_PSU") if False else await _replace_one(txt, _PAIR_URL_THEN_PSU, "URL_THEN_PSU")
    txt = await _replace_one(txt, _PAIR_PSU_THEN_URL, "PSU_THEN_URL")
    return txt


# NEW: remplacement async mono-champ url
async def _replace_single_url_async(txt: str, session: Optional[AsyncSession] = None) -> str:
    out: List[str] = []
    last = 0
    for m in _SINGLE_URL.finditer(txt):
        out.append(txt[last:m.start()])
        s3url = m.group("url")
        rep_url = s3url
        parsed = _parse_s3_url(s3url)
        if parsed:
            bkt, key = parsed
            file_id = await _resolve_fileasset_id_async(bkt, key, session=session)
            if file_id:
                rep_url = _build_download_url(file_id, None)
        out.append(f'"url": "{rep_url}"')
        last = m.end()
    out.append(txt[last:])
    res = "".join(out)
    return res


# ------------- Static masking rules -------------
RAW_RULES: list[tuple[str, str]] = [
    (r'(?i)\bpassword\s*:\s*\S+', 'password: [REDACTED]'),
    (r'(?i)\bauthorization\s*:\s*Bearer\s+[A-Za-z0-9._-]+', 'Authorization: Bearer ***REDACTED***'),
    (r'\bsk-[A-Za-z0-9]{16,}\b', 'sk-***REDACTED***'),
    (r'(?i)\b(api[_-]?key|secret)\s*[:=]\s*[^\s,;]+', r'\1: [REDACTED]'),
    (r'(?i)\bemail\s*:\s*[^,\s<>"]+@[^,\s<>"]+', 'email: [REDACTED]'),
]
COMPILED_RULES: list[tuple[re.Pattern, str]] = [(re.compile(p), r) for p, r in RAW_RULES]


# ------------- Public API -------------
def filter_text(txt: str) -> str:
    """
    Synchronous. Si une event loop tourne, la recherche DB est ignorée.
    Préférer `await filter_text_async(...)` côté FastAPI.
    """
    if not isinstance(txt, str):
        return txt
    

    # autorise des champs intermédiaires mais dans le même objet JSON
    txt, _ = _PAIR_URL_THEN_PSU.subn(_sub_url_then_psu_sync, txt)
    txt, _ = _PAIR_PSU_THEN_URL.subn(_sub_psu_then_url_sync, txt)
    # NEW: mono-champ 'url' s3://… → /s3/<id>/download
    txt, _ = _SINGLE_URL.subn(_sub_single_url_sync, txt)

    out = txt
    for pat, repl in COMPILED_RULES:
        out = pat.sub(repl, out)
    return out


async def filter_text_async(txt: str, session: Optional[AsyncSession] = None) -> str:
    """
    Asynchronous : fait les requêtes DB correctement et supporte les champs non-adjacents.
    """
    print("oui ca passe")
    if not isinstance(txt, str):
        return txt

    txt = await _replace_pairs_async(txt, session=session)
    # NEW: mono-champ 'url' s3://… (utile quand 'presigned_url' n’est pas dans le même chunk)
    txt = await _replace_single_url_async(txt, session=session)

    out = txt
    for pat, repl in COMPILED_RULES:
        out = pat.sub(repl, out)
    return out


async def filter_json_async(obj: Any, session: Optional[AsyncSession] = None) -> Any:
    if isinstance(obj, dict):
        # Si on a 'url' (S3) → remplace 'url' par download URL
        if "url" in obj and isinstance(obj["url"], str):
            parsed = _parse_s3_url(obj["url"])
            if parsed:
                bkt, key = parsed
                file_id = await _resolve_fileasset_id_async(bkt, key, session=session)
                if file_id:
                    # (A) Optionnel : si le champ existe, on continue de remplacer presigned_url par file_id
                    if "presigned_url" in obj:
                        obj["presigned_url"] = file_id
                    # (B) Remplace la valeur de 'url' par l’URL de download
                    filename = (
                        obj.get("filename")
                        or obj.get("name")
                        or os.path.basename(obj.get("object_key") or obj.get("key") or "")
                        or None
                    )
                    obj["url"] = _build_download_url(file_id, filename)

        # Recurse
        for k, v in list(obj.items()):
            obj[k] = await filter_json_async(v, session=session)
        return obj

    if isinstance(obj, list):
        return [await filter_json_async(x, session=session) for x in obj]

    if isinstance(obj, str):
        return await filter_text_async(obj, session=session)

    return obj


def filter_json(obj: Any) -> Any:
    try:
        loop = asyncio.get_running_loop()
        if loop.is_running():
            return _filter_json_no_lookup(obj)
    except RuntimeError:
        pass
    try:
        return asyncio.run(filter_json_async(obj))
    except Exception:
        traceback.print_exc()
        return obj


def _filter_json_no_lookup(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _filter_json_no_lookup(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_filter_json_no_lookup(x) for x in obj]
    if isinstance(obj, str):
        return filter_text(obj)
    return obj
