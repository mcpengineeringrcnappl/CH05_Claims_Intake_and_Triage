import { useEffect, useState, type FormEvent } from 'react'
import { ArrowRight, BadgeCheck, CheckCircle2, CircleAlert, ClipboardCheck, FileCode2, History as HistoryIcon, Menu, MessageSquare, Network, ShieldAlert, ShieldCheck, X } from 'lucide-react'
import { Link, NavLink, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import ApiExplorer from './ApiExplorer'
import { api, errorMessage, type Approval, type Capability, type ClaimRequest, type ClaimsHistory, type Identity, type RpcResponse, type Workspace } from './api'
import { CheckMyUnderstanding, KnowledgeBase } from './KnowledgeBase'
import { topics } from './knowledge'

function Navigation({ identity, open, onClose }: { identity: Identity | null; open: boolean; onClose: () => void }) {
  return <>
    <aside className={`sidebar ${open ? 'sidebar-open' : ''}`}>
      <Link to="/" className="brand" onClick={onClose}><span className="brand-mark"><ShieldCheck size={21} /></span><span><strong>Claimline</strong><small>INSURANCE OPERATIONS / 05</small></span></Link>
      <p className="nav-caption">CLAIMS WORKSPACE</p>
      <nav className="primary-nav" aria-label="Main navigation">
        <NavLink to="/" end onClick={onClose}><ClipboardCheck size={17} />Claims intake</NavLink>
        <NavLink to="/capabilities" onClick={onClose}><Network size={17} />MCP capabilities</NavLink>
        <NavLink to="/jsonrpc" onClick={onClose}><MessageSquare size={17} />JSON-RPC lab</NavLink>
        <NavLink to="/history" onClick={onClose}><HistoryIcon size={17} />Claim history</NavLink>
        <NavLink to="/api" onClick={onClose}><FileCode2 size={17} />API Explorer</NavLink>
        {identity?.role === 'administrator' && <NavLink to="/admin" onClick={onClose}><ShieldAlert size={17} />Capability policy</NavLink>}
      </nav>
      <p className="nav-caption kb-caption">KNOWLEDGE BASE</p>
      <nav className="knowledge-nav" aria-label="Knowledge Base">{topics.map((topic) => <NavLink to={`/knowledge/${topic.id}`} key={topic.id} onClick={onClose}>{topic.title}</NavLink>)}</nav>
      <div className="sidebar-bottom"><div className="sidebar-status"><span className="status-lamp" />Synthetic claims environment</div><a className="swagger-link" href="/docs" target="_blank" rel="noreferrer"><FileCode2 size={15} />Swagger UI <span>↗</span></a><NavLink className="quiz-link" to="/quiz" onClick={onClose}><CheckCircle2 size={18} />Check My Understanding</NavLink></div>
    </aside>
    {open && <button aria-label="Close navigation" className="nav-scrim" onClick={onClose} />}
  </>
}

function MessageFlow() {
  return <ol className="flow-map" aria-label="Correlated claims intake message flow">
    {[['01', 'Validate envelope', 'JSON-RPC 2.0 + request ID'], ['02', 'Resolve policy context', 'Workspace-scoped MCP read'], ['03', 'Collect evidence needs', 'Typed result + provenance'], ['04', 'Preserve correlation', 'RPC ID + trace ID'], ['05', 'Preview local draft', 'Adjuster approval required']].map(([number, title, caption]) => <li key={number}><span>{number}</span><strong>{title}</strong><small>{caption}</small></li>)}
  </ol>
}

function IntakeDashboard({ workspaceId, role, onCreated }: { workspaceId: string; role: string; onCreated: (record: ClaimRequest) => void }) {
  const [claimType, setClaimType] = useState<'auto' | 'property' | 'liability'>('auto')
  const [question, setQuestion] = useState('')
  const [request, setRequest] = useState<ClaimRequest | null>(null)
  const [preview, setPreview] = useState<Approval | null>(null)
  const [claimant, setClaimant] = useState('SYN-CLAIM-01')
  const [lossDate, setLossDate] = useState('2026-11-01')
  const [summary, setSummary] = useState('Synthetic incident summary for adjuster review')
  const [failure, setFailure] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  async function runTriage(event: FormEvent) {
    event.preventDefault(); setBusy(true); setFailure(''); setNotice(''); setPreview(null)
    try {
      const result = await api<ClaimRequest>('/requests', { method: 'POST', headers: { 'Idempotency-Key': crypto.randomUUID() },
        body: { workspace_id: workspaceId, claim_type: claimType, question } })
      setRequest(result); onCreated(result)
    } catch (error) { setFailure(errorMessage(error)) } finally { setBusy(false) }
  }
  async function createPreview(event: FormEvent) {
    event.preventDefault(); if (!request) return
    setBusy(true); setFailure('')
    try {
      setPreview(await api<Approval>(`/requests/${request.id}/preview`, { method: 'POST',
        body: { workspace_id: workspaceId, claimant_reference: claimant, loss_date: lossDate, summary } }))
    } catch (error) { setFailure(errorMessage(error)) } finally { setBusy(false) }
  }
  async function decide(decision: 'approve' | 'reject') {
    if (!preview) return
    setBusy(true); setFailure('')
    try {
      const result = await api<{ claim_id?: string; status: string; duplicate_protected: boolean }>(`/approvals/${preview.id}/decision`, { method: 'POST', body: { decision } })
      setNotice(decision === 'reject' ? 'Preview rejected. No claim draft was created.' : `Local claim draft ${result.claim_id} created. Nothing was submitted to an insurer.`)
      setPreview(null); onCreated(request!)
    } catch (error) { setFailure(errorMessage(error)) } finally { setBusy(false) }
  }
  const result = request?.result
  return <section className="page dashboard-page">
    <header className="dashboard-hero"><div><p className="eyebrow">CHAPTER 05 / INSURANCE MESSAGE ENGINEERING</p><h1>Messages that match.<br /><em>Claims that can be traced.</em></h1><p>Validate a correlated intake, read policy and evidence context, and keep claim creation behind an adjuster-approved local draft.</p><span className="synthetic-label"><span /> SYNTHETIC CLAIMS · NO SUBMISSION</span></div><div className="claims-hero-art" aria-label="Illustration of validated claim message envelopes"><div className="message-envelope"><b>JSON-RPC 2.0</b><span>id: intake-41</span><i>params ✓</i></div><div className="message-envelope envelope-two"><b>MCP response</b><span>correlation ✓</span><i>result / error</i></div><div className="message-correlation" /></div></header>
    <MessageFlow />
    <div className="dashboard-columns">
      <form className="request-panel" onSubmit={(event) => void runTriage(event)}>
        <div className="section-heading"><div><p className="eyebrow">CORRELATED INTAKE</p><h2>Start claim triage</h2></div><span className="read-only-badge"><ShieldCheck size={15} /> Read-only workflow</span></div>
        <label>Claim category<select aria-label="Claim category" value={claimType} onChange={(event) => setClaimType(event.target.value as typeof claimType)}><option value="auto">Auto</option><option value="property">Property</option><option value="liability">Liability</option></select></label>
        <label>Question <span className="optional">optional</span><textarea rows={2} maxLength={500} value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Example: Which evidence items are still needed?" /></label>
        <p className="field-note">Question notes are retained in the synthetic intake record; no external model is called.</p>
        <button className="primary-button" disabled={busy}>{busy ? 'Validating claim context…' : 'Run claim triage'} <ArrowRight size={16} /></button>
        {failure && <div className="error-banner" role="alert">{failure}</div>}
      </form>
      <aside className="principle-panel"><div className="principle-icon"><BadgeCheck size={21} /></div><p className="eyebrow">DECISION BOUNDARY</p><h2>Intake is not adjudication.</h2><p>Policy facts, existing status and checklist items are evidence for an adjuster. They do not decide coverage or payment.</p><ul><li>RPC IDs and trace IDs stay distinct and visible.</li><li>Malformed messages fail with stable categories.</li><li>Claim drafts require separate adjuster approval.</li></ul></aside>
    </div>
    {request && result && <section className="result-section" aria-label="Claim triage result">
      <div className="result-heading"><div><p className="eyebrow">INTAKE {request.id.slice(0, 12)} / {result.triage.toUpperCase()}</p><h2>{result.policy.policy_id} · {result.claim_type}</h2><p>Policy status: {result.policy.status} · deductible fixture: ${(result.policy.deductible_cents / 100).toFixed(2)}</p></div><span className={`priority-chip ${result.triage}`}>{result.triage.replaceAll('_', ' ')}</span></div>
      <div className="result-body"><article className="recommendation-copy"><h3>Evidence checklist</h3><ul>{result.evidence_checklist.map((item) => <li key={item}>{item}</li>)}</ul><h3>Policy and claim context</h3><p>Covered categories in fixture: {result.policy.coverage.join(', ')}</p>{result.existing_claim ? <p>Existing claim: {result.existing_claim.claim_id} · {result.existing_claim.status}</p> : <p>No existing claim was matched to this workspace/type.</p>}<h3>Triage rationale</h3><ul>{result.rationale.map((item) => <li key={item}>{item}</li>)}</ul><p className="muted">{result.limitations}</p></article>
        <article className="source-panel"><h3>Message and source provenance</h3><div className="source-row"><strong>JSON-RPC request ID</strong><code>{result.rpc_request_id}</code><small>JSON-RPC {result.rpc_version}</small></div>{result.sources.map((source) => <div className="source-row" key={source.uri}><strong>{source.label}</strong><code>{source.uri}</code><small>{source.provider} · {source.updated_at} · {source.classification}</small></div>)}<details><summary>Actual MCP/JSON-RPC invocation log</summary><pre>{JSON.stringify(request.invocations, null, 2)}</pre></details></article></div>
      {role === 'claims adjuster' || role === 'administrator' ? <form className="action-preview-form" onSubmit={(event) => void createPreview(event)}><h3>Preview a local claim draft</h3><p>A preview is not a submission. The adjuster must approve its exact snapshot.</p><div className="preview-fields"><label>Synthetic claimant reference<input required pattern="SYN-[A-Z0-9-]{4,24}" value={claimant} onChange={(event) => setClaimant(event.target.value)} /></label><label>Loss date<input type="date" required value={lossDate} onChange={(event) => setLossDate(event.target.value)} /></label></div><label>Incident summary<textarea minLength={12} maxLength={500} required value={summary} onChange={(event) => setSummary(event.target.value)} /></label><button className="primary-button" disabled={busy}>Preview local draft</button></form> : <div className="callout"><ShieldAlert size={18} /><p>Claim draft preview is limited to adjusters and administrators.</p></div>}
      {preview && <article className="approval-preview"><p className="eyebrow">APPROVAL SNAPSHOT / {preview.id.slice(0, 12)}</p><h3>Inspect before deciding</h3><p>{preview.explanation}</p><pre>{JSON.stringify(preview.snapshot, null, 2)}</pre><div className="preview-actions"><button className="quiet-button" disabled={busy} onClick={() => void decide('reject')}>Reject and keep unchanged</button><button className="primary-button" disabled={busy} onClick={() => void decide('approve')}>Approve local draft</button></div><small>Expires {new Date(preview.expires_at).toLocaleString()}</small></article>}
      {notice && <div className="success-banner" role="status">{notice}</div>}
      <div className="trace-line">API correlation <code>{request.correlation_id}</code><span>·</span> JSON-RPC ID <code>{result.rpc_request_id}</code><span>·</span> MCP {result.rpc_version}</div>
    </section>}
  </section>
}

function JsonRpcLab() {
  const [rpcId, setRpcId] = useState('claims-demo-41')
  const [method, setMethod] = useState('tools/call')
  const [params, setParams] = useState('{"name":"policy_lookup","arguments":{"claim_type":"auto"}}')
  const [response, setResponse] = useState<RpcResponse | null>(null)
  const [failure, setFailure] = useState('')
  async function validate(event: FormEvent) {
    event.preventDefault(); setFailure(''); setResponse(null)
    try {
      const value = JSON.parse(params) as Record<string, unknown>
      setResponse(await api<RpcResponse>('/jsonrpc/validate', { method: 'POST', body: { jsonrpc: '2.0', id: rpcId, method, params: value } }))
    } catch (error) { setFailure(errorMessage(error)) }
  }
  return <section className="page"><header className="page-heading"><p className="eyebrow">MESSAGE ENGINEERING / JSON-RPC 2.0</p><h1>Envelope inspector</h1><p>Validate version, request ID, method and object params. This local endpoint validates the envelope; it does not dispatch an MCP method.</p></header><form className="request-panel rpc-form" onSubmit={(event) => void validate(event)}><label>Request ID<input value={rpcId} onChange={(event) => setRpcId(event.target.value)} required /></label><label>Method<input value={method} onChange={(event) => setMethod(event.target.value)} required /></label><label>Params · JSON object<textarea rows={7} className="code-input" value={params} onChange={(event) => setParams(event.target.value)} /></label><button className="primary-button">Validate envelope</button></form>{failure && <div className="error-banner" role="alert">{failure}</div>}{response && <section className="rpc-response"><p className="eyebrow">JSON-RPC RESPONSE / ID PRESERVED</p><pre>{JSON.stringify(response, null, 2)}</pre><p>Response ID equals request ID: <strong>{response.id === rpcId ? 'yes' : 'no'}</strong></p></section>}<article className="callout"><MessageSquare size={19} /><p><strong>MCP handles the wire protocol.</strong> The backend uses the official MCP SDK; this inspector teaches JSON-RPC envelope validation and correlation without pretending the REST route is an MCP request.</p></article></section>
}

function CapabilitiesPage({ items }: { items: Capability[] }) {
  return <section className="page"><header className="page-heading"><p className="eyebrow">OFFICIAL MCP SDK DISCOVERY</p><h1>Claims capabilities</h1><p>Tools, claim resource and prompt discovered from the configured insurance MCP server.</p></header><div className="capability-stats"><strong>{items.length}</strong><span>registered tools/resources/prompts</span><code>{items[0]?.protocol_version}</code></div><div className="capability-grid">{items.map((item) => <article className="capability-card" key={item.id}><span className={`kind-chip ${item.kind}`}>{item.kind}{item.side_effect ? ' / approval' : ' / read-only'}</span><h2>{item.name.replaceAll('_', ' ')}</h2><p>{item.description}</p>{item.uri && <code>{item.uri}</code>}<small>Owner: {item.owner}</small><details><summary>Input schema</summary><pre>{JSON.stringify(item.input_schema, null, 2)}</pre></details></article>)}</div></section>
}

function HistoryPage({ workspaceId, refreshKey }: { workspaceId: string; refreshKey: number }) {
  const [history, setHistory] = useState<ClaimsHistory | null>(null)
  const [failure, setFailure] = useState('')
  useEffect(() => { let active = true; api<ClaimsHistory>(`/history?workspace_id=${encodeURIComponent(workspaceId)}`).then((value) => { if (active) setHistory(value) }).catch((error: unknown) => { if (active) setFailure(errorMessage(error)) }); return () => { active = false } }, [workspaceId, refreshKey])
  return <section className="page"><header className="page-heading"><p className="eyebrow">POSTGRESQL / CORRELATED AUDIT</p><h1>Claim history</h1><p>Intakes, approval snapshots, local claim drafts and audit records in the selected workspace.</p></header>{failure && <div className="error-banner" role="alert">{failure}</div>}<article className="history-table-wrap"><h2>Intake requests</h2>{history?.requests.map((item) => <div className="source-row" key={item.id}><strong>{item.claim_type} / {item.status}</strong><code>{item.id} · {item.correlation_id}</code><small>{new Date(item.created_at).toLocaleString()}</small></div>)}{!history?.requests.length && <p className="empty-state">No claim intake records yet.</p>}</article><div className="two-column"><article className="history-table-wrap"><h2>Local claim drafts</h2>{history?.drafts.map((draft) => <div className="source-row" key={draft.claim_id}><strong>{draft.claim_id} / {draft.status}</strong><small>{draft.claim_type} · {draft.correlation_id}</small></div>)}{!history?.drafts.length && <p className="empty-state">No approved drafts.</p>}</article><article className="history-table-wrap"><h2>Approvals</h2>{history?.approvals.map((approval) => <div className="source-row" key={approval.id}><strong>{approval.id.slice(0, 12)} / {approval.status}</strong><small>{new Date(approval.created_at).toLocaleString()}</small></div>)}{!history?.approvals.length && <p className="empty-state">No approval records.</p>}</article></div><article className="history-table-wrap"><h2>Audit events</h2>{history?.audit.map((entry, index) => <div className="source-row" key={`${entry.resource}-${index}`}><strong>{entry.action} / {entry.outcome}</strong><code>{entry.resource} · {entry.correlation_id}</code></div>)}</article></section>
}

function AdminPage({ workspaceId, capabilities }: { workspaceId: string; capabilities: Capability[] }) {
  const [policy, setPolicy] = useState<Record<string, boolean>>({})
  const [metrics, setMetrics] = useState<{ request_count: number; mcp_tool_call_count: number; exporter: string } | null>(null)
  const [failure, setFailure] = useState('')
  useEffect(() => { let active = true; Promise.all([api<{ capabilities: { name: string; enabled: boolean }[] }>(`/admin/capabilities?workspace_id=${encodeURIComponent(workspaceId)}`), api<typeof metrics>('/telemetry')]).then(([result, telemetry]) => { if (active) { setPolicy(Object.fromEntries(result.capabilities.map((item) => [item.name, item.enabled]))); setMetrics(telemetry) } }).catch((error: unknown) => { if (active) setFailure(errorMessage(error)) }); return () => { active = false } }, [workspaceId])
  return <section className="page"><header className="page-heading"><p className="eyebrow">ADMIN / WORKSPACE POLICY</p><h1>Claims capabilities</h1><p>Manage workspace policy and inspect locally retained telemetry.</p></header>{failure && <div className="error-banner" role="alert">{failure}</div>}<div className="metric-strip"><div><strong>{metrics?.request_count ?? '—'}</strong><span>HTTP requests</span></div><div><strong>{metrics?.mcp_tool_call_count ?? '—'}</strong><span>MCP calls</span></div><div><strong>Local</strong><span>{metrics?.exporter ?? 'Telemetry loading'}</span></div></div><div className="capability-grid">{capabilities.map((item) => <article className="capability-card" key={item.id}><h2>{item.name}</h2><p>{item.description}</p><label className="toggle-row"><input type="checkbox" checked={policy[item.name] ?? true} onChange={(event) => { const enabled = event.target.checked; void api(`/admin/capabilities/${item.name}`, { method: 'PATCH', body: { workspace_id: workspaceId, enabled } }).then(() => setPolicy((current) => ({ ...current, [item.name]: enabled }))).catch((error: unknown) => setFailure(errorMessage(error))) }} />Enabled</label></article>)}</div></section>
}

export default function App() {
  const [identity, setIdentity] = useState<Identity | null>(null)
  const [identities, setIdentities] = useState<Identity[]>([])
  const [workspaces, setWorkspaces] = useState<Workspace[]>([])
  const [workspace, setWorkspace] = useState('claims-east')
  const [capabilities, setCapabilities] = useState<Capability[]>([])
  const [failure, setFailure] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const [menuOpen, setMenuOpen] = useState(false)
  const location = useLocation()

  async function loadIdentity(token: string) {
    sessionStorage.setItem('claims-demo-token', token)
    const person = await api<Identity>('/session')
    setIdentity(person)
    const choices = await api<{ workspaces: Workspace[] }>('/workspaces')
    setWorkspaces(choices.workspaces)
    const next = choices.workspaces.some((item) => item.id === workspace) ? workspace : choices.workspaces[0]?.id ?? ''
    setWorkspace(next)
    setCapabilities((await api<{ capabilities: Capability[] }>(`/capabilities?workspace_id=${encodeURIComponent(next)}`)).capabilities)
  }

  useEffect(() => { void (async () => { try { const result = await api<{ identities: Identity[] }>('/demo-identities'); setIdentities(result.identities); await loadIdentity(sessionStorage.getItem('claims-demo-token') ?? 'demo-adjuster') } catch (error) { setFailure(errorMessage(error)) } })() }, [])
  async function changeWorkspace(next: string) { setWorkspace(next); setFailure(''); try { setCapabilities((await api<{ capabilities: Capability[] }>(`/capabilities?workspace_id=${encodeURIComponent(next)}`)).capabilities) } catch (error) { setFailure(errorMessage(error)) } }
  useEffect(() => { setMenuOpen(false); window.scrollTo({ top: 0 }) }, [location.pathname])
  const selected = workspaces.find((item) => item.id === workspace)

  return <div className="app-shell"><Navigation identity={identity} open={menuOpen} onClose={() => setMenuOpen(false)} /><main className="main-shell">
    <header className="topbar"><button className="menu-toggle" aria-label={menuOpen ? 'Close navigation' : 'Open navigation'} onClick={() => setMenuOpen((value) => !value)}>{menuOpen ? <X size={20} /> : <Menu size={20} />}</button><div className="current-context"><span className="eyebrow">CURRENT CLAIMS WORKSPACE</span><strong>{selected?.name ?? 'Loading claims workspace'}</strong></div><div className="context-selectors"><label>Demo identity<select aria-label="Demo identity" value={identity ? identities.find((person) => person.id === identity.id)?.token ?? '' : ''} onChange={(event) => void loadIdentity(event.target.value)}>{identities.map((person) => <option key={person.token} value={person.token}>{person.name} - {person.role}</option>)}</select></label><label>Workspace<select aria-label="Claims workspace" value={workspace} onChange={(event) => void changeWorkspace(event.target.value)}>{workspaces.map((item) => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label></div></header>
    <div className="environment-ribbon"><ShieldCheck size={16} /><span>Synthetic insurance fixtures · no coverage decision or claim submission</span><Link to="/knowledge/about">About this project</Link></div>
    {failure && <div className="global-error" role="alert"><CircleAlert size={18} />{failure}<button onClick={() => setFailure('')} aria-label="Dismiss error"><X size={15} /></button></div>}
    <div className="main-content"><Routes>
      <Route path="/" element={<IntakeDashboard workspaceId={workspace} role={identity?.role ?? ''} onCreated={() => setRefreshKey((value) => value + 1)} />} />
      <Route path="/capabilities" element={<CapabilitiesPage items={capabilities} />} />
      <Route path="/jsonrpc" element={<JsonRpcLab />} />
      <Route path="/history" element={<HistoryPage workspaceId={workspace} refreshKey={refreshKey} />} />
      <Route path="/api" element={<ApiExplorer workspaceId={workspace} />} />
      <Route path="/knowledge/:topicId" element={<KnowledgeBase />} />
      <Route path="/knowledge" element={<Navigate to="/knowledge/about" replace />} />
      <Route path="/quiz" element={<CheckMyUnderstanding />} />
      <Route path="/admin" element={identity?.role === 'administrator' ? <AdminPage workspaceId={workspace} capabilities={capabilities} /> : <section className="page"><h1>Administrator access required</h1></section>} />
      <Route path="*" element={<section className="page"><h1>Page not found</h1><Link to="/">Return to claims intake</Link></section>} />
    </Routes></div>
    <footer><span>CLAIMS INTAKE AND TRIAGE / CHAPTER 05</span><span>Local draft only · no coverage decision</span><Link to="/api"><FileCode2 size={15} />API docs</Link></footer>
  </main></div>
}
