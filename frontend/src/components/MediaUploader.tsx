"use client";

import { useRef, useState } from "react";
import { ImageUp, Mic, Square, Send } from "lucide-react";

type Props = {
  busy: boolean;
  onImage: (file: File) => void;
  onSubmit: (query: string, audio: Blob | null) => void;
};

export default function MediaUploader({ busy, onImage, onSubmit }: Props) {
  const [preview, setPreview] = useState("");
  const [dragging, setDragging] = useState(false);
  const [recording, setRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [audio, setAudio] = useState<Blob | null>(null);
  const [query, setQuery] = useState("");
  const recorderRef = useRef<MediaRecorder | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  function pickFile(file?: File) {
    if (!file || !file.type.startsWith("image/")) return;
    setPreview(URL.createObjectURL(file));
    onImage(file);
  }

  async function startRecording() {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const recorder = new MediaRecorder(stream);
    const chunks: Blob[] = [];
    recorder.ondataavailable = (e) => chunks.push(e.data);
    recorder.onstop = () => {
      setAudio(new Blob(chunks, { type: recorder.mimeType }));
      stream.getTracks().forEach((t) => t.stop());
    };
    recorder.start();
    recorderRef.current = recorder;
    setAudio(null);
    setSeconds(0);
    setRecording(true);
    timerRef.current = setInterval(() => setSeconds((s) => s + 1), 1000);
  }

  function stopRecording() {
    recorderRef.current?.stop();
    if (timerRef.current) clearInterval(timerRef.current);
    setRecording(false);
  }

  return (
    <div className="space-y-3 rounded-lg bg-white p-4 shadow">
      <label
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          pickFile(e.dataTransfer.files[0]);
        }}
        className={`flex cursor-pointer items-center gap-3 rounded border-2 border-dashed p-4 ${
          dragging ? "border-blue-500 bg-blue-50" : "border-slate-300"
        }`}
      >
        {preview ? (
          <img src={preview} alt="preview" className="h-16 w-16 rounded object-cover" />
        ) : (
          <ImageUp className="h-8 w-8 text-slate-400" />
        )}
        <span>Drop a damage photo here or click to choose one</span>
        <input type="file" accept="image/*" hidden onChange={(e) => pickFile(e.target.files?.[0])} />
      </label>

      <div className="flex items-center gap-2">
        <button
          onClick={recording ? stopRecording : startRecording}
          className={`flex items-center gap-1 rounded px-3 py-2 text-white ${recording ? "bg-red-600" : "bg-slate-700"}`}
        >
          {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
          {recording ? `Stop (${seconds}s)` : "Record"}
        </button>
        {recording && <span className="h-3 w-3 animate-pulse rounded-full bg-red-600" />}
        {audio && !recording && <span className="text-sm text-green-700">Voice ready ({seconds}s)</span>}
      </div>

      <div className="flex gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Or type a question, for example: Highlight the crack"
          className="flex-1 rounded border px-3 py-2"
        />
        <button
          disabled={busy || !preview || recording}
          onClick={() => onSubmit(query, audio)}
          className="flex items-center gap-1 rounded bg-blue-600 px-4 py-2 text-white disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          {busy ? "Working..." : "Analyze"}
        </button>
      </div>
    </div>
  );
}
