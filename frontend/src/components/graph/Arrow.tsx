import type { CSSProperties } from 'react'
import styles from '../GraphPanel.module.css'
import type { Segment } from './graphGeometry'

export type ArrowVariant = 'idle' | 'live' | 'done' | 'pending' | 'warn'

/** Ids of the shared SVG gradients for the live arrow (defined once in the graph's <defs>). */
export interface MetalIds {
  tube: string
  head: string
  ball: string
}

const HEAD = 8
const METAL_HEAD = 13

/**
 * One arrow, drawn along the x axis of its own frame and turned into place, so the metal tube's
 * gradient, the shiny head and the balls' path are the same for every arrow; only its length
 * differs. `live` is the job arrow of the agent working now: balls of light run out along it.
 */
export function Arrow({ seg, variant, ids }: { seg: Segment; variant: ArrowVariant; ids: MetalIds }) {
  const dx = seg.to.x - seg.from.x
  const dy = seg.to.y - seg.from.y
  const len = Math.hypot(dx, dy)
  const angle = (Math.atan2(dy, dx) * 180) / Math.PI
  const frame = `translate(${seg.from.x.toFixed(2)} ${seg.from.y.toFixed(2)}) rotate(${angle.toFixed(2)})`

  if (variant === 'idle') {
    return <line className={styles.spokeIdle} x1={0} y1={0} x2={len} y2={0} transform={frame} />
  }
  if (variant === 'live') {
    const run = { '--run': `${(len - METAL_HEAD - 6).toFixed(1)}px` } as CSSProperties
    return (
      <g transform={frame} className={styles.live}>
        <line
          x1={0}
          y1={0}
          x2={len - METAL_HEAD + 2}
          y2={0}
          stroke={`url(#${ids.tube})`}
          strokeWidth={5}
          strokeLinecap="round"
        />
        <path
          className={styles.metalHead}
          d={`M ${len - METAL_HEAD} -5 L ${len} 0 L ${len - METAL_HEAD} 5 Z`}
          fill={`url(#${ids.head})`}
        />
        <circle className={styles.ball} r={3.5} fill={`url(#${ids.ball})`} style={run} />
        <circle className={`${styles.ball} ${styles.ballLate}`} r={3.5} fill={`url(#${ids.ball})`} style={run} />
      </g>
    )
  }
  return (
    <g transform={frame} className={styles[variant]}>
      <line className={styles.shaft} x1={0} y1={0} x2={len - HEAD + 1} y2={0} />
      <path className={styles.head} d={`M ${len - HEAD} -4 L ${len} 0 L ${len - HEAD} 4 Z`} />
    </g>
  )
}

/** The live arrow's gradients: a dark green tube, a shiny head, a ball of light. */
export function MetalDefs({ ids }: { ids: MetalIds }) {
  const stop = (offset: number, token: string) => (
    <stop offset={offset} style={{ stopColor: `var(--${token})` }} />
  )
  return (
    <defs>
      {/* Across the tube's 5-unit thickness, in each arrow's own frame. */}
      <linearGradient id={ids.tube} gradientUnits="userSpaceOnUse" x1={0} y1={-2.5} x2={0} y2={2.5}>
        {stop(0, 'accent')}
        {stop(0.4, 'hub')}
        {stop(1, 'metal-dark')}
      </linearGradient>
      <linearGradient id={ids.head} x1={0} y1={0} x2={1} y2={1}>
        {stop(0, 'metal-light')}
        {stop(0.3, 'metal-shine')}
        {stop(0.48, 'metal-bright')}
        {stop(0.7, 'hub')}
        {stop(1, 'metal-dark')}
      </linearGradient>
      <radialGradient id={ids.ball} cx={0.4} cy={0.38} r={0.65}>
        {stop(0, 'ball-core')}
        {stop(0.5, 'ball-mid')}
        {stop(1, 'ball-edge')}
      </radialGradient>
    </defs>
  )
}
