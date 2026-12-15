import { ScanLine } from 'lucide-react'
import { cn } from '../../lib/cn'

export function LogoMark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        'relative flex size-9 shrink-0 items-center justify-center rounded-[10px] border border-sky-400/25 bg-sky-500/10 text-sky-300',
        className,
      )}
      aria-hidden="true"
    >
      <ScanLine className="size-5" strokeWidth={1.8} />
      <span className="absolute -bottom-0.5 -right-0.5 size-2 rounded-full border border-ink-950 bg-cyan-300" />
    </span>
  )
}

export function Brand({
  compact = false,
  className,
}: {
  compact?: boolean
  className?: string
}) {
  return (
    <span className={cn('flex items-center gap-3', className)}>
      <LogoMark />
      {!compact && (
        <span className="leading-tight">
          <span className="block text-[15px] font-semibold tracking-tight text-slate-50">
            Concrete<span className="text-sky-400">AI</span>
          </span>
          <span className="block text-[10px] font-medium uppercase tracking-[0.18em] text-slate-500">
            Crack Intelligence
          </span>
        </span>
      )}
    </span>
  )
}
