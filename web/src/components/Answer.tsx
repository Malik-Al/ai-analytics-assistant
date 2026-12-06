import Markdown from 'react-markdown'
import type { Turn } from '@/store/turn'

type Props = { answer: string; status: Turn['status'] }

// blinking caret after the last block of the markdown while tokens are still arriving
const caret =
  "[&>*:last-child]:after:ml-0.5 [&>*:last-child]:after:animate-pulse [&>*:last-child]:after:text-indigo-500 [&>*:last-child]:after:content-['▍']"

export function Answer({ answer, status }: Props) {
  const streaming = status === 'streaming'

  if (!answer) {
    return streaming ? <p className="animate-pulse text-sm text-zinc-500 dark:text-zinc-400">Thinking…</p> : null
  }

  return (
    <div
      aria-live="polite"
      aria-busy={streaming}
      className={`prose prose-sm max-w-none dark:prose-invert ${streaming ? caret : ''}`}
    >
      <Markdown>{answer}</Markdown>
    </div>
  )
}
