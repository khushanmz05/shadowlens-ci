// The current sidebar and top bar, moved as is from App.tsx. Replaced by AppShell in #67.
import { Fragment } from 'react'
import { NavLink, useLocation, useNavigate } from 'react-router-dom'
import { AlertTriangle, Building2, FileBarChart, FileText, Info, LayoutDashboard, LogOut, Plus, Settings, ShieldCheck, TrendingUp, Upload } from 'lucide-react'
import { useAuth } from '@/auth'


function UserMenu() {
  const { user, signOut, activeOrganisation } = useAuth()
  const name = user.display_name || user.email
  return <div className="user-menu"><span className="user-avatar" aria-hidden="true">{name.slice(0, 1).toUpperCase()}</span><span className="user-meta"><strong>{name}</strong><small>{activeOrganisation ? `${activeOrganisation.role} · ${activeOrganisation.organisation_name}` : user.email}</small></span><button type="button" className="signout-button" onClick={signOut} aria-label="Sign out" title="Sign out"><LogOut size={15}/></button></div>
}

/** Sidebar organisation switcher (issue #55): everything shown is scoped to the chosen organisation. */
function OrganisationSwitcher() {
  const { user, activeOrganisation, setActiveOrganisation } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  function choose(organisationId: number) {
    setActiveOrganisation(organisationId)
    // A transcript page belongs to the previous organisation.
    if (/^\/transcripts\/[^/]+/.test(location.pathname)) navigate('/transcripts')
  }
  return <div className="sidebar-context org-switcher"><span className="sidebar-label">ORGANISATION</span>{activeOrganisation ? user.memberships.length > 1 ? <select value={activeOrganisation.organisation_id} onChange={e => choose(Number(e.target.value))} aria-label="Active organisation">{user.memberships.map(m => <option key={m.organisation_id} value={m.organisation_id}>{m.organisation_name}</option>)}</select> : <strong>{activeOrganisation.organisation_name}</strong> : <strong>No organisation</strong>}<span>{activeOrganisation ? `You are ${activeOrganisation.role}` : 'Create one to get started'}</span><NavLink to="/organisations/new" className="org-new"><Plus size={13}/>New organisation</NavLink></div>
}

function Shell({ children }: { children: React.ReactNode }) {
  const { activeOrganisation } = useAuth()
  return <div className="app-shell"><aside className="sidebar"><div className="brand"><img src="/shadowlens-logo.png" alt="ShadowLens" className="brand-logo" /></div><nav><NavLink to="/" end><LayoutDashboard size={17}/>Overview</NavLink><NavLink to="/transcripts"><FileText size={17}/>Transcripts</NavLink><NavLink to="/incidents"><AlertTriangle size={17}/>Incidents</NavLink><NavLink to="/trends"><TrendingUp size={17}/>Usage trends</NavLink><NavLink to="/reports/findings"><FileBarChart size={17}/>Findings report</NavLink><NavLink to="/organisation"><Building2 size={17}/>Organisation</NavLink></nav><OrganisationSwitcher/><div className="sidebar-links"><span className="sidebar-label">RESOURCES</span><button type="button"><Info size={16}/>About ShadowLens</button><button type="button"><ShieldCheck size={16}/>GDPR &amp; privacy <em>Soon</em></button><button type="button"><Settings size={16}/>Settings <em>Soon</em></button></div><div className="sidebar-footer"><div className="status-dot"/>API connected locally</div></aside><main className="main-content"><header className="topbar"><div><span className="eyebrow">WORKSPACE / {(activeOrganisation?.organisation_name ?? 'No organisation').toUpperCase()}</span><h1>Conversation intelligence</h1></div><div className="topbar-actions"><NavLink className="upload-button" to="/upload"><Upload size={16}/>Upload transcript</NavLink><UserMenu/></div></header><Fragment key={activeOrganisation?.organisation_id ?? 'none'}>{children}</Fragment></main></div>
}

export default Shell
