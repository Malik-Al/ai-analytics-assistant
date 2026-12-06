import { ChatHeader } from '@/components/ChatHeader'
import { Composer } from '@/components/Composer'
import { EmptyState } from '@/components/EmptyState'
import { MessageList } from '@/components/MessageList'
import { useChatStore } from '@/store/chatStore'

function App() {
  const hasTurns = useChatStore((s) => s.turns.length > 0)

  return (
    <div className="flex min-h-dvh flex-col bg-zinc-50 text-zinc-900 antialiased dark:bg-zinc-950 dark:text-zinc-100">
      <ChatHeader />
      <main className="mx-auto w-full max-w-3xl flex-1 px-4">{hasTurns ? <MessageList /> : <EmptyState />}</main>
      <Composer />
    </div>
  )
}

export default App
