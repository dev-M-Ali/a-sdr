import type { PlanStep, ToolCall } from '../chat/events'
import styles from './GraphPanel.module.css'

const MAX_TOOL_NODES = 5

interface Props {
  running: boolean
  writing: boolean
  plan: PlanStep[]
  tools: ToolCall[]
}

function latest({ running, writing, plan, tools }: Props): string | null {
  if (!running) return null
  if (writing) return 'Writing the brief'
  const working = [...tools].reverse().find((tool) => tool.status === 'working')
  if (working) return working.summary
  return plan.find((step) => step.status === 'doing')?.title ?? 'Planning the work'
}

/**
 * The orchestration graph (ui.md, "Layout", D-025): the orchestrator in the centre, its tool calls
 * hanging off it, its plan underneath. Subagents arrive with M2. Nodes are not clickable, and the
 * UI never names the model an agent uses (D-032).
 */
export function GraphPanel(props: Props) {
  const { running, plan, tools } = props
  const shown = tools.slice(-MAX_TOOL_NODES)
  const hidden = tools.length - shown.length
  const now = latest(props)

  return (
    <section className={styles.panel} aria-labelledby="graph-heading">
      <h2 id="graph-heading" className={styles.heading}>
        Agents at work
      </h2>
      <div className={styles.floor}>
        <div className={styles.center}>
          <div className={styles.ring} aria-hidden="true" />
          <div className={`${styles.hub} ${running ? styles.working : ''}`}>
            <span className={styles.hubTitle}>Orchestrator</span>
            <span className={styles.hubSub}>{running ? 'working' : 'plans the work'}</span>
          </div>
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
