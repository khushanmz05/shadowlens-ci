import { ChevronDown, ChevronUp, ChevronsUpDown } from 'lucide-react'
import HazardLabel from '@/components/HazardLabel'
import LevelBadge from '@/components/LevelBadge'
import VerdictBadge from '@/components/VerdictBadge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatReceived } from '@/lib/format'
import type { SortDir, SortKey } from '@/lib/transcriptList'
import type { Transcript } from '@/lib/types'
import { cn } from '@/lib/utils'
import { CELL_CLASS, FileCell, HEAD_CLASS, formatConfidence } from './cells'

// The Transcripts table (issue #67): Needs attention's columns in the same
// order, plus verdict and upload date. Every column sorts.

const COLUMNS: { key: SortKey; label: string; numeric?: boolean }[] = [
  { key: 'level', label: 'Level' },
  { key: 'hazard', label: 'Hazard' },
  { key: 'file', label: 'Transcript' },
  { key: 'confidence', label: 'Confidence', numeric: true },
  { key: 'verdict', label: 'Verdict' },
  { key: 'uploaded', label: 'Uploaded', numeric: true },
]

type Props = { rows: Transcript[]; sort: SortKey; dir: SortDir; onSort: (key: SortKey) => void; now: Date; linkState: unknown }

export function TranscriptListTable({ rows, sort, dir, onSort, now, linkState }: Props) {
  return (
    <Table className="min-w-[640px]">
      <TableHeader>
        <TableRow className="border-hairline hover:bg-transparent">
          {COLUMNS.map(column => {
            const active = column.key === sort
            const Icon = !active ? ChevronsUpDown : dir === 'asc' ? ChevronUp : ChevronDown
            return (
              <TableHead key={column.key} aria-sort={active ? (dir === 'asc' ? 'ascending' : 'descending') : 'none'} className={cn(HEAD_CLASS, column.numeric && 'text-right')}>
                <button
                  type="button"
                  onClick={() => onSort(column.key)}
                  className={cn('inline-flex min-h-6 cursor-pointer items-center gap-1 rounded hover:text-ink', active && 'text-ink', column.numeric && 'flex-row-reverse')}
                >
                  {column.label}
                  <Icon aria-hidden="true" size={14} className={cn('shrink-0', !active && 'opacity-50')}/>
                </button>
              </TableHead>
            )
          })}
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map(row => (
          <TableRow key={row.id} className="cursor-default border-hairline hover:bg-ground/50">
            <TableCell className={CELL_CLASS}><LevelBadge level={row.level}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'whitespace-normal')}><HazardLabel hazard={row.hazard}/>{!row.hazard && <span className="text-muted-ink">—</span>}</TableCell>
            <TableCell className={cn(CELL_CLASS, 'max-w-[8rem] whitespace-normal xl:max-w-[22rem]')}><FileCell record={row} linkState={linkState}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'text-right tabular-nums')}>{row.confidence == null ? <><span aria-hidden="true" className="text-muted-ink">—</span><span className="sr-only">Unavailable</span></> : formatConfidence(row.confidence)}</TableCell>
            <TableCell className={CELL_CLASS}><VerdictBadge verdict={row.verdict}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'text-right tabular-nums whitespace-normal xl:whitespace-nowrap')}><time dateTime={row.uploaded_at}>{formatReceived(row.uploaded_at, now)}</time></TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export default TranscriptListTable
