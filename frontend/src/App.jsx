import { useEffect, useRef, useState } from 'react'
import UploadZone from './components/UploadZone.jsx'
import DocumentList from './components/DocumentList.jsx'
import ChatPanel from './components/ChatPanel.jsx'
import {
  chatJob,
  deleteDocument,
  getHealth,
  getJob,
  listDocuments,
  loadSampleJob,
  reindexDocument,
  uploadDocumentJob,
} from './lib/api.js'

// The one flow. Each step shows only when it actually runs.
const FLOW = [
  { key: 'upload', label: 'Upload' },
  { key: 'extract', label: 'Extract' },
  { key: 'chunk', label: 'Chunk' },
  { key: 'embed', label: 'Embed' },
  { key: 'store', label: 'Store' },
  { key: 'ask', label: 'Ask' },
  { key: 'retrieve', label: 'Retrieve' },
  { key: 'generate', label: 'Answer' },
]

function detailFor(stage, data) {
  if (!data) return ''
  switch (stage) {
    case 'upload':
      return data.bytes != null ? `${data.bytes} bytes` : ''
    case 'extract':
      return data.pages != null
        ? `${data.pages} pages · ${data.chars} chars${data.extractor ? ` · ${data.extractor}` : ''}`
        : ''
    case 'chunk':
      return data.chunks != null ? `${data.chunks} chunks` : ''
    case 'embed':
      return data.dim != null ? `${data.dim}-dim` : ''
    case 'store':
      return data.chunks != null ? `${data.chunks} chunks` : ''
    case 'retrieve':
      return data.best != null ? `best ${Number(data.best).toFixed(3)}` : ''
    case 'generate':
      return data.words != null ? `${data.words} words` : ''
    default:
      return ''
  }
}

function flowFromEvents(events) {
  const steps = {}
  const chunkCards = []
  const seenChunks = new Set()
  let vectorStrip = null
  let storeCount = 0
  for (const e of events) {
    if (e.stage === 'chunk' && e.kind === 'progress' && e.data && e.data.chunk) {
      const c = e.data.chunk
      if (!seenChunks.has(c.chunk_id)) {
        seenChunks.add(c.chunk_id)
        chunkCards.push(c)
      }
    }
    if (e.stage === 'store' && e.kind === 'progress' && e.data && e.data.vector) {
      storeCount += 1
      vectorStrip = e.data.vector
    }
    if (e.kind === 'done') {
      steps[e.stage] = { status: 'done', detail: detailFor(e.stage, e.data) }
    } else if (!steps[e.stage] || steps[e.stage].status !== 'done') {
      steps[e.stage] = { status: 'running', detail: '' }
    }
  }
  // Live progress counts while a step is still running.
  if (steps.chunk && steps.chunk.status === 'running' && chunkCards.length > 0) {
    steps.chunk.detail = `Chunk ${chunkCards.length}`
  }
  if (steps.store && steps.store.status === 'running' && storeCount > 0) {
    steps.store.detail = `${storeCount} stored`
  }
  return { steps, chunkCards, vectorStrip }
}

