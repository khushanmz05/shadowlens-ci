import { BrowserRouter, Route, Routes } from 'react-router-dom'
import './App.css'
import { AuthGate } from './auth'
import AppShell from './components/layout/AppShell'
import FindingsReport from './pages/FindingsReport'
import Incidents from './pages/Incidents'
import InvitePage from './pages/Invite'
import { NewOrganisationPage, OrganisationPage } from './pages/Organisation'
import Overview from './pages/Overview'
import TranscriptDetailPage from './pages/TranscriptDetail'
import Transcripts from './pages/Transcripts'
import UploadPage from './pages/Upload'
import UsageTrends from './pages/UsageTrends'

// Routes only. The invitation page works signed out, so it stays outside AuthGate.
function App() {
  if (window.location.pathname === '/invite') return <InvitePage/>
  return <AuthGate><BrowserRouter><AppShell><Routes>
    <Route path="/" element={<Overview/>}/>
    <Route path="/transcripts" element={<Transcripts/>}/>
    <Route path="/transcripts/:id" element={<TranscriptDetailPage/>}/>
    <Route path="/incidents" element={<Incidents/>}/>
    <Route path="/trends" element={<UsageTrends/>}/>
    <Route path="/reports/findings" element={<FindingsReport/>}/>
    <Route path="/upload" element={<UploadPage/>}/>
    <Route path="/organisation" element={<OrganisationPage/>}/>
    <Route path="/organisations/new" element={<NewOrganisationPage/>}/>
  </Routes></AppShell></BrowserRouter></AuthGate>
}

export default App
