# apis/gateway/routes/health.py
"""
Health check routes for gateway API.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Header

from ..config import SERVER_MODE, SERVER_BASE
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


@router.get("/local/health", dependencies=[Depends(enforce_trusted_clients)])
async def local_health():
    """Local health check."""
    try:
        pong = await forward_json("GET", _base_path("/gateway/health"), api_key="", body=None)
    except Exception:
        pong = {"ok": False}
    return {"ok": True, "mode": SERVER_MODE, "server_base": SERVER_BASE, "upstream": pong}


@router.get("/local/gateway/health", dependencies=[Depends(enforce_trusted_clients)])
async def gateway_health(
    x_api_key: Optional[str] = Header(default=None, alias="X-API-Key"),
    authorization: Optional[str] = Header(default=None, alias="Authorization"),
):
    """Gateway health check."""
    api_key = extract_api_key(x_api_key, authorization) or ""
    return await forward_json("GET", _base_path("/gateway/health"), api_key=api_key)
