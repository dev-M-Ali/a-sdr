import { useEffect, useRef, useState } from 'react'
import type { Timer } from '../chat/client'
import { formatLocal, relativeTime } from '../chat/events'
import type { TimersView } from '../chat/useTimers'
import styles from './Timers.module.css'

interface Props {
  view: TimersView
  /** The backend is awake and no start is pending, so Run can be pressed. */
  canRun: boolean
  /** The timer whose run is starting. */
  runningId: string | null
  error: string | null
  onRun: (timer: Timer) => void
  onOpenChat: (chatId: string) => void
  /** The panel opened: a stale error from an earlier run is cleared. */
  onOpen?: () => void
}

function BellIcon() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path
        d="M12 3a6 6 0 0 0-6 6v3.6l-1.6 2.7A1 1 0 0 0 5.3 17h13.4a1 1 0 0 0 .9-1.7L18 12.6V9a6 6 0 0 0-6-6Zm-2 15a2 2 0 0 0 4 0"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

function Prompt({ text }: { text: string }) {
  const [open, setOpen] = useState(false)
  return (
    <button
      type="button"
      className={`${styles.prompt} ${open ? styles.promptOpen : ''}`}
      aria-expanded={open}
      onClick={() => setOpen((v) => !v)}
    >
      {text}
    </button>
  )
}

/**
 * The timers bell in the header (ui.md, D-054): a badge for this browser's due timers, and a
 * panel listing every visitor's timers. Nothing runs unattended: Run starts the timer's prompt.
 */
export function TimersBell({ view, canRun, runningId, error, onRun, onOpenChat, onOpen }: Props) {
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLDivElement>(null)
  const bell = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLDivElement>(null)

  // Focus moves into the panel when it opens, and back to the bell on Escape.
  useEffect(() => {
    if (open) panel.current?.focus()
  }, [open])

  useEffect(() => {
    if (!open) return
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return
      setOpen(false)
      bell.current?.focus()
    }
    const onPointer = (event: MouseEvent) => {
      if (root.current && !root.current.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('mousedown', onPointer)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('mousedown', onPointer)
    }
  }, [open])

  const { due, upcoming, recent, dueMine, isMine, now } = view
  const mineDue = due.filter(isMine)
  const othersDue = due.filter((t) => !isMine(t))
  const empty = due.length + upcoming.length + recent.length === 0
  const label = dueMine > 0 ? `Timers, ${dueMine} due` : 'Timers'

  const runButton = (timer: Timer, text: string) => (
    <button
      type="button"
      className={styles.run}
      disabled={!canRun}
      onClick={() => onRun(timer)}
    >
      {runningId === timer.id ? 'Starting…' : text}
    </button>
  )

  const dueRow = (timer: Timer) => (
    <li key={timer.id} className={styles.row}>
      <div className={styles.rowMain}>
        <span className={styles.label}>{timer.label}</span>
        <Prompt text={timer.prompt} />
        <span className={styles.meta}>
          Due {relativeTime(timer.due_at, now)} · {timer.chat_title}
        </span>
      </div>
      <div className={styles.actions}>
        {runButton(timer, 'Run')}
        <button type="button" className={styles.hide} onClick={() => view.hide(timer.id)}>
          Hide
        </button>
      </div>
    </li>
  )

  return (
    <div className={styles.bellWrap} ref={root}>
      <button
        ref={bell}
        type="button"
        className={styles.bell}
        aria-label={label}
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => {
          setOpen((v) => !v)
          if (!open) {
            view.refresh()
            onOpen?.()
          }
        }}
      >
        <BellIcon />
        {dueMine > 0 && (
          <span className={styles.badge} aria-hidden="true">
            {dueMine}
          </span>
        )}
      </button>
      {open && (
        <div className={styles.panel} role="dialog" aria-label="Timers" ref={panel} tabIndex={-1}>
          <div className={styles.panelHead}>
            <h2 className={styles.panelTitle}>Timers</h2>
            <span className={styles.panelNote}>Scheduled by the agents · run with a click</span>
          </div>
          {error && (
            <p className={styles.error} role="alert">
              {error}
            </p>
          )}
          {view.timers === null && view.failed ? (
            <p className={styles.empty}>
              Couldn't load the timers.{' '}
              <button type="button" className={styles.link} onClick={view.refresh}>
                Retry
              </button>
            </p>
          ) : view.timers === null ? (
            <p className={styles.empty}>Loading timers…</p>
          ) : empty ? (
            <p className={styles.empty}>
              No timers yet. Ask A-SDR to do something later, for example "send a follow-up in 3
              days".
            </p>
          ) : (
            <>
              {due.length > 0 && (
                <section className={styles.section}>
                  <h3 className={styles.sectionTitle}>Due now</h3>
                  <ul className={styles.list}>{mineDue.map(dueRow)}</ul>
                  {othersDue.length > 0 && (
                    <>
                      <h4 className={styles.subTitle}>Other visitors</h4>
                      <ul className={styles.list}>{othersDue.map(dueRow)}</ul>
                    </>
                  )}
                </section>
              )}
              {upcoming.length > 0 && (
                <section className={styles.section}>
                  <h3 className={styles.sectionTitle}>Scheduled</h3>
                  <ul className={styles.list}>
                    {upcoming.map((timer) => (
                      <li key={timer.id} className={styles.row}>
                        <div className={styles.rowMain}>
                          <span className={styles.label}>{timer.label}</span>
                          <Prompt text={timer.prompt} />
                          <span className={styles.meta}>
                            {formatLocal(timer.due_at)} · {relativeTime(timer.due_at, now)} ·{' '}
                            {timer.chat_title}
                          </span>
                        </div>
                        <div className={styles.actions}>{runButton(timer, 'Run now')}</div>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
              {recent.length > 0 && (
                <section className={styles.section}>
                  <h3 className={styles.sectionTitle}>Recently ran</h3>
                  <ul className={styles.list}>
                    {recent.map((timer) => (
                      <li key={timer.id} className={styles.row}>
                        <div className={styles.rowMain}>
                          <span className={styles.label}>{timer.label}</span>
                          <span className={styles.meta}>
                            Ran {timer.ran_at ? relativeTime(timer.ran_at, now) : ''}
                          </span>
                        </div>
                        <div className={styles.actions}>
                          <button
                            type="button"
                            className={styles.link}
                            onClick={() => {
                              onOpenChat(timer.ran_chat_id ?? timer.chat_id)
                              setOpen(false)
                            }}
                          >
                            Open the chat
                          </button>
                        </div>
                      </li>
                    ))}
                  </ul>
                </section>
              )}
            </>
          )}
        </div>
      )}
    </div>
  )
}
