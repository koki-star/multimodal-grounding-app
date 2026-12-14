import os

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from . import multimodal_engine

app = FastAPI(title="Field Inspection API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("CORS_ORIGIN", "http://localhost:3000")],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze(
    image: UploadFile = File(...),
    audio: UploadFile | None = File(None),
    query: str = Form(""),
):
    if not (image.content_type or "").startswith("image/"):
        raise HTTPException(status_code=400, detail="please upload an image")
    image_bytes = await image.read()
    audio_bytes = await audio.read() if audio else b""
    audio_type = audio.content_type if audio else ""

    return StreamingResponse(
        multimodal_engine.analyze(image_bytes, query, audio_bytes, audio_type),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
