import io
import json

import httpx
from PIL import Image

from src import multimodal_engine
from src.main import app
from src.multimodal_engine import BoxStreamParser, format_sse, to_box_2d


def parse_sse(body: str):
    events = []
    for block in body.strip().split("\n\n"):
        lines = block.split("\n")
        assert lines[0].startswith("event: ")
        assert lines[1].startswith("data: ")
        events.append((lines[0][7:], json.loads(lines[1][6:])))
    return events


def test_format_sse():
    assert format_sse("text", {"token": "Hi"}) == 'event: text\ndata: {"token": "Hi"}\n\n'


async def test_stream_endpoint(monkeypatch):
    async def fake_ollama(prompt, image_b64):
        for token in ["There is a crack. ", "Severity: HIGH\n", "```json\n[{\"bbox_", '2d": [100, 50, 400, ', '300], "label": "crack"}]\n```']:
            yield token

    monkeypatch.setattr(multimodal_engine, "stream_ollama", fake_ollama)
    monkeypatch.setattr(multimodal_engine, "transcribe", lambda f: "highlight the crack")

    buf = io.BytesIO()
    Image.new("RGB", (1000, 500)).save(buf, format="JPEG")
    files = {
        "image": ("wall.jpg", buf.getvalue(), "image/jpeg"),
        "audio": ("audio.webm", b"\x1a\x45\xdf\xa3" + b"\x00" * 50, "audio/webm"),
    }
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post("/api/analyze", files=files)

    assert res.headers["content-type"].startswith("text/event-stream")
    events = parse_sse(res.text)
    names = [e[0] for e in events]
    assert names[0] == "transcript"
    assert "text" in names
    assert names[-2:] == ["metrics", "done"]
    box = [d for e, d in events if e == "box"][0]
    assert box["label"] == "crack"
    assert box["severity"] == "HIGH"
    # 1000x500 image: y 50/500, x 100/1000
    assert box["box_2d"] == [100, 100, 600, 400]


def test_box_split_across_chunks():
    parser = BoxStreamParser(1000, 1000)
    events = parser.feed('Rust near the bolt.\n{"bbox_2d": [10')
    assert [e for e, _ in events] == ["text"]
    events = parser.feed(', 20, 30, 40], "label": "rust"}')
    assert events[0][0] == "box"
    assert events[0][1]["box_2d"] == [20, 10, 40, 30]


def test_coordinates_stay_in_bounds():
    box = to_box_2d([-50, -10, 1500, 900], 1000, 800)
    assert box == [0, 0, 1000, 1000]
    for value in to_box_2d([300, 200, 100, 50], 640, 480):
        assert 0 <= value <= 1000


def test_flipped_box_is_sorted():
    ymin, xmin, ymax, xmax = to_box_2d([300, 200, 100, 50], 1000, 1000)
    assert ymin < ymax and xmin < xmax
