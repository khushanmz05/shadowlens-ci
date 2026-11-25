import type { MetricValue } from '@/lib/types'
import { parseServerTime } from './time.ts'

export const formatDay = (value?: string | null) => value ? new Date(value).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : 'unknown date'
export const numericMetric = (value?: MetricValue | null) => typeof value === 'object' ? value?.value : value
export const unknownMetric = (value?: MetricValue | null) => numericMetric(value) == null ? 'Unavailable' : numericMetric(value)!.toLocaleString()
export const formatBytes = (size: number) => size >= 1024 * 1024 ? `${+(size / (1024 * 1024)).toFixed(1)} MB` : size >= 1024 ? `${Math.round(size / 1024)} KB` : `${size} byte${size === 1 ? '' : 's'}`

/** When a transcript arrived: "Today 09:05", "Yesterday 14:03", "9 Nov", or "9 Nov 2025" for another year. */
export function formatReceived(iso: string | null | undefined, now: Date): string {
  const date = parseServerTime(iso)
  if (!date) return 'Unknown'
  const time = date.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', hour12: false })
  const startOf = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime()
  const daysAgo = Math.round((startOf(now) - startOf(date)) / 86_400_000)
  if (daysAgo === 0) return `Today ${time}`
  if (daysAgo === 1) return `Yesterday ${time}`
  const sameYear = date.getFullYear() === now.getFullYear()
  return date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', ...(sameYear ? {} : { year: 'numeric' }) })
}
