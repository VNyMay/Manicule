import base64
import html
import io
import json
import math
import re
from pathlib import Path

KINDS = {"arrow", "box", "highlight", "text"}
COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")
RED = "#e5484d"
YELLOW = "#ffd23f"
SUFFIX = ".marked.svg"
PICTURES = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
LIMIT = 200
TEXT_LIMIT = 160
META = re.compile(r'<metadata id="manicule-marks">([\s\S]*?)</metadata>')
PICTURE = re.compile(r'<image href="(data:image/(?:png|jpeg);base64,[A-Za-z0-9+/=]+)"')
FACE = "Segoe UI, Helvetica Neue, Arial, sans-serif"


def num(value):
    value = math.floor(float(value) * 10 + 0.5) / 10
    return str(int(value)) if value == int(value) else str(value)


def line_for(width):
    return max(2, round(width / 320))


def size_for(width):
    return max(14, round(width / 42))


def clean(marks, width, height):
    out = []
    span = max(width, height)

    def fit(value, top):
        return min(max(float(value), -span), top + span)

    for mark in marks if isinstance(marks, list) else []:
        if not isinstance(mark, dict) or mark.get("kind") not in KINDS:
            continue
        try:
            kind = mark["kind"]
            colour = str(mark.get("color") or "")
            colour = colour.lower() if COLOUR.match(colour) else (YELLOW if kind == "highlight" else RED)
            item = {"kind": kind, "color": colour}
            if kind == "arrow":
                item.update({key: fit(mark[key], width if key[0] == "x" else height) for key in ("x1", "y1", "x2", "y2")})
                item["line"] = min(max(float(mark.get("line") or line_for(width)), 1), 60)
                if math.hypot(item["x2"] - item["x1"], item["y2"] - item["y1"]) < 2:
                    continue
            elif kind == "text":
                text = " ".join(str(mark.get("text") or "").split())[:TEXT_LIMIT]
                if not text:
                    continue
                item.update({"x": fit(mark["x"], width), "y": fit(mark["y"], height), "text": text})
                item["size"] = min(max(float(mark.get("size") or size_for(width)), 6), 400)
            else:
                x, y, w, h = (float(mark[key]) for key in ("x", "y", "w", "h"))
                x, w = (x + w, -w) if w < 0 else (x, w)
                y, h = (y + h, -h) if h < 0 else (y, h)
                if w < 2 or h < 2:
                    continue
                item.update({"x": fit(x, width), "y": fit(y, height), "w": min(w, 3 * span), "h": min(h, 3 * span)})
                if kind == "box":
                    item["line"] = min(max(float(mark.get("line") or line_for(width)), 1), 60)
        except (KeyError, TypeError, ValueError):
            continue
        out.append(item)
        if len(out) >= LIMIT:
            break
    return out


def arrow_parts(mark):
    x1, y1, x2, y2, line = mark["x1"], mark["y1"], mark["x2"], mark["y2"], mark["line"]
    length = math.hypot(x2 - x1, y2 - y1) or 1
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    head = min(line * 4.4, length * 0.6)
    half = head * 0.55
    bx, by = x2 - ux * head, y2 - uy * head
    shaft = (x1, y1, bx + ux * head * 0.3, by + uy * head * 0.3)
    tip = (x2, y2, bx - uy * half, by + ux * half, bx + uy * half, by - ux * half)
    return shaft, tip


def markup(marks):
    parts = []
    for mark in marks:
        colour = mark["color"]
        if mark["kind"] == "highlight":
            parts.append(f'<rect x="{num(mark["x"])}" y="{num(mark["y"])}" width="{num(mark["w"])}" height="{num(mark["h"])}" rx="2" fill="{colour}" fill-opacity="0.42" style="mix-blend-mode:multiply"/>')
        elif mark["kind"] == "box":
            parts.append(f'<rect x="{num(mark["x"])}" y="{num(mark["y"])}" width="{num(mark["w"])}" height="{num(mark["h"])}" rx="{num(mark["line"] * 1.5)}" fill="none" stroke="{colour}" stroke-width="{num(mark["line"])}"/>')
        elif mark["kind"] == "arrow":
            (a, b, c, d), tip = arrow_parts(mark)
            parts.append(f'<line x1="{num(a)}" y1="{num(b)}" x2="{num(c)}" y2="{num(d)}" stroke="{colour}" stroke-width="{num(mark["line"])}" stroke-linecap="round"/>')
            parts.append(f'<polygon points="{" ".join(num(value) for value in tip)}" fill="{colour}" stroke="{colour}" stroke-width="{num(mark["line"] * 0.5)}" stroke-linejoin="round"/>')
        else:
            text = html.escape(mark["text"], quote=True)
            place = f'x="{num(mark["x"])}" y="{num(mark["y"])}" font-size="{num(mark["size"])}" font-family="{FACE}" font-weight="650"'
            parts.append(f'<text {place} fill="none" stroke="#ffffff" stroke-width="{num(mark["size"] * 0.22)}" stroke-linejoin="round">{text}</text>')
            parts.append(f'<text {place} fill="{colour}">{text}</text>')
    return "".join(parts)


