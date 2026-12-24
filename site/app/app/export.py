import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import traceback
import types
from pathlib import Path

import bridge

ANSWERS = Path("/export/bridge")
WANT = {}
WIDTHS = {}
BLANK = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360606060000000050001a5f645400000000049454e44ae426082")
NEEDS = {"docx": ["lxml", "pillow", "docx"], "slides": ["lxml", "pillow"]}


def key_of(kind, payload):
    return hashlib.sha1(json.dumps([kind, payload], sort_keys=True).encode("utf-8")).hexdigest()[:24]


def asked(kind, payload):
    key = key_of(kind, payload)
    found = ANSWERS / f"{key}.{'png' if kind == 'pix' else 'json'}"
    if found.is_file():
        return found.read_bytes() if kind == "pix" else json.loads(found.read_text(encoding="utf-8"))
    WANT[key] = {"key": key, "kind": kind, **payload}
    return None


def drawn(payload):
    key = key_of("svg", payload)
    found = ANSWERS / f"{key}.png"
    if not found.is_file():
        WANT[key] = {"key": key, "kind": "svg", **payload}
        return None
    return found.read_bytes()


def width_of(text):
    if not WIDTHS and (ANSWERS / "widths.json").is_file():
        WIDTHS.update(json.loads((ANSWERS / "widths.json").read_text(encoding="utf-8")))
    if text not in WIDTHS:
        WANT.setdefault("widths", {"key": "widths", "kind": "widths", "texts": []})["texts"].append(text)
        WIDTHS[text] = len(text) / 2
    return WIDTHS[text]


class Rect:
    def __init__(self, *args):
        if len(args) == 1:
            args = tuple(args[0])
        self.x0, self.y0, self.x1, self.y1 = (float(value) for value in args)

    @property
    def width(self):
        return self.x1 - self.x0

    @property
    def height(self):
        return self.y1 - self.y0

    def __iter__(self):
        return iter((self.x0, self.y0, self.x1, self.y1))

    def __repr__(self):
        return f"Rect{tuple(self)}"


class Pixmap:
    def __init__(self, image):
        self.image = image.convert("RGB")
        self.width, self.height = self.image.size
        self.samples = self.image.tobytes()

    def tobytes(self, kind="png"):
        buffer = io.BytesIO()
        self.image.save(buffer, "PNG")
        return buffer.getvalue()


class Matrix:
    def __init__(self, across, down):
        self.across, self.down = across, down


class Font:
    def __init__(self, *args, **kwargs):
        pass

    def text_length(self, text, fontsize=11, **kwargs):
        return width_of(text) * fontsize


class Drawing:
    def __init__(self, data):
        self.data = data

    def tobytes(self, kind="png"):
        return self.data


class Picture:
    def __init__(self, path):
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        head = re.search(r"<svg\b[^>]*>", text)
        if head is None:
            raise ValueError("not a drawing")
        box = re.search(r"\bviewBox\s*=\s*[\"']\s*[-\d.eE]+[\s,]+[-\d.eE]+[\s,]+([\d.eE]+)[\s,]+([\d.eE]+)", head[0])
        sides = [re.search(rf"\s{name}\s*=\s*[\"']\s*([\d.]+)(?:px|pt)?\s*[\"']", head[0]) for name in ("width", "height")]
        size = [float(side[1]) for side in sides] if all(sides) else [float(box[1]), float(box[2])] if box else [300, 150]
        self.path = str(path)
        self.rect = Rect(0, 0, *size)

    def __getitem__(self, index):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def get_pixmap(self, matrix=None, alpha=True):
        zoom = matrix.across if matrix else 1
        data = drawn({"path": self.path, "w": max(1, round(self.rect.width * zoom)), "h": max(1, round(self.rect.height * zoom))})
        if data == b"":
            raise ValueError("the drawing could not be drawn")
        return Drawing(data) if data else Drawing(BLANK)


class Page:
    def __init__(self, index, width, height):
        self.number = index
        self.rect = Rect(0, 0, width, height)

    def search_for(self, text, clip=None):
        found = asked("find", {"page": self.number, "text": str(text), "clip": [round(v, 2) for v in clip] if clip else None})
        return [Rect(*box) for box in found or []]

    def get_text(self, kind="words", clip=None):
        return [tuple(word) for word in asked("words", {"page": self.number, "clip": [round(v, 2) for v in clip or self.rect]}) or []]

    def get_pixmap(self, dpi=72, clip=None, alpha=False):
        from PIL import Image

        box = Rect(clip) if clip else self.rect
        scale = dpi / 72
        width = max(1, round(box.width * scale))
        height = max(1, round(box.height * scale))
        data = asked("pix", {"page": self.number, "dpi": dpi, "clip": [round(v, 2) for v in box], "w": width, "h": height})
        if data is None:
            return Pixmap(Image.new("RGB", (width, height), (255, 255, 255)))
        return Pixmap(Image.open(io.BytesIO(data)))


