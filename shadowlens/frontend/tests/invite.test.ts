// Unit tests for the Sign-in and Invite logic (issue #67, PR 8).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { asProblem, sameEmail, sentence, expiryLine, inviteSummary, passwordProblem, roleSentence, tokenFromHash, type Preview } from '../src/lib/invite.ts'

const preview = (patch: Partial<Preview> = {}): Preview => ({
  organisation_id: 1, organisation_name: 'Acme', role: 'manager', email: null, expires_at: '2026-12-04T10:00:00', invited_by: 'Ana', ...patch,
})

test('tokenFromHash: decoded and trimmed; a broken encoding is kept as typed', () => {
  assert.equal(tokenFromHash('#abc%2Ddef '), 'abc-def')
  assert.equal(tokenFromHash(''), '')
  assert.equal(tokenFromHash('#%E0%A4%A'), '%E0%A4%A')
})

test('inviteSummary: who, where and which role', () => {
  assert.equal(inviteSummary(preview()), 'Ana invited you to join Acme as a manager.')
  assert.equal(inviteSummary(preview({ invited_by: null, role: 'admin' })), 'You are invited to join Acme as an admin.')
})

test('roleSentence uses the Organisation page wording', () => {
  assert.equal(roleSentence('manager'), 'Managers see findings only: they do not read conversation text.')
  assert.equal(roleSentence('admin'), 'Admins read conversations, give verdicts and manage the organisation.')
})

test('expiryLine: the date, and the email when restricted', () => {
  assert.equal(expiryLine(preview()), 'Link valid until 4 December 2026')
  assert.equal(expiryLine(preview({ email: 'x@y.test' })), 'Link valid until 4 December 2026 · only for x@y.test')
  // The form already shows the email in a read-only field: say it once.
  assert.equal(expiryLine(preview({ email: 'x@y.test' }), { withEmail: false }), 'Link valid until 4 December 2026')
})

test('passwordProblem: length first, then the match', () => {
  assert.equal(passwordProblem('short', 'short'), 'Use at least 10 characters.')
  assert.equal(passwordProblem('long enough!', 'long enough?'), 'The two passwords do not match.')
  assert.equal(passwordProblem('long enough!', 'long enough!'), '')
})

test('asProblem: the server problem, or plain words', () => {
  assert.deepEqual(asProblem({ reason: 'expired', message: 'This invitation has expired.' }), { reason: 'expired', message: 'This invitation has expired.' })
  assert.deepEqual(asProblem(new TypeError('Failed to fetch')), { reason: 'network', message: "Couldn't reach ShadowLens. Check your connection, then try again." })
  assert.deepEqual(asProblem(null), { reason: 'error', message: 'Something went wrong. Try again.' })
})

test('sameEmail ignores case and spaces', () => {
  assert.equal(sameEmail(' Ana@Example.test', 'ana@example.test'), true)
  assert.equal(sameEmail('ana@example.test', 'ben@example.test'), false)
})

test('sentence ends a server message with a full stop', () => {
  assert.equal(sentence('Invalid email or password'), 'Invalid email or password.')
  assert.equal(sentence('Already a sentence.'), 'Already a sentence.')
  assert.equal(sentence('Really? '), 'Really?')
})
