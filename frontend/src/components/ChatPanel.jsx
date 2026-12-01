import { useEffect, useState } from 'react'

function ScoreBars({ sources }) {
  const [shown, setShown] = useState(false)
  useEffect(() => {
    setShown(false)
    const t = requestAnimationFrame(() => requestAnimationFrame(() => setShown(true)))
    return () => cancelAnimationFrame(t)
  }, [sources])
  if (!sources || sources.length === 0) return null
  return (
    <div className="mt-3 space-y-1.5">
      {sources.map((s) => (
        <div key={s.number} className="flex items-center gap-2">
          <span className="text-xs text-gray-500 tabular-nums w-16 shrink-0">
            {s.number} · {s.score.toFixed(3)}
          </span>
          <div className="flex-1 h-2 bg-gray-100 rounded-full overflow-hidden">
            <div
              className="score-bar h-full bg-primary rounded-full"
              style={{ width: shown ? `${Math.max(2, s.score * 100)}%` : '0%' }}
            />
          </div>
        </div>
      ))}
    </div>
  )
}

function AnswerText({ answer, sources, onCite }) {
  const parts = answer.split(/(\[\d+\])/g)
  return (
    <p className="text-[15px] leading-relaxed text-gray-800 whitespace-pre-wrap">
      {parts.map((part, i) => {
        const match = part.match(/\[(\d+)\]/)
        if (match) {
          const n = parseInt(match[1], 10)
          return (
            <button
              key={i}
              onClick={() => onCite(n)}
              className="inline-flex items-center justify-center min-w-5 h-5 px-1 mx-0.5 rounded-md bg-blue-100 text-primary text-xs font-semibold align-middle hover:bg-blue-200"
            >
              {n}
            </button>
          )
        }
        return <span key={i}>{part}</span>
      })}
    </p>
  )
}

export default function ChatPanel({
  onAsk,
  asking,
  result,
  hasDocs,
  liveAnswer,
  liveSources,
  settings,
  onSettingsChange,
}) {
  const [question, setQuestion] = useState('')
  const [selected, setSelected] = useState(null)

  const answer = asking ? liveAnswer : result ? result.answer : ''
  const sources = asking ? liveSources : result ? result.sources : []
  const selectedSource = selected != null ? sources.find((s) => s.number === selected) : null

  function submit() {
    const q = question.trim()
    if (!q || asking) return
    setSelected(null)
    onAsk(q)
  }

  return (
    <div className="bg-white border border-gray-200 rounded-xl shadow-sm p-4">
      <div className="flex gap-2">
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') submit()
          }}
          placeholder="Ask about your documents"
          disabled={!hasDocs}
          className="flex-1 min-w-0 border border-gray-300 rounded-lg px-3 py-2 text-sm outline-none focus:border-primary focus:ring-1 focus:ring-primary disabled:bg-gray-50"
        />
        <button
          onClick={submit}
          disabled={asking || !hasDocs || !question.trim()}
          className="bg-primary text-white text-sm font-medium rounded-lg px-4 py-2 disabled:opacity-40 shrink-0"
        >
          Ask
        </button>
      </div>

      <div className="flex gap-3 mt-2">
        <label className="flex items-center gap-1.5 text-xs text-gray-500">
          Chunk
          <select
            value={settings.chunkSize}
            onChange={(e) => onSettingsChange({ ...settings, chunkSize: parseInt(e.target.value, 10) })}
            className="border border-gray-300 rounded-md px-1.5 py-1 text-xs bg-white outline-none"
          >
            <option value={500}>500</option>
            <option value={1000}>1000</option>
            <option value={2000}>2000</option>
          </select>
        </label>
        <label className="flex items-center gap-1.5 text-xs text-gray-500">
          Top-k
          <select
            value={settings.topK}
            onChange={(e) => onSettingsChange({ ...settings, topK: parseInt(e.target.value, 10) })}
            className="border border-gray-300 rounded-md px-1.5 py-1 text-xs bg-white outline-none"
          >
            <option value={1}>1</option>
            <option value={3}>3</option>
            <option value={5}>5</option>
          </select>
        </label>
      </div>

      {(answer || asking) && (
        <div className="mt-4 pt-4 border-t border-gray-100">
          <AnswerText answer={answer} sources={sources} onCite={setSelected} />
          {asking && <span className="caret-blink inline-block w-2 h-4 bg-primary align-middle ml-0.5" />}
          <ScoreBars sources={sources} />
          {selectedSource && (
            <div className="mt-3 bg-gray-50 border border-gray-200 rounded-lg p-3 anim-fade-up">
              <div className="text-xs text-gray-500 tabular-nums">
                {selectedSource.doc_name} · chunk {selectedSource.chunk_index} · {selectedSource.score.toFixed(3)}
              </div>
              <p className="text-sm text-gray-700 mt-1 leading-relaxed">{selectedSource.text}</p>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
