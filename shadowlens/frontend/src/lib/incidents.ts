// Incidents (issue #67, PR 4): transcripts an admin confirmed, filtered by
// period and hazard, newest confirmed first. The period counts from the
// confirmation day: a transcript becomes an incident when it is confirmed.
// Pure functions with type-only imports of app modules, so Node's test runner
// loads this file directly (tests/incidents.test.ts).
import type { Transcript } from '@/lib/types'
import { localDayKey } from './attention.ts'
import { parseServerTime } from './time.ts'
import { HAZARD_KEYS } from './transcriptList.ts'

export type IncidentPeriod = 7 | 30 | 90 | 'all'
export const INCIDENT_PERIODS: IncidentPeriod[] = [7, 30, 90, 'all']
export const PERIOD_LABELS: Record<IncidentPeriod, string> = { 7: 'Last 7 days', 30: 'Last 30 days', 90: 'Last 90 days', all: 'All time' }

export type IncidentParams = { period: IncidentPeriod; hazard: string; page: number }
export const DEFAULT_INCIDENT_PARAMS: IncidentParams = { period: 'all', hazard: '', page: 1 }

export function parseIncidentParams(search: URLSearchParams): IncidentParams {
  const period = Number(search.get('period'))
  const hazard = search.get('hazard') ?? ''
  const page = Number(search.get('page'))
  return {
    period: period === 7 || period === 30 || period === 90 ? period : 'all',
    hazard: HAZARD_KEYS.includes(hazard) ? hazard : '',
    page: Number.isInteger(page) && page >= 1 ? page : 1,
  }
}

export function incidentSearch(params: IncidentParams): URLSearchParams {
  const search = new URLSearchParams()
  if (params.period !== 'all') search.set('period', String(params.period))
  if (params.hazard) search.set('hazard', params.hazard)
  if (params.page !== 1) search.set('page', String(params.page))
  return search
}

/** Apply a change; anything but a page change goes back to page 1. */
export function withIncidentChange(params: IncidentParams, patch: Partial<IncidentParams>): IncidentParams {
  const onlyPage = Object.keys(patch).every(key => key === 'page')
  return { ...params, ...patch, page: onlyPage ? patch.page ?? params.page : 1 }
}

/** The local day key `N - 1` days before `today`, so the period includes today. */
function periodStart(today: Date, days: number): string {
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate() - (days - 1))
  return localDayKey(start.toISOString()) as string
}

export function filterIncidents(records: Transcript[], params: IncidentParams, today: Date): Transcript[] {
  const start = params.period === 'all' ? null : periodStart(today, params.period)
  return records.filter(record => {
    if (record.verdict?.verdict !== 'confirmed') return false
    if (params.hazard && record.hazard !== params.hazard) return false
    if (start) {
      const day = localDayKey(record.verdict.decided_at)
      if (!day || day < start) return false
    }
    return true
  })
}

const decided = (record: Transcript) => parseServerTime(record.verdict?.decided_at)?.getTime() ?? null

export function sortIncidents(records: Transcript[]): Transcript[] {
  return [...records].sort((a, b) => {
    const x = decided(a), y = decided(b)
    if (x !== y) {
      if (x == null) return 1
      if (y == null) return -1
      return y - x
    }
    return String(a.id).localeCompare(String(b.id), undefined, { numeric: true })
  })
}

export function confirmerName(record: Transcript): string {
  return record.verdict?.decided_by_name || 'a former member'
}

/** Hazard words for running text; the same labels as HAZARDS in components/HazardLabel.tsx. */
const HAZARD_WORDS: Record<string, string> = { privacy_leak: 'privacy leak', fraud: 'fraud', illegal_content: 'illegal content', policy_violation: 'policy violation', other: 'other illegal request' }

/** "3 confirmed incidents · last 30 days"; with a hazard, "2 confirmed fraud incidents · all time". */
export function countLine(count: number, period: IncidentPeriod, hazard = ''): string {
  const kind = HAZARD_WORDS[hazard] ? `${HAZARD_WORDS[hazard]} ` : ''
  return `${count} confirmed ${kind}incident${count === 1 ? '' : 's'} · ${PERIOD_LABELS[period].toLowerCase()}`
}
