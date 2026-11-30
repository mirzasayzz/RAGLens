import { useState } from 'react'

function renderAnswer(answer, sources) {
  // Turn [1], [2] in the answer into links that scroll to the chunk.
  const parts = answer.split(/(\[\d+\])/g)
  return parts.map((part, i) => {
    const match = part.match(/\[(\d+)\]/)
    if (match) {
      const n = parseInt(match[1], 10)
      const src = sources[n - 1]
      if (!src) return part
      return (
        <a
          key={i}
          href={`#chunk-${src.chunk_id}`}
          onClick={(e) => {
            e.preventDefault()
            document.getElementById(`chunk-${src.chunk_id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
          }}
          className="text-primary font-semibold"
        >
          [{n}]
        </a>
      )
    }
    return <span key={i}>{part}</span>
  })
}

function SourceList({ sources }) {
  if (!sources || sources.length === 0) return null
  return (
    <div className="mt-4">
      <div className="font-semibold">Chunks used for this answer</div>
      <ul className="space-y-2 mt-2">
        {sources.map((src) => (
          <li key={src.chunk_id} id={`source-${src.chunk_id}`} className="anim-fly border border-gray-200 rounded-lg p-3 bg-gray-50 text-sm">
            <div className="flex justify-between items-center">
              <span className="font-medium">
                [{src.number}] {src.doc_name}, chunk {src.chunk_index + 1}
              </span>
              <span className="text-xs text-gray-500 tabular-nums">score {src.score}</span>
            </div>
            <div className="h-2 bg-gray-200 rounded mt-2 overflow-hidden">
              <div
                className="score-bar h-2 bg-primary rounded"
                style={{ width: `${Math.min(100, Math.max(2, src.score * 100))}%` }}
              />
            </div>
            <p className="text-gray-600 mt-2">{src.text.slice(0, 300)}{src.text.length > 300 ? '...' : ''}</p>
            <button
              className="text-primary text-xs mt-1"
              onClick={() =>
                document.getElementById(`chunk-${src.chunk_id}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
              }
            >
              See full chunk
            </button>
          </li>
        ))}
      </ul>
    </div>
  )
}

export default function ChatPanel({ onAsk, asking, result, hasDocs, liveAnswer, liveSources, stageLabel }) {
  const [question, setQuestion] = useState('')
  const shownAnswer = asking ? liveAnswer : result ? result.answer : ''
  const shownSources = result && result.sources.length > 0 ? result.sources : liveSources

  function submit(e) {
    e.preventDefault()
    if (!question.trim()) return
    onAsk(question)
  }

  return (
    <div className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm">
      <h2 className="text-lg font-semibold">Ask a question</h2>
      <p className="text-sm text-gray-500 mb-3">
        The answer comes only from your uploaded documents, not from the model memory.
      </p>
      <form onSubmit={submit} className="flex gap-2">
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Example: Why do we split text into chunks?"
          className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary"
        />
        <button
          type="submit"
          disabled={asking || !hasDocs}
          className="bg-primary text-white rounded-lg px-4 py-2 text-sm disabled:opacity-50 shadow-sm"
        >
          {asking ? stageLabel || 'Working...' : 'Ask'}
        </button>
      </form>
      {!hasDocs && (
        <p className="text-sm text-gray-500 mt-2">Upload a document first, then ask a question.</p>
      )}

      {(shownAnswer || (shownSources && shownSources.length > 0)) && (
        <div className="mt-4">
          <div className="font-semibold">Answer</div>
          <p className="text-sm text-gray-700 mt-1 whitespace-pre-wrap">
            {renderAnswer(shownAnswer, shownSources || [])}
            {asking && <span className="caret-blink text-primary font-bold">|</span>}
          </p>
          <SourceList sources={shownSources} />
          {result && <p className="text-xs text-gray-500 mt-3">Answered in {result.total_ms} ms.</p>}
        </div>
      )}
    </div>
  )
}
