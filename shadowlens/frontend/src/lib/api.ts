// One place for API calls (moved from App.tsx and the pages). The session
// cookie and the X-Organisation-Id header are added by the fetch patch in auth.tsx.

export const API: string = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')

/** The backend's error message: its `detail` string, or validation messages joined. */
async function errorMessage(response: Response): Promise<string> {
  const payload = await response.json().catch(() => null)
  const detail = payload?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail.map(entry => entry?.msg).filter(Boolean).join('; ')
    if (messages) return messages
  }
  return `Request failed (${response.status})`
}

export async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API}${path}`)
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.json()
}

/** Send a request; a JSON content type is set when there is a body. Returns undefined for 204. */
export async function sendJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    ...init,
    headers: init?.body ? { 'Content-Type': 'application/json', ...init.headers } : init?.headers,
  })
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.status === 204 ? (undefined as T) : response.json()
}

/** An upload's error: the backend's message, or a plain one when a proxy refused a large body. */
export async function readError(res: Response) {
  if (res.status === 413) return 'Upload is too large for the server. Select fewer or smaller files.'
  if (res.status === 504) return 'The server took too long to answer. The file may already be saved: check Transcripts before retrying.'
  return errorMessage(res)
}
