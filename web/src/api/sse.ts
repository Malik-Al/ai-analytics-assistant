import type { ChatEvent } from './types'

/** Split a text buffer into complete SSE blocks; the last, maybe unfinished piece is `rest`. */
export function parseSseBlocks(buffer: string): { events: ChatEvent[]; rest: string } {
  const blocks = buffer.replaceAll('\r\n', '\n').split('\n\n')
  const rest = blocks.pop() ?? '' // a network chunk can end in the middle of a block
  const events: ChatEvent[] = []
  for (const block of blocks) {
    let event = ''
    const data: string[] = []
    for (const line of block.split('\n')) {
      if (line.startsWith('event: ')) event = line.slice('event: '.length)
      else if (line.startsWith('data: ')) data.push(line.slice('data: '.length))
      // other lines (": ping" keep-alive comments, id:, retry:) are ignored
    }
    if (event && data.length > 0) {
      events.push({ event, data: JSON.parse(data.join('\n')) } as ChatEvent)
    }
  }
  return { events, rest }
}
