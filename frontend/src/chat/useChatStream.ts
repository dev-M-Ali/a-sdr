import { useEffect, useReducer } from 'react'
import { eventsUrl } from './client'
import { chatReducer, initialChatState, type PublicEvent } from './events'
import { playbackSteps } from './playback'

interface Options {
  EventSourceImpl?: typeof EventSource
  retryMs?: number
  /** False until the backend is awake, so a cold start doesn't push the retries out to 60 s. */
  enabled?: boolean
  /** The recorded run (D-057): the graph sums every turn and the saved events play back paced. */
  recorded?: boolean
}

/**
 * Follows one chat's events (D-042). Reconnects itself with the last saved id rather than using
 * EventSource's own retry, whose `Last-Event-ID` header would need a CORS preflight.
 */
export function useChatStream(
  chatId: string | null,
  {
    EventSourceImpl = globalThis.EventSource,
    retryMs = 2_000,
    enabled = true,
    recorded = false,
  }: Options = {},
) {
  const [state, dispatch] = useReducer(chatReducer, initialChatState)

  useEffect(() => {
    dispatch({ type: 'reset', sumTurns: recorded })
    if (!chatId || !enabled || !EventSourceImpl) return
    let source: EventSource | null = null
    let timer: ReturnType<typeof setTimeout> | undefined
    let closed = false
    let lastId = 0
    let delay = retryMs
    // The playback: steps waiting for their time. Applying every step that is due, rather than
    // one per tick, lets a background tab (whose timers the browser slows) catch up on return.
    const queue: { event: PublicEvent; due: number }[] = []
    let playTimer: ReturnType<typeof setTimeout> | undefined
    let nextDue = 0

    const play = () => {
      playTimer = undefined
      if (closed) return
      const now = Date.now()
      let step = queue[0]
      while (step && step.due <= now) {
        queue.shift()
        dispatch({ type: 'event', event: step.event })
        step = queue[0]
      }
      if (step) playTimer = setTimeout(play, step.due - now)
    }

    const enqueue = (event: PublicEvent) => {
      for (const step of playbackSteps(event)) {
        const due = Math.max(nextDue, Date.now())
        queue.push({ event: step.event, due })
        nextDue = due + step.waitMs
      }
      if (playTimer === undefined) play()
    }

    const open = () => {
      source = new EventSourceImpl(eventsUrl(chatId, lastId))
      source.onmessage = (message: MessageEvent<string>) => {
        delay = retryMs
        let event: PublicEvent
        try {
          event = JSON.parse(message.data) as PublicEvent
        } catch {
          return
        }
        if (typeof event.id === 'number') lastId = Math.max(lastId, event.id)
        if (recorded) enqueue(event)
        else dispatch({ type: 'event', event })
      }
      source.onerror = () => {
        source?.close()
        if (closed) return
        // Backs off, so a tab left on a missing chat or a sleeping server stays cheap.
        timer = setTimeout(open, delay)
        delay = Math.min(delay * 2, 60_000)
      }
    }

    open()
    return () => {
      closed = true
      source?.close()
      clearTimeout(timer)
      clearTimeout(playTimer)
      queue.length = 0
    }
  }, [chatId, enabled, EventSourceImpl, retryMs, recorded])

  return state
}
