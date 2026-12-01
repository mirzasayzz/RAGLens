import { useEffect, useState } from 'react'
import { STAGES } from './PipelineDiagram.jsx'

const STAGE_KEYS = STAGES.map((s) => s.key)

function tokenLabel(job, stageKey, chunks) {
  if (!job) return ''
  if (stageKey === 'upload') return 'Document'
  if (stageKey === 'extract') return 'Text'
  if (stageKey === 'chunk') return chunks.length > 0 ? `Chunk ${chunks.length}` : 'Chunks'
  if (stageKey === 'embed') return 'Vectors'
  if (stageKey === 'store') return 'Stored'
  if (stageKey === 'ask') return 'Question'
  if (stageKey === 'retrieve') return 'Top chunks'
  if (stageKey === 'generate') return 'Answer'
  return ''
}

function RankedRow({ row, picked, jobId }) {
  const [mounted, setMounted] = useState(false)
  useEffect(() => {
    const t = setTimeout(() => setMounted(true), 40)
    return () => clearTimeout(t)
  }, [jobId])
  const pct = Math.min(100, Math.max(1.5, row.score * 100))
  return (
    <li
      className={`anim-fly border rounded-lg p-2 text-sm ${
        picked ? 'border-primary bg-blue-50' : 'border-gray-200 bg-gray-50'
      }`}
    >
      <div className="flex justify-between items-center gap-2">
        <span className="font-medium truncate">
          {picked ? 'Picked ' : ''}Chunk {row.chunk_index + 1} · {row.doc_name}
        </span>
        <span className="text-xs font-semibold tabular-nums shrink-0">{row.score.toFixed(3)}</span>
      </div>
      <div className="h-2 bg-gray-200 rounded mt-2 overflow-hidden">
        <div
          className={`score-bar h-2 rounded ${picked ? 'bg-primary' : 'bg-gray-400'}`}
          style={{ width: mounted ? `${pct}%` : '0%' }}
        />
      </div>
    </li>
  )
}

