import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { api, toErrorMessage } from '../lib/api'
import { validateImageFile } from '../lib/image'
import type {
  GradCAMResponse,
  ModelId,
  ModelSelection,
  PredictionResponse,
} from '../types/api'
import { useToast } from './ToastContext'

interface AnalysisContextValue {
  file: File | null
  previewUrl: string | null
  selectFile: (file: File | null) => string | null
  clearFile: () => void
  prediction: PredictionResponse | null
  gradcam: GradCAMResponse | null
  isPredicting: boolean
  isExplaining: boolean
  predictionError: string | null
  gradcamError: string | null
  runPrediction: (model: ModelSelection) => Promise<boolean>
  runGradcam: (model: ModelId, alpha: number) => Promise<boolean>
}

const AnalysisContext = createContext<AnalysisContextValue | null>(null)

export function AnalysisProvider({ children }: { children: ReactNode }) {
  const toast = useToast()
  const [file, setFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string | null>(null)
  const [prediction, setPrediction] = useState<PredictionResponse | null>(null)
  const [gradcam, setGradcam] = useState<GradCAMResponse | null>(null)
  const [isPredicting, setIsPredicting] = useState(false)
  const [isExplaining, setIsExplaining] = useState(false)
  const [predictionError, setPredictionError] = useState<string | null>(null)
  const [gradcamError, setGradcamError] = useState<string | null>(null)
  const objectUrl = useRef<string | null>(null)

  useEffect(() => {
    const currentUrl = objectUrl.current
    return () => {
      if (currentUrl) URL.revokeObjectURL(currentUrl)
    }
  }, [])

  const releasePreview = useCallback(() => {
    if (objectUrl.current) {
      URL.revokeObjectURL(objectUrl.current)
      objectUrl.current = null
    }
    setPreviewUrl(null)
  }, [])

  const invalidateResults = useCallback(() => {
    setPrediction(null)
    setGradcam(null)
    setPredictionError(null)
    setGradcamError(null)
  }, [])

  const selectFile = useCallback(
    (nextFile: File | null): string | null => {
      if (nextFile === null) {
        releasePreview()
        setFile(null)
        invalidateResults()
        return null
      }

      const validation = validateImageFile(nextFile)
      if (!validation.ok) return validation.message

      releasePreview()
      const url = URL.createObjectURL(nextFile)
      objectUrl.current = url
      setPreviewUrl(url)
      setFile(nextFile)
      invalidateResults()
      return null
    },
    [invalidateResults, releasePreview],
  )

  const clearFile = useCallback(() => {
    releasePreview()
    setFile(null)
    invalidateResults()
  }, [invalidateResults, releasePreview])

  const runPrediction = useCallback(
    async (model: ModelSelection): Promise<boolean> => {
      if (!file) {
        const message = 'Select a concrete surface image before running analysis.'
        setPredictionError(message)
        toast.error('No image selected', message)
        return false
      }
      if (isPredicting) return false

      setIsPredicting(true)
      setPredictionError(null)
      setPrediction(null)

      try {
        const result = await api.predict(file, model)
        setPrediction(result)
        toast.success('Analysis complete', `${result.results.length} model result${result.results.length === 1 ? '' : 's'} received.`)
        return true
      } catch (error) {
        const message = toErrorMessage(error)
        setPredictionError(message)
        toast.error('Analysis failed', message)
        return false
      } finally {
        setIsPredicting(false)
      }
    },
    [file, isPredicting, toast],
  )

  const runGradcam = useCallback(
    async (model: ModelId, alpha: number): Promise<boolean> => {
      if (!file) {
        const message = 'Select a concrete surface image before generating an explanation.'
        setGradcamError(message)
        toast.error('No image selected', message)
        return false
      }
      if (isExplaining) return false

      setIsExplaining(true)
      setGradcamError(null)
      setGradcam(null)

      try {
        const result = await api.gradcam(file, model, alpha, prediction?.analysis_id ?? null)
        setGradcam(result)
        toast.success('Explanation generated', `${result.model_name} Grad-CAM is ready.`)
        return true
      } catch (error) {
        const message = toErrorMessage(error)
        setGradcamError(message)
        toast.error('Grad-CAM failed', message)
        return false
      } finally {
        setIsExplaining(false)
      }
    },
    [file, isExplaining, prediction?.analysis_id, toast],
  )

  const value = useMemo<AnalysisContextValue>(
    () => ({
      file,
      previewUrl,
      selectFile,
      clearFile,
      prediction,
      gradcam,
      isPredicting,
      isExplaining,
      predictionError,
      gradcamError,
      runPrediction,
      runGradcam,
    }),
    [
      clearFile,
      file,
      gradcam,
      gradcamError,
      isExplaining,
      isPredicting,
      prediction,
      predictionError,
      previewUrl,
      runGradcam,
      runPrediction,
      selectFile,
    ],
  )

  return <AnalysisContext.Provider value={value}>{children}</AnalysisContext.Provider>
}

export function useAnalysis(): AnalysisContextValue {
  const context = useContext(AnalysisContext)
  if (!context) throw new Error('useAnalysis must be used inside AnalysisProvider')
  return context
}
