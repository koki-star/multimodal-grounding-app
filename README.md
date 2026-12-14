# Field Inspection Helper

A small multimodal app for checking damage in photos. You upload a photo of a crack, rust or a dent and ask a question by voice, for example "Highlight the crack". The app turns your voice into text, asks a local vision model, streams the answer with a severity (LOW, MEDIUM or HIGH), and draws boxes on the photo.

Everything runs on my own computer. No API keys are needed.

- Backend: FastAPI (Python)
- Frontend: Next.js with TypeScript and Tailwind CSS
- Voice to text: faster-whisper (`base` model, local)
- Vision model: `qwen2.5vl:3b` in Ollama (local)
- Live demo: N/A. This project runs locally with Docker Compose or two terminals.

## AI Transparency

AI was used to create part of this file and to clean up its writing and formatting.

## Architecture

```mermaid
sequenceDiagram
    actor User
    participant Client as Next.js Client
    participant API as FastAPI /api/analyze
    participant ASR as faster-whisper
    participant VLM as Ollama qwen2.5vl
    participant Canvas as GroundingCanvas

    User->>Client: Upload image and record voice
    Client->>API: POST multipart (image, audio.webm, query)
    API->>ASR: Transcribe WebM audio
    ASR-->>API: Text of the question
    API-->>Client: event: transcript
    API->>VLM: Prompt + resized image (base64)
    loop While the model streams
        VLM-->>API: Tokens
        API-->>Client: event: text (tokens)
        API-->>Client: event: box (label, box_2d, severity)
        Client->>Canvas: Draw the box on the image
    end
    API-->>Client: event: metrics, event: done
```

The browser and the server are separate. The browser only shows things. The server does the image resizing, the transcription and the model call. The answer comes back as Server-Sent Events (SSE), which is one HTTP response that keeps sending small messages with `Content-Type: text/event-stream`.

## Setup

You need Python 3.11+, [uv](https://docs.astral.sh/uv/), Node 22+, and [Ollama](https://ollama.com).

Get the vision model once:

```bash
ollama pull qwen2.5vl:3b
```

Backend:

```bash
cd backend
cp .env.example .env
uv sync
```

The first voice request downloads the faster-whisper `base` model (about 150 MB).

Frontend:

```bash
cd frontend
npm install
```

## Environment variables

The backend values live in `backend/.env`. `NEXT_PUBLIC_API_URL` is optional for the frontend. No API keys are used.

| Name | Default | What it does |
| --- | --- | --- |
| `PORT` | `8000` | Backend port |
| `OLLAMA_URL` | `http://localhost:11434` | Where Ollama runs (Docker uses `http://host.docker.internal:11434`) |
| `OLLAMA_MODEL` | `qwen2.5vl:3b` | Vision model name |
| `WHISPER_MODEL` | `base` | faster-whisper model size (`tiny.en` is faster) |
| `CORS_ORIGIN` | `http://localhost:3000` | Frontend address allowed to call the API |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Frontend setting for the backend address |

## Commands

Run with two terminals:

```bash
cd backend && uv run uvicorn src.main:app --port 8000
```

```bash
cd frontend && npm run dev
```

Or run both with Docker Compose (Ollama stays on the host computer):

```bash
docker compose up --build
```

Then open http://localhost:3000.

Tests:

```bash
cd backend && uv run pytest -v
cd frontend && npm test
```

The backend tests mock Ollama and Whisper, so they run without the models.

## Visual grounding spec

- The model returns each damage area as JSON with `bbox_2d` in pixels `[x1, y1, x2, y2]` of the image it got.
- The backend changes that to `box_2d` `[ymin, xmin, ymax, xmax]` on a 0 to 1000 scale: `y / image_height * 1000` and `x / image_width * 1000`.
- Every value is clamped to 0..1000 and sorted so min is less than max. Boxes with no size are skipped.
- Model output is kept in a buffer, so a box is only sent when its JSON object is complete, even if it came in several chunks.
- In the browser the image uses `object-contain`. `getImageRect` finds the real image area inside the box from `naturalWidth`, `naturalHeight`, `clientWidth` and `clientHeight`. Then `toPixels` maps each value: `top = rect.top + ymin / 1000 * rect.height` and `left = rect.left + xmin / 1000 * rect.width`.
- A `ResizeObserver` redraws the canvas when the window size changes, so the boxes stay on the damage.

Example box event:

```
event: box
data: {"label": "crack", "box_2d": [383, 461, 846, 602], "severity": "HIGH"}
```

## AI audit summary

I started from the Canvas sample prompt and changed it to local tools. The full log is in [ai_prompt_log.md](ai_prompt_log.md). The main fixes:

1. Boxes used CSS percentages of the container, so they drifted on letterboxed images. Now they use the real image area.
2. The model sends pixels, not 0 to 1000 values. Now the backend converts and clamps them.
3. A box split across stream chunks was lost. Now both the backend and the browser keep a buffer.
4. Browser audio is WebM, not WAV. Now the backend checks the header and names the file `audio.webm`.
