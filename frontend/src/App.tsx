import styles from './App.module.css'
import { ChatPanel } from './components/ChatPanel'
import { GraphPanel } from './components/GraphPanel'
import { WakeBanner } from './components/WakeBanner'
import { useBackendStatus } from './useBackendStatus'

export default function App() {
  const { status, retry } = useBackendStatus()

  return (
    <div className={styles.app}>
      <header className={styles.header}>
        <div className={styles.brand}>
          <span className={styles.mark} aria-hidden="true">
            A
          </span>
          <div>
            <h1 className={styles.name}>A-SDR</h1>
            <p className={styles.tagline}>
              An AI sales team that finds leads, writes the outreach and shows every step of its
              work.
            </p>
          </div>
        </div>
        {status === 'ready' && <span className={styles.live}>Agents online</span>}
      </header>

      <WakeBanner status={status} onRetry={retry} />

      <main className={styles.main}>
        <ChatPanel />
        <GraphPanel />
      </main>
    </div>
  )
}
