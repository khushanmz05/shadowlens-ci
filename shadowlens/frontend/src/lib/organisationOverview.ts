// What the Organisation overview says and suggests (issue #90). Imports only
// other plain lib files, so Node's test runner loads it directly
// (tests/organisationOverview.test.ts).
import type { ApiKey } from './apiKeys.ts'
import { memberName, shortDate, type Member } from './organisation.ts'
import { parseServerTime } from './time.ts'

const KEY_WARNING_DAYS = 14
const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`

/** "1 admin, 3 managers" */
export function memberMix(members: Member[]): string {
  const admins = members.filter(m => m.role === 'admin').length
  const managers = members.length - admins
  return managers ? `${plural(admins, 'admin')}, ${plural(managers, 'manager')}` : plural(admins, 'admin')
}

/** Something to look at, and the page (its slug) that fixes it. */
export type Check = { id: string; text: string; action: string; slug: string }
type Facts = { members: Member[]; teamCount: number; keys: ApiKey[]; permissions: Record<string, boolean>; now: Date }

/** What is worth checking, for a member who can act on it. */
export function worthChecking({ members, teamCount, keys, permissions, now }: Facts): Check[] {
  const checks: Check[] = []
  if (permissions.manage_members) {
    const admins = members.filter(m => m.role === 'admin')
    if (members.length === 1) {
      checks.push({ id: 'alone', text: 'You are the only member.', action: 'Invite someone', slug: 'invitations' })
    } else if (admins.length === 1) {
      checks.push({ id: 'one-admin', text: `${memberName(admins[0])} is the only admin. If they lose access, nobody can manage the organisation.`, action: 'Choose a second admin', slug: 'members' })
    }
    // Without a team or "See all teams", a manager sees only what they uploaded (#59).
    const teamless = members.filter(m => m.role === 'manager' && m.team_id == null && !m.permissions?.includes('all_teams'))
    if (teamCount > 0 && teamless.length > 0) {
      const who = teamless.length === 1 ? `${memberName(teamless[0])} has` : `${teamless.length} managers have`
      checks.push({ id: 'no-team', text: `${who} no team, so they see only their own uploads.`, action: 'Choose a team', slug: 'members' })
    }
  }
  if (permissions.manage_settings) {
    for (const key of keys) {
      const expires = parseServerTime(key.expires_at)
      const days = expires ? (expires.getTime() - now.getTime()) / 86_400_000 : Infinity
      if (days > 0 && days <= KEY_WARNING_DAYS) {
        checks.push({ id: `key-${key.id}`, text: `The API key ${key.name} expires on ${shortDate(key.expires_at!)}. Systems using it will then be refused.`, action: 'Open API keys', slug: 'api-keys' })
      }
    }
  }
  return checks
}
