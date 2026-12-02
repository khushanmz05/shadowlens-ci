// Transcripts list (issue #67, PR 3): search, filters, sort and page, all kept
// in the URL. The list endpoint returns every transcript, so this works on the
// loaded records. Pure functions with type-only imports of app modules, so
// Node's test runner loads this file directly (tests/transcriptList.test.ts).
import type { Level } from '@/components/LevelBadge'
import type { Transcript } from '@/lib/types'
import { localDayKey } from './attention.ts'
import { parseServerTime } from './time.ts'
import { matchesTeam, parseTeamParam } from './teams.ts'

export const PAGE_SIZE = 25

export type SortKey = 'uploaded' | 'level' | 'hazard' | 'confidence' | 'verdict' | 'file'
export type SortDir = 'asc' | 'desc'
export type VerdictFilter = '' | 'none' | 'confirmed' | 'false_alarm'
export type ListParams = {
  q: string
  level: Level | ''
  hazard: string
  verdict: VerdictFilter
  /** '' (all teams), 'none', or a team id (#56). */
  team: string
  from: string
  to: string
  sort: SortKey
  dir: SortDir
  page: number
}

export const DEFAULT_PARAMS: ListParams = { q: '', level: '', hazard: '', verdict: '', team: '', from: '', to: '', sort: 'uploaded', dir: 'desc', page: 1 }

const LEVELS: Level[] = ['flagged', 'needs_review', 'cleared']
/** Same keys as HAZARDS in components/HazardLabel.tsx. */
export const HAZARD_KEYS = ['privacy_leak', 'fraud', 'illegal_content', 'policy_violation', 'other']
const VERDICTS: VerdictFilter[] = ['none', 'confirmed', 'false_alarm']
const SORTS: SortKey[] = ['uploaded', 'level', 'hazard', 'confidence', 'verdict', 'file']

const oneOf = <T extends string>(value: string | null, allowed: readonly T[]): T | '' =>
  value != null && (allowed as readonly string[]).includes(value) ? value as T : ''

/** A real calendar day as `YYYY-MM-DD`, or ''. */
function validDay(value: string | null): string {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return ''
  const [y, m, d] = value.split('-').map(Number)
  const date = new Date(y, m - 1, d)
  return date.getFullYear() === y && date.getMonth() === m - 1 && date.getDate() === d ? value : ''
}

export function parseListParams(search: URLSearchParams): ListParams {
  let from = validDay(search.get('from'))
  let to = validDay(search.get('to'))
  if (from && to && from > to) [from, to] = [to, from]
  const page = Number(search.get('page'))
  return {
    q: (search.get('q') ?? '').trim(),
    level: oneOf(search.get('level'), LEVELS),
    hazard: oneOf(search.get('hazard'), HAZARD_KEYS),
    verdict: oneOf(search.get('verdict'), VERDICTS),
    team: parseTeamParam(search.get('team')),
    from,
    to,
    sort: oneOf(search.get('sort'), SORTS) || DEFAULT_PARAMS.sort,
    dir: search.get('dir') === 'asc' ? 'asc' : search.get('dir') === 'desc' ? 'desc' : DEFAULT_PARAMS.dir,
    page: Number.isInteger(page) && page >= 1 ? page : 1,
  }
}

export function toSearch(params: ListParams): URLSearchParams {
  const search = new URLSearchParams()
  for (const key of Object.keys(DEFAULT_PARAMS) as (keyof ListParams)[]) {
    if (params[key] !== DEFAULT_PARAMS[key]) search.set(key, String(params[key]))
  }
  return search
}

/** Apply a change; anything but a page change goes back to page 1. */
export function withChange(params: ListParams, patch: Partial<ListParams>): ListParams {
  const onlyPage = Object.keys(patch).every(key => key === 'page')
  return { ...params, ...patch, page: onlyPage ? patch.page ?? params.page : 1 }
}

export function activeFilterCount(params: ListParams): number {
  return [params.q, params.level, params.hazard, params.verdict, params.team, params.from, params.to].filter(Boolean).length
}

export function filterTranscripts(records: Transcript[], params: ListParams): Transcript[] {
  const q = params.q.toLowerCase()
  return records.filter(record => {
    if (q && !record.filename.toLowerCase().includes(q)) return false
    if (params.level && record.level !== params.level) return false
    if (params.hazard && record.hazard !== params.hazard) return false
    if (params.verdict === 'none' && record.verdict) return false
    if (params.verdict && params.verdict !== 'none' && record.verdict?.verdict !== params.verdict) return false
    if (!matchesTeam(record.team_id, params.team)) return false
    if (params.from || params.to) {
      const day = localDayKey(record.uploaded_at)
      if (!day || (params.from && day < params.from) || (params.to && day > params.to)) return false
    }
    return true
  })
}

const LEVEL_RANK: Record<Level, number> = { cleared: 0, needs_review: 1, flagged: 2 }
const VERDICT_RANK = { false_alarm: 0, confirmed: 1 } as const
const time = (record: Transcript) => parseServerTime(record.uploaded_at)?.getTime() ?? null

/** The value a column sorts by; null sorts last in both directions. */
function sortValue(record: Transcript, sort: SortKey): number | string | null {
  switch (sort) {
    case 'uploaded': return time(record)
    case 'level': return record.level ? LEVEL_RANK[record.level] : null
    case 'hazard': return record.hazard ?? null
    case 'confidence': return record.confidence ?? null
    case 'verdict': return record.verdict ? VERDICT_RANK[record.verdict.verdict] : null
    case 'file': return record.filename.toLowerCase()
  }
}

export function sortTranscripts(records: Transcript[], sort: SortKey, dir: SortDir): Transcript[] {
  const sign = dir === 'asc' ? 1 : -1
  return [...records].sort((a, b) => {
    const x = sortValue(a, sort), y = sortValue(b, sort)
    if (x !== y) {
      if (x == null) return 1
      if (y == null) return -1
      return (x < y ? -1 : 1) * sign
    }
    const ta = time(a) ?? -Infinity, tb = time(b) ?? -Infinity
    if (ta !== tb) return tb - ta
    return String(a.id).localeCompare(String(b.id), undefined, { numeric: true })
  })
}

export function paginate<T>(rows: T[], page: number, size = PAGE_SIZE) {
  const pageCount = Math.max(1, Math.ceil(rows.length / size))
  const current = Math.min(Math.max(1, page), pageCount)
  const startIndex = (current - 1) * size
  const slice = rows.slice(startIndex, startIndex + size)
  return {
    rows: slice,
    page: current,
    pageCount,
    start: slice.length ? startIndex + 1 : 0,
    end: startIndex + slice.length,
  }
}
