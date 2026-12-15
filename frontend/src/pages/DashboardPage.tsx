import { GitCompare, ScanSearch, Sparkles } from 'lucide-react'
import { motion } from 'framer-motion'
import { Brand } from '../components/layout/Logo'
import { PageHeader } from '../components/layout/PageHeader'
import { DashboardPerformance } from '../components/dashboard/DashboardPerformance'
import { ModelStatusCard } from '../components/dashboard/ModelStatusCard'
import { SystemOverviewCard } from '../components/dashboard/SystemOverviewCard'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { ErrorState } from '../components/ui/ErrorState'
import { SectionHeading } from '../components/ui/SectionHeading'
import { Skeleton } from '../components/ui/Skeleton'
import { useNavigation } from '../context/NavigationContext'
import { useSystem } from '../context/SystemContext'

const steps = [
  { number: '01', title: 'Upload', description: 'Provide a JPG or PNG concrete surface image.' },
  { number: '02', title: 'Classify', description: 'Run one model or compare two independently.' },
  { number: '03', title: 'Explain', description: 'Inspect genuine Grad-CAM evidence maps.' },
]

export function DashboardPage() {
  const { navigate } = useNavigation()
  const { models, errors, loading, refresh } = useSystem()

  return (
    <div>
      <PageHeader
        eyebrow="Overview"
        title="Concrete intelligence, clearly presented."
        description="A focused workspace for crack classification, model comparison and visual explainability — powered by the live ConcreteAI backend."
        action={
          <>
            <Button icon={<ScanSearch className="size-4" />} onClick={() => navigate('detection')}>
              Start detection
            </Button>
            <Button
              variant="secondary"
              icon={<GitCompare className="size-4" />}
              onClick={() => navigate('comparison')}
            >
              Compare models
            </Button>
          </>
        }
      />

      <div className="grid gap-5 xl:grid-cols-[1.35fr_1fr]">
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4 }}
        >
          <Card strong className="scan-grid relative h-full overflow-hidden p-6 sm:p-8">
            <div className="pointer-events-none absolute -right-16 -top-24 size-64 rounded-full bg-sky-500/[0.07] blur-3xl" />
            <div className="relative">
              <Brand />
              <h2 className="mt-7 max-w-xl text-2xl font-semibold leading-tight tracking-tight text-slate-50 sm:text-[32px] sm:leading-[1.18]">
                See the evidence behind every crack decision.
              </h2>
              <p className="mt-4 max-w-xl text-sm leading-relaxed text-slate-400 sm:text-[15px]">
                ConcreteAI pairs two trained classifiers with Grad-CAM explainability so you can
                inspect both the prediction and the regions that influenced it. Every result on
                this page comes from the connected FastAPI service.
              </p>
              <div className="mt-7 flex flex-wrap gap-2.5">
                <Button
                  icon={<ScanSearch className="size-4" />}
                  iconPosition="right"
                  onClick={() => navigate('detection')}
                >
                  Analyze an image
                </Button>
                <Button variant="ghost" onClick={() => navigate('about')}>
                  How it works
                </Button>
              </div>

              <div className="mt-9 grid gap-3 border-t border-slate-800/80 pt-6 sm:grid-cols-3">
                {steps.map((step) => (
                  <div key={step.number} className="flex gap-3">
                    <span className="mono text-[10px] font-semibold text-sky-300">{step.number}</span>
                    <div>
                      <p className="text-xs font-semibold text-slate-200">{step.title}</p>
                      <p className="mt-1 text-[11px] leading-relaxed text-slate-500">{step.description}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </Card>
        </motion.div>

        <SystemOverviewCard />
      </div>

      <div className="mt-9">
        <SectionHeading
          eyebrow="Model registry"
          title="Available models"
          description="Live metadata returned by GET /api/models. Availability reflects the actual loaded state of each trained model."
          action={
            <span className="inline-flex items-center gap-1.5 text-[11px] text-slate-500">
              <Sparkles className="size-3.5 text-sky-400" aria-hidden="true" />
              Backend-connected
            </span>
          }
        />

        <div className="mt-5 grid gap-4 md:grid-cols-2">
          {loading.models ? (
            <>
              <Skeleton className="h-64" />
              <Skeleton className="h-64" />
            </>
          ) : errors.models || !models ? (
            <div className="md:col-span-2">
              <ErrorState
                title="Model metadata unavailable"
                message={errors.models ?? 'The backend did not return model information.'}
                onRetry={() => void refresh()}
              />
            </div>
          ) : (
            models.models.map((model, index) => (
              <ModelStatusCard key={model.id} model={model} index={index} />
            ))
          )}
        </div>
      </div>

      <div className="mt-9">
        <SectionHeading
          eyebrow="Evaluation"
          title="Performance snapshot"
          description="Actual CSV-derived metrics served by the backend. No values are calculated or invented in the browser."
        />
        <div className="mt-5">
          <DashboardPerformance />
        </div>
      </div>
    </div>
  )
}
