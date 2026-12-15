import { AnimatePresence, motion } from 'framer-motion'
import { X } from 'lucide-react'
import { useEffect, useRef } from 'react'
import { createPortal } from 'react-dom'

interface LightboxProps {
  open: boolean
  title: string
  imageSrc: string
  onClose: () => void
}

export function Lightbox({ open, title, imageSrc, onClose }: LightboxProps) {
  const closeButton = useRef<HTMLButtonElement>(null)

  useEffect(() => {
    if (!open) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    document.addEventListener('keydown', onKeyDown)
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    closeButton.current?.focus()
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      document.body.style.overflow = previousOverflow
    }
  }, [onClose, open])

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-[80] flex items-center justify-center bg-slate-950/90 p-4 backdrop-blur-sm"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          role="presentation"
        >
          <motion.div
            className="flex max-h-full w-full max-w-5xl flex-col overflow-hidden rounded-xl border border-slate-700/70 bg-slate-950"
            initial={{ scale: 0.97, y: 10 }}
            animate={{ scale: 1, y: 0 }}
            exit={{ scale: 0.97, y: 10 }}
            transition={{ duration: 0.18 }}
            onClick={(event) => event.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-label={`${title} enlarged`}
          >
            <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
              <p className="text-sm font-semibold text-slate-100">{title}</p>
              <button
                ref={closeButton}
                type="button"
                onClick={onClose}
                className="rounded-md p-1.5 text-slate-400 transition hover:bg-white/5 hover:text-white"
                aria-label="Close enlarged image"
              >
                <X className="size-4" aria-hidden="true" />
              </button>
            </div>
            <div className="subtle-scrollbar flex min-h-0 items-center justify-center overflow-auto p-4">
              <img
                src={imageSrc}
                alt={title}
                className="max-h-[75vh] max-w-full object-contain"
              />
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body,
  )
}
