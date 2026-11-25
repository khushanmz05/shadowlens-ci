// Unit tests for the Incidents list logic (issue #67, PR 4).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  DEFAULT_INCIDENT_PARAMS, confirmerName, countLine, filterIncidents, incidentSearch, parseIncidentParams, sortIncidents, withIncidentChange,
  type IncidentParams,
} from '../src/lib/incidents.ts'
import type { Transcript } from '../src/lib/types.ts'

let nextId = 1
const today = new Date(2026, 10, 25, 12)
const incident = (decidedAt: string | undefined, partial: Partial<Transcript> = {}, verdict: 'confirmed' | 'false_alarm' = 'confirmed'): Transcript => ({
  id: nextId++,
  filename: `file-${nextId}.txt`,
  uploaded_at: '2026-01-01T08:00:00+01:00',
  hazard: 'privacy_leak',
  verdict: { verdict, decided_by_user_id: 1, decided_by_name: 'Ana', decided_at: decidedAt as string },
  ...partial,
})
const parse = (query: string) => parseIncidentParams(new URLSearchParams(query))
const ids = (rows: Transcript[]) => rows.map(r => r.id)
const all = (patch: Partial<IncidentParams> = {}): IncidentParams => ({ ...DEFAULT_INCIDENT_PARAMS, ...patch })

test('parseIncidentParams: empty gives the defaults', () => {
  assert.deepEqual(parse(''), { period: 'all', hazard: '', page: 1 })
})

test('parseIncidentParams: unknown values fall back', () => {
  assert.deepEqual(parse('period=12&hazard=weather&page=-1'), DEFAULT_INCIDENT_PARAMS)
  assert.deepEqual(parse('period=30&hazard=fraud&page=2'), { period: 30, hazard: 'fraud', page: 2 })
})

test('incidentSearch omits defaults and round-trips', () => {
  assert.equal(incidentSearch(DEFAULT_INCIDENT_PARAMS).toString(), '')
  const full: IncidentParams = { period: 7, hazard: 'privacy_leak', page: 3 }
  assert.deepEqual(parseIncidentParams(incidentSearch(full)), full)
})

test('withIncidentChange resets the page unless the page changes', () => {
  const p3 = all({ page: 3 })
  assert.equal(withIncidentChange(p3, { hazard: 'fraud' }).page, 1)
  assert.equal(withIncidentChange(p3, { page: 4 }).page, 4)
})

test('filterIncidents: period counts today and N-1 days back, on the confirmation day', () => {
  const inside = incident('2026-11-19T10:00:00+01:00')
  const outside = incident('2026-11-18T10:00:00+01:00')
  const oldUploadDecidedYesterday = incident('2026-11-24T09:00:00+01:00', { uploaded_at: '2025-03-01T08:00:00+01:00' })
  assert.deepEqual(ids(filterIncidents([inside, outside, oldUploadDecidedYesterday], all({ period: 7 }), today)), [inside.id, oldUploadDecidedYesterday.id])
})

test('filterIncidents: offset-less confirmation times are UTC', () => {
  const lateUtc = incident('2026-11-18T23:30:00') // 19 Nov in Paris
  assert.deepEqual(ids(filterIncidents([lateUtc], all({ period: 7 }), today)), [lateUtc.id])
})

test('filterIncidents: hazard, non-confirmed rows dropped, missing decided_at only dropped with a period', () => {
  const fraud = incident('2026-11-20T10:00:00+01:00', { hazard: 'fraud' })
  const privacy = incident('2026-11-20T10:00:00+01:00')
  const falseAlarm = incident('2026-11-20T10:00:00+01:00', {}, 'false_alarm')
  const undated = incident(undefined)
  const rows = [fraud, privacy, falseAlarm, undated]
  assert.deepEqual(ids(filterIncidents(rows, all({ hazard: 'fraud' }), today)), [fraud.id])
  assert.deepEqual(ids(filterIncidents(rows, all(), today)), [fraud.id, privacy.id, undated.id])
  assert.deepEqual(ids(filterIncidents(rows, all({ period: 30 }), today)), [fraud.id, privacy.id])
})

test('sortIncidents: newest confirmed first, missing last', () => {
  const old = incident('2026-10-01T10:00:00+01:00')
  const recent = incident('2026-11-24T10:00:00+01:00')
  const undated = incident(undefined)
  assert.deepEqual(ids(sortIncidents([undated, old, recent])), [recent.id, old.id, undated.id])
})

test('confirmerName falls back to a former member', () => {
  assert.equal(confirmerName(incident('2026-11-20T10:00:00+01:00')), 'Ana')
  const gone = incident('2026-11-20T10:00:00+01:00')
  gone.verdict!.decided_by_name = null
  assert.equal(confirmerName(gone), 'a former member')
})

test('countLine: singular, plural, period wording', () => {
  assert.equal(countLine(1, 7), '1 confirmed incident · last 7 days')
  assert.equal(countLine(3, 'all'), '3 confirmed incidents · all time')
  assert.equal(countLine(0, 30), '0 confirmed incidents · last 30 days')
})

test('countLine names the hazard filter', () => {
  assert.equal(countLine(2, 'all', 'fraud'), '2 confirmed fraud incidents · all time')
  assert.equal(countLine(1, 7, 'privacy_leak'), '1 confirmed privacy leak incident · last 7 days')
})
