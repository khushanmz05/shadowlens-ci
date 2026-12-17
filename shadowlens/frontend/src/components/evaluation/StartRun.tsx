import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import ConfirmDialog from '@/components/ConfirmDialog'
import FilterSelect from '@/components/FilterSelect'
import { Section, SectionError } from '@/components/organisation/Section'
import { Button } from '@/components/ui/button'
import { useApi } from '@/hooks/useApi'
import { sendJson } from '@/lib/api'
import { CLASSIFIERS, confirmText, planText, type Classifier, type Options, type Plan } from '@/lib/evaluation'

// Starting a run (issue #95). The expected calls and cost are shown first; a
// run that costs money also asks. The backend checks both values again.

export function StartRun({ options }: { options: Options }) {
  const navigate = useNavigate()
  const [dataset, setDataset] = useState(options.datasets[0] ?? '')
  const [classifier, setClassifier] = useState<Classifier>('jev')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const { data: plan, error: planError, stale, reload } = useApi<Plan>(`/evaluation/plan?dataset=${encodeURIComponent(dataset)}&classifier=${classifier}`)
  const ready = plan != null && !stale

  async function start() {
    if (!plan) return
    try {
      const { id } = await sendJson<{ id: number }>('/evaluation/runs', {
        method: 'POST',
        body: JSON.stringify({ dataset, classifier, calls: plan.calls, estimated_cost_usd: plan.estimated_cost_usd }),
      })
      navigate(`/evaluation/runs/${id}`)
    } catch (err) {
      reload()
      throw err
    }
  }

  async function startFree() {
    setError('')
    setBusy(true)
    try {
      await start()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The run could not start')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Section id="start-title" title="Start a run" description={`Measures one classifier on one dataset, with classifier version ${options.version_name}.`}>
      <SectionError message={error || planError}/>
      <div className="flex flex-wrap items-center gap-2 px-4 pt-4">
        <FilterSelect label="Dataset" value={dataset} onChange={value => { setDataset(value); setError('') }} options={options.datasets.map(id => ({ value: id, label: id }))}/>
        <FilterSelect label="Classifier" value={classifier} onChange={value => { setClassifier(value as Classifier); setError('') }} options={options.classifiers.map(id => ({ value: id, label: CLASSIFIERS[id] }))}/>
        {ready && plan.calls > 0
          ? (
            <ConfirmDialog
              title={plan.estimated_cost_usd == null ? 'Start a paid run at an unknown cost?' : 'Start a paid run?'}
              description={confirmText(plan, classifier, dataset)}
              confirmLabel={`Start and pay for ${plan.calls} call${plan.calls === 1 ? '' : 's'}`}
              onConfirm={start}
              trigger={<Button>Start run…</Button>}
            />
          )
          : <Button disabled={!ready || busy} onClick={() => void startFree()}>{busy ? 'Starting…' : 'Start run'}</Button>}
      </div>
      <p aria-live="polite" className="px-4 pt-2 pb-4 text-sm text-pretty text-muted-ink tabular-nums">
        {ready ? planText(plan) : planError ? 'This run cannot start.' : 'Working out the calls and cost…'}
      </p>
    </Section>
  )
}

export default StartRun
