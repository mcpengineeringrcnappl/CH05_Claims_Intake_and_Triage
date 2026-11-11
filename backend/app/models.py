from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AppError(Exception):
    def __init__(self, category: str, message: str, status: int = 400, retryable: bool = False):
        super().__init__(message)
        self.category = category
        self.message = message
        self.status = status
        self.retryable = retryable


class JsonRpcRequest(Contract):
    jsonrpc: Literal["2.0"]
    id: str | int
    method: str = Field(min_length=1, max_length=120)
    params: dict[str, object] = Field(default_factory=dict)


class JsonRpcError(Contract):
    code: int
    message: str
    data: dict[str, object] | None = None


class JsonRpcResponse(Contract):
    jsonrpc: Literal["2.0"]
    id: str | int | None
    result: dict[str, object] | None = None
    error: JsonRpcError | None = None

    def model_post_init(self, __context):
        if (self.result is None) == (self.error is None):
            raise ValueError("JSON-RPC response must contain exactly one of result or error")


class ErrorDetail(Contract):
    category: str
    message: str
    retryable: bool
    correlation_id: str


class ErrorOut(Contract):
    error: ErrorDetail


class IntakeInput(Contract):
    workspace_id: Literal["claims-east", "claims-west"]
    claim_type: Literal["auto", "property", "liability"]
    question: str = Field(default="", max_length=500)


class Source(Contract):
    provider: Literal["claims-operations"]
    label: str
    uri: str
    updated_at: str
    classification: Literal["synthetic"] = "synthetic"


class Policy(Contract):
    policy_id: str
    coverage: list[str]
    deductible_cents: int = Field(ge=0)
    status: Literal["active", "review"]
    source: Source


class Claim(Contract):
    claim_id: str
    workspace_id: str
    claim_type: Literal["auto", "property", "liability"]
    status: Literal["draft", "under_review", "evidence_needed", "closed"]
    correlation_id: str
    created_at: datetime


class Triage(Contract):
    claim_type: Literal["auto", "property", "liability"]
    policy: Policy
    evidence_checklist: list[str]
    existing_claim: Claim | None
    triage: Literal["routine", "priority_review", "manual_review"]
    rationale: list[str]
    sources: list[Source]
    rpc_request_id: str
    rpc_version: str
    workflow_steps: list[str]
    limitations: str


class RequestOut(Contract):
    id: str
    actor: str
    workspace_id: str
    status: Literal["completed", "failed"]
    payload: IntakeInput
    result: Triage | None = None
    error: dict[str, object] | None = None
    created_at: datetime
    correlation_id: str
    invocations: list[dict[str, object]] = Field(default_factory=list)


class ClaimDraftPreview(Contract):
    workspace_id: Literal["claims-east", "claims-west"]
    claimant_reference: str = Field(pattern=r"^SYN-[A-Z0-9-]{4,24}$")
    loss_date: str = Field(pattern=r"^202[0-9]-[0-1][0-9]-[0-3][0-9]$")
    summary: str = Field(min_length=12, max_length=500)


class ApprovalOut(Contract):
    id: str
    request_id: str
    actor: str
    workspace_id: str
    snapshot: dict[str, object]
    status: str
    created_at: datetime
    expires_at: datetime
    explanation: str


class DecisionInput(Contract):
    decision: Literal["approve", "reject"]


class DecisionOut(Contract):
    status: str
    claim_id: str | None = None
    duplicate_protected: bool = False


class FeedbackInput(Contract):
    workspace_id: Literal["claims-east", "claims-west"]
    rating: Literal["helpful", "incorrect", "unsafe"]
    reason: str = Field(default="", max_length=500)


class PolicyInput(Contract):
    workspace_id: Literal["claims-east", "claims-west"]
    enabled: bool


class StatusOut(Contract):
    status: str


class HealthOut(Contract):
    status: Literal["ready"]
    database_engine: Literal["PostgreSQL"]
    protocol_version: str
    mcp_sdk: str
    orchestration: str
    mode: str
