import base64
import difflib
import hashlib
import json
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

from ..identity import identity

ENGINE = Path(__file__).resolve().parents[2]
DATA = ENGINE / "data"
CACHE = ENGINE / "cache" / "media"
RATIOS = {"square": (1, 1), "portrait": (3, 4), "landscape": (4, 3), "wide": (16, 9), "banner": (3, 1)}
FOCUS_WORDS = {"center": (0.5, 0.5), "centre": (0.5, 0.5), "middle": (0.5, 0.5), "top": (0.5, 0.0), "bottom": (0.5, 1.0), "left": (0.0, 0.5), "right": (1.0, 0.5)}
RASTER = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
CODE_TYPES = {
    "ean13": "EAN13",
    "ean-13": "EAN13",
    "ean8": "EAN8",
    "ean-8": "EAN8",
    "upc": "UPCA",
    "upca": "UPCA",
    "upc-a": "UPCA",
    "upce": "UPCE",
    "upc-e": "UPCE",
    "isbn": "ISBN",
    "code128": "Code128",
    "code-128": "Code128",
    "code39": "Code39",
    "code-39": "Code39",
    "itf14": "ITF14",
    "itf-14": "ITF14",
    "itf": "ITF",
    "codabar": "Codabar",
    "datamatrix": "DataMatrix",
    "data-matrix": "DataMatrix",
    "pdf417": "PDF417",
    "aztec": "Aztec",
}
CODE_NAMES = {"EAN13": "EAN-13", "EAN8": "EAN-8", "UPCA": "UPC-A", "UPCE": "UPC-E", "ISBN": "ISBN", "Code128": "Code 128", "Code39": "Code 39", "ITF14": "ITF-14", "ITF": "ITF", "Codabar": "Codabar", "DataMatrix": "Data Matrix", "PDF417": "PDF417", "Aztec": "Aztec"}
MATRIX = {"DataMatrix", "PDF417", "Aztec"}
RETAIL = {"EAN13", "EAN8", "UPCA", "UPCE", "ISBN"}
DIGITS = {"EAN13": (12, 13), "ISBN": (12, 13), "EAN8": (7, 8), "UPCA": (11, 12), "UPCE": (7, 8), "ITF14": (13, 14)}


def fmt(value):
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


def ratio_of(text):
    value = str(text or "").strip().lower()
    if not value or value in {"free", "none", "original", "auto"}:
        return None
    if value in RATIOS:
        return RATIOS[value]
    match = re.fullmatch(r"(\d+(?:\.\d+)?)\s*[:/x]\s*(\d+(?:\.\d+)?)", value)
    if match and float(match.group(1)) > 0 and float(match.group(2)) > 0:
        return float(match.group(1)), float(match.group(2))
    match = re.fullmatch(r"\d+(?:\.\d+)?", value)
    if match and float(value) > 0:
        return float(value), 1.0
    raise ValueError(value)


def focus_of(text):
    value = str(text or "").strip().lower()
    if not value:
        return 0.5, 0.5
    words = value.replace(",", " ").split()
    if all(word in FOCUS_WORDS for word in words):
        x, y = 0.5, 0.5
        for word in words:
            fx, fy = FOCUS_WORDS[word]
            if word in {"left", "right"}:
                x = fx
            elif word in {"top", "bottom"}:
                y = fy
        return x, y
    numbers = re.findall(r"-?\d+(?:\.\d+)?", value)
    if len(numbers) == 2:
        x, y = (float(n) for n in numbers)
        if "%" in value or x > 1 or y > 1:
            x, y = x / 100, y / 100
        return min(max(x, 0.0), 1.0), min(max(y, 0.0), 1.0)
    raise ValueError(value)


def picture_size(path):
    from PIL import Image

    with Image.open(path) as image:
        width, height = image.size
        try:
            turn = image.getexif().get(0x0112, 1)
        except Exception:
            turn = 1
    return (height, width) if turn in {5, 6, 7, 8} else (width, height)


