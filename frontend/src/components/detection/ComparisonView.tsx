import { AlertTriangle, GitCompare } from 'lucide-react'
import type { PredictionResult } from '../../types/api'
import { formatPercent } from '../../lib/format'
import { Button } from '../ui/Button'
import { Card } from '../ui/Card'
import { EmptyState } from '../ui/EmptyState'
import { PredictionResultCard } from './PredictionResultCard'

export function ComparisonView({
  results,
  onRunBoth,
  isLoading = false,
}: {
  results: PredictionResult[]
  onRunBoth: () => void
  isLoading?: boolean
}) {
  if (results.length < 2) {
    return (
      <EmptyState
        icon={GitCompare}
        title="No comparison available yet"
        description="Run a prediction with “Compare both” to see both models evaluated on the same image. Results are kept independent — no ensemble score is created."
        action={
          <Button icon={<GitCompare className="size-4" />} loading={isLoading} onClick={onRunBoth}>
            Run both models
          </Button>
        }
      />
    )
  }

  const [first, second] = results
  const disagreement = first.predicted_class !== second.predicted_class
  const probabilityGap = Math.abs(first.p_crack - second.p_crack) * 100

  return (
    <div className="space-y-4">
      {disagreement && (
        <div
          className="flex flex-col gap-2 rounded-xl border border-amber-400/25 bg-amber-400/[0.06] px-4 py-3 sm:flex-row sm:items-center"
          role="status"
        >
          <AlertTriangle className="size-4 shrink-0 text-amber-300" aria-hidden="true" />
          <p className="text-xs leading-relaxed text-amber-100/90">
            <span className="font-semibold">Model disagreement.</span> {first.model_name} predicts{' '}
            <span className="font-semibold">{first.predicted_class}</span> while {second.model_name} predicts{' '}
            <span className="font-semibold">{second.predicted_class}</span>. Both results are shown independently.
          </p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {results.map((result, index) => (
          <PredictionResultCard key={result.model_id} result={result} index={index} />
        ))}
      </div>

      <Card className="p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-xs font-semibold text-slate-200">Independent signal comparison</p>
            <p className="mt-1 text-[11px] text-slate-500">
              Difference in P(Crack) between the two backend results.
            </p>
          </div>
          <p className="numeric text-lg font-semibold text-sky-200">{probabilityGap.toFixed(2)} pp</p>
        </div>
        <div className="mt-4 grid gap-2 sm:grid-cols-2">
          <div className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-3 py-2">
            <p className="text-[10px] uppercase tracking-wider text-slate-500">{first.model_name}</p>
            <p className="numeric mt-1 text-sm font-semibold text-slate-200">
              {formatPercent(first.p_crack, 2)}
            </p>
          </div>
          <div className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-3 py-2">
            <p className="text-[10px] uppercase tracking-wider text-slate-500">{second.model_name}</p>
            <p className="numeric mt-1 text-sm font-semibold text-slate-200">
              {formatPercent(second.p_crack, 2)}
            </p>
          </div>
        </div>
        <p className="mt-3 text-[10px] text-slate-600">
          This view never combines model outputs into an ensemble prediction.
        </p>
      </Card>
    </div>
  )
}
