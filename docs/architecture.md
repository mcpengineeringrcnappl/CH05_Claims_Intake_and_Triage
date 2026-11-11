# Claims Intake and Triage Architecture

```mermaid
flowchart LR
  U[Policyholder or adjuster] --> UI[React claims workbench]
  UI --> API[FastAPI host / BFF]
  API --> AUTH[Identity and workspace policy]
  API --> GRAPH[LangGraph read-only triage]
  GRAPH --> LC[LangChain tools and source Documents]
  LC --> MCP[Official MCP stdio client]
  MCP --> SERVER[Claims MCP server]
  SERVER --> CLAIMS[Policy, evidence and status fixtures]
  API --> DB[(PostgreSQL requests, RPC IDs, approvals and audit)]
  API --> LAB[JSON-RPC envelope inspector]
  GRAPH --> OUT[Triage + evidence + correlation]
  OUT --> UI
  UI --> PREVIEW[Adjuster-bound draft preview]
  PREVIEW --> DECISION[Approve or reject]
  DECISION --> DRAFT[Local claim draft only]
```

The backend separates HTTP routes, JSON-RPC envelope validation, MCP session/client, claims domain and PostgreSQL persistence. The host graph reads policy, evidence checklist and claim status; it cannot call `create_claim_draft`. That side-effecting tool requires a separate actor/workspace-bound, expiring approval snapshot and creates a local draft only.

The API trace/correlation ID, JSON-RPC message ID and intake request ID are distinct fields. They are propagated and stored rather than inferred from request text. The official MCP SDK owns actual protocol framing and negotiation; the JSON-RPC lab validates envelope structure without emulating MCP methods over REST.

All claim/policy fixtures are synthetic. Triage is not coverage adjudication, fraud scoring, liability determination, payment authorization or claim submission. Production requires verified identity, insurer integration review, regulated-data governance, retention, recovery and operational qualification.
