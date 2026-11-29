import { act, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'

const CHAT = '0b6f2c1e-1111-4222-8333-944455556666'

class FakeEventSource {
  static instances: FakeEventSource[] = []
  onmessage: ((event: MessageEvent<string>) => void) | null = null
  onerror: (() => void) | null = null
  closed = false
  url: string

  constructor(url: string) {
    this.url = url
    FakeEventSource.instances.push(this)
  }

  emit(event: object) {
    this.onmessage?.(new MessageEvent('message', { data: JSON.stringify(event) }))
  }

  close() {
    this.closed = true
  }
}

const json = (body: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(body), { status }))

const RECORDED = {
  id: CHAT,
  title: 'Research Gymshark',
  created_at: '2026-11-30T08:00:00Z',
  recorded: 'Gymshark: research to follow-up',
}

function backend(
  overrides: { post?: () => Promise<Response>; search?: boolean; chats?: unknown[] } = {},
) {
  return vi.fn((url: string, init?: RequestInit) => {
    if (url.endsWith('/health')) {
      return json({ status: 'ok', search: overrides.search ? 'configured' : 'missing' })
    }
    if (url.endsWith('/api/chats') && init?.method === 'POST') {
      return overrides.post ? overrides.post() : json({ chat_id: CHAT, run_id: 'r1' }, 202)
    }
    if (url.endsWith('/api/chats')) return json(overrides.chats ?? [])
    if (url.endsWith('/api/timers')) return json([])
    return Promise.reject(new TypeError('unexpected request'))
  })
}

const renderApp = () =>
  render(<App EventSourceImpl={FakeEventSource as unknown as typeof EventSource} />)

