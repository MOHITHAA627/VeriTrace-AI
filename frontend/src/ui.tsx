import { createContext, useContext, useState, ReactNode } from 'react'
import { ArrowUpRight, LoaderCircle, RotateCw, Search } from 'lucide-react'
import { Case, Answer, Loc, Source, Citation, api } from './api'
export type Page =
  | 'overview'
  | 'cases'
  | 'assistant'
  | 'evidence'
  | 'contradictions'
  | 'timeline'
  | 'graph'
  | 'audit'
  | 'performance'
export type Session = {
  answers: Answer[]
  pending?: string
  error?: string
  draft?: string
}
export const Workspace = createContext<{
  current: Case
  cases: Case[]
  go: (page: Page, target?: string) => void
  open: (id: string, page: Page) => void
  target: string
  focus?: Source
  cite: (s: Source) => void
  client: ReturnType<typeof api>
  refresh: () => void
  version: number
  session: Session
  send: (q: string) => void
  edit: (q: string) => void
  model?: string
}>(null!)
export const useWork = () => useContext(Workspace)
export const clean = (s = '') => s.replaceAll('_', ' ')
export const location = (l: Loc) =>
  Object.entries(l)
    .map(
      ([k, v]) =>
        (({ row_id: 'row', json_path: 'path' })[k] || clean(k)) + ' ' + v,
    )
    .join(', ')
export const source = (c: Citation): Source => ({
  ...c,
  location: c.source_location,
})
export const match = (q: string, ...values: unknown[]) =>
  values.join(' ').toLowerCase().includes(q.trim().toLowerCase())
export function Wait({
  state,
  label = 'Loading records',
}: {
  state: { error?: string; retry: () => void }
  label?: string
}) {
  return state.error ? (
    <div className="error" role="alert">
      {state.error}{' '}
      <button onClick={state.retry}>
        <RotateCw />
        Retry
      </button>
    </div>
  ) : (
    <div className="wait" role="status">
      <LoaderCircle className="spin" />
      {label}...
    </div>
  )
}
export function Title({
  name,
  sub,
  children,
}: {
  name: string
  sub: string
  children?: ReactNode
}) {
  return (
    <header>
      <div>
        <h1>{name}</h1>
        <p>{sub}</p>
      </div>
      <div className="row">{children}</div>
    </header>
  )
}
export function Filter({
  value,
  set,
  items,
  label,
}: {
  value: string
  set: (s: string) => void
  items: string[]
  label: string
}) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(e) => set(e.target.value)}
    >
      <option value="">{label}</option>
      {[...new Set(items)].map((x) => (
        <option key={x} value={x}>
          {clean(x)}
        </option>
      ))}
    </select>
  )
}
export function Find({
  q,
  set,
  label = 'Search records',
}: {
  q: string
  set: (s: string) => void
  label?: string
}) {
  return (
    <label className="find">
      <Search />
      <input
        type="search"
        value={q}
        onChange={(e) => set(e.target.value)}
        placeholder={label}
        aria-label={label}
      />
    </label>
  )
}
export function LinkRef({ s }: { s: Source }) {
  const { cite } = useWork()
  return (
    <button className="link ref" onClick={() => cite(s)}>
      {s.filename} · {location(s.location)} <ArrowUpRight />
    </button>
  )
}
export function Run({
  action,
  children,
  busy = 'Processing',
  done,
}: {
  action: () => Promise<unknown>
  children: ReactNode
  busy?: string
  done?: () => void
}) {
  const [loading, set] = useState(false),
    [error, fail] = useState('')
  const { refresh } = useWork()
  return (
    <>
      <button
        disabled={loading}
        onClick={async () => {
          set(true)
          fail('')
          try {
            await action()
            ;(done || refresh)()
          } catch (e) {
            fail((e as Error).message)
          } finally {
            set(false)
          }
        }}
      >
        {loading ? (
          <>
            <LoaderCircle className="spin" />
            {busy}...
          </>
        ) : (
          children
        )}
      </button>
      {error && (
        <span role="alert" className="red">
          {error}
        </span>
      )}
    </>
  )
}
export function Empty({ children }: { children: ReactNode }) {
  return <div className="empty">{children}</div>
}
export const palette = [
  '#31d2ea',
  '#5385fd',
  '#a68cff',
  '#ffb458',
  '#42d59b',
  '#f47787',
]
