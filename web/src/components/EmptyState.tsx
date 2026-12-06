import { useChatStore } from '@/store/chatStore'

const EXAMPLES = [
  'What was the total revenue in 2017?',
  'What is AOV?',
  'Top 5 states by number of orders',
  'Какая выручка за 2018 год?',
]

export function EmptyState() {
  const ask = useChatStore((s) => s.ask)

  return (
    <section className="flex flex-col items-center py-12 text-center sm:py-20">
      <h2 className="text-2xl font-semibold tracking-tight">What do you want to know?</h2>
      <p className="mt-2 max-w-md text-sm text-zinc-500 dark:text-zinc-400">
        The assistant writes SQL against the warehouse, runs it and explains the result. It can also
        answer questions about metric definitions.
      </p>
      <ul className="mt-8 grid w-full gap-3 sm:grid-cols-2">
        {EXAMPLES.map((example) => (
          <li key={example}>
            <button
              type="button"
              onClick={() => void ask(example)}
              className="h-full w-full rounded-2xl border border-zinc-200 bg-white p-4 text-left text-sm shadow-sm transition hover:border-indigo-300 hover:bg-indigo-50/50 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-500 dark:border-zinc-800 dark:bg-zinc-900 dark:hover:border-indigo-700 dark:hover:bg-indigo-950/30"
            >
              {example}
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
