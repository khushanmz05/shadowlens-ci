import { lazy, Suspense } from 'react'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { AuthGate } from './auth'
import AppShell from './components/layout/AppShell'
import FindingsReport from './pages/FindingsReport'
import Incidents from './pages/Incidents'
import InvitePage from './pages/Invite'
import NeedsAttention from './pages/NeedsAttention'
import { NewOrganisationPage, OrganisationPage } from './pages/Organisation'
import TranscriptDetailPage from './pages/TranscriptDetail'
import Transcripts from './pages/Transcripts'
import UploadPage from './pages/Upload'
import UsageTrends from './pages/UsageTrends'

// The evaluation area (#95) has its own frame, and is only downloaded when opened.
const EvaluationApp = lazy(() => import('./pages/evaluation/EvaluationApp'))

// Routes only. The invitation page works signed out, so it stays outside AuthGate.
function App() {
  if (window.location.pathname === '/invite') return <InvitePage/>
  return <AuthGate><BrowserRouter><Routes>
    <Route path="/evaluation/*" element={<Suspense fallback={null}><EvaluationApp/></Suspense>}/>
    <Route path="*" element={<Dashboard/>}/>
  </Routes></BrowserRouter></AuthGate>
}

function Dashboard() {
  return <AppShell><Routes>
    <Route path="/" element={<NeedsAttention/>}/>
    <Route path="/transcripts" element={<Transcripts/>}/>
    <Route path="/transcripts/:id" element={<TranscriptDetailPage/>}/>
    <Route path="/incidents" element={<Incidents/>}/>
    <Route path="/trends" element={<UsageTrends/>}/>
    <Route path="/reports/findings" element={<FindingsReport/>}/>
    <Route path="/upload" element={<UploadPage/>}/>
    <Route path="/organisation/*" element={<OrganisationPage/>}/>
    <Route path="/organisations/new" element={<NewOrganisationPage/>}/>
  </Routes></AppShell>
}

export default App
