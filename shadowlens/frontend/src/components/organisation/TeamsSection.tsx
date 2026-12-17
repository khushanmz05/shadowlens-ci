import { useRef, useState } from 'react'
import { Plus } from 'lucide-react'
import { toast } from 'sonner'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { sendJson } from '@/lib/api'
import { cleanName, errorText } from '@/lib/organisation'
import { deleteTeamText, teamLine, teamPeriodLine, type Team } from '@/lib/teams'
import { Section, SectionError } from './Section'
import TeamRetention from './TeamRetention'

// Teams inside the organisation (issue #56). Every member sees them; admins
// add, rename and delete them, and can give one a shorter retention period
// (#89). Members are put in a team under Members.

const focusLater = (id: string) => setTimeout(() => (document.getElementById(id) ?? document.getElementById('teams-title'))?.focus(), 0)

type Props = { organisationId: number; teams: Team[]; isAdmin: boolean; onChanged: () => Promise<void> }

export function TeamsSection({ organisationId, teams, isAdmin, onChanged }: Props) {
  const [name, setName] = useState('')
  const [error, setError] = useState('')
  const [adding, setAdding] = useState(false)
  const [renaming, setRenaming] = useState(false)
  const [editing, setEditing] = useState<number | null>(null)
  const [draft, setDraft] = useState('')
  // The team whose retention period is open under its row, one at a time.
  const [openRetention, setOpenRetention] = useState<number | null>(null)
  const newInput = useRef<HTMLInputElement>(null)

  async function add(event: React.FormEvent) {
    event.preventDefault()
    if (!cleanName(name)) return
    setAdding(true); setError('')
    try {
      const created = await sendJson<Team>(`/organisations/${organisationId}/teams`, { method: 'POST', body: JSON.stringify({ name: cleanName(name) }) })
      toast(`${created.name} was added. Choose its members under Members.`)
      setName('')
      await onChanged()
      newInput.current?.focus()
    } catch (err) {
      setError(errorText(err, 'The team could not be added'))
    } finally {
      setAdding(false)
    }
  }

  function startRename(team: Team) {
    setError(''); setEditing(team.id); setDraft(team.name)
  }

  function stopRename(team: Team) {
    setEditing(null); setError('')
    focusLater(`rename-team-${team.id}`)
  }

  async function rename(event: React.FormEvent, team: Team) {
    event.preventDefault()
    if (!cleanName(draft) || cleanName(draft) === team.name) { stopRename(team); return }
    setRenaming(true); setError('')
    try {
      const saved = await sendJson<Team>(`/organisations/${organisationId}/teams/${team.id}`, { method: 'PATCH', body: JSON.stringify({ name: cleanName(draft) }) })
      toast(`Renamed to ${saved.name}`)
      await onChanged()
      stopRename(team)
    } catch (err) {
      setError(errorText(err, 'The team could not be renamed'))
    } finally {
      setRenaming(false)
    }
  }

  async function remove(team: Team) {
    // Errors stay in the dialog.
    await sendJson(`/organisations/${organisationId}/teams/${team.id}`, { method: 'DELETE' })
    toast(`${team.name} was deleted`)
    await onChanged()
    focusLater('teams-title')
  }

  return (
    <Section
      page
      id="teams-title"
      title="Teams"
      description="Groups of members, such as Sales or Engineering. A transcript keeps the team its uploader was in when it was uploaded; the Transcripts filter and Usage trends use it."
    >
      <SectionError message={error}/>
      {isAdmin && (
        <form onSubmit={add} className="grid gap-1.5 border-b border-hairline p-4">
          <label htmlFor="new-team-name" className="text-sm font-bold text-ink">New team</label>
          <div className="flex flex-wrap gap-2">
            <Input ref={newInput} id="new-team-name" value={name} maxLength={60} onChange={event => setName(event.target.value)} placeholder="For example, Sales" aria-describedby="new-team-hint" className="h-9 min-w-0 flex-1 text-[15px]"/>
            <Button type="submit" variant="secondary" disabled={adding || !cleanName(name)}><Plus aria-hidden="true"/>Add team</Button>
          </div>
          <p id="new-team-hint" className="text-sm text-muted-ink">1 to 60 characters, unique in this organisation.</p>
        </form>
      )}
      {teams.length === 0
        ? <p className="px-4 py-4 text-sm text-pretty text-muted-ink">{isAdmin ? 'No teams yet. Until members are in one, every transcript has no team.' : 'No teams yet. Admins create them here.'}</p>
        : (
          <ul aria-labelledby="teams-title" className="divide-y divide-hairline">
            {teams.map(team => (
              <li key={team.id} className="flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3">
                {editing === team.id
                  ? (
                    <form onSubmit={event => rename(event, team)} onKeyDown={event => { if (event.key === 'Escape') stopRename(team) }} className="flex min-w-0 flex-1 flex-wrap gap-2">
                      <Input autoFocus value={draft} maxLength={60} aria-label={`New name for ${team.name}`} onChange={event => setDraft(event.target.value)} className="h-9 min-w-0 flex-1 text-[15px]"/>
                      <Button type="submit" variant="secondary" disabled={renaming || !cleanName(draft)}>{renaming ? 'Saving…' : 'Save'}</Button>
                      <Button type="button" variant="ghost" onClick={() => stopRename(team)}>Cancel</Button>
                    </form>
                  )
                  : (
                    <>
                      <div className="min-w-0 flex-1 basis-full sm:basis-0">
                        <p className="truncate font-bold text-ink">{team.name}</p>
                        <p className="text-sm text-muted-ink tabular-nums">{teamLine(team)}</p>
                        <p className="text-sm text-pretty text-muted-ink">{teamPeriodLine(team)}</p>
                      </div>
                      {isAdmin && (
                        <div className="flex flex-wrap gap-2">
                          <Button
                            id={`retention-team-${team.id}`}
                            type="button"
                            variant="secondary"
                            aria-expanded={openRetention === team.id}
                            aria-controls={openRetention === team.id ? `team-retention-panel-${team.id}` : undefined}
                            aria-label={`Retention of ${team.name}`}
                            onClick={() => setOpenRetention(open => open === team.id ? null : team.id)}
                          >
                            Retention
                          </Button>
                          <Button id={`rename-team-${team.id}`} type="button" variant="secondary" aria-label={`Rename ${team.name}`} onClick={() => startRename(team)}>Rename</Button>
                          <ConfirmDialog
                            title={`Delete ${team.name}?`}
                            description={deleteTeamText(team)}
                            confirmLabel="Delete team"
                            destructive
                            onConfirm={() => remove(team)}
                            trigger={<Button variant="secondary" aria-label={`Delete ${team.name}`}>Delete</Button>}
                          />
                        </div>
                      )}
                      {isAdmin && openRetention === team.id && (
                        <div id={`team-retention-panel-${team.id}`} className="basis-full rounded-md bg-ground p-3">
                          <TeamRetention
                            organisationId={organisationId}
                            team={team}
                            onSaved={onChanged}
                            onClose={() => { setOpenRetention(null); focusLater(`retention-team-${team.id}`) }}
                          />
                        </div>
                      )}
                    </>
                  )}
              </li>
            ))}
          </ul>
        )}
    </Section>
  )
}

export default TeamsSection
