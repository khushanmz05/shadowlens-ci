import { useAuth } from '@/auth'
import { hasPermission } from '@/lib/permissions'
import { useCallback, useEffect, useMemo, useState } from 'react'
import { Upload } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import AttentionTable from '@/components/attention/AttentionTable'
import AwarenessStrip from '@/components/attention/AwarenessStrip'
import LevelCounts from '@/components/attention/LevelCounts'
import PageHeader from '@/components/layout/PageHeader'
import { EmptyState, ErrorState, TableSkeleton } from '@/components/states'
import { Button, buttonVariants } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import { getJson } from '@/lib/api'
import { PERIODS, dayFromKey, localDayKey, parseDay, parsePeriod, periodDays, summarise, type Period } from '@/lib/attention'
import type { Transcript } from '@/lib/types'

// Home page (issue #67, spec §8): what is still awaiting a verdict in the
// period, the day-by-day strip, and the queue to review. Period (`days`) and
// selected day (`day`) live in the URL.

const PERIOD_ITEMS = PERIODS.map(period => ({ value: String(period), label: `Last ${period} days` }))
const longDay = (key: string) => dayFromKey(key).toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })
const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`

function NeedsAttention() {
  const { activeOrganisation } = useAuth()
  const [params, setParams] = useSearchParams()
  const period = parsePeriod(params.get('days'))
  const [records, setRecords] = useState<Transcript[] | null>(null)
  const [error, setError] = useState('')
  const [now, setNow] = useState(() => new Date())

  const load = useCallback(() => {
    let cancelled = false
    setError('')
    setRecords(null)
    getJson<Transcript[]>('/transcripts')
      .then(items => { if (!cancelled) { setRecords(items); setNow(new Date()) } })
      .catch(reason => { if (!cancelled) setError(reason instanceof Error ? reason.message : String(reason)) })
    return () => { cancelled = true }
  }, [])
  useEffect(load, [load])

  const summary = useMemo(() => records && summarise(records, period, now), [records, period, now])
  const selected = parseDay(params.get('day'), periodDays(now, period))
  const queue = summary ? (selected ? summary.queue.filter(r => localDayKey(r.uploaded_at) === selected) : summary.queue) : []

  const update = (next: { days?: Period; day?: string | null }) => {
    const search = new URLSearchParams(params)
    if (next.days !== undefined) { search.set('days', String(next.days)); search.delete('day') }
    if (next.day !== undefined) { if (next.day) search.set('day', next.day); else search.delete('day') }
    setParams(search, { replace: true })
  }

  return (
    <div className="mx-auto grid max-w-[1240px] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
      <PageHeader
        title="Needs attention"
        description={`Flagged and needs-review transcripts awaiting a verdict · last ${period} days`}
        actions={<>
          <Select items={PERIOD_ITEMS} value={String(period)} onValueChange={value => update({ days: parsePeriod(String(value)) })}>
            <SelectTrigger aria-label="Period" className="h-10 min-w-36 bg-surface text-[15px]"><SelectValue/></SelectTrigger>
            <SelectContent>
              {PERIOD_ITEMS.map(item => <SelectItem key={item.value} value={item.value}>{item.label}</SelectItem>)}
            </SelectContent>
          </Select>
          {hasPermission(activeOrganisation, 'upload') && <Link to="/upload" className={buttonVariants()}><Upload aria-hidden="true"/>Upload transcripts</Link>}
        </>}
      />

      {error ? <ErrorState message={error} onRetry={load}/> : !summary ? <Loading/> : <>
        <LevelCounts flagged={summary.flagged} needsReview={summary.needsReview} resolved={summary.resolved}/>
        <AwarenessStrip days={summary.days} selected={selected} onSelect={day => update({ day })}/>

        <section aria-labelledby="queue-title" data-queue className="overflow-hidden rounded-[10px] border border-hairline bg-surface">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3">
            <h2 id="queue-title" className="text-base font-bold text-ink">
              Awaiting a verdict{' '}
              {queue.length > 0 && (
                <span className="text-[13px] font-normal text-muted-ink">
                  {selected ? `received ${longDay(selected)} · ${plural(queue.length, 'transcript')}` : `newest first · ${plural(queue.length, 'transcript')}`}
                </span>
              )}
            </h2>
            {selected && <Button variant="secondary" size="sm" onClick={() => update({ day: null })}>Show all days</Button>}
          </div>
          {queue.length > 0 ? (
            <div className="border-t border-hairline"><AttentionTable rows={queue} now={now}/></div>
          ) : selected ? (
            <EmptyState className="rounded-none border-0 border-t" title={`Nothing awaiting a verdict on ${longDay(selected)}`} description="Pick another day, or show the whole period."/>
          ) : (
            <EmptyState
              className="rounded-none border-0 border-t"
              title="Nothing needs attention"
              description={`No flagged or needs-review transcripts are awaiting a verdict in the last ${period} days.`}
              action={<Link to="/transcripts" className={buttonVariants({ variant: 'secondary' })}>View all transcripts</Link>}
            />
          )}
        </section>

        {summary.older > 0 && (
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-ink">
            {summary.older} more awaiting a verdict {summary.older === 1 ? 'was' : 'were'} received before this period.
            {period < 30
              ? <Button variant="link" className="h-auto p-0" onClick={() => update({ days: 30 })}>Show the last 30 days</Button>
              : <Link to="/transcripts" className="font-bold text-shell underline underline-offset-4">View all transcripts</Link>}
          </p>
        )}
      </>}
    </div>
  )
}

function Loading() {
  return (
    <div aria-busy="true" aria-label="Loading" className="grid gap-5">
      <div className="grid gap-3.5 sm:grid-cols-3">
        {[0, 1, 2].map(i => <Skeleton key={i} className="h-[62px] rounded-[10px] bg-surface"/>)}
      </div>
      <Skeleton className="h-[132px] rounded-[10px] bg-surface"/>
      <TableSkeleton columns={6} rows={4}/>
    </div>
  )
}

export default NeedsAttention
