import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(HERE))

from lib.parse import compile_text  # noqa: E402

SHOTS = Path(r"C:\Users\radwa\Documents\IB Diploma\Tools\Manicule iPad\app\shots\413-cap")
PICTURE = HERE / "demo" / "Demo Essay" / "images" / "watt-engine.jpg"
SIDES = ("above", "below", "left", "right")
HEAD = "title: Sides\ncover: no\ncontents: no\n---\n\n# One\n\nSome text before the blocks.\n\n"
GRID = "---\n| Year | Output | Mills |\n|---|---|---|\n| 1780 | 12 | 3 |\n| 1800 | 40 | 9 |\n| 1820 | 95 | 21 |\n"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def figure(side, width="50%", extra=""):
    return f":::figure\nsrc: watt.jpg\nwidth: {width}\ncaption: Engine {side} caption.\nsource: Museum {side}\ncaption-side: {side}\n{extra}:::\n\n"


def table(side):
    return f":::table\ncaption: Table {side} caption.\nsource: Records {side}\ncaption-side: {side}\n{GRID}:::\n\n"


def chart(side):
    return f":::chart\ntype: bar\nx: Year\ncaption: Chart {side} caption.\ncaption-side: {side}\n{GRID}:::\n\n"


def folder_with(text):
    folder = Path(tempfile.mkdtemp(prefix="manicule-sides-"))
    shutil.copy(PICTURE, folder / "watt.jpg")
    doc = folder / "doc.txt"
    doc.write_text(text, encoding="utf-8")
    return doc


def compiled(text):
    doc = folder_with(text)
    compiler, _, body, _, report = compile_text(doc, text, False)
    return compiler, body, report


def figures(body):
    return re.findall(r"<figure\b[^>]*>.*?</figure>", body, re.S)


def notes(report):
    return [str(item) for item in getattr(report, "warnings", []) + getattr(report, "errors", [])]


def test_every_side_places_the_caption_in_the_html():
    for side in SIDES:
        _, body, report = compiled(HEAD + figure(side) + table(side) + chart(side))
        found = figures(body)
        check(len(found) == 3, f"{side}: three figures: {len(found)}")
        check(not [n for n in notes(report) if "caption-side" in n], f"{side}: caption-side is a known option: {notes(report)}")
        for html in found:
            cap = html.index('class="cap"')
            if side in ("left", "right"):
                check(f"cap-side cap-{side}" in html, f"{side}: the figure is marked: {html[:200]}")
                column, block = html.index('class="cap-col"'), html.index('class="cap-blk"')
                check((column < block) == (side == "left"), f"{side}: the caption column sits on the {side}: {html[:300]}")
                source = html.find('class="src"')
                check(source == -1 or column < source < (block if side == "left" else len(html)), f"{side}: the source stays with the caption: {html[:400]}")
            else:
                inner = html[html.index(">") + 1 :].lstrip()
                check(inner.startswith("<figcaption") == (side == "above"), f"{side}: the caption sits {side} the block: {html[:300]}")
                check(cap > 0, f"{side}: the caption is printed")


def test_defaults_stay_as_before():
    _, body, _ = compiled(HEAD + ":::figure\nsrc: watt.jpg\ncaption: Plain.\n:::\n\n:::table\ncaption: Plain table.\n" + GRID + ":::\n")
    fig, tbl = figures(body)
    check("cap-" not in fig and fig.index('class="cap"') > fig.index("<img"), "figures keep their caption below by default")
    check("cap-" not in tbl and tbl.index('class="cap"') < tbl.index("<table"), "tables keep their caption above by default")


def test_the_document_default_moves_every_caption():
    _, body, _ = compiled(
        HEAD.replace("contents: no\n", "contents: no\ncaption-side: right\n")
        + figure("below").replace("caption-side: below\n", "")
        + table("x").replace("caption-side: x\n", "")
    )
    check(all("cap-right" in html for html in figures(body)), "a document-wide caption-side moves every caption")
    _, body, _ = compiled(HEAD.replace("contents: no\n", "contents: no\ncaption-side: left\n") + figure("above"))
    check("cap-above" in figures(body)[0], "a block's own caption-side wins over the document default")


