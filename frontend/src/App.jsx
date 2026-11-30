import { useEffect, useState } from 'react'
import PipelineDiagram from './components/PipelineDiagram.jsx'
import UploadZone from './components/UploadZone.jsx'
import DocumentList from './components/DocumentList.jsx'
import ChunkViewer from './components/ChunkViewer.jsx'
import ChatPanel from './components/ChatPanel.jsx'
import TracePanel from './components/TracePanel.jsx'
import SettingsPanel from './components/SettingsPanel.jsx'
import LearnPanel from './components/LearnPanel.jsx'
import { chat, deleteDocument, getChunks, listDocuments, uploadDocument } from './lib/api.js'

const IDLE = { status: 'idle' }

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
  const [error, setError] = useState('')

  async function refreshDocs() {
    try {
      const list = await listDocuments()
      setDocs(list)
    } catch (e) {
      setError(`Could not reach the backend: ${e.message}. Is it running on port 8000?`)
    }
  }

  useEffect(() => {
    refreshDocs()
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
    setStageStatus({
      upload: { status: 'running' },
      extract: { status: 'running' },
      chunk: { status: 'running' },
      embed: { status: 'running' },
      store: { status: 'running' },
    })
    try {
      const doc = await uploadDocument(file, settings.chunkSize, settings.overlap)
      setLastUpload(doc)
      setStageStatus({
        upload: { status: 'done' },
        extract: { status: 'done' },
        chunk: { status: 'done' },
        embed: { status: 'done' },
        store: { status: 'done' },
      })
      await refreshDocs()
      await loadChunks(doc.id)
    } catch (e) {
      setError(e.message)
      setStageStatus({})
    } finally {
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
      await refreshDocs()
    } catch (e) {
      setError(e.message)
    }
  }

  async function handleAsk(question) {
    setError('')
    setAsking(true)
    setStageStatus((prev) => ({
      ...prev,
      ask: { status: 'running' },
      retrieve: { status: 'running' },
      generate: { status: 'running' },
    }))
    try {
      const res = await chat(question, settings.topK)
      setResult(res)
      const byStage = {}
      for (const t of res.trace || []) {
        byStage[t.stage] = t.ms
      }
      setStageStatus((prev) => ({
        ...prev,
        ask: { status: 'done' },
        retrieve: { status: 'done', ms: byStage.retrieve },
        generate: { status: 'done', ms: byStage.generate },
      }))
    } catch (e) {
      setError(e.message)
      setStageStatus((prev) => ({ ...prev, ask: IDLE, retrieve: IDLE, generate: IDLE }))
    } finally {
      setAsking(false)
    }
  }

  const selectedDoc = docs.find((d) => d.id === selectedId)

  return (
    <div className="max-w-6xl mx-auto px-4 py-6">
      <header className="mb-4">
        <h1 className="text-2xl font-bold">RAGLens</h1>
        <p className="text-gray-500 text-sm mt-1">
          Upload your documents, ask questions, and see every step of RAG happen on screen.
          Embeddings here use TF-IDF, the learning version. In production this one step is swapped for a real embedding model.
        </p>
      </header>

      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 rounded-lg p-3 text-sm mb-4">{error}</div>
      )}

      <PipelineDiagram stageStatus={stageStatus} />

      <div className="grid md:grid-cols-2 gap-4 mt-4">
        <div className="space-y-4">
          <UploadZone onUpload={handleUpload} uploading={uploading} lastUpload={lastUpload} />
          <DocumentList docs={docs} selectedId={selectedId} onSelect={loadChunks} onDelete={handleDelete} />
          <SettingsPanel settings={settings} onChange={setSettings} />
        </div>
        <div className="space-y-4">
          <ChatPanel onAsk={handleAsk} asking={asking} result={result} hasDocs={docs.length > 0} />
          <TracePanel result={result} />
        </div>
      </div>

      <div className="grid md:grid-cols-2 gap-4 mt-4">
        <ChunkViewer chunks={chunks} docName={selectedDoc ? selectedDoc.name : null} />
        <LearnPanel />
      </div>

      <footer className="text-xs text-gray-400 mt-6">
        Backend: FastAPI on port 8000. LLM: AgentRouter, deepseek-v4-flash. No document text leaves your machine except the top chunks sent to the LLM with your question.
      </footer>
    </div>
  )
}
