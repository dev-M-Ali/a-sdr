import {
  Component,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type ReactNode,
} from 'react'
import type { Handoff, PlanStep, ToolCall } from '../chat/events'
import styles from './GraphPanel.module.css'
import { Arrow, MetalDefs, type ArrowVariant, type MetalIds } from './graph/Arrow'
import {
  CENTER,
  HUB,
  ORCHESTRATOR_CHIPS,
  RING_RADIUS,
  SLOTS,
  STAGE,
  STEM,
  TIMERS,
  arrowPair,
  spoke,
  type Box,
  type ChipRow,
  type Label,
} from './graph/graphGeometry'
import {
  graphModel,
  nowLine,
  type AgentView,
  type Chip,
  type NodeState,
} from './graph/graphModel'

interface Props {
  running: boolean
  writing: boolean
  plan: PlanStep[]
  tools: ToolCall[]
  handoffs: Handoff[]
}

const STATE_TEXT: Record<NodeState, string> = {
  idle: 'ready',
  working: 'working',
  ok: 'done',
  needs_input: 'needs input',
  failed: "couldn't finish",
}
const ZOOM = { min: 0.6, max: 1.6, step: 0.1, fitMax: 1.2 }
const FLOOR_PADDING = 30 // matches .scroller padding (room for the working glow)
const POPOVER_WIDTH = 248

const clamp = (n: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, n))
const place = ({ x, y, w, h }: Box): CSSProperties => ({ left: x, top: y, width: w, height: h })
const cx = (...names: (string | false | undefined)[]) => names.filter(Boolean).join(' ')

interface Open {
  key: string
  /** The run the popover was opened in (its first call), so a new run never shows it again. */
  run: string | undefined
  left: number
  width: number
  top?: number
  bottom?: number
}

/** The stage's zoom: fitted to the floor's width until the visitor zooms, then theirs. */
function useZoom(onChange: () => void) {
  const scroller = useRef<HTMLDivElement>(null)
  const changed = useRef(onChange)
  useLayoutEffect(() => {
    changed.current = onChange
  })
  const [fit, setFit] = useState(1)
  const [chosen, setChosen] = useState<number | null>(null)
  const fitRef = useRef(1)
  const chosenRef = useRef<number | null>(null)
  useLayoutEffect(() => {
    const el = scroller.current
    if (!el || typeof ResizeObserver === 'undefined') return // jsdom: stays at 1
    const measure = () => {
      // Floored, a pixel spare: the fitted stage never adds a scrollbar of its own.
      const inner = Math.floor(el.clientWidth - 2 * FLOOR_PADDING) - 1
      if (inner <= 0) return
      const next = clamp(inner / STAGE.width, ZOOM.min, ZOOM.fitMax)
      if (Math.abs(next - fitRef.current) < 0.005) return
      fitRef.current = next
      setFit(next)
      if (chosenRef.current === null) changed.current() // the visible zoom changed
    }
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])
  const zoom = chosen ?? fit
  const choose = (value: number | null) => {
    chosenRef.current = value
    setChosen(value)
    onChange()
  }
  const step = (dir: 1 | -1) =>
    choose(clamp(Math.round((zoom + dir * ZOOM.step) * 10) / 10, ZOOM.min, ZOOM.max))
  const fitNow = () => choose(null)
  return { scroller, zoom, fitted: chosen === null, step, fitNow }
}

/**
 * The orchestration graph (ui.md, "Layout"; D-018, D-025): a fixed star with the orchestrator in
 * the centre and each built agent in its own slot, joined only to the orchestrator by a job arrow
 * out and a result arrow back. Each agent's tools sit under it as chips with counters; a chip's
 * chevron opens its calls. Nodes are not clickable, and the UI never names a model (D-032).
 */
