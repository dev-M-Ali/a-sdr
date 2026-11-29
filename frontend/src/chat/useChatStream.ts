import { useEffect, useReducer } from 'react'
import { eventsUrl } from './client'
import { chatReducer, initialChatState, type PublicEvent } from './events'

interface Options {
  EventSourceImpl?: typeof EventSource
  retryMs?: number
  /** False until the backend is awake, so a cold start doesn't push the retries out to 60 s. */
  enabled?: boolean
  /** The recorded run (D-057): the graph sums every turn. */
  sumTurns?: boolean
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
    sumTurns = false,
  }: Options = {},
) {
  const [state, dispatch] = useReducer(chatReducer, initialChatState)

  useEffect(() => {
    dispatch({ type: 'reset', sumTurns })
    if (!chatId || !enabled || !EventSourceImpl) return
    let source: EventSource | null = null
    let timer: ReturnType<typeof setTimeout> | undefined
    let closed = false
    let lastId = 0
    let delay = retryMs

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
        dispatch({ type: 'event', event })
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
    }
  }, [chatId, enabled, EventSourceImpl, retryMs, sumTurns])

  return state
}
