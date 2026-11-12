import { AlertTriangle, Building2, FileBarChart, FileText, LayoutDashboard, TrendingUp, type LucideIcon } from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { useNeedsAttentionCount } from '@/hooks/useNeedsAttentionCount'
import { cn } from '@/lib/utils'
import Logo from '@/components/Logo'
import OrganisationMenu from './OrganisationMenu'
import UserBlock from './UserBlock'

type Item = { to: string; label: string; icon: LucideIcon; end?: boolean; badge?: boolean }

const NAV: Item[] = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true, badge: true },
  { to: '/transcripts', label: 'Transcripts', icon: FileText },
  { to: '/incidents', label: 'Incidents', icon: AlertTriangle },
  { to: '/trends', label: 'Usage trends', icon: TrendingUp },
  { to: '/reports/findings', label: 'Reports', icon: FileBarChart },
  { to: '/organisation', label: 'Organisation', icon: Building2 },
]

/** The slate sidebar (issue #67): wordmark, organisation, navigation, user. */
export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const attention = useNeedsAttentionCount()
  return (
    <div className="flex h-full flex-col gap-6 bg-shell px-3.5 py-5 text-shell-ink">
      <Logo className="px-2 text-lg text-white"/>
      <OrganisationMenu onNavigate={onNavigate}/>
      <nav aria-label="Main" className="grid gap-0.5">
        {NAV.map(({ to, label, icon: Icon, end, badge }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={onNavigate}
            className={({ isActive }) => cn(
              'flex min-h-10 items-center gap-2.5 rounded-lg px-2.5 text-[15px] outline-none focus-visible:ring-2 focus-visible:ring-white focus-visible:ring-offset-2 focus-visible:ring-offset-shell',
              isActive ? 'bg-white font-bold text-shell' : 'text-shell-ink hover:bg-shell-hover hover:text-white',
            )}
          >
            <Icon aria-hidden="true" size={18} strokeWidth={1.75} className="shrink-0"/>
            <span className="flex-1">{label}</span>
            {badge && attention != null && attention > 0 && (
              <span className="rounded-full bg-flagged px-2 text-xs leading-5 font-bold text-white tabular-nums">
                {attention}<span className="sr-only"> need attention</span>
              </span>
            )}
          </NavLink>
        ))}
      </nav>
      <div className="mt-auto">
        <UserBlock/>
      </div>
    </div>
  )
}

export default Sidebar
