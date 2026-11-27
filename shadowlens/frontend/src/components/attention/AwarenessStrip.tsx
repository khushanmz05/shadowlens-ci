import { useEffect, useRef } from 'react'
import { Check, CircleQuestionMark, type LucideIcon } from 'lucide-react'
import { DAY_STATUS_LABELS, dayFromKey, type DayStatus, type DaySummary } from '@/lib/attention'
import { cn } from '@/lib/utils'

// The awareness strip (issue #67, spec §5): one cell per day, coloured by the
// day's worst unresolved risk. Clicking a day filters the queue to it. Each
// cell's label carries its meaning in words; colour only repeats it.

const FILL: Record<DayStatus, string> = {
  flagged: 'bg-flagged text-on-dark',
  needs_review: 'bg-review text-ink',
  cleared: 'bg-cleared-bg text-cleared-ink',
  unassessed: 'border border-hairline bg-ground text-muted-ink',
  empty: 'border border-dashed border-hairline bg-surface text-muted-ink',
}

// A drawn mark for the pale states, so they never differ by colour alone.
const MARK: Partial<Record<DayStatus, LucideIcon>> = { cleared: Check, unassessed: CircleQuestionMark }

const LEGEND: { status: DayStatus; label: string }[] = [
  { status: 'flagged', label: 'Flagged or confirmed incident' },
  { status: 'needs_review', label: 'Needs review' },
  { status: 'cleared', label: 'All cleared or false alarm' },
  { status: 'unassessed', label: 'Not assessed' },
  { status: 'empty', label: 'No transcripts' },
]

const short = (date: Date) => date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })
const weekday = (date: Date, style: 'short' | 'long') => date.toLocaleDateString('en-GB', { weekday: style })

export function AwarenessStrip({ days, selected, onSelect }: { days: DaySummary[]; selected: string | null; onSelect: (key: string | null) => void }) {
  // The reveal runs for the cells of the first render only.
  const firstRender = useRef(true)
  useEffect(() => { firstRender.current = false }, [])
  const reveal = firstRender.current
  const columns = days.length === 30 ? 15 : days.length

  return (
    <section aria-labelledby="strip-title" className="rounded-[10px] border border-hairline bg-surface px-4 py-3.5">
      <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 id="strip-title" className="text-base font-bold text-ink">Highest unresolved level per day</h2>
        {days.length > 0 && (
          <p className="text-[13px] text-muted-ink tabular-nums">
            {short(dayFromKey(days[0].key))} – {short(dayFromKey(days[days.length - 1].key))}
          </p>
        )}
      </div>
      <div
        data-strip
        className="mt-3 grid grid-cols-7 gap-1 md:grid-cols-[repeat(var(--columns),minmax(0,1fr))] xl:grid-cols-[repeat(var(--days),minmax(0,1fr))]"
        style={{ '--columns': columns, '--days': days.length } as React.CSSProperties}
      >
        {days.map((day, index) => {
          const date = dayFromKey(day.key)
          const isToday = index === days.length - 1
          const isSelected = day.key === selected
          const count = `${day.count} transcript${day.count === 1 ? '' : 's'}`
          const Mark = MARK[day.status]
          return (
            <button
              key={day.key}
              type="button"
              data-day={day.key}
              data-status={day.status}
              title={`${short(date)}: ${DAY_STATUS_LABELS[day.status]}, ${count}`}
              aria-pressed={isSelected}
              aria-label={`${weekday(date, 'long')} ${short(date)}: ${DAY_STATUS_LABELS[day.status]}, ${count}${isToday ? ', today' : ''}`}
              onClick={() => onSelect(isSelected ? null : day.key)}
              style={reveal ? { animationDelay: `${index * 18}ms` } : undefined}
              className={cn(
                'flex min-h-11 cursor-pointer flex-col justify-between rounded-md px-1.5 py-1 text-left text-xs leading-tight font-bold tabular-nums transition-[filter] hover:brightness-95',
                FILL[day.status],
                isToday && 'outline-2 outline-offset-1 outline-ink focus-visible:outline-offset-2 focus-visible:outline-focus',
                isSelected && 'ring-2 ring-shell ring-offset-2 ring-offset-surface',
                reveal && 'motion-safe:animate-strip-in',
              )}
            >
              <span className="flex items-start justify-between gap-1">
                {date.getDate()}
                {Mark && <Mark aria-hidden="true" size={13} strokeWidth={2.25} className="shrink-0"/>}
              </span>
              <span className="font-normal">{isToday ? 'Today' : weekday(date, 'short')}</span>
            </button>
          )
        })}
      </div>
      <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted-ink">
        {LEGEND.map(({ status, label }) => {
          const Mark = MARK[status]
          return (
            <li key={status} className="flex items-center gap-1.5">
              <span aria-hidden="true" className={cn('grid size-3.5 place-items-center rounded-[3px]', FILL[status])}>
                {Mark && <Mark size={10} strokeWidth={2.5}/>}
              </span>
              {label}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

export default AwarenessStrip