export default function FlowView({ job, topK, savedChunks = [], savedVectors = [] }) {
  const events = job ? job.events : []
  const seenChunks = new Map()
  const seenVectors = new Map()
  for (const e of events) {
    if (e.data && e.data.chunk && !seenChunks.has(e.data.chunk.chunk_id)) {
      seenChunks.set(e.data.chunk.chunk_id, e.data.chunk)
    }
    if (e.data && e.data.vector && !seenVectors.has(e.data.vector.chunk_id)) {
      seenVectors.set(e.data.vector.chunk_id, e.data.vector)
    }
  }
  // Chunks and vectors from documents already on the server (loaded
  // on page reload) plus the ones from the live job, by chunk id.
  const chunkMap = new Map()
  for (const c of savedChunks) chunkMap.set(c.chunk_id, c)
  for (const c of seenChunks.values()) chunkMap.set(c.chunk_id, c)
  const vectorMap = new Map()
  for (const v of savedVectors) vectorMap.set(v.chunk_id, v)
  for (const v of seenVectors.values()) vectorMap.set(v.chunk_id, v)
  const chunks = [...chunkMap.values()]
  const vectors = [...vectorMap.values()]
  const ranked = job && job.ranked ? job.ranked : []
  const pickedIds = new Set(ranked.slice(0, topK).map((r) => r.chunk_id))

  const currentStage = job ? job.current_stage : null
  const lastStage = events.length > 0 ? events[events.length - 1].stage : null
  const activeKey = currentStage || lastStage
  const activeIndex = activeKey ? STAGE_KEYS.indexOf(activeKey) : -1
  const running = job && job.status === 'running'

  const showBoard = chunks.length > 0 || vectors.length > 0 || ranked.length > 0

  return (
    <div className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm mt-4">
      <h2 className="text-lg font-semibold">Watch it flow</h2>
      <p className="text-sm text-gray-500">
        Things travel from your document to the answer. The token below moves as each real step runs.
      </p>

      <div className="relative mt-6 mb-2 px-2">
        {running && activeIndex >= 0 && (
          <div
            className="flow-token absolute -top-7 z-10 -translate-x-1/2 whitespace-nowrap bg-accent text-white text-xs font-semibold rounded-full px-2.5 py-1 shadow"
            style={{ left: `${(activeIndex / (STAGE_KEYS.length - 1)) * 100}%` }}
          >
            {tokenLabel(job, activeKey, chunks)}
          </div>
        )}
        <div className="flex items-center">
          {STAGES.map((stage, i) => {
            const isDone = events.some((e) => e.stage === stage.key && e.kind === 'done')
            const isActive = stage.key === activeKey && running
            return (
              <div key={stage.key} className="flex items-center flex-1 last:flex-none">
                <div className="flex flex-col items-center shrink-0 w-14">
                  <div
                    className={`w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold border-2 ${
                      isDone
                        ? 'bg-primary border-primary text-white'
                        : isActive
                          ? 'bg-accent border-accent text-white stage-running'
                          : 'bg-white border-gray-300 text-gray-400'
                    }`}
                  >
                    {isDone ? '✓' : i + 1}
                  </div>
                  <span className={`text-[10px] mt-1 text-center leading-tight ${isActive ? 'font-semibold text-accent' : 'text-gray-500'}`}>
                    {stage.name}
                  </span>
                </div>
                {i < STAGES.length - 1 && (
                  <div className="relative flex-1 h-0.5 bg-gray-200 mx-1">
                    {isActive && (
                      <span className="connector-dot absolute top-1/2 -translate-y-1/2 w-2 h-2 rounded-full bg-accent" />
                    )}
                    {isDone && <div className="h-0.5 bg-primary" />}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      </div>

      {!showBoard && (
        <p className="text-sm text-gray-500 mt-6">
          Nothing moving yet. Upload a document to see chunks split and turn into vectors, or ask a question to see chunks ranked and picked.
        </p>
      )}

      {showBoard && (
        <div className="grid md:grid-cols-3 gap-4 mt-6">
          <div>
            <div className="font-semibold text-sm mb-2">Chunks made {chunks.length > 0 && `(${chunks.length})`}</div>
            {chunks.length === 0 && <p className="text-sm text-gray-400">Waiting for the chunk step.</p>}
            <ul className="space-y-2">
              {chunks.slice(0, 8).map((c) => (
                <li key={c.chunk_id} className="anim-fly border border-gray-200 rounded-lg p-2 bg-gray-50 text-sm">
                  <div className="font-medium">Chunk {c.chunk_index + 1}</div>
                  <div className="text-xs text-gray-500">chars {c.start_char} to {c.end_char}</div>
                  <div className="text-gray-600 text-xs mt-1">{c.preview}...</div>
                </li>
              ))}
            </ul>
            {chunks.length > 8 && (
              <p className="text-xs text-gray-500 mt-2">and {chunks.length - 8} more chunks</p>
            )}
          </div>

          <div>
            <div className="font-semibold text-sm mb-2">Vectors in the store {vectors.length > 0 && `(${vectors.length})`}</div>
            {vectors.length === 0 && <p className="text-sm text-gray-400">Waiting for the embed step.</p>}
            <ul className="space-y-2">
              {vectors.slice(0, 8).map((v) => (
                <li key={v.chunk_id} className="anim-fly border border-gray-200 rounded-lg p-2 bg-gray-50 text-sm">
                  <div className="font-medium text-xs">{v.chunk_id}</div>
                  <div className="text-xs text-gray-600 mt-1 font-mono break-words">
                    {v.numbers.map((n) => `${n.word} ${n.value}`).join(' · ')}
                  </div>
                </li>
              ))}
            </ul>
            {vectors.length > 8 && (
              <p className="text-xs text-gray-500 mt-2">and {vectors.length - 8} more vectors</p>
            )}
          </div>

          <div>
            <div className="font-semibold text-sm mb-2">Ranked by score {ranked.length > 0 && `(${ranked.length} of ${job.ranked_total})`}</div>
            {ranked.length === 0 && <p className="text-sm text-gray-400">Ask a question to rank the chunks.</p>}
            <ul className="space-y-2">
              {ranked.map((r) => (
                <RankedRow key={`${job.id}-${r.chunk_id}`} row={r} picked={pickedIds.has(r.chunk_id)} jobId={job.id} />
              ))}
            </ul>
            {pickedIds.size > 0 && (
              <div className="anim-fade-up mt-3 border border-primary bg-blue-50 rounded-lg p-2 text-sm">
                <span className="font-semibold">Picked for the answer: </span>
                {ranked
                  .filter((r) => pickedIds.has(r.chunk_id))
                  .map((r) => `chunk ${r.chunk_index + 1} (${r.score.toFixed(2)})`)
                  .join(', ')}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
