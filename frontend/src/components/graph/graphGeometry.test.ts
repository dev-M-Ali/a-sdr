import { describe, expect, it } from 'vitest'
import {
  CENTER,
  HUB,
  ORCHESTRATOR_CHIPS,
  PAIR_OFFSET,
  RING_RADIUS,
  SLOTS,
  STAGE,
  STEM,
  TIMERS,
  arrowPair,
  spoke,
  type Box,
  type Point,
  type Segment,
} from './graphGeometry'

const slots = Object.entries(SLOTS)
const length = (s: Segment) => Math.hypot(s.to.x - s.from.x, s.to.y - s.from.y)

const onBorder = (p: Point, b: Box) => {
  const inside = p.x >= b.x - 0.5 && p.x <= b.x + b.w + 0.5 && p.y >= b.y - 0.5 && p.y <= b.y + b.h + 0.5
  const edge = Math.min(
    Math.abs(p.x - b.x),
    Math.abs(p.x - b.x - b.w),
    Math.abs(p.y - b.y),
    Math.abs(p.y - b.y - b.h),
  )
  return inside && edge <= 0.5
}

const overlaps = (a: Box, b: Box) =>
  a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h

/** Does the segment cross the box (sampled finely; the boxes are much larger than a step)? */
const crosses = (s: Segment, b: Box) => {
  for (let i = 1; i < 100; i++) {
    const t = i / 100
    const p = { x: s.from.x + (s.to.x - s.from.x) * t, y: s.from.y + (s.to.y - s.from.y) * t }
    if (p.x > b.x && p.x < b.x + b.w && p.y > b.y && p.y < b.y + b.h) return true
  }
  return false
}

const arrows: { name: string; seg: Segment; card: Box }[] = [
  ...slots.flatMap(([name, slot]) => {
    const { job, result } = arrowPair(slot)
    return [
      { name: `${name} job`, seg: job, card: slot.card },
      { name: `${name} result`, seg: { from: result.to, to: result.from }, card: slot.card },
    ]
  }),
  { name: 'timers', seg: spoke(TIMERS.card, TIMERS.anchor), card: TIMERS.card },
]

const boxes: { name: string; box: Box }[] = [
  { name: 'hub', box: HUB },
  { name: 'orchestrator chips', box: ORCHESTRATOR_CHIPS },
  { name: 'timers', box: TIMERS.card },
  { name: 'timers chips', box: TIMERS.chipRow },
  ...slots.flatMap(([name, slot]) => [
    { name: `${name} card`, box: slot.card },
    { name: `${name} job label`, box: slot.labels.job },
    { name: `${name} result label`, box: slot.labels.result },
    ...slot.chipRows.map((row, i) => ({ name: `${name} chips ${i}`, box: row })),
  ]),
]

describe('graph geometry', () => {
  it.each(arrows)('$name starts on the ring, ends on its card and is long enough', ({ seg, card }) => {
    const fromCentre = Math.hypot(seg.from.x - CENTER.x, seg.from.y - CENTER.y)
    expect(fromCentre).toBeCloseTo(RING_RADIUS, 0)
    expect(onBorder(seg.to, card)).toBe(true)
    expect(length(seg)).toBeGreaterThanOrEqual(70)
  })

  it.each(slots)('the %s pair is two parallel arrows 14 apart, job out and result back', (_, slot) => {
    const { job, result } = arrowPair(slot)
    // Distance from the result arrow's start to the job arrow's line.
    const dx = job.to.x - job.from.x
    const dy = job.to.y - job.from.y
    const gap =
      Math.abs(dy * (result.from.x - job.from.x) - dx * (result.from.y - job.from.y)) /
      Math.hypot(dx, dy)
    expect(gap).toBeCloseTo(2 * PAIR_OFFSET, 1)
    expect(onBorder(job.to, slot.card)).toBe(true)
    expect(onBorder(result.from, slot.card)).toBe(true)
  })

  it('keeps every card, chip row and label apart and inside the stage', () => {
    for (const { name, box } of boxes) {
      expect(box.x, name).toBeGreaterThanOrEqual(0)
      expect(box.y, name).toBeGreaterThanOrEqual(0)
      expect(box.x + box.w, name).toBeLessThanOrEqual(STAGE.width)
      expect(box.y + box.h, name).toBeLessThanOrEqual(STAGE.height)
    }
    for (const [i, a] of boxes.entries())
      for (const b of boxes.slice(i + 1)) expect(overlaps(a.box, b.box), `${a.name} × ${b.name}`).toBe(false)
  })

  it('keeps every arrow clear of the other boxes', () => {
    for (const { name, seg, card } of arrows)
      for (const { name: other, box } of boxes)
        if (box !== card) expect(crosses(seg, box), `${name} crosses ${other}`).toBe(false)
    for (const { name, box } of boxes)
      if (box !== ORCHESTRATOR_CHIPS) expect(crosses(STEM, box), `stem crosses ${name}`).toBe(false)
  })
})