def stamp_of(path, *parts):
    known = identity(path)
    if known is None:
        raise FileNotFoundError(path)
    text = "|".join([known[-1], *map(str, parts)])
    return hashlib.sha1(text.encode()).hexdigest()[:24]


def crop_box(width, height, ratio, focus, zoom):
    want = ratio[0] / ratio[1]
    if width / height > want:
        box_h, box_w = height, height * want
    else:
        box_w, box_h = width, width / want
    box_w, box_h = box_w / zoom, box_h / zoom
    cx, cy = focus[0] * width, focus[1] * height
    left = min(max(cx - box_w / 2, 0), width - box_w)
    top = min(max(cy - box_h / 2, 0), height - box_h)
    return round(left), round(top), round(left + box_w), round(top + box_h)


def cropped(path, ratio, focus=(0.5, 0.5), zoom=1.0, longest=3000):
    from PIL import Image, ImageOps

    suffix = ".jpg" if path.suffix.lower() in {".jpg", ".jpeg"} else ".png"
    target = CACHE / f"{stamp_of(path, ratio, focus, zoom, longest)}{suffix}"
    if target.is_file():
        with Image.open(target) as done:
            return target, done.size
    CACHE.mkdir(parents=True, exist_ok=True)
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image)
        if ratio is not None:
            image = image.crop(crop_box(image.width, image.height, ratio, focus, zoom))
        if max(image.size) > longest:
            scale = longest / max(image.size)
            image = image.resize((round(image.width * scale), round(image.height * scale)), Image.LANCZOS)
        if suffix == ".jpg":
            image.convert("RGB").save(target, "JPEG", quality=92, optimize=True)
        else:
            image.save(target, "PNG", optimize=True)
        return target, image.size


