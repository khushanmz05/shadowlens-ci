// Sign-in and invitation logic (issues #57, #67). Pure functions, unit tested
// in tests/invite.test.ts.

export type Role = 'admin' | 'manager'
export type Preview = {
  organisation_id: number
  organisation_name: string
  role: Role
  email: string | null
  expires_at: string
  invited_by: string | null
}
/** What the server says when an invitation cannot be used: a machine reason and a sentence. */
export type Problem = { reason: string; message: string }

export const MIN_PASSWORD = 10

/** The invitation token from the URL fragment (/invite#<token>). Browsers never send the fragment to the server. */
export function tokenFromHash(hash: string): string {
  const raw = hash.replace(/^#/, '')
  try { return decodeURIComponent(raw).trim() } catch { return raw.trim() }
}

const article = (role: Role) => (role === 'admin' ? 'an admin' : 'a manager')

export function inviteSummary(preview: Preview): string {
  const who = preview.invited_by ? `${preview.invited_by} invited you` : 'You are invited'
  return `${who} to join ${preview.organisation_name} as ${article(preview.role)}.`
}

/** Same meaning as on the Organisation page. */
export function roleSentence(role: Role): string {
  return role === 'admin'
    ? 'Admins read conversations, give verdicts and manage the organisation.'
    : 'Managers see findings only: they do not read conversation text.'
}

/** The expiry date, and who the link is for unless the page already shows that email elsewhere. */
export function expiryLine(preview: Preview, { withEmail = true } = {}): string {
  const date = new Date(preview.expires_at).toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })
  return `Link valid until ${date}${withEmail && preview.email ? ` · only for ${preview.email}` : ''}`
}

/** Email addresses compared the way the server does: case and surrounding spaces ignored. */
export const sameEmail = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase()

/** Checked before anything is sent. Empty when the passwords are fine. */
export function passwordProblem(password: string, confirm: string): string {
  if (password.length < MIN_PASSWORD) return `Use at least ${MIN_PASSWORD} characters.`
  if (password !== confirm) return 'The two passwords do not match.'
  return ''
}

/** Any thrown value as a Problem with words a person can act on. */
export function asProblem(err: unknown): Problem {
  if (err instanceof TypeError) return { reason: 'network', message: "Couldn't reach ShadowLens. Check your connection, then try again." }
  if (err && typeof err === 'object' && 'message' in err && typeof (err as Problem).message === 'string') {
    const { reason, message } = err as Problem
    return { reason: typeof reason === 'string' ? reason : 'error', message }
  }
  return { reason: 'error', message: 'Something went wrong. Try again.' }
}

/** A server message as a sentence: trimmed, ending in a full stop. */
export function sentence(text: string): string {
  const trimmed = text.trim()
  return /[.!?…]$/.test(trimmed) ? trimmed : `${trimmed}.`
}
