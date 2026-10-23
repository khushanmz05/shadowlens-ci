import { useEffect, useMemo, useState } from 'react'
import { AlertTriangle, BarChart3, CheckCircle2, Download, FileText, ShieldAlert } from 'lucide-react'
import { Link } from 'react-router-dom'

const API = (import.meta.env.VITE_API_URL || '/api').replace(/\/$/, '')
type Transcript = { id: string | number; filename: string; privacy_leak_flag?: boolean; privacy_leak_prob?: number; illegal_request_category?: string; illegal_request_prob?: number; usage_quality_label?: string }
type Finding = Transcript & { incidentMatch: boolean }

const confidence = (value?: number) => value == null ? 'Not available' : `${(value * 100).toFixed(1)}%`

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
  const findings: Finding[] = transcripts.map(item => ({ ...item, incidentMatch: incidentIds.has(item.id) }))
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

  return <section className="page report-page"><div className="section-heading intro"><div><span className="eyebrow">ADMIN REPORTING</span><h2>Findings report</h2><p>Review classifier predictions across analysed transcripts. Predictions are not verified incidents.</p></div><a className="upload-button" href={`${API}/reports/findings.pdf`}><Download size={16}/>Download PDF</a></div>{error ? <div className="empty-state"><AlertTriangle size={28}/><strong>{error}</strong><p>Check that the backend is running and refresh the page.</p></div> : <><div className="report-summary"><ReportStat icon={FileText} label="Analysed transcripts" value={transcripts.length}/><ReportStat icon={AlertTriangle} label="Findings feed matches" value={incidents.length}/><ReportStat icon={BarChart3} label="Categories" value={categoryCounts.length}/><ReportStat icon={CheckCircle2} label="Verified incidents" value="Not available"/></div><div className="report-grid"><div className="panel"><div className="panel-heading"><h3>Classification summary</h3><span className="muted">Real API results</span></div>{categoryCounts.length ? <div className="category-list">{categoryCounts.map(([label, count]) => <div className="category-row" key={label}><span>{label}</span><strong>{count}</strong></div>)}</div> : <div className="report-empty">No classification findings available.</div>}</div><div className="panel report-note"><ShieldAlert size={22}/><div><h3>Interpretation</h3><p>Classifier predictions and findings-feed matches are shown separately. The backend does not provide verified incident status, so it is displayed as <strong>Not available</strong>.</p></div></div></div><div className="panel findings-panel"><div className="panel-heading"><h3>Transcript findings</h3><span className="muted">{findings.length} records</span></div>{findings.length ? <div className="finding-list">{findings.map(item => <div className="finding-card" key={item.id}><div className="finding-card-title"><Link to={`/transcripts/${item.id}`}><FileText size={16}/>{item.filename}</Link><span className={`pill ${item.incidentMatch ? 'danger' : 'safe'}`}>{item.incidentMatch ? 'Findings feed match' : 'Prediction only'}</span></div><div className="finding-details"><div><span>Privacy prediction</span><strong>{item.privacy_leak_flag ? 'Flagged' : 'Clear'} · {confidence(item.privacy_leak_prob)}</strong></div><div><span>Illegal request prediction</span><strong>{item.illegal_request_category || 'None'} · {confidence(item.illegal_request_prob)}</strong></div><div><span>Verified incident</span><strong className="unavailable-text">Not available</strong></div></div><Link className="evidence-link" to={`/transcripts/${item.id}`}>Inspect transcript evidence</Link></div>)}</div> : <div className="report-empty">No analysed transcripts are available.</div>}</div></>}</section>
}

function ReportStat({ icon: Icon, label, value }: { icon: typeof FileText; label: string; value: string | number }) { return <div className="report-stat"><div className="report-stat-icon"><Icon size={17}/></div><div><span>{label}</span><strong>{value}</strong></div></div> }
