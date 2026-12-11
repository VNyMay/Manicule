import json
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

DECK = "!!SHAPE.deck && !SHAPE.waiting && !!document.querySelector('#shape .sh-frame img')"


def open_slides(app, theme="midnight", density="balanced"):
    app.js(f"localStorage.setItem('studio.shape.theme', '{theme}'); localStorage.setItem('studio.shape.density', '{density}'); localStorage.setItem('studio.shape.format', 'slides'); 0")
    app.js("openShape()")
    app.wait(DECK, 180, "the slides preview")
    time.sleep(0.4)


def key(app, name):
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": name, "code": name, "windowsVirtualKeyCode": {"ArrowDown": 40, "ArrowRight": 39, "ArrowLeft": 37, "Escape": 27, "Enter": 13}[name]})
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": name, "code": name, "windowsVirtualKeyCode": {"ArrowDown": 40, "ArrowRight": 39, "ArrowLeft": 37, "Escape": 27, "Enter": 13}[name]})
    time.sleep(0.25)


def test_open_menus_keep_their_keys(app):
    open_slides(app)
    app.js("document.querySelector('#exportMore').focus(); openExportMenu()")
    time.sleep(0.4)
    before = app.js("[...document.querySelectorAll('.menu-list button')].findIndex((b) => b.classList.contains('active'))")
    key(app, "ArrowDown")
    after = app.js("[...document.querySelectorAll('.menu-list button')].findIndex((b) => b.classList.contains('active'))")
    check(app.js("SHAPE.index") == 0, "an arrow key with the export menu open should not turn the slide")
    check(after == before + 1, f"the arrow key should move the menu highlight, {before} -> {after}")
    key(app, "Escape")
    time.sleep(0.3)
    check(app.js("!!SHAPE.root && !openMenu"), "Escape should close the menu first and leave Shape open")
    key(app, "ArrowRight")
    check(app.js("SHAPE.index") == 1, "with the menu gone the arrow keys turn slides again")
    app.js("closeShape()")


def test_radio_groups_keep_focus_and_arrow_keys(app):
    open_slides(app)
    app.js("document.querySelector('#shape .sh-swatch[data-theme=midnight]').focus(); 0")
    check(app.js("[...document.querySelectorAll('#shape .sh-swatch')].map((s) => s.tabIndex).join()") == "0,-1,-1,-1", "only the chosen theme should be a tab stop")
    key(app, "ArrowRight")
    time.sleep(0.4)
    check(app.js("document.activeElement && document.activeElement.dataset.theme") == "paper", f"focus should follow the arrow to Paper, got {app.js('document.activeElement && document.activeElement.className')}")
    check(app.js("document.querySelector('#shape .sh-swatch[data-theme=paper]').getAttribute('aria-checked')") == "true", "the arrow key should choose Paper")
    check(app.js("SHAPE.index") == 0, "arrow keys inside the theme group should not turn slides")
    app.wait("SHAPE.deck && SHAPE.deck.theme === 'paper' && !SHAPE.waiting", 180, "the paper deck")
    time.sleep(0.4)
    check(app.js("document.activeElement && document.activeElement.dataset.theme") == "paper", "focus should survive the repaint when the deck arrives")
    app.js("document.querySelector('#shape .sh-seg button[data-density=balanced]').focus(); 0")
    key(app, "ArrowLeft")
    time.sleep(0.4)
    check(app.js("document.activeElement && document.activeElement.dataset.density") == "less", "focus should follow the arrow in Text per slide")
    app.wait("SHAPE.deck && SHAPE.deck.density === 'less' && !SHAPE.waiting", 180, "the less deck")
    app.js("closeShape()")


