import type { ChatSummary } from '../chat/client'
import styles from './Sidebar.module.css'

interface Props {
  id: string
  chats: ChatSummary[] | null
  selected: string | null
  outboxOpen: boolean
  onSelect: (chatId: string) => void
  onNew: () => void
  onOutbox: () => void
}

function when(createdAt: string | null): string {
  if (!createdAt) return ''
  const date = new Date(createdAt)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

/** Every visitor's chats, newest first (D-020, D-031). No delete or rename: anyone could wipe the demo. */
export function Sidebar({ id, chats, selected, outboxOpen, onSelect, onNew, onOutbox }: Props) {
  return (
    <aside id={id} className={styles.sidebar} aria-label="Chats">
      <button type="button" className={styles.newChat} onClick={onNew}>
        New chat
      </button>
      <button
        type="button"
        className={styles.outbox}
        aria-current={outboxOpen ? 'page' : undefined}
        onClick={onOutbox}
      >
        Sandbox mail
        <span className={styles.outboxHint}>emails the agents sent</span>
      </button>
      <h2 className={styles.heading}>Chats from all visitors</h2>
      {chats === null ? (
        <p className={styles.empty}>Loading chats…</p>
      ) : chats.length === 0 ? (
        <p className={styles.empty}>No chats yet. Start one on the right.</p>
      ) : (
        <ul className={styles.list}>
          {chats.map((chat) => (
            <li key={chat.id}>
              <button
                type="button"
                className={styles.chat}
                aria-current={chat.id === selected && !outboxOpen ? 'true' : undefined}
                onClick={() => onSelect(chat.id)}
              >
                {chat.recorded ? (
                  // The recorded run (D-057), listed first by the backend.
                  <>
                    <span className={styles.title}>{chat.recorded}</span>
                    <span className={styles.time}>
                      <span className={styles.badge}>Recorded</span> plays back in a minute
                    </span>
                  </>
                ) : (
                  <>
                    <span className={styles.title}>{chat.title}</span>
                    <span className={styles.time}>{when(chat.created_at)}</span>
                  </>
                )}
              </button>
            </li>
          ))}
        </ul>
      )}
    </aside>
  )
}
