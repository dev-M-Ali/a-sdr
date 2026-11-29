import type { AgentSlot } from './agents'

/**
 * The star's fixed layout, in stage units (pure). The stage is 480 wide, the space inside the
 * graph panel on a 13" laptop with the sidebar open; it is scaled to fit and zoomed from there.
 * graphGeometry.test.ts proves that every arrow meets the ring and its card and that nothing
 * overlaps; change a number here and the tests say whether the layout still holds.
 */

export interface Point {
  x: number
  y: number
}

export interface Box {
  x: number
  y: number
  w: number
  h: number
}

export interface Segment {
  from: Point
  to: Point
}

export type Align = 'left' | 'right' | 'center'

/** A row of tool chips; its box is the room the chips may take. */
export interface ChipRow extends Box {
  align: Align
  /** Popovers open upward from rows near the bottom of the stage. */
  up?: boolean
}

export interface Label extends Box {
  align: Align
}

export interface SlotLayout {
  card: Box
  /** Where the spoke from the centre meets the card. */
  anchor: Point
  /** The first chip row takes the first tool, the second (if any) the rest. */
  chipRows: ChipRow[]
  labels: { job: Label; result: Label }
}

export const STAGE = { width: 480, height: 548 }
export const CENTER: Point = { x: 240, y: 340 }
export const RING_RADIUS = 68
export const HUB: Box = { x: 178, y: 314, w: 124, h: 52 }
/** The job and result arrows of a pair sit this far either side of their spoke. */
export const PAIR_OFFSET = 7
export const CHIP_HEIGHT = 24
const CARD = { w: 168, h: 50 }
const LABEL_HEIGHT = 30

export const SLOTS: Record<AgentSlot, SlotLayout> = {
  top: {
    card: { x: 156, y: 8, ...CARD },
    anchor: { x: 240, y: 58 },
    // Either side of the vertical arrows, as in artboard F.
    chipRows: [
      { x: 81, y: 66, w: 144, h: CHIP_HEIGHT, align: 'right' },
      { x: 255, y: 66, w: 144, h: CHIP_HEIGHT, align: 'left' },
    ],
    labels: {
      job: { x: 95, y: 100, w: 130, h: LABEL_HEIGHT, align: 'right' },
      result: { x: 255, y: 100, w: 130, h: LABEL_HEIGHT, align: 'left' },
    },
  },
  upperLeft: {
    card: { x: 6, y: 160, ...CARD },
    anchor: { x: 150, y: 210 },
    chipRows: [{ x: 6, y: 218, w: 140, h: CHIP_HEIGHT, align: 'left' }],
    labels: {
      job: { x: 6, y: 250, w: 150, h: LABEL_HEIGHT, align: 'left' },
      result: { x: 6, y: 282, w: 150, h: LABEL_HEIGHT, align: 'left' },
    },
  },
  upperRight: {
    card: { x: 306, y: 160, ...CARD },
    anchor: { x: 330, y: 210 },
    chipRows: [{ x: 334, y: 218, w: 140, h: CHIP_HEIGHT, align: 'right' }],
    labels: {
      job: { x: 324, y: 250, w: 150, h: LABEL_HEIGHT, align: 'right' },
      result: { x: 324, y: 282, w: 150, h: LABEL_HEIGHT, align: 'right' },
    },
  },
}

/** The light "Timers" tool node (lower left); lower right is kept for M7's agent. */
export const TIMERS = {
  card: { x: 24, y: 452, w: 128, h: 40 } as Box,
  anchor: { x: 120, y: 452 } as Point,
  chipRow: { x: 24, y: 500, w: 170, h: CHIP_HEIGHT, align: 'left', up: true } as ChipRow,
}

/** The orchestrator's own chips hang below its ring on a short stem. */
export const ORCHESTRATOR_CHIPS: ChipRow = {
  x: 176,
  y: 420,
  w: 128,
  h: CHIP_HEIGHT,
  align: 'center',
  up: true,
}
export const STEM: Segment = {
  from: { x: CENTER.x, y: CENTER.y + RING_RADIUS },
  to: { x: CENTER.x, y: ORCHESTRATOR_CHIPS.y },
}

/** Where a line from `origin` along unit vector `u` enters the box, or null if it misses. */
function enterBox(origin: Point, u: Point, box: Box): number | null {
  let near = -Infinity
  let far = Infinity
  for (const [o, d, lo, hi] of [
    [origin.x, u.x, box.x, box.x + box.w],
    [origin.y, u.y, box.y, box.y + box.h],
  ]) {
    if (Math.abs(d) < 1e-9) {
      if (o < lo || o > hi) return null
      continue
    }
    const t1 = (lo - o) / d
    const t2 = (hi - o) / d
    near = Math.max(near, Math.min(t1, t2))
    far = Math.min(far, Math.max(t1, t2))
  }
  return near <= far && near > 0 ? near : null
}

/**
 * The spoke from the ring to a card, shifted `offset` along its normal: it starts exactly on the
 * ring and ends exactly on the card's border.
 */
export function spoke(card: Box, anchor: Point, offset = 0): Segment {
  const dx = anchor.x - CENTER.x
  const dy = anchor.y - CENTER.y
  const len = Math.hypot(dx, dy)
  const u = { x: dx / len, y: dy / len }
  const n = { x: -u.y, y: u.x }
  const origin = { x: CENTER.x + n.x * offset, y: CENTER.y + n.y * offset }
  const start = Math.sqrt(RING_RADIUS ** 2 - offset ** 2)
  const end = enterBox(origin, u, card) ?? len
  const at = (t: number) => ({ x: origin.x + u.x * t, y: origin.y + u.y * t })
  return { from: at(start), to: at(end) }
}

/**
 * A job arrow out to the card and a result arrow back to the ring. Facing outwards from the hub,
 * the job arrow is on the left, so the top slot's job label (left) sits beside it, as in F.
 */
export function arrowPair(slot: SlotLayout): { job: Segment; result: Segment } {
  const job = spoke(slot.card, slot.anchor, -PAIR_OFFSET)
  const back = spoke(slot.card, slot.anchor, PAIR_OFFSET)
  return { job, result: { from: back.to, to: back.from } }
}
