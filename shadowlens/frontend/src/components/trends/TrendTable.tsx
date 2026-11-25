import { CELL_CLASS, HEAD_CLASS } from '@/components/transcripts/cells'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { QUALITY_LABELS, formatScore, type TrendPeriod } from '@/lib/trends'
import { cn } from '@/lib/utils'

// Per-period (or per-uploader) numbers: the table view of the quality chart
// (issue #67). Counts are tabular and right-aligned.

type Row = Pick<TrendPeriod, 'label' | 'total_transcripts' | 'classified_transcripts' | 'missing_quality' | 'average_score' | 'distribution'> & { key: string }

const NUM = cn(CELL_CLASS, 'text-right tabular-nums')
const NUM_HEAD = cn(HEAD_CLASS, 'text-right')

export function TrendTable({ label, firstHeader, rows, levels }: { label: string; firstHeader: string; rows: Row[]; levels: string[] }) {
  return (
    <Table label={label} className="min-w-[760px]">
      <TableHeader>
        <TableRow className="border-hairline hover:bg-transparent">
          <TableHead className={HEAD_CLASS}>{firstHeader}</TableHead>
          <TableHead className={NUM_HEAD}>Transcripts</TableHead>
          {levels.map(level => <TableHead key={level} className={NUM_HEAD}>{QUALITY_LABELS[level] ?? level}</TableHead>)}
          <TableHead className={NUM_HEAD}>No classification</TableHead>
          <TableHead className={NUM_HEAD}>Average score</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map(row => (
          <TableRow key={row.key} className="cursor-default border-hairline hover:bg-ground/50">
            <TableCell className={cn(CELL_CLASS, 'font-bold text-ink')}>{row.label}</TableCell>
            <TableCell className={NUM}>{row.total_transcripts}</TableCell>
            {levels.map(level => <TableCell key={level} className={NUM}>{row.distribution[level] ?? 0}</TableCell>)}
            <TableCell className={NUM}>{row.missing_quality}</TableCell>
            <TableCell className={cn(NUM, row.average_score == null && 'text-muted-ink')}>{formatScore(row.average_score)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export default TrendTable
