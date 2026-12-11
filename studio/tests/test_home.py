import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, home_open

STUDIO = Path(__file__).resolve().parent.parent

STUB = """(() => {
  if (!window.__api) window.__api = api;
  window.__calls = [];
  api = (path, body) => {
    window.__calls.push(path);
    const rule = (window.__stub || {})[path];
    if (rule === 'reject') return Promise.reject(new Error('offline'));
    if (rule === 'never') return new Promise(() => {});
    if (rule) return Promise.resolve(JSON.parse(JSON.stringify(rule)));
    return window.__api(path, body);
  };
  return 0;
})()"""

UNSTUB = "(() => { if (window.__api) api = window.__api; window.__stub = {}; return 0; })()"


def stub(app, rules):
    app.js(STUB)
    app.js(f"window.__stub = {json.dumps(rules)}; 0")


def calls(app, path):
    return app.js(f"(window.__calls || []).filter((p) => p === {json.dumps(path)}).length")


def home(app):
    app.js(UNSTUB)
    if not app.js("document.documentElement.classList.contains('home')"):
        home_open(app)
    app.js("S.showAll = false; S.recentQuery = ''; S.recentPick = null; if (document.getElementById('recentSearch')) document.getElementById('recentSearch').value = ''; showStart(S.startState); 0")
    time.sleep(0.6)


def test_first_run_has_a_blank_page_and_one_primary_action(app):
    app.fresh()
    home(app)
    app.js("showStart({ ...S.startState, recent: [] }); 0")
    time.sleep(1.2)
    seen = app.js(
        """(() => {
      const hero = document.getElementById('homeHero');
      const start = document.querySelector('#start .home-start');
      const kids = [...start.children].filter((el) => el.getClientRects().length);
      return {
        page: !!hero.querySelector('.home-sheet.front.blank') && !hero.hidden,
        cta: [...document.querySelectorAll('#start .pill.cta')].filter((el) => el.getClientRects().length).map((el) => el.textContent.trim()),
        sample: !!document.getElementById('homeSample') && hero.contains(document.getElementById('homeSample')),
        last: (kids[kids.length - 1] || {}).id || '',
        tiles: [...document.querySelectorAll('#startTiles .home-tile')].map((el) => el.textContent.trim()),
      };
    })()"""
    )
    check(seen["page"], f"first run should show a blank page on the desk: {seen}")
    check(len(seen["cta"]) == 1 and seen["cta"][0].startswith("Start writing"), f"first run should have one yellow Start writing: {seen}")
    check(seen["sample"], f"the sample link should sit with the first-run page, not under the storage line: {seen}")
    check(seen["last"] == "storageLine", f"the storage line should be the last thing on Home: {seen}")
    check(seen["tiles"][0] == "Blank" and "All templates" in seen["tiles"] and "Open a file" in seen["tiles"], f"tiles: {seen}")
    stub(app, {"/api/new": {"error": "Error: stubbed"}})
    app.js("document.activeElement && document.activeElement.blur && document.activeElement.blur(); 0")
    app.browser.key("Enter")
    app.wait("(window.__calls || []).includes('/api/new')", 5, "Enter to start a blank document on first run")
    app.js(UNSTUB)
    app.js("showStart({ ...S.startState }); 0")


def test_closing_the_gallery_does_not_replay_home(app):
    app.fresh()
    home(app)
    time.sleep(2.0)
    app.js("openGallery(); 0")
    app.wait("galleryOpen()", 5, "the gallery")
    time.sleep(0.6)
    app.js("closeGallery(); 0")
    time.sleep(0.15)
    replay = app.js("document.getElementById('start').classList.contains('home-in') || document.getElementById('start').classList.contains('entering')")
    check(not replay, "closing the gallery must not replay the Home entrance")


