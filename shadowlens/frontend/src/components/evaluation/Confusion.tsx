import { useState } from 'react'
import { Section } from '@/components/organisation/Section'
import { useApi } from '@/hooks/useApi'
import { answerLabel, FIELDS, type Cells, type Field } from '@/lib/evaluation'
import { cn } from '@/lib/utils'
import { SampleLink } from './shared'

// One confusion matrix (issues #94, #95). A cell with samples is a button that
// lists them underneath. Right answers are on the diagonal, outlined.

export function Confusion({ runId, field }: { runId: number; field: Field }) {
  const { data: cells, error } = useApi<Cells>(`/evaluation/runs/${runId}/confusion/${field}`)
  const [open, setOpen] = useState<[string, string] | null>(null)
  const labels = cells ? Object.keys(cells) : []
  const names = cells && open ? cells[open[0]][open[1]] : []
  const listId = `cell-${field}`

  function cell(gold: string, predicted: string, count: number) {
    const chosen = open?.[0] === gold && open[1] === predicted
    const box = cn('grid h-10 w-full min-w-16 place-items-center rounded-lg border tabular-nums', gold === predicted ? 'border-field-edge' : 'border-transparent')
    if (count === 0) return <span className={cn(box, 'text-muted-ink')}>0</span>
    return (
      <button
        type="button"
        aria-expanded={chosen}
        aria-controls={chosen ? listId : undefined}
        aria-label={`${count} labelled ${answerLabel(field, gold)}, answered ${answerLabel(field, predicted)}`}
        onClick={() => setOpen(chosen ? null : [gold, predicted])}
        className={cn(box, 'cursor-pointer font-bold outline-none focus-visible:ring-2 focus-visible:ring-focus focus-visible:ring-offset-2', chosen ? 'bg-shell text-on-dark' : 'bg-ground text-ink hover:bg-hairline')}
      >
        {count}
      </button>
    )
  }

  return (
    <Section id={`confusion-${field}`} title={`${FIELDS[field]}: labels and answers`} description="Rows are the labels, columns the answers. Outlined cells are right. Choose a number to see its transcripts.">
      {error && <p role="alert" className="p-4 text-sm text-flagged-ink">{error}</p>}
      {cells && (
        <div role="region" aria-label={`${FIELDS[field]} matrix`} tabIndex={0} className="overflow-x-auto p-4 outline-none focus-visible:ring-2 focus-visible:ring-focus focus-visible:ring-inset">
          <table className="border-separate border-spacing-1 text-[15px]">
            <thead>
              <tr>
                <th scope="col" className="pr-3 text-left align-bottom text-[13px] font-bold text-muted-ink">Label</th>
                {labels.map(label => <th key={label} scope="col" className="min-w-16 px-1 pb-1 align-bottom text-[13px] font-bold text-muted-ink">{answerLabel(field, label)}</th>)}
              </tr>
            </thead>
            <tbody>
              {labels.map(gold => (
                <tr key={gold}>
                  <th scope="row" className="pr-3 text-left text-[13px] font-bold whitespace-nowrap text-muted-ink">{answerLabel(field, gold)}</th>
                  {labels.map(predicted => <td key={predicted} className="p-0">{cell(gold, predicted, cells[gold][predicted].length)}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {open && names.length > 0 && (
        <div id={listId} className="grid gap-2 border-t border-hairline p-4">
          <p className="text-sm text-muted-ink">Labelled {answerLabel(field, open[0])}, answered {answerLabel(field, open[1])}:</p>
          <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-[15px]">{names.map(name => <li key={name}><SampleLink runId={runId} name={name}/></li>)}</ul>
        </div>
      )}
    </Section>
  )
}

export default Confusion
