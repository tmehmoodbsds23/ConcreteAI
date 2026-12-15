import { motion } from 'framer-motion'
import { cn } from '../../lib/cn'
import { formatPercent } from '../../lib/format'

export function ProgressBar({
  label,
  value,
  tone = 'sky',
  showValue = true,
  digits = 1,
}: {
  label: string
  value: number
  tone?: 'sky' | 'cyan' | 'emerald' | 'rose' | 'slate'
  showValue?: boolean
  digits?: number
}) {
  const colors = {
    sky: 'bg-sky-400',
    cyan: 'bg-cyan-300',
    emerald: 'bg-emerald-400',
    rose: 'bg-rose-400',
    slate: 'bg-slate-400',
  } as const

  const clamped = Math.max(0, Math.min(1, value))

  return (
    <div>
      <div className="mb-2 flex items-baseline justify-between gap-3">
        <span className="text-xs font-medium text-slate-400">{label}</span>
        {showValue && (
          <span className={cn('numeric text-xs font-semibold text-slate-200')}>
            {formatPercent(clamped, digits)}
          </span>
        )}
      </div>
      <div
        className="h-1.5 overflow-hidden rounded-full bg-slate-700/40"
        role="progressbar"
        aria-label={label}
        aria-valuenow={Number((clamped * 100).toFixed(2))}
        aria-valuemin={0}
        aria-valuemax={100}
      >
        <motion.div
          className={cn('h-full rounded-full', colors[tone])}
          initial={{ width: 0 }}
          animate={{ width: `${clamped * 100}%` }}
          transition={{ duration: 0.6, ease: 'easeOut' }}
        />
      </div>
    </div>
  )
}
