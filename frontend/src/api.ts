/// <reference types="vite/client" />
import { useState, useEffect } from 'react'
export type Case = {
  case_id: string
  title: string
  organization: string
  notice: string
}
export type Loc = Record<string, string | number>
export type Ref = { location: Loc; excerpt: string }
export type Source = Ref & {
  document_id: string
  chunk_id: string
  filename: string
  case_id: string
}
export type Citation = Omit<Source, 'location'> & {
  citation_id: string
  source_location: Loc
  columns?: Record<string, string> | null
}
export type Doc = {
  document_id: string
  case_id: string
  original_filename: string
  document_type: string
  source_description: string
  parser_status: string
  error?: string
  chunk_count: number
  integrity?: {
    sha256: string
    size_bytes: number
    ingested_at: string
    mime_type: string
  }
}
export type Chunk = {
  chunk_id: string
  document_id: string
  chunk_index: number
  references: Ref[]
}
type Check = {
  claim_text: string
  claim_id: string
  support_status: string
  validation_method: string
  explanation: string
  associated_citations: string[]
}
type Validation = {
  query_id: string
  case_id: string
  validation_status: string
  claim_validations: Check[]
  answer_status: string
  abstention_reason?: string
  unresolved_claims: string[]
}
export type Answer = Validation & {
  question: string
  answer: string
  citations: Citation[]
  conflicting_citations: Citation[]
  contradiction_summary: string
  limitations: string[]
  processing_time_ms: number
  model: string
}
type Fact = {
  subject: string
  object: string
  predicate: string
  polarity: boolean
  source: Source
  original_claim: string
}
type Score = { label: string; score: number }
export type Finding = {
  contradiction_id: string
  contradiction_type: string
  review_status: string
  review_notes: string
  sources: Source[]
  fact_a: Fact
  fact_b: Fact
  detection_method: string
  explanation: string
  nli?: { forward: Score; reverse: Score }
}
export type Vertex = {
  id: string
  label: string
  type: string
  source_references: Source[]
  associated_contradiction_ids: string[]
}
type Edge = { id: string; source: string; target: string; type: string }
export type Graph = {
  nodes: { data: Vertex }[]
  edges: { data: Edge }[]
  edges_truncated: boolean
}
type Stats = { events: number; nodes: number; edges: number; timed: number }
type Event = {
  event_id: string
  event_type: string
  event_description: string
  subject: string
  related_entities: string[]
  timestamp_normalized: string | null
  time_status: string
  uncertainty: string[]
  active_conflict: boolean
  associated_contradiction_ids: string[]
  source_references: Source[]
}
type Page<T> = { items: T[]; total: number }
type Index = { indexed: number; status: string; model: string }
type Ingest = {
  parsed: number
  chunks: number
  status: string
  ingested_at?: string
}
type Hit = { chunk_id: string; document_id: string; case_id: string }
const base = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
const pending = new Map<string, Promise<unknown>>()
function request<T>(path: string, method = 'GET', body?: object): Promise<T> {
  const key = method + path + JSON.stringify(body)
  if (pending.has(key)) return pending.get(key) as Promise<T>
  const controller = new AbortController()
  const timer = setTimeout(
    () => controller.abort(),
    path.endsWith('/ask') ? 120000 : 90000,
  )
  const promise = fetch(base + path, {
    method,
    signal: controller.signal,
    ...(body
      ? {
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
        }
      : {}),
  })
    .then(async (r) => {
      const data = await r.json().catch(() => null)
      if (!r.ok || !data)
        throw new Error(
          typeof data?.detail === 'string'
            ? data.detail
            : 'Backend request failed (' +
                r.status +
                '). Check FastAPI and the selected case.',
        )
      return data as T
    })
    .catch((e) => {
      throw new Error(
        controller.signal.aborted
          ? 'Request timed out. Check the backend before retrying.'
          : e instanceof TypeError
            ? 'Backend unreachable. Start FastAPI and retry.'
            : e.message,
      )
    })
    .finally(() => {
      clearTimeout(timer)
      pending.delete(key)
    })
  pending.set(key, promise)
  return promise
}
export const system = {
  health: () => request<{ status: string }>('/health'),
  cases: () => request<Case[]>('/api/cases'),
  provider: () =>
    request<{
      configured: boolean
      provider?: string
      model?: string
      detail?: string
    }>('/api/llm/status'),
}
export function api(id: string) {
  const path = '/api/cases/' + encodeURIComponent(id)
  const get = <T>(suffix: string) => request<T>(path + suffix)
  const post = <T>(suffix: string, body?: object) =>
    request<T>(path + suffix, 'POST', body)
  return {
    manifest: () =>
      get<
        Case & {
          documents: { document_id: string; source_description: string }[]
        }
      >(''),
    ingestion: () => get<Ingest>('/ingestion-status'),
    ingest: () => post<Ingest>('/ingest'),
    docs: () => get<Page<Doc>>('/documents?limit=100'),
    chunks: () => get<Page<Chunk>>('/chunks?limit=100'),
    index: () => post<Index>('/index'),
    status: () => get<Index>('/index-status'),
    search: (query: string) =>
      post<Hit[]>('/search', { query, mode: 'hybrid', top_k: 24 }),
    ask: (question: string) =>
      post<Answer>('/ask', { question, top_k: 8, retrieval_mode: 'hybrid' }),
    validation: (q: string) =>
      get<Validation & { validated_at: string }>(
        '/queries/' + q + '/validation',
      ),
    citations: (q: string) =>
      get<{ valid_citations: Citation[]; invalid_citations: string[] }>(
        '/queries/' + q + '/citations',
      ),
    findings: () =>
      get<Page<Finding> & { warning?: string; detection_mode: string }>(
        '/contradictions?limit=100',
      ),
    finding: (uid: string) => get<Finding>('/contradictions/' + uid),
    analyze: () =>
      post<{ warning?: string }>('/contradictions/analyze?mode=hybrid'),
    review: (uid: string, review_status: string, notes: string) =>
      request<Finding>(path + '/contradictions/' + uid + '/review', 'PATCH', {
        review_status,
        notes,
      }),
    timeline: () => get<Page<Event>>('/timeline?limit=100'),
    generate: (kind: 'timeline' | 'graph') =>
      post<Stats>('/' + kind + '/generate'),
    graph: (offset = 0, limit = 100) =>
      get<Graph & { statistics: Stats; total: number }>(
        '/graph?limit=' + limit + '&offset=' + offset,
      ),
    node: (uid: string) => get<{ data: Vertex }>('/graph/nodes/' + uid),
    neighbors: (uid: string) =>
      get<Graph & { total: number }>('/graph/neighbors/' + uid + '?limit=100'),
    path: (a: string, b: string) =>
      get<Graph & { hops: number }>('/graph/path?source=' + a + '&target=' + b),
  }
}
export async function vertices(id: string) {
  const first = await api(id).graph()
  const rows = first.nodes.slice()
  while (rows.length < first.total) {
    const next = await api(id).graph(rows.length)
    if (!next.nodes.length) throw Error('Graph changed. Refresh to continue.')
    rows.push(...next.nodes)
  }
  return rows.map((n) => n.data)
}
export function useLoad<T>(key: string, load: () => Promise<T>) {
  const [attempt, retry] = useState(0)
  const token = key + '#' + attempt
  const [state, set] = useState<{ key: string; data?: T; error?: string }>({
    key: '',
  })
  useEffect(() => {
    let active = true
    load()
      .then((data) => {
        if (active) set({ key: token, data })
      })
      .catch((e) => {
        if (active) set({ key: token, error: e.message })
      })
    return () => {
      active = false
    }
  }, [token])
  return {
    data: state.key === token ? state.data : undefined,
    error: state.key === token ? state.error : undefined,
    retry: () => retry((n) => n + 1),
  }
}
