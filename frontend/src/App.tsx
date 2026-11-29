import { useCallback, useEffect, useMemo, useReducer, useState } from 'react'
import styles from './App.module.css'
import {
  createChat,
  listChats,
  runTimer,
  sendMessage,
  visitorId,
  type ChatSummary,
  type Timer,
} from './chat/client'
import { useChatRoute } from './chat/useChatRoute'
import { useChatStream } from './chat/useChatStream'
import { rememberChat, useTimers } from './chat/useTimers'
import { ChatPanel } from './components/ChatPanel'
import { GraphPanel } from './components/GraphPanel'
import { OutboxPage } from './components/OutboxPage'
import { Sidebar } from './components/Sidebar'
import { TimerToast } from './components/TimerToast'
import { TimersBell } from './components/TimersBell'
import { WakeBanner } from './components/WakeBanner'
import { useBackendStatus } from './useBackendStatus'

const SIDEBAR_ID = 'chat-sidebar'
const WIDE = '(min-width: 900px)'
// Real mid-size companies from two of SSI's industries, none listed as a client on SSI's
// website (checked 2026-11-28, M1 plan). Each names what the company does, so a shared name
// can't make the agent ask "which one?". The Lead Finder finds the contact (M3); the Gymshark
// card also runs the Competitor Analyst (M4); the Formlabs card sets a timer a judge can see
// fire within one visit (M5, D-054).
const STARTERS = [
  'Research Formlabs (formlabs.com), the 3D printer maker, email the right decision-maker, and schedule a follow-up email to them in 2 minutes',
  'Research Gymshark (gymshark.com), the fitness apparel brand, show who SSI competes with for their work, and email the right decision-maker leading with our edge',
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
  const [chats, setChats] = useState<ChatSummary[] | null>(null)
  const [chatsFailed, setChatsFailed] = useState(false)
  // The recorded run (D-057): the backend lists recorded chats first.
  const recordedChat = chats?.find((c) => c.recorded) ?? null
  const openRecorded = chats?.find((c) => c.id === chatId && c.recorded) ?? null
  // The stream waits for the chat list, so a recorded chat never shows whole before it plays.
  const chat = useChatStream(chatId, {
    EventSourceImpl,
    enabled: ready && (chats !== null || chatsFailed),
    recorded: openRecorded !== null,
  })
  const [sidebarOpen, setSidebarOpen] = useState(isWide)
  // A sent message, echoed until its run reports back; `runId` is null while the POST is out.
  const [pendingRun, setPendingRun] = useState<{ runId: string | null; text: string } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [errorKind, setErrorKind] = useState<string | undefined>(undefined)
  const timers = useTimers({ enabled: ready, openChatId: chatId })
  const [timerRunId, setTimerRunId] = useState<string | null>(null)
  const [timerError, setTimerError] = useState<string | null>(null)

  // This browser's chats (started or opened here) drive the bell's badge and toasts.
  useEffect(() => {
    if (chatId) rememberChat(chatId)
  }, [chatId])

  // A run that sets a timer: fetch the list, so the bell and the card know it.
  const timerItems = chat.items.filter((item) => item.kind === 'timer').length
  const refreshTimers = timers.refresh
  useEffect(() => {
    if (timerItems > 0) refreshTimers()
  }, [timerItems, refreshTimers])

  // The chat list never polls (an open tab must not keep the database awake, D-019): it
  // refreshes when the backend is ready, when the tab regains focus, and after sending.
  const [chatsVersion, refreshChats] = useReducer((n: number) => n + 1, 0)
  useEffect(() => {
    if (!ready) return
    let cancelled = false
    const load = () => {
      void listChats().then((result) => {
        if (cancelled) return
        if (result.ok) setChats(result.data)
        setChatsFailed(!result.ok)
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

  const { dismissToast, toast } = timers
  const toastId = toast?.id
  const onRunTimer = useCallback(
    async (timer: Timer) => {
      setTimerError(null)
      setError(null)
      setTimerRunId(timer.id)
      const result = await runTimer(timer.id, visitorId())
      setTimerRunId(null)
      if (toastId === timer.id) dismissToast()
      refreshTimers()
      if (!result.ok) {
        // Shown in the bell's panel and the chat's error line (where a card or toast was
        // clicked); "already ran" opens the chat it ran in instead.
        setTimerError(result.message)
        if (result.kind === 'timer_ran' && result.chatId) openChat(result.chatId)
        else {
          setError(result.message)
          setErrorKind(result.kind)
        }
        return
      }
      setPendingRun(null)
      openChat(result.data.chat_id)
      refreshChats()
    },
    [openChat, refreshTimers, dismissToast, toastId],
  )

  const timerActions = useMemo(
    () => ({
      byId: new Map((timers.timers ?? []).map((t) => [t.id, t])),
      canRun: ready && timerRunId === null,
      runningId: timerRunId,
      now: timers.now,
      onRun: (timer: Timer) => void onRunTimer(timer),
      onOpenChat: (id: string) => select(id),
    }),
    // `select` is stable enough: it only reads setters and the route helpers.
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [timers.timers, timers.now, ready, timerRunId, onRunTimer],
  )

  const onSend = async (text: string): Promise<boolean> => {
    setError(null)
    setPendingRun({ runId: null, text })
    const visitor = visitorId()
    const result = chatId ? await sendMessage(chatId, text, visitor) : await createChat(text, visitor)
    if (!result.ok) {
      setPendingRun(null)
      setError(result.message)
      setErrorKind(result.kind)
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
              SSI's AI sales development rep: it researches prospects, writes the first email,
              schedules the follow-up and shows every step of its team's work.
            </p>
          </div>
        </div>
        {ready && (
          <div className={styles.status}>
            <TimersBell
              view={timers}
              canRun={timerActions.canRun}
              runningId={timerRunId}
              error={timerError}
              onRun={timerActions.onRun}
              onOpenChat={timerActions.onOpenChat}
              onOpen={() => setTimerError(null)}
            />
            <span className={styles.live}>Connected</span>
          </div>
        )}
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
              timers={timerActions}
              errorKind={errorKind}
              recording={{
                status: recordedChat
                  ? 'ready'
                  : chats === null && !chatsFailed
                    ? 'loading'
                    : 'none',
                onWatch: () => recordedChat && select(recordedChat.id),
              }}
              recordedChat={
                openRecorded && {
                  createdAt: openRecorded.created_at,
                  onNewChat: () => select(null),
                }
              }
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

      {timers.toast && (
        <TimerToast
          timer={timers.toast}
          canRun={timerActions.canRun}
          onRun={timerActions.onRun}
          onClose={timers.dismissToast}
        />
      )}
    </div>
  )
}
