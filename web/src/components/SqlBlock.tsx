import { useEffect, useState } from 'react'

export function SqlBlock({ sql }: { sql: string }) {
  const [copied, setCopied] = useState(false)

  useEffect(() => {
    if (!copied) return
    const timer = setTimeout(() => setCopied(false), 2000)
    return () => clearTimeout(timer)
  }, [copied])

  function copy() {
    navigator.clipboard.writeText(sql).then(
      () => setCopied(true),
      () => undefined, // clipboard blocked (no permission / not a secure context): nothing to show
    )
  }

  return (
    <details className="group rounded-xl border border-zinc-200 dark:border-zinc-800">
      <summary className="cursor-pointer rounded-xl px-3 py-2 text-sm font-medium text-zinc-600 select-none hover:bg-zinc-50 focus-visible:outline-2 focus-visible:outline-indigo-500 dark:text-zinc-300 dark:hover:bg-zinc-800/50">
        SQL
      </summary>
      <div className="relative border-t border-zinc-200 dark:border-zinc-800">
        <button
          type="button"
          onClick={copy}
          className="absolute top-2 right-2 rounded-lg border border-zinc-300 bg-white px-2 py-0.5 text-xs font-medium hover:bg-zinc-100 focus-visible:outline-2 focus-visible:outline-indigo-500 dark:border-zinc-700 dark:bg-zinc-900 dark:hover:bg-zinc-800"
        >
          {copied ? 'Copied' : 'Copy'}
        </button>
        <pre className="overflow-x-auto bg-zinc-50 p-3 pr-20 font-mono text-xs leading-relaxed dark:bg-zinc-950">
          <code>{sql}</code>
        </pre>
      </div>
    </details>
  )
}
