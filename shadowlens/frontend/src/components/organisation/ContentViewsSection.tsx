import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/components/ui/button'
import { sendJson } from '@/lib/api'
import { errorText } from '@/lib/organisation'
import { viewedAt, viewerName, type ContentView } from '@/lib/permissions'
import { Section } from './Section'

// Who read which conversation (issue #59), for admins: the latest 100 views,
// newest first. Repeat views by the same person within 10 minutes count once.

export function ContentViewsSection({ organisationId }: { organisationId: number }) {
  const [views, setViews] = useState<ContentView[] | null>(null)
  const [error, setError] = useState('')

  const load = useCallback(() => {
    sendJson<ContentView[]>(`/organisations/${organisationId}/content-views`).then(
      body => { setViews(body); setError('') },
      err => setError(errorText(err, 'The access log could not be loaded')),
    )
  }, [organisationId])
  useEffect(() => { load() }, [load])

  return (
    <Section page id="content-views-title" title="Conversation access" description="Each time someone opens a conversation's text, it is recorded here. Reopening it within 10 minutes counts once.">
      {error
        ? (
          <div role="alert" className="m-4 flex flex-wrap items-center justify-between gap-2 rounded-md bg-flagged-bg px-3 py-2 text-sm text-flagged-ink">
            {error}
            <Button type="button" variant="secondary" size="sm" onClick={load}>Try again</Button>
          </div>
        )
        : !views ? <p className="p-4 text-sm text-muted-ink">Loading…</p>
        : views.length === 0 ? <p className="p-4 text-sm text-muted-ink">Nobody has opened a conversation yet.</p>
        : (
          <ul aria-labelledby="content-views-title" className="divide-y divide-hairline">
            {views.map(view => (
              <li key={view.id} className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-0.5 px-4 py-2.5">
                <p className="min-w-0 text-[15px] text-ink">
                  <span className="font-bold">{viewerName(view)}</span> read{' '}
                  {view.transcript_id != null
                    ? <Link to={`/transcripts/${view.transcript_id}`} className="font-bold break-all text-ink underline underline-offset-4 hover:text-shell">{view.filename}</Link>
                    : <span className="break-all">{view.filename} <span className="text-muted-ink">(deleted)</span></span>}
                </p>
                <p className="text-sm text-muted-ink tabular-nums">{viewedAt(view)}</p>
              </li>
            ))}
          </ul>
        )}
    </Section>
  )
}

export default ContentViewsSection