def test_picking_a_format_cancels_the_slide_wait(app):
    open_slides(app)
    app.js("document.querySelector('#shape .sh-swatch[data-theme=sand]').click()")
    time.sleep(0.3)
    check(app.js("SHAPE.waiting"), "a new theme should start a wait while an old deck is shown")
    app.js("document.querySelector('#shape .sh-format[data-format=pdf]').click()")
    time.sleep(0.3)
    check(app.js("!SHAPE.waiting && !document.querySelector('#shape .sh-stage.waiting')"), "the document preview should not inherit the slide wait")
    app.js("window.__done = false; api('/api/slides_preview', { path: S.path, theme: 'sand', density: SHAPE.density }).then(() => { window.__done = true; }); 0")
    app.wait("window.__done", 180, "the sand deck to finish")
    time.sleep(0.6)
    check(app.js("SHAPE.format === 'pdf' && document.querySelector('#shape .sh-frame').classList.contains('page')"), "a late deck should not repaint over the document preview")
    check(app.js("document.querySelector('#shape .sh-frame img').getAttribute('src') === S.pages[0].url"), "the document preview should still show the pages")
    app.js("closeShape()")


def test_board_edits_refresh_the_deck(app):
    open_slides(app, "forest")
    old = app.js("SHAPE.deck.key")
    claim = "Coal decided where the engines could run"
    board = {"version": 1, "nodes": [{"id": "t", "kind": "thesis", "text": "Steam shaped the city", "x": 0, "y": 0}, {"id": "c1", "kind": "claim", "text": claim, "x": 0, "y": 100, "parent": "t"}]}
    app.js(f"api('/api/board_save', {{ path: S.path, board: {json.dumps(board)} }})")
    app.js("closeShape()")
    open_slides(app, "forest")
    check(app.js("SHAPE.deck.key") == old, "reopening should show the known deck at once")
    app.wait(f"SHAPE.deck.key !== {json.dumps(old)}", 180, "the deck to refresh after the board changed")
    check(claim in app.js("SHAPE.deck.outline.join('|')"), "the refreshed deck should carry the new board claim")
    app.js("api('/api/board_save', { path: S.path, board: { version: 1, nodes: [] } })")
    app.js("closeShape()")


def test_document_preview_waits_for_pages(app):
    app.js("localStorage.setItem('studio.shape.format', 'pdf'); 0")
    app.js("window.__pages = S.pages; S.pages = []; openShape('pdf')")
    time.sleep(0.4)
    check(app.js("!document.querySelector('#shape .sh-frame img')"), "with no pages yet the document preview should wait")
    app.js("S.pages = window.__pages; const extra = document.createElement('i'); extra.id = 'pageProbe'; document.getElementById('pages').append(extra); 0")
    time.sleep(0.5)
    app.js("document.getElementById('pageProbe').remove(); 0")
    check(app.js("!!document.querySelector('#shape .sh-frame img')"), "the document preview should fill in when the pages arrive")
    app.js("closeShape()")


def test_waiting_and_errors_read_plainly(app):
    app.js("localStorage.setItem('studio.shape.format', 'slides'); 0")
    app.js("SHAPE.decks.clear(); openShape('slides')")
    time.sleep(0.2)
    stand = app.js("(() => { const s = document.querySelector('#shape .sh-standin'); return s ? s.textContent : ''; })()")
    check("Steam Power" in stand, f"while the first deck is made the frame should show the title slide, got {stand!r}")
    hand = app.js("getComputedStyle(document.documentElement).getPropertyValue('--f-hand').split(',')[0].trim().replace(/['\"]/g, '')")
    fonts = app.js("[...document.querySelectorAll('#shape *')].map((el) => getComputedStyle(el).fontFamily).join('|')")
    check(not hand or hand not in fonts, f"Shape should not use the handwriting face ({hand})")
    check(app.js("!document.querySelector('#shape .sh-soon')"), "no Soon placeholders")
    app.wait(DECK, 180, "the slides preview")
    app.js("SHAPE.seq += 1; SHAPE.error = 'Fix these 2 problems first.'; SHAPE.deck = null; shapePaint(); 0")
    check(app.js("document.querySelector('#shape .sh-retry').textContent") == "Show me", "a document problem should offer Show me")
    check("export again" not in app.js("document.querySelector('#shape .sh-empty').textContent"), "the preview should not talk about exporting")
    app.js("SHAPE.error = 'Chrome went away'; shapePaint(); 0")
    check(app.js("document.querySelector('#shape .sh-retry').textContent") == "Try again", "other failures should offer Try again")
    app.js("document.querySelector('#shape .sh-retry').click()")
    app.wait(DECK, 180, "the retried preview")
    names = app.js("[...document.querySelectorAll('#shape .sh-thumb')].map((t) => t.getAttribute('aria-label'))")
    check(all(name.startswith(f"Slide {i + 1}") for i, name in enumerate(names)) and ":" in names[2], f"thumbnails should be named by slide and heading: {names[:3]}")
    check(app.js("document.querySelector('#shape .sh-frame img').alt").startswith("Slide 1"), "the big slide should have a name")
    app.js("closeShape()")


