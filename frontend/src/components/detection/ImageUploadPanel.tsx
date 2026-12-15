import { FileImage, ImagePlus, UploadCloud, X } from 'lucide-react'
import { useRef, useState, type ChangeEvent, type DragEvent } from 'react'
import { useAnalysis } from '../../context/AnalysisContext'
import { useToast } from '../../context/ToastContext'
import { cn } from '../../lib/cn'
import { formatBytes } from '../../lib/format'
import { MAX_UPLOAD_MB } from '../../lib/env'
import { Button } from '../ui/Button'

export function ImageUploadPanel() {
  const { file, previewUrl, selectFile, clearFile, isPredicting, isExplaining } = useAnalysis()
  const toast = useToast()
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragActive, setDragActive] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const busy = isPredicting || isExplaining

  const applyFile = (candidate: File | undefined) => {
    if (!candidate || busy) return
    const validationError = selectFile(candidate)
    setError(validationError)
    if (validationError) toast.error('Invalid image', validationError)
  }

  const onInputChange = (event: ChangeEvent<HTMLInputElement>) => {
    applyFile(event.target.files?.[0])
    event.target.value = ''
  }

  const onDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    setDragActive(false)
    if (busy) return
    applyFile(event.dataTransfer.files?.[0])
  }

  const onDragOver = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault()
    setDragActive(true)
  }

  const onDragLeave = (event: DragEvent<HTMLDivElement>) => {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
      setDragActive(false)
    }
  }

  const openPicker = () => {
    if (busy) return
    inputRef.current?.click()
  }

  return (
    <div>
      <input
        ref={inputRef}
        id="image-upload-input"
        type="file"
        accept=".jpg,.jpeg,.png,image/jpeg,image/png"
        className="sr-only"
        onChange={onInputChange}
        aria-label="Choose a concrete surface image"
      />

      {!file || !previewUrl ? (
        <div
          onDrop={onDrop}
          onDragOver={onDragOver}
          onDragLeave={onDragLeave}
          className={cn(
            'scan-grid flex min-h-72 flex-col items-center justify-center rounded-xl border border-dashed px-5 py-8 text-center transition-colors',
            dragActive
              ? 'border-sky-400/70 bg-sky-400/[0.06]'
              : 'border-slate-600/60 bg-slate-950/30 hover:border-slate-500',
          )}
        >
          <div className="mb-4 flex size-11 items-center justify-center rounded-xl border border-sky-400/20 bg-sky-400/[0.07]">
            <UploadCloud className="size-5 text-sky-300" aria-hidden="true" />
          </div>
          <p className="text-sm font-semibold text-slate-100">Drop a concrete surface image</p>
          <p className="mt-1.5 max-w-xs text-xs leading-relaxed text-slate-500">
            JPG, JPEG or PNG · up to {MAX_UPLOAD_MB} MB · processed only by the connected backend
          </p>
          <Button
            variant="secondary"
            size="sm"
            className="mt-5"
            icon={<ImagePlus className="size-3.5" />}
            onClick={openPicker}
            disabled={busy}
          >
            Browse files
          </Button>
        </div>
      ) : (
        <div>
          <div className="relative overflow-hidden rounded-xl border border-slate-700/60 bg-slate-950/60">
            <img
              src={previewUrl}
              alt={`Preview of ${file.name}`}
              className="max-h-[320px] w-full object-contain"
            />
            <button
              type="button"
              onClick={() => {
                if (busy) return
                clearFile()
                setError(null)
              }}
              disabled={busy}
              className="absolute right-2 top-2 inline-flex items-center gap-1.5 rounded-md border border-slate-700/80 bg-slate-950/85 px-2.5 py-1.5 text-[11px] font-medium text-slate-200 backdrop-blur transition hover:border-rose-400/50 hover:text-rose-200 disabled:cursor-not-allowed disabled:opacity-50"
              aria-label="Remove selected image"
            >
              <X className="size-3.5" aria-hidden="true" />
              Remove
            </button>
          </div>
          <div className="mt-3 flex items-center gap-3 rounded-lg border border-slate-800/70 bg-slate-950/30 px-3 py-2.5">
            <FileImage className="size-4 shrink-0 text-sky-300" aria-hidden="true" />
            <div className="min-w-0 flex-1">
              <p className="truncate text-xs font-medium text-slate-200">{file.name}</p>
              <p className="numeric mt-0.5 text-[10px] text-slate-500">{formatBytes(file.size)}</p>
            </div>
            <button
              type="button"
              onClick={openPicker}
              disabled={busy}
              className="shrink-0 text-xs font-semibold text-sky-300 transition hover:text-sky-200 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Change
            </button>
          </div>
        </div>
      )}

      {error && (
        <p className="mt-3 rounded-md border border-rose-400/20 bg-rose-400/[0.06] px-3 py-2 text-xs text-rose-200" role="alert">
          {error}
        </p>
      )}
    </div>
  )
}
