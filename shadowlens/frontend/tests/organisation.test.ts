// Unit tests for the Organisation page logic (issue #67, PR 7).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  askAdmins, cleanName, deleteSummary, deletedMessage, headerLine, invitationLine, inviteLink, memberFacts, memberName,
  firstRows, openOrganisationPage, organisationPages,
  type Invitation, type Member, type OrganisationDetails,
} from '../src/lib/organisation.ts'

const details = (patch: Partial<OrganisationDetails> = {}): OrganisationDetails => ({
  id: 1, name: 'Acme', created_at: '2026-01-01T00:00:00', member_count: 4, transcript_count: 3,
  role: 'admin', permissions: { manage_organisation: true }, ...patch,
})
const member = (user_id: number, role: Member['role'], display_name: string | null = `User ${user_id}`): Member =>
  ({ user_id, email: `u${user_id}@x.test`, display_name, role })

test('headerLine: role with its article, counts with plurals', () => {
  assert.equal(headerLine(details()), 'You are an admin · 4 members · 3 transcripts')
  assert.equal(headerLine(details({ role: 'manager', member_count: 1, transcript_count: 1 })), 'You are a manager · 1 member · 1 transcript')
})

test('memberName falls back to the email', () => {
  assert.equal(memberName(member(1, 'admin')), 'User 1')
  assert.equal(memberName(member(2, 'admin', null)), 'u2@x.test')
})

test('memberFacts: you, the only admin, and what an admin may do', () => {
  const members = [member(1, 'admin'), member(2, 'manager')]
  const me = memberFacts(members[0], members, 1, true)
  assert.deepEqual(me, { you: true, onlyAdmin: true, canChangeRole: false, canRemove: false, removeLabel: 'Leave' })
  const other = memberFacts(members[1], members, 1, true)
  assert.deepEqual(other, { you: false, onlyAdmin: false, canChangeRole: true, canRemove: true, removeLabel: 'Remove' })
  const two = [member(1, 'admin'), member(3, 'admin')]
  assert.equal(memberFacts(two[0], two, 1, true).canChangeRole, true, 'with a second admin you may step down')
  assert.equal(memberFacts(two[0], two, 1, true).canRemove, true, 'and leave')
  const asManager = memberFacts(members[1], members, 2, false)
  assert.equal(asManager.canChangeRole || asManager.canRemove, false, 'managers change nothing')
})

test('invitationLine: use, expiry and creator', () => {
  const base: Invitation = { id: 1, role: 'manager', email: null, single_use: true, use_count: 0, created_by_name: 'Ana', created_at: '2026-11-20T10:00:00', expires_at: '2026-12-02T10:00:00' }
  assert.equal(invitationLine(base), 'Single use · expires 2 Dec 2026 · created by Ana')
  assert.equal(invitationLine({ ...base, single_use: false, use_count: 1, created_by_name: null }), 'Reusable · used once · expires 2 Dec 2026')
  assert.equal(invitationLine({ ...base, single_use: false, use_count: 3 }), 'Reusable · used 3 times · expires 2 Dec 2026 · created by Ana')
})

test('deleteSummary and deletedMessage say what goes', () => {
  assert.equal(deleteSummary(details()), 'Permanently deletes 3 transcripts with their conversation text, findings and metrics, and removes all 4 members. Their user accounts are kept. This cannot be undone.')
  assert.equal(deleteSummary(details({ transcript_count: 1, member_count: 1 })), 'Permanently deletes 1 transcript with its conversation text, findings and metrics, and removes you, its only member. Your user account is kept. This cannot be undone.')
  assert.equal(deleteSummary(details({ transcript_count: 0, member_count: 1 })), 'Permanently deletes the organisation (it has no transcripts) and removes you, its only member. Your user account is kept. This cannot be undone.')
  assert.equal(deletedMessage('Acme', 0), 'Acme was deleted. It had no transcripts.')
  assert.equal(deletedMessage('Acme', 41), 'Acme was deleted, with its 41 transcripts.')
})

test('inviteLink keeps the token in the fragment', () => {
  assert.equal(inviteLink('https://app.test', 'abc'), 'https://app.test/invite#abc')
})

test('askAdmins names who a manager can ask', () => {
  assert.equal(askAdmins([member(1, 'admin', 'Ana'), member(2, 'manager')]), 'Only admins can change members or remove you. Ask Ana.')
  assert.equal(askAdmins([member(1, 'admin', 'Ana'), member(3, 'admin', 'Ben')]), 'Only admins can change members or remove you. Ask Ana or Ben.')
  assert.equal(askAdmins([member(1, 'admin', 'Ana'), member(3, 'admin', 'Ben'), member(4, 'admin', 'Cy')]), 'Only admins can change members or remove you. Ask Ana, Ben or Cy.')
})

const slugs = (permissions: Record<string, boolean>) => organisationPages(permissions).map(page => page.slug)

test('organisationPages: only the pages the permissions allow', () => {
  assert.deepEqual(slugs({}), ['', 'members', 'teams', 'retention'], 'every member')
  assert.deepEqual(slugs({ manage_members: true }), ['', 'members', 'teams', 'retention', 'access-log', 'invitations'])
  assert.deepEqual(slugs({ manage_settings: true }), ['', 'members', 'teams', 'retention', 'api-keys', 'settings'])
  assert.deepEqual(slugs({ manage_organisation: true }), ['', 'members', 'teams', 'retention', 'settings'], 'deleting is under settings')
  assert.equal(slugs({ manage_members: true, manage_settings: true, manage_organisation: true }).length, 8)
})

test('openOrganisationPage: open, refused or unknown', () => {
  assert.equal(openOrganisationPage('', {})?.allowed, true, '/organisation still opens')
  assert.equal(openOrganisationPage('teams/', {})?.page.slug, 'teams', 'a slash at the end is fine')
  assert.deepEqual([openOrganisationPage('api-keys', {})?.page.label, openOrganisationPage('api-keys', {})?.allowed], ['API keys', false])
  assert.equal(openOrganisationPage('api-keys', { manage_settings: true })?.allowed, true)
  for (const wrong of ['nothing', 'members/4', 'Members']) assert.equal(openOrganisationPage(wrong, { manage_members: true }), null)
})

test('firstRows: at most four rows, and never "and 1 more"', () => {
  assert.deepEqual(firstRows([1, 2, 3, 4]), { shown: [1, 2, 3, 4], more: 0 })
  assert.deepEqual(firstRows([1, 2, 3, 4, 5]), { shown: [1, 2, 3], more: 2 })
  assert.deepEqual(firstRows([]), { shown: [], more: 0 })
})

test('cleanName collapses spaces like the server does', () => {
  assert.equal(cleanName('  Acme   Legal '), 'Acme Legal')
  assert.equal(cleanName('   '), '')
})

test('askAdmins without any admin listed, and memberFacts for another admin', () => {
  assert.equal(askAdmins([member(2, 'manager')]), 'Only admins can change members or remove you. Ask an admin.')
  const two = [member(1, 'admin'), member(3, 'admin')]
  assert.deepEqual(memberFacts(two[1], two, 1, true), { you: false, onlyAdmin: false, canChangeRole: true, canRemove: true, removeLabel: 'Remove' })
})
