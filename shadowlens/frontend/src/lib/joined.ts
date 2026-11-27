// "You joined Acme as a manager": the invitation page reloads into the
// dashboard, so the message waits in sessionStorage for the shell to show it
// once. Storage can be blocked (private windows): then there is no toast.

const KEY = 'shadowlens:joined'

export function rememberJoined(message: string) {
  try { sessionStorage.setItem(KEY, message) } catch { /* no toast, nothing else lost */ }
}

/** The waiting message, removed as it is read (null when there is none). */
export function takeJoined(): string | null {
  try {
    const message = sessionStorage.getItem(KEY)
    sessionStorage.removeItem(KEY)
    return message
  } catch {
    return null
  }
}
