import base64
import json
import re
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from e2e import App, centre_of, check, open_think

import ebfile
import fileops
import maphistory

BOARD = {
    "nodes": [
        {"id": "thesis", "kind": "thesis", "text": "Question", "x": 0, "y": 0, "parent": None},
        {"id": "c1", "kind": "claim", "text": "First", "x": 0, "y": 200, "parent": "thesis"},
        {"id": "s1", "kind": "source", "text": "Book", "x": 0, "y": 0, "parent": None},
    ],
    "inbox": ["s1"],
}

EDIT = """(() => { thinkPush(); const claims = thinkClaims(); claims[0].text = 'Reworded first claim'; claims[1].x += 420; claims[1].y += 80;
THINK.board.nodes.push({ id: thinkMakeId(), kind: 'counter', text: 'A new counterpoint', ref: '', x: claims[2].x, y: claims[2].y + 170, parent: claims[2].id });
THINK.board.nodes = THINK.board.nodes.filter((n) => n.id !== claims[claims.length - 1].id); thinkChanged(); })()"""


def versions(app):
    return json.loads(app.js("api('/api/map_versions', { path: THINK.path }).then((r) => JSON.stringify(r))"))


def edited(app):
    app.js("thinkFlush({ type: 'test' })")
    time.sleep(0.6)
    app.js(EDIT)
    time.sleep(0.8)
    app.js("thinkFlush({ type: 'test' })")
    time.sleep(0.6)


def fetch_export(app, name):
    return urllib.request.urlopen(app.url + "export/" + "/".join(map(urllib.request.quote, name.split("/", 1)))).read()


