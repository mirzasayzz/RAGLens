import { useRef, useState } from 'react'

export default function UploadZone({ onUpload, uploading, lastUpload, statusText }) {
  const [dragOver, setDragOver] = useState(false)
  const inputRef = useRef(null)

  function handleFiles(files) {
    if (files && files.length > 0) {
      onUpload(files[0])
    }
  }

  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4">
      <h2 className="text-lg font-semibold">Upload a document</h2>
      <p className="text-sm text-gray-500 mb-3">PDF, TXT, MD, or DOCX. Start with the sample docs in the sample-docs folder.</p>
      <div
        onDragOver={(e) => {
          e.preventDefault()
          setDragOver(true)
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragOver(false)
          handleFiles(e.dataTransfer.files)
        }}
        onClick={() => inputRef.current.click()}
        className={`border-2 border-dashed rounded-lg p-8 text-center cursor-pointer ${
          dragOver ? 'border-primary bg-blue-50' : 'border-gray-300 bg-gray-50'
        }`}
      >
        <p className="font-medium">Drop your file here, or click to browse</p>
        <p className="text-sm text-gray-500 mt-1">One file at a time</p>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.txt,.md,.docx"
          aria-label="Choose a document file"
          className="sr-only"
          onChange={(e) => {
            handleFiles(e.target.files)
            e.target.value = ''
          }}
        />
      </div>
      {uploading && <p className="text-sm text-accent font-medium mt-3">{statusText || 'Uploading and processing...'}</p>}
      {lastUpload && !uploading && (
        <div className="mt-3 bg-gray-50 border border-gray-200 rounded-lg p-3 text-sm">
          <div className="font-semibold">{lastUpload.name}</div>
          <div className="text-gray-600 mt-1">
            Pages: {lastUpload.pages} | Characters: {lastUpload.chars} | Chunks: {lastUpload.chunk_count}
          </div>
          <div className="text-gray-500 text-xs mt-1">
            Chunk size {lastUpload.chunk_size}, overlap {lastUpload.overlap}
          </div>
        </div>
      )}
    </div>
  )
}
