import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'

// A toolbar select that shows its own name ("Period · All time"), so the
// control is labelled on screen and for screen readers (issue #67).

export type FilterOption = { value: string; label: string }

export function FilterSelect({ id, label, options, value, onChange }: { id?: string; label: string; options: FilterOption[]; value: string; onChange: (value: string) => void }) {
  return (
    <Select items={options} value={value} onValueChange={next => { if (next != null) onChange(String(next)) }}>
      <SelectTrigger id={id} aria-label={label} className="h-9 min-w-48 flex-1 bg-surface text-[15px] sm:flex-none">
        <span className="flex min-w-0 items-center gap-1.5"><span aria-hidden="true" className="text-muted-ink">{label}</span><SelectValue/></span>
      </SelectTrigger>
      <SelectContent>
        {options.map(option => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}
      </SelectContent>
    </Select>
  )
}

export default FilterSelect
