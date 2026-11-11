from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.api import create_app
from app.domain import PROTOCOL_VERSION
from app.models import Triage


class MemoryStore:
    dsn = "test"

    def __init__(self):
        self.requests = {}

    def initialize(self):
        pass

    def guard(self, actor, workspace, capability=None):
        from app.domain import authorize
        authorize(actor, workspace)

    def create_request(self, actor, payload, key, trace):
        request_id = "claim-request-test"
        if request_id in self.requests:
            return request_id, False
        self.requests[request_id] = {"id": request_id, "actor": actor, "workspace_id": payload["workspace_id"],
                                     "status": "processing", "payload": payload, "result": None, "error": None,
                                     "created_at": datetime.now(timezone.utc), "correlation_id": trace, "invocations": []}
        return request_id, True

    def finish(self, actor, workspace, request_id, trace, result=None, error=None):
        self.requests[request_id].update(status="failed" if error else "completed", result=result, error=error)

    def request(self, actor, workspace, request_id):
        return self.requests[request_id]

    def create_preview(self, actor, workspace, request_id, claimant_reference, loss_date, summary, trace):
        if actor != "demo-adjuster":
            from app.models import AppError
            raise AppError("permission_denied", "Adjuster approval is required.", 403)
        return {"id": "approval-claims-test", "request_id": request_id, "actor": actor, "workspace_id": workspace,
                "snapshot": {"claimant_reference": claimant_reference, "loss_date": loss_date, "summary": summary},
                "status": "pending", "created_at": datetime.now(timezone.utc),
                "expires_at": datetime.now(timezone.utc), "explanation": "Preview only."}

    def decide(self, actor, approval_id, decision, trace):
        return {"id": approval_id, "request_id": "claim-request-test", "actor": actor,
                "workspace_id": "claims-east", "snapshot": {"claim_type": "auto"}, "status": "approved"}

    def history(self, actor, workspace):
        return {"requests": [], "approvals": [], "drafts": [], "audit": []}

    def feedback(self, request_id, actor, workspace, rating, reason):
        return None

    def capabilities(self, workspace, include_disabled=False):
        return {"policy_lookup": True}

    def set_capability(self, workspace, capability, enabled, actor, trace):
        return None

    def ready(self):
        return None


class FakeAdapter:
    async def catalogue(self, actor, workspace, trace):
        return [{"name": "policy_lookup", "kind": "tool", "side_effect": False}]

    async def read_resource(self, actor, workspace, claim_id, trace):
        return {"claim": {"claim_id": claim_id, "workspace_id": workspace}}

    async def create_claim_draft(self, actor, workspace, request_id, approval_id, trace):
        return {"claim_id": "CLM-D-TEST001", "status": "local_draft_created", "duplicate_protected": False}


class FakeAgent:
    async def run(self, actor, workspace, claim_type, request_id, question, trace):
        source = {"provider": "claims-operations", "label": "Synthetic policy",
                  "uri": "claims://claims-east/policies/POL-AUTO-100", "updated_at": "2026-11-08T10:00:00Z"}
        return Triage(claim_type=claim_type,
                      policy={"policy_id": "POL-AUTO-100", "coverage": ["collision"], "deductible_cents": 50000, "status": "active", "source": source},
                      evidence_checklist=["Incident date"], existing_claim=None, triage="routine",
                      rationale=["Synthetic test"], sources=[source], rpc_request_id=request_id, rpc_version="2.0",
                      workflow_steps=["policy_context", "compose_intake"], limitations="No coverage decision.")


def client():
    return TestClient(create_app(MemoryStore(), FakeAdapter(), FakeAgent()))


def test_openapi_documents_jsonrpc_and_approval_routes():
    with client() as app:
        schema = app.get("/openapi.json").json()
        assert "/api/v1/jsonrpc/validate" in schema["paths"]
        assert "/api/v1/approvals/{approval_id}/decision" in schema["paths"]
        body = {"jsonrpc": "2.0", "id": "rpc-22", "method": "tools/call", "params": {"name": "policy_lookup"}}
        response = app.post("/api/v1/jsonrpc/validate", headers={"Authorization": "Bearer demo-adjuster", "X-Requested-With": "claims-intake"}, json=body)
        assert response.status_code == 200
        assert response.json()["id"] == "rpc-22"
        assert response.json()["result"]["accepted"] is True
        assert app.get("/docs").status_code == 200


def test_workspace_scope_and_correlated_claim_intake():
    with client() as app:
        headers = {"Authorization": "Bearer demo-adjuster"}
        assert app.get("/api/v1/workspaces", headers=headers).status_code == 200
        holder = app.get("/api/v1/workspaces", headers={"Authorization": "Bearer demo-policyholder"})
        assert holder.json()["workspaces"][0]["id"] == "claims-east"
        response = app.post("/api/v1/requests", headers={**headers, "X-Requested-With": "claims-intake", "Idempotency-Key": "claim-intake-key-1"},
                            json={"workspace_id": "claims-east", "claim_type": "auto", "question": "What evidence remains?"})
        assert response.status_code == 200, response.text
        result = response.json()["result"]
        assert result["rpc_version"] == "2.0"
        assert result["rpc_request_id"] == response.json()["id"]
        assert result["evidence_checklist"]
        assert response.headers["x-correlation-id"] == response.json()["correlation_id"]


def test_claim_draft_requires_adjuster_preview_and_decision():
    with client() as app:
        headers = {"Authorization": "Bearer demo-adjuster", "X-Requested-With": "claims-intake", "Idempotency-Key": "claim-intake-key-2"}
        created = app.post("/api/v1/requests", headers=headers, json={"workspace_id": "claims-east", "claim_type": "auto"})
        request_id = created.json()["id"]
        preview = app.post(f"/api/v1/requests/{request_id}/preview", headers=headers,
                           json={"workspace_id": "claims-east", "claimant_reference": "SYN-CLAIM-01",
                                 "loss_date": "2026-11-01", "summary": "Synthetic vehicle incident summary"})
        assert preview.status_code == 200
        decision = app.post("/api/v1/approvals/approval-claims-test/decision", headers=headers, json={"decision": "approve"})
        assert decision.status_code == 200
        assert decision.json()["claim_id"] == "CLM-D-TEST001"
