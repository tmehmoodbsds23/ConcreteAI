import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ArrowLeft,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Download,
  Eye,
  FileSearch,
  Filter,
  Image as ImageIcon,
  Loader2,
  Trash2,
} from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { ErrorState } from '../components/ui/ErrorState'
import { ProgressBar } from '../components/ui/ProgressBar'
import { Skeleton } from '../components/ui/Skeleton'
import { StatusPill } from '../components/ui/StatusPill'
import { useToast } from '../context/ToastContext'
import { api, buildApiUrl, downloadReport, toErrorMessage } from '../lib/api'
import { formatDateTime, formatMs, formatPercent } from '../lib/format'
import type { HistoryItem, ModelSelection } from '../types/api'

type ClassFilter = '' | 'Crack' | 'No Crack' | 'Mixed'
type ModelFilter = '' | ModelSelection

function modelLabel(model: string): string {
  if (model === 'custom_cnn') return 'Custom CNN'
  if (model === 'mobilenetv2') return 'MobileNetV2'
  if (model === 'both') return 'Both models'
  return model
}

function classTone(value: string | null | undefined): 'danger' | 'success' | 'warning' | 'neutral' {
  if (value === 'Crack') return 'danger'
  if (value === 'No Crack') return 'success'
  if (value === 'Mixed') return 'warning'
  return 'neutral'
}

function SummaryBadge({ item }: { item: HistoryItem }) {
  const label = item.summary_predicted_class ?? 'Unknown'
  return <StatusPill tone={classTone(label)}>{label}</StatusPill>
}

