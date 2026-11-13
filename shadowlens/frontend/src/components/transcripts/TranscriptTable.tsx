import { useNavigate } from 'react-router-dom'
import { ChevronRight, FileText } from 'lucide-react'
import { numericMetric } from '@/lib/format'
import type { Transcript } from '@/lib/types'
import { VERDICT_LABELS } from '@/components/ReviewPanel'
import DataTable, { type Features } from '@/components/DataTable'
import type { ColumnDef, SortingState } from '@tanstack/react-table'

/** Column definitions for the Incidents listing; Transcripts and Needs attention have their own tables (#67). */
const transcriptColumns: ColumnDef<Features, Transcript, any>[] = [
  {
    accessorKey: 'filename',
    header: 'Transcript',
    cell: ({ row }) => <div className="file-cell"><span className="file-icon"><FileText size={16}/></span><div><strong>{row.original.filename}</strong><small>ID {row.original.id}</small></div></div>,
  },
  {
    id: 'privacy',
    accessorFn: row => (row.privacy_leak_flag ? 1 : 0),
    header: 'Privacy',
    cell: ({ row }) => <span className={`pill ${row.original.privacy_leak_flag ? 'danger' : 'safe'}`}>{row.original.privacy_leak_flag ? 'Flagged' : 'Clear'}</span>,
  },
  {
    id: 'quality',
    accessorFn: row => row.usage_quality_label ?? undefined,
    sortUndefined: 'last',
    header: 'Usage quality',
    cell: ({ row }) => row.original.usage_quality_label || <span className="muted">Unavailable</span>,
  },
  {
    id: 'metrics',
    accessorFn: row => numericMetric(row.usage_metrics?.transcript_length) ?? -1,
    header: 'Metrics',
    sortDescFirst: true,
    cell: ({ row }) => <div className="metric-cell"><span className="metric-summary">{numericMetric(row.original.usage_metrics?.transcript_length) == null ? 'Unavailable' : `${numericMetric(row.original.usage_metrics?.transcript_length)!.toLocaleString()} chars`}</span><small className="metric-share">{row.original.usage_metrics?.human_share_percent == null ? 'Share unavailable' : `${row.original.usage_metrics.human_share_percent}% human · ${row.original.usage_metrics.ai_share_percent ?? '—'}% AI`}</small></div>,
  },
  {
    id: 'verdict',
    accessorFn: row => (row.verdict ? VERDICT_LABELS[row.verdict.verdict] : undefined),
    sortUndefined: 'last',
    header: 'Verdict',
    cell: ({ row }) => row.original.verdict
      ? <span className={`pill ${row.original.verdict.verdict === 'confirmed' ? 'danger' : 'safe'}`}>{row.original.verdict.verdict === 'confirmed' ? 'Confirmed' : 'False alarm'}</span>
      : <span className="muted">Not reviewed</span>,
  },
  {
    id: 'uploaded_at',
    accessorFn: row => row.uploaded_at ?? undefined,
    sortUndefined: 'last',
    sortDescFirst: true,
    header: 'Uploaded',
    cell: ({ row }) => <span className="muted">{row.original.uploaded_at ? new Date(row.original.uploaded_at).toLocaleDateString() : '—'}</span>,
  },
  {
    id: 'open',
    header: '',
    enableSorting: false,
    cell: () => <ChevronRight size={16} className="muted"/>,
  },
]

const transcriptSorting: SortingState = [{ id: 'uploaded_at', desc: true }]

function TranscriptTable({ items, paginate = false, pageSize = 10 }: { items: Transcript[]; paginate?: boolean; pageSize?: number }) {
  const navigate = useNavigate()
  return <DataTable
    columns={transcriptColumns}
    data={items}
    getRowId={row => String(row.id)}
    initialSorting={transcriptSorting}
    paginate={paginate}
    pageSize={pageSize}
    onRowClick={row => navigate(`/transcripts/${row.id}`)}
    emptyState={<div className="empty-state compact"><FileText size={24}/><strong>No transcripts yet</strong><p>Upload a .txt or .json conversation to begin analysis.</p></div>}
  />
}

export default TranscriptTable
