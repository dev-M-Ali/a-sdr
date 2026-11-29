import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import type { Timer } from '../chat/client'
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
}: Props) {
  const [text, setText] = useState('')
  const logRef = useRef<HTMLDivElement>(null)
  const replaying = loading && pendingText === null
  const empty = !replaying && state.items.length === 0 && !state.running && pendingText === null

  useEffect(() => {
    const log = logRef.current
    if (log) log.scrollTop = log.scrollHeight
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

      <div ref={logRef} className={styles.log} role="log" aria-live="polite">
        {replaying ? (
          <p className={styles.working} role="status">
            <span className={styles.dot} aria-hidden="true" />
            Loading this chat…
          </p>
        ) : empty ? (
          <div className={styles.empty}>
            <p className={styles.emptyTitle}>
              Research a prospect, size up the competition, find the right person, write the first
              email and follow up
            </p>
            <p className={styles.emptyText}>
              Name a company. A-SDR plans the research, searches the web and writes a brief on
              whether SSI's software services fit, with a source behind every fact. Ask who SSI
              competes with and its Competitor Analyst shows the likely rivals and how SSI wins.
              When the fit is there, its Lead Finder finds a decision-maker and checks them on the
              web, and its Emailer writes the cold email and sends it to Sandbox mail, never to a
              real inbox. Ask for a follow-up later and A-SDR sets a timer: when it's due, the bell
              by Connected lets you run it.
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
          </div>
        ) : (
          <>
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
                      canRun={(timers?.canRun ?? false) && !busy}
                      runningId={timers?.runningId ?? null}
                      now={timers?.now ?? 0}
                      onRun={(timer) => timers?.onRun(timer)}
                      onOpenChat={(chatId) => timers?.onOpenChat(chatId)}
                    />
                  )
                case 'notice':
                  return (
                    <p key={item.id} className={styles.notice}>
                      {item.text}
                    </p>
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
        <p className={styles.error} role="alert">
          {error}
        </p>
      )}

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
      <p className={styles.privacy}>
        Chats, leads and Sandbox mail are visible to every visitor: don't enter personal data; use
        made-up addresses.
      </p>
    </section>
  )
}
