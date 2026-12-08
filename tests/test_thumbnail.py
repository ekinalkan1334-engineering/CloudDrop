"""make_thumbnail fonksiyonunun testleri."""
import io
import sys
from pathlib import Path

import pytest
from PIL import Image, UnidentifiedImageError

# functions/ klasorundeki kodu import edebilmek icin
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "functions"))
from function_app import make_thumbnail  # noqa: E402


def _image_bytes(size, mode="RGB"):
    """Test icin bellekte sahte bir PNG resmi uretir."""
    buf = io.BytesIO()
    Image.new(mode, size, "red").save(buf, format="PNG")
    return buf.getvalue()


def test_thumbnail_fits_in_200px():
    thumb = make_thumbnail(_image_bytes((1200, 800)))
    with Image.open(io.BytesIO(thumb)) as img:
        assert img.format == "JPEG"
        assert img.width <= 200 and img.height <= 200


def test_thumbnail_keeps_aspect_ratio():
    thumb = make_thumbnail(_image_bytes((1200, 600)))
    with Image.open(io.BytesIO(thumb)) as img:
        assert img.size == (200, 100)


def test_transparent_png_becomes_rgb():
    thumb = make_thumbnail(_image_bytes((400, 400), mode="RGBA"))
    with Image.open(io.BytesIO(thumb)) as img:
        assert img.mode == "RGB"


def test_non_image_raises_error():
    with pytest.raises(UnidentifiedImageError):
        make_thumbnail(b"bu bir resim degil")
