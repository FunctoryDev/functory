# services/compute_tiers.py
from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core import get_session, ComputeTier

router = APIRouter(tags=["compute"])

# TTL du cache en secondes (300 = 5 min ; 3600 = 60 min)
COMPUTE_TIERS_CACHE_TTL = 300

# cache en mémoire : { (include_inactive: bool) : (timestamp, payload_dict) }
_COMPUTE_TIERS_CACHE: Dict[Tuple[bool], Tuple[float, Dict[str, Any]]] = {}


@router.get("/compute-tiers")
async def list_compute_tiers(
    include_inactive: bool = Query(
        False,
        description="Inclure aussi les tiers désactivés (is_active = false)",
    ),
    session: AsyncSession = Depends(get_session),
    response: Response = None,
):
    """
    Liste des offres de compute (CPU/GPU) disponibles.

    Endpoint PUBLIC (aucune auth) pour que le front puisse afficher le catalogue
    de configs matérielles Functory.

    Ne renvoie que les colonnes:
      - id
      - key
      - kind
      - cpu
      - memory_mb
      - gpu_type
      - gpu_memory_gb
      - price_per_second_tokens
    """
    now = time.time()
    cache_key = (include_inactive,)

    # --- 1) Tentative de lecture dans le cache ------------------------------
    cached = _COMPUTE_TIERS_CACHE.get(cache_key)
    if cached is not None:
        ts, payload = cached
        if now - ts < COMPUTE_TIERS_CACHE_TTL:
            # Optionnel : header HTTP pour que le client / CDN cache aussi
            if response is not None:
                response.headers["Cache-Control"] = f"public, max-age={COMPUTE_TIERS_CACHE_TTL}"
            return payload

    # --- 2) Pas de cache valide -> requête DB -------------------------------
    q = select(ComputeTier)
    if not include_inactive:
        q = q.where(ComputeTier.is_active == True)  # noqa: E712
    q = q.order_by(ComputeTier.kind, ComputeTier.sort_order, ComputeTier.created_at)

    rows = (await session.execute(q)).scalars().all()

    items: List[Dict[str, Any]] = []
    for r in rows:
        items.append(
            {
                "id": r.id,
                "key": r.key,
                "kind": r.kind,
                "cpu": float(r.cpu),
                "memory_mb": r.memory_mb,
                "gpu_type": r.gpu_type,
                "gpu_memory_gb": r.gpu_memory_gb,
                "price_per_second_tokens": float(r.price_per_second_tokens),
                "public_label": r.public_label,
                "public_description": r.public_description,
            }
        )

    payload: Dict[str, Any] = {"items": items}

    # --- 3) Mise à jour du cache -------------------------------------------
    _COMPUTE_TIERS_CACHE[cache_key] = (now, payload)

    # Optionnel : header HTTP pour les proxies / browsers
    if response is not None:
        response.headers["Cache-Control"] = f"public, max-age={COMPUTE_TIERS_CACHE_TTL}"

    return payload
