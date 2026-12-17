import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { organisationPages, organisationPath, plural, type OrganisationDetails } from '@/lib/organisation'

// What /organisation opens (issue #90): each page this member may use, with
// what it is for. The name and the counts are in the page's header.

export function OrganisationOverview({ details, teamCount }: { details: OrganisationDetails; teamCount: number }) {
  const counts: Record<string, string> = { members: plural(details.member_count, 'member'), teams: plural(teamCount, 'team') }
  return (
    <ul aria-label="Organisation pages" className="divide-y divide-hairline overflow-hidden rounded-[10px] border border-hairline bg-surface">
      {organisationPages(details.permissions).filter(page => page.slug).map(page => (
        <li key={page.slug}>
          <Link to={organisationPath(page.slug)} className="flex items-center gap-4 px-4 py-3 outline-none hover:bg-ground/50 focus-visible:ring-2 focus-visible:ring-focus focus-visible:ring-inset">
            <span className="min-w-0 flex-1">
              <span className="block text-[15px] font-bold text-ink">{page.label}</span>
              <span className="block text-sm text-pretty text-muted-ink">{page.hint}</span>
            </span>
            {counts[page.slug] && <span className="text-sm whitespace-nowrap text-ink tabular-nums">{counts[page.slug]}</span>}
            <ChevronRight aria-hidden="true" size={18} className="shrink-0 text-muted-ink"/>
          </Link>
        </li>
      ))}
    </ul>
  )
}

export default OrganisationOverview
