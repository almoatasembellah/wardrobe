import io

import pytest
from PIL import Image

from app.vision.images import InvalidImage, decode_image

MB = 1024 * 1024


def encode(img: Image.Image, fmt: str, **kw) -> bytes:
    buf = io.BytesIO()
    img.save(buf, fmt, **kw)
    return buf.getvalue()


def test_valid_png_is_decoded_and_downscaled() -> None:
    img = decode_image(encode(Image.new("RGB", (3000, 1500), "red"), "PNG"), 8 * MB)
    assert img.mode == "RGB"
    assert max(img.size) == 1024


def test_exif_orientation_applied_and_metadata_dropped() -> None:
    src = Image.new("RGB", (200, 100), "blue")
    exif = src.getexif()
    exif[0x0112] = 6  # Orientation: rotate 90° CW
    exif[0x010F] = "TestCam"  # Make — identifying metadata that must not survive
    img = decode_image(encode(src, "JPEG", exif=exif), 8 * MB)
    assert img.size == (100, 200)
    assert len(img.getexif()) == 0
    assert "exif" not in img.info


def test_transparency_flattened_onto_white() -> None:
    src = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    img = decode_image(encode(src, "PNG"), 8 * MB)
    assert img.getpixel((5, 5)) == (255, 255, 255)


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"definitely not an image",
        b"<svg xmlns='http://www.w3.org/2000/svg'></svg>",
    ],
)
def test_rejects_non_images(data: bytes) -> None:
    with pytest.raises(InvalidImage):
        decode_image(data, 8 * MB)


def test_rejects_disallowed_format() -> None:
    with pytest.raises(InvalidImage, match="JPEG, PNG or WebP"):
        decode_image(encode(Image.new("RGB", (10, 10)), "GIF"), 8 * MB)


def test_rejects_oversized_file_before_decoding() -> None:
    with pytest.raises(InvalidImage, match="larger than"):
        decode_image(b"\x89PNG" + b"0" * (2 * MB), 1 * MB)
