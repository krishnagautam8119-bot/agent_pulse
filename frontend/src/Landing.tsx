import { providers, ProviderMark } from './ProviderMark'
import { session, standalone, applyAppearance, themeKey } from './session'
import { useState, useEffect } from 'react'
import { Brand, ThemeButton } from './navigation'
import { brand } from './brand'
import { Simulation } from './Simulation'
import { ArrowRight, Menu, X, Plus, ShieldCheck, Terminal, ArrowUpRight } from 'lucide-react'

const faq = [
  [
    'What happens when an agent fails?',
    'Inspect the failed span and its recorded inputs. For supported local workflows, selective retry keeps completed upstream results and resumes at the failed step. External telemetry is read-only.',
  ],
  [
    'Can I try it without an API key?',
    'Yes. The interactive demo uses temporary simulated runs and never needs a model key. Demo history can disappear on restart.',
  ],
  [
    'Does Tracevilo bill for model usage?',
    'The dashboard displays reported or estimated costs, not invoices. Cloud calls require operator approval and can incur provider charges.',
  ],
  [
    'How do I send my own traces?',
    'Use the Python client with your workspace access token. Send start and finish events with matching span and trace IDs. Keep tokens in your backend process.',
  ],
]
function Example() {
  const example = `from time import perf_counter
from uuid import uuid4
from sdk.client import Client

client = Client("${location.origin}")
run = uuid4().hex
span = dict(trace_id=run, workflow_id=run,
            span_id="step-1", agent_id="planner")

started = perf_counter()
client.send(client.event(**span,
    event_type="start", status="running"))
client.send(client.event(**span,
    event_type="finish", status="success",
    duration_ms=round(1000 * (perf_counter() - started))))
client.send(client.event(**span,
    event_type="workflow", status="success"))`
  const [message, set] = useState('Copy')
  return (
    <div className="snippet">
      <div>
        <Terminal size={16} />
        Python SDK
        <button
          className="link"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(example)
              set('Copied')
            } catch {
              set('Select code to copy')
            }
            setTimeout(() => set('Copy'), 2500)
          }}
          aria-live="polite"
        >
          {message}
        </button>
      </div>
      <pre
        tabIndex={0}
        role="region"
        aria-label="Python example, scroll horizontally for longer lines"
      >
        <code>
          {example
            .split(/(".*?"|\b(?:from|import|Client|send|event|dict|round)\b)/g)
            .map((part, i) =>
              i % 2 ? (
                <span key={i} className={part.startsWith('"') ? 'string' : 'keyword'}>
                  {part}
                </span>
              ) : (
                part
              ),
            )}
        </code>
      </pre>
    </div>
  )
}
const chapters = [
  [
    'Observe',
    'Every agent.',
    'Every handoff.',
    'Follow a release from the first routing decision to the final report. Inspect each handoff in the execution canvas.',
    'network',
    'Open agent network',
  ],
  [
    'Diagnose',
    'Find the failure.',
    'Understand the cause.',
    'Coding ran past its time limit. Inspect the failed span before changing prompts or rerunning the workflow.',
    'traces',
    'Inspect traces',
  ],
  [
    'Recover',
    'Resume from',
    'where it broke.',
    'In supported local workflows, keep the first three results and retry from Coding. External telemetry stays read-only.',
    'recovery',
    'Explore recovery',
  ],
  [
    'Analytics',
    'Know where your',
    'resources go.',
    'Compare token counts, reported cost estimates and latency across completed spans. Track reliability across attempts.',
    'analytics',
    'View analytics',
  ],
]
const sample = [
  ['Router', 180, 210],
  ['Research', 640, 1540],
  ['Planning', 380, 860],
  ['Coding', 1220, 0],
  ['Verification', 510, 0],
  ['Report', 290, 0],
] as const
function Figure({ index }: { index: number }) {
  const [selected, choose] = useState(3)
  const [agent, ms] = sample[selected]
  return (
    <figure className={'figure fig' + index}>
      <figcaption>
        <span>Release pipeline / Demo</span>
        <span>{['Handoffs', 'Span duration', 'Selective retry', 'Usage'][index]}</span>
      </figcaption>
      {index === 0 ? (
        <ol>
          {sample.map(([name, t], i) => (
            <li key={name}>
              <span>0{i + 1}</span>
              <strong>{name}</strong>
              <span>{i < 3 ? t + ' ms' : i === 3 ? 'Timeout' : 'Blocked'}</span>
            </li>
          ))}
        </ol>
      ) : index === 1 ? (
        <>
          <div className="water">
            <div className="time-ruler" aria-hidden="true">
              <span>0 s</span>
              <span>1.21</span>
              <span>2.42 s</span>
            </div>
            {sample.slice(0, 4).map(([name, t], i) => (
              <button key={name} aria-pressed={selected === i} onClick={() => choose(i)}>
                {name}
                <span>
                  <i
                    style={{
                      marginLeft:
                        (100 * sample.slice(0, i).reduce((sum, row) => sum + row[1], 0)) / 2420 +
                        '%',
                      width: (100 * t) / 2420 + '%',
                    }}
                  />
                </span>
                {t} ms
              </button>
            ))}
          </div>
          <p aria-live="polite">
            {agent} / {ms} ms ·{' '}
            {selected === 3
              ? 'Timeout · Verification and Report blocked'
              : 'Completed · output available'}
          </p>
        </>
      ) : index === 2 ? (
        <>
          <div className="recovery-key">
            <span>Step</span>
            <span>First run</span>
            <span>Recovery</span>
          </div>
          <div className="rail-demo">
            {sample.map(([name], i) => (
              <div key={name}>
                <strong>{name}</strong>
                <small>{i < 3 ? 'Complete' : i === 3 ? 'Timeout' : 'Blocked'}</small>
                <small>{i < 3 ? 'Reused' : i === 3 ? 'Retried' : 'Executed'}</small>
              </div>
            ))}
          </div>
          <p>Recovered · 3 outputs reused · 3 steps executed</p>
        </>
      ) : (
        <>
          <dl>
            {[
              ['Reported tokens', '2,610'],
              ['Estimated cost', '$0.008'],
              ['Elapsed time', '2.42 s'],
              ['Successful spans', '3 / 4'],
            ].map(([name, v]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
          {sample.slice(0, 3).map(([name, , n]) => (
            <div className="resource" key={name}>
              {name}
              <meter min={0} max={2610} value={n} aria-label={name + ' tokens'} />
              {n}
            </div>
          ))}
        </>
      )}
    </figure>
  )
}
export function Landing() {
  const [dark, theme] = useState(localStorage.getItem(themeKey()) === 'dark')
  const [menu, open] = useState(false)
  useEffect(() => {
    applyAppearance(dark)
  }, [dark])
  const member = !!session || standalone
  const start = member ? '/console#overview' : '/signup'
  const explore = (key: string) => '/console?demo#' + key
  function jump(id: string) {
    open(false)
    document.getElementById(id)?.focus({ preventScroll: true })
    document.getElementById(id)?.scrollIntoView({ block: 'start' })
  }
  return (
    <div
      className="marketing"
      onKeyDown={(e) => {
        if (menu && e.key === 'Escape') {
          open(false)
          document.querySelector<HTMLElement>('.hamb')?.focus()
        }
      }}
    >
      <header>
        <div className="bound">
          <Brand />
          <nav
            id="public-navigation"
            className={menu ? 'open' : ''}
            aria-label="Main"
            onKeyDown={(e) => {
              if (e.key === 'Escape') open(false)
            }}
          >
            {['Product', 'Features', 'Integrations', 'Documentation'].map((item) => (
              <button key={item} onClick={() => jump(item)}>
                {item}
              </button>
            ))}
          </nav>
          <div className="access">
            <ThemeButton
              dark={dark}
              toggle={() => {
                localStorage.setItem(themeKey(), dark ? 'light' : 'dark')
                theme(!dark)
              }}
            />
            {!member && <a href="/signin">Sign In</a>}
            <a className="primary" href={start}>
              {member ? 'Open Dashboard' : 'Get Started'}
              <ArrowUpRight size={15} />
            </a>
            <button
              aria-label="Navigation"
              aria-controls="public-navigation"
              aria-expanded={menu}
              className="hamb"
              onClick={() => {
                open(!menu)
                if (!menu)
                  requestAnimationFrame(() =>
                    document.querySelector<HTMLElement>('#public-navigation button')?.focus(),
                  )
              }}
            >
              {menu ? <X /> : <Menu />}
            </button>
          </div>
        </div>
      </header>
      <main>
        <div className="bound lead">
          <div className="intro">
            <div className="kicker">
              <i />
              AI AGENT OBSERVABILITY
            </div>
            <h1>
              See every agent.
              <br />
              Understand
              <br />
              <em>every failure.</em>
            </h1>
            <p>{brand.description}</p>
            <div className="calls">
              <a className="primary" href={start}>
                {member ? 'Open Dashboard' : 'Get started free'}
                <ArrowRight size={17} />
              </a>
              <a className="control" href={explore('network/showcase')}>
                Launch interactive demo <ArrowUpRight size={16} />
              </a>
            </div>
          </div>
          <div id="Product" tabIndex={-1}>
            <Simulation />
          </div>
        </div>
        <div className="bound lower">
          {chapters.map(([title, line, second, text, route, label], i) => (
            <section
              className="chapter"
              key={title}
              id={i === 0 ? 'Features' : undefined}
              tabIndex={-1}
            >
              <div>
                <small>
                  0{i + 1} / {title}
                </small>
                <h2>
                  {line}
                  <br />
                  {second}
                </h2>
                <p>{text}</p>
                <a className="link" href={explore(route)}>
                  {label}
                  <ArrowUpRight size={16} />
                </a>
              </div>
              <Figure index={i} />
            </section>
          ))}
          <section id="Integrations" tabIndex={-1}>
            <small>05 / Integrations</small>
            <h2>Follow the models you run.</h2>
            <p>
              Use local inference or operator-enabled providers. Each workspace needs permission
              before it can run a model.
            </p>
            <div className="providers-line">
              {providers.map((name) => (
                <a key={name} href="/console#integrations">
                  <ProviderMark name={name} />
                  {name}
                  <ArrowUpRight size={14} />
                </a>
              ))}
            </div>
          </section>
          <section id="Documentation" tabIndex={-1} className="guide">
            <div>
              <small>06 / Documentation</small>
              <h2>Instrument a run.</h2>
              <p>
                From the repository root, set AGENTPULSE_ACCESS_TOKEN in your sending process. This
                example writes a start and finish event to your selected workspace.
              </p>
              <a href="/docs" className="link">
                Open API reference <ArrowUpRight size={16} />
              </a>
            </div>
            <Example />{' '}
          </section>
          <section className="guide">
            <div>
              <ShieldCheck />
              <h2>Workspace privacy</h2>
              <p>
                Signed-in workspaces scope stored telemetry to the account. Guest simulations use
                temporary storage. Remove secrets and personal data before sending traces.
              </p>
            </div>
            <div>
              {faq.map(([q, a]) => (
                <details key={q}>
                  <summary>
                    {q}
                    <Plus size={18} />
                  </summary>
                  <p>{a}</p>
                </details>
              ))}
            </div>
          </section>
          <section className="end">
            <h2>{brand.tagline}</h2>
            <a className="primary" href={start}>
              {member ? 'Open Dashboard' : 'Get started free'}
              <ArrowRight size={18} />
            </a>
          </section>
        </div>
      </main>
      <footer className="bound">
        <Brand />
        <span>{brand.tagline}</span>
        <button onClick={() => jump('Documentation')}>Python SDK</button>
        <a href="/docs">API reference</a>
        <a href={explore('network/showcase')}>Demo</a>
      </footer>
    </div>
  )
}
