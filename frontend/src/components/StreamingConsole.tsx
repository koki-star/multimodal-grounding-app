type Metrics = { transcribe_ms: number; ttft_ms: number | null; total_ms: number };

type Props = { transcript: string; text: string; metrics: Metrics | null; error: string };

export default function StreamingConsole({ transcript, text, metrics, error }: Props) {
  return (
    <div className="space-y-3 rounded-lg bg-white p-4 shadow">
      {transcript && (
        <p className="text-sm">
          <b>You said:</b> {transcript}
        </p>
      )}
      <div className="h-48 overflow-y-auto whitespace-pre-wrap rounded bg-slate-50 p-3 font-mono text-sm">
        {text || "The answer will stream here."}
      </div>
      {error && <p className="text-sm text-red-600">{error}</p>}
      {metrics && (
        <div className="flex gap-4 text-xs text-slate-600">
          <span>Transcription: {metrics.transcribe_ms} ms</span>
          <span>First token: {metrics.ttft_ms ?? "-"} ms</span>
          <span>Total: {metrics.total_ms} ms</span>
        </div>
      )}
    </div>
  );
}
