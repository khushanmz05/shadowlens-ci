import { Fragment, useEffect, useMemo, useState } from 'react'
import { BrowserRouter, NavLink, Route, Routes, useLocation, useNavigate, useParams } from 'react-router-dom'
import { AlertTriangle, ArrowLeft, BarChart3, Building2, CheckCircle2, ChevronRight, Clock, Download, FileBarChart, FileText, Info, LayoutDashboard, Lock, LogOut, Plus, Search, Settings, Shield, ShieldAlert, ShieldCheck, SlidersHorizontal, Trash2, TrendingUp, Upload, X } from 'lucide-react'
import './App.css'
import FindingsReport from './pages/FindingsReport'
import UsageTrends from './pages/UsageTrends'
import { AuthGate, downloadFile, useAuth } from './auth'
import { NewOrganisationPage, OrganisationPage } from './pages/Organisation'
import InvitePage from './pages/Invite'
import FilterBar, { EMPTY_FILTERS, buildQuery, countActive, type Filters, type Organisation } from './components/FilterBar'
import DataTable, { type Features } from './components/DataTable'
import ReviewPanel, { VERDICT_LABELS, type Verdict } from './components/ReviewPanel'
import type { ColumnDef, SortingState } from '@tanstack/react-table'

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
type Transcript = { id: string | number; filename: string; uploaded_at?: string; privacy_leak_flag?: boolean; privacy_leak_prob?: number; illegal_request_category?: string; illegal_request_prob?: number; usage_quality_label?: string; usage_metrics?: Metrics; verdict?: Verdict | null }
type MetricValue = number | { value?: number | null; unit?: string; definition?: string }
type Metrics = { transcript_length?: MetricValue | null; human_content_chars?: number | null; ai_content_chars?: number | null; human_share_percent?: number | null; ai_share_percent?: number | null; tool_calls?: number | null; external_tool_calls?: number | null }
type Detail = Transcript & { content?: string | null; parsed_entries?: unknown[]; raw_result?: unknown; content_purged_at?: string | null; content_expires_at?: string | null; record_expires_at?: string | null; retention_preset?: string; content_restricted?: boolean; verdict_history?: Verdict[]; permissions?: { read_content: boolean; delete: boolean; review?: boolean } }
const RETENTION_LABELS: Record<string, string> = { '1_week': '1 week', '1_month': '1 month', '1_year': '1 year' }
const formatDay = (value?: string | null) => value ? new Date(value).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : 'unknown date'

const numericMetric = (value?: MetricValue | null) => typeof value === 'object' ? value?.value : value
const unknownMetric = (value?: MetricValue | null) => numericMetric(value) == null ? 'Unavailable' : numericMetric(value)!.toLocaleString()
async function get<T>(path: string): Promise<T> { const response = await fetch(`${API}${path}`); if (!response.ok) throw new Error(`Request failed (${response.status})`); return response.json() }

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

function Stat({ icon: Icon, label, value, note, tone = '' }: { icon: typeof Shield; label: string; value: string | number; note: string; tone?: string }) { return <div className="stat-card"><div className={`stat-icon ${tone}`}><Icon size={18}/></div><div><span className="stat-label">{label}</span><strong>{value}</strong><small>{note}</small></div></div> }
function ErrorState({ message }: { message: string }) { return <div className="empty-state"><AlertTriangle size={26}/><strong>Couldn’t load workspace data</strong><p>{message}. Start the backend at <code>localhost:8000</code> and refresh.</p></div> }

