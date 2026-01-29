"""
Functory SDK Models - Auto-generated from OpenAPI spec.
"""

from __future__ import annotations
from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field
from enum import Enum


class Visibility(str, Enum):
    """Function visibility levels."""
    PRIVATE = "private"
    MONETIZED = "monetized"
    OPEN_SOURCE = "open_source"
    SOURCE_AVAILABLE = "source_available"


class RunStatus(str, Enum):
    """Run execution status."""
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELED = "canceled"


class TokensBalanceResponse(BaseModel):
    """TokensBalanceResponse model."""
    balance: int


class SearchResponse(BaseModel):
    """SearchResponse model."""
    items: list[FunctionSummary]


class FunctionSummary(BaseModel):
    """FunctionSummary model."""
    id: str
    namespace: str
    name: str
    visibility: Visibility
    created_at: datetime
    tenant_id: str
    description: Optional[str] = None
    keywords: Optional[list[Any]] = None


class FunctionInfo(BaseModel):
    """FunctionInfo model."""
    function_id: str
    namespace: str
    name: str
    visibility: Visibility
    version: Optional[str] = None
    description: Optional[str] = None
    manifest: Optional[dict[str, Any]] = None


class RunByNameRequest(BaseModel):
    """RunByNameRequest model."""
    inputs: dict[str, Any]


class RunResult(BaseModel):
    """RunResult model."""
    run_id: str
    status: RunStatus
    result: Optional[dict[str, Any]] = None
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    billed_seconds: Optional[float] = None
