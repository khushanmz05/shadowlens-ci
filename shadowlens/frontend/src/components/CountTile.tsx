// A plain labelled count (issue #67): the number, then words saying what it
// counts. No icon tile, no accent; the page description names the period.

export function CountTile({ value, label }: { value: React.ReactNode; label: React.ReactNode }) {
  return (
    <div className="rounded-[10px] border border-hairline bg-surface px-4 py-3.5">
      <p className="flex flex-wrap items-baseline gap-x-2 text-muted-ink">
        <strong className="text-[26px] leading-none font-bold text-ink">{value}</strong>
        <span>{label}</span>
      </p>
    </div>
  )
}

export default CountTile
