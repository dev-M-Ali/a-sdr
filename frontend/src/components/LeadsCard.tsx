import type { LeadsResult } from '../chat/events'
import styles from './LeadsCard.module.css'

const STATUSES: Record<string, string> = {
  valid: 'Email valid',
  accept_all: 'Accept-all domain',
  invalid: 'Email invalid',
  unknown: 'Email unverified',
}

/** Links come from the run's search results (checked in code); only web links are shown. */
function safeUrl(url: string): string | null {
  return /^https?:\/\//i.test(url) ? url : null
}

/** The decision-maker(s) the Lead Finder verified on the web (D-050…D-052). */
export function LeadsCard({ leads }: { leads: LeadsResult }) {
  const { company, contacts, check } = leads
  return (
    <article className={styles.card} aria-label={`Decision-maker at ${company}`}>
      <header className={styles.header}>
        <span className={styles.eyebrow}>Lead Finder</span>
        <span className={styles.check}>
          {check.verified} of {check.candidates} checked{' '}
          {check.candidates === 1 ? 'candidate' : 'candidates'} verified
        </span>
      </header>
      <ul className={styles.contacts}>
        {contacts.map((lead) => {
          const url = safeUrl(lead.source.url)
          return (
            <li key={lead.id} className={styles.contact}>
              <p className={styles.name}>{lead.name}</p>
              <p className={styles.position}>
                {lead.position} · {company}
              </p>
              <p className={styles.email}>
                {lead.email}
                <span className={styles.status}>
                  {STATUSES[lead.verification_status] ?? STATUSES.unknown}
                </span>
              </p>
              <details className={styles.quote}>
                <summary>
                  Verified on the web:{' '}
                  {url ? (
                    <a href={url} target="_blank" rel="noopener noreferrer">
                      {lead.source.domain}
                    </a>
                  ) : (
                    lead.source.domain
                  )}
                </summary>
                <blockquote>“{lead.quote}”</blockquote>
              </details>
            </li>
          )
        })}
      </ul>
      <footer className={styles.footer}>
        Business contact from Hunter.io's public data · emails go to Sandbox mail only
      </footer>
    </article>
  )
}
