import { LogOut } from 'lucide-react'
import { useAuth } from '@/auth'

/** Signed-in user at the foot of the sidebar: who you are, your role here, sign out. */
export function UserBlock() {
  const { user, activeOrganisation, signOut } = useAuth()
  const name = user.display_name || user.email
  const role = activeOrganisation ? (activeOrganisation.role === 'admin' ? 'Admin' : 'Manager') : 'No organisation'
  return (
    <div className="flex items-center gap-2 border-t border-on-dark/10 px-2 pt-4">
      <div className="min-w-0 flex-1 text-sm">
        <p className="truncate font-bold text-on-dark">{name}</p>
        <p className="truncate text-xs text-shell-ink">{role}</p>
      </div>
      <button
        type="button"
        onClick={signOut}
        aria-label="Sign out"
        title="Sign out"
        className="grid size-9 shrink-0 cursor-pointer place-items-center rounded-lg text-shell-ink outline-none hover:bg-shell-hover hover:text-on-dark focus-visible:ring-2 focus-visible:ring-on-dark focus-visible:ring-offset-2 focus-visible:ring-offset-shell"
      >
        <LogOut aria-hidden="true" size={18} strokeWidth={1.75}/>
      </button>
    </div>
  )
}

export default UserBlock
