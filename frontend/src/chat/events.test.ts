import { describe, expect, it } from 'vitest'
import { chatReducer, initialChatState, type ChatState, type PublicEvent } from './events'

const run = 'r1'
const apply = (events: PublicEvent[], state: ChatState = initialChatState) =>
  events.reduce((s, event) => chatReducer(s, { type: 'event', event }), state)

const textRun: PublicEvent[] = [
  { id: 1, run_id: run, type: 'user_message', text: 'What does SSI do?' },
  { id: 2, run_id: run, type: 'run_started' },
  { id: 3, run_id: run, type: 'plan', steps: [{ title: 'Answer', status: 'doing' }] },
  { id: 4, run_id: run, type: 'tool_started', call_id: 'c1', tool: 'web_search', summary: 'q' },
  { type: 'text_delta', run_id: run, text: 'SSI ' },
  { type: 'text_delta', run_id: run, text: 'builds software.' },
]

describe('chatReducer', () => {
  it('follows a run while it streams', () => {
    const state = apply(textRun)
    expect(state.running).toBe(true)
    expect(state.streaming).toBe('SSI builds software.')
    expect(state.plan).toEqual([{ title: 'Answer', status: 'doing' }])
    expect(state.tools).toEqual([
      { callId: 'c1', tool: 'web_search', summary: 'q', status: 'working' },
    ])
    expect(state.items).toEqual([{ kind: 'user', id: 1, text: 'What does SSI do?' }])
  })

  it('ends a run with its message and clears the live text', () => {
    const state = apply([
      ...textRun,
      {
        id: 5,
        run_id: run,
        type: 'tool_finished',
        call_id: 'c1',
        status: 'ok',
        summary: '5 results from 4 sites',
      },
      { id: 6, run_id: run, type: 'message', text: 'SSI builds software.', partial: false },
      { id: 7, run_id: run, type: 'run_finished', status: 'done' },
    ])
    expect(state.running).toBe(false)
    expect(state.streaming).toBe('')
    // The node keeps its query and gains the result.
    expect(state.tools[0]).toMatchObject({ summary: 'q', status: 'ok', result: '5 results from 4 sites' })
    expect(state.items.map((i) => i.kind)).toEqual(['user', 'assistant'])
    expect(state.lastId).toBe(7)
  })

  it('shows a failed run as a notice and marks unfinished tools failed', () => {
    const state = apply([
      ...textRun,
      { id: 5, run_id: run, type: 'message', text: 'SSI', partial: true },
      {
        id: 6,
        run_id: run,
        type: 'run_finished',
        status: 'failed',
        error_kind: 'rate_limit',
        message: 'A-SDR is busy.',
      },
    ])
    expect(state.items.at(-1)).toEqual({ kind: 'notice', id: 6, text: 'A-SDR is busy.' })
    expect(state.items.at(-2)).toMatchObject({ kind: 'assistant', partial: true })
    expect(state.tools[0].status).toBe('failed')
  })

  it('keeps its place when a run ends without an id (database down at the end)', () => {
    const finished: PublicEvent = {
      run_id: run,
      type: 'run_finished',
      status: 'failed',
      message: 'Try again.',
    }
    const state = apply([...textRun, finished])
    expect(state.lastId).toBe(4)
    expect(state.running).toBe(false)
    expect(state.items.at(-1)).toMatchObject({ kind: 'notice', text: 'Try again.' })
    expect(apply(textRun, state).items).toHaveLength(2) // a later replay adds nothing
  })

  it('ignores events it has already applied (replay after a reconnect)', () => {
    const once = apply(textRun)
    const twice = apply(textRun.filter((e) => e.type !== 'text_delta'), once)
    expect(twice.items).toHaveLength(1)
    expect(twice.tools).toHaveLength(1)
  })

  it('ignores live text for a run that is not running', () => {
    const state = chatReducer(initialChatState, {
      type: 'event',
      event: { type: 'text_delta', run_id: 'other', text: 'x' },
    })
    expect(state.streaming).toBe('')
  })

  it('starts a fresh plan for each new run in the chat', () => {
    const state = apply([
      ...textRun,
      { id: 5, run_id: run, type: 'run_finished', status: 'done' },
      { id: 6, run_id: 'r2', type: 'user_message', text: 'Next' },
    ])
    expect(state.runId).toBe('r2')
    expect(state.plan).toEqual([])
    expect(state.tools).toEqual([])
  })
})
