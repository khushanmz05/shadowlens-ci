import { useSearchParams } from 'react-router-dom'
import FilterSelect from '@/components/FilterSelect'
import { Section } from '@/components/organisation/Section'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/useApi'
import { answerLabel, CATEGORIES, disagreementQuery, FIELDS, LENGTHS, QUALITIES, SURENESS, wrongText, type Disagreement } from '@/lib/evaluation'
import { SampleLink } from './shared'

// The transcripts a run got wrong (issues #94, #95). Filters are kept in the
// address, so a filtered list can be shared and survives going back.

const ANY = { value: 'all', label: 'Any' }
const FILTERS = [
  { name: 'field', label: 'Wrong on', options: [ANY, ...Object.entries(FIELDS).map(([value, label]) => ({ value, label }))] },
  { name: 'category', label: 'Category', options: [ANY, ...CATEGORIES.map(value => ({ value, label: answerLabel('illegal_request', value) }))] },
  { name: 'quality', label: 'Quality', options: [ANY, ...QUALITIES.map(value => ({ value, label: answerLabel('usage_quality', value) }))] },
  { name: 'length', label: 'Length', options: LENGTHS },
  { name: 'sure', label: 'How sure', options: SURENESS },
]

export function Disagreements({ runId, answered }: { runId: number; answered: number }) {
  const [params, setParams] = useSearchParams()
  const { data: found, error, stale } = useApi<Disagreement[]>(`/evaluation/runs/${runId}/disagreements${disagreementQuery(params)}`)
  const filtered = FILTERS.some(f => params.has(f.name))

  function choose(name: string, value: string) {
    setParams(previous => {
      const next = new URLSearchParams(previous)
      if (value === 'all') next.delete(name)
      else next.set(name, value)
      return next
    }, { replace: true })
  }

  return (
    <Section id="wrong-title" title="Where it disagrees with the labels" description="Category and quality match the label or the answer. Usage quality has no “how sure”.">
      <div className="flex flex-wrap gap-2 p-4">
        {FILTERS.map(f => {
          const value = params.get(f.name) ?? 'all'
          return <FilterSelect key={f.name} label={f.label} options={f.options} value={f.options.some(o => o.value === value) ? value : 'all'} onChange={next => choose(f.name, next)}/>
        })}
        {filtered && <Button variant="ghost" onClick={() => setParams({}, { replace: true })}>Clear filters</Button>}
      </div>
      {error && <p role="alert" className="px-4 pb-4 text-sm text-flagged-ink">{error}</p>}
      {found && !error && (
        <div aria-busy={stale}>
          <p aria-live="polite" className="px-4 pb-3 text-sm text-muted-ink tabular-nums">{found.length} of {answered} transcripts{filtered ? ' match' : ''}</p>
          <ul className="divide-y divide-hairline border-t border-hairline">
            {found.map(s => (
              <li key={s.name} className="grid gap-x-6 gap-y-1 px-4 py-3 text-[15px] sm:grid-cols-[14rem_minmax(0,1fr)]">
                <div>
                  <SampleLink runId={runId} name={s.name}/>
                  {s.chars != null && <p className="text-[13px] text-muted-ink tabular-nums">{s.chars.toLocaleString('en-GB')} characters</p>}
                </div>
                <ul className="grid gap-0.5 text-ink">{s.wrong.map(w => <li key={w.field}>{wrongText(w)}</li>)}</ul>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Section>
  )
}

export default Disagreements
