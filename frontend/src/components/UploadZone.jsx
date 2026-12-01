import { useRef, useState } from 'react'

export default function UploadZone({ onUpload, uploading }) {
  const [dragOver, setDragOver] = useState(false)
  const inputRef = useRef(null)

  function handleFiles(files) {
    if (files && files.length > 0) {
      onUpload(files[0])
    }
  }

  return (
    <div
      onClick={() => inputRef.current && inputRef.current.click()}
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
      className={`bg-white border-2 border-dashed rounded-xl p-6 text-center cursor-pointer transition-colors shadow-sm ${
        dragOver ? 'border-primary bg-blue-50' : 'border-gray-300 hover:border-primary'
      }`}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.txt,.md,.docx"
        className="sr-only"
        aria-label="Choose a document"
        onChange={(e) => {
          handleFiles(e.target.files)
          e.target.value = ''
        }}
      />
      <div className="text-base font-medium text-gray-700">
        {uploading ? 'Uploading…' : 'Drop a file here'}
      </div>
      <div className="text-xs text-gray-400 mt-1">PDF · TXT · MD · DOCX</div>
    </div>
  )
}
