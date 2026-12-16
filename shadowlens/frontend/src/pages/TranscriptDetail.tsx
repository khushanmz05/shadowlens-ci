import { useCallback, useEffect, useState } from 'react'
import { ArrowLeft, Download, Info, Trash2 } from 'lucide-react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'
import { downloadFile } from '@/auth'
import ConfirmDialog from '@/components/ConfirmDialog'
import HazardLabel, { HAZARDS } from '@/components/HazardLabel'
import LevelBadge from '@/components/LevelBadge'
import PageHeader from '@/components/layout/PageHeader'
import { ErrorState } from '@/components/states'
import { formatConfidence } from '@/components/transcripts/cells'
import Conversation from '@/components/transcripts/Conversation'
import VerdictControls from '@/components/transcripts/VerdictControls'
import VerdictHistory from '@/components/transcripts/VerdictHistory'
import VerdictBadge from '@/components/VerdictBadge'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { getJson, sendJson } from '@/lib/api'
import { unknownMetric } from '@/lib/format'
import { parseServerTime } from '@/lib/time'
import { viewedAt, viewerName } from '@/lib/permissions'
import { analysedText, classifierLabel, isPartial, missingConfidenceText, partialNotice, retentionLine } from '@/lib/transcriptDetail'
import type { TranscriptDetail } from '@/lib/types'

// One transcript (issue #67, spec §8): the verdict summary first, then the
// admin's verdict controls, findings, metrics and the conversation; verdict
// history and retention in the margin; delete in its own danger zone.

const percent = (value: number | null | undefined) => value == null ? 'Unavailable' : `${Math.round(value * 100)}%`
const received = (iso: string | undefined) => {
  const date = parseServerTime(iso)
  return date ? date.toLocaleString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' }) : 'on an unknown date'
}

