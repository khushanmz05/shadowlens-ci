// Review verdict types and wording (issue #69). The verdict controls and the
// history live in components/transcripts/ since the #67 detail page.
import { parseServerTime } from '@/lib/time'

export type VerdictValue = 'confirmed' | 'false_alarm'
export type Verdict = { verdict: VerdictValue; note?: string | null; decided_by_user_id: number | null; decided_by_name: string | null; decided_at: string }

export const VERDICT_LABELS: Record<VerdictValue, string> = { confirmed: 'Confirmed incident', false_alarm: 'False alarm' }

const day = (value: string) => parseServerTime(value)?.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) ?? 'unknown date'

/** "Confirmed incident by Ana · 12 Nov 2026"; a deleted author reads "a former member". */
export function verdictLine(verdict: Verdict) {
  return `${VERDICT_LABELS[verdict.verdict]} by ${verdict.decided_by_name || 'a former member'} · ${day(verdict.decided_at)}`
}
