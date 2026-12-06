import { useEffect, useRef } from 'react'
import { useChatStore } from '@/store/chatStore'
import { TurnView } from './TurnView'

export function MessageList() {
  const turns = useChatStore((s) => s.turns)
  const endRef = useRef<HTMLDivElement>(null)

  // turns is a new array on every streamed event, so this follows the answer as it grows
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [turns])

  return (
    <div className="flex flex-col gap-8 py-6">
      {turns.map((turn, i) => (
        <TurnView key={i} turn={turn} />
      ))}
      <div ref={endRef} />
    </div>
  )
}
