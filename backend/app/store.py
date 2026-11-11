import hashlib
import json
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .domain import CAPABILITY_NAMES, EXISTING_CLAIMS, IDENTITIES, WORKSPACES, authorize
from .models import AppError


def now():
    return datetime.now(timezone.utc)


def fingerprint(value: dict) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Store:
    def __init__(self, dsn: str):
        self.dsn = dsn

    @contextmanager
    def connect(self):
        with psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=5) as db:
            yield db

    def ready(self):
        with self.connect() as db:
            db.execute("SELECT 1")

    def initialize(self):
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS claims_requests (
                    id TEXT PRIMARY KEY, actor TEXT NOT NULL, workspace_id TEXT NOT NULL,
                    status TEXT NOT NULL, payload JSONB NOT NULL, result JSONB, error JSONB,
                    payload_hash TEXT NOT NULL, idempotency_key TEXT NOT NULL,
                    created_at TIMESTAMPTZ NOT NULL, correlation_id TEXT NOT NULL,
                    UNIQUE(actor, workspace_id, idempotency_key)
                );
                CREATE TABLE IF NOT EXISTS claims_invocations (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    request_id TEXT NOT NULL REFERENCES claims_requests(id), actor TEXT NOT NULL,
                    workspace_id TEXT NOT NULL, rpc_id TEXT NOT NULL, method TEXT NOT NULL, outcome TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL, protocol TEXT NOT NULL, correlation_id TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS claims_audit (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, actor TEXT NOT NULL,
                    workspace_id TEXT NOT NULL, action TEXT NOT NULL, resource TEXT NOT NULL,
                    outcome TEXT NOT NULL, correlation_id TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL
                );
                CREATE TABLE IF NOT EXISTS claims_feedback (
                    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                    request_id TEXT NOT NULL REFERENCES claims_requests(id), actor TEXT NOT NULL,
                    rating TEXT NOT NULL, reason TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL
                );
                CREATE TABLE IF NOT EXISTS claims_capability_policy (
                    workspace_id TEXT NOT NULL, capability TEXT NOT NULL, enabled BOOLEAN NOT NULL,
                    PRIMARY KEY(workspace_id, capability)
                );
                CREATE TABLE IF NOT EXISTS claims_approvals (
                    id TEXT PRIMARY KEY, request_id TEXT NOT NULL REFERENCES claims_requests(id),
                    actor TEXT NOT NULL, workspace_id TEXT NOT NULL, snapshot JSONB NOT NULL,
                    snapshot_hash TEXT NOT NULL, status TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL,
                    expires_at TIMESTAMPTZ NOT NULL
                );
                CREATE TABLE IF NOT EXISTS claim_drafts (
                    claim_id TEXT PRIMARY KEY, approval_id TEXT NOT NULL UNIQUE REFERENCES claims_approvals(id),
                    request_id TEXT NOT NULL, actor TEXT NOT NULL, workspace_id TEXT NOT NULL,
                    claim_type TEXT NOT NULL, claimant_reference TEXT NOT NULL, loss_date TEXT NOT NULL,
                    summary TEXT NOT NULL, status TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL,
                    correlation_id TEXT NOT NULL
                );
            """)
            with db.cursor() as cursor:
                cursor.executemany(
                    "INSERT INTO claims_capability_policy(workspace_id,capability,enabled) VALUES(%s,%s,TRUE) ON CONFLICT DO NOTHING",
                    [(workspace, capability) for workspace in WORKSPACES for capability in CAPABILITY_NAMES],
                )

    def guard(self, actor: str, workspace_id: str, capability: str | None = None):
        authorize(actor, workspace_id)
        if capability:
            with self.connect() as db:
                row = db.execute("SELECT enabled FROM claims_capability_policy WHERE workspace_id=%s AND capability=%s",
                                 (workspace_id, capability)).fetchone()
            if not row or not row["enabled"]:
                raise AppError("capability_disabled", "This claims capability is disabled by workspace policy.", 409)

    def create_request(self, actor: str, payload: dict, key: str, trace: str) -> tuple[str, bool]:
        workspace = payload["workspace_id"]
        authorize(actor, workspace)
        digest = fingerprint(payload)
        with self.connect() as db:
            old = db.execute("SELECT id,payload_hash,status FROM claims_requests WHERE actor=%s AND workspace_id=%s AND idempotency_key=%s",
                             (actor, workspace, key)).fetchone()
            if old:
                if old["payload_hash"] != digest:
                    raise AppError("conflict", "Idempotency key is bound to different claim-intake input.", 409)
                if old["status"] == "processing":
                    raise AppError("conflict", "The matching intake is processing; inspect history before retrying.", 409)
                return old["id"], False
            request_id = uuid.uuid4().hex
            db.execute("INSERT INTO claims_requests(id,actor,workspace_id,status,payload,payload_hash,idempotency_key,created_at,correlation_id) VALUES(%s,%s,%s,'processing',%s,%s,%s,%s,%s)",
                       (request_id, actor, workspace, Jsonb(payload), digest, key, now(), trace))
        return request_id, True

    def audit(self, db, actor: str, workspace: str, action: str, resource: str,
              outcome: str, trace: str):
        db.execute("INSERT INTO claims_audit(actor,workspace_id,action,resource,outcome,correlation_id,created_at) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                   (actor, workspace, action, resource, outcome, trace, now()))

    def finish(self, actor: str, workspace: str, request_id: str, trace: str, result=None, error=None):
        status = "failed" if error else "completed"
        with self.connect() as db:
            db.execute("UPDATE claims_requests SET status=%s,result=%s,error=%s WHERE id=%s AND actor=%s AND workspace_id=%s",
                       (status, Jsonb(result) if result is not None else None, Jsonb(error) if error else None, request_id, actor, workspace))
            self.audit(db, actor, workspace, "claim_intake_triage", request_id, status, trace)

    def request(self, actor: str, workspace: str, request_id: str) -> dict:
        self.guard(actor, workspace)
        with self.connect() as db:
            row = db.execute("SELECT id,actor,workspace_id,status,payload,result,error,created_at,correlation_id FROM claims_requests WHERE id=%s AND actor=%s AND workspace_id=%s",
                             (request_id, actor, workspace)).fetchone()
            if not row:
                raise AppError("not_found", "Claim intake request is not available in this workspace.", 404)
            row["invocations"] = list(db.execute("SELECT rpc_id,method,outcome,duration_ms,protocol,correlation_id FROM claims_invocations WHERE request_id=%s AND actor=%s AND workspace_id=%s ORDER BY id",
                                                   (request_id, actor, workspace)))
            return row

    def record_invocation(self, request_id: str, actor: str, workspace: str, rpc_id: str, method: str,
                          outcome: str, duration: int, protocol: str, trace: str):
        with self.connect() as db:
            db.execute("INSERT INTO claims_invocations(request_id,actor,workspace_id,rpc_id,method,outcome,duration_ms,protocol,correlation_id) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                       (request_id, actor, workspace, rpc_id, method, outcome, duration, protocol, trace))

    def claim(self, claim_id: str, workspace: str) -> dict:
        authorize_scope = workspace in WORKSPACES
        if not authorize_scope:
            raise AppError("permission_denied", "Claims workspace is not registered.", 403)
        fixture = next((claim for claim in EXISTING_CLAIMS.values()
                        if claim["claim_id"] == claim_id and claim["workspace_id"] == workspace), None)
        if fixture:
            return fixture
        with self.connect() as db:
            row = db.execute("SELECT claim_id,workspace_id,claim_type,status,correlation_id,created_at FROM claim_drafts WHERE claim_id=%s AND workspace_id=%s",
                             (claim_id, workspace)).fetchone()
        if not row:
            raise AppError("not_found", "Claim is not available in this workspace.", 404)
        return row

    def create_preview(self, actor: str, workspace: str, request_id: str,
                       claimant_reference: str, loss_date: str, summary: str, trace: str) -> dict:
        if IDENTITIES[actor]["role"] not in {"claims adjuster", "administrator"}:
            raise AppError("permission_denied", "Only a claims adjuster or administrator can propose claim creation.", 403)
        record = self.request(actor, workspace, request_id)
        if record["status"] != "completed":
            raise AppError("conflict", "Only completed triage can be previewed.", 409)
        snapshot = {"workspace_id": workspace, "claim_type": record["payload"]["claim_type"],
                    "claimant_reference": claimant_reference, "loss_date": loss_date,
                    "summary": summary, "policy_id": record["result"]["policy"]["policy_id"]}
        approval_id = uuid.uuid4().hex
        created = now()
        expires = created + timedelta(minutes=10)
        with self.connect() as db:
            db.execute("INSERT INTO claims_approvals(id,request_id,actor,workspace_id,snapshot,snapshot_hash,status,created_at,expires_at) VALUES(%s,%s,%s,%s,%s,%s,'pending',%s,%s)",
                       (approval_id, request_id, actor, workspace, Jsonb(snapshot), fingerprint(snapshot), created, expires))
            self.audit(db, actor, workspace, "preview_claim_draft", approval_id, "pending", trace)
        return {"id": approval_id, "request_id": request_id, "actor": actor, "workspace_id": workspace,
                "snapshot": snapshot, "status": "pending", "created_at": created, "expires_at": expires,
                "explanation": "Preview only. No claim has been submitted to an insurer."}

    def decide(self, actor: str, approval_id: str, decision: str, trace: str) -> dict:
        with self.connect() as db:
            row = db.execute("SELECT * FROM claims_approvals WHERE id=%s AND actor=%s FOR UPDATE", (approval_id, actor)).fetchone()
            if not row:
                raise AppError("not_found", "Claim approval is unavailable to this identity.", 404)
            authorize(actor, row["workspace_id"])
            target = "approved" if decision == "approve" else "rejected"
            if row["status"] == target or row["status"] == "executed" and target == "approved":
                return row
            if row["status"] != "pending":
                raise AppError("conflict", "This approval already has a different decision.", 409)
            if row["expires_at"] <= now():
                raise AppError("approval_expired", "Claim preview expired; create a fresh preview.", 409)
            db.execute("UPDATE claims_approvals SET status=%s WHERE id=%s", (target, approval_id))
            self.audit(db, actor, row["workspace_id"], "claim_creation_decision", approval_id, target, trace)
            return {**row, "status": target}

    def execute_approved(self, actor: str, workspace: str, approval_id: str, trace: str) -> dict:
        self.guard(actor, workspace, "create_claim_draft")
        with self.connect() as db:
            approval = db.execute("SELECT * FROM claims_approvals WHERE id=%s AND actor=%s AND workspace_id=%s FOR UPDATE",
                                  (approval_id, actor, workspace)).fetchone()
            if not approval or approval["status"] not in {"approved", "executed"}:
                raise AppError("approval_required", "An authorized claim draft preview is required.", 403)
            existing = db.execute("SELECT claim_id FROM claim_drafts WHERE approval_id=%s", (approval_id,)).fetchone()
            if existing:
                return {"claim_id": existing["claim_id"], "status": "local_draft_created", "duplicate_protected": True}
            if approval["expires_at"] <= now():
                raise AppError("approval_expired", "Claim draft approval expired before execution.", 409)
            claim_id = f"CLM-D-{uuid.uuid4().hex[:10].upper()}"
            body = approval["snapshot"]
            db.execute("INSERT INTO claim_drafts(claim_id,approval_id,request_id,actor,workspace_id,claim_type,claimant_reference,loss_date,summary,status,created_at,correlation_id) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,'draft',%s,%s)",
                       (claim_id, approval_id, approval["request_id"], actor, workspace, body["claim_type"], body["claimant_reference"], body["loss_date"], body["summary"], now(), trace))
            db.execute("UPDATE claims_approvals SET status='executed' WHERE id=%s", (approval_id,))
            self.audit(db, actor, workspace, "create_claim_draft", claim_id, "created", trace)
            return {"claim_id": claim_id, "status": "local_draft_created", "duplicate_protected": False}

    def history(self, actor: str, workspace: str) -> dict:
        self.guard(actor, workspace)
        with self.connect() as db:
            requests = list(db.execute("SELECT id,status,payload->>'claim_type' AS claim_type,created_at,correlation_id FROM claims_requests WHERE actor=%s AND workspace_id=%s ORDER BY created_at DESC LIMIT 50", (actor, workspace)))
            approvals = list(db.execute("SELECT id,request_id,status,created_at,expires_at,snapshot FROM claims_approvals WHERE actor=%s AND workspace_id=%s ORDER BY created_at DESC LIMIT 50", (actor, workspace)))
            drafts = list(db.execute("SELECT claim_id,claim_type,status,created_at,correlation_id FROM claim_drafts WHERE actor=%s AND workspace_id=%s ORDER BY created_at DESC LIMIT 50", (actor, workspace)))
            audit = list(db.execute("SELECT action,resource,outcome,correlation_id,created_at FROM claims_audit WHERE actor=%s AND workspace_id=%s ORDER BY id DESC LIMIT 50", (actor, workspace)))
        return {"requests": requests, "approvals": approvals, "drafts": drafts, "audit": audit}

    def feedback(self, request_id: str, actor: str, workspace: str, rating: str, reason: str):
        self.request(actor, workspace, request_id)
        with self.connect() as db:
            db.execute("INSERT INTO claims_feedback(request_id,actor,rating,reason,created_at) VALUES(%s,%s,%s,%s,%s)",
                       (request_id, actor, rating, reason, now()))

    def capabilities(self, workspace: str, include_disabled: bool = False) -> dict[str, bool]:
        with self.connect() as db:
            rows = db.execute("SELECT capability,enabled FROM claims_capability_policy WHERE workspace_id=%s", (workspace,))
            result = {row["capability"]: row["enabled"] for row in rows}
        return result if include_disabled else {key: value for key, value in result.items() if value}

    def set_capability(self, workspace: str, capability: str, enabled: bool, actor: str, trace: str):
        if actor != "demo-admin":
            raise AppError("permission_denied", "Capability administration requires the synthetic administrator.", 403)
        if capability not in CAPABILITY_NAMES:
            raise AppError("not_found", "Claims capability is not registered.", 404)
        with self.connect() as db:
            db.execute("UPDATE claims_capability_policy SET enabled=%s WHERE workspace_id=%s AND capability=%s", (enabled, workspace, capability))
            self.audit(db, actor, workspace, "capability_policy", capability, "enabled" if enabled else "disabled", trace)
