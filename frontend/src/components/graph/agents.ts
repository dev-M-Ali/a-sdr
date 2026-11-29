/**
 * The agents the graph draws, each in its fixed slot of the star (ui.md, "Layout"; D-025).
 * A new subagent is one line here plus its slot in graphGeometry.ts.
 */

export type AgentSlot = 'top' | 'upperLeft' | 'upperRight'

export interface SubagentDef {
  id: string
  name: string
  slot: AgentSlot
  /** Its tools, in chip order; each shows as a chip (×0 until called). */
  tools: string[]
}

export const SUBAGENTS: SubagentDef[] = [
  { id: 'lead_finder', name: 'Lead Finder', slot: 'top', tools: ['lead_lookup', 'web_search'] },
  {
    id: 'competitor_analyst',
    name: 'Competitor Analyst',
    slot: 'upperLeft',
    tools: ['web_search'],
  },
  { id: 'emailer', name: 'Emailer', slot: 'upperRight', tools: [] },
  // lowerRight: the Social Media Creator (M7), hidden until it is built (principle 6).
]

/** The orchestrator's own tools, other than the timers tool (which has its own node). */
export const ORCHESTRATOR_TOOLS = ['web_search']

/** The main agent's timers tool (M5), drawn as the light "Timers" node. */
export const TIMERS_TOOL = 'schedule_timer'

export const agentName = (id: string) => SUBAGENTS.find((a) => a.id === id)?.name ?? id
