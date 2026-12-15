import { ArrowUpRight, ChartNoAxesColumnIncreasing } from 'lucide-react'
import { useNavigation } from '../../context/NavigationContext'
import { useSystem } from '../../context/SystemContext'
import { Card } from '../ui/Card'
import { ErrorState } from '../ui/ErrorState'
import { Skeleton } from '../ui/Skeleton'
import { MetricsBarChart } from '../charts/MetricsBarChart'

export function DashboardPerformance() {
  const { metrics, errors, loading, refresh } = useSystem()
  const { navigate } = useNavigation()

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <ChartNoAxesColumnIncreasing className="size-4 text-cyan-300" aria-hidden="true" />
            <h3 className="text-sm font-semibold text-slate-100">Evaluated performance</h3>
          </div>
          <p className="mono mt-1 text-[10px] uppercase tracking-[0.14em] text-slate-500">
            GET /api/metrics
          </p>
        </div>
        <button
          type="button"
          onClick={() => navigate('performance')}
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-sky-300 transition hover:text-sky-200"
        >
          View details <ArrowUpRight className="size-3.5" aria-hidden="true" />
        </button>
      </div>

      <div className="mt-4">
        {loading.metrics ? (
          <Skeleton className="h-64 w-full" />
        ) : errors.metrics || !metrics ? (
          <ErrorState
            title="Metrics unavailable"
            message={errors.metrics ?? 'The backend did not return model metrics.'}
            onRetry={() => void refresh()}
          />
        ) : (
          <>
            <MetricsBarChart metrics={metrics} height={250} />
            <p className="mt-2 text-center text-[10px] text-slate-600">
              Source: {metrics.source} · scale 0–100%
            </p>
          </>
        )}
      </div>
    </Card>
  )
}
