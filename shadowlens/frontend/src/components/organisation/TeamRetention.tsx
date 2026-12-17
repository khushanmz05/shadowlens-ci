import { useCallback, useEffect, useState } from 'react'
import { toast } from 'sonner'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { sendJson } from '@/lib/api'
import { errorText } from '@/lib/organisation'
import {
  periodLabel, settingFromValue, settingValue, teamDeleteWarning, teamSettingOptions, type OrganisationRetention,
} from '@/lib/retention'
import { teamPeriodLine, type Team } from '@/lib/teams'
import { SectionError } from './Section'

// A team's retention period (issue #89), open under its row. Like the
// organisation's, it asks first whenever the change would delete anything.

type Props = { organisationId: number; team: Team; onSaved: () => Promise<void>; onClose: () => void }

export function TeamRetention({ organisationId, team, onSaved, onClose }: Props) {
  const [policy, setPolicy] = useState<OrganisationRetention | null>(null)
  const [choice, setChoice] = useState(settingValue(team.retention_days))
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [warning, setWarning] = useState<string | null>(null)
  const url = `/organisations/${organisationId}/teams/${team.id}/retention`

  const load = useCallback(() => {
    sendJson<OrganisationRetention>(`/organisations/${organisationId}/retention`).then(
      body => { setPolicy(body); setError('') },
      err => setError(errorText(err, 'The periods could not be loaded')),
    )
  }, [organisationId])
  useEffect(() => { load() }, [load])

  const next = settingFromValue(choice)

  async function save() {
    const saved = await sendJson<Team>(url, { method: 'PUT', body: JSON.stringify({ retention_days: next }) })
    toast(`${saved.name}: ${teamPeriodLine(saved)}`)
    await onSaved()
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!policy) return
    setError('')
    setBusy(true)
    try {
      const preview = await sendJson<{ conversations_to_delete: number }>(`${url}/preview${next == null ? '' : `?days=${next}`}`)
      if (preview.conversations_to_delete > 0) {
        setWarning(teamDeleteWarning(policy, team.name, next, preview.conversations_to_delete))
      } else {
        await save()
        onClose()
      }
    } catch (err) {
      setError(errorText(err, 'The retention period could not be changed'))
    } finally {
      setBusy(false)
    }
  }

  if (!policy) {
    return error
      ? (
        <div role="alert" className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">
          {error}
          <Button type="button" variant="secondary" size="sm" onClick={load}>Try again</Button>
        </div>
      )
      : <p className="text-sm text-muted-ink">Loading…</p>
  }

  const options = teamSettingOptions(policy, team.retention_days)
  const inputId = `team-retention-${team.id}`
  return (
    <form onSubmit={submit} onKeyDown={event => { if (event.key === 'Escape' && !event.defaultPrevented) onClose() }} className="grid gap-1.5">
      <label htmlFor={inputId} className="text-sm font-bold text-ink">Keep {team.name}’s conversation text for</label>
      <div className="flex flex-wrap gap-2">
        <Select items={options} value={choice} onValueChange={value => { if (value) setChoice(String(value)) }}>
          <SelectTrigger id={inputId} aria-describedby={`${inputId}-hint`} className="h-9 min-w-56 bg-surface text-[15px]"><SelectValue/></SelectTrigger>
          <SelectContent>{options.map(option => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}</SelectContent>
        </Select>
        <Button type="submit" variant="secondary" disabled={busy || next === team.retention_days}>{busy ? 'Saving…' : 'Save period'}</Button>
        <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
      </div>
      <p id={`${inputId}-hint`} className="text-sm text-pretty text-muted-ink">
        It can only shorten the organisation’s period, {periodLabel(policy.effective_days)}: a longer one has no effect. It applies from the next purge, to transcripts uploaded while their author was in this team.
      </p>
      <SectionError message={error}/>
      <ConfirmDialog
        open={warning != null}
        onOpenChange={open => { if (!open) setWarning(null) }}
        title="Delete conversations at the next purge?"
        description={warning}
        confirmLabel={next == null ? 'Use the organisation’s period' : `Change to ${periodLabel(next)}`}
        destructive
        onConfirm={async () => { await save(); setWarning(null); onClose() }}
      />
    </form>
  )
}

export default TeamRetention
