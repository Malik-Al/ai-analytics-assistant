import { useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { selectBusy, useChatStore } from '@/store/chatStore'

export function Composer() {
  const busy = useChatStore(selectBusy)
  const ask = useChatStore((s) => s.ask)
  const stop = useChatStore((s) => s.stop)
  const [text, setText] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  // grow with the content; max-h-40 caps it at 6 rows, then it scrolls
  useLayoutEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${el.scrollHeight}px`
  }, [text])

  function send() {
    const question = text.trim()
    if (!question || busy) return
    setText('')
    void ask(question) // not awaited: the UI updates from the streamed store state
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault() // a form submit would reload the page
    send()
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    // Enter sends, Shift+Enter is a newline; ignore Enter that confirms an IME composition
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      send()
    }
  }

  const button =
    'shrink-0 rounded-xl px-4 py-2 text-sm font-medium transition focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-500'

  return (
    <div className="sticky bottom-0 border-t border-zinc-200 bg-white/80 backdrop-blur dark:border-zinc-800 dark:bg-zinc-950/80">
      <form onSubmit={onSubmit} className="mx-auto flex max-w-3xl items-end gap-2 px-4 py-3">
        <label htmlFor="question" className="sr-only">
          Question
        </label>
        <div className="flex-1 rounded-2xl border border-zinc-300 bg-white px-3 shadow-sm focus-within:border-indigo-500 focus-within:ring-2 focus-within:ring-indigo-500/30 dark:border-zinc-700 dark:bg-zinc-900">
          <textarea
            id="question"
            ref={textareaRef}
            rows={1}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Ask about the Olist data…"
            maxLength={2000}
            className="block max-h-40 w-full resize-none border-0 bg-transparent py-2 text-sm leading-6 outline-none placeholder:text-zinc-400 dark:placeholder:text-zinc-500"
          />
        </div>
        {busy ? (
          <button
            type="button"
            onClick={stop}
            className={`${button} border border-zinc-300 hover:bg-zinc-100 dark:border-zinc-700 dark:hover:bg-zinc-800`}
          >
            Stop
          </button>
        ) : (
          <button
            type="submit"
            disabled={!text.trim()}
            className={`${button} bg-indigo-600 text-white hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:bg-indigo-600`}
          >
            Send
          </button>
        )}
      </form>
    </div>
  )
}
