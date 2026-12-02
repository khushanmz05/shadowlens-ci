// Transcript detail helpers (issue #67, PR 3): speaker names, which form the
// conversation takes, and the retention dates in words. Type-only imports of
// app modules, so Node's test runner loads this file directly.
import type { TranscriptDetail } from '@/lib/types'
import { parseServerTime } from './time.ts'
import { periodLabel } from './retention.ts'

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
  const source = detail.retention_source ? SOURCE[detail.retention_source] : null
  const period = detail.retention_days && source ? ` (${periodLabel(detail.retention_days)}, ${source})` : ''
  if (kept) return `Conversation kept until ${kept}${period}${findings ? ` · findings until ${findings}` : ''}`
  return 'Retention dates unavailable'
}
