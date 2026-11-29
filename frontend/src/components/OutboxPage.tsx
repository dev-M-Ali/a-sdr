import { useCallback, useEffect, useState } from 'react'
import { listOutbox, type OutboxEmail } from '../chat/client'
import { EmailCard } from './EmailCard'
import styles from './OutboxPage.module.css'

function when(createdAt: string | null): string {
  if (!createdAt) return ''
  const date = new Date(createdAt)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString([], { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

type Load = { state: 'loading' } | { state: 'error'; message: string } | { state: 'ok'; emails: OutboxEmail[] }

/**
 * Sandbox mail, the outbox (D-034, ui.md "Layout"): every email the agents sent to it, newest first, each row
 * expanding in place. Loaded when opened and when the tab regains focus, never polled.
 */
export function OutboxPage({ ready }: { ready: boolean }) {
  const [load, setLoad] = useState<Load>({ state: 'loading' })

  const refresh = useCallback(() => {
    void listOutbox().then((result) =>
      setLoad(result.ok ? { state: 'ok', emails: result.data } : { state: 'error', message: result.message }),
    )
  }, [])

  useEffect(() => {
    if (!ready) return
    refresh()
    window.addEventListener('focus', refresh)
    return () => window.removeEventListener('focus', refresh)
  }, [ready, refresh])

  return (
    <section className={styles.page} aria-labelledby="outbox-heading">
      <h2 id="outbox-heading" className={styles.heading}>
        Sandbox mail
      </h2>
      <p className={styles.notice}>
        A sandbox email client: the agents' emails are sent here instead of to real inboxes, so
        nobody is contacted. Sandbox mail is public: use made-up addresses.
      </p>
      {load.state === 'loading' ? (
        <p className={styles.status} role="status">
          {ready ? 'Loading Sandbox mail…' : 'Waiting for the agents to wake up…'}
        </p>
      ) : load.state === 'error' ? (
        <div className={styles.status} role="alert">
          <p>{load.message}</p>
          <button type="button" className={styles.retry} onClick={refresh}>
            Try again
          </button>
        </div>
      ) : load.emails.length === 0 ? (
        <p className={styles.status}>No emails yet. Ask A-SDR to research a company and email its rep.</p>
      ) : (
        <ul className={styles.list}>
          {load.emails.map((email) => (
            <li key={email.id}>
              <details className={styles.row}>
                <summary className={styles.summary}>
                  <span className={styles.to}>{email.to_name ?? email.to_email}</span>
                  <span className={styles.company}>{email.company}</span>
                  <span className={styles.subject}>{email.subject}</span>
                  <span className={styles.time}>{when(email.created_at)}</span>
                </summary>
                <div className={styles.open}>
                  <EmailCard email={email} chatHref={`#/chat/${email.chat_id}`} />
                </div>
              </details>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
