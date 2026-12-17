import StartRun from '@/components/evaluation/StartRun'
import { TextLink } from '@/components/evaluation/shared'
import PageHeader from '@/components/layout/PageHeader'
import { EmptyState, ErrorState, TableSkeleton } from '@/components/states'
import { CELL_CLASS, HEAD_CLASS } from '@/components/transcripts/cells'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useApi } from '@/hooks/useApi'
import { CLASSIFIERS, dollars, runStatus, type Options, type Run } from '@/lib/evaluation'
import { formatReceived } from '@/lib/format'
import { cn } from '@/lib/utils'

const COLUMNS = ['Run', 'Dataset', 'Version', 'Status', 'Started', 'Calls', 'Cost']
const NUMBER = cn(CELL_CLASS, 'text-right tabular-nums')

function RunsTable({ runs }: { runs: Run[] }) {
  const now = new Date()
  return (
    <div className="rounded-[10px] border border-hairline bg-surface">
      <Table label="Runs table" className="min-w-[760px]">
        <TableHeader>
          <TableRow className="border-hairline hover:bg-transparent">
            {COLUMNS.map((name, i) => <TableHead key={name} className={cn(HEAD_CLASS, i > 3 && 'text-right')}>{name}</TableHead>)}
          </TableRow>
        </TableHeader>
        <TableBody>
          {runs.map(run => (
            <TableRow key={run.id} className="border-hairline hover:bg-ground/50">
              <TableCell className={CELL_CLASS}><TextLink to={`/evaluation/runs/${run.id}`}>Run {run.id} · {CLASSIFIERS[run.classifier]}</TextLink></TableCell>
              <TableCell className={CELL_CLASS}>{run.dataset_id}</TableCell>
              <TableCell className={CELL_CLASS}>{run.version_name}</TableCell>
              <TableCell className={CELL_CLASS}>{runStatus(run)}</TableCell>
              <TableCell className={NUMBER}><time dateTime={run.started_at}>{formatReceived(run.started_at, now)}</time></TableCell>
              <TableCell className={NUMBER}>{run.calls}</TableCell>
              <TableCell className={NUMBER}>{dollars(run.cost_usd)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  )
}

export function Runs({ options }: { options: Options }) {
  const { data: runs, error, reload } = useApi<Run[]>('/evaluation/runs')
  return (
    <>
      <PageHeader title="Runs" description="How well each classifier does on labelled test transcripts. No organisation’s data is used here."/>
      {options.datasets.length > 0
        ? <StartRun options={options}/>
        : <p className="rounded-[10px] border border-hairline bg-surface p-4 text-sm text-muted-ink">The test datasets are not on this server, so runs cannot be started here. Stored runs can still be read.</p>}
      {error ? <ErrorState message={error} onRetry={reload}/>
        : !runs ? <TableSkeleton columns={5}/>
          : runs.length === 0 ? <EmptyState title="No runs yet" description="Runs started here or with scripts/evaluate_classifiers.py appear in this list."/>
            : <RunsTable runs={runs}/>}
    </>
  )
}

export default Runs
