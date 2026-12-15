import type {
  GradCAMResponse,
  HealthResponse,
  HistoryDeleteResponse,
  HistoryItem,
  HistoryListResponse,
  MetricsResponse,
  ModelId,
  ModelSelection,
  ModelsResponse,
  PredictionResponse,
} from '../types/api'
import { API_BASE_URL, API_TIMEOUT_MS } from './env'
import { toPngDataUri } from './image'

export type ApiErrorCode = 'network' | 'timeout' | 'http' | 'invalid_response'

export class ApiError extends Error {
  readonly code: ApiErrorCode
  readonly status?: number

  constructor(message: string, options: { code: ApiErrorCode; status?: number }) {
    super(message)
    this.name = 'ApiError'
    this.code = options.code
    this.status = options.status
  }
}

export function toErrorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message
  if (error instanceof Error) return error.message
  return 'An unexpected error occurred.'
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function extractDetail(payload: unknown): string | null {
  if (!isRecord(payload)) return null
  const detail = payload.detail
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail)) return detail.map((item) => String(item)).join('; ')
  return null
}

async function requestJson(
  path: string,
  init: RequestInit,
  timeoutMs: number,
): Promise<unknown> {
  const controller = new AbortController()
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs)
  const isFormData = init.body instanceof FormData

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        Accept: 'application/json',
        ...(isFormData ? {} : init.headers),
      },
    })

    let payload: unknown
    try {
      payload = await response.json()
    } catch {
      throw new ApiError('The backend returned a non-JSON response.', {
        code: 'invalid_response',
        status: response.status,
      })
    }

    if (!response.ok) {
      const detail = extractDetail(payload)
      throw new ApiError(
        detail ?? `The backend request failed (HTTP ${response.status}).`,
        { code: 'http', status: response.status },
      )
    }

    return payload
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError('The request timed out. Please try again.', { code: 'timeout' })
    }
    throw new ApiError('Cannot reach the backend. Check that the API server is running.', {
      code: 'network',
    })
  } finally {
    window.clearTimeout(timeoutId)
  }
}

async function validatedRequest<T>(
  path: string,
  init: RequestInit,
  validator: (payload: unknown) => void,
  timeoutMs: number = API_TIMEOUT_MS,
): Promise<T> {
  const payload = await requestJson(path, init, timeoutMs)
  try {
    validator(payload)
  } catch (error) {
    const reason = error instanceof Error ? error.message : 'unexpected payload'
    throw new ApiError(`The backend response was invalid: ${reason}`, {
      code: 'invalid_response',
    })
  }
  return payload as T
}

function requireRecord(payload: unknown, name: string): Record<string, unknown> {
  if (!isRecord(payload)) throw new Error(`${name} must be an object`)
  return payload
}

function requireString(value: unknown, field: string): string {
  if (typeof value !== 'string' || !value) throw new Error(`${field} must be a string`)
  return value
}

function requireBoolean(value: unknown, field: string): boolean {
  if (typeof value !== 'boolean') throw new Error(`${field} must be a boolean`)
  return value
}

function requireNumber(value: unknown, field: string): number {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    throw new Error(`${field} must be a number`)
  }
  return value
}

function optionalNumber(value: unknown, field: string): number | null | undefined {
  if (value === undefined || value === null) return value
  return requireNumber(value, field)
}

function optionalString(value: unknown, field: string): string | null | undefined {
  if (value === undefined || value === null) return value
  return requireString(value, field)
}

function requireModelId(value: unknown, field: string): ModelId {
  if (value !== 'custom_cnn' && value !== 'mobilenetv2') {
    throw new Error(`${field} is not a known model id`)
  }
  return value
}

function requirePredictedClass(value: unknown, field: string): 'Crack' | 'No Crack' {
  if (value !== 'Crack' && value !== 'No Crack') {
    throw new Error(`${field} is not a known class`)
  }
  return value
}

function requireProbability(value: unknown, field: string): number {
  const number = requireNumber(value, field)
  if (number < 0 || number > 1) throw new Error(`${field} is outside [0, 1]`)
  return number
}

function validateHealth(payload: unknown): void {
  const data = requireRecord(payload, 'Health response')
  requireString(data.status, 'status')
  requireString(data.app_name, 'app_name')
  requireString(data.version, 'version')
  requireBoolean(data.models_loaded, 'models_loaded')
  const statuses = requireRecord(data.model_status, 'model_status')
  Object.values(statuses).forEach((status) => requireString(status, 'model status'))
}

