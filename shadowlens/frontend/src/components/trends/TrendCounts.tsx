import CountTile from '@/components/CountTile'
import { formatScore, type Trends } from '@/lib/trends'

// The four totals at the top of Usage trends (issue #67), in the same plain
// count style as Needs attention. The page description names the range.

export function TrendCounts({ summary }: { summary: Trends['summary'] }) {
  const { average_score: score, classified_transcripts: classified, total_transcripts: total } = summary
  return (
    <section aria-label="Totals for the range" className="grid gap-3.5 sm:grid-cols-2">
      <CountTile value={score == null ? 'Not available' : formatScore(score)} label="average quality score"/>
      <CountTile value={`${classified} of ${total}`} label={`${total === 1 ? 'transcript has' : 'transcripts have'} a quality label`}/>
    </section>
  )
}

export default TrendCounts
