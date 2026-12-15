import { LoaderCircle } from 'lucide-react'
import type { ButtonHTMLAttributes, ReactNode } from 'react'
import { cn } from '../../lib/cn'

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger'
type ButtonSize = 'sm' | 'md' | 'lg'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: ButtonSize
  loading?: boolean
  icon?: ReactNode
  iconPosition?: 'left' | 'right'
}

const variants: Record<ButtonVariant, string> = {
  primary:
    'bg-sky-500 text-slate-950 shadow-lg shadow-sky-950/40 hover:bg-sky-400 active:bg-sky-500',
  secondary:
    'border border-slate-600/70 bg-slate-900/60 text-slate-100 hover:border-sky-400/60 hover:bg-slate-800/80',
  ghost:
    'text-slate-300 hover:bg-white/[0.06] hover:text-white',
  danger:
    'border border-rose-500/40 bg-rose-500/10 text-rose-200 hover:bg-rose-500/20',
}

const sizes: Record<ButtonSize, string> = {
  sm: 'h-9 px-3 text-xs',
  md: 'h-11 px-4 text-sm',
  lg: 'h-12 px-5 text-sm',
}

export function Button({
  variant = 'primary',
  size = 'md',
  loading = false,
  icon,
  iconPosition = 'left',
  className,
  children,
  disabled,
  type = 'button',
  ...props
}: ButtonProps) {
  const shownIcon = loading ? <LoaderCircle className="size-4 animate-spin" /> : icon

  return (
    <button
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cn(
        'inline-flex items-center justify-center gap-2 rounded-lg font-semibold transition-colors duration-200 disabled:cursor-not-allowed disabled:opacity-50',
        variants[variant],
        sizes[size],
        className,
      )}
      {...props}
    >
      {shownIcon && iconPosition === 'left' && <span className="shrink-0">{shownIcon}</span>}
      {children}
      {shownIcon && iconPosition === 'right' && <span className="shrink-0">{shownIcon}</span>}
    </button>
  )
}
