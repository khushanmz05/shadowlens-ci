import { useState } from 'react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { sendJson } from '@/lib/api'
import { cleanName, errorText, type OrganisationDetails } from '@/lib/organisation'
import { Section, SectionError } from './Section'

export function RenameSection({ organisationId, name, onChanged }: { organisationId: number; name: string; onChanged: () => Promise<void> }) {
  const [value, setValue] = useState(name)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  // Compared the way the server stores names, so "Acme  Legal" is no change.
  const unchanged = !cleanName(value) || cleanName(value) === name

  async function save(event: React.FormEvent) {
    event.preventDefault()
    if (unchanged) return
    setBusy(true); setError('')
    try {
      const saved = await sendJson<OrganisationDetails>(`/organisations/${organisationId}`, { method: 'PATCH', body: JSON.stringify({ name: cleanName(value) }) })
      toast(`Renamed to ${saved.name}`)
      await onChanged()
    } catch (err) {
      setError(errorText(err, 'The organisation could not be renamed'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Section id="name-title" title="Name">
      <SectionError message={error}/>
      <form onSubmit={save} className="grid gap-1.5 p-4">
        <label htmlFor="organisation-name" className="text-sm font-bold text-ink">Organisation name</label>
        <div className="flex flex-wrap gap-2">
          <Input id="organisation-name" value={value} maxLength={100} onChange={event => setValue(event.target.value)} aria-describedby="organisation-name-hint" className="h-9 min-w-0 flex-1 text-[15px]"/>
          <Button type="submit" variant="secondary" disabled={busy || unchanged}>{busy ? 'Saving…' : 'Save name'}</Button>
        </div>
        <p id="organisation-name-hint" className="text-sm text-muted-ink">1 to 100 characters. Members see it in the organisation switcher.</p>
      </form>
    </Section>
  )
}

export default RenameSection
