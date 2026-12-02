// Unit tests for the Transcript detail helpers (issue #67, PR 3).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { contentState, retentionLine, roleLabel } from '../src/lib/transcriptDetail.ts'
import type { TranscriptDetail } from '../src/lib/types.ts'

const d = (partial: Partial<TranscriptDetail>): TranscriptDetail => ({ id: 1, filename: 'a.txt', ...partial })

test('roleLabel names each speaker, case-insensitive', () => {
  assert.equal(roleLabel('user'), 'Person')
  assert.equal(roleLabel('Human'), 'Person')
  assert.equal(roleLabel('assistant'), 'AI assistant')
  assert.equal(roleLabel('AI'), 'AI assistant')
  assert.equal(roleLabel('system'), 'System')
  assert.equal(roleLabel('tool'), 'Tool')
  assert.equal(roleLabel('unknown'), 'Unknown speaker')
  assert.equal(roleLabel(''), 'Unknown speaker')
})

test('contentState: restricted, purged, entries, text, empty', () => {
  assert.equal(contentState(d({ content_restricted: true, content_purged_at: '2026-11-01T10:00:00' })), 'restricted')
  assert.equal(contentState(d({ content_purged_at: '2026-11-01T10:00:00', content: null })), 'purged')
  assert.equal(contentState(d({ parsed_entries: [{ role: 'user', content: 'hi' }], content: 'hi' })), 'entries')
  assert.equal(contentState(d({ parsed_entries: [], content: 'plain text' })), 'text')
  assert.equal(contentState(d({ parsed_entries: [], content: '   ' })), 'empty')
  assert.equal(contentState(d({})), 'empty')
})

test('retentionLine: kept, removed, unknown', () => {
  assert.equal(
    retentionLine(d({ content_expires_at: '2026-12-12T10:00:00+00:00', record_expires_at: '2027-11-12T10:00:00+00:00' })),
    'Conversation kept until 12 Dec 2026 · findings until 12 Nov 2027',
  )
  assert.equal(
    retentionLine(d({ content_purged_at: '2026-11-01T10:00:00', record_expires_at: '2027-11-01T10:00:00' })),
    'Conversation removed on 1 Nov 2026 under the retention policy · findings kept until 1 Nov 2027',
  )
  assert.equal(retentionLine(d({})), 'Retention dates unavailable')
})

test('retentionLine names the period and where it comes from (#58)', () => {
  const kept = { content_expires_at: '2026-12-12T10:00:00+00:00', record_expires_at: '2027-11-12T10:00:00+00:00' }
  assert.equal(retentionLine(d({ ...kept, retention_days: 7, retention_source: 'organisation' })),
    'Conversation kept until 12 Dec 2026 (1 week, organisation policy) · findings until 12 Nov 2027')
  assert.equal(retentionLine(d({ ...kept, retention_days: 30, retention_source: 'default' })),
    'Conversation kept until 12 Dec 2026 (1 month, system default) · findings until 12 Nov 2027')
  assert.equal(retentionLine(d({ ...kept, retention_days: 7, retention_source: 'user' })),
    'Conversation kept until 12 Dec 2026 (1 week, personal setting) · findings until 12 Nov 2027')
})
