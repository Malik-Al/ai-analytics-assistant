import { lazy, memo, Suspense, useId, useMemo, useState } from 'react'
import type { Table } from '@/api/types'
import { chartSpec } from '@/lib/chart'
import { ResultTable } from './ResultTable'

// Recharts is large: load it only when a chart is actually shown
const ResultChart = lazy(() => import('./ResultChart'))

type Tab = 'chart' | 'table'
const TABS: { id: Tab; label: string }[] = [
  { id: 'chart', label: 'Chart' },
  { id: 'table', label: 'Table' },
]

function ResultViewImpl({ table }: { table: Table }) {
  const [tab, setTab] = useState<Tab>('chart')
  const id = useId()
  const spec = useMemo(() => chartSpec(table), [table])

  if (!spec) return <ResultTable table={table} />

  return (
    <section className="flex flex-col gap-2">
      <div role="tablist" aria-label="Result view" className="flex gap-1 self-start rounded-xl bg-zinc-100 p-1 dark:bg-zinc-800">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            id={`${id}-${t.id}-tab`}
            aria-selected={tab === t.id}
            aria-controls={`${id}-${t.id}-panel`}
            onClick={() => setTab(t.id)}
            className={`rounded-lg px-3 py-1 text-xs font-medium focus-visible:outline-2 focus-visible:outline-indigo-500 ${
              tab === t.id
                ? 'bg-white text-zinc-900 shadow-sm dark:bg-zinc-900 dark:text-zinc-100'
                : 'text-zinc-500 hover:text-zinc-800 dark:text-zinc-400 dark:hover:text-zinc-200'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`${id}-${tab}-panel`} aria-labelledby={`${id}-${tab}-tab`}>
        {tab === 'chart' ? (
          <Suspense fallback={<p className="flex h-64 items-center justify-center text-sm text-zinc-500 dark:text-zinc-400">Loading chart…</p>}>
            <ResultChart spec={spec} />
          </Suspense>
        ) : (
          <ResultTable table={table} />
        )}
      </div>
    </section>
  )
}

// Memoized: turn.table keeps its reference while the answer streams, so the chart is not re-rendered per token
export const ResultView = memo(ResultViewImpl)