def test_full_width_wrapped_and_code_fall_back_below():
    _, body, report = compiled(
        HEAD + figure("left", "100%") + figure("right", "40%", "wrap: left\n") + ":::code python\ncaption: Code.\ncaption-side: left\n---\nprint(1)\n:::\n"
    )
    found = figures(body)
    check("cap-below" in found[0] and "cap-pair" not in found[0], f"a full width block takes its caption below: {found[0][:200]}")
    check("cap-below" in found[1] and "cap-pair" not in found[1], f"a wrapped block takes its caption below: {found[1][:200]}")
    check("cap-pair" not in body.split("print")[0].split(found[1])[-1], "code listings never take a side caption")
    _, _, report = compiled(HEAD + figure("middle"))
    check([n for n in notes(report) if "caption-side must be one of" in n], f"an unknown side is reported: {notes(report)}")


def test_side_block_keeps_its_width_up_to_the_room_left():
    _, body, _ = compiled(HEAD + figure("left", "50%") + figure("right", "86%") + table("left"))
    small, big, tbl = figures(body)
    check('class="cap-blk" style="width:50%"' in small, f"a small picture keeps its width: {small[:300]}")
    check('class="cap-blk" style="width:68%"' in big, f"a large picture shrinks to the room beside the caption: {big[:300]}")
    check('class="cap-blk" style="width:68%"' in tbl and "width:100%" in tbl, f"a table fills the room beside the caption: {tbl[:300]}")


LABELS = HEAD.replace("contents: no\n", "contents: no\nlist-of-figures: yes\nlist-of-tables: yes\n") + "See @fig:plain and @fig:two.\n\n" + (
    ":::figure\nsrc: watt.jpg\nwidth: 40%\ncaption: First.\n:::\n\n"
    ":::figure\nsrc: watt.jpg\nwidth: 40%\ncaption: Caffeine.\ncaption-label: none\nid: plain\n:::\n\n"
    ":::figure\nsrc: watt.jpg\nwidth: 40%\ncaption: Second.\nid: two\n:::\n\n"
    ":::figure\nsrc: watt.jpg\nwidth: 40%\ncaption: Beside.\ncaption-label: off\ncaption-side: left\n:::\n\n"
    ":::table\ncaption: Plain table.\ncaption-label: none\n" + GRID + ":::\n\n"
    ":::table\ncaption: Counted table.\n" + GRID + ":::\n\n"
)


def caps(body):
    return [re.sub(r"<[^>]+>", "", cap).strip() for cap in re.findall(r'<figcaption class="cap">.*?</figcaption>', body)]


def test_unlabelled_captions_take_no_number():
    compiler, body, report = compiled(LABELS)
    check(caps(body) == ["Figure 1: First.", "Caffeine.", "Figure 2: Second.", "Beside.", "Plain table.", "Table 1: Counted table."], f"labels and numbers: {caps(body)}")
    check([label for label, _, _ in compiler.lists["fig"]] == ["Figure 1", "Figure 2"], f"unlabelled figures stay out of the list of figures: {compiler.lists['fig']}")
    check([label for label, _, _ in compiler.lists["tbl"]] == ["Table 1"], f"unlabelled tables stay out of the list of tables: {compiler.lists['tbl']}")
    refs = re.findall(r'<a class="xref"[^>]*>(.*?)</a>', body)
    check(refs == ["Caffeine", "Figure 2"], f"a reference to an unlabelled figure shows its caption: {refs}")
    check([n for n in notes(report) if "@fig:plain" in n and "without a number" in n], f"the reference is reported: {notes(report)}")
    check("cap-left" in figures(body)[3] and "cap-col" in figures(body)[3], "an unlabelled caption still takes its side")
    _, body, _ = compiled(LABELS.replace("contents: no\n", "contents: no\ncaption-label: none\n").replace("caption: Second.\n", "caption: Second.\ncaption-label: show\n"))
    check(caps(body) == ["First.", "Caffeine.", "Figure 1: Second.", "Beside.", "Plain table.", "Counted table."], f"the document default hides labels and a block can bring its own back: {caps(body)}")
    _, _, report = compiled(HEAD + ":::figure\nsrc: watt.jpg\ncaption: X.\ncaption-label: maybe\n:::\n")
    check([n for n in notes(report) if "caption-label must be" in n], f"a wrong value is reported: {notes(report)}")


def test_check_reports_a_reference_to_an_unlabelled_block():
    from lib import checks

    doc = folder_with(LABELS)
    texts = [item["text"] for item in checks.run(doc, doc.read_text(encoding="utf-8"))["findings"]]
    found = [text for text in texts if "@fig:plain" in text]
    check(len(found) == 1 and "without a number" in found[0], f"Check shows one short message: {found} {texts}")


