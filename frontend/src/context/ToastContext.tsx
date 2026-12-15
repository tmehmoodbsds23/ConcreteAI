import {
  AnimatePresence,
  motion,
} from 'framer-motion'
import {
  AlertTriangle,
  CheckCircle2,
  Info,
  X,
} from 'lucide-react'
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { cn } from '../lib/cn'

type ToastKind = 'success' | 'error' | 'info'

interface ToastItem {
  id: number
  kind: ToastKind
  title: string
  message?: string
}

interface ToastActions {
  success: (title: string, message?: string) => void
  error: (title: string, message?: string) => void
  info: (title: string, message?: string) => void
}

const ToastContext = createContext<ToastActions | null>(null)

const toastStyles: Record<ToastKind, { icon: typeof CheckCircle2; accent: string }> = {
  success: { icon: CheckCircle2, accent: 'text-emerald-300' },
  error: { icon: AlertTriangle, accent: 'text-rose-300' },
  info: { icon: Info, accent: 'text-sky-300' },
}

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const nextId = useRef(1)
  const timers = useRef<number[]>([])

  useEffect(() => {
    const currentTimers = timers.current
    return () => currentTimers.forEach((timer) => window.clearTimeout(timer))
  }, [])

  const dismiss = useCallback((id: number) => {
    setToasts((current) => current.filter((toast) => toast.id !== id))
  }, [])

  const push = useCallback(
    (kind: ToastKind, title: string, message?: string) => {
      const id = nextId.current
      nextId.current += 1
      setToasts((current) => [...current, { id, kind, title, message }])
      const timer = window.setTimeout(() => dismiss(id), 5_200)
      timers.current.push(timer)
    },
    [dismiss],
  )

  const actions: ToastActions = {
    success: (title, message) => push('success', title, message),
    error: (title, message) => push('error', title, message),
    info: (title, message) => push('info', title, message),
  }

  return (
    <ToastContext.Provider value={actions}>
      {children}
      <div
        className="pointer-events-none fixed inset-x-4 bottom-24 z-[70] flex flex-col items-end gap-2 lg:inset-x-auto lg:bottom-6 lg:right-6"
        aria-live="polite"
        aria-atomic="false"
      >
        <AnimatePresence initial={false}>
          {toasts.map((toast) => {
            const style = toastStyles[toast.kind]
            const Icon = style.icon
            return (
              <motion.div
                key={toast.id}
                initial={{ opacity: 0, y: 12, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: 8, scale: 0.98 }}
                transition={{ duration: 0.2 }}
                className="panel pointer-events-auto flex w-full max-w-sm items-start gap-3 px-4 py-3 shadow-2xl shadow-black/40"
                role="status"
              >
                <Icon className={cn('mt-0.5 size-5 shrink-0', style.accent)} aria-hidden="true" />
                <div className="min-w-0 flex-1">
                  <p className="text-sm font-semibold text-slate-100">{toast.title}</p>
                  {toast.message && (
                    <p className="mt-0.5 text-xs leading-relaxed text-slate-400">{toast.message}</p>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => dismiss(toast.id)}
                  className="rounded-md p-1 text-slate-500 transition hover:bg-white/5 hover:text-slate-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-sky-400"
                  aria-label="Dismiss notification"
                >
                  <X className="size-4" aria-hidden="true" />
                </button>
              </motion.div>
            )
          })}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  )
}

export function useToast(): ToastActions {
  const context = useContext(ToastContext)
  if (!context) throw new Error('useToast must be used inside ToastProvider')
  return context
}
