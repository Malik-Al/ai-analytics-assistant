import { beforeEach, describe, expect, it, vi } from 'vitest'
import { streamChat } from '@/api/client'
import type { ChatEvent } from '@/api/types'
import { useChatStore } from '@/store/chatStore'

vi.mock('@/api/client', () => ({ streamChat: vi.fn() }))

const mockStream = vi.mocked(streamChat)

const token = (text: string): ChatEvent => ({ event: 'token', data: { text } })
const done = (answer: string): ChatEvent => ({ event: 'done', data: { answer, sql: null } })

/** A promise that rejects like fetch does once the signal is aborted. */
function abortedBy(signal: AbortSignal | undefined): Promise<never> {
  return new Promise((_, reject) => {
    signal?.addEventListener('abort', () => reject(new DOMException('aborted', 'AbortError')))
  })
}

const lastTurn = () => useChatStore.getState().turns.at(-1)

beforeEach(() => {
  useChatStore.setState(useChatStore.getInitialState(), true)
  mockStream.mockReset()
})

describe('chatStore', () => {
  it('passes the thread id from the first answer to the next question', async () => {
    mockStream.mockImplementationOnce(async function* () {
      yield { event: 'thread', data: { thread_id: 't1' } }
      yield done('first')
    })
    mockStream.mockImplementationOnce(async function* () {
      yield done('second')
    })

    await useChatStore.getState().ask('q1')
    await useChatStore.getState().ask('q2')

    expect(mockStream).toHaveBeenNthCalledWith(1, 'q1', null, expect.any(AbortSignal))
    expect(mockStream).toHaveBeenNthCalledWith(2, 'q2', 't1', expect.any(AbortSignal))
    expect(useChatStore.getState().threadId).toBe('t1')
    expect(useChatStore.getState().turns.map((t) => t.answer)).toEqual(['first', 'second'])
  })

  it('marks the turn as failed when the stream ends without done', async () => {
    mockStream.mockImplementation(async function* () {
      yield token('half an ans')
    })

    await useChatStore.getState().ask('q')

    expect(lastTurn()).toMatchObject({ status: 'error', error: 'Connection closed', answer: 'half an ans' })
    expect(useChatStore.getState().controller).toBeNull()
  })

  it('ignores ask() while an answer is streaming', async () => {
    let release = () => {}
    const gate = new Promise<void>((resolve) => (release = resolve))
    mockStream.mockImplementation(async function* () {
      await gate
      yield done('ok')
    })

    const first = useChatStore.getState().ask('q1')
    await useChatStore.getState().ask('q2')
    release()
    await first

    expect(mockStream).toHaveBeenCalledOnce()
    expect(useChatStore.getState().turns).toHaveLength(1)
    expect(lastTurn()?.status).toBe('done')
  })

  it('stop() aborts the stream and marks the turn as stopped', async () => {
    mockStream.mockImplementation(async function* (_question, _threadId, signal) {
      yield token('Hi')
      await abortedBy(signal)
    })

    const asking = useChatStore.getState().ask('q')
    await vi.waitFor(() => expect(lastTurn()?.answer).toBe('Hi'))
    expect(useChatStore.getState().controller).not.toBeNull()

    useChatStore.getState().stop()
    await asking

    expect(lastTurn()).toMatchObject({ status: 'error', error: 'Stopped', answer: 'Hi' })
    expect(useChatStore.getState().controller).toBeNull()
  })

  it('newChat() clears the turns and the thread id, even during a stream', async () => {
    mockStream.mockImplementationOnce(async function* () {
      yield { event: 'thread', data: { thread_id: 't1' } }
      yield done('ok')
    })
    await useChatStore.getState().ask('q1')
    mockStream.mockImplementationOnce(async function* (_question, _threadId, signal) {
      yield token('Hi')
      await abortedBy(signal)
    })
    const asking = useChatStore.getState().ask('q2')
    await vi.waitFor(() => expect(lastTurn()?.answer).toBe('Hi'))

    useChatStore.getState().newChat()
    await asking

    expect(useChatStore.getState().turns).toEqual([])
    expect(useChatStore.getState().threadId).toBeNull()
    expect(useChatStore.getState().controller).toBeNull()
  })
})
