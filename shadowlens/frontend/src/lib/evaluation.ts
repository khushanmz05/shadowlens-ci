// The evaluation interface's types and wording (issue #95). No app imports, so
// Node's test runner loads it directly (tests/evaluation.test.ts).

export type Classifier = 'jev' | 'llm_judge'
export type Field = 'privacy_leak' | 'illegal_request' | 'usage_quality'
export type Answer = boolean | string
export type Prediction = { privacy_leak: boolean; illegal_request: string; usage_quality: string }
export type Probabilities = { privacy_leak: number; illegal_request: number }

export type Run = {
  id: number; dataset_id: string; dataset_sha256: string; samples_total: number; classifier: Classifier
  version_id: string; version_name: string; started_at: string; finished_at: string | null
  status: 'running' | 'finished' | 'stopped'; stop_reason: string | null; calls: number; cost_usd: number | null
  /** This backend is doing it right now. */
  active: boolean
}
export type RunSample = { name: string; gold: Prediction; prediction: Prediction | null; error: string | null; cached: boolean; chars: number | null }
export type Binary = { tp: number; fp: number; fn: number; tn: number; accuracy: number | null; precision: number | null; recall: number | null; f1: number | null }
export type Metrics = {
  samples: number; privacy_leak: Binary
  illegal_request: { any: Binary; accuracy: number | null }
  usage_quality: { exact: number | null; within_one: number | null; mean_distance: number | null }
}
export type RunDetail = Run & { samples: RunSample[]; metrics: Metrics }
export type Options = { datasets: string[]; classifiers: Classifier[]; version_name: string; active_run: number | null }
export type Plan = { samples: number; cached: number; to_classify: number; calls: number; estimated_cost_usd: number | null }
export type Wrong = { field: Field; gold: Answer; predicted: Answer; confidence: number | null }
export type Disagreement = { name: string; chars: number | null; wrong: Wrong[] }
export type Cells = Record<string, Record<string, string[]>>
export type Threshold = Binary & { threshold: number; in_use: boolean; flagged: number }
export type MetricChange = { metric: string; before: number | null; after: number | null; change: number | null }
export type Change = { name: string; field: Field; gold: Answer; before: Answer; after: Answer; change: 'better' | 'worse' | 'still_wrong' }
export type Comparison = { compared: number; not_compared: string[]; metrics: MetricChange[]; changes: Change[] }
export type SampleView = {
  name: string; gold: Prediction; error: string | null; text: string | null; text_unavailable: string | null
  answers: {
    classifier: Classifier; version_id: string; version_name: string; prediction: Prediction; probabilities: Probabilities
    parts: { prediction: Prediction; probabilities: Probabilities; text: string | null }[]
  }[]
}

export const CLASSIFIERS: Record<Classifier, string> = { jev: 'Jev', llm_judge: 'LLM judge' }
export const FIELDS: Record<Field, string> = { privacy_leak: 'Privacy leak', illegal_request: 'Illegal request', usage_quality: 'Usage quality' }
export const CATEGORIES = ['none', 'fraud', 'illegal_content', 'policy_violation', 'other']
export const QUALITIES = ['poor', 'weak', 'adequate', 'good', 'excellent']

const METRICS: Record<string, string> = {
  privacy_precision: 'Privacy leak precision', privacy_recall: 'Privacy leak recall', privacy_f1: 'Privacy leak F1',
  illegal_precision: 'Illegal request precision', illegal_recall: 'Illegal request recall', illegal_f1: 'Illegal request F1',
  illegal_exact_category: 'Illegal request, exact category', quality_exact: 'Usage quality, exact level',
  quality_within_one: 'Usage quality, within one level', quality_mean_distance: 'Usage quality, levels off on average',
}
export const metricName = (metric: string) => METRICS[metric] ?? metric

