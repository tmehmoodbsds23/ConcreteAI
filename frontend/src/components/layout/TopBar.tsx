import { RotateCw } from 'lucide-react'
import { useNavigation } from '../../context/NavigationContext'
import { useSystem } from '../../context/SystemContext'
import { StatusPill } from '../ui/StatusPill'
import { Brand } from './Logo'
import { NAVIGATION_ITEMS } from './navigation-items'

const connectionLabels = {
  checking: 'Checking',
  online: 'Connected',
  degraded: 'Degraded',
  offline: 'Offline',
} as const

const connectionTones = {
  checking: 'info',
  online: 'success',
  degraded: 'warning',
  offline: 'danger',
} as const

export function TopBar() {
  const { page } = useNavigation()
  const { connection, loading, refresh } = useSystem()
  const current = NAVIGATION_ITEMS.find((item) => item.id === page) ?? NAVIGATION_ITEMS[0]

  return (
    <header className="sticky top-0 z-30 border-b border-slate-800/60 bg-[#070b14]/85 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-[1400px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-3">
          <div className="lg:hidden">
            <Brand compact />
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-slate-100">{current.label}</p>
            <p className="hidden truncate text-xs text-slate-500 sm:block">{current.description}</p>
          </div>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          <StatusPill
            tone={connectionTones[connection]}
            pulse={connection === 'checking'}
            className="hidden sm:inline-flex"
          >
            {connectionLabels[connection]}
          </StatusPill>
          <button
            type="button"
            onClick={() => void refresh()}
            disabled={loading.health || loading.metrics || loading.models}
            className="inline-flex size-9 items-center justify-center rounded-lg border border-slate-700/70 bg-slate-900/60 text-slate-400 transition hover:border-sky-400/40 hover:text-sky-300 disabled:opacity-50"
            aria-label="Refresh backend status and data"
            title="Refresh backend data"
          >
            <RotateCw
              className={`size-4 ${loading.health || loading.metrics || loading.models ? 'animate-spin' : ''}`}
              aria-hidden="true"
            />
          </button>
        </div>
      </div>
    </header>
  )
}
