import { create } from 'zustand'
import { streamChat } from '@/api/client'
import { applyEvent, newTurn, type Turn } from './turn'

export type ChatState = {
  turns: Turn[]
  threadId: string | null // server-side conversation id, sent with every follow-up question
  controller: AbortController | null // not null while an answer is streaming
  ask: (question: string) => Promise<void>
  stop: () => void
  newChat: () => void
}

export const selectBusy = (s: ChatState) => s.controller !== null

export const useChatStore = create<ChatState>()((set, get) => {
  // replace the last turn with a changed copy; no turns -> nothing to do (newChat may run mid-stream)
  function updateLast(change: (turn: Turn) => Turn) {
    set((s) => {
      const last = s.turns.at(-1)
      if (!last) return {}
      return { turns: [...s.turns.slice(0, -1), change(last)] }
    })
  }

  return {
    turns: [],
    threadId: null,
    controller: null,

    async ask(question) {
      if (selectBusy(get())) return
      const controller = new AbortController()
      set((s) => ({ controller, turns: [...s.turns, newTurn(question)] }))
      try {
        for await (const e of streamChat(question, get().threadId, controller.signal)) {
          if (e.event === 'thread') set({ threadId: e.data.thread_id })
          else updateLast((turn) => applyEvent(turn, e))
        }
        // the stream ended without done/error: the connection was cut
        updateLast((turn) =>
          turn.status === 'streaming' ? { ...turn, status: 'error', error: 'Connection closed' } : turn,
        )
      } catch (err) {
        const error = controller.signal.aborted ? 'Stopped' : String(err)
        updateLast((turn) => ({ ...turn, status: 'error', error }))
      } finally {
        set({ controller: null })
      }
    },

    stop() {
      get().controller?.abort()
    },

    newChat() {
      get().controller?.abort()
      set({ turns: [], threadId: null })
    },
  }
})
