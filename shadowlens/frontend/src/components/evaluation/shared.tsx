import { ArrowLeft } from 'lucide-react'
import { Link } from 'react-router-dom'

// Small pieces shared by the evaluation pages (issue #95).

const LINK = 'rounded font-bold text-ink underline-offset-4 hover:text-shell hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus'

export function TextLink({ to, children }: { to: string; children: React.ReactNode }) {
  return <Link to={to} className={LINK}>{children}</Link>
}

export function SampleLink({ runId, name }: { runId: number; name: string }) {
  return <TextLink to={`/evaluation/runs/${runId}/samples/${encodeURIComponent(name)}`}>{name}</TextLink>
}

export function BackLink({ to, children }: { to: string; children: React.ReactNode }) {
  return <Link to={to} className={`inline-flex items-center gap-2 justify-self-start text-sm ${LINK}`}><ArrowLeft aria-hidden="true" size={16}/>{children}</Link>
}

/** Names and their values, for a section's key facts. */
export function Facts({ items }: { items: [string, React.ReactNode][] }) {
  return (
    <dl className="grid gap-x-8 gap-y-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
      {items.map(([name, value]) => (
        <div key={name} className="grid content-start gap-0.5">
          <dt className="text-[13px] text-muted-ink">{name}</dt>
          <dd className="text-[15px] font-bold break-words text-ink tabular-nums">{value}</dd>
        </div>
      ))}
    </dl>
  )
}