def split_pair(before, after, ratio, focus, gap_ratio=0.004):
    from PIL import Image, ImageOps

    target = CACHE / f"{stamp_of(before, 'split', stamp_of(after), ratio, focus)}.jpg"
    if target.is_file():
        with Image.open(target) as done:
            return target, done.size
    CACHE.mkdir(parents=True, exist_ok=True)
    with Image.open(before) as one, Image.open(after) as two:
        one = ImageOps.exif_transpose(one).convert("RGB")
        two = ImageOps.exif_transpose(two).convert("RGB")
        ratio = ratio or (one.width, one.height)
        one = one.crop(crop_box(one.width, one.height, ratio, focus, 1.0))
        two = two.crop(crop_box(two.width, two.height, ratio, focus, 1.0))
        width = min(one.width, two.width, 3000)
        height = round(width * ratio[1] / ratio[0])
        one = one.resize((width, height), Image.LANCZOS)
        two = two.resize((width, height), Image.LANCZOS)
        middle = width // 2
        line = max(2, round(width * gap_ratio))
        sheet = Image.new("RGB", (width, height), "white")
        sheet.paste(one.crop((0, 0, middle - line // 2, height)), (0, 0))
        sheet.paste(two.crop((middle + (line - line // 2), 0, width, height)), (middle + (line - line // 2), 0))
        sheet.save(target, "JPEG", quality=92, optimize=True)
        return target, sheet.size


@lru_cache(maxsize=1)
def icon_set():
    return json.loads((DATA / "media-icons.json").read_text(encoding="utf-8"))["icons"]


def icon_find(name):
    icons = icon_set()
    key = re.sub(r"[\s_]+", "-", str(name or "").strip().lower())
    if key in icons:
        return key, None
    tagged = [item for item, (_, tags, _) in icons.items() if key and key.replace("-", " ") in tags.split()]
    close = difflib.get_close_matches(key, list(icons), n=1, cutoff=0.72)
    return None, (close[0] if close else tagged[0] if tagged else None)


def icon_search(query, limit=80):
    icons = icon_set()
    words = [word for word in re.split(r"[\s,-]+", str(query or "").lower()) if word]
    if not words:
        names = ["home", "phone", "mail", "map-pin", "clock", "calendar", "user", "users", "world", "leaf", "bulb", "book", "school", "heart", "star", "check", "x", "alert-triangle", "info-circle", "shield-check", "truck", "car", "bike", "plane", "recycle", "wifi", "camera", "music", "flask", "tool", "coin", "chart-bar"]
        return [(name, icons[name][2]) for name in names if name in icons][:limit]
    scored = []
    for name, (category, tags, svg) in icons.items():
        parts = name.split("-")
        hay = parts + tags.split() + category.lower().split()
        if not all(any(item.startswith(word) for item in hay) for word in words):
            continue
        score = 0 if name == "-".join(words) else 1 if all(any(part.startswith(word) for part in parts) for word in words) else 2
        scored.append((score, len(name), name, svg))
    scored.sort()
    return [(name, svg) for _, _, name, svg in scored[:limit]]


def icon_svg(name, colour="currentColor", weight=1.6):
    inner = icon_set()[name][2]
    return f'<svg viewBox="0 0 24 24" fill="none" stroke="{colour}" stroke-width="{fmt(weight)}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{inner}</svg>'


@lru_cache(maxsize=1)
def flag_set():
    return json.loads((DATA / "media-flags.json").read_text(encoding="utf-8"))["flags"]


@lru_cache(maxsize=1)
def flag_names():
    names = {}
    for code, (name, _, _) in flag_set().items():
        names[name.lower()] = code
        names[code] = code
    countries = json.loads((DATA / "countries.json").read_text(encoding="utf-8"))
    for item in countries:
        code = str(item.get("a2", "")).lower()
        if code not in flag_set():
            continue
        for alias in [item.get("name", ""), item.get("a3", ""), *item.get("aliases", [])]:
            if alias:
                names.setdefault(str(alias).lower(), code)
    extra = {"uk": "gb", "britain": "gb", "great britain": "gb", "usa": "us", "america": "us", "united states of america": "us", "eu": "eu", "european union": "eu", "un": "un", "united nations": "un", "england": "gb-eng", "scotland": "gb-sct", "wales": "gb-wls", "northern ireland": "gb-nir", "holland": "nl", "south korea": "kr", "north korea": "kp", "russia": "ru", "czechia": "cz", "ivory coast": "ci", "vatican": "va", "palestine": "ps", "taiwan": "tw", "iran": "ir", "syria": "sy", "vietnam": "vn", "laos": "la", "bolivia": "bo", "venezuela": "ve", "tanzania": "tz", "moldova": "md", "turkey": "tr", "turkiye": "tr"}
    for alias, code in extra.items():
        if code in flag_set():
            names.setdefault(alias, code)
    return names


def flag_find(text):
    key = re.sub(r"\s+", " ", str(text or "").strip().lower())
    names = flag_names()
    if key in names:
        code = names[key]
        return code, flag_set()[code][0]
    close = difflib.get_close_matches(key, list(names), n=1, cutoff=0.75)
    return None, (flag_set()[names[close[0]]][0] if close else None)


def flag_uri(code):
    svg = flag_set()[code][2]
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def code_format(name):
    return CODE_TYPES.get(str(name or "").strip().lower().replace(" ", ""))


def code_value(kind, value):
    clean = value.strip()
    if kind in DIGITS or kind == "ISBN":
        main, plus, addon = clean.partition("+")
        main = re.sub(r"[\s-]", "", main)
        if kind == "ISBN" and len(main) == 10:
            main = isbn13(main)
        clean = main + (plus + re.sub(r"[\s-]", "", addon) if plus else "")
        if not re.fullmatch(r"\d+(\+\d+)?", clean):
            raise ValueError("only digits are allowed")
        low, high = DIGITS.get(kind, (12, 13))
        if len(main) not in {low, high}:
            raise ValueError(f"needs {low} digits, or {high} with the check digit, not {len(main)}")
    return clean


def isbn13(digits):
    body = "978" + digits[:9]
    total = sum(int(ch) * (1 if i % 2 == 0 else 3) for i, ch in enumerate(body))
    return body + str((10 - total % 10) % 10)


def wifi_text(network, password, security, hidden):
    def esc(text):
        return re.sub(r'([\\;,":])', r"\\\1", text)

    parts = [f"T:{security}" if security != "nopass" else "T:nopass", f"S:{esc(network)}"]
    if password and security != "nopass":
        parts.append(f"P:{esc(password)}")
    if hidden:
        parts.append("H:true")
    return "WIFI:" + ";".join(parts) + ";;"


def vcard_text(fields):
    def esc(text):
        return re.sub(r"([\\;,])", r"\\\1", text).replace("\n", "\\n")

    name = fields.get("name", "").strip()
    pieces = name.split()
    family = pieces[-1] if len(pieces) > 1 else name
    given = " ".join(pieces[:-1]) if len(pieces) > 1 else ""
    out = ["BEGIN:VCARD", "VERSION:3.0", f"N:{esc(family)};{esc(given)};;;", f"FN:{esc(name)}"]
    if fields.get("org"):
        out.append(f"ORG:{esc(fields['org'])}")
    if fields.get("job"):
        out.append(f"TITLE:{esc(fields['job'])}")
    for phone in fields.get("phones", []):
        out.append(f"TEL:{esc(phone)}")
    if fields.get("email"):
        out.append(f"EMAIL:{esc(fields['email'])}")
    if fields.get("web"):
        out.append(f"URL:{esc(fields['web'])}")
    if fields.get("address"):
        out.append(f"ADR:;;{esc(fields['address'])};;;;")
    out.append("END:VCARD")
    return "\n".join(out)


WHEN = [
    ("%Y-%m-%d %H:%M", True),
    ("%Y-%m-%dT%H:%M", True),
    ("%Y-%m-%d", False),
    ("%d/%m/%Y %H:%M", True),
    ("%d/%m/%Y", False),
    ("%d %B %Y %H:%M", True),
    ("%d %B %Y", False),
    ("%d %b %Y %H:%M", True),
    ("%d %b %Y", False),
    ("%B %d %Y %H:%M", True),
    ("%B %d %Y", False),
]


def when_of(text):
    value = re.sub(r"\s+", " ", str(text or "").replace(",", " ").strip())
    value = re.sub(r"(\d)(st|nd|rd|th)\b", r"\1", value)
    for pattern, timed in WHEN:
        try:
            return datetime.strptime(value, pattern), timed
        except ValueError:
            continue
    raise ValueError(text)


def event_text(title, start, end, place, about):
    def esc(text):
        return re.sub(r"([\\;,])", r"\\\1", text).replace("\n", "\\n")

    def stamp(moment, timed):
        return moment.strftime("%Y%m%dT%H%M%S") if timed else moment.strftime("%Y%m%d")

    out = ["BEGIN:VEVENT", f"SUMMARY:{esc(title)}"]
    out.append(f"DTSTART{'' if start[1] else ';VALUE=DATE'}:{stamp(*start)}")
    if end:
        out.append(f"DTEND{'' if end[1] else ';VALUE=DATE'}:{stamp(*end)}")
    if place:
        out.append(f"LOCATION:{esc(place)}")
    if about:
        out.append(f"DESCRIPTION:{esc(about)}")
    out.append("END:VEVENT")
    return "\n".join(out)


def day_text(moment):
    return f"{moment.strftime('%A')} {moment.day} {moment.strftime('%B %Y')}"


def event_when(start, end):
    first, timed = start
    text = day_text(first)
    if timed:
        text += f", {first.strftime('%H:%M')}"
    if not end:
        return text
    last, last_timed = end
    if last.date() == first.date():
        return text + (f" to {last.strftime('%H:%M')}" if last_timed else "")
    return text + " to " + day_text(last) + (f", {last.strftime('%H:%M')}" if last_timed else "")
