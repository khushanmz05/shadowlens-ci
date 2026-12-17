// Teams inside an organisation (issue #56): the API's shape and the wording
// the Organisation, Transcripts and Trends pages share. Imports only
// ./retention.ts, so Node's test runner loads it directly (tests/teams.test.ts).
import { periodLabel } from './retention.ts'

export type Team = { id: number; organisation_id: number; name: string; created_at: string; member_count: number; transcript_count: number; retention_days: number | null; effective_retention_days: number }

const count = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`

/** "3 members · 12 transcripts" */
export const teamLine = (team: Team) => `${count(team.member_count, 'member', 'members')} · ${count(team.transcript_count, 'transcript', 'transcripts')}`

/** How long the team's conversations are kept (#89). A team can only shorten the organisation's period. */
export function teamPeriodLine(team: Team): string {
  const applies = periodLabel(team.effective_retention_days)
  if (team.retention_days == null) return `Conversations kept for ${applies}, like the organisation`
  if (team.retention_days > team.effective_retention_days) return `Set to ${periodLabel(team.retention_days)}, but the organisation's ${applies} applies`
  return `Conversations kept for ${applies}`
}

/** The confirmation when a member's first team would delete their earlier conversations (#89). */
export function joinTeamWarning(member: string, team: Team, count: number): string {
  return `${member}\u2019s earlier conversations go with them to ${team.name}, which keeps conversations for ${periodLabel(team.effective_retention_days)}. The next purge permanently deletes the text of ${count} of them. Findings and metrics are not affected.`
}

/** What deleting a team does, for its confirmation. */
export function deleteTeamText(team: Team): string {
  const parts = [team.member_count && count(team.member_count, 'member', 'members'), team.transcript_count && count(team.transcript_count, 'transcript', 'transcripts')].filter(Boolean)
  const who = parts.length ? `${parts.join(' and ')} will have no team. ` : ''
  const period = team.retention_days != null && team.retention_days === team.effective_retention_days
    ? `Its conversations will be kept for the organisation's period instead of ${periodLabel(team.retention_days)}. `
    : ''
  return `${who}${period}Nobody loses access and no transcript is deleted.`
}

/** Options for a Team filter: everything, no team, then each team by name. */
export function teamFilterOptions(teams: Team[]): { value: string; label: string }[] {
  return [
    { value: 'all', label: 'All teams' },
    { value: 'none', label: 'No team' },
    ...[...teams].sort((a, b) => a.name.localeCompare(b.name)).map(team => ({ value: String(team.id), label: team.name })),
  ]
}

/** A team filter from the URL: '' (all), 'none', or a team id. */
export function parseTeamParam(value: string | null): string {
  if (value === 'none') return 'none'
  return value && /^[1-9]\d*$/.test(value) ? value : ''
}

/** Whether a record passes the team filter. */
export function matchesTeam(teamId: number | null | undefined, filter: string): boolean {
  if (!filter) return true
  if (filter === 'none') return teamId == null
  return teamId === Number(filter)
}

/** Options for a member's team: none, then each team by name. */
export function memberTeamOptions(teams: Team[]): { value: string; label: string }[] {
  return [{ value: 'none', label: 'No team' }, ...[...teams].sort((a, b) => a.name.localeCompare(b.name)).map(team => ({ value: String(team.id), label: team.name }))]
}
