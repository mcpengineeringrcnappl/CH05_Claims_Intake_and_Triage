export interface Workspace { id: string; name: string; region: string }
export interface Identity { token: string; id: string; name: string; role: string; workspaces: string[] }
export interface Source { provider: string; label: string; uri: string; updated_at: string; classification: string }
export interface Policy { policy_id: string; coverage: string[]; deductible_cents: number; status: 'active' | 'review'; source: Source }
export interface ExistingClaim { claim_id: string; workspace_id: string; claim_type: string; status: string; correlation_id: string; created_at: string }
export interface Triage {
  claim_type: 'auto' | 'property' | 'liability'; policy: Policy; evidence_checklist: string[]
  existing_claim: ExistingClaim | null; triage: 'routine' | 'priority_review' | 'manual_review'
  rationale: string[]; sources: Source[]; rpc_request_id: string; rpc_version: string
  workflow_steps: string[]; limitations: string
}
export interface ClaimRequest {
  id: string; actor: string; workspace_id: string; status: 'completed' | 'failed'
  payload: { workspace_id: string; claim_type: string; question: string }
  result: Triage | null; error: { category: string; message: string; retryable: boolean } | null
  created_at: string; correlation_id: string
  invocations: { rpc_id: string; method: string; outcome: string; duration_ms: number; protocol: string; correlation_id: string }[]
}
export interface Capability {
  id: string; name: string; kind: 'tool' | 'resource' | 'prompt'; description: string
  input_schema: Record<string, unknown>; uri: string | null; side_effect: boolean; owner: string; protocol_version: string
}
export interface Approval {
  id: string; request_id: string; actor: string; workspace_id: string; snapshot: Record<string, unknown>
  status: string; created_at: string; expires_at: string; explanation: string
}
export interface ClaimsHistory {
  requests: { id: string; status: string; claim_type: string; created_at: string; correlation_id: string }[]
  approvals: { id: string; request_id: string; status: string; created_at: string; snapshot: Record<string, unknown> }[]
  drafts: { claim_id: string; claim_type: string; status: string; created_at: string; correlation_id: string }[]
  audit: { action: string; resource: string; outcome: string; correlation_id: string; created_at: string }[]
}
export interface RpcEnvelope { jsonrpc: '2.0'; id: string | number; method: string; params: Record<string, unknown> }
export interface RpcResponse { jsonrpc: '2.0'; id: string | number | null; result?: Record<string, unknown>; error?: { code: number; message: string; data?: Record<string, unknown> } }

export class ApiError extends Error {
  status: number
  category: string
  correlationId: string
  retryable: boolean
  constructor(status: number, detail: Record<string, unknown>) {
    const body = typeof detail.error === 'object' && detail.error !== null ? detail.error as Record<string, unknown> : detail
    super(typeof body.message === 'string' ? body.message : 'The API request could not be completed.')
    this.status = status
    this.category = typeof body.category === 'string' ? body.category : 'request_failed'
    this.correlationId = typeof body.correlation_id === 'string' ? body.correlation_id : ''
    this.retryable = body.retryable === true
  }
}

export async function api<T>(path: string, options: { method?: string; body?: unknown; headers?: Record<string, string>; signal?: AbortSignal } = {}): Promise<T> {
  const method = options.method ?? 'GET'
  const headers: Record<string, string> = {
    Authorization: `Bearer ${sessionStorage.getItem('claims-demo-token') ?? 'demo-adjuster'}`,
    ...options.headers,
  }
  if (method !== 'GET' && method !== 'HEAD') headers['X-Requested-With'] = 'claims-intake'
  if (options.body !== undefined) headers['Content-Type'] = 'application/json'
  const response = await fetch(`/api/v1${path}`, { method, headers,
    body: options.body === undefined ? undefined : JSON.stringify(options.body), signal: options.signal, cache: 'no-store' })
  const value = await response.json().catch(() => ({})) as Record<string, unknown>
  if (!response.ok) throw new ApiError(response.status, value)
  return value as T
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return `${error.category}: ${error.message}${error.correlationId ? ` (trace ${error.correlationId})` : ''}`
  return error instanceof Error ? error.message : 'Unexpected request failure.'
}
