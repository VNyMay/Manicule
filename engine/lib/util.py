import difflib
import io
import json
import math
import re
from pathlib import Path

from .identity import identity

YES = {"yes", "true", "on", "1", "y"}
NO = {"no", "false", "off", "0", "n", "none"}
PAPERS = {"a4": (210, 297), "a5": (148, 210), "letter": (215.9, 279.4), "legal": (215.9, 355.6)}
def paper_size(cfg):
    width, height = PAPERS.get(str(cfg.get("paper", "a4")).strip().lower(), PAPERS["a4"])
    if str(cfg.get("orientation", "")).strip().lower() == "landscape":
        return height, width
    return width, height


SIZES = {"small": "45%", "medium": "65%", "large": "86%", "full": "100%"}
MM_PX = 96 / 25.4

OPTION = re.compile(r"^([A-Za-z][\w-]*)\s*:\s*(.*)$")
ATTRS = re.compile(
    r"\s*(?<!\\)\{((?:\s*(?:#[\w:-]+(?![\w:-])|\.[\w-]+(?![\w-])|[\w-]+=(?:\"[^\"]*\"|'[^']*'|[^\s{}\"']+(?![^\s{}\"']))|[\w-]+(?![\w-])))+\s*)\}\s*$"
)
ATTR_TOKEN = re.compile(r"#([\w:-]+)|\.([\w-]+)|([\w-]+)=(\"[^\"]*\"|'[^']*'|[^\s\"']+)|([\w-]+)")
ODD_BREAKS = re.compile("[\x0b\x0c\x1c-\x1e\x85\u2028\u2029]")
LENGTH = re.compile(r"^(\d+(?:\.\d+)?)\s*(%|cm|mm|in|pt|px|em)?$")


def as_png(raw):
    from PIL import Image

    kept = io.BytesIO()
    with Image.open(io.BytesIO(raw)) as picture:
        picture.convert("RGBA" if picture.mode in {"RGBA", "LA", "PA"} else "RGB").save(kept, "PNG")
    return kept.getvalue()


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, where, message):
        self.errors.append(f"{where}: {message}")

    def warn(self, where, message):
        self.warnings.append(f"{where}: {message}")

    def show(self):
        for item in self.warnings:
            print(f"warning: {item}")
        for item in self.errors:
            print(f"ERROR:   {item}")


class Options:
    def __init__(self, pairs, report, where):
        self.pairs, self.report, self.where = pairs, report, where
        self.seen = set()

    @classmethod
    def parse(cls, lines, report, where):
        pairs, base = [], None
        for line in lines:
            if not line.strip() or line.strip() == "---" or line.strip().startswith("%%"):
                continue
            indent = len(line) - len(line.lstrip())
            base = indent if base is None else base
            match = OPTION.match(line.strip()) if indent <= base else None
            if match:
                pairs.append([match.group(1).lower().replace("_", "-"), match.group(2).strip()])
            elif indent > base and pairs:
                pairs[-1][1] = (pairs[-1][1] + " " + line.strip()).strip()
            else:
                report.error(where, f"expected 'key: value' but found: {line.strip()[:60]}")
        return cls(pairs, report, where)

    def get(self, key, default=None):
        self.seen.add(key)
        for k, v in self.pairs:
            if k == key:
                return v
        return default

    def all(self, key):
        self.seen.add(key)
        return [v for k, v in self.pairs if k == key]

    def flag(self, key, default=False):
        value = self.get(key)
        if value is None:
            return default
        value = value.strip().lower()
        if value in YES or value == "":
            return True
        if value in NO:
            return False
        self.report.error(self.where, f"'{key}' must be yes or no, not '{value}'")
        return default

    def number(self, key, default=None):
        value = self.get(key)
        if value is None:
            return default
        try:
            number = float(value)
        except ValueError:
            number = math.nan
        if not math.isfinite(number):
            self.report.error(self.where, f"'{key}' must be a number, not '{value}'")
            return default
        return number

    def finish(self, allowed):
        for key, _ in self.pairs:
            if key in self.seen or key in allowed or key in ("caption-side", "caption-label") and "caption" in allowed:
                continue
            hint = difflib.get_close_matches(key, allowed, n=1)
            tip = f" (did you mean '{hint[0]}'?)" if hint else f" (allowed: {', '.join(sorted(allowed))})"
            self.report.warn(self.where, f"unknown option '{key}'{tip}")


NO_CAPTION = {"none", "off", "no"}


def caption_state(opts):
    value = opts.get("caption")
    if value is None:
        return "absent"
    value = str(value).strip()
    if value.lower() in NO_CAPTION:
        return "none"
    return "text" if value else "empty"


def caption_text(opts):
    return str(opts.get("caption")).strip() if caption_state(opts) == "text" else ""


