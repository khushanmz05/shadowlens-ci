import { useState } from 'react'
import { AuthFrame, Field, FormError } from '@/components/auth/AuthFrame'
import { Button } from '@/components/ui/button'
import type { User } from '@/auth'

// Sign-in (issues #54, #67). The session lives in an HTTP-only cookie set by
// the backend; this page only sends the email and password once.

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

type Props = { expired: boolean; onSignedIn: (user: User) => void }

export default function SignInPage({ expired, onSignedIn }: Props) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const response = await fetch(`${API}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      const payload = await response.json().catch(() => null)
      if (!response.ok) throw new Error(typeof payload?.detail === 'string' ? payload.detail : `Sign-in failed (${response.status}). Try again.`)
      setPassword('')
      onSignedIn(payload)
    } catch (err) {
      setError(err instanceof TypeError ? "Couldn't reach ShadowLens. Check your connection, then try again." : err instanceof Error ? err.message : 'Sign-in failed. Try again.')
      setBusy(false)
    }
  }

  return (
    <AuthFrame
      title="Sign in to ShadowLens"
      lead="Use your ShadowLens account. New here? Ask an admin of your organisation for an invitation link."
    >
      {expired && !error && <p role="status" className="rounded-md bg-ground px-3 py-2.5 text-sm text-ink">Your session ended. Sign in again to continue.</p>}
      <form onSubmit={submit} className="grid gap-4">
        <Field id="signin-email" label="Email" type="email" autoComplete="username" required autoFocus value={email} onChange={e => setEmail(e.target.value)}/>
        <Field id="signin-password" label="Password" type="password" autoComplete="current-password" required value={password} onChange={e => setPassword(e.target.value)}/>
        <FormError>{error}</FormError>
        <Button type="submit" disabled={busy} className="h-10 w-full">{busy ? 'Signing in…' : 'Sign in'}</Button>
      </form>
    </AuthFrame>
  )
}
