import { useLayoutEffect, useRef, useState } from 'react'
import { QUALITY_LABELS, barLabel, barSegments, formatScore, tickLabel, type Bucket, type TrendPeriod } from '@/lib/trends'
import { cn } from '@/lib/utils'

// Usage quality per period as stacked bars (issue #67). Quality is an ordered
// scale, so it uses one slate-blue hue from light (poor) to dark (excellent);
// red, amber and green stay reserved for severity. Bars stack poor at the
// baseline up to excellent, with "no classification" hatched on top.
// Keyboard: the plot is one Tab stop; arrow keys, Home and End move between
// periods, and the tooltip and a live region read the focused period. The
// period table below carries the same numbers.

const SWATCH: Record<string, string> = {
  poor: 'bg-quality-poor',
  weak: 'bg-quality-weak',
  adequate: 'bg-quality-adequate',
  good: 'bg-quality-good',
  excellent: 'bg-quality-excellent',
  missing: 'quality-missing',
}
const SLOT: Record<Bucket, number> = { month: 64, week: 28, day: 14 }
const PLOT_HEIGHT = 200

function axisTop(max: number): number {
  if (max <= 4) return Math.max(max, 1)
  return Math.ceil(max / 2) * 2
}

function Swatch({ level }: { level: string }) {
  return <span aria-hidden="true" className={cn('size-3 shrink-0 rounded-[3px]', SWATCH[level])}/>
}

export function QualityLegend({ levels }: { levels: string[] }) {
  return (
    <ul aria-label="Legend" className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[13px] text-muted-ink">
      {[...levels, 'missing'].map(level => (
        <li key={level} className="flex items-center gap-1.5"><Swatch level={level}/>{QUALITY_LABELS[level] ?? level}</li>
      ))}
    </ul>
  )
}

function Tooltip({ period, levels, left }: { period: TrendPeriod; levels: string[]; left: number }) {
  const segments = barSegments(period, levels).reverse()
  return (
    <div
      aria-hidden="true"
      style={{ left }}
      className="pointer-events-none absolute top-2 z-10 w-56 -translate-x-1/2 rounded-[8px] border border-hairline bg-surface p-3 text-[13px] shadow-[0_6px_20px_-8px_rgb(20_33_43/0.35)]"
    >
      <p className="font-bold text-ink">{period.label}</p>
      {period.total_transcripts === 0 ? <p className="mt-1 text-muted-ink">No transcripts</p> : (
        <>
          <ul className="mt-2 grid gap-1">
            {segments.map(s => (
              <li key={s.level} className="flex items-center gap-2 text-ink">
                <Swatch level={s.level}/>
                <span className="flex-1">{QUALITY_LABELS[s.level] ?? s.level}</span>
                <span className="tabular-nums">{s.count}</span>
              </li>
            ))}
          </ul>
          <p className="mt-2 flex justify-between border-t border-hairline pt-2 text-muted-ink">
            <span>{period.total_transcripts} transcript{period.total_transcripts === 1 ? '' : 's'}</span>
            <span className="tabular-nums">Average {formatScore(period.average_score)}</span>
          </p>
        </>
      )}
    </div>
  )
}

