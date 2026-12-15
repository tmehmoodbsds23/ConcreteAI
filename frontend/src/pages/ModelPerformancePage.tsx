import { BarChart3, Database, Info } from 'lucide-react'
import { MetricsBarChart } from '../components/charts/MetricsBarChart'
import { PageHeader } from '../components/layout/PageHeader'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { Skeleton } from '../components/ui/Skeleton'
import { StatusPill } from '../components/ui/StatusPill'
import { useSystem } from '../context/SystemContext'
import { formatDecimalPercent } from '../lib/format'
import { METRIC_DEFINITIONS, metricValue, splitMetricRows } from '../lib/metrics'

export function ModelPerformancePage() {
  const { metrics, errors, loading, refresh } = useSystem()

  return (
    <div>
      <PageHeader
        eyebrow="Evaluation"
        title="Model Performance"
        description="Evaluation metrics served directly from the project CSV through the backend API. Values are shown exactly as reported, with no client-side recalculation."
        action={<StatusPill tone="info">GET /api/metrics</StatusPill>}
      />

      {loading.metrics ? (
        <div className="space-y-5">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
            {Array.from({ length: 5 }).map((_, index) => (
              <Skeleton key={index} className="h-28" />
            ))}
          </div>
          <Skeleton className="h-96" />
        </div>
      ) : errors.metrics || !metrics ? (
        <ErrorState
          title="Performance data unavailable"
          message={errors.metrics ?? 'The backend did not return any metrics.'}
          onRetry={() => void refresh()}
        />
      ) : (
        <MetricContent metrics={metrics} />
      )}
    </div>
  )
}

function MetricContent({ metrics }: { metrics: NonNullable<ReturnType<typeof useSystem>['metrics']> }) {
  const rows = splitMetricRows(metrics)
  const customName = rows.custom?.model ?? 'Custom CNN'
  const mobilenetName = rows.mobilenet?.model ?? 'MobileNetV2'

  return (
    <div className="space-y-5">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {METRIC_DEFINITIONS.map((definition) => (
          <Card key={definition.key} className="p-4">
            <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
              {definition.label}
            </p>
            <div className="mt-3 space-y-2">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="truncate text-slate-400">{customName}</span>
                <span className="numeric shrink-0 font-semibold text-sky-200">
                  {formatDecimalPercent(metricValue(rows.custom, definition.key))}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2 border-t border-slate-800/70 pt-2 text-xs">
                <span className="truncate text-slate-400">{mobilenetName}</span>
                <span className="numeric shrink-0 font-semibold text-cyan-200">
                  {formatDecimalPercent(metricValue(rows.mobilenet, definition.key))}
                </span>
              </div>
            </div>
          </Card>
        ))}
      </div>

      <Card className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="flex items-center gap-2">
            <BarChart3 className="size-4 text-cyan-300" aria-hidden="true" />
            <div>
              <h2 className="text-sm font-semibold text-slate-100">Metric profile</h2>
              <p className="mt-1 text-[11px] text-slate-500">
                Full 0–100% scale for an honest comparison of near-ceiling values.
              </p>
            </div>
          </div>
          <div className="flex items-center gap-1.5 rounded-md border border-slate-700/50 bg-slate-950/30 px-2.5 py-1.5 text-[10px] text-slate-400">
            <Database className="size-3.5 text-sky-300" aria-hidden="true" />
            Source: <span className="mono text-slate-300">{metrics.source}</span>
          </div>
        </div>
        <div className="mt-5">
          <MetricsBarChart metrics={metrics} height={350} />
        </div>
      </Card>

      <Card className="overflow-hidden">
        <div className="flex items-center gap-2 border-b border-slate-800/70 px-5 py-4">
          <Info className="size-4 text-sky-300" aria-hidden="true" />
          <h2 className="text-sm font-semibold text-slate-100">Metric reference</h2>
        </div>
        <div className="subtle-scrollbar overflow-x-auto">
          <table className="w-full min-w-[720px] text-left text-xs">
            <thead>
              <tr className="border-b border-slate-800/70 text-[10px] uppercase tracking-[0.12em] text-slate-500">
                <th className="px-5 py-3 font-semibold">Metric</th>
                <th className="px-5 py-3 font-semibold">{customName}</th>
                <th className="px-5 py-3 font-semibold">{mobilenetName}</th>
                <th className="px-5 py-3 font-semibold">What it measures</th>
              </tr>
            </thead>
            <tbody>
              {METRIC_DEFINITIONS.map((definition) => (
                <tr key={definition.key} className="border-b border-slate-800/50 last:border-0">
                  <td className="px-5 py-3.5 font-semibold text-slate-200">{definition.label}</td>
                  <td className="numeric px-5 py-3.5 text-sky-200">
                    {formatDecimalPercent(metricValue(rows.custom, definition.key))}
                  </td>
                  <td className="numeric px-5 py-3.5 text-cyan-200">
                    {formatDecimalPercent(metricValue(rows.mobilenet, definition.key))}
                  </td>
                  <td className="px-5 py-3.5 text-slate-400">{definition.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
