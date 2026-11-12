import { useState } from 'react'
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription,
  AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger,
} from '@/components/ui/alert-dialog'
import { Input } from '@/components/ui/input'

// Confirmation for irreversible actions (deleting a transcript or an
// organisation), replacing window.confirm/prompt (issue #67). With
// `requireText`, the confirm button stays disabled until it is typed exactly.

type Props = {
  title: string
  description: React.ReactNode
  confirmLabel: string
  destructive?: boolean
  requireText?: string
  onConfirm: () => void | Promise<void>
  /** The element that opens the dialog, usually a <Button>. */
  trigger: React.ReactElement
}

export function ConfirmDialog({ title, description, confirmLabel, destructive = false, requireText, onConfirm, trigger }: Props) {
  const [open, setOpen] = useState(false)
  const [typed, setTyped] = useState('')
  const [busy, setBusy] = useState(false)
  const blocked = requireText != null && typed !== requireText

  async function confirm() {
    if (blocked) return
    setBusy(true)
    try {
      await onConfirm()
      setOpen(false)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AlertDialog open={open} onOpenChange={next => { setOpen(next); if (!next) setTyped('') }}>
      <AlertDialogTrigger render={trigger}/>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{title}</AlertDialogTitle>
          <AlertDialogDescription>{description}</AlertDialogDescription>
        </AlertDialogHeader>
        {requireText != null && (
          <label className="grid gap-1.5 text-sm text-ink">
            <span>Type <strong>{requireText}</strong> to confirm</span>
            <Input value={typed} onChange={event => setTyped(event.target.value)} autoComplete="off"/>
          </label>
        )}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={busy}>Cancel</AlertDialogCancel>
          <AlertDialogAction variant={destructive ? 'destructive' : 'default'} disabled={blocked || busy} onClick={event => { event.preventDefault(); confirm() }}>
            {busy ? 'Working…' : confirmLabel}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  )
}

export default ConfirmDialog
