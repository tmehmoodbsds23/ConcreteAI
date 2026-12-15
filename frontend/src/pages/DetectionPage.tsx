import { useState } from 'react'
import { FlaskConical, GitCompare, ScanSearch, Sparkles } from 'lucide-react'
import { GradCamViewer } from '../components/detection/GradCamViewer'
import { ImageUploadPanel } from '../components/detection/ImageUploadPanel'
import {
  isSingleModel,
  ModelSelector,
} from '../components/detection/ModelSelector'
import { PredictionResultCard } from '../components/detection/PredictionResultCard'
import { PageHeader } from '../components/layout/PageHeader'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { ResultSkeleton } from '../components/ui/Skeleton'
import { StatusPill } from '../components/ui/StatusPill'
import { useAnalysis } from '../context/AnalysisContext'
import { useSystem } from '../context/SystemContext'
import { cn } from '../lib/cn'
import { formatPercent } from '../lib/format'
import type { ModelId, ModelSelection } from '../types/api'

type Mode = 'predict' | 'gradcam'

export function DetectionPage() {
  const {
    file,
    previewUrl,
    prediction,
    gradcam,
    isPredicting,
    isExplaining,
    predictionError,
    gradcamError,
    runPrediction,
    runGradcam,
  } = useAnalysis()
  const { isReady, models } = useSystem()
  const [mode, setMode] = useState<Mode>('predict')
  const [predictionModel, setPredictionModel] = useState<ModelSelection>('both')
  const [gradcamModel, setGradcamModel] = useState<ModelId>('custom_cnn')
  const [alpha, setAlpha] = useState(0.4)

  const busy = isPredicting || isExplaining

  return (
    <div>
      <PageHeader
        eyebrow="Analysis workspace"
        title="Crack Detection"
        description="Upload a concrete surface image, classify it with one or both trained models, then inspect a real Grad-CAM explanation."
        action={
          <StatusPill
            tone={isReady ? 'success' : 'warning'}
            pulse={!isReady}
          >
            {isReady ? 'Models ready' : 'Models unavailable'}
          </StatusPill>
        }
      />

      <div className="grid gap-5 xl:grid-cols-[360px_minmax(0,1fr)]">
        <Card className="h-fit p-5 xl:sticky xl:top-24">
          <div className="flex items-center gap-2">
            <ScanSearch className="size-4 text-sky-300" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-slate-100">Input & configuration</h2>
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">
            The image stays in this browser until you start an analysis request.
          </p>

          <div className="mt-5">
            <ImageUploadPanel />
          </div>

          <div className="mt-5 border-t border-slate-800/70 pt-5">
            <ModelSelector
              mode={mode === 'predict' ? 'prediction' : 'single'}
              value={mode === 'predict' ? predictionModel : gradcamModel}
              onChange={(value) => {
                if (mode === 'predict') {
                  setPredictionModel(value)
                } else if (isSingleModel(value)) {
                  setGradcamModel(value)
                }
              }}
              disabled={busy}
            />
          </div>

          {mode === 'gradcam' && (
            <div className="mt-5 border-t border-slate-800/70 pt-5">
              <div className="flex items-center justify-between">
                <label htmlFor="alpha-range" className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">
                  Overlay strength
                </label>
                <span className="numeric text-xs font-semibold text-cyan-200">
                  {alpha.toFixed(2)}
                </span>
              </div>
              <input
                id="alpha-range"
                type="range"
                min={0}
                max={1}
                step={0.05}
                value={alpha}
                disabled={busy}
                onChange={(event) => setAlpha(Number(event.target.value))}
                className="mt-3 w-full accent-cyan-400 disabled:opacity-50"
                aria-valuetext={`${alpha.toFixed(2)} overlay strength`}
              />
              <p className="mt-1.5 text-[10px] text-slate-600">
                Sent as the optional <span className="mono">alpha</span> field to /api/gradcam.
              </p>
            </div>
          )}

          <Button
            className="mt-6 w-full"
            size="lg"
            loading={mode === 'predict' ? isPredicting : isExplaining}
            disabled={!file || busy}
            icon={mode === 'predict' ? <FlaskConical className="size-4" /> : <Sparkles className="size-4" />}
            onClick={() => {
              if (mode === 'predict') void runPrediction(predictionModel)
              else void runGradcam(gradcamModel, alpha)
            }}
          >
            {mode === 'predict' ? 'Analyze image' : 'Generate explanation'}
          </Button>

          {!file && (
            <p className="mt-3 text-center text-[11px] text-slate-600">
              Select an image to enable analysis.
            </p>
          )}
        </Card>

        <div>
          <div
            className="mb-4 inline-flex rounded-xl border border-slate-700/60 bg-slate-950/40 p-1"
            role="tablist"
            aria-label="Analysis result mode"
          >
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'predict'}
              onClick={() => setMode('predict')}
              className={cn(
                'inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors',
                mode === 'predict'
                  ? 'bg-sky-500/15 text-sky-200'
                  : 'text-slate-400 hover:text-slate-200',
              )}
            >
              <ScanSearch className="size-3.5" aria-hidden="true" />
              Prediction
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'gradcam'}
              onClick={() => setMode('gradcam')}
              className={cn(
                'inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-semibold transition-colors',
                mode === 'gradcam'
                  ? 'bg-sky-500/15 text-sky-200'
                  : 'text-slate-400 hover:text-slate-200',
              )}
            >
              <Sparkles className="size-3.5" aria-hidden="true" />
              Grad-CAM
            </button>
          </div>

          <div role="tabpanel" aria-label={mode === 'predict' ? 'Prediction results' : 'Grad-CAM results'}>
            {mode === 'predict' ? (
              <>
                {isPredicting ? (
                  <ResultSkeleton message="Running model inference. On CPU this can take a short while — the request will complete when the backend responds." />
                ) : predictionError ? (
                  <ErrorState
                    title="Prediction failed"
                    message={predictionError}
                    onRetry={() => void runPrediction(predictionModel)}
                  />
                ) : !prediction ? (
                  <EmptyState
                    icon={ScanSearch}
                    title="No analysis yet"
                    description="Choose an image and run the classifier. Results shown here are returned directly by POST /api/predict."
                  />
                ) : (
                  <div className="space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-3 px-1">
                      <div>
                        <p className="text-xs font-semibold text-slate-200">
                          {prediction.filename}
                        </p>
                        <p className="numeric mt-1 text-[10px] text-slate-500">
                          {prediction.image_dimensions.width} × {prediction.image_dimensions.height} px ·{' '}
                          {prediction.selected_model === 'both' ? 'both models' : prediction.selected_model}
                        </p>
                      </div>
                      <StatusPill tone="info">POST /api/predict</StatusPill>
                    </div>

                    {prediction.results.length > 1 &&
                      prediction.results[0].predicted_class !== prediction.results[1].predicted_class && (
                        <div className="rounded-xl border border-amber-400/25 bg-amber-400/[0.06] px-4 py-3 text-xs text-amber-100/90" role="status">
                          The models disagree on this image. Both outputs are shown independently.
                        </div>
                      )}

                    <div className={cn('grid gap-4', prediction.results.length > 1 && 'lg:grid-cols-2')}>
                      {prediction.results.map((result, index) => (
                        <PredictionResultCard key={result.model_id} result={result} index={index} />
                      ))}
                    </div>

                    <div className="px-1 text-[10px] text-slate-600">
                      Classification threshold · {formatPercent(models?.threshold ?? null)}
                    </div>
                    {prediction.analysis_id && (
                      <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/[0.05] px-4 py-3 text-[11px] text-emerald-100/90">
                        Saved to local history. Record ID: <span className="mono text-emerald-200">{prediction.analysis_id}</span>
                      </div>
                    )}
                  </div>
                )}
              </>
            ) : (
              <>
                {isExplaining ? (
                  <ResultSkeleton message="Generating Grad-CAM explanation. This runs real gradient computation on the backend and may take a moment." />
                ) : gradcamError ? (
                  <ErrorState
                    title="Grad-CAM could not be generated"
                    message={gradcamError}
                    onRetry={() => void runGradcam(gradcamModel, alpha)}
                  />
                ) : !gradcam ? (
                  <EmptyState
                    icon={Sparkles}
                    title="No explanation generated"
                    description="Choose Custom CNN or MobileNetV2 and generate a Grad-CAM explanation. Heatmaps come only from POST /api/gradcam."
                  />
                ) : (
                  <GradCamViewer result={gradcam} originalSrc={previewUrl} />
                )}
              </>
            )}
          </div>
        </div>
      </div>

      <div className="mt-6 flex items-start gap-2 px-1 text-[11px] leading-relaxed text-slate-600">
        <GitCompare className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        Selecting “Compare both” calls the prediction endpoint once and displays the two results it
        returns. No result is synthesized or combined in the frontend.
      </div>
    </div>
  )
}
