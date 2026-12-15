import {
  ArrowUpRight,
  Boxes,
  Database,
  Layers3,
  ScanSearch,
  Server,
  ShieldCheck,
  Workflow,
} from 'lucide-react'
import { PageHeader } from '../components/layout/PageHeader'
import { Card } from '../components/ui/Card'
import { StatusPill } from '../components/ui/StatusPill'
import { useSystem } from '../context/SystemContext'
import { API_BASE_URL } from '../lib/env'

const workflow = [
  {
    icon: ScanSearch,
    title: 'Upload',
    description: 'A JPG or PNG image is selected in the browser and sent as multipart form data.',
  },
  {
    icon: Boxes,
    title: 'Infer',
    description: 'The backend validates and preprocesses the image, then runs the selected trained model(s).',
  },
  {
    icon: Layers3,
    title: 'Explain',
    description: 'Grad-CAM computes a gradient-based heatmap for the model’s Crack output (when requested).',
  },
]

const endpoints = [
  { method: 'GET', path: '/api/health', label: 'Application and model status' },
  { method: 'GET', path: '/api/models', label: 'Loaded model metadata' },
  { method: 'GET', path: '/api/metrics', label: 'CSV-derived evaluation metrics' },
  { method: 'POST', path: '/api/predict', label: 'Crack classification (and local history save)' },
  { method: 'POST', path: '/api/gradcam', label: 'Grad-CAM explanation' },
  { method: 'GET', path: '/api/history', label: 'Local analysis history list' },
  { method: 'GET', path: '/api/history/{id}', label: 'Analysis detail' },
  { method: 'GET', path: '/api/history/{id}/report', label: 'Download PDF report' },
  { method: 'DELETE', path: '/api/history/{id}', label: 'Delete a local analysis record' },
]

const metrics = [
  { model: 'Custom CNN', accuracy: '0.9982', precision: '0.9977', recall: '0.9987', f1: '0.9982', auc: '0.99997' },
  { model: 'MobileNetV2', accuracy: '0.9983', precision: '0.9977', recall: '0.9990', f1: '0.9983', auc: '0.99999' },
]