function GraphView(props: Props) {
  const model = graphModel(props)
  const [open, setOpen] = useState<Open | null>(null)
  // A popover is placed for one zoom; any new zoom closes it.
  const { scroller, zoom, fitted, step, fitNow } = useZoom(() => setOpen(null))
  const canvas = useRef<HTMLDivElement>(null)
  const popover = useRef<HTMLDivElement>(null)
  const chipButtons = useRef(new Map<string, HTMLButtonElement>())
  const uid = useId()
  const ids: MetalIds = { tube: `${uid}-tube`, head: `${uid}-head`, ball: `${uid}-ball` }

  // Escape (focus back on the chip) or a click elsewhere closes the open popover.
  useEffect(() => {
    if (!open) return
    const chip = chipButtons.current.get(open.key)
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return
      const focus = document.activeElement
      const ours = !focus || focus === document.body || chip?.contains(focus) || popover.current?.contains(focus)
      setOpen(null)
      if (ours) chip?.focus()
    }
    const onDown = (e: PointerEvent) => {
      const target = e.target as Node
      if (!popover.current?.contains(target) && !chip?.contains(target)) setOpen(null)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onDown)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onDown)
    }
  }, [open])

  const toggle = (key: string, up: boolean) => {
    if (open?.key === key) return setOpen(null)
    const button = chipButtons.current.get(key)
    const frame = canvas.current
    if (!button || !frame) return
    const b = button.getBoundingClientRect()
    const c = frame.getBoundingClientRect()
    const width = Math.min(POPOVER_WIDTH, c.width - 8)
    const left = clamp(b.left - c.left, 4, Math.max(4, c.width - width - 4))
    const base = { key, run: props.tools[0]?.callId, left, width }
    setOpen(up ? { ...base, bottom: c.bottom - b.top + 4 } : { ...base, top: b.bottom - c.top + 4 })
  }

  const chipList = (owner: string, name: string, chips: Chip[], rows: ChipRow[]) => {
    if (chips.length === 0) return null
    // The first row takes the first tool, a second row the rest (the top slot's split, as in F).
    const split = rows.length > 1 ? [chips.slice(0, 1), chips.slice(1)] : [chips]
    return (
      <div role="list" aria-label={`${name} tool calls`}>
        {split.map((group, i) => (
          <div key={i} className={cx(styles.chipRow, styles[rows[i].align])} style={place(rows[i])}>
            {group.map((chip) => {
              const key = `${owner}:${chip.tool}`
              const label = (
                <>
                  {chip.tool} <span className={styles.count}>×{chip.count}</span>
                </>
              )
              if (chip.count === 0) {
                return (
                  <div key={key} role="listitem" className={cx(styles.chip, styles.unused)}>
                    {label}
                  </div>
                )
              }
              const isOpen = shown?.key === key
              return (
                <div key={key} role="listitem">
                  <button
                    type="button"
                    ref={(el) => {
                      if (el) chipButtons.current.set(key, el)
                      else chipButtons.current.delete(key)
                    }}
                    className={cx(styles.chip, chip.running && styles.running, isOpen && styles.open)}
                    aria-label={`${chip.tool}, ${chip.count} ${chip.count === 1 ? 'call' : 'calls'}`}
                    aria-expanded={isOpen}
                    aria-controls={isOpen ? `${uid}-pop` : undefined}
                    onClick={() => toggle(key, Boolean(rows[i].up))}
                  >
                    {label}
                    {chip.failed && (
                      <span className={styles.failDot}>
                        <span className={styles.srOnly}> (a call failed)</span>
                      </span>
                    )}
                    <svg className={styles.chevron} viewBox="0 0 10 6" aria-hidden="true">
                      <path d="M1 1l4 4 4-4" />
                    </svg>
                  </button>
                </div>
              )
            })}
          </div>
        ))}
      </div>
    )
  }

  const label = (box: Label, tag: string, text: string, extra?: string) => (
    <p className={cx(styles.label, styles[box.align], extra)} style={place(box)}>
      <span className={styles.tag}>{tag}</span> {text}
    </p>
  )

  const agent = (node: AgentView) => {
    const slot = SLOTS[node.def.slot]
    const status = STATE_TEXT[node.state] + (node.jobs > 1 ? ` · ${node.jobs} jobs` : '')
    const warn = node.state === 'needs_input' || node.state === 'failed'
    return (
      <div key={node.def.id} role="group" aria-label={node.def.name}>
        <div className={cx(styles.card, styles[node.state])} style={place(slot.card)}>
          <span className={styles.name}>{node.def.name}</span>
          <span className={styles.status}>{status}</span>
        </div>
        {node.job && label(slot.labels.job, 'Job', node.job)}
        {node.state !== 'idle' &&
          label(
            slot.labels.result,
            'Result',
            node.result ?? (node.state === 'working' ? 'on its way…' : "didn't finish"),
            cx(!node.result && styles.pendingText, warn && styles.warnText),
          )}
        {chipList(node.def.id, node.def.name, node.chips, slot.chipRows)}
      </div>
    )
  }

  const arrows = model.agents.flatMap((node) => {
    const slot = SLOTS[node.def.slot]
    if (node.state === 'idle') {
      return [<Arrow key={node.def.id} seg={spoke(slot.card, slot.anchor)} variant="idle" ids={ids} />]
    }
    const pair = arrowPair(slot)
    const job: ArrowVariant = node.state === 'working' ? 'live' : 'done'
    const back: ArrowVariant =
      node.state === 'working' ? 'pending' : node.state === 'ok' ? 'done' : 'warn'
    return [
      <Arrow key={`${node.def.id}-job`} seg={pair.job} variant={job} ids={ids} />,
      <Arrow key={`${node.def.id}-result`} seg={pair.result} variant={back} ids={ids} />,
    ]
  })

  const openChip = open
    ? [
        ...model.orchestrator.chips.map((c) => ['main', c] as const),
        ...model.timers.chips.map((c) => ['timers', c] as const),
        ...model.agents.flatMap((a) => a.chips.map((c) => [a.def.id, c] as const)),
      ].find(([owner, chip]) => `${owner}:${chip.tool}` === open.key)?.[1]
    : undefined
  // A new run (or a chat switch) clears the calls: a popover opened before it never shows again.
  const shown =
    open && openChip && openChip.count > 0 && open.run === props.tools[0]?.callId ? open : null

  return (
    <div className={styles.floor}>
      <div className={styles.zoomBar}>
        <button type="button" aria-label="Zoom out" disabled={zoom <= ZOOM.min} onClick={() => step(-1)}>
          −
        </button>
        <button type="button" aria-label="Fit to panel" disabled={fitted} onClick={fitNow}>
          Fit
        </button>
        <button type="button" aria-label="Zoom in" disabled={zoom >= ZOOM.max} onClick={() => step(1)}>
          +
        </button>
      </div>
      <div ref={scroller} className={styles.scroller}>
        <div
          ref={canvas}
          className={styles.canvas}
          style={{ width: STAGE.width * zoom, height: STAGE.height * zoom }}
        >
          <div
            className={styles.stage}
            data-testid="graph-stage"
            style={{ width: STAGE.width, height: STAGE.height, transform: `scale(${zoom})` }}
          >
            <svg
              className={styles.arrows}
              viewBox={`0 0 ${STAGE.width} ${STAGE.height}`}
              width={STAGE.width}
              height={STAGE.height}
              aria-hidden="true"
            >
              <MetalDefs ids={ids} />
              <circle className={styles.ring} cx={CENTER.x} cy={CENTER.y} r={RING_RADIUS} />
              <line className={styles.stem} x1={STEM.from.x} y1={STEM.from.y} x2={STEM.to.x} y2={STEM.to.y} />
              <Arrow
                seg={spoke(TIMERS.card, TIMERS.anchor)}
                variant={model.timers.used ? 'done' : 'idle'}
                ids={ids}
              />
              {arrows}
            </svg>
            <div className={cx(styles.hub, model.orchestrator.active && styles.active)} style={place(HUB)}>
              <span className={styles.hubTitle}>Orchestrator</span>
              <span className={styles.hubSub}>{model.orchestrator.sub}</span>
            </div>
            {chipList('main', 'Orchestrator', model.orchestrator.chips, [ORCHESTRATOR_CHIPS])}
            <div role="group" aria-label="Timers">
              <div className={cx(styles.timers, model.timers.used && styles.used)} style={place(TIMERS.card)}>
                <svg className={styles.clock} viewBox="0 0 16 16" aria-hidden="true">
                  <circle cx="8" cy="8" r="6.5" />
                  <path d="M8 4.5V8l2.5 1.5" />
                </svg>
                <span className={styles.timersName}>Timers</span>
                <span className={styles.toolTag}>tool</span>
              </div>
              {chipList('timers', 'Timers', model.timers.chips, [TIMERS.chipRow])}
            </div>
            {model.agents.map(agent)}
          </div>
          {shown && openChip && (
            <div
              ref={popover}
              id={`${uid}-pop`}
              role="region"
              aria-label={`${openChip.tool} calls`}
              className={styles.popover}
              style={{ left: shown.left, top: shown.top, bottom: shown.bottom, width: shown.width }}
            >
              <ol>
                {openChip.calls.map((call) => (
                  <li key={call.callId}>
                    <span className={styles.callSummary}>{call.summary}</span>
                    <span className={cx(styles.callResult, call.status === 'failed' && styles.warnText)}>
                      {call.status === 'working' ? 'working…' : (call.result ?? "didn't finish")}
                    </span>
                  </li>
                ))}
              </ol>
            </div>
          )}
        </div>
      </div>
      </div>
  )
}

