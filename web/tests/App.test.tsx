import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeAll, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '@/App'
import { streamChat } from '@/api/client'
import { useChatStore } from '@/store/chatStore'

vi.mock('@/api/client', () => ({ streamChat: vi.fn() }))

beforeAll(() => {
  // jsdom has no layout, so it does not implement scrolling
  Element.prototype.scrollIntoView = vi.fn()
})

beforeEach(() => {
  useChatStore.setState(useChatStore.getInitialState(), true)
  vi.mocked(streamChat).mockImplementation(async function* () {
    yield { event: 'thread', data: { thread_id: 't1' } }
    yield { event: 'step', data: { node: 'route' } }
    yield { event: 'token', data: { text: 'AOV is the ' } }
    yield { event: 'token', data: { text: 'average order value.' } }
    yield { event: 'done', data: { answer: 'AOV is the average order value.', sql: null } }
  })
})

describe('App', () => {
  it('asks an example question and shows the streamed answer; New chat starts over', async () => {
    const user = userEvent.setup()
    render(<App />)
    const newChat = screen.getByRole('button', { name: 'New chat' })
    expect(newChat).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'What is AOV?' }))

    expect(await screen.findByText('AOV is the average order value.')).toBeInTheDocument()
    expect(screen.getByText('What is AOV?')).toBeInTheDocument()
    expect(screen.getByText('Choosing a route')).toBeInTheDocument()
    expect(streamChat).toHaveBeenCalledWith('What is AOV?', null, expect.any(AbortSignal))
    await waitFor(() => expect(newChat).toBeEnabled())

    await user.click(newChat)

    expect(screen.getByRole('button', { name: 'What was the total revenue in 2017?' })).toBeInTheDocument()
    expect(screen.queryByText('AOV is the average order value.')).not.toBeInTheDocument()
  })
})
