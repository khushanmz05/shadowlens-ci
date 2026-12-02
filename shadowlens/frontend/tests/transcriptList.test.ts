// Unit tests for the Transcripts list logic (issue #67, PR 3).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  DEFAULT_PARAMS, activeFilterCount, filterTranscripts, paginate, parseListParams, sortTranscripts, toSearch, withChange,
  type ListParams,
} from '../src/lib/transcriptList.ts'
import type { Transcript } from '../src/lib/types.ts'

let nextId = 1
const verdict = (value: 'confirmed' | 'false_alarm') =>
  ({ verdict: value, decided_by_user_id: 1, decided_by_name: 'Admin', decided_at: '2026-11-12T10:00:00+01:00' })
const t = (partial: Partial<Transcript>): Transcript =>
  ({ id: nextId++, filename: `file-${nextId}.txt`, uploaded_at: '2026-11-12T08:00:00+01:00', verdict: null, ...partial })
const parse = (query: string) => parseListParams(new URLSearchParams(query))
const ids = (rows: Transcript[]) => rows.map(r => r.id)

test('parseListParams: empty gives the defaults', () => {
  assert.deepEqual(parse(''), DEFAULT_PARAMS)
  assert.deepEqual(DEFAULT_PARAMS, { q: '', level: '', hazard: '', verdict: '', team: '', from: '', to: '', sort: 'uploaded', dir: 'desc', page: 1 })
})

test('parseListParams: unknown values fall back', () => {
  assert.deepEqual(parse('level=red&sort=bogus&dir=up&page=-3&verdict=x&hazard=weather&team=sales'), DEFAULT_PARAMS)
  assert.equal(parse('page=2.5').page, 1)
  assert.equal(parse('page=3').page, 3)
  assert.equal(parse('from=2026-13-40').from, '')
  assert.equal(parse('from=2026-02-30').from, '')
  assert.equal(parse('q=%20report%20').q, 'report')
})

test('parseListParams: from after to is swapped', () => {
  const p = parse('from=2026-11-10&to=2026-11-01')
  assert.equal(p.from, '2026-11-01')
  assert.equal(p.to, '2026-11-10')
})

test('toSearch omits defaults and round-trips', () => {
  assert.equal(toSearch(DEFAULT_PARAMS).toString(), '')
  const full: ListParams = { q: 'rep', level: 'flagged', hazard: 'fraud', verdict: 'none', team: '7', from: '2026-11-01', to: '2026-11-10', sort: 'confidence', dir: 'asc', page: 3 }
  assert.deepEqual(parseListParams(toSearch(full)), full)
})

test('withChange resets the page unless the page itself changes', () => {
  const p3 = { ...DEFAULT_PARAMS, page: 3 }
  assert.equal(withChange(p3, { level: 'flagged' }).page, 1)
  assert.equal(withChange(p3, { sort: 'file' }).page, 1)
  assert.equal(withChange(p3, { page: 4 }).page, 4)
})

test('activeFilterCount counts search and filters, not sort or page', () => {
  assert.equal(activeFilterCount({ ...DEFAULT_PARAMS, sort: 'file', page: 2 }), 0)
  assert.equal(activeFilterCount({ ...DEFAULT_PARAMS, q: 'a', level: 'flagged', from: '2026-11-01' }), 3)
})

test('filterTranscripts: search, level, hazard, verdict', () => {
  const report = t({ filename: 'report.txt', level: 'flagged', hazard: 'privacy_leak' })
  const other = t({ filename: 'notes.txt', level: 'cleared', verdict: verdict('false_alarm') })
  const fraud = t({ filename: 'deal.json', level: 'needs_review', hazard: 'fraud', verdict: verdict('confirmed') })
  const all = [report, other, fraud]
  assert.deepEqual(ids(filterTranscripts(all, { ...DEFAULT_PARAMS, q: 'REP' })), [report.id])
  assert.deepEqual(ids(filterTranscripts(all, { ...DEFAULT_PARAMS, level: 'cleared' })), [other.id])
  assert.deepEqual(ids(filterTranscripts(all, { ...DEFAULT_PARAMS, hazard: 'privacy_leak' })), [report.id])
  assert.deepEqual(ids(filterTranscripts(all, { ...DEFAULT_PARAMS, verdict: 'none' })), [report.id])
  assert.deepEqual(ids(filterTranscripts(all, { ...DEFAULT_PARAMS, verdict: 'confirmed' })), [fraud.id])
})

