import { AlertTriangle, RotateCw, SlidersHorizontal, X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

/** Old-style error box, used by pages not yet rebuilt in #67. */
export function LegacyErrorState({ message }: { message: string }) { return <div className="empty-state"><AlertTriangle size={26}/><strong>Couldn’t load workspace data</strong><p>{message}. Start the backend at <code>localhost:8000</code> and refresh.</p></div> }

export function FilteredEmptyState({ onClear }: { onClear: () => void }) {
  return <div className="empty-state compact"><SlidersHorizontal size={24}/><strong>No records match these filters</strong><p>Try widening the date range or clearing a filter.</p><button type="button" className="text-link empty-clear" onClick={onClear}>Clear filters <X size={13}/></button></div>
}

// --- #67 design system -------------------------------------------------------

/** Nothing to show: says what is missing and, when there is one, the next step. */
export function EmptyState({ title, description, action, className }: { title: string; description?: React.ReactNode; action?: React.ReactNode; className?: string }) {
  return (
    <div className={cn('grid justify-items-center gap-2 rounded-lg border border-hairline bg-surface px-6 py-12 text-center', className)}>
      <p className="text-base font-bold text-ink">{title}</p>
      {description && <p className="max-w-prose text-sm text-muted-ink">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  )
}

/** A request failed: names the problem and offers a retry when the page can repeat it. */
export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="grid justify-items-center gap-2 rounded-lg border border-hairline bg-surface px-6 py-12 text-center">
      <AlertTriangle aria-hidden="true" size={22} strokeWidth={1.75} className="text-muted-ink"/>
      <p className="text-base font-bold text-ink">This page couldn’t load</p>
      <p className="max-w-prose text-sm text-muted-ink">{message}</p>
      {onRetry && <Button variant="secondary" size="sm" className="mt-2" onClick={onRetry}><RotateCw aria-hidden="true"/>Try again</Button>}
    </div>
  )
}

/** Placeholder rows while a table loads, so the layout doesn't jump. */
export function TableSkeleton({ rows = 6, columns }: { rows?: number; columns: number }) {
  return (
    <div aria-busy="true" aria-label="Loading" className="overflow-hidden rounded-lg border border-hairline bg-surface">
      {Array.from({ length: rows }, (_, row) => (
        <div key={row} className="grid gap-4 border-t border-hairline px-4 py-4 first:border-t-0" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>
          {Array.from({ length: columns }, (_, column) => <Skeleton key={column} className="h-4 rounded bg-ground"/>)}
        </div>
      ))}
    </div>
  )
}
