import { useId } from 'react'
import { Check } from 'lucide-react'
import type { ModelId, ModelSelection } from '../../types/api'
import { cn } from '../../lib/cn'

interface Option {
  value: ModelSelection
  label: string
  description: string
  tag: string
}

const PREDICTION_OPTIONS: Option[] = [
  {
    value: 'custom_cnn',
    label: 'Custom CNN',
    description: 'Purpose-built convolutional classifier',
    tag: '01',
  },
  {
    value: 'mobilenetv2',
    label: 'MobileNetV2',
    description: 'Transfer-learned efficient backbone',
    tag: '02',
  },
  {
    value: 'both',
    label: 'Compare both',
    description: 'Two independent results, no ensemble',
    tag: '03',
  },
]

const SINGLE_OPTIONS: Option[] = PREDICTION_OPTIONS.filter(
  (option) => option.value !== 'both',
)

export function ModelSelector({
  value,
  onChange,
  mode = 'prediction',
  disabled = false,
}: {
  value: ModelSelection
  onChange: (value: ModelSelection) => void
  mode?: 'prediction' | 'single'
  disabled?: boolean
}) {
  const name = useId()
  const options = mode === 'single' ? SINGLE_OPTIONS : PREDICTION_OPTIONS

  const select = (next: ModelSelection) => {
    if (mode === 'single' && next === 'both') return
    onChange(next)
  }

  return (
    <fieldset disabled={disabled} className="disabled:opacity-60">
      <legend className="mb-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-400">
        Model selection
      </legend>
      <div className={cn('grid gap-2', mode === 'single' ? 'sm:grid-cols-2' : 'sm:grid-cols-3')}>
        {options.map((option) => {
          const selected = value === option.value
          return (
            <label
              key={option.value}
              className={cn(
                'relative cursor-pointer rounded-xl border p-3.5 transition-colors',
                selected
                  ? 'border-sky-400/60 bg-sky-400/[0.08]'
                  : 'border-slate-700/60 bg-slate-950/30 hover:border-slate-500',
              )}
            >
              <input
                type="radio"
                name={name}
                value={option.value}
                checked={selected}
                onChange={() => select(option.value)}
                className="sr-only"
              />
              <div className="flex items-start justify-between gap-2">
                <span className="mono text-[10px] text-slate-600">{option.tag}</span>
                <span
                  className={cn(
                    'flex size-4 items-center justify-center rounded-full border',
                    selected ? 'border-sky-300 bg-sky-400 text-slate-950' : 'border-slate-600',
                  )}
                >
                  {selected && <Check className="size-2.5" strokeWidth={3} aria-hidden="true" />}
                </span>
              </div>
              <p className={cn('mt-2 text-xs font-semibold', selected ? 'text-sky-100' : 'text-slate-200')}>
                {option.label}
              </p>
              <p className="mt-1 text-[11px] leading-relaxed text-slate-500">{option.description}</p>
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}

export function isSingleModel(value: ModelSelection): value is ModelId {
  return value !== 'both'
}
