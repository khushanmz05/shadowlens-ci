// Permissions per member (issue #59): names, wording and checks shared by the
// navigation, the Organisation page and the transcript pages. No app imports,
// so Node's test runner loads it directly (tests/permissions.test.ts).
import { parseServerTime } from './time.ts'

const longDate = (iso: string) => parseServerTime(iso)?.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) ?? iso

export type Permission =
  | 'read_findings' | 'export_reports' | 'upload' | 'read_content' | 'review' | 'delete' | 'all_teams'
  | 'manage_members' | 'manage_settings' | 'manage_organisation'

export const MANAGER_DEFAULTS: Permission[] = ['read_findings', 'export_reports', 'upload']

/** What each switchable permission allows, in the order the dialog shows them. */
export const GRANTABLE_TEXT: Record<string, { label: string; hint: string; also: string; without: string }> = {
  read_content: { label: 'Read conversations', hint: 'The conversation text and verdict notes. Every view is recorded.', also: 'reads conversations', without: 'conversations' },
  review: { label: 'Give verdicts', hint: 'Confirm incidents or mark false alarms.', also: 'gives verdicts', without: 'verdicts' },
  delete: { label: 'Delete transcripts', hint: 'Permanently, with their findings.', also: 'deletes transcripts', without: 'deleting' },
  export_reports: { label: 'Export reports', hint: 'The findings report and transcript PDFs. Findings only, never conversation text.', also: 'exports reports', without: 'report exports' },
  upload: { label: 'Upload transcripts', hint: 'Single and bulk uploads.', also: 'uploads', without: 'uploads' },
  all_teams: { label: 'See all teams', hint: 'Every team’s transcripts. Without it, only their team’s and their own uploads.', also: 'sees all teams', without: 'other teams' },
}

type MembershipLike = { role: string; permissions?: string[]; team_name?: string | null } | null | undefined

/** Whether the member has a permission. Without a permission list (an older
 *  session), fall back to the role: admins everything, managers the defaults. */
export function hasPermission(membership: MembershipLike, permission: Permission): boolean {
  if (!membership) return false
  if (membership.permissions) return membership.permissions.includes(permission)
  return membership.role === 'admin' || MANAGER_DEFAULTS.includes(permission)
}

/** The permissions behind the Organisation pages, in the shape the organisation API uses (#90). */
export const managePermissions = (membership: MembershipLike): Record<string, boolean> => Object.fromEntries(
  (['manage_members', 'manage_settings', 'manage_organisation'] as const).map(p => [p, hasPermission(membership, p)]))

/** A manager's differences from the defaults: "Also reads conversations · No report exports". */
export function differenceLine(role: string, permissions: string[]): string {
  if (role !== 'manager') return ''
  const extra = Object.keys(GRANTABLE_TEXT).filter(p => !MANAGER_DEFAULTS.includes(p as Permission) && permissions.includes(p))
  const missing = MANAGER_DEFAULTS.filter(p => p in GRANTABLE_TEXT && !permissions.includes(p))
  const parts = []
  if (extra.length) parts.push(`Also ${joinWords(extra.map(p => GRANTABLE_TEXT[p].also))}`)
  if (missing.length) parts.push(`No ${joinWords(missing.map(p => GRANTABLE_TEXT[p].without))}`)
  return parts.join(' · ')
}

function joinWords(words: string[]): string {
  return words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`
}

/** For lists when the member is limited to their team (#59), else ''. */
export function scopeLine(membership: MembershipLike): string {
  if (!membership || hasPermission(membership, 'all_teams')) return ''
  return membership.team_name
    ? `You see the ${membership.team_name} team’s transcripts and your own uploads.`
    : 'You see only the transcripts you uploaded: you are not in a team yet. An admin can add you to one.'
}

export type ContentView = { id: number; transcript_id: number | null; filename: string; user_id: number | null; user_name: string | null; viewed_at: string }

/** "2 Dec 2026 at 14:03" */
export function viewedAt(view: ContentView): string {
  const date = parseServerTime(view.viewed_at)
  if (!date) return view.viewed_at
  return `${longDate(view.viewed_at)} at ${date.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`
}

export const viewerName = (view: ContentView) => view.user_name ?? 'A former member'

export type PermissionChange = { id: number; changed_at: string; changed_by_name: string | null; permission: string; granted: boolean }

/** "2 Dec 2026 · Ana switched on Read conversations" */
export function changeLine(change: PermissionChange): string {
  const label = GRANTABLE_TEXT[change.permission]?.label ?? change.permission
  return `${longDate(change.changed_at)} · ${change.changed_by_name ?? 'A former member'} switched ${change.granted ? 'on' : 'off'} ${label}`
}