def test_going_home_animates_once_and_the_page_lands(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(1.2)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 10, "Home")
    double = app.js("document.getElementById('start').classList.contains('entering')")
    check(not double, "Home should not run a second entrance animation on top of its own")
    time.sleep(1.6)
    left = app.js("({ ghost: document.querySelectorAll('.home-ghost').length, flying: document.querySelectorAll('.home-sheet.flying').length })")
    check(left == {"ghost": 0, "flying": 0}, f"the page that flies home must land and leave nothing behind: {left}")


def test_show_all_recovers_when_the_library_fails(app):
    app.fresh()
    home(app)
    app.js("S.library = null; 0")
    stub(app, {"/api/library": "reject"})
    app.js("S.showAll = true; showStart(S.startState); 0")
    time.sleep(0.8)
    check(app.js("S.libraryLoading") is False, "a failed library load must not leave Show all stuck loading")
    app.js("homeFind('x'); 0")
    time.sleep(0.6)
    check(app.js("S.libraryLoading") is False, "a failed search must not stick either")
    app.js(UNSTUB)
    app.js("S.showAll = false; S.recentQuery = ''; document.getElementById('recentSearch').value = ''; showStart(S.startState); 0")


def test_home_does_not_refetch_storage_per_keystroke(app):
    app.fresh()
    home(app)
    stub(app, {})
    app.js("document.getElementById('homeAll').click(); 0")
    app.wait("document.getElementById('start').classList.contains('home-all')", 10, "all documents")
    app.js("const s = document.getElementById('recentSearch'); s.focus(); 0")
    for key in "steam":
        app.browser.type(key)
        time.sleep(0.15)
    time.sleep(0.6)
    check(calls(app, "/api/storage") == 0, f"typing in search should not refetch storage: {calls(app, '/api/storage')}")
    home(app)


