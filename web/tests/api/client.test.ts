import { afterEach, describe, expect, it, vi } from 'vitest'
import { streamChat } from '@/api/client'
import type { ChatEvent } from '@/api/types'

const encoder = new TextEncoder()

/** A fetch stub that answers with a body streamed in exactly these byte chunks. */
function stubFetch(chunks: Uint8Array[], status = 200) {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(chunk)
      controller.close()
    },
  })
  const fetchMock = vi.fn<typeof fetch>(async () => new Response(body, { status }))
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

async function collect(stream: AsyncGenerator<ChatEvent>): Promise<ChatEvent[]> {
  const events: ChatEvent[] = []
  for await (const e of stream) events.push(e)
  return events
}

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('streamChat', () => {
  it('posts the question and thread id as JSON', async () => {
    const fetchMock = stubFetch([])

    await collect(streamChat('What is AOV?', 't1'))

    expect(fetchMock).toHaveBeenCalledOnce()
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('/api/chat/stream')
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({ question: 'What is AOV?', thread_id: 't1' })
  })

  it('yields every event when a chunk ends in the middle of an SSE block', async () => {
    const text =
      'event: thread\ndata: {"thread_id": "t1"}\n\n' +
      'event: step\ndata: {"node": "route"}\n\n' +
      'event: done\ndata: {"answer": "ok", "sql": null}\n\n'
    const cut = text.indexOf('"node"') // inside the second block
    stubFetch([encoder.encode(text.slice(0, cut)), encoder.encode(text.slice(cut))])

    expect(await collect(streamChat('q', null))).toEqual([
      { event: 'thread', data: { thread_id: 't1' } },
      { event: 'step', data: { node: 'route' } },
      { event: 'done', data: { answer: 'ok', sql: null } },
    ])
  })

  it('decodes a Cyrillic word whose bytes are split between chunks', async () => {
    const bytes = encoder.encode('event: token\ndata: {"text": "Выручка"}\n\n')
    const prefix = encoder.encode('event: token\ndata: {"text": "').length
    const cut = prefix + 1 // after the first byte of the two-byte "В"
    stubFetch([bytes.slice(0, cut), bytes.slice(cut)])

    expect(await collect(streamChat('q', null))).toEqual([
      { event: 'token', data: { text: 'Выручка' } },
    ])
  })

  it('throws on a non-ok response', async () => {
    stubFetch([encoder.encode('Internal Server Error')], 500)

    await expect(collect(streamChat('q', null))).rejects.toThrow('HTTP 500')
  })
})