function Overview() {
  const [items, setItems] = useState<Transcript[]>([]); const [error, setError] = useState(''); const [loading, setLoading] = useState(true)
  useEffect(() => { get<Transcript[]>('/transcripts').then(setItems).catch(e => setError(e.message)).finally(() => setLoading(false)) }, [])
  const flagged = items.filter(x => x.privacy_leak_flag).length; const quality = items.filter(x => x.usage_quality_label).length
  return <section className="page"><div className="hero-card"><div><span className="eyebrow light">SECURITY OVERVIEW</span><h2>See what your conversations reveal.</h2><p>ShadowLens classifies transcript risk, detects privacy leaks, and summarizes usage quality across your workspace.</p></div><div className="hero-logo-crop"><img src="/shadowlens-logo.png" alt="" /></div></div>{error ? <ErrorState message={error}/> : loading ? <div className="loading workspace-loading">Loading workspace data…</div> : <><div className="stats-grid"><Stat icon={FileText} label="Transcripts" value={items.length} note="Analyzed records"/><Stat icon={ShieldAlert} label="Privacy flags" value={flagged} note="Potential leaks" tone="red"/><Stat icon={BarChart3} label="Classified" value={quality} note="With quality labels" tone="blue"/><Stat icon={CheckCircle2} label="Clear rate" value={items.length ? `${Math.round((items.length-flagged)/items.length*100)}%` : '—'} note="No privacy flag" tone="green"/></div><div className="panel trend-teaser"><div className="panel-heading"><h3>Usage-quality trends</h3><NavLink to="/trends" className="text-link">Open trends <ChevronRight size={15}/></NavLink></div><p className="trend-hint">Track how usage quality changes over time, and compare teams or users when those links exist. Transcripts without a stored classification are reported as missing data, never scored as zero.</p></div><div className="section-heading"><div><span className="eyebrow">RECENT ACTIVITY</span><h2>Latest transcripts</h2></div><NavLink to="/transcripts" className="text-link">View all <ChevronRight size={15}/></NavLink></div><TranscriptTable items={items.slice(0, 5)} /></>}</section>
}

/** Column definitions for every transcript listing (Overview, Transcripts, Incidents). */
const transcriptColumns: ColumnDef<Features, Transcript, any>[] = [
  {
    accessorKey: 'filename',
    header: 'Transcript',
    cell: ({ row }) => <div className="file-cell"><span className="file-icon"><FileText size={16}/></span><div><strong>{row.original.filename}</strong><small>ID {row.original.id}</small></div></div>,
  },
  {
    id: 'privacy',
    accessorFn: row => (row.privacy_leak_flag ? 1 : 0),
    header: 'Privacy',
    cell: ({ row }) => <span className={`pill ${row.original.privacy_leak_flag ? 'danger' : 'safe'}`}>{row.original.privacy_leak_flag ? 'Flagged' : 'Clear'}</span>,
  },
  {
    id: 'quality',
    accessorFn: row => row.usage_quality_label ?? undefined,
    sortUndefined: 'last',
    header: 'Usage quality',
    cell: ({ row }) => row.original.usage_quality_label || <span className="muted">Unavailable</span>,
  },
  {
    id: 'metrics',
    accessorFn: row => numericMetric(row.usage_metrics?.transcript_length) ?? -1,
    header: 'Metrics',
    sortDescFirst: true,
    cell: ({ row }) => <div className="metric-cell"><span className="metric-summary">{numericMetric(row.original.usage_metrics?.transcript_length) == null ? 'Unavailable' : `${numericMetric(row.original.usage_metrics?.transcript_length)!.toLocaleString()} chars`}</span><small className="metric-share">{row.original.usage_metrics?.human_share_percent == null ? 'Share unavailable' : `${row.original.usage_metrics.human_share_percent}% human · ${row.original.usage_metrics.ai_share_percent ?? '—'}% AI`}</small></div>,
  },
  {
    id: 'verdict',
    accessorFn: row => (row.verdict ? VERDICT_LABELS[row.verdict.verdict] : undefined),
    sortUndefined: 'last',
    header: 'Verdict',
    cell: ({ row }) => row.original.verdict
      ? <span className={`pill ${row.original.verdict.verdict === 'confirmed' ? 'danger' : 'safe'}`}>{row.original.verdict.verdict === 'confirmed' ? 'Confirmed' : 'False alarm'}</span>
      : <span className="muted">Not reviewed</span>,
  },
  {
    id: 'uploaded_at',
    accessorFn: row => row.uploaded_at ?? undefined,
    sortUndefined: 'last',
    sortDescFirst: true,
    header: 'Uploaded',
    cell: ({ row }) => <span className="muted">{row.original.uploaded_at ? new Date(row.original.uploaded_at).toLocaleDateString() : '—'}</span>,
  },
  {
    id: 'open',
    header: '',
    enableSorting: false,
    cell: () => <ChevronRight size={16} className="muted"/>,
  },
]

