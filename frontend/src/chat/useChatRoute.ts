import { useCallback, useEffect, useState } from 'react'

const CHAT = /^#\/chat\/([0-9a-f-]{36})$/i
const OUTBOX = /^#\/outbox\/?$/i

/** What the hash shows: a chat (`#/chat/<id>`), the outbox (`#/outbox`) or a new chat (`#/`). */
export type Route = { page: 'chat'; chatId: string | null } | { page: 'outbox' }

function readRoute(): Route {
  const hash = window.location.hash
  if (OUTBOX.test(hash)) return { page: 'outbox' }
  return { page: 'chat', chatId: CHAT.exec(hash)?.[1] ?? null }
}

/** The page lives in the URL hash, so a refresh reopens the same chat or the outbox. */
export function useChatRoute(): {
  route: Route
  openChat: (chatId: string | null) => void
  openOutbox: () => void
} {
  const [route, setRoute] = useState<Route>(readRoute)

  useEffect(() => {
    const onChange = () => setRoute(readRoute())
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])

  const openChat = useCallback((next: string | null) => {
    window.location.hash = next ? `#/chat/${next}` : '#/'
    setRoute({ page: 'chat', chatId: next })
  }, [])

  const openOutbox = useCallback(() => {
    window.location.hash = '#/outbox'
    setRoute({ page: 'outbox' })
  }, [])

  return { route, openChat, openOutbox }
}
