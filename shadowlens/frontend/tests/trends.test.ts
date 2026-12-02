// Unit tests for the Usage trends logic (issue #67, PR 5).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  barLabel, barSegments, fillPeriods, formatScore, parseTrendParams, rangeLine, tickLabel, trendSearch,
  type TrendPeriod, type Trends,
} from '../src/lib/trends.ts'

const LEVELS = ['poor', 'weak', 'adequate', 'good', 'excellent']
const dist = (poor = 0, weak = 0, adequate = 0, good = 0, excellent = 0) => ({ poor, weak, adequate, good, excellent })
const period = (key: string, label: string, distribution = dist(1), missing = 0): TrendPeriod => {
  const classified = Object.values(distribution).reduce((a, b) => a + b, 0)
  return { period: key, label, total_transcripts: classified + missing, classified_transcripts: classified, missing_quality: missing, average_score: classified ? 2 : null, distribution, data_status: 'complete' }
}
const trends = (periods: TrendPeriod[], total = periods.reduce((a, p) => a + p.total_transcripts, 0), bucket: Trends['bucket'] = 'month'): Trends => ({
  bucket, group_by: null, quality_levels: LEVELS, periods, breakdown: null,
  summary: { total_transcripts: total, classified_transcripts: 0, missing_quality: 0, undated_transcripts: 0, average_score: null, first_period: periods[0]?.period ?? null, last_period: periods.at(-1)?.period ?? null, data_status: 'complete' },
})

test('parseTrendParams: defaults, valid values, fallbacks', () => {
  const parse = (q: string) => parseTrendParams(new URLSearchParams(q))
  assert.deepEqual(parse(''), { bucket: 'month', breakdown: 'none' })
  assert.deepEqual(parse('bucket=week&breakdown=user'), { bucket: 'week', breakdown: 'user' })
  assert.deepEqual(parse('bucket=year&breakdown=team'), { bucket: 'month', breakdown: 'team' })
  assert.deepEqual(parse('breakdown=department'), { bucket: 'month', breakdown: 'none' })
})

test('trendSearch omits defaults and round-trips', () => {
  assert.equal(trendSearch({ bucket: 'month', breakdown: 'none' }).toString(), '')
  assert.equal(trendSearch({ bucket: 'day', breakdown: 'user' }).toString(), 'bucket=day&breakdown=user')
})

test('formatScore: two decimals out of 5, or unavailable', () => {
  assert.equal(formatScore(2.7), '2.70 / 5')
  assert.equal(formatScore(null), 'Not available')
})

test('rangeLine names the count, the range and the bucket', () => {
  assert.equal(rangeLine(trends([period('2026-05', 'May 2026'), period('2026-11', 'November 2026')])), '2 transcripts · May 2026 – November 2026 · monthly')
  assert.equal(rangeLine(trends([period('2026-11-02', 'Week of 2 Nov 2026')], 1, 'week')), '1 transcript · 2 Nov – 8 Nov 2026 · weekly')
  assert.equal(rangeLine(trends([], 3)), '3 transcripts · no upload dates')
  assert.equal(rangeLine(trends([], 0)), '0 transcripts')
  assert.equal(rangeLine(trends([period('2025-12-29', 'Week of 29 Dec 2025'), period('2026-01-12', 'Week of 12 Jan 2026')], 2, 'week')), '2 transcripts · 29 Dec 2025 – 18 Jan 2026 · weekly')
})

test('fillPeriods adds empty months, weeks and days between the first and last', () => {
  const months = fillPeriods([period('2026-10', 'October 2026'), period('2027-01', 'January 2027')], 'month')
  assert.deepEqual(months.map(p => p.label), ['October 2026', 'November 2026', 'December 2026', 'January 2027'])
  assert.equal(months[1].total_transcripts, 0)
  assert.equal(months[1].average_score, null)
  const weeks = fillPeriods([period('2026-10-26', 'Week of 26 Oct 2026'), period('2026-11-09', 'Week of 9 Nov 2026')], 'week')
  assert.deepEqual(weeks.map(p => p.label), ['Week of 26 Oct 2026', 'Week of 2 Nov 2026', 'Week of 9 Nov 2026'])
  const days = fillPeriods([period('2026-10-31', '31 Oct 2026'), period('2026-11-02', '2 Nov 2026')], 'day')
  assert.deepEqual(days.map(p => p.period), ['2026-10-31', '2026-11-01', '2026-11-02'])
  assert.deepEqual(fillPeriods([], 'day'), [])
})

test('barSegments: worst level at the base, no zero segments, missing on top', () => {
  const segments = barSegments(period('2026-11', 'November 2026', dist(2, 0, 3, 0, 1), 1), LEVELS)
  assert.deepEqual(segments.map(s => [s.level, s.count]), [['poor', 2], ['adequate', 3], ['excellent', 1], ['missing', 1]])
})

test('barLabel reads every count, the average and the period', () => {
  assert.equal(
    barLabel(period('2026-11', 'November 2026', dist(2, 0, 3, 0, 1), 1), LEVELS),
    'November 2026: 7 transcripts. Poor 2, Adequate 3, Excellent 1, No quality label 1. Average score 2.00 / 5.',
  )
  assert.equal(barLabel({ ...period('2026-12', 'December 2026', dist()), average_score: null }, LEVELS), 'December 2026: no transcripts.')
})

test('tickLabel: short labels, the year on the first tick and in January, sparse for days and weeks', () => {
  const months = fillPeriods([period('2026-11', 'November 2026'), period('2027-02', 'February 2027')], 'month')
  assert.deepEqual(months.map((p, i) => tickLabel(p, i, 'month')), ['Nov 2026', 'Dec', 'Jan 2027', 'Feb'])
  const days = fillPeriods([period('2026-11-01', '1 Nov 2026'), period('2026-11-15', '15 Nov 2026')], 'day')
  assert.deepEqual(days.map((p, i) => tickLabel(p, i, 'day')).filter(Boolean), ['1 Nov', '8 Nov', '15 Nov'])
  const weeks = fillPeriods([period('2026-10-05', 'Week of 5 Oct 2026'), period('2026-11-30', 'Week of 30 Nov 2026')], 'week')
  assert.deepEqual(weeks.map((p, i) => tickLabel(p, i, 'week')).filter(Boolean), ['5 Oct', '2 Nov', '30 Nov'])
})
