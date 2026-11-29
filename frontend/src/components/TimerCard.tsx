import type { Timer } from '../chat/client'
import { formatLocal, relativeTime, type TimerInfo } from '../chat/events'
import styles from './Timers.module.css'

interface Props {
  timer: TimerInfo
  /** This timer in the timers list; missing when it expired or ran over a day ago. */
  listed: Timer | undefined
  /** Its run is in this chat: "Ran" even once the timers list has forgotten it (D-057). */
  ranHere?: boolean
  canRun: boolean
  runningId: string | null
  now: number
  onRun: (timer: Timer) => void
  onOpenChat: (chatId: string) => void
}

/** A timer the main agent set in this chat (ui.md, D-054). */
export function TimerCard({
  timer,
  listed,
  ranHere = false,
  canRun,
  runningId,
  now,
  onRun,
  onOpenChat,
}: Props) {
  const due = new Date(timer.dueAt).getTime() <= now
  return (
    <article className={styles.card} aria-label={`Timer: ${timer.label}`}>
      <div className={styles.cardMain}>
        <span className={styles.cardKind}>Scheduled</span>
        <span className={styles.label}>{timer.label}</span>
        <span className={styles.meta}>
          {formatLocal(timer.dueAt)}
          {listed?.status === 'pending' && ` · ${due ? 'due now' : relativeTime(timer.dueAt, now)}`}
        </span>
        <p className={styles.cardPrompt}>{timer.prompt}</p>
      </div>
      <div className={styles.actions}>
        {listed?.status === 'pending' && (
          <button
            type="button"
            className={styles.run}
            disabled={!canRun}
            onClick={() => onRun(listed)}
          >
            {runningId === listed.id ? 'Starting…' : due ? 'Run' : 'Run now'}
          </button>
        )}
        {listed?.status === 'ran' && (
          <>
            <span className={styles.meta}>
              Ran {listed.ran_at ? relativeTime(listed.ran_at, now) : ''}
            </span>
            <button
              type="button"
              className={styles.link}
              onClick={() => onOpenChat(listed.ran_chat_id ?? listed.chat_id)}
            >
              Open the chat
            </button>
          </>
        )}
        {listed === undefined && ranHere && <span className={styles.meta}>Ran in this chat</span>}
      </div>
    </article>
  )
}
