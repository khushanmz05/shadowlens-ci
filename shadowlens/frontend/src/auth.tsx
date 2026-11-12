import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { AlertTriangle, LogIn } from 'lucide-react'

// Sign-in for the dashboard (issue #54). The session lives in an HTTP-only
// cookie set by the backend, so the frontend never sees or stores the token.

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

export type Membership = { organisation_id: number; organisation_name: string; role: 'admin' | 'manager' }
export type User = { id: number; email: string; display_name: string | null; memberships: Membership[] }

type AuthState = { user: User; signOut: () => Promise<void> }
const AuthContext = createContext<AuthState | null>(null)

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthGate>')
  return value
}

const UNAUTHORIZED = 'shadowlens:unauthorized'

// Any API call answered with 401 (expired or revoked session) sends the user
// back to the sign-in screen, without every page having to handle it.
let interceptorInstalled = false
function installUnauthorizedInterceptor() {
  if (interceptorInstalled) return
  interceptorInstalled = true
  const originalFetch = window.fetch.bind(window)
  window.fetch = async (input, init) => {
    const response = await originalFetch(input, init)
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    if (response.status === 401 && url.includes(`${API}/`) && !url.includes(`${API}/auth/login`)) {
      window.dispatchEvent(new Event(UNAUTHORIZED))
    }
    return response
  }
}

export function AuthGate({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(true)
  const [expired, setExpired] = useState(false)
  const signedIn = useRef(false)
  useEffect(() => { signedIn.current = user != null }, [user])

  useEffect(() => {
    installUnauthorizedInterceptor()
    // Only a 401 while signed in means the session ended; the initial
    // /auth/me check returning 401 just means "not signed in yet".
    const onUnauthorized = () => {
      if (signedIn.current) setExpired(true)
      setUser(null)
    }
    window.addEventListener(UNAUTHORIZED, onUnauthorized)
    fetch(`${API}/auth/me`)
      .then(response => response.ok ? response.json() : null)
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setChecking(false))
    return () => window.removeEventListener(UNAUTHORIZED, onUnauthorized)
  }, [])

  const signOut = useCallback(async () => {
    await fetch(`${API}/auth/logout`, { method: 'POST' }).catch(() => undefined)
    setExpired(false)
    setUser(null)
  }, [])

  if (checking) return <div className="auth-screen"><div className="loading">Checking session…</div></div>
  if (!user) return <LoginPage expired={expired} onSignedIn={signedIn => { setExpired(false); setUser(signedIn) }}/>
  return <AuthContext.Provider value={{ user, signOut }}>{children}</AuthContext.Provider>
}

function LoginPage({ expired, onSignedIn }: { expired: boolean; onSignedIn: (user: User) => void }) {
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
      if (!response.ok) throw new Error(payload?.detail || `Sign-in failed (${response.status})`)
      setPassword('')
      onSignedIn(payload)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-screen">
      <form className="auth-card" onSubmit={submit}>
        <img src="/shadowlens-logo.png" alt="ShadowLens" className="auth-logo"/>
        <span className="eyebrow">ADMIN ACCESS</span>
        <h1>Sign in</h1>
        <p>Use the account your ShadowLens administrator created for you.</p>
        {expired && !error && <div className="auth-notice">Your session ended. Sign in again to continue.</div>}
        <label className="auth-field">
          <span>Email</span>
          <input type="email" autoComplete="username" required autoFocus value={email} onChange={e => setEmail(e.target.value)}/>
        </label>
        <label className="auth-field">
          <span>Password</span>
          <input type="password" autoComplete="current-password" required value={password} onChange={e => setPassword(e.target.value)}/>
        </label>
        {error && <div className="form-error"><AlertTriangle size={13}/> {error}</div>}
        <button className="primary-button auth-submit" disabled={busy}><LogIn size={15}/>{busy ? 'Signing in…' : 'Sign in'}</button>
      </form>
    </main>
  )
}
