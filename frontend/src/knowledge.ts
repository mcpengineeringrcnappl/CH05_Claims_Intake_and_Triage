export interface Fact { question: string; answer: string; explanation: string }
export interface Topic { id: string; title: string; subtitle: string; facts: Fact[] }

export const topics: Topic[] = [
  { id: 'about', title: 'About this Project', subtitle: 'A synthetic insurance intake sandbox for correlated, validated message workflows.', facts: [
    { question: 'What does Claims Intake and Triage help an adjuster do?', answer: 'Review policy context, evidence needs and existing claim status.', explanation: 'It prepares a triage summary; it does not decide coverage, liability or payment.' },
    { question: 'What data belongs in this demo?', answer: 'Only synthetic or approved masked claim examples.', explanation: 'Never enter real policyholder data, financial details or medical information.' },
    { question: 'What is the triage priority?', answer: 'A deterministic review routing cue based on synthetic policy/status fixtures.', explanation: 'It is not a fraud score or claim outcome.' },
    { question: 'Does the intake create a submitted claim?', answer: 'No. Approval creates only a local claim draft.', explanation: 'No carrier system, payment or external claims database is contacted.' },
    { question: 'Who can preview a claim draft?', answer: 'A synthetic claims adjuster or administrator.', explanation: 'The server checks role, workspace, actor and exact request snapshot.' },
    { question: 'What makes a message traceable?', answer: 'JSON-RPC request ID, API correlation ID and MCP invocation records.', explanation: 'The IDs are preserved through validation and recorded for audit.' },
    { question: 'Is the identity selector production authentication?', answer: 'No. It is a local synthetic bearer-token fixture.', explanation: 'A production insurer must use verified identity and managed secrets.' },
  ] },
  { id: 'architecture', title: 'Architecture & Trust Boundaries', subtitle: 'Host policy, official MCP sessions and JSON-RPC envelope checks are separate layers.', facts: [
    { question: 'Where is workspace access enforced?', answer: 'In FastAPI and again at MCP server resource/tool boundaries.', explanation: 'A request body cannot grant another claims workspace.' },
    { question: 'What is the host responsible for?', answer: 'Identity, authorization, idempotency, orchestration, approval and audit.', explanation: 'The browser is not the trust boundary.' },
    { question: 'What does the MCP server own?', answer: 'Policy lookup, evidence checklists, claim status, resource and prompt.', explanation: 'The create-draft tool is a separate approved local write.' },
    { question: 'Why validate JSON-RPC envelopes?', answer: 'To check version, method, params and request ID before using the result.', explanation: 'Malformed or mismatched message IDs fail rather than being correlated by guess.' },
    { question: 'What does the request ID connect?', answer: 'The normalized JSON-RPC request and response pair.', explanation: 'The API correlation ID is separately preserved in database audit records.' },
    { question: 'What must a JSON-RPC error contain?', answer: 'An error object with integer code, message and optional data.', explanation: 'A response must contain either result or error, never both.' },
    { question: 'What does the MCP SDK handle?', answer: 'Actual protocol initialization, capability discovery and tool/resource/prompt transport.', explanation: 'The REST routes serve the UI and are not represented as the MCP wire protocol.' },
  ] },
  { id: 'workflow', title: 'Workflow & Infographics', subtitle: 'A correlated request gathers policy and evidence before a human-approved draft.', facts: [
    { question: 'What are the read stages?', answer: 'Policy lookup, evidence checklist and existing claim status.', explanation: 'The graph does not include claim creation or settlement.' },
    { question: 'Where is the request ID generated?', answer: 'The host assigns a stable intake request ID before the MCP stages.', explanation: 'Each JSON-RPC message also gets an ID linked to that request.' },
    { question: 'What does a liability policy marked review do?', answer: 'Routes the intake to manual review.', explanation: 'It does not infer exclusion, liability or coverage denial.' },
    { question: 'What happens when a message ID is mismatched?', answer: 'The adapter rejects the response as a provider-contract error.', explanation: 'It never associates a reply with a different outstanding request.' },
    { question: 'When is a claim draft created?', answer: 'After an adjuster previews and separately approves the exact snapshot.', explanation: 'Rejecting or expiring a preview creates no draft.' },
    { question: 'What preserves an audit trail?', answer: 'Claim request, actor, workspace, JSON-RPC ID, correlation ID and decision records.', explanation: 'Raw secrets and hidden prompts are not logged.' },
    { question: 'What does the workflow infographic represent?', answer: 'Message validation, scoped reads, triage, preview and human decision.', explanation: 'The request view includes actual protocol invocation evidence.' },
  ] },
  { id: 'code', title: 'Explain the Code', subtitle: 'Trace message validation and MCP calls across the real Python modules.', facts: [
    { question: 'Where are JSON-RPC envelopes typed?', answer: 'backend/app/models.py defines request, error and response schemas.', explanation: 'The response validator requires exactly one result or error.' },
    { question: 'Where are JSON-RPC message helpers?', answer: 'backend/app/jsonrpc.py validates envelopes and preserves IDs.', explanation: 'The host rejects unsupported versions and malformed params.' },
    { question: 'Where does the MCP server declare capabilities?', answer: 'backend/app/claims_mcp.py owns tools, claim resource and prompt.', explanation: 'The official SDK handles the actual protocol connection.' },
    { question: 'Where is the claims triage graph?', answer: 'backend/app/claims_agent.py defines the fixed read-only LangGraph.', explanation: 'LangChain Documents and prompts retain provenance without an external model call.' },
    { question: 'Where are claim draft approvals stored?', answer: 'backend/app/store.py persists actor-bound snapshots and local drafts.', explanation: 'The approval decision and draft creation are separate audited transactions.' },
    { question: 'How is an RPC response matched?', answer: 'mcp_adapter.py checks that the normalized response ID equals its request ID.', explanation: 'Invocation rows also persist the RPC ID and API correlation ID.' },
    { question: 'Where is OpenAPI generated?', answer: 'backend/app/api.py declares FastAPI routes and strict response models.', explanation: 'Swagger and the React API Explorer read the same generated schema.' },
  ] },
  { id: 'tools', title: 'Tools & Frameworks', subtitle: 'The selected Python, React, MCP, JSON-RPC and verification stack.', facts: [
    { question: 'Which framework hosts the HTTP API?', answer: 'FastAPI with Pydantic contracts.', explanation: 'It generates the OpenAPI document and Swagger UI.' },
    { question: 'Which MCP implementation is used?', answer: 'The official Python MCP SDK over negotiated stdio sessions.', explanation: 'The server exposes real tools, resources and prompts.' },
    { question: 'How is JSON-RPC 2.0 handled?', answer: 'Typed envelopes preserve request IDs and validate result/error shapes.', explanation: 'The official MCP SDK handles its protocol messages; a local route demonstrates envelope validation.' },
    { question: 'What does LangChain provide?', answer: 'A read-only tool wrapper, provenance Documents and governed prompt formatting.', explanation: 'No external model provider is invoked in the deterministic demo.' },
    { question: 'What does LangGraph provide?', answer: 'Fixed policy, evidence and status stages for intake triage.', explanation: 'The graph cannot invoke the claim-write tool.' },
    { question: 'What state is stored in PostgreSQL?', answer: 'Requests, RPC/MCP invocation records, approvals, local drafts and audit.', explanation: 'All claim and policy examples are synthetic.' },
    { question: 'How is observability recorded?', answer: 'OpenTelemetry spans, counters and latency with external export disabled.', explanation: 'Correlation IDs connect API and protocol activity.' },
  ] },
  { id: 'glossary', title: 'Term glossary', subtitle: 'Definitions for message, claim and approval language used in the project.', facts: [
    { question: 'What is a JSON-RPC request ID?', answer: 'A string or number correlating a request and its response.', explanation: 'A notification has no ID; the request-response workflow here always uses one.' },
    { question: 'What is a JSON-RPC error object?', answer: 'A structured code/message/data object for a failed request.', explanation: 'It appears instead of result, not alongside a result.' },
    { question: 'What is a correlation ID?', answer: 'An API trace identifier shared by logs, events and audit records.', explanation: 'It is distinct from the JSON-RPC message ID.' },
    { question: 'What is an MCP resource?', answer: 'A URI-addressed read view returned by an MCP server.', explanation: 'The claims resource is scoped to a workspace and claim ID.' },
    { question: 'What is a governed prompt?', answer: 'A reviewed server-provided template for a bounded workflow.', explanation: 'It cannot decide coverage or authorize a write.' },
    { question: 'What is a claim draft?', answer: 'A local, incomplete record created after adjuster approval.', explanation: 'It is not submitted to an insurer and is not a coverage decision.' },
    { question: 'What is idempotency?', answer: 'Binding an HTTP retry key to the original actor, workspace and payload.', explanation: 'Changed payloads cannot reuse the same key.' },
  ] },
  { id: 'api', title: 'API Contracts', subtitle: 'HTTP routes, JSON-RPC envelope validation and Swagger documentation.', facts: [
    { question: 'Where can HTTP endpoints be inspected?', answer: 'The React API Explorer, Swagger UI and OpenAPI JSON.', explanation: 'All are generated from the same FastAPI route/schema definitions.' },
    { question: 'What does POST /api/v1/jsonrpc/validate do?', answer: 'Validates JSON-RPC 2.0 version, ID, method and object params.', explanation: 'It returns a correlated local acknowledgement and does not execute MCP methods.' },
    { question: 'How is an intake retry protected?', answer: 'Idempotency-Key binds it to the original request body.', explanation: 'Reusing a key with changed input returns a conflict.' },
    { question: 'Which endpoint previews a local claim draft?', answer: 'POST /api/v1/requests/{request_id}/preview.', explanation: 'The response includes the exact proposed snapshot and expiry.' },
    { question: 'Which endpoint records the adjuster decision?', answer: 'POST /api/v1/approvals/{approval_id}/decision.', explanation: 'An approved decision invokes only the local create_claim_draft tool.' },
    { question: 'What does a failure response include?', answer: 'A stable category, safe message, retryability and correlation ID.', explanation: 'Credentials, stack traces and raw internal prompts are excluded.' },
    { question: 'Are HTTP requests themselves MCP messages?', answer: 'No. REST serves the browser; the MCP SDK manages protocol sessions.', explanation: 'The JSON-RPC lab validates envelope mechanics without impersonating server methods.' },
  ] },
]

const misconceptions = [
  'An intake summary automatically determines coverage.',
  'A request ID can be changed without affecting response correlation.',
  'A policyholder can approve an adjuster-only draft action.',
  'A local claim draft is the same as a submitted insurance claim.',
]

export function questions(topic: Topic) {
  return topic.facts.map((fact, index) => {
    const options = [fact.answer, ...misconceptions]
    const shift = (index + topic.id.length) % options.length
    return { id: `${topic.id}-${index + 1}`, prompt: fact.question,
      options: [...options.slice(shift), ...options.slice(0, shift)], answer: (options.length - shift) % options.length,
      explanation: fact.explanation }
  })
}
