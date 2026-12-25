import { providers, ProviderMark } from './ProviderMark'
import { brand } from './brand'
import { Account } from './Auth'
import {
  guest,
  standalone,
  session,
  authorization,
  envKey,
  applyAppearance,
  themeKey,
  profile,
  type Profile,
} from './session'
import { Brand, ThemeButton, pages, sections } from './navigation'
import { currentGraph, streamMatches } from './evidence'
import { AgentList, Workflows, Integrations } from './Workspace'
import { Recovery } from './Recovery'
import { TraceExport } from './Reports'
import { guidedTask, type Failure } from './Local'
import { Composer, Result, type Health, type Preview, type ModelPlan } from './Local'
import { Stage } from './Stage'
import { Run } from './Run'
import { useEffect, useRef, useState } from 'react'
import { api, elapsed, title, type Data, type Environment, type Event } from './model'
import { Badge, Dot, Empty, Icon, Panel, Range } from './ui'
import { Overview } from './Overview'
import { Network } from './Network'
import { Traces, useTrace } from './Traces'
import { Analytics, Copilot, Incidents, Replay } from './Operations'

function getLocation() {
  const [key, id = ''] = location.hash.slice(1).split('/')
  const page =
    key === 'home' && location.pathname !== '/'
      ? 'overview'
      : pages.some((p) => p[0] === key)
        ? key
        : location.pathname.startsWith('/console')
          ? 'overview'
          : 'home'
  try {
    return { key: page, id: decodeURIComponent(id) }
  } catch {
    return { key: page, id: '' }
  }
}
export default function App({ person: initial }: { person?: Profile }) {
  const [person, setPerson] = useState(initial)
  const [route, setRoute] = useState(getLocation)
  const [dark, setDark] = useState(() => localStorage.getItem(themeKey()) === 'dark')
  function toggle() {
    localStorage.setItem(themeKey(), dark ? 'light' : 'dark')
    if (person)
      void profile({ dark: !dark }).catch(() => setNotice('Theme saved on this device only.'))
    setDark(!dark)
  }
  useEffect(() => {
    applyAppearance(dark)
  }, [dark])
  const [env, setEnv] = useState<Environment>(() => {
    if (guest) return 'demo'
    const previous = sessionStorage.getItem(envKey())
    return previous === 'local' || previous === 'external' || previous === 'demo'
      ? previous
      : standalone
        ? 'demo'
        : 'external'
  })
  const [legacy, warn] = useState(false)
  useEffect(() => {
    const notify = () => warn(true)
    window.addEventListener('legacy-server', notify)
    return () => window.removeEventListener('legacy-server', notify)
  }, [])
  const [minutes, setMinutes] = useState(60)
  const lastEnvironment = useRef(env)
  lastEnvironment.current = env
  const [data, setData] = useState<Data>()
  const dashboardRequest = useRef<AbortController>()
  const [error, setError] = useState('')
  const [revision, refresh] = useState(0)
  const [connected, setConnected] = useState(false)
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('tv-collapsed') === '1')
  useEffect(() => {
    localStorage.setItem('tv-collapsed', collapsed ? '1' : '0')
  }, [collapsed])
  const [mobile, setMobile] = useState(false)
  useEffect(() => {
    if (!mobile) return
    const desktop = matchMedia('(min-width: 941px)')
    const close = () => setMobile(false)
    const content = document.querySelector<HTMLElement>('.workspace')!
    const trigger = document.querySelector<HTMLElement>('.mobile-menu')
    content.inert = true
    const skip = document.querySelector<HTMLElement>('.skip')
    if (skip) skip.inert = true
    document.querySelector<HTMLElement>('#side [aria-current]')?.focus()
    desktop.addEventListener('change', close)
    return () => {
      desktop.removeEventListener('change', close)
      content.inert = false
      if (skip) skip.inert = false
      if (!desktop.matches && !modal.current?.open) trigger?.focus({ preventScroll: true })
    }
  }, [mobile])
  const [dialog, setDialog] = useState<'search' | 'notifications' | 'reset' | 'create' | null>(null)
  const [query, setQuery] = useState('')
  const [scenario, setScenario] = useState('success')
  const [pending, setPending] = useState(false)
  const [runtime, setRuntime] = useState('')
  const [actionFailed, markFailed] = useState(false)
  const [notice, setNotice] = useState('')
  const [diagnostic, setDiagnostic] = useState(0)
  const [topologyId, setTopologyId] = useState('')
  const [historyId, viewHistory] = useState('')
  const modal = useRef<HTMLDialogElement>(null)
  const show = route.key === 'network' && route.id === 'showcase'
  function present() {
    viewHistory('')
    setTopologyId('')
    go('network', 'showcase')
    document.documentElement.requestFullscreen?.().catch(() => {})
  }
  const home = location.pathname === '/'
  const local = env === 'local'
  const [health, setHealth] = useState<Health>()
  const [preview, setPreview] = useState<Preview>()
  const active = runtime || data?.workflows.find((w) => w.status === 'running')?.trace_id
  const latest = data?.workflows[0]?.trace_id
  const graphId = currentGraph(
    env !== 'external' ? active : undefined,
    topologyId,
    latest,
    show,
    historyId,
  )
  const networkTrace = useTrace(route.key === 'network' ? graphId : '', env, revision)
  const related = useTrace(route.key === 'incidents' ? route.id : '', env, revision)
  const busy = env !== 'external' && !!active
  const section = sections.find((g) => g.includes(route.key))?.[0]
  const current = pages.find((p) => p[0] === route.key)!
  useEffect(() => {
    document.title = current[2] + ' · ' + brand.name
  }, [current])
  const incidents = data?.incidents.filter((i) => i.status !== 'resolved') || []
  const critical = incidents.some((i) => i.severity === 'critical')
  const reload = () => refresh((n) => n + 1)
  // Reset replaces every demo ID. Retire both rendered rows and any read
  // already in flight before allowing actions on the replacement dataset.
  function invalidateDemo() {
    dashboardRequest.current?.abort()
    setData(undefined)
    setError('')
    setRuntime('')
    viewHistory('')
    setTopologyId('')
    reload()
  }
  function go(key: string, id = '') {
    location.hash = key + (id ? '/' + encodeURIComponent(id) : '')
    setDialog(null)
    setMobile(false)
  }
  function switchEnv(next: Environment, page = route.key, id = '') {
    if (guest && next !== 'demo') return
    sessionStorage.setItem(envKey(), next)
    if (next !== env) {
      setError('')
      setRuntime('')
      setPreview(undefined)
      setHealth(undefined)
      setData(undefined)
      setNotice('')
      setConnected(false)
      setEnv(next)
    }
    viewHistory('')
    setTopologyId('')
    go(page, id)
  }
  function open(id: string) {
    go('traces', id)
  }
  function diagnose(id: string) {
    setDiagnostic((n) => n + 1)
    go('copilot', id)
  }
  useEffect(() => {
    const update = () => {
      const next = getLocation()
      if (document.fullscreenElement && next.id !== 'showcase') void document.exitFullscreen()
      setRoute(next)
      setMobile(false)
      setDialog(null)
      window.scrollTo(0, 0)
    }
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMobile(false)
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setMobile(false)
        setQuery('')
        setDialog('search')
      }
    }
    addEventListener('hashchange', update)
    addEventListener('keydown', key)
    return () => {
      removeEventListener('hashchange', update)
      removeEventListener('keydown', key)
    }
  }, [])
  useEffect(() => {
    if (dialog && !modal.current?.open) modal.current?.showModal()
    else if (!dialog && modal.current?.open) modal.current.close()
  }, [dialog])
  useEffect(() => {
    if (!local || home) return
    const controller = new AbortController()
    function check() {
      if (document.hidden) return
      api<Health>('/local/health', 'GET', undefined, controller.signal).then(
        (h) => {
          setHealth(h)
          const next = h.preview
          if (next)
            setPreview((p) =>
              p?.trace_id === next.trace_id &&
              p.agent_id === next.agent_id &&
              p.text.length > next.text.length
                ? p
                : next,
            )
        },
        (e) => {
          if (!controller.signal.aborted)
            setHealth({ model: 'Ollama', status: 'unavailable', message: e.message })
        },
      )
    }
    check()
    const timer = setInterval(check, 6000)
    return () => {
      controller.abort()
      clearInterval(timer)
    }
  }, [local, home])
  useEffect(() => {
    if (home) return
    let ws: WebSocket | undefined
    let timer: number
    let debounce: number
    let closed = false
    let failures = 0
    function connect() {
      ws = new WebSocket(
        (location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/ws',
      )
      ws.onopen = () => {
        if (!closed && !standalone) ws?.send(authorization(env === 'demo'))
      }
      ws.onmessage = (message) => {
        const event = JSON.parse(message.data) as Event
        if (closed) return
        if (event.event_type === 'connected') {
          failures = 0
          setConnected(true)
          reload()
          return
        }
        if (!streamMatches(event.environment, env)) return
        if (event.event_type === 'start' || event.event_type === 'retry') {
          if (env !== 'external') {
            viewHistory('')
            setRuntime(event.trace_id)
            setTopologyId(event.trace_id)
          }
        }
        if (event.event_type === 'workflow') {
          setPreview(undefined)
          if (env !== 'external') {
            viewHistory('')
            setTopologyId(event.trace_id)
          }
        }
        if (
          event.event_type === 'preview' &&
          event.environment === 'local' &&
          'text' in event &&
          typeof event.text === 'string'
        ) {
          setPreview({ trace_id: event.trace_id, agent_id: event.agent_id, text: event.text })
          return
        }
        if (event.event_type === 'workflow' && event.environment === 'local') {
          markFailed(event.status === 'failed')
          setNotice(
            event.status === 'failed'
              ? 'Workflow stopped at ' + title(event.agent_id)
              : event.status === 'cancelled'
                ? 'Workflow cancelled'
                : 'Report ready · ' + event.trace_id,
          )
        }
        if (event.event_type === 'reset') {
          clearTimeout(debounce)
          invalidateDemo()
          return
        }
        if (event.event_type === 'workflow')
          setRuntime((current) => (current === event.trace_id ? '' : current))
        if (event.environment) {
          clearTimeout(debounce)
          debounce = window.setTimeout(reload, 95)
        }
      }
      ws.onerror = () => ws?.close()
      ws.onclose = () => {
        if (!closed) {
          setConnected(false)
          timer = window.setTimeout(connect, Math.min(30000, 1200 * 2 ** failures++))
        }
      }
    }
    connect()
    const renew = () => ws?.close()
    addEventListener('session-change', renew)
    const visible = () => {
      if (!document.hidden) reload()
    }
    document.addEventListener('visibilitychange', visible)
    let polls = 0
    const polling = window.setInterval(() => {
      if (document.hidden) return
      const interval =
        ws?.readyState === WebSocket.OPEN ? 20 : Math.min(10, 2 ** Math.min(failures, 4))
      if (++polls % interval === 0) reload()
    }, 1500)
    return () => {
      removeEventListener('session-change', renew)
      document.removeEventListener('visibilitychange', visible)
      closed = true
      ws?.close()
      clearTimeout(timer)
      clearTimeout(debounce)
      clearInterval(polling)
    }
  }, [env, home])
  useEffect(() => {
    if (home) return
    const controller = new AbortController()
    dashboardRequest.current = controller
    api<Data>(
      '/dashboard?environment=' + env + '&minutes=' + minutes,
      'GET',
      undefined,
      controller.signal,
    ).then(
      (result) => {
        if (controller.signal.aborted) return
        setData(result)
        setError('')
        if (env !== 'external')
          setRuntime((id) =>
            result.workflows.some((w) => w.id === id && w.status !== 'running') ? '' : id,
          )
      },
      (e) => {
        if (!controller.signal.aborted) setError(e.message)
      },
    )
    return () => controller.abort()
  }, [env, minutes, revision, home])
  useEffect(() => {
    if (!notice || actionFailed) return
    const timer = setTimeout(() => setNotice(''), 4300)
    return () => clearTimeout(timer)
  }, [notice, actionFailed])
  async function action(path: string, description: string, body?: unknown, method = 'POST') {
    setPending(true)
    try {
      const result = await api<{ trace_id?: string }>(path, method, body)
      if (lastEnvironment.current !== env) return
      // The HTTP response must also work when the socket is disconnected.
      if (path === '/demo/reset') invalidateDemo()
      else reload()
      markFailed(false)
      // Showcase already announces execution changes through the live stage header.
      setNotice(show && env === 'demo' && result.trace_id ? '' : description)
      return result
    } catch (e) {
      markFailed(true)
      setNotice((e as Error).message)
    } finally {
      setPending(false)
    }
  }
  async function create(task: string, request_id: string, failure?: Failure, agent_models?: ModelPlan, cloud_acknowledged?: boolean) {
    const result = await action('/local/launch', 'Workflow submitted', {
      task,
      request_id,
      failure,
      agent_models,
      cloud_acknowledged,
    })
    if (result?.trace_id) {
      viewHistory('')
      setRuntime(result.trace_id)
      setTopologyId(result.trace_id)
      go('network', show ? 'showcase' : '')
    } else setDialog(null)
  }
  async function launch(selected = scenario) {
    const result = await action('/demo/launch', 'Workflow launched', { scenario: selected })
    if (result?.trace_id) {
      viewHistory('')
      setRuntime(result.trace_id)
      setTopologyId(result.trace_id)
      go('network', show ? 'showcase' : '')
    }
  }
  async function retry(id = route.id) {
    const result = await action('/' + env + '/retry/' + encodeURIComponent(id), 'Recovery started')
    if (result?.trace_id) {
      viewHistory('')
      setRuntime(result.trace_id)
      setTopologyId(result.trace_id)
      go('network', show ? 'showcase' : '')
    }
  }
  const selectedWorkflow = networkTrace.data?.workflow
  const previewTrace = networkTrace.data
  const historicalLimit = previewTrace?.spans.some(
    (s) =>
      s.status === 'success' &&
      ['length', 'max_tokens', 'limit'].includes(s.inference?.stop_reason || ''),
  )
  const spanByAgent = new Map(networkTrace.data?.spans.map((s) => [s.agent_id, s]))
  const graphAgents = (data?.agents || []).map((a) => {
    if (!networkTrace.data) return { ...a, status: 'idle' as const }
    const span = spanByAgent.get(a.id)
    return { ...a, status: span?.status || ('idle' as const) }
  })
  const needle = query.trim().toLowerCase()
  const pageHits =
    dialog === 'search' ? pages.filter((p) => p.join(' ').toLowerCase().includes(needle)) : []
  const runHits =
    dialog === 'search' && needle
      ? (data?.workflows
          .filter((w) => (w.label + ' ' + w.trace_id).toLowerCase().includes(needle))
          .slice(0, 8) ?? [])
      : []
  const theme = <ThemeButton dark={dark} toggle={toggle} />
  return (
    <div className={'shell ' + (collapsed ? 'collapsed ' : '') + (show ? 'show' : '')}>
      <a
        className="skip"
        href="#content"
        onClick={(e) => {
          e.preventDefault()
          document.querySelector<HTMLElement>('main h1')?.focus()
        }}
      >
        Skip navigation
      </a>
      {mobile && (
        <button
          aria-label="Close navigation"
          className="mobile-backdrop"
          onClick={() => setMobile(false)}
        />
      )}
      <aside id="side" className={'sidebar ' + (mobile ? 'mobile-open' : '')}>
        <div className="brand">
          <Brand />
          {mobile && (
            <button
              className="icon-button"
              aria-label="Close sidebar"
              onClick={() => setMobile(false)}
            >
              <Icon name="close" />
            </button>
          )}
          <button
            className="icon-button collapse-toggle"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            onClick={() => setCollapsed((v) => !v)}
          >
            <Icon name="panel" size={16} />
          </button>
        </div>
        <label className="workspace-switch">
          <Icon name="layers" size={16} />
          <select
            aria-label="Workspace"
            value={guest ? 'guest' : standalone ? 'local' : 'private'}
            onChange={(e) =>
              location.assign(
                e.target.value === 'guest' ? '/console?demo#overview' : '/console#overview',
              )
            }
          >
            <option value={standalone ? 'local' : 'private'}>
              {standalone
                ? 'Local workspace'
                : session
                  ? 'Personal workspace'
                  : 'Sign in to workspace'}
            </option>
            {!standalone && <option value="guest">Guest simulation</option>}
          </select>
          <Icon name="chevron" size={13} />
        </label>
        <nav aria-label="Primary navigation">
          {sections.map(([name, ...links]) => (
            <section key={name} aria-label={name}>
              <div className="nav-caption">{name}</div>
              {links.map((key) => {
                const label = pages.find((p) => p[0] === key)![1]
                return (
                  <a
                    href={'#' + key}
                    title={label}
                    aria-label={collapsed ? label : undefined}
                    key={key}
                    className={route.key === key ? 'active' : ''}
                    aria-current={route.key === key ? 'page' : undefined}
                    onClick={() => setMobile(false)}
                  >
                    <Icon name={key} size={17} />
                    <span>{label}</span>
                    {key === 'incidents' && !!incidents.length && <b> {incidents.length}</b>}
                  </a>
                )
              })}
            </section>
          ))}
        </nav>
        <a className="sidebar-bottom" href="#settings">
          <span className="workspace-icon">
            <Icon name="layers" />
          </span>
          <span>
            {guest ? 'Demo' : standalone ? 'Local' : 'Personal'} workspace
            <small>{brand.name}</small>
          </span>
          <Icon name="right" size={14} />
        </a>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div className="crumb">
            <button
              className="icon-button mobile-menu"
              aria-controls="side"
              aria-expanded={mobile}
              aria-label="Open navigation"
              onClick={() => setMobile(true)}
            >
              <Icon name="panel" size={18} />
            </button>
            <span className="crumb-root">
              <a href={'#' + (sections.find((g) => g[0] === section)?.[1] || 'overview')}>
                {section}
              </a>
            </span>
            <Icon name="right" size={13} />
            <strong>{current[1]}</strong>
          </div>
          <div className="top-actions">
            <button
              className="search-button control"
              aria-label="Search workspace ⌘ K · Global search and command palette"
              aria-keyshortcuts="Meta+k Control+k"
              onClick={() => {
                setQuery('')
                setDialog('search')
              }}
            >
              <Icon name="search" size={16} />
              <span>Search workspace</span>
              <kbd>⌘ K</kbd>
            </button>
            <label className="control environment">
              <Icon name="layers" size={15} />
              <select
                aria-label="Environment"
                value={env}
                onChange={(e) => switchEnv(e.target.value as Environment)}
              >
                <option value="demo">Simulation</option>
                {!guest && (
                  <>
                    <option value="local">{standalone ? "Local AI" : "Managed AI"}</option>
                    <option value="external">External telemetry</option>
                  </>
                )}
              </select>
              <Icon name="chevron" size={12} />
            </label>
            {person && (
              <Account
                person={person}
                onSave={setPerson}
                toggle={toggle}
                start={(action) => {
                  if (action === 'Explore simulation') switchEnv('demo', 'network')
                  if (action === 'Configure providers') switchEnv('external', 'integrations')
                  if (action === 'Create first workflow') {
                    switchEnv('demo', 'workflows')
                    setNotice('Choose a scenario and launch your first simulation.')
                  }
                }}
              />
            )}
            {guest && (
              <a href="/console#overview" className="link">
                {session ? 'Dashboard' : 'Sign in'}
              </a>
            )}
            {!show && theme}
            <span className="system-state">
              <Dot tone={error ? 'red' : connected ? 'green' : 'amber'} />
              {error ? 'Degraded' : connected ? 'Connected' : 'Reconnecting'}
            </span>
            <button
              className="icon-button notification"
              aria-label="Notifications"
              onClick={() => setDialog('notifications')}
            >
              <Icon name="bell" size={18} />
              {!!incidents.length && <i />}
            </button>
          </div>
        </header>
        <main data-page={route.key} id="content" key={env + route.key}>
          {legacy && (
            <div className="error" role="alert">
              Backend version mismatch. Stop the existing server and run sh scripts/start.sh to load
              compatible telemetry.
            </div>
          )}
          <div className="page-head">
            <div>
              <div className="page-context">
                {show && <Brand />}
                <span className="context-icon">
                  <Icon name={route.key === 'overview' ? 'pulse' : route.key} size={15} />
                </span>
                <span>
                  {local
                    ? 'MANAGED AI WORKFLOWS'
                    : env === 'demo'
                      ? 'SIMULATION ENVIRONMENT'
                      : 'EXTERNAL TELEMETRY'}
                </span>
              </div>
              <h1 tabIndex={-1}>{current[2]}</h1>
              <p>{current[3]}</p>
            </div>
            <div className="page-actions">
              {show && theme}
              {show ? (
                <button
                  className="control"
                  onClick={() => {
                    if (document.fullscreenElement) void document.exitFullscreen()
                    go('network')
                  }}
                >
                  Exit showcase
                </button>
              ) : (
                <button className="control" aria-label="Showcase" onClick={present}>
                  <Icon name="network" /> Showcase
                </button>
              )}
              <span className="live-label">
                <Dot tone={connected ? 'green' : 'amber'} />
                {connected ? 'Live' : 'Connecting'}
              </span>
              {!show &&
                !['settings', 'integrations', 'traces', 'incidents'].includes(route.key) && (
                  <Range value={minutes} onChange={setMinutes} />
                )}
              {local && (
                <button
                  className="primary"
                  disabled={busy || pending}
                  onClick={() => setDialog('create')}
                >
                  <Icon name="play" size={15} />
                  New workflow
                </button>
              )}
              {env === 'demo' && (
                <button
                  className="primary"
                  disabled={busy || pending}
                  onClick={() => void launch()}
                >
                  <Icon name="play" size={15} /> Launch Workflow
                </button>
              )}
            </div>
          </div>
          {local && (show || busy || ['workflows', 'network'].includes(route.key)) && (
            <div className="demo-strip">
              <div className="demo-info">
                <span className="demo-icon">
                  <Icon name="terminal" />
                </span>
                <div>
                  <strong>
                    {health?.models?.length ? health.models.length+' approved models' : health?.model || 'Ollama'} ·{' '}
                    {busy ? 'Executing' : health ? title(health.status) : 'Checking connection'}
                  </strong>
                  <small>
                    {health?.message ||
                      (health?.status === 'missing_model'
                        ? 'Install the configured model with ollama pull'
                        : health && health.status !== 'ready'
                          ? 'Check the local Ollama service on port 11434'
                          : 'Select an approved model when launching a workflow. Cloud calls may incur charges.')}
                  </small>
                </div>
              </div>
              {!active && show && (
                <button
                  className="control guide"
                  disabled={pending || !(health?.local_ready??health?.status === 'ready')}
                  onClick={() =>
                    void create(guidedTask, crypto.randomUUID(), {
                      agent: 'coding',
                      kind: 'execution',
                    })
                  }
                >
                  <Icon name="bolt" />
                  Guided demo · fail Coding
                </button>
              )}
              {active && (
                <div className="demo-actions">
                  <button
                    className="control"
                    disabled={pending}
                    onClick={() =>
                      void action(
                        '/local/' + active + '/inject',
                        'Injected failure queued after generation',
                      )
                    }
                  >
                    Inject failure
                  </button>
                  <button
                    className="control danger"
                    disabled={pending}
                    onClick={() =>
                      void action('/local/' + active + '/cancel', 'Cancellation requested')
                    }
                  >
                    Cancel run
                  </button>
                </div>
              )}
            </div>
          )}
          {env === 'demo' && (show || busy || ['workflows', 'network'].includes(route.key)) && (
            <div className="demo-strip">
              <div className="demo-info">
                <span className="demo-icon">
                  <Icon name="bolt" size={16} />
                </span>
                <div>
                  <strong>{show ? 'Guided demo' : 'Demo controls'}</strong>
                  <small>
                    {show
                      ? 'Watch Coding fail, then retry without rerunning earlier steps.'
                      : 'Simulated agents · real telemetry'}
                  </small>
                </div>
              </div>
              <div className="demo-actions">
                {show && (
                  <button
                    className="control guide"
                    disabled={pending || busy}
                    onClick={() => {
                      setScenario('failure')
                      void launch('failure')
                    }}
                  >
                    Guided simulation · fail Coding
                  </button>
                )}
                <label className="control">
                  <select
                    aria-label="Demo scenario"
                    value={scenario}
                    onChange={(e) => setScenario(e.target.value)}
                  >
                    <option value="success">Successful workflow</option>
                    <option value="failure">Agent failure and recovery</option>
                    <option value="expensive">High cost and latency</option>
                  </select>
                  <Icon name="chevron" size={13} />
                </label>
                <button
                  className="control danger"
                  disabled={!busy || pending}
                  onClick={() => void action('/demo/inject', 'Failure queued for the active agent')}
                >
                  <Icon name="bolt" size={14} /> Inject Failure
                </button>
                <button
                  className="icon-button"
                  aria-label="Reset demo"
                  title="Reset demo"
                  onClick={() => setDialog('reset')}
                >
                  <Icon name="refresh" size={16} />
                </button>
              </div>
            </div>
          )}
          {data && route.key === 'agents' && <AgentList data={data} />}
          {data && route.key === 'workflows' && (
            <Workflows
              data={data}
              inspect={(id) => {
                setTopologyId(id)
                go('network')
              }}
            />
          )}
          {route.key === 'integrations' &&
            (guest ? (
              <section className="directory panel">
                <div>
                  <Icon name="integrations" size={26} />
                  <h2>Provider directory</h2>
                  <p>
                    Simulation runs without model calls. Sign in to check configuration and
                    permissions. Real provider usage may incur charges.
                  </p>
                  <a className="link" href="/console#integrations">
                    Sign in for provider integrations →
                  </a>
                </div>
                {providers.map((name, i) => (
                  <div key={name}>
                    <ProviderMark name={name} />
                    <strong>{name}</strong>
                    <small>
                      {i === 5 ? 'Local inference' : i === 0 ? 'Codex CLI' : 'Cloud API'}
                    </small>
                  </div>
                ))}
                <a href="/docs">
                  <Icon name="terminal" />
                  Python SDK · API reference <Icon name="arrow" />
                </a>
              </section>
            ) : (
              <Integrations preferred={person?.provider} />
            ))}
          {error && (
            <div className="error" role="alert">
              <strong>Couldn’t refresh telemetry.</strong> {error}{' '}
              <button className="link" onClick={reload}>
                Retry
              </button>
            </div>
          )}
          {!data && !error && (
            <Panel title="Connecting to telemetry">
              <div role="status" className="skeleton">
                <Empty>Loading workspace…</Empty>
              </div>
            </Panel>
          )}
          {!!data?.inference?.legacy && ['overview', 'analytics'].includes(route.key) && (
            <p className="amber">
              {data.inference.legacy} historical runs hit the output limit. Success rates reflect
              recorded execution status only.
            </p>
          )}
          {data && route.key === 'overview' && (
            <Overview
              launch={() => (local ? setDialog('create') : void launch())}
              minutes={minutes}
              revision={revision}
              data={data}
              open={open}
              go={go}
              live={connected}
            />
          )}
          {data && route.key === 'network' && (
            <div className="network-page">
              {show ? (
                <Stage
                  trace={networkTrace.data}
                  data={data}
                  retry={() => void retry(selectedWorkflow?.id)}
                  disabled={pending || busy || !!historicalLimit}
                />
              ) : (
                networkTrace.data && (
                  <Run
                    key={'run-' + graphId}
                    trace={networkTrace.data}
                    data={data}
                    demo={env !== 'external'}
                    retry={() => void retry(selectedWorkflow?.id)}
                    disabled={pending || busy || !!historicalLimit}
                  />
                )
              )}
              {graphId && !networkTrace.data && !networkTrace.error && (
                <div className="muted" role="status">
                  Loading selected workflow…
                </div>
              )}
              {!show && selectedWorkflow && (
                <div className="run-bar">
                  <div>
                    <select
                      className="control"
                      aria-label="Network workflow"
                      value={graphId}
                      onChange={(e) => setTopologyId(e.target.value)}
                      disabled={busy}
                    >
                      {!data.workflows.some((w) => w.trace_id === graphId) && (
                        <option value={graphId}>{graphId}</option>
                      )}
                      {data.workflows.map((w) => (
                        <option key={w.id} value={w.trace_id}>
                          {w.label} · {w.trace_id}
                          {w.incomplete ? ' · Incomplete' : ''}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="actions">
                    <button
                      className="control"
                      onClick={() =>
                        open(networkTrace.data!.spans[0]?.trace_id || selectedWorkflow.id)
                      }
                    >
                      Open trace <Icon name="arrow" size={14} />
                    </button>
                    {selectedWorkflow.status === 'failed' && (
                      <button
                        className="control danger"
                        onClick={() =>
                          diagnose(networkTrace.data!.spans[0]?.trace_id || selectedWorkflow.id)
                        }
                      >
                        Diagnose failure
                      </button>
                    )}
                  </div>
                </div>
              )}
              {networkTrace.error && (
                <div className="error" role="alert">
                  {networkTrace.error}
                </div>
              )}
              <Network
                presenting={show}
                terminal={!!selectedWorkflow && selectedWorkflow.status !== 'running'}
                local={local}
                preview={preview?.trace_id === graphId ? preview : undefined}
                key={'canvas-' + graphId}
                demo={env !== 'external'}
                agents={graphAgents}
                spans={networkTrace.data?.spans}
                events={networkTrace.data?.events.slice().reverse()}
              />
              {networkTrace.data && (
                <div className="timeline panel" role="group" aria-label="Execution timeline">
                  {networkTrace.data.spans.map((s) => (
                    <a
                      key={s.span_id}
                      href={'#traces/' + encodeURIComponent(s.trace_id)}
                      className={s.status}
                    >
                      <b>{title(s.agent_id)}</b>
                      <span>
                        {['length', 'max_tokens', 'limit'].includes(s.inference?.stop_reason || '')
                          ? 'Incomplete'
                          : s.end_at
                            ? elapsed(s.duration_ms)
                            : 'Running'}
                      </span>
                    </a>
                  ))}
                  {show && (
                    <a className="link" href={'#traces/' + graphId}>
                      Open evidence ↗
                    </a>
                  )}
                  <TraceExport trace={networkTrace.data} />
                </div>
              )}
              {selectedWorkflow?.retry_of && (
                <Recovery
                  key={'comparison-' + graphId}
                  id={graphId}
                  env={env}
                  revision={revision}
                  minutes={minutes}
                />
              )}
              {local && networkTrace.data && <Result trace={networkTrace.data} preview={preview} />}
              {show && (
                <details className="panel cluster" key={'history-' + graphId}>
                  <summary>Workflow history · {data.workflows.length} in range</summary>
                  {data.workflows.map((w) => (
                    <button
                      key={w.id}
                      className="list-row full-button"
                      disabled={busy}
                      onClick={() => {
                        viewHistory(w.trace_id)
                        window.scrollTo(0, 0)
                      }}
                    >
                      <span className="list-main">
                        {w.label} · {w.trace_id}
                      </span>
                      <Badge
                        status={w.status === 'success' && w.incomplete ? 'Incomplete' : w.status}
                      />
                    </button>
                  ))}
                </details>
              )}
              {!!networkTrace.data?.events.length && !show && (
                <Panel
                  title="Workflow activity"
                  sub="Latest recorded handoffs and execution events"
                >
                  <div className="list">
                    {networkTrace.data.events
                      .slice(-8)
                      .reverse()
                      .map((e) => (
                        <div className="list-row" key={e.event_id}>
                          <Icon name={e.status === 'failed' ? 'incidents' : 'pulse'} size={16} />
                          <span className="list-main">
                            {title(e.agent_id)} · {title(e.event_type)}
                            {typeof e.metadata.output === 'string' && e.event_type === 'workflow'
                              ? ' · ' + e.metadata.output
                              : ''}
                          </span>
                          <Badge status={e.status} />
                        </div>
                      ))}
                  </div>
                </Panel>
              )}
            </div>
          )}
          {route.key === 'traces' && (
            <Traces
              key={env}
              id={route.id}
              env={env}
              revision={revision}
              open={open}
              replay={() => go('replay', route.id)}
              retry={() => void retry()}
              ask={() => diagnose(route.id)}
            />
          )}
          {route.key === 'recovery' && (
            <Recovery
              id={route.id || undefined}
              key={env + minutes + route.id}
              env={env}
              minutes={minutes}
              revision={revision}
            />
          )}
          {data && route.key === 'analytics' && <Analytics data={data} />}
          {data &&
            route.key === 'incidents' &&
            (route.id && !related.data ? (
              <Empty>{related.error || 'Loading incidents…'}</Empty>
            ) : (
              <Incidents
                key={env + route.id}
                target={route.id}
                retry={env !== 'external' ? (id) => void retry(id) : undefined}
                agents={data.agents}
                incidents={related.data?.incidents || data.incidents}
                open={open}
                update={async (id, status) => {
                  await action(
                    '/incidents/' + encodeURIComponent(id),
                    'Incident ' + status,
                    { status },
                    'PATCH',
                  )
                }}
                ask={diagnose}
              />
            ))}
          {data && route.key === 'replay' && (
            <Replay
              key={env}
              id={route.id}
              env={env}
              revision={revision}
              data={data}
              pick={(id) => go('replay', id)}
            />
          )}
          {route.key === 'copilot' && (
            <Copilot
              workflows={data?.workflows || []}
              key={env + route.id + minutes}
              env={env}
              minutes={minutes}
              traceId={route.id}
              diagnostic={diagnostic}
            />
          )}

          {route.key === 'settings' && (
            <Panel title="Workspace settings" sub={brand.name}>
              <div className="preferences">
                <strong>Appearance</strong>
                <button className="control" onClick={toggle}>
                  <Icon name={dark ? 'sun' : 'moon'} />
                  Switch to {dark ? 'light' : 'dark'} mode
                </button>
                <span>Search or switch pages</span>
                <kbd>⌘ / Ctrl + K</kbd>
                {person && (
                  <>
                    <span>Profile, provider and password</span>
                    <button
                      className="link"
                      onClick={() => document.getElementById('profile-menu-trigger')?.click()}
                    >
                      Open account
                    </button>
                  </>
                )}
              </div>
              <div className="detail-body">
                <dl>
                  <dt>Console</dt>
                  <dd>
                    {brand.name} ·{' '}
                    {legacy
                      ? 'Restart required'
                      : guest
                        ? 'Guest simulation'
                        : standalone
                          ? 'Local workspace'
                          : 'Private workspace'}
                  </dd>
                  <dt>Telemetry</dt>
                  <dd>
                    {connected ? 'Streaming via WebSocket' : 'Reconnecting · polling available'}
                  </dd>
                  <dt>Ingestion endpoint</dt>
                  <dd>
                    <code>{location.origin}/api/telemetry</code>
                  </dd>
                  <dt>Live stream</dt>
                  <dd>
                    <code>/ws</code>
                  </dd>
                  <dt>Storage</dt>
                  <dd>{standalone || env === 'demo' ? 'SQLite' : 'Supabase PostgreSQL'}</dd>
                  <dt>Cost model</dt>
                  <dd>
                    {local
                      ? 'Local calls exclude operating costs; cloud charges are unpriced'
                      : 'Estimated USD · provider billing unavailable'}
                  </dd>
                  <dt>API reference</dt>
                  <dd>
                    <a className="text-button" href="/docs">
                      Open API documentation
                    </a>
                  </dd>
                </dl>
                {env === 'demo' && (
                  <button className="control danger" onClick={() => setDialog('reset')}>
                    Reset demo data
                  </button>
                )}
              </div>
            </Panel>
          )}
        </main>
      </div>
      {notice && (
        <div
          className={'toast ' + (actionFailed ? 'alert-toast' : '')}
          role={actionFailed ? 'alert' : 'status'}
        >
          <Icon name={actionFailed ? 'incidents' : 'check'} size={17} />
          {notice}
          <button
            aria-label="Dismiss message"
            className="icon-button small"
            onClick={() => setNotice('')}
          >
            <Icon name="close" size={14} />
          </button>
        </div>
      )}
      <dialog
        ref={modal}
        onClose={() => setDialog(null)}
        onClick={(e) => {
          if (e.target === e.currentTarget) setDialog(null)
        }}
        aria-label={
          dialog === 'create'
            ? 'New workflow'
            : dialog === 'search'
              ? 'Command palette'
              : dialog === 'notifications'
                ? 'Notifications'
                : 'Reset demo'
        }
      >
        <div className="dialog-content">
          {dialog === 'create' && (
            <Composer
              health={health}
              pending={pending}
              close={() => setDialog(null)}
              submit={create}
            />
          )}
          {dialog === 'search' && (
            <>
              <div className="dialog-search">
                <Icon name="search" />
                <input
                  autoFocus
                  aria-label="Search pages and traces"
                  placeholder="Search pages and traces…"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
                <button
                  className="icon-button"
                  aria-label="Close search"
                  onClick={() => setDialog(null)}
                >
                  <Icon name="close" size={16} />
                </button>
              </div>
              <div className="dialog-list">
                {!pageHits.length && !runHits.length && (
                  <div role="status">
                    <Empty>No matches. Try a page name or part of a trace ID.</Empty>
                  </div>
                )}
                {pageHits.map(([key, label]) => (
                  <button className="list-row full-button" key={key} onClick={() => go(key)}>
                    <Icon name={key} size={16} />
                    <span className="list-main">{label}</span>
                    <Icon name="arrow" size={14} />
                  </button>
                ))}
                {runHits.map((w) => (
                  <button
                    className="list-row full-button"
                    key={w.id}
                    onClick={() => open(w.trace_id)}
                  >
                    <Icon name="traces" size={16} />
                    <span className="list-main">
                      {w.label} · {w.trace_id}
                    </span>
                  </button>
                ))}
              </div>
            </>
          )}
          {dialog === 'notifications' && (
            <>
              <div className="dialog-title">
                <h2>Notifications</h2>
                <Badge status={critical ? 'critical' : incidents.length ? 'warning' : 'success'} />
                <button
                  className="icon-button"
                  aria-label="Close notifications"
                  onClick={() => setDialog(null)}
                >
                  <Icon name="close" size={16} />
                </button>
              </div>
              <div className="dialog-list">
                {incidents.length ? (
                  incidents.slice(0, 12).map((i) => (
                    <button
                      key={i.id}
                      className="list-row full-button"
                      onClick={() => open(i.trace_id)}
                    >
                      <Icon name="incidents" size={16} />
                      <span className="list-main">
                        {title(i.agent_id)} · {i.message}
                      </span>
                    </button>
                  ))
                ) : (
                  <Empty>No unread incident alerts.</Empty>
                )}
              </div>
            </>
          )}
          {dialog === 'reset' && (
            <div className="reset-dialog">
              <h2>Reset demo data?</h2>
              <p>Simulated runs and incidents will be replaced with the original demo history.</p>
              <div className="actions">
                <button className="control" onClick={() => setDialog(null)}>
                  Cancel
                </button>
                <button
                  className="primary"
                  disabled={pending}
                  onClick={async () => {
                    const result = await action('/demo/reset', 'Demo reset')
                    if (result) go('overview')
                  }}
                >
                  Reset demo
                </button>
              </div>
            </div>
          )}
        </div>
      </dialog>
    </div>
  )
}
