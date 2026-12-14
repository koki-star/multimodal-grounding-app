# AI Prompt Log

## Initial prompt

I started from the sample prompt on Canvas:

> You are a Principal Full-Stack AI Systems Architect specializing in multimodal vision-language interfaces.
>
> Build a production-grade multimodal system in Python 3.11 (FastAPI) and Next.js (React 19/App Router) featuring visual grounding and real-time Server-Sent Events (SSE) streaming.
>
> Requirements:
>
> 1. Backend (FastAPI):
>    - Ingest `multipart/form-data` containing an image file (PNG/JPEG) and an optional audio file (WAV/MP3/WEBM) or text query string.
>    - If audio is provided, transcribe it using OpenAI Whisper API (`client.audio.transcriptions.create`).
>    - Image Processor (src/media_processor.py): Use Pillow to resize images exceeding 2048x2048 while preserving aspect ratio, convert to RGB, and base64-encode for VLM ingestion.
>    - Multimodal Engine (src/multimodal_engine.py): Call GPT-4o (or Claude 3.5 Sonnet) requesting structured visual grounding:
>      * Prompt instruction: "Detect objects matching the query. Output markdown text explanations, and for each key entity, emit a strict JSON tag: <box label='...' ymin='...' xmin='...' ymax='...' xmax='...' severity='LOW|MED|HIGH' /> with coordinates normalized from 0 to 1000."
>    - Streaming: Stream chunks via `sse-starlette` (EventSource format). Emit two event types:
>      * `event: text` with raw token deltas for the explanation.
>      * `event: box` parsed whenever a `<box ... />` tag is completed, containing normalized coordinates.
> 2. Frontend (Next.js 14/15 / React):
>    - MediaUploader: Support image drag-and-drop and browser audio recording using the MediaRecorder API.
>    - GroundingCanvas: Render the uploaded image responsively. Overlay an HTML5 `<canvas>` or absolute SVG matching the natural aspect ratio of the image.
>    - As `box` events stream in via SSE, draw labeled, color-coded bounding boxes on the canvas. Adjust for responsive scaling (mapping [0, 1000] coordinates to naturalWidth vs. rendered clientWidth).
>    - StreamingConsole: Render streaming text analysis in real time with auto-scrolling.
>
> Provide clean, modular, typed code across the designated backend and frontend files.

My change: I did not want to use paid API keys, so my version uses local tools. Voice to text is faster-whisper and the vision model is qwen2.5vl:3b running in Ollama.

## What the first draft gave me

The draft had the FastAPI endpoint, the media processor, the engine, and the three React components. When I read it and compared it with the Canvas audit list, I found these problems.

## Flaw 1: Boxes drift from the image

The draft placed each box with CSS percentages of the container div. My image uses `object-contain`, so a tall photo has empty bars on the left and right. Percentages of the whole container do not match the image, so the box moves away from the crack, and it moves more when the window changes size.

Before (`GroundingCanvas.tsx`):

```tsx
<div
  style={{
    position: "absolute",
    top: `${box.ymin / 10}%`,
    left: `${box.xmin / 10}%`,
    width: `${(box.xmax - box.xmin) / 10}%`,
    height: `${(box.ymax - box.ymin) / 10}%`,
  }}
/>
```

After (`src/lib/scale.ts`): I find where the image really shows using `naturalWidth`, `naturalHeight`, `clientWidth` and `clientHeight`, then add that offset.

```ts
export function getImageRect(naturalW: number, naturalH: number, clientW: number, clientH: number) {
  const scale = Math.min(clientW / naturalW, clientH / naturalH);
  const width = naturalW * scale;
  const height = naturalH * scale;
  return { left: (clientW - width) / 2, top: (clientH - height) / 2, width, height };
}
```

The canvas redraws with a `ResizeObserver`, so the box stays on the crack when the window changes size.

## Flaw 2: Wrong coordinate scale from the model

The draft trusted the model to return 0 to 1000 numbers. qwen2.5vl returns pixel numbers for the image it got. For my crack photo (sent as 768x1024) the model gave `"bbox_2d": [354, 392, 460, 866]`, which is `[x1, y1, x2, y2]` in pixels. If I use those as 0 to 1000 numbers, the box lands at 35% to 46% of the width, but the crack is really at 46% to 60%. A bigger image could also give numbers over 1000.

Before (`multimodal_engine.py`):

```python
box = {"label": tag["label"], "box_2d": [int(tag["ymin"]), int(tag["xmin"]), int(tag["ymax"]), int(tag["xmax"])]}
```

After: I convert pixels to the 0 to 1000 scale with the real image size, clamp every value, and sort them so min is always smaller than max.

```python
def to_box_2d(bbox, width: int, height: int) -> list[int]:
    x1, y1, x2, y2 = [float(v) for v in bbox]
    ymin, ymax = sorted([clamp(y1 / height * 1000), clamp(y2 / height * 1000)])
    xmin, xmax = sorted([clamp(x1 / width * 1000), clamp(x2 / width * 1000)])
    return [ymin, xmin, ymax, xmax]
```

## Flaw 3: Box JSON split across chunks

The draft ran a regex on each streamed chunk by itself. The model sends small pieces, so one box can arrive as `[{"bbox_` and then `2d": [100, 50, 400, 300], ...}`. Neither piece matched, so the box was lost. The browser side had the same problem because it split each network chunk on its own.

Before:

```python
async for token in stream:
    for match in BOX_RE.finditer(token):
        yield box_event(match)
    yield text_event(token)
```

After: the backend keeps a buffer and only sends a box when the JSON object is complete.

```python
self.buffer += chunk
for match in OBJECT_RE.finditer(self.buffer):
    box = self.make_box(match.group())
    ...
self.buffer = self.buffer[last_end:]
```

And the browser keeps the unfinished part until the blank line that ends an SSE event:

```ts
const parts = buffer.split("\n\n");
buffer = parts.pop() || "";
```

## Flaw 4: Audio treated as WAV

The draft saved the upload as `audio.wav`. Chrome's MediaRecorder sends `audio/webm;codecs=opus`, so the file name and the real format did not match.

Before:

```python
with open("audio.wav", "wb") as f:
    f.write(await audio.read())
```

After (`media_processor.py`): I check the WebM header bytes and give the file the right name before transcription. Safari sends `audio/mp4`, so that gets `audio.m4a`.

```python
if content_type in ("audio/webm", "video/webm", ""):
    if not data.startswith(WEBM_MAGIC):
        raise ValueError("audio is not a valid webm file")
    name = "audio.webm"
```

## Tests I added

- `test_media.py`: 4000x3000 image becomes 2048x1536 in RGB, EXIF rotation, PNG with alpha, WebM payload, bad audio.
- `test_streaming.py`: SSE format, the full endpoint with Ollama and Whisper mocked, a box split across chunks, and coordinate bounds.
- `frontend/tests/scale.test.ts`: [100, 200, 500, 600] on a 1000x1000 image in a 500x500 view becomes [50, 100, 250, 300].
