import { describe, expect, it } from 'vitest'
import type { ChatEvent } from '@/api/types'
import { applyEvent, newTurn } from '@/store/turn'

function run(events: ChatEvent[]) {
  return events.reduce(applyEvent, newTurn('Revenue in 2017?'))
}

describe('applyEvent', () => {
  it('builds a data turn from the stream', () => {
    const table = { columns: ['revenue'], rows: [[6155806.98]], truncated: false }

    const turn = run([
      { event: 'step', data: { node: 'route' } },
      { event: 'sql', data: { sql: 'SELECT bad' } },
      { event: 'sql', data: { sql: 'SELECT 1' } },
      { event: 'result', data: table },
      { event: 'token', data: { text: 'R$ ' } },
      { event: 'token', data: { text: '6,155,806.98' } },
    ])

    expect(turn.steps).toEqual(['route'])
    expect(turn.sql).toBe('SELECT 1')
    expect(turn.table).toEqual(table)
    expect(turn.answer).toBe('R$ 6,155,806.98')
    expect(turn.status).toBe('streaming')
  })

  it('takes the final answer from done', () => {
    const turn = run([
      { event: 'token', data: { text: 'R$' } },
      { event: 'done', data: { answer: 'R$ 6,155,806.98', sql: null } },
    ])

    expect(turn.answer).toBe('R$ 6,155,806.98')
    expect(turn.status).toBe('done')
  })

  it('marks the turn as failed on error', () => {
    const turn = run([{ event: 'error', data: { message: 'The assistant failed to answer.' } }])

    expect(turn.status).toBe('error')
    expect(turn.error).toBe('The assistant failed to answer.')
  })
})
