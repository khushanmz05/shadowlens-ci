import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { AlertTriangle, LogIn } from 'lucide-react'
import Logo from './components/Logo'

// Sign-in for the dashboard (issue #54). The session lives in an HTTP-only
// cookie set by the backend, so the frontend never sees or stores the token.

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

export type Membership = { organisation_id: number; organisation_name: string; role: 'admin' | 'manager' }
export type User = { id: number; email: string; display_name: string | null; memberships: Membership[] }

type AuthState = {
  user: User
  signOut: () => Promise<void>
  /** Re-read the user after their memberships changed (new organisation, role change…). */
  refreshUser: () => Promise<User | null>
  /** The organisation the dashboard is working in (null when the user has none). */
  activeOrganisation: Membership | null
  setActiveOrganisation: (organisationId: number) => void
}
const AuthContext = createContext<AuthState | null>(null)

export function useAuth() {
  const value = useContext(AuthContext)
  if (!value) throw new Error('useAuth must be used inside <AuthGate>')
  return value
}

const UNAUTHORIZED = 'shadowlens:unauthorized'

// Active organisation (issue #55). Every API request carries it as the
// X-Organisation-Id header; the backend checks the membership and scopes all
// data to it. Remembered per browser for convenience only.
const ACTIVE_ORGANISATION_KEY = 'shadowlens:active-organisation'
let activeOrganisationId: number | null = null

function storedOrganisationId(): number | null {
  try {
    const value = Number(window.localStorage.getItem(ACTIVE_ORGANISATION_KEY))
    return Number.isInteger(value) && value > 0 ? value : null
  } catch {
    return null
  }
}

function storeOrganisationId(organisationId: number | null) {
  activeOrganisationId = organisationId
  try {
    if (organisationId == null) window.localStorage.removeItem(ACTIVE_ORGANISATION_KEY)
    else window.localStorage.setItem(ACTIVE_ORGANISATION_KEY, String(organisationId))
  } catch {
    // Storage unavailable (private window…): the choice just isn't remembered.
  }
}

/** Make an organisation the active one on the next page load (e.g. after joining it). */
export function rememberOrganisation(organisationId: number) {
  storeOrganisationId(organisationId)
}

/** The stored choice if it is still one of the user's organisations, else their first. */
function pickOrganisation(user: User | null): number | null {
  if (!user || user.memberships.length === 0) return null
  const ids = user.memberships.map(m => m.organisation_id)
  const preferred = activeOrganisationId ?? storedOrganisationId()
  return preferred != null && ids.includes(preferred) ? preferred : ids[0]
}

/** Download an API file (PDF…) with the session and active organisation applied. */
export async function downloadFile(path: string, filename: string) {
  const response = await fetch(`${API}${path}`)
  if (!response.ok) throw new Error(`Download failed (${response.status})`)
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

// Any API call answered with 401 (expired or revoked session) sends the user
// back to the sign-in screen, without every page having to handle it.
let interceptorInstalled = false
function installUnauthorizedInterceptor() {
  if (interceptorInstalled) return
  interceptorInstalled = true
  const originalFetch = window.fetch.bind(window)
  window.fetch = async (input, init) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    if (activeOrganisationId != null && url.includes(`${API}/`)) {
      const headers = new Headers(init?.headers ?? (input instanceof Request ? input.headers : undefined))
      if (!headers.has('X-Organisation-Id')) headers.set('X-Organisation-Id', String(activeOrganisationId))
      init = { ...init, headers }
    }
    const response = await originalFetch(input, init)
    if (response.status === 401 && url.includes(`${API}/`) && !url.includes(`${API}/auth/login`)) {
      window.dispatchEvent(new Event(UNAUTHORIZED))
    }
    return response
  }
}

export function AuthGate({ children }: { children: React.ReactNode }) {
  const [user, setUserState] = useState<User | null>(null)
  const [organisationId, setOrganisationId] = useState<number | null>(null)
  const [checking, setChecking] = useState(true)
  const [expired, setExpired] = useState(false)
  const signedIn = useRef(false)
  useEffect(() => { signedIn.current = user != null }, [user])

  // Set the user and re-check the active organisation against their
  // memberships in one step, so no request goes out with a stale header.
  const setUser = useCallback((next: User | null) => {
    const picked = pickOrganisation(next)
    // Signed out: stop sending the header but keep the remembered choice.
    if (next) storeOrganisationId(picked)
    else activeOrganisationId = null
    setOrganisationId(picked)
    setUserState(next)
  }, [])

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
  }, [setUser])

  const refreshUser = useCallback(async () => {
    const response = await fetch(`${API}/auth/me`)
    const next: User | null = response.ok ? await response.json() : null
    setUser(next)
    return next
  }, [setUser])

  const setActiveOrganisation = useCallback((id: number) => {
    storeOrganisationId(id)
    setOrganisationId(id)
  }, [])

  const signOut = useCallback(async () => {
    await fetch(`${API}/auth/logout`, { method: 'POST' }).catch(() => undefined)
    setExpired(false)
    setUser(null)
  }, [setUser])

  if (checking) return <div className="auth-screen"><div className="loading">Checking session…</div></div>
  if (!user) return <LoginPage expired={expired} onSignedIn={signedIn => { setExpired(false); setUser(signedIn) }}/>
  const activeOrganisation = user.memberships.find(m => m.organisation_id === organisationId) ?? null
  return <AuthContext.Provider value={{ user, signOut, refreshUser, activeOrganisation, setActiveOrganisation }}>{children}</AuthContext.Provider>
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
        <Logo size={30} className="auth-logo flex w-max"/>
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
