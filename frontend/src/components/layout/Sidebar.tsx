import { Activity } from 'lucide-react'
import { useNavigation, type PageId } from '../../context/NavigationContext'
import { useSystem } from '../../context/SystemContext'
import { API_BASE_URL } from '../../lib/env'
import { cn } from '../../lib/cn'
import { StatusPill } from '../ui/StatusPill'
import { Brand } from './Logo'
import { NAVIGATION_ITEMS } from './navigation-items'

const connectionLabels = {
  checking: 'Checking API',
  online: 'All models ready',
  degraded: 'Models unavailable',
  offline: 'API offline',
} as const

const connectionTones = {
  checking: 'info',
  online: 'success',
  degraded: 'warning',
  offline: 'danger',
} as const

export function Sidebar() {
  const { page } = useNavigation()
  const { connection, health } = useSystem()

  return (
    <aside className="fixed inset-y-0 left-0 z-40 hidden w-[264px] flex-col border-r border-slate-800/70 bg-[#070b14]/85 px-4 py-6 backdrop-blur-xl lg:flex">
      <a href="#/dashboard" className="px-2" aria-label="ConcreteAI home">
        <Brand />
      </a>

      <nav className="mt-9 space-y-1" aria-label="Primary navigation">
        {NAVIGATION_ITEMS.map((item) => {
          const active = item.id === page
          const Icon = item.icon
          return (
            <a
              key={item.id}
              href={`#/${item.id}`}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'group flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                active
                  ? 'bg-sky-500/[0.12] text-sky-200'
                  : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-100',
              )}
            >
              <Icon
                className={cn('size-[18px] shrink-0', active ? 'text-sky-300' : 'text-slate-500 group-hover:text-slate-300')}
                strokeWidth={1.8}
                aria-hidden="true"
              />
              {item.label}
              {active && <span className="ml-auto size-1 rounded-full bg-sky-300" />}
            </a>
          )
        })}
      </nav>

      <div className="mt-auto">
        <div className="panel p-3.5">
          <div className="flex items-center gap-2 text-slate-400">
            <Activity className="size-3.5 text-sky-300" aria-hidden="true" />
            <span className="text-[10px] font-semibold uppercase tracking-[0.16em]">
              Backend
            </span>
          </div>
          <p className="mono mt-2 truncate text-[11px] text-slate-300" title={API_BASE_URL}>
            {API_BASE_URL}
          </p>
          <div className="mt-3">
            <StatusPill tone={connectionTones[connection]} pulse={connection === 'checking'}>
              {connectionLabels[connection]}
            </StatusPill>
          </div>
          {health && (
            <p className="mt-3 text-[11px] text-slate-500">
              API v{health.version}
            </p>
          )}
        </div>
        <p className="mt-4 px-2 text-[10px] leading-relaxed text-slate-600">
          Predictions and explanations are generated only by the connected FastAPI backend.
        </p>
      </div>
    </aside>
  )
}

export function isPageId(value: string): value is PageId {
  return NAVIGATION_ITEMS.some((item) => item.id === value)
}
