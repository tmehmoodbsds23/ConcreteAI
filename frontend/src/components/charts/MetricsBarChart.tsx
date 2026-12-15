import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { METRIC_DEFINITIONS, metricValue, splitMetricRows, toPercentage } from '../../lib/metrics'
import type { MetricsResponse } from '../../types/api'

const tooltipStyle = {
  backgroundColor: '#0b1324',
  border: '1px solid rgba(148,163,184,0.22)',
  borderRadius: 10,
  boxShadow: '0 18px 40px -24px rgba(0,0,0,0.9)',
  color: '#e2e8f0',
  fontSize: 12,
} as const

export function MetricsBarChart({
  metrics,
  height = 320,
}: {
  metrics: MetricsResponse
  height?: number
}) {
  const rows = splitMetricRows(metrics)
  const customName = rows.custom?.model ?? 'Custom CNN'
  const mobilenetName = rows.mobilenet?.model ?? 'MobileNetV2'

  const data = METRIC_DEFINITIONS.map((definition) => ({
    metric: definition.label,
    custom: toPercentage(metricValue(rows.custom, definition.key)),
    mobilenet: toPercentage(metricValue(rows.mobilenet, definition.key)),
  }))

  return (
    <div style={{ width: '100%', height }} aria-label="Model evaluation metrics chart">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, bottom: 4, left: 0 }} barGap={4}>
          <CartesianGrid stroke="#1e293b" strokeDasharray="3 5" vertical={false} />
          <XAxis
            dataKey="metric"
            axisLine={false}
            tickLine={false}
            tick={{ fill: '#94a3b8', fontSize: 11 }}
            dy={8}
          />
          <YAxis
            domain={[0, 100]}
            ticks={[0, 25, 50, 75, 100]}
            tickFormatter={(value) => `${value}%`}
            axisLine={false}
            tickLine={false}
            tick={{ fill: '#64748b', fontSize: 11 }}
            width={50}
          />
          <Tooltip
            contentStyle={tooltipStyle}
            cursor={{ fill: 'rgba(148, 163, 184, 0.06)' }}
            formatter={(value) => {
              if (value === null || value === undefined) return '—'
              return `${Number(value).toFixed(2)}%`
            }}
          />
          <Legend
            verticalAlign="top"
            height={30}
            iconType="circle"
            iconSize={8}
            wrapperStyle={{ fontSize: 12, color: '#94a3b8' }}
          />
          <Bar dataKey="custom" name={customName} fill="#38bdf8" radius={[4, 4, 0, 0]} maxBarSize={26} />
          <Bar dataKey="mobilenet" name={mobilenetName} fill="#22d3ee" radius={[4, 4, 0, 0]} maxBarSize={26} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
