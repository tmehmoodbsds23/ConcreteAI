import { motion } from 'framer-motion'
import { Clock3, Cpu } from 'lucide-react'
import { formatMs, formatPercent } from '../../lib/format'
import type { PredictionResult } from '../../types/api'
import { Card } from '../ui/Card'
import { ProgressBar } from '../ui/ProgressBar'
import { StatusPill } from '../ui/StatusPill'

export function PredictionResultCard({ result, index = 0 }: { result: PredictionResult; index?: number }) {
  const isCrack = result.predicted_class === 'Crack'

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay: index * 0.06 }}
    >
      <Card className="h-full p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex items-center gap-2">
              <Cpu className="size-4 text-sky-300" aria-hidden="true" />
              <h3 className="text-sm font-semibold text-slate-100">{result.model_name}</h3>
            </div>
            <p className="mono mt-1 text-[10px] text-slate-500">{result.model_id}</p>
          </div>
          <StatusPill tone={isCrack ? 'warning' : 'success'}>
            {result.predicted_class}
          </StatusPill>
        </div>

        <div className="mt-5 flex items-end justify-between gap-4 border-b border-slate-800/70 pb-4">
          <div>
            <p className="text-[10px] uppercase tracking-[0.14em] text-slate-500">Confidence</p>
            <p className="numeric mt-1 text-3xl font-semibold tracking-tight text-slate-50">
              {formatPercent(result.confidence, 2)}
            </p>
          </div>
          <div className="text-right">
            <p className="text-[10px] uppercase tracking-[0.14em] text-slate-500">Inference</p>
            <p className="numeric mt-1 flex items-center justify-end gap-1.5 text-sm font-medium text-slate-300">
              <Clock3 className="size-3.5 text-slate-500" aria-hidden="true" />
              {formatMs(result.inference_time_ms)}
            </p>
          </div>
        </div>

        <div className="mt-4 space-y-4">
          <ProgressBar label="P(Crack)" value={result.p_crack} tone={isCrack ? 'rose' : 'slate'} digits={2} />
          <ProgressBar
            label="P(No Crack)"
            value={result.p_no_crack}
            tone={!isCrack ? 'emerald' : 'slate'}
            digits={2}
          />
        </div>
      </Card>
    </motion.div>
  )
}