function validateModels(payload: unknown): void {
  const data = requireRecord(payload, 'Models response')
  requireNumber(data.threshold, 'threshold')
  if (!Array.isArray(data.models)) throw new Error('models must be an array')
  for (const item of data.models) {
    const model = requireRecord(item, 'model entry')
    requireModelId(model.id, 'model.id')
    requireString(model.name, 'model.name')
    requireBoolean(model.available, 'model.available')
    requireNumber(model.classification_threshold, 'model.classification_threshold')
    requireRecord(model.input_dimensions, 'model.input_dimensions')
    requireRecord(model.output, 'model.output')
  }
}

function validateMetrics(payload: unknown): void {
  const data = requireRecord(payload, 'Metrics response')
  requireString(data.source, 'source')
  if (!Array.isArray(data.metrics)) throw new Error('metrics must be an array')
  for (const item of data.metrics) {
    const row = requireRecord(item, 'metric row')
    requireString(row.model, 'metric row.model')
    for (const key of ['accuracy', 'precision', 'recall', 'f1_score', 'roc_auc'] as const) {
      const value = optionalNumber(row[key], key)
      if (value !== undefined && value !== null && (value < 0 || value > 1)) {
        throw new Error(`${key} is outside [0, 1]`)
      }
    }
  }
}

function validatePrediction(payload: unknown): void {
  const data = requireRecord(payload, 'Prediction response')
  requireString(data.filename, 'filename')
  const dimensions = requireRecord(data.image_dimensions, 'image_dimensions')
  requireNumber(dimensions.width, 'image_dimensions.width')
  requireNumber(dimensions.height, 'image_dimensions.height')
  if (!Array.isArray(data.results) || data.results.length === 0) {
    throw new Error('results must contain at least one model result')
  }
  for (const item of data.results) {
    const result = requireRecord(item, 'prediction result')
    requireModelId(result.model_id, 'result.model_id')
    requireString(result.model_name, 'result.model_name')
    requirePredictedClass(result.predicted_class, 'result.predicted_class')
    requireProbability(result.p_crack, 'result.p_crack')
    requireProbability(result.p_no_crack, 'result.p_no_crack')
    requireProbability(result.confidence, 'result.confidence')
    requireNumber(result.inference_time_ms, 'result.inference_time_ms')
  }
  optionalString(data.analysis_id, 'analysis_id')
}

function validateGradCam(payload: unknown): void {
  const data = requireRecord(payload, 'Grad-CAM response')
  requireString(data.filename, 'filename')
  requireModelId(data.model_id, 'model_id')
  requireString(data.model_name, 'model_name')
  requirePredictedClass(data.predicted_class, 'predicted_class')
  requireProbability(data.p_crack, 'p_crack')
  requireProbability(data.p_no_crack, 'p_no_crack')
  requireString(data.target_layer, 'target_layer')
  requireNumber(data.processing_time_ms, 'processing_time_ms')
  const heatmap = requireString(data.heatmap_png_base64, 'heatmap_png_base64')
  const overlay = requireString(data.overlay_png_base64, 'overlay_png_base64')
  toPngDataUri(heatmap, 'Heatmap')
  toPngDataUri(overlay, 'Overlay')
  optionalString(data.analysis_id, 'analysis_id')
}

function validateHistoryItemPayload(data: Record<string, unknown>, name: string): void {
  requireString(data.id, `${name}.id`)
  requireString(data.created_at, `${name}.created_at`)
  requireString(data.filename, `${name}.filename`)
  requireString(data.image_url, `${name}.image_url`)
  requireString(data.selected_model, `${name}.selected_model`)
  requireString(data.status, `${name}.status`)
  requireBoolean(data.has_gradcam, `${name}.has_gradcam`)
  if (!Array.isArray(data.results)) throw new Error(`${name}.results must be an array`)
  if (!Array.isArray(data.gradcam)) throw new Error(`${name}.gradcam must be an array`)
}

function validateHistoryList(payload: unknown): void {
  const data = requireRecord(payload, 'History list')
  if (!Array.isArray(data.items)) throw new Error('items must be an array')
  requireNumber(data.page, 'page')
  requireNumber(data.page_size, 'page_size')
  requireNumber(data.total, 'total')
  requireNumber(data.total_pages, 'total_pages')
  for (const item of data.items) {
    validateHistoryItemPayload(requireRecord(item, 'history item'), 'history item')
  }
}