def test_map_history_is_chained_dated_and_tamper_evident(app):
    folder = Path(tempfile.mkdtemp(prefix="maps-"))
    essay = folder / "Essay.txt"
    essay.write_text("x", encoding="utf-8")
    first = maphistory.save(essay, BOARD)
    check(first and first["n"] == 1 and re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$", first["at"]), f"a version carries its real local date: {first}")
    check(maphistory.save(essay, BOARD) is None, "an identical board is not saved again")
    nudged = json.loads(json.dumps(BOARD))
    nudged["nodes"][1]["x"] += 12
    check(maphistory.save(essay, nudged) is None, "a small nudge is not a new version")
    changed = json.loads(json.dumps(nudged))
    changed["nodes"][1]["text"] = "Second"
    changed["inbox"] = []
    check(maphistory.save(essay, changed)["n"] == 2, "a reworded card is a new version")
    found = maphistory.diff(BOARD, changed)
    check([item["id"] for item in found["added"]] == ["s1"], f"an inbox card placed on the map counts as added: {found}")
    check(found["reworded"] == [{"id": "c1", "kind": "claim", "old": "First", "new": "Second"}], f"rewording keeps old and new: {found}")
    check(maphistory.verify(essay) == {"ok": True, "count": 2, "broken": None}, "the chain verifies")
    listed = maphistory.versions(essay)
    check([item["n"] for item in listed] == [1, 2] and all(item["ok"] and "board" in item and "at" in item for item in listed), f"versions list n, at, board: {listed}")
    target = maphistory.path_for(essay)
    lines = target.read_text(encoding="utf-8").splitlines()
    target.write_text("\n".join([lines[0].replace('"First"', '"Faked"'), lines[1]]) + "\n", encoding="utf-8")
    check(maphistory.verify(essay)["broken"] == 1, "editing an old version breaks the chain")
    check(not any(item["ok"] for item in maphistory.versions(essay)), "versions after a broken link are not trusted")
    check(".maps.jsonl" in fileops.SIDECARS, "map history moves and copies with its document")
    check(ebfile.destination("maps.jsonl", "Essay") == "Essay.maps.jsonl" and "maps.jsonl" in ebfile.sidecars(essay), "map history travels inside .manicule files")


def test_export_in_think_is_the_map(app):
    app.fresh()
    try:
        open_think(app)
        app.js("localStorage.removeItem('studio.export')")
        app.browser.click(*centre_of(app, "#export"))
        app.wait("!!document.querySelector('.xp-sheet .xp-board img')", 10, "the export sheet on the map")
        check(app.js("XP.kind") == "map", "Export in Think starts on the map")
        groups = app.js("[...document.querySelectorAll('.xp-opts .line')].map((line) => [line.querySelector('label').textContent, [...line.querySelectorAll('.segments button')].map((b) => b.textContent)])")
        check(groups == [["Format", ["Image", "PDF", "SVG"]], ["Area", ["Whole board", "Selection"]], ["Size", ["Fit", "A4", "Wide"]], ["Background", ["White", "None"]]], f"format, area, size and background choices: {groups}")
        check(app.js("document.querySelector('.xp-opts .segments button.off')?.textContent") == "Selection", "Selection waits for picked cards")
        check(app.js("[...document.querySelectorAll('.xp-kind')].map((b) => b.dataset.kind)") == ["pdf", "docx", "eb", "map"], "the document formats sit beside the map")
        app.browser.key("Escape")
        app.wait("!document.querySelector('.xp-sheet')", 3, "the sheet to close")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_map_exports_are_true_vector_and_crisp(app):
    app.fresh()
    try:
        open_think(app)
        claim = app.js("thinkClaims()[0].text")
        svg = app.js("(async () => thinkPage(await thinkScene(THINK.board, { print: true }), { size: 'a4', bg: 'white' }).svg)()")
        check("foreignObject" not in svg and "<text" in svg and claim.split(":")[0] in svg, "SVG draws real text, never embedded HTML")
        check(re.search(r'width="1123" height="794"|width="794" height="1123"', svg), "A4 pages are A4 sized")
        check("@font-face" in svg and "data:font" in svg or "Fraunces" not in svg, "web fonts used by the map are embedded")
        png = app.js("(async () => thinkPng(thinkPage(await thinkScene(THINK.board, { print: true }), { size: 'slide', bg: 'clear' }), 3))()")
        raw = base64.b64decode(png.split(",", 1)[1])
        width, height = int.from_bytes(raw[16:20], "big"), int.from_bytes(raw[20:24], "big")
        check((width, height) == (3840, 2160), f"slide PNG is 4K: {width}x{height}")
        alpha = app.js(f"(async () => {{ const img = new Image(); img.src = {json.dumps(png)}; await img.decode(); const c = Object.assign(document.createElement('canvas'), {{ width: 4, height: 4 }}); const pen = c.getContext('2d'); pen.drawImage(img, 0, 0); return pen.getImageData(1, 1, 1, 1).data[3]; }})()")
        check(alpha == 0, f"a clear background stays see-through: alpha {alpha}")
        name = app.js("(async () => { const page = thinkPage(await thinkScene(THINK.board, { print: true }), { size: 'a4', bg: 'white' }); const made = await api('/api/map_export', { format: 'pdf', name: 'Map check', pages: [{ svg: page.svg, w: page.w, h: page.h }] }); return `${made.job}/${made.name}`; })()")
        import pymupdf

        with pymupdf.open(stream=fetch_export(app, name), filetype="pdf") as doc:
            check(len(doc) == 1 and round(max(doc[0].rect.width, doc[0].rect.height)) == 842, f"PDF is one A4 page: {doc[0].rect}")
            check(claim.split(":")[0] in doc[0].get_text(), "PDF text stays selectable")
        app.js("thinkPick([thinkClaims()[0].id, thinkClaims()[1].id])")
        picked = app.js("(async () => { const scene = await thinkScene(THINK.board, { print: true, picked: new Set(thinkPickedIds()) }); return (scene.body.match(/<text/g) || []).length > 0 && !scene.body.includes(THINK.board.nodes.find((n) => n.kind === 'thesis').text.slice(0, 20)); })()")
        check(picked, "a selection export leaves the rest of the map out")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_map_versions_follow_real_edits_and_compare(app):
    app.fresh()
    try:
        open_think(app)
        edited(app)
        found = versions(app)
        check(found["verify"]["ok"] and len(found["versions"]) == 2, f"opening a board then editing it keeps a before and an after: {found['verify']}, {len(found['versions'])}")
        check(Path(app.essay).with_name(Path(app.essay).stem + ".maps.jsonl").is_file(), "map history sits next to the document")
        app.browser.click(*centre_of(app, "#think .tk-past"))
        app.wait("!!document.querySelector('#history.tk-past .tk-past-art svg')", 15, "the map history view")
        time.sleep(0.5)
        chips = app.js("[...document.querySelectorAll('.tk-past-legend .tk-x-chip')].map((c) => c.textContent.split(' ')[0])")
        check({"Added", "Dropped", "Moved", "Reworded"} <= set(chips), f"every kind of change is marked: {chips}")
        art = app.js("document.querySelector('.tk-past-art svg').outerHTML")
        check("marker-end" in art and "stroke-dasharray" in art, "moved cards show where they came from with an arrow")
        check("Reworded first claim" in art and re.search(r"<text[^>]*>Before steam", art), "a reworded card shows old and new wording")
        rows = app.js("document.querySelectorAll('#history .hv-row').length")
        check(rows == 2, f"each version is a row: {rows}")
        app.browser.key("ArrowDown")
        time.sleep(0.6)
        check(app.js("THINK_PAST.to") == 1, "arrow keys walk through versions")
        app.browser.key("Escape")
        app.wait("!document.querySelector('#history')", 3, "the history to close")
        timeline = app.js("(async () => { const r = await api('/api/map_versions', { path: THINK.path }); const payload = await thinkTimelinePages(r.versions); const made = await api('/api/map_export', { format: 'pdf', name: 'Timeline check', ...payload }); return `${made.job}/${made.name}`; })()")
        import pymupdf

        with pymupdf.open(stream=fetch_export(app, timeline), filetype="pdf") as doc:
            check(len(doc) == 2, f"the timeline has a page per version: {len(doc)}")
            check("Version 2 of 2" in doc[1].get_text() and "Reworded 1" in doc[1].get_text(), "each timeline page says what changed")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkHistoryClose(); thinkSetMode('write')")


TESTS = [
    test_map_history_is_chained_dated_and_tamper_evident,
    test_export_in_think_is_the_map,
    test_map_exports_are_true_vector_and_crisp,
    test_map_versions_follow_real_edits_and_compare,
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
