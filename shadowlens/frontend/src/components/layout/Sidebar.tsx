import { useEffect, useRef } from 'react'
import { AlertTriangle, Building2, FileBarChart, FileText, Inbox, TrendingUp, type LucideIcon } from 'lucide-react'
import { Link, NavLink, useLocation } from 'react-router-dom'
import { useAuth } from '@/auth'
import { useNeedsAttentionCount } from '@/hooks/useNeedsAttentionCount'
import { openOrganisationPage, organisationPages, organisationPath } from '@/lib/organisation'
import { managePermissions } from '@/lib/permissions'
import { cn } from '@/lib/utils'
import Logo from '@/components/Logo'
import OrganisationMenu from './OrganisationMenu'
import UserBlock from './UserBlock'

type Item = { to: string; label: string; icon: LucideIcon; end?: boolean; badge?: boolean }

const NAV: Item[] = [
  { to: '/', label: 'Needs attention', icon: Inbox, end: true, badge: true },
  { to: '/transcripts', label: 'Transcripts', icon: FileText },
  { to: '/incidents', label: 'Incidents', icon: AlertTriangle },
  { to: '/trends', label: 'Usage trends', icon: TrendingUp },
  { to: '/reports/findings', label: 'Reports', icon: FileBarChart },
]

const ITEM = 'flex items-center gap-2.5 rounded-lg px-2.5 text-[15px] outline-none focus-visible:ring-2 focus-visible:ring-on-dark focus-visible:ring-inset'
const REST = 'text-shell-ink hover:bg-shell-hover hover:text-on-dark'
const CURRENT = 'bg-on-dark font-bold text-shell focus-visible:ring-shell-ink'

/** Organisation, and its pages while one of them is open (#90). Only the open
 *  page is filled, so two items never look selected. In the phone menu,
 *  Organisation itself keeps the menu open: it unfolds the list. */
function OrganisationItem({ onNavigate }: { onNavigate?: () => void }) {
  const { activeOrganisation } = useAuth()
  const { pathname } = useLocation()
  const open = pathname === '/organisation' || pathname.startsWith('/organisation/')
  const listed = open && activeOrganisation != null
  const permissions = managePermissions(activeOrganisation)
  const current = openOrganisationPage(pathname.slice('/organisation/'.length), permissions)?.page.slug
  // On a short screen the open page can be below the fold of the list.
  const currentLink = useRef<HTMLAnchorElement>(null)
  useEffect(() => { currentLink.current?.scrollIntoView({ block: 'nearest' }) }, [current, listed])
  return (
    <div>
      <Link
        to="/organisation"
        onClick={activeOrganisation ? undefined : onNavigate}
        aria-current={open && !listed ? 'page' : undefined}
        className={cn(ITEM, 'min-h-10', !open ? REST : listed ? 'font-bold text-on-dark hover:bg-shell-hover' : CURRENT)}
      >
        <Building2 aria-hidden="true" size={18} strokeWidth={1.75} className="shrink-0"/>Organisation
      </Link>
      {listed && (
        <ul aria-label="Organisation pages" className="mt-0.5 ml-[18px] grid gap-0.5 border-l border-on-dark/25 pl-2">
          {organisationPages(permissions).map(page => (
            <li key={page.slug}>
              <Link
                ref={page.slug === current ? currentLink : undefined}
                to={organisationPath(page.slug)}
                onClick={onNavigate}
                aria-current={page.slug === current ? 'page' : undefined}
                className={cn(ITEM, 'min-h-10 lg:min-h-9', page.slug === current ? CURRENT : REST)}
              >
                {page.label}
              </Link>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

/** The slate sidebar (issue #67): wordmark, organisation, navigation, user. */
export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const attention = useNeedsAttentionCount()
  return (
    <div className="flex h-full flex-col gap-6 bg-shell px-3.5 py-5 text-shell-ink">
      <Logo className="px-2 text-lg text-on-dark"/>
      <OrganisationMenu onNavigate={onNavigate}/>
      {/* The items scroll on short screens; the switcher and sign-out stay in view. */}
      <nav aria-label="Main" className="grid min-h-0 content-start gap-0.5 overflow-y-auto">
        {NAV.map(({ to, label, icon: Icon, end, badge }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) => cn(ITEM, 'min-h-10', isActive ? CURRENT : REST)}
          >
            <Icon aria-hidden="true" size={18} strokeWidth={1.75} className="shrink-0"/>
            <span className="flex-1">{label}</span>
            {badge && attention != null && attention > 0 && (
              <span className="rounded-full bg-shell-ink px-2 text-xs leading-5 font-bold text-shell tabular-nums">
                {attention}<span className="sr-only"> need attention</span>
              </span>
            )}
          </NavLink>
        ))}
        <OrganisationItem onNavigate={onNavigate}/>
      </nav>
      <div className="mt-auto">
        <UserBlock/>
      </div>
    </div>
  )
}

export default Sidebar
