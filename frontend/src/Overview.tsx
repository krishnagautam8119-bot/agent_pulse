import { AgentList, Workflows, outcome } from './Workspace'
import { Recovery } from './Recovery'
import { incidentGroups } from './evidence'
import { Count, Signals } from './Signals'
import { compact, elapsed, money, number, time, title, type Data, type Span } from './model'
import { Badge, Chart, Dot, Empty, Icon, Panel } from './ui'

export function ExecutionTable({
  spans,
  open,
  labels = {},
}: {
  spans: Span[]
  open: (id: string) => void
  labels?: Record<string, string>
}) {
  if (!spans.length) return <Empty>No executions match this selection.</Empty>
  return (
    <div className="table-scroll" role="region" aria-label="Execution spans" tabIndex={0}>
      <table>
        <thead>
          <tr>
            <th>Trace ID</th>
            <th>Agent</th>
            <th>Status</th>
            <th>Duration</th>
            <th>Tokens</th>
            <th>Started</th>
          </tr>
        </thead>
        <tbody>
          {spans.map((span) => (
            <tr key={span.trace_id + span.span_id}>
              <td>
                <button className="text-button mono" onClick={() => open(span.trace_id)}>
                  {span.trace_id.slice(0, 12)}
                </button>
              </td>
              <td>{span.agent_name || labels[span.agent_id] || title(span.agent_id)}</td>
              <td>
                <Badge
                  status={span.incomplete && span.status === 'success' ? 'Incomplete' : span.status}
                />
              </td>
              <td className="mono">{span.end_at ? elapsed(span.duration_ms) : '—'}</td>
              <td className="mono">
                {span.input_tokens == null || span.output_tokens == null
                  ? '—'
                  : number(span.input_tokens + span.output_tokens)}
              </td>
              <td className="muted">{time(span.start_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Spark({ values }: { values: number[] }) {
  if (values.filter(Boolean).length < 3) return null
  const peak = Math.max(...values)
  return (
    <svg className="spark" aria-hidden="true" viewBox="-3 -2 105 27">
      <polyline
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8" strokeLinejoin="round"
        points={values.map((n, i) => i * 99 / (values.length - 1) + ',' + (22 - (n / peak) * 20)).join(' ')}
      />
      <circle cx="99" cy={22-values[values.length-1]/peak*20} r="2.6" fill="currentColor"/>
    </svg>
  )
}
export function Overview({
  data,
  open,
  live,
  minutes,
  revision,
  launch,
}: {
  launch: () => void
  data: Data
  open: (id: string) => void
  go: (page: string) => void
  live: boolean
  minutes: number
  revision: number
}) {
  const m = data.metrics
  const runs = data.workflows
  const active = runs.filter((w) => w.status === 'running')
  const groups = incidentGroups(data.incidents.filter((i) => i.status !== 'resolved'))
  const needs = groups.length || data.slow || data.over_budget
  const metrics = [
    ['total', 'Agent spans', number(m.total)],
    ['success_rate', 'Span success', m.success + m.failed ? m.success_rate.toFixed(1) + '%' : '—'],
    ['latency', 'Mean latency', elapsed(data.p50 === null ? null : m.latency)],
    ['tokens', 'Reported tokens', compact(m.tokens)],
    [
      'cost',
      data.inference
        ? 'External API'
        : data.environment === 'external'
          ? 'Reported estimates'
          : 'Simulated cost',
      data.inference?.cloud_unpriced ? "Unpriced" : money(m.cost),
    ],
  ] as const
  const completed = m.success + m.failed
  const failureRate = completed ? ((100 * m.failed) / completed).toFixed(1) + '%' : '—'
  const outcomes = ['success', 'failed', 'running', 'incomplete', 'cancelled']
    .map((s) => ({ s, n: runs.filter((w) => outcome(w) === s).length }))
    .filter((v) => v.n)
  let offset = 0
  const arcs = outcomes.map(({ s, n }) => {
    const start = offset
    offset += (100 * n) / runs.length
    return (
      <circle
        key={s}
        r="43"
        cx="54"
        cy="54"
        pathLength="100"
        className={s}
        strokeDasharray={(n * 100) / runs.length + ' 100'}
        strokeDashoffset={-start}
      />
    )
  })
  return (
    <>
      <div className="summary-line"><div className="health-line">
        <Dot tone={!live || needs ? 'amber' : m.total ? 'green' : 'neutral'} />
        <strong>
          {!live
            ? 'Reconnecting to telemetry'
            : needs
              ? 'Review recommended'
              : m.total
                ? 'Within monitored thresholds'
                : 'Waiting for telemetry'}
        </strong>
        <span>
          {active.length ? active.length + ' running · ' + active[0].label : 'No workflows running'}
        </span>
        {!!active.length && (
          <a href="#network" className="link">
            Watch execution →
          </a>
        )}
      </div>
      <div className="ops-summary">
        <a href="#agents">
          <Icon name="agents" size={16} />
          Active agents{' '}
          <b>
            {m.active} / {m.agents}
          </b>
        </a>
        <a href="#incidents">
          <Icon name="incidents" size={16} />
          Span failure rate <b>{failureRate}</b>
        </a>
        <a href="#analytics">
          <Icon name="clock" size={16} />
          P95 latency <b>{elapsed(data.p95)}</b>
        </a>
      </div>
      </div>
      {!m.total && !runs.length && (
        <div className="onboard panel">
          <Icon name="network" size={24} />
          <div>
            <h2>Start collecting execution evidence</h2>
            <p>
              {data.environment === 'external'
                ? 'Send events with the Python SDK.'
                : 'Choose a wider time range or launch a workflow to see its trace here.'}
            </p>
          </div>
          {data.environment === 'external' ? (
            <a className="primary" href="#integrations">
              Integration guide
            </a>
          ) : (
            <button className="primary" onClick={launch}>
              Launch workflow
            </button>
          )}
        </div>
      )}
      <Recovery env={data.environment} minutes={minutes} revision={revision} compact />
      <section className="headline" aria-label="Span metrics">
        {metrics.map(([key, label, value]) => {
          const prior = data.previous?.[key]
          const diff = prior && m.success + m.failed ? (100 * (m[key] - prior)) / prior : null
          return (
            <div key={key}>
              <small>
                <a href={key === 'total' ? '#traces' : '#analytics'}>{label} ↗</a>
              </small>
              <b>
                {key === 'total' ? (
                  <Count value={m.total} format={(v) => number(Math.round(v))} />
                ) : (
                  value
                )}
              </b>
              {(key === 'tokens' || (key === 'cost' && !data.inference?.cloud_unpriced) || key === 'total') && (
                <Spark
                  values={data.series.map((b) => (key === 'total' ? b.success + b.failed : b[key]))}
                />
              )}
              {diff != null ? (
                <small>
                  {diff > 0 ? '+' : ''}
                  {diff.toFixed(1)}% vs prior
                </small>
              ) : null}
            </div>
          )
        })}
      </section>
      <div className="overview-grid">
        <Panel
          title="Execution activity"
          sub="Completed agent spans over time"
          action={
            <div className="legend">
              <span>
                <Dot tone="operative" />
                Succeeded
              </span>
              <span>
                <Dot tone="red" />
                Failed
              </span>
            </div>
          }
        >
          <Chart data={data.series} />
        </Panel>
        <Panel title="Workflow outcomes" sub="Attempts started in range">
          {runs.length ? (
            <div className="outcomes">
              <a href="#workflows" className="orbit">
                <svg aria-hidden="true" viewBox="0 0 108 108">
                  {arcs}
                </svg>
                <strong>{compact(runs.length)}</strong>
                <small>attempts</small>
              </a>
              <div>
                {outcomes.map(({ s, n }) => (
                  <div key={s} className="outcome">
                    <Badge status={s} />
                    <b>{n}</b>
                    <span>{((n * 100) / runs.length).toFixed(1)}%</span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <Empty>No workflow starts in this range.</Empty>
          )}
        </Panel>
        <Panel
          className={groups.length?"actionable":""} title="Needs attention"
          sub="Unresolved incidents · latest 200 records, all dates"
          action={
            <a className="link" href="#incidents">
              Investigate →
            </a>
          }
        >
          {!groups.length && !needs ? (
            <Empty>No open alerts.</Empty>
          ) : (
            groups.slice(0, 3).map((group) => {
              const item = group[0]
              return (
                <a
                  className="list-row"
                  key={item.id}
                  href={'#incidents/' + encodeURIComponent(item.trace_id)}
                >
                  <Icon name="incidents" size={17} />
                  <span className="list-main">
                    <strong>
                      {title(item.agent_id)} · {title(item.category)}
                    </strong>
                    <small>{item.action}</small>
                  </span>
                  <span>× {group.length}</span>
                  <Icon name="right" size={14} />
                </a>
              )
            })
          )}
          {!!data.slow && (
            <a className="list-row" href="#traces">
              <Icon name="clock" />
              <span className="list-main">
                {number(data.slow)} spans lasted at least 2 s. Inspect the longest spans.
              </span>
              <Icon name="right" />
            </a>
          )}
          {data.by_agent.length > 0 && data.by_agent.some((g) => g.tokens > 0) && (
            <a className="list-row" href="#analytics">
              <Icon name="token" />
              <span className="list-main">
                {(() => {
                  const g = [...data.by_agent].sort((a, b) => b.tokens - a.tokens)[0]
                  return (
                    title(g.id) +
                    ' leads usage with ' +
                    number(g.tokens) +
                    ' reported tokens. Check repeated context.'
                  )
                })()}
              </span>
              <Icon name="right" />
            </a>
          )}
        </Panel>
        <AgentList data={data} short />
      </div>

      <Workflows data={data} />
      <details className="cluster panel">
        <summary>Telemetry and threshold details</summary>
        <Signals data={data} />
        <ExecutionTable spans={data.recent} open={open} />
        {data.events.map((e) => (
          <button className="list-row full-button" key={e.event_id} onClick={() => open(e.trace_id)}>
            <span className="list-main">
              {title(e.agent_id)} · {title(e.event_type)}
            </span>
            {time(e.timestamp)}
          </button>
        ))}
      </details>
    </>
  )
}