def split_attrs(text):
    match = ATTRS.search(text)
    if not match:
        return text, {}
    attrs = {"flags": set()}
    for token in ATTR_TOKEN.finditer(match.group(1)):
        ident, flag, key, value, word = token.groups()
        if ident:
            attrs["id"] = ident
        elif flag:
            attrs["flags"].add(flag)
        elif key:
            attrs[key.lower()] = value.strip("\"'")
        elif word:
            attrs["flags"].add(word)
    return text[: match.start()].rstrip(), attrs


def css_length(value, report=None, where=""):
    value = SIZES.get(str(value).strip().lower(), str(value).strip())
    match = LENGTH.match(value)
    if not match:
        if report:
            report.error(where, f"bad size '{value}' (use e.g. 70%, 8cm, 60mm, 3in or small/medium/large/full)")
        return None
    return f"{match.group(1)}{match.group(2) or '%'}"


def length_px(css, full_px):
    match = LENGTH.match(css)
    number, unit = float(match.group(1)), match.group(2) or "%"
    factor = {"%": full_px / 100, "cm": 96 / 2.54, "mm": MM_PX, "in": 96, "pt": 96 / 72, "px": 1, "em": 16}
    return number * factor[unit]


LINK_FOLDERS = {"images", "data", "assets"}


class Bases(list):
    def __init__(self, folders, links=None, seen=None, tried=None):
        super().__init__(folders)
        self.links = {} if links is None else links
        self.seen = [] if seen is None else seen
        self.tried = {} if tried is None else tried

    def used(self):
        return sorted({Path(found).resolve() for _, found in self.seen if found})

    def first(self, folder):
        return Bases([folder, *self], self.links, self.seen, self.tried)


def link_key(text):
    text = text.strip().strip("\"'")
    return text[8:] if text.lower().startswith("file:///") else text


def link_map(essay):
    return Path(essay).with_name(f"{Path(essay).stem}.linked") / "map.json"


def linked(essay):
    essay = Path(essay)
    folder = link_map(essay).parent
    try:
        found = json.loads((folder / "map.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    mapped = {}
    for key, value in found.items() if isinstance(found, dict) else ():
        parts = value.split("/") if isinstance(key, str) and isinstance(value, str) else []
        if len(parts) < 2 or any(part in {"", ".", ".."} or "\\" in part or ":" in part for part in parts):
            continue
        if parts[0] == "linked":
            mapped[key] = folder.joinpath(*parts[1:])
        elif parts[0] in LINK_FOLDERS:
            mapped[key] = essay.parent.joinpath(*parts)
    return mapped


def decode_text(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        words = sum(len(run) for run in re.findall(rb"[\x80-\xff]{3,}", data))
        arabic = words * 2 > sum(byte >= 0x80 for byte in data)
        return data.decode("cp1256" if arabic else "cp1252", errors="replace")


def read_text(path):
    return decode_text(Path(path).read_bytes())


def text_lines(text):
    lines = ODD_BREAKS.sub(" ", text.replace("\ufeff", "").replace("\r\n", "\n").replace("\r", "\n")).split("\n")
    return lines if lines[-1] else lines[:-1]


def resolve(text, bases):
    text = link_key(text)
    path = Path(text)
    mapped = getattr(bases, "links", {}).get(text)
    candidates = [mapped] if mapped else []
    candidates += [path] if path.is_absolute() else [base / path for base in bases]
    seen = getattr(bases, "seen", None)
    tried = getattr(bases, "tried", None)
    for candidate in candidates:
        if tried is not None and candidate not in tried:
            tried[candidate] = identity(candidate)
        if candidate.is_file():
            if seen is not None:
                seen.append((text, candidate))
            return candidate.resolve()
    if seen is not None:
        seen.append((text, None))
    return None


WIDTHS = {}


def picture_width(path):
    import pymupdf

    key = (identity(path) or [None])[-1]
    if key not in WIDTHS:
        if len(WIDTHS) > 2000:
            WIDTHS.clear()
        WIDTHS[key] = pymupdf.mupdf.fz_new_image_from_file(str(path)).w()
    return WIDTHS[key]


def suggest(word, options):
    hint = difflib.get_close_matches(word, list(options), n=1, cutoff=0.5)
    return f" (did you mean '{hint[0]}'?)" if hint else ""


def slug(text):
    text = re.sub(r"<[^>]+>|\$[^$]*\$|[*_`]", "", text)
    text = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return text[:40] or "section"


def parse_range(text, limit):
    picked = set()
    for part in re.split(r"[,\s]+", text.strip()):
        if not part:
            continue
        match = re.fullmatch(r"(\d+)(?:\s*[-–]\s*(\d+)?)?", part)
        if not match:
            raise ValueError(part)
        low = int(match.group(1))
        high = int(match.group(2)) if match.group(2) else (limit if "-" in part or "–" in part else low)
        picked.update(range(low, min(high, limit) + 1))
    return picked
