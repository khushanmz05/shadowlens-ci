import { SlidersHorizontal, X } from 'lucide-react'

export type Filters = {
  from: string
  to: string
  severity: '' | 'flagged' | 'needs_review' | 'cleared'
  category: '' | 'none' | 'fraud' | 'illegal_content' | 'policy_violation' | 'other'
  team: string
}

export const EMPTY_FILTERS: Filters = { from: '', to: '', severity: '', category: '', team: '' }

export type Organisation = { id: number; name: string }

export function countActive(filters: Filters): number {
  return [filters.from, filters.to, filters.severity, filters.category, filters.team]
    .filter(value => value !== '').length
}

/** Build the query string for the list endpoints; unset filters are omitted. */
export function buildQuery(filters: Filters): string {
  const params = new URLSearchParams()
  if (filters.from) params.set('from', filters.from)
  if (filters.to) params.set('to', filters.to)
  if (filters.severity) params.set('severity', filters.severity)
  if (filters.category) params.set('category', filters.category)
  if (filters.team) params.set('team', filters.team)
  return params.toString()
}

type Props = {
  filters: Filters
  onChange: (next: Filters) => void
  organisations: Organisation[]
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="filter-field"><span>{label}</span>{children}</label>
}

export default function FilterBar({ filters, onChange, organisations }: Props) {
  const active = countActive(filters)
  const update = (patch: Partial<Filters>) => onChange({ ...filters, ...patch })

  return (
    <div className="filter-bar">
      <span className="filter-title"><SlidersHorizontal size={14}/>Filters</span>
      <Field label="From">
        <input type="date" value={filters.from} onChange={event => update({ from: event.target.value })}/>
      </Field>
      <Field label="To">
        <input type="date" value={filters.to} onChange={event => update({ to: event.target.value })}/>
      </Field>
      <Field label="Severity">
        <select value={filters.severity} onChange={event => update({ severity: event.target.value as Filters['severity'] })}>
          <option value="">All severities</option>
          <option value="flagged">Flagged</option>
          <option value="needs_review">Needs review</option>
          <option value="cleared">Cleared</option>
        </select>
      </Field>
      <Field label="Category">
        <select value={filters.category} onChange={event => update({ category: event.target.value as Filters['category'] })}>
          <option value="">All categories</option>
          <option value="none">No violation</option>
          <option value="fraud">Fraud</option>
          <option value="illegal_content">Illegal content</option>
          <option value="policy_violation">Policy violation</option>
          <option value="other">Other</option>
        </select>
      </Field>
      <Field label="Team">
        <select value={filters.team} onChange={event => update({ team: event.target.value })}>
          <option value="">All teams</option>
          <option value="none">No team (unassigned)</option>
          {organisations.map(org => <option key={org.id} value={String(org.id)}>{org.name}</option>)}
        </select>
      </Field>
      {active > 0
        ? <button type="button" className="filter-clear" onClick={() => onChange(EMPTY_FILTERS)}><X size={13}/>Clear ({active})</button>
        : null}
      {organisations.length === 0
        ? <span className="filter-hint">No transcripts are linked to a team yet — “No team” covers every transcript.</span>
        : null}
    </div>
  )
}
