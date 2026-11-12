import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import HazardLabel from '@/components/HazardLabel'
import LevelBadge from '@/components/LevelBadge'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatReceived } from '@/lib/format'
import type { Transcript } from '@/lib/types'
import { cn } from '@/lib/utils'

// Transcripts awaiting a verdict (issue #67): the same fields in the same
// place on every row; numbers right-aligned and tabular.

const HEAD = 'h-auto bg-ground/60 px-2.5 py-2 xl:px-4 text-[13px] font-bold tracking-normal text-muted-ink normal-case'
const CELL = 'border-t-0 px-2.5 py-3 text-[15px] xl:px-4'

export function AttentionTable({ rows, now }: { rows: Transcript[]; now: Date }) {
  return (
    <Table className="min-w-[600px]">
      <TableHeader>
        <TableRow className="border-hairline hover:bg-transparent">
          <TableHead className={HEAD}>Level</TableHead>
          <TableHead className={HEAD}>Hazard</TableHead>
          <TableHead className={HEAD}>Transcript</TableHead>
          <TableHead className={cn(HEAD, 'text-right')}>Confidence</TableHead>
          <TableHead className={cn(HEAD, 'text-right')}>Received</TableHead>
          <TableHead className={HEAD}><span className="sr-only">Action</span></TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map(row => (
          <TableRow key={row.id} className="cursor-default border-hairline hover:bg-ground/50">
            <TableCell className={CELL}><LevelBadge level={row.level}/></TableCell>
            <TableCell className={cn(CELL, 'whitespace-normal')}><HazardLabel hazard={row.hazard}/></TableCell>
            <TableCell className={cn(CELL, 'max-w-[10rem] whitespace-normal xl:max-w-[22rem]')}>
              <span className="block truncate font-bold text-ink" title={row.filename}>{row.filename}</span>
              {row.uploaded_by_name && <span className="block truncate text-[13px] text-muted-ink">uploaded by {row.uploaded_by_name}</span>}
            </TableCell>
            <TableCell className={cn(CELL, 'text-right tabular-nums')}>{row.confidence == null ? '—' : `${Math.round(row.confidence * 100)}%`}</TableCell>
            <TableCell className={cn(CELL, 'text-right tabular-nums')}>
              <time dateTime={row.uploaded_at}>{formatReceived(row.uploaded_at, now)}</time>
            </TableCell>
            <TableCell className={cn(CELL, 'text-right')}>
              <Link to={`/transcripts/${row.id}`} className="inline-flex min-h-6 items-center gap-1 rounded font-bold text-shell underline-offset-4 hover:underline">
                Review<span className="sr-only"> {row.filename}</span><ChevronRight aria-hidden="true" size={16} className="hidden xl:block"/>
              </Link>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export default AttentionTable
