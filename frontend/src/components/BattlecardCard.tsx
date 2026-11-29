import type { Battlecard } from '../chat/events'
import { Fact } from './BriefCard'
import { checkLine } from './checkLine'
import briefStyles from './BriefCard.module.css'
import styles from './BattlecardCard.module.css'

/** The Competitor Analyst's battlecard (D-053): rivals with checked facts, and how SSI wins. */
export function BattlecardCard({ battlecard }: { battlecard: Battlecard }) {
  const { prospect, competitors, win_points, gaps, check } = battlecard
  const dropped = check.dropped?.length ?? 0
  return (
    <article className={briefStyles.card} aria-label={`Battlecard: ${prospect}`}>
      <header>
        <p className={briefStyles.eyebrow}>Competitor Analyst · {prospect}</p>
        <h3 className={briefStyles.company}>Likely competitors for this work</h3>
        <p className={styles.note}>Public facts about each firm, each checked against its page.</p>
      </header>

      {/* Keys include the position: a model can repeat a name or an id. */}
      {competitors.map((rival, i) => (
        <section key={`${i}-${rival.name}`} className={styles.rival}>
          <div className={styles.rivalHeader}>
            <h4 className={styles.rivalName}>{rival.name}</h4>
            <span className={`${styles.origin} ${styles[rival.origin]}`}>
              {rival.origin === 'named' ? 'named by you' : 'found by search'}
            </span>
          </div>
          {rival.website && (
            <a
              className={briefStyles.website}
              href={`https://${rival.website}`}
              target="_blank"
              rel="noopener noreferrer"
            >
              {rival.website}
            </a>
          )}
          <ul className={briefStyles.facts}>
            {rival.facts.map((fact, j) => (
              <Fact key={`${j}-${fact.id}`} fact={fact} />
            ))}
          </ul>
        </section>
      ))}

      {win_points.length > 0 && (
        <section>
          <h4>How SSI wins</h4>
          <ul className={styles.wins}>
            {win_points.map((point, i) => (
              <li key={`${i}-${point.id}`}>
                <p>{point.text}</p>
                <details className={briefStyles.quote}>
                  <summary>Based on SSI's public profile</summary>
                  <ul className={styles.basis}>
                    {point.basis.map((line, j) => (
                      <li key={`${j}-${line}`}>{line}</li>
                    ))}
                  </ul>
                </details>
              </li>
            ))}
          </ul>
        </section>
      )}

      {gaps.length > 0 && (
        <section>
          <h4>Gaps and notes</h4>
          <ul className={briefStyles.gaps}>
            {gaps.map((gap, i) => (
              <li key={`${i}-${gap}`}>{gap}</li>
            ))}
          </ul>
        </section>
      )}

      <footer className={briefStyles.check}>
        {checkLine(check)}
        {dropped > 0 &&
          ` · ${dropped} ${dropped === 1 ? 'rival or win point' : 'rivals or win points'} dropped`}
      </footer>
    </article>
  )
}