def test_pdf_and_word_drop_the_label():
    import pymupdf

    doc, pdf = built_pdf(LABELS)
    with pymupdf.open(pdf) as book:
        words = " ".join(page.get_text() for page in book)
    flat = " ".join(words.split())
    check("Figure 1: First." in flat and "Figure 2: Second." in flat and "Table 1: Counted table." in flat, f"labelled captions keep their numbers: {flat[:400]}")
    for text in ("Caffeine.", "Beside.", "Plain table."):
        at = flat.find(text)
        check(at >= 0 and not re.search(r"(Figure|Table) \d+:\s*$", flat[max(0, at - 14) : at]), f"{text} prints without a label")
    check("See Caffeine and Figure 2." in flat, f"the reference reads as the caption text: {flat[:200]}")
    xml = word_xml(LABELS)
    fields = re.findall(r"SEQ (Table|Figure) \\\* ARABIC", xml)
    check(fields == ["Figure", "Figure", "Table"], f"Word numbers only labelled captions: {fields}")
    paragraphs = [re.sub(r"<[^>]+>", "", part) for part in re.findall(r'<w:p\b(?:(?!</w:p>).)*?<w:pStyle w:val="Caption"/>.*?</w:p>', xml, re.S)]
    for text in ("Caffeine.", "Beside.", "Plain table."):
        check(any(item.strip() == text for item in paragraphs), f"Word prints {text} on its own: {paragraphs}")


def built_pdf(text):
    doc = folder_with(text)
    pdf = doc.with_suffix(".pdf")
    run = subprocess.run([sys.executable, str(ENGINE / "build.py"), str(doc), str(pdf)], capture_output=True, text=True, timeout=240)
    check(run.returncode == 0 and pdf.exists(), f"the PDF builds: {run.stderr[-600:]}")
    return doc, pdf


def test_pdf_puts_each_caption_on_its_side():
    import pymupdf

    _, pdf = built_pdf(HEAD + "".join(figure(side) + "Between.\n\n" for side in SIDES) + "".join(table(side) for side in SIDES))
    with pymupdf.open(pdf) as doc:
        for side in SIDES:
            found = None
            for page in doc:
                hits = page.search_for(f"Engine {side} caption")
                if hits:
                    found = (page, hits[0])
                    break
            check(found, f"{side}: the figure caption is printed")
            page, cap = found
            pictures = [rect for info in page.get_image_info() for rect in [pymupdf.Rect(info["bbox"])] if rect.width > 50]
            pic = min(pictures, key=lambda rect: min(abs(rect.y0 - cap.y0), abs(rect.y1 - cap.y1), abs(rect.y0 - cap.y1), abs(rect.y1 - cap.y0)))
            if side == "above":
                check(cap.y1 <= pic.y0 + 1, f"above: the caption sits over the picture: {cap} {pic}")
            elif side == "below":
                check(cap.y0 >= pic.y1 - 1, f"below: the caption sits under the picture: {cap} {pic}")
            elif side == "left":
                check(cap.x1 <= pic.x0 + 1 and abs(cap.y0 - pic.y0) < 14, f"left: the caption sits beside the picture, at its top: {cap} {pic}")
            else:
                check(cap.x0 >= pic.x1 - 1 and abs(cap.y0 - pic.y0) < 14, f"right: the caption sits beside the picture, at its top: {cap} {pic}")
            source = page.search_for(f"Museum {side}")
            check(source and (source[0].x0 >= cap.x0 - 30 if side in ("left", "right") else True), f"{side}: the source follows the caption: {source}")
        for side in ("left", "right"):
            page = next(page for page in doc if page.search_for(f"Table {side} caption"))
            cap = page.search_for(f"Table {side} caption")[0]
            cell = page.search_for("1820")[-1] if side == "left" else page.search_for("1820")[0]
            year = [rect for rect in page.search_for("1820") if abs(rect.y0 - cap.y0) < 60] or [cell]
            check((cap.x1 < year[0].x0) if side == "left" else (cap.x0 > year[0].x1), f"{side}: the table caption sits {side} of the table: {cap} {year}")


def word_xml(text):
    from lib import docx_export

    doc = folder_with(text)
    out = doc.with_suffix(".docx")
    docx_export.export(doc, out)
    return zipfile.ZipFile(out).read("word/document.xml").decode("utf-8")


