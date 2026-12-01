import { useEffect, useRef } from 'react'

export default function LiveFeed({ events, seedEvents = [] }) {
  const boxRef = useRef(null)
  const all = [...seedEvents, ...events]

  useEffect(() => {
    const box = boxRef.current
    if (box) box.scrollTop = box.scrollHeight
  }, [events, seedEvents])

  return (
    <div className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold">Live feed</h2>
        <span className="text-xs text-gray-400">{all.length} events</span>
      </div>
      {all.length === 0 ? (
        <p className="text-sm text-gray-500 mt-2">
          Nothing running yet. Upload a document or ask a question to see each step happen here, as it happens.
        </p>
      ) : (
        <div ref={boxRef} className="mt-3 max-h-56 overflow-y-auto space-y-1 pr-1">
          {all.map((e, i) => (
            <div key={i} className="anim-fade-up flex gap-3 text-sm">
              <span className="text-gray-400 tabular-nums shrink-0 w-14 text-right">
                {(e.ms / 1000).toFixed(1)}s
              </span>
              <span className="font-medium text-primary shrink-0 w-40">{e.stage_name}</span>
              <span className="text-gray-700">{e.detail}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