def test_one_export_action_follows_the_format(app):
    check(app.js("document.querySelector('#export').textContent.trim()") == "Export PDF", "writing shows Export PDF")
    open_slides(app)
    check(app.js("document.querySelector('#export').textContent.trim()") == "Export slides", "Slides shows Export slides")
    check(app.js("document.querySelectorAll('#shape .pill.cta, #shape .sh-go').length") == 0, "Shape adds no second primary button")
    app.js("document.querySelector('#shape .sh-format[data-format=docx]').click()")
    app.wait("document.querySelector('#export').textContent.trim() === 'Export Word'", 3, "Export Word")
    app.js("closeShape()")
    app.wait("document.querySelector('#export').textContent.trim() === 'Export PDF'", 3, "Export PDF after leaving Shape")


def test_a_failed_save_says_so(app):
    app.js("window.__native = nativeApi; window.__picker = window.showSaveFilePicker; nativeApi = () => null; window.showSaveFilePicker = async () => ({ name: 'Broken.pdf', createWritable: async () => { throw new Error('disk full'); } }); 0")
    try:
        app.js("window.__export = exportAs('pdf'); 0")
        app.wait("!S.busyExport && document.querySelector('#toast').textContent.includes('Broken.pdf')", 120, "the export to finish")
        check("Could not save" in app.js("document.querySelector('#toast').textContent"), "a failed write should say it could not save")
        check(app.js("!document.querySelector('#export').classList.contains('busy')"), "the export button should not stay busy")
        app.js("window.showSaveFilePicker = undefined; 0")
        app.js("window.__export = exportAs('pdf'); 0")
        app.wait("!S.busyExport && /Saved/.test(document.querySelector('#toast').textContent)", 120, "the download export")
        check("Exported" not in app.js("document.querySelector('#toast').textContent"), "every successful export should say Saved")
    finally:
        app.js("nativeApi = window.__native; window.showSaveFilePicker = window.__picker; 0")


def test_old_slide_files_are_cleaned(app):
    first = app.js("api('/api/slides_preview', { path: S.path, theme: 'midnight', density: 'less' })")
    url = first["pages"][0]["url"]
    combos = [(theme, density) for theme in ("paper", "sand", "forest", "midnight") for density in ("balanced", "more")]
    for theme, density in combos:
        app.js(f"api('/api/slides_preview', {{ path: S.path, theme: '{theme}', density: '{density}' }})")
    status = app.js(f"fetch({json.dumps(url)}).then((r) => r.status)")
    check(status == 404, f"the oldest preview images should be deleted once newer decks pile up, got {status}")


def test_cover_fields_follow_who_writes(app):
    app.js("localStorage.setItem('studio.who', 'work'); openCover()")
    time.sleep(0.6)
    labels = app.js("[...document.querySelectorAll('#panel label')].map((l) => l.textContent.trim())")
    for word in ("Candidate", "Session", "Category", "Supervisor", "Research question"):
        check(word not in labels, f"'{word}' should only show for IB writers: {labels}")
    check("Question" in labels, f"the question field should read Question: {labels}")
    check(app.js("!document.querySelector('#panel .hint')"), "the cover panel should not carry guidance text")
    app.js("closeSettings(); localStorage.setItem('studio.who', 'ib'); openCover()")
    time.sleep(0.6)
    labels = app.js("[...document.querySelectorAll('#panel label')].map((l) => l.textContent.trim())")
    check("Research question" in labels and "Session" in labels, f"IB writers keep their fields: {labels}")
    app.js("closeSettings()")
    time.sleep(0.4)