def test_word_puts_each_caption_on_its_side():
    for side in SIDES:
        xml = word_xml(HEAD + figure(side) + table(side) + chart(side))
        body = xml.split("<w:body>")[1]
        for name in ("Engine", "Table", "Chart"):
            at = body.index(f"{name} {side} caption")
            if side in ("left", "right"):
                from lxml import etree

                w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
                tree = etree.fromstring(xml.encode("utf-8"))
                para = next(p for p in tree.iter(f"{w}p") if f"{name} {side} caption" in "".join(p.itertext()))
                cell = next((a for a in para.iterancestors() if a.tag == f"{w}tc"), None)
                check(cell is not None, f"{side}: Word sets the {name.lower()} caption in a side table")
                cells = [c for c in cell.getparent() if c.tag == f"{w}tc"]
                holder = cells.index(cell)
                check(
                    holder == (0 if side == "left" else len(cells) - 1), f"{side}: the {name.lower()} caption is in the {side} cell ({holder} of {len(cells)})"
                )
                check(cell.find(f"{w}tcPr/{w}vAlign").get(f"{w}val") == "top", f"{side}: the caption is aligned to the top")
                other = cells[-1] if side == "left" else cells[0]
                check(len(other.findall(f".//{w}drawing")) + len(other.findall(f".//{w}tbl")) == 1, f"{side}: the {name.lower()} sits in the other cell")
            else:
                drawings = [found.start() for found in re.finditer(r"<w:drawing>", body)]
                spot = {"Engine": drawings[0], "Chart": drawings[-1], "Table": body.find("<w:tbl>")}[name]
                before = at < spot
                check(before == (side == "above"), f"{side}: Word puts the {name.lower()} caption {side} the block")


def test_word_side_figures_print_without_their_caption_twice():
    xml = word_xml(HEAD + chart("left") + chart("right"))
    for side in ("left", "right"):
        check(xml.count(f"Chart {side} caption") == 1, f"{side}: the caption is written once")


