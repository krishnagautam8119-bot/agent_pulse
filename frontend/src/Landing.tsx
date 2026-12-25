import { session, standalone, themeKey } from './session'
import { useState, useEffect } from 'react'
import { Brand, ThemeButton } from './navigation'
import { brand } from './brand'
import { Simulation } from './Simulation'
import {
  ArrowRight,
  Play,
  Menu,
  X,
  Waypoints,
  ChartNoAxesCombined,
  Route,
  History,
  Plus,
  ShieldCheck,
  Terminal,
  ArrowUpRight,
} from 'lucide-react'

const features = [
  [
    'Agent Network',
    Waypoints,
    'Follow each handoff on the execution canvas. Select an agent to inspect its inputs, outputs and downstream dependencies.',
    'network',
  ],
  [
    'Trace Explorer',
    Route,
    'Find a slow run, open its waterfall and follow parent spans to see where time went.',
    'traces',
  ],
  [
    'Usage and latency',
    ChartNoAxesCombined,
    'Compare agent latency, reported tokens and cost estimates over the same time window.',
    'analytics',
  ],
  [
    'Recovery Intelligence',
    History,
    'Compare the failed attempt with its retry. See which outputs were reused and which steps ran again.',
    'recovery',
  ],
] as const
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
function Currents() {
  return (
    <svg className="currents" preserveAspectRatio="none" viewBox="0 0 1600 520" aria-hidden="true">
      <defs>
        <linearGradient id="thread">
          <stop stopColor="#7864ff" />
          <stop offset=".29" stopColor="#8f78ff" stopOpacity="0" />
          <stop offset=".71" stopColor="#887bff" stopOpacity="0" />
          <stop offset="1" stopColor="#51cde8" />
        </linearGradient>
      </defs>
      {Array.from({ length: 32 }, (_, i) => (
        <path
          key={i}
          stroke="url(#thread)"
          fill="none"
          strokeOpacity={i === 11 || i === 21 ? 0.92 : 0.12 + i * 0.008}
          d={`M-20 ${60 + i * 10} C 190 ${460 - i * 5} 285 ${150 + i * 10} 485 ${260 + i * 6} S 965 375 1110 308 C 1350 ${160 + i * 12} 1360 ${460 - i * 7} 1620 ${48 + i * 11}`}
        />
      ))}
    </svg>
  )
}
export function Landing() {
  const [dark, theme] = useState(localStorage.getItem(themeKey()) !== 'light')
  const [menu, open] = useState(false)
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? 'dark' : 'light'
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
    <div className="marketing">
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
              onClick={() => open(!menu)}
            >
              {menu ? <X /> : <Menu />}
            </button>
          </div>
        </div>
      </header>
      <main>
        <div className="lead">
          <Currents />
          <div className="intro">
            <div className="kicker">
              <i />
              AI AGENT OBSERVABILITY
            </div>
            <h1>
              See every agent.
              <br />
              <span>Understand every failure.</span>
            </h1>
            <p>{brand.description}</p>
            <div className="calls">
              <a className="primary" href={start}>
                {member ? 'Open Dashboard' : 'Get Started Free'}
                <ArrowRight size={17} />
              </a>
              <a className="control" href={explore('network/showcase')}>
                <Play size={15} />
                Launch Interactive Demo
              </a>
            </div>
          </div>
          <div id="Product" tabIndex={-1}>
            <Simulation />
          </div>
        </div>
        <div className="bound lower">
          <section id="Features" tabIndex={-1}>
            <small>01 / OPERATIONS</small>
            <h2>
              One failed step.
              <br />
              One place to start.
            </h2>
            <div className="feature-list">
              {features.map(([name, Symbol, text, key]) => (
                <a key={name} href={explore(key)}>
                  <Symbol />
                  <h3>{name}</h3>
                  <p>{text}</p>
                  <ArrowUpRight size={17} />
                </a>
              ))}
            </div>
          </section>
          <section id="Integrations" tabIndex={-1}>
            <small>02 / INTEGRATIONS</small>
            <h2>Follow the models you run.</h2>
            <p>
              Use local inference or operator-enabled providers. Each workspace needs permission before
              it can run a model.
            </p>
            <div className="providers-line">
              {[
                'OpenAI Codex',
                'Google Gemini',
                'Anthropic Claude',
                'Perplexity',
                'Grok',
                'Ollama',
              ].map((name) => (
                <a key={name} href="/console#integrations">
                  {name}
                  <ArrowUpRight size={14} />
                </a>
              ))}
            </div>
          </section>
          <section id="Documentation" tabIndex={-1} className="guide">
            <div>
              <small>03 / DOCUMENTATION</small>
              <h2>Instrument a run.</h2>
              <p>
                From the repository root, set AGENTPULSE_ACCESS_TOKEN in your sending process. This
                example writes a start and finish event to your selected workspace.
              </p>
              <a href="/docs" className="link">
                Open API reference <ArrowUpRight size={16} />
              </a>
            </div>
            <div className="snippet">
              <div>
                <Terminal size={16} />
                Python SDK
              </div>
              <pre>{`from time import perf_counter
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
    event_type="workflow", status="success"))`}</pre>
            </div>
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
              {member ? 'Open Dashboard' : 'Get Started Free'}
              <ArrowRight size={18} />
            </a>
          </section>
        </div>
      </main>
      <footer className="bound">
        <Brand />
        <span>{brand.category}</span>
        <a href="/docs">API reference</a>
        <a href={explore('network/showcase')}>Demo</a>
      </footer>
    </div>
  )
}
