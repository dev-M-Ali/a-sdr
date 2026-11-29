import type { Handoff, PlanStep, ToolCall } from '../chat/events'
import styles from './GraphPanel.module.css'

const MAX_TOOL_NODES = 5
const MAX_HANDOFF_NODES = 3
const MAX_AGENT_TOOLS = 4
const AGENT_NAMES: Record<string, string> = {
  emailer: 'Emailer',
  lead_finder: 'Lead Finder',
  competitor_analyst: 'Competitor Analyst',
}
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
  if (handoff) {
    const call = [...tools]
      .reverse()
      .find((tool) => tool.agent === handoff.agent && tool.status === 'working')
    return `${agentName(handoff.agent)}: ${call?.summary ?? handoff.job}`
  }
  if (writing) return 'Writing the brief'
  const working = [...tools]
    .reverse()
    .find((tool) => tool.agent === 'main' && tool.status === 'working')
  if (working) return working.summary
  return plan.find((step) => step.status === 'doing')?.title ?? 'Planning the work'
}

function ToolChip({ tool }: { tool: ToolCall }) {
  return (
    <li className={`${styles.tool} ${styles[tool.status]}`}>
      <span className={styles.toolName}>{tool.tool}</span>
      <span className={styles.toolSummary}>{tool.summary}</span>
      {tool.result && <span className={styles.toolResult}>{tool.result}</span>}
    </li>
  )
}

/**
 * The orchestration graph (ui.md, "Layout", D-025): the orchestrator in the centre; each
 * subagent beside it, joined only to it by a job arrow out and a result arrow back (the star of
 * D-018), with its own tool calls under it; the orchestrator's tool calls hanging below; its plan
 * underneath. Nodes are not clickable, and the UI never names the model an agent uses (D-032).
 */
export function GraphPanel(props: Props) {
  const { running, plan, tools, handoffs } = props
  const mainTools = tools.filter((tool) => tool.agent === 'main')
  const shown = mainTools.slice(-MAX_TOOL_NODES)
  const hidden = mainTools.length - shown.length
  // One node per handoff (two emails are two jobs), the latest few.
  const agents = handoffs.slice(-MAX_HANDOFF_NODES)
  const hiddenHandoffs = handoffs.length - agents.length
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
              {hiddenHandoffs > 0 && <li className={styles.more}>+{hiddenHandoffs} more</li>}
              {agents.map((handoff) => {
                const back = handoff.status === 'needs_input' || handoff.status === 'failed'
                const own = tools.filter((tool) => tool.agent === handoff.agent)
                return (
                  <li key={handoff.callId} className={styles.agentRow}>
                    <div className={styles.arrows}>
                      <p className={styles.arrowOut}>
                        <span className={styles.arrowText}>
                          <span className={styles.arrowLabel}>job</span> {handoff.job}
                        </span>
                      </p>
                      <p
                        className={`${styles.arrowBack} ${handoff.result ? '' : styles.pending} ${back ? styles.warnArrow : ''}`}
                      >
                        <span className={styles.arrowText}>
                          <span className={styles.arrowLabel}>result</span>{' '}
                          {handoff.result ?? 'waiting…'}
                        </span>
                      </p>
                    </div>
                    <div className={styles.agentColumn}>
                      <div className={`${styles.agent} ${styles[handoff.status]}`}>
                        <span className={styles.agentName}>{agentName(handoff.agent)}</span>
                        <span className={styles.agentState}>{AGENT_STATES[handoff.status]}</span>
                      </div>
                      {own.length > 0 && (
                        <ul
                          className={styles.agentTools}
                          aria-label={`${agentName(handoff.agent)} tool calls`}
                        >
                          {own.slice(-MAX_AGENT_TOOLS).map((tool) => (
                            <ToolChip key={tool.callId} tool={tool} />
                          ))}
                        </ul>
                      )}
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
              <ToolChip key={tool.callId} tool={tool} />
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
