import { useLayoutEffect, useRef, useState } from 'react'
import { QUALITY_LABELS, barLabel, barSegments, formatScore, tickLabel, type Bucket, type TrendPeriod } from '@/lib/trends'
import { cn } from '@/lib/utils'

// Usage quality per period as stacked bars (issue #67). Quality is an ordered
// scale, so it uses one slate-blue hue from light (poor) to dark (excellent);
// red, amber and green stay reserved for severity. Bars stack poor at the
// baseline up to excellent, with "no classification" hatched on top.
// Keyboard and screen readers: each period is a list item with its full
// description; the list is one Tab stop (roving tabindex) and arrow keys, Home
// and End move between periods. The period table carries the same numbers.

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
const HEAD = 22 // room above the tallest bar for its average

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
      className="pointer-events-none absolute top-2 z-10 w-56 -translate-x-1/2 rounded-[8px] border border-hairline bg-surface p-3 text-[13px] shadow-[0_6px_20px_-8px_color-mix(in_srgb,var(--color-ink)_35%,transparent)]"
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
  // The bar that holds keyboard focus; `current` is the one that takes Tab (roving tabindex).
  const [focused, setFocused] = useState<number | null>(null)
  const [current, setCurrent] = useState(periods.length - 1)
  const [tipLeft, setTipLeft] = useState(0)
  const [overflowing, setOverflowing] = useState(false)
  const active = hovered ?? focused
  const top = axisTop(Math.max(0, ...periods.map(p => p.total_transcripts)))
  const ticks = [top, top / 2, 0].filter((tick, i, all) => Number.isInteger(tick) && all.indexOf(tick) === i)
  const slot = SLOT[bucket]
  const y = (tick: number) => HEAD + PLOT_HEIGHT - (tick / top) * PLOT_HEIGHT
  const showAverages = bucket !== 'day'
  const tabStop = Math.min(current, periods.length - 1)

  // Keep the newest period in view on load and after the bucket changes, and
  // say so when earlier periods are scrolled out of view.
  useLayoutEffect(() => {
    const el = scroller.current
    if (!el) return
    el.scrollLeft = el.scrollWidth
    const measure = () => setOverflowing(el.scrollWidth > el.clientWidth + 1)
    measure()
    const observer = new ResizeObserver(measure)
    observer.observe(el)
    return () => observer.disconnect()
  }, [periods])

  // Place the tooltip over the active bar, measured against the wrapper so the
  // scroller's overflow does not clip it. Nothing scrolls here: keyboard focus
  // scrolls the bar into view natively, and hovering must never move the page.
  useLayoutEffect(() => {
    if (active == null || !wrapper.current || !scroller.current) return
    const bar = scroller.current.querySelector<HTMLElement>(`[data-index="${active}"]`)
    if (!bar) return
    const box = wrapper.current.getBoundingClientRect()
    const rect = bar.getBoundingClientRect()
    const half = 112 // half the tooltip width, so it stays inside the wrapper
    setTipLeft(Math.min(Math.max(rect.left - box.left + rect.width / 2, half), box.width - half))
  }, [active])

  function onKeyDown(event: React.KeyboardEvent, index: number) {
    const last = periods.length - 1
    const next = event.key === 'ArrowLeft' ? Math.max(0, index - 1)
      : event.key === 'ArrowRight' ? Math.min(last, index + 1)
      : event.key === 'Home' ? 0
      : event.key === 'End' ? last
      : null
    if (next == null) return
    event.preventDefault()
    setCurrent(next)
    scroller.current?.querySelector<HTMLElement>(`[data-index="${next}"]`)?.focus()
  }

  return (
    <div ref={wrapper} className="relative">
      {active != null && periods[active] && <Tooltip period={periods[active]} levels={levels} left={tipLeft}/>}
      {/* Names the y axis: bar height counts transcripts (the numbers above the bars are scores, explained below). */}
      <p aria-hidden="true" className="mb-1 text-[12px] text-muted-ink">Transcripts</p>
      <div className="flex">
        {/* Y axis: transcript counts */}
        <div aria-hidden="true" className="relative mr-2 w-7 shrink-0 text-right text-[12px] text-muted-ink tabular-nums" style={{ height: HEAD + PLOT_HEIGHT }}>
          {ticks.map(tick => <span key={tick} className="absolute right-0 -translate-y-1/2" style={{ top: y(tick) }}>{tick}</span>)}
        </div>
        <div ref={scroller} className="min-w-0 flex-1 overflow-x-auto pb-1">
          <div className="relative" style={{ minWidth: Math.max(periods.length * slot, 0) }}>
            {/* Recessive gridlines */}
            <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-0" style={{ height: HEAD + PLOT_HEIGHT }}>
              {ticks.map(tick => <span key={tick} className={cn('absolute inset-x-0 border-t', tick === 0 ? 'border-muted-ink/50' : 'border-hairline')} style={{ top: y(tick) }}/>)}
            </div>
            {/* One list item per period: screen readers can browse them, and the
                keyboard reaches them with one Tab stop and the arrow keys. */}
            <ol aria-label="Usage quality by period" className="relative flex" style={{ height: HEAD + PLOT_HEIGHT }}>
              {periods.map((period, index) => {
                const height = (period.total_transcripts / top) * PLOT_HEIGHT
                return (
                  <li
                    key={period.period}
                    data-index={index}
                    tabIndex={index === tabStop ? 0 : -1}
                    onKeyDown={event => onKeyDown(event, index)}
                    onFocus={event => { setCurrent(index); if (event.currentTarget.matches(':focus-visible')) setFocused(index) }}
                    onBlur={() => setFocused(null)}
                    onMouseEnter={() => setHovered(index)}
                    onMouseLeave={() => setHovered(null)}
                    className={cn(
                      'flex h-full flex-1 flex-col items-center justify-end rounded-[4px] outline-none',
                      'focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-focus focus-visible:outline-solid',
                      hovered === index && 'outline-1 -outline-offset-1 outline-muted-ink/40 outline-solid',
                    )}
                    style={{ minWidth: slot }}
                  >
                    <span className="sr-only">{barLabel(period, levels)}</span>
                    {/* The average score leads each bar: the answer to "is quality improving?" */}
                    {showAverages && period.average_score != null && (
                      <span aria-hidden="true" className="mb-1 text-[12px] leading-none font-bold text-ink tabular-nums">{period.average_score.toFixed(2)}</span>
                    )}
                    {period.total_transcripts > 0 && (
                      <span aria-hidden="true" className="flex flex-col-reverse gap-[2px] overflow-hidden rounded-t-[4px]" style={{ height, width: Math.max(6, Math.round(slot * 0.6)), maxWidth: '60%' }}>
                        {barSegments(period, levels).map(s => <span key={s.level} className={cn('min-h-[2px] w-full', SWATCH[s.level])} style={{ flexGrow: s.count, flexBasis: 0 }}/>)}
                      </span>
                    )}
                  </li>
                )
              })}
            </ol>
            <ol aria-hidden="true" className="flex pt-2 text-[12px] text-muted-ink">
              {periods.map((period, index) => {
                const label = tickLabel(period, index, bucket)
                // First and last labels align to the plot's edges so neither is clipped.
                const place = index === 0 ? 'left-0' : index === periods.length - 1 ? 'right-0' : 'left-1/2 -translate-x-1/2'
                return (
                  <li key={period.period} className="relative h-4 flex-1" style={{ minWidth: slot }}>
                    {label && <span className={cn('absolute whitespace-nowrap', place)}>{label}</span>}
                  </li>
                )
              })}
            </ol>
          </div>
        </div>
      </div>
      <p className="mt-2 text-[13px] text-muted-ink">
        Bar height: transcripts in the period. {showAverages && 'Above each bar: the average quality score out of 5. '}
        {overflowing && 'Scroll the chart sideways for earlier periods. '}
        Tab to the chart and use the arrow keys to move between periods.
      </p>
    </div>
  )
}

export default QualityChart
