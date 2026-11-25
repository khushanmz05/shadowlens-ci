import { X } from 'lucide-react'
import { HAZARDS } from '@/components/HazardLabel'
import { Button } from '@/components/ui/button'
import { FilterSelect as Filter, type FilterOption as Option } from '@/components/FilterSelect'
import { INCIDENT_PERIODS, PERIOD_LABELS, type IncidentParams, type IncidentPeriod } from '@/lib/incidents'
import { HAZARD_KEYS } from '@/lib/transcriptList'

// Period and hazard filters for Incidents (issue #67): every control labelled,
// values kept in the URL by the page.

const ALL = 'all'
/** The Period trigger's id: focus returns there after Clear filters removes the button (WCAG 2.4.3). */
export const PERIOD_FILTER_ID = 'incident-period-filter'
export const focusPeriodFilter = () => requestAnimationFrame(() => document.getElementById(PERIOD_FILTER_ID)?.focus())
const PERIOD_OPTIONS: Option[] = INCIDENT_PERIODS.map(period => ({ value: String(period), label: PERIOD_LABELS[period] }))
const HAZARD_OPTIONS: Option[] = [{ value: ALL, label: 'All hazards' }, ...HAZARD_KEYS.map(key => ({ value: key, label: HAZARDS[key].label }))]

export function IncidentToolbar({ params, onChange }: { params: IncidentParams; onChange: (patch: Partial<IncidentParams>) => void }) {
  const active = (params.period !== 'all' ? 1 : 0) + (params.hazard ? 1 : 0)
  return (
    <div role="search" aria-label="Incidents" className="flex flex-wrap items-center gap-2 rounded-[10px] border border-hairline bg-surface p-3">
      <Filter
        id={PERIOD_FILTER_ID}
        label="Period"
        options={PERIOD_OPTIONS}
        value={String(params.period)}
        onChange={value => onChange({ period: (value === ALL ? 'all' : Number(value)) as IncidentPeriod })}
      />
      <Filter label="Hazard" options={HAZARD_OPTIONS} value={params.hazard || ALL} onChange={value => onChange({ hazard: value === ALL ? '' : value })}/>
      {active > 0 && (
        <Button variant="ghost" onClick={() => { onChange({ period: 'all', hazard: '' }); focusPeriodFilter() }}>
          <X aria-hidden="true"/>Clear filters ({active})
        </Button>
      )}
    </div>
  )
}

export default IncidentToolbar
