import { useSearchParams } from 'react-router-dom'
import { SampleLink } from '@/components/evaluation/shared'
import FilterSelect from '@/components/FilterSelect'
import PageHeader from '@/components/layout/PageHeader'
import { Section } from '@/components/organisation/Section'
import { EmptyState, ErrorState, TableSkeleton } from '@/components/states'
import { CELL_CLASS, HEAD_CLASS } from '@/components/transcripts/cells'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useApi } from '@/hooks/useApi'
import { answerLabel, changeText, FIELDS, metricName, metricValue, runName, type Change, type Comparison, type MetricChange, type Run } from '@/lib/evaluation'
import { cn } from '@/lib/utils'

const GROUPS = [
  { change: 'worse', title: 'Got worse', none: 'Nothing got worse.' },
  { change: 'better', title: 'Got better', none: 'Nothing got better.' },
  { change: 'still_wrong', title: 'Different, still wrong', none: 'None.' },
] as const

function MetricsTable({ metrics }: { metrics: MetricChange[] }) {
  return (
    <Table label="Comparison table" className="min-w-[560px]">
      <TableHeader>
        <TableRow className="border-hairline hover:bg-transparent">
          {['Measure', 'Before', 'After', 'Change'].map((name, i) => <TableHead key={name} className={cn(HEAD_CLASS, i > 0 && 'text-right')}>{name}</TableHead>)}
        </TableRow>
      </TableHeader>
      <TableBody>
        {metrics.map(m => (
          <TableRow key={m.metric} className="border-hairline hover:bg-ground/50">
            <TableCell className={CELL_CLASS}>{metricName(m.metric)}</TableCell>
            {[metricValue(m.metric, m.before), metricValue(m.metric, m.after), changeText(m)].map((text, i) => <TableCell key={i} className={cn(CELL_CLASS, 'text-right tabular-nums')}>{text}</TableCell>)}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function Changes({ changes, runId }: { changes: Change[]; runId: number }) {
  return (
    <ul className="divide-y divide-hairline">
      {changes.map(c => (
        <li key={`${c.name}-${c.field}`} className="grid gap-x-6 gap-y-0.5 px-4 py-2.5 text-[15px] text-ink sm:grid-cols-[12rem_10rem_minmax(0,1fr)]">
          <span><SampleLink runId={runId} name={c.name}/></span>
          <span className="text-muted-ink">{FIELDS[c.field]}</span>
          <span>{answerLabel(c.field, c.before)} before, {answerLabel(c.field, c.after)} after. Label: {answerLabel(c.field, c.gold)}</span>
        </li>
      ))}
    </ul>
  )
}

function Result({ before, after }: { before: string; after: string }) {
  const { data, error, stale, reload } = useApi<Comparison>(`/evaluation/compare?before=${before}&after=${after}`)
  if (error) return <ErrorState message={error} onRetry={reload}/>
  if (!data) return <TableSkeleton columns={4}/>
  const left = data.not_compared.length
  return (
    <div aria-busy={stale} className="grid grid-cols-[minmax(0,1fr)] gap-5">
      <Section id="change-title" title="Results" description={`On the ${data.compared} transcripts both runs answered${left ? `; ${left} left out` : ''}.`}>
        <MetricsTable metrics={data.metrics}/>
      </Section>
      {GROUPS.map(group => {
        const changes = data.changes.filter(c => c.change === group.change)
        return (
          <Section key={group.change} id={`${group.change}-title`} title={`${group.title} (${changes.length})`}>
            {changes.length === 0 ? <p className="p-4 text-[15px] text-muted-ink">{group.none}</p> : <Changes changes={changes} runId={Number(after)}/>}
          </Section>
        )
      })}
    </div>
  )
}

export function ComparePage() {
  const [params, setParams] = useSearchParams()
  const { data: runs, error, reload } = useApi<Run[]>('/evaluation/runs')
  if (error) return <ErrorState message={error} onRetry={reload}/>
  if (!runs) return <TableSkeleton columns={2}/>
  const known = (name: string) => runs.some(r => String(r.id) === params.get(name)) ? params.get(name)! : ''
  const [before, after] = [known('before'), known('after')]
  const options = [{ value: '', label: 'Choose a run' }, ...runs.map(r => ({ value: String(r.id), label: runName(r) }))]
  const choose = (name: string) => (value: string) => setParams(previous => {
    const next = new URLSearchParams(previous)
    if (value) next.set(name, value)
    else next.delete(name)
    return next
  }, { replace: true })
  return (
    <>
      <PageHeader title="Compare two runs" description="What a change fixed and what it broke. Both runs must be on the same dataset."/>
      <div className="flex flex-wrap gap-2">
        <FilterSelect label="Before" options={options} value={before} onChange={choose('before')}/>
        <FilterSelect label="After" options={options} value={after} onChange={choose('after')}/>
      </div>
      {before && after ? <Result before={before} after={after}/> : <EmptyState title="Choose two runs" description="They can be two versions of one classifier, or two classifiers."/>}
    </>
  )
}

export default ComparePage
