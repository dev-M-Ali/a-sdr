import { describe, expect, it } from 'vitest'
import type { Handoff, ToolCall } from '../../chat/events'
import { graphModel, nowLine, type GraphInput } from './graphModel'

const input = (over: Partial<GraphInput> = {}): GraphInput => ({
  running: false,
  writing: false,
  plan: [],
  tools: [],
  handoffs: [],
  ...over,
})

const call = (n: number, tool: string, agent: string, over: Partial<ToolCall> = {}): ToolCall => ({
  callId: `t${n}`,
  tool,
  agent,
  summary: `${tool} ${n}`,
  status: 'ok',
  result: '5 results',
  ...over,
})

const handoff = (n: number, agent: string, over: Partial<Handoff> = {}): Handoff => ({
  callId: `h${n}`,
  agent,
  job: `Job ${n}`,
  status: 'ok',
  result: `Result ${n}`,
  ...over,
})

const agent = (model: ReturnType<typeof graphModel>, id: string) => {
  const node = model.agents.find((a) => a.def.id === id)
  if (!node) throw new Error(`no ${id}`)
  return node
}

describe('graphModel', () => {
  it('starts with every built agent idle and its tools at ×0', () => {
    const model = graphModel(input())
    expect(model.agents.map((a) => a.def.id)).toEqual([
      'lead_finder',
      'competitor_analyst',
      'emailer',
    ])
    for (const node of model.agents) expect(node.state).toBe('idle')
    expect(agent(model, 'lead_finder').chips.map((c) => [c.tool, c.count])).toEqual([
      ['lead_lookup', 0],
      ['web_search', 0],
    ])
    expect(agent(model, 'emailer').chips).toEqual([])
    expect(model.orchestrator.chips.map((c) => [c.tool, c.count])).toEqual([['web_search', 0]])
    expect(model.timers.used).toBe(false)
    expect(nowLine(input())).toBeNull()
  })

  it('counts each tool per agent, latest call first, and marks a running call', () => {
    const model = graphModel(
      input({
        running: true,
        tools: [
          call(1, 'web_search', 'main'),
          call(2, 'web_search', 'competitor_analyst'),
          call(3, 'web_search', 'competitor_analyst', { status: 'working', result: undefined }),
          call(4, 'lead_lookup', 'lead_finder'),
        ],
        handoffs: [handoff(1, 'competitor_analyst', { status: 'working', result: undefined })],
      }),
    )
    const [search] = agent(model, 'competitor_analyst').chips
    expect(search).toMatchObject({ tool: 'web_search', count: 2, running: true, failed: false })
    expect(search.calls.map((c) => c.callId)).toEqual(['t3', 't2'])
    expect(agent(model, 'lead_finder').chips[0]).toMatchObject({ tool: 'lead_lookup', count: 1 })
    expect(model.orchestrator.chips[0].count).toBe(1)
  })

  it('counts a failed call and marks its chip', () => {
    const model = graphModel(
      input({ tools: [call(1, 'web_search', 'lead_finder', { status: 'failed' })] }),
    )
    expect(agent(model, 'lead_finder').chips[1]).toMatchObject({ count: 1, failed: true })
  })

  it('keeps one node per agent: a second job updates it and counts the jobs', () => {
    const model = graphModel(
      input({ handoffs: [handoff(1, 'emailer'), handoff(2, 'emailer', { job: 'Write to Paya' })] }),
    )
    const emailer = agent(model, 'emailer')
    expect(emailer).toMatchObject({ state: 'ok', jobs: 2, job: 'Write to Paya', result: 'Result 2' })
  })

  it('shows a tool it did not know as an extra chip', () => {
    const model = graphModel(input({ tools: [call(1, 'page_reader', 'competitor_analyst')] }))
    expect(agent(model, 'competitor_analyst').chips.map((c) => c.tool)).toEqual([
      'web_search',
      'page_reader',
    ])
  })

  it('draws schedule_timer on the Timers node, not among the orchestrator chips', () => {
    const model = graphModel(
      input({ tools: [call(1, 'schedule_timer', 'main', { summary: 'Follow up with Sam' })] }),
    )
    expect(model.timers.used).toBe(true)
    expect(model.timers.chips[0]).toMatchObject({ tool: 'schedule_timer', count: 1 })
    expect(model.orchestrator.chips.map((c) => c.tool)).toEqual(['web_search'])
  })

  it("lights the orchestrator only while no subagent works, and names its plan step", () => {
    const plan = [
      { title: 'Research', status: 'done' as const },
      { title: 'Find a decision-maker', status: 'doing' as const },
      { title: 'Write', status: 'pending' as const },
    ]
    const own = input({ running: true, plan })
    expect(graphModel(own).orchestrator).toMatchObject({ active: true, sub: 'plan step 2 of 3' })
    expect(nowLine(own)).toBe('Find a decision-maker')
    const delegated = input({
        running: true,
        plan,
        handoffs: [handoff(1, 'lead_finder', { status: 'working', result: undefined })],
        tools: [call(1, 'lead_lookup', 'lead_finder', { status: 'working', summary: 'Looking up' })],
      })
    expect(graphModel(delegated).orchestrator.active).toBe(false)
    expect(nowLine(delegated)).toBe('Lead Finder: Looking up')
    expect(graphModel(input()).orchestrator).toMatchObject({ active: false, sub: 'plans the work' })
  })
})
