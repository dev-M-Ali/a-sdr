import { useEffect, useReducer, useState } from 'react'
import styles from './App.module.css'
import { createChat, listChats, sendMessage, visitorId, type ChatSummary } from './chat/client'
import { useChatRoute } from './chat/useChatRoute'
import { useChatStream } from './chat/useChatStream'
import { ChatPanel } from './components/ChatPanel'
import { GraphPanel } from './components/GraphPanel'
import { OutboxPage } from './components/OutboxPage'
import { Sidebar } from './components/Sidebar'
import { WakeBanner } from './components/WakeBanner'
import { useBackendStatus } from './useBackendStatus'

const SIDEBAR_ID = 'chat-sidebar'
const WIDE = '(min-width: 900px)'
// Real mid-size companies from three of SSI's industries, none listed as a client on SSI's
// website (checked 2026-11-28, M1 plan). Each names what the company does, so a shared name
// can't make the agent ask "which one?". The contacts are made up, on example.com (M2 plan).
const STARTERS = [
  'Research Formlabs, the 3D printer maker, and email their rep (sample contact: Sam Taylor, sam.taylor@example.com)',
  'Research Gymshark, the fitness apparel brand, and email their rep (sample contact: Jordan Lee, jordan.lee@example.com)',
  'Research Zipline, the drone delivery company, and email their rep (sample contact: Priya Shah, priya.shah@example.com)',
]

const isWide = () => (typeof window.matchMedia === 'function' ? window.matchMedia(WIDE).matches : true)

interface Props {
  EventSourceImpl?: typeof EventSource
}

export default function App({ EventSourceImpl }: Props = {}) {
  const { status, search, retry } = useBackendStatus()
  const ready = status === 'ready'
  const { route, openChat, openOutbox } = useChatRoute()
  const chatId = route.page === 'chat' ? route.chatId : null
  const chat = useChatStream(chatId, { EventSourceImpl, enabled: ready })
  const [chats, setChats] = useState<ChatSummary[] | null>(null)
  const [sidebarOpen, setSidebarOpen] = useState(isWide)
  // A sent message, echoed until its run reports back; `runId` is null while the POST is out.
  const [pendingRun, setPendingRun] = useState<{ runId: string | null; text: string } | null>(null)
  const [error, setError] = useState<string | null>(null)

  // The chat list never polls (an open tab must not keep the database awake, D-019): it
  // refreshes when the backend is ready, when the tab regains focus, and after sending.
  const [chatsVersion, refreshChats] = useReducer((n: number) => n + 1, 0)
  useEffect(() => {
    if (!ready) return
    let cancelled = false
    const load = () => {
      void listChats().then((result) => {
        if (!cancelled && result.ok) setChats(result.data)
      })
    }
    load()
    window.addEventListener('focus', load)
    return () => {
      cancelled = true
      window.removeEventListener('focus', load)
    }
  }, [ready, chatsVersion])

  // Between a send and its run's first event, the composer stays disabled (10 s at most).
  const awaitingRun =
    pendingRun !== null && (pendingRun.runId === null || pendingRun.runId !== chat.runId)
  useEffect(() => {
    if (!awaitingRun) return
    const timer = setTimeout(() => setPendingRun(null), 10_000)
    return () => clearTimeout(timer)
  }, [awaitingRun])

  const closeOnNarrow = () => {
    if (!isWide()) setSidebarOpen(false)
  }

  const showOutbox = () => {
    openOutbox()
    closeOnNarrow()
  }

  const select = (next: string | null) => {
    openChat(next)
    setError(null)
    setPendingRun(null)
    closeOnNarrow()
  }

  const onSend = async (text: string): Promise<boolean> => {
    setError(null)
    setPendingRun({ runId: null, text })
    const visitor = visitorId()
    const result = chatId ? await sendMessage(chatId, text, visitor) : await createChat(text, visitor)
    if (!result.ok) {
      setPendingRun(null)
      setError(result.message)
      return false
    }
    setPendingRun({ runId: result.data.run_id, text })
    if (!chatId) openChat(result.data.chat_id)
    refreshChats()
    return true
  }

  return (
    <div className={styles.app}>
      <header className={styles.header}>
        <div className={styles.brand}>
          <button
            type="button"
            className={styles.toggle}
            aria-label={sidebarOpen ? 'Hide chats' : 'Show chats'}
            aria-expanded={sidebarOpen}
            aria-controls={SIDEBAR_ID}
            onClick={() => setSidebarOpen((open) => !open)}
          >
            <span aria-hidden="true" />
          </button>
          <span className={styles.mark} aria-hidden="true">
            A
          </span>
          <div>
            <h1 className={styles.name}>A-SDR</h1>
            <p className={styles.tagline}>
              SSI's AI sales development rep: it researches prospects, writes the first email and
              shows every step of its team's work.
            </p>
          </div>
        </div>
        {ready && <span className={styles.live}>Connected</span>}
      </header>

      <WakeBanner status={status} onRetry={retry} />

      <div className={styles.body}>
        {sidebarOpen && (
          <Sidebar
            id={SIDEBAR_ID}
            chats={chats}
            selected={chatId}
            outboxOpen={route.page === 'outbox'}
            onSelect={select}
            onNew={() => select(null)}
            onOutbox={showOutbox}
          />
        )}
        {route.page === 'outbox' ? (
          <main className={styles.outboxMain}>
            <OutboxPage ready={ready} />
          </main>
        ) : (
          <main className={styles.main}>
            <ChatPanel
              state={chat}
              ready={ready}
              busy={chat.running || awaitingRun}
              error={error}
              onSend={onSend}
              starters={search ? STARTERS : []}
              loading={chatId !== null && chat.lastId === 0}
              pendingText={awaitingRun && pendingRun ? pendingRun.text : null}
            />
            <GraphPanel
              running={chat.running || awaitingRun}
              writing={chat.writing}
              plan={chat.plan}
              tools={chat.tools}
              handoffs={chat.handoffs}
            />
          </main>
        )}
      </div>
    </div>
  )
}
