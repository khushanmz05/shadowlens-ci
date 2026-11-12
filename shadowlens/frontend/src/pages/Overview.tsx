import type { LucideIcon } from 'lucide-react'
import { LogoMark } from '@/components/Logo'
import { useEffect, useState } from 'react'
import { NavLink } from 'react-router-dom'
import { BarChart3, CheckCircle2, ChevronRight, FileText, ShieldAlert } from 'lucide-react'
import { getJson } from '@/lib/api'
import type { Transcript } from '@/lib/types'
import { LegacyErrorState } from '@/components/states'
import TranscriptTable from '@/components/transcripts/TranscriptTable'

function Stat({ icon: Icon, label, value, note, tone = '' }: { icon: LucideIcon; label: string; value: string | number; note: string; tone?: string }) { return <div className="stat-card"><div className={`stat-icon ${tone}`}><Icon size={18}/></div><div><span className="stat-label">{label}</span><strong>{value}</strong><small>{note}</small></div></div> }

function Overview() {
  const [items, setItems] = useState<Transcript[]>([]); const [error, setError] = useState(''); const [loading, setLoading] = useState(true)
  useEffect(() => { getJson<Transcript[]>('/transcripts').then(setItems).catch(e => setError(e.message)).finally(() => setLoading(false)) }, [])
  const flagged = items.filter(x => x.privacy_leak_flag).length; const quality = items.filter(x => x.usage_quality_label).length
  return <section className="page"><div className="hero-card"><div><span className="eyebrow light">SECURITY OVERVIEW</span><h2>See what your conversations reveal.</h2><p>ShadowLens classifies transcript risk, detects privacy leaks, and summarizes usage quality across your workspace.</p></div><div className="hero-logo-crop justify-center text-white"><LogoMark size={64}/></div></div>{error ? <LegacyErrorState message={error}/> : loading ? <div className="loading workspace-loading">Loading workspace data…</div> : <><div className="stats-grid"><Stat icon={FileText} label="Transcripts" value={items.length} note="Analyzed records"/><Stat icon={ShieldAlert} label="Privacy flags" value={flagged} note="Potential leaks" tone="red"/><Stat icon={BarChart3} label="Classified" value={quality} note="With quality labels" tone="blue"/><Stat icon={CheckCircle2} label="Clear rate" value={items.length ? `${Math.round((items.length-flagged)/items.length*100)}%` : '—'} note="No privacy flag" tone="green"/></div><div className="panel trend-teaser"><div className="panel-heading"><h3>Usage-quality trends</h3><NavLink to="/trends" className="text-link">Open trends <ChevronRight size={15}/></NavLink></div><p className="trend-hint">Track how usage quality changes over time, and compare teams or users when those links exist. Transcripts without a stored classification are reported as missing data, never scored as zero.</p></div><div className="section-heading"><div><span className="eyebrow">RECENT ACTIVITY</span><h2>Latest transcripts</h2></div><NavLink to="/transcripts" className="text-link">View all <ChevronRight size={15}/></NavLink></div><TranscriptTable items={items.slice(0, 5)} /></>}</section>
}

export default Overview
