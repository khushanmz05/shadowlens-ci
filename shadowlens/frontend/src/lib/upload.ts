// Upload (issue #67, PR 6): the list of chosen files and their status. The
// page sends waiting files one at a time, so each row moves Waiting →
// Analysing → Done or Failed with the server's reason. Pure functions with
// type-only app imports, so Node's test runner loads this file directly
// (tests/upload.test.ts).
import type { Transcript } from '@/lib/types'
import { formatBytes } from './format.ts'

export type UploadLimits = { max_file_bytes: number; max_bulk_files: number; allowed_extensions: string[] }
export type UploadStatus = 'invalid' | 'waiting' | 'analysing' | 'done' | 'failed'
export type UploadRow = {
  key: string
  file: File
  status: UploadStatus
  /** Why the file can't be sent (checked in the browser, before upload). */
  issue?: string
  /** The server's reason for a failed analysis. */
  error?: string
  record?: Transcript
  /** Part of the batch being sent: only these rows are analysed by a run. */
  inBatch?: boolean
}

export const STATUS_LABELS: Record<UploadStatus, string> = {
  invalid: "Can't upload", waiting: 'Waiting', analysing: 'Analysing', done: 'Analysed', failed: 'Failed',
}

/** The browser's copy of backend/app/validation.py; the backend stays authoritative. */
export function fileIssue(file: File, limits: UploadLimits | null): string {
  if (!limits) return ''
  const dot = file.name.lastIndexOf('.')
  const extension = dot > 0 ? file.name.slice(dot).toLowerCase() : ''
  if (!limits.allowed_extensions.includes(extension)) return `Unsupported type: use ${limits.allowed_extensions.join(' or ')}`
  if (file.size > limits.max_file_bytes) return `Too large: the limit is ${formatBytes(limits.max_file_bytes)}`
  if (file.size === 0) return 'Empty file'
  return ''
}

export const fileKey = (file: File) => `${file.name}|${file.size}|${file.lastModified}`

// Rows that hold a place in the batch limit: sent, being sent, or failed and retryable.
const holdsSlot = (row: UploadRow) => row.status === 'analysing' || row.status === 'failed' || (row.status === 'waiting' && !!row.inBatch)

/**
 * Check every row not yet sent against the limits, in list order: run when
 * files are added, when the limits arrive and when a slot frees up, so a file
 * over the batch limit becomes sendable once there is room.
 */
export function recheck(rows: UploadRow[], limits: UploadLimits | null): UploadRow[] {
  let queued = rows.filter(holdsSlot).length
  return rows.map(row => {
    if (row.status !== 'invalid' && !(row.status === 'waiting' && !row.inBatch)) return row
    let issue = fileIssue(row.file, limits)
    if (!issue && limits && queued >= limits.max_bulk_files) issue = `Over the limit of ${limits.max_bulk_files} files per batch`
    if (issue) return row.issue === issue ? row : { ...row, status: 'invalid' as const, issue }
    queued++
    return row.status === 'waiting' ? row : { ...row, status: 'waiting' as const, issue: undefined }
  })
}

/** Append files, skipping ones already listed; files with a problem, or over the batch limit, can't be sent. */
export function addFiles(rows: UploadRow[], files: File[], limits: UploadLimits | null): { rows: UploadRow[]; duplicates: number } {
  const seen = new Set(rows.map(row => row.key))
  const next = [...rows]
  let duplicates = 0
  for (const file of files) {
    const key = fileKey(file)
    if (seen.has(key)) { duplicates++; continue }
    seen.add(key)
    next.push({ key, file, status: 'waiting' })
  }
  return { rows: recheck(next, limits), duplicates }
}

/** A run sends the rows waiting now; files added meanwhile wait for the next start. */
export const startBatch = (rows: UploadRow[]) => rows.map(row => ({ ...row, inBatch: row.status === 'waiting' }))
export const removeRow = (rows: UploadRow[], key: string) => rows.filter(row => row.key !== key)
export const updateRow = (rows: UploadRow[], key: string, patch: Partial<UploadRow>) => rows.map(row => row.key === key ? { ...row, ...patch } : row)
export const nextWaiting = (rows: UploadRow[]) => rows.find(row => row.status === 'waiting' && row.inBatch)?.key ?? null
/** Only the failed files form the next batch. */
export const retryFailed = (rows: UploadRow[]) => rows.map(row => row.status === 'failed' ? { ...row, status: 'waiting' as const, error: undefined, inBatch: true } : { ...row, inBatch: false })
export const clearFinished = (rows: UploadRow[]) => rows.filter(row => row.status !== 'done')
const awaitsVerdict = (row: UploadRow) => row.status === 'done' && (row.record?.level === 'flagged' || row.record?.level === 'needs_review')
export const verdictCount = (rows: UploadRow[]) => rows.filter(awaitsVerdict).length

/** What a failed row says: the server's own reason, or plain words when the server was not reached. */
export function failureReason(reason: unknown): string {
  if (reason instanceof TypeError) return "Couldn't reach ShadowLens. Check your connection, then retry."
  return reason instanceof Error && reason.message ? reason.message : 'The upload failed'
}

const count = (rows: UploadRow[], status: UploadStatus) => rows.filter(row => row.status === status).length

/** "Analysing 2 of 5" while running; "1 flagged · 2 cleared · 1 failed" when finished. */
export function summaryLine(rows: UploadRow[]): string {
  const batch = rows.filter(row => row.inBatch)
  const left = batch.filter(row => row.status === 'waiting' || row.status === 'analysing').length
  if (count(rows, 'analysing')) return `Analysing ${batch.length - left + 1} of ${batch.length}`
  const done = rows.filter(row => row.status === 'done')
  const level = (name: string) => done.filter(row => row.record?.level === name).length
  const other = done.length - level('flagged') - level('needs_review') - level('cleared')
  const parts = [
    level('flagged') && `${level('flagged')} flagged`,
    level('needs_review') && `${level('needs_review')} needs review`,
    level('cleared') && `${level('cleared')} cleared`,
    other && `${other} analysed`,
    count(rows, 'failed') && `${count(rows, 'failed')} failed`,
    count(rows, 'waiting') && `${count(rows, 'waiting')} waiting`,
    count(rows, 'invalid') && `${count(rows, 'invalid')} can't be uploaded`,
  ].filter(Boolean)
  return parts.join(' · ')
}

export function startLabel(rows: UploadRow[]): string {
  const waiting = count(rows, 'waiting')
  return waiting ? `Analyse ${waiting} transcript${waiting === 1 ? '' : 's'}` : 'Analyse transcripts'
}