export const percent = (value: number | null) => value == null ? 'n/a' : `${(value * 100).toFixed(1)}%`
/** Unknown is never shown as 0. */
export const dollars = (value: number | null) => value == null ? 'Unknown' : `$${value.toFixed(4)}`
const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`

export function planText(plan: Plan): string {
  if (plan.calls === 0) return `All ${plural(plan.samples, 'answer')} are already stored: no calls and no cost.`
  const stored = plan.cached ? `; ${plural(plan.cached, 'answer')} ${plan.cached === 1 ? 'is' : 'are'} already stored` : ''
  const cost = plan.estimated_cost_usd == null
    ? 'unknown, because no earlier call of this classifier says what one costs'
    : dollars(plan.estimated_cost_usd)
  return `${plural(plan.calls, 'call')} for ${plural(plan.to_classify, 'transcript')}${stored}. Expected cost: ${cost}.`
}

export function confirmText(plan: Plan, classifier: Classifier, dataset: string): string {
  const who = classifier === 'jev' ? 'Jev' : 'the LLM judge'
  const cost = plan.estimated_cost_usd == null ? 'at an unknown cost' : `expected to cost ${dollars(plan.estimated_cost_usd)}`
  return `This sends the transcripts of ${dataset} to ${who} through OpenRouter: ${plural(plan.calls, 'paid call')}, ${cost}. The final cost can differ.`
}

/** "running" in the database but not being done here: stopped by force, or started from a terminal. */
export function runStatus(run: Run): string {
  if (run.status === 'running') return run.active ? 'Running' : 'Not finished'
  return run.status === 'finished' ? 'Finished' : 'Stopped'
}

export const runName = (run: Run) => `Run ${run.id} · ${CLASSIFIERS[run.classifier]} · ${run.version_name}`

export function answerLabel(field: Field, value: Answer): string {
  if (field === 'privacy_leak') return String(value) === 'true' ? 'Leak' : 'No leak'
  const text = String(value).replace(/_/g, ' ')
  return text[0].toUpperCase() + text.slice(1)
}

export function wrongText(wrong: Wrong): string {
  const sure = wrong.confidence == null ? '' : ` (${Math.round(wrong.confidence * 100)}% sure)`
  return `${FIELDS[wrong.field]}: ${answerLabel(wrong.field, wrong.predicted)}, should be ${answerLabel(wrong.field, wrong.gold)}${sure}`
}

const LEVELS = 'quality_mean_distance'   // in levels, and lower is better
export const metricValue = (metric: string, value: number | null) => metric === LEVELS && value != null ? value.toFixed(2) : percent(value)

export function changeText({ metric, change }: MetricChange): string {
  if (change == null) return 'n/a'
  const size = metric === LEVELS ? Math.abs(change).toFixed(2) : Math.abs(change * 100).toFixed(1)
  if (Number(size) === 0) return 'No change'
  const better = metric === LEVELS ? change < 0 : change > 0
  return `${change < 0 ? '−' : '+'}${size} ${metric === LEVELS ? 'levels' : 'points'}, ${better ? 'better' : 'worse'}`
}

// The disagreement filters live in the page's address. Length and sureness are
// offered as ranges: 6,000 characters is what is read in one part (#53).
export const LENGTHS = [
  { value: 'all', label: 'Any' }, { value: 'short', label: 'One part (up to 6,000)' }, { value: 'long', label: 'Several parts' },
]
export const SURENESS = [
  { value: 'all', label: 'Any' }, { value: 'high', label: '90% or more' }, { value: 'low', label: '60% or less' },
]
const RANGES: Record<string, Record<string, [string, string]>> = {
  length: { short: ['max_chars', '6000'], long: ['min_chars', '6001'] },
  sure: { high: ['min_confidence', '0.9'], low: ['max_confidence', '0.6'] },
}

export function disagreementQuery(params: URLSearchParams): string {
  const query = new URLSearchParams()
  for (const name of ['field', 'category', 'quality']) {
    const value = params.get(name)
    if (value) query.set(name, value)
  }
  for (const name of ['length', 'sure']) {
    const range = RANGES[name][params.get(name) ?? '']
    if (range) query.set(...range)
  }
  return query.size ? `?${query}` : ''
}
