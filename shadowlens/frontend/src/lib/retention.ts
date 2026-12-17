// Data retention on the Organisation page (issue #58): the API's shape and
// the wording the section needs. Imports only ./organisation.ts and ./time.ts,
// so Node's test runner loads it directly (tests/retention.test.ts).
import { shortDate } from './organisation.ts'
import { parseServerTime } from './time.ts'

export type RetentionChange = { id: number; changed_at: string; changed_by_name: string | null; old_days: number | null; new_days: number | null; team_name?: string | null }
export type OrganisationRetention = {
  retention_days: number | null; effective_days: number; source: 'organisation' | 'default'
  default_days: number; min_days: number; max_days: number; choices: { days: number; label: string }[]
  findings_retention_days: number; purge_interval_hours: number
  last_purge_at: string | null; next_purge_at: string | null
  history: RetentionChange[]; can_change: boolean
}

const NAMED: Record<number, string> = { 7: '1 week', 14: '2 weeks', 30: '1 month', 90: '3 months', 180: '6 months', 365: '1 year' }

/** "1 week", "3 months", "1 year", else "45 days" (the same names as the API). */
export const periodLabel = (days: number) => NAMED[days] ?? `${days} days`

/** A setting in words: null is the system default. */
export const settingLabel = (days: number | null, defaultDays: number) =>
  days == null ? `System default (${periodLabel(defaultDays)})` : periodLabel(days)

/** The select's value for a setting: "default" or the number of days. */
export const settingValue = (days: number | null) => (days == null ? 'default' : String(days))
export const settingFromValue = (value: string): number | null => (value === 'default' ? null : Number(value))

/** The select's options: the system default, the offered periods, and the
 *  current custom value (set through the API) so it is never shown blank. */
export function settingOptions(policy: OrganisationRetention): { value: string; label: string }[] {
  const options = [{ value: 'default', label: settingLabel(null, policy.default_days) }]
  const days = policy.choices.map(choice => choice.days)
  if (policy.retention_days != null && !days.includes(policy.retention_days)) days.push(policy.retention_days)
  for (const day of days.sort((a, b) => a - b)) options.push({ value: String(day), label: periodLabel(day) })
  return options
}

/** "3 Dec 2026 at 14:00", or how it is decided before the first run. */
export function nextPurgeText(policy: OrganisationRetention): string {
  const next = parseServerTime(policy.next_purge_at)
  if (!next) return 'when ShadowLens next starts'
  const time = next.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
  return `${shortDate(policy.next_purge_at as string)} at ${time}`
}

const purgeWhen = (policy: OrganisationRetention) =>
  policy.next_purge_at ? `The next purge (by ${nextPurgeText(policy)} at the latest)` : `The next purge (${nextPurgeText(policy)})`
const transcripts = (count: number) => (count === 1 ? '1 transcript' : `${count} transcripts`)

/** The confirmation text when a change deletes conversations. Members whose
 *  personal setting is longer are capped too, so even a longer period can. */
export function deleteWarning(policy: OrganisationRetention, next: number | null, count: number): string {
  const kept = next == null ? `the system default, ${periodLabel(policy.default_days)}` : periodLabel(next)
  return `${purgeWhen(policy)} permanently deletes the conversation text of ${transcripts(count)}. From then on, conversations are kept for ${kept}, or less where a team's period or a member's personal setting is shorter. Findings and metrics are not affected.`
}

// --- per team (issue #89) ---

/** "Support team", without saying team twice. */
export const teamSource = (name: string) => (/\bteam$/i.test(name) ? name : `${name} team`)

/** A team's select: the organisation's period first, then the same periods. */
export function teamSettingOptions(policy: OrganisationRetention, current: number | null): { value: string; label: string }[] {
  const [, ...periods] = settingOptions({ ...policy, retention_days: current })
  return [{ value: 'default', label: `Same as the organisation (${periodLabel(policy.effective_days)})` }, ...periods]
}

/** The confirmation text when a team's new period deletes conversations. */
export function teamDeleteWarning(policy: OrganisationRetention, team: string, next: number | null, count: number): string {
  const kept = periodLabel(next == null ? policy.effective_days : Math.min(next, policy.effective_days))
  return `${purgeWhen(policy)} permanently deletes the conversation text of ${transcripts(count)} of the ${teamSource(team)}. From then on, its conversations are kept for ${kept}, or less where a member's personal setting is shorter. Findings and metrics are not affected.`
}

/** "2 Dec 2026 · Ana: System default (1 month) → 1 week" */
export function changeLine(change: RetentionChange, defaultDays: number): string {
  const who = change.changed_by_name ?? 'A former member'
  const label = (days: number | null) =>
    change.team_name && days == null ? 'Same as the organisation' : settingLabel(days, defaultDays)
  const team = change.team_name ? `${teamSource(change.team_name)}: ` : ''
  return `${shortDate(change.changed_at)} · ${who}: ${team}${label(change.old_days)} → ${label(change.new_days)}`
}
