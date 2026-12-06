import type { Turn } from '@/store/turn'
import { Answer } from './Answer'
import { ResultView } from './ResultView'
import { SqlBlock } from './SqlBlock'
import { StepTimeline } from './StepTimeline'

export function TurnView({ turn }: { turn: Turn }) {
  return (
    <article className="flex flex-col gap-3">
      <div className="flex justify-end">
        <p className="max-w-[85%] rounded-2xl rounded-br-md bg-indigo-600 px-4 py-2 text-sm whitespace-pre-wrap text-white shadow-sm">
          {turn.question}
        </p>
      </div>

      <div className="flex flex-col gap-3 rounded-2xl border border-zinc-200 bg-white p-4 shadow-sm dark:border-zinc-800 dark:bg-zinc-900">
        <StepTimeline steps={turn.steps} streaming={turn.status === 'streaming'} />
        {turn.sql && <SqlBlock sql={turn.sql} />}
        {turn.table && <ResultView table={turn.table} />}
        <Answer answer={turn.answer} status={turn.status} />
        {turn.error === 'Stopped' && (
          <p role="status" className="text-sm text-zinc-500 italic dark:text-zinc-400">
            Stopped
          </p>
        )}
        {turn.error && turn.error !== 'Stopped' && (
          <p
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700 dark:border-red-900 dark:bg-red-950/40 dark:text-red-300"
          >
            {turn.error}
          </p>
        )}
      </div>
    </article>
  )
}
