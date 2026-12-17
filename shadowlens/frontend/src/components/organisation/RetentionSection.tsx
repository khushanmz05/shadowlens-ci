import { useCallback, useEffect, useState } from 'react'
import { toast } from 'sonner'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { sendJson } from '@/lib/api'
import { errorText } from '@/lib/organisation'
import {
  changeLine, nextPurgeText, periodLabel, settingFromValue, settingLabel, settingOptions, settingValue, deleteWarning,
  type OrganisationRetention,
} from '@/lib/retention'
import { Section, SectionError } from './Section'

// Data retention per organisation (issue #58). Every member sees how long
// conversations are kept and when the next purge runs; admins change the
// period, with a warning whenever a change deletes anything.

const TERM = 'text-sm text-muted-ink'
const VALUE = 'text-[15px] text-ink'

type Props = {
  organisationId: number
  /** Changes when a team's period does: the history shown here includes it (#89). */
  revision?: number
  /** After a change: the teams' periods depend on this one. */
  onChanged?: () => Promise<void>
}

export function RetentionSection({ organisationId, revision = 0, onChanged }: Props) {
  const [policy, setPolicy] = useState<OrganisationRetention | null>(null)
  const [choice, setChoice] = useState('default')
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [warning, setWarning] = useState<string | null>(null)

  const load = useCallback(() => {
    sendJson<OrganisationRetention>(`/organisations/${organisationId}/retention`).then(
      body => { setPolicy(body); setChoice(settingValue(body.retention_days)); setLoadError('') },
      err => setLoadError(errorText(err, 'The retention policy could not be loaded')),
    )
  }, [organisationId])
  useEffect(() => { load() }, [load, revision])

  const next = settingFromValue(choice)

  async function save() {
    setBusy(true); setError('')
    try {
      const saved = await sendJson<OrganisationRetention>(`/organisations/${organisationId}/retention`, {
        method: 'PUT', body: JSON.stringify({ retention_days: next }),
      })
      setPolicy(saved)
      setChoice(settingValue(saved.retention_days))
      toast(`Conversations are now kept for ${periodLabel(saved.effective_days)}`)
      await onChanged?.()
    } finally {
      setBusy(false)
    }
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!policy) return
    setError('')
    setBusy(true)
    try {
      // Always ask the server: besides a shorter period, members whose
      // personal setting is longer than the new period lose text too.
      const query = next == null ? '' : `?days=${next}`
      const preview = await sendJson<{ conversations_to_delete: number }>(`/organisations/${organisationId}/retention/preview${query}`)
      if (preview.conversations_to_delete > 0) {
        setBusy(false)
        setWarning(deleteWarning(policy, next, preview.conversations_to_delete))
        return
      }
      await save()
    } catch (err) {
      setBusy(false)
      setError(errorText(err, 'The retention period could not be changed'))
    }
  }

  if (loadError) {
    return (
      <Section id="retention-title" title="Data retention">
        <div role="alert" className="m-4 flex flex-wrap items-center justify-between gap-2 rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">
          {loadError}
          <Button type="button" variant="secondary" size="sm" onClick={load}>Try again</Button>
        </div>
      </Section>
    )
  }
  if (!policy) {
    return <Section id="retention-title" title="Data retention"><p className="p-4 text-sm text-muted-ink">Loading…</p></Section>
  }

  const unchanged = next === policy.retention_days
  const options = settingOptions(policy)
  return (
    <Section id="retention-title" title="Data retention" description="How long ShadowLens keeps this organisation's data. Conversations go first; the findings and metrics that trends and reports need stay longer.">
      <dl className="grid gap-x-6 gap-y-3 px-4 pt-4 sm:grid-cols-3">
        <div className="grid gap-0.5">
          <dt className={TERM}>Conversation text</dt>
          <dd className={VALUE}><span className="font-bold">{periodLabel(policy.effective_days)}</span>{policy.source === 'default' ? ' (system default)' : ''}</dd>
        </div>
        <div className="grid gap-0.5">
          <dt className={TERM}>Findings and metrics</dt>
          <dd className={VALUE}><span className="font-bold">{periodLabel(policy.findings_retention_days)}</span>, then the whole record is deleted</dd>
        </div>
        <div className="grid gap-0.5">
          <dt className={TERM}>Next purge</dt>
          <dd className={`${VALUE} tabular-nums`}>{nextPurgeText(policy)}</dd>
        </div>
      </dl>
      <p className="px-4 pt-3 text-sm text-pretty text-muted-ink">Periods count from the upload date. A team's period, or a member's personal setting for their own conversations, can only shorten it.</p>

      {policy.can_change ? (
        <form onSubmit={submit} className="mt-4 grid gap-1.5 border-t border-hairline px-4 pt-4">
          <label htmlFor="retention-period" className="text-sm font-bold text-ink">Keep conversation text for</label>
          <div className="flex flex-wrap gap-2">
            <Select items={options} value={choice} onValueChange={value => { if (value) setChoice(String(value)) }}>
              <SelectTrigger id="retention-period" aria-describedby="retention-hint" className="h-9 min-w-56 bg-surface text-[15px]"><SelectValue/></SelectTrigger>
              <SelectContent>{options.map(option => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}</SelectContent>
            </Select>
            <Button type="submit" variant="secondary" disabled={busy || unchanged}>{busy ? 'Saving…' : 'Save period'}</Button>
          </div>
          <p id="retention-hint" className="text-sm text-muted-ink">From {periodLabel(policy.min_days)} to {periodLabel(policy.max_days)}. It applies from the next purge.</p>
        </form>
      ) : (
        <p className="mt-4 border-t border-hairline px-4 pt-3 text-sm text-muted-ink">Only organisation admins can change the period.</p>
      )}
      <SectionError message={error}/>

      <div className="mt-5 border-t border-hairline px-4 pt-3">
        <h3 className="text-[15px] font-bold text-ink">Changes</h3>
        <p className="text-sm text-muted-ink">Every change to the period, or to a team's, is recorded.</p>
      </div>
      {policy.history.length === 0
        ? <p className="px-4 pt-1 pb-4 text-sm text-muted-ink">No changes yet: the system default has always applied.</p>
        : (
          <ul aria-label="Retention changes" className="grid gap-1 px-4 pt-2 pb-4">
            {policy.history.map(change => <li key={change.id} className="text-sm text-ink tabular-nums">{changeLine(change, policy.default_days)}</li>)}
          </ul>
        )}

      <ConfirmDialog
        open={warning != null}
        onOpenChange={open => { if (!open) setWarning(null) }}
        title="Delete conversations at the next purge?"
        description={warning}
        confirmLabel={`Change to ${settingLabel(next, policy.default_days)}`}
        destructive
        onConfirm={async () => { await save(); setWarning(null) }}
      />
    </Section>
  )
}

export default RetentionSection
