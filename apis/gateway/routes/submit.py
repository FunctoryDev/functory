# apis/gateway/routes/submit.py
"""
Submit routes for gateway API - main execution endpoints.
"""
from __future__ import annotations

import base64
import io
import os
import re
import zipfile
from datetime import timedelta
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import (
    ApiKey, FunctionVersion, FunctionMonetization, DemoToken, AnonIpAllowance,
    get_session, utcnow, SETTINGS, hash_ip, hash_ua,
)
from core import dep_api_key
from core.billing import tokens_balance

from ..config import (
    SERVER_BASE, SERVER_MODE, DEMO_ENABLED, DEMO_UPSTREAM_API_KEY,
)
from ..helpers.auth import enforce_trusted_clients, extract_api_key, lookup_api_key
from ..helpers.s3 import load_bundle_from_function_ref
from ..helpers.http import (
    http_request, forward_json, forward_stream,
)
from ..helpers.url import xsk_headers_for, rewrite_output_urls_for_client
from ..helpers.pyshim import (
    maybe_inject_pyshim, maybe_inject_pyshim_zip, maybe_inject_pyshim_code,
)
from ..services.run import (
    create_run, mark_started, mark_finished,
    current_parent_run_id, affinity_for_parent, resolve_executor,
)
from ..services.files import ingest_files_from_result
from ..services.logs import RunLogRecorder
from ..services.bundle import hydrate_env_from_bundle_zip_in_body
from ..services.debug import debug_print_submit_payload
from apis.filter_rules import filter_json_async, filter_text_async


router = APIRouter()


def _base_path(path_gateway: str, path_direct: Optional[str] = None) -> str:
    """Choose destination path based on SERVER_MODE."""
    if SERVER_MODE == "gateway":
        return path_gateway
    if path_direct is None:
        if path_gateway.startswith("/gateway"):
            return "/api/v0" + path_gateway[len("/gateway"):]
        return path_gateway
    return path_direct


def _http_400(msg: str) -> HTTPException:
    return HTTPException(status_code=400, detail=msg)


def _b64_check_and_peek_zip(b64: str) -> zipfile.ZipFile:
    """Validate and return a ZipFile from base64."""
    try:
        raw = base64.b64decode(b64, validate=True)
    except Exception:
        raise _http_400("Invalid 'bundle_zip_b64': not valid base64.")
    try:
        bio = io.BytesIO(raw)
        zf = zipfile.ZipFile(bio, "r")
        zf.testzip()
        return zf
    except Exception:
        raise _http_400("Invalid 'bundle_zip_b64': payload is not a readable ZIP archive.")


def _files_iter_from_body(b: Dict[str, Any]):
    """Iterate over files from body."""
    files_list = []
    if isinstance(b.get("files"), list):
        files_list = b["files"]
    elif isinstance(b.get("bundle"), list):
        files_list = b["bundle"]

    for idx, f in enumerate(files_list):
        if not isinstance(f, dict):
            raise _http_400(f"Invalid files[{idx}]: expected an object.")
        path = f.get("path") or f.get("name") or f.get("filename")
        if not path or not isinstance(path, str):
            raise _http_400(f"Invalid files[{idx}]: missing 'path' (or 'name'/'filename').")
        if "content_b64" in f and isinstance(f["content_b64"], str):
            try:
                data = base64.b64decode(f["content_b64"], validate=True)
            except Exception:
                raise _http_400(f"Invalid files[{idx}].content_b64: not valid base64.")
        elif "content" in f and isinstance(f["content"], str):
            data = f["content"].encode("utf-8")
        elif "code" in f and isinstance(f["code"], str):
            data = f["code"].encode("utf-8")
        else:
            raise _http_400(f"Invalid files[{idx}]: provide 'content' (str) or 'content_b64' (b64) or 'code' (str).")
        yield (path, data)


