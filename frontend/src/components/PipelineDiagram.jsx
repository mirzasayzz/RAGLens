import { useState } from 'react'

export const STAGES = [
  {
    key: 'upload',
    name: 'Upload',
    short: 'You give the app a file.',
    detail:
      'You drop a PDF, TXT, MD, or DOCX file. The browser sends it to the backend. Nothing smart happens here yet, the file is just moved from your computer to the server.',
  },
  {
    key: 'extract',
    name: 'Extract Text',
    short: 'Pull plain text out of the file.',
    detail:
      'A PDF is not plain text, it has pages, fonts, and layout. The loader reads each page and pulls out the words. A DOCX file is read paragraph by paragraph. The result is one long plain text string.',
  },
  {
    key: 'chunk',
    name: 'Chunk',
    short: 'Cut the text into small pieces.',
    detail:
      'The text is cut into pieces of about 1000 characters, with a 200 character overlap. Cuts fall on paragraph and sentence breaks when possible. Each piece is called a chunk. Small pieces make search precise, and the overlap means no sentence is lost at a cut.',
  },
  {
    key: 'embed',
    name: 'Embed',
    short: 'Turn each chunk into numbers.',
    detail:
      'Each chunk is turned into a vector, a list of numbers. This project uses TF-IDF, a simple method that counts which words appear in the chunk. In a real product this step uses a real embedding model that understands meaning, not just words. Only this step changes, nothing else.',
  },
  {
    key: 'store',
    name: 'Store',
    short: 'Keep chunks and vectors ready.',
    detail:
      'All chunks and their vectors are kept in the vector store, in memory. The TF-IDF index is rebuilt after every upload or delete, so search always matches the documents you have right now.',
  },
  {
    key: 'ask',
    name: 'Ask Question',
    short: 'You type a question.',
    detail:
      'You type a question in plain English. The question is sent to the backend. It is not answered yet, first the app has to find which parts of your documents are relevant.',
  },
  {
    key: 'retrieve',
    name: 'Retrieve Top-K',
    short: 'Find the closest chunks.',
    detail:
      'The question is turned into a vector the same way as the chunks. Cosine similarity scores every chunk against the question. The top-k chunks with the highest scores are picked. K is a setting you can change, usually 3.',
  },
  {
    key: 'generate',
    name: 'Generate Answer',
    short: 'The LLM answers from the chunks.',
    detail:
      'The top chunks are pasted into the prompt with your question. The LLM is told to answer only from that text and to cite chunk numbers. If the answer is not in your documents, it says so. The answer is grounded in your files, not guessed from training.',
  },
]

export default function PipelineDiagram({ stageStatus }) {
  const [selected, setSelected] = useState(null)
  const active = selected ? STAGES.find((s) => s.key === selected) : null

  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4">
      <h2 className="text-lg font-semibold">How RAG works, live</h2>
      <p className="text-sm text-gray-500 mb-4">
        These 8 stages run every time you upload or ask. Click any stage to read what it does.
      </p>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {STAGES.map((stage, i) => {
          const info = stageStatus[stage.key] || {}
          const status = info.status || 'idle'
          const box =
            status === 'running'
              ? 'bg-primary text-white border-primary'
              : status === 'done'
                ? 'bg-blue-50 border-primary'
                : 'bg-gray-50 border-gray-200'
          return (
            <button
              key={stage.key}
              onClick={() => setSelected(stage.key)}
              className={`text-left border rounded-lg p-3 transition-colors ${box}`}
            >
              <div className="flex justify-between items-center">
                <span className="text-xs font-bold">Step {i + 1}</span>
                <span className="text-xs">
                  {status === 'done' ? 'done' : status === 'running' ? 'running' : 'waiting'}
                </span>
              </div>
              <div className="font-semibold mt-1">{stage.name}</div>
              <div className={`text-xs mt-1 ${status === 'running' ? 'text-blue-100' : 'text-gray-500'}`}>
                {stage.short}
              </div>
              {info.ms != null && (
                <div className={`text-xs mt-1 ${status === 'running' ? 'text-blue-100' : 'text-gray-500'}`}>
                  {info.ms} ms
                </div>
              )}
            </button>
          )
        })}
      </div>
      {active && (
        <div className="mt-4 bg-gray-50 border border-gray-200 rounded-lg p-4">
          <div className="font-semibold">
            Step {STAGES.findIndex((s) => s.key === active.key) + 1}: {active.name}
          </div>
          <p className="text-sm text-gray-600 mt-1">{active.detail}</p>
        </div>
      )}
    </div>
  )
}
