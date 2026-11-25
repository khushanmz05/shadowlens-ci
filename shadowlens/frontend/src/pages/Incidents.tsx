import { useCallback, useEffect, useMemo, useState } from 'react'
import { X } from 'lucide-react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import { HAZARDS } from '@/components/HazardLabel'
import IncidentTable from '@/components/incidents/IncidentTable'
import IncidentToolbar, { focusPeriodFilter } from '@/components/incidents/IncidentToolbar'
import PageHeader from '@/components/layout/PageHeader'
import { EmptyState, ErrorState, TableSkeleton } from '@/components/states'
import Pager from '@/components/transcripts/Pager'
import { Button, buttonVariants } from '@/components/ui/button'
import { getJson } from '@/lib/api'
import { PERIOD_LABELS, countLine, filterIncidents, incidentSearch, parseIncidentParams, sortIncidents, withIncidentChange, type IncidentParams } from '@/lib/incidents'
import { paginate } from '@/lib/transcriptList'
import type { Transcript } from '@/lib/types'

// Confirmed incidents in the active organisation (issue #67, spec §6 and §8):
// a transcript becomes an incident when an admin confirms it. Period (on the
// confirmation date), hazard and page live in the URL.

function Incidents() {
  const [searchParams, setSearchParams] = useSearchParams()
  const { pathname, search } = useLocation()
  const params = useMemo(() => parseIncidentParams(searchParams), [searchParams])
  const [records, setRecords] = useState<Transcript[] | null>(null)
  const [error, setError] = useState('')
  const [today, setToday] = useState(() => new Date())

  const load = useCallback(() => {
    let cancelled = false
    setError('')
    setRecords(null)
    getJson<Transcript[]>('/transcripts?verdict=confirmed')
      .then(items => { if (!cancelled) { setRecords(items); setToday(new Date()) } })
      .catch(reason => { if (!cancelled) setError(reason instanceof Error ? reason.message : String(reason)) })
    return () => { cancelled = true }
  }, [])
  useEffect(load, [load])

  // Page changes add a history entry; filter changes replace the current one.
  const change = useCallback((patch: Partial<IncidentParams>) => {
    const next = withIncidentChange(parseIncidentParams(new URLSearchParams(window.location.search)), patch)
    const onlyPage = Object.keys(patch).every(key => key === 'page')
    setSearchParams(incidentSearch(next), { replace: !onlyPage })
  }, [setSearchParams])
  const clear = () => { change({ period: 'all', hazard: '' }); focusPeriodFilter() }

  const sorted = useMemo(() => records && sortIncidents(filterIncidents(records, params, today)), [records, params, today])
  const view = sorted && paginate(sorted, params.page)
  const line = sorted ? countLine(sorted.length, params.period, params.hazard) : undefined
  const filtered = params.period !== 'all' || params.hazard !== ''

  return (
    <div className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
      <PageHeader title="Incidents" description={line}/>
      {/* Filters only once there is something to filter. */}
      {records?.length !== 0 && <IncidentToolbar params={params} onChange={change}/>}
      {/* Announces the count after each filter change (WCAG 4.1.3). */}
      <p role="status" className="sr-only">{line ?? ''}</p>

      {error ? <ErrorState message={error} onRetry={load}/>
        : !records || !view ? <TableSkeleton columns={6} rows={6}/>
        : records.length === 0 ? (
          <EmptyState
            title="No confirmed incidents"
            description="A transcript becomes an incident when an admin confirms it."
            action={<Link to="/" className={buttonVariants({ variant: 'secondary' })}>Go to Needs attention</Link>}
          />
        ) : view.rows.length === 0 ? (
          <EmptyState
            title="No incidents match these filters"
            description={`No ${params.hazard ? `${HAZARDS[params.hazard].label.toLowerCase()} ` : ''}incidents ${params.period === 'all' ? 'confirmed yet' : `in the ${PERIOD_LABELS[params.period].toLowerCase()}`}.`}
            action={filtered ? <Button variant="secondary" onClick={clear}><X aria-hidden="true"/>Clear filters</Button> : undefined}
          />
        ) : (
          <section aria-label="Confirmed incidents" data-incidents className="overflow-hidden rounded-[10px] border border-hairline bg-surface">
            <p className="border-b border-hairline px-2.5 py-2 text-[13px] text-muted-ink xl:px-4">Level, hazard and confidence are the classifier's prediction; an admin confirmed each incident.</p>
            <IncidentTable rows={view.rows} linkState={{ backTo: pathname + search, backLabel: 'Incidents' }}/>
            <Pager page={view.page} pageCount={view.pageCount} start={view.start} end={view.end} total={sorted!.length} onPage={page => change({ page })}/>
          </section>
        )}
    </div>
  )
}

export default Incidents
