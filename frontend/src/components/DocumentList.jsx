export default function DocumentList({ docs, selectedId, onSelect, onDelete }) {
  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4">
      <h2 className="text-lg font-semibold">Your documents ({docs.length})</h2>
      {docs.length === 0 && (
        <p className="text-sm text-gray-500 mt-2">No documents yet. Upload one above to start.</p>
      )}
      <ul className="mt-2 space-y-2">
        {docs.map((doc) => (
          <li
            key={doc.id}
            className={`border rounded-lg p-3 text-sm cursor-pointer ${
              selectedId === doc.id ? 'border-primary bg-blue-50' : 'border-gray-200 bg-gray-50'
            }`}
            onClick={() => onSelect(doc.id)}
          >
            <div className="flex justify-between items-start gap-2">
              <span className="font-medium break-all">{doc.name}</span>
              <button
                className="text-red-600 text-xs shrink-0"
                onClick={(e) => {
                  e.stopPropagation()
                  onDelete(doc.id)
                }}
              >
                Delete
              </button>
            </div>
            <div className="text-gray-500 text-xs mt-1">
              {doc.pages} pages | {doc.chars} characters | {doc.chunk_count} chunks
            </div>
          </li>
        ))}
      </ul>
    </div>
  )
}
