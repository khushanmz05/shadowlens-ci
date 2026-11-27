import { Check, ChevronsUpDown, Plus, Settings2 } from 'lucide-react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '@/auth'
import { useUploadBusy } from '@/lib/uploadLock'
import {
  DropdownMenu, DropdownMenuContent, DropdownMenuGroup, DropdownMenuItem, DropdownMenuLabel,
  DropdownMenuSeparator, DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'

const ROLE = { admin: 'Admin', manager: 'Manager' } as const

/** Sidebar organisation switcher (issues #55, #67): everything shown is scoped to the chosen organisation. */
export function OrganisationMenu({ onNavigate }: { onNavigate?: () => void }) {
  const { user, activeOrganisation, setActiveOrganisation } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  // Switching remounts the page, which would cut an upload batch short.
  const uploading = useUploadBusy()

  if (!activeOrganisation) {
    return (
      <div className="rounded-lg bg-shell-hover px-3 py-2.5 text-sm">
        <p className="font-bold text-on-dark">No organisation</p>
        <NavLink to="/organisations/new" onClick={onNavigate} className="mt-1 inline-flex items-center gap-1.5 text-shell-ink underline underline-offset-4 hover:text-on-dark">
          <Plus aria-hidden="true" size={14}/>New organisation
        </NavLink>
      </div>
    )
  }

  function choose(organisationId: number) {
    setActiveOrganisation(organisationId)
    // A transcript page belongs to the previous organisation.
    if (/^\/transcripts\/[^/]+/.test(location.pathname)) navigate('/transcripts')
    onNavigate?.()
  }
  function go(path: string) {
    navigate(path)
    onNavigate?.()
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label={`Organisation: ${activeOrganisation.organisation_name}. Change organisation`}
        className="flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg bg-shell-hover px-3 py-2.5 text-left text-sm outline-none hover:bg-on-dark/10 focus-visible:ring-2 focus-visible:ring-on-dark focus-visible:ring-offset-2 focus-visible:ring-offset-shell"
      >
        <span className="min-w-0">
          <span className="block truncate font-bold text-on-dark">{activeOrganisation.organisation_name}</span>
          <span className="block text-xs text-shell-ink">{ROLE[activeOrganisation.role]}</span>
        </span>
        <ChevronsUpDown aria-hidden="true" size={16} className="shrink-0 text-shell-ink"/>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-60">
        <DropdownMenuGroup>
          <DropdownMenuLabel>Your organisations</DropdownMenuLabel>
          {uploading && <p className="px-2 pb-1.5 text-[13px] text-muted-ink">Transcripts are uploading. Switch once they are done.</p>}
          {user.memberships.map(membership => {
            const current = membership.organisation_id === activeOrganisation.organisation_id
            return (
              <DropdownMenuItem key={membership.organisation_id} disabled={uploading && !current} onClick={() => choose(membership.organisation_id)} aria-current={current || undefined}>
                <span className="min-w-0 flex-1">
                  <span className="block truncate">{membership.organisation_name}</span>
                  <span className="block text-xs text-muted-ink">{ROLE[membership.role]}</span>
                </span>
                {current && <Check aria-hidden="true" size={16} className="text-shell"/>}
              </DropdownMenuItem>
            )
          })}
        </DropdownMenuGroup>
        <DropdownMenuSeparator/>
        <DropdownMenuItem onClick={() => go('/organisation')}><Settings2 aria-hidden="true"/>Manage organisation</DropdownMenuItem>
        <DropdownMenuItem onClick={() => go('/organisations/new')}><Plus aria-hidden="true"/>New organisation</DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}

export default OrganisationMenu
