import type { Handoff, PlanStep, ToolCall } from '../chat/events'
import styles from './GraphPanel.module.css'

const MAX_TOOL_NODES = 5
const AGENT_NAMES: Record<string, string> = { emailer: 'Emailer' }
const AGENT_STATES: Record<Handoff['status'], string> = {
  working: 'working',
  ok: 'done',
  needs_input: 'needs input',
  failed: "couldn't finish",
}

interface Props {
  running: boolean
  writing: boolean
  plan: PlanStep[]
  tools: ToolCall[]
  handoffs: Handoff[]
}

const agentName = (agent: string) => AGENT_NAMES[agent] ?? agent

function latest({ running, writing, plan, tools, handoffs }: Props): string | null {
  if (!running) return null
  const handoff = [...handoffs].reverse().find((h) => h.status === 'working')
  if (handoff) return `${agentName(handoff.agent)}: ${handoff.job}`
  if (writing) return 'Writing the brief'
  const working = [...tools].reverse().find((tool) => tool.status === 'working')
  if (working) return working.summary
  return plan.find((step) => step.status === 'doing')?.title ?? 'Planning the work'
}

/** Each subagent's latest handoff this run, in the order they were first called. */
function latestByAgent(handoffs: Handoff[]): Handoff[] {
  const byAgent = new Map<string, Handoff>()
  for (const handoff of handoffs) byAgent.set(handoff.agent, handoff)
  return [...byAgent.values()]
}

/**
 * The orchestration graph (ui.md, "Layout", D-025): the orchestrator in the centre; each
 * subagent beside it, joined only to it by a job arrow out and a result arrow back (the star of
 * D-018); the orchestrator's tool calls hanging below; its plan underneath. Nodes are not
 * clickable, and the UI never names the model an agent uses (D-032).
 */
export function GraphPanel(props: Props) {
  const { running, plan, tools, handoffs } = props
  const shown = tools.slice(-MAX_TOOL_NODES)
  const hidden = tools.length - shown.length
  const agents = latestByAgent(handoffs)
  const now = latest(props)

  return (
    <section className={styles.panel} aria-labelledby="graph-heading">
      <h2 id="graph-heading" className={styles.heading}>
        Agents at work
      </h2>
      <div className={styles.floor}>
        <div className={styles.stage}>
          <div className={styles.center}>
            <div className={styles.ring} aria-hidden="true" />
            <div className={`${styles.hub} ${running ? styles.working : ''}`}>
              <span className={styles.hubTitle}>Orchestrator</span>
              <span className={styles.hubSub}>{running ? 'working' : 'plans the work'}</span>
            </div>
          </div>
          {agents.length > 0 && (
            <ul className={styles.agents} aria-label="Subagents">
              {agents.map((handoff) => {
                const back = handoff.status === 'needs_input' || handoff.status === 'failed'
                return (
                  <li key={handoff.agent} className={styles.agentRow}>
                    <div className={styles.arrows}>
                      <p className={styles.arrowOut}>
                        <span className={styles.arrowLabel}>job</span> {handoff.job}
                      </p>
                      <p
                        className={`${styles.arrowBack} ${handoff.result ? '' : styles.pending} ${back ? styles.warnArrow : ''}`}
                      >
                        <span className={styles.arrowLabel}>result</span>{' '}
                        {handoff.result ?? 'waiting…'}
                      </p>
                    </div>
                    <div className={`${styles.agent} ${styles[handoff.status]}`}>
                      <span className={styles.agentName}>{agentName(handoff.agent)}</span>
                      <span className={styles.agentState}>{AGENT_STATES[handoff.status]}</span>
                    </div>
                  </li>
                )
              })}
            </ul>
          )}
        </div>
        {shown.length > 0 && (
          <ul className={styles.tools} aria-label="Tool calls">
            {hidden > 0 && <li className={styles.more}>+{hidden} more</li>}
            {shown.map((tool) => (
              <li key={tool.callId} className={`${styles.tool} ${styles[tool.status]}`}>
                <span className={styles.toolName}>{tool.tool}</span>
                <span className={styles.toolSummary}>{tool.summary}</span>
                {tool.result && <span className={styles.toolResult}>{tool.result}</span>}
              </li>
            ))}
          </ul>
        )}
      </div>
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
        {now && <p className={styles.latest}>Now: {now}</p>}
      </div>
    </section>
  )
}
