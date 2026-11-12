import { useEffect, useState } from 'react'
import { useLocation } from 'react-router-dom'
import { useAuth } from '@/auth'
import { getJson } from '@/lib/api'

/**
 * How many flagged or needs-review transcripts in the active organisation have
 * no verdict yet (issue #69). Re-read when the organisation changes and on
 * every navigation, so the badge shrinks after a verdict. Null while loading,
 * on error, or without an organisation: the badge is then hidden.
 */
export function useNeedsAttentionCount(): number | null {
  const { activeOrganisation } = useAuth()
  const { pathname } = useLocation()
  const organisationId = activeOrganisation?.organisation_id ?? null
  const [count, setCount] = useState<number | null>(null)

  useEffect(() => {
    if (organisationId == null) { setCount(null); return }
    let cancelled = false
    getJson<unknown[]>('/transcripts?needs_attention=true')
      .then(items => { if (!cancelled) setCount(items.length) })
      .catch(() => { if (!cancelled) setCount(null) })
    return () => { cancelled = true }
  }, [organisationId, pathname])

  return count
}
