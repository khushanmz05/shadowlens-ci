import { ChevronLeft, ChevronRight } from 'lucide-react'
import { Button } from '@/components/ui/button'

// "Showing 26–41 of 41" and Previous / Next (issue #67).
export function Pager({ page, pageCount, start, end, total, onPage }: { page: number; pageCount: number; start: number; end: number; total: number; onPage: (page: number) => void }) {
  return (
    <nav aria-label="Pages" className="flex flex-wrap items-center justify-between gap-3 border-t border-hairline px-4 py-3">
      <p className="text-sm text-muted-ink tabular-nums">Showing {start}–{end} of {total}</p>
      {pageCount > 1 && (
        <div className="flex items-center gap-2">
          <span className="text-sm text-muted-ink tabular-nums">Page {page} of {pageCount}</span>
          <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)}><ChevronLeft aria-hidden="true"/>Previous</Button>
          <Button variant="secondary" size="sm" disabled={page >= pageCount} onClick={() => onPage(page + 1)}>Next<ChevronRight aria-hidden="true"/></Button>
        </div>
      )}
    </nav>
  )
}

export default Pager
