import { useEffect, useMemo, useState } from 'react'
import { AlertTriangle, ArrowDownWideNarrow, ArrowUpNarrowWide, BarChart3, CheckCircle2, Download, FileText, ShieldAlert } from 'lucide-react'
import { Link } from 'react-router-dom'
import type { ColumnDef } from '@tanstack/react-table'
import { TablePager, useDataTable, type Features } from '../components/DataTable'
import { downloadFile } from '../auth'

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
type Transcript = { id: string | number; filename: string; privacy_leak_flag?: boolean; privacy_leak_prob?: number; illegal_request_category?: string; illegal_request_prob?: number; usage_quality_label?: string; verdict?: { verdict: string } | null }
type Finding = Transcript & { incidentMatch: boolean }

const confidence = (value?: number) => value == null ? 'Not available' : `${(value * 100).toFixed(1)}%`

// The findings list is rendered as cards, so these columns only drive sorting
// (via the sort picker) and pagination through the shared table engine (#46).
const findingColumns: ColumnDef<Features, Finding, any>[] = [
  { id: 'filename', header: 'Transcript', accessorFn: row => row.filename.toLowerCase() },
  { id: 'match', header: 'Findings feed match', accessorFn: row => (row.incidentMatch ? 1 : 0) },
  { id: 'privacy', header: 'Privacy confidence', accessorFn: row => row.privacy_leak_prob ?? undefined, sortUndefined: 'last' },
  { id: 'illegal', header: 'Illegal request confidence', accessorFn: row => row.illegal_request_prob ?? undefined, sortUndefined: 'last' },
]

export default function FindingsReport() {
  const [transcripts, setTranscripts] = useState<Transcript[]>([])
  const [incidents, setIncidents] = useState<Transcript[]>([])
  const [error, setError] = useState('')
  useEffect(() => {
    Promise.all([
      fetch(`${API}/transcripts`).then(response => response.json()),
      fetch(`${API}/incidents`).then(response => response.json()),
    ]).then(([all, flagged]) => { setTranscripts(all); setIncidents(flagged) }).catch(() => setError('Report data is unavailable'))
  }, [])

  const incidentIds = useMemo(() => new Set(incidents.map(item => item.id)), [incidents])
  const findings: Finding[] = useMemo(() => transcripts.map(item => ({ ...item, incidentMatch: incidentIds.has(item.id) })), [transcripts, incidentIds])
  const findingsTable = useDataTable({ columns: findingColumns, data: findings, getRowId: row => String(row.id) })
  const sort = findingsTable.state.sorting[0]
  const pageFindings = findingsTable.getRowModel().rows.map(row => row.original)
  const categoryCounts = useMemo(() => {
    const counts = new Map<string, number>()
    transcripts.forEach(item => {
      if (item.privacy_leak_flag) counts.set('Privacy leak prediction', (counts.get('Privacy leak prediction') || 0) + 1)
      if (item.illegal_request_category && item.illegal_request_category !== 'none') {
        const label = item.illegal_request_category
        counts.set(label, (counts.get(label) || 0) + 1)
      }
    })
    return [...counts.entries()].sort((a, b) => b[1] - a[1])
  }, [transcripts])

  return <section className="page report-page"><div className="section-heading intro"><div><span className="eyebrow">ADMIN REPORTING</span><h2>Findings report</h2><p>Review classifier predictions across analysed transcripts. Predictions are not verified incidents until an admin confirms them.</p></div><button type="button" className="upload-button" onClick={() => downloadFile('/reports/findings.pdf', 'shadowlens-findings-report.pdf').catch(e => setError(e.message))}><Download size={16}/>Download PDF</button></div>{error ? <div className="empty-state"><AlertTriangle size={28}/><strong>{error}</strong><p>Check that the backend is running and refresh the page.</p></div> : <><div className="report-summary"><ReportStat icon={FileText} label="Analysed transcripts" value={transcripts.length}/><ReportStat icon={AlertTriangle} label="Findings feed matches" value={incidents.length}/><ReportStat icon={BarChart3} label="Categories" value={categoryCounts.length}/><ReportStat icon={CheckCircle2} label="Verified incidents" value={transcripts.filter(item => item.verdict?.verdict === 'confirmed').length}/></div><div className="report-grid"><div className="panel"><div className="panel-heading"><h3>Classification summary</h3><span className="muted">Real API results</span></div>{categoryCounts.length ? <div className="category-list">{categoryCounts.map(([label, count]) => <div className="category-row" key={label}><span>{label}</span><strong>{count}</strong></div>)}</div> : <div className="report-empty">No classification findings available.</div>}</div><div className="panel report-note"><ShieldAlert size={22}/><div><h3>Interpretation</h3><p>Classifier predictions and findings-feed matches are shown separately. A transcript only counts as a <strong>verified incident</strong> once an organisation admin confirms it on the transcript page.</p></div></div></div><div className="panel findings-panel"><div className="panel-heading"><h3>Transcript findings</h3>{findings.length > 1 && <div className="findings-sort"><label className="filter-field"><span>Sort by</span><select value={sort?.id ?? ''} onChange={event => findingsTable.setSorting(event.target.value ? [{ id: event.target.value, desc: sort?.desc ?? true }] : [])}><option value="">Default order</option>{findingColumns.map(column => <option key={column.id} value={column.id}>{column.header as string}</option>)}</select></label>{sort && <button type="button" className="sort-direction" onClick={() => findingsTable.setSorting([{ ...sort, desc: !sort.desc }])} aria-label={sort.desc ? 'Sorted descending, switch to ascending' : 'Sorted ascending, switch to descending'}>{sort.desc ? <ArrowDownWideNarrow size={14}/> : <ArrowUpNarrowWide size={14}/>}{sort.desc ? 'Desc' : 'Asc'}</button>}</div>}</div>{findings.length ? <><div className="finding-list">{pageFindings.map(item => <div className="finding-card" key={item.id}><div className="finding-card-title"><Link to={`/transcripts/${item.id}`}><FileText size={16}/>{item.filename}</Link><span className={`pill ${item.incidentMatch ? 'danger' : 'safe'}`}>{item.incidentMatch ? 'Findings feed match' : 'Prediction only'}</span></div><div className="finding-details"><div><span>Privacy prediction</span><strong>{item.privacy_leak_flag ? 'Flagged' : 'Clear'} · {confidence(item.privacy_leak_prob)}</strong></div><div><span>Illegal request prediction</span><strong>{item.illegal_request_category || 'None'} · {confidence(item.illegal_request_prob)}</strong></div><div><span>Review verdict</span><strong className={item.verdict ? undefined : 'unavailable-text'}>{item.verdict?.verdict === 'confirmed' ? 'Confirmed incident' : item.verdict?.verdict === 'false_alarm' ? 'False alarm' : 'Not reviewed'}</strong></div></div><Link className="evidence-link" to={`/transcripts/${item.id}`}>Inspect transcript evidence</Link></div>)}</div><TablePager table={findingsTable} total={findings.length}/></> : <div className="report-empty">No analysed transcripts are available.</div>}</div></>}</section>
}

function ReportStat({ icon: Icon, label, value }: { icon: typeof FileText; label: string; value: string | number }) { return <div className="report-stat"><div className="report-stat-icon"><Icon size={17}/></div><div><span>{label}</span><strong>{value}</strong></div></div> }
