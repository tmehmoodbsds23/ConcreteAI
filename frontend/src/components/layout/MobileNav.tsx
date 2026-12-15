import { useNavigation } from '../../context/NavigationContext'
import { cn } from '../../lib/cn'
import { NAVIGATION_ITEMS } from './navigation-items'

export function MobileNav() {
  const { page } = useNavigation()

  return (
    <nav
      className="fixed inset-x-0 bottom-0 z-40 border-t border-slate-800/80 bg-[#070b14]/95 pb-[env(safe-area-inset-bottom)] backdrop-blur-xl lg:hidden"
      aria-label="Mobile navigation"
    >
      <div className="mx-auto grid max-w-md grid-cols-5 gap-0.5 px-1 py-1.5">
        {NAVIGATION_ITEMS.map((item) => {
          const active = item.id === page
          const Icon = item.icon
          return (
            <a
              key={item.id}
              href={`#/${item.id}`}
              aria-current={active ? 'page' : undefined}
              className={cn(
                'flex flex-col items-center gap-1 rounded-lg px-1 py-1.5 text-[10px] font-medium transition-colors',
                active ? 'bg-sky-500/10 text-sky-300' : 'text-slate-500 hover:text-slate-200',
              )}
            >
              <Icon className="size-[18px]" strokeWidth={1.8} aria-hidden="true" />
              <span className="truncate">{item.shortLabel}</span>
            </a>
          )
        })}
      </div>
    </nav>
  )
}