def app_tests():
    from e2e import App

    def size(app, width, height, scale):
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})
        time.sleep(0.6)

    def spot_of(app, code):
        return app.js(
            f"(() => {{ const el = {code}; if (!el) return null; el.scrollIntoView({{ block: 'nearest' }}); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"
        )

    def open_block(app, kind):
        for _ in range(5):
            app.settled(60)
            spot = app.js(f"""(() => {{
              const e = FLOW.map.filter((item) => item && item.kind === '{kind}')[0];
              const dom = FLOW.editor.view.nodeDOM(e.offset);
              dom.scrollIntoView({{ block: 'center', behavior: 'instant' }});
              const crop = dom.querySelector('.fb-crop') || dom;
              const r = crop.getBoundingClientRect();
              return [r.left + r.width * 0.55, r.top + r.height * 0.45];
            }})()""")
            time.sleep(0.4)
            app.browser.click(*spot)
            try:
                app.wait(f"!!S.panel && S.panel.range.kind === '{kind}' && !!document.querySelector('#panel .cap-sides')", 8, f"the {kind} panel")
                time.sleep(0.6)
                return
            except AssertionError:
                continue
        raise AssertionError(f"the {kind} panel did not open")

    def pick_side(app, kind, side):
        open_block(app, kind)
        check(app.js("document.querySelector('#panel .cap-ctl').classList.contains('on')"), f"{kind}: the side control shows while the caption is on")
        spot = spot_of(app, f"document.querySelector('#panel .cap-sides button[aria-label=\"{side.title()}\"]')")
        check(spot, f"{kind}: the {side} button is there")
        app.browser.click(*spot)
        natural = "above" if kind == "table" else "below"
        if side == natural:
            app.wait(
                (
                    "!/caption-side\\s*:/.test(S.source.split('src: images/coalbrookdale.jpg')[1].split(':::')[0])"
                    if kind == "figure"
                    else "!/caption-side\\s*:/.test(S.source.split('src: data/population.csv')[1].split(':::')[0])"
                ),
                10,
                f"{kind}: the default side to clear the key",
            )
        else:
            app.wait(f"/caption-side: {side}/.test(S.source)", 10, f"{kind}: caption-side {side} in the document")
        app.js("deselect(); 0")
        time.sleep(0.3)
        app.settled(90)
        app.wait(
            f"(() => {{ const e = FLOW.map.filter((item) => item && item.kind === '{kind}')[0]; const dom = FLOW.editor.view.nodeDOM(e.offset); return !dom.querySelector('.fb-stale') && !!dom.querySelector(':scope > .fb-cap'); }})()",
            30,
            "the block to redraw",
        )
        time.sleep(0.8)
        return app.js(f"""(() => {{
          const e = FLOW.map.filter((item) => item && item.kind === '{kind}')[0];
          const dom = FLOW.editor.view.nodeDOM(e.offset);
          dom.scrollIntoView({{ block: 'center', behavior: 'instant' }});
          const zone = dom.querySelector(':scope > .fb-cap');
          const crop = dom.querySelector('.fb-crop');
          const z = zone.getBoundingClientRect();
          const c = crop.getBoundingClientRect();
          return {{ side: zone.dataset.side, z: [z.left, z.top, z.right, z.bottom], c: [c.left, c.top, c.right, c.bottom], box: [Math.max(0, c.left - 30), Math.max(0, c.top - 40), c.width + 60, c.height + 80] }};
        }})()""")

    def shot(app, name, box):
        SHOTS.mkdir(parents=True, exist_ok=True)
        time.sleep(0.5)
        clip = {"x": box[0], "y": box[1], "width": box[2], "height": min(box[3], app.js("innerHeight") - box[1]), "scale": 1}
        data = app.browser.send("Page.captureScreenshot", {"format": "png", "clip": clip})["data"]
        (SHOTS / name).write_bytes(base64.b64decode(data))

    def zone_fits(found, side, what):
        z, c = found["z"], found["c"]
        width = c[2] - c[0]
        check(found["side"] == side, f"{what}: the caption zone follows the side: {found}")
        if side == "left":
            check(abs(z[0] - c[0]) < 4 and z[2] - z[0] < width * 0.32, f"{what}: the zone covers the left column: {found}")
        elif side == "right":
            check(abs(z[2] - c[2]) < 4 and z[2] - z[0] < width * 0.32, f"{what}: the zone covers the right column: {found}")
        elif side == "above":
            check(abs(z[1] - found["c"][1]) < 12, f"{what}: the zone sits at the top: {found}")
        else:
            check(abs(z[3] - c[3]) < 14, f"{what}: the zone sits at the bottom: {found}")

    def test_write_follows_every_side(app):
        app.fresh()
        try:
            size(app, 1700, 1000, 1.5)
            for side in ("left", "right", "above", "below"):
                found = pick_side(app, "figure", side)
                zone_fits(found, side, f"figure {side}")
                shot(app, f"cap-write-figure-{side}-1700.png", found["box"])
            for side in ("left", "right", "below", "above"):
                found = pick_side(app, "table", side)
                zone_fits(found, side, f"table {side}")
                shot(app, f"cap-write-table-{side}-1700.png", found["box"])
            size(app, 1280, 720, 1)
            for side in ("right", "left"):
                found = pick_side(app, "figure", side)
                zone_fits(found, side, f"figure {side} at 1280")
                shot(app, f"cap-write-figure-{side}-1280.png", found["box"])
            check(app.errors() == "[]", f"page errors: {app.errors()}")
        finally:
            size(app, 1280, 760, 1)

    def test_side_control_hides_with_the_caption(app):
        app.fresh()
        try:
            size(app, 1700, 1000, 1.5)
            open_block(app, "figure")
            shot(
                app,
                "cap-panel-on-1700.png",
                app.js(
                    "(() => { const r = document.querySelector('#panel').getBoundingClientRect(); return [r.left, r.top, r.width, Math.min(r.height, 700)]; })()"
                ),
            )
            spot = spot_of(app, "document.querySelector('#panel .cap-switch input[type=checkbox]')")
            app.browser.click(*spot)
            app.wait("!document.querySelector('#panel .cap-ctl').classList.contains('on')", 5, "the side control to hide")
            check(app.js("document.querySelector('#panel .cap-sides').inert"), "the hidden side control is out of the tab order")
            time.sleep(0.6)
            check(
                app.js("getComputedStyle(document.querySelector('#panel .cap-sides')).visibility") == "hidden",
                "the side control is hidden while the caption is off",
            )
            app.browser.click(*spot)
            app.wait("document.querySelector('#panel .cap-ctl').classList.contains('on')", 5, "the side control to come back")
        finally:
            size(app, 1280, 760, 1)

    def test_label_chip_turns_the_label_off_and_on(app):
        app.fresh()
        try:
            size(app, 1700, 1000, 1.5)
            open_block(app, "figure")
            chip = "document.querySelector('#panel .cap-label')"
            check(app.js(f"{chip}.classList.contains('on') && {chip}.textContent === 'Figure 1:'"), f"the label reads Figure 1: while it is on: {app.js(chip + '.textContent')}")
            seat = app.js(
                f"(() => {{ const c = {chip}.getBoundingClientRect(); const a = document.querySelector('#panel .cap-field textarea'); const r = a.getBoundingClientRect(); return {{ inside: c.left >= r.left && c.right <= r.right && c.top >= r.top && c.bottom <= r.bottom, indent: parseFloat(getComputedStyle(a).textIndent), width: c.width, gap: c.top - r.top }}; }})()"
            )
            check(seat["inside"] and seat["indent"] >= seat["width"] and 0 < seat["gap"] < 20, f"the label sits inside the caption field as its first words: {seat}")
            app.browser.click(*spot_of(app, chip))
            app.wait("/caption-label: none/.test(S.source)", 10, "caption-label: none in the document")
            check(not app.js(f"{chip}.classList.contains('on')"), "the chip shows the label is off")
            time.sleep(0.4)
            shot(app, "cap-label-chip-off-1700.png", app.js("(() => { const r = document.querySelector('#panel').getBoundingClientRect(); return [r.left, r.top, r.width, Math.min(r.height, 700)]; })()"))
            app.js("deselect(); 0")
            app.settled(90)
            time.sleep(0.8)
            box = app.js("(() => { const e = FLOW.map.filter((item) => item && item.kind === 'figure')[0]; const dom = FLOW.editor.view.nodeDOM(e.offset); dom.scrollIntoView({ block: 'center', behavior: 'instant' }); const c = dom.querySelector('.fb-crop').getBoundingClientRect(); return [Math.max(0, c.left - 30), Math.max(0, c.top - 40), c.width + 60, c.height + 80]; })()")
            shot(app, "cap-write-unlabelled-1700.png", box)
            check(app.js("(() => { const r = S.ranges.find((x) => (linesOf(x) || []).join('\\n').includes('id: coalbrookdale')); return !!r; })()"), "the figure is still there")
            open_block(app, "figure")
            app.browser.click(*spot_of(app, chip))
            app.wait("!/caption-label:/.test(S.source)", 10, "the label key to go away")
            check(app.js(f"{chip}.classList.contains('on')"), "the chip shows the label is on again")
            check(app.errors() == "[]", f"page errors: {app.errors()}")
        finally:
            size(app, 1280, 760, 1)

    return [test_write_follows_every_side, test_side_control_hides_with_the_caption, test_label_chip_turns_the_label_off_and_on]


