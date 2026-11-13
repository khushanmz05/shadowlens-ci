import { useState } from 'react'
import { CircleCheck, ShieldAlert } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { sendJson } from '@/lib/api'
import type { TranscriptDetail } from '@/lib/types'
import { VERDICT_LABELS, type VerdictValue } from '@/components/ReviewPanel'

// An admin's verdict (issues #69, #67): confirm an incident or mark a false
// alarm, with an optional note. A failed save keeps the note and says why.

const MAX_NOTE = 1000

type Props = { transcriptId: string | number; current?: VerdictValue | null; purged?: boolean; onSaved: (detail: TranscriptDetail) => void }

export function VerdictControls({ transcriptId, current, purged, onSaved }: Props) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState<'confirmed' | 'false_alarm' | null>(null)
  const [error, setError] = useState('')

  async function decide(verdict: 'confirmed' | 'false_alarm') {
    setBusy(verdict)
    setError('')
    try {
      const detail = await sendJson<TranscriptDetail>(`/transcripts/${transcriptId}/verdict`, {
        method: 'PUT',
        body: JSON.stringify({ verdict, note: note.trim() || null }),
      })
      setNote('')
      toast.success('Verdict saved')
      onSaved(detail)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The verdict could not be saved. Try again.')
    } finally {
      setBusy(null)
    }
  }

  return (
    <section aria-labelledby="verdict-title" data-verdict-controls className="grid gap-3 rounded-[10px] border border-hairline bg-surface p-4">
      <div>
        <h2 id="verdict-title" className="text-base font-bold text-ink">{current ? 'Change verdict' : 'Your verdict'}</h2>
        <p className="text-sm text-muted-ink">
          {current ? `Currently ${VERDICT_LABELS[current].toLowerCase()}. ` : ''}Recorded with your name; earlier verdicts stay in the history.
        </p>
        {purged && <p className="mt-1.5 text-sm text-muted-ink">The conversation was removed, so this verdict rests on the findings only.</p>}
      </div>
      <label className="grid gap-1.5 text-sm text-ink">
        <span className="flex justify-between gap-2"><span>Note (optional)</span><span className="text-muted-ink tabular-nums" aria-hidden="true">{note.length} / {MAX_NOTE}</span></span>
        <textarea
          value={note}
          maxLength={MAX_NOTE}
          rows={3}
          onChange={event => setNote(event.target.value)}
          placeholder="Why you decided this, for whoever reads it next"
          className="min-h-20 w-full rounded-lg border border-input bg-surface px-3 py-2 text-[15px] text-ink placeholder:text-muted-ink focus-visible:border-ring focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
        />
      </label>
      <div className="flex flex-wrap gap-2">
        <Button variant="destructive" disabled={busy != null} onClick={() => decide('confirmed')}>
          <ShieldAlert aria-hidden="true"/>{busy === 'confirmed' ? 'Saving…' : 'Confirm incident'}
        </Button>
        <Button variant="secondary" disabled={busy != null} onClick={() => decide('false_alarm')}>
          <CircleCheck aria-hidden="true"/>{busy === 'false_alarm' ? 'Saving…' : 'Mark as false alarm'}
        </Button>
      </div>
      {error && <p role="alert" className="rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">{error}</p>}
    </section>
  )
}

export default VerdictControls
