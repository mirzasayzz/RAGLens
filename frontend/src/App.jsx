import { useEffect, useRef, useState } from 'react'
import PipelineDiagram from './components/PipelineDiagram.jsx'
import FlowView from './components/FlowView.jsx'
import LiveFeed from './components/LiveFeed.jsx'
import UploadZone from './components/UploadZone.jsx'
import DocumentList from './components/DocumentList.jsx'
import ChunkViewer from './components/ChunkViewer.jsx'
import ChatPanel from './components/ChatPanel.jsx'
import TracePanel from './components/TracePanel.jsx'
import SettingsPanel from './components/SettingsPanel.jsx'
import {
  chatJob,
  deleteDocument,
  getChunks,
  getHealth,
  getJob,
  listDocuments,
  uploadDocumentJob,
} from './lib/api.js'

const STAGE_LABELS = {
  upload: 'Uploading...',
  extract: 'Extracting text...',
  chunk: 'Cutting into chunks...',
  embed: 'Turning chunks into vectors...',
  store: 'Storing vectors...',
  ask: 'Reading your question...',
  retrieve: 'Retrieving chunks...',
  generate: 'Generating answer...',
}

function stageStatusFromEvents(events) {
  const map = {}
  const starts = {}
  for (const e of events) {
    if (e.kind === 'start') starts[e.stage] = e.ms
    if (e.kind === 'done') {
      const ms = starts[e.stage] != null ? Math.round((e.ms - starts[e.stage]) * 10) / 10 : null
      map[e.stage] = { status: 'done', detail: e.detail, ms }
    } else if (!map[e.stage] || map[e.stage].status !== 'done') {
      map[e.stage] = { status: 'running', detail: e.detail }
    }
  }
  return map
}

