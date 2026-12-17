import { useCallback, useEffect, useRef, useState } from 'react'
import { Check, Copy, KeyRound } from 'lucide-react'
import { toast } from 'sonner'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { sendJson } from '@/lib/api'
import { KEY_EXPIRY, SCOPES, apiKeyLine, expiryDays, maskedKey, scopeSummary, type ApiKey, type Scope } from '@/lib/apiKeys'
import { errorText } from '@/lib/organisation'
import { Section, SectionError } from './Section'

// Organisation API keys (issue #60): other systems send transcripts with a key
// instead of a signed-in person. A key is shown once; only its prefix stays visible.

const FIELD_LABEL = 'text-sm font-bold text-ink'

export function ApiKeysSection({ organisationId, organisationName }: { organisationId: number; organisationName: string }) {
  const [keys, setKeys] = useState<ApiKey[] | null>(null)
  const [name, setName] = useState('')
  const [scopes, setScopes] = useState<Scope[]>(['transcripts:write'])
  const [expiry, setExpiry] = useState('90')
  const [created, setCreated] = useState<{ name: string; key: string } | null>(null)
  const [copied, setCopied] = useState(false)
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const keyField = useRef<HTMLInputElement>(null)

  const load = useCallback(() => {
    sendJson<ApiKey[]>(`/organisations/${organisationId}/api-keys`).then(
      list => { setKeys(list); setLoadError('') },
      err => setLoadError(errorText(err, 'API keys could not be loaded')),
    )
  }, [organisationId])
  useEffect(() => { load() }, [load])
  // A new key: focus (and select) it, so it is announced and ready to copy.
  useEffect(() => { if (created) keyField.current?.focus() }, [created])

  const toggle = (scope: Scope, on: boolean) =>
    setScopes(current => (on ? [...current, scope] : current.filter(s => s !== scope)))

  async function create(event: React.FormEvent) {
    event.preventDefault()
    if (!scopes.length) { setError('Choose at least one thing the key can do.'); return }
    setBusy(true); setError(''); setCopied(false)
    try {
      const made = await sendJson<ApiKey & { key: string }>(`/organisations/${organisationId}/api-keys`, {
        method: 'POST',
        body: JSON.stringify({ name: name.trim(), scopes, expires_in_days: expiryDays(expiry) }),
      })
      setCreated({ name: made.name, key: made.key })
      setName('')
      load()
    } catch (err) {
      setError(errorText(err, 'The key could not be created'))
    } finally {
      setBusy(false)
    }
  }

  async function copy() {
    if (!created) return
    setError('')
    try {
      await navigator.clipboard.writeText(created.key)
      setCopied(true)
      toast('API key copied')
    } catch {
      setError('Copying failed. Select the key and copy it yourself.')
    }
  }

  function hide() {
    setCreated(null)
    setCopied(false)
    setTimeout(() => document.getElementById('api-key-name')?.focus(), 0)
  }

  async function revoke(key: ApiKey) {
    try {
      await sendJson(`/organisations/${organisationId}/api-keys/${key.id}`, { method: 'DELETE' })
    } finally {
      // Also after a failure: the key may already be revoked or expired elsewhere.
      load()
    }
    toast(`${key.name} was revoked`)
    // The row and its Revoke button are gone: keep keyboard focus in the section.
    setTimeout(() => document.getElementById('api-keys-title')?.focus(), 0)
  }

  return (
    <Section page id="api-keys-title" title="API keys" description={`Let another system send transcripts to ${organisationName} without signing in. A key works only for this organisation, and can never manage members or settings.`}>
      <form onSubmit={create} className="grid gap-4 px-4 pt-4 sm:grid-cols-[minmax(0,1fr)_9rem] sm:items-end">
        <label className="grid gap-1.5">
          <span className={FIELD_LABEL}>Name</span>
          <Input id="api-key-name" value={name} required maxLength={60} onChange={event => setName(event.target.value)} placeholder="For example, Compliance export" className="h-9 text-[15px]"/>
        </label>
        <label className="grid gap-1.5" htmlFor="api-key-expiry">
          <span className={FIELD_LABEL}>Expires after</span>
          <Select items={KEY_EXPIRY} value={expiry} onValueChange={next => { if (next) setExpiry(String(next)) }}>
            <SelectTrigger id="api-key-expiry" className="h-9 w-full bg-surface text-[15px]"><SelectValue/></SelectTrigger>
            <SelectContent>{KEY_EXPIRY.map(option => <SelectItem key={option.value} value={option.value}>{option.label}</SelectItem>)}</SelectContent>
          </Select>
        </label>
        <fieldset className="grid gap-2 sm:col-span-2">
          <legend className={`${FIELD_LABEL} mb-1.5`}>The key can</legend>
          {SCOPES.map(scope => (
            <label key={scope.value} className="flex items-start gap-2 text-[15px] text-ink">
              <input type="checkbox" checked={scopes.includes(scope.value)} onChange={event => toggle(scope.value, event.target.checked)} className="mt-1 size-4 shrink-0 accent-shell"/>
              <span><span className="font-bold">{scope.label}</span> <span className="text-muted-ink">({scope.value})</span><span className="block text-sm text-muted-ink">{scope.hint}</span></span>
            </label>
          ))}
        </fieldset>
        <div className="flex justify-end sm:col-span-2">
          <Button type="submit" disabled={busy || !name.trim() || !scopes.length}><KeyRound aria-hidden="true"/>{busy ? 'Creating…' : 'Create key'}</Button>
        </div>
      </form>
      <SectionError message={error}/>
      {created && (
        <div className="mx-4 mt-4 grid gap-2 rounded-lg border border-hairline bg-ground p-3">
          <p className="text-sm text-pretty text-ink">Copy the key for <strong className="font-bold">{created.name}</strong> now. It is shown only once and cannot be recovered later. Send it with each request as <span className="font-bold break-all">Authorization: Bearer</span> followed by the key.</p>
          <div className="flex flex-wrap gap-2">
            <Input ref={keyField} readOnly value={created.key} onFocus={event => event.target.select()} aria-label={`API key for ${created.name}`} className="h-9 min-w-0 flex-1 bg-surface text-[15px]"/>
            <Button type="button" variant="secondary" onClick={copy}>{copied ? <><Check aria-hidden="true"/>Copied</> : <><Copy aria-hidden="true"/>Copy key</>}</Button>
            <Button type="button" variant="secondary" onClick={hide}>Done</Button>
          </div>
        </div>
      )}
      <div className="mt-5 border-t border-hairline px-4 pt-3">
        <h2 className="text-[15px] font-bold text-ink">Active keys</h2>
        <p className="text-sm text-pretty text-muted-ink">A key cannot be shown again. If one was lost or leaked, revoke it and create a new one.</p>
      </div>
      {loadError && (
        <div role="alert" className="mx-4 mt-3 flex flex-wrap items-center justify-between gap-2 rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">
          {loadError}
          <Button type="button" variant="secondary" size="sm" onClick={load}>Try again</Button>
        </div>
      )}
      {keys && keys.length === 0 && <p className="px-4 pt-1 pb-4 text-sm text-muted-ink">No active keys.</p>}
      {keys && keys.length > 0 && (
        <ul aria-label="Active API keys" className="divide-y divide-hairline">
          {keys.map(key => (
            <li key={key.id} className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-3">
              <div className="min-w-0">
                <p className="text-ink [overflow-wrap:anywhere]"><span className="font-bold">{key.name}</span> · <span className="tabular-nums">{maskedKey(key)}</span></p>
                <p className="text-sm text-ink">{scopeSummary(key.scopes)}</p>
                <p className="text-sm text-muted-ink">{apiKeyLine(key)}</p>
              </div>
              <ConfirmDialog
                title={`Revoke ${key.name}?`}
                description="Systems using this key are refused from their next request. Transcripts already sent with it stay."
                confirmLabel="Revoke key"
                destructive
                onConfirm={() => revoke(key)}
                trigger={<Button variant="secondary" aria-label={`Revoke the key ${key.name}`}>Revoke</Button>}
              />
            </li>
          ))}
        </ul>
      )}
      {!keys && !loadError && <p className="px-4 pt-1 pb-4 text-sm text-muted-ink">Loading…</p>}
      {loadError && <div className="pb-4"/>}
    </Section>
  )
}

export default ApiKeysSection
