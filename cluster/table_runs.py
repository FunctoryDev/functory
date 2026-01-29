# schemas.py
from __future__ import annotations
from typing import Any, Dict, Optional, Literal
from uuid import UUID
from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, Field
from core import SETTINGS, Visibility  # (importé pour cohérence avec ton style)

# --- Types -------------------------------------------------------------------

RunStatus = Literal["pending", "running", "successful", "failed", "canceled", "timeout"]

# --- Sorties (lecture DB / réponses API) -------------------------------------

class RunOut(BaseModel):
    run_id: UUID
    user_id: Optional[str] = None
    api_key_id: Optional[str] = None
    status: RunStatus = "pending"

    # horodatages
    queued_at: datetime
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None

    # durées & coût
    duration_ms: Optional[int] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    token_cost_eur: Optional[Decimal] = None

    # identité d'exécution
    ray_job_id: Optional[str] = None
    runner_gateway: Optional[str] = None
    runner_worker: Optional[str] = None
    function_label: Optional[str] = None
    entrypoint: Optional[str] = None
    pyver: Optional[str] = None
    reqs: Optional[str] = None
    golden_exact: Optional[str] = None
    chosen_bootstrap: Optional[str] = None

    # objets volumineux (URIs S3/MinIO)
    logs_uri: Optional[str] = None
    request_uri: Optional[str] = None
    result_uri: Optional[str] = None

    # fourre-tout JSONB
    features: Dict[str, Any] = Field(default_factory=dict)

    # housekeeping
    created_at: datetime

    model_config = dict(from_attributes=True)  # pydantic v2

# --- Entrées utiles côté API -------------------------------------------------

class RunCreate(BaseModel):
    """
    Payload minimal quand le gateway enregistre le run au moment du POST /submit.
    (Le run_id peut être fourni par le client ou généré côté serveur.)
    """
    run_id: Optional[UUID] = None
    user_id: Optional[str] = None
    api_key_id: Optional[str] = None
    status: RunStatus = "pending"  # reste "pending" jusqu’au démarrage réel
    function_label: Optional[str] = None  # "<code>" | "<script>" | "pkg.mod:func"
    entrypoint: Optional[str] = None
    pyver: Optional[str] = None
    reqs: Optional[str] = None
    runner_gateway: Optional[str] = None  # hostname du gateway (peut être injecté côté serveur)

class RunMarkRunning(BaseModel):
    """Facultatif si tu veux un endpoint interne pour passer en 'running'."""
    run_id: UUID

class RunFinalizeIn(BaseModel):
    """
    Payload pour finaliser un run (fin du flux SSE ou fin non-stream).
    Les champs None sont ignorés à l’UPDATE (merge JSON côté serveur).
    """
    run_id: UUID
    status: RunStatus  # "successful" | "failed" | "canceled" | "timeout"
    runner_worker: Optional[str] = None
    ray_job_id: Optional[str] = None
    golden_exact: Optional[str] = None
    chosen_bootstrap: Optional[str] = None

    # coûts & métriques optionnels
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    token_cost_eur: Optional[Decimal] = None

    # URIs volumineux
    logs_uri: Optional[str] = None
    request_uri: Optional[str] = None
    result_uri: Optional[str] = None

    # merge JSONB
    features: Dict[str, Any] = Field(default_factory=dict)

# --- Filtres de liste (optionnel) --------------------------------------------

class RunsListQuery(BaseModel):
    user_id: Optional[str] = None
    status: Optional[RunStatus] = None
    since: Optional[datetime] = None
    until: Optional[datetime] = None
    limit: int = 100
    offset: int = 0