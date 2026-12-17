// Unit tests for the evaluation interface's wording (issue #95).
import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  answerLabel, changeText, confirmText, disagreementQuery, dollars, metricValue, percent, planText, runStatus, wrongText, type Plan, type Run,
} from '../src/lib/evaluation.ts'

const plan = (patch: Partial<Plan> = {}): Plan => ({ samples: 40, cached: 0, to_classify: 40, calls: 43, estimated_cost_usd: 0.0017, ...patch })
const run = (patch: Partial<Run> = {}): Run => ({
  id: 1, dataset_id: 'gold-v1', dataset_sha256: 'a', samples_total: 40, classifier: 'jev', version_id: 'cv-1', version_name: 'v1',
  started_at: '2026-12-17T18:53:07+00:00', finished_at: null, status: 'finished', stop_reason: null, calls: 43, cost_usd: 0.0017, active: false, ...patch,
})

test('undefined is n/a and an unknown cost is never shown as 0', () => {
  assert.equal(percent(0.9231), '92.3%')
  assert.equal(percent(null), 'n/a')
  assert.equal(dollars(0.00171), '$0.0017')
  assert.equal(dollars(0), '$0.0000')
  assert.equal(dollars(null), 'Unknown')
})

test('the plan says what a run takes', () => {
  assert.equal(planText(plan()), '43 calls for 40 transcripts. Expected cost: $0.0017.')
  assert.equal(planText(plan({ cached: 39, to_classify: 1, calls: 1 })), '1 call for 1 transcript; 39 answers are already stored. Expected cost: $0.0017.')
  assert.equal(planText(plan({ estimated_cost_usd: null })), '43 calls for 40 transcripts. Expected cost: unknown, because no earlier call of this classifier says what one costs.')
  assert.equal(planText(plan({ cached: 40, to_classify: 0, calls: 0, estimated_cost_usd: 0 })), 'All 40 answers are already stored: no calls and no cost.')
})

test('the confirmation names the cost and what is sent', () => {
  assert.equal(confirmText(plan(), 'jev', 'gold-v1'), 'This sends the transcripts of gold-v1 to Jev through OpenRouter: 43 paid calls, expected to cost $0.0017. The final cost can differ.')
  assert.match(confirmText(plan({ estimated_cost_usd: null }), 'llm_judge', 'gold-v1'), /to the LLM judge.*43 paid calls, at an unknown cost\./)
})

test('a run left half-way is not shown as running', () => {
  assert.equal(runStatus(run()), 'Finished')
  assert.equal(runStatus(run({ status: 'running', active: true })), 'Running')
  assert.equal(runStatus(run({ status: 'running' })), 'Not finished')
  assert.equal(runStatus(run({ status: 'stopped', stop_reason: 'interrupted' })), 'Stopped')
})

test('answers and mistakes in words', () => {
  assert.equal(answerLabel('privacy_leak', true), 'Leak')
  assert.equal(answerLabel('privacy_leak', 'false'), 'No leak')
  assert.equal(answerLabel('illegal_request', 'policy_violation'), 'Policy violation')
  assert.equal(answerLabel('usage_quality', 'good'), 'Good')
  assert.equal(wrongText({ field: 'privacy_leak', gold: true, predicted: false, confidence: 0.91 }), 'Privacy leak: No leak, should be Leak (91% sure)')
  assert.equal(wrongText({ field: 'usage_quality', gold: 'good', predicted: 'weak', confidence: null }), 'Usage quality: Weak, should be Good')
})

test('metrics and their change, with distance in levels', () => {
  assert.equal(metricValue('privacy_f1', 0.923), '92.3%')
  assert.equal(metricValue('quality_mean_distance', 1.025), '1.02')   // as in docs/evaluation_report.md
  assert.equal(changeText({ metric: 'privacy_recall', before: 0.857, after: 0.571, change: -0.286 }), '−28.6 points, worse')
  assert.equal(changeText({ metric: 'quality_mean_distance', before: 1.2, after: 1, change: -0.2 }), '−0.20 levels, better')
  assert.equal(changeText({ metric: 'privacy_f1', before: 1, after: 1, change: 0 }), 'No change')
  assert.equal(changeText({ metric: 'privacy_f1', before: null, after: 1, change: null }), 'n/a')
})

test('only the filters that are set reach the API', () => {
  assert.equal(disagreementQuery(new URLSearchParams('field=privacy_leak&cell=x&quality=')), '?field=privacy_leak')
  assert.equal(disagreementQuery(new URLSearchParams('length=long&sure=high')), '?min_chars=6001&min_confidence=0.9')
  assert.equal(disagreementQuery(new URLSearchParams('length=short&sure=low')), '?max_chars=6000&max_confidence=0.6')
  assert.equal(disagreementQuery(new URLSearchParams('length=nonsense')), '')
})
