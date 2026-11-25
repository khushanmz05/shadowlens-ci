import { useEffect, useState } from 'react'
import { Download } from 'lucide-react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { downloadFile } from '@/auth'
import CountTile from '@/components/CountTile'
import PageHeader from '@/components/layout/PageHeader'
import HazardSummary from '@/components/reports/HazardSummary'
import { EmptyState, ErrorState, TableSkeleton } from '@/components/states'
import { Button, buttonVariants } from '@/components/ui/button'
import { getJson } from '@/lib/api'
import { hazardRows, reportCounts } from '@/lib/reports'
import type { Transcript } from '@/lib/types'

// Findings report for the active organisation (issue #67, spec §8): real
// verdict counts next to the classifier's predictions, and the PDF. Only an
// admin's confirmation makes a prediction an incident.

const TILE_LINK = 'underline decoration-muted-ink/60 underline-offset-4 hover:decoration-ink'

function FindingsReport() {
  // Each response is tagged with the attempt it answers, so loading and errors
  // are derived and a stale retry can never overwrite a newer one.
  const [attempt, setAttempt] = useState(0)
  const [settled, setSettled] = useState<{ attempt: number; records: Transcript[] | null; error: string } | null>(null)

  useEffect(() => {
    let cancelled = false
    getJson<Transcript[]>('/transcripts')
      .then(items => { if (!cancelled) setSettled({ attempt, records: items, error: '' }) })
      .catch(reason => { if (!cancelled) setSettled({ attempt, records: null, error: reason instanceof Error ? reason.message : String(reason) }) })
    return () => { cancelled = true }
  }, [attempt])

  const current = settled?.attempt === attempt ? settled : null
  const records = current?.records ?? null
  const error = current?.error ?? ''

  const download = () => downloadFile('/reports/findings.pdf', 'shadowlens-findings-report.pdf')
    .catch(reason => toast.error(reason instanceof Error ? reason.message : 'The PDF could not be downloaded'))

  const counts = records && reportCounts(records)
  const description = counts ? `Findings across ${counts.analysed} analysed transcript${counts.analysed === 1 ? '' : 's'} · all time` : undefined

  return (
    <div className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
      <PageHeader
        title="Reports"
        description={description}
        actions={counts && counts.analysed > 0 ? <Button onClick={download}><Download aria-hidden="true"/>Download PDF</Button> : undefined}
      />

      {error ? <ErrorState message={error} onRetry={() => setAttempt(n => n + 1)}/>
        : !records || !counts ? <TableSkeleton columns={4} rows={5}/>
        : counts.analysed === 0 ? (
          <EmptyState
            title="No transcripts yet"
            description="The findings report appears once transcripts are uploaded and classified."
            action={<Link to="/upload" className={buttonVariants({ variant: 'secondary' })}>Upload transcripts</Link>}
          />
        ) : (
          <>
            <section aria-label="Totals, all time" className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
              <CountTile value={counts.analysed} label={counts.analysed === 1 ? 'analysed transcript' : 'analysed transcripts'}/>
              <CountTile value={counts.confirmed} label={<Link to="/incidents" className={TILE_LINK}>{counts.confirmed === 1 ? 'confirmed incident' : 'confirmed incidents'}</Link>}/>
              <CountTile value={counts.falseAlarms} label={<Link to="/transcripts?verdict=false_alarm" className={TILE_LINK}>{counts.falseAlarms === 1 ? 'false alarm' : 'false alarms'}</Link>}/>
              <CountTile value={counts.awaiting} label="awaiting a verdict"/>
            </section>

            <section aria-labelledby="hazard-heading" className="overflow-hidden rounded-[10px] border border-hairline bg-surface">
              <div className="grid gap-1 border-b border-hairline px-4 py-3">
                <h2 id="hazard-heading" className="text-[17px] font-bold text-ink">By hazard</h2>
                <p className="text-[13px] text-pretty text-muted-ink">Predicted: the classifier flagged the transcript or marked it for review. Confirmed incidents and false alarms are an admin's verdict; the rest await one.</p>
              </div>
              <HazardSummary rows={hazardRows(records)}/>
            </section>

            <p className="text-[13px] text-muted-ink">The PDF lists every analysed transcript with its level, hazard and verdict. It contains no conversation text.</p>
          </>
        )}
    </div>
  )
}

export default FindingsReport