function Plan({ running, plan }: Pick<Props, 'running' | 'plan'>) {
  return (
    <div className={styles.plan}>
      <h3 className={styles.planHeading}>Plan</h3>
      {plan.length === 0 ? (
        <p className={styles.planEmpty}>
          {running
            ? 'The orchestrator is planning…'
            : "The orchestrator's plan and its latest step appear here during a run."}
        </p>
      ) : (
        <ol className={styles.steps}>
          {plan.map((step, index) => (
            <li key={`${index}-${step.title}`} className={styles[step.status]}>
              <span className={styles.marker} aria-hidden="true" />
              {step.title}
              <span className={styles.srOnly}>
                {step.status === 'done' ? ' (done)' : step.status === 'doing' ? ' (in progress)' : ''}
              </span>
            </li>
          ))}
        </ol>
      )}
    </div>
  )
}

/**
 * A render error in the graph must never blank the app (the "app stays up" check). It tries
 * again when the calls change (a new event, another chat).
 */
interface BoundaryProps {
  children: ReactNode
  resetKey: unknown
}

class GraphBoundary extends Component<BoundaryProps, { failed: boolean; key: unknown }> {
  state = { failed: false, key: this.props.resetKey }
  static getDerivedStateFromError() {
    return { failed: true }
  }
  static getDerivedStateFromProps(props: BoundaryProps, state: { key: unknown }) {
    return props.resetKey === state.key ? null : { failed: false, key: props.resetKey }
  }
  render() {
    return this.state.failed ? (
      <p className={styles.fallback}>The graph couldn't be drawn; the chat still works.</p>
    ) : (
      this.props.children
    )
  }
}

function NowLine(props: Props) {
  const now = nowLine(props)
  return now ? <p className={styles.latest}>Now: {now}</p> : null
}

export function GraphPanel(props: Props) {
  return (
    <section className={styles.panel} aria-labelledby="graph-heading">
      <h2 id="graph-heading" className={styles.heading}>
        Agents at work
      </h2>
      <GraphBoundary resetKey={props.tools}>
        <NowLine {...props} />
        <GraphView {...props} />
      </GraphBoundary>
      <Plan running={props.running} plan={props.plan} />
    </section>
  )
}
