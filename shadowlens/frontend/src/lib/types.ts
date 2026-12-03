// Shared API record types (moved from App.tsx).
import type { Level } from '@/components/LevelBadge'
import type { Verdict } from '@/components/ReviewPanel'

export type Transcript = { id: string | number; filename: string; uploaded_at?: string; privacy_leak_flag?: boolean; privacy_leak_prob?: number; illegal_request_category?: string; illegal_request_prob?: number; usage_quality_label?: string; usage_metrics?: Metrics; verdict?: Verdict | null; level?: Level | null; hazard?: string | null; confidence?: number | null; uploaded_by_name?: string | null; team_id?: number | null; team_name?: string | null; classified_chars?: number | null; total_chars?: number | null; classify_calls?: number | null }
export type MetricValue = number | { value?: number | null; unit?: string; definition?: string }
export type Metrics = { transcript_length?: MetricValue | null; human_content_chars?: number | null; ai_content_chars?: number | null; human_share_percent?: number | null; ai_share_percent?: number | null; tool_calls?: number | null; external_tool_calls?: number | null }
export type TranscriptDetail = Transcript & { content?: string | null; parsed_entries?: ParsedEntry[]; raw_result?: unknown; content_purged_at?: string | null; content_expires_at?: string | null; record_expires_at?: string | null; retention_preset?: string; retention_days?: number; retention_source?: 'user' | 'organisation' | 'default'; content_restricted?: boolean; verdict_history?: Verdict[]; permissions?: { read_content: boolean; delete: boolean; review?: boolean; export_reports?: boolean; manage_members?: boolean }; content_views?: import('./permissions.ts').ContentView[] }
export type ParsedEntry = { id?: number; sequence_number?: number; role: string; content: string }
