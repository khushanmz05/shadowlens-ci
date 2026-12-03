import { useAuth } from '@/auth'
import { hasPermission } from '@/lib/permissions'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { ChevronRight } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import PageHeader from '@/components/layout/PageHeader'
import { EmptyState, ErrorState, TableSkeleton } from '@/components/states'
import QualityChart, { QualityLegend } from '@/components/trends/QualityChart'
import TrendCounts from '@/components/trends/TrendCounts'
import TrendTable from '@/components/trends/TrendTable'
import TrendToolbar from '@/components/trends/TrendToolbar'
import { buttonVariants } from '@/components/ui/button'
import { getJson } from '@/lib/api'
import { BREAKDOWN_LABELS, fillPeriods, parseTrendParams, rangeLine, trendSearch, type TrendParams, type Trends } from '@/lib/trends'

// Usage quality over time in the active organisation (issue #67): counts, a
// stacked bar per period with its table view, and an optional breakdown by
// team (#56) or uploader. Bucket and breakdown live in the URL.

const SECTION = 'overflow-hidden rounded-[10px] border border-hairline bg-surface'
const SECTION_HEAD = 'flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2 border-b border-hairline px-4 py-3'
const plural = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`

function UsageTrends() {
  const { activeOrganisation } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const params = useMemo(() => parseTrendParams(searchParams), [searchParams])
  const requestKey = `${params.bucket}:${params.breakdown}`
  // Each response is tagged with the view it was made for, so the previous
  // view stays on screen while the next one loads.
  const [settled, setSettled] = useState<{ key: string; data: Trends | null; error: string } | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    const groupBy = params.breakdown
    getJson<Trends>(`/trends/usage-quality?bucket=${params.bucket}&group_by=${groupBy}`)
      .then(data => { if (!cancelled) setSettled({ key: requestKey, data, error: '' }) })
      .catch(reason => { if (!cancelled) setSettled({ key: requestKey, data: null, error: reason instanceof Error ? reason.message : String(reason) }) })
    return () => { cancelled = true }
  }, [params.bucket, params.breakdown, requestKey, attempt])

  const change = useCallback((patch: Partial<TrendParams>) => {
    const next = { ...parseTrendParams(new URLSearchParams(window.location.search)), ...patch }
    setSearchParams(trendSearch(next), { replace: true })
  }, [setSearchParams])

  const loading = settled?.key !== requestKey
  const data = settled?.data ?? null
  const error = !loading && settled?.error ? settled.error : ''
  const periods = useMemo(() => data ? fillPeriods(data.periods, data.bucket) : [], [data])
  const summary = data?.summary
  const levels = data?.quality_levels ?? []
  const empty = summary?.total_transcripts === 0

  return (
    <div className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
      <PageHeader title="Usage trends" description={data ? rangeLine(data) : undefined}/>
      {!empty && <TrendToolbar params={params} onChange={change}/>}
      <p role="status" className="sr-only">{loading ? 'Loading usage trends' : data ? rangeLine(data) : ''}</p>

      {error ? <ErrorState message={error} onRetry={() => { setSettled(null); setAttempt(n => n + 1) }}/>
        : !data || !summary ? <TableSkeleton columns={6} rows={5}/>
        : empty ? (
          <EmptyState
            title="No transcripts yet"
            description="Usage trends appear once transcripts are uploaded and classified."
            action={hasPermission(activeOrganisation, 'upload') ? <Link to="/upload" className={buttonVariants({ variant: 'secondary' })}>Upload transcripts</Link> : undefined}
          />
        ) : (
          <div aria-busy={loading} className="grid gap-5">
            <TrendCounts summary={summary}/>
            <div className="grid gap-1 text-[13px] text-muted-ink">
              {summary.missing_quality > 0 && <p>Transcripts with no quality label are counted in the totals and left out of the average score.</p>}
              {summary.undated_transcripts > 0 && <p>{plural(summary.undated_transcripts, 'transcript has', 'transcripts have')} no usable upload date: counted in the totals, not placed on the chart.</p>}
              <p>The average score maps each quality label to 1–5, from poor (1) to excellent (5).</p>
            </div>

            {periods.length > 0 && (
              <section aria-labelledby="quality-heading" className={SECTION}>
                <div className={SECTION_HEAD}>
                  <h2 id="quality-heading" className="text-[17px] font-bold text-ink">Quality by period</h2>
                  <QualityLegend levels={levels}/>
                </div>
                <div className="px-4 pt-4 pb-3"><QualityChart periods={periods} levels={levels} bucket={data.bucket}/></div>
                {/* The chart's table view; open by default for months, where it is short. */}
                <details key={data.bucket} open={data.bucket === 'month'} className="group border-t border-hairline">
                  <summary className="flex cursor-pointer list-none flex-wrap items-center gap-x-2 gap-y-0.5 px-4 py-3 font-bold text-ink outline-none select-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-inset [&::-webkit-details-marker]:hidden">
                    <ChevronRight aria-hidden="true" size={16} className="text-muted-ink transition-transform group-open:rotate-90 motion-reduce:transition-none"/>
                    Numbers by period
                    <span className="font-normal text-muted-ink">({plural(data.periods.length, 'period', 'periods')} with transcripts)</span>
                  </summary>
                  <div className="border-t border-hairline">
                    <TrendTable
                      label="Quality by period table"
                      firstHeader="Period"
                      levels={levels}
                      rows={data.periods.map(p => ({ ...p, key: p.period }))}
                    />
                  </div>
                </details>
              </section>
            )}

            {params.breakdown !== 'none' && data.breakdown && (
              <section aria-labelledby="breakdown-heading" className={SECTION}>
                <div className={SECTION_HEAD}>
                  <h2 id="breakdown-heading" className="text-[17px] font-bold text-ink">{BREAKDOWN_LABELS[params.breakdown]}</h2>
                  <p className="text-[13px] text-muted-ink">
                    Whole range{data.breakdown.unassigned_transcripts > 0 && ` · ${plural(data.breakdown.unassigned_transcripts, 'transcript has', 'transcripts have')} ${params.breakdown === 'team' ? 'no team' : 'no recorded uploader'}`}
                  </p>
                </div>
                {data.breakdown.available
                  ? <TrendTable label={params.breakdown === 'team' ? 'Quality by team table' : 'Quality by uploader table'} firstHeader={params.breakdown === 'team' ? 'Team' : 'Uploader'} levels={levels} rows={data.breakdown.groups}/>
                  : <p className="px-4 py-4 text-pretty text-muted-ink">{params.breakdown === 'team'
                    ? 'No transcript in this organisation belongs to a team yet. Admins create teams and put members in them on the Organisation page.'
                    : 'No transcript in this organisation has a recorded uploader, so there is nothing to break down.'}</p>}
              </section>
            )}
          </div>
        )}
    </div>
  )
}

export default UsageTrends
