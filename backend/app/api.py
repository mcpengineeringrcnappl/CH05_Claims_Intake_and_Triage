import logging
import os
import time
import uuid
from contextlib import asynccontextmanager

import psycopg
from fastapi import Depends, FastAPI, Header, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .claims_agent import ClaimsIntakeAgent
from .domain import CAPABILITY_NAMES, IDENTITIES, POLICIES, PROTOCOL_VERSION, WORKSPACES, authorize, triage
from .jsonrpc import success, validate_request
from .mcp_adapter import MCPAdapter
from .models import (AppError, ApprovalOut, ClaimDraftPreview, DecisionInput, DecisionOut, ErrorOut,
                     FeedbackInput, HealthOut, IntakeInput, JsonRpcRequest, JsonRpcResponse,
                     PolicyInput, RequestOut, StatusOut)
from .store import Store
from .telemetry import Telemetry

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
LOGGER = logging.getLogger("claims.api")
BEARER = HTTPBearer(auto_error=False)


def create_app(store=None, adapter=None, agent=None):
    store = store or Store(os.environ.get("DATABASE_URL", "postgresql://claims:claims@localhost/claims"))
    telemetry = Telemetry()
    adapter = adapter or MCPAdapter(store, telemetry)
    agent = agent or ClaimsIntakeAgent(adapter)

    @asynccontextmanager
    async def lifespan(_app):
        store.initialize()
        yield
        telemetry.shutdown()

    error_docs = {
        401: {"model": ErrorOut, "description": "A synthetic bearer identity is required."},
        403: {"model": ErrorOut, "description": "Identity, workspace, capability or approval denied."},
        404: {"model": ErrorOut, "description": "Claim or request is unavailable in this scope."},
        409: {"model": ErrorOut, "description": "Idempotency, capability or approval conflict."},
        422: {"model": ErrorOut, "description": "Input or JSON-RPC contract validation failed."},
        502: {"model": ErrorOut, "description": "MCP protocol or provider contract failure."},
        503: {"model": ErrorOut, "description": "PostgreSQL or claims service is unavailable."},
    }
    app = FastAPI(title="Claims Intake and Triage API", version="1.0.0",
                  description="Chapter 5 synthetic insurance sandbox. Official MCP SDK, validated JSON-RPC 2.0 envelopes, correlated LangGraph intake, PostgreSQL audit and adjuster-approved local claim drafts. No coverage decision, payment or claim submission.",
                  lifespan=lifespan, responses=error_docs)
    app.state.store, app.state.adapter, app.state.agent = store, adapter, agent

    def safe_error(error: AppError, request: Request):
        trace = getattr(request.state, "trace", uuid.uuid4().hex)
        LOGGER.warning("request_error category=%s status=%s trace=%s", error.category, error.status, trace)
        return JSONResponse({"error": {"category": error.category, "message": error.message,
                                        "retryable": error.retryable, "correlation_id": trace}},
                            status_code=error.status,
                            headers={"X-Correlation-ID": trace, "Cache-Control": "no-store"})

    @app.middleware("http")
    async def trace_and_write_policy(request: Request, call_next):
        request.state.trace = uuid.uuid4().hex
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            allowed = {"http://localhost:5178", "http://127.0.0.1:5178", "http://localhost:8005", "http://127.0.0.1:8005"}
            origin = request.headers.get("origin")
            if origin and origin not in allowed:
                return safe_error(AppError("permission_denied", "Unapproved browser origin.", 403), request)
            if request.headers.get("x-requested-with") != "claims-intake":
                return safe_error(AppError("permission_denied", "The claims-intake mutation header is required.", 403), request)
        started = time.monotonic()
        with telemetry.tracer.start_as_current_span("http.request") as span:
            context = span.get_span_context()
            if context.is_valid:
                request.state.trace = f"{context.trace_id:032x}"
            try:
                response = await call_next(request)
            except AppError as error:
                return safe_error(error, request)
            elapsed = round((time.monotonic() - started) * 1000)
            route = getattr(request.scope.get("route"), "path", "unmatched")
            span.set_attributes({"http.request.method": request.method, "http.route": route,
                                 "http.response.status_code": response.status_code})
            telemetry.record_request(route, request.method, response.status_code, elapsed)
            LOGGER.info("http_request method=%s route=%s status=%s duration_ms=%s trace=%s",
                        request.method, route, response.status_code, elapsed, request.state.trace)
            response.headers["X-Correlation-ID"] = request.state.trace
            response.headers["Cache-Control"] = "no-store"
            return response

    @app.exception_handler(AppError)
    async def app_error(request: Request, error: AppError):
        return safe_error(error, request)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, _error: RequestValidationError):
        return safe_error(AppError("validation", "Check the workspace, claim type and message envelope.", 422), request)

    @app.exception_handler(psycopg.Error)
    async def storage_error(request: Request, error: psycopg.Error):
        LOGGER.error("postgres_failure type=%s trace=%s", type(error).__name__, request.state.trace)
        return safe_error(AppError("storage_unavailable", "Claims PostgreSQL is unavailable. Inspect history before retrying.", 503, True), request)

    def principal(credentials: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> str:
        token = credentials.credentials if credentials and credentials.scheme.lower() == "bearer" else None
        if token not in IDENTITIES:
            raise AppError("authentication_required", "Select a synthetic claims identity to continue.", 401)
        return token

    def identity(actor: str = Depends(principal)) -> str:
        return actor

    def write_header(value: str = Header(..., alias="X-Requested-With", description="Required mutation marker. Literal value claims-intake.")):
        return value

    @app.get("/api/v1/demo-identities", tags=["Identity"], summary="List synthetic claims identities")
    async def demo_identities():
        return {"identities": [{"token": token, **details} for token, details in IDENTITIES.items()],
                "mode": "Local synthetic picker only; not production authentication."}

    @app.get("/api/v1/session", tags=["Identity"], summary="Read the authenticated synthetic identity")
    async def session(actor: str = Depends(identity)):
        return IDENTITIES[actor]

    @app.get("/api/v1/workspaces", tags=["Claims context"], summary="List authorized claims workspaces")
    async def workspaces(actor: str = Depends(identity)):
        return {"workspaces": [WORKSPACES[key] for key in IDENTITIES[actor]["workspaces"]]}

    @app.get("/api/v1/claim-types", tags=["Claims context"], summary="List supported synthetic claim categories")
    async def claim_types(actor: str = Depends(identity)):
        return {"claim_types": [{"id": key, "policy_id": value["policy_id"], "status": value["status"]}
                                 for key, value in POLICIES.items()]}

    @app.get("/api/v1/capabilities", tags=["MCP"], summary="Discover tools, resources and prompts from the live claims MCP server")
    async def capabilities(workspace_id: str, request: Request, actor: str = Depends(identity)):
        authorize(actor, workspace_id)
        return {"capabilities": await adapter.catalogue(actor, workspace_id, request.state.trace)}

    @app.post("/api/v1/jsonrpc/validate", response_model=JsonRpcResponse, tags=["JSON-RPC"], summary="Validate a JSON-RPC 2.0 request envelope and preserve its ID")
    async def validate_rpc(body: JsonRpcRequest, request: Request, actor: str = Depends(identity)):
        envelope = validate_request(body.model_dump())
        result = {"accepted": True, "method": envelope.method, "correlation_id": request.state.trace,
                  "note": "Envelope validated locally; this endpoint does not execute MCP methods."}
        return success(envelope.id, result)

    @app.get("/api/v1/resources/claims/{claim_id}", tags=["MCP"], summary="Read an authorized claim MCP resource")
    async def claim_resource(claim_id: str, workspace_id: str, request: Request, actor: str = Depends(identity)):
        authorize(actor, workspace_id)
        return await adapter.read_resource(actor, workspace_id, claim_id, request.state.trace)

    @app.post("/api/v1/requests", response_model=RequestOut, tags=["Intake"], summary="Run correlated, evidence-based claim triage")
    async def create_request(body: IntakeInput, request: Request,
                             idempotency_key: str = Header(min_length=8, max_length=100, alias="Idempotency-Key"),
                             actor: str = Depends(identity), _write_header: str = Depends(write_header)):
        authorize(actor, body.workspace_id)
        request_id, fresh = store.create_request(actor, body.model_dump(mode="json"), idempotency_key, request.state.trace)
        if fresh:
            try:
                result = await agent.run(actor, body.workspace_id, body.claim_type, request_id, body.question, request.state.trace)
                store.finish(actor, body.workspace_id, request_id, request.state.trace, result=result.model_dump(mode="json"))
            except AppError as error:
                store.finish(actor, body.workspace_id, request_id, request.state.trace,
                             error={"category": error.category, "message": error.message, "retryable": error.retryable})
                raise
        return store.request(actor, body.workspace_id, request_id)

    @app.get("/api/v1/requests/{request_id}", response_model=RequestOut, tags=["Intake"], summary="Read triage result, invocation IDs and correlations")
    async def request_detail(request_id: str, workspace_id: str, actor: str = Depends(identity)):
        return store.request(actor, workspace_id, request_id)

    @app.post("/api/v1/requests/{request_id}/preview", response_model=ApprovalOut, tags=["Approval"], summary="Preview a local claim draft without submitting it")
    async def preview(request_id: str, body: ClaimDraftPreview, request: Request,
                      actor: str = Depends(identity), _write_header: str = Depends(write_header)):
        return store.create_preview(actor, body.workspace_id, request_id, body.claimant_reference,
                                    body.loss_date, body.summary, request.state.trace)

    @app.post("/api/v1/approvals/{approval_id}/decision", response_model=DecisionOut, tags=["Approval"], summary="Approve or reject an exact local claim draft snapshot")
    async def decision(approval_id: str, body: DecisionInput, request: Request,
                       actor: str = Depends(identity), _write_header: str = Depends(write_header)):
        approval = store.decide(actor, approval_id, body.decision, request.state.trace)
        if body.decision == "reject":
            return {"status": "rejected"}
        return await adapter.create_claim_draft(actor, approval["workspace_id"], approval["request_id"], approval_id, request.state.trace)

    @app.get("/api/v1/history", tags=["History"], summary="Read actor-scoped intake, approvals, drafts and audit")
    async def history(workspace_id: str, actor: str = Depends(identity)):
        return store.history(actor, workspace_id)

    @app.post("/api/v1/requests/{request_id}/feedback", response_model=StatusOut, tags=["Feedback"], summary="Rate triage or flag an unsafe result")
    async def feedback(request_id: str, body: FeedbackInput, actor: str = Depends(identity), _write_header: str = Depends(write_header)):
        if body.rating != "helpful" and not body.reason.strip():
            raise AppError("validation", "A reason is required for incorrect or unsafe feedback.", 422)
        store.feedback(request_id, actor, body.workspace_id, body.rating, body.reason)
        return {"status": "recorded"}

    @app.get("/api/v1/admin/capabilities", tags=["Administration"], summary="Read workspace capability policy")
    async def admin_capabilities(workspace_id: str, actor: str = Depends(identity)):
        if actor != "demo-admin":
            raise AppError("permission_denied", "Capability administration requires the synthetic administrator.", 403)
        authorize(actor, workspace_id)
        return {"capabilities": [{"name": name, "enabled": enabled} for name, enabled in store.capabilities(workspace_id, True).items()]}

    @app.patch("/api/v1/admin/capabilities/{capability_id}", response_model=StatusOut, tags=["Administration"], summary="Enable or disable a workspace capability")
    async def set_capability(capability_id: str, body: PolicyInput, request: Request,
                             actor: str = Depends(identity), _write_header: str = Depends(write_header)):
        authorize(actor, body.workspace_id)
        store.set_capability(body.workspace_id, capability_id, body.enabled, actor, request.state.trace)
        return {"status": "updated"}

    @app.get("/api/v1/health", response_model=HealthOut, tags=["Operations"], summary="Check PostgreSQL readiness and protocol metadata")
    async def health():
        store.ready()
        return {"status": "ready", "database_engine": "PostgreSQL", "protocol_version": PROTOCOL_VERSION,
                "mcp_sdk": "2.3.0", "orchestration": "LangChain + LangGraph", "mode": "synthetic-local-demo"}

    @app.get("/api/v1/telemetry", tags=["Operations"], summary="Read local OpenTelemetry counters as an administrator")
    async def metrics(actor: str = Depends(identity)):
        if actor != "demo-admin":
            raise AppError("permission_denied", "Telemetry inspection requires the synthetic administrator.", 403)
        return telemetry.snapshot()

    return app


app = create_app()
