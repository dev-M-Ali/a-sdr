import { describe, expect, it } from 'vitest'
import type { PublicEvent } from './events'
import { playbackSteps, TYPE_CHARS } from './playback'

const message = (text: string, runId: string | null = 'r1'): PublicEvent => ({
  id: 9,
  run_id: runId,
  type: 'message',
  text,
  partial: false,
})

describe('playbackSteps', () => {
  it('types a reply out in chunks that rejoin to its text, then lands the reply', () => {
    const text = 'Gymshark sells fitness apparel worldwide.'
    const steps = playbackSteps(message(text))
    const typed = steps.slice(0, -1).map((s) => s.event)
    expect(typed).toHaveLength(Math.ceil(text.length / TYPE_CHARS))
    expect(typed.every((e) => e.type === 'text_delta' && e.run_id === 'r1')).toBe(true)
    expect(typed.map((e) => (e.type === 'text_delta' ? e.text : '')).join('')).toBe(text)
    expect(steps.at(-1)!.event.type).toBe('message')
  })

  it('never splits an emoji across chunks', () => {
    const steps = playbackSteps(message('Hi 👋🏽 there 💪 team'))
    const chunks = steps.slice(0, -1).map((s) => (s.event.type === 'text_delta' ? s.event.text : ''))
    const loneSurrogate = /[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/
    expect(chunks.some((c) => loneSurrogate.test(c))).toBe(false)
    expect(chunks.join('')).toBe('Hi 👋🏽 there 💪 team')
  })

  it('lands a reply without a run id in one step', () => {
    expect(playbackSteps(message('Done.', null))).toHaveLength(1)
  })

  it('gives other events one step with their pause, and unknown types a short one', () => {
    const handoff: PublicEvent = {
      id: 2,
      run_id: 'r1',
      type: 'handoff_started',
      call_id: 'h1',
      agent: 'emailer',
      summary: 'Write to Ben',
    }
    expect(playbackSteps(handoff)).toEqual([{ event: handoff, waitMs: 1200 }])
    const unknown = { id: 3, run_id: 'r1', type: 'something_new' } as unknown as PublicEvent
    expect(playbackSteps(unknown)).toEqual([{ event: unknown, waitMs: 300 }])
  })

  it('plays the recording in about a minute', () => {
    const counts: [PublicEvent['type'], number][] = [
      ['user_message', 5],
      ['run_started', 5],
      ['plan', 2],
      ['tool_started', 8],
      ['tool_finished', 8],
      ['handoff_started', 5],
      ['handoff_finished', 5],
      ['brief', 1],
      ['leads', 1],
      ['competitors', 2],
      ['email', 2],
      ['timer', 1],
      ['writing', 1],
      ['run_finished', 5],
    ]
    const events = counts.flatMap(([type, n]) =>
      Array.from({ length: n }, () => ({ id: 1, run_id: 'r1', type }) as unknown as PublicEvent),
    )
    for (const length of [282, 948, 502, 220, 128]) events.push(message('x'.repeat(length)))
    const totalMs = events.flatMap(playbackSteps).reduce((sum, s) => sum + s.waitMs, 0)
    expect(totalMs).toBeGreaterThan(50_000)
    expect(totalMs).toBeLessThan(75_000)
  })
})
