import { useCallback, useEffect, useRef, useState } from 'react'
import { RotateCw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { useAuth } from '@/auth'
import { hasPermission } from '@/lib/permissions'
import PageHeader from '@/components/layout/PageHeader'
import { EmptyState } from '@/components/states'
import DropZone from '@/components/upload/DropZone'
import FileList from '@/components/upload/FileList'
import { Button, buttonVariants } from '@/components/ui/button'
import { API, getJson, readError } from '@/lib/api'
import { formatBytes } from '@/lib/format'
import type { Transcript } from '@/lib/types'
import {
  addFiles, clearFinished, failureReason, nextWaiting, recheck, removeRow, retryFailed, startBatch, startLabel, summaryLine, updateRow, verdictCount,
  type UploadLimits, type UploadRow,
} from '@/lib/upload'
import { setUploadBusy } from '@/lib/uploadLock'

// Upload transcripts into the active organisation (issue #67, spec §8). Files
// are sent one at a time to POST /api/transcripts, so each row shows its own
// status. The organisation id is captured when a batch starts and sent with
// every file; the sidebar switcher is locked while the batch runs.

const LINK = 'font-bold text-ink underline decoration-muted-ink/60 underline-offset-4 hover:decoration-ink'

function UploadPage() {
  const { activeOrganisation } = useAuth()
  const [limits, setLimits] = useState<UploadLimits | null>(null)
  const [rows, setRows] = useState<UploadRow[]>([])
  const [busy, setBusy] = useState(false)
  const [stopping, setStopping] = useState(false)
  const rowsRef = useRef(rows)
  const stopRef = useRef(false)
  const busyRef = useRef(false)
  const startedAt = useRef(0)
  const limitsRef = useRef(limits)
  const abort = useRef<AbortController | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => { getJson<UploadLimits>('/upload-limits').then(setLimits).catch(() => setLimits(null)) }, [])
  // Files added before the limits arrived are checked once they do.
  useEffect(() => { limitsRef.current = limits; set(recheck(rowsRef.current, limits)) }, [limits])
  // Leaving the page stops the files that have not started.
  useEffect(() => () => { abort.current?.abort(); setUploadBusy(false) }, [])
  useEffect(() => {
    setUploadBusy(busy)
    if (!busy) return
    // Closing or reloading the tab mid-batch asks first.
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = '' }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [busy])

  const set = (next: UploadRow[]) => { rowsRef.current = next; setRows(next) }
  // When the control that had keyboard focus goes away, move focus nearby: the
  // list heading, or "Choose files" once the list is empty. Focus that is
  // still on something (a row's Open link, say) is left alone.
  const focusList = () => requestAnimationFrame(() => {
    const current = document.activeElement
    if (current && current !== document.body && document.contains(current)) return
    ;(heading.current ?? document.querySelector<HTMLElement>('[data-dropzone] button'))?.focus()
  })
  // A slot in the batch may have freed up: re-check files over the limit.
  const settle = (next: UploadRow[]) => { set(recheck(next, limitsRef.current)); focusList() }

  const add = useCallback((files: File[]) => {
    if (!files.length) return
    const { rows: next, duplicates } = addFiles(rowsRef.current, files, limits)
    set(next)
    if (duplicates) toast(`${duplicates} file${duplicates === 1 ? ' was' : 's were'} already in the list`)
  }, [limits])

  /** Send the batch that `prepare` marks (the waiting files, or only the failed ones), one file at a time. */
  async function run(prepare: (rows: UploadRow[]) => UploadRow[]) {
    if (!activeOrganisation || busyRef.current) return
    busyRef.current = true
    const organisationId = String(activeOrganisation.organisation_id)
    const controller = new AbortController()
    abort.current = controller
    stopRef.current = false
    startedAt.current = Date.now()
    set(prepare(rowsRef.current))
    setBusy(true)
    for (let key = nextWaiting(rowsRef.current); key && !stopRef.current; key = nextWaiting(rowsRef.current)) {
      const row = rowsRef.current.find(r => r.key === key)!
      set(updateRow(rowsRef.current, key, { status: 'analysing' }))
      try {
        const body = new FormData()
        body.append('file', row.file)
        body.append('organisation_id', organisationId)
        const res = await fetch(`${API}/transcripts`, { method: 'POST', body, headers: { 'X-Organisation-Id': organisationId }, signal: controller.signal })
        if (!res.ok) throw new Error(await readError(res))
        set(updateRow(rowsRef.current, key, { status: 'done', record: await res.json() as Transcript }))
      } catch (reason) {
        if (controller.signal.aborted) return
        set(updateRow(rowsRef.current, key, { status: 'failed', error: failureReason(reason) }))
      }
    }
    busyRef.current = false
    setBusy(false)
    setStopping(false)
    settle(rowsRef.current)
  }

  if (!activeOrganisation) {
    return (
      <div className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1040px)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
        <PageHeader title="Upload transcripts"/>
        <EmptyState
          title="You're not in an organisation yet"
          description="Transcripts belong to an organisation. Create one, or ask an admin to invite you."
          action={<Link to="/organisations/new" className={buttonVariants()}>Create an organisation</Link>}
        />
      </div>
    )
  }

  if (!hasPermission(activeOrganisation, 'upload')) {
    return (
      <div className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1040px)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
        <PageHeader title="Upload transcripts"/>
        <EmptyState
          title={`You can't upload in ${activeOrganisation.organisation_name}`}
          description="An admin can switch on uploads for you on the Organisation page."
        />
      </div>
    )
  }

  const organisation = activeOrganisation.organisation_name
  const waiting = rows.some(r => r.status === 'waiting')
  const failed = rows.some(r => r.status === 'failed')
  const finished = rows.some(r => r.status === 'done')
  const toReview = verdictCount(rows)
  // Each part of the hint stays on one line (non-breaking spaces inside parts).
  const hint = (limits
    ? [limits.allowed_extensions.map(e => e.slice(1).toUpperCase()).join(' or '), `up to ${formatBytes(limits.max_file_bytes)} each`, `up to ${limits.max_bulk_files} files per batch`]
    : ['TXT or JSON conversations']).map(part => part.replaceAll(' ', '\u00a0')).join(' · ')

  return (
    <div className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1040px)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
      <PageHeader
        title="Upload transcripts"
        description={<>Transcripts go into <strong className="font-bold text-ink">{organisation}</strong>. To use another organisation, switch it in the sidebar first.</>}
      />
      <DropZone onFiles={add} hint={hint} accept={limits?.allowed_extensions} compact={rows.length > 0}/>

      {rows.length > 0 && (
        <section aria-labelledby="files-heading" className="overflow-hidden rounded-[10px] border border-hairline bg-surface">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 border-b border-hairline px-4 py-3">
            <div className="min-w-0">
              <h2 id="files-heading" ref={heading} tabIndex={-1} className="text-[17px] font-bold text-ink outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus">Files</h2>
              {/* The one announcement of progress and of the result (WCAG 4.1.3). */}
              <p role="status" className="text-[15px] text-ink">{summaryLine(rows)}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {!busy && failed && <Button type="button" variant="secondary" onClick={() => { void run(retryFailed) }}><RotateCw aria-hidden="true"/>Retry failed</Button>}
              {!busy && (finished
                ? <Button type="button" variant="ghost" onClick={() => settle(clearFinished(rowsRef.current))}>Clear finished</Button>
                : <Button type="button" variant="ghost" onClick={() => settle([])}>Clear list</Button>)}
              {/* One button that turns into Stop, so keyboard focus stays on it while the batch runs. */}
              {(busy || waiting) && (
                <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
                  <Button
                    type="button"
                    variant={busy ? 'secondary' : 'default'}
                    // aria-disabled keeps focus on the button while it says "Stopping…".
                    aria-disabled={stopping || undefined}
                    className="aria-disabled:cursor-default aria-disabled:opacity-60"
                    onClick={() => {
                      if (!busy) { void run(startBatch); return }
                      // The second click of a double-click on "Analyse" must not stop the batch.
                      if (stopping || Date.now() - startedAt.current < 600) return
                      stopRef.current = true
                      setStopping(true)
                    }}
                  >
                    {busy ? (stopping ? 'Stopping…' : 'Stop after this file') : startLabel(rows)}
                  </Button>
                  {!busy && <span className="text-[13px] text-muted-ink">into <strong className="font-bold text-ink">{organisation}</strong></span>}
                </span>
              )}
            </div>
          </div>
          {(finished || busy) && (
            <p className="border-b border-hairline px-4 py-2.5 text-[13px] text-muted-ink">
              Level, hazard and confidence are the classifier's prediction; a reviewer gives the verdict.
              {!hasPermission(activeOrganisation, 'read_content') && ' You see the findings, not the conversation text.'}
            </p>
          )}
          <FileList rows={rows} onRemove={key => settle(removeRow(rowsRef.current, key))}/>
          {busy && <p className="border-t border-hairline px-4 py-2.5 text-[13px] text-muted-ink">Files are analysed one at a time. Stay on this page until they are done: leaving stops the files that have not started.</p>}
          {!busy && finished && (
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2 border-t border-hairline px-4 py-3">
              {toReview > 0 && <Link to="/" className={buttonVariants()}>Review {toReview} in Needs attention</Link>}
              <Link to="/transcripts" className={toReview > 0 ? LINK : buttonVariants({ variant: 'secondary' })}>View in Transcripts</Link>
            </div>
          )}
        </section>
      )}
    </div>
  )
}

export default UploadPage
