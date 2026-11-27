import { Trash2 } from 'lucide-react'
import { toast } from 'sonner'
import ConfirmDialog from '@/components/ConfirmDialog'
import { Button } from '@/components/ui/button'
import { sendJson } from '@/lib/api'
import { deleteSummary, deletedMessage, type OrganisationDetails } from '@/lib/organisation'
import { Section } from './Section'

// Deleting an organisation (issue #67): a danger zone named like the one on a
// transcript, and a dialog that asks for the organisation's name first.

const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`

export function DeleteSection({ details, onDeleted }: { details: OrganisationDetails; onDeleted: () => Promise<void> }) {
  async function remove() {
    const result = await sendJson<{ deleted_transcripts: number }>(`/organisations/${details.id}`, { method: 'DELETE' })
    toast(deletedMessage(details.name, result.deleted_transcripts))
    await onDeleted()
  }

  return (
    <Section id="delete-title" title="Danger zone">
      <div className="flex flex-wrap items-center justify-between gap-4 p-4">
        <p className="max-w-prose text-sm text-muted-ink">{deleteSummary(details)}</p>
        <ConfirmDialog
          title={`Delete ${details.name}?`}
          description={<>
            This deletes <strong className="font-bold text-ink">{plural(details.transcript_count, 'transcript')}</strong> with their conversation text, findings and metrics,
            and removes <strong className="font-bold text-ink">{details.member_count === 1 ? 'you, its only member' : `all ${details.member_count} members`}</strong>. User accounts are kept. It cannot be undone.
          </>}
          confirmLabel="Delete organisation"
          destructive
          requireText={details.name}
          onConfirm={remove}
          trigger={<Button variant="destructive"><Trash2 aria-hidden="true"/>Delete organisation</Button>}
        />
      </div>
    </Section>
  )
}

export default DeleteSection
