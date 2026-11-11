import { useEffect, useMemo, useState } from 'react'
import { AlertTriangle, BarChart3, ChevronRight, FileText, Info, ShieldQuestion } from 'lucide-react'
import DataTable, { type Features } from '../components/DataTable'
import type { ColumnDef } from '@tanstack/react-table'

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

type Bucket = 'day' | 'week' | 'month'
type Grouping = 'none' | 'team' | 'user'

type Period = {
  period: string
  label: string
  total_transcripts: number
  classified_transcripts: number
  missing_quality: number
  average_score: number | null
  distribution: Record<string, number>
  data_status: 'empty' | 'no_classifications' | 'partial' | 'complete'
}

type TrendGroup = {
  key: string
  label: string
  total_transcripts: number
  classified_transcripts: number
  missing_quality: number
  average_score: number | null
  data_status: Period['data_status']
  distribution: Record<string, number>
  periods: Period[]
}

type Trends = {
  bucket: Bucket
  group_by: 'team' | 'user' | null
  quality_levels: string[]
  summary: {
    total_transcripts: number
    classified_transcripts: number
    missing_quality: number
    undated_transcripts: number
    average_score: number | null
    first_period: string | null
    last_period: string | null
    data_status: Period['data_status']
  }
  periods: Period[]
  breakdown: {
    group_by: 'team' | 'user'
    available: boolean
    reason: string | null
    unassigned_transcripts: number
    groups: TrendGroup[]
  } | null
}

const LEVEL_LABELS: Record<string, string> = {
  poor: 'Poor',
  weak: 'Weak',
  adequate: 'Adequate',
  good: 'Good',
  excellent: 'Excellent',
}

/** Shared column layout for the period-detail and breakdown tables (issue #46). */
function trendRowColumns<TRow extends Period | TrendGroup>(firstHeader: string, qualityLevels: string[]): ColumnDef<Features, TRow, any>[] {
  return [
    { accessorKey: 'label', header: firstHeader, cell: ({ row }) => <strong>{row.original.label}</strong> },
    { accessorKey: 'total_transcripts', header: 'Transcripts' },
    { accessorKey: 'classified_transcripts', header: 'Classified' },
    { accessorKey: 'missing_quality', header: 'Missing quality', cell: ({ row }) => <span className={row.original.missing_quality > 0 ? 'trend-missing-cell' : ''}>{row.original.missing_quality}</span> },
    {
      id: 'average_score',
      accessorFn: row => row.average_score ?? undefined,
      sortUndefined: 'last',
      header: 'Average score',
      cell: ({ row }) => row.original.average_score == null
        ? <span className="unavailable-text">Not available</span>
        : `${row.original.average_score.toFixed(2)} / 5`,
    },
    {
      id: 'distribution',
      header: 'Distribution',
      enableSorting: false,
      cell: ({ row }) => <span className="trend-inline">{qualityLevels.map(level => <span key={level} className={`trend-chip level-${level}`} title={LEVEL_LABELS[level] ?? level}>{row.original.distribution[level]}</span>)}</span>,
    },
  ]
}

