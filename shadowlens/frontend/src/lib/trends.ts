// Usage trends (issue #67, PR 5): the shape of GET /api/trends/usage-quality
// and the pure logic the page needs. Bucket and breakdown live in the URL.
// No app imports, so Node's test runner loads this file directly
// (tests/trends.test.ts).

export type Bucket = 'day' | 'week' | 'month'
export type Breakdown = 'none' | 'team' | 'user'
export type TrendParams = { bucket: Bucket; breakdown: Breakdown }
export const DEFAULT_TREND_PARAMS: TrendParams = { bucket: 'month', breakdown: 'none' }
export const BUCKET_LABELS: Record<Bucket, string> = { day: 'Day', week: 'Week', month: 'Month' }
export const BREAKDOWN_LABELS: Record<Breakdown, string> = { none: 'None', team: 'By team', user: 'By uploader' }
const BUCKET_ADVERBS: Record<Bucket, string> = { day: 'daily', week: 'weekly', month: 'monthly' }

export type DataStatus = 'empty' | 'no_classifications' | 'partial' | 'complete'
export type TrendPeriod = {
  period: string
  label: string
  total_transcripts: number
  classified_transcripts: number
  missing_quality: number
  average_score: number | null
  distribution: Record<string, number>
  data_status: DataStatus
}
export type TrendGroup = Omit<TrendPeriod, 'period'> & { key: string; periods: TrendPeriod[] }
export type Trends = {
  bucket: Bucket
  group_by: 'team' | 'organisation' | 'user' | null
  quality_levels: string[]
  summary: {
    total_transcripts: number
    classified_transcripts: number
    missing_quality: number
    undated_transcripts: number
    average_score: number | null
    first_period: string | null
    last_period: string | null
    data_status: DataStatus
  }
  periods: TrendPeriod[]
  breakdown: {
    group_by: 'team' | 'organisation' | 'user'
    available: boolean
    reason: string | null
    unassigned_transcripts: number
    groups: TrendGroup[]
  } | null
}

/** Quality level names, worst to best; "missing" is a transcript with no stored label. */
export const QUALITY_LABELS: Record<string, string> = {
  poor: 'Poor', weak: 'Weak', adequate: 'Adequate', good: 'Good', excellent: 'Excellent', missing: 'No quality label',
}
const qualityLabel = (level: string) => QUALITY_LABELS[level] ?? level

export function parseTrendParams(search: URLSearchParams): TrendParams {
  const bucket = search.get('bucket')
  return {
    bucket: bucket === 'day' || bucket === 'week' ? bucket : 'month',
    breakdown: search.get('breakdown') === 'user' ? 'user' : search.get('breakdown') === 'team' ? 'team' : 'none',
  }
}

export function trendSearch(params: TrendParams): URLSearchParams {
  const search = new URLSearchParams()
  if (params.bucket !== 'month') search.set('bucket', params.bucket)
  if (params.breakdown !== 'none') search.set('breakdown', params.breakdown)
  return search
}

export function formatScore(score: number | null | undefined): string {
  return score == null ? 'Not available' : `${score.toFixed(2)} / 5`
}

const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`

/** "34 transcripts · May 2026 – November 2026 · monthly" */
export function rangeLine(data: Trends): string {
  const count = plural(data.summary.total_transcripts, 'transcript')
  const { periods } = data
  if (!data.summary.total_transcripts) return count
  if (!periods.length) return `${count} · no upload dates`
  if (data.bucket === 'week') {
    // From the first week's Monday to the last week's Sunday.
    const start = fromKey(periods[0].period)
    const end = fromKey(periods[periods.length - 1].period)
    end.setUTCDate(end.getUTCDate() + 6)
    const day = (d: Date, year: boolean) => `${d.getUTCDate()} ${MONTHS[d.getUTCMonth()].slice(0, 3)}${year ? ` ${d.getUTCFullYear()}` : ''}`
    return `${count} · ${day(start, start.getUTCFullYear() !== end.getUTCFullYear())} – ${day(end, true)} · weekly`
  }
  const first = periods[0].label, last = periods[periods.length - 1].label
  return `${count} · ${first === last ? first : `${first} – ${last}`} · ${BUCKET_ADVERBS[data.bucket]}`
}

// Period keys and labels, the same format as backend/app/trends.py.
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
const isoDay = (date: Date) => date.toISOString().slice(0, 10)
const fromKey = (key: string) => new Date(`${key.length === 7 ? `${key}-01` : key}T00:00:00Z`)

function nextKey(key: string, bucket: Bucket): string {
  const date = fromKey(key)
  if (bucket === 'month') {
    date.setUTCMonth(date.getUTCMonth() + 1)
    return isoDay(date).slice(0, 7)
  }
  date.setUTCDate(date.getUTCDate() + (bucket === 'week' ? 7 : 1))
  return isoDay(date)
}

function keyLabel(key: string, bucket: Bucket): string {
  const date = fromKey(key)
  if (bucket === 'month') return `${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}`
  const day = `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()].slice(0, 3)} ${date.getUTCFullYear()}`
  return bucket === 'day' ? day : `Week of ${day}`
}

/** The API skips periods with no transcripts; put them back so the time axis is even. */
export function fillPeriods(periods: TrendPeriod[], bucket: Bucket): TrendPeriod[] {
  if (!periods.length) return []
  const byKey = new Map(periods.map(p => [p.period, p]))
  const last = periods[periods.length - 1].period
  const filled: TrendPeriod[] = []
  for (let key = periods[0].period; key <= last; key = nextKey(key, bucket)) {
    filled.push(byKey.get(key) ?? {
      period: key, label: keyLabel(key, bucket), total_transcripts: 0, classified_transcripts: 0,
      missing_quality: 0, average_score: null, distribution: {}, data_status: 'empty',
    })
  }
  return filled
}

export type Segment = { level: string; count: number }

/** Stack order, bottom to top: poor → excellent, then no classification. */
export function barSegments(period: TrendPeriod, levels: string[]): Segment[] {
  const segments = levels.map(level => ({ level, count: period.distribution[level] ?? 0 }))
  segments.push({ level: 'missing', count: period.missing_quality })
  return segments.filter(segment => segment.count > 0)
}

/** Everything one bar shows, for its accessible name and tooltip. */
export function barLabel(period: TrendPeriod, levels: string[]): string {
  if (!period.total_transcripts) return `${period.label}: no transcripts.`
  const parts = barSegments(period, levels).map(s => `${qualityLabel(s.level)} ${s.count}`).join(', ')
  return `${period.label}: ${plural(period.total_transcripts, 'transcript')}. ${parts}. Average score ${formatScore(period.average_score)}.`
}

/** The x-axis label under a bar, or '' for none: every month (year on the first and on January), every 4th week, every 7th day. */
export function tickLabel(period: TrendPeriod, index: number, bucket: Bucket): string {
  const date = fromKey(period.period)
  const month = MONTHS[date.getUTCMonth()].slice(0, 3)
  if (bucket === 'month') return index === 0 || date.getUTCMonth() === 0 ? `${month} ${date.getUTCFullYear()}` : month
  return index % (bucket === 'week' ? 4 : 7) === 0 ? `${date.getUTCDate()} ${month}` : ''
}
