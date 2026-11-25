import CountTile from '@/components/CountTile'
import { formatScore, type Trends } from '@/lib/trends'

// The four totals at the top of Usage trends (issue #67), in the same plain
// count style as Needs attention. The page description names the range.

export function TrendCounts({ summary }: { summary: Trends['summary'] }) {
  const score = formatScore(summary.average_score)
  return (
    <section aria-label="Totals for the range" className="grid gap-3.5 sm:grid-cols-2 xl:grid-cols-4">
      <CountTile value={summary.total_transcripts} label={summary.total_transcripts === 1 ? 'transcript' : 'transcripts'}/>
      <CountTile value={summary.classified_transcripts} label="with a quality label"/>
      <CountTile value={summary.missing_quality} label="without a quality label"/>
      <CountTile value={summary.average_score == null ? 'Not available' : score.replace(' / 5', '')} label={summary.average_score == null ? 'average score' : 'average score out of 5'}/>
    </section>
  )
}

export default TrendCounts
