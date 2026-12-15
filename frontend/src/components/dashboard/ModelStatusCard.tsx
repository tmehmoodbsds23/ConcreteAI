import { Boxes } from 'lucide-react'
import { motion } from 'framer-motion'
import type { ModelInfo } from '../../types/api'
import { formatPercent } from '../../lib/format'
import { Card } from '../ui/Card'
import { StatusPill } from '../ui/StatusPill'

export function ModelStatusCard({ model, index }: { model: ModelInfo; index: number }) {
  const tone = model.available ? 'success' : model.error ? 'danger' : 'warning'
  const label = model.available ? 'Ready' : model.error ? 'Error' : 'Unavailable'
  const activation = model.output.activation

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay: index * 0.05 }}
    >
      <Card className="h-full p-4">
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <Boxes className="size-4 shrink-0 text-sky-300" aria-hidden="true" />
              <h3 className="truncate text-sm font-semibold text-slate-100">{model.name}</h3>
            </div>
            <p className="mono mt-1 text-[11px] text-slate-500">{model.id}</p>
          </div>
          <StatusPill tone={tone}>{label}</StatusPill>
        </div>

        <dl className="mt-4 grid grid-cols-3 gap-2">
          <div className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-2.5 py-2">
            <dt className="text-[10px] uppercase tracking-wider text-slate-500">Height</dt>
            <dd className="numeric mt-0.5 text-xs font-semibold text-slate-200">
              {model.input_dimensions.height}
            </dd>
          </div>
          <div className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-2.5 py-2">
            <dt className="text-[10px] uppercase tracking-wider text-slate-500">Width</dt>
            <dd className="numeric mt-0.5 text-xs font-semibold text-slate-200">
              {model.input_dimensions.width}
            </dd>
          </div>
          <div className="rounded-lg border border-slate-700/40 bg-slate-950/30 px-2.5 py-2">
            <dt className="text-[10px] uppercase tracking-wider text-slate-500">Channels</dt>
            <dd className="numeric mt-0.5 text-xs font-semibold text-slate-200">
              {model.input_dimensions.channels}
            </dd>
          </div>
        </dl>

        <div className="mt-4 flex items-center justify-between border-t border-slate-800/70 pt-3 text-[11px]">
          <span className="text-slate-500">Decision threshold</span>
          <span className="numeric font-semibold text-slate-300">
            {formatPercent(model.classification_threshold)}
          </span>
        </div>
        <div className="mt-2 flex items-center justify-between text-[11px]">
          <span className="text-slate-500">Output activation</span>
          <span className="font-semibold text-slate-300">
            {typeof activation === 'string' ? activation : '—'}
          </span>
        </div>

        {model.error && (
          <p className="mt-3 rounded-md border border-rose-400/15 bg-rose-400/[0.05] p-2 text-[11px] leading-relaxed text-rose-200/80">
            {model.error}
          </p>
        )}
      </Card>
    </motion.div>
  )
}
