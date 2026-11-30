import { useEffect, useState } from 'react'
import { Menu } from 'lucide-react'
import { useAuth } from '@/auth'
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { toast } from 'sonner'
import { Toaster } from '@/components/ui/sonner'
import { takeJoined } from '@/lib/joined'
import Sidebar from './Sidebar'
import Logo from '@/components/Logo'

/**
 * Dashboard frame (issue #67). From 1024px a 232px slate sidebar beside the
 * page; below that a slate top bar whose menu button opens the same sidebar in
 * a sheet. Page content remounts when the active organisation changes.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const { activeOrganisation } = useAuth()
  const [menuOpen, setMenuOpen] = useState(false)
  const organisationName = activeOrganisation?.organisation_name ?? 'No organisation'
  // Arriving from an invitation: say what just happened (the Toaster below mounts first).
  useEffect(() => { const joined = takeJoined(); if (joined) toast(joined) }, [])

  return (
    <div className="min-h-screen bg-ground lg:grid lg:grid-cols-[232px_minmax(0,1fr)]">
      <aside className="hidden bg-shell lg:block">
        <div className="sticky top-0 h-screen overflow-y-auto">
          <Sidebar/>
        </div>
      </aside>

      <div className="sticky top-0 z-40 flex h-14 items-center gap-3 bg-shell px-4 text-on-dark lg:hidden">
        <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
          <SheetTrigger
            aria-label="Open menu"
            className="grid size-10 cursor-pointer place-items-center rounded-lg outline-none hover:bg-shell-hover focus-visible:ring-2 focus-visible:ring-on-dark focus-visible:ring-offset-2 focus-visible:ring-offset-shell"
          >
            <Menu aria-hidden="true" size={20}/>
          </SheetTrigger>
          <SheetContent side="left" className="w-[264px] max-w-[85vw] gap-0 border-0 bg-shell p-0 [&_[data-slot=sheet-close]]:text-on-dark [&_[data-slot=sheet-close]]:hover:bg-shell-hover [&_[data-slot=sheet-close]]:focus-visible:ring-on-dark [&_[data-slot=sheet-close]]:focus-visible:ring-offset-shell">
            <SheetTitle className="sr-only">Menu</SheetTitle>
            <Sidebar onNavigate={() => setMenuOpen(false)}/>
          </SheetContent>
        </Sheet>
        <Logo size={22}/>
        <span className="min-w-0 truncate text-sm text-shell-ink">{organisationName}</span>
      </div>

      <main className="min-w-0">
        <div key={activeOrganisation?.organisation_id ?? 'none'}>{children}</div>
      </main>
      <Toaster/>
    </div>
  )
}

export default AppShell
