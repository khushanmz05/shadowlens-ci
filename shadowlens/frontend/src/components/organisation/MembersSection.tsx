import { useRef, useState } from 'react'
import { toast } from 'sonner'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { sendJson } from '@/lib/api'
import { ROLE_LABELS, askAdmins, errorText, memberFacts, memberName, type Member, type OrganisationDetails, type Role } from '@/lib/organisation'
import RoleSelect from './RoleSelect'
import { Section, SectionError } from './Section'

// Members and roles (issue #67). Admins change roles with a select and remove
// members after a confirmation; the only admin's role is shown as text and the
// row says why it cannot change. Crossing the privacy line asks first: making
// someone an admin lets them read conversations, and stepping yourself down
// takes that away from you.

// After a dialog closes on its own (no trigger), put focus back where it was,
// or on the Members heading when that control is gone (you stepped down, so
// your role is now text).
const focusLater = (id: string) => setTimeout(() => (document.getElementById(id) ?? document.getElementById('members-title'))?.focus(), 0)
const roleId = (member: Member) => `role-${member.user_id}`
type RoleChange = { member: Member; role: Role }

type Props = {
  details: OrganisationDetails
  members: Member[]
  myId: number
  /** Re-read the user and the organisation after a change. */
  onChanged: () => Promise<void>
  /** You left: the page moves away. */
  onLeft: () => Promise<void>
}

export function MembersSection({ details, members, myId, onChanged, onLeft }: Props) {
  const isAdmin = details.permissions.manage_organisation
  const [error, setError] = useState('')
  // A role change waiting for confirmation: promoting someone, or stepping yourself down.
  const [pending, setPending] = useState<RoleChange | null>(null)
  // The list is out of date (someone else removed a member): reload once the
  // dialog showing that error closes, not before, or the row and its dialog vanish.
  const stale = useRef(false)

  async function setRole(member: Member, role: Role) {
    setError('')
    try {
      await sendJson(`/organisations/${details.id}/members/${member.user_id}`, { method: 'PUT', body: JSON.stringify({ role }) })
      toast(member.user_id === myId ? `You are now a ${ROLE_LABELS[role].toLowerCase()}` : `${memberName(member)} is now ${role === 'admin' ? 'an admin' : 'a manager'}`)
      await onChanged()
    } catch (err) {
      setError(errorText(err, 'The role could not be changed'))
    }
  }

  function chooseRole(member: Member, role: Role) {
    if (role === member.role) return
    const you = member.user_id === myId
    if ((you && role === 'manager') || (!you && role === 'admin')) { setPending({ member, role }); return }
    void setRole(member, role)
  }

  async function remove(member: Member) {
    // Errors stay in the dialog (ConfirmDialog shows what the server said).
    try {
      await sendJson(`/organisations/${details.id}/members/${member.user_id}`, { method: 'DELETE' })
    } catch (err) {
      if (err instanceof Error && err.message === 'Member not found') stale.current = true
      throw err
    }
    if (member.user_id === myId) { toast(`You left ${details.name}`); await onLeft(); return }
    toast(`${memberName(member)} was removed from ${details.name}`)
    await onChanged()
    // The row and its button are gone: keep keyboard focus in the list.
    focusLater('members-title')
  }

  const stepping = pending?.member.user_id === myId
  const pendingName = pending ? memberName(pending.member) : ''

  return (
    <Section
      id="members-title"
      title="Members"
      description={isAdmin ? 'Admins manage the organisation, read conversations and give verdicts. Managers see findings only.' : askAdmins(members)}
    >
      <SectionError message={error}/>
      <ul aria-labelledby="members-title" className="divide-y divide-hairline">
        {members.map(member => {
          const facts = memberFacts(member, members, myId, isAdmin)
          const name = memberName(member)
          return (
            <li key={member.user_id} className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 px-4 py-3 sm:grid-cols-[minmax(0,1fr)_9rem_6.5rem]">
              <div className="col-span-2 min-w-0 sm:col-span-1">
                <p className="truncate font-bold text-ink">{name}{facts.you && <span className="font-normal text-muted-ink"> (you)</span>}</p>
                {member.display_name && <p className="truncate text-sm text-muted-ink">{member.email}</p>}
                {isAdmin && facts.onlyAdmin && (members.length === 1
                  ? <p className="text-sm text-pretty text-muted-ink">You are the only member. <a href="#invitations-title" className="font-bold text-ink underline underline-offset-4">Invite an admin</a> to hand over, or <a href="#delete-title" className="font-bold text-ink underline underline-offset-4">delete the organisation</a>.</p>
                  : <p className="text-sm text-pretty text-muted-ink">The only admin. Make someone else an admin before changing this role or leaving.</p>)}
              </div>
              {isAdmin && facts.canChangeRole
                ? <RoleSelect id={roleId(member)} value={member.role} label={`Role of ${name}`} onChange={role => chooseRole(member, role)}/>
                : <span className="text-[15px] text-ink">{ROLE_LABELS[member.role]}</span>}
              <span className="justify-self-end">
                {isAdmin && facts.canRemove && (
                  <ConfirmDialog
                    title={facts.you ? `Leave ${details.name}?` : `Remove ${name}?`}
                    description={facts.you
                      ? 'You will lose access to its transcripts and findings. An admin can invite you again.'
                      : `${name} loses access to ${details.name}. Transcripts they uploaded stay with the organisation.`}
                    confirmLabel={facts.you ? 'Leave organisation' : 'Remove member'}
                    destructive
                    onConfirm={() => remove(member)}
                    onOpenChange={open => { if (!open && stale.current) { stale.current = false; void onChanged() } }}
                    trigger={<Button variant="secondary" aria-label={facts.you ? `Leave ${details.name}` : `Remove ${name}`}>{facts.removeLabel}</Button>}
                  />
                )}
              </span>
            </li>
          )
        })}
      </ul>
      <ConfirmDialog
        open={pending != null}
        onOpenChange={open => {
          if (open || !pending) return
          const id = roleId(pending.member)
          setPending(null)
          focusLater(id)
        }}
        title={stepping ? `Step down to manager in ${details.name}?` : `Make ${pendingName} an admin?`}
        description={stepping
          ? 'You will no longer be able to manage this organisation, give verdicts or read conversation text. Another admin can make you an admin again.'
          : `${pendingName} will be able to read conversation text, give verdicts and manage ${details.name}, including its members.`}
        confirmLabel={stepping ? 'Step down' : 'Make admin'}
        onConfirm={async () => {
          if (!pending) return
          const { member, role } = pending
          await sendJson(`/organisations/${details.id}/members/${member.user_id}`, { method: 'PUT', body: JSON.stringify({ role }) })
          toast(stepping ? 'You are now a manager' : `${memberName(member)} is now an admin`)
          await onChanged()
        }}
      />
    </Section>
  )
}

export default MembersSection
