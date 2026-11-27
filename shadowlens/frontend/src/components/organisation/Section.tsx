// One section of the Organisation page (issue #67): a bordered surface with
// its heading, an optional line under it, and the content below a hairline.

export function Section({ id, title, description, children }: { id: string; title: string; description?: React.ReactNode; children: React.ReactNode }) {
  return (
    <section aria-labelledby={id} className="rounded-[10px] border border-hairline bg-surface">
      <div className="grid gap-0.5 border-b border-hairline px-4 py-3">
        {/* tabIndex -1: focus can land here when the control that had it goes away. */}
        <h2 id={id} tabIndex={-1} className="scroll-mt-6 text-[17px] font-bold text-ink outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus">{title}</h2>
        {description && <p className="text-sm text-pretty text-muted-ink">{description}</p>}
      </div>
      {children}
    </section>
  )
}

/** A failed action, shown in the section it belongs to. */
export function SectionError({ message }: { message: string }) {
  if (!message) return null
  return <p role="alert" className="mx-4 mt-3 rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">{message}</p>
}
