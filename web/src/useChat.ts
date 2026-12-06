import { useState } from 'react'
import { streamChat } from './api/stream'
import { applyEvent, newTurn, type Turn } from './chat'

/** Conversation state: the turns, the server thread id, and ask() that streams one answer. */
export function useChat() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [threadId, setThreadId] = useState<string | null>(null)
  const busy = turns.at(-1)?.status === 'streaming'

  // React state is immutable: replace the last turn with a changed copy
  function updateLast(change: (turn: Turn) => Turn) {
    setTurns((all) => [...all.slice(0, -1), change(all[all.length - 1])])
  }

  async function ask(question: string) {
    setTurns((all) => [...all, newTurn(question)])
    try {
      for await (const e of streamChat(question, threadId)) {
        if (e.event === 'thread') setThreadId(e.data.thread_id)
        else updateLast((turn) => applyEvent(turn, e))
      }
      // the stream ended without done/error: the connection was cut
      updateLast((turn) =>
        turn.status === 'streaming' ? { ...turn, status: 'error', error: 'Connection closed' } : turn,
      )
    } catch (err) {
      updateLast((turn) => ({ ...turn, status: 'error', error: String(err) }))
    }
  }

  function newChat() {
    setTurns([])
    setThreadId(null)
  }

  return { turns, busy, ask, newChat }
}
