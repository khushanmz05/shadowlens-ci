// Page title row for rebuilt pages (issue #67): the title says what the page
// answers, the description says what is counted and over which period.
export function PageHeader({ title, description, actions }: { title: string; description?: React.ReactNode; actions?: React.ReactNode }) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-[28px] leading-tight font-bold text-ink text-balance">{title}</h1>
        {description && <p className="mt-1.5 text-[15px] text-pretty text-muted-ink">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </header>
  )
}

export default PageHeader
