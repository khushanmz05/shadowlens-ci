import { useEffect, useState } from 'react'
import { CheckCircle2 } from 'lucide-react'
import { getJson } from '@/lib/api'
import { LegacyErrorState } from '@/components/states'
import { FilteredEmptyState } from '@/components/states'
import TranscriptTable from '@/components/transcripts/TranscriptTable'
import { useFilteredRecords } from '@/hooks/useFilteredRecords'
import FilterBar from '@/components/FilterBar'
import { EMPTY_FILTERS, countActive, type Filters, type Organisation } from '@/components/FilterBar'

function Incidents() {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS)
  const [organisations, setOrganisations] = useState<Organisation[]>([])
  const { items, error, loading } = useFilteredRecords('/incidents', filters)
  useEffect(() => { getJson<Organisation[]>('/organisations').then(setOrganisations).catch(() => setOrganisations([])) }, [])
  const anyFilter = countActive(filters) > 0
  return <section className="page"><div className="section-heading intro"><div><span className="eyebrow">RISK MONITORING</span><h2>Incidents</h2><p>Transcripts requiring attention based on classifier findings.</p></div></div><FilterBar filters={filters} onChange={setFilters} organisations={organisations}/>{error ? <LegacyErrorState message={error}/> : loading ? <div className="loading workspace-loading">Loading incidents…</div> : items.length ? <TranscriptTable items={items} paginate pageSize={10}/> : anyFilter ? <FilteredEmptyState onClear={() => setFilters(EMPTY_FILTERS)}/> : <div className="empty-state"><CheckCircle2 size={30}/><strong>No incidents detected</strong><p>Your analyzed transcripts currently have no reported incidents.</p></div>}</section>
}

export default Incidents
