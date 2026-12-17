import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { CELL_CLASS, HEAD_CLASS } from '@/components/transcripts/cells'
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table'
import { useApi } from '@/hooks/useApi'
import type { ApiKey } from '@/lib/apiKeys'
import { firstRows, memberName, organisationPath, ROLE_LABELS, type Invitation, type Member, type OrganisationDetails } from '@/lib/organisation'
import { memberMix, worthChecking, type Check } from '@/lib/organisationOverview'
import { viewedAt, viewerName, type ContentView } from '@/lib/permissions'
import { nextPurgeText, periodLabel, type OrganisationRetention } from '@/lib/retention'
import type { Team } from '@/lib/teams'
import { cn } from '@/lib/utils'

// What /organisation opens (issue #90): how the organisation is set up, what
// is worth checking, and what happened lately. Only asks the API for what this
// member may read.

const SURFACE = 'min-w-0 rounded-[10px] border border-hairline bg-surface'
const INSET_FOCUS = 'outline-none focus-visible:ring-2 focus-visible:ring-focus focus-visible:ring-inset'
const LINK = 'rounded font-bold text-ink underline underline-offset-4 hover:text-shell focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus'
const NUMBER = cn(CELL_CLASS, 'text-right tabular-nums')
const LATEST_READS = 5

type Loaded<T> = { data: T | null; error: string }
const loadingText = (part: Loaded<unknown>) => part.error ? 'Could not be loaded' : 'Loading…'

/** A panel whose title opens its page. */
function Panel({ slug, title, children }: { slug: string; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={`overview-${slug}`} className={SURFACE}>
      <h2 id={`overview-${slug}`} className="text-[17px] font-bold text-ink">
        <Link to={organisationPath(slug)} className={cn('flex items-center justify-between gap-2 rounded-t-[9px] border-b border-hairline px-4 py-3 hover:bg-ground', INSET_FOCUS)}>
          {title}<ChevronRight aria-hidden="true" size={18} className="shrink-0 text-muted-ink"/>
        </Link>
      </h2>
      {children}
    </section>
  )
}

const Note = ({ children }: { children: React.ReactNode }) => <p className="px-4 py-3 text-sm text-pretty text-muted-ink">{children}</p>

function KeyFacts({ details, members, retention }: { details: OrganisationDetails; members: Member[]; retention: Loaded<OrganisationRetention> }) {
  const policy = retention.data
  const facts = [
    { name: 'Members', value: details.member_count, note: memberMix(members) },
    { name: details.permissions.all_teams ? 'Transcripts' : 'Transcripts you can see', value: details.transcript_count, note: '' },
    { name: 'Conversations kept', value: policy ? periodLabel(policy.effective_days) : loadingText(retention), note: policy ? `Findings kept ${periodLabel(policy.findings_retention_days)}` : '' },
    { name: 'Next purge', value: policy ? nextPurgeText(policy) : loadingText(retention), note: '' },
  ]
  return (
    <dl className={cn(SURFACE, 'grid gap-x-6 gap-y-4 p-4 min-[360px]:grid-cols-2 lg:grid-cols-4')}>
      {facts.map(fact => (
        <div key={fact.name} className="grid content-start gap-0.5">
          <dt className="text-sm text-muted-ink">{fact.name}</dt>
          <dd className="text-[17px] font-bold text-ink tabular-nums">{fact.value}</dd>
          {fact.note && <dd className="text-sm text-muted-ink tabular-nums">{fact.note}</dd>}
        </div>
      ))}
    </dl>
  )
}

