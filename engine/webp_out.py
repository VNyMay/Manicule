import io
from pathlib import Path


def encoded(image, quality, lossless=True):
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGB")
    lossy = io.BytesIO()
    image.save(lossy, "WEBP", quality=quality, method=6)
    best = lossy.getvalue()
    if lossless:
        exact = io.BytesIO()
        image.save(exact, "WEBP", lossless=True, quality=100, method=4)
        if len(exact.getvalue()) <= len(best):
            best = exact.getvalue()
    return best


def save(image, target, quality, lossless=True):
    body = encoded(image, quality, lossless)
    Path(target).write_bytes(body)
    return len(body)
