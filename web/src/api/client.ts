import { parseSseBlocks } from './sse'
import type { ChatEvent } from './types'

/** POST a question and yield the SSE events as they arrive (EventSource can only do GET). */
export async function* streamChat(
  question: string,
  threadId: string | null,
  signal?: AbortSignal,
): AsyncGenerator<ChatEvent> {
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ question, thread_id: threadId }),
    signal,
  })
  if (!response.ok || !response.body) {
    throw new Error(`HTTP ${response.status}`)
  }
  // bytes -> text; the decoder keeps multi-byte characters (Cyrillic) that are split between chunks
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += value
    const { events, rest } = parseSseBlocks(buffer)
    buffer = rest
    yield* events
  }
}
