import { selectBusy, useChatStore } from '@/store/chatStore'

export function ChatHeader() {
  const busy = useChatStore(selectBusy)
  const hasTurns = useChatStore((s) => s.turns.length > 0)
  const newChat = useChatStore((s) => s.newChat)

  return (
    <header className="sticky top-0 z-10 border-b border-zinc-200 bg-white/80 backdrop-blur dark:border-zinc-800 dark:bg-zinc-950/80">
      <div className="mx-auto flex max-w-3xl items-center justify-between gap-4 px-4 py-3">
        <div className="min-w-0">
          <h1 className="truncate text-base font-semibold tracking-tight">Olist Analytics Assistant</h1>
          <p className="truncate text-sm text-zinc-500 dark:text-zinc-400">
            Ask questions about the Olist e-commerce data warehouse
          </p>
        </div>
        <button
          type="button"
          onClick={newChat}
          disabled={busy || !hasTurns}
          className="shrink-0 rounded-xl border border-zinc-300 px-3 py-1.5 text-sm font-medium transition hover:bg-zinc-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-500 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:bg-transparent dark:border-zinc-700 dark:hover:bg-zinc-800"
        >
          New chat
        </button>
      </div>
    </header>
  )
}
