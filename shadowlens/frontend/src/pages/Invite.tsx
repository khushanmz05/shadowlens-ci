import { useEffect, useState } from 'react'
import { AlertTriangle, LogIn, UserPlus } from 'lucide-react'
import { rememberOrganisation, type User } from '../auth'

// Accepting an invitation link (issue #57). This page works signed out, so it
// sits outside <AuthGate>. The token is read from the URL fragment
// (/invite#<token>), which browsers never send to the server, and is passed to
// the API in request bodies only.

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

type Preview = { organisation_id: number; organisation_name: string; role: 'admin' | 'manager'; email: string | null; expires_at: string; invited_by: string | null }
type Problem = { reason: string; message: string }

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API}${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = payload?.detail
    const problem: Problem = typeof detail === 'object' && detail?.message ? detail : { reason: 'error', message: typeof detail === 'string' ? detail : `Request failed (${response.status})` }
    throw problem
  }
  return payload
}

const asProblem = (err: unknown): Problem => (err && typeof err === 'object' && 'message' in err ? err as Problem : { reason: 'error', message: 'Something went wrong. Try again.' })

const ROLE_TEXT = {
  admin: 'As an admin you can read conversations, delete transcripts and manage the organisation.',
  manager: 'As a manager you can upload transcripts and see findings, incidents and reports, but not raw conversation text.',
}

function goToDashboard(organisationId: number) {
  rememberOrganisation(organisationId)
  window.location.replace('/')
}

export default function InvitePage() {
  const [token] = useState(() => decodeURIComponent(window.location.hash.slice(1)).trim())
  const [preview, setPreview] = useState<Preview | null>(null)
  const [user, setUser] = useState<User | null>(null)
  const [fatal, setFatal] = useState<Problem | null>(null)
  const [error, setError] = useState<Problem | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [mode, setMode] = useState<'register' | 'signin'>('register')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')

  useEffect(() => {
    if (!token) {
      setFatal({ reason: 'invalid', message: 'This invitation link is incomplete. Open the full link you were sent.' })
      setLoading(false)
      return
    }
    Promise.all([
      post<Preview>('/invitations/lookup', { token }),
      fetch(`${API}/auth/me`).then(r => (r.ok ? r.json() : null)).catch(() => null),
    ])
      .then(([found, me]) => { setPreview(found); setUser(me); if (found.email) setEmail(found.email) })
      .catch(err => setFatal(asProblem(err)))
      .finally(() => setLoading(false))
  }, [token])

  async function run(action: () => Promise<void>) {
    setBusy(true)
    setError(null)
    try { await action() } catch (err) { setError(asProblem(err)); setBusy(false) }
  }

  const accept = () => run(async () => {
    const joined = await post<{ organisation_id: number }>('/invitations/accept', { token })
    goToDashboard(joined.organisation_id)
  })

  const register = (event: React.FormEvent) => {
    event.preventDefault()
    if (password !== confirm) { setError({ reason: 'mismatch', message: 'The two passwords do not match.' }); return }
    run(async () => {
      await post('/invitations/register', { token, email, display_name: name, password })
      goToDashboard(preview!.organisation_id)
    })
  }

  const signInAndAccept = (event: React.FormEvent) => {
    event.preventDefault()
    run(async () => {
      await post('/auth/login', { email, password })
      const joined = await post<{ organisation_id: number }>('/invitations/accept', { token })
      goToDashboard(joined.organisation_id)
    })
  }

  async function signOut() {
    await fetch(`${API}/auth/logout`, { method: 'POST' }).catch(() => undefined)
    setUser(null)
    setError(null)
    setMode('signin')
  }

  if (loading) return <main className="auth-screen"><div className="loading">Checking invitation…</div></main>

  if (fatal || !preview) {
    return <main className="auth-screen"><div className="auth-card"><img src="/shadowlens-logo.png" alt="ShadowLens" className="auth-logo"/><h1>Invitation unavailable</h1><div className="form-error invite-problem"><AlertTriangle size={14}/> {fatal?.message}</div><a className="text-link" href="/">Go to ShadowLens</a></div></main>
  }

  const expires = new Date(preview.expires_at).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })
  const intro = <><img src="/shadowlens-logo.png" alt="ShadowLens" className="auth-logo"/><h1>Join {preview.organisation_name}</h1><p>{preview.invited_by ? `${preview.invited_by} invited you` : 'You have been invited'} to join <strong>{preview.organisation_name}</strong> as <strong>{preview.role}</strong>. {ROLE_TEXT[preview.role]}</p><p className="invite-meta">Link valid until {expires}{preview.email ? ` · for ${preview.email}` : ''}</p></>
  const errorBox = error && <div className="form-error invite-problem"><AlertTriangle size={13}/> {error.message}{error.reason === 'account_exists' && <> <button type="button" className="inline-link" onClick={() => { setMode('signin'); setError(null) }}>Sign in instead</button></>}</div>

  if (user) {
    return <main className="auth-screen"><div className="auth-card">{intro}<p className="invite-meta">Signed in as <strong>{user.email}</strong>. <button type="button" className="inline-link" onClick={signOut}>Use another account</button></p>{errorBox}<button type="button" className="primary-button auth-submit" onClick={accept} disabled={busy}><UserPlus size={15}/>{busy ? 'Joining…' : `Join ${preview.organisation_name}`}</button></div></main>
  }

  return <main className="auth-screen"><form className="auth-card" onSubmit={mode === 'register' ? register : signInAndAccept}>
    {intro}
    <div className="invite-tabs" role="tablist">
      <button type="button" role="tab" aria-selected={mode === 'register'} className={mode === 'register' ? 'active' : ''} onClick={() => { setMode('register'); setError(null) }}>Create an account</button>
      <button type="button" role="tab" aria-selected={mode === 'signin'} className={mode === 'signin' ? 'active' : ''} onClick={() => { setMode('signin'); setError(null) }}>I have an account</button>
    </div>
    {mode === 'register' && <label className="auth-field"><span>Your name</span><input autoComplete="name" required maxLength={100} value={name} onChange={e => setName(e.target.value)}/></label>}
    <label className="auth-field"><span>Email</span><input type="email" autoComplete={mode === 'register' ? 'email' : 'username'} required value={email} readOnly={!!preview.email} onChange={e => setEmail(e.target.value)}/></label>
    <label className="auth-field"><span>Password</span><input type="password" autoComplete={mode === 'register' ? 'new-password' : 'current-password'} required minLength={mode === 'register' ? 10 : undefined} value={password} onChange={e => setPassword(e.target.value)}/></label>
    {mode === 'register' && <label className="auth-field"><span>Confirm password</span><input type="password" autoComplete="new-password" required value={confirm} onChange={e => setConfirm(e.target.value)}/><small className="field-hint">At least 10 characters.</small></label>}
    {errorBox}
    <button className="primary-button auth-submit" disabled={busy}>{mode === 'register' ? <><UserPlus size={15}/>{busy ? 'Creating account…' : 'Create account and join'}</> : <><LogIn size={15}/>{busy ? 'Signing in…' : 'Sign in and join'}</>}</button>
  </form></main>
}
