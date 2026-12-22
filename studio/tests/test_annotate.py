import io
import json
import sys
import threading
import time
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, open_think

STUDIO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(STUDIO))
sys.path.insert(0, str(STUDIO.parent / "engine"))

import annotate  # noqa: E402
import capture  # noqa: E402

RED = (0xE5, 0x48, 0x4D)
PASSAGE = "The railway did not follow the city. The city followed the railway."
PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Feeding the Victorian City</title>
<style>body{font:18px/1.6 Georgia,serif;margin:0}header{position:fixed;top:0;left:0;right:0;height:60px;background:#222;color:#fff}main{max-width:640px;margin:90px auto}</style></head>
<body><header>Masthead that should never cover the passage</header><main><h1>Feeding the Victorian City</h1>
<p>Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua.</p>
<div style="height:1100px"></div>
<p>Within a decade of the Liverpool and Manchester opening, the pattern of urban growth had begun to change. The evidence suggests the opposite.
<span style="background:#00ff00">The railway did not follow the city. The city followed the railway.</span> Wherever a junction was placed, markets gathered around it.</p>
<p>Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.</p>
<div style="height:900px"></div></main></body></html>"""
MARKS = [
    {"kind": "highlight", "color": "#ffd23f", "x": 10.25, "y": 20, "w": 120.05, "h": 18},
    {"kind": "box", "color": "#E5484D", "x": 200, "y": 40, "w": -80, "h": 30, "line": 3},
    {"kind": "arrow", "color": "#3e63dd", "x1": 5, "y1": 5, "x2": 90.15, "y2": 61.35, "line": 4},
    {"kind": "text", "color": "#1c2024", "x": 30, "y": 90, "size": 16, "text": "  Look  <here> & 'now'  "},
]


def picture(path, width=320, height=160, colour=(255, 255, 255)):
    from PIL import Image

    Image.new("RGB", (width, height), colour).save(path)
    return path


def test_marks_are_cleaned(app):
    kept = annotate.clean(MARKS + [{"kind": "oval"}, {"kind": "box", "x": 1, "y": 1, "w": 1, "h": 40}, {"kind": "text", "x": 0, "y": 0, "text": "   "}, "junk"], 320, 160)
    check([mark["kind"] for mark in kept] == ["highlight", "box", "arrow", "text"], f"unknown, tiny or empty marks should be dropped: {kept}")
    box = kept[1]
    check(box["x"] == 120 and box["w"] == 80 and box["color"] == "#e5484d", f"a box drawn right to left should be stored left to right: {box}")
    check(kept[3]["text"] == "Look <here> & 'now'", f"captions should be tidied, not escaped in storage: {kept[3]}")
    bad = annotate.clean([{"kind": "arrow", "x1": 0, "y1": 0, "x2": 50, "y2": 50, "color": "url(#x)"}], 320, 160)
    check(bad[0]["color"] == annotate.RED, f"colours must be plain hex: {bad}")
    many = annotate.clean([{"kind": "highlight", "x": 0, "y": 0, "w": 10, "h": 10}] * 500, 320, 160)
    check(len(many) == annotate.LIMIT, "the number of marks should be capped")


def test_marked_pictures_keep_the_original_and_save_in_place(app):
    folder = app.temp / "mark-files"
    (folder / "images").mkdir(parents=True, exist_ok=True)
    essay = folder / "Essay.txt"
    essay.write_text("# Essay\n", encoding="utf-8")
    original = picture(folder / "images" / "shot.png")
    before = original.read_bytes()
    made = annotate.save(essay, "images/shot.png", MARKS)
    check(made["src"] == "images/shot.marked.svg", f"marked pictures should sit beside their original: {made}")
    check(original.read_bytes() == before, "the original picture must never change")
    found = annotate.load(essay, made["src"])
    check(found["marks"] == annotate.clean(MARKS, 320, 160) and found["width"] == 320 and found["base"] == "images/shot.png", f"marks should load back exactly: {found}")
    check(found["image"].startswith("data:image/png;base64,"), "the marked file should carry its own picture")
    again = annotate.save(essay, made["src"], MARKS[:1])
    check(again["src"] == made["src"] and len(annotate.load(essay, made["src"])["marks"]) == 1, "editing a marked picture should save in place")
    second = annotate.save(essay, "images/shot.png", MARKS[:2])
    check(second["src"] == "images/shot-2.marked.svg", f"a fresh mark-up of the original must not overwrite another figure's marks: {second}")
    (folder / "Essay.evidence").mkdir()
    picture(folder / "Essay.evidence" / "e1.png")
    snap = annotate.save(essay, "Essay.evidence/e1.png", MARKS, "Rail Review passage")
    check(snap["src"] == "assets/rail-review-passage.marked.svg", f"snapshots should leave the evidence folder for assets: {snap}")
    for wrong in ("../outside.png", "C:/Windows/win.ini", "/etc/passwd", "images/missing.png", "Essay.txt"):
        try:
            annotate.save(essay, wrong, MARKS)
        except ValueError:
            continue
        raise AssertionError(f"{wrong} should be refused")


def test_snapshot_marks_point_at_the_passage(app):
    lines = [(400, 100, 980, 140), (180, 150, 700, 190)]
    marks = annotate.snapshot_marks(lines, 1200, 300, 2)
    kinds = [mark["kind"] for mark in marks]
    check(kinds == ["highlight", "highlight", "box", "arrow"], f"a snapshot should mark each line, box the passage and point at it: {kinds}")
    box, arrow = marks[2], marks[3]
    check(box["x"] <= 180 and box["x"] + box["w"] >= 980 and box["y"] <= 100 and box["y"] + box["h"] >= 190, f"the box should hold every line: {box}")
    check(arrow["x2"] <= box["x"] and box["y"] <= arrow["y2"] <= box["y"] + box["h"] and 0 <= arrow["x1"] < arrow["x2"], f"the arrow should point at the box from the margin: {arrow}")
    narrow = annotate.snapshot_marks([(4, 120, 300, 150)], 400, 300, 2)
    check(all(0 <= value <= 400 for mark in narrow if mark["kind"] == "arrow" for value in (mark["x1"], mark["x2"])), f"the arrow must stay inside the picture: {narrow}")


def test_browser_and_file_draw_the_same_marks(app):
    app.fresh()
    kept = annotate.clean(MARKS, 320, 160)
    drawn = app.js(f"annotateMarkup({json.dumps(kept)})")
    check(drawn == annotate.markup(kept), f"the editor and the saved file should draw identical marks:\n{drawn}\n{annotate.markup(kept)}")


def test_marked_figures_print_as_vectors_and_reach_word(app):
    import build
    import pymupdf
    from lib import docx_export

    folder = app.temp / "mark-print"
    folder.mkdir(parents=True, exist_ok=True)
    picture(folder / "shot.png", 800, 400, (240, 244, 250))
    essay = folder / "Essay.txt"
    marks = [{"kind": "box", "color": "#e5484d", "x": 100, "y": 100, "w": 300, "h": 120, "line": 6}, {"kind": "arrow", "color": "#e5484d", "x1": 600, "y1": 60, "x2": 420, "y2": 150, "line": 6}, {"kind": "text", "color": "#1c2024", "x": 460, "y": 300, "size": 30, "text": "Junction"}]
    made = annotate.save(essay, "shot.png", marks)
    source = f"---\ntitle: Marks\n---\n\n# One\n\nText before.\n\n:::figure\nsrc: {made['src']}\ncaption: Marked\n:::\n"
    essay.write_text(source, encoding="utf-8")
    result = build.studio_build(essay, source, folder / "out.pdf")
    check("pdf" in result or (folder / "out.pdf").is_file(), f"the essay should build: {result.get('errors') or result.get('fatal')}")
    with pymupdf.open(folder / "out.pdf") as doc:
        strokes = [item for page in doc for item in page.get_drawings() if item.get("color") and all(abs(a - b / 255) < 0.03 for a, b in zip(item["color"], RED))]
        fills = [item for page in doc for item in page.get_drawings() if item.get("fill") and all(abs(a - b / 255) < 0.03 for a, b in zip(item["fill"], RED))]
        images = sum(len(page.get_images()) for page in doc)
        words = " ".join(page.get_text() for page in doc)
    check(strokes and fills, f"marks should print as vector strokes and arrow heads, found {len(strokes)} strokes and {len(fills)} fills")
    check(images >= 1, "the marked picture should still carry its image")
    check("Junction" in words, "captions should print as real text")
    word = folder / "out.docx"
    docx_export.export(essay, word)
    with zipfile.ZipFile(word) as bundle:
        media = [name for name in bundle.namelist() if name.startswith("word/media/")]
    check(media, "Word export should keep marked figures as pictures")


def serve_page(folder):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "index.html").write_text(PAGE, encoding="utf-8")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}/"


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def green_box(png):
    from PIL import Image

    with Image.open(io.BytesIO(png)) as image:
        rgb = image.convert("RGB")
        width, height = rgb.size
        pixels = rgb.load()
        found = [(x, y) for y in range(0, height, 2) for x in range(0, width, 2) if pixels[x, y][1] > 200 and pixels[x, y][0] < 60 and pixels[x, y][2] < 60]
    xs, ys = [x for x, _ in found], [y for _, y in found]
    return (min(xs), min(ys), max(xs), max(ys)) if found else None


def test_web_snapshot_marks_the_exact_passage(app):
    server, url = serve_page(app.temp / "site")
    try:
        app.fresh()
        entry = capture.source_quote(app.essay, {"ref": "@rail", "url": url, "title": "Feeding the Victorian City", "text": PASSAGE})
        reply = app.js(f"api('/api/capture_web_snapshot', {{ path: S.path, id: {json.dumps(entry['id'])} }})")
        check(reply and not reply.get("error"), f"the snapshot should work: {reply}")
        found = reply["evidence"]
        png = (app.essay.parent / found["png"]).read_bytes()
        check(png.startswith(capture.PNG), "the snapshot should be stored with the evidence")
        width, height = found["size"]
        check(width >= 1000 and height < 900, f"the snapshot should be a sharp crop around the passage, not the page: {found['size']}")
        green = green_box(png)
        lights = [mark for mark in found["marks"] if mark["kind"] == "highlight"]
        check(green and lights, f"the passage should be in the picture and highlighted: {green}, {found['marks']}")
        x0, y0 = min(mark["x"] for mark in lights), min(mark["y"] for mark in lights)
        x1, y1 = max(mark["x"] + mark["w"] for mark in lights), max(mark["y"] + mark["h"] for mark in lights)
        check(all(abs(a - b) <= 6 for a, b in zip((x0, y0, x1, y1), green)), f"highlights should sit exactly on the passage: {(x0, y0, x1, y1)} vs {green}")
        check([mark["kind"] for mark in found["marks"]].count("box") == 1 and any(mark["kind"] == "arrow" for mark in found["marks"]), "a snapshot should box the passage and point at it")
        from PIL import Image

        with Image.open(io.BytesIO(png)) as image:
            dark = sum(image.convert("L").crop((0, 0, image.width, 12)).histogram()[:60])
        check(dark < image.width, "fixed headers should be hidden so they never cover the passage")
        missing = app.js(f"api('/api/capture_web_snapshot', {{ path: S.path, id: {json.dumps(capture.source_quote(app.essay, {'url': url, 'text': 'Words that are nowhere on this page at all'})['id'])} }})")
        check("not found" in str(missing.get("error", "")), f"a passage that is not on the page should say so: {missing}")
    finally:
        server.shutdown()


def editor_point(app, x, y):
    return app.js(f"(() => {{ const r = document.querySelector('.an-frame').getBoundingClientRect(); return [r.left + r.width * {x}, r.top + r.height * {y}]; }})()")


def drag(app, start, end, steps=8):
    mouse = app.browser.send
    mouse("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": start[0], "y": start[1]})
    mouse("Input.dispatchMouseEvent", {"type": "mousePressed", "x": start[0], "y": start[1], "button": "left", "buttons": 1, "clickCount": 1})
    for step in range(1, steps + 1):
        k = step / steps
        mouse("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": start[0] + (end[0] - start[0]) * k, "y": start[1] + (end[1] - start[1]) * k, "button": "left", "buttons": 1})
        time.sleep(0.02)
    mouse("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": end[0], "y": end[1], "button": "left", "buttons": 0, "clickCount": 1})
    time.sleep(0.1)


def figure_spot(app):
    return app.js(
        """(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'figureBlock' && /src:\\s*images\\//.test(n.attrs.src)) at = p; });
        if (at === null) return null; const dom = FLOW.editor.view.nodeDOM(at); const s = document.querySelector('#scroll');
        s.scrollTop += dom.getBoundingClientRect().top - s.getBoundingClientRect().top - 200; return at; })()"""
    )


def test_figures_are_marked_up_in_place(app):
    app.fresh()
    at = figure_spot(app)
    if at is None:
        app.js("(() => { const ed = FLOW.editor; ed.commands.setTextSelection(ed.state.doc.content.size - 1); flowInsertBlocks([':::figure', 'src: images/manchester.jpg', 'caption: Manchester', ':::'], 'figure'); })()")
        app.settled()
        at = figure_spot(app)
    check(at is not None, "the demo essay should have a picture figure")
    time.sleep(0.4)
    app.js(f"FLOW.editor.chain().setNodeSelection({at}).run()")
    check(app.js(f"!FLOW.editor.view.nodeDOM({at}).querySelector('.fb-mark').hidden"), "picture figures should offer Mark up on their block bar")
    app.js(f"annotateFigure({at})")
    app.wait("!!document.querySelector('.an-back .an-frame img') && document.querySelector('.an-frame img').complete && document.querySelector('.an-frame').getBoundingClientRect().width > 100", 15, "the mark-up sheet")
    time.sleep(0.5)
    check(app.js("AN.open.state.tool") == "arrow", "a fresh picture should start with the arrow tool")
    drag(app, editor_point(app, 0.7, 0.2), editor_point(app, 0.45, 0.5))
    app.browser.click(*app.js("(() => { const r = document.querySelector('.an-tool[data-tool=box]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"))
    drag(app, editor_point(app, 0.2, 0.3), editor_point(app, 0.5, 0.7))
    app.browser.click(*app.js("(() => { const r = document.querySelector('.an-tool[data-tool=text]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"))
    app.browser.click(*editor_point(app, 0.55, 0.85))
    app.wait("document.activeElement && document.activeElement.classList.contains('an-type')", 5, "the caption field")
    app.browser.type("Cotton mills")
    app.browser.key("Enter")
    marks = app.js("AN.open.state.marks")
    check([mark["kind"] for mark in marks] == ["arrow", "box", "text"] and marks[2]["text"] == "Cotton mills", f"drawing should make an arrow, a box and a caption: {marks}")
    app.browser.key("z", 2)
    check(len(app.js("AN.open.state.marks")) == 2, "undo should take back the last mark")
    app.browser.key("y", 2)
    check(len(app.js("AN.open.state.marks")) == 3, "redo should bring it back")
    app.browser.click(*app.js("(() => { const r = document.querySelector('.an-done').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"))
    app.wait("!document.querySelector('.an-back')", 10, "the sheet to close")
    app.wait(f"/src:\\s*images\\/[^\\n]*\\.marked\\.svg/.test(FLOW.editor.state.doc.nodeAt({at}).attrs.src)", 10, "the figure to use the marked picture")
    app.settled()
    src = app.js(f"anFigureSrc(FLOW.editor.state.doc.nodeAt({at}).attrs.src)")
    stored = annotate.read(app.essay.parent / src)
    check(stored and [mark["kind"] for mark in stored["marks"]] == ["arrow", "box", "text"], f"the marks should be saved in the picture file: {stored and stored['marks']}")
    check((app.essay.parent / stored["base"]).is_file(), "the original picture should stay where it was")
    app.wait("S.source.includes('.marked.svg') && !S.dirty", 15, "the essay to save")
    check(".marked.svg" in app.essay.read_text(encoding="utf-8"), "the essay file should point at the marked picture")
    check(app.errors() == "[]", f"page errors: {app.errors()}")
    app.js(f"annotateFigure({at})")
    app.wait("!!document.querySelector('.an-back') && AN.open && AN.open.state.marks.length === 3", 15, "the saved marks to come back")
    check(app.js("AN.open.state.tool") is None, "reopening marked pictures should start ready to pick marks")
    spot = editor_point(app, 0.2, 0.5)
    app.browser.click(*spot)
    check(app.js("AN.open.state.picked") == 1, "clicking a box edge should pick it")
    app.browser.key("Delete")
    app.browser.click(*app.js("(() => { const r = document.querySelector('.an-done').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"))
    app.wait("!document.querySelector('.an-back')", 10, "the sheet to close")
    check(anchor_src(app, at) == src, "editing again should keep the same file")
    check([mark["kind"] for mark in annotate.read(app.essay.parent / src)["marks"]] == ["arrow", "text"], "the deleted box should be gone from the file")
    app.js(f"FLOW.editor.chain().setNodeSelection({at}).run()")
    items = app.js(
        f"""(() => {{ const dom = FLOW.editor.view.nodeDOM({at}); const r = dom.querySelector('.fb-view').getBoundingClientRect();
        dom.querySelector('.fb-view').dispatchEvent(new MouseEvent('contextmenu', {{ bubbles: true, cancelable: true, clientX: r.left + 40, clientY: r.top + 40 }}));
        return [...document.querySelectorAll('.ctx-menu .menu-list button')].map((b) => b.textContent.trim()); }})()"""
    )
    check(items and items[0] == "Mark up", f"right-clicking a picture should offer Mark up first: {items}")
    app.browser.key("Escape")


def anchor_src(app, at):
    return app.js(f"anFigureSrc(FLOW.editor.state.doc.nodeAt({at}).attrs.src)")


def test_evidence_snapshot_goes_under_its_sentence(app):
    server, url = serve_page(app.temp / "site-2")
    try:
        app.fresh()
        sentence = f"Historians now argue that “{PASSAGE}” [@ashton1948]"
        app.js(f"(() => {{ const ed = FLOW.editor; let at = null; ed.state.doc.forEach((n, p) => {{ if (at === null && n.type.name === 'paragraph' && n.textContent.length > 80) at = p + n.nodeSize - 1; }}); ed.chain().setTextSelection(at).insertContent(' ' + {json.dumps(sentence)}).run(); }})()")
        app.settled()
        entry = capture.source_quote(app.essay, {"url": url, "title": "Feeding the Victorian City", "text": PASSAGE})
        open_think(app)
        app.js(
            f"""(() => {{ thinkPush(); const source = {{ id: thinkMakeId(), kind: 'source', text: 'Feeding the Victorian City', ref: {json.dumps(url)}, fields: {{ title: 'Feeding the Victorian City', url: {json.dumps(url)} }}, x: 0, y: 0, parent: null }};
            const quote = {{ id: thinkMakeId(), kind: 'quote', text: {json.dumps(PASSAGE)}, ref: '', evidence: source.id, capture: {json.dumps(entry['id'])}, x: 0, y: 0, parent: null }};
            THINK.board.nodes.push(source, quote); THINK.board.inbox.unshift(quote.id, source.id); thinkChanged(); window.__quote = quote.id; }})()"""
        )
        app.js("evLoad(true).then(() => evOpen(window.__quote))")
        app.wait("!!document.querySelector('.ev-panel .ev-shot-tools .ev-btn')", 10, "the Snapshot button")
        check(app.js("[...document.querySelectorAll('.ev-panel .ev-shot-tools .ev-btn')].map((b) => b.textContent)") == ["Snapshot"], "a web quote without a picture should offer Snapshot")
        app.js("document.querySelector('.ev-panel .ev-shot-tools .ev-btn').click()")
        app.wait("!!document.querySelector('.ev-panel .ev-shot .an-pic img') && !!document.querySelector('.ev-panel .ev-shot .an-over')", 40, "the snapshot with its marks")
        app.wait("document.querySelector('.ev-panel .ev-shot img').complete && document.querySelector('.ev-panel .ev-shot img').naturalWidth > 0", 10, "the snapshot image to load")
        buttons = app.js("[...document.querySelectorAll('.ev-panel .ev-shot-tools .ev-btn')].map((b) => b.textContent)")
        check(buttons == ["Mark up", "Add to document"], f"a snapshot should offer Mark up and Add to document: {buttons}")
        app.js("[...document.querySelectorAll('.ev-panel .ev-shot-tools .ev-btn')].find((b) => b.textContent === 'Add to document').click()")
        app.wait("FLOW.editor.state.doc.textContent && (() => { let ok = false; FLOW.editor.state.doc.forEach((n) => { if (n.type.name === 'figureBlock' && n.attrs.src.includes('.marked.svg')) ok = true; }); return ok; })()", 15, "the snapshot figure")
        order = app.js(
            """(() => { const out = []; FLOW.editor.state.doc.forEach((n) => out.push(n.type.name === 'figureBlock' ? 'FIG:' + n.attrs.src : n.textContent.slice(-40))); return out; })()"""
        )
        at = next(index for index, item in enumerate(order) if item.startswith("FIG:") and ".marked.svg" in item)
        check(PASSAGE.split()[-1] in order[at - 1] or "ashton" in order[at - 1].lower() or "railway" in order[at - 1], f"the snapshot should land right under the sentence it supports: {order[at - 1:at + 1]}")
        figure = order[at]
        check("caption: Feeding the Victorian City" in figure, f"the figure should be captioned with its source: {figure}")
        src = figure.split("src: ")[1].split("\n")[0].strip()
        check((app.essay.parent / src).is_file() and src.startswith("assets/"), f"the marked snapshot should be saved in assets: {src}")
        quiet = app.js(f"evSpotFor(FLOW.editor.state.doc, {json.dumps('Words that appear nowhere in this essay at all')})")
        ends = app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((n, p) => { if (n.type.name === 'heading' && /^references/i.test(n.textContent.trim())) out.push(p); }); return out; })()")
        check(not quiet["found"] and ends and quiet["at"] == ends[0], f"a snapshot whose quote is not in the essay should go before the references, not under them: {quiet} {ends}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        server.shutdown()


def drag_with(app, start, end, mods=0, steps=8):
    mouse = app.browser.send
    mouse("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": start[0], "y": start[1], "modifiers": mods})
    mouse("Input.dispatchMouseEvent", {"type": "mousePressed", "x": start[0], "y": start[1], "button": "left", "buttons": 1, "clickCount": 1, "modifiers": mods})
    for step in range(1, steps + 1):
        k = step / steps
        mouse("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": start[0] + (end[0] - start[0]) * k, "y": start[1] + (end[1] - start[1]) * k, "button": "left", "buttons": 1, "modifiers": mods})
        time.sleep(0.02)
    mouse("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": end[0], "y": end[1], "button": "left", "buttons": 0, "clickCount": 1, "modifiers": mods})
    time.sleep(0.15)


def still_frame(app):
    last = None
    for _ in range(40):
        box = app.js("(() => { const r = document.querySelector('.an-frame').getBoundingClientRect(); return [r.left, r.top, r.width, r.height].map((v) => Math.round(v * 10)); })()")
        if box == last:
            return
        last = box
        time.sleep(0.15)


def test_editor_has_master_keys_snapping_and_constraints(app):
    app.fresh()
    app.js(
        """(() => { const c = document.createElement('canvas'); c.width = 400; c.height = 200; const g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 400, 200);
        annotateOpen({ image: c.toDataURL('image/png'), width: 400, height: 200, marks: [], title: 'Mark up', onSave: async () => true }); })()"""
    )
    app.wait("!!document.querySelector('.an-back .an-frame') && document.querySelector('.an-frame').getBoundingClientRect().width > 200", 10, "the mark-up sheet")
    still_frame(app)
    for key, tool in (("r", "box"), ("h", "highlight"), ("t", "text"), ("a", "arrow")):
        app.browser.key(key)
        check(app.js("AN.open.state.tool") == tool, f"pressing {key.upper()} should pick the {tool} tool")
    check("(A)" in app.js("document.querySelector('.an-tool[data-tool=arrow]').title"), "tool tips should name the shortcut")
    drag_with(app, editor_point(app, 0.3, 0.5), editor_point(app, 0.6, 0.56), mods=8)
    arrow = app.js("AN.open.state.marks[0]")
    check(arrow["kind"] == "arrow" and abs(arrow["y2"] - arrow["y1"]) < 0.5, f"Shift should hold an arrow to 15 degree steps: {arrow}")
    check(app.js("AN.open.state.guides.length") == 0 and not app.js("!!document.querySelector('.an-guide')"), "guides should go when the drag ends")
    app.browser.key("r")
    drag_with(app, editor_point(app, 0.1, 0.1), editor_point(app, 0.995, 0.99))
    box = app.js("AN.open.state.marks[1]")
    check(abs(box["x"] + box["w"] - 400) < 0.01 and abs(box["y"] + box["h"] - 200) < 0.01, f"a corner dragged near the picture edge should snap onto it: {box}")
    drag_with(app, editor_point(app, 0.3, 0.35), editor_point(app, 0.995, 0.99), mods=1)
    loose = app.js("AN.open.state.marks[2]")
    check(abs(loose["x"] + loose["w"] - 400) > 0.5, f"Alt should turn snapping off: {loose}")
    app.browser.key("z", 2)
    check(len(app.js("AN.open.state.marks")) == 2, "undo should remove the loose box")
    app.browser.key("v")
    check(app.js("AN.open.state.tool") is None, "V should go back to picking")
    app.js("AN.open.state.picked = 1; AN.open.paint(); AN.open.paint();")
    check(app.js("document.querySelectorAll('.an-handle.still').length") == 4, "handles should not replay their pop-in on every redraw")
    check(app.js("document.querySelectorAll('.an-edge').length") == 4, "boxes should have side handles")
    before = app.js("AN.open.state.marks[1]")
    knob = app.js("(() => { const r = document.querySelector('.an-knob-hit[data-h=w]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    drag_with(app, knob, [knob[0] - 30, knob[1] + 40])
    after = app.js("AN.open.state.marks[1]")
    check(after["x"] < before["x"] - 5 and abs((after["x"] + after["w"]) - (before["x"] + before["w"])) < 0.01 and abs(after["y"] - before["y"]) < 0.01, f"a side handle should move only its own side: {before} -> {after}")
    unit = app.js("400 / document.querySelector('.an-frame').getBoundingClientRect().width")
    start = app.js("AN.open.state.marks[1].x")
    app.browser.key("ArrowRight")
    check(abs(app.js("AN.open.state.marks[1].x") - start - unit) < 0.01, "an arrow key should nudge the mark by one screen pixel")
    app.browser.key("ArrowRight", 8)
    check(abs(app.js("AN.open.state.marks[1].x") - start - 11 * unit) < 0.01, "Shift with an arrow key should nudge ten pixels")
    app.browser.key("d", 2)
    marks = app.js("AN.open.state.marks")
    check(len(marks) == 3 and marks[2]["kind"] == "box" and app.js("AN.open.state.picked") == 2, f"Ctrl+D should duplicate the picked mark: {marks}")
    app.browser.key("Delete")
    check(len(app.js("AN.open.state.marks")) == 2, "Delete should remove the picked mark")
    app.browser.key("Escape")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.an-back')", 5, "Escape to close the sheet")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_changed_pictures_redraw_and_keep_the_blur_warning(app):
    import build

    folder = app.temp / "refresh"
    folder.mkdir(exist_ok=True)
    shot = picture(folder / "shot.png", 120, 60)
    page = f'<img src="{shot.as_uri()}" alt="">'
    first = build.fresh_assets(page)
    check("?v=" in first, f"local pictures should carry a content stamp: {first}")
    time.sleep(0.05)
    picture(shot, 120, 61)
    check(build.fresh_assets(page) != first, "a picture changed on disk should get a new stamp, so no renderer can show the old one")
    check(build.fresh_assets('<img src="https://example.org/a.png">') == '<img src="https://example.org/a.png">', "web links should be left alone")
    marked = annotate.save(folder / "Essay.txt", "shot.png", MARKS)
    essay = folder / "Essay.txt"
    essay.write_text(f"title: Blur\n---\n\n:::figure\nsrc: {marked['src']}\ncaption: Small\nwidth: 100%\n:::\n", encoding="utf-8")
    from lib.parse import compile_text

    report = compile_text(essay)[4]
    check(any("dpi" in str(item) for item in report.warnings), f"a marked picture should still warn when its picture is too small to print: {report.warnings}")


TESTS = [
    test_marks_are_cleaned,
    test_marked_pictures_keep_the_original_and_save_in_place,
    test_snapshot_marks_point_at_the_passage,
    test_browser_and_file_draw_the_same_marks,
    test_marked_figures_print_as_vectors_and_reach_word,
    test_web_snapshot_marks_the_exact_passage,
    test_figures_are_marked_up_in_place,
    test_evidence_snapshot_goes_under_its_sentence,
    test_editor_has_master_keys_snapping_and_constraints,
    test_changed_pictures_redraw_and_keep_the_blur_warning,
]


def main():
    words = sys.argv[1:]
    app = App()
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            if words and not any(word in test.__name__ for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
