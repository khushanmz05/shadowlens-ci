import { useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { Link } from 'react-router-dom'
import { organisationPath, type OrganisationPageInfo } from '@/lib/organisation'
import { cn } from '@/lib/utils'

// The menu of the Organisation pages (issue #90): beside the page on wide
// screens, and folded under a button that names the current page on others.

const FOCUS = 'outline-none focus-visible:ring-2 focus-visible:ring-focus focus-visible:ring-offset-2'

export function OrganisationNav({ pages, current }: { pages: OrganisationPageInfo[]; current?: OrganisationPageInfo }) {
  const [open, setOpen] = useState(false)
  return (
    <div>
      <button
        type="button"
        aria-expanded={open}
        aria-controls="organisation-pages"
        onClick={() => setOpen(!open)}
        className={cn('flex min-h-10 w-full cursor-pointer items-center justify-between gap-2 rounded-lg border border-field-edge bg-surface px-3 text-left text-[15px] text-ink xl:hidden', FOCUS)}
      >
        <span><span className="text-muted-ink">Page </span><span className="font-bold">{current?.label ?? 'Choose a page'}</span></span>
        <ChevronDown aria-hidden="true" size={18} className={cn('shrink-0 text-muted-ink', open && 'rotate-180')}/>
      </button>
      <nav id="organisation-pages" aria-label="Organisation" className={cn('gap-0.5 max-xl:mt-2 max-xl:rounded-[10px] max-xl:border max-xl:border-hairline max-xl:bg-surface max-xl:p-1.5 xl:grid', open ? 'grid' : 'hidden')}>
        {pages.map(page => (
          <Link
            key={page.slug}
            to={organisationPath(page.slug)}
            aria-current={page.slug === current?.slug ? 'page' : undefined}
            onClick={() => setOpen(false)}
            className={cn('flex min-h-10 items-center rounded-lg px-3 text-[15px] text-ink', FOCUS, page.slug === current?.slug ? 'bg-hairline font-bold' : 'hover:bg-hairline/60')}
          >
            {page.label}
          </Link>
        ))}
      </nav>
    </div>
  )
}

export default OrganisationNav
