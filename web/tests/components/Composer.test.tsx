import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { Composer } from '@/components/Composer'
import { useChatStore, type ChatState } from '@/store/chatStore'

const ask = vi.fn<ChatState['ask']>(async () => {})
const stop = vi.fn<ChatState['stop']>()

beforeEach(() => {
  useChatStore.setState(useChatStore.getInitialState(), true)
  useChatStore.setState({ ask, stop })
  ask.mockClear()
  stop.mockClear()
})

describe('Composer', () => {
  it('sends the trimmed text on Enter and clears the field', async () => {
    const user = userEvent.setup()
    render(<Composer />)
    const input = screen.getByLabelText('Question')

    await user.type(input, '  What is AOV?  {Enter}')

    expect(ask).toHaveBeenCalledExactlyOnceWith('What is AOV?')
    expect(input).toHaveValue('')
  })

  it('inserts a newline on Shift+Enter instead of sending', async () => {
    const user = userEvent.setup()
    render(<Composer />)
    const input = screen.getByLabelText('Question')

    await user.type(input, 'line 1{Shift>}{Enter}{/Shift}line 2')

    expect(ask).not.toHaveBeenCalled()
    expect(input).toHaveValue('line 1\nline 2')
  })

  it('does not send whitespace-only input', async () => {
    const user = userEvent.setup()
    render(<Composer />)

    await user.type(screen.getByLabelText('Question'), '   {Enter}')

    expect(ask).not.toHaveBeenCalled()
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()
  })

  it('shows Stop instead of Send while busy', async () => {
    const user = userEvent.setup()
    useChatStore.setState({ controller: new AbortController() })
    render(<Composer />)

    expect(screen.queryByRole('button', { name: 'Send' })).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Stop' }))

    expect(stop).toHaveBeenCalledOnce()
  })
})
