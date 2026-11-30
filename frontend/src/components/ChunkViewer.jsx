import { useState } from 'react'

export default function ChunkViewer({ chunks, docName }) {
  const [openId, setOpenId] = useState(null)

  if (!docName) {
    return (
      <div className="bg-white border border-gray-200 rounded-lg p-4">
        <h2 className="text-lg font-semibold">Chunks</h2>
        <p className="text-sm text-gray-500 mt-2">Select a document to see its chunks.</p>
      </div>
    )
  }

  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4">
      <h2 className="text-lg font-semibold">
        Chunks of {docName} ({chunks.length})
      </h2>
      <p className="text-sm text-gray-500 mb-3">Click a chunk to read its full text. This is what search looks at.</p>
      <ul className="space-y-2">
        {chunks.map((chunk) => {
          const open = openId === chunk.id
          return (
            <li
              key={chunk.id}
              id={`chunk-${chunk.id}`}
              className="border border-gray-200 rounded-lg p-3 text-sm bg-gray-50"
            >
              <button
                className="w-full text-left"
                onClick={() => setOpenId(open ? null : chunk.id)}
              >
                <span className="font-medium">
                  Chunk {chunk.chunk_index + 1}
                </span>
                <span className="text-gray-500 text-xs ml-2">
                  chars {chunk.start_char} to {chunk.end_char}
                </span>
                <span className="text-gray-500 text-xs ml-2">{open ? 'hide' : 'show'}</span>
              </button>
              <p className="text-gray-600 mt-1">
                {open ? chunk.text : chunk.text.slice(0, 160) + (chunk.text.length > 160 ? '...' : '')}
              </p>
            </li>
          )
        })}
      </ul>
    </div>
  )
}
