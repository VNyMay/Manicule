import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

import fitz
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent / "studio"
OUT = STUDIO / "previews"
SCALE = 4
PAD = 44
WIDEST = 2000
CUT = 2400
SHARP = 2.24
FRAME = (2384, 2420)
QUALITY = 70
sys.path.insert(0, str(HERE))

import make_thumbs  # noqa: E402
import webp_out  # noqa: E402
from build import build  # noqa: E402
from lib import parse  # noqa: E402

DUMP = """
const fs = require('fs');
const base = new Function(fs.readFileSync('blocks.js', 'utf8') + '; return TEMPLATES')();
const out = base.map((t) => ({ id: t.id, lines: t.lines || null }));
const later = [];
const registerKit = (spec) => spec.kinds.forEach((k) => out.push({ id: k.kind, lines: k.template }));
for (const f of fs.readdirSync('.').filter((f) => /^kit-(?!bundle).*\\.js$/.test(f))) new Function('registerKit', 'TEMPLATES', 'BLOCKS', fs.readFileSync(f, 'utf8'))(registerKit, later, { map: true });
later.forEach((t) => out.push({ id: t.id, lines: t.lines || null }));
process.stdout.write(JSON.stringify(out));
"""

SOURCES = [":::sources", "@smith2020", "type: book", "author: Smith, John", "year: 2020", "title: Title of the book", "publisher: Publisher", "city: London", ":::"]
SKIP = {"spacer", "pagebreak", "blank", "numbering", "watermark", "landscape-start", "landscape-end"}
IMAGE = (HERE.parent / "examples" / "images" / "bifurcation-small.png").as_posix()
SAMPLE_PDF = Path(tempfile.gettempdir()) / "manicule-preview-sample.pdf"
EXTRA = {
    "image": lambda lines: [":::figure", f"src: {(HERE.parent / 'examples' / 'images' / 'bifurcation-small.png').as_posix()}", "caption: Figure caption.", "width: 70%", ":::"],
    "sources": lambda lines: [*lines, "", "As Smith argues [@smith2020], sources are cited like this."],
    "bibliography": lambda lines: [*SOURCES, "", "As Smith argues [@smith2020], sources are cited like this.", "", "# References {nonumber samepage}", "", *lines],
    "landscape": lambda lines: [":::landscape", "Table: A wide table.", "| Year | Q1 | Q2 | Q3 | Q4 | Total |", "|---|---|---|---|---|---|", "| 2024 | 12 | 15 | 18 | 20 | 65 |", "| 2025 | 14 | 17 | 21 | 25 | 77 |", ":::"],
    "index": lambda lines: ["The harbour keeper wrote in the logbook every night, and the harbour master read it.", "", *lines],
    "abbreviations": lambda lines: ["The World Health Organization (WHO) and the International Maritime Organization (IMO) agreed.", "", *lines],
    "columns": lambda lines: [":::columns 2", "gap: 8mm", "---", "Text in the first column continues into the second. " * 6, ":::"],
    "figures": lambda lines: [":::figures", "cols: 2", "caption: Two views of the same map.", "---", f"{IMAGE} | Whole range", f"{IMAGE} | Detail", ":::"],
    "pdf": lambda lines: [":::pdf", f"src: {SAMPLE_PDF.as_posix()}", "pages: 1", ":::"],
    "contents": lambda lines: [*lines, "", "# Introduction", "", "Text.", "", "## Background", "", "Text.", "", "# Method", "", "Text.", "", "# Results", "", "Text."],
    "list-of-figures": lambda lines: [*lines, "", "# Results", "", *[f":::figure\nsrc: {IMAGE}\ncaption: {name}.\nwidth: 30%\n:::\n" for name in ("Growth of the city", "Population by decade", "Mills in 1850")]],
    "list-of-tables": lambda lines: [*lines, "", "# Results", "", *[f":::table\ncaption: {name}.\n---\n| a | b |\n|---|---|\n| 1 | 2 |\n:::\n" for name in ("Mills by town", "Workers by year", "Output in tons")]],
    "appendix": lambda lines: [*lines, "", "The interview was recorded on 3 May and is given here in full."],
}
HEAD = ["title: Preview", "cover: no", "contents: no", "page-numbers: no", "word-count: no", "---", ""]
FIXTURES = HERE / "data" / "previews"


