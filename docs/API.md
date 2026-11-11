# Claims Intake and Triage API

The live FastAPI contract is available in the [in-app API Explorer](http://localhost:5178/api), [Swagger UI](http://localhost:5178/docs) and [OpenAPI JSON](http://localhost:5178/openapi.json). The direct backend is at `http://localhost:8005`.

Protected endpoints require `Authorization: Bearer <demo-token>`. Local tokens are `demo-policyholder`, `demo-adjuster`, `demo-fraud` and `demo-admin`; they are not production authentication. Mutations also require `X-Requested-With: claims-intake`. Claim intake requires `Idempotency-Key`.

## HTTP operations

| Method | Path | Purpose | Access |
|---|---|---|---|
| GET | `/api/v1/health` | PostgreSQL readiness and protocol metadata | Local health |
| GET | `/api/v1/demo-identities` | List synthetic identity labels and workspaces | Public local demo |
| GET | `/api/v1/session` | Resolve bearer identity | Authenticated |
| GET | `/api/v1/workspaces` | List authorized claims workspaces | Authenticated |
| GET | `/api/v1/claim-types` | List supported synthetic categories and policy references | Authenticated |
| GET | `/api/v1/capabilities?workspace_id=...` | Discover enabled MCP tools, claim resource and prompt | Authenticated, live SDK discovery |
| POST | `/api/v1/jsonrpc/validate` | Validate a JSON-RPC 2.0 envelope; preserve its ID; never dispatch | Authenticated |
| GET | `/api/v1/resources/claims/{claim_id}?workspace_id=...` | Read a scoped claim MCP resource | Authenticated, scoped |
| POST | `/api/v1/requests` | Run correlated policy/evidence/status triage | Authenticated, scoped, idempotency key |
| GET | `/api/v1/requests/{request_id}?workspace_id=...` | Read result and persisted RPC/MCP invocation records | Request owner/workspace |
| POST | `/api/v1/requests/{request_id}/preview` | Preview an exact local claim draft | Adjuster/admin |
| POST | `/api/v1/approvals/{approval_id}/decision` | Approve/reject the exact snapshot | Snapshot actor/workspace |
| GET | `/api/v1/history?workspace_id=...` | Read intake, approvals, drafts and audit | Authenticated, scoped |
| POST | `/api/v1/requests/{request_id}/feedback` | Record helpful, incorrect or unsafe feedback | Request owner/workspace |
| GET | `/api/v1/admin/capabilities?workspace_id=...` | Inspect workspace policy | Synthetic administrator |
| PATCH | `/api/v1/admin/capabilities/{capability_id}` | Enable/disable a registered capability | Synthetic administrator |
| GET | `/api/v1/telemetry` | Read local HTTP/MCP counters | Synthetic administrator |

## JSON-RPC validation

`POST /api/v1/jsonrpc/validate` accepts an envelope such as:

```json
{
  "jsonrpc": "2.0",
  "id": "claim-intake-41",
  "method": "tools/call",
  "params": {"name": "policy_lookup", "arguments": {"claim_type": "auto"}}
}
```

The response preserves `id` and returns a local validation result with `correlation_id`. This route does not dispatch the named MCP method. The real MCP session is managed by the official Python SDK; each host invocation is separately recorded with its MCP protocol, RPC ID, request ID and API correlation ID.

Invalid JSON-RPC requests fail validation. JSON-RPC errors use the standard `jsonrpc`, `id` and `error` object with integer `code`, `message` and optional `data`; a response cannot contain both `result` and `error`.

## Claim draft approval

`POST /api/v1/requests/{request_id}/preview` accepts a synthetic claimant reference, loss date and incident summary. It binds those fields to the triage request, actor, workspace and policy reference in an expiring PostgreSQL snapshot. A preview is not a claim submission.

`POST /api/v1/approvals/{approval_id}/decision` accepts `{ "decision": "approve" }` or `{ "decision": "reject" }`. An approved decision invokes only `create_claim_draft`; the resulting record is local and idempotent. No insurer is contacted and no coverage, fraud or payment decision is made.

## MCP capabilities

| Name | Type | Access | Behavior |
|---|---|---|---|
| `policy_lookup` | Tool | Read-only | Read synthetic policy coverage metadata |
| `evidence_checklist` | Tool | Read-only | Return a versioned checklist by claim type |
| `claim_status` | Tool | Read-only | Read existing synthetic workspace claim status |
| `create_claim_draft` | Tool | Side-effecting, approval-gated | Create a local draft only |
| `claims://{workspace_id}/claims/{claim_id}` | Resource | Read-only | Return a workspace-scoped claim record |
| `guided_claim_intake` | Prompt | Reviewed template | Guide bounded evidence-first intake |

Errors use `{ "error": { "category", "message", "retryable", "correlation_id" } }`. Credentials, raw stack traces and hidden prompts are never returned.
