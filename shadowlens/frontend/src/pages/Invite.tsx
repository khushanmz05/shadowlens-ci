import { useEffect, useRef, useState } from 'react'
import { rememberOrganisation, type User } from '@/auth'
import { AuthFrame, AuthWaiting, Field, FormError } from '@/components/auth/AuthFrame'
import { Button } from '@/components/ui/button'
import { MIN_PASSWORD, asProblem, expiryLine, inviteSummary, passwordProblem, roleSentence, tokenFromHash, type Preview, type Problem } from '@/lib/invite'

// Accepting an invitation link (issues #57, #67). This page works signed out,
// so it sits outside <AuthGate>. The token is read from the URL fragment
// (/invite#<token>), which browsers never send to the server, and is passed to
// the API in request bodies only.

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const TEXT_BUTTON = 'cursor-pointer font-bold text-ink underline decoration-muted-ink/60 underline-offset-4 hover:decoration-ink focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus'

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API}${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = payload?.detail
    const problem: Problem = typeof detail === 'object' && detail?.message ? detail : { reason: 'error', message: typeof detail === 'string' ? detail : `Request failed (${response.status}). Try again.` }
    throw problem
  }
  return payload
}

function goToDashboard(organisationId: number) {
  rememberOrganisation(organisationId)
  window.location.replace('/')
}

/** Opening another invitation link in this tab only changes the fragment: start again from the new token. */
export default function InvitePage() {
  const [token, setToken] = useState(() => tokenFromHash(window.location.hash))
  useEffect(() => {
    const read = () => setToken(tokenFromHash(window.location.hash))
    window.addEventListener('hashchange', read)
    return () => window.removeEventListener('hashchange', read)
  }, [])
  return <Invitation key={token} token={token}/>
}

function Invitation({ token }: { token: string }) {
  const [preview, setPreview] = useState<Preview | null>(null)
  const [user, setUser] = useState<User | null>(null)
  const [fatal, setFatal] = useState<Problem | null>(
    token ? null : { reason: 'invalid', message: 'This invitation link is incomplete. Open the full link you were sent.' },
  )
  const [loading, setLoading] = useState(!!token)
  const [error, setError] = useState<Problem | null>(null)
  const [busy, setBusy] = useState(false)
  const [mode, setMode] = useState<'register' | 'signin'>('register')
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const firstField = useRef<HTMLInputElement>(null)

  useEffect(() => {
    if (!token) return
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

  // Switching between "create an account" and "sign in" keeps the email and
  // puts focus on the first field of the new form.
  function switchTo(next: 'register' | 'signin') {
    setMode(next)
    setError(null)
    setConfirm('')
    requestAnimationFrame(() => firstField.current?.focus())
  }

  if (loading) return <AuthWaiting label="Checking your invitation…"/>

  if (fatal || !preview) {
    return (
      <AuthFrame title="This invitation can't be used" lead="Ask the person who invited you for a new link.">
        <FormError>{fatal?.message ?? 'Something went wrong. Try again.'}</FormError>
        <p className="text-[15px] text-muted-ink">Already have an account? <a href="/" className={TEXT_BUTTON}>Go to sign in</a></p>
      </AuthFrame>
    )
  }

  const organisation = preview.organisation_name
  const lead = (
    <>
      <p>{inviteSummary(preview)} {roleSentence(preview.role)}</p>
      <p className="mt-2 text-[13px]">{expiryLine(preview)}</p>
    </>
  )

  if (user) {
    const accept = () => run(async () => {
      const joined = await post<{ organisation_id: number }>('/invitations/accept', { token })
      goToDashboard(joined.organisation_id)
    })
    const useAnother = async () => {
      await fetch(`${API}/auth/logout`, { method: 'POST' }).catch(() => undefined)
      setUser(null)
      switchTo('signin')
    }
    return (
      <AuthFrame title={`Join ${organisation}`} lead={lead}>
        <p className="text-[15px] text-ink">You are signed in as <strong className="font-bold">{user.email}</strong>.</p>
        <FormError>{error?.message}</FormError>
        <Button type="button" onClick={accept} disabled={busy} className="h-10 w-full">{busy ? 'Joining…' : `Join ${organisation}`}</Button>
        <p className="text-[15px] text-muted-ink">Not you? <button type="button" onClick={useAnother} className={TEXT_BUTTON}>Use another account</button></p>
      </AuthFrame>
    )
  }

  const registering = mode === 'register'
  const restricted = !!preview.email

  function submit(event: React.FormEvent) {
    event.preventDefault()
    if (registering) {
      const problem = passwordProblem(password, confirm)
      if (problem) { setError({ reason: 'password', message: problem }); return }
      void run(async () => {
        await post('/invitations/register', { token, email, display_name: name, password })
        goToDashboard(preview!.organisation_id)
      })
      return
    }
    void run(async () => {
      await post('/auth/login', { email, password })
      const joined = await post<{ organisation_id: number }>('/invitations/accept', { token })
      goToDashboard(joined.organisation_id)
    })
  }

  return (
    <AuthFrame title={`Join ${organisation}`} lead={lead}>
      <form onSubmit={submit} className="grid gap-4" aria-label={registering ? 'Create an account and join' : 'Sign in and join'}>
        <h2 className="text-[17px] font-bold text-ink">{registering ? 'Create your account' : 'Sign in to your account'}</h2>
        {registering && <Field ref={firstField} id="invite-name" label="Your name" autoComplete="name" required maxLength={100} value={name} onChange={e => setName(e.target.value)}/>}
        <Field
          ref={registering ? undefined : firstField}
          id="invite-email"
          label="Email"
          type="email"
          autoComplete={registering ? 'email' : 'username'}
          required
          readOnly={restricted}
          hint={restricted ? 'This invitation only works for this email.' : undefined}
          value={email}
          onChange={e => setEmail(e.target.value)}
        />
        <Field
          id="invite-password"
          label="Password"
          type="password"
          autoComplete={registering ? 'new-password' : 'current-password'}
          required
          hint={registering ? `At least ${MIN_PASSWORD} characters.` : undefined}
          value={password}
          onChange={e => setPassword(e.target.value)}
        />
        {registering && <Field id="invite-confirm" label="Confirm password" type="password" autoComplete="new-password" required value={confirm} onChange={e => setConfirm(e.target.value)}/>}
        <FormError>
          {error && <>
            {error.message}
            {error.reason === 'account_exists' && registering && <> <button type="button" onClick={() => switchTo('signin')} className={TEXT_BUTTON}>Sign in instead</button></>}
          </>}
        </FormError>
        <Button type="submit" disabled={busy} className="h-10 w-full">
          {registering ? (busy ? 'Creating your account…' : 'Create account and join') : (busy ? 'Signing in…' : 'Sign in and join')}
        </Button>
      </form>
      <p className="text-[15px] text-muted-ink">
        {registering
          ? <>Already have a ShadowLens account? <button type="button" onClick={() => switchTo('signin')} className={TEXT_BUTTON}>Sign in instead</button></>
          : <>New to ShadowLens? <button type="button" onClick={() => switchTo('register')} className={TEXT_BUTTON}>Create an account</button></>}
      </p>
    </AuthFrame>
  )
}
