import type { SourceCheck } from '../chat/events'

/** The source check's footer line, shared by the brief and the battlecard. */
export function checkLine(check: SourceCheck): string {
  const line = `Source check: ${check.verified} of ${check.total} facts verified`
  if (check.removed.length === 0) return line
  const reasons = [...new Set(check.removed.map((r) => r.reason))].join('; ')
  return `${line} · ${check.removed.length} removed (${reasons})`
}
