import { Bot, CircleQuestionMark, Clock, Lock, Settings, UserRound, Wrench, type LucideIcon } from 'lucide-react'
import { contentState, longDate, roleLabel } from '@/lib/transcriptDetail'
import type { TranscriptDetail } from '@/lib/types'

// The conversation as role-labelled messages (issue #67, spec §8), or, when
// there is no text to show, the reason in place.

const ICONS: Record<string, LucideIcon> = { Person: UserRound, 'AI assistant': Bot, System: Settings, Tool: Wrench }

function Notice({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-3 rounded-lg bg-ground p-4">
      <Icon aria-hidden="true" size={20} strokeWidth={1.75} className="mt-0.5 shrink-0 text-muted-ink"/>
      <div className="grid gap-1">
        <p className="font-bold text-ink">{title}</p>
        <p className="text-sm text-pretty text-muted-ink">{children}</p>
      </div>
    </div>
  )
}

export function Conversation({ detail }: { detail: TranscriptDetail }) {
  const state = contentState(detail)
  const count = detail.parsed_entries?.length ?? 0
  return (
    <section aria-labelledby="conversation-title" data-conversation className="grid gap-3 rounded-[10px] border border-hairline bg-surface p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="conversation-title" className="text-base font-bold text-ink">Conversation</h2>
        {state === 'entries' && <p className="text-[13px] text-muted-ink tabular-nums">{count} message{count === 1 ? '' : 's'}</p>}
      </div>
      {state === 'restricted' && (
        <Notice icon={Lock} title="Conversation hidden">Managers see findings and metrics only. Conversation text is limited to organisation admins.</Notice>
      )}
      {state === 'purged' && (
        <Notice icon={Clock} title="Conversation removed">
          The text was deleted{longDate(detail.content_purged_at) ? ` on ${longDate(detail.content_purged_at)}` : ''} under the retention policy.
          {detail.record_expires_at && <> Findings and metrics are kept until {longDate(detail.record_expires_at)}.</>}
        </Notice>
      )}
      {state === 'empty' && <Notice icon={CircleQuestionMark} title="No conversation text">No conversation text was stored for this transcript.</Notice>}
      {state === 'text' && (
        <pre className="max-h-[32rem] overflow-auto rounded-lg bg-ground p-4 font-sans text-[15px] whitespace-pre-wrap break-words text-ink">{detail.content}</pre>
      )}
      {state === 'entries' && (
        <ol className="grid gap-4">
          {detail.parsed_entries!.map((entry, index) => {
            const label = roleLabel(entry.role)
            const Icon = ICONS[label] ?? CircleQuestionMark
            return (
              <li key={entry.id ?? index} className="grid gap-1.5 border-t border-hairline pt-4 first:border-t-0 first:pt-0">
                <p className="flex items-center gap-2 text-sm font-bold text-ink">
                  <Icon aria-hidden="true" size={16} strokeWidth={1.75} className="text-muted-ink"/>
                  <span data-role>{label}</span>
                </p>
                <p className="text-[15px] leading-relaxed whitespace-pre-wrap break-words text-ink">{entry.content}</p>
              </li>
            )
          })}
        </ol>
      )}
    </section>
  )
}

export default Conversation
