// Unit tests for the Upload queue logic (issue #67, PR 6).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  addFiles, clearFinished, fileIssue, failureReason, verdictCount, STATUS_LABELS, nextWaiting, removeRow, retryFailed, startLabel, summaryLine, updateRow, startBatch, recheck,
  type UploadLimits, type UploadRow,
} from '../src/lib/upload.ts'

const limits: UploadLimits = { max_file_bytes: 2 * 1024 * 1024, max_bulk_files: 3, allowed_extensions: ['.txt', '.json'] }
let stamp = 1
const file = (name: string, size = 100) => ({ name, size, lastModified: stamp++ }) as unknown as File
const statuses = (rows: UploadRow[]) => rows.map(r => r.status)

test('fileIssue mirrors the backend rules', () => {
  assert.equal(fileIssue(file('a.txt'), limits), '')
  assert.equal(fileIssue(file('a.JSON'), limits), '')
  assert.equal(fileIssue(file('a.pdf'), limits), 'Unsupported type: use .txt or .json')
  assert.equal(fileIssue(file('noext'), limits), 'Unsupported type: use .txt or .json')
  assert.equal(fileIssue(file('big.txt', 2 * 1024 * 1024 + 1), limits), 'Too large: the limit is 2 MB')
  assert.equal(fileIssue(file('empty.txt', 0), limits), 'Empty file')
  assert.equal(fileIssue(file('a.pdf'), null), '', 'without limits the backend decides')
})

test('addFiles appends, ignores the same file twice, marks problems', () => {
  const a = file('a.txt'), bad = file('b.pdf')
  let { rows, duplicates } = addFiles([], [a, bad], limits)
  assert.deepEqual(statuses(rows), ['waiting', 'invalid'])
  assert.equal(rows[1].issue, 'Unsupported type: use .txt or .json')
  ;({ rows, duplicates } = addFiles(rows, [a, file('c.txt')], limits))
  assert.equal(duplicates, 1)
  assert.deepEqual(rows.map(r => r.file.name), ['a.txt', 'b.pdf', 'c.txt'])
})

test('addFiles: files over the batch limit cannot be uploaded', () => {
  const { rows } = addFiles([], [file('1.txt'), file('2.txt'), file('3.txt'), file('4.txt')], limits)
  assert.deepEqual(statuses(rows), ['waiting', 'waiting', 'waiting', 'invalid'])
  assert.equal(rows[3].issue, 'Over the limit of 3 files per batch')
})

test('the queue runs in order; failures keep the reason; retry re-queues only failures', () => {
  let { rows } = addFiles([], [file('a.txt'), file('b.txt')], limits)
  const [a, b] = rows.map(r => r.key)
  assert.equal(nextWaiting(rows), null, 'nothing runs before a batch starts')
  rows = startBatch(rows)
  assert.equal(nextWaiting(rows), a)
  rows = updateRow(rows, a, { status: 'analysing' })
  assert.equal(summaryLine(rows), 'Analysing 1 of 2')
  rows = updateRow(rows, a, { status: 'done', record: { id: 9, filename: 'a.txt', level: 'flagged', hazard: 'privacy_leak' } })
  rows = updateRow(rows, b, { status: 'failed', error: 'Classification failed: timeout' })
  assert.equal(nextWaiting(rows), null)
  assert.equal(summaryLine(rows), '1 flagged · 1 failed')
  rows = retryFailed(rows)
  assert.deepEqual(statuses(rows), ['done', 'waiting'])
  assert.equal(rows[1].error, undefined)
})

test('summaryLine counts files that cannot be uploaded; empty list says nothing', () => {
  const { rows } = addFiles([], [file('a.pdf')], limits)
  assert.equal(summaryLine(rows), "1 can't be uploaded")
  assert.equal(summaryLine([]), '')
})

test('startLabel names the files that will be analysed', () => {
  assert.equal(startLabel([]), 'Analyse transcripts')
  const { rows } = addFiles([], [file('a.txt'), file('b.pdf')], limits)
  assert.equal(startLabel(rows), 'Analyse 1 transcript')
  assert.equal(startLabel(addFiles(rows, [file('c.txt')], limits).rows), 'Analyse 2 transcripts')
})

