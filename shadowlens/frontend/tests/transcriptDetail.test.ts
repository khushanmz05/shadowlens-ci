// Unit tests for the Transcript detail helpers (issue #67, PR 3).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { analysedText, classifierLabel, contentState, isPartial, missingConfidenceText, partialNotice, retentionLine, roleLabel } from '../src/lib/transcriptDetail.ts'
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

test('how much of the text the classifiers saw (#53)', () => {
  assert.equal(analysedText({ classified_chars: 60000, total_chars: 84512, classify_calls: 10 }), 'First 60,000 of 84,512')
  assert.equal(isPartial({ classified_chars: 60000, total_chars: 84512 }), true)
  assert.equal(analysedText({ classified_chars: 14000, total_chars: 14000, classify_calls: 3 }), 'All 14,000 (3 parts)')
  assert.equal(analysedText({ classified_chars: 900, total_chars: 900, classify_calls: 1 }), 'All 900')
  assert.equal(partialNotice({ classified_chars: 60000, total_chars: 84512 }), 'The classifier read the first 60,000 of 84,512 characters; a finding later in the conversation would not show here.')
  assert.equal(partialNotice({ classified_chars: 900, total_chars: 900 }), '')
  assert.equal(analysedText({}), 'Unavailable')
  assert.equal(isPartial({ classified_chars: null, total_chars: 900 }), false)
})

test('the classifier version behind the findings (#92)', () => {
  assert.equal(classifierLabel({ classifier_version_name: '2026-12-v1' }), 'version 2026-12-v1')
  assert.equal(classifierLabel({ classifier_version_name: 'legacy (before versioning)' }), 'version legacy (before versioning)')
  assert.equal(classifierLabel({}), '')
})

test('no confidence: a cleared transcript has no problems, any other level is missing it (#97)', () => {
  assert.equal(missingConfidenceText('cleared'), 'No problems found')
  assert.equal(missingConfidenceText('flagged'), 'Confidence unavailable')
  assert.equal(missingConfidenceText('needs_review'), 'Confidence unavailable')
  assert.equal(missingConfidenceText(null), 'Confidence unavailable')
  assert.equal(missingConfidenceText(undefined), 'Confidence unavailable')
})

test('retentionLine names the team whose period applies (#89)', () => {
  assert.equal(
    retentionLine(d({ content_expires_at: '2026-12-12T10:00:00+00:00', record_expires_at: '2027-11-12T10:00:00+00:00', retention_days: 7, retention_source: 'team', team_name: 'Support' })),
    'Conversation kept until 12 Dec 2026 (1 week, Support team) · findings until 12 Nov 2027')
})
