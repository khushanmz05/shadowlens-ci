// Server timestamps (issue #67). Rows stored before uploads carried an offset
// hold naive ISO strings that the backend writes and reads as UTC; a browser
// would read them as local time, so the offset is added here.

/** The instant a server timestamp names, or null when missing or unparsable. */
export function parseServerTime(iso: string | null | undefined): Date | null {
  if (!iso) return null
  const text = iso.trim()
  const hasOffset = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(text)
  const date = new Date(hasOffset || !text.includes('T') ? text : `${text}Z`)
  return Number.isNaN(date.getTime()) ? null : date
}
