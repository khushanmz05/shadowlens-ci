import { useEffect, useRef, useState } from 'react'
import { Search, X } from 'lucide-react'
import { HAZARDS } from '@/components/HazardLabel'
import { LEVEL_LABELS } from '@/components/LevelBadge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { teamFilterOptions, type Team } from '@/lib/teams'
import { HAZARD_KEYS, activeFilterCount, type ListParams } from '@/lib/transcriptList'

// Search and filters for the Transcripts list (issue #67): one toolbar, every
// control labelled, values kept in the URL by the page.

const ALL = 'all'
type Option = { value: string; label: string }

const LEVEL_OPTIONS: Option[] = [{ value: ALL, label: 'All levels' }, ...(['flagged', 'needs_review', 'cleared'] as const).map(level => ({ value: level, label: LEVEL_LABELS[level] }))]
const HAZARD_OPTIONS: Option[] = [{ value: ALL, label: 'All hazards' }, ...HAZARD_KEYS.map(key => ({ value: key, label: HAZARDS[key].label }))]
const VERDICT_OPTIONS: Option[] = [
  { value: ALL, label: 'Any verdict' },
  { value: 'none', label: 'No verdict' },
  { value: 'confirmed', label: 'Confirmed incident' },
  { value: 'false_alarm', label: 'False alarm' },
]

function Filter({ label, options, value, onChange }: { label: string; options: Option[]; value: string; onChange: (value: string) => void }) {
  return (
    <Select items={options} value={value || ALL} onValueChange={next => onChange(next === ALL || next == null ? '' : String(next))}>
      <SelectTrigger aria-label={label} className="h-9 min-w-36 flex-1 bg-surface text-[15px] sm:flex-none"><SelectValue/></SelectTrigger>
      <SelectContent>
        {options.map(option => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}
      </SelectContent>
    </Select>
  )
}

export function TranscriptToolbar({ params, teams, onChange }: { params: ListParams; teams: Team[]; onChange: (patch: Partial<ListParams>) => void }) {
  // Search is typed locally and written to the URL after a short pause.
  const [query, setQuery] = useState(params.q)
  const latest = useRef(params.q)
  useEffect(() => { latest.current = params.q; setQuery(params.q) }, [params.q])
  useEffect(() => {
    const trimmed = query.trim()
    if (trimmed === latest.current) return
    const timer = setTimeout(() => onChange({ q: trimmed }), 250)
    return () => clearTimeout(timer)
  }, [query, onChange])

  const active = activeFilterCount(params)
  return (
    <div role="search" aria-label="Transcripts" className="flex flex-wrap items-center gap-2 rounded-[10px] border border-hairline bg-surface p-3">
      <div className="relative w-full min-w-0 sm:w-auto sm:min-w-52 sm:flex-1">
        <Search aria-hidden="true" size={16} className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-muted-ink"/>
        <Input
          type="search"
          aria-label="Search file names"
          placeholder="Search file names"
          value={query}
          onChange={event => setQuery(event.target.value)}
          className="h-9 bg-surface pl-8 text-[15px]"
        />
      </div>
      <Filter label="Level" options={LEVEL_OPTIONS} value={params.level} onChange={level => onChange({ level: level as ListParams['level'] })}/>
      <Filter label="Hazard" options={HAZARD_OPTIONS} value={params.hazard} onChange={hazard => onChange({ hazard })}/>
      <Filter label="Verdict" options={VERDICT_OPTIONS} value={params.verdict} onChange={verdict => onChange({ verdict: verdict as ListParams['verdict'] })}/>
      {/* Only once the organisation has teams (or a team is already chosen in the URL). */}
      {(teams.length > 0 || params.team) && <Filter label="Team" options={teamFilterOptions(teams)} value={params.team} onChange={team => onChange({ team })}/>}
      <div className="flex w-full items-center gap-1.5 text-sm text-muted-ink sm:w-auto">
        <span aria-hidden="true">Received</span>
        <Input type="date" aria-label="Received from" value={params.from} max={params.to || undefined} onChange={event => onChange({ from: event.target.value })} className="h-9 min-w-0 flex-1 bg-surface text-[15px] tabular-nums sm:w-auto sm:flex-none"/>
        <span aria-hidden="true">–</span>
        <Input type="date" aria-label="Received to" value={params.to} min={params.from || undefined} onChange={event => onChange({ to: event.target.value })} className="h-9 min-w-0 flex-1 bg-surface text-[15px] tabular-nums sm:w-auto sm:flex-none"/>
      </div>
      {active > 0 && (
        <Button variant="ghost" onClick={() => onChange({ q: '', level: '', hazard: '', verdict: '', team: '', from: '', to: '' })}>
          <X aria-hidden="true"/>Clear filters ({active})
        </Button>
      )}
    </div>
  )
}

export default TranscriptToolbar
