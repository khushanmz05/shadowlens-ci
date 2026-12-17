import { useEffect, useState } from 'react'
import { Route, Routes } from 'react-router-dom'
import EvaluationShell from '@/components/evaluation/EvaluationShell'
import { EmptyState, ErrorState, TableSkeleton } from '@/components/states'
import { API } from '@/lib/api'
import type { Options } from '@/lib/evaluation'
import ComparePage from './ComparePage'
import RunPage from './RunPage'
import Runs from './Runs'
import SamplePage from './SamplePage'

// The evaluation area (issue #95). The backend refuses anyone who is not an
// evaluator; this only shows that answer instead of the pages.

type Access = { state: 'checking' | 'refused' | 'failed' } | { state: 'open'; options: Options }

export function EvaluationApp() {
  const [access, setAccess] = useState<Access>({ state: 'checking' })
  useEffect(() => {
    fetch(`${API}/evaluation/options`).then(async response => {
      if (response.status === 403) setAccess({ state: 'refused' })
      else if (response.ok) setAccess({ state: 'open', options: await response.json() })
      else setAccess({ state: 'failed' })
    }).catch(() => setAccess({ state: 'failed' }))
  }, [])
  return (
    <EvaluationShell allowed={access.state === 'open'}>
      {access.state === 'checking' && <TableSkeleton columns={4}/>}
      {access.state === 'failed' && <ErrorState message="The evaluation data could not be loaded." onRetry={() => window.location.reload()}/>}
      {access.state === 'refused' && <EmptyState title="You don’t have access to this page" description="It is for the people who work on ShadowLens’s classifiers."/>}
      {access.state === 'open' && (
        <Routes>
          <Route index element={<Runs options={access.options}/>}/>
          <Route path="compare" element={<ComparePage/>}/>
          <Route path="runs/:id" element={<RunPage/>}/>
          <Route path="runs/:id/samples/:name" element={<SamplePage/>}/>
          <Route path="*" element={<EmptyState title="This page doesn’t exist"/>}/>
        </Routes>
      )}
    </EvaluationShell>
  )
}

export default EvaluationApp
