export default function SettingsPanel({ settings, onChange }) {
  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4">
      <h2 className="text-lg font-semibold">Settings</h2>

      <label className="block text-sm font-medium mt-3">Chunk size: {settings.chunkSize} characters</label>
      <input
        type="range"
        min="300"
        max="2000"
        step="50"
        value={settings.chunkSize}
        onChange={(e) => onChange({ ...settings, chunkSize: parseInt(e.target.value, 10) })}
        className="w-full"
      />
      <label className="block text-sm font-medium mt-4">Overlap: {settings.overlap} characters</label>
      <input
        type="range"
        min="0"
        max="400"
        step="25"
        value={settings.overlap}
        onChange={(e) => onChange({ ...settings, overlap: parseInt(e.target.value, 10) })}
        className="w-full"
      />
      <label className="block text-sm font-medium mt-4">Top-k: {settings.topK} chunks</label>
      <input
        type="range"
        min="1"
        max="8"
        step="1"
        value={settings.topK}
        onChange={(e) => onChange({ ...settings, topK: parseInt(e.target.value, 10) })}
        className="w-full"
      />
    </div>
  )
}
