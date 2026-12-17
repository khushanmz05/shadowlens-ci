import { useCallback, useEffect, useState } from 'react'
import { Plus } from 'lucide-react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { toast } from 'sonner'
import { useAuth } from '@/auth'
import PageHeader from '@/components/layout/PageHeader'
import ApiKeysSection from '@/components/organisation/ApiKeysSection'
import ContentViewsSection from '@/components/organisation/ContentViewsSection'
import DeleteSection from '@/components/organisation/DeleteSection'
import InvitationsSection from '@/components/organisation/InvitationsSection'
import MembersSection from '@/components/organisation/MembersSection'
import OrganisationNav from '@/components/organisation/OrganisationNav'
import OrganisationOverview from '@/components/organisation/OrganisationOverview'
import RenameSection from '@/components/organisation/RenameSection'
import RetentionSection from '@/components/organisation/RetentionSection'
import TeamsSection from '@/components/organisation/TeamsSection'
import { SectionError } from '@/components/organisation/Section'
import { EmptyState, ErrorState } from '@/components/states'
import { Button, buttonVariants } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { sendJson } from '@/lib/api'
import { errorText, headerLine, openOrganisationPage, organisationPages, type Member, type OrganisationDetails } from '@/lib/organisation'
import type { Team } from '@/lib/teams'

// Organisation management (issues #55 to #60, #67, #90): one address per page
// under /organisation, listed in lib/organisation.ts. The backend enforces
// every rule (admin only, the last admin); the pages hide what cannot be done
// and say why.

const PAGE = 'mx-auto grid max-w-[1240px] grid-cols-[minmax(0,880px)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8'
// With the menu beside the page.
const WIDE_PAGE = 'mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8'

function NoOrganisation({ title }: { title: string }) {
  return (
    <div className={PAGE}>
      <PageHeader title={title}/>
      <EmptyState
        title="You're not in an organisation yet"
        description="Create one to start uploading transcripts, or ask an admin to invite you."
        action={<Link to="/organisations/new" className={buttonVariants()}>Create an organisation</Link>}
      />
    </div>
  )
}

