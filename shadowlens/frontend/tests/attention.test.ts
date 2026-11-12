// Unit tests for the Needs attention logic (issue #67). Run with Node's own
// test runner (see docs/superpowers/plans/2026-11-12-needs-attention.md):
//   TZ=Europe/Paris node --experimental-strip-types --test tests/
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  dayFromKey, dayStatus, isAwaitingVerdict, localDayKey, parseDay, parsePeriod, periodDays, summarise,
} from '../src/lib/attention.ts'
import { formatReceived } from '../src/lib/format.ts'
import type { Transcript } from '../src/lib/types.ts'

let nextId = 1
const verdict = (value: 'confirmed' | 'false_alarm') =>
  ({ verdict: value, decided_by_user_id: 1, decided_by_name: 'Admin', decided_at: '2026-11-12T10:00:00+01:00' })
const t = (partial: Partial<Transcript>): Transcript =>
  ({ id: nextId++, filename: `file-${nextId}.txt`, uploaded_at: '2026-11-12T08:00:00+01:00', verdict: null, ...partial })

const today = new Date(2026, 10, 12, 15)

test('parsePeriod accepts 7, 14 and 30 and defaults to 14', () => {
  assert.equal(parsePeriod('7'), 7)
  assert.equal(parsePeriod('30'), 30)
  assert.equal(parsePeriod(null), 14)
  assert.equal(parsePeriod('99'), 14)
  assert.equal(parsePeriod('abc'), 14)
})

test('localDayKey uses the local calendar day', () => {
  assert.equal(localDayKey('2026-11-11T23:30:00+00:00'), '2026-11-12')
  assert.equal(localDayKey(undefined), null)
  assert.equal(localDayKey('nope'), null)
})

test('periodDays lists the period oldest first, ending today', () => {
  assert.deepEqual(periodDays(today, 7), [
    '2026-11-06', '2026-11-07', '2026-11-08', '2026-11-09', '2026-11-10', '2026-11-11', '2026-11-12',
  ])
  const thirty = periodDays(today, 30)
  assert.equal(thirty.length, 30)
  assert.equal(thirty[0], '2026-10-14')
  assert.equal(thirty[29], '2026-11-12')
})

test('parseDay keeps only a day inside the period', () => {
  const days = periodDays(today, 7)
  assert.equal(parseDay('2026-11-12', days), '2026-11-12')
  assert.equal(parseDay('2026-10-01', days), null)
  assert.equal(parseDay('x', days), null)
  assert.equal(parseDay(null, days), null)
})

test('isAwaitingVerdict: flagged or needs review without a verdict', () => {
  assert.equal(isAwaitingVerdict(t({ level: 'flagged' })), true)
  assert.equal(isAwaitingVerdict(t({ level: 'needs_review' })), true)
  assert.equal(isAwaitingVerdict(t({ level: 'flagged', verdict: verdict('false_alarm') })), false)
  assert.equal(isAwaitingVerdict(t({ level: 'cleared' })), false)
  assert.equal(isAwaitingVerdict(t({ level: null })), false)
})

test('dayStatus is the worst unresolved risk of the day', () => {
  assert.equal(dayStatus([]), 'empty')
  assert.equal(dayStatus([t({ level: 'flagged' })]), 'flagged')
  assert.equal(dayStatus([t({ level: 'needs_review', verdict: verdict('confirmed') })]), 'flagged')
  assert.equal(dayStatus([t({ level: 'flagged', verdict: verdict('false_alarm') }), t({ level: 'cleared' })]), 'cleared')
  assert.equal(dayStatus([t({ level: 'needs_review' }), t({ level: 'cleared' })]), 'needs_review')
  assert.equal(dayStatus([t({ level: null })]), 'unassessed')
  assert.equal(dayStatus([t({ level: null }), t({ level: 'cleared' })]), 'unassessed')
})

test('summarise counts the period, queues newest first and counts older ones', () => {
  const a = t({ level: 'flagged', uploaded_at: '2026-11-12T08:00:00+01:00' })
  const b = t({ level: 'needs_review', uploaded_at: '2026-11-12T10:00:00+01:00' })
  const c = t({ level: 'flagged', verdict: verdict('false_alarm'), uploaded_at: '2026-11-10T09:00:00+01:00' })
  const d = t({ level: 'cleared', uploaded_at: '2026-11-09T09:00:00+01:00' })
  const e = t({ level: 'needs_review', verdict: verdict('confirmed'), uploaded_at: '2026-11-08T09:00:00+01:00' })
  const f = t({ level: 'flagged', uploaded_at: '2026-10-20T09:00:00+02:00' })
  const g = t({ level: 'flagged', uploaded_at: undefined })

  const summary = summarise([a, b, c, d, e, f, g], 7, today)
  assert.equal(summary.flagged, 1)
  assert.equal(summary.needsReview, 1)
  assert.equal(summary.resolved, 2)
  assert.deepEqual(summary.queue.map(r => r.id), [b.id, a.id])
  assert.equal(summary.older, 2)
  assert.equal(summary.days.length, 7)
  const day = (key: string) => summary.days.find(entry => entry.key === key)
  assert.deepEqual(day('2026-11-12'), { key: '2026-11-12', status: 'flagged', count: 2 })
  assert.deepEqual(day('2026-11-11'), { key: '2026-11-11', status: 'empty', count: 0 })
  assert.deepEqual(day('2026-11-10'), { key: '2026-11-10', status: 'cleared', count: 1 })
  assert.deepEqual(day('2026-11-09'), { key: '2026-11-09', status: 'cleared', count: 1 })
  assert.deepEqual(day('2026-11-08'), { key: '2026-11-08', status: 'flagged', count: 1 })
})

test('formatReceived: today, yesterday, a date, a past year, unknown', () => {
  assert.equal(formatReceived('2026-11-12T09:05:00+01:00', today), 'Today 09:05')
  assert.equal(formatReceived('2026-11-11T14:03:00+01:00', today), 'Yesterday 14:03')
  assert.equal(formatReceived('2026-11-09T14:03:00+01:00', today), '9 Nov')
  assert.equal(formatReceived('2025-11-09T14:03:00+01:00', today), '9 Nov 2025')
  assert.equal(formatReceived(undefined, today), 'Unknown')
})

test('dayFromKey gives the local midnight of a day key', () => {
  const day = dayFromKey('2026-11-09')
  assert.equal(day.getFullYear(), 2026)
  assert.equal(day.getMonth(), 10)
  assert.equal(day.getDate(), 9)
  assert.equal(day.getHours(), 0)
})

test('timestamps without an offset are UTC (rows stored before uploads carried one)', () => {
  assert.equal(localDayKey('2026-11-11T23:30:00'), '2026-11-12')
  assert.equal(localDayKey('2026-11-11T23:30:00.255284'), '2026-11-12')
  assert.equal(formatReceived('2026-11-12T08:05:00', today), 'Today 09:05')
  const naive = t({ level: 'flagged', uploaded_at: '2026-11-12T09:30:00' })      // 10:30 Paris
  const offset = t({ level: 'flagged', uploaded_at: '2026-11-12T10:00:00+01:00' }) // 10:00 Paris
  assert.deepEqual(summarise([offset, naive], 7, today).queue.map(r => r.id), [naive.id, offset.id])
})
