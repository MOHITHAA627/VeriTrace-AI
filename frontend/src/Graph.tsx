import cytoscape from 'cytoscape'
import { useEffect, useMemo, useState, useRef } from 'react'
import { RefreshCw, Maximize2, Minus, Plus } from 'lucide-react'
import { vertices, useLoad, Vertex, Graph as Data } from './api'
import { Title, useWork, Filter, Wait, Run, LinkRef, clean, Empty } from './ui'
const colors: Record<string, string> = {
  Transaction: '#34d9ee',
  Session: '#2dd4bf',
  Load: '#5eead4',
  Person: '#ad91ff',
  Organization: '#dc86ff',
  'Evidence Document': '#518dff',
  'Extracted Fact': '#70b7ef',
  Contradiction: '#ff657d',
  Event: '#ffc369',
  Time: '#fba37a',
  Identifier: '#d5e679',
  Location: '#52e29e',
  Device: '#9bb5dc',
}
function Canvas({
  data,
  root,
  pick,
  path,
}: {
  data: Data
  root: string
  pick: (s: string) => void
  path: boolean
}) {
  const box = useRef<HTMLDivElement>(null),
    instance = useRef<cytoscape.Core | null>(null)
  useEffect(() => {
    const cy = cytoscape({
      container: box.current!,
      elements: [
        ...data.nodes.map(({ data: n }, i) => ({
          data: {
            id: n.id,
            title: n.label.length > 26 ? n.label.slice(0, 24) + '...' : n.label,
            color: colors[n.type] || '#999',
            rank: n.id === root ? 20 : Math.floor(i / 10),
          },
        })),
        ...data.edges.map(({ data: e }) => ({
          data: { ...e, title: clean(e.type) },
        })),
      ],
      style: [
        {
          selector: 'node',
          style: {
            'background-color': 'data(color)',
            label: 'data(title)',
            color: '#d4e5fb',
            'font-size': 12,
            'text-margin-y': 6,
            width: 24,
            height: 24,
            'border-color': '#263f54',
            'border-width': 4,
          },
        },
        { selector: 'node:selected', style: { 'border-color': '#fff' } },
        {
          selector: 'edge',
          style: {
            'curve-style': 'bezier',
            'line-color': '#405771',
            'target-arrow-color': '#6686aa',
            'target-arrow-shape': 'triangle',
            width: 1.5,
          },
        },
        {
          selector: path ? 'edge' : 'edge:selected, .hover',
          style: {
            label: 'data(title)',
            'line-color': '#2dd4f2',
            'font-size': 11,
            color: '#7ae8ff',
            'text-background-color': '#101d2d',
            'text-background-opacity': 1,
            'text-background-padding': '3px',
          },
        },
      ],
      layout: path
        ? {
            name: 'breadthfirst',
            roots: [root],
            spacingFactor: 1.35,
            padding: 48,
          }
        : {
            name: 'concentric',
            concentric: (n) => n.data('rank'),
            levelWidth: () => 1,
            minNodeSpacing: 100,
            padding: 40,
          },
      minZoom: 0.05,
      maxZoom: 3,
    })
    instance.current = cy
    cy.on('tap', 'node', (e) => pick(e.target.id()))
    cy.on('mouseover', 'edge', (e) => e.target.addClass('hover'))
    cy.on('mouseout', 'edge', (e) => e.target.removeClass('hover'))
    const observer = new ResizeObserver(() => {
      cy.resize()
      cy.fit(undefined, 35)
    })
    observer.observe(box.current!)
    return () => {
      observer.disconnect()
      cy.destroy()
    }
  }, [data, root, path])
  return (
    <div className="canvas">
      <div ref={box} className="plot" />
      <div className="zoom">
        {[1.3, 0.75, 0].map((s, i) => (
          <button
            key={s}
            aria-label={['Zoom in', 'Zoom out', 'Fit graph'][i]}
            onClick={() => {
              const cy = instance.current!
              if (s)
                cy.zoom({
                  level: cy.zoom() * s,
                  renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 },
                })
              else cy.fit(undefined, 55)
            }}
          >
            {i === 0 ? <Plus /> : i === 1 ? <Minus /> : <Maximize2 />}
          </button>
        ))}
      </div>
    </div>
  )
}
function Details({ id, focus }: { id: string; focus: (s: string) => void }) {
  const { client, go } = useWork()
  const state = useLoad(id, () => client.node(id))
  if (!state.data) return <Wait state={state} />
  const n = state.data.data
  return (
    <article className="panel detail">
      <span className="badge">{n.type}</span>
      <h3>{n.label}</h3>
      <button onClick={() => focus(id)}>Explore neighbors</button>
      {n.type === 'Contradiction' && (
        <button className="link red" onClick={() => go('contradictions', id)}>
          Inspect finding
        </button>
      )}
      {n.associated_contradiction_ids.map((k, i) => (
        <div key={k}>
          <button className="link red" onClick={() => go('contradictions', k)}>
            Linked discrepancy {i + 1}
          </button>
        </div>
      ))}
      <h3>Sources</h3>
      {n.source_references.map((s, i) => (
        <div key={i} className="quote">
          {s.excerpt}
          <br />
          <LinkRef s={s} />
        </div>
      ))}
    </article>
  )
}
function Explore({ nodes }: { nodes: Vertex[] }) {
  const { client } = useWork()
  const initial =
    nodes.find((n) => ['Session', 'Transaction', 'Load'].includes(n.type)) ||
    nodes[0]
  const [root, set] = useState(initial.id),
    [target, end] = useState(''),
    [type, filter] = useState(''),
    [selected, pick] = useState(root)
  const [kind, view] = useState(''),
    [offset, move] = useState(0)
  const state = useLoad<Data & { hops?: number }>(root + target, () =>
    target ? client.path(root, target) : client.neighbors(root),
  )
  function focus(id: string) {
    view('')
    move(0)
    set(id)
    pick(id)
    end('')
    filter('')
  }
  const options = nodes.filter((n) => !type || n.type === type)
  const result = state.data
  const neighbors =
    result?.nodes.filter(
      (n) => n.data.id !== root && (!kind || n.data.type === kind),
    ) || []
  const data = useMemo(() => {
    if (!result || target) return result
    const visible = [
      ...result.nodes.filter((n) => n.data.id === root),
      ...neighbors.slice(offset, offset + 8),
    ]
    const ids = new Set(visible.map((n) => n.data.id))
    return {
      ...result,
      nodes: visible,
      edges: result.edges.filter(
        (e) => ids.has(e.data.source) && ids.has(e.data.target),
      ),
    }
  }, [result, offset, kind, root, target])
  const choices = (items: Vertex[]) =>
    items.map((n) => (
      <option key={n.id} value={n.id}>
        {n.type} / {n.label}
      </option>
    ))
  return (
    <>
      <div className="tools">
        <Filter
          value={type}
          label="All focus types"
          items={nodes.map((n) => n.type)}
          set={(v) => {
            const n = nodes.find((n) => n.type === v)
            if (n) focus(n.id)
            filter(v)
          }}
        />
        <select
          value={root}
          aria-label="Focus node"
          onChange={(e) => {
            focus(e.target.value)
            filter(type)
          }}
        >
          {choices(options)}
        </select>
        <select
          aria-label="Path destination"
          value={target}
          onChange={(e) => {
            end(e.target.value)
            pick(root)
          }}
        >
          <option value="">Neighbors · choose a path destination</option>
          {choices(nodes.filter((n) => n.id !== root))}
        </select>
      </div>
      {!data ? (
        <Wait state={state} />
      ) : (
        <div className="graphLayout">
          <article className="panel">
            <h2>
              {'hops' in data
                ? data.hops + ' hops · undirected path'
                : 'Direct neighborhood'}{' '}
              · {data.nodes.length} nodes / {data.edges.length} edges
            </h2>
            {!target && (
              <div className="tools">
                <Filter
                  label="All neighbor types"
                  value={kind}
                  set={(s) => {
                    view(s)
                    move(0)
                    pick(root)
                  }}
                  items={result!.nodes
                    .filter((n) => n.data.id !== root)
                    .map((n) => n.data.type)}
                />
                {neighbors.length > 8 && (
                  <>
                    <button
                      disabled={!offset}
                      onClick={() => {
                        move(offset - 8)
                        pick(root)
                      }}
                    >
                      Previous
                    </button>
                    {offset + 1}–{Math.min(offset + 8, neighbors.length)} of{' '}
                    {neighbors.length}
                    <button
                      disabled={offset + 8 >= neighbors.length}
                      onClick={() => {
                        move(offset + 8)
                        pick(root)
                      }}
                    >
                      Next
                    </button>
                  </>
                )}
              </div>
            )}
            <Canvas data={data} root={root} pick={pick} path={!!target} />
            <div className="row legendrow">
              {[...new Set(data.nodes.map((n) => n.data.type))].map((k) => (
                <span key={k}>
                  <i style={{ background: colors[k] }} />
                  {k}
                </span>
              ))}
            </div>
            <p>
              Select nodes to inspect sources. Hover edges for labels. Arrows
              show recorded direction.
            </p>
            {data.edges_truncated && <p>Only the first 500 edges are shown.</p>}
            <details>
              <summary>Relationship list</summary>
              {data.edges.map(({ data: e }) => (
                <p key={e.id}>
                  {nodes.find((n) => n.id === e.source)?.label} →{' '}
                  {clean(e.type)} →{' '}
                  {nodes.find((n) => n.id === e.target)?.label}
                </p>
              ))}
            </details>
          </article>
          <Details id={selected} focus={focus} />
        </div>
      )}
    </>
  )
}
export default function Graph() {
  const { current, client, version } = useWork()
  const state = useLoad(String(version), () => vertices(current.case_id))
  return (
    <>
      <Title
        name="Knowledge graph"
        sub={
          current.case_id +
          ' · Connections describe records and do not establish causation.'
        }
      >
        <Run action={() => client.generate('graph')} busy="Generating">
          <RefreshCw />
          Generate graph
        </Run>
        <button onClick={state.retry}>Refresh</button>
      </Title>
      {!state.data ? (
        <Wait state={state} />
      ) : state.data.length ? (
        <Explore nodes={state.data} />
      ) : (
        <Empty>No nodes yet</Empty>
      )}
    </>
  )
}
