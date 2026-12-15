import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { api, toErrorMessage } from '../lib/api'
import type { HealthResponse, MetricsResponse, ModelsResponse } from '../types/api'

type ResourceKey = 'health' | 'models' | 'metrics'
type ConnectionState = 'checking' | 'online' | 'degraded' | 'offline'

interface SystemContextValue {
  health: HealthResponse | null
  models: ModelsResponse | null
  metrics: MetricsResponse | null
  loading: Record<ResourceKey, boolean>
  errors: Partial<Record<ResourceKey, string>>
  connection: ConnectionState
  isReady: boolean
  lastUpdated: Date | null
  refresh: () => Promise<void>
}

const SystemContext = createContext<SystemContextValue | null>(null)

const allLoading = (): Record<ResourceKey, boolean> => ({
  health: true,
  models: true,
  metrics: true,
})

export function SystemProvider({ children }: { children: ReactNode }) {
  const [health, setHealth] = useState<HealthResponse | null>(null)
  const [models, setModels] = useState<ModelsResponse | null>(null)
  const [metrics, setMetrics] = useState<MetricsResponse | null>(null)
  const [loading, setLoading] = useState<Record<ResourceKey, boolean>>(allLoading)
  const [errors, setErrors] = useState<Partial<Record<ResourceKey, string>>>({})
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)

  const refresh = useCallback(async () => {
    setLoading(allLoading())
    setErrors({})

    const [healthResult, modelsResult, metricsResult] = await Promise.allSettled([
      api.getHealth(),
      api.getModels(),
      api.getMetrics(),
    ])

    if (healthResult.status === 'fulfilled') {
      setHealth(healthResult.value)
    } else {
      setHealth(null)
      setErrors((current) => ({ ...current, health: toErrorMessage(healthResult.reason) }))
    }

    if (modelsResult.status === 'fulfilled') {
      setModels(modelsResult.value)
    } else {
      setModels(null)
      setErrors((current) => ({ ...current, models: toErrorMessage(modelsResult.reason) }))
    }

    if (metricsResult.status === 'fulfilled') {
      setMetrics(metricsResult.value)
    } else {
      setMetrics(null)
      setErrors((current) => ({ ...current, metrics: toErrorMessage(metricsResult.reason) }))
    }

    setLoading({ health: false, models: false, metrics: false })
    if (healthResult.status === 'fulfilled' || modelsResult.status === 'fulfilled' || metricsResult.status === 'fulfilled') {
      setLastUpdated(new Date())
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const connection = useMemo<ConnectionState>(() => {
    if (loading.health) return 'checking'
    if (errors.health) return 'offline'
    if (!health) return 'offline'
    return health.models_loaded ? 'online' : 'degraded'
  }, [errors.health, health, loading.health])

  const value = useMemo<SystemContextValue>(
    () => ({
      health,
      models,
      metrics,
      loading,
      errors,
      connection,
      isReady: Boolean(health?.models_loaded),
      lastUpdated,
      refresh,
    }),
    [connection, errors, health, lastUpdated, loading, metrics, models, refresh],
  )

  return <SystemContext.Provider value={value}>{children}</SystemContext.Provider>
}

export function useSystem(): SystemContextValue {
  const context = useContext(SystemContext)
  if (!context) throw new Error('useSystem must be used inside SystemProvider')
  return context
}
