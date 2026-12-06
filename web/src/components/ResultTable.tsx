import type { Table } from '@/api/types'
import { isTimeColumn } from '@/lib/chart'
import { formatCell } from '@/lib/format'

export function ResultTable({ table }: { table: Table }) {
  const { columns, rows, truncated } = table
  const timeLike = columns.map((_, i) => isTimeColumn(table, i))
  // right-align columns whose values are all numbers (nulls allowed), except years and other time values
  const numeric = columns.map(
    (_, i) => !timeLike[i] && rows.some((row) => typeof row[i] === 'number') && rows.every((row) => row[i] === null || typeof row[i] === 'number'),
  )

  return (
    <div className="flex flex-col gap-1.5">
      <div className="max-h-80 overflow-auto rounded-xl border border-zinc-200 dark:border-zinc-800">
        <table className="w-full border-collapse text-sm">
          <thead className="sticky top-0 bg-zinc-50 dark:bg-zinc-950">
            <tr>
              {columns.map((column, i) => (
                <th
                  key={i}
                  scope="col"
                  className={`border-b border-zinc-200 px-3 py-2 font-medium whitespace-nowrap text-zinc-600 dark:border-zinc-800 dark:text-zinc-300 ${numeric[i] ? 'text-right' : 'text-left'}`}
                >
                  {column}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, r) => (
              <tr key={r} className="even:bg-zinc-50/60 hover:bg-indigo-50/60 dark:even:bg-zinc-800/30 dark:hover:bg-indigo-950/30">
                {row.map((cell, i) => (
                  <td
                    key={i}
                    className={`px-3 py-1.5 whitespace-nowrap ${numeric[i] ? 'text-right tabular-nums' : 'text-left'} ${cell === null ? 'text-zinc-400 dark:text-zinc-500' : ''}`}
                  >
                    {formatCell(cell, timeLike[i])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-zinc-500 dark:text-zinc-400">
        {rows.length === 1 ? '1 row' : `${rows.length} rows`}
        {truncated && ' · truncated at the server row limit'}
      </p>
    </div>
  )
}
