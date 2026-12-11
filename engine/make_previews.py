import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import fitz
from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent / "studio"
OUT = STUDIO / "previews"
sys.path.insert(0, str(HERE))

from build import build  # noqa: E402

DUMP = """
const fs = require('fs');
const base = new Function(fs.readFileSync('blocks.js', 'utf8') + '; return TEMPLATES')();
const out = base.map((t) => ({ id: t.id, lines: t.lines || null }));
const registerKit = (spec) => spec.kinds.forEach((k) => out.push({ id: k.kind, lines: k.template }));
for (const f of fs.readdirSync('.').filter((f) => /^kit-(?!bundle).*\\.js$/.test(f))) new Function('registerKit', fs.readFileSync(f, 'utf8'))(registerKit);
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


def crop(pdf, target):
    doc = fitz.open(pdf)
    image, box = None, None
    for page in doc:
        pixmap = page.get_pixmap(matrix=fitz.Matrix(4, 4))
        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        box = ImageChops.difference(image, Image.new("RGB", image.size, "white")).point(lambda v: 255 if v > 18 else 0).getbbox()
        if box:
            break
    doc.close()
    if not box:
        return False
    pad = 44
    left, top, right, bottom = max(0, box[0] - pad), max(0, box[1] - pad), min(image.width, box[2] + pad), min(image.height, box[3] + pad)
    picture = image.crop((left, top, right, bottom))
    if picture.width > 2000:
        picture = picture.resize((2000, round(picture.height * 2000 / picture.width)), Image.LANCZOS)
    if picture.height > 2400:
        picture = picture.crop((0, 0, picture.width, 2400))
    picture.save(target, "WEBP", quality=90, method=6)
    return True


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


def main():
    templates = json.loads(subprocess.run(["node", "-e", DUMP], cwd=STUDIO, capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    wanted = set(sys.argv[1:])
    sample_pdf()
    OUT.mkdir(exist_ok=True)
    made, failed = [], []
    own = fixtures()
    templates += [{"id": ident, "lines": None} for ident in own if all(item["id"] != ident for item in templates)]
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        if (FIXTURES / "pics").is_dir():
            shutil.copytree(FIXTURES / "pics", work / "pics")
        for template in templates:
            ident = template["id"]
            if ident in SKIP or (wanted and ident not in wanted):
                continue
            lines = template["lines"] or []
            lines = own[ident] if ident in own else EXTRA[ident](lines) if ident in EXTRA else lines
            essay = work / f"{ident}.txt"
            essay.write_text("\n".join(HEAD + lines) + "\n", encoding="utf-8")
            pdf = work / f"{ident}.pdf"
            try:
                build(str(essay), str(pdf))
                if crop(pdf, OUT / f"{ident}.webp"):
                    made.append(ident)
                else:
                    failed.append(ident)
            except BaseException as error:
                failed.append(f"{ident}: {error}")
    print(f"made {len(made)}, failed {len(failed)}")
    for item in failed:
        print(" ", item)


if __name__ == "__main__":
    main()
