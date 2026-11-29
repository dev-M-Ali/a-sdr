import type { Handoff, HandoffStatus, PlanStep, ToolCall } from '../../chat/events'
import { ORCHESTRATOR_TOOLS, SUBAGENTS, TIMERS_TOOL, agentName, type SubagentDef } from './agents'

/**
 * What the graph shows, built from the chat state (pure). The reducer clears `tools` and
 * `handoffs` on each new message, so every counter is per run (in the recorded run it sums every
 * turn instead, D-057), and a replay gives the same graph.
 */

export interface GraphInput {
  running: boolean
  writing: boolean
  plan: PlanStep[]
  tools: ToolCall[]
  handoffs: Handoff[]
}

export type NodeState = 'idle' | HandoffStatus

export interface Chip {
  tool: string
  count: number
  running: boolean
  failed: boolean
  /** Latest first. */
  calls: ToolCall[]
}

export interface AgentView {
  def: SubagentDef
  state: NodeState
  /** The latest job and what came back from it. */
  job?: string
  result?: string
  jobs: number
  chips: Chip[]
}

export interface GraphView {
  orchestrator: { active: boolean; sub: string; chips: Chip[] }
  agents: AgentView[]
  timers: { used: boolean; chips: Chip[] }
}

/** One chip per tool: the known tools first (×0 until called), then any other tool seen. */
function chips(calls: ToolCall[], known: string[]): Chip[] {
  const names = [...known]
  for (const call of calls) if (!names.includes(call.tool)) names.push(call.tool)
  return names.map((tool) => {
    const own = calls.filter((call) => call.tool === tool)
    return {
      tool,
      count: own.length,
      running: own.some((call) => call.status === 'working'),
      failed: own.some((call) => call.status === 'failed'),
      calls: [...own].reverse(),
    }
  })
}

/** The latest step, for the "Now:" line; null when no run is going. */
export function nowLine({ running, writing, plan, tools, handoffs }: GraphInput): string | null {
  if (!running) return null
  const handoff = [...handoffs].reverse().find((h) => h.status === 'working')
  if (handoff) {
    const call = [...tools]
      .reverse()
      .find((tool) => tool.agent === handoff.agent && tool.status === 'working')
    return `${agentName(handoff.agent)}: ${call?.summary ?? handoff.job}`
  }
  if (writing) return 'Writing the brief'
  const working = [...tools]
    .reverse()
    .find((tool) => tool.agent === 'main' && tool.status === 'working')
  if (working) return working.summary
  return plan.find((step) => step.status === 'doing')?.title ?? 'Planning the work'
}

export function graphModel({ running, plan, tools, handoffs }: GraphInput): GraphView {
  // Handoffs to an agent this page doesn't know can't happen: the frontend and backend deploy
  // together from one repo. They are left out.
  const agents = SUBAGENTS.map((def): AgentView => {
    const own = handoffs.filter((h) => h.agent === def.id)
    const last = own.at(-1)
    return {
      def,
      state: last?.status ?? 'idle',
      job: last?.job,
      result: last?.result,
      jobs: own.length,
      chips: chips(
        tools.filter((tool) => tool.agent === def.id),
        def.tools,
      ),
    }
  })
  const main = tools.filter((tool) => tool.agent === 'main')
  const timerCalls = main.filter((tool) => tool.tool === TIMERS_TOOL)
  const step = plan.findIndex((s) => s.status === 'doing')
  return {
    orchestrator: {
      active: running && !agents.some((a) => a.state === 'working'),
      sub:
        step >= 0
          ? `plan step ${step + 1} of ${plan.length}`
          : running
            ? 'working'
            : 'plans the work',
      chips: chips(
        main.filter((tool) => tool.tool !== TIMERS_TOOL),
        ORCHESTRATOR_TOOLS,
      ),
    },
    agents,
    timers: { used: timerCalls.length > 0, chips: chips(timerCalls, [TIMERS_TOOL]) },
  }
}
