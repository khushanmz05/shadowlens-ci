// Organisation page (issue #67, PR 7): the shapes of the organisation API and
// the wording the page needs. No app imports beyond ./time.ts, so Node's test
// runner loads this file directly (tests/organisation.test.ts).
import { parseServerTime } from './time.ts'

export type Role = 'admin' | 'manager'
export type OrganisationDetails = {
  id: number; name: string; created_at: string; member_count: number; transcript_count: number
  role: Role; permissions: Record<string, boolean>
}
export type Member = { user_id: number; email: string; display_name: string | null; role: Role; team_id?: number | null; team_name?: string | null; permissions?: string[] }
export type Invitation = {
  id: number; role: Role; email: string | null; single_use: boolean; use_count: number
  created_by_name: string | null; created_at: string; expires_at: string
}

/** One page under /organisation (#90). `needs`: any one of these opens it; none means every member. */
export type OrganisationPageInfo = { slug: string; label: string; hint: string; needs: string[] }

const PAGES: OrganisationPageInfo[] = [
  { slug: '', label: 'Overview', hint: '', needs: [] },
  { slug: 'members', label: 'Members', hint: 'Who is in the organisation, and their roles, teams and permissions', needs: [] },
  { slug: 'teams', label: 'Teams', hint: 'Groups of members, and how long each keeps conversations', needs: [] },
  { slug: 'retention', label: 'Data retention', hint: 'How long conversations are kept, and the next purge', needs: [] },
  { slug: 'access-log', label: 'Conversation access', hint: 'Who read which conversation', needs: ['manage_members'] },
  { slug: 'invitations', label: 'Invitations', hint: 'Links that let people join', needs: ['manage_members'] },
  { slug: 'api-keys', label: 'API keys', hint: 'Let another system send transcripts', needs: ['manage_settings'] },
  { slug: 'settings', label: 'Settings', hint: 'Rename or delete the organisation', needs: ['manage_settings', 'manage_organisation'] },
]
const allows = (page: OrganisationPageInfo, permissions: Record<string, boolean>) => page.needs.length === 0 || page.needs.some(p => permissions[p] === true)

export const organisationPath = (slug: string) => slug ? `/organisation/${slug}` : '/organisation'

/** The pages this member may open, in menu order. The backend enforces the same permissions. */
export const organisationPages = (permissions: Record<string, boolean>) => PAGES.filter(page => allows(page, permissions))

/** The page at an address after /organisation, and whether this member may open it; null when there is none. */
export function openOrganisationPage(path: string, permissions: Record<string, boolean>) {
  const page = PAGES.find(p => p.slug === path.replace(/\/+$/, ''))
  return page ? { page, allowed: allows(page, permissions) } : null
}

/** The rows an overview panel shows: four at most, the last one saying how many are left out. */
export const firstRows = <T>(rows: T[]) => rows.length <= 4 ? { shown: rows, more: 0 } : { shown: rows.slice(0, 3), more: rows.length - 3 }

export const ROLE_LABELS: Record<Role, string> = { admin: 'Admin', manager: 'Manager' }
const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`

/** "You are an admin · 4 members · 41 transcripts" */
export function headerLine(details: OrganisationDetails): string {
  const role = details.role === 'admin' ? 'an admin' : 'a manager'
  return `You are ${role} · ${plural(details.member_count, 'member')} · ${plural(details.transcript_count, 'transcript')}`
}

export const memberName = (member: Member) => member.display_name || member.email

export type MemberFacts = { you: boolean; onlyAdmin: boolean; canChangeRole: boolean; canRemove: boolean; removeLabel: 'Leave' | 'Remove' }

/** What a member row shows and allows. The backend enforces the same rules. */
export function memberFacts(member: Member, members: Member[], myId: number, isAdmin: boolean): MemberFacts {
  const you = member.user_id === myId
  const onlyAdmin = member.role === 'admin' && members.filter(m => m.role === 'admin').length === 1
  return { you, onlyAdmin, canChangeRole: isAdmin && !onlyAdmin, canRemove: isAdmin && !onlyAdmin, removeLabel: you ? 'Leave' : 'Remove' }
}

export function shortDate(iso: string): string {
  const date = parseServerTime(iso)
  return date ? date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : 'an unknown date'
}

/** "Single use · expires 2 Dec 2026 · created by Ana" */
export function invitationLine(invitation: Invitation): string {
  const use = invitation.single_use
    ? 'Single use'
    : `Reusable · used ${invitation.use_count === 1 ? 'once' : `${invitation.use_count} times`}`
  const parts = [use, `expires ${shortDate(invitation.expires_at)}`]
  if (invitation.created_by_name) parts.push(`created by ${invitation.created_by_name}`)
  return parts.join(' · ')
}

export function deleteSummary(details: OrganisationDetails): string {
  // Only admins see this, and they are members: a 1-member organisation is just them.
  const removes = details.member_count === 1
    ? 'removes you, its only member. Your user account is kept.'
    : `removes all ${details.member_count} members. Their user accounts are kept.`
  const deletes = details.transcript_count === 0
    ? 'Permanently deletes the organisation (it has no transcripts) and'
    : `Permanently deletes ${plural(details.transcript_count, 'transcript')} with ${details.transcript_count === 1 ? 'its' : 'their'} conversation text, findings and metrics, and`
  return `${deletes} ${removes} This cannot be undone.`
}

/** For managers, who cannot change members or leave: who to ask. */
export function askAdmins(members: Member[]): string {
  const names = members.filter(m => m.role === 'admin').map(memberName)
  const list = names.length > 1 ? `${names.slice(0, -1).join(', ')} or ${names[names.length - 1]}` : names[0] ?? 'an admin'
  return `Only admins can change members or remove you. Ask ${list}.`
}

export function deletedMessage(name: string, transcripts: number): string {
  return transcripts ? `${name} was deleted, with its ${plural(transcripts, 'transcript')}.` : `${name} was deleted. It had no transcripts.`
}

/** The token goes in the fragment so it never reaches server logs. */
export const inviteLink = (origin: string, token: string) => `${origin}/invite#${token}`

/** The message of a failed request, or a fallback. */
export const errorText = (error: unknown, fallback: string) => error instanceof Error && error.message ? error.message : fallback

/** The name as the server stores it: trimmed, inner runs of spaces collapsed. */
export const cleanName = (name: string) => name.split(/\s+/).filter(Boolean).join(' ')
