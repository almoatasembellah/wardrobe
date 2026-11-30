"""Safe decoding of untrusted image bytes (user uploads and downloaded product images).

- Size cap before decoding, pixel cap during decoding (decompression bombs).
- Only JPEG / PNG / WebP, judged by the decoded content, not the filename or MIME header.
- EXIF orientation applied, then the pixels are copied into a fresh RGB image, so no
  metadata (GPS location, device) survives. Uploads are never written to disk.
"""

import io

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_PIXELS = 40_000_000  # ~ 7000 x 5700
WORKING_SIZE = 1024  # longest side kept for embedding; models resize further


class InvalidImage(ValueError):
    pass


def decode_image(data: bytes, max_bytes: int) -> Image.Image:
    if not data:
        raise InvalidImage("Empty file")
    if len(data) > max_bytes:
        raise InvalidImage(f"Image larger than {max_bytes // (1024 * 1024)} MB")

    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format
            probe.verify()  # structural check without decoding all pixels
        if fmt not in ALLOWED_FORMATS:
            raise InvalidImage("Only JPEG, PNG or WebP images are accepted")
        with Image.open(io.BytesIO(data)) as img:
            img = ImageOps.exif_transpose(img)
            img.thumbnail((WORKING_SIZE, WORKING_SIZE))
            # Paste pixels into a brand-new image: convert()/copy() would carry img.info
            # (EXIF, GPS, ICC) along. Transparency is flattened onto white.
            clean = Image.new("RGB", img.size, (255, 255, 255))
            if img.mode in ("RGBA", "LA", "P"):
                rgba = img.convert("RGBA")
                clean.paste(rgba, mask=rgba.getchannel("A"))
            else:
                clean.paste(img.convert("RGB"))
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError) as exc:
        raise InvalidImage("Not a readable image") from exc
    return clean
