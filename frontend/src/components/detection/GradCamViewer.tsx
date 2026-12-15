import { useMemo, useState } from 'react'
import { Expand, Layers3, Microscope } from 'lucide-react'
import { formatMs, formatPercent } from '../../lib/format'
import { toPngDataUri } from '../../lib/image'
import type { GradCAMResponse } from '../../types/api'
import { Card } from '../ui/Card'
import { Lightbox } from '../ui/Lightbox'
import { StatusPill } from '../ui/StatusPill'

function VisualizationPanel({
  label,
  caption,
  src,
  onExpand,
}: {
  label: string
  caption: string
  src: string
  onExpand: () => void
}) {
  return (
    <button
      type="button"
      onClick={onExpand}
      className="group panel overflow-hidden text-left transition-colors hover:border-sky-400/35"
      aria-label={`Enlarge ${label}`}
    >
      <div className="flex items-center justify-between border-b border-slate-800/70 px-3.5 py-2.5">
        <div>
          <p className="text-xs font-semibold text-slate-200">{label}</p>
          <p className="mt-0.5 text-[10px] text-slate-500">{caption}</p>
        </div>
        <Expand className="size-3.5 text-slate-500 transition group-hover:text-sky-300" aria-hidden="true" />
      </div>
      <div className="flex h-56 items-center justify-center bg-slate-950/50 p-2 sm:h-64">
        <img src={src} alt={label} className="max-h-full max-w-full object-contain" />
      </div>
    </button>
  )
}

export function GradCamViewer({
  result,
  originalSrc,
}: {
  result: GradCAMResponse
  originalSrc: string | null
}) {
  const [lightbox, setLightbox] = useState<{ src: string; title: string } | null>(null)

  const images = useMemo(() => {
    try {
      return {
        heatmap: toPngDataUri(result.heatmap_png_base64, 'Heatmap'),
        overlay: toPngDataUri(result.overlay_png_base64, 'Overlay'),
        error: null as string | null,
      }
    } catch (error) {
      return {
        heatmap: null,
        overlay: null,
        error: error instanceof Error ? error.message : 'The explanation image is invalid.',
      }
    }
  }, [result])

  if (images.error) {
    return (
      <Card className="border-rose-400/20 p-5" role="alert">
        <p className="text-sm font-semibold text-rose-200">Invalid explanation payload</p>
        <p className="mt-2 text-xs leading-relaxed text-rose-200/70">{images.error}</p>
      </Card>
    )
  }

  const isCrack = result.predicted_class === 'Crack'

  return (
    <div className="space-y-4">
      <Card className="p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <Microscope className="size-4 text-sky-300" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-slate-100">{result.model_name}</h3>
            </div>
            <p className="mt-1 text-[11px] text-slate-500">
              Grad-CAM explanation for {result.filename}
            </p>
          </div>
          <StatusPill tone={isCrack ? 'warning' : 'success'}>{result.predicted_class}</StatusPill>
        </div>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-3 py-2.5">
            <p className="text-[10px] uppercase tracking-wider text-slate-500">P(Crack)</p>
            <p className="numeric mt-1 text-sm font-semibold text-slate-100">
              {formatPercent(result.p_crack, 2)}
            </p>
          </div>
          <div className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-3 py-2.5">
            <p className="text-[10px] uppercase tracking-wider text-slate-500">P(No Crack)</p>
            <p className="numeric mt-1 text-sm font-semibold text-slate-100">
              {formatPercent(result.p_no_crack, 2)}
            </p>
          </div>
          <div className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-3 py-2.5">
            <p className="text-[10px] uppercase tracking-wider text-slate-500">Target layer</p>
            <p className="mono mt-1 truncate text-xs font-semibold text-cyan-200" title={result.target_layer}>
              {result.target_layer}
            </p>
          </div>
          <div className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-3 py-2.5">
            <p className="text-[10px] uppercase tracking-wider text-slate-500">Processing</p>
            <p className="numeric mt-1 text-sm font-semibold text-slate-100">
              {formatMs(result.processing_time_ms)}
            </p>
          </div>
        </div>
      </Card>

      <div className="flex items-center gap-2 px-1 text-[11px] text-slate-500">
        <Layers3 className="size-3.5" aria-hidden="true" />
        Three views from the same backend response. Select any panel to enlarge it.
      </div>

      <div className="grid gap-3 lg:grid-cols-3">
        {originalSrc && (
          <VisualizationPanel
            label="Original image"
            caption="Uploaded input"
            src={originalSrc}
            onExpand={() => setLightbox({ src: originalSrc, title: 'Original image' })}
          />
        )}
        <VisualizationPanel
          label="Grad-CAM heatmap"
          caption="Crack evidence map"
          src={images.heatmap!}
          onExpand={() =>
            setLightbox({ src: images.heatmap!, title: 'Grad-CAM heatmap' })
          }
        />
        <VisualizationPanel
          label="Grad-CAM overlay"
          caption="Heatmap blended with input"
          src={images.overlay!}
          onExpand={() =>
            setLightbox({ src: images.overlay!, title: 'Grad-CAM overlay' })
          }
        />
      </div>

      <p className="px-1 text-[10px] leading-relaxed text-slate-600">
        Grad-CAM highlights regions that influence the selected model’s Crack score. It is an
        explanation aid, not a pixel-perfect crack segmentation mask.
      </p>

      <Lightbox
        open={lightbox !== null}
        title={lightbox?.title ?? ''}
        imageSrc={lightbox?.src ?? ''}
        onClose={() => setLightbox(null)}
      />
    </div>
  )
}