test('removeRow, clearFinished and needsVerdict', () => {
  let { rows } = addFiles([], [file('a.txt'), file('b.txt'), file('c.txt')], limits)
  rows = updateRow(rows, rows[0].key, { status: 'done', record: { id: 1, filename: 'a.txt', level: 'cleared', hazard: null } })
  assert.equal(verdictCount(rows), 0)
  rows = updateRow(rows, rows[1].key, { status: 'done', record: { id: 2, filename: 'b.txt', level: 'needs_review', hazard: 'fraud' } })
  assert.equal(verdictCount(rows), 1)
  rows = removeRow(rows, rows[2].key)
  assert.equal(rows.length, 2)
  assert.deepEqual(clearFinished(rows), [])
})

test('formatBytes: singular byte, KB, MB', async () => {
  const { formatBytes } = await import('../src/lib/format.ts')
  assert.equal(formatBytes(1), '1 byte')
  assert.equal(formatBytes(0), '0 bytes')
  assert.equal(formatBytes(2048), '2 KB')
  assert.equal(formatBytes(2 * 1024 * 1024), '2 MB')
})

test('the finished summary speaks in levels; Done reads Analysed', () => {
  let { rows } = addFiles([], [file('a.txt'), file('b.txt'), file('c.txt'), file('d.txt'), file('e.pdf')], limits)
  const done = (i: number, level: string | null, hazard: string | null) => { rows = updateRow(rows, rows[i].key, { status: 'done', record: { id: i, filename: 'x', level, hazard } as never }) }
  done(0, 'flagged', 'privacy_leak'); done(1, 'needs_review', 'fraud'); done(2, 'cleared', null)
  rows = updateRow(rows, rows[3].key, { status: 'failed', error: 'x' })
  assert.equal(summaryLine(rows), "1 flagged · 1 needs review · 1 cleared · 1 failed · 1 can't be uploaded")
  assert.equal(verdictCount(rows), 2)
  done(3, null, null)
  assert.equal(summaryLine(rows), "1 flagged · 1 needs review · 1 cleared · 1 analysed · 1 can't be uploaded")
  assert.equal(STATUS_LABELS.done, 'Analysed')
})

test('failureReason: plain words for a network failure, the server text otherwise', () => {
  assert.equal(failureReason(new TypeError('Failed to fetch')), "Couldn't reach ShadowLens. Check your connection, then retry.")
  assert.equal(failureReason(new Error('Classification failed: timeout')), 'Classification failed: timeout')
  assert.equal(failureReason('weird'), 'The upload failed')
})

test('a batch holds only the files waiting when it started; Retry failed holds only the failures', () => {
  let { rows } = addFiles([], [file('a.txt'), file('b.txt')], limits)
  rows = startBatch(rows)
  rows = updateRow(rows, rows[0].key, { status: 'analysing' })
  ;({ rows } = addFiles(rows, [file('late.txt')], limits))
  assert.equal(summaryLine(rows), 'Analysing 1 of 2', 'a file added mid-batch waits for the next start')
  rows = updateRow(rows, rows[0].key, { status: 'failed', error: 'x' })
  rows = updateRow(rows, rows[1].key, { status: 'done', record: { id: 1, filename: 'b', level: 'cleared', hazard: null } as never })
  assert.equal(nextWaiting(rows), null)
  rows = retryFailed(rows)
  assert.equal(nextWaiting(rows), rows[0].key)
  rows = updateRow(rows, rows[0].key, { status: 'analysing' })
  assert.equal(summaryLine(rows), 'Analysing 1 of 1')
  rows = updateRow(rows, rows[0].key, { status: 'done', record: { id: 2, filename: 'a', level: 'cleared', hazard: null } as never })
  assert.equal(nextWaiting(rows), null, 'late.txt is not sent by Retry failed')
  assert.equal(rows[2].status, 'waiting')
})

test('recheck: limits that arrive late apply, and a freed batch slot makes a file sendable', () => {
  let { rows } = addFiles([], [file('a.pdf'), file('1.txt'), file('2.txt'), file('3.txt'), file('4.txt')], null)
  assert.deepEqual(statuses(rows), ['waiting', 'waiting', 'waiting', 'waiting', 'waiting'])
  rows = recheck(rows, limits)
  assert.deepEqual(statuses(rows), ['invalid', 'waiting', 'waiting', 'waiting', 'invalid'])
  rows = recheck(removeRow(rows, rows[1].key), limits)
  assert.deepEqual(statuses(rows), ['invalid', 'waiting', 'waiting', 'waiting'])
  assert.equal(rows[3].issue, undefined)
})
