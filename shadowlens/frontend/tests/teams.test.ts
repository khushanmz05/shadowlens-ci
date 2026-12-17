// Unit tests for the team helpers (issue #56).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import { deleteTeamText, joinTeamWarning, matchesTeam, memberTeamOptions, parseTeamParam, teamFilterOptions, teamLine, teamPeriodLine, type Team } from '../src/lib/teams.ts'

const team = (patch: Partial<Team>): Team => ({ id: 1, organisation_id: 1, name: 'Sales', created_at: '2026-12-02T10:00:00+00:00', member_count: 0, transcript_count: 0, retention_days: null, effective_retention_days: 30, ...patch })

test('a team in one line', () => {
  assert.equal(teamLine(team({ member_count: 1, transcript_count: 12 })), '1 member · 12 transcripts')
  assert.equal(teamLine(team({})), '0 members · 0 transcripts')
})

test('deleting says who is left without a team', () => {
  assert.equal(deleteTeamText(team({ member_count: 3, transcript_count: 1 })), '3 members and 1 transcript will have no team. Nobody loses access and no transcript is deleted.')
  assert.equal(deleteTeamText(team({ transcript_count: 2 })), '2 transcripts will have no team. Nobody loses access and no transcript is deleted.')
  assert.equal(deleteTeamText(team({})), 'Nobody loses access and no transcript is deleted.')
})

test('filter options: all, no team, then teams by name', () => {
  const options = teamFilterOptions([team({ id: 2, name: 'Support' }), team({ id: 3, name: 'Engineering' })])
  assert.deepEqual(options.map(o => o.value), ['all', 'none', '3', '2'])
  assert.deepEqual(memberTeamOptions([team({ id: 2, name: 'Support' })]).map(o => o.label), ['No team', 'Support'])
})

test('the team filter from the URL and against records', () => {
  assert.equal(parseTeamParam('none'), 'none')
  assert.equal(parseTeamParam('12'), '12')
  for (const bad of [null, '', '0', '-1', '1.5', 'sales']) assert.equal(parseTeamParam(bad), '')
  assert.equal(matchesTeam(5, ''), true)
  assert.equal(matchesTeam(null, 'none'), true)
  assert.equal(matchesTeam(5, 'none'), false)
  assert.equal(matchesTeam(5, '5'), true)
  assert.equal(matchesTeam(undefined, '5'), false)
})

test("a team's retention period in one line (#89)", () => {
  assert.equal(teamPeriodLine(team({ retention_days: 7, effective_retention_days: 7 })), 'Conversations kept for 1 week')
  assert.equal(teamPeriodLine(team({})), 'Conversations kept for 1 month, like the organisation')
  assert.equal(teamPeriodLine(team({ retention_days: 90, effective_retention_days: 30 })), "Set to 3 months, but the organisation's 1 month applies")
})

test('deleting a team with its own period says that the period goes too (#89)', () => {
  assert.equal(deleteTeamText(team({ transcript_count: 2, retention_days: 7, effective_retention_days: 7 })),
    "2 transcripts will have no team. Its conversations will be kept for the organisation's period instead of 1 week. Nobody loses access and no transcript is deleted.")
  // A period that never applied changes nothing.
  assert.doesNotMatch(deleteTeamText(team({ transcript_count: 2, retention_days: 90, effective_retention_days: 30 })), /instead of/)
})

test('joining a first team names the member, the team, its period and the count (#89)', () => {
  const support = team({ name: 'Support', retention_days: 7, effective_retention_days: 7 })
  assert.equal(joinTeamWarning('Dan', support, 2),
    'Dan\u2019s earlier conversations go with them to Support, which keeps conversations for 1 week. The next purge permanently deletes the text of 2 of them. Findings and metrics are not affected.')
})