const transcriptSorting: SortingState = [{ id: 'uploaded_at', desc: true }]

function TranscriptTable({ items, paginate = false, pageSize = 10 }: { items: Transcript[]; paginate?: boolean; pageSize?: number }) {
  const navigate = useNavigate()
  return <DataTable
    columns={transcriptColumns}
    data={items}
    getRowId={row => String(row.id)}
    initialSorting={transcriptSorting}
    paginate={paginate}
    pageSize={pageSize}
    onRowClick={row => navigate(`/transcripts/${row.id}`)}
    emptyState={<div className="empty-state compact"><FileText size={24}/><strong>No transcripts yet</strong><p>Upload a .txt or .json conversation to begin analysis.</p></div>}
  />
}

/** Fetch a list endpoint, re-requesting whenever the active filters change. */
function useFilteredRecords(path: string, filters: Filters) {
  const [items, setItems] = useState<Transcript[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const query = buildQuery(filters)
  useEffect(() => {
    let cancelled = false
    setLoading(true)
    fetch(`${API}${path}${query ? `?${query}` : ''}`)
      .then(async response => {
        if (!response.ok) {
          const payload = await response.json().catch(() => null)
          const detail = payload?.detail
          const message = typeof detail === 'string'
            ? detail
            : Array.isArray(detail)
              ? detail.map(entry => entry?.msg).filter(Boolean).join('; ')
              : null
          throw new Error(message || `Request failed (${response.status})`)
        }
        return response.json()
      })
      .then((payload: Transcript[]) => { if (!cancelled) { setItems(payload); setError('') } })
      .catch(err => { if (!cancelled) setError(err instanceof Error ? err.message : 'Request failed') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [path, query])
  return { items, error, loading }
}

function FilteredEmptyState({ onClear }: { onClear: () => void }) {
  return <div className="empty-state compact"><SlidersHorizontal size={24}/><strong>No records match these filters</strong><p>Try widening the date range or clearing a filter.</p><button type="button" className="text-link empty-clear" onClick={onClear}>Clear filters <X size={13}/></button></div>
}

function Transcripts() {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS)
  const [organisations, setOrganisations] = useState<Organisation[]>([])
  const [query, setQuery] = useState('')
  const { items, error, loading } = useFilteredRecords('/transcripts', filters)
  useEffect(() => { get<Organisation[]>('/organisations').then(setOrganisations).catch(() => setOrganisations([])) }, [])
  const filtered = useMemo(() => items.filter(x => x.filename.toLowerCase().includes(query.toLowerCase())), [items, query])
  const anyFilter = countActive(filters) > 0
  return <section className="page"><div className="section-heading intro"><div><span className="eyebrow">ANALYSIS LIBRARY</span><h2>Transcripts</h2><p>Search and inspect every analyzed conversation.</p></div><NavLink className="upload-button" to="/upload"><Upload size={16}/>Upload</NavLink></div><FilterBar filters={filters} onChange={setFilters} organisations={organisations}/><div className="toolbar"><div className="search"><Search size={17}/><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Search filenames..."/>{query && <button onClick={() => setQuery('')}><X size={15}/></button>}</div><span className="result-count">{loading ? 'Loading…' : `${filtered.length} record${filtered.length === 1 ? '' : 's'}`}</span></div>{error ? <ErrorState message={error}/> : loading ? <div className="loading workspace-loading">Loading transcripts…</div> : filtered.length ? <TranscriptTable items={filtered} paginate pageSize={10}/> : anyFilter ? <FilteredEmptyState onClear={() => setFilters(EMPTY_FILTERS)}/> : <TranscriptTable items={filtered}/>}</section> }

function Incidents() {
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS)
  const [organisations, setOrganisations] = useState<Organisation[]>([])
  const { items, error, loading } = useFilteredRecords('/incidents', filters)
  useEffect(() => { get<Organisation[]>('/organisations').then(setOrganisations).catch(() => setOrganisations([])) }, [])
  const anyFilter = countActive(filters) > 0
  return <section className="page"><div className="section-heading intro"><div><span className="eyebrow">RISK MONITORING</span><h2>Incidents</h2><p>Transcripts requiring attention based on classifier findings.</p></div></div><FilterBar filters={filters} onChange={setFilters} organisations={organisations}/>{error ? <ErrorState message={error}/> : loading ? <div className="loading workspace-loading">Loading incidents…</div> : items.length ? <TranscriptTable items={items} paginate pageSize={10}/> : anyFilter ? <FilteredEmptyState onClear={() => setFilters(EMPTY_FILTERS)}/> : <div className="empty-state"><CheckCircle2 size={30}/><strong>No incidents detected</strong><p>Your analyzed transcripts currently have no reported incidents.</p></div>}</section>
}

function Detail() { const { id } = useParams(); const navigate = useNavigate(); const [item, setItem] = useState<Detail | null>(null); const [error, setError] = useState(''); const [deleting, setDeleting] = useState(false); useEffect(() => { get<Detail>(`/transcripts/${id}`).then(setItem).catch(e => setError(e.message)) }, [id]); async function remove() { if (!item || !window.confirm(`Permanently delete "${item.filename}" and all its findings? This cannot be undone.`)) return; setDeleting(true); try { const res = await fetch(`${API}/transcripts/${item.id}`, { method: 'DELETE' }); if (!res.ok && res.status !== 404) throw new Error(`Delete failed (${res.status})`); navigate('/transcripts') } catch (err) { setError(err instanceof Error ? err.message : 'Delete failed'); setDeleting(false) } } if (error) return <section className="page"><button className="back-button" onClick={() => navigate(-1)}><ArrowLeft size={16}/> Back</button><ErrorState message={error}/></section>; if (!item) return <section className="page"><div className="loading">Loading transcript…</div></section>; const m = item.usage_metrics || {}; return <section className="page detail-page"><button className="back-button" onClick={() => navigate(-1)}><ArrowLeft size={16}/> Back to transcripts</button><div className="detail-title"><div><span className="eyebrow">TRANSCRIPT INSPECTION</span><h2>{item.filename}</h2><p>Record {item.id} · {item.uploaded_at ? new Date(item.uploaded_at).toLocaleString() : 'Upload date unavailable'}</p><p className="retention-note"><Clock size={13}/>{item.content_purged_at ? `Content removed on ${formatDay(item.content_purged_at)} · findings kept until ${formatDay(item.record_expires_at)}` : item.content_expires_at ? `Content kept until ${formatDay(item.content_expires_at)} (${RETENTION_LABELS[item.retention_preset ?? ''] ?? 'default'} retention) · findings until ${formatDay(item.record_expires_at)}` : 'Retention date unavailable: upload date unknown'}</p></div><div className="detail-actions"><span className={`pill ${item.privacy_leak_flag ? 'danger' : 'safe'}`}>{item.privacy_leak_flag ? 'Privacy flagged' : 'No privacy flag'}</span><button type="button" className="upload-button" onClick={() => downloadFile(`/transcripts/${item.id}/report.pdf`, `shadowlens-transcript-${item.id}.pdf`).catch(e => setError(e.message))}><Download size={15}/>Download PDF</button>{item.permissions?.delete && <button type="button" className="danger-button" onClick={remove} disabled={deleting}><Trash2 size={15}/>{deleting ? 'Deleting…' : 'Delete'}</button>}</div></div><ReviewPanel<Detail> transcriptId={item.id} verdict={item.verdict} history={item.verdict_history} canReview={!!item.permissions?.review} onSaved={setItem}/><div className="detail-grid"><div className="panel"><div className="panel-heading"><h3>Usage metrics</h3><span className="muted">Characters, not tokens</span></div><div className="metric-grid"><Metric label="Transcript length" value={unknownMetric(m.transcript_length)}/><Metric label="Human content" value={unknownMetric(m.human_content_chars)}/><Metric label="AI content" value={unknownMetric(m.ai_content_chars)}/><Metric label="Human share" value={m.human_share_percent == null ? 'Unavailable' : `${m.human_share_percent}%`}/><Metric label="AI share" value={m.ai_share_percent == null ? 'Unavailable' : `${m.ai_share_percent}%`}/><Metric label="Tool calls" value={unknownMetric(m.tool_calls)}/></div></div><div className="panel"><div className="panel-heading"><h3>Classifier findings</h3></div><div className="finding"><span>Privacy leak probability</span><strong>{item.privacy_leak_prob == null ? 'Unavailable' : `${Math.round(item.privacy_leak_prob*100)}%`}</strong></div><div className="finding"><span>Illegal request category</span><strong>{item.illegal_request_category || 'Unavailable'}</strong></div><div className="finding"><span>Usage quality</span><strong>{item.usage_quality_label || 'Unavailable'}</strong></div></div></div><div className="panel transcript-content"><div className="panel-heading"><h3>Conversation content</h3><span className="muted">{item.content_restricted ? 'Restricted' : `${item.parsed_entries?.length ?? 0} parsed entries`}</span></div>{item.content_restricted ? <div className="purged-state"><Lock size={20}/><div><strong>Conversation hidden</strong><p>Managers see classification findings and metrics only. Raw conversation text is limited to organisation admins (see the legal and consent write-up).</p></div></div> : item.content_purged_at ? <div className="purged-state"><Clock size={20}/><div><strong>Content removed under the retention policy</strong><p>The conversation text was deleted on {formatDay(item.content_purged_at)}. Classification findings and usage metrics are kept until {formatDay(item.record_expires_at)}.</p></div></div> : <pre>{item.content || 'Content unavailable for this transcript.'}</pre>}</div></section> }
function Metric({ label, value }: { label: string; value: string }) { return <div className="metric"><span>{label}</span><strong className={value === 'Unavailable' ? 'unavailable' : ''}>{value}</strong></div> }
type UploadLimits = { max_file_bytes: number; max_bulk_files: number; allowed_extensions: string[] }
const formatBytes = (size: number) => size >= 1024 * 1024 ? `${+(size / (1024 * 1024)).toFixed(1)} MB` : size >= 1024 ? `${Math.round(size / 1024)} KB` : `${size} bytes`
// Client-side mirror of backend/app/validation.py; the backend stays authoritative.
function fileIssue(file: File, limits: UploadLimits | null) {
  if (!limits) return ''
  const dot = file.name.lastIndexOf('.')
  const extension = dot > 0 ? file.name.slice(dot).toLowerCase() : ''
  if (!limits.allowed_extensions.includes(extension)) return `Unsupported type · use ${limits.allowed_extensions.join(' or ')}`
  if (file.size > limits.max_file_bytes) return `Too large · limit ${formatBytes(limits.max_file_bytes)}`
  if (file.size === 0) return 'Empty file'
  return ''
}
async function readError(res: Response) {
  const payload = await res.json().catch(() => null)
  if (payload?.detail) return String(payload.detail)
  return res.status === 413 ? 'Upload is too large for the server. Select fewer or smaller files.' : `Upload failed (${res.status})`
}

function UploadPage() { const navigate = useNavigate(); const { activeOrganisation } = useAuth(); const [files, setFiles] = useState<File[]>([]); const [result, setResult] = useState<{ total: number; uploaded: Transcript[]; errors: { filename: string; message: string }[] } | null>(null); const [message, setMessage] = useState(''); const [busy, setBusy] = useState(false); const [limits, setLimits] = useState<UploadLimits | null>(null); useEffect(() => { get<UploadLimits>('/upload-limits').then(setLimits).catch(() => setLimits(null)) }, []); const issues = files.map(file => fileIssue(file, limits)); const invalidCount = issues.filter(Boolean).length; const tooMany = limits != null && files.length > limits.max_bulk_files; const blocked = invalidCount > 0 || tooMany || !activeOrganisation; function removeFile(index: number) { setFiles(current => current.filter((_, i) => i !== index)); setResult(null); setMessage('') } function selectFiles(selected: FileList | null) { setFiles(selected ? Array.from(selected) : []); setResult(null); setMessage('') } async function submit(e: React.FormEvent) { e.preventDefault(); if (!files.length || blocked) return; setBusy(true); setMessage(''); setResult(null); try { const body = new FormData(); files.forEach(file => body.append('files', file)); const res = await fetch(`${API}/transcripts/bulk`, { method: 'POST', body }); if (!res.ok) throw new Error(await readError(res)); setResult(await res.json()) } catch (err) { setMessage(err instanceof Error ? err.message : 'Upload failed') } finally { setBusy(false) } } return <section className="page upload-page"><button className="back-button" onClick={() => navigate(-1)}><ArrowLeft size={16}/> Back</button><div className="upload-wrap"><span className="eyebrow">NEW ANALYSIS</span><h2>Upload transcripts</h2><p>Select one or several .txt or .json conversations. ShadowLens analyses every file and reports any file that needs attention.</p><form onSubmit={submit}>{activeOrganisation ? <div className="upload-org"><Building2 size={14}/><span>Uploading into</span><strong>{activeOrganisation.organisation_name}</strong></div> : <div className="form-error">You are not a member of any organisation yet, so you cannot upload. <NavLink to="/organisations/new">Create an organisation</NavLink> or ask an admin to add you.</div>}<label className="dropzone"><Upload size={30}/><strong>{files.length ? `${files.length} file${files.length === 1 ? '' : 's'} selected` : 'Choose transcript files'}</strong><span>{files.length ? files.map(file => file.name).join(' · ') : limits ? `TXT or JSON · up to ${formatBytes(limits.max_file_bytes)} each · max ${limits.max_bulk_files} files` : 'TXT or JSON · select multiple files at once'}</span><input type="file" multiple accept=".txt,.json,text/plain,application/json" onChange={e => selectFiles(e.target.files)}/></label>{files.length > 0 && <div className="selected-files"><div className="selected-files-heading"><strong>Selected files</strong><button type="button" onClick={() => setFiles([])}>Clear</button></div>{files.map((file, index) => <div className={`selected-file ${issues[index] ? 'invalid' : ''}`} key={`${file.name}-${file.lastModified}-${index}`}><FileText size={15}/><span>{file.name}</span>{issues[index] && <em className="file-issue">{issues[index]}</em>}<small>{(file.size / 1024).toFixed(1)} KB</small><button type="button" className="file-remove" aria-label={`Remove ${file.name}`} onClick={() => removeFile(index)}><X size={13}/></button></div>)}</div>}{(invalidCount > 0 || tooMany) && <div className="form-error">{tooMany ? `Too many files: ${files.length} selected, the maximum is ${limits?.max_bulk_files} per upload.` : `${invalidCount} file${invalidCount === 1 ? '' : 's'} can't be uploaded. Remove ${invalidCount === 1 ? 'it' : 'them'} to continue.`}</div>}{message && <div className="form-error">{message}</div>}<button className="primary-button" disabled={!files.length || busy || blocked}>{busy ? `Analyzing ${files.length} file${files.length === 1 ? '' : 's'}…` : `Analyze ${files.length || ''} transcript${files.length === 1 ? '' : 's'}`} <ChevronRight size={16}/></button></form>{result && <div className="upload-result"><strong>{result.uploaded.length} of {result.total} files analyzed</strong>{result.errors.length > 0 && <div className="upload-errors">{result.errors.map(error => <div key={error.filename}><strong>{error.filename}</strong><span>{error.message}</span></div>)}</div>}<div className="result-actions"><button className="text-link" type="button" onClick={() => navigate('/transcripts')}>View transcripts <ChevronRight size={15}/></button>{result.uploaded.length === 1 && <button className="text-link" type="button" onClick={() => navigate(`/transcripts/${result.uploaded[0].id}`)}>Open transcript <ChevronRight size={15}/></button>}</div></div>}</div></section> }
function App() { if (window.location.pathname === '/invite') return <InvitePage/>; return <AuthGate><BrowserRouter><Shell><Routes><Route path="/" element={<Overview/>}/><Route path="/transcripts" element={<Transcripts/>}/><Route path="/transcripts/:id" element={<Detail/>}/><Route path="/incidents" element={<Incidents/>}/><Route path="/trends" element={<UsageTrends/>}/><Route path="/reports/findings" element={<FindingsReport/>}/><Route path="/upload" element={<UploadPage/>}/><Route path="/organisation" element={<OrganisationPage/>}/><Route path="/organisations/new" element={<NewOrganisationPage/>}/></Routes></Shell></BrowserRouter></AuthGate> }
export default App