def test_cover_designer_has_one_layout_list_and_shared_buttons(app):
    check(app.js("typeof cvKeys === 'undefined' && typeof CV_TEMPLATES === 'undefined' && typeof cvTool === 'undefined'"), "the old full screen designer should be gone")
    check(app.js("typeof cvClose === 'function' && typeof cvDraw === 'function' && typeof cvEditText === 'function'"), "the page designer keeps the hooks other code calls")
    app.js("openCoverFree()")
    app.wait("CV.mode === 'page' && !!document.querySelector('.cover-tools')", 20, "the cover designer")
    time.sleep(0.6)
    sections = app.js("[...document.querySelectorAll('#panel .group-title, #panel h3, #panel .section-title')].map((n) => n.textContent.trim())")
    check(not any("Layouts" in s for s in sections) and app.js("!document.querySelector('#panel .cv-templates')"), f"the panel should not repeat the rail's Layouts list: {sections}")
    loose = app.js("[...document.querySelectorAll('.cover-tools button, #panel button')].filter((b) => !b.matches('.pill, .round, .list-row, .drop, .segments button, .swatch, .swatch-dot, .colour-swatch, .cards > *, [class*=chip], .sp-pill *, .sect-pill *')).map((b) => b.className)")
    check(not loose, f"every cover button should take a shared look: {loose}")
    app.js("cvShapeMenu(document.querySelector('.cover-tools .cv-tool'))")
    time.sleep(0.3)
    app.js("document.querySelector('.menu-list button').click()")
    time.sleep(0.3)
    bg = app.js("CV.boxes[CV.boxes.length - 1].p.bg")
    check(bg == app.js("cvInk()"), f"a new shape should take the cover colour, got {bg}")
    app.js("cvRestore(CV.history, CV.future); cvExitPage()")
    time.sleep(0.4)


def test_shape_buttons_use_the_shared_system(app):
    open_slides(app)
    loose = app.js("[...document.querySelectorAll('#shape button')].filter((b) => !b.matches('.pill, .round, .list-row, .sh-swatch, .sh-thumb, .pg-arrow, .segments button')).map((b) => b.className)")
    check(not loose, f"Shape buttons should use shared classes or be a named component: {loose}")
    app.js("closeShape()")


TESTS = [
    test_open_menus_keep_their_keys,
    test_radio_groups_keep_focus_and_arrow_keys,
    test_picking_a_format_cancels_the_slide_wait,
    test_board_edits_refresh_the_deck,
    test_document_preview_waits_for_pages,
    test_waiting_and_errors_read_plainly,
    test_one_export_action_follows_the_format,
    test_a_failed_save_says_so,
    test_old_slide_files_are_cleaned,
    test_cover_fields_follow_who_writes,
    test_cover_designer_has_one_layout_list_and_shared_buttons,
    test_shape_buttons_use_the_shared_system,
]


def main():
    app = App()
    passed = failed = 0
    try:
        app.fresh()
        for test in TESTS:
            start = time.time()
            try:
                test(app)
                passed += 1
                print(f"  pass  {test.__name__[5:]}  ({time.time() - start:.1f}s)", flush=True)
            except Exception:
                failed += 1
                print(f"  FAIL  {test.__name__[5:]}\n{traceback.format_exc(limit=3)}", flush=True)
                try:
                    app.js("typeof closeShape === 'function' && closeShape(); typeof closeMenu === 'function' && closeMenu(); 0")
                except Exception:
                    app.fresh()
    finally:
        app.close()
    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
