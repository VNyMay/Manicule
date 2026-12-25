import json
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, centre_of, check, open_think  # noqa: E402

STUDIO = Path(__file__).resolve().parent.parent
SHEET = "!!document.querySelector('.xp-sheet .xp-stage')"
STUB = "window.__xp = []; exportAs = (...args) => { __xp.push(args); return Promise.resolve(); }; thinkExportMap = (prefs) => { __xp.push(['map', prefs]); return Promise.resolve(); }; openProof = () => __xp.push(['eb'])"


def kinds(app):
    return app.js("[...document.querySelectorAll('.xp-kind')].map((row) => [row.dataset.kind, row.querySelector('.xp-name').textContent, row.getAttribute('aria-checked')])")


def opened(app, how="click"):
    if how == "click":
        app.browser.click(*centre_of(app, "#export"))
    else:
        app.js("document.querySelector('#title').blur(); FLOW.editor.commands.focus()")
        app.browser.key("e", 2)
    app.wait(SHEET, 10, "the export sheet")
    time.sleep(0.5)


def closed(app):
    app.browser.key("Escape")
    app.wait("!document.querySelector('.xp-sheet')", 3, "the sheet to close")


def test_one_sheet_holds_every_export(app):
    app.fresh()
    app.settled(60)
    app.js("localStorage.removeItem('studio.export')")
    check(not app.js("!!document.querySelector('#exportMore')"), "the Export chevron is gone; one button opens one sheet")
    check(app.js("document.querySelector('#export span').textContent") == "Export", "the button says Export in Write")
    opened(app)
    rows = kinds(app)
    check([row[1] for row in rows] == ["PDF", "Word", "Review copy", "Idea board"], f"the sheet offers every format by its everyday name: {rows}")
    check(not app.js("[...document.querySelectorAll('.xp-kind')].some((row) => /[.](pdf|docx|eb|png|svg)|\\\\b(EB|PNG|SVG)\\\\b/.test(row.textContent))"), "no format row shows a file extension")
    check(rows[0][2] == "true", "PDF is chosen first in Write")
    pages = app.js("S.pages.length")
    check(app.js("document.querySelectorAll('.xp-stage .xp-page img').length") == pages, "the preview shows the real rendered pages")
    check(app.js("document.querySelector('.xp-meta').textContent") == f"{pages} pages", "the preview counts the pages")
    check(app.js("document.querySelector('.xp-go').textContent.trim()") == "Export PDF", "the one primary button names what it makes")
    check(app.js("document.activeElement.classList.contains('xp-kind')"), "the keyboard starts on the chosen format")
    app.browser.key("ArrowDown")
    time.sleep(0.5)
    check(kinds(app)[1][2] == "true" and app.js("document.querySelector('.xp-go').textContent.trim()") == "Export Word", "arrow keys move between formats")
    check(app.js("[...document.querySelectorAll('.xp-opts label')].map((l) => l.textContent)") == ["Comments"], "Word offers its one option")
    closed(app)
    check(app.js("document.activeElement === document.querySelector('#export')"), "Escape hands focus back to Export")
    opened(app, "key")
    check(kinds(app)[1][2] == "true", "Ctrl+E opens the sheet, and it remembers this document's last format")
    app.js(STUB)
    app.browser.key("Enter")
    app.wait("__xp.length === 1", 5, "Enter to export")
    check(app.js("JSON.stringify(__xp[0])") == json.dumps(["docx", {"comments": True}], separators=(",", ":")), f"Enter exports Word with its comments: {app.js('JSON.stringify(__xp)')}")
    check(not app.js("!!document.querySelector('.xp-sheet:not(.leaving)')"), "the sheet steps aside for the save dialog")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_pdf_pages_choose_what_prints(app):
    app.fresh()
    app.settled(60)
    app.js("localStorage.removeItem('studio.export')")
    opened(app)
    app.js(STUB)
    app.js("document.querySelectorAll('.xp-opts .segments button')[1].click()")
    time.sleep(0.3)
    app.js("(() => { const r = document.querySelector('.xp-range'); r.value = '1-2'; r.dispatchEvent(new Event('input')); })()")
    time.sleep(0.5)
    check(app.js("document.querySelector('.xp-meta').textContent") == f"2 of {app.js('S.pages.length')} pages", "the preview follows the range")
    check(app.js("document.querySelectorAll('.xp-page.out').length") == app.js("S.pages.length") - 2, "pages left out dim in the preview")
    app.js("(() => { const r = document.querySelector('.xp-range'); r.value = '9-99'; r.dispatchEvent(new Event('input')); })()")
    time.sleep(0.3)
    check(app.js("document.querySelector('.xp-go').disabled && document.querySelector('.xp-range').classList.contains('bad')"), "a range past the last page cannot export")
    app.js("(() => { const r = document.querySelector('.xp-range'); r.value = '1-2'; r.dispatchEvent(new Event('input')); })()")
    time.sleep(0.3)
    app.js("document.querySelector('.xp-go').click()")
    app.wait("__xp.length === 1", 5, "the export")
    check(app.js("JSON.stringify(__xp[0])") == '["pdf",{"pages":"1-2"}]', f"the range reaches the export: {app.js('JSON.stringify(__xp)')}")
    answer = app.js("api('/api/export', { pages: '2-3' })")
    check(answer.get("name"), f"the server builds a part PDF: {answer}")
    import pymupdf

    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "part.pdf"
        target.write_bytes(urllib.request.urlopen(app.url + f"export/{answer['job']}/" + urllib.request.quote(answer["name"])).read())
        with pymupdf.open(target) as doc:
            check(len(doc) == 2, f"pages 2 to 3 should give 2 pages, got {len(doc)}")
            check("essay-project.zip" in doc.embfile_names(), "a part PDF still carries its project")
    wrong = app.js("api('/api/export', { pages: '40-50' })")
    check("Pages go from 1 to" in str(wrong.get("error")), f"a wrong range says what fits: {wrong}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_clicking_pages_chooses_them(app):
    app.fresh()
    app.settled(60)
    app.js("localStorage.removeItem('studio.export')")
    opened(app)
    app.js(STUB)
    pages = app.js("S.pages.length")
    check(pages >= 3, f"the sample needs three pages, it has {pages}")
    check(not app.js("document.querySelectorAll('.xp-page.out, .xp-page.on').length"), "nothing is chosen at first, so every page prints")
    for number in (1, 3):
        app.browser.click(*centre_of(app, f".xp-page:nth-child({number})"))
        time.sleep(0.4)
    state = "({ range: document.querySelector('.xp-range').value, on: [...document.querySelectorAll('.xp-page')].map((p, i) => (p.classList.contains('on') ? i + 1 : 0)).filter(Boolean), out: document.querySelectorAll('.xp-page.out').length, meta: document.querySelector('.xp-meta').textContent })"
    now = app.js(state)
    check(now == {"range": "1, 3", "on": [1, 3], "out": pages - 2, "meta": f"2 of {pages} pages"}, f"two clicks choose two pages and fill the range: {now}")
    app.browser.click(*centre_of(app, ".xp-page:nth-child(2)"))
    time.sleep(0.4)
    check(app.js(state)["range"] == "1-3", f"neighbours join into one range: {app.js(state)}")
    app.js("document.querySelector('.xp-go').click()")
    app.wait("__xp.length === 1", 5, "the export")
    check(app.js("JSON.stringify(__xp[0])") == '["pdf",{"pages":"1-3"}]', f"the clicked pages reach the export: {app.js('JSON.stringify(__xp)')}")
    app.wait("!document.querySelector('.xp-sheet')", 5, "the sheet to close after the export")
    opened(app)
    for number in (1, 2, 3):
        app.browser.click(*centre_of(app, f".xp-page:nth-child({number})"))
        time.sleep(0.3)
    check(app.js("document.querySelector('.xp-meta').textContent") == f"{pages} pages" and not app.js("document.querySelectorAll('.xp-page.out').length"), "letting go of the last page brings every page back")
    closed(app)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_think_opens_the_map(app):
    app.fresh()
    try:
        open_think(app)
        app.js("localStorage.removeItem('studio.export')")
        check(app.js("document.querySelector('#export span').textContent") == "Export", "the button keeps one name in Think")
        opened(app)
        check(app.js("XP.kind") == "map", "Think opens the sheet on the map")
        app.wait("!!document.querySelector('.xp-board img')", 10, "the map preview")
        check(app.js("/^\\d+ \u00d7 \\d+ px$/.test(document.querySelector('.xp-meta').textContent)"), "the preview says the size")
        groups = app.js("[...document.querySelectorAll('.xp-opts .line')].map((line) => [line.querySelector('label').textContent, [...line.querySelectorAll('.segments button')].map((b) => b.textContent)])")
        check(groups == [["Format", ["Image", "PDF", "SVG"]], ["Area", ["Whole board", "Selection"]], ["Size", ["Fit", "A4", "Wide"]], ["Background", ["White", "None"]]], f"board choices: {groups}")
        app.js("[...document.querySelectorAll('.xp-opts .segments button')].find((b) => b.textContent === 'PDF').click()")
        time.sleep(0.4)
        check(app.js("document.querySelector('.xp-go').textContent.trim()") == "Export PDF", "the button follows the map format")
        check(app.js("[...document.querySelectorAll('.xp-opts .segments button')].find((b) => b.textContent === 'None').classList.contains('off')"), "a PDF map is always on white")
        app.js(STUB)
        app.js("document.querySelector('.xp-go').click()")
        app.wait("__xp.length === 1", 5, "the map export")
        check(app.js("__xp[0][0] === 'map' && __xp[0][1].format === 'pdf'"), f"the map export gets its choices: {app.js('JSON.stringify(__xp)')}")
        check(app.js("JSON.parse(localStorage.getItem('studio.map-export')).format") == "pdf", "the map choice is remembered")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_the_sheet_opens_solid_and_swaps_cleanly(app):
    app.fresh()
    app.settled(60)
    app.js(
        """window.__frames = []; (() => { const start = performance.now(); const tick = () => {
        const node = document.querySelector('.xp-sheet'); if (node) __frames.push([Number(getComputedStyle(node).opacity), document.querySelectorAll('.xp-stage').length]);
        if (performance.now() - start < 1600) requestAnimationFrame(tick); }; requestAnimationFrame(tick); })()"""
    )
    app.browser.click(*centre_of(app, "#export"))
    time.sleep(0.4)
    app.js("document.querySelector('.xp-kind[data-kind=docx]').click()")
    time.sleep(0.3)
    app.js("document.querySelector('.xp-kind[data-kind=eb]').click()")
    time.sleep(1.2)
    frames = app.js("__frames")
    check(len(frames) > 20, f"the sheet should be sampled while it opens: {len(frames)}")
    check(all(opacity > 0.99 for opacity, _ in frames), f"the sheet reveals solid, never see-through: {[f[0] for f in frames if f[0] <= 0.99][:6]}")
    check(all(count <= 1 for _, count in frames), "two previews never show at once")
    box = app.js("(() => { const r = document.querySelector('.xp-sheet').getBoundingClientRect(); return [r.left, r.right, innerWidth]; })()")
    check(box[0] >= 0 and box[1] <= box[2], f"the sheet stays inside the window: {box}")
    check(app.js("!!document.querySelector('.xp-seal')"), "a sealed copy shows its seal on the preview")
    closed(app)


def test_old_export_paths_lead_to_the_sheet():
    studio = (STUDIO / "studio.js").read_text(encoding="utf-8")
    think = (STUDIO / "think.js").read_text(encoding="utf-8")
    page = (STUDIO / "index.html").read_text(encoding="utf-8")
    check("exportMore" not in page and "exportMore" not in studio, "no second export button")
    check("function openExportMenu() {\n  return xpOpen(" in studio.replace("\r\n", "\n"), "the old menu opens the sheet")
    check("thinkExportOpen" not in think, "no second map export sheet")
    check('<script src="xp.js"></script>' in page and 'href="xp.css"' in page, "the sheet loads")
    site = STUDIO.parent / "site" / "app" / "index.html"
    if site.is_file():
        text = site.read_text(encoding="utf-8")
        check('"xp.js"' in text and "xp.css" in text, "the web app loads the sheet too")


TESTS = [test_one_sheet_holds_every_export, test_pdf_pages_choose_what_prints, test_clicking_pages_chooses_them, test_think_opens_the_map, test_the_sheet_opens_solid_and_swaps_cleanly]
PLAIN = [test_old_export_paths_lead_to_the_sheet]


def main():
    failed = 0
    for test in PLAIN:
        try:
            test()
            print(f"  pass  {test.__name__}", flush=True)
        except Exception as error:
            failed += 1
            print(f"  FAIL  {test.__name__}  {error}", flush=True)
    app = App()
    try:
        for test in TESTS:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(TESTS) + len(PLAIN) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
