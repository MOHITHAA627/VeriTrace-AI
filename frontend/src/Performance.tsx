import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'
import { Title, palette } from './ui'
function Chart({
  title,
  labels,
  rows,
}: {
  title: string
  labels: string[]
  rows: (string | number)[][]
}) {
  const data = rows.map(([metric, ...v]) => ({
    metric,
    ...Object.fromEntries(labels.map((l, i) => [l, v[i]])),
  }))
  return (
    <article className="panel">
      <h2>{title}</h2>
      <div className="chart">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data}>
            <CartesianGrid stroke="#233347" vertical={false} />
            <XAxis dataKey="metric" stroke="#92a6bf" />
            <YAxis width={36} stroke="#92a6bf" />
            <Tooltip
              cursor={{ fill: '#ffffff08' }}
              contentStyle={{ background: '#112137', border: 'none' }}
            />
            <Legend />
            {labels.map((l, i) => (
              <Bar
                key={l}
                dataKey={l}
                fill={palette[i]}
                radius={[4, 4, 0, 0]}
                maxBarSize={30}
              />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <table>
        <thead>
          <tr>
            <th>Metric</th>
            {labels.map((l) => (
              <th key={l}>{l}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r[0]}>
              {r.map((v, i) => (
                <td key={i}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </article>
  )
}
export default function Performance() {
  const labels = ['Semantic', 'BM25', 'Hybrid']
  return (
    <>
      <Title
        name="Model performance"
        sub="Offline synthetic benchmarks · Phase 1–8 verification snapshot"
      >
        <span className="badge amber">Historical results</span>
      </Title>
      <div className="metrics">
        {[
          '144 tests passed',
          '0 tests failed',
          '0 tests skipped',
          '25 API endpoints verified',
        ].map((s) => (
          <div className="panel" key={s}>
            <strong>{s.split(' ')[0]}</strong>
            {s.slice(s.indexOf(' '))}
          </div>
        ))}
      </div>
      <div className="split">
        <Chart
          title="Retrieval (%) · 60 questions"
          labels={labels}
          rows={[
            ['Recall@3', 70.5, 69.3, 74.1],
            ['Recall@5', 84.2, 78.8, 87.8],
            ['Recall@10', 93.1, 89.9, 96.2],
          ]}
        />
        <Chart
          title="Contradictions (%) · 60 labeled groups"
          labels={['DeBERTa', 'Rules', 'Hybrid']}
          rows={[
            ['Precision', 62.86, 100, 100],
            ['Recall', 73.33, 100, 100],
            ['F1', 67.69, 100, 100],
          ]}
        />
      </div>
      <article className="panel">
        <h2>Retrieval and latency</h2>
        <table>
          <thead>
            <tr>
              <th>Metric</th>
              {labels.map((l) => (
                <th key={l}>{l}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>MRR</td>
              <td>0.766</td>
              <td>0.731</td>
              <td>0.780</td>
            </tr>
            <tr>
              <td>Mean ms</td>
              <td>133.83</td>
              <td>87.06</td>
              <td>110.37</td>
            </tr>
          </tbody>
        </table>
        <h3>Prior live Gemini verification</h3>
        <p>
          Conflicting evidence 6.09 s · Factual answer 2.83 s · Insufficient
          evidence 3.56 s
        </p>
        <p className="amber">
          Rules and hybrid detection scored identically. Perfect results on
          synthetic evidence do not establish real-world forensic accuracy.
        </p>
      </article>
    </>
  )
}
