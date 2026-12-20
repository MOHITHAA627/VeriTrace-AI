import { useEffect, useRef, useState } from 'react'
import {
  ArrowUpRight,
  Send,
  ShieldCheck,
  Sparkles,
  LoaderCircle,
  TriangleAlert,
  History,
} from 'lucide-react'
import { Answer, Citation, useLoad } from './api'
import { Title, useWork, Empty, Wait, clean, LinkRef, source } from './ui'
const suggestions: Record<string, string[]> = {
  CASE001: [
    'What was the recorded amount for transaction TX41?',
    'Which alias does the ledger list for TX41?',
    "What was the callback recipient's phone number?",
  ],
  CASE002: [
    'When did session S7 start?',
    'Who was listed as the owner of S7?',
    'Was anything printed during S7?',
  ],
  CASE003: [
    'When did load L6 arrive?',
    'How many crates were planned for L6?',
    'When did the L6 inspection end?',
  ],
}
function Claims({
  data,
}: {
  data: Pick<
    Answer,
    'claim_validations' | 'unresolved_claims' | 'abstention_reason'
  >
}) {
  return (
    <>
      {data.claim_validations.map((c) => (
        <div className="claim" key={c.claim_id}>
          <span className="badge">{clean(c.support_status)}</span>{' '}
          {c.claim_text}
          <p>
            {c.associated_citations.join(', ')} · {clean(c.validation_method)} ·{' '}
            {c.explanation}
          </p>
        </div>
      ))}
      {data.unresolved_claims?.map((s, i) => (
        <p className="amber" key={i}>
          {s}
        </p>
      ))}
      {data.abstention_reason && <p>{clean(data.abstention_reason)}</p>}
    </>
  )
}
function settlement(c: Citation) {
  if (c.columns?.field === 'settled_LCR')
    return { id: c.columns.subject, value: Number(c.columns.value) }
  const m = c.excerpt.match(/\b(TX\d+) settled for (?:exactly )?([\d,]+) LCR/i)
  if (m) return { id: m[1], value: Number(m[2].replaceAll(',', '')) }
}
function Response({ a }: { a: Answer }) {
  const { go } = useWork()
  const conflict = a.answer_status === 'conflicting_evidence'
  const refs = Array.from(
    new Map(
      [...a.citations, ...a.conflicting_citations].map((c) => [
        c.citation_id,
        c,
      ]),
    ).values(),
  )
  const amounts = refs
    .map(settlement)
    .filter((x) => x && Number.isFinite(x.value))
  const [x, y] = amounts
  const color = conflict
    ? 'red'
    : a.validation_status === 'verified'
      ? 'green'
      : 'amber'
  return (
    <>
      <div className="question">{a.question}</div>
      <article className={'panel reply ' + (conflict ? 'conflict' : '')}>
        <div className="row">
          <span className={'badge ' + color}>
            {conflict ? <TriangleAlert /> : <ShieldCheck />}
            {a.answer_status === 'answered'
              ? 'Supported answer'
              : clean(a.answer_status)}
          </span>
          <span className="muted">{clean(a.validation_status)} validation</span>
          <span className="right muted">
            {(a.processing_time_ms / 1000).toFixed(2)} s
          </span>
        </div>
        <div className="answer">
          {a.answer
            .replace(a.contradiction_summary, '')
            .trimEnd()
            .split(/\n\[S\d+\] /)[0]
            .trim()}
        </div>
        {a.contradiction_summary && (
          <p className="amber">{a.contradiction_summary}</p>
        )}
        {conflict && amounts.length === 2 && x && y && x.id === y.id && (
          <h3 className="red">
            Recorded difference ·{' '}
            {Math.abs(x.value - y.value).toLocaleString('en-US')} LCR
          </h3>
        )}
        <div className={conflict ? 'split' : ''}>
          {refs.map((c) => {
            const amount = settlement(c)
            return (
              <div className="quote" key={c.citation_id}>
                <code>[{c.citation_id}]</code>{' '}
                {amount && (
                  <b className="amber">
                    {amount.value.toLocaleString('en-US')} LCR
                  </b>
                )}
                <p>{c.excerpt}</p>
                <LinkRef s={source(c)} />
              </div>
            )
          })}
        </div>
        {a.limitations.map((s) => (
          <p key={s}>{s}</p>
        ))}
        <details>
          <summary>Claim validation ({a.claim_validations.length})</summary>
          <Claims data={a} />
        </details>
        <div className="row">
          <span className="muted">{a.model}</span>
          <button
            className="right link"
            onClick={() => go('audit', a.query_id)}
          >
            View audit <ArrowUpRight />
          </button>
        </div>
      </article>
    </>
  )
}
export function Assistant() {
  const { session, current, edit, send, go } = useWork()
  const q = session.draft || '',
    bottom = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (session.pending || session.answers.length || session.error)
      bottom.current?.scrollIntoView({ block: 'end' })
  }, [session.pending, session.answers.length, session.error])
  return (
    <>
      <Title
        name="AI forensic assistant"
        sub={current.case_id + ' / ' + current.title}
      >
        <button onClick={() => go('audit')}>
          <History />
          Session audit
        </button>
      </Title>
      <div className="chat">
        {!session.answers.length && !session.pending && (
          <article className="panel start">
            <Sparkles />
            <h2>Ask about the evidence</h2>
            <p>
              Answers are checked against this case. Open a citation to inspect
              its exact source.
            </p>
            {(suggestions[current.case_id] || []).map((s) => (
              <button key={s} onClick={() => edit(s)}>
                {s}
                <ArrowUpRight className="right" />
              </button>
            ))}
          </article>
        )}
        {session.answers.map((a) => (
          <Response a={a} key={a.query_id} />
        ))}
        {session.pending && (
          <>
            <div className="question">{session.pending}</div>
            <div role="status" className="wait">
              <LoaderCircle className="spin" />
              Retrieving evidence and checking claims...
            </div>
          </>
        )}
        {session.error && (
          <div className="error" role="alert">
            {session.error}
            <button onClick={() => send(q)}>Retry</button>
          </div>
        )}
        <div ref={bottom} />
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault()
            send(q)
          }}
        >
          <div className="row">
            <textarea
              disabled={!!session.pending}
              value={q}
              onChange={(e) => edit(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === 'Enter' &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault()
                  send(q)
                }
              }}
              maxLength={1000}
              placeholder="Ask a question about this case..."
              aria-label="Investigation question"
            />
            <button
              className="primary"
              disabled={!!session.pending || !q.trim()}
            >
              <Send />
              Ask
            </button>
          </div>
          <div className="row muted">
            <ShieldCheck />
            {current.case_id} · Hybrid retrieval · Evidence validation
            {session.answers.length > 0 && (
              <select
                className="right"
                aria-label="Suggested questions"
                value=""
                disabled={!!session.pending}
                onChange={(e) => edit(e.target.value)}
              >
                <option value="">Suggestions</option>
                {suggestions[current.case_id]?.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
            )}
          </div>
        </form>
      </div>
    </>
  )
}
function Record({ a }: { a: Answer }) {
  const { client } = useWork()
  const record = useLoad(a.query_id, () =>
    Promise.all([client.validation(a.query_id), client.citations(a.query_id)]),
  )
  if (!record.data) return <Wait state={record} />
  const [v, c] = record.data
  return (
    <article className="panel">
      <code>{a.query_id}</code>
      <p>
        {v.validated_at} UTC · {a.model}
      </p>
      <h2>{a.question}</h2>
      <div className="row">
        <span className="badge">{clean(v.answer_status)}</span>
        <span className="badge">{clean(v.validation_status)}</span>
      </div>
      <h3>Claim checks</h3>
      <Claims data={v} />
      <h3>Validated references ({c.valid_citations.length})</h3>
      {c.valid_citations.map((r) => (
        <div className="quote" key={r.citation_id}>
          {r.citation_id} · {r.excerpt}
          <br />
          <LinkRef s={source(r)} />
        </div>
      ))}
      {c.invalid_citations.map((s, i) => (
        <p key={i} className="red">
          {s}
        </p>
      ))}
    </article>
  )
}
export function Audit() {
  const { session, target } = useWork()
  const [selected, set] = useState(target)
  const rows = session.answers.slice().reverse()
  const a = rows.find((r) => r.query_id === selected) || rows[0]
  return (
    <>
      <Title
        name="Validation & audit"
        sub="Current session · Stored verification records for this case"
      />
      {!a ? (
        <Empty>
          No queries yet. Ask the assistant to create an audit record.
        </Empty>
      ) : (
        <div className="work">
          <div>
            {rows.map((r) => (
              <button
                key={r.query_id}
                className={'item ' + (r === a ? 'chosen' : '')}
                onClick={() => set(r.query_id)}
              >
                {r.question}
                <p>{clean(r.validation_status)}</p>
              </button>
            ))}
          </div>
          <Record a={a} />
        </div>
      )}
    </>
  )
}
