// Unit tests for the API keys section logic (issue #60).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { apiKeyLine, expiryDays, maskedKey, scopeSummary, type ApiKey } from '../src/lib/apiKeys.ts'

const key = (patch: Partial<ApiKey> = {}): ApiKey => ({
  id: 1, name: 'Collector', prefix: 'sl_live_ab12cd', scopes: ['transcripts:read', 'transcripts:write'],
  created_by_name: 'Ana', created_at: '2026-11-30T10:00:00+00:00', last_used_at: null, expires_at: null, ...patch,
})

test('scopeSummary names what the key can do, in a fixed order', () => {
  assert.equal(scopeSummary(['transcripts:read', 'transcripts:write']), 'Can upload transcripts and read findings')
  assert.equal(scopeSummary(['transcripts:read']), 'Can read findings')
  assert.equal(scopeSummary(['transcripts:write']), 'Can upload transcripts')
  assert.equal(scopeSummary([]), 'No access')
})

test('apiKeyLine: creator, last use and expiry', () => {
  assert.equal(apiKeyLine(key()), 'Created 30 Nov 2026 by Ana · never used · never expires')
  assert.equal(
    apiKeyLine(key({ created_by_name: null, last_used_at: '2026-12-02T09:00:00+00:00', expires_at: '2027-02-28T10:00:00+00:00' })),
    'Created 30 Nov 2026 · last used 2 Dec 2026 · expires 28 Feb 2027',
  )
})

test('expiryDays and maskedKey', () => {
  assert.equal(expiryDays('90'), 90)
  assert.equal(expiryDays('never'), null)
  assert.equal(maskedKey(key()), 'sl_live_ab12cd…')
})