export default function App() {
  const [docs, setDocs] = useState([])
  const [selectedId, setSelectedId] = useState(null)
  const [chunks, setChunks] = useState([])
  const [settings, setSettings] = useState({ chunkSize: 1000, overlap: 200, topK: 3 })
  const [uploading, setUploading] = useState(false)
  const [lastUpload, setLastUpload] = useState(null)
  const [asking, setAsking] = useState(false)
  const [result, setResult] = useState(null)
  const [stageStatus, setStageStatus] = useState({})
  const [job, setJob] = useState(null)
  const [backendOk, setBackendOk] = useState(null)
  const [error, setError] = useState('')
  const [savedChunks, setSavedChunks] = useState([])
  const [savedVectors, setSavedVectors] = useState([])
  const [seedEvents, setSeedEvents] = useState([])
  const announcedRef = useRef(false)
  const pollRef = useRef(null)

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
        setStageStatus((prev) => ({ ...prev, ...stageStatusFromEvents(fresh.events) }))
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
      const list = await listDocuments()
      setDocs(list)
      return list
    } catch (e) {
      setError(`Could not reach the backend: ${e.message}. Is it running on port 8000?`)
      return []
    }
  }

  // Load the chunks and vectors of documents already on the server,
  // so the flow panels show real data after a reload too.
  async function loadSavedFlow(list) {
    const allChunks = []
    const allVectors = []
    let firstChunks = []
    for (const doc of list) {
      try {
        const cs = await getChunks(doc.id)
        if (firstChunks.length === 0) firstChunks = cs
        for (const c of cs) {
          allChunks.push({
            chunk_index: c.chunk_index,
            chunk_id: c.id,
            start_char: c.start_char,
            end_char: c.end_char,
            preview: c.text.split(' ').slice(0, 12).join(' '),
          })
          if (c.numbers && c.numbers.length > 0) {
            allVectors.push({ chunk_id: c.id, numbers: c.numbers })
          }
        }
      } catch (e) {
        // One unreadable document must not block the rest.
      }
    }
    setSavedChunks(allChunks)
    setSavedVectors(allVectors)
    if (list.length > 0) {
      if (!announcedRef.current) {
        announcedRef.current = true
        const total = list.reduce((n, d) => n + (d.chunk_count || 0), 0)
        setSeedEvents([
          {
            ms: 0,
            stage: 'store',
            stage_name: 'Store',
            kind: 'done',
            detail: `Loaded ${list.length} document${list.length === 1 ? '' : 's'}, ${total} chunks from the server`,
          },
        ])
      }
      setSelectedId(list[0].id)
      setChunks(firstChunks)
    } else {
      setSelectedId(null)
      setChunks([])
    }
  }

  useEffect(() => {
    let stopped = false
    let timer = null
    // The free Render server sleeps when idle, so the first health
    // check can take a while. Keep polling until it answers.
    const checkHealth = () => {
      getHealth()
        .then(() => {
          if (!stopped) setBackendOk(true)
        })
        .catch(() => {
          if (!stopped) timer = setTimeout(checkHealth, 3000)
        })
    }
    checkHealth()
    refreshDocs().then((list) => {
      if (!stopped) loadSavedFlow(list)
    })
    return () => {
      stopped = true
      if (timer) clearTimeout(timer)
    }
  }, [])

  async function loadChunks(docId) {
    setSelectedId(docId)
    try {
      setChunks(await getChunks(docId))
    } catch (e) {
      setError(e.message)
    }
  }

  async function handleUpload(file) {
    setError('')
    setUploading(true)
    setJob(null)
    try {
      const { job_id } = await uploadDocumentJob(file, settings.chunkSize, settings.overlap)
      await pollJob(job_id, async (done) => {
        setUploading(false)
        if (done.status === 'error') {
          setError(done.error || 'Upload failed')
          return
        }
        const doc = done.result
        setLastUpload(doc)
        const list = await refreshDocs()
        await loadSavedFlow(list)
        await loadChunks(doc.id)
      })
    } catch (e) {
      setError(e.message)
      setUploading(false)
    }
  }

  async function handleDelete(docId) {
    try {
      await deleteDocument(docId)
      if (selectedId === docId) {
        setSelectedId(null)
        setChunks([])
      }
      const list = await refreshDocs()
      await loadSavedFlow(list)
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

  const selectedDoc = docs.find((d) => d.id === selectedId)
  const totalChunks = docs.reduce((n, d) => n + (d.chunk_count || 0), 0)
  const stageLabel = job && job.current_stage ? STAGE_LABELS[job.current_stage] : ''
  const liveAnswer = job && job.kind === 'chat' ? job.partial_answer : ''
  const liveSources = job && job.kind === 'chat' ? job.sources : []

  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <header className="mb-5 flex items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="w-11 h-11 rounded-xl bg-primary text-white flex items-center justify-center text-xl font-bold shadow-md shrink-0">
            R
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight">RAGLens</h1>
            <p className="text-gray-500 text-sm mt-0.5">
              Upload your documents, ask questions, and see every step of RAG happen on screen.
            </p>
          </div>
        </div>
        <div className="flex flex-col items-end gap-1 shrink-0">
          <span
            className={`inline-flex items-center gap-1.5 text-xs font-medium rounded-full px-2.5 py-1 border ${
              backendOk === true
                ? 'bg-green-50 border-green-200 text-green-700'
                : backendOk === false
                  ? 'bg-red-50 border-red-200 text-red-700'
                  : 'bg-gray-50 border-gray-200 text-gray-500'
            }`}
          >
            <span
              className={`w-2 h-2 rounded-full ${
                backendOk === true ? 'bg-green-500' : backendOk === false ? 'bg-red-500' : 'bg-gray-400'
              }`}
            />
            {backendOk === true ? 'Backend live' : backendOk === false ? 'Backend offline' : 'Waking up backend… (free server sleeps when idle)'}
          </span>
          <span className="text-xs text-gray-400 tabular-nums">
            {docs.length} document{docs.length === 1 ? '' : 's'} · {totalChunks} chunk{totalChunks === 1 ? '' : 's'}
          </span>
        </div>
      </header>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-xl p-3 text-sm mb-4 shadow-sm">{error}</div>
      )}

      <PipelineDiagram stageStatus={stageStatus} />
      <FlowView job={job} topK={settings.topK} savedChunks={savedChunks} savedVectors={savedVectors} />

      <div className="mt-4">
        <LiveFeed events={job ? job.events : []} seedEvents={seedEvents} />
      </div>

      <div className="grid md:grid-cols-2 gap-4 mt-4">
        <div className="space-y-4">
          <UploadZone onUpload={handleUpload} uploading={uploading} lastUpload={lastUpload} statusText={stageLabel} />
          <DocumentList docs={docs} selectedId={selectedId} onSelect={loadChunks} onDelete={handleDelete} />
          <SettingsPanel settings={settings} onChange={setSettings} />
        </div>
        <div className="space-y-4">
          <ChatPanel
            onAsk={handleAsk}
            asking={asking}
            result={result}
            hasDocs={docs.length > 0}
            liveAnswer={liveAnswer}
            liveSources={liveSources}
            stageLabel={stageLabel}
          />
          <TracePanel result={result} />
        </div>
      </div>

      <div className="mt-4">
        <ChunkViewer chunks={chunks} docName={selectedDoc ? selectedDoc.name : null} />
      </div>

      <footer className="text-xs text-gray-400 mt-6">
        Documents are sent to the Render backend. On the free plan, uploads are lost when the server restarts, so re-upload after a restart.
        <br />
        LLM: AgentRouter, deepseek-v4-flash. Only the top chunks are sent to the LLM with your question.
      </footer>
    </div>
  )
}