export function QualityChart({ periods, levels, bucket }: { periods: TrendPeriod[]; levels: string[]; bucket: Bucket }) {
  const wrapper = useRef<HTMLDivElement>(null)
  const scroller = useRef<HTMLDivElement>(null)
  const [hovered, setHovered] = useState<number | null>(null)
  const [focused, setFocused] = useState<number | null>(null)
  const [tipLeft, setTipLeft] = useState(0)
  const active = hovered ?? focused
  const top = axisTop(Math.max(0, ...periods.map(p => p.total_transcripts)))
  const ticks = [top, top / 2, 0].filter((tick, i, all) => Number.isInteger(tick) && all.indexOf(tick) === i)
  const slot = SLOT[bucket]

  // Keep the newest period in view on load and after the bucket changes.
  useLayoutEffect(() => {
    const el = scroller.current
    if (el) el.scrollLeft = el.scrollWidth
  }, [periods])

  // Place the tooltip over the active bar, measured against the wrapper so the
  // scroller's overflow does not clip it.
  useLayoutEffect(() => {
    if (active == null || !wrapper.current || !scroller.current) return
    const bar = scroller.current.querySelector<HTMLElement>(`[data-index="${active}"]`)
    if (!bar) return
    bar.scrollIntoView({ block: 'nearest', inline: 'nearest' })
    const box = wrapper.current.getBoundingClientRect()
    const rect = bar.getBoundingClientRect()
    const half = 112 // half the tooltip width, so it stays inside the wrapper
    setTipLeft(Math.min(Math.max(rect.left - box.left + rect.width / 2, half), box.width - half))
  }, [active])

  function onKeyDown(event: React.KeyboardEvent) {
    const last = periods.length - 1
    const current = focused ?? last
    const next = event.key === 'ArrowLeft' ? Math.max(0, current - 1)
      : event.key === 'ArrowRight' ? Math.min(last, current + 1)
      : event.key === 'Home' ? 0
      : event.key === 'End' ? last
      : null
    if (next == null) return
    event.preventDefault()
    setFocused(next)
  }

  return (
    <div ref={wrapper} className="relative">
      {active != null && periods[active] && <Tooltip period={periods[active]} levels={levels} left={tipLeft}/>}
      <div className="flex">
        {/* Y axis: transcript counts */}
        <div aria-hidden="true" className="relative mr-2 w-7 shrink-0 text-right text-[12px] text-muted-ink tabular-nums" style={{ height: PLOT_HEIGHT }}>
          {ticks.map(tick => <span key={tick} className="absolute right-0 -translate-y-1/2" style={{ top: PLOT_HEIGHT - (tick / top) * PLOT_HEIGHT }}>{tick}</span>)}
        </div>
        <div
          ref={scroller}
          role="group"
          tabIndex={0}
          aria-label="Usage quality by period. Use the left and right arrow keys to read each period."
          onKeyDown={onKeyDown}
          onFocus={() => setFocused(current => current ?? periods.length - 1)}
          onBlur={() => setFocused(null)}
          className="min-w-0 flex-1 overflow-x-auto rounded-[6px] pb-1 outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <div className="relative" style={{ minWidth: Math.max(periods.length * slot, 0) }}>
            {/* Recessive gridlines */}
            <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0" style={{ height: PLOT_HEIGHT }}>
              {ticks.map(tick => <span key={tick} className={cn('absolute inset-x-0 border-t', tick === 0 ? 'border-muted-ink/50' : 'border-hairline')} style={{ top: PLOT_HEIGHT - (tick / top) * PLOT_HEIGHT }}/>)}
            </div>
            <ol aria-hidden="true" className="relative flex" style={{ height: PLOT_HEIGHT }}>
              {periods.map((period, index) => {
                const height = (period.total_transcripts / top) * PLOT_HEIGHT
                return (
                  <li
                    key={period.period}
                    data-index={index}
                    onMouseEnter={() => setHovered(index)}
                    onMouseLeave={() => setHovered(null)}
                    className={cn('flex h-full flex-1 items-end justify-center', active === index && 'bg-ground')}
                    style={{ minWidth: slot }}
                  >
                    {period.total_transcripts > 0 && (
                      <span className="flex flex-col-reverse gap-[2px] overflow-hidden rounded-t-[4px]" style={{ height, width: Math.max(6, Math.round(slot * 0.6)), maxWidth: '60%' }}>
                        {barSegments(period, levels).map(s => <span key={s.level} className={cn('min-h-[2px] w-full', SWATCH[s.level])} style={{ flexGrow: s.count, flexBasis: 0 }}/>)}
                      </span>
                    )}
                  </li>
                )
              })}
            </ol>
            <ol aria-hidden="true" className="flex pt-2 text-[12px] text-muted-ink">
              {periods.map((period, index) => (
                <li key={period.period} className="relative h-4 flex-1" style={{ minWidth: slot }}>
                  {tickLabel(period, index, bucket) && <span className="absolute left-1/2 -translate-x-1/2 whitespace-nowrap">{tickLabel(period, index, bucket)}</span>}
                </li>
              ))}
            </ol>
          </div>
        </div>
      </div>
      {/* Reads the period the arrow keys moved to (WCAG 4.1.3). */}
      <p role="status" className="sr-only">{focused != null && periods[focused] ? barLabel(periods[focused], levels) : ''}</p>
    </div>
  )
}

export default QualityChart
