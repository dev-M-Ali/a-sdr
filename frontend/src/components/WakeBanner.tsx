import type { BackendStatus } from '../useBackendStatus'
import styles from './WakeBanner.module.css'

interface Props {
  status: BackendStatus
  onRetry: () => void
}

/** Explains the cold start while the backend wakes (ui.md, "Backend wake-up"). */
export function WakeBanner({ status, onRetry }: Props) {
  if (status === 'ready') return null

  if (status === 'failed') {
    return (
      <div className={`${styles.banner} ${styles.failed}`} role="alert">
        <p>
          <strong>The agents didn't wake up this time.</strong> The server may be restarting.
        </p>
        <button type="button" className={styles.retry} onClick={onRetry}>
          Try again
        </button>
      </div>
    )
  }

  return (
    <div className={styles.banner} role="status" aria-live="polite">
      <span className={styles.spinner} aria-hidden="true" />
      <p>
        <strong>Waking up the agents…</strong> The server sleeps when nobody is using it, so the
        first visit takes about 30–60 seconds.
      </p>
    </div>
  )
}
