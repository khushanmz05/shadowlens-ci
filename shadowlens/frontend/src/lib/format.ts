import type { MetricValue } from '@/lib/types'

export const formatDay = (value?: string | null) => value ? new Date(value).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : 'unknown date'
export const numericMetric = (value?: MetricValue | null) => typeof value === 'object' ? value?.value : value
export const unknownMetric = (value?: MetricValue | null) => numericMetric(value) == null ? 'Unavailable' : numericMetric(value)!.toLocaleString()
export const formatBytes = (size: number) => size >= 1024 * 1024 ? `${+(size / (1024 * 1024)).toFixed(1)} MB` : size >= 1024 ? `${Math.round(size / 1024)} KB` : `${size} bytes`
