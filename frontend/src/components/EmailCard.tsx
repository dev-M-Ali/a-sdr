import type { Email } from '../chat/events'
import styles from './EmailCard.module.css'

interface Props {
  email: Email
  /** A link back to the chat the email came from (on the Sandbox mail page). */
  chatHref?: string
  /** A link to the Sandbox mail page (in the chat). */
  outboxHref?: string
}

/** An email rendered like an email (ui.md principle 4), sent to Sandbox mail: no real inbox. */
export function EmailCard({ email, chatHref, outboxHref }: Props) {
  const to = email.to_name ? `${email.to_name} <${email.to_email}>` : email.to_email
  return (
    <article className={styles.card} aria-label={`Email: ${email.subject}`}>
      <dl className={styles.headers}>
        <dt>From</dt>
        <dd>{email.from}</dd>
        <dt>To</dt>
        <dd>
          {to}
          {email.company && <span className={styles.company}> · {email.company}</span>}
        </dd>
        <dt>Subject</dt>
        <dd className={styles.subject}>{email.subject}</dd>
      </dl>
      <p className={styles.body}>{email.body}</p>
      <footer className={styles.footer}>
        <span>Sent to Sandbox mail · no real inbox reached</span>
        {outboxHref && <a href={outboxHref}>Open Sandbox mail</a>}
        {chatHref && <a href={chatHref}>Open the chat</a>}
      </footer>
    </article>
  )
}
