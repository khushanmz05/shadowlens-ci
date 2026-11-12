import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { AlertTriangle, Building2, Check, Copy, Link2, Plus, Trash2, UserMinus, Users } from 'lucide-react'
import { useAuth } from '../auth'

// Organisation management (issue #55): details, members and roles of the
// active organisation, plus creating a new one. The backend enforces every
// rule (admin only, last admin); this page only hides what cannot be done.

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

type Role = 'admin' | 'manager'
type OrganisationDetails = {
  id: number; name: string; created_at: string; member_count: number; transcript_count: number
  role: Role; permissions: { manage_organisation: boolean }
}
type Member = { user_id: number; email: string; display_name: string | null; role: Role }
type Invitation = { id: number; role: Role; email: string | null; single_use: boolean; use_count: number; created_by_name: string | null; created_at: string; expires_at: string }
const formatDate = (value: string) => new Date(value).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })

/** Admin panel: create invitation links, copy the new one, revoke pending ones (issue #57). */
function Invitations({ organisationId, organisationName }: { organisationId: number; organisationName: string }) {
  const [pending, setPending] = useState<Invitation[]>([])
  const [role, setRole] = useState<Role>('manager')
  const [email, setEmail] = useState('')
  const [days, setDays] = useState(7)
  const [singleUse, setSingleUse] = useState(true)
  const [link, setLink] = useState('')
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(() => {
    request<Invitation[]>(`/organisations/${organisationId}/invitations`).then(setPending).catch(err => setError(err.message))
  }, [organisationId])
  useEffect(() => { load() }, [load])

  async function create(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setCopied(false)
    try {
      const created = await request<Invitation & { token: string }>(`/organisations/${organisationId}/invitations`, {
        method: 'POST',
        body: JSON.stringify({ role, email: email.trim() || null, expires_in_days: days, single_use: singleUse }),
      })
      // The token goes in the fragment so it never reaches server logs.
      setLink(`${window.location.origin}/invite#${created.token}`)
      setEmail('')
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create the invitation')
    } finally {
      setBusy(false)
    }
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(link)
      setCopied(true)
    } catch {
      setError('Copy failed. Select the link and copy it manually.')
    }
  }

  async function revoke(invitation: Invitation) {
    if (!window.confirm(`Revoke this invitation${invitation.email ? ` for ${invitation.email}` : ''}? The link will stop working.`)) return
    try {
      await request(`/organisations/${organisationId}/invitations/${invitation.id}`, { method: 'DELETE' })
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not revoke the invitation')
    }
  }

  return <div className="panel"><div className="panel-heading"><h3><Link2 size={14}/> Invitations</h3><span className="muted">Invite people to {organisationName}</span></div>
    <form className="invite-form" onSubmit={create}>
      <label><span>Role</span><select value={role} onChange={e => setRole(e.target.value as Role)}><option value="manager">Manager</option><option value="admin">Admin</option></select></label>
      <label className="invite-email"><span>Email (optional)</span><input type="email" value={email} placeholder="Anyone with the link" onChange={e => setEmail(e.target.value)}/></label>
      <label><span>Expires in</span><select value={days} onChange={e => setDays(Number(e.target.value))}><option value={1}>1 day</option><option value={7}>7 days</option><option value={14}>14 days</option><option value={30}>30 days</option></select></label>
      <label className="invite-check"><input type="checkbox" checked={singleUse} onChange={e => setSingleUse(e.target.checked)}/><span>Single use</span></label>
      <button className="upload-button" disabled={busy}><Plus size={14}/>{busy ? 'Creating…' : 'Create link'}</button>
    </form>
    {error && <div className="form-error org-message"><AlertTriangle size={13}/> {error}</div>}
    {link && <div className="invite-link"><p>Copy this link now and send it to the person you are inviting. For security it is not shown again.</p><div><input readOnly value={link} onFocus={e => e.target.select()} aria-label="Invitation link"/><button type="button" className="upload-button" onClick={copy}>{copied ? <><Check size={14}/>Copied</> : <><Copy size={14}/>Copy</>}</button></div></div>}
    <div className="member-list invite-list">{pending.length === 0 ? <p className="org-hint">No pending invitations.</p> : pending.map(invitation => <div className="member-row" key={invitation.id}>
      <span className={`pill ${invitation.role === 'admin' ? 'role-admin' : 'role-manager'}`}>{invitation.role}</span>
      <div className="member-meta"><strong>{invitation.email ?? 'Anyone with the link'}</strong><small>{invitation.single_use ? 'Single use' : `Reusable · used ${invitation.use_count} time${invitation.use_count === 1 ? '' : 's'}`} · expires {formatDate(invitation.expires_at)}{invitation.created_by_name ? ` · by ${invitation.created_by_name}` : ''}</small></div>
      <button type="button" className="member-remove" onClick={() => revoke(invitation)} aria-label="Revoke invitation" title="Revoke invitation"><Trash2 size={15}/></button>
    </div>)}</div>
  </div>
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...init,
    headers: init?.body ? { 'Content-Type': 'application/json', ...init.headers } : init?.headers,
  })
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    const detail = payload?.detail
    throw new Error(typeof detail === 'string' ? detail : `Request failed (${response.status})`)
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

