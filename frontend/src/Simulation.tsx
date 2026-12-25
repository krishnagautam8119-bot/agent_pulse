import { useState, useEffect, useRef } from 'react'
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
  ChevronRight,
  Timer,
} from 'lucide-react'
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
  const [step, set] = useState(4)
  const [play, toggle] = useState(() => !matchMedia('(prefers-reduced-motion: reduce)').matches)
  const [pick, inspect] = useState<number>()
  const [visible, show] = useState(!document.hidden)
  useEffect(() => {
    const update = () => show(!document.hidden)
    document.addEventListener('visibilitychange', update)
    return () => document.removeEventListener('visibilitychange', update)
  }, [])
  useEffect(() => {
    if (!play || !visible || !inView) return
    const timer = setTimeout(() => set((step + 1) % delays.length), delays[step])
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
      className={'sim' + (compact ? ' compact-sim' : '')}
      aria-label="Interactive execution simulation"
    >
      <div className="sim-head">
        <Workflow size={17} />
        <strong>Release pipeline</strong>
        <span className="sim-tag">Simulation</span>
        <button
          type="button"
          aria-label={play ? 'Pause simulation' : 'Play simulation'}
          title={play ? 'Pause' : 'Play'}
          onClick={() => {
            inspect(undefined)
            toggle(!play)
          }}
        >
          {play ? <Pause /> : <Play />}
        </button>
        <button type="button" aria-label="Restart simulation" title="Restart" onClick={() => jump(0)}>
          <RotateCcw />
        </button>
      </div>
      <div className="sim-map">
        {agents.map(([name, Symbol, , ms], i) => {
          const s = state(i)
          return (
            <button
              type="button"
              key={name}
              data-state={s}
              aria-pressed={pick === i}
              onClick={() => {
                toggle(false)
                inspect(pick === i ? undefined : i)
              }}
            >
              <span>
                <Symbol size={18} />
                {name}
              </span>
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
              {i < 5 && (
                <i>
                  <ChevronRight size={14} />
                </i>
              )}
            </button>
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
        <div aria-live={play ? 'off' : 'polite'}>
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
              ? agents[pick][2]
              : failed
                ? 'The model exceeded its time limit. The first three results are safe to reuse.'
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