function WorthChecking({ checks }: { checks: Check[] }) {
  return (
    <section aria-labelledby="overview-checks" className={SURFACE}>
      <h2 id="overview-checks" className="border-b border-hairline px-4 py-3 text-[17px] font-bold text-ink">Worth checking</h2>
      <ul className="divide-y divide-hairline">
        {checks.map(check => (
          <li key={check.id} className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 px-4 py-3 text-[15px]">
            <span className="text-pretty text-ink">{check.text}</span>
            <Link to={organisationPath(check.slug)} className={LINK}>{check.action}</Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

function TeamsTable({ teams }: { teams: Team[] }) {
  return (
    <Table label="Teams table">
      <TableHeader>
        <TableRow className="border-hairline hover:bg-transparent">
          {['Team', 'Members', 'Transcripts', 'Text kept'].map((name, i) => <TableHead key={name} className={cn(HEAD_CLASS, i > 0 && 'text-right')}>{name}</TableHead>)}
        </TableRow>
      </TableHeader>
      <TableBody>
        {teams.map(team => (
          <TableRow key={team.id} className="border-hairline hover:bg-transparent">
            <TableCell className={cn(CELL_CLASS, 'max-w-48 truncate font-bold')}>{team.name}</TableCell>
            <TableCell className={NUMBER}>{team.member_count}</TableCell>
            <TableCell className={NUMBER}>{team.transcript_count}</TableCell>
            <TableCell className={NUMBER}>{periodLabel(team.effective_retention_days)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function LatestReads({ views }: { views: Loaded<ContentView[]> }) {
  if (!views.data) return <Note>{loadingText(views)}</Note>
  if (views.data.length === 0) return <Note>Nobody has opened a conversation yet.</Note>
  return (
    <ul className="divide-y divide-hairline">
      {views.data.slice(0, LATEST_READS).map(view => (
        <li key={view.id} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 px-4 py-2.5 text-[15px] text-ink">
          <span className="min-w-0 break-words">
            {viewerName(view)} read {view.transcript_id != null ? <Link to={`/transcripts/${view.transcript_id}`} className={cn(LINK, 'break-all')}>{view.filename}</Link> : `${view.filename} (deleted)`}
          </span>
          <span className="text-sm text-muted-ink tabular-nums">{viewedAt(view)}</span>
        </li>
      ))}
    </ul>
  )
}

function MembersList({ members }: { members: Member[] }) {
  const { shown, more } = firstRows(members)
  return (
    <ul className="divide-y divide-hairline">
      {shown.map(member => (
        <li key={member.user_id} className="flex items-baseline justify-between gap-4 px-4 py-2.5 text-[15px]">
          <span className="min-w-0 truncate text-ink">{memberName(member)}</span>
          <span className="shrink-0 text-sm text-muted-ink">{[ROLE_LABELS[member.role], member.team_name].filter(Boolean).join(' · ')}</span>
        </li>
      ))}
      {more > 0 && <li className="px-4 py-2.5 text-sm text-muted-ink">and {more} more</li>}
    </ul>
  )
}

/** Invitations and API keys: what can still let someone, or something, in. */
function OpenAccess({ rows }: { rows: { slug: string; name: string; list: Loaded<unknown[]>; none: string }[] }) {
  return (
    <section aria-labelledby="overview-open" className={SURFACE}>
      <h2 id="overview-open" className="border-b border-hairline px-4 py-3 text-[17px] font-bold text-ink">Invitations and API keys</h2>
      <ul className="divide-y divide-hairline">
        {rows.map(row => (
          <li key={row.slug}>
            <Link to={organisationPath(row.slug)} className={cn('flex items-center gap-3 px-4 py-2.5 text-[15px] last:rounded-b-[9px] hover:bg-ground', INSET_FOCUS)}>
              <span className="flex-1 text-ink">{row.name}</span>
              <span className="text-sm text-muted-ink tabular-nums">{!row.list.data ? loadingText(row.list) : row.list.data.length || row.none}</span>
              <ChevronRight aria-hidden="true" size={18} className="shrink-0 text-muted-ink"/>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}

const COLUMN = 'grid grid-cols-[minmax(0,1fr)] content-start gap-5'

export function OrganisationOverview({ details, members, teams }: { details: OrganisationDetails; members: Member[]; teams: Team[] }) {
  const { manage_members: people, manage_settings: settings } = details.permissions
  const api = `/organisations/${details.id}`
  const retention = useApi<OrganisationRetention>(`${api}/retention`)
  const views = useApi<ContentView[]>(people ? `${api}/content-views` : null)
  const invitations = useApi<Invitation[]>(people ? `${api}/invitations` : null)
  const keys = useApi<ApiKey[]>(settings ? `${api}/api-keys` : null)
  const checks = worthChecking({ members, teamCount: teams.length, keys: keys.data ?? [], permissions: details.permissions, now: new Date() })
  const open = [
    people && { slug: 'invitations', name: 'Open invitations', list: invitations, none: 'None' },
    settings && { slug: 'api-keys', name: 'Active API keys', list: keys, none: 'None' },
  ].filter(row => !!row)
  return (
    <>
      <KeyFacts details={details} members={members} retention={retention}/>
      {checks.length > 0 && <WorthChecking checks={checks}/>}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-5 xl:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]">
        <div className={COLUMN}>
          <Panel slug="teams" title="Teams">
            {teams.length > 0 ? <TeamsTable teams={teams}/> : <Note>No teams yet. Teams let managers see only their own group’s transcripts.</Note>}
          </Panel>
          {people && <Panel slug="access-log" title="Latest conversations read"><LatestReads views={views}/></Panel>}
        </div>
        <div className={COLUMN}>
          <Panel slug="members" title="Members"><MembersList members={members}/></Panel>
          {open.length > 0 && <OpenAccess rows={open}/>}
        </div>
      </div>
    </>
  )
}

export default OrganisationOverview