export function HistoryPage() {
  const toast = useToast()
  const [items, setItems] = useState<HistoryItem[]>([])
  const [page, setPage] = useState(1)
  const [pageSize] = useState(10)
  const [total, setTotal] = useState(0)
  const [totalPages, setTotalPages] = useState(1)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [modelFilter, setModelFilter] = useState<ModelFilter>('')
  const [classFilter, setClassFilter] = useState<ClassFilter>('')
  const [search, setSearch] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [detail, setDetail] = useState<HistoryItem | null>(null)
  const [detailLoading, setDetailLoading] = useState(false)
  const [detailError, setDetailError] = useState<string | null>(null)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [downloadingId, setDownloadingId] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await api.getHistory({
        page,
        page_size: pageSize,
        model: modelFilter || undefined,
        predicted_class: classFilter || undefined,
      })
      setItems(data.items)
      setTotal(data.total)
      setTotalPages(data.total_pages)
    } catch (e) {
      setError(toErrorMessage(e))
    } finally {
      setLoading(false)
    }
  }, [classFilter, modelFilter, page, pageSize])

  useEffect(() => {
    void load()
  }, [load])

  const loadDetail = useCallback(async (id: string) => {
    setDetailLoading(true)
    setDetailError(null)
    try {
      const data = await api.getHistoryItem(id)
      setDetail(data)
    } catch (e) {
      setDetailError(toErrorMessage(e))
      setDetail(null)
    } finally {
      setDetailLoading(false)
    }
  }, [])

  useEffect(() => {
    if (selectedId) void loadDetail(selectedId)
  }, [selectedId, loadDetail])

  const filteredItems = useMemo(() => {
    const q = search.trim().toLowerCase()
    if (!q) return items
    return items.filter((item) => {
      return (
        item.id.toLowerCase().includes(q) ||
        item.filename.toLowerCase().includes(q) ||
        (item.summary_predicted_class ?? '').toLowerCase().includes(q) ||
        modelLabel(item.selected_model).toLowerCase().includes(q)
      )
    })
  }, [items, search])

  const openDetail = (id: string) => {
    setSelectedId(id)
  }

  const closeDetail = () => {
    setSelectedId(null)
    setDetail(null)
    setDetailError(null)
  }

  const handleDelete = async (id: string) => {
    const ok = window.confirm('Delete this analysis record? This removes the saved metadata and stored images for this record.')
    if (!ok) return
    setDeletingId(id)
    try {
      await api.deleteHistoryItem(id)
      toast.success('Analysis deleted', 'The history record was removed.')
      if (selectedId === id) closeDetail()
      // Refresh list; if page becomes empty, step back.
      const nextPage = items.length === 1 && page > 1 ? page - 1 : page
      if (nextPage !== page) setPage(nextPage)
      else await load()
    } catch (e) {
      toast.error('Delete failed', toErrorMessage(e))
    } finally {
      setDeletingId(null)
    }
  }

  const handleDownload = async (id: string) => {
    setDownloadingId(id)
    try {
      await downloadReport(id)
      toast.success('Report downloaded', 'The PDF report was generated and downloaded.')
    } catch (e) {
      toast.error('Report download failed', toErrorMessage(e))
    } finally {
      setDownloadingId(null)
    }
  }

  if (selectedId) {
    return (
      <div>
        <PageHeader
          eyebrow="Local record"
          title="Analysis Detail"
          description="Review the saved prediction, stored images, and any Grad-CAM explanation attached to this analysis."
          action={
            <div className="flex items-center gap-2">
              <Button variant="secondary" icon={<ArrowLeft className="size-4" />} onClick={closeDetail}>
                Back to history
              </Button>
              {detail && (
                <Button
                  icon={downloadingId === detail.id ? <Loader2 className="size-4 animate-spin" /> : <Download className="size-4" />}
                  onClick={() => void handleDownload(detail.id)}
                  disabled={downloadingId === detail.id}
                >
                  {downloadingId === detail.id ? 'Generating PDF…' : 'Download PDF'}
                </Button>
              )}
            </div>
          }
        />

        {detailLoading ? (
          <div className="space-y-4">
            <Skeleton className="h-48 w-full" />
            <Skeleton className="h-48 w-full" />
          </div>
        ) : detailError ? (
          <ErrorState title="Could not load analysis" message={detailError} onRetry={() => void loadDetail(selectedId)} />
        ) : !detail ? (
          <EmptyState icon={FileSearch} title="Analysis not found" description="This record could not be loaded." />
        ) : (
          <div className="space-y-5">
            <div className="grid gap-5 xl:grid-cols-[380px_minmax(0,1fr)]">
              <Card className="p-5">
                <p className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Original image</p>
                <div className="mt-3 overflow-hidden rounded-xl border border-slate-800/80 bg-slate-950/50">
                  <img
                    src={buildApiUrl(detail.image_url)}
                    alt={`Original upload: ${detail.filename}`}
                    className="max-h-[420px] w-full object-contain"
                    loading="lazy"
                  />
                </div>
                <div className="mt-4 space-y-2 text-[11px] text-slate-400">
                  <div className="flex justify-between gap-3"><span className="text-slate-500">Filename</span><span className="truncate text-slate-200">{detail.filename}</span></div>
                  <div className="flex justify-between gap-3"><span className="text-slate-500">Analysis ID</span><span className="mono text-slate-300">{detail.id}</span></div>
                  <div className="flex justify-between gap-3"><span className="text-slate-500">Timestamp</span><span className="text-slate-300">{formatDateTime(detail.created_at)}</span></div>
                  <div className="flex justify-between gap-3"><span className="text-slate-500">Dimensions</span><span className="numeric text-slate-300">{detail.image_width ?? '?'} × {detail.image_height ?? '?'} px</span></div>
                </div>
              </Card>

              <Card className="p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Prediction results</p>
                    <p className="mt-1 text-sm text-slate-200">Selected model: <span className="font-semibold text-white">{modelLabel(detail.selected_model)}</span></p>
                  </div>
                  <SummaryBadge item={detail} />
                </div>

                <div className="mt-5 space-y-4">
                  {detail.results.length === 0 ? (
                    <p className="text-sm text-slate-500">No model results are stored for this record.</p>
                  ) : detail.results.map((r) => (
                    <div key={r.model_id} className="rounded-xl border border-slate-800/70 bg-slate-950/30 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <p className="text-sm font-semibold text-slate-100">{r.model_name}</p>
                          <p className="text-[10px] text-slate-500">{r.model_id}</p>
                        </div>
                        <StatusPill tone={r.predicted_class === 'Crack' ? 'danger' : 'success'}>{r.predicted_class}</StatusPill>
                      </div>
                      <div className="mt-4 grid gap-3 sm:grid-cols-2">
                        <ProgressBar label="P(Crack)" value={r.p_crack} tone="rose" />
                        <ProgressBar label="P(No Crack)" value={r.p_no_crack} tone="emerald" />
                      </div>
                      <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-400">
                        <span>Confidence: <span className="numeric text-slate-200">{formatPercent(r.confidence)}</span></span>
                        <span>Inference: <span className="numeric text-slate-200">{formatMs(r.inference_time_ms)}</span></span>
                      </div>
                    </div>
                  ))}
                </div>

                {detail.selected_model === 'both' && detail.results.length > 1 && (
                  <p className="mt-4 text-[11px] text-slate-500">
                    Both models were run independently. Results are shown separately (no ensemble).
                  </p>
                )}
              </Card>
            </div>

            <Card className="p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">Grad-CAM explanations</p>
                  <p className="mt-1 text-[11px] text-slate-500">Stored only when a Grad-CAM was generated and attached to this analysis.</p>
                </div>
                <StatusPill tone={detail.gradcam.length > 0 ? 'info' : 'neutral'}>
                  {detail.gradcam.length > 0 ? `${detail.gradcam.length} stored` : 'No stored explanation'}
                </StatusPill>
              </div>

              {detail.gradcam.length === 0 ? (
                <div className="mt-4 rounded-xl border border-dashed border-slate-800 bg-slate-950/20 p-4 text-sm text-slate-400">
                  No Grad-CAM visualization was stored for this analysis. This is not a prediction failure — it means an explanation was not generated/attached for this record.
                </div>
              ) : (
                <div className="mt-5 space-y-6">
                  {detail.gradcam.map((g) => (
                    <div key={`${detail.id}-${g.model_id}`} className="rounded-xl border border-slate-800/70 bg-slate-950/20 p-4">
                      <div className="flex flex-wrap items-start justify-between gap-3">
                        <div>
                          <p className="text-sm font-semibold text-slate-100">{g.model_name}</p>
                          <p className="mt-1 text-[11px] text-slate-500">Target layer: <span className="mono text-cyan-200">{g.target_layer}</span></p>
                          <p className="mt-1 text-[11px] text-slate-500">Processing time: <span className="numeric text-slate-300">{formatMs(g.processing_time_ms)}</span></p>
                          <p className="mt-1 text-[11px] text-slate-500">Generated: <span className="text-slate-300">{formatDateTime(g.created_at)}</span></p>
                        </div>
                        <StatusPill tone={g.predicted_class === 'Crack' ? 'danger' : 'success'}>{g.predicted_class}</StatusPill>
                      </div>
                      <div className="mt-4 grid gap-4 md:grid-cols-2">
                        <figure>
                          <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-500">Heatmap</p>
                          <div className="overflow-hidden rounded-lg border border-slate-800 bg-slate-950">
                            <img src={buildApiUrl(g.heatmap_url)} alt={`${g.model_name} Grad-CAM heatmap`} className="w-full object-contain" loading="lazy" />
                          </div>
                        </figure>
                        <figure>
                          <p className="mb-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-500">Overlay</p>
                          <div className="overflow-hidden rounded-lg border border-slate-800 bg-slate-950">
                            <img src={buildApiUrl(g.overlay_url)} alt={`${g.model_name} Grad-CAM overlay`} className="w-full object-contain" loading="lazy" />
                          </div>
                        </figure>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <div className="flex flex-wrap gap-2">
              <Button
                variant="danger"
                icon={<Trash2 className="size-4" />}
                onClick={() => void handleDelete(detail.id)}
                disabled={deletingId === detail.id}
              >
                {deletingId === detail.id ? 'Deleting…' : 'Delete record'}
              </Button>
            </div>
          </div>
        )}
      </div>
    )
  }

  return (
    <div>
      <PageHeader
        eyebrow="Local persistence"
        title="Analysis History"
        description="Browse saved prediction records stored locally in SQLite. Open a record for details, Grad-CAM visuals, and a PDF report."
        action={
          <Button variant="secondary" onClick={() => void load()} disabled={loading}>
            Refresh
          </Button>
        }
      />

      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-[1fr_180px_180px_auto] md:items-end">
          <label className="block">
            <span className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-slate-400"><FileSearch className="size-3.5" />Search</span>
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search filename, ID, class..."
              className="w-full rounded-xl border border-slate-700/70 bg-slate-950/40 px-3 py-2.5 text-sm text-slate-100 placeholder:text-slate-600 focus:outline-none focus:ring-2 focus:ring-sky-500/30"
            />
          </label>
          <label className="block">
            <span className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.1em] text-slate-400"><Filter className="size-3.5" />Model</span>
            <select
              value={modelFilter}
              onChange={(e) => { setPage(1); setModelFilter(e.target.value as ModelFilter) }}
              className="w-full rounded-xl border border-slate-700/70 bg-slate-950/40 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500/30"
            >
              <option value="">All models</option>
              <option value="custom_cnn">Custom CNN</option>
              <option value="mobilenetv2">MobileNetV2</option>
              <option value="both">Both</option>
            </select>
          </label>
          <label className="block">
            <span className="mb-1.5 block text-[11px] font-semibold uppercase tracking-[0.1em] text-slate-400">Predicted class</span>
            <select
              value={classFilter}
              onChange={(e) => { setPage(1); setClassFilter(e.target.value as ClassFilter) }}
              className="w-full rounded-xl border border-slate-700/70 bg-slate-950/40 px-3 py-2.5 text-sm text-slate-100 focus:outline-none focus:ring-2 focus:ring-sky-500/30"
            >
              <option value="">All classes</option>
              <option value="Crack">Crack</option>
              <option value="No Crack">No Crack</option>
              <option value="Mixed">Mixed (both models)</option>
            </select>
          </label>
          <div className="text-[11px] text-slate-500 md:pb-2">
            <span className="numeric text-slate-300">{total}</span> record{total === 1 ? '' : 's'}
          </div>
        </div>
      </Card>

      <div className="mt-5">
        {loading ? (
          <div className="space-y-3">
            {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-24 w-full" />)}
          </div>
        ) : error ? (
          <ErrorState title="Could not load history" message={error} onRetry={() => void load()} />
        ) : filteredItems.length === 0 ? (
          <EmptyState
            icon={ImageIcon}
            title={total === 0 ? 'No analysis history yet' : 'No matching records'}
            description={total === 0
              ? 'Run a prediction from the Crack Detection page. Successful analyses are saved locally and will appear here.'
              : 'Try clearing the search or filters to see more records.'}
          />
        ) : (
          <div className="space-y-3">
            {filteredItems.map((item) => (
              <Card key={item.id} className="p-4">
                <div className="flex flex-col gap-4 md:flex-row md:items-center">
                  <button
                    type="button"
                    onClick={() => openDetail(item.id)}
                    className="group flex min-w-0 flex-1 items-start gap-4 text-left"
                  >
                    <div className="h-20 w-20 shrink-0 overflow-hidden rounded-lg border border-slate-800 bg-slate-950/60">
                      <img
                        src={buildApiUrl(item.image_url)}
                        alt={`Thumbnail for ${item.filename}`}
                        className="h-full w-full object-cover transition-transform duration-200 group-hover:scale-[1.02]"
                        loading="lazy"
                      />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="truncate text-sm font-semibold text-slate-100">{item.filename}</p>
                        <SummaryBadge item={item} />
                        {item.has_gradcam && <StatusPill tone="info">Grad-CAM</StatusPill>}
                      </div>
                      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-400">
                        <span className="inline-flex items-center gap-1"><Calendar className="size-3" />{formatDateTime(item.created_at)}</span>
                        <span>Model: <span className="text-slate-200">{modelLabel(item.selected_model)}</span></span>
                        <span>Confidence: <span className="numeric text-slate-200">{item.summary_confidence != null ? formatPercent(item.summary_confidence) : 'N/A'}</span></span>
                      </div>
                      <p className="mt-1.5 mono truncate text-[10px] text-slate-600">ID: {item.id}</p>
                    </div>
                  </button>

                  <div className="flex shrink-0 items-center gap-2 md:self-center">
                    <Button variant="secondary" size="sm" icon={<Eye className="size-3.5" />} onClick={() => openDetail(item.id)}>
                      View
                    </Button>
                    <Button
                      variant="secondary"
                      size="sm"
                      icon={downloadingId === item.id ? <Loader2 className="size-3.5 animate-spin" /> : <Download className="size-3.5" />}
                      onClick={() => void handleDownload(item.id)}
                      disabled={downloadingId === item.id}
                      title="Download PDF report"
                    >
                      PDF
                    </Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      icon={<Trash2 className="size-3.5" />}
                      onClick={() => void handleDelete(item.id)}
                      disabled={deletingId === item.id}
                      className="text-slate-400 hover:text-rose-300"
                      title="Delete record"
                    >
                      {deletingId === item.id ? '...' : 'Delete'}
                    </Button>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>

      {!loading && !error && totalPages > 1 && (
        <div className="mt-5 flex items-center justify-between gap-3">
          <p className="text-[11px] text-slate-500">Page <span className="numeric text-slate-300">{page}</span> of <span className="numeric text-slate-300">{totalPages}</span></p>
          <div className="flex items-center gap-2">
            <Button variant="secondary" size="sm" icon={<ChevronLeft className="size-4" />} onClick={() => setPage((p) => Math.max(1, p - 1))} disabled={page <= 1}>
              Previous
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setPage((p) => Math.min(totalPages, p + 1))} disabled={page >= totalPages}>
              <span className="inline-flex items-center gap-1">Next <ChevronRight className="size-4" /></span>
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
