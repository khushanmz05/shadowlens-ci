import { useEffect, useRef, useState } from 'react'
import { AuthFrame, Field, FormError } from '@/components/auth/AuthFrame'
import { Button } from '@/components/ui/button'
import type { User } from '@/auth'
import { sentence } from '@/lib/invite'
import { takeJoined } from '@/lib/joined'

// Sign-in (issues #54, #67). The session lives in an HTTP-only cookie set by
// the backend; this page only sends the email and password once.

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

type Props = { expired: boolean; onSignedIn: (user: User) => void }

export default function SignInPage({ expired, onSignedIn }: Props) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const passwordField = useRef<HTMLInputElement>(null)
  // A "You joined" message meant for the dashboard is stale if we landed here instead.
  useEffect(() => { takeJoined() }, [])

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setError('')
    try {
      const response = await fetch(`${API}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      const payload = await response.json().catch(() => null)
      if (!response.ok) throw new Error(typeof payload?.detail === 'string' ? sentence(payload.detail) : `Sign-in failed (${response.status}). Try again.`)
      setPassword('')
      onSignedIn(payload)
    } catch (err) {
      setError(err instanceof TypeError ? "Couldn't reach ShadowLens. Check your connection, then try again." : err instanceof Error ? err.message : 'Sign-in failed. Try again.')
      setBusy(false)
      // Keep the keyboard user where the fix is: the password, selected for retyping.
      passwordField.current?.focus()
      passwordField.current?.select()
    }
  }

  return (
    <AuthFrame
      title="Sign in to ShadowLens"
      // Someone whose session ended is returning, not new: tell them why they are here instead.
      lead={expired
        ? <p role="status" className="text-ink">Your session ended. Sign in again to continue where you were.</p>
        : 'Use your ShadowLens account. New here? Ask an admin of your organisation for an invitation link.'}
    >
      <form onSubmit={submit} aria-label="Sign in" className="grid gap-4">
        <Field id="signin-email" label="Email" type="email" autoComplete="username" required autoFocus invalid={!!error} value={email} onChange={e => setEmail(e.target.value)}/>
        <Field ref={passwordField} id="signin-password" label="Password" type="password" autoComplete="current-password" required invalid={!!error} value={password} onChange={e => setPassword(e.target.value)}/>
        <FormError>{error}</FormError>
        {/* aria-disabled, not disabled: a disabled button drops keyboard focus to the page. */}
        <Button type="submit" aria-disabled={busy || undefined} className="h-10 w-full aria-disabled:cursor-default aria-disabled:opacity-60">{busy ? 'Signing in…' : 'Sign in'}</Button>
      </form>
      <p className="text-sm text-pretty text-muted-ink">Forgot your password? Ask the person who runs ShadowLens for your company to reset it.</p>
    </AuthFrame>
  )
}
