import styles from './GraphPanel.module.css'

/**
 * The orchestration graph (ui.md, "Layout", D-025): the orchestrator in the centre of a star.
 * M0 shows it idle; tool calls arrive with M1, subagents and arrows with M2. Nodes are not
 * clickable, and the UI never names the model an agent uses (D-032).
 */
export function GraphPanel() {
  return (
    <section className={styles.panel} aria-labelledby="graph-heading">
      <h2 id="graph-heading" className={styles.heading}>
        Agents at work
      </h2>
      <div className={styles.floor}>
        <div className={styles.ring} aria-hidden="true" />
        <div className={styles.hub}>
          <span className={styles.hubTitle}>Orchestrator</span>
          <span className={styles.hubSub}>plans the work</span>
        </div>
      </div>
      <div className={styles.plan}>
        <h3 className={styles.planHeading}>Plan</h3>
        <p className={styles.planEmpty}>
          The orchestrator's plan and its latest decision appear here during a run.
        </p>
      </div>
    </section>
  )
}
