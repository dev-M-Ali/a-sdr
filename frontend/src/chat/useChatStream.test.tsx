import { act, renderHook } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useChatStream } from './useChatStream'

class FakeEventSource {
  static instances: FakeEventSource[] = []
  onmessage: ((event: MessageEvent<string>) => void) | null = null
  onerror: (() => void) | null = null
  url: string

  constructor(url: string) {
    this.url = url
    FakeEventSource.instances.push(this)
  }

  emit(event: object) {
    this.onmessage?.(new MessageEvent('message', { data: JSON.stringify(event) }))
  }

  close() {}
}

const EventSourceImpl = FakeEventSource as unknown as typeof EventSource
const turn = [
  { id: 1, run_id: 'r1', type: 'user_message', text: 'Research Gymshark' },
  { id: 2, run_id: 'r1', type: 'run_started' },
  { id: 3, run_id: 'r1', type: 'message', text: 'Gymshark is a fitness brand.', partial: false },
  { id: 4, run_id: 'r1', type: 'run_finished', status: 'done' },
]
const advance = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms))

describe('useChatStream', () => {
  beforeEach(() => {
    FakeEventSource.instances = []
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('applies a live chat at once', () => {
    const { result } = renderHook(() => useChatStream('c1', { EventSourceImpl }))
    act(() => turn.forEach((e) => FakeEventSource.instances[0]!.emit(e)))
    expect(result.current.items.map((i) => i.kind)).toEqual(['user', 'assistant'])
    expect(result.current.running).toBe(false)
  })

  it('plays a recorded chat back step by step, typing the reply out', async () => {
    const { result } = renderHook(() => useChatStream('c1', { EventSourceImpl, recorded: true }))
    act(() => turn.forEach((e) => FakeEventSource.instances[0]!.emit(e)))
    expect(result.current.items.map((i) => i.kind)).toEqual(['user'])
    expect(result.current.running).toBe(true)

    await advance(1_500) // past the user message's and run_started's pauses
    expect(result.current.streaming.length).toBeGreaterThan(0)
    expect(result.current.streaming.length).toBeLessThan(turn[2]!.text!.length)
    expect(result.current.items.map((i) => i.kind)).toEqual(['user'])

    await advance(5_000)
    expect(result.current.items.map((i) => i.kind)).toEqual(['user', 'assistant'])
    expect(result.current.streaming).toBe('')
    expect(result.current.running).toBe(false)
  })

  it('catches up at once after the clock jumps, as in a throttled background tab', async () => {
    const { result } = renderHook(() => useChatStream('c1', { EventSourceImpl, recorded: true }))
    act(() => turn.forEach((e) => FakeEventSource.instances[0]!.emit(e)))
    vi.setSystemTime(Date.now() + 60_000) // the browser holds the timer back a minute
    await advance(1_200) // then it fires: every overdue step applies at once
    expect(vi.getTimerCount()).toBe(0)
    expect(result.current.items.map((i) => i.kind)).toEqual(['user', 'assistant'])
    expect(result.current.running).toBe(false)
  })

  it('stops the playback when another chat opens, so none of it reaches that chat', async () => {
    const { result, rerender } = renderHook(
      ({ chatId, recorded }) => useChatStream(chatId, { EventSourceImpl, recorded }),
      { initialProps: { chatId: 'rec', recorded: true } },
    )
    act(() => turn.forEach((e) => FakeEventSource.instances[0]!.emit(e)))
    rerender({ chatId: 'live', recorded: false })
    await advance(60_000)
    expect(result.current.items).toEqual([])
    act(() =>
      FakeEventSource.instances.at(-1)!.emit({ id: 1, run_id: 'x', type: 'user_message', text: 'Hi' }),
    )
    expect(result.current.items.map((i) => (i.kind === 'user' ? i.text : i.kind))).toEqual(['Hi'])
  })

  it('reconnects mid-playback after the last event received, and plays on', async () => {
    const { result } = renderHook(() =>
      useChatStream('c1', { EventSourceImpl, recorded: true, retryMs: 100 }),
    )
    const first = FakeEventSource.instances[0]!
    act(() => turn.slice(0, 2).forEach((e) => first.emit(e)))
    act(() => first.onerror?.())
    await advance(100)
    const second = FakeEventSource.instances.at(-1)!
    expect(second).not.toBe(first)
    expect(second.url).toContain('after=2')
    act(() => turn.slice(2).forEach((e) => second.emit(e)))
    await advance(10_000)
    expect(result.current.items.map((i) => i.kind)).toEqual(['user', 'assistant'])
    expect(result.current.running).toBe(false)
  })

  it('leaves no timer running after unmounting mid-playback', () => {
    const { unmount } = renderHook(() => useChatStream('c1', { EventSourceImpl, recorded: true }))
    act(() => turn.forEach((e) => FakeEventSource.instances[0]!.emit(e)))
    expect(vi.getTimerCount()).toBeGreaterThan(0)
    unmount()
    expect(vi.getTimerCount()).toBe(0)
  })
})
