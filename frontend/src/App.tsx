import { AnimatePresence, motion, MotionConfig } from 'framer-motion'
import { Suspense, lazy } from 'react'
import { AnalysisProvider } from './context/AnalysisContext'
import { NavigationProvider, useNavigation } from './context/NavigationContext'
import { SystemProvider } from './context/SystemContext'
import { ToastProvider } from './context/ToastContext'
import { MobileNav } from './components/layout/MobileNav'
import { Sidebar } from './components/layout/Sidebar'
import { TopBar } from './components/layout/TopBar'
import { Skeleton } from './components/ui/Skeleton'

const DashboardPage = lazy(() => import('./pages/DashboardPage').then((m) => ({ default: m.DashboardPage })))
const DetectionPage = lazy(() => import('./pages/DetectionPage').then((m) => ({ default: m.DetectionPage })))
const HistoryPage = lazy(() => import('./pages/HistoryPage').then((m) => ({ default: m.HistoryPage })))
const ModelComparisonPage = lazy(() => import('./pages/ModelComparisonPage').then((m) => ({ default: m.ModelComparisonPage })))
const ModelPerformancePage = lazy(() => import('./pages/ModelPerformancePage').then((m) => ({ default: m.ModelPerformancePage })))
const AboutPage = lazy(() => import('./pages/AboutPage').then((m) => ({ default: m.AboutPage })))

function AppContent() {
  const { page } = useNavigation()

  const content = {
    dashboard: <DashboardPage />,
    detection: <DetectionPage />,
    history: <HistoryPage />,
    comparison: <ModelComparisonPage />,
    performance: <ModelPerformancePage />,
    about: <AboutPage />,
  }[page]

  return (
    <div className="min-h-screen text-slate-200">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[90] focus:rounded-lg focus:bg-sky-500 focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:text-slate-950"
      >
        Skip to main content
      </a>

      <Sidebar />

      <div className="lg:pl-[264px]">
        <TopBar />
        <main
          id="main-content"
          className="mx-auto max-w-[1400px] px-4 pb-28 pt-7 sm:px-6 lg:px-8 lg:pb-14"
          tabIndex={-1}
        >
          <AnimatePresence mode="wait" initial={false}>
            <motion.div
              key={page}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.22, ease: 'easeOut' }}
            >
              <Suspense
                fallback={
                  <div className="space-y-4" role="status" aria-label="Loading page">
                    <Skeleton className="h-10 w-64" />
                    <Skeleton className="h-64 w-full" />
                  </div>
                }
              >
                {content}
              </Suspense>
            </motion.div>
          </AnimatePresence>
        </main>
        <MobileNav />
      </div>
    </div>
  )
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <ToastProvider>
        <SystemProvider>
          <AnalysisProvider>
            <NavigationProvider>
              <AppContent />
            </NavigationProvider>
          </AnalysisProvider>
        </SystemProvider>
      </ToastProvider>
    </MotionConfig>
  )
}
