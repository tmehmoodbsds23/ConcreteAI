import { Activity, DatabaseZap, Server } from 'lucide-react'
import { useSystem } from '../../context/SystemContext'
import { formatStatusLabel } from '../../lib/format'
import { Card } from '../ui/Card'
import { ErrorState } from '../ui/ErrorState'
import { Skeleton } from '../ui/Skeleton'
import { StatusPill } from '../ui/StatusPill'

const connectionMeta = {
  checking: { tone: 'info', label: 'Checking API' },
  online: { tone: 'success', label: 'Connected' },
  degraded: { tone: 'warning', label: 'Degraded' },
  offline: { tone: 'danger', label: 'Unavailable' },
} as const

export function SystemOverviewCard() {
  const { connection, health, errors, loading, lastUpdated, refresh } = useSystem()
  const meta = connectionMeta[connection]

  return (
    <Card strong className="overflow-hidden p-5">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Activity className="size-4 text-sky-300" aria-hidden="true" />
          <h3 className="text-sm font-semibold text-slate-100">System status</h3>
        </div>
        <StatusPill tone={meta.tone} pulse={connection === 'checking'}>
          {meta.label}
        </StatusPill>
      </div>

      <p className="mono mt-4 text-[10px] uppercase tracking-[0.15em] text-slate-500">
        GET /api/health
      </p>

      {loading.health ? (
        <div className="mt-4 space-y-3">
          <Skeleton className="h-3 w-32" />
          <Skeleton className="h-3 w-48" />
          <Skeleton className="h-3 w-24" />
        </div>
      ) : errors.health ? (
        <div className="mt-4">
          <ErrorState title="Health check failed" message={errors.health} onRetry={() => void refresh()} />
        </div>
      ) : health ? (
        <>
          <div className="mt-3 space-y-3">
            <div className="flex items-center justify-between border-b border-slate-800/70 pb-2.5 text-xs">
              <span className="flex items-center gap-2 text-slate-500">
                <Server className="size-3.5" aria-hidden="true" /> Application
              </span>
              <span className="text-right font-medium text-slate-200">{health.app_name}</span>
            </div>
            <div className="flex items-center justify-between border-b border-slate-800/70 pb-2.5 text-xs">
              <span className="text-slate-500">API status</span>
              <span className="font-medium text-slate-200">{formatStatusLabel(health.status)}</span>
            </div>
            <div className="flex items-center justify-between border-b border-slate-800/70 pb-2.5 text-xs">
              <span className="text-slate-500">Version</span>
              <span className="numeric font-medium text-slate-200">{health.version}</span>
            </div>
            <div className="flex items-center justify-between text-xs">
              <span className="flex items-center gap-2 text-slate-500">
                <DatabaseZap className="size-3.5" aria-hidden="true" /> Models loaded
              </span>
              <span className="numeric font-semibold text-slate-200">
                {Object.values(health.model_status).filter((status) => status === 'loaded').length} /{' '}
                {Object.keys(health.model_status).length}
              </span>
            </div>
          </div>
          <div className="mt-4 flex flex-wrap gap-1.5">
            {Object.entries(health.model_status).map(([id, status]) => (
              <StatusPill
                key={id}
                tone={status === 'loaded' ? 'success' : status === 'error' ? 'danger' : 'warning'}
                className="rounded-md"
              >
                {id}: {status}
              </StatusPill>
            ))}
          </div>
        </>
      ) : null}

      {lastUpdated && (
        <p className="mt-4 text-[10px] text-slate-600">
          Last checked {lastUpdated.toLocaleTimeString()}
        </p>
      )}
    </Card>
  )
}
