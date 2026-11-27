import { useEffect, type ReactNode } from 'react'
import { AlertTriangle } from 'lucide-react'
import { Logo } from '@/components/Logo'
import { Input } from '@/components/ui/input'

// The frame for the pages you see signed out: Sign-in and accepting an
// invitation (issue #67). The ground colour, the logo, then one narrow surface
// with the page heading and its content.

/** The id of the form's error box, for the fields it is about (aria-describedby). */
export const ERROR_ID = 'auth-error'

type FrameProps = { title?: string; lead?: ReactNode; children: ReactNode }

export function AuthFrame({ title, lead, children }: FrameProps) {
  // The tab and history name each state ("Join Acme", "Sign in to ShadowLens").
  useEffect(() => {
    document.title = !title ? 'ShadowLens' : title.includes('ShadowLens') ? title : `${title} · ShadowLens`
    return () => { document.title = 'ShadowLens' }
  }, [title])
  return (
    <main className="min-h-dvh bg-ground px-4 py-10 sm:py-16">
      <div className="mx-auto grid w-full max-w-[400px] gap-6">
        <Logo size={28} className="text-[19px] text-shell"/>
        <div className="grid gap-5 rounded-[10px] border border-hairline bg-surface p-5 sm:p-7">
          {title && (
            <div className="grid gap-1.5">
              <h1 className="text-2xl font-bold text-balance text-ink">{title}</h1>
              {lead && <div className="text-[15px] text-pretty text-muted-ink">{lead}</div>}
            </div>
          )}
          {children}
        </div>
      </div>
    </main>
  )
}

/** "Checking…" while a request decides what the page shows. */
export function AuthWaiting({ label }: { label: string }) {
  return (
    <AuthFrame>
      <p role="status" className="text-[15px] text-muted-ink">{label}</p>
    </AuthFrame>
  )
}

/** The one error box of a form, announced when it appears. */
export function FormError({ children }: { children: ReactNode }) {
  if (!children) return null
  return (
    <div id={ERROR_ID} role="alert" className="flex gap-2 rounded-md bg-flagged-bg px-3 py-2.5 text-sm text-flagged-ink">
      <AlertTriangle aria-hidden="true" className="mt-0.5 size-4 shrink-0"/>
      <div className="min-w-0 text-pretty">{children}</div>
    </div>
  )
}

type FieldProps = React.ComponentProps<'input'> & { id: string; label: string; hint?: ReactNode; invalid?: boolean }

/** A labelled input with an optional hint. When `invalid`, it is marked so and points at the form's error box. */
export function Field({ id, label, hint, invalid, className, ...input }: FieldProps) {
  const hintId = hint ? `${id}-hint` : undefined
  const describedBy = [invalid ? ERROR_ID : null, hintId].filter(Boolean).join(' ') || undefined
  return (
    <div className="grid gap-1.5">
      <label htmlFor={id} className="text-sm font-bold text-ink">{label}</label>
      <Input id={id} aria-describedby={describedBy} aria-invalid={invalid || undefined} className={`h-10 text-[15px] read-only:bg-ground read-only:text-muted-ink ${className ?? ''}`} {...input}/>
      {hint && <p id={hintId} className="text-[13px] text-pretty text-muted-ink">{hint}</p>}
    </div>
  )
}
