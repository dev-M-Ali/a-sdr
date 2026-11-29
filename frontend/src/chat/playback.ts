import type { PublicEvent } from './events'

/** The wait after each event in the recorded run's playback (D-057): about a minute in all. */
const PAUSE_MS: Partial<Record<PublicEvent['type'], number>> = {
  user_message: 1200,
  run_started: 300,
  plan: 1200,
  tool_started: 700,
  tool_finished: 500,
  handoff_started: 1200,
  handoff_finished: 800,
  brief: 1500,
  leads: 1500,
  competitors: 1500,
  email: 1500,
  timer: 1500,
  writing: 300,
  message: 100,
  // The pause after a reply sits here, so no working line shows between a reply and its run's end.
  run_finished: 1700,
}
const OTHER_PAUSE_MS = 300
export const TYPE_CHARS = 6
export const TYPE_TICK_MS = 50

export interface PlaybackStep {
  event: PublicEvent
  waitMs: number
}

/** One saved event as timed steps: a reply is typed out (as a live run streams it), then lands. */
export function playbackSteps(event: PublicEvent): PlaybackStep[] {
  const landed = { event, waitMs: PAUSE_MS[event.type] ?? OTHER_PAUSE_MS }
  if (event.type !== 'message' || !event.run_id || typeof event.text !== 'string') return [landed]
  const runId = event.run_id
  const chars = Array.from(event.text) // by code point, so an emoji is never split
  const typed: PlaybackStep[] = []
  for (let i = 0; i < chars.length; i += TYPE_CHARS) {
    const text = chars.slice(i, i + TYPE_CHARS).join('')
    typed.push({ event: { type: 'text_delta', run_id: runId, text }, waitMs: TYPE_TICK_MS })
  }
  return [...typed, landed]
}