function Facts({ title, note, items }: { title: string; note?: string; items: [string, React.ReactNode][] }) {
  return (
    <section aria-label={title} className="grid gap-3 rounded-[10px] border border-hairline bg-surface p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="text-base font-bold text-ink">{title}</h2>
        {note && <p className="text-[13px] text-muted-ink">{note}</p>}
      </div>
      <dl className="grid gap-x-6 sm:grid-cols-2 lg:grid-cols-3">
        {items.map(([label, value]) => (
          <div key={label} className="flex items-baseline justify-between gap-3 border-t border-hairline py-2.5">
            <dt className="text-sm text-muted-ink">{label}</dt>
            <dd className={`text-right tabular-nums ${value === 'Unavailable' ? 'text-sm text-muted-ink' : 'font-bold text-ink'}`}>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function TranscriptDetailPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const location = useLocation()
  // Back to where the reader came from: the filtered list, or the page that
  // passed `backTo` and `backLabel` (Needs attention, Incidents).
  const state = location.state as { from?: unknown; backTo?: unknown; backLabel?: unknown } | null
  const backTo = typeof state?.backTo === 'string' && state.backTo.startsWith('/') ? state.backTo : null
  const listTarget = backTo ?? `/transcripts${typeof state?.from === 'string' ? state.from : ''}`
  const backLabel = backTo ? (typeof state?.backLabel === 'string' && state.backLabel ? state.backLabel : 'Back') : 'All transcripts'
  const [item, setItem] = useState<TranscriptDetail | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    let cancelled = false
    setError('')
    setItem(null)
    getJson<TranscriptDetail>(`/transcripts/${id}`)
      .then(detail => { if (!cancelled) setItem(detail) })
      .catch(reason => { if (!cancelled) setError(reason instanceof Error ? reason.message : String(reason)) })
    return () => { cancelled = true }
  }, [id])
  useEffect(load, [load])

  const back = (
    <Link to={listTarget} className="inline-flex w-max items-center gap-1.5 rounded text-sm font-bold text-shell underline-offset-4 hover:underline">
      <ArrowLeft aria-hidden="true" size={16}/>{backLabel}
    </Link>
  )
  const shell = (children: React.ReactNode) => (
    <div className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">{back}{children}</div>
  )

  if (error) return shell(<ErrorState message={error} onRetry={load}/>)
  if (!item) return shell(
    <div aria-busy="true" aria-label="Loading" className="grid gap-5">
      <Skeleton className="h-10 w-80 max-w-full rounded-lg bg-surface"/>
      <Skeleton className="h-20 rounded-[10px] bg-surface"/>
      <Skeleton className="h-64 rounded-[10px] bg-surface"/>
    </div>,
  )

  const m = item.usage_metrics || {}
  const category = item.illegal_request_category
  const remove = async () => {
    await sendJson(`/transcripts/${item.id}`, { method: 'DELETE' })
    toast.success('Transcript deleted')
    navigate(listTarget, { replace: true })
  }
  const download = () => downloadFile(`/transcripts/${item.id}/report.pdf`, `shadowlens-transcript-${item.id}.pdf`)
    .catch(reason => toast.error(reason instanceof Error ? reason.message : 'The PDF could not be downloaded'))

  return shell(<>
    <PageHeader
      title={item.filename}
      description={`Received ${received(item.uploaded_at)}${item.uploaded_by_name ? ` · uploaded by ${item.uploaded_by_name}` : ''}`}
      actions={item.permissions?.export_reports !== false && <Button variant="secondary" onClick={download}><Download aria-hidden="true"/>Download PDF</Button>}
    />

    <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_300px] xl:items-start">
      <div data-main className="grid min-w-0 gap-5">
        <section aria-label="Summary" data-summary className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 rounded-[10px] border border-hairline bg-surface p-4">
          <div className="grid gap-1.5">
            <p className="text-[13px] text-muted-ink">
              Classifier prediction
              {classifierLabel(item) && <span title={item.classifier_version ?? undefined}> · {classifierLabel(item)}</span>}
            </p>
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <LevelBadge level={item.level}/>
              <HazardLabel hazard={item.hazard}/>
              {item.confidence != null
                ? <span className="text-ink tabular-nums">{formatConfidence(item.confidence)} confidence</span>
                : <span className="text-sm text-muted-ink">{missingConfidenceText(item.level)}</span>}
            </div>
          </div>
          <div className="grid gap-1.5">
            <p className="text-[13px] text-muted-ink">Verdict</p>
            <VerdictBadge verdict={item.verdict}/>
          </div>
          {isPartial(item) && (
            <p className="flex basis-full items-start gap-2 border-t border-hairline pt-3 text-sm text-pretty text-ink">
              <Info aria-hidden="true" size={16} strokeWidth={1.75} className="mt-0.5 shrink-0 text-muted-ink"/>
              <span><span className="font-bold">Partially analysed.</span> {partialNotice(item)}</span>
            </p>
          )}
        </section>

        <Facts title="Findings" items={[
          ['Privacy leak probability', percent(item.privacy_leak_prob)],
          ['Illegal request', category == null ? 'Unavailable' : category === 'none' ? 'None' : HAZARDS[category]?.label ?? category],
          ['Illegal request probability', percent(item.illegal_request_prob)],
          ['Usage quality', item.usage_quality_label ? item.usage_quality_label.charAt(0).toUpperCase() + item.usage_quality_label.slice(1) : 'Unavailable'],
          ['Characters analysed', analysedText(item).replaceAll(' ', '\u00a0')],
        ]}/>
        <Facts title="Metrics" note="Characters, not tokens" items={[
          ['Transcript length', unknownMetric(m.transcript_length)],
          ['Human content', unknownMetric(m.human_content_chars)],
          ['AI content', unknownMetric(m.ai_content_chars)],
          ['Human share', m.human_share_percent == null ? 'Unavailable' : `${m.human_share_percent}%`],
          ['AI share', m.ai_share_percent == null ? 'Unavailable' : `${m.ai_share_percent}%`],
          ['Tool calls', unknownMetric(m.tool_calls)],
        ]}/>
        <Conversation detail={item}/>
      </div>

      <aside data-margin aria-label="Verdict, history, retention and access" className="grid gap-5 xl:sticky xl:top-6 xl:max-h-[calc(100vh-3rem)] xl:overflow-y-auto">
        {item.permissions?.review && <VerdictControls transcriptId={item.id} current={item.verdict?.verdict} purged={!!item.content_purged_at} onSaved={setItem}/>}
        <VerdictHistory verdict={item.verdict} history={item.verdict_history}/>
        <section aria-labelledby="retention-title" className="grid gap-1.5 rounded-[10px] border border-hairline bg-surface p-4">
          <h2 id="retention-title" className="text-base font-bold text-ink">Retention</h2>
          <p className="text-sm text-muted-ink">{retentionLine(item)}</p>
        </section>
        {item.content_views && (
          <section aria-labelledby="views-title" className="grid gap-1.5 rounded-[10px] border border-hairline bg-surface p-4">
            <h2 id="views-title" className="text-base font-bold text-ink">Conversation read by</h2>
            {item.content_views.length === 0
              ? <p className="text-sm text-muted-ink">Nobody has opened this conversation yet.</p>
              : (
                <ul aria-labelledby="views-title" className="grid gap-1">
                  {item.content_views.map(view => <li key={view.id} className="text-sm text-ink tabular-nums"><span className="font-bold">{viewerName(view)}</span> <span className="text-muted-ink">· {viewedAt(view)}</span></li>)}
                </ul>
              )}
          </section>
        )}
      </aside>
    </div>

    {item.permissions?.delete && (
      <section aria-labelledby="danger-title" className="flex flex-wrap items-center justify-between gap-4 rounded-[10px] border border-hairline bg-surface p-4">
        <div className="grid gap-1">
          <h2 id="danger-title" className="text-base font-bold text-ink">Danger zone</h2>
          <p className="text-sm text-muted-ink">Deleting removes the transcript, its findings and its verdicts for everyone in the organisation.</p>
        </div>
        <ConfirmDialog
          title={`Delete ${item.filename}?`}
          description="This permanently deletes the transcript, its findings and its verdicts. It cannot be undone."
          confirmLabel="Delete transcript"
          destructive
          onConfirm={remove}
          trigger={<Button variant="destructive"><Trash2 aria-hidden="true"/>Delete transcript</Button>}
        />
      </section>
    )}
  </>)
}

export default TranscriptDetailPage