def picture_data(path):
    raw = Path(path).read_bytes()
    from PIL import Image

    with Image.open(io.BytesIO(raw)) as picture:
        width, height = picture.size
        kind = (picture.format or "").upper()
        if kind not in {"PNG", "JPEG"}:
            buffer = io.BytesIO()
            picture.convert("RGBA" if picture.mode in ("RGBA", "LA", "P") else "RGB").save(buffer, "PNG")
            raw, kind = buffer.getvalue(), "PNG"
    mime = "image/png" if kind == "PNG" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(raw).decode('ascii')}", width, height


def document(marks, width, height, href, base=""):
    meta = html.escape(json.dumps({"marks": marks, "width": width, "height": height, "base": base}, ensure_ascii=False), quote=False)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        f'<metadata id="manicule-marks">{meta}</metadata>'
        f'<image href="{href}" x="0" y="0" width="{width}" height="{height}" preserveAspectRatio="none"/>'
        f"<g>{markup(marks)}</g></svg>\n"
    )


def read(path):
    try:
        text = Path(path).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    found, picture = META.search(text), PICTURE.search(text)
    if not found or not picture:
        return None
    try:
        meta = json.loads(html.unescape(found.group(1)))
        width, height = int(meta["width"]), int(meta["height"])
    except (ValueError, KeyError, TypeError):
        return None
    return {"marks": clean(meta.get("marks"), width, height), "width": width, "height": height, "image": picture.group(1), "base": str(meta.get("base") or "")}


def place(essay, src):
    from lib import util

    essay = Path(essay)
    wanted = str(src or "").strip().strip("\"'").replace("\\", "/")
    if not wanted or wanted.startswith("/") or re.match(r"^[A-Za-z]:", wanted):
        raise ValueError("Choose a picture first")
    file = (util.linked(essay).get(util.link_key(wanted)) or essay.parent / wanted).resolve()
    if not file.is_file():
        raise ValueError("That picture was not found")
    return file


def load(essay, src):
    file = place(essay, src)
    if file.name.lower().endswith(SUFFIX):
        found = read(file)
        if found is None:
            raise ValueError("That picture can't be marked up")
        return {**found, "src": src}
    if file.suffix.lower() not in PICTURES:
        raise ValueError("That picture can't be marked up")
    href, width, height = picture_data(file)
    return {"marks": [], "width": width, "height": height, "image": href, "base": str(src), "src": src}


def slug(text):
    return re.sub(r"[^\w-]+", "-", str(text or "").lower()).strip("-")[:48] or "picture"


def target_for(essay, file, name=""):
    essay = Path(essay)
    inside = essay.parent.resolve() in file.parents and not any(part.endswith(".evidence") for part in file.relative_to(essay.parent.resolve()).parts[:-1])
    folder = file.parent if inside else essay.parent / "assets"
    stem = slug(name) if name else re.sub(r"\.marked$", "", file.stem)
    target = folder / f"{stem}{SUFFIX}"
    number = 2
    while target.exists():
        target = folder / f"{stem}-{number}{SUFFIX}"
        number += 1
    return target


def save(essay, src, marks, name=""):
    essay = Path(essay)
    file = place(essay, src)
    if file.name.lower().endswith(SUFFIX):
        found = read(file)
        if found is None:
            raise ValueError("That picture can't be marked up")
        href, width, height, base, target = found["image"], found["width"], found["height"], found["base"], file
    elif file.suffix.lower() in PICTURES:
        href, width, height = picture_data(file)
        base, target = str(src), target_for(essay, file, name)
    else:
        raise ValueError("That picture can't be marked up")
    kept = clean(marks, width, height)
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(f".{target.name}.saving")
    try:
        temp.write_text(document(kept, width, height, href, base), encoding="utf-8")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    return {"src": target.resolve().relative_to(essay.parent.resolve()).as_posix(), "marks": kept, "width": width, "height": height}


def snapshot_marks(lines, width, height, scale):
    if not lines:
        return []
    line = max(2, round(2.6 * scale))
    pad = 4 * scale
    x0 = min(box[0] for box in lines) - pad
    y0 = min(box[1] for box in lines) - pad
    x1 = max(box[2] for box in lines) + pad
    y1 = max(box[3] for box in lines) + pad
    marks = [{"kind": "highlight", "color": YELLOW, "x": a, "y": b, "w": c - a, "h": d - b} for a, b, c, d in lines]
    marks.append({"kind": "box", "color": RED, "x": x0, "y": y0, "w": x1 - x0, "h": y1 - y0, "line": line})
    first = min(lines, key=lambda box: (box[1], box[0]))
    if x0 - line * 2 >= 30 * scale:
        hy = (first[1] + first[3]) / 2
        marks.append({"kind": "arrow", "color": RED, "x1": max(line * 2, x0 - 64 * scale), "y1": hy, "x2": x0 - line, "y2": hy, "line": line})
    elif y0 - line * 2 >= 24 * scale:
        hx, hy = x0 + min(30 * scale, (x1 - x0) * 0.2), y0 - line
        marks.append({"kind": "arrow", "color": RED, "x1": hx + 40 * scale, "y1": max(line * 2, hy - 36 * scale), "x2": hx, "y2": hy, "line": line})
    return clean(marks, width, height)
