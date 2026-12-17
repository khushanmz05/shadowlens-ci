// Unit tests for the permission helpers (issue #59).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { organisationPages } from '../src/lib/organisation.ts'
import { managePermissions } from '../src/lib/permissions.ts'
import { changeLine, differenceLine, hasPermission, scopeLine, viewedAt, viewerName } from '../src/lib/permissions.ts'

test('hasPermission uses the list, or the role for an older session', () => {
  assert.equal(hasPermission({ role: 'manager', permissions: ['read_findings'] }, 'upload'), false)
  assert.equal(hasPermission({ role: 'manager', permissions: ['read_findings', 'review'] }, 'review'), true)
  assert.equal(hasPermission({ role: 'manager' }, 'upload'), true)
  assert.equal(hasPermission({ role: 'manager' }, 'read_content'), false)
  assert.equal(hasPermission({ role: 'admin' }, 'manage_members'), true)
  assert.equal(hasPermission(null, 'read_findings'), false)
})

test('a manager’s differences from the defaults in one line', () => {
  const defaults = ['read_findings', 'export_reports', 'upload']
  assert.equal(differenceLine('manager', defaults), '')
  assert.equal(differenceLine('manager', [...defaults, 'read_content', 'review', 'all_teams']), 'Also reads conversations, gives verdicts and sees all teams')
  assert.equal(differenceLine('manager', ['read_findings', 'upload', 'all_teams']), 'Also sees all teams · No report exports')
  assert.equal(differenceLine('admin', ['read_findings']), '')
})

test('the team scope line', () => {
  assert.equal(scopeLine({ role: 'manager', permissions: ['read_findings'], team_name: 'Sales' }), 'You see the Sales team’s transcripts and your own uploads.')
  assert.match(scopeLine({ role: 'manager', permissions: ['read_findings'], team_name: null }), /^You see only the transcripts you uploaded/)
  assert.equal(scopeLine({ role: 'manager', permissions: ['all_teams'] }), '')
  assert.equal(scopeLine({ role: 'admin' }), '')
})

test('views and changes in words, in Paris time', () => {
  const view = { id: 1, transcript_id: 3, filename: 'a.txt', user_id: 2, user_name: null, viewed_at: '2026-12-02T13:03:00+00:00' }
  assert.equal(viewedAt(view), '2 Dec 2026 at 14:03')
  assert.equal(viewerName(view), 'A former member')
  assert.equal(changeLine({ id: 1, changed_at: '2026-12-02T10:00:00+00:00', changed_by_name: 'Ana', permission: 'read_content', granted: true }), '2 Dec 2026 · Ana switched on Read conversations')
})

test('managePermissions: the sidebar lists the same Organisation pages as the API allows (#90)', () => {
  const slugs = (membership: Parameters<typeof managePermissions>[0]) => organisationPages(managePermissions(membership)).map(page => page.slug)
  const everyone = ['', 'members', 'teams', 'retention']
  const all = [...everyone, 'access-log', 'invitations', 'api-keys', 'settings']
  assert.deepEqual(slugs({ role: 'admin', permissions: ['manage_members', 'manage_settings', 'manage_organisation'] }), all)
  assert.deepEqual(slugs({ role: 'manager', permissions: ['read_findings'] }), everyone)
  assert.deepEqual(slugs({ role: 'admin' }), all, 'an older session has no list: the role decides')
  assert.deepEqual(slugs({ role: 'manager' }), everyone)
})
