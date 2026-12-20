import { useState, useEffect, lazy, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import {
  Fingerprint,
  LayoutDashboard,
  FolderOpen,
  MessageSquareText,
  Files,
  TriangleAlert,
  Waypoints,
  Network,
  ShieldCheck,
  ChartColumn,
  FlaskConical,
  PanelLeft,
  Activity,
  Cpu,
  RefreshCw,
} from 'lucide-react'
import { api, system, useLoad, Source } from './api'
import { Workspace, Session, Page, Wait } from './ui'
import { Dashboard } from './Dashboard'
import { Assistant, Audit } from './Assistant'
import { Evidence, Findings, Timeline } from './Records'
import './style.css'
const Performance = lazy(() => import('./Performance'))
const Graph = lazy(() => import('./Graph'))
const pages = {
  overview: ['Overview', LayoutDashboard, Dashboard],
  cases: ['Investigation Cases', FolderOpen, Dashboard],
  assistant: ['AI Forensic Assistant', MessageSquareText, Assistant],
  evidence: ['Evidence Explorer', Files, Evidence],
  contradictions: ['Contradiction Intelligence', TriangleAlert, Findings],
  timeline: ['Investigation Timeline', Waypoints, Timeline],
  graph: ['Knowledge Graph', Network, Graph],
  audit: ['Validation & Audit', ShieldCheck, Audit],
  performance: ['Model Performance', ChartColumn, Performance],
} as const
const routes = Object.keys(pages) as Page[]
function App() {
  const list = useLoad('cases', system.cases),
    provider = useLoad('provider', system.provider)
  const [tick, ping] = useState(0),
    health = useLoad(String(tick), system.health)
  useEffect(() => {
    const timer = setInterval(() => ping((n) => n + 1), 30000)
    return () => clearInterval(timer)
  }, [])
  const [route, setRoute] = useState(location.hash)
  useEffect(() => {
    const change = () => {
      setRoute(location.hash)
      window.scrollTo(0, 0)
      toggle(false)
    }
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  const [caseId, slug, target = ''] = route.slice(1).split('/')
  const page = routes.find((x) => x === slug) || 'overview'
  const current = list.data?.find((c) => c.case_id === caseId) || list.data?.[0]
  const id = current?.case_id || ''
  const [mobile, toggle] = useState(false),
    [version, bump] = useState(0)
  const [sessions, update] = useState<Record<string, Session>>({})
  const session = sessions[id] || { answers: [] }
  const [focus, mark] = useState<Source>()
  const refresh = () => bump((v) => v + 1)
  function open(c: string, p: Page, t = '') {
    location.hash = c + '/' + p + (t ? '/' + t : '')
    toggle(false)
  }
  const go = (p: Page, t?: string) => open(id, p, t)
  const client = api(id)
  function edit(draft: string) {
    update((all) => ({ ...all, [id]: { ...session, draft } }))
  }
  async function send(question: string) {
    const q = question.trim()
    if (!q || session.pending) return
    update((all) => ({
      ...all,
      [id]: { answers: session.answers, pending: q },
    }))
    try {
      const a = await client.ask(q)
      if (a.case_id !== id || a.citations.some((c) => c.case_id !== id))
        throw Error('Case scope mismatch.')
      update((all) => ({ ...all, [id]: { answers: [...session.answers, a] } }))
    } catch (e) {
      update((all) => ({
        ...all,
        [id]: {
          answers: session.answers,
          error: (e as Error).message,
          draft: q,
        },
      }))
    }
  }
  const Screen = pages[page][2]
  return (
    <>
      <aside className={mobile ? 'visible' : ''}>
        <div className="brand">
          <Fingerprint />
          VeriTrace <b>AI</b>
        </div>
        {routes.map((k, i) => {
          const [name, Icon] = pages[k]
          return (
            <div key={k}>
              {(
                {
                  0: 'Workspace',
                  2: 'Investigation',
                  7: 'Assurance',
                } as Record<number, string>
              )[i] && (
                <small>
                  {i === 0
                    ? 'Workspace'
                    : i === 2
                      ? 'Investigation'
                      : 'Assurance'}
                </small>
              )}
              <a
                className={k === page ? 'active' : ''}
                aria-current={k === page ? 'page' : undefined}
                href={'#' + id + '/' + k}
                onClick={() => toggle(false)}
              >
                <Icon />
                {name}
              </a>
            </div>
          )
        })}
        <div className="bottom">
          <FlaskConical />
          <div>
            Synthetic evidence<p>Local demonstration</p>
          </div>
        </div>
      </aside>
      {mobile && (
        <button
          aria-label="Close menu"
          className="shade"
          onClick={() => toggle(false)}
        />
      )}
      <main>
        <nav>
          <button
            className="menu"
            aria-label="Menu"
            onClick={() => toggle(!mobile)}
          >
            <PanelLeft />
          </button>
          <span className="crumb">VeriTrace AI</span>
          <span className="slash">/</span>
          <select
            aria-label="Active investigation case"
            value={id}
            onChange={(e) => open(e.target.value, page)}
          >
            {list.data?.map((c) => (
              <option key={c.case_id} value={c.case_id}>
                {c.case_id} · {c.title}
              </option>
            ))}
          </select>
          <div className="right row">
            <span className="badge amber">
              <FlaskConical />
              Synthetic
            </span>
            <span
              title={health.error || 'FastAPI health'}
              className={health.data?.status === 'ok' ? 'green' : 'amber'}
            >
              <Activity />
              {health.error
                ? 'Offline'
                : health.data
                  ? 'Connected'
                  : 'Checking'}
            </span>
            <span
              className="provider"
              title={
                provider.error || provider.data?.detail || provider.data?.model
              }
            >
              <Cpu />
              {provider.data?.configured
                ? provider.data.provider + ' configured'
                : provider.data || provider.error
                  ? 'AI unavailable'
                  : 'Checking AI'}
            </span>
            <button
              className="icon"
              title="Refresh workspace"
              onClick={() => {
                ping((n) => n + 1)
                provider.retry()
                list.retry()
                refresh()
              }}
            >
              <RefreshCw />
            </button>
          </div>
        </nav>
        <section className="content">
          {!list.data ? (
            <Wait state={list} />
          ) : !current ? (
            <p>No investigation cases found.</p>
          ) : (
            <Workspace.Provider
              value={{
                current,
                cases: list.data,
                client,
                version,
                refresh,
                session,
                send,
                edit,
                go,
                open,
                target,
                model: provider.data?.model,
                focus:
                  focus?.case_id === id && target === focus.chunk_id
                    ? focus
                    : undefined,
                cite: (s) => {
                  if (s.case_id === id) {
                    mark(s)
                    go('evidence', s.chunk_id)
                  }
                },
              }}
            >
              <Suspense fallback={<p>Loading workspace...</p>}>
                <Screen key={id + page + target} />
              </Suspense>
            </Workspace.Provider>
          )}
        </section>
      </main>
    </>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
