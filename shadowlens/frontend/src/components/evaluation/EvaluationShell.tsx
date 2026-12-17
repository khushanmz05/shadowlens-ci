import { LogOut } from 'lucide-react'
import { Link, NavLink } from 'react-router-dom'
import { useAuth } from '@/auth'
import Logo from '@/components/Logo'
import { Toaster } from '@/components/ui/sonner'
import { cn } from '@/lib/utils'

// The evaluation area's own frame (issue #95): a slate top bar instead of the
// customers' sidebar, so it is never mistaken for an organisation's data.

const FOCUS = 'outline-none focus-visible:ring-2 focus-visible:ring-on-dark focus-visible:ring-offset-2 focus-visible:ring-offset-shell'
const ITEM = `flex min-h-9 items-center rounded-lg px-3 text-[15px] ${FOCUS}`
const PAGES = [{ to: '/evaluation', label: 'Runs' }, { to: '/evaluation/compare', label: 'Compare' }]

export function EvaluationShell({ allowed, children }: { allowed: boolean; children: React.ReactNode }) {
  const { user, signOut } = useAuth()
  return (
    <div className="min-h-screen bg-ground">
      <header className="bg-shell text-shell-ink">
        <div className="mx-auto flex max-w-[1240px] flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2.5 sm:px-8 lg:px-10">
          <div className="flex items-center gap-2.5 text-on-dark"><Logo/><span className="border-l border-on-dark/25 pl-2.5 text-[15px]">Evaluation</span></div>
          {allowed && (
            <nav aria-label="Evaluation" className="flex gap-1">
              {PAGES.map(item => (
                <NavLink key={item.to} to={item.to} end className={({ isActive }) => cn(ITEM, isActive ? 'bg-on-dark font-bold text-shell' : 'hover:bg-shell-hover hover:text-on-dark')}>{item.label}</NavLink>
              ))}
            </nav>
          )}
          <div className="ml-auto flex items-center gap-1 text-sm">
            <Link to="/" className={cn(ITEM, 'hover:bg-shell-hover hover:text-on-dark')}>Dashboard</Link>
            <span className="hidden max-w-48 truncate px-2 md:inline">{user.display_name || user.email}</span>
            <button type="button" onClick={signOut} aria-label="Sign out" title="Sign out" className={cn('grid size-9 cursor-pointer place-items-center rounded-lg hover:bg-shell-hover hover:text-on-dark', FOCUS)}>
              <LogOut aria-hidden="true" size={18} strokeWidth={1.75}/>
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto grid max-w-[1240px] grid-cols-[minmax(0,1fr)] gap-5 px-4 py-6 sm:px-8 lg:px-10 lg:py-8">{children}</main>
      <Toaster/>
    </div>
  )
}

export default EvaluationShell
