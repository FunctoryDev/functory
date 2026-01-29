# apis/gateway/routes/func.py
"""
Legacy function run routes for gateway API.
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, Header, Request

from core import ApiKey
from core import dep_api_key

from ..config import SERVER_BASE, SERVER_MODE
from ..helpers.auth import enforce_trusted_clients, extract_api_key
from ..helpers.http import http_request
from ..helpers.url import xsk_headers_for
from ..services.run import current_parent_run_id, affinity_for_parent
from apis.filter_rules import filter_json_async, filter_text_async

from fastapi import HTTPException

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


def _dest_path_for_name(namespace: str, name: str) -> str:
    return _base_path(f"/gateway/func/{namespace}/{name}/run")


def _dest_path_for_id(function_id: str) -> str:
    return _base_path(f"/gateway/func/run_id/{function_id}")


@router.post("/local/func/{namespace}/{name}/run", dependencies=[Depends(enforce_trusted_clients)])
async def run_by_name(
    namespace: str,
    name: str,
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    request: Request = None,
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Run a function by namespace/name."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = current_parent_run_id()
    affinity = affinity_for_parent(parent)

    resp = await http_request(
        "POST", f"{SERVER_BASE}{_dest_path_for_name(namespace, name)}",
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    ct = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    if 200 <= resp.status_code < 300:
        if ct == "application/json":
            return await filter_json_async(resp.json())
        return {"ok": True, "value": await filter_text_async(resp.text)}
    try:
        detail = resp.json()
    except Exception:
        detail = resp.text
    if isinstance(detail, dict):
        detail = await filter_json_async(detail)
    elif isinstance(detail, str):
        detail = await filter_text_async(detail)
    raise HTTPException(status_code=resp.status_code, detail=detail)


@router.post("/local/func/run_id/{function_id}", dependencies=[Depends(enforce_trusted_clients)])
async def run_by_id(
    function_id: str,
    body: Dict[str, Any] = Body(default_factory=dict),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Run a function by ID."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    if not api_key:
        raise HTTPException(401, "Missing X-API-Key (or Authorization Bearer)")
    parent = current_parent_run_id()
    affinity = affinity_for_parent(parent)

    resp = await http_request(
        "POST", f"{SERVER_BASE}{_dest_path_for_id(function_id)}",
        headers={**{
            "X-API-Key": api_key,
            "X-Parent-Run-Id": parent or "",
            "X-Affinity-Group": affinity or "",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }, **xsk_headers_for(key_auth, body)},
        json_body=body or {}, params=None
    )
    ct = (resp.headers.get("content-type") or "").split(";")[0].strip().lower()
    if 200 <= resp.status_code < 300:
        if ct == "application/json":
            return await filter_json_async(resp.json())
        return {"ok": True, "value": await filter_text_async(resp.text)}
    try:
        detail = resp.json()
    except Exception:
        detail = resp.text
    if isinstance(detail, dict):
        detail = await filter_json_async(detail)
    elif isinstance(detail, str):
        detail = await filter_text_async(detail)
    raise HTTPException(status_code=resp.status_code, detail=detail)
