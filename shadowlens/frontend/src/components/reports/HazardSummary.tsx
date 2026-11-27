import { Link } from 'react-router-dom'
import HazardLabel, { HAZARDS } from '@/components/HazardLabel'
import { CELL_CLASS, HEAD_CLASS } from '@/components/transcripts/cells'
import { Table, TableBody, TableCell, TableFooter, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { hazardLinks, type HazardRow, type ReportCounts } from '@/lib/reports'
import { cn } from '@/lib/utils'

// Predicted against confirmed, per hazard (issue #67). Each non-zero count
// opens the matching list, already filtered.

const NUM = cn(CELL_CLASS, 'text-right tabular-nums')
const NUM_HEAD = cn(HEAD_CLASS, 'text-right')

function CountLink({ value, to, label }: { value: number; to: string | null; label: string }) {
  if (!value || !to) return <span className={value ? 'text-ink' : 'text-muted-ink'}>{value}</span>
  return <Link to={to} aria-label={`${value} ${label}`} className="font-bold text-ink underline decoration-muted-ink/60 decoration-1 underline-offset-4 hover:decoration-ink hover:decoration-2">{value}</Link>
}

/** Per hazard, with an "All hazards" totals row (the report's headline numbers). */
export function HazardSummary({ rows, totals }: { rows: HazardRow[]; totals: ReportCounts }) {
  const predicted = rows.reduce((sum, row) => sum + (row.hazard ? row.predicted : 0), 0)
  return (
    <Table label="By hazard table" className="min-w-[640px]">
      <TableHeader>
        <TableRow className="border-hairline hover:bg-transparent">
          <TableHead className={HEAD_CLASS}>Hazard</TableHead>
          <TableHead className={NUM_HEAD}>Predicted</TableHead>
          <TableHead className={NUM_HEAD}>Confirmed incidents</TableHead>
          <TableHead className={NUM_HEAD}>False alarms</TableHead>
          <TableHead className={NUM_HEAD}>Awaiting a verdict</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map(row => {
          const links = row.hazard ? hazardLinks(row.hazard) : null
          const name = row.hazard ? HAZARDS[row.hazard].label.toLowerCase() : 'no hazard predicted'
          return (
            <TableRow key={row.hazard ?? 'none'} className="cursor-default border-hairline hover:bg-ground/50">
              <TableCell className={cn(CELL_CLASS, 'whitespace-normal')}>
                {row.hazard ? <HazardLabel hazard={row.hazard}/> : <span className="text-muted-ink">No hazard predicted</span>}
              </TableCell>
              <TableCell className={NUM}>{row.hazard ? <CountLink value={row.predicted} to={links!.predicted} label={`predicted ${name}: show transcripts`}/> : <span className="text-muted-ink">–</span>}</TableCell>
              <TableCell className={NUM}><CountLink value={row.confirmed} to={links?.confirmed ?? null} label={`confirmed ${name} incidents: show incidents`}/></TableCell>
              <TableCell className={NUM}><CountLink value={row.falseAlarms} to={links?.falseAlarms ?? null} label={`${name} false alarms: show transcripts`}/></TableCell>
              <TableCell className={NUM}>{row.hazard ? <CountLink value={row.awaiting} to={links!.awaiting} label={`${name} awaiting a verdict: show transcripts`}/> : <span className="text-muted-ink">–</span>}</TableCell>
            </TableRow>
          )
        })}
      </TableBody>
      <TableFooter className="border-hairline bg-ground/60">
        <TableRow className="border-hairline font-bold hover:bg-transparent">
          <TableCell className={cn(CELL_CLASS, 'text-ink')}>All hazards</TableCell>
          <TableCell className={NUM}>{predicted}</TableCell>
          <TableCell className={NUM}><CountLink value={totals.confirmed} to="/incidents" label="confirmed incidents: show incidents"/></TableCell>
          <TableCell className={NUM}><CountLink value={totals.falseAlarms} to="/transcripts?verdict=false_alarm" label="false alarms: show transcripts"/></TableCell>
          <TableCell className={NUM}>{totals.awaiting}</TableCell>
        </TableRow>
      </TableFooter>
    </Table>
  )
}

export default HazardSummary
