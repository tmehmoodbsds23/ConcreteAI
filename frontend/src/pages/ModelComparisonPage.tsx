import { GitCompare, ScanSearch } from 'lucide-react'
import { ComparisonView } from '../components/detection/ComparisonView'
import { ImageUploadPanel } from '../components/detection/ImageUploadPanel'
import { PageHeader } from '../components/layout/PageHeader'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { ResultSkeleton } from '../components/ui/Skeleton'
import { StatusPill } from '../components/ui/StatusPill'
import { useAnalysis } from '../context/AnalysisContext'
import { useNavigation } from '../context/NavigationContext'
import { formatBytes } from '../lib/format'

export function ModelComparisonPage() {
  const { file, prediction, isPredicting, predictionError, runPrediction } = useAnalysis()
  const { navigate } = useNavigation()

  return (
    <div>
      <PageHeader
        eyebrow="Side-by-side inference"
        title="Model Comparison"
        description="Run both trained models on the same image and inspect their outputs independently. Disagreements are surfaced, never averaged away."
        action={<StatusPill tone="info">No ensemble</StatusPill>}
      />

      <div className="grid gap-5 xl:grid-cols-[360px_minmax(0,1fr)]">
        <Card className="h-fit p-5 xl:sticky xl:top-24">
          <div className="flex items-center gap-2">
            <ScanSearch className="size-4 text-sky-300" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-slate-100">Comparison input</h2>
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">
            A single upload is sent once with <span className="mono">model=both</span>.
          </p>

          <div className="mt-5">
            <ImageUploadPanel />
          </div>

          <div className="mt-5 rounded-xl border border-sky-400/20 bg-sky-400/[0.06] p-3.5">
            <div className="flex items-center gap-2">
              <GitCompare className="size-4 text-sky-300" aria-hidden="true" />
              <p className="text-xs font-semibold text-sky-100">Both models selected</p>
            </div>
            <ul className="mt-2.5 space-y-1.5 text-[11px] text-slate-400">
              <li>· Custom CNN — independent output</li>
              <li>· MobileNetV2 — independent output</li>
            </ul>
          </div>

          <Button
            className="mt-5 w-full"
            size="lg"
            loading={isPredicting}
            disabled={!file}
            icon={<GitCompare className="size-4" />}
            onClick={() => void runPrediction('both')}
          >
            Run comparison
          </Button>

          {file && (
            <p className="numeric mt-3 truncate text-center text-[10px] text-slate-600">
              {file.name} · {formatBytes(file.size)}
            </p>
          )}
        </Card>

        <div>
          {isPredicting ? (
            <ResultSkeleton message="Running both models on the same image. CPU inference can take a moment." />
          ) : predictionError ? (
            <ErrorState
              title="Comparison failed"
              message={predictionError}
              onRetry={() => void runPrediction('both')}
            />
          ) : (
            <ComparisonView
              results={prediction?.selected_model === 'both' ? prediction.results : []}
              onRunBoth={() => {
                if (file) void runPrediction('both')
                else navigate('detection')
              }}
              isLoading={isPredicting}
            />
          )}
        </div>
      </div>
    </div>
  )
}
