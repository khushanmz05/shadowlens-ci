import { verdictLine, type Verdict } from '@/components/ReviewPanel'

// Every verdict given on a transcript, newest first, with its note (issue #67).
// The API leaves notes out for users who may not read conversation text.
export function VerdictHistory({ verdict, history }: { verdict: Verdict | null | undefined; history: Verdict[] | undefined }) {
  const items = history?.length ? history : verdict ? [verdict] : []
  return (
    <section aria-labelledby="history-title" data-history className="grid gap-3 rounded-[10px] border border-hairline bg-surface p-4">
      <h2 id="history-title" className="text-base font-bold text-ink">Verdict history</h2>
      {items.length === 0
        ? <p className="text-sm text-muted-ink">No verdict yet.</p>
        : (
          <ol className="grid gap-3">
            {items.map((item, index) => (
              <li key={`${item.decided_at}-${item.verdict}`} className="grid gap-1 border-t border-hairline pt-3 first:border-t-0 first:pt-0">
                <p className="text-sm font-bold text-ink">{verdictLine(item)}{index === 0 && <span className="font-normal text-muted-ink"> · current</span>}</p>
                {item.note && <p className="text-sm whitespace-pre-wrap text-muted-ink break-words">{item.note}</p>}
              </li>
            ))}
          </ol>
        )}
    </section>
  )
}

export default VerdictHistory
