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
  const [error, setError] = useState('')
  const blocked = requireText != null && typed !== requireText

  // Every close (cancel, Escape, success) starts the next opening clean.
  function changeOpen(next: boolean) {
    setOpen(next)
    if (!next) { setTyped(''); setError('') }
  }

  async function confirm() {
    if (blocked || busy) return
    setBusy(true)
    setError('')
    try {
      await onConfirm()
      changeOpen(false)
    } catch (err) {
      // Stay open and say what went wrong, e.g. "The last admin cannot leave".
      setError(err instanceof Error ? err.message : 'That did not work. Try again.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <AlertDialog open={open} onOpenChange={changeOpen}>
      <AlertDialogTrigger render={trigger}/>
      <AlertDialogContent>
        <form className="contents" onSubmit={event => { event.preventDefault(); confirm() }}>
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
        {error && <p role="alert" className="rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">{error}</p>}
        <AlertDialogFooter>
          <AlertDialogCancel disabled={busy}>Cancel</AlertDialogCancel>
          <AlertDialogAction type="submit" variant={destructive ? 'destructive' : 'default'} disabled={blocked || busy}>
            {busy ? 'Working…' : confirmLabel}
          </AlertDialogAction>
        </AlertDialogFooter>
        </form>
      </AlertDialogContent>
    </AlertDialog>
  )
}

export default ConfirmDialog
