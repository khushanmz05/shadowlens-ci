import { useEffect, useState } from 'react'
import { getJson } from '@/lib/api'
import type { Transcript } from '@/lib/types'
import { buildQuery, type Filters } from '@/components/FilterBar'

/** Fetch a list endpoint, re-requesting whenever the active filters change. */
export function useFilteredRecords(path: string, filters: Filters) {
  const [items, setItems] = useState<Transcript[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const query = buildQuery(filters)
  useEffect(() => {
    let cancelled = false
    setLoading(true)
    getJson<Transcript[]>(`${path}${query ? `?${query}` : ''}`)
      .then((payload: Transcript[]) => { if (!cancelled) { setItems(payload); setError('') } })
      .catch(err => { if (!cancelled) setError(err instanceof Error ? err.message : 'Request failed') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [path, query])
  return { items, error, loading }
}
