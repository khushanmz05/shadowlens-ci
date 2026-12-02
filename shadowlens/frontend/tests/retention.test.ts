// Unit tests for the Data retention section logic (issue #58).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  changeLine, nextPurgeText, periodLabel, settingFromValue, settingLabel, settingOptions, settingValue, shortens, shortenWarning,
  type OrganisationRetention,
} from '../src/lib/retention.ts'

const policy = (patch: Partial<OrganisationRetention> = {}): OrganisationRetention => ({
  retention_days: null, effective_days: 30, source: 'default', default_days: 30, min_days: 7, max_days: 365,
  choices: [7, 14, 30, 90, 180, 365].map(days => ({ days, label: periodLabel(days) })),
  findings_retention_days: 365, purge_interval_hours: 24,
  last_purge_at: '2026-12-02T13:00:00+00:00', next_purge_at: '2026-12-03T13:00:00+00:00',
  history: [], can_change: true, ...patch,
})

test('periods and settings in words', () => {
  assert.equal(periodLabel(7), '1 week')
  assert.equal(periodLabel(365), '1 year')
  assert.equal(periodLabel(45), '45 days')
  assert.equal(settingLabel(null, 30), 'System default (1 month)')
  assert.equal(settingLabel(14, 30), '2 weeks')
})

test('select values round-trip', () => {
  assert.equal(settingValue(null), 'default')
  assert.equal(settingFromValue(settingValue(null)), null)
  assert.equal(settingFromValue(settingValue(90)), 90)
})

test('options: the default first, then the periods, with a custom value kept', () => {
  assert.deepEqual(settingOptions(policy()).map(o => o.value), ['default', '7', '14', '30', '90', '180', '365'])
  assert.deepEqual(settingOptions(policy({ retention_days: 45, effective_days: 45, source: 'organisation' })).map(o => o.value),
    ['default', '7', '14', '30', '45', '90', '180', '365'])
})

test('shortens compares effective periods', () => {
  assert.equal(shortens(policy(), 7), true)
  assert.equal(shortens(policy(), 90), false)
  assert.equal(shortens(policy(), null), false)
  assert.equal(shortens(policy({ retention_days: 90, effective_days: 90, source: 'organisation' }), null), true)
})

test('next purge, in Paris time, or before the first run', () => {
  assert.equal(nextPurgeText(policy()), '3 Dec 2026 at 14:00')
  assert.equal(nextPurgeText(policy({ next_purge_at: null })), 'when ShadowLens next starts')
})

test('the warning names the count and what is kept', () => {
  assert.equal(shortenWarning(policy(), 7, 12),
    'The next purge, 3 Dec 2026 at 14:00, permanently deletes the conversation text of 12 transcripts. From then on, conversations are kept for 1 week. Findings and metrics are not affected.')
  assert.match(shortenWarning(policy(), 7, 1), /of 1 transcript\./)
  assert.match(shortenWarning(policy(), 7, 0), /^No conversation is old enough/)
})

test('a change in one line', () => {
  assert.equal(changeLine({ changed_at: '2026-12-02T10:00:00+00:00', changed_by_name: 'Ana', old_days: null, new_days: 7 }, 30),
    '2 Dec 2026 · Ana: System default (1 month) → 1 week')
  assert.match(changeLine({ changed_at: '2026-12-02T10:00:00+00:00', changed_by_name: null, old_days: 7, new_days: null }, 30), /A former member: 1 week → System default/)
})
