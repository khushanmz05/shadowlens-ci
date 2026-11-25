import { useCallback, useEffect, useRef, useState } from 'react'
import { RotateCw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { useAuth } from '@/auth'
import PageHeader from '@/components/layout/PageHeader'
import { EmptyState } from '@/components/states'
import DropZone from '@/components/upload/DropZone'
import FileList from '@/components/upload/FileList'
import { Button, buttonVariants } from '@/components/ui/button'
import { API, getJson, readError } from '@/lib/api'
import { formatBytes } from '@/lib/format'
import type { Transcript } from '@/lib/types'
import {
  addFiles, clearFinished, failureReason, nextWaiting, removeRow, retryFailed, startLabel, summaryLine, updateRow, verdictCount,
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
  const abort = useRef<AbortController | null>(null)
  const heading = useRef<HTMLHeadingElement>(null)

  useEffect(() => { getJson<UploadLimits>('/upload-limits').then(setLimits).catch(() => setLimits(null)) }, [])
  // Leaving the page stops the files that have not started.
  useEffect(() => () => { abort.current?.abort(); setUploadBusy(false) }, [])
  useEffect(() => {
    setUploadBusy(busy)
    if (!busy) return
    // Closing or reloading the tab mid-batch asks first.
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault() }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [busy])

  const set = (next: UploadRow[]) => { rowsRef.current = next; setRows(next) }
  // Keep keyboard focus nearby when the control that had it goes away: the
  // list heading, or "Choose files" once the list is empty.
  const focusList = () => requestAnimationFrame(() => (heading.current ?? document.querySelector<HTMLElement>('[data-dropzone] button'))?.focus())

  const add = useCallback((files: File[]) => {
    if (!files.length) return
    const { rows: next, duplicates } = addFiles(rowsRef.current, files, limits)
    set(next)
    if (duplicates) toast(`${duplicates} file${duplicates === 1 ? ' was' : 's were'} already in the list`)
  }, [limits])

  const run = useCallback(async () => {
    if (!activeOrganisation) return
    const organisationId = String(activeOrganisation.organisation_id)
    const controller = new AbortController()
    abort.current = controller
    stopRef.current = false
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
    setBusy(false)
    setStopping(false)
    focusList()
  }, [activeOrganisation])

  if (!activeOrganisation) {
    return (
      <div className="mx-auto grid max-w-[1040px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
        <PageHeader title="Upload transcripts"/>
        <EmptyState
          title="You're not in an organisation yet"
          description="Transcripts belong to an organisation. Create one, or ask an admin to invite you."
          action={<Link to="/organisations/new" className={buttonVariants({ variant: 'secondary' })}>Create an organisation</Link>}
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
    <div className="mx-auto grid max-w-[1040px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
      <PageHeader
        title="Upload transcripts"
        description={<>Transcripts go into <strong className="font-bold text-ink">{organisation}</strong>. To use another organisation, switch it in the sidebar first.</>}
      />
      <DropZone onFiles={add} hint={hint} compact={rows.length > 0}/>

      {rows.length > 0 && (
        <section aria-labelledby="files-heading" className="overflow-hidden rounded-[10px] border border-hairline bg-surface">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3 border-b border-hairline px-4 py-3">
            <div className="min-w-0">
              <h2 id="files-heading" ref={heading} tabIndex={-1} className="text-[17px] font-bold text-ink outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus">Files</h2>
              {/* The one announcement of progress and of the result (WCAG 4.1.3). */}
              <p role="status" className="text-[15px] text-ink">{summaryLine(rows)}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {!busy && failed && <Button type="button" variant="secondary" onClick={() => { set(retryFailed(rowsRef.current)); void run() }}><RotateCw aria-hidden="true"/>Retry failed</Button>}
              {!busy && (finished
                ? <Button type="button" variant="ghost" onClick={() => { set(clearFinished(rowsRef.current)); focusList() }}>Clear finished</Button>
                : <Button type="button" variant="ghost" onClick={() => { set([]); focusList() }}>Clear list</Button>)}
              {/* One button that turns into Stop, so keyboard focus stays on it while the batch runs. */}
              {(busy || waiting) && (
                <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
                  <Button
                    type="button"
                    variant={busy ? 'secondary' : 'default'}
                    disabled={stopping}
                    onClick={busy ? () => { stopRef.current = true; setStopping(true) } : run}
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
              Level, hazard and confidence are the classifier's prediction; an admin gives the verdict.
              {activeOrganisation.role === 'manager' && ' As a manager you see the findings, not the conversation text.'}
            </p>
          )}
          <FileList rows={rows} busy={busy} onRemove={key => { set(removeRow(rowsRef.current, key)); focusList() }}/>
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
