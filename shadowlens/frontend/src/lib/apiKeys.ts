// API keys on the Organisation page (issue #60): the shapes of the API and
// the wording the section needs. Imports only ./organisation.ts (no app
// imports), so Node's test runner loads it directly (tests/apiKeys.test.ts).
import { shortDate } from './organisation.ts'

export type Scope = 'transcripts:read' | 'transcripts:write'
export type ApiKey = {
  id: number; name: string; prefix: string; scopes: Scope[]
  created_by_name: string | null; created_at: string; last_used_at: string | null; expires_at: string | null
}

export const SCOPES: { value: Scope; label: string; hint: string }[] = [
  { value: 'transcripts:write', label: 'Upload transcripts', hint: 'Send .txt and .json transcripts, which are classified like uploads.' },
  { value: 'transcripts:read', label: 'Read findings', hint: 'List transcripts and read their findings. Never the conversation text.' },
]

export const KEY_EXPIRY = [
  { value: '30', label: '30 days' },
  { value: '90', label: '90 days' },
  { value: '365', label: '1 year' },
  { value: 'never', label: 'Never' },
]

/** The request body's expiry: a number of days, or null for never. */
export const expiryDays = (value: string): number | null => (value === 'never' ? null : Number(value))

/** "Can upload transcripts and read findings" */
export function scopeSummary(scopes: Scope[]): string {
  const can = SCOPES.filter(scope => scopes.includes(scope.value)).map(scope => scope.label.toLowerCase())
  return can.length ? `Can ${can.join(' and ')}` : 'No access'
}

/** "Created 30 Nov 2026 by Ana · last used 2 Dec 2026 · expires 28 Feb 2027" */
export function apiKeyLine(key: ApiKey): string {
  const created = `Created ${shortDate(key.created_at)}${key.created_by_name ? ` by ${key.created_by_name}` : ''}`
  const used = key.last_used_at ? `last used ${shortDate(key.last_used_at)}` : 'never used'
  const expires = key.expires_at ? `expires ${shortDate(key.expires_at)}` : 'never expires'
  return [created, used, expires].join(' · ')
}

/** The prefix as shown: "sl_live_ab12cd…" */
export const maskedKey = (key: ApiKey) => `${key.prefix}…`
