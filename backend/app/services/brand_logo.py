"""Brand logos: find candidates on the brand's own website, or take a staff upload.

Finding reads the brand's home page once with the same polite collector the importer uses
(honest user agent, robots.txt respected). Candidates, best first:
  1. the Organization logo in the page's structured data (schema.org JSON-LD),
  2. images in the site header whose class, id, alt or file name says "logo",
  3. the apple-touch-icon (a square icon, usually clean),
  4. the og:image and the favicon (last resort).
Chosen raster logos are re-encoded to PNG and kept under media/brand-logos, so the site
never hot-links the brand's server. SVG logos are kept as a link (they can carry scripts,
so they are never served from our own domain).
"""

from __future__ import annotations

import io
import json
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from PIL import Image, UnidentifiedImageError

from app.collectors.http import PoliteClient, SourceBlocked
from app.core.config import get_settings

MEDIA_ROOT = Path(__file__).resolve().parents[2] / "media"
LOGO_DIR = MEDIA_ROOT / "brand-logos"
MAX_BYTES = 3 * 1024 * 1024
MAX_SIDE = 600
RASTER_FORMATS = {"PNG", "JPEG", "WEBP", "GIF", "ICO"}


IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".avif", ".ico")


def looks_like_image(url: str) -> bool:
    return urlsplit(url).path.lower().endswith(IMAGE_EXTENSIONS)


def _is_light(img: Image.Image) -> bool:
    """True for a white / very light logo (mostly light pixels where it isn't transparent)."""
    small = img.copy()
    small.thumbnail((64, 64))
    total = count = 0.0
    for r, g, b, a in small.getdata():
        if a > 128:
            total += 0.299 * r + 0.587 * g + 0.114 * b
            count += 1
    if count == 0:
        return False
    opaque_share = count / (small.width * small.height)
    return opaque_share < 0.9 and total / count > 200  # a solid square has its own background


class LogoError(Exception):
    """A human-readable reason the logo couldn't be found or saved."""


def _abs(base: str, url: str | None) -> str | None:
    if not url or url.startswith("data:"):
        return None
    full = urljoin(base, url.strip())
    return full if urlsplit(full).scheme in ("http", "https") else None


def _jsonld_logos(soup: BeautifulSoup) -> list[str]:
    out: list[str] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, dict):
            types = node.get("@type")
            types = types if isinstance(types, list) else [types]
            if {"Organization", "Brand", "Store", "OnlineStore", "LocalBusiness"} & set(
                t for t in types if isinstance(t, str)
            ):
                logo = node.get("logo")
                if isinstance(logo, dict):
                    logo = logo.get("url") or logo.get("contentUrl")
                if isinstance(logo, str):
                    out.append(logo)
            for key in ("@graph", "publisher", "brand", "organization"):
                if key in node:
                    walk(node[key])

    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            walk(json.loads(tag.string or ""))
        except (ValueError, TypeError):
            continue
    return out


def candidates_from_html(html: str, base: str) -> list[dict[str, str]]:
    soup = BeautifulSoup(html, "html.parser")
    found: list[tuple[str, str | None]] = []
    found += [("Structured data logo", u) for u in _jsonld_logos(soup)]

    def src_of(img: Any) -> str | None:
        src = img.get("src") or img.get("data-src")
        if not src and img.get("srcset"):
            src = img["srcset"].split(",")[-1].strip().split(" ")[0]
        return src

    def says_logo(img: Any) -> bool:
        parent = img.parent
        hint = " ".join(
            str(x)
            for x in (
                " ".join(img.get("class") or []),
                img.get("id"),
                img.get("alt"),
                img.get("src"),
                " ".join(parent.get("class") or []) if parent else "",
                parent.get("id") if parent else "",
            )
            if x
        ).lower()
        return "logo" in hint

    header = soup.find("header")
    logos = [img for img in (header or soup).find_all("img") if says_logo(img)]
    if not logos and header:  # a header without hints: its first picture is usually the logo
        logos = header.find_all("img")[:1]
    found += [("Logo in the site header", src_of(img)) for img in logos[:3]]

    for rel, label in (("apple-touch-icon", "App icon"), ("icon", "Site icon (favicon)")):
        for link in soup.find_all("link"):
            rels = [r.lower() for r in (link.get("rel") or [])]
            if rel in rels:
                found.append((label, link.get("href")))
    og = soup.find("meta", property="og:image")
    if og:
        found.append(("Share image (og:image)", og.get("content")))

    seen: set[str] = set()
    out = []
    for source, url in found:
        full = _abs(base, url)
        if full and full not in seen:
            seen.add(full)
            out.append({"url": full, "source": source})
    return out[:8]


