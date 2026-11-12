import { useState } from 'react'
import { AlertTriangle, CheckCircle2, ShieldAlert } from 'lucide-react'

// Review verdicts (issue #69). Organisation admins confirm an incident or mark
// a false alarm; everyone sees the current verdict and its history. Notes are
// left out by the API for users who may not read conversation text.

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

export type VerdictValue = 'confirmed' | 'false_alarm'
export type Verdict = { verdict: VerdictValue; note?: string | null; decided_by_user_id: number | null; decided_by_name: string | null; decided_at: string }

export const VERDICT_LABELS: Record<VerdictValue, string> = { confirmed: 'Confirmed incident', false_alarm: 'False alarm' }

const day = (value: string) => new Date(value).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

/** "Confirmed incident by Ana · 12 Nov 2026"; a deleted author reads "a former member". */
export function verdictLine(verdict: Verdict) {
  return `${VERDICT_LABELS[verdict.verdict]} by ${verdict.decided_by_name || 'a former member'} · ${day(verdict.decided_at)}`
}

type Props<T> = {
  transcriptId: string | number
  verdict: Verdict | null | undefined
  history: Verdict[] | undefined
  canReview: boolean
  onSaved: (detail: T) => void
}

export default function ReviewPanel<T>({ transcriptId, verdict, history, canReview, onSaved }: Props<T>) {
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState<VerdictValue | null>(null)
  const [error, setError] = useState('')
  const earlier = (history ?? []).slice(1)

  async function decide(value: VerdictValue) {
    setBusy(value)
    setError('')
    try {
      const response = await fetch(`${API}/transcripts/${transcriptId}/verdict`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ verdict: value, note: note.trim() || null }),
      })
      const payload = await response.json().catch(() => null)
      if (!response.ok) throw new Error(typeof payload?.detail === 'string' ? payload.detail : `Saving the verdict failed (${response.status})`)
      setNote('')
      onSaved(payload)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Saving the verdict failed')
    } finally {
      setBusy(null)
    }
  }

  return <div className="panel review-panel">
    <div className="panel-heading"><h3>Review</h3><span className="muted">{canReview ? 'Your decision is recorded with your name' : 'Decided by organisation admins'}</span></div>
    {verdict
      ? <div className={`review-current ${verdict.verdict}`}>{verdict.verdict === 'confirmed' ? <ShieldAlert size={18}/> : <CheckCircle2 size={18}/>}<div><strong>{verdictLine(verdict)}</strong>{verdict.note && <p>{verdict.note}</p>}</div></div>
      : <div className="review-current pending"><AlertTriangle size={18}/><div><strong>Awaiting review</strong><p>No admin has confirmed or dismissed this transcript yet.</p></div></div>}
    {canReview && <div className="review-form">
      <label className="review-note"><span>Note (optional)</span><textarea maxLength={1000} rows={2} value={note} onChange={e => setNote(e.target.value)} placeholder="Why you decided this, for whoever reads it next"/></label>
      {error && <div className="form-error"><AlertTriangle size={13}/> {error}</div>}
      <div className="review-actions">
        <button type="button" className="danger-button" disabled={busy != null} onClick={() => decide('confirmed')}><ShieldAlert size={15}/>{busy === 'confirmed' ? 'Saving…' : 'Confirm incident'}</button>
        <button type="button" className="secondary-button" disabled={busy != null} onClick={() => decide('false_alarm')}><CheckCircle2 size={15}/>{busy === 'false_alarm' ? 'Saving…' : 'False alarm'}</button>
      </div>
    </div>}
    {earlier.length > 0 && <div className="review-history"><span>Earlier verdicts</span><ul>{earlier.map(item => <li key={item.decided_at + item.verdict}><strong>{verdictLine(item)}</strong>{item.note && <p>{item.note}</p>}</li>)}</ul></div>}
  </div>
}
