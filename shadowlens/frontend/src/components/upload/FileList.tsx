import { AlertTriangle, Ban, CheckCircle2, Clock, Loader2, X } from 'lucide-react'
import { Link } from 'react-router-dom'
import HazardLabel from '@/components/HazardLabel'
import LevelBadge from '@/components/LevelBadge'
import { formatConfidence } from '@/components/transcripts/cells'
import { Button } from '@/components/ui/button'
import { formatBytes } from '@/lib/format'
import { STATUS_LABELS, type UploadRow, type UploadStatus } from '@/lib/upload'
import { cn } from '@/lib/utils'

// One row per chosen file (issue #67): its status, then what happened. Done
// rows show the classifier's predicted level and hazard; failed rows keep the
// server's reason.

const ICONS: Record<UploadStatus, typeof Clock> = { waiting: Clock, analysing: Loader2, done: CheckCircle2, failed: AlertTriangle, invalid: Ban }

function Status({ status }: { status: UploadStatus }) {
  const Icon = ICONS[status]
  return (
    <span className={cn('inline-flex items-center gap-2 font-bold', status === 'waiting' || status === 'invalid' ? 'text-muted-ink' : 'text-ink')}>
      <Icon aria-hidden="true" size={16} strokeWidth={2} className={cn('shrink-0', status === 'analysing' && 'animate-spin motion-reduce:animate-none')}/>
      {STATUS_LABELS[status]}
    </span>
  )
}

export function FileList({ rows, onRemove }: { rows: UploadRow[]; onRemove: (key: string) => void }) {
  return (
    <ul aria-label="Chosen files" className="divide-y divide-hairline">
      {rows.map(row => {
        // Anything not sent yet can go, even mid-batch: the run re-reads the list before each file.
        const removable = row.status !== 'analysing' && row.status !== 'done'
        return (
          <li key={row.key} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-1.5 px-4 py-3 md:grid-cols-[8.5rem_minmax(0,1fr)_minmax(0,1.2fr)_2.25rem]">
            <span className="order-2 md:order-none"><Status status={row.status}/></span>
            <span className="order-1 min-w-0 md:order-none">
              <span className="block truncate font-bold text-ink" title={row.file.name}>{row.file.name}</span>
              <span className="text-[13px] text-muted-ink tabular-nums">{formatBytes(row.file.size)}</span>
            </span>
            <span className="order-3 col-span-2 min-w-0 text-[15px] md:order-none md:col-span-1">
              {row.status === 'done' && row.record && (
                <span className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  {row.record.level ? <LevelBadge level={row.record.level}/> : <span className="text-muted-ink">Level not available</span>}
                  <HazardLabel hazard={row.record.hazard}/>
                  {row.record.confidence != null && <span className="text-muted-ink tabular-nums">{formatConfidence(row.record.confidence)} confidence</span>}
                  <Link to={`/transcripts/${row.record.id}`} className="font-bold text-ink underline decoration-muted-ink/60 underline-offset-4 hover:decoration-ink">Open</Link>
                </span>
              )}
              {row.status === 'failed' && <span className="text-ink">{row.error}</span>}
              {row.status === 'invalid' && <span className="text-muted-ink">{row.issue}</span>}
            </span>
            <span className="order-1 row-span-1 justify-self-end md:order-none">
              {removable && (
                <Button type="button" variant="ghost" size="icon-sm" aria-label={`Remove ${row.file.name}`} onClick={() => onRemove(row.key)}>
                  <X aria-hidden="true"/>
                </Button>
              )}
            </span>
          </li>
        )
      })}
    </ul>
  )
}

export default FileList
