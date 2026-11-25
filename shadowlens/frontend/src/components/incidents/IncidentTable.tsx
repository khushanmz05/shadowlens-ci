import HazardLabel from '@/components/HazardLabel'
import LevelBadge from '@/components/LevelBadge'
import { CELL_CLASS, ConfidenceValue, FileCell, HEAD_CLASS } from '@/components/transcripts/cells'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { confirmerName } from '@/lib/incidents'
import { longDate } from '@/lib/transcriptDetail'
import type { Transcript } from '@/lib/types'
import { cn } from '@/lib/utils'

// Confirmed incidents (issue #67): the same fields in the same place as the
// other transcript tables, then who confirmed each one and when. Level, hazard
// and confidence are the classifier's prediction.

export function IncidentTable({ rows, linkState }: { rows: Transcript[]; linkState: { backTo: string; backLabel: string } }) {
  return (
    <Table label="Confirmed incidents table" className="min-w-[640px]">
      <TableHeader>
        <TableRow className="border-hairline hover:bg-transparent">
          <TableHead className={HEAD_CLASS}>Level</TableHead>
          <TableHead className={HEAD_CLASS}>Hazard</TableHead>
          <TableHead className={HEAD_CLASS}>Transcript</TableHead>
          <TableHead className={cn(HEAD_CLASS, 'text-right')}>Confidence</TableHead>
          <TableHead className={HEAD_CLASS}>Confirmed by</TableHead>
          <TableHead className={cn(HEAD_CLASS, 'text-right')}>Confirmed on</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map(row => (
          <TableRow key={row.id} className="cursor-default border-hairline hover:bg-ground/50">
            <TableCell className={CELL_CLASS}><LevelBadge level={row.level}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'whitespace-normal')}><HazardLabel hazard={row.hazard}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'max-w-[10rem] whitespace-normal xl:max-w-[22rem]')}><FileCell record={row} linkState={linkState}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'text-right tabular-nums')}><ConfidenceValue value={row.confidence}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'whitespace-normal')}>{confirmerName(row)}</TableCell>
            <TableCell className={cn(CELL_CLASS, 'text-right tabular-nums')}>
              {row.verdict?.decided_at
                ? <time dateTime={row.verdict.decided_at}>{longDate(row.verdict.decided_at) ?? 'Unavailable'}</time>
                : <span className="text-muted-ink">Unavailable</span>}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export default IncidentTable