export default function App() {
  const [docs, setDocs] = useState([])
  const [settings, setSettings] = useState({ chunkSize: 1000, topK: 3 })
  const [uploading, setUploading] = useState(false)
  const [loadingSample, setLoadingSample] = useState(false)
  const [asking, setAsking] = useState(false)
  const [result, setResult] = useState(null)
  const [job, setJob] = useState(null)
  const [backendOk, setBackendOk] = useState(null)
  const [error, setError] = useState('')
  const pollRef = useRef(null)
  const flowRef = useRef(null)
  const nodeRefs = useRef({})
  const [dotTop, setDotTop] = useState(null)

  function stopPolling() {
    if (pollRef.current) {
      clearInterval(pollRef.current)
      pollRef.current = null
    }
  }

  useEffect(() => () => stopPolling(), [])

  async function pollJob(jobId, onDone) {
    stopPolling()
    const tick = async () => {
      try {
        const fresh = await getJob(jobId)
        setJob(fresh)
        if (fresh.status === 'done' || fresh.status === 'error') {
          stopPolling()
          if (onDone) onDone(fresh)
        }
      } catch (e) {
        setError(e.message)
        stopPolling()
      }
    }
    await tick()
    pollRef.current = setInterval(tick, 400)
  }

  async function refreshDocs() {
    try {
      setDocs(await listDocuments())
    } catch (e) {
      setError(`Could not reach the backend: ${e.message}`)
    }
  }

  useEffect(() => {
    let stopped = false
    let timer = null
    const checkHealth = () => {
      getHealth()
        .then(() => {
          if (!stopped) setBackendOk(true)
        })
        .catch(() => {
          if (!stopped) {
            setBackendOk(false)
            timer = setTimeout(checkHealth, 3000)
          }
        })
    }
    checkHealth()
    refreshDocs()
    return () => {
      stopped = true
      if (timer) clearTimeout(timer)
    }
  }, [])

  async function handleUpload(file) {
    setError('')
    setUploading(true)
    setJob(null)
    try {
      const { job_id } = await uploadDocumentJob(file, settings.chunkSize, 200)
      await pollJob(job_id, async (done) => {
        setUploading(false)
        if (done.status === 'error') {
          setError(done.error || 'Upload failed')
          return
        }
        await refreshDocs()
      })
    } catch (e) {
      setError(e.message)
      setUploading(false)
    }
  }

  async function handleSample() {
    setError('')
    setLoadingSample(true)
    setJob(null)
    try {
      const { job_id } = await loadSampleJob()
      await pollJob(job_id, async (done) => {
        setLoadingSample(false)
        if (done.status === 'error') {
          setError(done.error || 'Could not load sample')
          return
        }
        await refreshDocs()
      })
    } catch (e) {
      setError(e.message)
      setLoadingSample(false)
    }
  }

  async function handleDelete(docId) {
    try {
      await deleteDocument(docId)
      await refreshDocs()
    } catch (e) {
      setError(e.message)
    }
  }

  async function handleReindex(docId) {
    setError('')
    setJob(null)
    try {
      const { job_id } = await reindexDocument(docId)
      await pollJob(job_id, async (done) => {
        if (done.status === 'error') {
          setError(done.error || 'Could not read this file')
          return
        }
        await refreshDocs()
      })
    } catch (e) {
      setError(e.message)
    }
  }

  async function handleAsk(question) {
    setError('')
    setAsking(true)
    setResult(null)
    setJob(null)
    try {
      const { job_id } = await chatJob(question, settings.topK)
      await pollJob(job_id, async (done) => {
        setAsking(false)
        if (done.status === 'error') {
          setError(done.error || 'Could not answer')
          return
        }
        setResult(done.result)
      })
    } catch (e) {
      setError(e.message)
      setAsking(false)
    }
  }

  const totalChunks = docs.reduce((n, d) => n + (d.chunk_count || 0), 0)
  const liveAnswer = job && job.kind === 'chat' ? job.partial_answer : ''
  const liveSources = job && job.kind === 'chat' ? job.sources : []
  const currentStage = job ? job.current_stage : null
  const { steps, chunkCards, vectorStrip } = flowFromEvents(job ? job.events : [])
  const visibleSteps = FLOW.filter((s) => steps[s.key])

  // Move the travelling dot to the running step's node.
  useEffect(() => {
    if (!currentStage || !flowRef.current) {
      setDotTop(null)
      return
    }
    const node = nodeRefs.current[currentStage]
    if (node) {
      setDotTop(node.offsetTop + 7)
    }
  }, [currentStage, job ? job.events.length : 0])

  return (
    <div className="max-w-2xl mx-auto px-4 py-6">
      <header className="mb-5 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-primary text-white flex items-center justify-center text-lg font-bold shadow-md shrink-0">
            R
          </div>
          <h1 className="text-2xl font-bold tracking-tight">RAGLens</h1>
        </div>
        <div className="flex items-center gap-3 shrink-0">
          <span className="text-xs text-gray-400 tabular-nums">
            {docs.length} doc{docs.length === 1 ? '' : 's'} · {totalChunks} chunks
          </span>
          <span
            className={`w-2.5 h-2.5 rounded-full ${
              backendOk === true ? 'bg-green-500' : backendOk === false ? 'bg-red-500' : 'bg-gray-300 animate-pulse'
            }`}
            title={backendOk === true ? 'live' : backendOk === false ? 'offline' : 'waking'}
          />
        </div>
      </header>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl px-3 py-2 text-sm mb-4 shadow-sm">{error}</div>
      )}

      <UploadZone onUpload={handleUpload} uploading={uploading} />
      <div className="mt-3">
        <DocumentList docs={docs} onDelete={handleDelete} onReindex={handleReindex} />
      </div>

      {docs.length === 0 && !uploading && (
        <div className="mt-4 bg-white border border-gray-200 rounded-xl shadow-sm p-4 flex items-center justify-between gap-3">
          <span className="text-sm text-gray-600">Upload a document, or load the sample.</span>
          <button
            onClick={handleSample}
            disabled={loadingSample}
            className="bg-primary text-white text-sm font-medium rounded-lg px-4 py-2 disabled:opacity-40 shrink-0"
          >
            {loadingSample ? 'Loading…' : 'Load sample'}
          </button>
        </div>
      )}

      {visibleSteps.length > 0 && (
        <div ref={flowRef} className="relative mt-6 bg-white border border-gray-200 rounded-xl shadow-sm p-4">
          <div className="absolute left-[27px] top-6 bottom-6 w-px bg-gray-200" />
          {dotTop !== null && (
            <div
              className="flow-dot absolute left-[27px] w-3 h-3 -ml-[5.5px] rounded-full bg-amber-500 shadow"
              style={{ top: dotTop }}
            />
          )}
          <div className="space-y-4">
            {visibleSteps.map((step) => {
              const st = steps[step.key]
              const running = st.status === 'running'
              const done = st.status === 'done'
              return (
                <div key={step.key} className="relative flex gap-3">
                  <div
                    ref={(el) => {
                      nodeRefs.current[step.key] = el
                    }}
                    className={`relative z-10 w-4 h-4 mt-0.5 rounded-full border-2 shrink-0 flex items-center justify-center ${
                      done
                        ? 'bg-primary border-primary text-white'
                        : running
                          ? 'bg-amber-100 border-amber-500 stage-running'
                          : 'bg-white border-gray-300'
                    }`}
                  >
                    {done && <span className="text-[9px] leading-none">✓</span>}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-baseline gap-2">
                      <span className={`text-sm font-medium ${running ? 'text-amber-700' : 'text-gray-800'}`}>
                        {step.label}
                      </span>
                      {st.detail && (
                        <span className="text-xs text-gray-400 tabular-nums">{st.detail}</span>
                      )}
                    </div>
                    {step.key === 'chunk' && chunkCards.length > 0 && (
                      <div className="mt-2 space-y-1.5">
                        {chunkCards.slice(0, 6).map((c, i) => (
                          <div
                            key={c.chunk_id}
                            className="anim-fly bg-gray-50 border border-gray-200 rounded-lg px-2.5 py-1.5"
                            style={{ animationDelay: `${i * 60}ms` }}
                          >
                            <div className="text-xs text-gray-500 tabular-nums">
                              Chunk {c.chunk_index} · {c.start_char}-{c.end_char}
                            </div>
                            <div className="text-xs text-gray-700 truncate">{c.preview}</div>
                          </div>
                        ))}
                        {chunkCards.length > 6 && (
                          <div className="text-xs text-gray-400 tabular-nums">+{chunkCards.length - 6} more</div>
                        )}
                      </div>
                    )}
                    {step.key === 'store' && vectorStrip && (
                      <div className="mt-2 bg-gray-50 border border-gray-200 rounded-lg px-2.5 py-1.5 anim-fade-up">
                        <div className="text-[11px] font-mono text-gray-500 truncate">
                          {vectorStrip.numbers.map((n) => n.value.toFixed(3)).join(' ')}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      <div className="mt-4">
        <ChatPanel
          onAsk={handleAsk}
          asking={asking}
          result={result}
          hasDocs={docs.length > 0}
          liveAnswer={liveAnswer}
          liveSources={liveSources}
          settings={settings}
          onSettingsChange={setSettings}
        />
      </div>
    </div>
  )
}
