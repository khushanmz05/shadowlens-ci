import { AlertTriangle, SlidersHorizontal, X } from 'lucide-react'

export function ErrorState({ message }: { message: string }) { return <div className="empty-state"><AlertTriangle size={26}/><strong>Couldn’t load workspace data</strong><p>{message}. Start the backend at <code>localhost:8000</code> and refresh.</p></div> }

export function FilteredEmptyState({ onClear }: { onClear: () => void }) {
  return <div className="empty-state compact"><SlidersHorizontal size={24}/><strong>No records match these filters</strong><p>Try widening the date range or clearing a filter.</p><button type="button" className="text-link empty-clear" onClick={onClear}>Clear filters <X size={13}/></button></div>
}
