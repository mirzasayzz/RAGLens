export default function TracePanel({ result }) {
  if (!result) {
    return (
      <div className="bg-white border border-gray-200 rounded-lg p-4">
        <h2 className="text-lg font-semibold">Trace</h2>
        <p className="text-sm text-gray-500 mt-2">Ask a question to see the timing of each stage and the exact prompt sent to the LLM.</p>
      </div>
    )
  }

  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4">
      <h2 className="text-lg font-semibold">Trace</h2>
      <p className="text-sm text-gray-500 mb-3">What happened, and how long each step took. Total: {result.total_ms} ms.</p>
      <table className="w-full text-sm">
        <thead>
          <tr className="text-left text-gray-500">
            <th className="py-1">Stage</th>
            <th className="py-1">Time</th>
            <th className="py-1">Detail</th>
          </tr>
        </thead>
        <tbody>
          {result.trace.map((t) => (
            <tr key={t.stage} className="border-t border-gray-100">
              <td className="py-1 font-medium">{t.stage}</td>
              <td className="py-1">{t.ms} ms</td>
              <td className="py-1 text-gray-600">{t.detail}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <details className="mt-3">
        <summary className="text-sm text-primary cursor-pointer">Show the exact prompt sent to the LLM</summary>
        <pre className="text-xs bg-gray-50 border border-gray-200 rounded-lg p-3 mt-2 whitespace-pre-wrap break-words">
          {result.prompt}
        </pre>
      </details>
    </div>
  )
}
