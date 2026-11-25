// Reports (issue #67, PR 5): real counts from the transcript list. Predictions
// come from the classifier; confirmed incidents and false alarms are admin
// verdicts. Pure functions with type-only app imports, so Node's test runner
// loads this file directly (tests/reports.test.ts).
import type { Transcript } from '@/lib/types'
import { isAwaitingVerdict } from './attention.ts'
import { HAZARD_KEYS } from './transcriptList.ts'

export type ReportCounts = { analysed: number; confirmed: number; falseAlarms: number; awaiting: number }
/** `hazard: null` collects verdicts on transcripts the classifier gave no hazard. */
export type HazardRow = { hazard: string | null; predicted: number; confirmed: number; falseAlarms: number; awaiting: number }

const verdictOf = (record: Transcript) => record.verdict?.verdict

export function reportCounts(records: Transcript[]): ReportCounts {
  return {
    analysed: records.length,
    confirmed: records.filter(r => verdictOf(r) === 'confirmed').length,
    falseAlarms: records.filter(r => verdictOf(r) === 'false_alarm').length,
    awaiting: records.filter(isAwaitingVerdict).length,
  }
}

function row(records: Transcript[], hazard: string | null): HazardRow {
  const matching = records.filter(r => (r.hazard ?? null) === hazard)
  return {
    hazard,
    predicted: hazard ? matching.length : 0,
    confirmed: matching.filter(r => verdictOf(r) === 'confirmed').length,
    falseAlarms: matching.filter(r => verdictOf(r) === 'false_alarm').length,
    awaiting: matching.filter(isAwaitingVerdict).length,
  }
}

/** One row per hazard in the app's fixed order, then "no hazard predicted" if it has any verdict. */
export function hazardRows(records: Transcript[]): HazardRow[] {
  const rows = HAZARD_KEYS.map(hazard => row(records, hazard))
  const none = row(records, null)
  return none.confirmed || none.falseAlarms ? [...rows, none] : rows
}

export function hazardLinks(hazard: string) {
  return {
    predicted: `/transcripts?hazard=${hazard}`,
    confirmed: `/incidents?hazard=${hazard}`,
    falseAlarms: `/transcripts?hazard=${hazard}&verdict=false_alarm`,
    awaiting: `/transcripts?hazard=${hazard}&verdict=none`,
  }
}