function validateHistoryItem(payload: unknown): void {
  const data = requireRecord(payload, 'History item')
  validateHistoryItemPayload(data, 'history item')
}

function validateHistoryDelete(payload: unknown): void {
  const data = requireRecord(payload, 'History delete')
  requireBoolean(data.deleted, 'deleted')
  requireString(data.id, 'id')
}

function buildUpload(file: File, fields: Record<string, string>): FormData {
  const form = new FormData()
  form.append('file', file, file.name)
  for (const [key, value] of Object.entries(fields)) {
    form.append(key, value)
  }
  return form
}

export function buildApiUrl(path: string): string {
  return `${API_BASE_URL}${path}`
}

export async function downloadReport(analysisId: string): Promise<void> {
  const controller = new AbortController()
  const timeoutId = window.setTimeout(() => controller.abort(), 60_000)
  try {
    const response = await fetch(buildApiUrl(`/api/history/${encodeURIComponent(analysisId)}/report`), {
      method: 'GET',
      signal: controller.signal,
      headers: { Accept: 'application/pdf' },
    })
    if (!response.ok) {
      let detail = `The report download failed (HTTP ${response.status}).`
      try {
        const payload = await response.json()
        detail = extractDetail(payload) ?? detail
      } catch {
        // ignore JSON parse failure for non-JSON error
      }
      throw new ApiError(detail, { code: 'http', status: response.status })
    }
    const blob = await response.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `concreteai-report-${analysisId}.pdf`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError('The report request timed out. Please try again.', { code: 'timeout' })
    }
    throw new ApiError('Cannot reach the backend. Check that the API server is running.', { code: 'network' })
  } finally {
    window.clearTimeout(timeoutId)
  }
}

export const api = {
  getHealth: (): Promise<HealthResponse> =>
    validatedRequest<HealthResponse>(
      '/api/health',
      { method: 'GET' },
      validateHealth,
      15_000,
    ),

  getModels: (): Promise<ModelsResponse> =>
    validatedRequest<ModelsResponse>(
      '/api/models',
      { method: 'GET' },
      validateModels,
      15_000,
    ),

  getMetrics: (): Promise<MetricsResponse> =>
    validatedRequest<MetricsResponse>(
      '/api/metrics',
      { method: 'GET' },
      validateMetrics,
      15_000,
    ),

  predict: (file: File, model: ModelSelection): Promise<PredictionResponse> =>
    validatedRequest<PredictionResponse>(
      '/api/predict',
      { method: 'POST', body: buildUpload(file, { model }) },
      validatePrediction,
    ),

  gradcam: (
    file: File,
    model: ModelId,
    alpha = 0.4,
    analysisId?: string | null,
  ): Promise<GradCAMResponse> =>
    validatedRequest<GradCAMResponse>(
      '/api/gradcam',
      {
        method: 'POST',
        body: buildUpload(file, {
          model,
          alpha: String(alpha),
          ...(analysisId ? { analysis_id: analysisId } : {}),
        }),
      },
      validateGradCam,
    ),

  getHistory: (params?: { page?: number; page_size?: number; model?: string; predicted_class?: string }): Promise<HistoryListResponse> => {
    const search = new URLSearchParams()
    if (params?.page) search.set('page', String(params.page))
    if (params?.page_size) search.set('page_size', String(params.page_size))
    if (params?.model) search.set('model', params.model)
    if (params?.predicted_class) search.set('predicted_class', params.predicted_class)
    const qs = search.toString()
    return validatedRequest<HistoryListResponse>(
      `/api/history${qs ? `?${qs}` : ''}`,
      { method: 'GET' },
      validateHistoryList,
      15_000,
    )
  },

  getHistoryItem: (id: string): Promise<HistoryItem> =>
    validatedRequest<HistoryItem>(
      `/api/history/${encodeURIComponent(id)}`,
      { method: 'GET' },
      validateHistoryItem,
      15_000,
    ),

  deleteHistoryItem: (id: string): Promise<HistoryDeleteResponse> =>
    validatedRequest<HistoryDeleteResponse>(
      `/api/history/${encodeURIComponent(id)}`,
      { method: 'DELETE' },
      validateHistoryDelete,
      15_000,
    ),
}
