import type { ReactNode } from 'react'
import { cn } from '../../lib/cn'

type Tone = 'success' | 'warning' | 'danger' | 'info' | 'neutral'

const tones: Record<Tone, string> = {
  success: 'border-emerald-400/25 bg-emerald-400/10 text-emerald-300',
  warning: 'border-amber-400/25 bg-amber-400/10 text-amber-300',
  danger: 'border-rose-400/25 bg-rose-400/10 text-rose-300',
  info: 'border-sky-400/25 bg-sky-400/10 text-sky-300',
  neutral: 'border-slate-500/25 bg-slate-500/10 text-slate-300',
}

const dots: Record<Tone, string> = {
  success: 'bg-emerald-400',
  warning: 'bg-amber-400',
  danger: 'bg-rose-400',
  info: 'bg-sky-400',
  neutral: 'bg-slate-400',
}

export function StatusPill({
  tone,
  children,
  pulse = false,
  className,
}: {
  tone: Tone
  children: ReactNode
  pulse?: boolean
  className?: string
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-2 rounded-full border px-2.5 py-1 text-[11px] font-semibold tracking-wide',
        tones[tone],
        className,
      )}
    >
      <span className="relative flex size-1.5">
        {pulse && (
          <span
            className={cn('absolute inline-flex size-full animate-ping rounded-full opacity-60', dots[tone])}
          />
        )}
        <span className={cn('relative inline-flex size-1.5 rounded-full', dots[tone])} />
      </span>
      {children}
    </span>
  )
}