export function OrganisationPage() {
  const { user, activeOrganisation, refreshUser } = useAuth()
  const navigate = useNavigate()
  const path = useParams()['*'] ?? ''
  const organisationId = activeOrganisation?.organisation_id
  const [details, setDetails] = useState<OrganisationDetails | null>(null)
  const [members, setMembers] = useState<Member[]>([])
  const [teams, setTeams] = useState<Team[]>([])
  const [loadError, setLoadError] = useState('')

  const load = useCallback(() => {
    if (organisationId == null) return Promise.resolve()
    return Promise.all([
      sendJson<OrganisationDetails>(`/organisations/${organisationId}`),
      sendJson<Member[]>(`/organisations/${organisationId}/members`),
      sendJson<Team[]>(`/organisations/${organisationId}/teams`),
    ]).then(
      ([org, list, teamList]) => { setDetails(org); setMembers(list); setTeams(teamList); setLoadError('') },
      err => setLoadError(errorText(err, 'The organisation could not be loaded')),
    )
  }, [organisationId])
  useEffect(() => { void load() }, [load])

  // Your own role or membership may have changed: re-read both. The action
  // itself already succeeded, so a failed refresh must not read as a failure
  // (a retry would act twice): say the page may be out of date instead.
  const changed = useCallback(async () => {
    try {
      const me = await refreshUser()
      if (me?.memberships.some(m => m.organisation_id === organisationId)) await load()
      else navigate('/')
    } catch {
      toast('Saved, but the page could not refresh. Reload to see the latest.')
    }
  }, [refreshUser, load, organisationId, navigate])
  const gone = useCallback(async () => {
    try { await refreshUser() } catch { /* the next page load re-reads the user */ }
    navigate('/')
  }, [refreshUser, navigate])

  if (!activeOrganisation) return <NoOrganisation title="Organisation"/>
  if (!details) {
    return (
      <div className={PAGE}>
        <PageHeader title={activeOrganisation.organisation_name}/>
        {loadError
          ? <ErrorState message={loadError} onRetry={() => { setLoadError(''); void load() }}/>
          : (
            <div aria-busy="true" aria-label="Loading the organisation" className="grid gap-5">
              {[5, 4, 2].map((rows, index) => (
                <div key={index} className="grid gap-3 rounded-[10px] border border-hairline bg-surface p-4">
                  <Skeleton className="h-5 w-32 rounded bg-ground"/>
                  {Array.from({ length: rows }, (_, row) => <Skeleton key={row} className="h-4 rounded bg-ground"/>)}
                </div>
              ))}
            </div>
          )}
      </div>
    )
  }

  // Each page by the permission it needs (#59, #90); admins have them all.
  const can = (permission: string) => details.permissions[permission] === true
  const open = openOrganisationPage(path, details.permissions)

  function content(details: OrganisationDetails) {
    if (!open) return <EmptyState title="This page doesn’t exist" description="Choose another page from the menu."/>
    if (!open.allowed) return <EmptyState title={`You don’t have access to ${open.page.label}`} description={`An admin of ${details.name} can open this page.`}/>
    switch (open.page.slug) {
      case 'members': return <MembersSection details={details} members={members} teams={teams} myId={user.id} onChanged={changed} onLeft={gone}/>
      case 'teams': return <TeamsSection organisationId={details.id} teams={teams} isAdmin={can('manage_settings')} onChanged={load}/>
      case 'retention': return <RetentionSection organisationId={details.id} onChanged={load}/>
      case 'access-log': return <ContentViewsSection organisationId={details.id}/>
      case 'invitations': return <InvitationsSection organisationId={details.id} organisationName={details.name}/>
      case 'api-keys': return <ApiKeysSection organisationId={details.id} organisationName={details.name}/>
      case 'settings': return (
        <>
          {can('manage_settings') && <RenameSection key={details.name} organisationId={details.id} name={details.name} onChanged={changed}/>}
          {can('manage_organisation') && <DeleteSection details={details} onDeleted={gone}/>}
        </>
      )
      default: return <OrganisationOverview details={details} members={members} teams={teams}/>
    }
  }

  return (
    <div className={WIDE_PAGE}>
      <PageHeader title={details.name} description={headerLine(details)}/>
      {loadError && <p role="alert" className="rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">{loadError}. What you see may be out of date.</p>}
      <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-5 xl:grid-cols-[200px_minmax(0,1fr)] xl:gap-8">
        <OrganisationNav pages={organisationPages(details.permissions)} current={open?.page}/>
        {/* Keyed by organisation: switching it starts each page afresh. */}
        <div key={details.id} className="grid grid-cols-[minmax(0,1fr)] gap-5">{content(details)}</div>
      </div>
    </div>
  )
}

export function NewOrganisationPage() {
  const { refreshUser, setActiveOrganisation } = useAuth()
  const navigate = useNavigate()
  const [name, setName] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const created = await sendJson<{ id: number; name: string }>('/organisations', { method: 'POST', body: JSON.stringify({ name }) })
      toast(`${created.name} was created. You are its admin.`)
      // Created: a failed refresh must not invite a second "Create" (it would make a duplicate).
      try { await refreshUser(); setActiveOrganisation(created.id) } catch { /* the next page load re-reads the user */ }
      navigate('/organisation')
    } catch (err) {
      setError(errorText(err, 'The organisation could not be created'))
      setBusy(false)
    }
  }

  return (
    <div className={PAGE}>
      <PageHeader title="Create an organisation" description="An organisation has its own members and transcripts. You become its admin and can invite others."/>
      <div className="rounded-[10px] border border-hairline bg-surface">
        <SectionError message={error}/>
        <form onSubmit={submit} className="grid gap-1.5 p-4">
          <label htmlFor="new-organisation-name" className="text-sm font-bold text-ink">Organisation name</label>
          <div className="flex flex-wrap gap-2">
            <Input id="new-organisation-name" value={name} maxLength={100} required autoFocus onChange={event => setName(event.target.value)} placeholder="For example, Acme Legal" aria-describedby="new-organisation-hint" className="h-9 min-w-0 flex-1 text-[15px]"/>
            <Button type="submit" disabled={busy || !name.trim()}><Plus aria-hidden="true"/>{busy ? 'Creating…' : 'Create organisation'}</Button>
          </div>
          <p id="new-organisation-hint" className="text-sm text-muted-ink">1 to 100 characters. You can rename it later.</p>
        </form>
      </div>
    </div>
  )
}
