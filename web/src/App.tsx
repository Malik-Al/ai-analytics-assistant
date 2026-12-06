import { useState, type FormEvent } from 'react'
import type { Turn } from './chat'
import { useChat } from './useChat'
import './App.css'

const EXAMPLES = ['What was the total revenue in 2017?', 'What is AOV?', 'Какая выручка за 2018 год?']

function App() {
  const { turns, busy, ask, newChat } = useChat()
  const [question, setQuestion] = useState('')

  function submit(e: FormEvent) {
    e.preventDefault() // a form submit would reload the page
    const text = question.trim()
    if (!text || busy) return
    setQuestion('')
    void ask(text) // not awaited: the UI updates from the streamed state
  }

  return (
    <div className="app">
      <header>
        <h1>Olist Analytics Assistant</h1>
        <button type="button" onClick={newChat} disabled={busy || turns.length === 0}>
          New chat
        </button>
      </header>

      <main>
        {turns.length === 0 && (
          <div className="examples">
            {EXAMPLES.map((example) => (
              <button key={example} type="button" onClick={() => setQuestion(example)}>
                {example}
              </button>
            ))}
          </div>
        )}
        {turns.map((turn, i) => (
          <TurnView key={i} turn={turn} />
        ))}
      </main>

      <form onSubmit={submit}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about the Olist data…"
          maxLength={2000}
        />
        <button type="submit" disabled={busy || !question.trim()}>
          Ask
        </button>
      </form>
    </div>
  )
}

function TurnView({ turn }: { turn: Turn }) {
  return (
    <section className="turn">
      <p className="question">{turn.question}</p>
      {turn.steps.length > 0 && <p className="steps">{turn.steps.join(' → ')}</p>}
      {turn.sql && (
        <details>
          <summary>SQL</summary>
          <pre>{turn.sql}</pre>
        </details>
      )}
      {turn.answer && <p className="answer">{turn.answer}</p>}
      {turn.status === 'streaming' && !turn.answer && <p className="pending">Thinking…</p>}
      {turn.error && <p className="error">{turn.error}</p>}
    </section>
  )
}

export default App
