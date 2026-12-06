import type { ChatEvent, Table } from './api/types'

// One question and everything the assistant streamed back for it
export type Turn = {
  question: string
  steps: string[] // graph nodes that have finished, in order
  sql: string | null
  table: Table | null
  answer: string
  status: 'streaming' | 'done' | 'error'
  error: string | null
}

export function newTurn(question: string): Turn {
  return { question, steps: [], sql: null, table: null, answer: '', status: 'streaming', error: null }
}

/** Pure reducer: the turn after one SSE event (no React here, so it is easy to test). */
export function applyEvent(turn: Turn, e: ChatEvent): Turn {
  switch (e.event) {
    case 'step':
      return { ...turn, steps: [...turn.steps, e.data.node] }
    case 'sql':
      return { ...turn, sql: e.data.sql } // a retry sends a new sql: keep the last one
    case 'result':
      return { ...turn, table: e.data }
    case 'token':
      return { ...turn, answer: turn.answer + e.data.text }
    case 'done':
      return { ...turn, answer: e.data.answer, status: 'done' }
    case 'error':
      return { ...turn, status: 'error', error: e.data.message }
    case 'thread':
      return turn // the thread id belongs to the conversation, not to one turn
  }
}
