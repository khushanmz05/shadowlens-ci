import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useApi } from '@/hooks/useApi'
import { maskedKey, type ApiKey } from '@/lib/apiKeys'
import {
  firstRows, invitationLine, memberName, organisationPages, organisationPath, ROLE_LABELS,
  type Invitation, type Member, type OrganisationDetails, type OrganisationPageInfo,
} from '@/lib/organisation'
import { viewedAt, viewerName, type ContentView } from '@/lib/permissions'
import { nextPurgeText, periodLabel, type OrganisationRetention } from '@/lib/retention'
import type { Team } from '@/lib/teams'

// What /organisation opens (issue #90): how the organisation is set up now,
// one panel per page this member may use. Each title opens its page.

type Row = { key: React.Key; name: React.ReactNode; value?: React.ReactNode }

function Rows({ rows, none }: { rows: Row[]; none: string }) {
  const { shown, more } = firstRows(rows)
  if (rows.length === 0) return <p className="text-sm text-muted-ink">{none}</p>
  return (
    <ul className="grid gap-1.5">
      {shown.map(row => (
        <li key={row.key} className="flex items-baseline justify-between gap-4 text-[15px]">
          <span className="min-w-0 truncate text-ink">{row.name}</span>
          {row.value && <span className="shrink-0 text-sm text-muted-ink tabular-nums">{row.value}</span>}
        </li>
      ))}
      {more > 0 && <li className="text-sm text-muted-ink">and {more} more</li>}
    </ul>
  )
}

/** Rows read from the API: the panel stays useful as a link if that fails. */
function LoadedRows<T>({ path, rows, none }: { path: string; rows: (data: T) => Row[]; none: string }) {
  const { data, error } = useApi<T>(path)
  if (error) return <p className="text-sm text-muted-ink">This could not be loaded. Open the page to try again.</p>
  if (!data) return <p className="text-sm text-muted-ink">Loading…</p>
  return <Rows rows={rows(data)} none={none}/>
}

const retentionRows = (policy: OrganisationRetention): Row[] => [
  { key: 'text', name: 'Conversation text', value: periodLabel(policy.effective_days) },
  { key: 'findings', name: 'Findings and metrics', value: periodLabel(policy.findings_retention_days) },
  { key: 'purge', name: 'Next purge', value: nextPurgeText(policy) },
]

type Props = { details: OrganisationDetails; members: Member[]; teams: Team[] }

export function OrganisationOverview({ details, members, teams }: Props) {
  const api = `/organisations/${details.id}`
  function content(page: OrganisationPageInfo) {
    switch (page.slug) {
      case 'members': return <Rows none="" rows={members.map(m => ({ key: m.user_id, name: memberName(m), value: [ROLE_LABELS[m.role], m.team_name].filter(Boolean).join(' · ') }))}/>
      case 'teams': return <Rows none="No teams yet." rows={teams.map(t => ({ key: t.id, name: t.name, value: `Keeps conversations ${periodLabel(t.effective_retention_days)}` }))}/>
      case 'retention': return <LoadedRows path={`${api}/retention`} rows={retentionRows} none=""/>
      case 'access-log': return <LoadedRows<ContentView[]> path={`${api}/content-views`} none="Nobody has opened a conversation yet." rows={views => views.map(v => ({ key: v.id, name: `${viewerName(v)} read ${v.filename}`, value: viewedAt(v) }))}/>
      case 'invitations': return <LoadedRows<Invitation[]> path={`${api}/invitations`} none="No open invitations." rows={list => list.map(i => ({ key: i.id, name: `${ROLE_LABELS[i.role]}${i.email ? `, ${i.email}` : ''}: ${invitationLine(i)}` }))}/>
      case 'api-keys': return <LoadedRows<ApiKey[]> path={`${api}/api-keys`} none="No API keys." rows={list => list.map(k => ({ key: k.id, name: k.name, value: maskedKey(k) }))}/>
      default: return <p className="text-sm text-muted-ink">{page.hint}.</p>
    }
  }
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] gap-5 lg:grid-cols-2">
      {organisationPages(details.permissions).filter(page => page.slug).map(page => (
        // An odd last panel takes the whole row, so no corner stays empty.
        <section key={page.slug} aria-labelledby={`overview-${page.slug}`} className="min-w-0 rounded-[10px] border border-hairline bg-surface lg:last:odd:col-span-2">
          <h2 id={`overview-${page.slug}`} className="text-[17px] font-bold text-ink">
            <Link to={organisationPath(page.slug)} className="flex items-center justify-between gap-2 rounded-t-[9px] border-b border-hairline px-4 py-3 outline-none hover:bg-ground focus-visible:ring-2 focus-visible:ring-focus focus-visible:ring-inset">
              {page.label}<ChevronRight aria-hidden="true" size={18} className="shrink-0 text-muted-ink"/>
            </Link>
          </h2>
          <div className="px-4 py-3">{content(page)}</div>
        </section>
      ))}
    </div>
  )
}

export default OrganisationOverview
