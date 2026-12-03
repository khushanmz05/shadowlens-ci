import { useCallback, useEffect, useMemo, useState } from 'react'
import { Upload, X } from 'lucide-react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { useAuth } from '@/auth'
import PageHeader from '@/components/layout/PageHeader'
import { EmptyState, ErrorState, TableSkeleton } from '@/components/states'
import Pager from '@/components/transcripts/Pager'
import TranscriptListTable from '@/components/transcripts/TranscriptListTable'
import TranscriptToolbar from '@/components/transcripts/TranscriptToolbar'
import { Button, buttonVariants } from '@/components/ui/button'
import { getJson } from '@/lib/api'
import { DEFAULT_PARAMS, filterTranscripts, paginate, parseListParams, sortTranscripts, toSearch, withChange, type ListParams, type SortKey } from '@/lib/transcriptList'
import { hasPermission, scopeLine } from '@/lib/permissions'
import type { Team } from '@/lib/teams'
import type { Transcript } from '@/lib/types'

// Every transcript in the active organisation (issue #67, spec §8). Search,
// filters, sort and page live in the URL, so a view can be reloaded or shared.

const ASCENDING_FIRST: SortKey[] = ['file', 'hazard']

function Transcripts() {
  const { activeOrganisation } = useAuth()
  const [searchParams, setSearchParams] = useSearchParams()
  const { search } = useLocation()
  const params = useMemo(() => parseListParams(searchParams), [searchParams])
  const [records, setRecords] = useState<Transcript[] | null>(null)
  // Teams of the active organisation, for the Team filter (#56). If they
  // cannot be loaded the filter is simply not offered.
  const [teams, setTeams] = useState<Team[] | null>(null)
  const [error, setError] = useState('')
  const [now, setNow] = useState(() => new Date())

  const load = useCallback(() => {
    let cancelled = false
    setError('')
    setRecords(null)
    getJson<Transcript[]>('/transcripts')
      .then(items => { if (!cancelled) { setRecords(items); setNow(new Date()) } })
      .catch(reason => { if (!cancelled) setError(reason instanceof Error ? reason.message : String(reason)) })
    getJson<Team[]>('/teams').then(items => { if (!cancelled) setTeams(items) }, () => { if (!cancelled) setTeams([]) })
    return () => { cancelled = true }
  }, [])
  useEffect(load, [load])

  // A team in the URL that is not one of ours (deleted, or a link from
  // another organisation) is dropped rather than shown as a bare id.
  useEffect(() => {
    if (teams && params.team && params.team !== 'none' && !teams.some(team => String(team.id) === params.team)) {
      const next = withChange(params, { team: '' })
      setSearchParams(toSearch(next), { replace: true })
    }
  }, [teams, params, setSearchParams])

  // Page changes add a history entry (Back returns to the previous page);
  // search, filter and sort changes replace the current one.
  const change = useCallback((patch: Partial<ListParams>) => {
    const next = withChange(parseListParams(new URLSearchParams(window.location.search)), patch)
    const onlyPage = Object.keys(patch).every(key => key === 'page')
    setSearchParams(toSearch(next), { replace: !onlyPage })
  }, [setSearchParams])

  const sorted = useMemo(() => records && sortTranscripts(filterTranscripts(records, params), params.sort, params.dir), [records, params])
  const view = sorted && paginate(sorted, params.page)

  const onSort = (key: SortKey) => change(key === params.sort
    ? { dir: params.dir === 'asc' ? 'desc' : 'asc' }
    : { sort: key, dir: ASCENDING_FIRST.includes(key) ? 'asc' : 'desc' })
  const clear = () => change({ q: DEFAULT_PARAMS.q, level: '', hazard: '', verdict: '', team: '', from: '', to: '' })

  return (
    <div className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
      <PageHeader
        title="Transcripts"
        description={scopeLine(activeOrganisation) || `Every analysed transcript in ${activeOrganisation?.organisation_name ?? 'this organisation'}`}
        actions={hasPermission(activeOrganisation, 'upload') && <Link to="/upload" className={buttonVariants()}><Upload aria-hidden="true"/>Upload transcripts</Link>}
      />
      <TranscriptToolbar params={params} teams={teams ?? []} onChange={change}/>
      {/* Announces the result count after each search or filter change (WCAG 4.1.3). */}
      <p role="status" className="sr-only">{sorted && records?.length ? (sorted.length ? `${sorted.length} transcript${sorted.length === 1 ? '' : 's'}` : 'No transcripts match these filters') : ''}</p>

      {error ? <ErrorState message={error} onRetry={load}/>
        : !records || !view ? <TableSkeleton columns={6} rows={8}/>
        : records.length === 0 ? (
          <EmptyState
            title="No transcripts yet"
            description="Upload .txt or .json conversations to analyse them."
            action={hasPermission(activeOrganisation, 'upload') ? <Link to="/upload" className={buttonVariants({ variant: 'secondary' })}>Upload transcripts</Link> : undefined}
          />
        ) : view.rows.length === 0 ? (
          <EmptyState
            title="No transcripts match these filters"
            description="Try a wider date range or fewer filters."
            action={<Button variant="secondary" onClick={clear}><X aria-hidden="true"/>Clear filters</Button>}
          />
        ) : (
          <section aria-label="Transcripts" data-list className="overflow-hidden rounded-[10px] border border-hairline bg-surface">
            <TranscriptListTable rows={view.rows} sort={params.sort} dir={params.dir} onSort={onSort} now={now} linkState={{ from: search }}/>
            <Pager page={view.page} pageCount={view.pageCount} start={view.start} end={view.end} total={sorted!.length} onPage={page => change({ page })}/>
          </section>
        )}
    </div>
  )
}

export default Transcripts