TESTS = [
    test_every_side_places_the_caption_in_the_html,
    test_defaults_stay_as_before,
    test_the_document_default_moves_every_caption,
    test_full_width_wrapped_and_code_fall_back_below,
    test_side_block_keeps_its_width_up_to_the_room_left,
    test_pdf_puts_each_caption_on_its_side,
    test_unlabelled_captions_take_no_number,
    test_check_reports_a_reference_to_an_unlabelled_block,
    test_pdf_and_word_drop_the_label,
    test_word_puts_each_caption_on_its_side,
    test_word_side_figures_print_without_their_caption_twice,
]


def main():
    words = sys.argv[1:]
    failed = passed = 0
    for test in TESTS:
        if words and not any(word in test.__name__ for word in words):
            continue
        started = time.time()
        try:
            test()
            passed += 1
            print(f"  pass  {test.__name__[5:]}  ({time.time() - started:.1f}s)", flush=True)
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {test.__name__[5:]}  {error}", flush=True)
    live = [test for test in app_tests() if not words or any(word in test.__name__ for word in words)]
    if live:
        from e2e import App

        app = App()
        try:
            for test in live:
                started = time.time()
                try:
                    test(app)
                    passed += 1
                    print(f"  pass  {test.__name__[5:]}  ({time.time() - started:.1f}s)", flush=True)
                except Exception as error:
                    failed += 1
                    print(f"  FAIL  {test.__name__[5:]}  {error}", flush=True)
        finally:
            app.close()
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