export function AboutPage() {
  const { health, models, connection } = useSystem()

  return (
    <div>
      <PageHeader
        eyebrow="Product"
        title="About ConcreteAI"
        description="A local, evidence-first interface for concrete crack classification and explainability, built around real backend inference and stored project artifacts."
      />

      <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
        <Card strong className="p-6">
          <div className="flex items-center gap-2">
            <ShieldCheck className="size-4 text-sky-300" aria-hidden="true" />
            <p className="eyebrow">Design principle</p>
          </div>
          <h2 className="mt-4 text-xl font-semibold tracking-tight text-slate-50">
            Real outputs, clear limits.
          </h2>
          <p className="mt-3 text-sm leading-relaxed text-slate-400">
            ConcreteAI is designed for inspection support workflows where trust matters. Predictions,
            probabilities, timings, model availability, evaluation metrics, and history records are
            read from the running local FastAPI service and local storage. When the service is
            unavailable, the interface reports the issue instead of filling gaps with sample values.
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            {['React', 'Vite', 'TypeScript', 'Tailwind CSS', 'Framer Motion', 'Recharts', 'FastAPI', 'TensorFlow/Keras', 'SQLite', 'ReportLab'].map((t) => (
              <span key={t} className="rounded-md border border-slate-700/60 bg-slate-950/30 px-2.5 py-1 text-[11px] text-slate-300">{t}</span>
            ))}
          </div>
        </Card>

        <Card className="p-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Server className="size-4 text-sky-300" aria-hidden="true" />
              <h2 className="text-sm font-semibold text-slate-100">Live connection</h2>
            </div>
            <StatusPill
              tone={connection === 'online' ? 'success' : connection === 'degraded' ? 'warning' : connection === 'checking' ? 'info' : 'danger'}
            >
              {connection}
            </StatusPill>
          </div>
          <p className="mono mt-4 break-all rounded-lg border border-slate-700/50 bg-slate-950/40 p-3 text-[11px] text-slate-300">
            {API_BASE_URL}
          </p>
          <dl className="mt-4 space-y-3 text-xs">
            <div className="flex items-center justify-between border-b border-slate-800/70 pb-2.5">
              <dt className="text-slate-500">Backend status</dt>
              <dd className="font-semibold text-slate-200">{health?.status ?? 'Unavailable'}</dd>
            </div>
            <div className="flex items-center justify-between border-b border-slate-800/70 pb-2.5">
              <dt className="text-slate-500">API version</dt>
              <dd className="numeric font-semibold text-slate-200">{health?.version ?? '—'}</dd>
            </div>
            <div className="flex items-center justify-between">
              <dt className="text-slate-500">Models reported</dt>
              <dd className="numeric font-semibold text-slate-200">{models?.models.length ?? '—'}</dd>
            </div>
          </dl>
          <a
            href={`${API_BASE_URL}/docs`}
            target="_blank"
            rel="noreferrer"
            className="mt-5 inline-flex items-center gap-1.5 text-xs font-semibold text-sky-300 transition hover:text-sky-200"
          >
            Open API documentation <ArrowUpRight className="size-3.5" aria-hidden="true" />
          </a>
        </Card>
      </div>

      <div className="mt-8 grid gap-5 lg:grid-cols-2">
        <Card className="p-6">
          <div className="flex items-center gap-2">
            <Database className="size-4 text-sky-300" aria-hidden="true" />
            <h2 className="text-sm font-semibold text-slate-100">Dataset & model setup (project facts)</h2>
          </div>
          <ul className="mt-4 space-y-2 text-xs leading-relaxed text-slate-400">
            <li><span className="text-slate-200">Dataset:</span> 40,000 RGB concrete surface images (20,000 Positive / Crack, 20,000 Negative / No Crack).</li>
            <li><span className="text-slate-200">Input dimensions:</span> 224 × 224 × 3 (RGB).</li>
            <li><span className="text-slate-200">Models:</span> Custom CNN and MobileNetV2 (pre-trained project models, loaded locally).</li>
            <li><span className="text-slate-200">Output:</span> Sigmoid probability <span className="mono text-slate-200">P(Crack)</span>; <span className="mono text-slate-200">P(No Crack) = 1 - P(Crack)</span>.</li>
            <li><span className="text-slate-200">Decision threshold:</span> 0.5 (Crack if P(Crack) ≥ 0.5).</li>
            <li><span className="text-slate-200">Preprocessing:</span> validation + RGB conversion + resize to 224×224 + float32 in [0, 255]. No external /255 rescaling; models contain internal Rescaling layers.</li>
            <li><span className="text-slate-200">Explainability:</span> Grad-CAM gradients are computed from the Crack sigmoid output against a selected convolutional target layer.</li>
          </ul>
        </Card>

        <Card className="p-6">
          <h2 className="text-sm font-semibold text-slate-100">Evaluation metrics (from project artifacts)</h2>
          <p className="mt-2 text-[11px] text-slate-500">Values shown from the project’s stored <span className="mono">model_comparison.csv</span> / metadata (also exposed by the API).</p>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[420px] text-left text-[11px]">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="py-2 pr-3 font-semibold">Model</th>
                  <th className="py-2 pr-3 font-semibold">Accuracy</th>
                  <th className="py-2 pr-3 font-semibold">Precision</th>
                  <th className="py-2 pr-3 font-semibold">Recall</th>
                  <th className="py-2 pr-3 font-semibold">F1</th>
                  <th className="py-2 font-semibold">ROC-AUC</th>
                </tr>
              </thead>
              <tbody>
                {metrics.map((m) => (
                  <tr key={m.model} className="border-b border-slate-800/60 text-slate-300">
                    <td className="py-2 pr-3 font-medium text-slate-100">{m.model}</td>
                    <td className="numeric py-2 pr-3">{m.accuracy}</td>
                    <td className="numeric py-2 pr-3">{m.precision}</td>
                    <td className="numeric py-2 pr-3">{m.recall}</td>
                    <td className="numeric py-2 pr-3">{m.f1}</td>
                    <td className="numeric py-2">{m.auc}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
            Split note: stratified image-level 70/15/15. Source-image grouping was not verified; potential near-duplicate/source leakage may affect reported evaluation performance.
          </p>
        </Card>
      </div>

      <div className="mt-8">
        <div className="flex items-center gap-2">
          <Workflow className="size-4 text-cyan-300" aria-hidden="true" />
          <h2 className="text-lg font-semibold tracking-tight text-slate-100">How the workflow fits together</h2>
        </div>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          {workflow.map((step, index) => {
            const Icon = step.icon
            return (
              <Card key={step.title} className="p-5">
                <div className="flex items-center justify-between">
                  <div className="flex size-9 items-center justify-center rounded-lg border border-sky-400/20 bg-sky-400/[0.07]">
                    <Icon className="size-4 text-sky-300" aria-hidden="true" />
                  </div>
                  <span className="mono text-[10px] text-slate-600">0{index + 1}</span>
                </div>
                <h3 className="mt-4 text-sm font-semibold text-slate-100">{step.title}</h3>
                <p className="mt-1.5 text-xs leading-relaxed text-slate-400">{step.description}</p>
              </Card>
            )
          })}
        </div>
      </div>

      <div className="mt-8 grid gap-5 lg:grid-cols-[1.1fr_0.9fr]">
        <div>
          <h2 className="text-lg font-semibold tracking-tight text-slate-100">Integrated API surface</h2>
          <Card className="mt-4 overflow-hidden">
            <ul className="divide-y divide-slate-800/60">
              {endpoints.map((endpoint) => (
                <li key={`${endpoint.method}-${endpoint.path}`} className="flex flex-wrap items-center gap-3 px-5 py-3.5">
                  <span
                    className={`mono w-12 shrink-0 text-[10px] font-semibold ${
                      endpoint.method === 'GET' ? 'text-emerald-300' : endpoint.method === 'POST' ? 'text-sky-300' : 'text-rose-300'
                    }`}
                  >
                    {endpoint.method}
                  </span>
                  <span className="mono text-xs text-slate-200">{endpoint.path}</span>
                  <span className="ml-auto text-[11px] text-slate-500">{endpoint.label}</span>
                </li>
              ))}
            </ul>
          </Card>
        </div>

        <Card className="p-6">
          <h2 className="text-sm font-semibold text-slate-100">Limitations & responsible use</h2>
          <div className="mt-4 space-y-3 text-xs leading-relaxed text-slate-400">
            <p><span className="text-slate-200">Not a replacement for inspection:</span> ConcreteAI is an AI-assisted decision-support tool. It does not replace professional structural inspection, engineering judgment, or safety assessment.</p>
            <p><span className="text-slate-200">Grad-CAM is not segmentation:</span> Heatmaps provide coarse visual explanations of influential regions. They are not pixel-perfect crack boundaries, and not measurements of crack width, length, or severity.</p>
            <p><span className="text-slate-200">Generalization caution:</span> Reported metrics come from the project’s evaluation artifacts. Real-world performance may differ due to lighting, surface texture, camera distance, image quality, and domain shift.</p>
            <p><span className="text-slate-200">Evaluation split note:</span> The evaluation split was image-level stratified 70/15/15; source-image grouping was not verified. Potential near-duplicate/source leakage may affect reported evaluation performance.</p>
            <p><span className="text-slate-200">Local-only phase:</span> History, images, and reports are stored locally in this phase. No authentication or cloud storage is enabled.</p>
          </div>
        </Card>
      </div>
    </div>
  )
}
