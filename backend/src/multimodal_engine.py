import asyncio
import json
import os
import re
import time

import httpx

from .media_processor import prepare_audio, prepare_image
from .schemas import GroundedBox

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5vl:3b")
WHISPER_MODEL = os.getenv("WHISPER_MODEL", "base")
# a smaller image keeps the local model fast
MODEL_MAX_SIDE = 1024

PROMPT = """You are helping a field inspector check damage in a photo.
The inspector asks: "{query}"

First write 2 or 3 short sentences about the damage you see.
End that part with one line: Severity: LOW, Severity: MEDIUM or Severity: HIGH.
Then list every damaged area as JSON like this:
```json
[{{"bbox_2d": [x1, y1, x2, y2], "label": "crack", "severity": "HIGH"}}]
```"""

OBJECT_RE = re.compile(r"\{[^{}]*\}")
SEVERITY_RE = re.compile(r"severity:\s*(low|medium|med|high)", re.IGNORECASE)

_whisper = None


def format_sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def clamp(value: float) -> int:
    return int(max(0, min(1000, round(value))))


def to_box_2d(bbox, width: int, height: int) -> list[int]:
    # the model gives pixels [x1, y1, x2, y2] of the image we sent
    x1, y1, x2, y2 = [float(v) for v in bbox]
    ymin, ymax = sorted([clamp(y1 / height * 1000), clamp(y2 / height * 1000)])
    xmin, xmax = sorted([clamp(x1 / width * 1000), clamp(x2 / width * 1000)])
    return [ymin, xmin, ymax, xmax]


def fix_severity(value, default="MEDIUM") -> str:
    value = str(value or "").upper()
    if value.startswith("HIGH"):
        return "HIGH"
    if value.startswith("LOW"):
        return "LOW"
    if value.startswith("MED"):
        return "MEDIUM"
    return default


class BoxStreamParser:
    """Text is sent right away. JSON is kept in a buffer until an object is complete."""

    def __init__(self, width: int, height: int):
        self.width = width
        self.height = height
        self.text = ""
        self.buffer = ""
        self.pending = ""
        self.in_json = False

    def feed(self, chunk: str) -> list[tuple[str, dict]]:
        events = []
        if not self.in_json:
            chunk = self.pending + chunk
            self.pending = ""
            start = min([i for i in (chunk.find("```"), chunk.find("{")) if i != -1], default=-1)
            if start == -1:
                # keep a few backticks back in case a ``` block starts in the next chunk
                text = chunk.rstrip("`")
                self.pending = chunk[len(text):]
                if text:
                    self.text += text
                    events.append(("text", {"token": text}))
                return events
            if chunk[:start]:
                self.text += chunk[:start]
                events.append(("text", {"token": chunk[:start]}))
            self.in_json = True
            chunk = chunk[start:]

        self.buffer += chunk
        last_end = 0
        for match in OBJECT_RE.finditer(self.buffer):
            box = self.make_box(match.group())
            if box:
                events.append(("box", box.model_dump()))
            last_end = match.end()
        self.buffer = self.buffer[last_end:]
        return events

    def make_box(self, raw: str):
        try:
            item = json.loads(raw)
            box_2d = to_box_2d(item["bbox_2d"], self.width, self.height)
        except (ValueError, KeyError, TypeError):
            return None
        if box_2d[0] == box_2d[2] or box_2d[1] == box_2d[3]:
            return None
        found = SEVERITY_RE.search(self.text)
        default = fix_severity(found.group(1)) if found else "MEDIUM"
        return GroundedBox(
            label=str(item.get("label", "damage")),
            box_2d=box_2d,
            severity=fix_severity(item.get("severity"), default),
        )


def transcribe(audio_file) -> str:
    global _whisper
    if _whisper is None:
        from faster_whisper import WhisperModel

        _whisper = WhisperModel(WHISPER_MODEL, device="cpu", compute_type="int8")
    segments, _ = _whisper.transcribe(audio_file, beam_size=1, language="en")
    return " ".join(s.text.strip() for s in segments).strip()


async def stream_ollama(prompt: str, image_b64: str):
    body = {
        "model": OLLAMA_MODEL,
        "messages": [{"role": "user", "content": prompt, "images": [image_b64]}],
        "stream": True,
        "options": {"temperature": 0},
    }
    async with httpx.AsyncClient(timeout=180) as client:
        async with client.stream("POST", f"{OLLAMA_URL}/api/chat", json=body) as res:
            res.raise_for_status()
            async for line in res.aiter_lines():
                if line:
                    part = json.loads(line)
                    token = part.get("message", {}).get("content", "")
                    if token:
                        yield token


async def analyze(image_bytes: bytes, query: str = "", audio_bytes: bytes = b"", audio_type: str = ""):
    start = time.perf_counter()
    transcribe_ms = 0
    ttft_ms = None
    try:
        if audio_bytes:
            audio_file = prepare_audio(audio_bytes, audio_type)
            spoken = await asyncio.to_thread(transcribe, audio_file)
            transcribe_ms = round((time.perf_counter() - start) * 1000)
            yield format_sse("transcript", {"text": spoken, "ms": transcribe_ms})
            query = f"{query} {spoken}".strip()
        if not query:
            query = "Find any damage in this photo."

        img, image_b64 = await asyncio.to_thread(prepare_image, image_bytes, MODEL_MAX_SIDE)
        parser = BoxStreamParser(img.width, img.height)
        async for token in stream_ollama(PROMPT.format(query=query), image_b64):
            if ttft_ms is None:
                ttft_ms = round((time.perf_counter() - start) * 1000)
            for event, data in parser.feed(token):
                yield format_sse(event, data)
    except Exception as err:
        yield format_sse("error", {"message": str(err)})

    total_ms = round((time.perf_counter() - start) * 1000)
    yield format_sse("metrics", {"transcribe_ms": transcribe_ms, "ttft_ms": ttft_ms, "total_ms": total_ms})
    yield format_sse("done", {})
