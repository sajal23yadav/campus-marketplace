"""Uploads are decoded and re-encoded, never stored as sent.

That drops anything hidden in the file and all metadata. Phone photos carry GPS
coordinates, which would otherwise publish where a seller lives.
"""
import io
import secrets
from pathlib import Path

from fastapi import HTTPException, UploadFile
from PIL import Image as Pillow
from PIL import ImageOps, UnidentifiedImageError

from .config import get_settings

FORMATS = ("JPEG", "PNG", "WEBP")
MAX_PIXELS = 40_000_000
FULL, THUMB = 1600, 480


def store(upload: UploadFile) -> str:
    """Save full-size and thumbnail WebP files; return the key they share."""
    s = get_settings()
    limit = s.max_image_mb * 1024 * 1024
    raw = upload.file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, f"Each photo must be under {s.max_image_mb} MB")
    try:
        img = Pillow.open(io.BytesIO(raw), formats=FORMATS)
        if img.width * img.height > MAX_PIXELS:         # checked before any pixels are decoded
            raise HTTPException(413, "That photo has too many pixels")
        img = ImageOps.exif_transpose(img).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Pillow.DecompressionBombError):
        raise HTTPException(415, "Photos must be valid JPEG, PNG or WebP files") from None
    key = secrets.token_hex(16)
    s.media_dir.mkdir(parents=True, exist_ok=True)
    for size, suffix in ((FULL, ""), (THUMB, "_thumb")):
        copy = img.copy()
        copy.thumbnail((size, size))
        copy.save(s.media_dir / f"{key}{suffix}.webp", "WEBP", quality=82)
    return key


def delete(key: str) -> None:
    folder: Path = get_settings().media_dir
    for suffix in ("", "_thumb"):
        (folder / f"{key}{suffix}.webp").unlink(missing_ok=True)
