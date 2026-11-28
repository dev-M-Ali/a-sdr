import styles from './ChatPanel.module.css'

/** The conversation side. The composer and chat list arrive with the main agent (M1). */
export function ChatPanel() {
  return (
    <section className={styles.panel} aria-labelledby="chat-heading">
      <h2 id="chat-heading" className={styles.heading}>
        Conversation
      </h2>
      <div className={styles.empty}>
        <p className={styles.emptyTitle}>No conversation yet</p>
        <p className={styles.emptyText}>
          Your requests and the agents' replies will appear here, next to a live view of the
          agents at work.
        </p>
      </div>
    </section>
  )
}
