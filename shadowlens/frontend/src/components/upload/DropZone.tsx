import { useEffect, useRef, useState } from 'react'
import { Upload } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

// Where transcripts go in (issue #67). Files dropped anywhere on the page are
// added, and the zone lights up while files are dragged over the window; the
// "Choose files" button is the keyboard and touch path. Once files are listed
// the zone shrinks to one line so the list leads.

export function DropZone({ onFiles, hint, accept, compact }: { onFiles: (files: File[]) => void; hint: string; accept?: string[]; compact?: boolean }) {
  const input = useRef<HTMLInputElement>(null)
  const add = useRef(onFiles)
  const [over, setOver] = useState(false)
  useEffect(() => { add.current = onFiles }, [onFiles])

  useEffect(() => {
    let depth = 0
    const files = (event: DragEvent) => event.dataTransfer?.types.includes('Files') ?? false
    const enter = (event: DragEvent) => { if (!files(event)) return; depth++; setOver(true) }
    const leave = (event: DragEvent) => {
      if (!files(event)) return
      // No related target: the pointer left the window (some browsers miscount enter/leave).
      depth = event.relatedTarget ? Math.max(0, depth - 1) : 0
      if (!depth) setOver(false)
    }
    const over = (event: DragEvent) => { if (!files(event)) return; event.preventDefault(); if (event.dataTransfer) event.dataTransfer.dropEffect = 'copy' }
    const drop = (event: DragEvent) => {
      if (!files(event)) return
      event.preventDefault(); depth = 0; setOver(false)
      add.current(Array.from(event.dataTransfer?.files ?? []))
    }
    window.addEventListener('dragenter', enter)
    window.addEventListener('dragleave', leave)
    window.addEventListener('dragover', over)
    window.addEventListener('drop', drop)
    return () => {
      window.removeEventListener('dragenter', enter)
      window.removeEventListener('dragleave', leave)
      window.removeEventListener('dragover', over)
      window.removeEventListener('drop', drop)
    }
  }, [])

  const title = over
    ? 'Drop to add these files'
    : <><span className="pointer-coarse:hidden">{compact ? 'Drop more files anywhere on the page' : 'Drop transcript files here'}</span><span className="hidden pointer-coarse:inline">{compact ? 'Add more transcript files' : 'Choose transcript files'}</span></>

  return (
    <div
      data-dropzone
      className={cn(
        'rounded-[10px] border-2 border-dashed transition-colors motion-reduce:transition-none',
        over ? 'border-solid border-focus bg-surface' : 'border-muted-ink/75 bg-surface',
        compact ? 'flex flex-wrap items-center gap-x-4 gap-y-2 px-4 py-3' : 'grid justify-items-center gap-3 px-6 py-10 text-center',
      )}
    >
      <Upload aria-hidden="true" size={compact ? 20 : 28} strokeWidth={1.75} className={cn('shrink-0', over ? 'text-focus' : 'text-muted-ink')}/>
      <p className={cn('font-bold text-ink', compact ? 'text-[15px]' : 'text-[17px]')}>{title}</p>
      <Button type="button" variant="secondary" size={compact ? 'sm' : 'default'} onClick={() => input.current?.click()}>Choose files</Button>
      <p className={cn('text-[13px] text-balance text-muted-ink', compact && 'basis-full sm:ml-auto sm:basis-auto')}>{hint}</p>
      <input
        ref={input}
        type="file"
        multiple
        accept={accept?.join(',') ?? '.txt,.json'}
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
        onChange={event => { onFiles(Array.from(event.target.files ?? [])); event.target.value = '' }}
      />
    </div>
  )
}

export default DropZone
