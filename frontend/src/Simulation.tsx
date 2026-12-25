import { memo, useState, useEffect, useRef } from 'react'
import {
  Workflow,
  ScanSearch,
  ListTree,
  Code2,
  ShieldCheck,
  FileText,
  RotateCcw,
  Play,
  Pause,
  Check,
  AlertTriangle,
  ArrowRight,
  RefreshCw,
  Timer,
} from 'lucide-react'
const position = [
  [87, 224],
  [243, 140],
  [399, 56],
  [563, 166],
  [407, 250],
  [251, 334],
]
const routes = position
  .slice(1)
  .map(([x, y], i) => 'M' + position[i].join(' ') + ' L' + x + ' ' + y)
const Hardware = memo(function Hardware() {
  return (
    <svg aria-hidden="true" width="0" height="0" style={{ position: 'absolute' }}>
      <defs>
        <linearGradient id="graphite" x2="1" y2="0.85">
          <stop stopColor="#585b56" />
          <stop offset=".48" stopColor="#313530" />
          <stop offset="1" stopColor="#171b18" />
        </linearGradient>
        <linearGradient id="edge">
          <stop stopColor="#464945" />
          <stop offset=".05" stopColor="#272926" />
          <stop offset=".46" stopColor="#393c38" />
          <stop offset=".51" stopColor="#161a17" />
          <stop offset="1" stopColor="#242621" />
        </linearGradient>
        <linearGradient id="alloy">
          <stop stopColor="#d1ccc1" />
          <stop offset=".1" stopColor="#878982" />
          <stop offset=".48" stopColor="#f4f3ee" />
          <stop offset=".50" stopColor="#fbfaf1" />
          <stop offset=".53" stopColor="#777a73" />
          <stop offset=".72" stopColor="#b4b5aa" />
          <stop offset=".88" stopColor="#cbc9be" />
          <stop offset="1" stopColor="#8d9089" />
        </linearGradient>
        <path
          id="face"
          d="M9 34L61 6Q70 1 79 6L131 34Q140 39 131 44L79 72Q70 77 61 72L9 44Q0 39 9 34Z"
        />
        <path id="base" d="M4.5 39V50Q4.5 53 9 56L61 84Q70 89 79 84L131 56Q135.5 53 135.5 50V39Z" />
        <g id="module">
          <use href="#base" y="9" fill="url(#edge)" />
          <use href="#base" y="6" fill="url(#alloy)" />
          <use
            href="#base"
            y="4.5"
            fill="url(#alloy)"
            stroke="#171b18"
            strokeOpacity=".35"
            strokeWidth=".6"
          />
          <use href="#base" y="3" fill="#111511" />
          <use href="#base" fill="url(#edge)" />
          <use href="#face" fill="url(#graphite)" stroke="url(#alloy)" strokeWidth="1.2" />
          <use
            href="#face"
            transform="translate(7 4) scale(.9)"
            fill="none"
            stroke="#ffffff"
            strokeOpacity=".18"
          />
          <path d="M18 52l14 7.5" stroke="currentColor" strokeWidth="3.5" strokeLinecap="round" />
          {Array.from({ length: 9 }, (_, i) => (
            <path
              key={i}
              d={`M${91 + i * 4} ${68 - i * 2.15}v5`}
              stroke="#070b08"
              strokeWidth="1.5"
            />
          ))}
        </g>
      </defs>
    </svg>
  )
})
const agents = [
  ['Router', Workflow, 'Set the release checklist as the objective.', 180],
  ['Research', ScanSearch, 'Gather the repository requirements.', 640],
  ['Planning', ListTree, 'Arrange the checks in dependency order.', 380],
  ['Coding', Code2, 'Generate a validation script.', 1220],
  ['Verification', ShieldCheck, 'Check the script against the plan.', 510],
  ['Report', FileText, 'Publish the release summary.', 290],
] as const
const delays = [800, 850, 950, 1100, 4800, 1550, 1050, 850, 5000]
export function Simulation({ compact = false }: { compact?: boolean }) {
  const box = useRef<HTMLElement>(null)
  const [inView, watch] = useState(false)
  useEffect(() => {
    const observer = new IntersectionObserver(([entry]) => watch(entry.isIntersecting))
    if (box.current) observer.observe(box.current)
    return () => observer.disconnect()
  }, [])
  const [step, set] = useState(() =>
    matchMedia('(prefers-reduced-motion: reduce)').matches ? 4 : 0,
  )
  const [play, toggle] = useState(() => !matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [dismissed, dismiss] = useState(false)
  useEffect(() => {
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') dismiss(true)
    }
    window.addEventListener('keydown', escape)
    const reduce = matchMedia('(prefers-reduced-motion: reduce)')
    const stop = () => {
      if (reduce.matches) toggle(false)
    }
    reduce.addEventListener('change', stop)
    return () => {
      window.removeEventListener('keydown', escape)
      reduce.removeEventListener('change', stop)
    }
  }, [])
  const [pick, inspect] = useState<number>()
  const [visible, show] = useState(!document.hidden)
  useEffect(() => {
    const update = () => show(!document.hidden)
    document.addEventListener('visibilitychange', update)
    return () => document.removeEventListener('visibilitychange', update)
  }, [])
  useEffect(() => {
    if (!play || !visible || !inView || step === 4) return
    const timer = setTimeout(() => (step === 8 ? toggle(false) : set(step + 1)), delays[step])
    return () => clearTimeout(timer)
  }, [step, play, visible, inView])
  const failed = step === 4,
    done = step === 8
  const active = step < 4 ? step : Math.max(3, step - 2)
  const state = (i: number) =>
    failed && i === 3
      ? 'Failed'
      : step > 4 && i < 3
        ? 'Reused'
        : i < active
          ? 'Complete'
          : i === active
            ? step === 5
              ? 'Retrying'
              : 'Running'
            : failed
              ? 'Blocked'
              : 'Queued'
  function jump(next: number) {
    inspect(undefined)
    set(next)
    toggle(true)
  }
  const detail = pick ?? Math.min(active, 5)
  return (
    <section
      ref={box}
      data-muted={dismissed}
      data-phase={failed ? 'failed' : done ? 'done' : step > 4 ? 'recovery' : 'running'}
      className={'sim' + (compact ? ' compact-sim' : '')}
      aria-label="Interactive execution simulation"
    >
      <div className="sim-head">
        <Workflow size={17} />
        <strong>Release pipeline</strong>
        <span className="sim-tag">Demo</span>
        <button
          type="button"
          aria-label={play && !failed ? 'Pause simulation' : 'Play simulation'}
          title={play && !failed ? 'Pause' : 'Play'}
          onClick={() => {
            inspect(undefined)
            if (step === 4 || (step === 8 && !play)) jump(0)
            else toggle(!play)
          }}
        >
          {play && !failed ? <Pause /> : <Play />}
        </button>
        <button
          type="button"
          aria-label="Restart simulation"
          title="Restart"
          onClick={() => jump(0)}
        >
          <RotateCcw />
        </button>
      </div>
      <div className="sim-map">
        <Hardware />
        <svg className="routes" viewBox="0 0 650 445" aria-hidden="true">
          <g fill="none" stroke="currentColor" strokeWidth=".8" opacity=".55">
            <path d="M-20 166L87 224 M399 56L525 -12 M563 166L692 96 M251 334L50 445 M251 334L490 464 M407 250L680 397 M243 140L-40 -12" />
            <path
              strokeDasharray="2 5"
              d="M-10 445L690 67 M0 10L664 368M87 224L345 364M175 0L650 257"
            />
          </g>
          {routes.map((d, i) => (
            <g
              key={d}
              className={
                i >= active
                  ? failed
                    ? 'blocked'
                    : 'waiting'
                  : step > 4 && i < 2
                    ? 'reused'
                    : 'live'
              }
            >
              <path className="route-line" stroke="currentColor" strokeWidth="2" d={d} />
              <path
                transform={`translate(${(position[i][0] + position[i + 1][0]) / 2} ${(position[i][1] + position[i + 1][1]) / 2}) rotate(${i < 2 ? -28 : i === 2 ? 34 : 152})`}
                d="M-4 -4L3 0L-4 4"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.5"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              {play && visible && inView && !failed && !done && i === active - 1 && (
                <path
                  className="pulse-line"
                  pathLength="100"
                  strokeDasharray="6 94"
                  stroke="var(--accent2)"
                  strokeLinecap="round"
                  strokeWidth="6"
                  d={d}
                />
              )}
            </g>
          ))}
        </svg>
        {agents.map(([name, Symbol, description, ms], i) => {
          const s = state(i)
          return (
            <div
              className="station"
              key={name}
              style={{ left: position[i][0] / 6.5 + '%', top: position[i][1] / 4.45 + '%' }}
            >
              <button
                type="button"
                data-state={s}
                aria-pressed={pick === i}
                onMouseEnter={() => dismiss(false)}
                onFocus={() => dismiss(false)}
                aria-describedby={'step-tip-' + i}

                onClick={() => {
                  toggle(false)
                  inspect(pick === i ? undefined : i)
                }}
              >
                <svg viewBox="0 0 140 100" className="chip" aria-hidden="true">
                  <use href="#module" />
                  <g transform="matrix(1.12 .6 -1.12 .6 70 24)">
                    <Symbol size={24} color="#fffdf4" strokeWidth={1.7} />
                  </g>
                </svg>
                <span>{name}</span>

                <small>
                  {s === 'Complete' ? (
                    <Check />
                  ) : s === 'Failed' ? (
                    <AlertTriangle />
                  ) : s === 'Reused' ? (
                    <RefreshCw />
                  ) : (
                    <Timer />
                  )}
                  {s === 'Complete' ? ms + ' ms' : s}
                </small>
              </button>
              <b id={'step-tip-' + i} role="tooltip">
                {s === 'Blocked'
                  ? 'Waiting for Coding to recover.'
                  : s === 'Failed'
                    ? 'Timeout at 1,220 ms. Retry this step.'
                    : s === 'Reused'
                      ? 'Output kept from the first attempt.'
                      : s === 'Complete'
                        ? 'Complete. ' + description
                        : description}
              </b>
            </div>
          )
        })}
      </div>
      <div
        className="sim-progress"
        role="progressbar"
        aria-label="Execution progress"
        aria-valuenow={Math.min(active, 6)}
        aria-valuetext={
          failed
            ? 'Three completed, coding failed'
            : done
              ? 'Run complete'
              : active + ' of six complete'
        }
        aria-valuemin={0}
        aria-valuemax={6}
      >
        {agents.map(([name], i) => (
          <i key={name} data-state={state(i)} />
        ))}
      </div>
      <div className="sim-foot">
        <div aria-live={play && !failed && !done ? 'off' : 'polite'}>
          <strong>
            {pick !== undefined
              ? agents[pick][0] + ' · ' + state(pick)
              : failed
                ? 'Coding timed out'
                : done
                  ? 'Recovered · 3 results reused'
                  : step > 4
                    ? 'Selective retry · 3 results reused'
                    : agents[detail][0] + ' running'}
          </strong>
          <p>
            {pick !== undefined
              ? agents[pick][2] +
                (pick < active || state(pick) === 'Failed' ? ' · ' + agents[pick][3] + ' ms' : '')
              : failed
                ? '2 steps blocked · 3 results safe to reuse.'
                : done
                  ? 'Verification passed. The report is ready.'
                  : agents[detail][2]}
          </p>
        </div>
        <button type="button" onClick={() => jump(failed ? 5 : done ? 0 : 4)}>
          {failed ? 'Retry from Coding' : done ? 'Run again' : 'Show failure'}
          <ArrowRight size={15} />
        </button>
      </div>
    </section>
  )
}
