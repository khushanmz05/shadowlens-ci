// Transcript detail helpers (issue #67, PR 3): speaker names, which form the
// conversation takes, and the retention dates in words. Type-only imports of
// app modules, so Node's test runner loads this file directly.
import type { TranscriptDetail } from '@/lib/types'
import { parseServerTime } from './time.ts'
import { periodLabel, teamSource } from './retention.ts'

const ROLES: Record<string, string> = {
  user: 'Person', human: 'Person',
  assistant: 'AI assistant', ai: 'AI assistant',
  system: 'System',
  tool: 'Tool',
}

export function roleLabel(role: string): string {
  return ROLES[role.trim().toLowerCase()] ?? 'Unknown speaker'
}

export type ContentState = 'restricted' | 'purged' | 'entries' | 'text' | 'empty'

/** What the conversation section shows: managers never see text; purged text is gone. */
export function contentState(detail: TranscriptDetail): ContentState {
  if (detail.content_restricted) return 'restricted'
  if (detail.content_purged_at) return 'purged'
  if (detail.parsed_entries?.length) return 'entries'
  if (detail.content?.trim()) return 'text'
  return 'empty'
}

/** "12 Dec 2026", or null when the timestamp is missing. */
export function longDate(iso: string | null | undefined): string | null {
  const date = parseServerTime(iso)
  return date ? date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' }) : null
}

const SOURCE = { organisation: 'organisation policy', default: 'system default', user: 'personal setting' } as const

export function retentionLine(detail: TranscriptDetail): string {
  const findings = longDate(detail.record_expires_at)
  const removed = longDate(detail.content_purged_at)
  if (removed) return `Conversation removed on ${removed} under the retention policy${findings ? ` · findings kept until ${findings}` : ''}`
  const kept = longDate(detail.content_expires_at)
  const source = detail.retention_source === 'team'
    ? (detail.team_name ? teamSource(detail.team_name) : 'team setting')
    : detail.retention_source ? SOURCE[detail.retention_source] : null
  const period = detail.retention_days && source ? ` (${periodLabel(detail.retention_days)}, ${source})` : ''
  if (kept) return `Conversation kept until ${kept}${period}${findings ? ` · findings until ${findings}` : ''}`
  return 'Retention dates unavailable'
}

type Coverage = { classified_chars?: number | null; total_chars?: number | null; classify_calls?: number | null }

const chars = (n: number) => n.toLocaleString('en-GB')

/** Whether the classifiers saw only the start of the transcript (#53). */
export function isPartial(item: Coverage): boolean {
  return item.classified_chars != null && item.total_chars != null && item.classified_chars < item.total_chars
}

/** The "Analysed" fact (characters): all of them, the first part, or unavailable. */
export function analysedText(item: Coverage): string {
  if (item.classified_chars == null || item.total_chars == null) return 'Unavailable'
  if (isPartial(item)) return `First ${chars(item.classified_chars)} of ${chars(item.total_chars)}`
  const parts = item.classify_calls && item.classify_calls > 1 ? ` (${item.classify_calls} parts)` : ''
  return `All ${chars(item.total_chars)}${parts}`
}

/** The notice when only the start was read, else ''. */
export function partialNotice(item: Coverage): string {
  if (!isPartial(item)) return ''
  return `The classifier read the first ${chars(item.classified_chars!)} of ${chars(item.total_chars!)} characters; a finding later in the conversation would not show here.`
}

/** The words shown instead of a confidence: a cleared transcript has no hazard to be confident about (#97). */
export function missingConfidenceText(level: TranscriptDetail['level']): string {
  return level === 'cleared' ? 'No problems found' : 'Confidence unavailable'
}

/** "version 2026-12-v1", or '' when the version is unknown (#92). */
export function classifierLabel(item: { classifier_version_name?: string | null }): string {
  return item.classifier_version_name ? `version ${item.classifier_version_name}` : ''
}