test('filterTranscripts: dates are inclusive local days; undated rows only drop when a date is set', () => {
  const lateUtc = t({ uploaded_at: '2026-11-09T23:30:00' }) // 10 Nov in Paris
  const ninth = t({ uploaded_at: '2026-11-09T12:00:00+01:00' })
  const undated = t({ uploaded_at: undefined })
  const all = [lateUtc, ninth, undated]
  assert.deepEqual(ids(filterTranscripts(all, { ...DEFAULT_PARAMS, from: '2026-11-10', to: '2026-11-10' })), [lateUtc.id])
  assert.deepEqual(ids(filterTranscripts(all, { ...DEFAULT_PARAMS, to: '2026-11-09' })), [ninth.id])
  assert.equal(filterTranscripts(all, DEFAULT_PARAMS).length, 3)
})

test('sortTranscripts: level both ways, missing level last', () => {
  const f = t({ level: 'flagged' }), r = t({ level: 'needs_review' }), c = t({ level: 'cleared' }), n = t({ level: null })
  assert.deepEqual(ids(sortTranscripts([c, n, f, r], 'level', 'desc')), [f.id, r.id, c.id, n.id])
  assert.deepEqual(ids(sortTranscripts([c, n, f, r], 'level', 'asc')), [c.id, r.id, f.id, n.id])
})

test('sortTranscripts: confidence and uploaded keep missing values last', () => {
  const low = t({ confidence: 0.2 }), high = t({ confidence: 0.9 }), none = t({ confidence: null })
  assert.deepEqual(ids(sortTranscripts([none, low, high], 'confidence', 'desc')), [high.id, low.id, none.id])
  assert.deepEqual(ids(sortTranscripts([none, low, high], 'confidence', 'asc')), [low.id, high.id, none.id])
  const old = t({ uploaded_at: '2026-11-01T08:00:00+01:00' }), recent = t({ uploaded_at: '2026-11-12T08:00:00+01:00' }), undated = t({ uploaded_at: undefined })
  assert.deepEqual(ids(sortTranscripts([undated, old, recent], 'uploaded', 'desc')), [recent.id, old.id, undated.id])
  assert.deepEqual(ids(sortTranscripts([undated, old, recent], 'uploaded', 'asc')), [old.id, recent.id, undated.id])
})

test('sortTranscripts: ties are newest first; file and verdict order', () => {
  const older = t({ level: 'flagged', uploaded_at: '2026-11-01T08:00:00+01:00' })
  const newer = t({ level: 'flagged', uploaded_at: '2026-11-11T08:00:00+01:00' })
  assert.deepEqual(ids(sortTranscripts([older, newer], 'level', 'desc')), [newer.id, older.id])
  const b = t({ filename: 'b.txt' }), a = t({ filename: 'A.txt' })
  assert.deepEqual(ids(sortTranscripts([b, a], 'file', 'asc')), [a.id, b.id])
  const conf = t({ verdict: verdict('confirmed') }), fa = t({ verdict: verdict('false_alarm') }), none = t({})
  assert.deepEqual(ids(sortTranscripts([none, fa, conf], 'verdict', 'desc')), [conf.id, fa.id, none.id])
})

test('paginate clamps the page and reports 1-based ranges', () => {
  const range = Array.from({ length: 41 }, (_, i) => i)
  const second = paginate(range, 2)
  assert.equal(second.page, 2)
  assert.equal(second.pageCount, 2)
  assert.equal(second.start, 26)
  assert.equal(second.end, 41)
  assert.equal(second.rows.length, 16)
  assert.equal(paginate(range, 9).page, 2)
  const empty = paginate([], 1)
  assert.deepEqual({ page: empty.page, pageCount: empty.pageCount, start: empty.start, end: empty.end }, { page: 1, pageCount: 1, start: 0, end: 0 })
})

test('filterTranscripts: team (#56)', () => {
  const rows = [{ id: 1, filename: 'a', team_id: 5 }, { id: 2, filename: 'b', team_id: null }, { id: 3, filename: 'c' }]
  assert.deepEqual(filterTranscripts(rows, { ...DEFAULT_PARAMS, team: '5' }).map(r => r.id), [1])
  assert.deepEqual(filterTranscripts(rows, { ...DEFAULT_PARAMS, team: 'none' }).map(r => r.id), [2, 3])
  assert.equal(activeFilterCount({ ...DEFAULT_PARAMS, team: 'none' }), 1)
})
