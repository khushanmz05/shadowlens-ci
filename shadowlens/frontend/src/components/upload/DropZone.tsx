import { useEffect, useRef, useState } from 'react'
import { Upload } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

// Where transcripts go in (issue #67): drop files on the zone, or choose them
// with the button (the keyboard path). Dropping files elsewhere on the page
// does nothing instead of making the browser open the file.

export function DropZone({ onFiles, hint, disabled }: { onFiles: (files: File[]) => void; hint: string; disabled?: boolean }) {
  const input = useRef<HTMLInputElement>(null)
  const depth = useRef(0)
  const [over, setOver] = useState(false)

  useEffect(() => {
    const stop = (event: DragEvent) => { if (event.dataTransfer?.types.includes('Files')) event.preventDefault() }
    window.addEventListener('dragover', stop)
    window.addEventListener('drop', stop)
    return () => { window.removeEventListener('dragover', stop); window.removeEventListener('drop', stop) }
  }, [])

  const hasFiles = (event: React.DragEvent) => event.dataTransfer.types.includes('Files')

  return (
    <div
      data-dropzone
      onDragEnter={event => { if (disabled || !hasFiles(event)) return; event.preventDefault(); depth.current++; setOver(true) }}
      onDragOver={event => { if (disabled || !hasFiles(event)) return; event.preventDefault(); event.dataTransfer.dropEffect = 'copy' }}
      onDragLeave={() => { depth.current = Math.max(0, depth.current - 1); if (!depth.current) setOver(false) }}
      onDrop={event => {
        event.preventDefault(); depth.current = 0; setOver(false)
        if (!disabled) onFiles(Array.from(event.dataTransfer.files))
      }}
      className={cn(
        'grid justify-items-center gap-3 rounded-[10px] border-2 border-dashed px-6 py-10 text-center transition-colors motion-reduce:transition-none',
        over ? 'border-focus bg-surface' : 'border-hairline bg-surface/60',
        disabled && 'opacity-60',
      )}
    >
      <Upload aria-hidden="true" size={28} strokeWidth={1.75} className={over ? 'text-focus' : 'text-muted-ink'}/>
      <p className="text-[17px] font-bold text-ink">{over ? 'Drop to add these files' : 'Drop transcript files here'}</p>
      <Button type="button" variant="secondary" disabled={disabled} onClick={() => input.current?.click()}>Choose files</Button>
      <p className="text-[13px] text-muted-ink">{hint}</p>
      <input
        ref={input}
        type="file"
        multiple
        accept=".txt,.json,text/plain,application/json"
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
        onChange={event => { onFiles(Array.from(event.target.files ?? [])); event.target.value = '' }}
      />
    </div>
  )
}

export default DropZone