class Doc:
    def __init__(self, sizes):
        self.pages = [Page(index, width, height) for index, (width, height) in enumerate(sizes)]

    def __len__(self):
        return len(self.pages)

    def __getitem__(self, index):
        return self.pages[index]

    def __iter__(self):
        return iter(self.pages)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def close(self):
        pass


def missing(kind):
    return [name for name in NEEDS[kind] if name not in bridge.LOADED]


def fake_pymupdf(sizes):
    module = types.ModuleType("pymupdf")
    module.Rect = Rect
    module.Matrix = Matrix
    module.Font = Font
    module.open = lambda path=None, *args, **kwargs: Picture(path) if str(path).lower().endswith(".svg") else Doc(sizes)
    sys.modules["pymupdf"] = module
    sys.modules["fitz"] = module


def docx(essay, output, result_path, comments=True):
    want = missing("docx")
    if want:
        return json.dumps({"packages": want})
    WANT.clear()
    WIDTHS.clear()
    result = json.loads(Path(result_path).read_text(encoding="utf-8"))
    fake_pymupdf(result.pop("sizes"))
    target = Path(output)
    target.unlink(missing_ok=True)
    try:
        import build
        from lib import docx_export
    except bridge.NeedPackages as need:
        return json.dumps({"packages": need.args[0]})
    original = build.studio_build
    build.studio_build = lambda *args, **kwargs: dict(result)
    try:
        docx_export.export(Path(essay), target, comments=comments)
    except bridge.NeedPackages as need:
        return json.dumps({"packages": need.args[0]})
    except (SystemExit, ValueError) as error:
        return json.dumps({"error": str(error)})
    except Exception as error:
        traceback.print_exc()
        return json.dumps({"error": "Could not export. Try again"})
    finally:
        build.studio_build = original
    if WANT:
        target.unlink(missing_ok=True)
        return json.dumps({"need": list(WANT.values())})
    return json.dumps({"ok": True, "size": target.stat().st_size})


def pending():
    return json.dumps({"pending": [[key, kind, payload] for key, (kind, payload) in bridge.PENDING.items()]})


def answer(path):
    for key, ok, text in json.loads(Path(path).read_text(encoding="utf-8")):
        bridge.answer(key, ok, text)
    return len(bridge.ANSWERS)


def slides(essay, theme, density, output):
    want = missing("slides")
    if want:
        return json.dumps({"packages": want})
    bridge.PENDING.clear()
    try:
        import build
        import slides as deck_maker
        from lib.halos import settle
        from lib.inline import plain

        theme = theme if theme in deck_maker.THEMES else "midnight"
        density = density if density in deck_maker.DENSITIES else "balanced"
        compiler, title, deck = deck_maker.plan_deck(Path(essay), density)
        work = Path(tempfile.mkdtemp(prefix="essay-slides-"))
        try:
            source = work / "deck.html"
            source.write_text(settle(deck_maker.deck_html(deck, title, theme, compiler.cfg)), encoding="utf-8")
            (work / "pages.json").write_text("{}", encoding="utf-8")
            Path(output).parent.mkdir(parents=True, exist_ok=True)
            build.render(source, Path(output), "final", work / "pages.json")
        finally:
            shutil.rmtree(work, ignore_errors=True)
    except bridge.NeedPackages as need:
        return json.dumps({"packages": need.args[0]})
    except bridge.Abort:
        return pending()
    except (SystemExit, ValueError) as error:
        return json.dumps({"error": str(error)})
    except Exception as error:
        traceback.print_exc()
        return json.dumps({"error": "Could not export. Try again"})
    if bridge.PENDING:
        return pending()
    return json.dumps(
        {
            "ok": True,
            "theme": theme,
            "density": density,
            "title": title,
            "author": plain(compiler.cfg.get("author", "")),
            "outline": [slide["outline"] for slide in deck],
            "notes": deck_maker.notes_text(deck),
        }
    )
