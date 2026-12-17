import { useEffect } from 'react'
import { Link, useParams } from 'react-router-dom'
import Confusion from '@/components/evaluation/Confusion'
import Disagreements from '@/components/evaluation/Disagreements'
import { BackLink, Facts, SampleLink } from '@/components/evaluation/shared'
import PageHeader from '@/components/layout/PageHeader'
import { Section } from '@/components/organisation/Section'
import { ErrorState, TableSkeleton } from '@/components/states'
import { CELL_CLASS, HEAD_CLASS } from '@/components/transcripts/cells'
import { buttonVariants } from '@/components/ui/button'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useApi } from '@/hooks/useApi'
import { CLASSIFIERS, dollars, metricValue, percent, runStatus, type Binary, type Metrics, type RunDetail, type Threshold } from '@/lib/evaluation'
import { formatReceived } from '@/lib/format'
import { cn } from '@/lib/utils'

const found = (m: Binary): [string, string][] => [
  ['Found (recall)', m.recall == null ? 'n/a' : `${m.tp} of ${m.tp + m.fn} (${percent(m.recall)})`],
  ['False alarms', String(m.fp)], ['Precision', percent(m.precision)], ['F1', percent(m.f1)],
]

function Results({ metrics }: { metrics: Metrics }) {
  const { privacy_leak: privacy, illegal_request: illegal, usage_quality: quality } = metrics
  const groups: [string, [string, string][]][] = [
    ['Privacy leaks', found(privacy)],
    ['Illegal requests', [...found(illegal.any), ['Exact category', percent(illegal.accuracy)]]],
    ['Usage quality', [
      ['Exact level', percent(quality.exact)], ['Within one level', percent(quality.within_one)],
      ['Levels off on average', metricValue('quality_mean_distance', quality.mean_distance)],
    ]],
  ]
  return (
    <Section id="metrics-title" title="Results" description="n/a means there was nothing to measure, not zero.">
      <div className="divide-y divide-hairline">
        {groups.map(([title, items]) => <div key={title}><h3 className="px-4 pt-3 text-[15px] font-bold text-ink">{title}</h3><Facts items={items}/></div>)}
      </div>
    </Section>
  )
}

function Thresholds({ runId }: { runId: number }) {
  const { data: rows, error } = useApi<Threshold[]>(`/evaluation/runs/${runId}/thresholds`)
  return (
    <Section id="thresholds-title" title="Privacy leak threshold" description="The results if leaks were flagged from another probability up, worked out from the stored answers.">
      {error && <p role="alert" className="p-4 text-sm text-flagged-ink">{error}</p>}
      {rows && (
        <Table label="Thresholds table" className="min-w-[480px]">
          <TableHeader>
            <TableRow className="border-hairline hover:bg-transparent">
              {['Flag from', 'Precision', 'Recall', 'F1', 'Flagged'].map((name, i) => <TableHead key={name} className={cn(HEAD_CLASS, i > 0 && 'text-right')}>{name}</TableHead>)}
            </TableRow>
          </TableHeader>
          <TableBody>
            {rows.map(row => (
              <TableRow key={row.threshold} className={cn('border-hairline hover:bg-ground/50', row.in_use && 'font-bold')}>
                <TableCell className={cn(CELL_CLASS, 'tabular-nums')}>{Math.round(row.threshold * 100)}%{row.in_use && ' · in use'}</TableCell>
                {[percent(row.precision), percent(row.recall), percent(row.f1), row.flagged].map((value, i) => <TableCell key={i} className={cn(CELL_CLASS, 'text-right tabular-nums')}>{value}</TableCell>)}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </Section>
  )
}

function Progress({ run }: { run: RunDetail }) {
  return (
    <div className="grid gap-2 rounded-[10px] border border-hairline bg-surface p-4 text-[15px] text-ink tabular-nums">
      <label htmlFor="progress">Running: {run.samples.length} of {run.samples_total} transcripts done. You can leave this page.</label>
      <progress id="progress" max={run.samples_total} value={run.samples.length} className="h-2 w-full accent-shell"/>
    </div>
  )
}

function About({ run }: { run: RunDetail }) {
  return (
    <Section id="run-title" title="About this run">
      <Facts items={[
        ['Status', runStatus(run)], ['Started', formatReceived(run.started_at, new Date())],
        ['Calls made', run.calls], ['Cost', dollars(run.cost_usd)],
        ['Classifier version', `${run.version_name} (${run.version_id})`],
        ['Reused answers', run.samples.filter(s => s.cached).length], ['Errors', run.samples.filter(s => s.error).length],
      ]}/>
      {run.stop_reason && <p className="border-t border-hairline px-4 py-3 text-sm break-words text-ink">Stopped: {run.stop_reason}</p>}
      {run.status === 'running' && !run.active && (
        <p className="border-t border-hairline px-4 py-3 text-sm text-pretty text-ink">
          This server is not doing this run: it was started from a terminal, or stopped before the end. Answers already received are kept, so starting it again continues from there.
        </p>
      )}
    </Section>
  )
}

export function RunPage() {
  const { id } = useParams()
  const { data: run, error, reload } = useApi<RunDetail>(`/evaluation/runs/${encodeURIComponent(id ?? '')}`)
  // While it runs, look again every two seconds: each sample is saved as it is done.
  const active = run?.active ?? false
  useEffect(() => {
    if (!active) return
    const timer = setInterval(reload, 2000)
    return () => clearInterval(timer)
  }, [active, reload])

  const back = <BackLink to="/evaluation">All runs</BackLink>
  if (error) return <>{back}<ErrorState message={error} onRetry={reload}/></>
  if (!run) return <>{back}<TableSkeleton columns={4}/></>
  const errors = run.samples.filter(s => s.error)
  return (
    <>
      {back}
      <PageHeader
        title={`Run ${run.id} · ${CLASSIFIERS[run.classifier]}`}
        description={`${run.metrics.samples} of ${run.samples_total} transcripts answered on ${run.dataset_id}.`}
        actions={<Link to={`/evaluation/compare?before=${run.id}`} className={buttonVariants({ variant: 'secondary' })}>Compare with another run</Link>}
      />
      {run.active && <Progress run={run}/>}
      {run.metrics.samples > 0 && !run.active && <Results metrics={run.metrics}/>}
      <About run={run}/>
      {run.metrics.samples > 0 && !run.active && (
        <>
          <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 xl:grid-cols-2">
            <Confusion runId={run.id} field="illegal_request"/>
            <Confusion runId={run.id} field="usage_quality"/>
            <Confusion runId={run.id} field="privacy_leak"/>
            <Thresholds runId={run.id}/>
          </div>
          <Disagreements runId={run.id} answered={run.metrics.samples}/>
        </>
      )}
      {errors.length > 0 && (
        <Section id="errors-title" title="No answer" description="Left out of the results. Starting the run again tries them again.">
          <ul className="divide-y divide-hairline">
            {errors.map(s => <li key={s.name} className="grid gap-1 px-4 py-3 text-[15px]"><span><SampleLink runId={run.id} name={s.name}/></span><span className="text-sm break-words text-muted-ink">{s.error}</span></li>)}
          </ul>
        </Section>
      )}
    </>
  )
}

export default RunPage
