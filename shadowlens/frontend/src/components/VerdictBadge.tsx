import { Badge } from '@/components/ui/badge'

// An admin's review verdict (issue #69): only a confirmed incident takes the
// flagged colour; a false alarm and "not reviewed" stay neutral.

export type VerdictSummary = { verdict: 'confirmed' | 'false_alarm'; decided_by_name?: string | null; decided_at?: string }

export function VerdictBadge({ verdict, className }: { verdict: VerdictSummary | null | undefined; className?: string }) {
  if (!verdict) return <Badge variant="neutral" className={className}>Not reviewed</Badge>
  const day = verdict.decided_at ? new Date(verdict.decided_at).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : null
  const title = [verdict.decided_by_name || 'a former member', day].filter(Boolean).join(' · ')
  return verdict.verdict === 'confirmed'
    ? <Badge variant="confirmed" className={className} title={`Confirmed by ${title}`}>Confirmed incident</Badge>
    : <Badge variant="falseAlarm" className={className} title={`Marked by ${title}`}>False alarm</Badge>
}

export default VerdictBadge
