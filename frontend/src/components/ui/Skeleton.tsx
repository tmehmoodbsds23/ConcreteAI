import { cn } from '../../lib/cn'

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn('animate-pulse rounded-md bg-slate-700/30', className)}
      aria-hidden="true"
    />
  )
}

export function ResultSkeleton({ message }: { message?: string }) {
  return (
    <div className="space-y-4" role="status" aria-live="polite" aria-label="Loading results">
      <div className="panel p-5">
        <div className="flex items-center justify-between">
          <Skeleton className="h-5 w-36" />
          <Skeleton className="h-6 w-20 rounded-full" />
        </div>
        <div className="mt-6 space-y-4">
          <Skeleton className="h-2.5 w-full" />
          <Skeleton className="h-2.5 w-4/5" />
          <Skeleton className="h-2.5 w-3/5" />
        </div>
        {message && (
          <p className="mt-5 text-xs leading-relaxed text-slate-400">{message}</p>
        )}
      </div>
      <div className="panel p-5">
        <Skeleton className="h-5 w-28" />
        <div className="mt-5 grid grid-cols-3 gap-3">
          <Skeleton className="h-16" />
          <Skeleton className="h-16" />
          <Skeleton className="h-16" />
        </div>
      </div>
    </div>
  )
}
