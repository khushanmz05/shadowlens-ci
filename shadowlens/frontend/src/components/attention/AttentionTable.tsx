import { ChevronRight } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import HazardLabel from '@/components/HazardLabel'
import LevelBadge from '@/components/LevelBadge'
import { CELL_CLASS, ConfidenceValue, FileCell, HEAD_CLASS } from '@/components/transcripts/cells'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { formatReceived } from '@/lib/format'
import type { Transcript } from '@/lib/types'
import { cn } from '@/lib/utils'

// Transcripts awaiting a verdict (issue #67): the same fields in the same
// place on every row; numbers right-aligned and tabular.

export function AttentionTable({ rows, now }: { rows: Transcript[]; now: Date }) {
  const location = useLocation()
  // The detail page's back link returns here, with the chosen period and day.
  const linkState = { backTo: location.pathname + location.search, backLabel: 'Needs attention' }
  return (
    <Table label="Awaiting a verdict table" className="min-w-[600px]">
      <TableHeader>
        <TableRow className="border-hairline hover:bg-transparent">
          <TableHead className={HEAD_CLASS}>Level</TableHead>
          <TableHead className={HEAD_CLASS}>Hazard</TableHead>
          <TableHead className={HEAD_CLASS}>Transcript</TableHead>
          <TableHead className={cn(HEAD_CLASS, 'text-right')}>Confidence</TableHead>
          <TableHead className={cn(HEAD_CLASS, 'text-right')}>Received</TableHead>
          <TableHead className={HEAD_CLASS}><span className="sr-only">Action</span></TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map(row => (
          <TableRow key={row.id} className="cursor-default border-hairline hover:bg-ground/50">
            <TableCell className={CELL_CLASS}><LevelBadge level={row.level}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'whitespace-normal')}><HazardLabel hazard={row.hazard}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'max-w-[10rem] whitespace-normal xl:max-w-[22rem]')}>
              {/* The file name is the row's link, so it stays reachable when the table scrolls on a phone. */}
              <FileCell record={row} linkState={linkState}/>
            </TableCell>
            <TableCell className={cn(CELL_CLASS, 'text-right tabular-nums')}><ConfidenceValue value={row.confidence}/></TableCell>
            <TableCell className={cn(CELL_CLASS, 'text-right tabular-nums')}>
              <time dateTime={row.uploaded_at}>{formatReceived(row.uploaded_at, now)}</time>
            </TableCell>
            <TableCell className={cn(CELL_CLASS, 'text-right')}>
              {/* Same destination as the file name: one tab stop per row for keyboards. */}
              <Link to={`/transcripts/${row.id}`} state={linkState} tabIndex={-1} aria-hidden="true" className="inline-flex min-h-6 items-center gap-1 rounded font-bold text-shell underline-offset-4 hover:underline">
                Review<ChevronRight aria-hidden="true" size={16} className="hidden xl:block"/>
              </Link>
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export default AttentionTable
