import base64
import io

from PIL import Image, ImageOps

MAX_AUDIO_BYTES = 10 * 1024 * 1024
WEBM_MAGIC = b"\x1a\x45\xdf\xa3"


def prepare_image(data: bytes, max_side: int = 2048):
    img = Image.open(io.BytesIO(data))
    img = ImageOps.exif_transpose(img)  # fix phone photos that are rotated
    img = img.convert("RGB")
    img.thumbnail((max_side, max_side))  # keeps the aspect ratio
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    return img, base64.b64encode(buf.getvalue()).decode()


def prepare_audio(data: bytes, content_type: str = "audio/webm"):
    if not data:
        raise ValueError("audio file is empty")
    if len(data) > MAX_AUDIO_BYTES:
        raise ValueError("audio file is too big")

    content_type = (content_type or "").split(";")[0].strip()
    if content_type in ("audio/webm", "video/webm", ""):
        if not data.startswith(WEBM_MAGIC):
            raise ValueError("audio is not a valid webm file")
        name = "audio.webm"
    elif content_type in ("audio/mp4", "audio/m4a", "audio/x-m4a"):
        name = "audio.m4a"
    elif content_type in ("audio/wav", "audio/x-wav", "audio/wave"):
        name = "audio.wav"
    elif content_type == "audio/mpeg":
        name = "audio.mp3"
    else:
        raise ValueError(f"unsupported audio type: {content_type}")

    file = io.BytesIO(data)
    file.name = name
    return file
