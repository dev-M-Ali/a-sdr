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
      { callId: 'c1', tool: 'web_search', agent: 'main', summary: 'q', status: 'working' },
    ])
    expect(state.items).toEqual([{ kind: 'user', id: 1, text: 'What does SSI do?' }])
  })

  it("keeps a subagent's tool calls apart and adds its leads card", () => {
    const lead = {
      id: 'L1',
      name: 'Jane Doe',
      first_name: 'Jane',
      position: 'CTO',
      email: 'j•••@acme.example',
      verification_status: 'valid',
      quote: 'said Jane Doe, CTO at Acme',
      source: { id: 'S3', title: 'News', url: 'https://news.example/a', domain: 'news.example', published: null },
    }
    const state = apply([
      ...textRun,
      {
        id: 5,
        run_id: run,
        type: 'tool_started',
        call_id: 'c2',
        tool: 'lead_lookup',
        summary: 'Looking up decision-makers at acme.example',
        agent: 'lead_finder',
      },
      {
        id: 6,
        run_id: run,
        type: 'leads',
        company: 'Acme',
        domain: 'acme.example',
        contacts: [lead],
        check: { candidates: 1, verified: 1 },
      },
    ])
    expect(state.tools.map((t) => t.agent)).toEqual(['main', 'lead_finder'])
    expect(state.items.at(-1)).toEqual({
      kind: 'leads',
      id: 6,
      leads: { company: 'Acme', domain: 'acme.example', contacts: [lead], check: { candidates: 1, verified: 1 } },
    })
  })

  it('adds an updated brief as a new card that says it was updated', () => {
    const brief = {
      company: 'Acme',
      website: 'acme.example',
      about: [],
      signals: [],
      fit: { explanation: 'x', based_on: [], verdict: 'possible' as const, ssi_services: [] },
      angle: '',
      gaps: [],
    }
    const check = { verified: 0, total: 0, removed: [] }
    const state = apply([
      ...textRun,
      { id: 5, run_id: run, type: 'brief', brief, check },
      { id: 6, run_id: run, type: 'brief', brief, check, updated: true },
    ])
    expect(state.items.slice(-2)).toEqual([
      { kind: 'brief', id: 5, brief, check },
      { kind: 'brief', id: 6, brief, check, updated: true },
    ])
  })

  it('adds a battlecard from a competitors event, without the named list', () => {
    const fact = {
      id: 'C1',
      text: 'Builds data platforms.',
      quote: 'Rival One builds data platforms',
      source: { id: 'S7', title: 'About', url: 'https://rival.example', domain: 'rival.example', published: null },
    }
    const battlecard = {
      prospect: 'Acme',
      competitors: [{ name: 'Rival One', website: null, origin: 'found' as const, facts: [fact] }],
      win_points: [{ id: 'W1', text: 'SSI ships IoT and AI together.', basis: ['Smart Pods'] }],
      gaps: [],
      check: { verified: 1, total: 1, removed: [] },
    }
    const state = apply([...textRun, { id: 5, run_id: run, type: 'competitors', named: [], ...battlecard }])
    expect(state.items.at(-1)).toEqual({ kind: 'battlecard', id: 5, battlecard })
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
    expect(state.items.at(-1)).toEqual({
      kind: 'notice',
      id: 6,
      text: 'A-SDR is busy.',
      errorKind: 'rate_limit',
    })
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

  it('follows a handoff to the Emailer and adds its email to the chat', () => {
    const email = {
      to_email: 'sam@example.com',
      to_name: 'Sam',
      company: 'Acme',
      subject: 'Your launch',
      body: 'Hi Sam,',
      from: 'A-SDR for SSI',
    }
    const started = apply([
      ...textRun,
      { id: 5, run_id: run, type: 'handoff_started', call_id: 'h1', agent: 'emailer', summary: 'Write to Sam at Acme' },
    ])
    expect(started.handoffs).toEqual([
      { callId: 'h1', agent: 'emailer', job: 'Write to Sam at Acme', status: 'working' },
    ])
    const done = apply(
      [
        { id: 6, run_id: run, type: 'email', email },
        { id: 7, run_id: run, type: 'handoff_finished', call_id: 'h1', agent: 'emailer', status: 'ok', summary: 'Checks passed' },
      ],
      started,
    )
    expect(done.handoffs[0]).toMatchObject({ status: 'ok', result: 'Checks passed' })
    expect(done.items.at(-1)).toEqual({ kind: 'email', id: 6, email })
  })

  it('marks a handoff still working when the run ends as failed', () => {
    const state = apply([
      ...textRun,
      { id: 5, run_id: run, type: 'handoff_started', call_id: 'h1', agent: 'emailer', summary: 'x' },
      { id: 6, run_id: run, type: 'run_finished', status: 'failed', message: 'Try again.' },
    ])
    expect(state.handoffs[0].status).toBe('failed')
  })

  it('sums every turn of the recorded run, keeps a timer run id and a failure kind (D-057)', () => {
    const events: PublicEvent[] = [
      { id: 1, run_id: 'r1', type: 'user_message', text: 'Research Gymshark' },
      { id: 2, run_id: 'r1', type: 'handoff_started', call_id: 'h1', agent: 'competitor_analyst', summary: 'x' },
      { id: 3, run_id: 'r1', type: 'handoff_finished', call_id: 'h1', agent: 'competitor_analyst', status: 'ok', summary: 'ok' },
      { id: 4, run_id: 'r1', type: 'run_finished', status: 'done' },
      {
        id: 5,
        run_id: 'r2',
        type: 'user_message',
        text: 'Follow up',
        scheduled: { timer_id: 't1', label: 'Follow-up', set_at: null },
      },
      { id: 6, run_id: 'r2', type: 'run_finished', status: 'failed', error_kind: 'budget', message: 'Used up.' },
    ]
    const summed = events.reduce(
      (state, event) => chatReducer(state, { type: 'event', event }),
      chatReducer(initialChatState, { type: 'reset', sumTurns: true }),
    )
    expect(summed.handoffs.map((h) => h.agent)).toEqual(['competitor_analyst'])
    expect(summed.items[1]).toMatchObject({ kind: 'user', scheduled: true, timerId: 't1' })
    expect(summed.items.at(-1)).toMatchObject({ kind: 'notice', errorKind: 'budget' })
    // Any other chat still shows only the latest run.
    expect(apply(events).handoffs).toEqual([])
  })

  it('skips an event type it does not know', () => {
    const unknown = { id: 5, run_id: run, type: 'from_the_future' } as unknown as PublicEvent
    const state = apply([...textRun, unknown])
    expect(state.lastId).toBe(5)
    expect(state.items).toHaveLength(1)
  })
})
