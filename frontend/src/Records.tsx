import { useEffect, useState } from 'react'
import {
  Copy,
  FileText,
  Layers,
  RefreshCw,
  ScanSearch,
  TriangleAlert,
} from 'lucide-react'
import { Finding, useLoad, vertices } from './api'
import {
  Wait,
  Title,
  LinkRef,
  useWork,
  location,
  clean,
  Filter,
  Find,
  match,
  Run,
  Empty,
} from './ui'
export function Evidence() {
  const { client, current, version, focus, target } = useWork()
  const state = useLoad(String(version), () =>
    Promise.all([client.docs(), client.chunks(), client.status()]),
  )
  const [selected, pick] = useState(focus?.document_id || ''),
    [q, set] = useState(''),
    [type, filter] = useState(''),
    [copied, notice] = useState('')
  const [rank, order] = useState<string[]>()
  useEffect(() => {
    if (target && state.data)
      document.getElementById('cited')?.scrollIntoView({ block: 'center' })
  }, [state.data, target])
  if (!state.data) return <Wait state={state} />
  const [{ items: docs }, { items: chunks }, status] = state.data
  const rows = docs.filter(
    (d) =>
      (!type || d.document_type === type) &&
      (rank
        ? rank.includes(d.document_id)
        : match(
            q,
            d.original_filename,
            d.document_type,
            d.source_description,
            ...chunks
              .filter((c) => c.document_id === d.document_id)
              .flatMap((c) => c.references.map((r) => r.excerpt)),
          )),
  )
  if (rank)
    rows.sort(
      (a, b) => rank.indexOf(a.document_id) - rank.indexOf(b.document_id),
    )
  const doc =
    rows.find((d) => d.document_id === selected) ||
    rows.find(
      (d) =>
        !selected &&
        chunks.some(
          (c) => c.document_id === d.document_id && c.chunk_id === target,
        ),
    ) ||
    rows[0]
  const info = doc?.integrity
  return (
    <>
      <Title
        name="Evidence explorer"
        sub={
          current.case_id +
          ' · ' +
          status.indexed +
          ' chunks indexed · ' +
          clean(status.status)
        }
      >
        <Run action={client.index} busy="Indexing">
          <Layers />
          Refresh index
        </Run>
      </Title>
      <div className="tools">
        <Find
          q={q}
          set={(v) => {
            set(v)
            order(undefined)
          }}
          label="Search files and extracted text"
        />
        <Filter
          value={type}
          set={filter}
          items={docs.map((d) => d.document_type)}
          label="All evidence types"
        />
        {q.trim() && (
          <Run
            action={async () => {
              const result = await client.search(q)
              order(result.map((h) => h.document_id))
              pick('')
            }}
            done={() => {}}
            busy="Ranking"
          >
            <ScanSearch />
            Hybrid ranking
          </Run>
        )}
      </div>
      {rank && (
        <p>
          Files ranked by retrieved chunks.{' '}
          <button className="link" onClick={() => order(undefined)}>
            Return to exact search
          </button>
        </p>
      )}
      {!doc ? (
        <Empty>
          No matching evidence. Check your filters or ingest the case.
        </Empty>
      ) : (
        <div className="work">
          <div className="list">
            {rows.map((d) => (
              <button
                className={'item ' + (d === doc ? 'chosen' : '')}
                key={d.document_id}
                onClick={() => pick(d.document_id)}
              >
                <FileText />
                {d.original_filename}
                <p>
                  {clean(d.document_type)} · {d.chunk_count} chunks
                </p>
              </button>
            ))}
          </div>
          <article className="panel">
            <h2>
              {doc.original_filename}
              <span className="badge right">{doc.parser_status}</span>
            </h2>
            <code>{doc.document_id}</code>
            <p>{doc.source_description}</p>
            {doc.error && <p className="red">{doc.error}</p>}
            {info && (
              <div className="quote">
                <p>
                  {info.mime_type} · {info.size_bytes.toLocaleString()} bytes ·{' '}
                  {new Date(info.ingested_at).toLocaleString()}
                </p>
                SHA-256 <code>{info.sha256}</code>
              </div>
            )}
            <h3>Extracted evidence</h3>
            <p>
              Original excerpts with source locations. Hashes describe content
              integrity only.
            </p>
            {chunks
              .filter((c) => c.document_id === doc.document_id)
              .map((c) => (
                <div key={c.chunk_id}>
                  <small>Chunk {c.chunk_index + 1}</small>
                  {c.references.map((r, i) => {
                    const active =
                      c.chunk_id === target &&
                      (!focus
                        ? i === 0
                        : focus.excerpt === r.excerpt &&
                          location(focus.location) === location(r.location))
                    const ref =
                      doc.original_filename + ' · ' + location(r.location)
                    return (
                      <div
                        className={'excerpt ' + (active ? 'highlight' : '')}
                        id={active ? 'cited' : undefined}
                        key={i}
                      >
                        <div className="row">
                          <code>{location(r.location)}</code>
                          <button
                            className="link right"
                            onClick={async () => {
                              try {
                                await navigator.clipboard.writeText(
                                  ref + ' · ' + r.excerpt,
                                )
                                notice(ref)
                              } catch {
                                notice('blocked')
                              }
                            }}
                          >
                            <Copy />
                            {copied === ref
                              ? 'Copied'
                              : copied === 'blocked'
                                ? 'Clipboard blocked'
                                : 'Copy'}
                          </button>
                        </div>
                        <div className="original">{r.excerpt}</div>
                      </div>
                    )
                  })}
                </div>
              ))}
          </article>
        </div>
      )}
    </>
  )
}
const reviews = [
  'unreviewed',
  'confirmed_discrepancy',
  'false_positive',
  'explained_discrepancy',
  'requires_further_investigation',
]
function Review({ row }: { row: Finding }) {
  const { client } = useWork()
  const detail = useLoad(row.contradiction_id, () =>
    client.finding(row.contradiction_id),
  )
  const [status, set] = useState(row.review_status),
    [notes, edit] = useState(row.review_notes)
  if (!detail.data) return <Wait state={detail} />
  const d = detail.data
  return (
    <article className="panel">
      <h2>
        <TriangleAlert className="red" />
        {clean(d.contradiction_type)} discrepancy
      </h2>
      <p>{d.explanation}</p>
      <div className="split">
        {[d.fact_a, d.fact_b].map((f, i) => (
          <div className="quote" key={i}>
            <b className="amber">
              {f.object} · {f.polarity ? 'affirmed' : 'denied'}
            </b>
            <p>{f.original_claim}</p>
            <LinkRef s={f.source} />
          </div>
        ))}
      </div>
      {d.sources
        .filter(
          (s) =>
            ![d.fact_a, d.fact_b].some((f) => f.source.excerpt === s.excerpt),
        )
        .map((s, i) => (
          <div key={i}>
            {s.excerpt}
            <LinkRef s={s} />
          </div>
        ))}
      <h3>Detection · {clean(d.detection_method)}</h3>
      {d.nli && (
        <p>
          Directional NLI scores{' '}
          {Object.entries(d.nli)
            .map(
              ([k, s]) =>
                k + ' ' + s.label + ' ' + (s.score * 100).toFixed(1) + '%',
            )
            .join(' / ')}
        </p>
      )}
      <h3>Human review</h3>
      <select
        aria-label="Review decision"
        value={status}
        onChange={(e) => set(e.target.value)}
      >
        {reviews.map((r) => (
          <option key={r} value={r}>
            {clean(r)}
          </option>
        ))}
      </select>
      <textarea
        maxLength={2000}
        aria-label="Review notes"
        value={notes}
        onChange={(e) => edit(e.target.value)}
        placeholder="Review notes"
      />
      <Run
        action={() => client.review(d.contradiction_id, status, notes)}
        busy="Saving"
      >
        Save review
      </Run>
    </article>
  )
}
export function Findings() {
  const { client, version, target, current } = useWork()
  const state = useLoad(String(version), client.findings)
  const [q, set] = useState(''),
    [type, filter] = useState(''),
    [status, review] = useState(''),
    [id, pick] = useState(target)
  if (!state.data) return <Wait state={state} />
  const { items, warning, detection_mode } = state.data
  const rows = items.filter(
    (f) =>
      (!type || type === f.contradiction_type) &&
      (!status || status === f.review_status) &&
      match(
        q,
        f.explanation,
        ...f.sources.flatMap((s) => [s.filename, s.excerpt]),
      ),
  )
  const row = rows.find((f) => f.contradiction_id === id) || rows[0]
  return (
    <>
      <Title
        name="Contradiction intelligence"
        sub={
          current.case_id +
          ' · Potential discrepancies require review and do not establish intent.'
        }
      >
        <Run action={client.analyze} busy="Analyzing">
          <ScanSearch />
          Analyze case
        </Run>
        <button onClick={state.retry}>
          <RefreshCw />
          Refresh
        </button>
      </Title>
      {warning && <p className="amber">{warning}</p>}
      <div className="row">
        <b className="red">{items.length} findings</b> ·{' '}
        {items.filter((i) => i.review_status === 'unreviewed').length}{' '}
        unreviewed · {clean(detection_mode)}
      </div>
      <div className="tools">
        <Find q={q} set={set} />
        <Filter
          label="All categories"
          items={items.map((f) => f.contradiction_type)}
          value={type}
          set={filter}
        />
        <Filter
          label="All reviews"
          items={reviews}
          value={status}
          set={review}
        />
      </div>
      {!row ? (
        <Empty>No matching findings</Empty>
      ) : (
        <div className="work">
          <div className="list">
            {rows.map((f) => (
              <button
                key={f.contradiction_id}
                className={'item ' + (row === f ? 'chosen' : '')}
                onClick={() => pick(f.contradiction_id)}
              >
                <span className="red">{clean(f.contradiction_type)}</span> ·{' '}
                {f.fact_a.subject} / {clean(f.fact_a.predicate)}
                <p>{clean(f.review_status)}</p>
              </button>
            ))}
          </div>
          <Review key={row.contradiction_id} row={row} />
        </div>
      )}
    </>
  )
}
export function Timeline() {
  const { client, version, current, go } = useWork()
  const state = useLoad(String(version), () =>
    Promise.all([client.timeline(), vertices(current.case_id)]),
  )
  const [q, set] = useState(''),
    [type, filter] = useState(''),
    [active, toggle] = useState(false)
  if (!state.data) return <Wait state={state} />
  const [{ items }, nodes] = state.data
  const names = new Map(nodes.map((n) => [n.id, n.label]))
  const rows = items.filter(
    (e) =>
      (!type || type === e.event_type) &&
      (!active || e.active_conflict) &&
      match(
        q,
        e.event_description,
        e.timestamp_normalized,
        e.subject,
        ...e.related_entities.map((k) => names.get(k)),
      ),
  )
  return (
    <>
      <Title
        name="Investigation timeline"
        sub={current.case_id + ' · Normalized times in UTC'}
      >
        <Run action={() => client.generate('timeline')} busy="Generating">
          <RefreshCw />
          Generate timeline
        </Run>
        <button onClick={state.retry}>Refresh</button>
      </Title>
      <div className="tools">
        <Find q={q} set={set} label="Search events, dates and entities" />
        <Filter
          label="All events"
          items={items.map((e) => e.event_type)}
          value={type}
          set={filter}
        />
        <label>
          <input
            type="checkbox"
            checked={active}
            onChange={(e) => toggle(e.target.checked)}
          />{' '}
          Active conflicts
        </label>
      </div>
      {[true, false].map((timed) => {
        const group = rows.filter((e) => !!e.timestamp_normalized === timed)
        return (
          <div key={String(timed)}>
            <h2 className="sectiontitle">
              {timed
                ? 'Chronological events'
                : 'Uncertain or undated assertions'}{' '}
              · {group.length}
            </h2>
            {group.map((e) => (
              <article className="event" key={e.event_id}>
                <code>
                  {e.timestamp_normalized
                    ? new Date(e.timestamp_normalized)
                        .toISOString()
                        .slice(0, 19)
                        .replace('T', ' ')
                    : clean(e.time_status)}
                </code>
                <div className="panel">
                  <div className="row">
                    <span className="badge">{clean(e.event_type)}</span>
                    {e.subject}{' '}
                    {e.related_entities
                      .map((k) => names.get(k))
                      .filter((n) => n !== e.subject)
                      .join(' · ')}
                  </div>
                  <h3>{e.event_description}</h3>
                  {e.uncertainty.map((s) => (
                    <p key={s}>{s}</p>
                  ))}
                  {e.associated_contradiction_ids.map((k) => (
                    <button
                      key={k}
                      className={
                        'link ' + (e.active_conflict ? 'red' : 'amber')
                      }
                      onClick={() => go('contradictions', k)}
                    >
                      <TriangleAlert />
                      {clean(
                        nodes.find((n) => n.id === k)?.label ||
                          'Review finding',
                      )}
                    </button>
                  ))}
                  {e.source_references.map((s, i) => (
                    <div key={i}>
                      <LinkRef s={s} />
                    </div>
                  ))}
                </div>
              </article>
            ))}
          </div>
        )
      })}
    </>
  )
}