export function OrganisationPage() {
  const { user, activeOrganisation, refreshUser } = useAuth()
  const navigate = useNavigate()
  const organisationId = activeOrganisation?.organisation_id
  const [details, setDetails] = useState<OrganisationDetails | null>(null)
  const [members, setMembers] = useState<Member[]>([])
  const [name, setName] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    if (organisationId == null) return
    try {
      const [org, list] = await Promise.all([
        request<OrganisationDetails>(`/organisations/${organisationId}`),
        request<Member[]>(`/organisations/${organisationId}/members`),
      ])
      setDetails(org)
      setName(org.name)
      setMembers(list)
      setError('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not load the organisation')
    }
  }, [organisationId])

  useEffect(() => { load() }, [load])

  async function run(action: () => Promise<unknown>, success: string) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await action()
      setNotice(success)
      // Our own role or membership may have changed.
      const me = await refreshUser()
      if (me?.memberships.some(m => m.organisation_id === organisationId)) await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Request failed')
    } finally {
      setBusy(false)
    }
  }

  if (!activeOrganisation) {
    return <section className="page"><div className="empty-state"><Building2 size={28}/><strong>You are not in any organisation yet</strong><p>Create one to start uploading transcripts, or ask an organisation admin to add you.</p><button type="button" className="upload-button org-empty-action" onClick={() => navigate('/organisations/new')}><Plus size={15}/>New organisation</button></div></section>
  }
  if (!details) {
    return <section className="page">{error ? <div className="empty-state"><AlertTriangle size={26}/><strong>{error}</strong></div> : <div className="loading">Loading organisation…</div>}</section>
  }

  const isAdmin = details.permissions.manage_organisation
  const adminCount = members.filter(m => m.role === 'admin').length

  function rename(event: React.FormEvent) {
    event.preventDefault()
    run(() => request(`/organisations/${details!.id}`, { method: 'PATCH', body: JSON.stringify({ name }) }), 'Organisation renamed.')
  }

  function changeRole(member: Member, role: Role) {
    if (member.user_id === user.id && role === 'manager' && !window.confirm('Step down to manager? You will no longer be able to manage this organisation or read conversation text.')) return
    run(() => request(`/organisations/${details!.id}/members/${member.user_id}`, { method: 'PUT', body: JSON.stringify({ role }) }), `${member.display_name || member.email} is now ${role}.`)
  }

  function removeMember(member: Member) {
    const self = member.user_id === user.id
    const question = self
      ? `Leave ${details!.name}? You will lose access to its transcripts and findings.`
      : `Remove ${member.display_name || member.email} from ${details!.name}? Transcripts they uploaded stay with the organisation.`
    if (!window.confirm(question)) return
    run(() => request(`/organisations/${details!.id}/members/${member.user_id}`, { method: 'DELETE' }), self ? `You left ${details!.name}.` : 'Member removed.')
  }

  async function deleteOrganisation() {
    const count = details!.transcript_count
    const typed = window.prompt(
      `Deleting "${details!.name}" permanently deletes ${count} transcript${count === 1 ? '' : 's'} with all their findings, and removes every member. This cannot be undone.\n\nType the organisation name to confirm:`,
    )
    if (typed == null) return
    if (typed.trim() !== details!.name) { setError('The name did not match, so nothing was deleted.'); return }
    setBusy(true)
    setError('')
    try {
      const result = await request<{ deleted_transcripts: number }>(`/organisations/${details!.id}`, { method: 'DELETE' })
      await refreshUser()
      window.alert(`"${details!.name}" was deleted, along with ${result.deleted_transcripts} transcript${result.deleted_transcripts === 1 ? '' : 's'}.`)
      navigate('/')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed')
      setBusy(false)
    }
  }

  return <section className="page org-page">
    <div className="section-heading intro"><div><span className="eyebrow">ORGANISATION</span><h2>{details.name}</h2><p>You are <strong>{details.role}</strong> · {details.member_count} member{details.member_count === 1 ? '' : 's'} · {details.transcript_count} transcript{details.transcript_count === 1 ? '' : 's'}</p></div></div>
    {error && <div className="form-error org-message"><AlertTriangle size={13}/> {error}</div>}
    {notice && !error && <div className="org-notice">{notice}</div>}

    {isAdmin && <div className="panel"><div className="panel-heading"><h3>Name</h3></div><form className="org-rename" onSubmit={rename}><input value={name} maxLength={100} onChange={e => setName(e.target.value)} aria-label="Organisation name"/><button className="upload-button" disabled={busy || !name.trim() || name.trim() === details.name}>Save</button></form></div>}

    <div className="panel"><div className="panel-heading"><h3><Users size={14}/> Members</h3><span className="muted">{isAdmin ? 'Admins can change roles and remove members' : 'Only admins can change members'}</span></div>
      <div className="member-list">{members.map(member => {
        const lastAdmin = member.role === 'admin' && adminCount === 1
        return <div className="member-row" key={member.user_id}>
          <span className="user-avatar" aria-hidden="true">{(member.display_name || member.email).slice(0, 1).toUpperCase()}</span>
          <div className="member-meta"><strong>{member.display_name || member.email}{member.user_id === user.id && <em> (you)</em>}</strong><small>{member.email}</small></div>
          {isAdmin ? <select value={member.role} disabled={busy || lastAdmin} title={lastAdmin ? 'An organisation must keep at least one admin' : undefined} onChange={e => changeRole(member, e.target.value as Role)} aria-label={`Role of ${member.email}`}><option value="admin">Admin</option><option value="manager">Manager</option></select> : <span className={`pill ${member.role === 'admin' ? 'role-admin' : 'role-manager'}`}>{member.role}</span>}
          {isAdmin && <button type="button" className="member-remove" disabled={busy || lastAdmin} title={lastAdmin ? 'An organisation must keep at least one admin' : member.user_id === user.id ? 'Leave organisation' : 'Remove member'} aria-label={`Remove ${member.email}`} onClick={() => removeMember(member)}><UserMinus size={15}/></button>}
        </div>
      })}</div>
      <p className="org-hint">An organisation always keeps at least one admin.</p>
    </div>

    {isAdmin && <Invitations organisationId={details.id} organisationName={details.name}/>}

    {isAdmin && <div className="panel danger-zone"><div className="panel-heading"><h3>Delete organisation</h3></div><p>Permanently deletes <strong>{details.transcript_count} transcript{details.transcript_count === 1 ? '' : 's'}</strong> with their conversation text, findings and metrics, and removes all {details.member_count} member{details.member_count === 1 ? '' : 's'}. User accounts themselves are kept. This cannot be undone.</p><button type="button" className="danger-button" onClick={deleteOrganisation} disabled={busy}><Trash2 size={15}/>Delete organisation</button></div>}
  </section>
}

export function NewOrganisationPage() {
  const { refreshUser, setActiveOrganisation } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const created = await request<{ id: number }>('/organisations', { method: 'POST', body: JSON.stringify({ name }) })
      await refreshUser()
      setActiveOrganisation(created.id)
      navigate('/organisation')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create the organisation')
      setBusy(false)
    }
  }

  return <section className="page upload-page"><div className="upload-wrap"><span className="eyebrow">NEW ORGANISATION</span><h2>Create an organisation</h2><p>An organisation is a separate workspace with its own members and transcripts. You become its admin.</p><form onSubmit={submit} className="org-create"><label className="auth-field"><span>Name</span><input value={name} maxLength={100} required autoFocus onChange={e => setName(e.target.value)} placeholder="e.g. Acme Legal"/></label>{error && <div className="form-error">{error}</div>}<button className="primary-button" disabled={busy || !name.trim()}><Plus size={15}/>{busy ? 'Creating…' : 'Create organisation'}</button></form></div></section>
}
