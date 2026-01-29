# schemas.py
from __future__ import annotations
from typing import Any, Dict, List, Optional, Literal
from pydantic import BaseModel, Field, AliasChoices
from core import SETTINGS, Visibility

class TokenOut(BaseModel):
    access_token: str

class MeOut(BaseModel):
    user_id: str; tenant_id: str; email: str; is_admin: bool

class ApiKeyOut(BaseModel):
    id: str; name: str; prefix: str; last4: str; monthly_seconds: int; active: bool
    full_key: Optional[str] = None
    user_id: Optional[str] = None

class ApiKeyCreateIn(BaseModel):
    name: str = "personal"
    expires_at: Optional[str] = None
    monthly_seconds: Optional[int] = None

class RunRequest(BaseModel):
    deployment_name: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    idempotency_key: Optional[str] = None
    expected_seconds_hint: Optional[int] = None
    parent_run_id: Optional[str] = None

class RunOut(BaseModel):
    run_id: str; status: str; prefect_flow_run_id: Optional[str] = None

class RunStatusOut(BaseModel):
    run_id: str; status: str
    started_at: Optional[str] = None; finished_at: Optional[str] = None
    billed_seconds: Optional[int] = None; billed_tokens: Optional[int] = None
    error: Optional[str] = None
    quota_used: Optional[int] = None; quota_allowed: Optional[int] = None
    token_rate_per_second: float = SETTINGS.token_rate_per_second
    token_balance_after: Optional[int] = None
    real_billed_seconds: Optional[int] = None

class Manifest(BaseModel):
    inputs_schema: Dict[str, Any] = Field(default_factory=dict)
    outputs_schema: Dict[str, Any] = Field(default_factory=dict)
    artifacts_in: List[str] = Field(default_factory=list)
    artifacts_out: List[str] = Field(default_factory=list)
    resources: Dict[str, Any] = Field(default_factory=dict)
    notes: Optional[str] = None
    kind: Literal["function", "composite"] = "function"

class FunctionCreateIn(BaseModel):
    namespace: str; name: str
    visibility: Visibility = "private"
    description: Optional[str] = None
    keywords: Optional[List[str]] = None

class FunctionOut(BaseModel):
    id: str; namespace: str; name: str; visibility: Visibility
    created_at: str; tenant_id: str
    description: Optional[str] = None
    keywords: List[str] = Field(default_factory=list)

class VersionPublishIn(BaseModel):
    version: str
    manifest: Manifest
    wm_path: Optional[str] = None
    # Accepte code_inline OU code/source/source_code/script/codeText/code_text
    code_inline: Optional[str] = Field(
        default=None,
        validation_alias=AliasChoices(
            "code_inline", "code", "source", "source_code", "script", "codeText", "code_text"
        ),
    )

class FunctionVersionOut(BaseModel):
    id: str; function_id: str; version: str; entrypoint: str
    wm_path: Optional[str] = None
    manifest: Manifest; created_at: str

class FunctionExampleIn(BaseModel):
    inputs: Dict[str, Any] = Field(default_factory=dict)
    outputs: Dict[str, Any] = Field(default_factory=dict)
    ok: bool = True

class FunctionExampleOut(BaseModel):
    id: str; function_version_id: str
    inputs: Dict[str, Any]; outputs: Dict[str, Any]
    ok: bool; created_at: str

class VisibilityUpdateIn(BaseModel):
    visibility: Visibility

class FunctionQueryOut(BaseModel):
    items: List[FunctionOut]

class FunctionRunIn(BaseModel):
    version: Optional[str] = None
    inputs: Dict[str, Any] = Field(default_factory=dict)
    idempotency_key: Optional[str] = None
    expected_seconds_hint: Optional[int] = None

class DevWindmillRunIn(BaseModel):
    code: str
    inputs: Dict[str, Any] = Field(default_factory=dict)
    path: Optional[str] = None
    visibility: Optional[str] = "workspace"
    description: Optional[str] = None
    idempotency_key: Optional[str] = None
    expected_seconds_hint: Optional[int] = 5

class DevWindmillRunOut(RunOut):
    wm_path: Optional[str] = None

class TokenBalanceOut(BaseModel):
    user_id: str
    balance: int
    rate_per_second: float = SETTINGS.token_rate_per_second

class TokenTxnOut(BaseModel):
    id: str
    at: str
    kind: str
    amount: int
    note: Optional[str] = None
    api_key_id: Optional[str] = None
    run_id: Optional[str] = None

class AdminGrantTokensIn(BaseModel):
    user_id: str
    amount: int
    note: Optional[str] = None

class DevWindmillPreviewIn(BaseModel):
    code: str
    # on accepte "inputs" (champ officiel) ET "args" (alias toléré)
    inputs: Dict[str, Any] = Field(default_factory=dict)
    args: Optional[Dict[str, Any]] = None
    language: Literal["python","typescript","bash"] = "python"

class DevWindmillPreviewOut(BaseModel):
    run_id: str
    status: str


class DevWindmillResultOut(BaseModel):
    run_id: str
    status: str
    result: Optional[Any] = None
    stdout: Optional[str] = None
    stderr: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    billed_seconds: Optional[float] = None

class DevWindmillPreviewAndWaitIn(DevWindmillPreviewIn):
    poll_every_s: float = 0.5
    timeout_s: float = 60.0