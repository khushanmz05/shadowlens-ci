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
  addFiles, clearFinished, needsVerdict, nextWaiting, removeRow, retryFailed, startLabel, summaryLine, updateRow,
  type UploadLimits, type UploadRow,
} from '@/lib/upload'

// Upload transcripts into the active organisation (issue #67, spec §8). Files
// are sent one at a time to POST /api/transcripts, so each row shows its own
// status. The organisation is pinned when analysis starts: every file of the
// batch goes where the page said, even if the switcher changes meanwhile.

function UploadPage() {
  const { activeOrganisation } = useAuth()
  const [limits, setLimits] = useState<UploadLimits | null>(null)
  const [rows, setRows] = useState<UploadRow[]>([])
  const [busy, setBusy] = useState(false)
  const rowsRef = useRef(rows)
  const abort = useRef<AbortController | null>(null)
  useEffect(() => { rowsRef.current = rows }, [rows])

  useEffect(() => { getJson<UploadLimits>('/upload-limits').then(setLimits).catch(() => setLimits(null)) }, [])
  // Leaving the page stops the files that have not started.
  useEffect(() => () => abort.current?.abort(), [])
  // Closing or reloading the tab mid-batch asks first.
  useEffect(() => {
    if (!busy) return
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault() }
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [busy])

  const add = (files: File[]) => {
    if (!files.length) return
    const { rows: next, duplicates } = addFiles(rowsRef.current, files, limits)
    rowsRef.current = next
    setRows(next)
    if (duplicates) toast(`${duplicates} file${duplicates === 1 ? ' was' : 's were'} already in the list`)
  }
  const set = (next: UploadRow[]) => { rowsRef.current = next; setRows(next) }

  const run = useCallback(async () => {
    if (!activeOrganisation) return
    const organisationId = String(activeOrganisation.organisation_id)
    const controller = new AbortController()
    abort.current = controller
    setBusy(true)
    for (let key = nextWaiting(rowsRef.current); key; key = nextWaiting(rowsRef.current)) {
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
        set(updateRow(rowsRef.current, key, { status: 'failed', error: reason instanceof Error ? reason.message : 'The upload failed' }))
      }
    }
    setBusy(false)
    toast(summaryLine(rowsRef.current) || 'Nothing to analyse')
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

  const waiting = rows.some(r => r.status === 'waiting')
  const failed = rows.some(r => r.status === 'failed')
  const finished = rows.some(r => r.status === 'done')
  const summary = summaryLine(rows)
  const hint = limits
    ? `${limits.allowed_extensions.map(e => e.slice(1).toUpperCase()).join(' or ')} · up to ${formatBytes(limits.max_file_bytes)} each · up to ${limits.max_bulk_files} files per batch`
    : 'TXT or JSON conversations'

  return (
    <div className="mx-auto grid max-w-[1040px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">
      <PageHeader
        title="Upload transcripts"
        description={<>Transcripts go into <strong className="font-bold text-ink">{activeOrganisation.organisation_name}</strong>. To use another organisation, switch it in the sidebar first.</>}
      />
      <DropZone onFiles={add} hint={hint}/>

      {rows.length > 0 && (
        <section aria-labelledby="files-heading" className="overflow-hidden rounded-[10px] border border-hairline bg-surface">
          <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-b border-hairline px-4 py-3">
            <div className="min-w-0">
              <h2 id="files-heading" className="text-[17px] font-bold text-ink">Files</h2>
              {/* Announces progress and the result politely (WCAG 4.1.3). */}
              <p role="status" className="text-[13px] text-muted-ink">{summary}</p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {!busy && failed && <Button type="button" variant="secondary" onClick={() => { set(retryFailed(rowsRef.current)); void run() }}><RotateCw aria-hidden="true"/>Retry failed</Button>}
              {!busy && finished && <Button type="button" variant="ghost" onClick={() => set(clearFinished(rowsRef.current))}>Clear finished</Button>}
              {!busy && <Button type="button" variant="ghost" onClick={() => set([])}>Clear list</Button>}
              {(busy || waiting) && <Button type="button" disabled={busy} onClick={run}>{busy ? 'Analysing…' : startLabel(rows)}</Button>}
            </div>
          </div>
          <FileList rows={rows} busy={busy} onRemove={key => set(removeRow(rowsRef.current, key))}/>
          {busy && <p className="border-t border-hairline px-4 py-2.5 text-[13px] text-muted-ink">Files are analysed one at a time. Stay on this page until they are done: leaving stops the files that have not started.</p>}
          {!busy && finished && (
            <p className="flex flex-wrap gap-x-4 gap-y-1 border-t border-hairline px-4 py-3">
              <Link to="/transcripts" className="font-bold text-ink underline decoration-muted-ink/60 underline-offset-4 hover:decoration-ink">View in Transcripts</Link>
              {needsVerdict(rows) && <Link to="/" className="font-bold text-ink underline decoration-muted-ink/60 underline-offset-4 hover:decoration-ink">Go to Needs attention</Link>}
            </p>
          )}
        </section>
      )}
    </div>
  )
}

export default UploadPage
