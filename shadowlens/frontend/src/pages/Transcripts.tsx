import { useEffect, useMemo, useState } from 'react'
import { NavLink } from 'react-router-dom'
import { Search, Upload, X } from 'lucide-react'
import { getJson } from '@/lib/api'
import { LegacyErrorState } from '@/components/states'
import { FilteredEmptyState } from '@/components/states'
import TranscriptTable from '@/components/transcripts/TranscriptTable'
import { useFilteredRecords } from '@/hooks/useFilteredRecords'
import FilterBar from '@/components/FilterBar'
import { EMPTY_FILTERS, countActive, type Filters, type Organisation } from '@/components/FilterBar'

function Transcripts() {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS)
  const [organisations, setOrganisations] = useState<Organisation[]>([])
  const [query, setQuery] = useState('')
  const { items, error, loading } = useFilteredRecords('/transcripts', filters)
  useEffect(() => { getJson<Organisation[]>('/organisations').then(setOrganisations).catch(() => setOrganisations([])) }, [])
  const filtered = useMemo(() => items.filter(x => x.filename.toLowerCase().includes(query.toLowerCase())), [items, query])
  const anyFilter = countActive(filters) > 0
  return <section className="page"><div className="section-heading intro"><div><span className="eyebrow">ANALYSIS LIBRARY</span><h2>Transcripts</h2><p>Search and inspect every analyzed conversation.</p></div><NavLink className="upload-button" to="/upload"><Upload size={16}/>Upload</NavLink></div><FilterBar filters={filters} onChange={setFilters} organisations={organisations}/><div className="toolbar"><div className="search"><Search size={17}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search filenames..."/>{query && <button onClick={() => setQuery('')}><X size={15}/></button>}</div><span className="result-count">{loading ? 'Loading…' : `${filtered.length} record${filtered.length === 1 ? '' : 's'}`}</span></div>{error ? <LegacyErrorState message={error}/> : loading ? <div className="loading workspace-loading">Loading transcripts…</div> : filtered.length ? <TranscriptTable items={filtered} paginate pageSize={10}/> : anyFilter ? <FilteredEmptyState onClear={() => setFilters(EMPTY_FILTERS)}/> : <TranscriptTable items={filtered}/>}</section> }

export default Transcripts
