import type { MetricRow, MetricsResponse } from '../types/api'

export type MetricKey = 'accuracy' | 'precision' | 'recall' | 'f1_score' | 'roc_auc'

export interface MetricDefinition {
  key: MetricKey
  label: string
  description: string
}

export const METRIC_DEFINITIONS: MetricDefinition[] = [
  {
    key: 'accuracy',
    label: 'Accuracy',
    description: 'Share of all images classified correctly.',
  },
  {
    key: 'precision',
    label: 'Precision',
    description: 'Share of predicted cracks that were true cracks.',
  },
  {
    key: 'recall',
    label: 'Recall',
    description: 'Share of true cracks the model detected.',
  },
  {
    key: 'f1_score',
    label: 'F1-score',
    description: 'Balance between precision and recall.',
  },
  {
    key: 'roc_auc',
    label: 'ROC-AUC',
    description: 'Ranking quality across classification thresholds.',
  },
]

export interface MetricRows {
  custom?: MetricRow
  mobilenet?: MetricRow
  others: MetricRow[]
}

export function splitMetricRows(metrics: MetricsResponse): MetricRows {
  const result: MetricRows = { others: [] }
  for (const row of metrics.metrics) {
    const label = row.model.toLowerCase()
    if (label.includes('custom')) result.custom = row
    else if (label.includes('mobilenet')) result.mobilenet = row
    else result.others.push(row)
  }
  return result
}

export function metricValue(row: MetricRow | undefined, key: MetricKey): number | null {
  const value = row?.[key]
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

export function toPercentage(value: number | null): number | null {
  return value === null ? null : value * 100
}