def find_candidates(website_url: str, client: PoliteClient | None = None) -> list[dict[str, str]]:
    own = client is None
    client = client or PoliteClient(min_interval_seconds=1.0, timeout=15)
    try:
        resp = client.get(website_url)
        if resp.status_code >= 400:
            raise LogoError(f"The website answered {resp.status_code}.")
        return candidates_from_html(resp.text, str(resp.url))
    except SourceBlocked as exc:
        raise LogoError(
            "The brand's website doesn't allow automatic reading (robots.txt)."
        ) from exc
    except LogoError:
        raise
    except Exception as exc:  # network errors, bad TLS, timeouts
        raise LogoError(f"Couldn't open the website ({type(exc).__name__}).") from exc
    finally:
        if own:
            client.close()


def _store(brand_id: uuid.UUID, data: bytes) -> str:
    if not data:
        raise LogoError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise LogoError("The logo is larger than 3 MB.")
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format
            probe.verify()
        if fmt not in RASTER_FORMATS:
            raise LogoError("Use a PNG, JPEG, WebP or GIF logo.")
        with Image.open(io.BytesIO(data)) as img:
            img.seek(0)
            img = img.convert("RGBA")
            img.thumbnail((MAX_SIDE, MAX_SIDE))
            light = _is_light(img)
            buf = io.BytesIO()
            img.save(buf, "PNG", optimize=True)  # re-encoded: no metadata, transparency kept
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
        raise LogoError("That file isn't a readable image.") from exc
    LOGO_DIR.mkdir(parents=True, exist_ok=True)
    for old in LOGO_DIR.glob(f"{brand_id}-*.png"):
        old.unlink(missing_ok=True)
    # "-light" tells the site to put a white logo on a dark tile.
    name = f"{brand_id}-{uuid.uuid4().hex[:8]}{'-light' if light else ''}.png"
    (LOGO_DIR / name).write_bytes(buf.getvalue())
    return f"{get_settings().media_url.rstrip('/')}/brand-logos/{name}"


def save_upload(brand_id: uuid.UUID, data: bytes, filename: str | None = None) -> str:
    if (filename or "").lower().endswith(".svg") or data.lstrip()[:5].lower() in (
        b"<?xml",
        b"<svg ",
    ):
        raise LogoError(
            "SVG files can't be uploaded. Use a PNG (transparent background works best)."
        )
    return _store(brand_id, data)


def save_from_url(brand_id: uuid.UUID, url: str, client: PoliteClient | None = None) -> str:
    """Download a chosen candidate. SVGs stay as a link; raster images are kept locally."""
    if urlsplit(url).scheme not in ("http", "https"):
        raise LogoError("Only web links (http/https) can be used.")
    if urlsplit(url).path.lower().endswith(".svg"):
        return url
    own = client is None
    client = client or PoliteClient(min_interval_seconds=1.0, timeout=15)
    try:
        resp = client.get(url)
        if resp.status_code >= 400:
            raise LogoError(f"The image link answered {resp.status_code}.")
        if "svg" in resp.headers.get("content-type", ""):
            return url
        return _store(brand_id, resp.content[: MAX_BYTES + 1])
    except SourceBlocked as exc:
        raise LogoError("The website doesn't allow downloading this image (robots.txt).") from exc
    except LogoError:
        raise
    except Exception as exc:
        raise LogoError(f"Couldn't download the image ({type(exc).__name__}).") from exc
    finally:
        if own:
            client.close()


def remove_files(brand_id: uuid.UUID) -> None:
    for old in LOGO_DIR.glob(f"{brand_id}-*.png"):
        old.unlink(missing_ok=True)
