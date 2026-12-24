import hashlib
import html
import re
import shutil
import tempfile
from pathlib import Path

import pymupdf

from . import rtltext

JOINED = re.compile(r"[\u0590-\u08FF\u0900-\u109F\u1780-\u17FF\uFB1D-\uFDFF\uFE70-\uFEFF]")
STRIP = 40
KEPT = {}
FIT = "document.fonts.ready.then(() => document.querySelectorAll('.run-mark b').forEach((mark) => { const room = 0.62 * Math.hypot(mark.parentNode.offsetWidth, mark.parentNode.offsetHeight); mark.style.fontSize = Math.min((room / mark.offsetWidth) * 100, 150) + 'pt'; }))"
LOOK = (
    "html,body{margin:0;padding:0;zoom:1;background:transparent!important}"
    ".run{position:relative;box-sizing:border-box;overflow:hidden;break-after:page;font-family:%s;line-height:1.2;text-align:left}"
    ".run-row{display:flex;justify-content:space-between;align-items:baseline;gap:18pt;padding-top:12pt}"
    ".run-row.three{display:grid;grid-template-columns:minmax(0,1fr) fit-content(50%%) minmax(0,1fr)}"
    ".run span{min-width:0;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}"
    ".run span:last-child{text-align:right}"
    ".run-mark b{position:absolute;left:50%%;top:50%%;transform:translate(-50%%,-50%%) rotate(45deg);font-size:100pt;font-weight:400;white-space:nowrap;line-height:1;color:#808080;opacity:0.12}"
)


def simple(text, font):
    return not JOINED.search(text) and all(char.isspace() or font.has_glyph(ord(char)) for char in text)


def row_html(parts, size, tint):
    left, centre, right = (f'<span dir="auto">{html.escape(part)}</span>' for part in parts)
    kind = "run-row three" if parts[1] else "run-row"
    return f'<div class="{kind}" style="font-size:{size}pt;color:{tint}">{left}{centre if parts[1] else ""}{right}</div>'


def sheet_html(pieces, head, faces):
    sizes = sorted({(wide, tall) for _, wide, tall, _ in pieces})
    family = "'EB Arabic',var(--font),Cambria,Georgia,serif" if faces else "var(--font),Cambria,Georgia,serif"
    pages = "".join(f"@page run{index}{{size:{wide}pt {tall}pt;margin:0}}.run{index}{{page:run{index};width:{wide}pt;height:{tall}pt}}" for index, (wide, tall) in enumerate(sizes))
    body = "".join(
        f'<div class="run {kind} run{sizes.index((wide, tall))}">{inner}</div>' for kind, wide, tall, inner in pieces
    )
    return f"{head}<style>{faces}{LOOK % family}{pages}</style></head><body>{body}<script>{FIT}</script></body></html>"


def printed(pieces, head, faces, print_pdf):
    look = hashlib.sha1((head + faces).encode("utf-8")).hexdigest()
    missing = [piece for piece in dict.fromkeys(pieces) if (look, piece) not in KEPT]
    if missing:
        if len(KEPT) > 2000:
            KEPT.clear()
            missing = list(dict.fromkeys(pieces))
        work = Path(tempfile.mkdtemp())
        try:
            page, target = work / "running.html", work / "running.pdf"
            page.write_text(sheet_html(missing, head, faces), encoding="utf-8")
            print_pdf(page, target)
            with pymupdf.open(target) as layer:
                rtltext.fix(layer)
                made = layer.tobytes(garbage=3, deflate=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        KEPT.update({(look, piece): (made, index) for index, piece in enumerate(missing)})
    return [KEPT[look, piece] for piece in pieces]


def draw(doc, rows, marks, margin, src, faces, print_pdf):
    head = src.split("<body", 1)[0].rpartition("</head>")[0]
    pieces = []
    for index, _, parts, size, tint in rows:
        inner = row_html(parts, size, "#%02x%02x%02x" % tuple(round(255 * part) for part in tint))
        wide = round(doc[index].rect.width - 2 * margin, 1)
        pieces.append(("", wide, STRIP, inner))
    for index, text in marks:
        pieces.append(("run-mark", round(doc[index].rect.width, 1), round(doc[index].rect.height, 1), f'<b dir="auto">{html.escape(text)}</b>'))
    opened = {}
    try:
        found = printed(pieces, head, faces, print_pdf)
        for (made, spot), (index, y, *_) in zip(found, [*rows, *((index, None) for index, _ in marks)]):
            if id(made) not in opened:
                opened[id(made)] = pymupdf.open("pdf", made)
            layer, page = opened[id(made)], doc[index]
            target = page.rect
            if y is not None:
                spans = [span for block in layer[spot].get_text("dict")["blocks"] for line in block.get("lines", []) for span in line["spans"]]
                if not spans:
                    continue
                top = y - spans[0]["origin"][1]
                target = pymupdf.Rect(margin, top, page.rect.width - margin, top + STRIP)
            page.show_pdf_page(target, layer, spot, overlay=True)
    finally:
        for layer in opened.values():
            layer.close()
