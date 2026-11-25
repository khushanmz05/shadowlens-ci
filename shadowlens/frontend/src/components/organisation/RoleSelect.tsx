import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { ROLE_LABELS, type Role } from '@/lib/organisation'

const ROLES = (Object.keys(ROLE_LABELS) as Role[]).map(value => ({ value, label: ROLE_LABELS[value] }))

export function RoleSelect({ id, value, onChange, label, disabled, className }: { id?: string; value: Role; onChange: (role: Role) => void; label?: string; disabled?: boolean; className?: string }) {
  return (
    <Select items={ROLES} value={value} disabled={disabled} onValueChange={next => { if (next) onChange(next as Role) }}>
      <SelectTrigger id={id} aria-label={label} className={className ?? 'h-9 w-36 bg-surface text-[15px]'}>
        <SelectValue/>
      </SelectTrigger>
      <SelectContent>
        {ROLES.map(role => <SelectItem key={role.value} value={role.value}>{role.label}</SelectItem>)}
      </SelectContent>
    </Select>
  )
}

export default RoleSelect
