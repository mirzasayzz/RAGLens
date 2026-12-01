export default function DocumentList({ docs, onDelete, onReindex }) {
  if (docs.length === 0) return null
  return (
    <div className="bg-white border border-gray-200 rounded-xl shadow-sm px-4 py-3">
      <ul className="divide-y divide-gray-100">
        {docs.map((doc) => (
          <li key={doc.id} className="flex items-center justify-between gap-3 py-2 first:pt-0 last:pb-0">
            <span className="text-sm font-medium text-gray-700 truncate">{doc.name}</span>
            <span className="flex items-center gap-3 shrink-0">
              <span className="text-xs text-gray-400 tabular-nums">
                {doc.chunk_count} chunk{doc.chunk_count === 1 ? '' : 's'}
              </span>
              {doc.chunk_count === 0 && (
                <button
                  onClick={() => onReindex(doc.id)}
                  className="text-xs font-medium text-primary hover:underline"
                >
                  Retry
                </button>
              )}
              <button
                onClick={() => onDelete(doc.id)}
                aria-label={`Delete ${doc.name}`}
                className="text-gray-300 hover:text-red-500 text-base leading-none"
              >
                ×
              </button>
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}
