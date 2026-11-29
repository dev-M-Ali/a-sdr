import type { Brief, CheckedFact, SourceCheck, Verdict } from '../chat/events'
import styles from './BriefCard.module.css'
import { checkLine } from './checkLine'

const VERDICTS: Record<Verdict, string> = {
  strong: 'Strong fit',
  possible: 'Possible fit',
  weak: 'Weak fit',
  insufficient_evidence: 'Not enough evidence',
}

const SIGNAL_KINDS: Record<string, string> = {
  funding: 'Funding',
  hiring: 'Hiring',
  launch: 'Launch',
  expansion: 'Expansion',
  leadership: 'Leadership',
  partnership: 'Partnership',
}

/** Links come from the run's search results (checked in code); only web links are shown. */
function safeUrl(url: string): string | null {
  return /^https?:\/\//i.test(url) ? url : null
}

export function Fact({ fact, label }: { fact: CheckedFact; label?: string }) {
  const url = safeUrl(fact.source.url)
  return (
    <li className={styles.fact}>
      <p>
        {fact.new && <span className={styles.new}>New</span>}
        {label && <span className={styles.kind}>{label}</span>}
        {fact.text}
      </p>
      <details className={styles.quote}>
        <summary>
          Source:{' '}
          {url ? (
            <a href={url} target="_blank" rel="noopener noreferrer">
              {fact.source.domain}
            </a>
          ) : (
            fact.source.domain
          )}
        </summary>
        <blockquote>“{fact.quote}”</blockquote>
      </details>
    </li>
  )
}

/** A prospect brief as a clean report (ui.md principle 4), every fact with its source. An
 * updated brief (update_brief) says so, and marks what the update added. */
export function BriefCard({
  brief,
  check,
  updated = false,
}: {
  brief: Brief
  check: SourceCheck
  updated?: boolean
}) {
  const { fit } = brief
  return (
    <article className={styles.card} aria-label={`Prospect brief: ${brief.company}`}>
      <header className={styles.header}>
        <div>
          <p className={styles.eyebrow}>
            Prospect brief
            {updated && <span className={styles.updated}>Updated</span>}
          </p>
          <h3 className={styles.company}>{brief.company}</h3>
          {brief.website && (
            <a
              className={styles.website}
              href={`https://${brief.website}`}
              target="_blank"
              rel="noopener noreferrer"
            >
              {brief.website}
            </a>
          )}
        </div>
        <span className={`${styles.verdict} ${styles[fit.verdict]}`}>{VERDICTS[fit.verdict]}</span>
      </header>

      {brief.about.length > 0 && (
        <section>
          <h4>What they do</h4>
          <ul className={styles.facts}>
            {/* Keys include the position: a model can repeat an id. */}
            {brief.about.map((fact, i) => (
              <Fact key={`${i}-${fact.id}`} fact={fact} />
            ))}
          </ul>
        </section>
      )}

      {brief.signals.length > 0 && (
        <section>
          <h4>Recent signals</h4>
          <ul className={styles.facts}>
            {brief.signals.map((signal, i) => (
              <Fact
                key={`${i}-${signal.id}`}
                fact={signal}
                label={[SIGNAL_KINDS[signal.kind] ?? 'Signal', signal.date].filter(Boolean).join(' · ')}
              />
            ))}
          </ul>
        </section>
      )}

      <section>
        <h4>Fit for SSI</h4>
        <p>{fit.explanation}</p>
        {fit.ssi_services.length > 0 && (
          <ul className={styles.services} aria-label="SSI services">
            {fit.ssi_services.map((service) => (
              <li key={service}>{service}</li>
            ))}
          </ul>
        )}
      </section>

      {brief.angle && (
        <section>
          <h4>Opening angle</h4>
          <p>{brief.angle}</p>
        </section>
      )}

      {brief.gaps.length > 0 && (
        <section>
          <h4>Gaps and notes</h4>
          <ul className={styles.gaps}>
            {brief.gaps.map((gap, i) => (
              <li key={`${i}-${gap}`}>{gap}</li>
            ))}
          </ul>
        </section>
      )}

      <footer className={styles.check}>{checkLine(check)}</footer>
    </article>
  )
}
