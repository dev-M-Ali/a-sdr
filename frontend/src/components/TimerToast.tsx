import { useEffect, useRef, useState } from 'react'
import type { Timer } from '../chat/client'
import styles from './Timers.module.css'

const SHOW_MS = 15_000

interface Props {
  timer: Timer
  canRun: boolean
  onRun: (timer: Timer) => void
  onClose: () => void
}

/**
 * A timer of this browser's chats came due while the page was open (ui.md, D-054). It hides
 * after 15 s; hovering or focusing it pauses that, so Run stays reachable.
 */
export function TimerToast({ timer, canRun, onRun, onClose }: Props) {
  const [paused, setPaused] = useState(false)
  const left = useRef(SHOW_MS)

  useEffect(() => {
    left.current = SHOW_MS
  }, [timer.id])

  useEffect(() => {
    if (paused) return
    const started = Date.now()
    const timeout = setTimeout(onClose, left.current)
    return () => {
      clearTimeout(timeout)
      left.current = Math.max(0, left.current - (Date.now() - started))
    }
  }, [paused, onClose, timer.id])

  return (
    <div
      className={styles.toast}
      role="status"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
    >
      <span className={styles.toastText}>
        Timer due: <strong>{timer.label}</strong>
      </span>
      <button type="button" className={styles.run} disabled={!canRun} onClick={() => onRun(timer)}>
        Run
      </button>
      <button type="button" className={styles.close} aria-label="Close" onClick={onClose}>
        ×
      </button>
    </div>
  )
}