export default function UsageTrends() {
  const [bucket, setBucket] = useState<Bucket>('month')
  const [groupBy, setGroupBy] = useState<Grouping>('none')
  // Tag each settled request with the parameters it was made for, so loading
  // and stale data are derived instead of set synchronously inside the effect.
  const [settled, setSettled] = useState<{ requestKey: string; data: Trends | null; error: string } | null>(null)
  const requestKey = `${bucket}:${groupBy}`

  useEffect(() => {
    let cancelled = false
    const key = `${bucket}:${groupBy}`
    fetch(`${API}/trends/usage-quality?bucket=${bucket}&group_by=${groupBy}`)
      .then(async response => {
        if (!response.ok) throw new Error(`Request failed (${response.status})`)
        return response.json()
      })
      .then((payload: Trends) => { if (!cancelled) setSettled({ requestKey: key, data: payload, error: '' }) })
      .catch((err: Error) => { if (!cancelled) setSettled({ requestKey: key, data: null, error: err.message }) })
    return () => { cancelled = true }
  }, [bucket, groupBy])

  const loading = settled?.requestKey !== requestKey
  const data = settled?.data ?? null
  const error = loading ? '' : settled?.error ?? ''
  const summary = data?.summary
  const periods = data?.periods ?? []
  const maxTotal = Math.max(1, ...periods.map(period => period.total_transcripts))

  // Column sets are memoized so the table engine sees stable inputs between renders.
  const qualityLevels = data?.quality_levels ?? []
  const periodColumns = useMemo(
    () => trendRowColumns<Period>('Period', qualityLevels),
    [qualityLevels],
  )
  const groupColumns = useMemo(
    () => trendRowColumns<TrendGroup>(groupBy === 'team' ? 'Team' : 'User', qualityLevels),
    [groupBy, qualityLevels],
  )

  return <section className="page trends-page">
    <div className="section-heading intro">
      <div>
        <span className="eyebrow">ADMIN DASHBOARD / TRENDS</span>
        <h2>Usage-quality trends</h2>
        <p>How AI usage quality changes over time, built from stored transcript classifications.</p>
      </div>
      <div className="trend-controls">
        <Segmented label="Bucket" value={bucket} options={[['day', 'Day'], ['week', 'Week'], ['month', 'Month']]} onChange={value => setBucket(value as Bucket)} />
        <Segmented label="Breakdown" value={groupBy} options={[['none', 'All'], ['team', 'Team'], ['user', 'User']]} onChange={value => setGroupBy(value as Grouping)} />
      </div>
    </div>

    {error ? <div className="empty-state"><AlertTriangle size={26}/><strong>Couldn’t load usage-quality trends</strong><p>{error}. Check that the backend is running and refresh.</p></div>
      : loading && !data ? <div className="loading">Loading usage-quality trends…</div>
      : data && summary ? <>
        <div className="stats-grid">
          <TrendStat icon={FileText} label="Transcripts in range" value={summary.total_transcripts} note="Stored analysis records" />
          <TrendStat icon={BarChart3} label="Classified" value={summary.classified_transcripts} note="With a stored quality label" tone="blue" />
          <TrendStat icon={ShieldQuestion} label="Missing quality" value={summary.missing_quality} note="Not scored, not zero" tone="red" />
          <TrendStat icon={BarChart3} label="Average score" value={summary.average_score == null ? 'Not available' : summary.average_score.toFixed(2)} note={summary.classified_transcripts ? 'Across classified transcripts' : 'No classified transcripts'} tone="green" />
        </div>

        {summary.missing_quality > 0 && <div className="trend-notice"><Info size={16}/><span>{summary.missing_quality} of {summary.total_transcripts} transcript{summary.total_transcripts === 1 ? '' : 's'} have no stored quality classification. They are counted as missing data and excluded from averages, rather than treated as a zero score.</span></div>}
        {summary.undated_transcripts > 0 && <div className="trend-notice"><Info size={16}/><span>{summary.undated_transcripts === 1
          ? '1 transcript has no usable upload date, so it cannot be placed on the timeline. It is still counted in the totals above.'
          : `${summary.undated_transcripts} transcripts have no usable upload date, so they cannot be placed on the timeline. They are still counted in the totals above.`}</span></div>}

        <div className="panel trend-panel">
          <div className="panel-heading">
            <h3>Quality distribution over time</h3>
            <span className="muted">{loading ? 'Updating… · ' : ''}{bucket === 'day' ? 'Daily' : bucket === 'week' ? 'Weekly' : 'Monthly'} buckets · {periods.length} period{periods.length === 1 ? '' : 's'}</span>
          </div>
          {periods.length === 0
            ? <div className="empty-state compact"><BarChart3 size={24}/><strong>No transcript data yet</strong><p>Upload and classify transcripts to see usage-quality trends.</p></div>
            : <>
              <div className="trend-legend">
                {(data.quality_levels || []).map(level => <span key={level}><i className={`trend-dot level-${level}`} />{LEVEL_LABELS[level] ?? level}</span>)}
                <span><i className="trend-dot level-missing" />No classification</span>
              </div>
              <div className="trend-chart">
                {periods.map(period => <div className="trend-column" key={period.period}>
                  <span className={`trend-average ${period.average_score == null ? 'is-empty' : ''}`}>{period.average_score == null ? 'No data' : period.average_score.toFixed(2)}</span>
                  <div className="trend-bar-track">
                    <div className="trend-bar" style={{ height: `${Math.max(6, Math.round(period.total_transcripts / maxTotal * 100))}%` }} title={`${period.label}: ${period.total_transcripts} transcript(s)`}>
                      {data.quality_levels.map(level => period.distribution[level] > 0 && <span key={level} className={`trend-segment level-${level}`} style={{ flexGrow: period.distribution[level] }} title={`${LEVEL_LABELS[level] ?? level}: ${period.distribution[level]}`} />)}
                      {period.missing_quality > 0 && <span className="trend-segment level-missing" style={{ flexGrow: period.missing_quality }} title={`No classification: ${period.missing_quality}`} />}
                    </div>
                  </div>
                  <strong className="trend-label">{period.label}</strong>
                  <small className="trend-count">{period.total_transcripts} transcript{period.total_transcripts === 1 ? '' : 's'}{period.missing_quality > 0 ? ` · ${period.missing_quality} unclassified` : ''}</small>
                </div>)}
              </div>
            </>}
        </div>

        {periods.length > 0 && <div className="panel">
          <div className="panel-heading"><h3>Period detail</h3><span className="muted">Classified, missing, and average score</span></div>
          <DataTable
            columns={periodColumns}
            data={periods}
            getRowId={row => row.period}
            className="trend-table"
            emptyState={<div className="empty-state compact"><BarChart3 size={24}/><strong>No period data</strong><p>Classified transcripts will appear here once available.</p></div>}
          />
        </div>}

        <div className="panel">
          <div className="panel-heading">
            <h3>{groupBy === 'none' ? 'Team and user breakdown' : groupBy === 'team' ? 'Breakdown by team' : 'Breakdown by user'}</h3>
            <span className="muted">{groupBy === 'none' ? 'Choose a breakdown above' : 'Stored relationships only'}</span>
          </div>
          {groupBy === 'none'
            ? <p className="trend-hint">Select <strong>Team</strong> or <strong>User</strong> to compare usage quality across the workspace.</p>
            : !data.breakdown || !data.breakdown.available
              ? <div className="trend-unavailable"><Info size={18}/><div><strong>Breakdown unavailable</strong><p>{data.breakdown?.reason ?? 'No team or user links are stored for these transcripts.'}</p></div></div>
              : <>
                {data.breakdown.unassigned_transcripts > 0 && <p className="trend-hint">{data.breakdown.unassigned_transcripts} transcript{data.breakdown.unassigned_transcripts === 1 ? ' is' : 's are'} not linked to a {groupBy === 'team' ? 'team' : 'user'} and {data.breakdown.unassigned_transcripts === 1 ? 'is' : 'are'} excluded from this breakdown. The overall trends above still include them.</p>}
                <DataTable
                  columns={groupColumns}
                  data={data.breakdown.groups}
                  getRowId={row => row.key}
                  initialSorting={[{ id: 'total_transcripts', desc: true }]}
                  className="trend-table"
                  emptyState={<div className="empty-state compact"><BarChart3 size={24}/><strong>No grouped data</strong><p>No transcripts carry this relationship yet.</p></div>}
                />
              </>}
        </div>

        <p className="trend-footnote"><ChevronRight size={13}/> Average score maps the stored label to a 1–5 scale (poor 1 → excellent 5). A dash means no classified transcript in that period, which is different from a genuine score of zero.</p>
      </> : null}
  </section>
}

function Segmented({ label, value, options, onChange }: { label: string; value: string; options: [string, string][]; onChange: (value: string) => void }) {
  return <div className="segmented-group">
    <span className="sidebar-label trend-control-label">{label}</span>
    <div className="segmented" role="group" aria-label={label}>
      {options.map(([key, text]) => <button key={key} type="button" className={value === key ? 'active' : ''} aria-pressed={value === key} onClick={() => onChange(key)}>{text}</button>)}
    </div>
  </div>
}

function TrendStat({ icon: Icon, label, value, note, tone = '' }: { icon: typeof FileText; label: string; value: string | number; note: string; tone?: string }) {
  return <div className="stat-card"><div className={`stat-icon ${tone}`}><Icon size={18}/></div><div><span className="stat-label">{label}</span><strong>{value}</strong><small>{note}</small></div></div>
}
