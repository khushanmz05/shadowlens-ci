import { useCallback, useEffect, useState } from 'react'
import { getJson } from '@/lib/api'

/** Read an API path, and again when it changes. While a new path loads, the
 *  previous answer stays in `data` with `stale` set, so the page doesn't jump.
 *  A null path asks for nothing. */
export function useApi<T>(path: string | null) {
  const [answer, setAnswer] = useState<{ path: string; data: T | null; error: string } | null>(null)
  const [version, setVersion] = useState(0)
  useEffect(() => {
    if (path == null) return
    let current = true
    getJson<T>(path).then(
      data => { if (current) setAnswer({ path, data, error: '' }) },
      err => { if (current) setAnswer({ path, data: null, error: err instanceof Error ? err.message : 'The request failed' }) },
    )
    return () => { current = false }
  }, [path, version])
  const reload = useCallback(() => setVersion(v => v + 1), [])
  return { data: answer?.data ?? null, error: answer?.path === path ? answer.error : '', stale: answer?.path !== path, reload }
}
