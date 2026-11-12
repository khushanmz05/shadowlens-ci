// Needs attention (issue #67): which transcripts await a verdict, the three
// counts, and the awareness strip's day colours. Days are the browser's local
// calendar days. Pure functions with type-only imports, so Node's test runner
// can load this file directly (frontend/tests/attention.test.ts).
import type { Transcript } from '@/lib/types'
import { parseServerTime } from './time.ts'

export type Period = 7 | 14 | 30
export const PERIODS: Period[] = [7, 14, 30]

export function parsePeriod(value: string | null): Period {
  const number = Number(value)
  return (PERIODS as number[]).includes(number) ? number as Period : 14
}

const pad = (n: number) => String(n).padStart(2, '0')
const keyOf = (date: Date) => `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`

/** `YYYY-MM-DD` of the local day a timestamp falls on, or null when unknown. */
export function localDayKey(iso: string | null | undefined): string | null {
  const date = parseServerTime(iso)
  return date ? keyOf(date) : null
}

/** Local midnight of a `YYYY-MM-DD` day key. */
export function dayFromKey(key: string): Date {
  const [year, month, day] = key.split('-').map(Number)
  return new Date(year, month - 1, day)
}

/** The period's day keys, oldest first; the last one is today. */
export function periodDays(today: Date, period: Period): string[] {
  return Array.from({ length: period }, (_, index) => {
    const day = new Date(today.getFullYear(), today.getMonth(), today.getDate() - (period - 1 - index))
    return keyOf(day)
  })
}

/** A day from the URL, kept only when it is one of the period's days. */
export function parseDay(value: string | null, days: string[]): string | null {
  return value && days.includes(value) ? value : null
}

export function isAwaitingVerdict(record: Transcript): boolean {
  return (record.level === 'flagged' || record.level === 'needs_review') && !record.verdict
}

export type DayStatus = 'flagged' | 'needs_review' | 'cleared' | 'unassessed' | 'empty'

export const DAY_STATUS_LABELS: Record<DayStatus, string> = {
  flagged: 'Flagged, awaiting a verdict or confirmed incident',
  needs_review: 'Needs review, awaiting a verdict',
  cleared: 'All cleared or false alarm',
  unassessed: 'Not assessed',
  empty: 'No transcripts',
}

const isConfirmed = (record: Transcript) => record.verdict?.verdict === 'confirmed'
const isResolved = (record: Transcript) =>
  record.verdict?.verdict === 'false_alarm' || (record.level === 'cleared' && !isConfirmed(record))

/**
 * Worst unresolved risk of a day (spec §5): red for a flagged transcript
 * awaiting a verdict or any confirmed incident, amber for needs review
 * awaiting a verdict, green only when every transcript is cleared or a false
 * alarm. Transcripts the classifier could not assess keep the day grey.
 */
export function dayStatus(records: Transcript[]): DayStatus {
  if (!records.length) return 'empty'
  if (records.some(r => isConfirmed(r) || (r.level === 'flagged' && !r.verdict))) return 'flagged'
  if (records.some(r => r.level === 'needs_review' && !r.verdict)) return 'needs_review'
  return records.every(isResolved) ? 'cleared' : 'unassessed'
}

export type DaySummary = { key: string; status: DayStatus; count: number }
export type AttentionSummary = {
  days: DaySummary[]
  /** Flagged, awaiting a verdict, received in the period. */
  flagged: number
  /** Needs review, awaiting a verdict, received in the period. */
  needsReview: number
  /** Cleared or marked false alarm, received in the period. */
  resolved: number
  /** Awaiting a verdict and received in the period, newest first. */
  queue: Transcript[]
  /** Awaiting a verdict but received before the period (or on an unknown date). */
  older: number
}

export function summarise(records: Transcript[], period: Period, today: Date): AttentionSummary {
  const keys = periodDays(today, period)
  const byDay = new Map<string, Transcript[]>(keys.map(key => [key, []]))
  let older = 0
  for (const record of records) {
    const bucket = byDay.get(localDayKey(record.uploaded_at) ?? '')
    if (bucket) bucket.push(record)
    else if (isAwaitingVerdict(record)) older += 1
  }
  const inPeriod = keys.flatMap(key => byDay.get(key)!)
  const time = (record: Transcript) => parseServerTime(record.uploaded_at)?.getTime() ?? 0
  return {
    days: keys.map(key => ({ key, status: dayStatus(byDay.get(key)!), count: byDay.get(key)!.length })),
    flagged: inPeriod.filter(r => r.level === 'flagged' && !r.verdict).length,
    needsReview: inPeriod.filter(r => r.level === 'needs_review' && !r.verdict).length,
    resolved: inPeriod.filter(isResolved).length,
    queue: inPeriod.filter(isAwaitingVerdict).sort((a, b) => time(b) - time(a)),
    older,
  }
}