async def _maybe_resolve_function_bundle(session: AsyncSession, b: Dict[str, Any]) -> Dict[str, Any]:
    """
    If function_id or function_version_id is provided, load the published bundle from S3.
    """
    if not isinstance(b, dict):
        return b
    fn_id = b.get("function_id")
    fv_id = b.get("function_version_id")
    if not fn_id and not fv_id:
        return b

    bundle_b64, entry = await load_bundle_from_function_ref(
        session,
        function_id=str(fn_id) if fn_id else None,
        function_version_id=str(fv_id) if fv_id else None,
    )

    nb = dict(b)
    nb["bundle_zip_b64"] = bundle_b64
    nb["entrypoint"] = nb.get("entrypoint") or entry or "main.py"
    for k in ("files", "bundle", "code", "pyproject"):
        nb.pop(k, None)
    return nb


def _coerce_to_bundle_zip_b64(b: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure body has 'bundle_zip_b64' + 'entrypoint'."""
    if not isinstance(b, dict):
        raise _http_400("Request body must be a JSON object.")

    # Already a ZIP
    if isinstance(b.get("bundle_zip_b64"), str):
        zf = _b64_check_and_peek_zip(b["bundle_zip_b64"])
        entry = b.get("entrypoint")
        if not entry or not isinstance(entry, str) or not entry.strip():
            names = zf.namelist()
            entry = "main.py" if "main.py" in names else next((n for n in names if n.lower().endswith(".py")), None)
            if not entry:
                raise _http_400("Missing 'entrypoint' and no *.py file found in bundle_zip_b64.")
        nb = dict(b)
        nb["entrypoint"] = entry
        return nb

    # Build from files/bundle/code/pyproject
    items: list[tuple[str, bytes]] = []
    for path, data in _files_iter_from_body(b):
        items.append((path, data))

    code_txt = b.get("code")
    entry_hint = b.get("entrypoint")
    if isinstance(code_txt, str):
        ep = entry_hint if (isinstance(entry_hint, str) and entry_hint.strip()) else "main.py"
        items.append((ep, code_txt.encode("utf-8")))

    if isinstance(b.get("pyproject"), str) and b["pyproject"].strip():
        already = any(p.lower().endswith("pyproject.toml") for p, _ in items)
        if not already:
            items.append(("pyproject.toml", b["pyproject"].encode("utf-8")))

    if not items:
        raise _http_400("No executable content provided. Supply 'bundle_zip_b64' or 'files[]' or 'code'.")

    entry = b.get("entrypoint")
    if not entry or not isinstance(entry, str) or not entry.strip():
        paths = [p for p, _ in items]
        if "main.py" in paths:
            entry = "main.py"
        else:
            first_py = next((p for p in paths if p.lower().endswith(".py")), None)
            if first_py:
                entry = first_py
            else:
                has_inline_code = isinstance(code_txt, str)
                if not has_inline_code:
                    raise _http_400("No Python entrypoint found. Add a *.py file or set 'entrypoint'.")
                entry = "main.py"

    bio = io.BytesIO()
    try:
        with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for path, data in items:
                zf.writestr(path, data)
    except Exception as e:
        raise _http_400(f"Failed to build ZIP from provided files: {e}")

    bundle_b64 = base64.b64encode(bio.getvalue()).decode("ascii")
    nb = dict(b)
    nb["bundle_zip_b64"] = bundle_b64
    nb["entrypoint"] = entry
    for k in ("files", "bundle", "code"):
        nb.pop(k, None)
    return nb


@router.post("/gateway/submit", dependencies=[Depends(enforce_trusted_clients)])
async def local_submit(
    body: Dict[str, Any] = Body(default_factory=dict),
    stream: bool = Query(default=False),
    editor_pid_qs: Optional[str] = Query(default=None, alias="editor_pid"),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    session: AsyncSession = Depends(get_session),
    request: Request = None,
):
    """
    Main submit endpoint. Accepts multiple input formats:
      - bundle_zip_b64: base64 ZIP
      - files[]: [{path|name|filename, content|content_b64|code}, ...]
      - bundle[]: alias for files[]
      - code: inline string
      - pyproject: string
      - function_id / function_version_id: load published bundle from S3
    """
    print(f"[PAYLOADO] /gateway/submit stream={stream} keys={(list(body.keys()) if isinstance(body, dict) else [])} has_zip={bool(isinstance(body, dict) and 'bundle_zip_b64' in body)} zip_len={len((body.get('bundle_zip_b64') if isinstance(body, dict) else '') or '')} files_count={len(((body.get('files') if isinstance(body, dict) else None) or (body.get('bundle') if isinstance(body, dict) else None) or []))} has_code={bool(isinstance(body, dict) and isinstance(body.get('code'), str))} code_len={len((body.get('code') if isinstance(body, dict) else '') or '')} entrypoint={(body.get('entrypoint') if isinstance(body, dict) else None)!r} fn_id={(body.get('function_id') if isinstance(body, dict) else None)!r} fv_id={(body.get('function_version_id') if isinstance(body, dict) else None)!r}")

    # Editor marker detection
    try:
        if isinstance(body, dict):
            pm = (body.get("publish_meta") or body.get("publishMeta") or {}) if isinstance(body.get("publish_meta") or body.get("publishMeta"), dict) else {}
            editor_pid = (
                body.get("editor_project_id")
                or body.get("editorProjectId")
                or editor_pid_qs
                or (pm.get("repoId") if isinstance(pm, dict) else None)
                or (pm.get("project_id") if isinstance(pm, dict) else None)
                or (pm.get("projectId") if isinstance(pm, dict) else None)
            )
            if not editor_pid and request is not None:
                hdr_pid = request.headers.get("X-Editor-Project-Id")
                if hdr_pid:
                    editor_pid = hdr_pid
            if not editor_pid and request is not None:
                editor_pid = request.query_params.get("editor_pid") or editor_pid
            if editor_pid and not body.get("editor_project_id"):
                body["editor_project_id"] = str(editor_pid)
                body.setdefault("editor_source", "editor")
                print(f"[debug] /gateway/submit editor marker injected → editor_project_id={body['editor_project_id']!r}")
    except Exception as e:
        print(f"[debug] /gateway/submit editor marker detection failed: {e}")

    # Auth
    provided_key = extract_api_key(x_api_key, authorization)
    key_auth: Optional[ApiKey] = None
    upstream_api_key: Optional[str] = provided_key
    is_demo = False

    if provided_key:
        key_auth = await lookup_api_key(session, provided_key)
        if not key_auth:
            raise HTTPException(401, "Invalid or inactive API key")
    else:
        if not (DEMO_ENABLED and DEMO_UPSTREAM_API_KEY):
            raise HTTPException(401, "Missing API key")
        ip = request.client.host if (request and request.client) else "0.0.0.0"
        ua = (request.headers.get("user-agent") or "")
        ip_h, ua_h = hash_ip(ip), hash_ua(ua)
        now = utcnow()
        per_run = SETTINGS.demo_tokens_per_run

        dt: Optional[DemoToken] = (await session.execute(
            select(DemoToken)
            .where(
                DemoToken.ip_hash == ip_h,
                DemoToken.revoked == False,
                DemoToken.expires_at > now
            )
            .order_by(DemoToken.created_at.desc())
        )).scalars().first()

        if (not dt) or int(dt.tokens_left or 0) < int(per_run):
            aa = await session.get(AnonIpAllowance, ip_h)
            if not aa:
                aa = AnonIpAllowance(ip_hash=ip_h, granted_tokens_total=0, claims_count=0, first_claim_at=now)
                session.add(aa)
                await session.flush()
            cap = int(SETTINGS.demo_ip_total_cap_tokens or 0)
            if int(aa.granted_tokens_total or 0) >= cap:
                raise HTTPException(402, "Quota demo IP atteint. Connectez-vous pour continuer.")
            grant = min(int(SETTINGS.demo_claim_grant_tokens or 0), cap - int(aa.granted_tokens_total or 0))
            dt = DemoToken(
                ip_hash=ip_h, ua_hash=ua_h, tokens_granted=grant, tokens_left=max(0, grant - per_run),
                created_at=now, expires_at=now + timedelta(days=int(SETTINGS.demo_token_ttl_days or 0)), revoked=False
            )
            aa.granted_tokens_total = int(aa.granted_tokens_total or 0) + grant
            aa.claims_count = int(aa.claims_count or 0) + 1
            aa.last_claim_at = now
            session.add(dt)
        else:
            dt.tokens_left = int(dt.tokens_left or 0) - int(per_run)
        dt.last_used_at = now
        await session.commit()

        upstream_api_key = DEMO_UPSTREAM_API_KEY
        key_auth = await lookup_api_key(session, upstream_api_key)
        if not key_auth:
            raise HTTPException(500, "DEMO_UPSTREAM_API_KEY invalide (introuvable/expirée).")
        is_demo = True

    is_id_call = isinstance(body, dict) and bool(
        (body.get("function_id") or body.get("function_version_id"))
    )

    # Check balance against price_fixed_tokens BEFORE running (only for function calls, not demo)
    if is_id_call and key_auth and key_auth.user_id and not is_demo:
        fn_id_check = body.get("function_id") if isinstance(body, dict) else None
        if fn_id_check:
            fm_check = (await session.execute(
                select(FunctionMonetization).where(FunctionMonetization.function_id == fn_id_check)
            )).scalars().first()
            if fm_check:
                price_fixed = int(fm_check.price_fixed_tokens or 0)
                if price_fixed > 0:
                    user_balance = await tokens_balance(session, key_auth.user_id)
                    if user_balance < price_fixed:
                        raise HTTPException(
                            402,
                            detail={
                                "error": "insufficient_balance",
                                "message": f"Insufficient token balance. You need at least {price_fixed} tokens but your balance is {user_balance} tokens.",
                                "balance": user_balance,
                                "required": price_fixed,
                                "shortfall": price_fixed - user_balance,
                            }
                        )

    # Resolve function bundle
    try:
        body = await _maybe_resolve_function_bundle(session, body or {})
    except HTTPException:
        raise
    except Exception as e:
        raise _http_400(f"Failed to resolve function bundle: {e}")

    # Backfill function_id from function_version_id
    try:
        if isinstance(body, dict) and not body.get("function_id"):
            fv_id = body.get("function_version_id") or body.get("functionVersionId")
            if isinstance(fv_id, str) and fv_id.strip():
                fid = (
                    await session.execute(
                        select(FunctionVersion.function_id).where(FunctionVersion.id == fv_id.strip())
                    )
                ).scalar_one_or_none()
                if fid:
                    body["function_id"] = fid
    except Exception as e:
        print(f"[debug] /gateway/submit backfill function_id failed: {e}")

    # Normalize to bundle_zip_b64
    try:
        body = _coerce_to_bundle_zip_b64(body or {})
    except HTTPException:
        raise
    except Exception as e:
        raise _http_400(f"Failed to normalize submit payload: {e}")

    body = hydrate_env_from_bundle_zip_in_body(body)

    # Pyshim injection
    try:
        if isinstance(body, dict) and "bundle_zip_b64" in body:
            body = maybe_inject_pyshim_zip(body)
        else:
            body = maybe_inject_pyshim(body)
            if isinstance(body, dict) and isinstance(body.get("code"), str):
                body = maybe_inject_pyshim_code(body)
    except Exception as e:
        print(f"[debug] /gateway/submit pyshim injection failed (ignored): {e}")

    # Debug
    try:
        ed_dbg = (body.get("editor_project_id") or body.get("editorProjectId")) if isinstance(body, dict) else None
        if ed_dbg:
            print(f"[debug] /gateway/submit editor_project_id={ed_dbg!r} (will be snapshotted into run)")
        debug_print_submit_payload(body, tag="/gateway/submit")
    except Exception:
        try:
            import json as _json
            print(f"[debug] /gateway/submit raw (fallback):\n{_json.dumps(body)[:4000]}")
        except Exception:
            print(f"[debug] /gateway/submit raw (fallback):\n{str(body)[:4000]}")

    # Create run
    run = await create_run(session, key=key_auth, body=body, request=request)
    if is_demo:
        run.api_key_id = None
        await session.commit()

    # Forward to upstream
    parent = current_parent_run_id()
    affinity = affinity_for_parent(parent)
    path = _base_path("/gateway/submit")
    params = {"stream": str(bool(stream)).lower()}
    executor = resolve_executor(request, body if isinstance(body, dict) else {})

    try:
        params_json = dict(run.parameters or {})
        params_json["_executor"] = executor
        run.parameters = params_json
        await session.flush()
    except Exception as e:
        print(f"[debug] /gateway/submit: unable to snapshot executor for run {run.id}: {e}")

    xsk = xsk_headers_for(key_auth, body)
    if is_id_call:
        xsk["X-SK-Output-Target"] = "tmp"
    else:
        xsk.setdefault("X-SK-Output-Target", os.getenv("DEFAULT_OUTPUT_TARGET", "tmp"))

    if executor == "modal":
        from apis.modal_executor import run_modal_executor
        return await run_modal_executor(
            body=body,
            session=session,
            key_auth=key_auth,
            request=request,
            stream=stream,
            upstream_api_key=upstream_api_key,
            SERVER_BASE=SERVER_BASE,
            xsk=xsk,
            run=run,
            is_id_call=is_id_call,
            params=params,
        )
    else:
        if stream:
            # Get pricing info for balance monitoring
            price_fixed = 0
            price_per_sec = 0
            if run.function_id:
                fm = (await session.execute(
                    select(FunctionMonetization).where(FunctionMonetization.function_id == run.function_id)
                )).scalars().first()
                if fm:
                    price_fixed = int(fm.price_fixed_tokens or 0)
                    price_per_sec = int(fm.price_per_second_tokens or 0)

            return await forward_stream(
                "POST",
                path,
                api_key=upstream_api_key or "",
                body=body or {},
                params=params,
                parent_run=parent,
                affinity=affinity,
                run_id=run.id,
                tenant_id=key_auth.tenant_id,
                user_id=key_auth.user_id,
                extra_headers=xsk,
                key_auth=key_auth,
                request=request,
                mark_started_fn=mark_started,
                mark_finished_fn=mark_finished,
                run_log_recorder_class=RunLogRecorder,
                price_fixed_tokens=price_fixed,
                price_per_second_tokens=price_per_sec,
            )
        else:
            await mark_started(session, run.id, key_auth.tenant_id)
            try:
                resp = await forward_json(
                    "POST",
                    path,
                    api_key=upstream_api_key or "",
                    body=body or {},
                    params=params,
                    parent_run=parent,
                    affinity=affinity,
                    extra_headers=xsk,
                )
                try:
                    registered = await ingest_files_from_result(
                        session,
                        tenant_id=key_auth.tenant_id,
                        user_id=key_auth.user_id,
                        run_id=run.id,
                        result=resp,
                        default_visibility=("tmp" if is_id_call else "public"),
                    )
                    if registered:
                        resp.setdefault("meta", {})["registered_file_ids"] = registered
                except Exception as e:
                    print(f"[files] ingest failed for run {run.id}: {e}")
                resp = await rewrite_output_urls_for_client(session, key_auth, request, resp)
                await mark_finished(session, run.id, key_auth.tenant_id, ok=True)
                return JSONResponse(resp)
            except HTTPException as e:
                await mark_finished(session, run.id, key_auth.tenant_id, ok=False, error=e.detail)
                raise


@router.post("/gateway/submit-file", dependencies=[Depends(enforce_trusted_clients)])
async def local_submit_file(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Submit a single file."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = current_parent_run_id()
    affinity = affinity_for_parent(parent)
    resp = await http_request(
        "POST", f"{SERVER_BASE}{_base_path('/gateway/submit-file')}",
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    return JSONResponse(await filter_json_async(resp.json()))


@router.post("/gateway/submit-bundle", dependencies=[Depends(enforce_trusted_clients)])
async def local_submit_bundle(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Submit a bundle."""
    body = maybe_inject_pyshim(body)
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = current_parent_run_id()
    affinity = affinity_for_parent(parent)
    resp = await http_request(
        "POST", f"{SERVER_BASE}{_base_path('/gateway/submit-bundle')}",
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    return JSONResponse(await filter_json_async(resp.json()))


@router.post("/gateway/submit-func", dependencies=[Depends(enforce_trusted_clients)])
async def local_submit_func(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Submit a function."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = current_parent_run_id()
    affinity = affinity_for_parent(parent)
    resp = await http_request(
        "POST", f"{SERVER_BASE}{_base_path('/gateway/submit-func')}",
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    return JSONResponse(await filter_json_async(resp.json()))


@router.post("/gateway/submit-main-bundle", dependencies=[Depends(enforce_trusted_clients)])
async def local_submit_main_bundle(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
    request: Request = None,
):
    """Submit a main bundle."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")

    parent = current_parent_run_id()
    affinity = affinity_for_parent(parent)
    path = _base_path("/gateway/submit-main-bundle")

    # Pyshim injection + debug
    try:
        if isinstance(body, dict) and "bundle_zip_b64" in body:
            body = maybe_inject_pyshim_zip(body)
        else:
            body = maybe_inject_pyshim(body)
            if isinstance(body, dict) and isinstance(body.get("code"), str):
                body = maybe_inject_pyshim_code(body)
        debug_print_submit_payload(body, tag="/gateway/submit-main-bundle")
    except Exception as e:
        print(f"[debug] /gateway/submit-main-bundle pyshim/debug failed: {e}")

    run = await create_run(session, key=key_auth, body=body, request=request)

    await mark_started(session, run.id, key_auth.tenant_id)
    try:
        resp = await forward_json(
            "POST", path,
            api_key=api_key, body=body or {}, params=None,
            parent_run=parent, affinity=affinity,
            extra_headers=xsk_headers_for(key_auth, body),
        )

        try:
            registered = await ingest_files_from_result(
                session,
                tenant_id=key_auth.tenant_id,
                user_id=key_auth.user_id,
                run_id=run.id,
                result=resp,
            )
            if registered:
                resp.setdefault("meta", {})["registered_file_ids"] = registered
        except Exception as e:
            print(f"[files] ingest failed for run {run.id}: {e}")

        await mark_finished(session, run.id, key_auth.tenant_id, ok=True)
        return JSONResponse(resp)
    except HTTPException as e:
        await mark_finished(session, run.id, key_auth.tenant_id, ok=False, error=e.detail)
        raise


@router.post("/gateway/submit-main-file", dependencies=[Depends(enforce_trusted_clients)])
async def local_submit_main_file(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
    session: AsyncSession = Depends(get_session),
    request: Request = None,
):
    """Submit a main file."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")

    parent = current_parent_run_id()
    affinity = affinity_for_parent(parent)
    path = _base_path("/gateway/submit-main-file")

    # Pyshim injection + debug
    try:
        if isinstance(body, dict) and "bundle_zip_b64" in body:
            body = maybe_inject_pyshim_zip(body)
        else:
            body = maybe_inject_pyshim(body)
            if isinstance(body, dict) and isinstance(body.get("code"), str):
                body = maybe_inject_pyshim_code(body)
        debug_print_submit_payload(body, tag="/gateway/submit-main-file")
    except Exception as e:
        print(f"[debug] /gateway/submit-main-file pyshim/debug failed: {e}")

    run = await create_run(session, key=key_auth, body=body, request=request)

    await mark_started(session, run.id, key_auth.tenant_id)
    try:
        resp = await http_request(
            "POST", f"{SERVER_BASE}{path}",
            headers={**{
                "X-API-Key": api_key,
                "X-Parent-Run-Id": parent or "",
                "X-Affinity-Group": affinity or "",
                "Content-Type": "application/json",
                "Accept": "application/json",
            }, **xsk_headers_for(key_auth, body)},
            json_body=body or {}, params=None
        )
        resp_json = await filter_json_async(resp.json())

        try:
            registered = await ingest_files_from_result(
                session,
                tenant_id=key_auth.tenant_id,
                user_id=key_auth.user_id,
                run_id=run.id,
                result=resp_json,
            )
            if registered:
                resp_json.setdefault("meta", {})["registered_file_ids"] = registered
        except Exception as e:
            print(f"[files] ingest failed for run {run.id}: {e}")
        resp_json = await rewrite_output_urls_for_client(session, key_auth, request, resp_json)
        await mark_finished(session, run.id, key_auth.tenant_id, ok=True)
        return JSONResponse(resp_json)
    except HTTPException as e:
        await mark_finished(session, run.id, key_auth.tenant_id, ok=False, error=e.detail)
        raise


@router.post("/gateway/push-golden", dependencies=[Depends(enforce_trusted_clients)])
async def local_push_golden(
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Push a golden image."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = current_parent_run_id()
    affinity = affinity_for_parent(parent)
    return JSONResponse(await forward_json("POST", _base_path("/gateway/push-golden"), api_key=api_key, body=body or {}, parent_run=parent, affinity=affinity))
