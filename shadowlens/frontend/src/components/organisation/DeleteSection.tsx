import { Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { sendJson } from '@/lib/api'
import { deleteSummary, deletedMessage, type OrganisationDetails } from '@/lib/organisation'

// Deleting an organisation (issue #67): its own danger area, and a dialog that
// asks for the organisation's name before the button works.

export function DeleteSection({ details, onDeleted }: { details: OrganisationDetails; onDeleted: () => Promise<void> }) {
  async function remove() {
    const result = await sendJson<{ deleted_transcripts: number }>(`/organisations/${details.id}`, { method: 'DELETE' })
    toast(deletedMessage(details.name, result.deleted_transcripts))
    await onDeleted()
  }

  return (
    <section aria-labelledby="delete-title" className="flex flex-wrap items-center justify-between gap-4 rounded-[10px] border border-hairline bg-surface p-4">
      <div className="grid max-w-prose gap-1">
        <h2 id="delete-title" className="text-[17px] font-bold text-ink">Delete organisation</h2>
        <p className="text-sm text-muted-ink">{deleteSummary(details)}</p>
      </div>
      <ConfirmDialog
        title={`Delete ${details.name}?`}
        description={deleteSummary(details)}
        confirmLabel="Delete organisation"
        destructive
        requireText={details.name}
        onConfirm={remove}
        trigger={<Button variant="destructive"><Trash2 aria-hidden="true"/>Delete organisation</Button>}
      />
    </section>
  )
}

export default DeleteSection
