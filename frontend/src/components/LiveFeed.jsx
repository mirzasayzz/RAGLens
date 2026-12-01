import { useEffect, useRef } from 'react'

// The backend logs a start event and a done event per stage. Show one
// row per stage transition: when the done event arrives, it replaces
// the start row for the same stage instead of adding a second row.
// Progress events (one per page, chunk or stored vector) stay as they
// are, since each one is a different real step.
function visibleEvents(all) {
  const out = []
  for (const e of all) {
    if (e.kind === 'done') {
      const i = out.findIndex((x) => x.stage === e.stage && x.kind === 'start')
      if (i !== -1) out.splice(i, 1)
    }
    out.push(e)
  }
  return out
}

// Elapsed time since the job started, with one decimal. Fast stages
// finish in a few milliseconds, so showing seconds would round them
// all to 0.0s; show milliseconds below one second instead.
function fmtElapsed(ms) {
  if (ms == null || Number.isNaN(ms)) return ''
  if (ms < 1000) return `${ms.toFixed(1)} ms`
  return `${(ms / 1000).toFixed(1)}s`
}

export default function LiveFeed({ events, seedEvents = [] }) {
  const boxRef = useRef(null)
  const all = visibleEvents([...seedEvents, ...events])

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
              <span className="text-gray-400 tabular-nums shrink-0 w-20 text-right">
                {fmtElapsed(e.ms)}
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
