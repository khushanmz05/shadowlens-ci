import { useEffect, useState } from 'react'
import { toast } from 'sonner'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { sendJson } from '@/lib/api'
import { errorText } from '@/lib/organisation'
import { GRANTABLE_TEXT, changeLine, type PermissionChange } from '@/lib/permissions'

// One manager's permissions (issue #59), opened under their row in Members.
// Each switch applies at once and is recorded; letting a manager read
// conversations asks first (legal note R3).

type Detail = { role: string; permissions: Record<string, boolean>; grantable: string[]; defaults: string[]; history: PermissionChange[] }

type Props = { organisationId: number; memberId: number; name: string; onChanged: () => Promise<void> }

export function MemberPermissions({ organisationId, memberId, name, onChanged }: Props) {
  const [detail, setDetail] = useState<Detail | null>(null)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState<string | null>(null)
  const [confirmRead, setConfirmRead] = useState(false)
  const [attempt, setAttempt] = useState(0)
  const url = `/organisations/${organisationId}/members/${memberId}/permissions`

  useEffect(() => {
    let cancelled = false
    sendJson<Detail>(url).then(
      body => { if (!cancelled) setDetail(body) },
      err => { if (!cancelled) setError(errorText(err, 'The permissions could not be loaded')) },
    )
    return () => { cancelled = true }
  }, [url, attempt])

  async function apply(permission: string, granted: boolean) {
    setSaving(permission); setError('')
    try {
      const body = await sendJson<Detail>(url, { method: 'PUT', body: JSON.stringify({ permission, granted }) })
      setDetail(body)
      toast(`${GRANTABLE_TEXT[permission].label} switched ${granted ? 'on' : 'off'} for ${name}`)
      await onChanged()
    } catch (err) {
      setError(errorText(err, 'The permission could not be changed'))
    } finally {
      setSaving(null)
    }
  }

  function toggle(permission: string, granted: boolean) {
    if (saving) return
    if (permission === 'read_content' && granted) { setConfirmRead(true); return }
    void apply(permission, granted)
  }

  return (
    <div className="col-span-full grid gap-3 rounded-[10px] bg-ground/60 p-3 sm:p-4">
      {error && (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">
          {error}
          {!detail && <Button type="button" variant="secondary" size="sm" onClick={() => { setError(''); setAttempt(n => n + 1) }}>Try again</Button>}
        </div>
      )}
      {!detail
        ? !error && <p className="text-sm text-muted-ink">Loading…</p>
        : (
          <>
            <fieldset className="grid gap-2.5 sm:grid-cols-2" aria-busy={saving != null}>
              <legend className="mb-2 text-sm font-bold text-ink">What {name} can do</legend>
              {detail.grantable.map(permission => {
                const text = GRANTABLE_TEXT[permission]
                const on = detail.permissions[permission]
                return (
                  <label key={permission} className="flex items-start gap-2 text-[15px] text-ink">
                    <input type="checkbox" checked={on} aria-disabled={saving != null} onChange={event => toggle(permission, event.target.checked)} className="mt-1 size-4 shrink-0 accent-shell"/>
                    <span>
                      <span className="font-bold">{text.label}</span>
                      {detail.defaults.includes(permission) && <span className="text-muted-ink"> (default)</span>}
                      <span className="block text-sm text-pretty text-muted-ink">{text.hint}</span>
                    </span>
                  </label>
                )
              })}
            </fieldset>
            <p className="text-sm text-muted-ink">Managing members, settings and the organisation stays with admins.</p>
            {detail.history.length > 0 && (
              <div className="grid gap-1 border-t border-hairline pt-2">
                <h3 className="text-sm font-bold text-ink">Changes</h3>
                <ul aria-label={`Permission changes for ${name}`} className="grid gap-0.5">
                  {detail.history.map(change => <li key={change.id} className="text-sm text-muted-ink tabular-nums">{changeLine(change)}</li>)}
                </ul>
              </div>
            )}
          </>
        )}
      <ConfirmDialog
        open={confirmRead}
        onOpenChange={open => { if (!open) setConfirmRead(false) }}
        title={`Let ${name} read conversations?`}
        description={`${name} will see the text of employees' conversations and verdict notes for the transcripts they can see. Every conversation they open is recorded under Conversation access.`}
        confirmLabel="Allow reading conversations"
        onConfirm={async () => { await apply('read_content', true); setConfirmRead(false) }}
      />
    </div>
  )
}

export default MemberPermissions
