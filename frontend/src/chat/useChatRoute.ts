import { useCallback, useEffect, useState } from 'react'

const ROUTE = /^#\/chat\/([0-9a-f-]{36})$/i

function readRoute(): string | null {
  return ROUTE.exec(window.location.hash)?.[1] ?? null
}

/** The open chat lives in the URL hash (`#/chat/<id>`), so a refresh reopens it. */
export function useChatRoute(): [string | null, (chatId: string | null) => void] {
  const [chatId, setChatId] = useState<string | null>(readRoute)

  useEffect(() => {
    const onChange = () => setChatId(readRoute())
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])

  const open = useCallback((next: string | null) => {
    window.location.hash = next ? `#/chat/${next}` : '#/'
    setChatId(next)
  }, [])

  return [chatId, open]
}
