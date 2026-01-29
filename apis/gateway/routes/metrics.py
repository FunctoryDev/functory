# apis/gateway/routes/metrics.py
"""
Ray metrics and insights routes for gateway API.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header, Query

from core import ApiKey
from core import dep_api_key

from ..config import SERVER_MODE
from ..helpers.auth import enforce_trusted_clients, extract_api_key
from ..helpers.http import forward_json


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


@router.get("/gateway/ray/workers/summary", dependencies=[Depends(enforce_trusted_clients)])
async def local_workers_summary(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Get Ray workers summary."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    return await forward_json("GET", _base_path("/gateway/ray/workers/summary"), api_key=api_key)


@router.get("/gateway/ray/workers/counts", dependencies=[Depends(enforce_trusted_clients)])
async def local_workers_counts(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Get Ray workers counts."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    return await forward_json("GET", _base_path("/gateway/ray/workers/counts"), api_key=api_key)


@router.get("/gateway/ray/resources", dependencies=[Depends(enforce_trusted_clients)])
async def local_resources(
    name: str = Query(default="CPU"),
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Get Ray resources."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    return await forward_json("GET", _base_path("/gateway/ray/resources"), api_key=api_key, params={"name": name})


@router.get("/gateway/ray/nodes", dependencies=[Depends(enforce_trusted_clients)])
async def local_nodes(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
    key_auth: ApiKey = Depends(dep_api_key),
):
    """Get Ray nodes."""
    api_key = extract_api_key(x_api_key, authorization) or (key_auth.raw if hasattr(key_auth, "raw") else None)
    return await forward_json("GET", _base_path("/gateway/ray/nodes"), api_key=api_key)
