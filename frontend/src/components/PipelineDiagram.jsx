export const STAGES = [
  { key: 'upload', name: 'Upload', short: 'You give the app a file.' },
  { key: 'extract', name: 'Extract Text', short: 'Pull plain text out of the file.' },
  { key: 'chunk', name: 'Chunk', short: 'Cut the text into small pieces.' },
  { key: 'embed', name: 'Embed', short: 'Turn each chunk into numbers.' },
  { key: 'store', name: 'Store', short: 'Keep chunks and vectors ready.' },
  { key: 'ask', name: 'Ask Question', short: 'You type a question.' },
  { key: 'retrieve', name: 'Retrieve Top-K', short: 'Find the closest chunks.' },
  { key: 'generate', name: 'Generate Answer', short: 'The LLM answers from the chunks.' },
]

export default function PipelineDiagram({ stageStatus }) {
  return (
    <div className="bg-white border border-gray-200 rounded-xl p-4 shadow-sm">
      <h2 className="text-lg font-semibold">How RAG works, live</h2>
      <p className="text-sm text-gray-500 mb-4">
        These 8 stages run every time you upload or ask. The status and timings come from the backend as the work happens.
      </p>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {STAGES.map((stage, i) => {
          const info = stageStatus[stage.key] || {}
          const status = info.status || 'idle'
          const running = status === 'running'
          const done = status === 'done'
          const box = running
            ? 'bg-amber-50 border-accent stage-running'
            : done
              ? 'bg-blue-50 border-primary'
              : 'bg-gray-50 border-gray-200'
          return (
            <div key={stage.key} className={`relative overflow-hidden text-left border rounded-xl p-3 ${box}`}>
              {running && (
                <div className="absolute inset-y-0 w-1/2 bg-white/40 shimmer pointer-events-none" />
              )}
              <div className="relative flex justify-between items-center">
                <span className="text-xs font-bold">Step {i + 1}</span>
                <span className={`text-xs font-semibold ${running ? 'text-accent' : done ? 'text-primary' : 'text-gray-400'}`}>
                  {done ? 'done' : running ? 'running' : 'waiting'}
                </span>
              </div>
              <div className="relative font-semibold mt-1">{stage.name}</div>
              <div className={`relative text-xs mt-1 ${running ? 'text-amber-800' : 'text-gray-500'}`}>
                {stage.short}
              </div>
              {info.detail && (
                <div className="relative text-xs mt-2 font-medium text-gray-700 line-clamp-2 break-words" title={info.detail}>
                  {info.detail}
                </div>
              )}
              {info.ms != null && (
                <div className="relative text-xs mt-1 text-gray-500 tabular-nums">{info.ms} ms</div>
              )}
              {running && (
                <div className="relative h-1 bg-amber-100 rounded mt-2 overflow-hidden">
                  <div className="h-1 bg-accent rounded shimmer w-1/2" />
                </div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}
