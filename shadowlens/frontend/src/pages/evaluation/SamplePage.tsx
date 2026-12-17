import { useParams } from 'react-router-dom'
import { BackLink, Facts } from '@/components/evaluation/shared'
import PageHeader from '@/components/layout/PageHeader'
import { Section } from '@/components/organisation/Section'
import { ErrorState, TableSkeleton } from '@/components/states'
import { useApi } from '@/hooks/useApi'
import { answerLabel, CLASSIFIERS, FIELDS, percent, type Field, type Prediction, type Probabilities, type SampleView } from '@/lib/evaluation'

const NAMES = Object.keys(FIELDS) as Field[]

/** One answer (or the label itself), with how it compares to the label. */
function Answers({ prediction, probabilities, gold }: { prediction: Prediction; probabilities?: Probabilities; gold?: Prediction }) {
  const notes = (field: Field) => [
    gold && (prediction[field] === gold[field] ? 'Same as the label' : `Label: ${answerLabel(field, gold[field])}`),
    probabilities && field !== 'usage_quality' && `Probability given: ${percent(probabilities[field])}`,
  ].filter(Boolean)
  return (
    <Facts items={NAMES.map((field): [string, React.ReactNode] => [FIELDS[field], (
      <>
        {answerLabel(field, prediction[field])}
        {notes(field).map(note => <span key={String(note)} className="block text-[13px] font-normal text-muted-ink">{note}</span>)}
      </>
    )])}/>
  )
}

function Parts({ parts }: { parts: SampleView['answers'][number]['parts'] }) {
  return (
    <div className="grid gap-2 border-t border-hairline p-4">
      <p className="text-sm text-muted-ink">Read in {parts.length} parts, then combined:</p>
      {parts.map((part, i) => (
        <details key={i} className="rounded-lg bg-ground">
          <summary className="cursor-pointer rounded-lg px-3 py-2 text-[15px] font-bold text-ink outline-none focus-visible:ring-2 focus-visible:ring-focus">Part {i + 1}</summary>
          <Answers prediction={part.prediction} probabilities={part.probabilities}/>
          {part.text != null && <pre className="max-h-80 overflow-auto px-4 pb-4 font-sans text-sm whitespace-pre-wrap break-words text-ink">{part.text}</pre>}
        </details>
      ))}
    </div>
  )
}

export function SamplePage() {
  const { id, name } = useParams()
  const { data: sample, error, reload } = useApi<SampleView>(`/evaluation/runs/${encodeURIComponent(id ?? '')}/samples/${encodeURIComponent(name ?? '')}`)
  const back = <BackLink to={`/evaluation/runs/${id}`}>Run {id}</BackLink>
  if (error) return <>{back}<ErrorState message={error} onRetry={reload}/></>
  if (!sample) return <>{back}<TableSkeleton columns={3}/></>
  return (
    <>
      {back}
      <PageHeader title={sample.name} description="A labelled test transcript, with the answer of every classifier version that read it."/>
      {sample.error && <p className="rounded-[10px] border border-hairline bg-surface p-4 text-[15px] break-words text-ink">No answer in this run: {sample.error}</p>}
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 xl:grid-cols-2">
        <div className="grid grid-cols-[minmax(0,1fr)] gap-5">
          <Section id="gold-title" title="Label" description="What a person decided."><Answers prediction={sample.gold}/></Section>
          {sample.answers.map(answer => (
            <Section key={`${answer.classifier}-${answer.version_id}`} id={`answer-${answer.classifier}-${answer.version_id}`} title={CLASSIFIERS[answer.classifier]} description={`Version ${answer.version_name} (${answer.version_id})`}>
              <Answers prediction={answer.prediction} probabilities={answer.probabilities} gold={sample.gold}/>
              {answer.parts.length > 0 && <Parts parts={answer.parts}/>}
            </Section>
          ))}
        </div>
        <Section id="text-title" title="Transcript">
          {sample.text == null
            ? <p className="p-4 text-[15px] text-muted-ink">{sample.text_unavailable}.</p>
            : <pre tabIndex={0} aria-labelledby="text-title" className="max-h-[48rem] overflow-auto p-4 font-sans text-[15px] leading-relaxed whitespace-pre-wrap break-words text-ink outline-none focus-visible:ring-2 focus-visible:ring-focus focus-visible:ring-inset">{sample.text}</pre>}
        </Section>
      </div>
    </>
  )
}

export default SamplePage
