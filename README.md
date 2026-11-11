# Claims Intake and Triage

Chapter 5 implementation from the MCP Engineering PRDs. This synthetic insurance sandbox demonstrates JSON-RPC 2.0 envelope validation, request/response ID preservation, claim-context MCP tools/resources/prompts, trace correlation and an adjuster-approved local claim draft.

> Synthetic claims environment only. Policies, claim statuses, evidence lists and claimant references are fixtures. Triage is not a coverage, fraud, liability or payment decision. Approving a draft creates a local PostgreSQL record only; nothing is submitted to an insurer or paid. Do not enter real claimant or regulated information.

## Run with Docker Compose

Prerequisites: Docker Engine/Desktop with Compose v2 and network access for the initial image build. Create a private password once:

```bash
python3 -c 'import os,secrets; fd=os.open(".env", os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600); f=os.fdopen(fd,"w"); f.write("POSTGRES_PASSWORD="+secrets.token_urlsafe(32)+"\nCLAIMS_SUBNET=10.253.48.0/24\n"); f.close()'
docker compose up --build -d
docker compose ps
```

Keep the ignored `.env` for later starts; the command refuses to overwrite an existing credentials file. PostgreSQL persists in the `claims-data` volume. Ports are distinct from the preceding chapter projects; all published services bind to loopback.

| Surface | URL |
|---|---|
| Claims intake workbench | <http://localhost:5178> |
| JSON-RPC envelope lab | <http://localhost:5178/jsonrpc> |
| API Explorer | <http://localhost:5178/api> |
| Swagger UI | <http://localhost:5178/docs> or <http://localhost:8005/docs> |
| OpenAPI JSON | <http://localhost:5178/openapi.json> |
| Backend readiness | <http://localhost:8005/api/v1/health> |

Demo identities are `demo-policyholder`, `demo-adjuster`, `demo-fraud` and `demo-admin`. These are public local fixtures, not production authentication.

```bash
docker compose logs --tail=80 backend
docker compose stop       # keeps .env and PostgreSQL volume
docker compose up -d      # resumes the same project
```

## Try the claims journey

1. Select the claims workspace and claim type.
2. Choose **Run claim triage**. Inspect the policy fixture, evidence checklist, existing claim status, JSON-RPC request ID, API correlation ID and MCP invocation log.
3. Open **JSON-RPC lab**. Validate a version-2.0 envelope, change its request ID and observe it preserved in the response. The lab validates only; it does not dispatch tools.
4. As a claims adjuster, preview a local claim draft using a synthetic claimant reference and incident summary.
5. Inspect and approve/reject the exact expiring snapshot. Approval creates a local draft; it does not submit a claim.
6. Inspect request, approval, draft and audit history. Open the MCP capability explorer, API Explorer and Swagger.
7. Complete the seven-question checks in each Knowledge Base topic.

## Implemented stack

| Technology | Role |
|---|---|
| Python 3.13, FastAPI, Pydantic | Typed backend, generated OpenAPI/Swagger and REST contracts |
| Official MCP Python SDK 2.3.0 | Negotiated stdio sessions for tools, resource and prompt |
| JSON-RPC 2.0 models | Version/ID/method/params/error validation and response ID preservation |
| LangChain 1.x | Read-only tools, provenance Documents and governed prompt formatting |
| LangGraph 1.x | Fixed policy/evidence/claim-status triage workflow |
| PostgreSQL 17, Psycopg 3 | Correlated requests, invocations, approvals, local drafts and audit |
| OpenTelemetry SDK | Local HTTP/MCP spans, counters and latency; external export disabled |
| React 19, TypeScript, React Router, Vite, Lucide | Claims workbench, JSON-RPC lab, API Explorer, learning UI |
| pytest, Vitest/Testing Library, Playwright | Contract, domain, MCP protocol, UI and browser tests |
| Docker Compose, nginx | Isolated PostgreSQL, backend and React/static frontend |

Dependencies are pinned in [backend/requirements.lock](backend/requirements.lock) and [frontend/package-lock.json](frontend/package-lock.json). No external language model or LangSmith exporter is used.

## APIs and protocol

See [docs/API.md](docs/API.md) for all HTTP operations and the JSON-RPC/MCP capability catalog. FastAPI generates the shared contract used by the API Explorer, Swagger and `/openapi.json`. The official MCP SDK handles the actual MCP protocol; the JSON-RPC lab demonstrates envelope validation without pretending a REST route is an MCP method.

The host preserves three distinct identifiers: HTTP `correlation_id`, JSON-RPC request/response `id`, and the persisted intake request ID. MCP invocations are linked to all available request/trace identifiers.

## Tests

```bash
docker compose exec -T backend python -m pytest -q -p no:cacheprovider
cd frontend
npm ci
npm test
npm run build
npx playwright install chromium   # only if Playwright's browser is absent
npm run test:e2e
npm run screenshots              # requires the running Compose app
```

## Working screenshots

The [screenshot index](docs/screenshots/index.md) links 15 current desktop/mobile, message, approval, API and Swagger captures generated from the working Compose project.

- [Claims dashboard](docs/screenshots/01-claims-dashboard.png)
- [Claim triage evidence](docs/screenshots/02-claim-triage.png)
- [Local draft approval preview](docs/screenshots/03-claim-draft-preview.png)
- [JSON-RPC envelope lab](docs/screenshots/05-jsonrpc-envelope-lab.png)
- [Explain the Code](docs/screenshots/08-explain-the-code.png)
- [Tools & Frameworks](docs/screenshots/09-tools-and-frameworks.png)
- [API Explorer](docs/screenshots/12-api-explorer.png)
- [Swagger UI](docs/screenshots/13-swagger.png)
- [Mobile claims layout](docs/screenshots/15-claims-mobile.png)

## Scope and limits

This folder implements the Chapter 5 Claims Intake and Triage PRD only. Chapters 1–4 have separate implementations; Chapters 6–45 remain pending individual projects. The sample triage does not evaluate coverage, fraud, liability or payment. A local draft is not a filed claim. Production authentication, insurer integration, regulated-data handling, retention/backup policy, external telemetry, load/SLO validation and independent claims review remain out of scope.
