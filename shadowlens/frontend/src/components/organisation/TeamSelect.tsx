import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { memberTeamOptions, type Team } from '@/lib/teams'

// A member's team (issue #56): "No team" or one of the organisation's teams.
export function TeamSelect({ id, value, teams, label, disabled, onChange }: { id?: string; value: number | null | undefined; teams: Team[]; label: string; disabled?: boolean; onChange: (teamId: number | null) => void }) {
  const options = memberTeamOptions(teams)
  return (
    <Select items={options} disabled={disabled} value={value == null ? 'none' : String(value)} onValueChange={next => { if (next) onChange(next === 'none' ? null : Number(next)) }}>
      <SelectTrigger id={id} aria-label={label} className="h-9 w-full min-w-0 bg-surface text-[15px] sm:w-40"><SelectValue/></SelectTrigger>
      <SelectContent>
        {options.map(option => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}
      </SelectContent>
    </Select>
  )
}

export default TeamSelect
