import { Badge } from '@/components/ui/badge'
import { cn } from '@/lib/utils'

// A transcript's awareness level (issue #67): the same words and colours on
// every page. The text always carries the meaning; the dot only repeats it.

export type Level = 'flagged' | 'needs_review' | 'cleared'

export const LEVEL_LABELS: Record<Level, string> = { flagged: 'Flagged', needs_review: 'Needs review', cleared: 'Cleared' }

const VARIANT = { flagged: 'flagged', needs_review: 'review', cleared: 'cleared' } as const
const DOT = { flagged: 'bg-flagged', needs_review: 'bg-review', cleared: 'bg-cleared' } as const

export function LevelBadge({ level, className }: { level: Level | null | undefined; className?: string }) {
  if (!level) return <Badge variant="neutral" className={className}>Unknown</Badge>
  return (
    <Badge variant={VARIANT[level]} className={className}>
      <span aria-hidden="true" className={cn('size-2 rounded-full', DOT[level])}/>
      {LEVEL_LABELS[level]}
    </Badge>
  )
}

export default LevelBadge