describe('App', () => {
  beforeEach(() => {
    FakeEventSource.instances = []
    window.location.hash = ''
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('explains the wait while the backend wakes, with sending disabled, then connects', async () => {
    vi.useFakeTimers()
    let awake = false
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) =>
        !awake
          ? Promise.reject(new TypeError('Failed to fetch'))
          : url.endsWith('/health')
            ? json({ status: 'ok' })
            : json([]),
      ),
    )
    renderApp()
    expect(screen.getByRole('heading', { name: 'A-SDR' })).toBeTruthy()
    expect(screen.getByRole('status').textContent).toContain('Waking up the agents')
    fireEvent.change(screen.getByRole('textbox', { name: 'Message A-SDR' }), {
      target: { value: 'Research Example Co' },
    })
    expect((screen.getByRole('button', { name: 'Send' }) as HTMLButtonElement).disabled).toBe(true)
    // No timers bell (so no Run) until the backend answers (M5-T8).
    expect(screen.queryByRole('button', { name: /timer/i })).toBeNull()

    awake = true
    await act(() => vi.advanceTimersByTimeAsync(3_000))
    expect(screen.getByText('Connected')).toBeTruthy()
    expect(screen.getByRole('button', { name: /timer/i })).toBeTruthy()
    expect((screen.getByRole('button', { name: 'Send' }) as HTMLButtonElement).disabled).toBe(false)
  })

  it('opens a chat link once the backend is awake, loading until its events arrive', async () => {
    vi.useFakeTimers()
    window.location.hash = `#/chat/${CHAT}`
    let awake = false
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string) =>
        !awake
          ? Promise.reject(new TypeError('Failed to fetch'))
          : url.endsWith('/health')
            ? json({ status: 'ok' })
            : json([]),
      ),
    )
    renderApp()
    expect(FakeEventSource.instances).toHaveLength(0) // no stream into a sleeping backend
    expect(screen.getByText('Loading this chat…')).toBeTruthy()
    expect(screen.queryByText('Research a prospect for SSI')).toBeNull()

    awake = true
    await act(() => vi.advanceTimersByTimeAsync(3_000))
    const stream = FakeEventSource.instances.at(-1)!
    expect(stream.url).toContain(`/api/chats/${CHAT}/events`)
    act(() => stream.emit({ id: 1, run_id: 'r1', type: 'user_message', text: 'Earlier question' }))
    expect(screen.getByText('Earlier question')).toBeTruthy()
    expect(screen.queryByText('Loading this chat…')).toBeNull()
  })

  it('sends a message, opens the chat and follows its run live', async () => {
    const fetchMock = backend()
    vi.stubGlobal('fetch', fetchMock)
    renderApp()
    await act(async () => {})
    expect(screen.getByText('Connected')).toBeTruthy()

    fireEvent.change(screen.getByRole('textbox', { name: 'Message A-SDR' }), {
      target: { value: 'What does SSI do?' },
    })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    })
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ text: 'What does SSI do?' })
    expect(window.location.hash).toBe(`#/chat/${CHAT}`)

    // Echoed at once, before the run reports back.
    expect(screen.getByText('What does SSI do?')).toBeTruthy()
    expect(screen.getByText('Starting…')).toBeTruthy()

    const stream = FakeEventSource.instances.at(-1)!
    expect(stream.url).toContain(`/api/chats/${CHAT}/events?after=0`)
    act(() => {
      stream.emit({ id: 1, run_id: 'r1', type: 'user_message', text: 'What does SSI do?' })
      stream.emit({ id: 2, run_id: 'r1', type: 'run_started' })
      stream.emit({ id: 3, run_id: 'r1', type: 'plan', steps: [{ title: 'Answer it', status: 'doing' }] })
      stream.emit({ type: 'text_delta', run_id: 'r1', text: 'SSI builds ' })
    })
    expect(screen.getByText('SSI builds')).toBeTruthy()
    expect(screen.getByText('Answer it')).toBeTruthy()
    expect(screen.getAllByText('What does SSI do?')).toHaveLength(1) // the echo gave way
    expect(screen.queryByText('Starting…')).toBeNull()
    expect((screen.getByRole('button', { name: 'Send' }) as HTMLButtonElement).disabled).toBe(true)

    act(() => {
      stream.emit({ id: 4, run_id: 'r1', type: 'message', text: 'SSI builds software.', partial: false })
      stream.emit({ id: 5, run_id: 'r1', type: 'run_finished', status: 'done' })
    })
    expect(screen.getByText('SSI builds software.')).toBeTruthy()
    expect(screen.getByRole('textbox', { name: 'Message A-SDR' })).toHaveProperty('value', '')
  })

  it('offers starter companies only when web search is configured', async () => {
    vi.stubGlobal('fetch', backend())
    const { unmount } = renderApp()
    await act(async () => {})
    expect(screen.getByText('Connected')).toBeTruthy()
    expect(screen.queryByRole('button', { name: /^Research / })).toBeNull()
    unmount()

    const fetchMock = backend({ search: true })
    vi.stubGlobal('fetch', fetchMock)
    renderApp()
    await act(async () => {})
    const starters = screen.getAllByRole('button', { name: /^Research / })
    expect(starters).toHaveLength(2)
    await act(async () => {
      fireEvent.click(starters[0])
    })
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST')
    expect(JSON.parse(String(post?.[1]?.body))).toMatchObject({ text: starters[0].textContent })
  })

  it('shows a refusal in plain words and keeps the message', async () => {
    let refuse: (response: Response) => void = () => {}
    vi.stubGlobal(
      'fetch',
      backend({
        post: () => new Promise<Response>((resolve) => (refuse = resolve)),
      }),
    )
    renderApp()
    await act(async () => {})
    fireEvent.change(screen.getByRole('textbox', { name: 'Message A-SDR' }), {
      target: { value: 'Research Example Co' },
    })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    })
    // Echoed while the request is out, and the composer cleared...
    expect(screen.getByText('Starting…')).toBeTruthy()
    expect(screen.getByRole('textbox', { name: 'Message A-SDR' })).toHaveProperty('value', '')
    await act(async () => {
      const body = { error_kind: 'daily_limit', message: "Today's live demo runs are used up." }
      refuse(new Response(JSON.stringify(body), { status: 429 }))
    })
    // ...then, once refused, the echo goes and the message comes back to the composer.
    expect(screen.queryByText('Starting…')).toBeNull()
    expect(screen.getByRole('alert').textContent).toBe("Today's live demo runs are used up.")
    expect(screen.getByRole('textbox', { name: 'Message A-SDR' })).toHaveProperty(
      'value',
      'Research Example Co',
    )
  })

  it('offers the recorded run under the starters and plays it back read-only, every turn summed', async () => {
    vi.useFakeTimers()
    vi.stubGlobal('fetch', backend({ chats: [RECORDED] })) // search off: no starters, still offered
    renderApp()
    await act(async () => {})
    expect(screen.queryByRole('button', { name: /^Research / })).toBeNull()
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: /Watch a recorded run/ }))
    })
    expect(window.location.hash).toBe(`#/chat/${CHAT}`)
    const source = FakeEventSource.instances.at(-1)!
    await act(async () => {
      source.emit({ id: 1, run_id: 'r1', type: 'user_message', text: 'Research Gymshark' })
      source.emit({
        id: 2,
        run_id: 'r1',
        type: 'handoff_started',
        call_id: 'h1',
        agent: 'competitor_analyst',
        summary: 'Rivals for Gymshark',
      })
      source.emit({
        id: 3,
        run_id: 'r1',
        type: 'handoff_finished',
        call_id: 'h1',
        agent: 'competitor_analyst',
        status: 'ok',
        summary: 'ok',
      })
      source.emit({ id: 4, run_id: 'r1', type: 'run_finished', status: 'done' })
      source.emit({ id: 5, run_id: 'r2', type: 'user_message', text: 'Which rival worries you?' })
      source.emit({ id: 6, run_id: 'r2', type: 'run_finished', status: 'done' })
    })
    // It plays back: only the first turn shows at first.
    expect(screen.getByText('Research Gymshark')).toBeTruthy()
    expect(screen.queryByText('Which rival worries you?')).toBeNull()
    await act(() => vi.advanceTimersByTimeAsync(10_000))
    expect(screen.getByText('Which rival worries you?')).toBeTruthy()
    expect(screen.getByText(/replayed without spending budget/)).toBeTruthy()
    expect(screen.queryByRole('textbox', { name: 'Message A-SDR' })).toBeNull()
    expect(screen.getByText(/This recorded run is read-only/)).toBeTruthy()
    // The first turn's handoff still shows after the second turn.
    const analyst = screen.getByRole('group', { name: 'Competitor Analyst' })
    expect(analyst.textContent).toContain('done')
  })

  it('opens a chat link only once the chat list answers, so the recorded run plays from the top', async () => {
    vi.useFakeTimers()
    window.location.hash = `#/chat/${CHAT}`
    let release = () => {}
    const listed = new Promise<void>((resolve) => {
      release = resolve
    })
    const base = backend({ chats: [RECORDED] })
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string, init?: RequestInit) =>
        url.endsWith('/api/chats') && init?.method !== 'POST'
          ? listed.then(() => base(url, init))
          : base(url, init),
      ),
    )
    renderApp()
    await act(() => vi.advanceTimersByTimeAsync(0))
    expect(FakeEventSource.instances).toHaveLength(0)

    await act(async () => release())
    const source = FakeEventSource.instances.at(-1)!
    act(() => {
      source.emit({ id: 1, run_id: 'r1', type: 'user_message', text: 'Research Gymshark' })
      source.emit({ id: 2, run_id: 'r1', type: 'run_finished', status: 'done' })
      source.emit({ id: 3, run_id: 'r2', type: 'user_message', text: 'Which rival worries you?' })
    })
    expect(screen.getByText('Research Gymshark')).toBeTruthy()
    expect(screen.queryByText('Which rival worries you?')).toBeNull()
  })

  it('hides the recorded-run button when there is none, and waits for the chat list', async () => {
    vi.stubGlobal('fetch', backend())
    renderApp()
    expect(
      (screen.getByRole('button', { name: /Watch a recorded run/ }) as HTMLButtonElement).disabled,
    ).toBe(true)
    await act(async () => {})
    expect(screen.queryByRole('button', { name: /Watch a recorded run/ })).toBeNull()
  })

  it('offers the recorded run when a live run is refused for capacity, not for a busy chat', async () => {
    let body = { error_kind: 'daily_limit', message: "Today's live demo runs are used up." }
    vi.stubGlobal(
      'fetch',
      backend({ chats: [RECORDED], post: () => json(body, 429) }),
    )
    renderApp()
    await act(async () => {})
    const send = async () => {
      fireEvent.change(screen.getByRole('textbox', { name: 'Message A-SDR' }), {
        target: { value: 'Research Example Co' },
      })
      await act(async () => {
        fireEvent.click(screen.getByRole('button', { name: 'Send' }))
      })
    }
    await send()
    expect(screen.getByRole('alert').textContent).toContain("Today's live demo runs are used up.")
    expect(screen.getByRole('button', { name: 'Watch a recorded run instead' })).toBeTruthy()

    body = { error_kind: 'input_too_long', message: 'Please keep your message short.' }
    await send()
    expect(screen.getByRole('alert').textContent).toBe('Please keep your message short.')
    expect(screen.queryByRole('button', { name: 'Watch a recorded run instead' })).toBeNull()
  })

  it('offers the recorded run under a live run that failed on budget, and opens it', async () => {
    const other = '7c1d2e3f-aaaa-4bbb-8ccc-dddddddddddd'
    vi.stubGlobal(
      'fetch',
      backend({ chats: [RECORDED], post: () => json({ chat_id: other, run_id: 'r1' }, 202) }),
    )
    renderApp()
    await act(async () => {})
    fireEvent.change(screen.getByRole('textbox', { name: 'Message A-SDR' }), {
      target: { value: 'Research Example Co' },
    })
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Send' }))
    })
    const source = FakeEventSource.instances.at(-1)!
    await act(async () => {
      source.emit({ id: 1, run_id: 'r1', type: 'user_message', text: 'Research Example Co' })
      source.emit({
        id: 2,
        run_id: 'r1',
        type: 'run_finished',
        status: 'failed',
        error_kind: 'budget',
        message: "The demo's AI budget is used up.",
      })
    })
    expect(screen.getByText("The demo's AI budget is used up.")).toBeTruthy()
    await act(async () => {
      fireEvent.click(screen.getByRole('button', { name: 'Watch a recorded run instead' }))
    })
    expect(window.location.hash).toBe(`#/chat/${CHAT}`)
  })

  it('hides the recorded-run button when the chat list fails to load', async () => {
    const base = backend()
    vi.stubGlobal(
      'fetch',
      vi.fn((url: string, init?: RequestInit) =>
        url.endsWith('/api/chats') && init?.method !== 'POST'
          ? json({ error_kind: 'unavailable', message: 'Down.' }, 503)
          : base(url, init),
      ),
    )
    renderApp()
    await act(async () => {})
    expect(screen.queryByRole('button', { name: /Watch a recorded run/ })).toBeNull()
  })

  it('toggles the chats sidebar', async () => {
    vi.stubGlobal('fetch', backend())
    renderApp()
    await act(async () => {})
    const toggle = screen.getByRole('button', { name: 'Hide chats' })
    expect(toggle.getAttribute('aria-expanded')).toBe('true')
    expect(screen.getByRole('complementary', { name: 'Chats' })).toBeTruthy()
    fireEvent.click(toggle)
    expect(screen.queryByRole('complementary', { name: 'Chats' })).toBeNull()
    expect(screen.getByRole('button', { name: 'Show chats' }).getAttribute('aria-expanded')).toBe(
      'false',
    )
  })

  it('never names the model an agent uses (D-032)', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    const { container } = renderApp()
    expect(container.textContent).not.toMatch(/sonnet|haiku|claude/i)
  })
})
