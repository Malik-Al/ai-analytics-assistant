// Contract with the backend: backend/src/olist_api/events.py and schemas.py

export type Cell = string | number | boolean | null

export type Table = {
  columns: string[]
  rows: Cell[][]
  truncated: boolean
}

// One SSE event of POST /api/chat/stream: `event` is the SSE event name, `data` its JSON
export type ChatEvent =
  | { event: 'thread'; data: { thread_id: string } }
  | { event: 'step'; data: { node: string } }
  | { event: 'sql'; data: { sql: string } }
  | { event: 'result'; data: Table }
  | { event: 'token'; data: { text: string } }
  | { event: 'done'; data: { answer: string; sql: string | null } }
  | { event: 'error'; data: { message: string } }
