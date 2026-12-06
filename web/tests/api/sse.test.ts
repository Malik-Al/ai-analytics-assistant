import { describe, expect, it } from 'vitest'
import { parseSseBlocks } from '@/api/sse'

describe('parseSseBlocks', () => {
  it('parses complete blocks and keeps the unfinished rest', () => {
    const buffer =
      'event: thread\ndata: {"thread_id": "t1"}\n\n' +
      'event: token\ndata: {"text": "R$ "}\n\n' +
      'event: tok' // cut by the network in the middle of a block

    const { events, rest } = parseSseBlocks(buffer)

    expect(events).toEqual([
      { event: 'thread', data: { thread_id: 't1' } },
      { event: 'token', data: { text: 'R$ ' } },
    ])
    expect(rest).toBe('event: tok')
  })

  it('reads the rest once the next chunk completes it', () => {
    const first = parseSseBlocks('event: step\ndata: {"no')
    const second = parseSseBlocks(first.rest + 'de": "route"}\n\n')

    expect(first.events).toEqual([])
    expect(second.events).toEqual([{ event: 'step', data: { node: 'route' } }])
    expect(second.rest).toBe('')
  })

  it('accepts CRLF line endings and skips keep-alive comments', () => {
    const buffer = ': ping\r\n\r\nevent: done\r\ndata: {"answer": "ok", "sql": null}\r\n\r\n'

    expect(parseSseBlocks(buffer).events).toEqual([
      { event: 'done', data: { answer: 'ok', sql: null } },
    ])
  })
})
