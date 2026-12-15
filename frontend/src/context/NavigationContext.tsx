import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react'

export type PageId =
  | 'dashboard'
  | 'detection'
  | 'history'
  | 'comparison'
  | 'performance'
  | 'about'

interface NavigationContextValue {
  page: PageId
  navigate: (page: PageId) => void
}

const PAGE_IDS: PageId[] = ['dashboard', 'detection', 'history', 'comparison', 'performance', 'about']

function pageFromHash(): PageId {
  const value = window.location.hash.replace(/^#\/?/, '').toLowerCase()
  return PAGE_IDS.includes(value as PageId) ? (value as PageId) : 'dashboard'
}

const NavigationContext = createContext<NavigationContextValue | null>(null)

export function NavigationProvider({ children }: { children: ReactNode }) {
  const [page, setPage] = useState<PageId>(pageFromHash)

  useEffect(() => {
    if (!window.location.hash) {
      window.history.replaceState(null, '', '#/dashboard')
    }
    const handleHashChange = () => setPage(pageFromHash())
    window.addEventListener('hashchange', handleHashChange)
    return () => window.removeEventListener('hashchange', handleHashChange)
  }, [])

  const navigate = useCallback((nextPage: PageId) => {
    const target = `#/${nextPage}`
    if (window.location.hash !== target) {
      window.location.hash = target
    } else {
      setPage(nextPage)
    }
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }, [])

  return (
    <NavigationContext.Provider value={{ page, navigate }}>
      {children}
    </NavigationContext.Provider>
  )
}

export function useNavigation(): NavigationContextValue {
  const context = useContext(NavigationContext)
  if (!context) throw new Error('useNavigation must be used inside NavigationProvider')
  return context
}
