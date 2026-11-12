import type { Level } from '@/components/LevelBadge'
import { cn } from '@/lib/utils'

// The three counts at the top of Needs attention (issue #67). The page
// description names the period; each label says what is counted.

const DOT: Record<Level, string> = { flagged: 'bg-flagged', needs_review: 'bg-review', cleared: 'bg-cleared' }

function Count({ level, value, label }: { level: Level; value: number; label: string }) {
  return (
    <div className="flex items-center gap-3 rounded-[10px] border border-hairline bg-surface px-4 py-3.5">
      <span aria-hidden="true" className={cn('size-3.5 shrink-0 rounded-full', DOT[level])}/>
      <p className="flex items-baseline gap-2 text-muted-ink">
        <strong className="text-[26px] leading-none font-bold text-ink tabular-nums">{value}</strong>
        {' '}<span>{label}</span>
      </p>
    </div>
  )
}

export function LevelCounts({ flagged, needsReview, resolved }: { flagged: number; needsReview: number; resolved: number }) {
  return (
    <section aria-label="Counts for the period" className="grid gap-3.5 sm:grid-cols-3">
      <Count level="flagged" value={flagged} label="flagged, awaiting a verdict"/>
      <Count level="needs_review" value={needsReview} label={`${needsReview === 1 ? 'needs' : 'need'} review, awaiting a verdict`}/>
      <Count level="cleared" value={resolved} label="cleared or false alarm"/>
    </section>
  )
}

export default LevelCounts
