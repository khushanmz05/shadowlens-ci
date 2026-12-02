import { Link } from 'react-router-dom'
import type { Transcript } from '@/lib/types'
import { cn } from '@/lib/utils'

// Shared pieces of every transcript table (issue #67): the same header and
// cell rhythm, and the same file cell, on Needs attention and Transcripts.

export const HEAD_CLASS = 'h-auto bg-ground/60 px-2.5 py-2 xl:px-4 text-[13px] font-bold tracking-normal text-muted-ink normal-case'
export const CELL_CLASS = 'border-t-0 px-2.5 py-3 text-[15px] xl:px-4'

export const formatConfidence = (value: number | null | undefined) => value == null ? '—' : `${Math.round(value * 100)}%`

/** A confidence cell: missing reads "Unavailable" to screen readers, a dash on screen. */
export function ConfidenceValue({ value }: { value: number | null | undefined }) {
  return value == null
    ? <><span aria-hidden="true" className="text-muted-ink">—</span><span className="sr-only">Unavailable</span></>
    : <>{formatConfidence(value)}</>
}

/** File name (a link to the transcript when `linkState` is given) with the uploader underneath. */
export function FileCell({ record, linkState, className }: { record: Transcript; linkState?: unknown; className?: string }) {
  const name = linkState === undefined
    ? <span className="block truncate font-bold text-ink" title={record.filename}>{record.filename}</span>
    : <Link to={`/transcripts/${record.id}`} state={linkState} title={record.filename} className="block truncate rounded font-bold text-ink underline-offset-4 hover:text-shell hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus">{record.filename}</Link>
  return (
    <div className={cn('min-w-0', className)}>
      {name}
      {record.uploaded_by_name && <span className="block truncate text-[13px] text-muted-ink">uploaded by {record.uploaded_by_name}{record.team_name && <> · {record.team_name}</>}</span>}
    </div>
  )
}
