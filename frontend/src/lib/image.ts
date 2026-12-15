import { MAX_UPLOAD_BYTES, MAX_UPLOAD_MB } from './env'

const ALLOWED_EXTENSIONS = /\.(jpe?g|png)$/i
const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/png'])
const PNG_SIGNATURE = [137, 80, 78, 71, 13, 10, 26, 10]

export type ImageValidationResult =
  | { ok: true }
  | { ok: false; message: string }

export function validateImageFile(file: File): ImageValidationResult {
  const extensionOk = ALLOWED_EXTENSIONS.test(file.name)
  const mimeOk = ALLOWED_MIME_TYPES.has(file.type)
  const mimeUnknown = file.type === ''

  if (!extensionOk && !mimeOk) {
    return { ok: false, message: 'Only JPG, JPEG and PNG images are supported.' }
  }
  if (!mimeOk && !mimeUnknown) {
    return { ok: false, message: 'This file type is not supported. Use JPG, JPEG or PNG.' }
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return {
      ok: false,
      message: `The image is larger than ${MAX_UPLOAD_MB} MB. Choose a smaller file.`,
    }
  }
  if (file.size === 0) {
    return { ok: false, message: 'The selected file is empty.' }
  }
  return { ok: true }
}

/**
 * Converts a backend base64 PNG payload into a displayable data URI.
 * Invalid payloads are rejected so the UI never substitutes a synthetic image.
 */
export function toPngDataUri(base64: string, fieldName: string): string {
  const prefix = 'data:image/png;base64,'
  const raw = base64.startsWith(prefix) ? base64.slice(prefix.length) : base64.trim()

  if (!raw) {
    throw new Error(`${fieldName} is empty.`)
  }

  let binary: string
  try {
    binary = atob(raw)
  } catch {
    throw new Error(`${fieldName} is not valid base64 data.`)
  }

  const bytes = new Uint8Array(binary.length)
  for (let index = 0; index < binary.length; index += 1) {
    bytes[index] = binary.charCodeAt(index)
  }

  if (!PNG_SIGNATURE.every((byte, index) => bytes[index] === byte)) {
    throw new Error(`${fieldName} is not a valid PNG image.`)
  }

  return `${prefix}${raw}`
}
