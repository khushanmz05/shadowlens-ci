// One section of the Organisation page (issue #67): a bordered surface with
// its heading, an optional line under it, and the content below a hairline.
// With `page` (#90) it is the whole page: the heading is the page's title,
// above the surface.

export function Section({ id, title, description, page = false, children }: { id: string; title: string; description?: React.ReactNode; page?: boolean; children: React.ReactNode }) {
  if (page) {
    return (
      <section aria-labelledby={id} className="grid grid-cols-[minmax(0,1fr)] gap-5">
        <header>
          <h1 id={id} tabIndex={-1} className="text-[28px] leading-tight font-bold text-balance text-ink outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-focus">{title}</h1>
          {description && <p className="mt-1.5 max-w-[75ch] text-[15px] text-pretty text-muted-ink">{description}</p>}
        </header>
        <div className="rounded-[10px] border border-hairline bg-surface">{children}</div>
      </section>
    )
  }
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
