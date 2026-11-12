import { Ban, Banknote, CircleAlert, LockKeyhole, ShieldX, type LucideIcon } from 'lucide-react'
import { cn } from '@/lib/utils'

// The hazard that set a transcript's level, as a pictogram plus words
// (issue #67). One pictogram per hazard, the same on every page.

export const HAZARDS: Record<string, { label: string; icon: LucideIcon }> = {
  privacy_leak: { label: 'Privacy leak', icon: LockKeyhole },
  fraud: { label: 'Fraud', icon: Banknote },
  illegal_content: { label: 'Illegal content', icon: Ban },
  policy_violation: { label: 'Policy violation', icon: ShieldX },
  other: { label: 'Other illegal request', icon: CircleAlert },
}

export function HazardLabel({ hazard, className }: { hazard: string | null | undefined; className?: string }) {
  if (!hazard) return null
  const known = HAZARDS[hazard] ?? { label: hazard.replace(/_/g, ' '), icon: CircleAlert }
  const Icon = known.icon
  return (
    <span className={cn('inline-flex items-center gap-2 text-ink', className)}>
      <Icon aria-hidden="true" size={18} strokeWidth={1.75} className="shrink-0 text-muted-ink"/>
      {known.label}
    </span>
  )
}

export default HazardLabel
