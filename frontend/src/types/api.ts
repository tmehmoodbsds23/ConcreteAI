export type ModelId = 'custom_cnn' | 'mobilenetv2'
export type ModelSelection = ModelId | 'both'
export type PredictedClass = 'Crack' | 'No Crack'

export interface HealthResponse {
  status: string
  app_name: string
  version: string
  models_loaded: boolean
  model_status: Record<string, string>
}

export interface ModelInfo {
  id: ModelId
  name: string
  available: boolean
  input_dimensions: {
    height: number
    width: number
    channels: number
  }
  output: Record<string, unknown>
  classification_threshold: number
  error: string | null
}

export interface ModelsResponse {
  threshold: number
  models: ModelInfo[]
}

export interface MetricRow {
  model: string
  accuracy?: number | null
  precision?: number | null
  recall?: number | null
  f1_score?: number | null
  roc_auc?: number | null
}

export interface MetricsResponse {
  source: string
  metrics: MetricRow[]
}

export interface ImageDimensions {
  width: number
  height: number
}

export interface PredictionResult {
  model_id: ModelId
  model_name: string
  predicted_class: PredictedClass
  p_crack: number
  p_no_crack: number
  confidence: number
  inference_time_ms: number
}

export interface PredictionResponse {
  filename: string
  image_dimensions: ImageDimensions
  selected_model: ModelSelection
  results: PredictionResult[]
  analysis_id?: string | null
}

export interface GradCAMResponse {
  filename: string
  model_id: ModelId
  model_name: string
  predicted_class: PredictedClass
  p_crack: number
  p_no_crack: number
  target_layer: string
  heatmap_png_base64: string
  overlay_png_base64: string
  processing_time_ms: number
  analysis_id?: string | null
}

export interface ErrorResponse {
  detail: string
}

export interface HistoryResult {
  model_id: ModelId
  model_name: string
  predicted_class: PredictedClass
  p_crack: number
  p_no_crack: number
  confidence: number
  inference_time_ms: number
}

export interface HistoryGradCAM {
  model_id: ModelId
  model_name: string
  target_layer: string
  predicted_class: PredictedClass
  p_crack: number
  p_no_crack: number
  processing_time_ms: number
  created_at: string
  heatmap_url: string
  overlay_url: string
}

export interface HistoryItem {
  id: string
  created_at: string
  filename: string
  image_url: string
  image_width?: number | null
  image_height?: number | null
  selected_model: ModelSelection
  summary_predicted_class?: string | null
  summary_p_crack?: number | null
  summary_p_no_crack?: number | null
  summary_confidence?: number | null
  summary_inference_time_ms?: number | null
  status: string
  results: HistoryResult[]
  gradcam: HistoryGradCAM[]
  has_gradcam: boolean
}

export interface HistoryListResponse {
  items: HistoryItem[]
  page: number
  page_size: number
  total: number
  total_pages: number
}

export interface HistoryDeleteResponse {
  deleted: boolean
  id: string
}
