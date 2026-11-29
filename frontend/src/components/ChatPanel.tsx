import { useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { offersRecording, type Timer } from '../chat/client'
import type { ChatState } from '../chat/events'
import { BattlecardCard } from './BattlecardCard'
import { BriefCard } from './BriefCard'
import { EmailCard } from './EmailCard'
import { LeadsCard } from './LeadsCard'
import { TimerCard } from './TimerCard'
import styles from './ChatPanel.module.css'

export const MAX_INPUT_CHARS = 1000

interface Props {
  state: ChatState
  /** The backend is awake, so a message can be sent. */
  ready: boolean
  /** A send is pending or this chat's run is still going. */
  busy: boolean
  error: string | null
  /** Resolves true when the message was accepted. */
  onSend: (text: string) => Promise<boolean>
  /** One-click example requests, shown on the empty state (from slice 1b on). */
  starters: string[]
  /** An existing chat whose saved events haven't arrived yet. */
  loading: boolean
  /** A sent message whose run hasn't reported back yet, echoed at once so the screen moves. */
  pendingText: string | null
  /** For the timer cards (M5): the timers list and how to run one. */
  timers?: TimerActions
  /** The kind behind `error`, so a capacity refusal can offer the recorded run (D-057). */
  errorKind?: string
  /** The recorded run (D-057): loading until the chat list arrives; 'none' hides the button. */
  recording?: { status: 'loading' | 'ready' | 'none'; onWatch: () => void }
  /** Set when this chat is the recorded run: a banner, and no composer (it is read-only). */
  recordedChat?: { createdAt: string | null; onNewChat: () => void } | null
}

function recordedDate(createdAt: string | null): string {
  const date = createdAt ? new Date(createdAt) : null
  if (!date || Number.isNaN(date.getTime())) return ''
  return ` from ${date.toLocaleDateString([], { day: 'numeric', month: 'short', year: 'numeric' })}`
}

export interface TimerActions {
  byId: Map<string, Timer>
  canRun: boolean
  runningId: string | null
  now: number
  onRun: (timer: Timer) => void
  onOpenChat: (chatId: string) => void
}

const WORKING: Record<string, string> = {
  lead_finder: 'The Lead Finder is finding and checking a decision-maker…',
  emailer: 'The Emailer is writing the email…',
  competitor_analyst: 'The Competitor Analyst is mapping the rivals…',
}

function workingLine(state: ChatState): string {
  const handoff = state.handoffs.find((h) => h.status === 'working')
  if (handoff) return WORKING[handoff.agent] ?? 'A subagent is working…'
  if (state.writing) return 'Writing the brief…'
  const doing = state.plan.find((step) => step.status === 'doing')
  return doing ? `${doing.title}…` : 'Working…'
}

/** The conversation: messages, briefs, live progress and the composer (ui.md). */
export function ChatPanel({
  state,
  ready,
  busy,
  error,
  onSend,
  starters,
  loading,
  pendingText,
  timers,
  errorKind,
  recording,
  recordedChat,
}: Props) {
  const [text, setText] = useState('')
  const logRef = useRef<HTMLDivElement>(null)
  const replaying = loading && pendingText === null
  const empty = !replaying && state.items.length === 0 && !state.running && pendingText === null
  // Timers whose run is in this chat: "Ran" even after the timers list forgets them (24 h).
  const ranHere = new Set(
    state.items.flatMap((item) => (item.kind === 'user' && item.timerId ? [item.timerId] : [])),
  )
  const watchRecorded = (kind: string | undefined) =>
    offersRecording(kind) && recording?.status === 'ready' && !recordedChat ? (
      <button type="button" className={styles.watchLink} onClick={recording.onWatch}>
        Watch a recorded run instead
      </button>
    ) : null

  // The log follows new content unless the reader has scrolled up to read something.
  const following = useRef(true)
  const lastTop = useRef(0)
  const onLogScroll = () => {
    const log = logRef.current
    if (!log) return
    const fromEnd = log.scrollHeight - log.scrollTop - log.clientHeight
    if (log.scrollTop < lastTop.current) following.current = false
    // Generous, since content keeps landing while a reader scrolls back down.
    else if (fromEnd < log.clientHeight / 3) following.current = true
    lastTop.current = log.scrollTop
  }
  // Before paint, so a shrinking log's clamped scroll position never reads as a scroll up.
  useLayoutEffect(() => {
    const log = logRef.current
    if (!log) return
    if (state.items.length === 0 || pendingText !== null) following.current = true
    if (following.current) log.scrollTop = log.scrollHeight
    lastTop.current = log.scrollTop
  }, [state.items.length, state.streaming, state.running, pendingText])

  const disabled = !ready || busy
  const submit = async (value: string) => {
    const trimmed = value.trim()
    if (!trimmed || disabled) return
    setText('') // the message is echoed in the log at once; restored if it's refused
    if (!(await onSend(trimmed))) setText(value)
  }
  const onSubmit = (event: FormEvent) => {
    event.preventDefault()
    void submit(text)
  }
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault()
      void submit(text)
    }
  }

  return (
    <section className={styles.panel} aria-labelledby="chat-heading">
      <h2 id="chat-heading" className={styles.heading}>
        Conversation
      </h2>

      <div
        ref={logRef}
        className={styles.log}
        role="log"
        aria-live="polite"
        onScroll={onLogScroll}
      >
        {replaying ? (
          <p className={styles.working} role="status">
            <span className={styles.dot} aria-hidden="true" />
            Loading this chat…
          </p>
        ) : empty ? (
          <div className={styles.empty}>
            <p className={styles.emptyTitle}>Your AI sales team</p>
            <p className={styles.emptyText}>
              Name a company: the agents check its fit, size up rivals, find the decision-maker,
              email them and follow up.
            </p>
            {starters.length > 0 && (
              <div className={styles.starters}>
                {starters.map((starter) => (
                  <button
                    key={starter}
                    type="button"
                    className={styles.starter}
                    disabled={disabled}
                    onClick={() => void submit(starter)}
                  >
                    {starter}
                  </button>
                ))}
              </div>
            )}
            {recording && recording.status !== 'none' && (
              <button
                type="button"
                className={styles.recorded}
                disabled={recording.status === 'loading'}
                onClick={recording.onWatch}
              >
                <span className={styles.play} aria-hidden="true">
                  ▶
                </span>
                <span className={styles.recordedText}>
                  <span className={styles.recordedTitle}>
                    Watch a recorded run <span className={styles.tag}>Recorded</span>
                  </span>
                  <span className={styles.recordedHint}>
                    {recording.status === 'loading'
                      ? 'Waking the agents…'
                      : 'A full multi-turn run, replayed without spending budget'}
                  </span>
                </span>
              </button>
            )}
          </div>
        ) : (
          <>
            {recordedChat && (
              <p className={styles.banner}>
                <span className={styles.tag}>Recorded</span> A real run
                {recordedDate(recordedChat.createdAt)}, replayed without spending budget.
              </p>
            )}
            {state.items.map((item) => {
              switch (item.kind) {
                case 'user':
                  return item.scheduled ? (
                    // A timer's prompt: the agent's own note, never the visitor's words (D-054).
                    <div key={item.id} className={styles.scheduled}>
                      <span className={styles.scheduledLabel}>Scheduled task</span>
                      {item.text}
                    </div>
                  ) : (
                    <p key={item.id} className={styles.user}>
                      {item.text}
                    </p>
                  )
                case 'assistant':
                  return (
                    <p key={item.id} className={styles.assistant}>
                      {item.text}
                      {item.partial && <span className={styles.partial}> (incomplete)</span>}
                    </p>
                  )
                case 'brief':
                  return (
                    <BriefCard
                      key={item.id}
                      brief={item.brief}
                      check={item.check}
                      updated={item.updated}
                    />
                  )
                case 'battlecard':
                  return <BattlecardCard key={item.id} battlecard={item.battlecard} />
                case 'leads':
                  return <LeadsCard key={item.id} leads={item.leads} />
                case 'email':
                  return <EmailCard key={item.id} email={item.email} outboxHref="#/outbox" />
                case 'timer':
                  return (
                    <TimerCard
                      key={item.id}
                      timer={item.timer}
                      listed={timers?.byId.get(item.timer.timerId)}
                      ranHere={ranHere.has(item.timer.timerId)}
                      canRun={(timers?.canRun ?? false) && !busy}
                      runningId={timers?.runningId ?? null}
                      now={timers?.now ?? 0}
                      onRun={(timer) => timers?.onRun(timer)}
                      onOpenChat={(chatId) => timers?.onOpenChat(chatId)}
                    />
                  )
                case 'notice':
                  return (
                    <div key={item.id} className={styles.notice}>
                      {item.text}
                      {watchRecorded(item.errorKind)}
                    </div>
                  )
              }
            })}
            {pendingText !== null && (
              <>
                <p className={styles.user}>{pendingText}</p>
                <p className={styles.working} role="status">
                  <span className={styles.dot} aria-hidden="true" />
                  Starting…
                </p>
              </>
            )}
            {state.running &&
              (state.streaming ? (
                <p className={styles.assistant}>{state.streaming}</p>
              ) : (
                <p className={styles.working} role="status">
                  <span className={styles.dot} aria-hidden="true" />
                  {workingLine(state)}
                </p>
              ))}
          </>
        )}
      </div>

      {error && (
        <div className={styles.error} role="alert">
          {error}
          {watchRecorded(errorKind)}
        </div>
      )}

      {recordedChat ? (
        <div className={styles.recordedBar}>
          <span>This recorded run is read-only. Start your own to try it live.</span>
          <button type="button" className={styles.send} onClick={recordedChat.onNewChat}>
            New chat
          </button>
        </div>
      ) : (
        <form className={styles.composer} onSubmit={onSubmit}>
          <textarea
            className={styles.input}
            aria-label="Message A-SDR"
            placeholder={
              ready
                ? 'e.g. "Research Acme Corp (acme.com) and email the right decision-maker"'
                : 'Waiting for the agents to wake up…'
            }
            value={text}
            maxLength={MAX_INPUT_CHARS}
            rows={2}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={onKeyDown}
          />
          <div className={styles.composerRow}>
            <span className={styles.counter}>
              {text.length}/{MAX_INPUT_CHARS}
            </span>
            <button type="submit" className={styles.send} disabled={disabled || !text.trim()}>
              Send
            </button>
          </div>
        </form>
      )}
      <p className={styles.privacy}>
        Chats, leads and Sandbox mail are visible to every visitor: don't enter personal data; use
        made-up addresses.
      </p>
    </section>
  )
}
