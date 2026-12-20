import {
  Files,
  Layers,
  TriangleAlert,
  Waypoints,
  ArrowUpRight,
  Sparkles,
  FolderOpen,
  Network,
  ChevronRight,
  RefreshCw,
  Database,
  ShieldCheck,
} from 'lucide-react'

import { api, useLoad } from './api'
import { useWork, Title, Wait, palette, clean, Run, Empty } from './ui'
const cache = new Map<string, ReturnType<typeof summary>>()
async function summary(id: string) {
  const a = api(id)
  const [manifest, ingestion, index] = await Promise.all([
    a.manifest(),
    a.ingestion(),
    a.status(),
  ])
  if (!ingestion.parsed) return { manifest, ingestion, index }
  const [graph, findings, docs] = await Promise.all([
    a.graph(0, 1),
    a.findings(),
    a.docs(),
  ])
  return { manifest, ingestion, index, stats: graph.statistics, findings, docs }
}
function counts(list: string[]) {
  const map = new Map<string, number>()
  list.forEach((x) => map.set(x, (map.get(x) || 0) + 1))
  return [...map].sort((a, b) => b[1] - a[1])
}
function cached(key: string, id: string) {
  if (cache.size > 12) cache.clear()
  if (!cache.has(key))
    cache.set(
      key,
      summary(id).catch((e) => {
        cache.delete(key)
        throw e
      }),
    )
  return cache.get(key)!
}
export function Dashboard() {
  const { current, cases, client, go, open, version, model } = useWork()
  const only = location.hash.split('/')[1] === 'cases'
  const state = useLoad('summary' + version, () =>
    Promise.all(cases.map((c) => cached(version + c.case_id, c.case_id))),
  )
  const data = state.data?.find((d) => d.manifest.case_id === current.case_id)
  const docs = data?.docs?.items || [],
    findings = data?.findings?.items || []
  const formats = counts(
    docs.map((d) => d.original_filename.split('.').pop()!.toUpperCase()),
  )
  let total = 0
  const stops = formats.map(
    ([, n], i) =>
      palette[i] +
      ' ' +
      (total / docs.length) * 100 +
      '% ' +
      ((total += n) / docs.length) * 100 +
      '%',
  )
  const groups = counts(findings.map((f) => f.contradiction_type))
  const cards = [
    [Files, 'Evidence documents', data?.ingestion.parsed, 'evidence', 'cyan'],
    [Layers, 'Indexed chunks', data?.index.indexed, 'evidence', 'blue'],
    [
      TriangleAlert,
      'Contradiction findings',
      data?.findings?.total,
      'contradictions',
      'red',
    ],
    [Waypoints, 'Timeline records', data?.stats?.events, 'timeline', 'purple'],
  ] as const
  return (
    <>
      <Title
        name={only ? 'Investigation cases' : 'Investigation overview'}
        sub={
          only
            ? 'All synthetic investigations in this workspace.'
            : current.case_id + ' / ' + current.organization
        }
      >
        <button className="primary" onClick={() => go('assistant')}>
          <Sparkles />
          Ask AI assistant
        </button>
      </Title>
      {!data ? (
        <Wait
          state={state}
          label="Reading case indexes and investigation records"
        />
      ) : (
        <>
          {!only && (
            <>
              <div className="metrics">
                {cards.map(([Icon, label, n, page, color]) => (
                  <button
                    className={'metric panel ' + color}
                    key={label}
                    onClick={() => go(page)}
                  >
                    <div className="row">
                      <span className="tile">
                        <Icon />
                      </span>
                      <ArrowUpRight className="right" />
                    </div>
                    <strong>{n ?? '—'}</strong>
                    <span>{label}</span>
                  </button>
                ))}
              </div>
              <div className="split">
                <article className="panel">
                  <h2>
                    Evidence distribution
                    <button
                      className="link right"
                      onClick={() => go('evidence')}
                    >
                      Explore <ChevronRight />
                    </button>
                  </h2>
                  {docs.length ? (
                    <div className="donutrow">
                      <div
                        className="donut"
                        style={{
                          background: 'conic-gradient(' + stops.join(',') + ')',
                        }}
                      >
                        <div>
                          <strong>{docs.length}</strong>Files
                        </div>
                      </div>
                      <div className="legend">
                        {formats.map(([key, n], i) => (
                          <div className="row" key={key}>
                            <i style={{ background: palette[i] }} />
                            {key}
                            <b className="right">{n}</b>
                            <span>{Math.round((n / docs.length) * 100)}%</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <Empty>No ingested documents</Empty>
                  )}
                </article>
                <article className="panel">
                  <h2>
                    Contradiction summary
                    <button
                      className="link right"
                      onClick={() => go('contradictions')}
                    >
                      Review <ChevronRight />
                    </button>
                  </h2>
                  {groups.length ? (
                    groups.map(([key, n]) => (
                      <div key={key} className="bar">
                        <span>{key}</span>
                        <div>
                          <div
                            style={{ width: (n / groups[0][1]) * 100 + '%' }}
                          />
                        </div>
                        <b>{n}</b>
                      </div>
                    ))
                  ) : (
                    <Empty>No findings</Empty>
                  )}
                </article>
              </div>
              <button className="graphstrip panel" onClick={() => go('graph')}>
                <Network />
                Knowledge graph{' '}
                <span>
                  <b>{data.stats?.nodes ?? '—'}</b> nodes
                </span>
                <span>
                  <b>{data.stats?.edges ?? '—'}</b> relationships
                </span>
                <span className="right cyan">
                  Open graph <ArrowUpRight />
                </span>
              </button>
            </>
          )}
          <h2 className="sectiontitle">
            <FolderOpen />
            All investigations <span className="badge">{cases.length}</span>
          </h2>
          <div className="three">
            {state.data?.map(
              ({ manifest: c, index, ingestion, findings: f }) => (
                <article
                  className={
                    'panel case ' +
                    (c.case_id === current.case_id ? 'selected' : '')
                  }
                  key={c.case_id}
                >
                  <div className="row">
                    <code>{c.case_id}</code>
                    <span
                      className={
                        'badge right ' +
                        (index.status === 'ready' ? 'green' : 'amber')
                      }
                    >
                      {index.status === 'ready'
                        ? 'Indexed'
                        : clean(index.status)}
                    </span>
                  </div>
                  <h3>{c.title}</h3>
                  <p>{c.organization}</p>
                  <div className="row muted">
                    <Files />
                    {ingestion.parsed} docs <TriangleAlert />
                    {f?.total ?? '—'} findings
                  </div>
                  {only && (
                    <>
                      <p>{c.notice}</p>
                      <p>
                        Sources include{' '}
                        {c.documents
                          .slice(0, 2)
                          .map((d) => d.source_description)
                          .join(' and ')}
                        .
                      </p>
                      <div className="row">
                        <Run action={api(c.case_id).ingest} busy="Ingesting">
                          <Database />
                          Ingest
                        </Run>
                        <Run action={api(c.case_id).index} busy="Indexing">
                          <Layers />
                          Index
                        </Run>
                      </div>
                    </>
                  )}
                  <button
                    className="link"
                    onClick={() =>
                      open(c.case_id, only ? 'overview' : 'evidence')
                    }
                  >
                    {only ? 'Open case' : 'View evidence'} <ArrowUpRight />
                  </button>
                </article>
              ),
            )}
          </div>
          <article className="panel system">
            <h2>
              <ShieldCheck />
              Case processing{' '}
              <button className="right link" onClick={() => go('cases')}>
                Manage cases
              </button>
            </h2>
            <p>
              {current.case_id} ·{' '}
              {data.ingestion.ingested_at
                ? 'Ingested ' +
                  new Date(data.ingestion.ingested_at).toLocaleString()
                : 'Awaiting ingestion'}{' '}
              · {data.stats?.timed ?? '—'} normalized timestamps ·{' '}
              {findings.filter((f) => f.review_status === 'unreviewed').length}{' '}
              unreviewed findings
            </p>
            <p>
              Retrieval · {data.index.model} / BM25 · Analysis ·{' '}
              {clean(data.findings?.detection_mode)} · Assistant ·{' '}
              {model || 'Unavailable'}
            </p>
          </article>
        </>
      )}
    </>
  )
}
