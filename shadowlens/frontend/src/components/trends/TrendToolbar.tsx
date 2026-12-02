import FilterSelect, { type FilterOption } from '@/components/FilterSelect'
import { BREAKDOWN_LABELS, BUCKET_LABELS, type Breakdown, type Bucket, type TrendParams } from '@/lib/trends'

// How Usage trends groups time and whether it breaks down by team or
// uploader (issues #56, #67); the page keeps both in the URL.

const BUCKET_OPTIONS: FilterOption[] = (['day', 'week', 'month'] as Bucket[]).map(value => ({ value, label: BUCKET_LABELS[value] }))
const BREAKDOWN_OPTIONS: FilterOption[] = (['none', 'team', 'user'] as Breakdown[]).map(value => ({ value, label: BREAKDOWN_LABELS[value] }))

export function TrendToolbar({ params, onChange }: { params: TrendParams; onChange: (patch: Partial<TrendParams>) => void }) {
  return (
    <div role="group" aria-label="View" className="flex flex-wrap items-center gap-2 rounded-[10px] border border-hairline bg-surface p-3">
      <FilterSelect label="Grouped by" options={BUCKET_OPTIONS} value={params.bucket} onChange={value => onChange({ bucket: value as Bucket })}/>
      <FilterSelect label="Breakdown" options={BREAKDOWN_OPTIONS} value={params.breakdown} onChange={value => onChange({ breakdown: value as Breakdown })}/>
    </div>
  )
}

export default TrendToolbar
