import { AlertTriangle, RotateCw } from 'lucide-react'
import { Button } from './Button'

export function ErrorState({
  title = 'Something went wrong',
  message,
  onRetry,
}: {
  title?: string
  message: string
  onRetry?: () => void
}) {
  return (
    <div
      className="panel flex min-h-52 flex-col items-start justify-center border-rose-400/15 bg-rose-500/[0.03] p-6"
      role="alert"
    >
      <div className="mb-3 flex size-9 items-center justify-center rounded-lg bg-rose-400/10">
        <AlertTriangle className="size-4.5 text-rose-300" aria-hidden="true" />
      </div>
      <h3 className="text-sm font-semibold text-rose-100">{title}</h3>
      <p className="mt-1.5 max-w-xl text-sm leading-relaxed text-rose-200/70">{message}</p>
      {onRetry && (
        <Button variant="danger" size="sm" className="mt-4" icon={<RotateCw className="size-3.5" />} onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  )
}
