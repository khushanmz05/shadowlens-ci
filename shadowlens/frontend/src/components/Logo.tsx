import { cn } from '@/lib/utils'

// ShadowLens mark (issue #67): a lens rim with the lit part of the lens and an
// open crescent of shadow. Drawn in currentColor, so it is white on the slate
// shell and slate on light surfaces. Readable down to 16px.

export function LogoMark({ size = 24, className }: { size?: number; className?: string }) {
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} fill="none" aria-hidden="true" className={cn('shrink-0', className)}>
      <circle cx="32" cy="32" r="27" stroke="currentColor" strokeWidth="5"/>
      <circle cx="24" cy="32" r="19" fill="currentColor"/>
    </svg>
  )
}

/** Mark plus wordmark. The text is real text, so it reads as "ShadowLens" to screen readers. */
export function Logo({ size = 26, className }: { size?: number; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-2.5 font-bold', className)}>
      <LogoMark size={size}/>
      <span>ShadowLens</span>
    </span>
  )
}

export default Logo
