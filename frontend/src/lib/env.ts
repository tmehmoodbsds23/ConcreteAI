const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8000'
const DEFAULT_TIMEOUT_MS = 300_000
const DEFAULT_MAX_UPLOAD_MB = 10

function normalizedBaseUrl(value: string | undefined): string {
  const cleaned = (value ?? '').trim().replace(/\/+$/, '')
  return cleaned || DEFAULT_API_BASE_URL
}

function positiveNumber(value: string | undefined, fallback: number): number {
  const parsed = Number(value)
  return Number.isFinite(parsed) && parsed > 0 ? parsed : fallback
}

export const API_BASE_URL = normalizedBaseUrl(import.meta.env.VITE_API_BASE_URL)
export const API_TIMEOUT_MS = positiveNumber(
  import.meta.env.VITE_API_TIMEOUT_MS,
  DEFAULT_TIMEOUT_MS,
)
export const MAX_UPLOAD_BYTES =
  positiveNumber(import.meta.env.VITE_MAX_UPLOAD_MB, DEFAULT_MAX_UPLOAD_MB) *
  1024 *
  1024
export const MAX_UPLOAD_MB = MAX_UPLOAD_BYTES / (1024 * 1024)
