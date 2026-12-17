// Unit tests for what the Organisation overview suggests (issue #90).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import type { ApiKey } from '../src/lib/apiKeys.ts'
import type { Member } from '../src/lib/organisation.ts'
import { memberMix, worthChecking } from '../src/lib/organisationOverview.ts'

const NOW = new Date('2026-12-17T12:00:00Z')
const all = { manage_members: true, manage_settings: true }
const member = (user_id: number, role: Member['role'], patch: Partial<Member> = {}): Member =>
  ({ user_id, email: `u${user_id}@x.test`, display_name: `User ${user_id}`, role, team_id: 1, permissions: [], ...patch })
const key = (name: string, expires_at: string | null): ApiKey =>
  ({ id: 1, name, prefix: 'sl', scopes: [], created_by_name: null, created_at: '2026-12-01T00:00:00', last_used_at: null, expires_at })
const twoAdmins = [member(1, 'admin'), member(2, 'admin')]
const check = (patch: Partial<Parameters<typeof worthChecking>[0]>) =>
  worthChecking({ members: twoAdmins, teamCount: 1, keys: [], permissions: all, now: NOW, ...patch })

test('memberMix counts admins and managers', () => {
  assert.equal(memberMix([member(1, 'admin'), member(2, 'manager'), member(3, 'manager')]), '1 admin, 2 managers')
  assert.equal(memberMix(twoAdmins), '2 admins')
})

test('nothing to check gives nothing', () => assert.deepEqual(check({}), []))

test('one admin, or one member', () => {
  const [only] = check({ members: [member(1, 'admin'), member(2, 'manager')] })
  assert.deepEqual([only.text, only.slug], ['User 1 is the only admin. If they lose access, nobody can manage the organisation.', 'members'])
  const [alone] = check({ members: [member(1, 'admin')] })
  assert.deepEqual([alone.text, alone.slug], ['You are the only member.', 'invitations'])
})

test('managers without a team, unless they see every team or there are none', () => {
  const lost = member(3, 'manager', { team_id: null })
  assert.equal(check({ members: [...twoAdmins, lost] })[0].text, 'User 3 has no team, so they see only their own uploads.')
  assert.equal(check({ members: [...twoAdmins, lost, member(4, 'manager', { team_id: null })] })[0].text, '2 managers have no team, so they see only their own uploads.')
  assert.deepEqual(check({ members: [...twoAdmins, { ...lost, permissions: ['all_teams'] }] }), [])
  assert.deepEqual(check({ members: [...twoAdmins, lost], teamCount: 0 }), [])
})

test('API keys that expire within 14 days', () => {
  const [soon] = check({ keys: [key('Gateway', '2026-12-30T00:00:00')] })
  assert.deepEqual([soon.text, soon.slug], ['The API key Gateway expires on 30 Dec 2026. Systems using it will then be refused.', 'api-keys'])
  assert.deepEqual(check({ keys: [key('Later', '2027-01-15T00:00:00'), key('Never', null), key('Gone', '2026-12-01T00:00:00')] }), [])
})

test('no suggestion without the permission to act on it', () => {
  const members = [member(1, 'admin'), member(2, 'manager', { team_id: null })]
  assert.deepEqual(check({ members, keys: [key('Gateway', '2026-12-30T00:00:00')], permissions: {} }), [])
})
