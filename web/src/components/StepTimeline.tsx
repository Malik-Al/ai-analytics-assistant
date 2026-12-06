import { stepLabel } from '@/lib/steps'

type Props = { steps: string[]; streaming: boolean }

const chip = 'rounded-full px-2.5 py-0.5 text-xs font-medium'

export function StepTimeline({ steps, streaming }: Props) {
  if (steps.length === 0 && !streaming) return null

  return (
    <ol aria-label="Steps" className="flex flex-wrap gap-1.5">
      {steps.map((node, i) => (
        // a node can repeat (SQL retry), so the index is part of the key
        <li key={`${i}-${node}`} className={`${chip} bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300`}>
          {stepLabel(node)}
        </li>
      ))}
      {streaming && (
        <li className={`${chip} animate-pulse bg-indigo-50 text-indigo-700 dark:bg-indigo-950/50 dark:text-indigo-300`}>
          Working…
        </li>
      )}
    </ol>
  )
}
