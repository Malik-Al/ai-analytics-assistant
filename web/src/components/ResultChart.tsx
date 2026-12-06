import { memo } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { ChartSpec } from '@/lib/chart'
import { formatCell, formatCompact } from '@/lib/format'

const COLORS = ['#6366f1', '#14b8a6'] // indigo-500, teal-500
const MAX_POINTS_WITH_DOTS = 20

// Module-level constants: Recharts gets the same references on every render
const TICK = { fill: 'currentColor', fontSize: 12 }
const MARGIN = { top: 8, right: 16, bottom: 0, left: 0 }
const TOOLTIP_STYLE = { borderRadius: '0.75rem', fontSize: 12, color: '#3f3f46' }
const LEGEND_STYLE = { fontSize: 12 }
const BAR_RADIUS: [number, number, number, number] = [4, 4, 0, 0]
const INITIAL_DIMENSION = { width: 600, height: 256 }

function tooltipValue(value: unknown): string {
  return typeof value === 'number' ? formatCell(value, false) : String(value)
}

function ResultChart({ spec }: { spec: ChartSpec }) {
  const showLegend = spec.ys.length > 1

  const axes = [
    <CartesianGrid key="grid" stroke="currentColor" strokeOpacity={0.15} strokeDasharray="3 3" vertical={false} />,
    <XAxis key="x" dataKey={spec.x} tick={TICK} stroke="currentColor" strokeOpacity={0.3} />,
    <YAxis key="y" tick={TICK} tickFormatter={formatCompact} stroke="currentColor" strokeOpacity={0.3} width={56} />,
    <Tooltip
      key="tooltip"
      formatter={tooltipValue}
      contentStyle={TOOLTIP_STYLE}
    />,
    showLegend && <Legend key="legend" wrapperStyle={LEGEND_STYLE} />,
  ]

  return (
    <div className="h-64 w-full text-zinc-500 dark:text-zinc-400">
      <ResponsiveContainer width="100%" height="100%" initialDimension={INITIAL_DIMENSION}>
        {spec.kind === 'line' ? (
          <LineChart data={spec.data} margin={MARGIN}>
            {axes}
            {spec.ys.map((y, i) => (
              <Line
                key={y}
                type="monotone"
                dataKey={y}
                stroke={COLORS[i]}
                strokeWidth={2}
                dot={spec.data.length <= MAX_POINTS_WITH_DOTS}
                connectNulls
              />
            ))}
          </LineChart>
        ) : (
          <BarChart data={spec.data} margin={MARGIN}>
            {axes}
            {spec.ys.map((y, i) => (
              <Bar key={y} dataKey={y} fill={COLORS[i]} radius={BAR_RADIUS} />
            ))}
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  )
}

// Default export: ResultView loads this with React.lazy, so Recharts stays out of the main bundle.
// Memoized: the answer streams token by token, and the chart must not re-render while it does.
export default memo(ResultChart)
