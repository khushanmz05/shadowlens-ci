import { useEffect, useRef, useState } from 'react'
import { rememberOrganisation, type User } from '@/auth'
import { AuthFrame, AuthWaiting, Field, FormError } from '@/components/auth/AuthFrame'
import { Button } from '@/components/ui/button'
import { MIN_PASSWORD, asProblem, expiryLine, inviteSummary, passwordProblem, roleSentence, sameEmail, sentence, tokenFromHash, type Preview, type Problem } from '@/lib/invite'
import { rememberJoined } from '@/lib/joined'

// Accepting an invitation link (issues #57, #67). This page works signed out,
// so it sits outside <AuthGate>. The token is read from the URL fragment
// (/invite#<token>), which browsers never send to the server, and is passed to
// the API in request bodies only.

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
const TEXT_BUTTON = 'cursor-pointer py-0.5 font-bold text-ink underline decoration-muted-ink/60 underline-offset-4 hover:decoration-ink focus-visible:rounded-sm focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus'

async function post<T>(path: string, body: unknown): Promise<T> {
  const response = await fetch(`${API}${path}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  const payload = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = payload?.detail
    const problem: Problem = typeof detail === 'object' && detail?.message ? detail : { reason: 'error', message: typeof detail === 'string' ? sentence(detail) : `Request failed (${response.status}). Try again.` }
    throw problem
  }
  return payload
}

const joinedMessage = (preview: Preview) => `You joined ${preview.organisation_name} as ${preview.role === 'admin' ? 'an admin' : 'a manager'}.`

/** Into the dashboard, in the organisation just joined; it greets you with `message` as a toast. */
function goToDashboard(organisationId: number, message: string) {
  rememberOrganisation(organisationId)
  rememberJoined(message)
  window.location.replace('/')
}

/** Reasons the link itself can no longer be used: show the "can't be used" page instead of a form error. */
const UNUSABLE = new Set(['invalid', 'expired', 'revoked', 'used'])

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
  const passwordField = useRef<HTMLInputElement>(null)
  const confirmField = useRef<HTMLInputElement>(null)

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

  // The submit button stays focusable while busy (aria-disabled), so a failure
  // leaves keyboard focus where it was; a second press is ignored here.
  async function run(action: () => Promise<void>, onError?: (problem: Problem) => void) {
    if (busy) return
    setBusy(true)
    setError(null)
    try {
      await action()
    } catch (err) {
      const problem = asProblem(err)
      // Someone else used the link, or it expired or was revoked, after the page loaded.
      if (UNUSABLE.has(problem.reason)) { setFatal(problem); return }
      // Already in: nothing to join, so go in.
      if (problem.reason === 'already_member' && preview) { goToDashboard(preview.organisation_id, `You are already a member of ${preview.organisation_name}.`); return }
      setError(problem)
      setBusy(false)
      onError?.(problem)
    }
  }
  /** Accept the invitation as the signed-in user, then go to the dashboard. */
  async function acceptAndGo() {
    const joined = await post<{ organisation_id: number }>('/invitations/accept', { token })
    goToDashboard(joined.organisation_id, joinedMessage(preview!))
  }
  const focusField = (field: React.RefObject<HTMLInputElement | null>) => requestAnimationFrame(() => { field.current?.focus(); field.current?.select() })

  // Switching between "create an account" and "sign in" keeps the email and
  // puts focus on the first field you can type in (not a read-only email).
  function switchTo(next: 'register' | 'signin') {
    setMode(next)
    setError(null)
    setConfirm('')
    const skipEmail = next === 'signin' && !!preview?.email
    requestAnimationFrame(() => (skipEmail ? passwordField : firstField).current?.focus())
  }

  if (loading) return <AuthWaiting label="Checking your invitation…"/>

  if (fatal || !preview) {
    return (
      // The server's message already says what to do (copy the whole link, or ask for a new one).
      <AuthFrame title="This invitation can't be used">
        <FormError>{fatal?.message ?? 'Something went wrong. Try again.'}</FormError>
        <p className="text-[15px] text-muted-ink">Already have an account? <a href="/" className={TEXT_BUTTON}>Go to sign in</a></p>
      </AuthFrame>
    )
  }

  const organisation = preview.organisation_name
  const restricted = !!preview.email
  // What you are joining and what the role can see is the point of the page: full ink, not hint grey.
  const lead = (withEmail: boolean) => (
    <>
      <p className="text-ink">{inviteSummary(preview)} {roleSentence(preview.role)}</p>
      <p className="mt-2 text-sm">{expiryLine(preview, { withEmail })}</p>
    </>
  )

  if (user) {
    const accept = () => run(acceptAndGo)
    const switchAccount = async (next: 'register' | 'signin') => {
      await fetch(`${API}/auth/logout`, { method: 'POST' }).catch(() => undefined)
      setUser(null)
      switchTo(next)
    }
    // The link only works for another email: joining can only fail, so offer the way that works.
    if (preview.email && !sameEmail(preview.email, user.email)) {
      return (
        <AuthFrame title={`Join ${organisation}`} lead={lead(false)}>
          <p className="text-[15px] text-pretty text-ink">
            This invitation is only for <strong className="font-bold">{preview.email}</strong>. You are signed in as <strong className="font-bold">{user.email}</strong>.
          </p>
          <Button type="button" onClick={() => { void switchAccount('register') }} className="h-auto min-h-10 w-full py-2 text-center whitespace-normal [overflow-wrap:anywhere]">Sign out and continue as {preview.email}</Button>
        </AuthFrame>
      )
    }
    return (
      <AuthFrame title={`Join ${organisation}`} lead={lead(true)}>
        <p className="text-[15px] text-ink">You are signed in as <strong className="font-bold">{user.email}</strong>.</p>
        <FormError>{error?.message}</FormError>
        <Button type="button" onClick={accept} aria-disabled={busy || undefined} className="h-10 w-full aria-disabled:cursor-default aria-disabled:opacity-60">{busy ? 'Joining…' : `Join ${organisation}`}</Button>
        <p className="text-[15px] text-muted-ink">Not you? <button type="button" onClick={() => { void switchAccount('signin') }} className={TEXT_BUTTON}>Use another account</button></p>
      </AuthFrame>
    )
  }

  const registering = mode === 'register'
  // Which fields the current error is about (marked invalid and linked to the error box).
  const reason = error?.reason
  // A read-only email is never "the field to fix".
  const badEmail = !restricted && (reason === 'account_exists' || reason === 'email_mismatch' || reason === 'login')
  const badPassword = reason === 'password_short' || reason === 'password_server' || reason === 'login'
  const badConfirm = reason === 'password_mismatch'

  function submit(event: React.FormEvent) {
    event.preventDefault()
    if (busy) return
    if (registering) {
      const problem = passwordProblem(password, confirm)
      if (problem) {
        const short = password.length < MIN_PASSWORD
        setError({ reason: short ? 'password_short' : 'password_mismatch', message: problem })
        focusField(short ? passwordField : confirmField)
        return
      }
      void run(async () => {
        // The server's own password rules (strength) point at the password field.
        await post('/invitations/register', { token, email, display_name: name, password })
          .catch(err => { const p = asProblem(err); throw p.reason === 'error' && /password/i.test(p.message) ? { ...p, reason: 'password_server' } : p })
        goToDashboard(preview!.organisation_id, joinedMessage(preview!))
      }, problem => { if (problem.reason === 'password_server') focusField(passwordField) })
      return
    }
    void run(async () => {
      // A failed sign-in is about the email or password; a failed accept keeps the server's reason.
      const signedIn = await post<User>('/auth/login', { email, password }).catch(err => { const p = asProblem(err); throw p.reason === 'error' ? { ...p, reason: 'login' } : p })
      // Signed in now: if joining fails, the page shows the signed-in view and a retry does not sign in again.
      setUser(signedIn)
      await acceptAndGo()
    }, problem => { if (problem.reason === 'login') focusField(passwordField) })
  }

  return (
    <AuthFrame title={`Join ${organisation}`} lead={lead(!restricted)}>
      <form onSubmit={submit} className="grid gap-4" aria-labelledby="invite-form-title">
        <h2 id="invite-form-title" className="text-[17px] font-bold text-ink">{registering ? 'Create your account' : 'Sign in to your account'}</h2>
        {registering && <Field ref={firstField} id="invite-name" label="Your name" autoComplete="name" required maxLength={100} value={name} onChange={e => setName(e.target.value)}/>}
        <Field
          ref={registering ? undefined : firstField}
          id="invite-email"
          label="Email"
          type="email"
          autoComplete={registering ? 'email' : 'username'}
          required
          invalid={badEmail}
          readOnly={restricted}
          hint={restricted ? 'This invitation only works for this email.' : undefined}
          value={email}
          onChange={e => setEmail(e.target.value)}
        />
        <Field
          ref={passwordField}
          invalid={badPassword}
          id="invite-password"
          label="Password"
          type="password"
          autoComplete={registering ? 'new-password' : 'current-password'}
          required
          hint={registering ? `At least ${MIN_PASSWORD} characters.` : undefined}
          value={password}
          onChange={e => setPassword(e.target.value)}
        />
        {registering && <Field ref={confirmField} invalid={badConfirm} id="invite-confirm" label="Confirm password" type="password" autoComplete="new-password" required value={confirm} onChange={e => setConfirm(e.target.value)}/>}
        <FormError>
          {error && <>
            {error.message}
            {error.reason === 'account_exists' && registering && <> <button type="button" onClick={() => switchTo('signin')} className={TEXT_BUTTON}>Sign in instead</button></>}
          </>}
        </FormError>
        <Button type="submit" aria-disabled={busy || undefined} className="h-10 w-full aria-disabled:cursor-default aria-disabled:opacity-60">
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
