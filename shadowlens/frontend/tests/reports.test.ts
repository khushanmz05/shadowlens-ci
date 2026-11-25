// Unit tests for the Reports logic (issue #67, PR 5).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { hazardLinks, hazardRows, reportCounts } from '../src/lib/reports.ts'
import type { Transcript } from '../src/lib/types.ts'

let nextId = 1
const t = (level: Transcript['level'], hazard: string | null, verdict?: 'confirmed' | 'false_alarm'): Transcript => ({
  id: nextId++, filename: 'f.txt', level, hazard,
  verdict: verdict ? { verdict, decided_by_user_id: 1, decided_by_name: 'Ana', decided_at: '2026-11-20T10:00:00+01:00' } : null,
})

const records = [
  t('flagged', 'privacy_leak', 'confirmed'),
  t('flagged', 'privacy_leak'),
  t('needs_review', 'fraud', 'false_alarm'),
  t('needs_review', 'fraud'),
  t('flagged', 'fraud', 'confirmed'),
  t('cleared', null),
  t('cleared', null, 'false_alarm'),
  t(null, null),
]

test('reportCounts: analysed, confirmed, false alarms, awaiting a verdict', () => {
  assert.deepEqual(reportCounts(records), { analysed: 8, confirmed: 2, falseAlarms: 2, awaiting: 2 })
  assert.deepEqual(reportCounts([]), { analysed: 0, confirmed: 0, falseAlarms: 0, awaiting: 0 })
})

test('hazardRows: every hazard in the fixed order, predicted vs confirmed vs false alarm', () => {
  const rows = hazardRows(records)
  assert.deepEqual(rows.map(r => r.hazard), ['privacy_leak', 'fraud', 'illegal_content', 'policy_violation', 'other', null])
  assert.deepEqual(rows[0], { hazard: 'privacy_leak', predicted: 2, confirmed: 1, falseAlarms: 0, awaiting: 1 })
  assert.deepEqual(rows[1], { hazard: 'fraud', predicted: 3, confirmed: 1, falseAlarms: 1, awaiting: 1 })
  assert.deepEqual(rows[2], { hazard: 'illegal_content', predicted: 0, confirmed: 0, falseAlarms: 0, awaiting: 0 })
  assert.deepEqual(rows[5], { hazard: null, predicted: 0, confirmed: 0, falseAlarms: 1, awaiting: 0 })
})

test('hazardRows: the "no hazard predicted" row only appears when it has a verdict', () => {
  assert.deepEqual(hazardRows([t('cleared', null)]).map(r => r.hazard), ['privacy_leak', 'fraud', 'illegal_content', 'policy_violation', 'other'])
})

test('hazardLinks point at the pre-filtered lists', () => {
  assert.deepEqual(hazardLinks('fraud'), {
    predicted: '/transcripts?hazard=fraud',
    confirmed: '/incidents?hazard=fraud',
    falseAlarms: '/transcripts?hazard=fraud&verdict=false_alarm',
    awaiting: '/transcripts?hazard=fraud&verdict=none',
  })
})