def fixtures():
    found = {}
    for file in sorted(FIXTURES.glob("*.json")):
        found.update(json.loads(file.read_text(encoding="utf-8")))
    return found


def drawn(page, zoom, clip):
    pixmap = page.get_pixmap(matrix=fitz.Matrix(SCALE * zoom, SCALE * zoom), clip=clip)
    return Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)


def crop(pdf):
    with fitz.open(pdf) as doc:
        for page in doc:
            image = drawn(page, 1, None)
            box = ImageChops.difference(image, Image.new("RGB", image.size, "white")).point(lambda v: 255 if v > 18 else 0).getbbox()
            if box:
                break
        else:
            return None
        left, top, right, bottom = max(0, box[0] - PAD), max(0, box[1] - PAD), min(image.width, box[2] + PAD), min(image.height, box[3] + PAD)
        zoom = min(1, (WIDEST - 1) / (right - left))
        bottom = min(bottom, top + CUT / zoom)
        clip = fitz.Rect(left, top, right, bottom) / SCALE
        sharp = min(SHARP * zoom, (FRAME[0] - 1) / (right - left), (FRAME[1] - 1) / (bottom - top))
        return drawn(page, zoom, clip), drawn(page, sharp, clip)


def sample_pdf():
    if SAMPLE_PDF.is_file():
        return
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 96), "Participant consent form", fontsize=20)
    for k, text in enumerate(["I have read the information sheet.", "I understand that I can stop at any time.", "I agree that my answers may be quoted."]):
        page.draw_rect(fitz.Rect(72, 140 + k * 34, 84, 152 + k * 34), color=(0, 0, 0))
        page.insert_text((96, 151 + k * 34), text, fontsize=12)
    page.draw_line((72, 320), (300, 320))
    page.insert_text((72, 336), "Signature", fontsize=10)
    doc.save(str(SAMPLE_PDF))


def plain(text):
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text).lower())


def unprinted(pdf, lines):
    wanted = [found.group(1) for line in lines for part in str(line).split("\n") if (found := re.match(r"\s*caption\s*:\s*(.+)$", part, re.I))]
    if not wanted:
        return []
    with fitz.open(pdf) as doc:
        text = plain(" ".join(page.get_text() for page in doc))
    return [caption for caption in wanted if plain(caption) not in text]


def templates():
    found = json.loads(subprocess.run(["node", "-e", DUMP], cwd=STUDIO, capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    own = fixtures()
    found += [{"id": ident, "lines": None} for ident in own if all(item["id"] != ident for item in found)]
    out = {}
    for template in found:
        ident = template["id"]
        lines = template["lines"] or []
        out[ident] = own[ident] if ident in own else EXTRA[ident](lines) if ident in EXTRA else lines
    return out


def pictures(wanted=()):
    parse.SAMPLE_CAPTIONS.clear()
    sample_pdf()
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        if (FIXTURES / "pics").is_dir():
            shutil.copytree(FIXTURES / "pics", work / "pics")
        for ident, lines in templates().items():
            if ident in SKIP or (wanted and ident not in wanted):
                continue
            essay = work / f"{ident}.txt"
            essay.write_text("\n".join(HEAD + lines) + "\n", encoding="utf-8")
            pdf = work / f"{ident}.pdf"
            try:
                build(str(essay), str(pdf))
                lost = unprinted(pdf, lines)
                made = crop(pdf)
            except BaseException as error:
                yield ident, None, f"{error}".strip() or type(error).__name__
                continue
            if lost:
                yield ident, None, f"the caption {lost[0]!r} was not drawn"
            else:
                yield ident, made, "" if made else "the block drew nothing"


def main():
    wanted = set(sys.argv[1:])
    OUT.mkdir(exist_ok=True)
    make_thumbs.OUT.mkdir(exist_ok=True)
    listed = set(make_thumbs.template_ids())
    made, failed = [], []
    for ident, pair, error in pictures(wanted):
        if not pair:
            failed.append(f"{ident}: {error}")
            continue
        master, picture = pair
        webp_out.save(picture, OUT / f"{ident}.webp", QUALITY)
        if ident in listed:
            webp_out.save(make_thumbs.make(ident, master), make_thumbs.OUT / f"{ident}.webp", make_thumbs.QUALITY)
        made.append(ident)
    print(f"made {len(made)}, failed {len(failed)}")
    for item in failed:
        print(" ", item)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
