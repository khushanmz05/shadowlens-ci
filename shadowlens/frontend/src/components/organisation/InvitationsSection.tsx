import { useCallback, useEffect, useState } from 'react'
import { Check, Copy, Link2 } from 'lucide-react'
import { toast } from 'sonner'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { sendJson } from '@/lib/api'
import { ROLE_LABELS, invitationLine, inviteLink, type Invitation, type Role, errorText } from '@/lib/organisation'
import RoleSelect from './RoleSelect'
import { Section, SectionError } from './Section'

// Invitation links (issues #57, #67): create one, copy it once, revoke pending ones.

const EXPIRY = [1, 7, 14, 30].map(days => ({ value: String(days), label: `${days} day${days === 1 ? '' : 's'}` }))
const FIELD_LABEL = 'text-sm font-bold text-ink'

export function InvitationsSection({ organisationId, organisationName }: { organisationId: number; organisationName: string }) {
  const [pending, setPending] = useState<Invitation[] | null>(null)
  const [role, setRole] = useState<Role>('manager')
  const [email, setEmail] = useState('')
  const [days, setDays] = useState('7')
  const [singleUse, setSingleUse] = useState(true)
  const [link, setLink] = useState('')
  const [linkEmail, setLinkEmail] = useState<string | null>(null)
  const [loadError, setLoadError] = useState('')
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    sendJson<Invitation[]>(`/organisations/${organisationId}/invitations`).then(
      list => { setPending(list); setLoadError('') },
      err => setLoadError(errorText(err, 'Pending invitations could not be loaded')),
    )
  }, [organisationId])
  useEffect(() => { load() }, [load])

  async function create(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true); setError(''); setCopied(false)
    try {
      const created = await sendJson<Invitation & { token: string }>(`/organisations/${organisationId}/invitations`, {
        method: 'POST',
        body: JSON.stringify({ role, email: email.trim() || null, expires_in_days: Number(days), single_use: singleUse }),
      })
      setLink(inviteLink(window.location.origin, created.token))
      setLinkEmail(created.email)
      setEmail('')
      load()
    } catch (err) {
      setError(errorText(err, 'The invitation could not be created'))
    } finally {
      setBusy(false)
    }
  }

  async function copy() {
    setError('')
    try {
      await navigator.clipboard.writeText(link)
      setCopied(true)
      toast('Invitation link copied')
    } catch {
      setError('Copying failed. Select the link and copy it yourself.')
    }
  }

  async function revoke(invitation: Invitation) {
    await sendJson(`/organisations/${organisationId}/invitations/${invitation.id}`, { method: 'DELETE' })
    toast('Invitation revoked')
    load()
    // The row and its Revoke button are gone: keep keyboard focus in the section.
    setTimeout(() => document.getElementById('invitations-title')?.focus(), 0)
  }

  return (
    <Section page id="invitations-title" title="Invitations" description={`Create a link that lets someone join ${organisationName}. ShadowLens does not send emails: you copy the link and send it yourself.`}>
      <form onSubmit={create} className="grid gap-4 px-4 pt-4 sm:grid-cols-[9rem_minmax(0,1fr)_9rem] sm:items-end">
        <label className="grid gap-1.5" htmlFor="invite-role">
          <span className={FIELD_LABEL}>Role</span>
          <RoleSelect id="invite-role" value={role} onChange={setRole} className="h-9 w-full bg-surface text-[15px]"/>
        </label>
        <label className="grid gap-1.5">
          <span className={FIELD_LABEL}>Only for this email <span className="font-normal text-muted-ink">(optional)</span></span>
          <Input type="email" value={email} onChange={event => setEmail(event.target.value)} placeholder="Leave empty for anyone with the link" className="h-9 text-[15px]"/>
        </label>
        <label className="grid gap-1.5" htmlFor="invite-expiry">
          <span className={FIELD_LABEL}>Expires in</span>
          <Select items={EXPIRY} value={days} onValueChange={next => { if (next) setDays(String(next)) }}>
            <SelectTrigger id="invite-expiry" className="h-9 w-full bg-surface text-[15px]"><SelectValue/></SelectTrigger>
            <SelectContent>{EXPIRY.map(option => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}</SelectContent>
          </Select>
        </label>
        <p className="text-sm text-pretty text-muted-ink sm:col-span-3">Managers see their team&rsquo;s findings; you can change a manager&rsquo;s permissions after they join. Admins can do everything.</p>
        <div className="flex flex-wrap items-center justify-between gap-3 sm:col-span-3">
          <label className="flex items-center gap-2 text-[15px] text-ink">
            <input type="checkbox" checked={singleUse} onChange={event => setSingleUse(event.target.checked)} className="size-4 accent-shell"/>
            Single use: the link stops working once someone joins
          </label>
          <Button type="submit" disabled={busy}><Link2 aria-hidden="true"/>{busy ? 'Creating…' : 'Create link'}</Button>
        </div>
      </form>
      <SectionError message={error}/>
      {link && (
        <div className="mx-4 mt-4 grid gap-2 rounded-lg border border-hairline bg-ground p-3">
          <p className="text-sm text-ink">Copy this link and send it to the person you are inviting. It is shown only once{linkEmail ? <>, and it works only for <strong className="font-bold">{linkEmail}</strong></> : null}.</p>
          <div className="flex flex-wrap gap-2">
            <Input readOnly value={link} onFocus={event => event.target.select()} aria-label="Invitation link" className="h-9 min-w-0 flex-1 bg-surface text-[15px]"/>
            <Button type="button" variant="secondary" onClick={copy}>{copied ? <><Check aria-hidden="true"/>Copied</> : <><Copy aria-hidden="true"/>Copy link</>}</Button>
          </div>
        </div>
      )}
      <div className="mt-5 border-t border-hairline px-4 pt-3">
        <h2 className="text-[15px] font-bold text-ink">Pending invitations</h2>
        <p className="text-sm text-muted-ink">A link cannot be shown again. If one was lost, revoke it and create a new one.</p>
      </div>
      {loadError && (
        <div role="alert" className="mx-4 mt-3 flex flex-wrap items-center justify-between gap-2 rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">
          {loadError}
          <Button type="button" variant="secondary" size="sm" onClick={load}>Try again</Button>
        </div>
      )}
      {pending && pending.length === 0 && <p className="px-4 pt-1 pb-4 text-sm text-muted-ink">No pending invitations.</p>}
      {pending && pending.length > 0 && (
        <ul aria-label="Pending invitations" className="divide-y divide-hairline">
          {pending.map(invitation => {
            const who = invitation.email ?? 'Anyone with the link'
            return (
              <li key={invitation.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-3">
                <div className="min-w-0">
                  <p className="truncate text-ink"><span className="font-bold">{who}</span> · {ROLE_LABELS[invitation.role]}</p>
                  <p className="text-sm text-muted-ink">{invitationLine(invitation)}</p>
                </div>
                <ConfirmDialog
                  title="Revoke this invitation?"
                  description={`The link${invitation.email ? ` for ${invitation.email}` : ''} stops working. People who already joined stay members.`}
                  confirmLabel="Revoke invitation"
                  destructive
                  onConfirm={() => revoke(invitation)}
                  trigger={<Button variant="secondary" aria-label={`Revoke the invitation for ${who}`}>Revoke</Button>}
                />
              </li>
            )
          })}
        </ul>
      )}
      {!pending && !loadError && <p className="px-4 pt-1 pb-4 text-sm text-muted-ink">Loading…</p>}
      {loadError && <div className="pb-4"/>}
    </Section>
  )
}

export default InvitationsSection
