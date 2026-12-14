"use client";

import { useState } from "react";
import MediaUploader from "@/components/MediaUploader";
import GroundingCanvas from "@/components/GroundingCanvas";
import StreamingConsole from "@/components/StreamingConsole";
import { Box } from "@/lib/scale";
import { streamAnalyze } from "@/lib/sse_client";

export default function Home() {
  const [image, setImage] = useState<File | null>(null);
  const [imageUrl, setImageUrl] = useState("");
  const [boxes, setBoxes] = useState<Box[]>([]);
  const [showBoxes, setShowBoxes] = useState(true);
  const [text, setText] = useState("");
  const [transcript, setTranscript] = useState("");
  const [metrics, setMetrics] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function onImage(file: File) {
    setImage(file);
    setImageUrl(URL.createObjectURL(file));
    setBoxes([]);
    setText("");
  }

  async function onSubmit(query: string, audio: Blob | null) {
    if (!image) return;
    setBusy(true);
    setBoxes([]);
    setText("");
    setTranscript("");
    setMetrics(null);
    setError("");

    const form = new FormData();
    form.append("image", image);
    form.append("query", query);
    if (audio) form.append("audio", audio, "audio.webm");

    try {
      await streamAnalyze(form, (event, data) => {
        if (event === "transcript") setTranscript(data.text);
        if (event === "text") setText((t) => t + data.token);
        if (event === "box") setBoxes((b) => [...b, data]);
        if (event === "metrics") setMetrics(data);
        if (event === "error") setError(data.message);
      });
    } catch (err) {
      setError(String(err));
    }
    setBusy(false);
  }

  return (
    <main className="mx-auto max-w-6xl space-y-4 p-6">
      <h1 className="text-2xl font-bold">Field Inspection Helper</h1>
      <div className="grid gap-4 lg:grid-cols-[3fr_2fr]">
        <div className="space-y-2">
          <GroundingCanvas imageUrl={imageUrl} boxes={boxes} showBoxes={showBoxes} />
          <label className="flex items-center gap-2 text-sm">
            <input type="checkbox" checked={showBoxes} onChange={(e) => setShowBoxes(e.target.checked)} />
            Show boxes
          </label>
        </div>
        <div className="space-y-4">
          <MediaUploader busy={busy} onImage={onImage} onSubmit={onSubmit} />
          <StreamingConsole transcript={transcript} text={text} metrics={metrics} error={error} />
        </div>
      </div>
    </main>
  );
}
