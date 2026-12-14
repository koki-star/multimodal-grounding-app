import io

import pytest
from PIL import Image

from src.media_processor import prepare_audio, prepare_image


def make_jpeg(width, height, orientation=None):
    img = Image.new("RGB", (width, height), "gray")
    buf = io.BytesIO()
    if orientation:
        exif = Image.Exif()
        exif[0x0112] = orientation
        img.save(buf, format="JPEG", exif=exif)
    else:
        img.save(buf, format="JPEG")
    return buf.getvalue()


def test_big_image_is_resized_to_2048():
    img, image_b64 = prepare_image(make_jpeg(4000, 3000))
    assert img.size == (2048, 1536)
    assert img.mode == "RGB"
    assert len(image_b64) > 0


def test_exif_rotation_is_fixed():
    # orientation 6 means the phone was held sideways
    img, _ = prepare_image(make_jpeg(4000, 3000, orientation=6))
    assert img.size == (1536, 2048)


def test_png_with_alpha_becomes_rgb():
    buf = io.BytesIO()
    Image.new("RGBA", (500, 400)).save(buf, format="PNG")
    img, _ = prepare_image(buf.getvalue())
    assert img.mode == "RGB"
    assert img.size == (500, 400)


def test_webm_audio_payload():
    fake_webm = b"\x1a\x45\xdf\xa3" + b"\x00" * 200
    file = prepare_audio(fake_webm, "audio/webm;codecs=opus")
    assert file.name == "audio.webm"
    assert file.read() == fake_webm


def test_bad_audio_is_rejected():
    with pytest.raises(ValueError):
        prepare_audio(b"", "audio/webm")
    with pytest.raises(ValueError):
        prepare_audio(b"RIFF1234WAVE", "audio/webm")