def test_the_page_image_survives_caret_moves(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(1.0)
    app.js("(() => { const all = flowWhereAll(); all[S.path] = { ...(all[S.path] || {}), paper: { url: '/x.png', marks: [], y: 0.5, pos: 1 } }; localStorage.setItem('studio.where', JSON.stringify(all)); })(); 0")
    app.caret_to_paragraph("The")
    time.sleep(1.2)
    paper = app.js("(flowWhereAll()[S.path] || {}).paper || null")
    check(paper and paper.get("url") == "/x.png", f"moving the caret must keep the captured page image: {paper}")


def test_more_and_remove_are_real_buttons(app):
    app.fresh()
    home(app)
    app.js("document.getElementById('homeAll').click(); 0")
    app.wait("document.querySelectorAll('#recent .sheet-more').length", 10, "the more buttons")
    shape = app.js("[...document.querySelectorAll('#recent .sheet-more')].map((el) => [el.tagName, !!el.closest('button.sheet'), el.matches('.round')])")
    check(all(row == ["BUTTON", False, True] for row in shape), f"the card menu should be a real round button outside the card: {shape}")
    home(app)
    answer = app.js("openPath(S.startState.recent[0]).then(() => api('/api/save_template', { name: 'Guard template' }))")
    check(not answer.get("error"), f"saving a template: {answer}")
    home_open(app)
    app.js("GALLERY.items = null; openGallery(); 0")
    app.wait("!!document.querySelector('#gallery .g-drop')", 10, "my template")
    shape = app.js("(() => { const d = document.querySelector('#gallery .g-drop'); return [d.tagName, !!d.closest('.g-card'), d.matches('.round')]; })()")
    check(shape == ["BUTTON", False, True], f"remove template should be a real button outside the card: {shape}")
    stub(app, {"/api/remove_template": {"error": "Error: refused"}})
    app.js("document.querySelector('#gallery .g-drop').click(); 0")
    time.sleep(0.3)
    check(app.js("document.querySelector('#gallery .g-slot').hidden"), "removing should hide the template at once")
    check(app.js("[...document.querySelectorAll('#toast .toast-act')].some((b) => b.textContent === 'Undo')"), "removing should offer Undo")
    app.js("[...document.querySelectorAll('#toast .toast-act')].find((b) => b.textContent === 'Undo').click(); 0")
    time.sleep(0.3)
    check(not app.js("document.querySelector('#gallery .g-slot').hidden"), "Undo should bring the template back")
    app.js("document.querySelector('#gallery .g-drop').click(); galleryCommit(); 0")
    time.sleep(0.6)
    seen = app.js("({ back: !document.querySelector('#gallery .g-slot').hidden, bad: document.getElementById('toast').classList.contains('bad') })")
    check(seen == {"back": True, "bad": True}, f"a refused removal must show the template again and say why: {seen}")
    app.js(UNSTUB)
    app.js("document.querySelector('#gallery .g-drop').click(); galleryCommit(); 0")
    app.wait("!document.querySelector('#gallery .g-slot')", 10, "the template to be removed")
    app.js("closeGallery(); 0")


def test_storage_sheet_rows(app):
    app.fresh()
    home(app)
    app.js(
        "STORE.info = { current: 'C:/Docs', options: [{ kind: 'local', name: 'This computer', path: 'C:/Docs', exists: true }, { kind: 'onedrive', name: 'OneDrive', path: 'D:/OneDrive/Docs', exists: true }], count: 3 }; window.__choose = chooseFiles; chooseFiles = () => Promise.resolve([{ path: 'E:/Stick' }]); storageSheet(); 0"
    )
    time.sleep(0.5)
    for _ in range(2):
        app.js("document.querySelector('#storageSheet .storage-option.other').click(); 0")
        time.sleep(0.4)
    rows = app.js("[...document.querySelectorAll('#storageSheet .storage-option[data-path]')].map((r) => r.dataset.path)")
    check(rows.count("E:/Stick") == 1, f"choosing the same folder twice must not add a second row: {rows}")
    seen = app.js("[...document.querySelectorAll('#storageSheet .storage-option')].map((r) => [r.matches('.list-row'), r.getAttribute('role')])")
    check(all(row[0] for row in seen), f"rows should use the shared list row: {seen}")
    stub(app, {"/api/storage_set": "never"})
    app.js("document.querySelector('#storageSheet .storage-foot .pill.solid').click(); 0")
    time.sleep(0.2)
    go = app.js("(() => { const b = document.querySelector('#storageSheet .storage-foot .pill.solid'); return [b.classList.contains('busy'), b.textContent]; })()")
    check(go == [True, "Use this folder"], f"saving should show the shared busy state, not new words: {go}")
    app.js(UNSTUB)
    app.js("chooseFiles = window.__choose; storageClose(); STORE.info = null; storageLine(); 0")
    time.sleep(0.4)


def test_update_guards(app):
    app.fresh()
    stub(app, {"/api/update_download": {"stage": "downloading", "done": 1, "total": 10}, "/api/update_progress": "reject", "/api/update_install": "never"})
    app.js("UPDATE.info = { newer: true, canInstall: true, latest: '9.9', current: '1', news: null }; updateStart(); 0")
    time.sleep(4.5)
    stuck = app.js("({ stage: UPDATE.progress && UPDATE.progress.stage, polls: (window.__calls || []).filter((p) => p === '/api/update_progress').length })")
    time.sleep(1.2)
    later = app.js("(window.__calls || []).filter((p) => p === '/api/update_progress').length")
    check(stuck["stage"] == "error" and later == stuck["polls"], f"a failing download poll must stop and say so: {stuck} then {later}")
    app.js("updateInstall(); updateInstall(); 0")
    time.sleep(0.6)
    check(calls(app, "/api/update_install") == 1, f"two clicks must install once: {calls(app, '/api/update_install')}")
    app.js(UNSTUB)
    app.js("UPDATE.installing = false; document.getElementById('updateNote') && document.getElementById('updateNote').remove(); 0")
    app.js("UPDATE.info = { current: 'x', news: { version: 'x', items: [['A', 'B']] } }; whatsNew(true); whatsNew(true); 0")
    time.sleep(0.5)
    check(app.js("document.querySelectorAll('#newsSheet').length") == 1, "What's new must never open twice")
    check(app.js("document.querySelector('#newsSheet .news-foot .pill').textContent") == "Done", "What's new closes with Done")
    app.browser.key("Escape")
    time.sleep(0.4)


def test_tour_resize_keeps_the_outline_as_it_was(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '0'); renderOutline(); 0")
    app.js("startTour(true); 0")
    app.wait("!!TOUR.root", 5, "the tour")
    index = app.js("TOUR_STEPS.findIndex((s) => s.title === 'Your outline')")
    check(index >= 0, "the tour should have an outline step")
    app.js(f"leaveStep(); TOUR.index = {index}; paintTour(); 0")
    time.sleep(0.8)
    for _ in range(4):
        app.js("window.dispatchEvent(new Event('resize')); 0")
        time.sleep(0.25)
    time.sleep(0.6)
    app.js("endTour(); 0")
    time.sleep(0.5)
    check(app.js("localStorage.getItem('studio.outline')") == "0", "the outline should close again after the tour, even after a resize")


def test_enter_under_the_colour_picker_stays_home(app):
    app.fresh()
    home(app)
    app.js("localStorage.removeItem('studio.themed'); localStorage.setItem('studio.welcomed', '1'); pickTheme(); 0")
    app.wait("!!document.querySelector('.theme-pick')", 5, "the colour picker")
    app.js("document.activeElement && document.activeElement.blur && document.activeElement.blur(); 0")
    app.browser.key("Enter")
    time.sleep(1.0)
    check(app.js("document.documentElement.classList.contains('home')"), "Enter under the colour picker must not open a document")
    app.js("document.querySelector('.theme-pick .tour-next').click(); 0")
    time.sleep(0.5)


def test_home_keyboard(app):
    app.fresh()
    home(app)
    app.js("document.activeElement && document.activeElement.blur && document.activeElement.blur(); 0")
    app.browser.key("ArrowDown")
    time.sleep(0.2)
    check(app.js("document.activeElement.matches('.home-go')"), "the first arrow key should land on Continue writing")
    app.browser.key("ArrowDown")
    time.sleep(0.2)
    check(app.js("document.activeElement.matches('#startTiles button, #recent button.sheet')"), "ArrowDown should move to the documents or tiles below")
    app.browser.press_text("s")
    app.wait("document.getElementById('start').classList.contains('home-all') && document.activeElement.id === 'recentSearch'", 5, "typing to find a document")
    check(app.js("document.getElementById('recentSearch').value") == "s", "the typed letter should go into the search")
    app.browser.key("Escape")
    app.wait("!document.getElementById('start').classList.contains('home-all')", 5, "Escape back to Home")


def test_home_area_rules(app):
    app.fresh()
    home(app)
    app.js("welcomeSheet(); 0")
    time.sleep(0.6)
    rows = app.js("[...document.querySelectorAll('.welcome-choice')].map((r) => [r.matches('.list-row'), r.getAttribute('role'), r.getAttribute('aria-checked')])")
    check(rows and all(row[0] and row[1] == "radio" and row[2] in ("true", "false") for row in rows), f"welcome choices should be shared radio rows: {rows}")
    check(app.js("document.querySelector('.welcome-sub').textContent") == "Just write. It formats itself.", "the tagline stays")
    app.js("welcomeClose(); helpOpen(); 0")
    time.sleep(0.6)
    hand = app.js(
        """(() => {
      const picks = ['#start .recent-title', '#startTiles .home-tile-name', '#helpSheet .help-act', '.keys-head', '#homeHero .home-kick'];
      return picks.flatMap((sel) => [...document.querySelectorAll(sel)].slice(0, 1).map((el) => [sel, getComputedStyle(el).fontFamily]));
    })()"""
    )
    check(hand and not [row for row in hand if "Caveat" in row[1]], f"no handwriting outside margin notes: {hand}")
    help_buttons = app.js("[...document.querySelectorAll('#helpSheet .help-act')].every((b) => b.matches('.list-row'))")
    check(help_buttons, "help actions should be shared list rows")
    check(not app.js("[...document.querySelectorAll('#helpSheet svg')].some((s) => s.outerHTML.includes('sparkle'))"), "no sparkle icons")
    app.js("helpClose(); flowShortcuts(); 0")
    time.sleep(0.6)
    title = app.js("(() => { const t = document.querySelector('.keys-title'); if (!t) return null; const s = getComputedStyle(t); return [s.textTransform, s.fontSize, s.letterSpacing]; })()")
    check(title is None or (title[0] == "none" and title[1] == "13.5px"), f"shortcut group titles should not be letter-spaced capitals: {title}")
    app.browser.key("Escape")
    time.sleep(0.4)
    bad = []
    for name in ("home.css", "gallery.css"):
        for number, line in enumerate((STUDIO / name).read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"font:\s*[^;]*\s\S+\s+inherit;", line) or re.search(r"font:\s*\d[^;]*\binherit;", line):
                bad.append(f"{name}:{number}")
    for name, selectors in (("flow.css", (".keys-title", ".help-act", ".help-q summary")), ("shell.css", (".welcome-", ".storage-"))):
        text = (STUDIO / name).read_text(encoding="utf-8")
        for block in re.findall(r"([^{}]+)\{([^{}]*)\}", text):
            if any(sel in block[0] for sel in selectors) and re.search(r"font:\s*\d[^;]*\binherit;", block[1]):
                bad.append(f"{name}: {block[0].strip()}")
    check(not bad, f"invalid font shorthands drop the whole declaration: {bad}")
    check(app.js("getComputedStyle(document.querySelector('#gallery') || document.body).backdropFilter") in ("none", None), "no backdrop blur")


def test_launch_draws_home_once(app):
    app.fresh()
    home(app)
    app.browser.send("Page.addScriptToEvaluateOnNewDocument", {"source": """
      window.__tiles = [];
      window.__chrome = [];
      new MutationObserver(() => {
        const box = document.getElementById('startTiles');
        if (box) {
          const n = box.querySelectorAll('.home-tile:not(.more)').length;
          if (!window.__tiles.length || window.__tiles[window.__tiles.length - 1] !== n) window.__tiles.push(n);
        }
      }).observe(document, { subtree: true, childList: true, attributes: true });
      (function frame() {
        const bar = document.getElementById('checkBtn');
        if (bar && document.documentElement.classList.contains('booting')) window.__chrome.push(getComputedStyle(bar).visibility);
        if (!document.documentElement.classList.contains('home')) requestAnimationFrame(frame);
      })();
    """})
    app.browser.go(app.url)
    app.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 15, "Home after launch")
    time.sleep(2.0)
    seen = app.js("({ tiles: window.__tiles.filter((n) => n > 0), chrome: [...new Set(window.__chrome)] })")
    check(len(set(seen["tiles"])) == 1 and seen["tiles"][0] >= 2, f"Home should draw its tiles once at launch: {seen}")
    check(seen["chrome"] in ([], ["hidden"]), f"editor controls must not flash before Home: {seen}")


TESTS = [
    test_first_run_has_a_blank_page_and_one_primary_action,
    test_closing_the_gallery_does_not_replay_home,
    test_going_home_animates_once_and_the_page_lands,
    test_show_all_recovers_when_the_library_fails,
    test_home_does_not_refetch_storage_per_keystroke,
    test_the_page_image_survives_caret_moves,
    test_more_and_remove_are_real_buttons,
    test_storage_sheet_rows,
    test_update_guards,
    test_tour_resize_keeps_the_outline_as_it_was,
    test_enter_under_the_colour_picker_stays_home,
    test_home_keyboard,
    test_home_area_rules,
    test_launch_draws_home_once,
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
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
