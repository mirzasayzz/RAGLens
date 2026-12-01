const BASE = import.meta.env.VITE_API_URL || ''

async function handle(res) {
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || `Request failed: ${res.status}`)
  }
  return res.json()
}

export async function uploadDocumentJob(file, chunkSize, overlap) {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(
    `${BASE}/api/documents/upload?chunk_size=${chunkSize}&overlap=${overlap}`,
    { method: 'POST', body: form },
  )
  return handle(res)
}

export async function loadSampleJob() {
  const res = await fetch(`${BASE}/api/documents/sample`, { method: 'POST' })
  return handle(res)
}

export async function chatJob(question, topK) {
  const res = await fetch(`${BASE}/api/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, top_k: topK }),
  })
  return handle(res)
}

export async function getJob(jobId) {
  return handle(await fetch(`${BASE}/api/jobs/${jobId}`))
}

export async function listDocuments() {
  return handle(await fetch(`${BASE}/api/documents`))
}

export async function deleteDocument(id) {
  return handle(await fetch(`${BASE}/api/documents/${id}`, { method: 'DELETE' }))
}

export async function reindexDocument(id) {
  const res = await fetch(`${BASE}/api/documents/${id}/reindex`, { method: 'POST' })
  return handle(res)
}

export async function getHealth() {
  return handle(await fetch(`${BASE}/api/health`))
}
