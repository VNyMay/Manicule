import hashlib
import json
import re
import sys
import time
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, home_open, press
from hands import CTRL, SIZES, click, key, menu_item, normal_window, window, write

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
    check(len(seen["tiles"]) == 6 and "Blank" not in seen["tiles"], f"the big page is the blank document, the row below holds templates only: {seen}")
    ways = app.js("[...document.querySelectorAll('#homeHero .home-foot button, .home-start .recent-head button')].filter((el) => el.getClientRects().length).map((el) => el.textContent.trim())")
    check([way.replace("Enter", "") for way in ways] == ["Start writing", "Show me how", "Open the sample", "Files", "Draft with AI", "Show all"], f"every way to start should be on the first Home once: {ways}")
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
    check(title is None or (title[0] == "none" and title[1] == "14px"), f"shortcut group titles should not be letter-spaced capitals: {title}")
    app.browser.key("Escape")
    time.sleep(0.4)
    bad = []
    for name in ("home.css", "home-all.css", "gallery.css"):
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


def test_help_highlight_follows_an_open_answer(app):
    app.fresh()
    app.js("helpOpen(); 0")
    app.wait("document.querySelectorAll('#helpSheet .help-q').length > 3", 8, "the Help questions")
    time.sleep(0.8)
    spot = app.js("(() => { const r = document.querySelector('#helpSheet .help-q summary').getBoundingClientRect(); return [r.left + 80, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0] - 6, "y": spot[1] - 2})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    time.sleep(0.6)
    sizes = "(() => { const row = document.querySelector('#helpSheet .help-q'); const q = row.querySelector('summary'); const hl = document.querySelector('#helpSheet .help-list > .menu-hl'); return [Math.round(row.getBoundingClientRect().height), Math.round(q.getBoundingClientRect().height), Math.round(hl.getBoundingClientRect().height), hl.classList.contains('on')]; })()"
    shut = app.js(sizes)
    check(shut[3] and abs(shut[1] - shut[2]) <= 2, f"the highlight should cover the question under the pointer: {shut}")
    app.browser.click(*spot)
    time.sleep(0.9)
    opened = app.js(sizes)
    check(opened[0] > shut[0] + 10 and abs(opened[1] - opened[2]) <= 2, f"an open answer should grow its row while the highlight stays on the question line: {opened} after {shut}")
    app.browser.click(*spot)
    time.sleep(0.9)
    closed = app.js(sizes)
    check(abs(closed[0] - shut[0]) <= 2 and abs(closed[1] - closed[2]) <= 2, f"the row should shrink back when the answer closes: {closed}")
    app.js("helpClose(); 0")
    time.sleep(0.4)


def test_template_group_folds_with_motion(app):
    app.fresh()
    home(app)
    app.js("openGallery(); 0")
    app.wait("!!document.querySelector('#gallery .g-more') && !document.getElementById('gallery').hidden", 8, "the template gallery")
    time.sleep(0.9)
    if app.js("document.querySelector('#gallery .g-more').hidden"):
        app.js("closeGallery(); 0")
        return
    state = "(() => { const s = [...document.querySelectorAll('#gallery [data-quiet=\"1\"]')][0]; return [s.hidden, s.getAnimations().length, Math.round(s.getBoundingClientRect().height)]; })()"
    app.js("document.querySelector('#gallery .g-more').click(); 0")
    time.sleep(0.08)
    opening = app.js(state)
    check(not opening[0] and opening[1] > 0, f"the tucked templates should unfold with motion: {opening}")
    time.sleep(0.7)
    full = app.js(state)
    app.js("document.querySelector('#gallery .g-more').click(); 0")
    time.sleep(0.08)
    closing = app.js(state)
    check(not closing[0] and closing[1] > 0 and closing[2] <= full[2], f"the tucked templates should fold away with motion, not vanish: {closing} from {full}")
    time.sleep(0.6)
    check(app.js(state)[0], "the tucked templates should be hidden once folded")
    app.js("closeGallery(); 0")
    time.sleep(0.5)


def test_show_all_has_a_close_button(app):
    app.fresh()
    home(app)
    check(app.js("document.getElementById('recentClose').hidden"), "the close button belongs to the All documents view only")
    app.js("homeLibrary().then(() => { S.showAll = true; showStart(S.startState); }); 0")
    app.wait("document.getElementById('start').classList.contains('home-all')", 8, "the All documents view")
    time.sleep(0.5)
    seen = app.js("(() => { const b = document.getElementById('recentClose'); return [b.hidden, b.getClientRects().length, b.getBoundingClientRect().left, document.querySelectorAll('#recent .sheet-more-all').length]; })()")
    check(not seen[0] and seen[1] > 0 and seen[3] == 0, f"All documents should show one close button and no second way back: {seen}")
    app.js("(() => { const box = document.getElementById('recentSearch'); box.value = 'zzzz'; box.dispatchEvent(new Event('input')); })(); 0")
    app.wait("!!document.querySelector('#recent .recent-empty')", 8, "the empty search")
    left = app.js("(() => { const b = document.getElementById('recentClose'); return b.hidden ? null : b.getBoundingClientRect().left; })()")
    check(left is not None and abs(left - seen[2]) < 1, f"the close button should stay where it is while searching: {seen[2]} then {left}")
    app.js("document.getElementById('recentClose').click(); 0")
    app.wait("!document.getElementById('start').classList.contains('home-all')", 8, "home after closing All documents")
    check(app.js("document.getElementById('recentClose').hidden"), "the close button should leave with the view")


FIRST_CARD = """(() => {
  const cards = [...document.querySelectorAll('#recent > *')].filter((card) => card.getClientRects().length);
  const size = (card) => { const r = card.querySelector('.home-stack > .home-sheet').getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; };
  const card = document.querySelector('#recent > .home-new');
  return {
    first: cards[0] === card,
    name: card.querySelector('.sheet-title').textContent,
    under: card.querySelector('.sheet-where').textContent,
    sizes: [...new Set(cards.map((item) => size(item).join('x')))],
    extras: card.querySelectorAll('.home-ribbon, .home-stack-sheet').length,
    plus: card.querySelector('svg').getAttribute('width'),
    blanks: document.querySelectorAll('#startTiles [data-template=""]').length,
  };
})()"""


def test_new_document_is_the_first_page_in_recent(app):
    app.fresh()
    home(app)
    try:
        app.js("showStart({ ...S.startState, recent: [S.startState.recent[0], 'C:/x/Second.txt', 'C:/x/Third.txt'] }); 0")
        time.sleep(1.2)
        seen = app.js(FIRST_CARD)
        check(seen["first"] and seen["name"] == "New document" and seen["under"] == "Ctrl N", f"New document should lead the Recent row: {seen}")
        check(len(seen["sizes"]) == 1 and seen["extras"] == 0 and seen["plus"] == "28", f"it should be one plain page the size of the others: {seen}")
        check(seen["blanks"] == 0, f"the template row should not repeat the blank page: {seen}")
        app.js("document.getElementById('recentBox').scrollIntoView({ block: 'end', behavior: 'instant' }); 0")
        time.sleep(0.4)
        click(app, "document.querySelector('#recent > .home-new')")
        app.wait("!document.documentElement.classList.contains('home') && FLOW.on && !!FLOW.editor && /^Untitled document/.test(S.name || '')", 15, "one click to open a blank page")
    finally:
        app.js("fetch('/api/state').then((reply) => reply.json()).then((state) => { S.startState = state; }); 0")
        time.sleep(0.6)


def test_one_document_puts_new_document_before_the_templates(app):
    app.fresh()
    home(app)
    one = app.js("S.startState.recent[0]")
    try:
        look_show_all(app, [one], [one])
        seen = app.js("({ box: document.getElementById('recentBox').hidden, tiles: [...document.querySelectorAll('#startTiles .home-tile')].map((tile) => tile.textContent.trim()), files: document.getElementById('openEssay').getClientRects().length })")
        check(seen["box"] and seen["tiles"][0] == "New document" and len(seen["tiles"]) == 6 and seen["files"], f"with one document the template row should start with New document and keep Files: {seen}")
        look_show_all(app, [one], [one, str(Path(one).with_name("Another one.txt"))])
        seen = app.js("({ box: document.getElementById('recentBox').hidden, first: document.querySelector('#startTiles .home-tile').textContent.trim(), card: document.querySelectorAll('#recent > .home-new').length })")
        check(not seen["box"] and seen["first"] != "New document" and seen["card"] == 1, f"New document should be offered once: {seen}")
    finally:
        app.js(UNSTUB)
        app.js("HOME.paths = null; showStart(S.startState); 0")


def test_the_welcome_can_be_skipped_and_never_comes_back(app):
    app.fresh()
    home(app)
    app.js("['studio.themed', 'studio.welcomed', 'studio.who', 'studio.who-skipped', 'studio.toured', 'studio.learn'].forEach((key) => localStorage.removeItem(key)); showStart({ ...S.startState, recent: [] }); pickTheme(); 0")
    try:
        app.wait("!!document.querySelector('#welcomeSheet .welcome-skip')", 8, "the welcome with a Skip")
        time.sleep(0.6)
        click(app, "document.querySelector('#welcomeSheet .welcome-skip')")
        app.wait("!document.getElementById('welcomeSheet')", 6, "the welcome to leave")
        time.sleep(1.2)
        seen = app.js("({ over: document.querySelectorAll('.learn-offer, .tour, .keys-back').length, card: [...document.querySelectorAll('#learnCard')].filter((el) => el.getClientRects().length).length, go: document.querySelectorAll('#homeHero .home-go').length, how: document.querySelectorAll('#homeHero .home-learn').length })")
        check(seen == {"over": 0, "card": 0, "go": 1, "how": 1}, f"after Skip nothing should cover Home or ask again, lessons are one button: {seen}")
        app.js("welcomeAsk(); 0")
        time.sleep(0.4)
        check(not app.js("!!document.getElementById('welcomeSheet')"), "a skipped question should not come back at the next start")
        app.browser.key("Enter")
        app.wait("!document.documentElement.classList.contains('home') && FLOW.on && !!FLOW.editor && FLOW.editor.view.hasFocus()", 15, "Enter to start a blank page")
        for char in "My first line":
            key(app, char)
            time.sleep(0.05)
        time.sleep(0.8)
        seen = app.js("({ text: FLOW.editor.state.doc.textContent, over: document.querySelectorAll('.learn-offer, .tour, .keys-back').length })")
        check(seen["text"] == "My first line" and seen["over"] == 0, f"the first words should land on an uncovered page: {seen}")
    finally:
        app.js("localStorage.removeItem('studio.who-skipped'); localStorage.setItem('studio.who', 'ib'); localStorage.setItem('studio.welcomed', '1'); localStorage.setItem('studio.themed', '1'); localStorage.setItem('studio.toured', '1'); 0")


def test_the_first_letters_survive_a_slow_computer(app):
    app.fresh()
    home(app)
    time.sleep(0.5)
    try:
        app.browser.send("Emulation.setCPUThrottlingRate", {"rate": 8})
        click(app, "[...document.querySelectorAll('#startTiles .home-tile, .home-new, #newBtn')].find((el) => el.getClientRects().length)")
        app.wait("!document.documentElement.classList.contains('home') && FLOW.on && !!FLOW.editor && FLOW.editor.view.hasFocus()", 40, "a blank page with the caret in it")
        for char in "My first line":
            key(app, char)
            time.sleep(0.02)
        app.wait("FLOW.editor.state.doc.textContent.endsWith('line')", 20, "the words to arrive")
        said = app.js("FLOW.editor.state.doc.textContent")
        check(said == "My first line", f"letters typed while the page settles should be kept: {said}")
    finally:
        app.browser.send("Emulation.setCPUThrottlingRate", {"rate": 1})


def test_a_choice_in_the_welcome_leads_straight_to_the_first_page(app):
    app.fresh()
    home(app)
    app.js("['studio.themed', 'studio.welcomed', 'studio.who', 'studio.who-skipped', 'studio.toured', 'studio.learn'].forEach((key) => localStorage.removeItem(key)); showStart({ ...S.startState, recent: [] }); pickTheme(); 0")
    try:
        app.wait("!!document.querySelector('#welcomeSheet .welcome-choice')", 8, "the welcome")
        time.sleep(0.5)
        app.js("document.querySelector('.welcome-choice[data-who=work]').click(); 0")
        app.wait("!document.getElementById('welcomeSheet') && localStorage.getItem('studio.who') === 'work'", 6, "the choice to be kept")
        time.sleep(1)
        seen = app.js("({ over: document.querySelectorAll('.learn-offer, .tour, .keys-back').length, title: document.querySelector('#homeHero .home-title').textContent, tile: document.querySelector('#startTiles .home-tile').textContent.trim() })")
        check(seen == {"over": 0, "title": "Your first page", "tile": "Letter"}, f"one answer should lead to the first page, with fitting templates: {seen}")
        app.js("window.__learned = 0; window.__course = learnCourse; learnCourse = () => { window.__learned += 1; }; document.querySelector('#homeHero .home-learn').click(); learnCourse = window.__course; 0")
        check(app.js("window.__learned") == 1, "Show me how should start the lessons")
    finally:
        app.js("localStorage.setItem('studio.who', 'ib'); localStorage.setItem('studio.toured', '1'); whoRefresh(); showStart(S.startState); 0")


def test_templates_used_last_come_back_first(app):
    app.fresh()
    home(app)
    try:
        app.js("localStorage.setItem('studio.who', 'ib'); localStorage.setItem('studio.templatesUsed', JSON.stringify(['letter', 'tok-essay'])); openGallery(); 0")
        app.wait("document.querySelectorAll('#gallery .g-section').length >= 4", 10, "the gallery")
        time.sleep(0.8)
        first = app.js("(() => { const section = document.querySelector('#gallery .g-section'); return [section.dataset.group, ...[...section.querySelectorAll('.g-card')].map((card) => card.dataset.template)]; })()")
        check(first == ["Recent", "", "letter", "tok-essay"], f"Blank and the templates used last should lead: {first}")
        jumps = app.js("[...document.querySelectorAll('#gallery .g-jump button')].map((button) => [button.dataset.to, button.classList.contains('on')])")
        check(jumps[0] == ["Recent", True] and [jump[0] for jump in jumps[1:]] == ["Core", "Subjects", "Languages", "General"], f"the control should name every group: {jumps}")
        app.js("document.querySelector('#gallery .g-jump button[data-to=Languages]').click(); 0")
        app.wait("document.querySelector('#gallery .g-jump button.on').dataset.to === 'Languages' && document.getElementById('gallery').scrollTop > 100", 6, "the control to go to Languages")
        app.js("document.getElementById('gallery').scrollTo({ top: 0, behavior: 'instant' }); 0")
        app.wait("document.querySelector('#gallery .g-jump button.on').dataset.to === 'Recent'", 6, "the control to follow the scroll back")
    finally:
        app.js("closeGallery(); localStorage.removeItem('studio.templatesUsed'); 0")
        time.sleep(0.5)


def test_home_can_change_colours(app):
    app.fresh()
    check(app.js("!document.getElementById('coloursBtn') || !document.getElementById('coloursBtn').getClientRects().length"), "the colours button is for the home screen, a document has Design")
    home(app)
    check(app.js("document.getElementById('coloursBtn').getClientRects().length") > 0, "home should offer App settings")
    spot = app.js("(() => { const r = document.getElementById('coloursBtn').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(*spot)
    app.wait("S.settingsOpen && !!document.querySelector('#panel .set-page[data-section=appearance]:not([hidden]) .theme')", 5, "App settings")
    time.sleep(0.6)
    on_top = app.js("(() => { const r = document.getElementById('panel').getBoundingClientRect(); const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!el && !!el.closest('#panel'); })()")
    check(on_top, "App settings should sit above the home screen, not behind it")
    app.browser.click(*spot)
    app.wait("!S.settingsOpen", 5, "App settings to close")
    time.sleep(0.4)


def test_cursor_light_hugs_the_tilted_page(app):
    app.fresh()
    home(app)
    check(app.js("!!document.querySelector('#start .home-desk .home-sheet.front')"), "home should show the last document as a tilted page")
    box = app.js("(() => { const r = document.querySelector('#start .home-desk .home-sheet.front').getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()")
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    for step in range(6):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": cx - 30 + step * 6, "y": cy})
        time.sleep(0.05)
    time.sleep(0.5)
    light = app.js("(() => { const l = document.querySelector('.feel-light.feel-item.on'); if (!l) return null; const r = l.getBoundingClientRect(); return [l.style.clipPath.slice(0, 8), r.left, r.top, r.right, r.bottom]; })()")
    check(light and light[0] == "polygon(", f"the light on the home page should be cut to the tilted sheet: {light}")
    box = app.js("(() => { const r = document.querySelector('#start .home-desk .home-sheet.front').getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()")
    check(all(abs(a - b) <= 3 for a, b in zip(light[1:], box)), f"the light should sit on the sheet, not on a bigger box: {light[1:]} against {box}")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 6, "y": 500})
    time.sleep(0.6)
    check(app.js("!document.querySelector('.feel-light.feel-item.on')"), "the light should fade once the pointer leaves the page")


def test_cursor_light_stays_on_the_tile_paper(app):
    app.fresh()
    home(app)
    paper = "(() => { const p = document.querySelector('#startTiles .home-tile:not(.more) .home-tile-page'); const r = p.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()"
    app.js("document.querySelector('#startTiles .home-tile:not(.more)').scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.6)
    box = app.js(paper)
    cx, cy = (box[0] + box[2]) / 2, box[3] - 12
    for step in range(6):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": cx - 20 + step * 4, "y": cy})
        time.sleep(0.05)
    time.sleep(0.6)
    light = app.js("(() => { const l = document.querySelector('.feel-light.feel-item.on'); if (!l) return null; const r = l.getBoundingClientRect(); return [l.style.clipPath.slice(0, 8), r.left, r.top, r.right, r.bottom]; })()")
    box = app.js(paper)
    check(light and light[0] == "polygon(", f"the light on a New tile should be cut to its paper: {light}")
    check(all(abs(a - b) <= 3 for a, b in zip(light[1:], box)), f"the light should stop at the paper, not spill over the name below: {light[1:]} against {box}")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 6, "y": 500})
    time.sleep(0.5)


STACKS = """(() => {
  const box = (el) => { if (!el || !el.getClientRects().length) return null; const r = el.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  const hero = document.querySelector('#homeHero .home-stack');
  return {
    hero: hero && { edges: Number(hero.dataset.edges), sheets: hero.querySelectorAll('.home-stack-sheet').length, width: hero.getBoundingClientRect().width, ribbon: box(hero.querySelector('.home-ribbon')), meta: (document.querySelector('#homeHero .home-meta') || {}).textContent || '' },
    head: box(document.querySelector('#recentBox .recent-head')),
    cards: [...document.querySelectorAll('#recent button.sheet.stacked')].filter((card) => card.getClientRects().length).map((card) => {
      const stack = card.querySelector('.home-stack');
      return { path: card.dataset.path, edges: Number(stack.dataset.edges), sheets: stack.querySelectorAll('.home-stack-sheet').length, width: stack.getBoundingClientRect().width, where: card.querySelector('.sheet-where').textContent, ribbon: box(stack.querySelector('.home-ribbon')), title: box(card.querySelector('.sheet-title')), meta: box(card.querySelector('.sheet-where')) };
    }),
  };
})()"""


def ribbons_clear(seen, label):
    for card in seen["cards"]:
        ribbon, title = card["ribbon"], card["title"]
        check(ribbon and title, f"every stack should show its ribbon and title {label}: {card}")
        check(ribbon[3] <= title[1] - 1, f"the ribbon must never cover the title {label}: {card}")
    if seen["hero"] and seen["hero"]["ribbon"] and seen["head"]:
        check(seen["hero"]["ribbon"][3] <= seen["head"][1], f"the hero ribbon must stay clear of the Recent row {label}: {seen['hero']['ribbon']} vs {seen['head']}")


def test_stacks_follow_the_page_count_and_ribbons_clear_the_titles(app):
    app.fresh()
    stamp = app.js("({ pages: peekRead(S.path).pages, seen: peekRead(S.path).seen, real: S.pages.length })")
    check(stamp["pages"] == stamp["real"] and stamp["pages"] >= 1, f"the page count should be stored when the pages are drawn: {stamp}")
    check(isinstance(stamp["seen"], (int, float)) and abs(stamp["seen"] - time.time()) < 600, f"the open time should be stored with it: {stamp}")
    home(app)
    counts = {"One page": 1, "Three pages": 3, "Six pages": 6, "Forty pages": 40, "Never drawn": 0}
    paths = {name: f"C:/x/{name}.txt" for name in counts}
    store = {path: {"pages": counts[name], "words": 100} for name, path in paths.items() if counts[name]}
    real = app.js("S.startState.recent[0]")
    try:
        app.js(f"(() => {{ const all = JSON.parse(localStorage.getItem('studio.peek') || '{{}}'); Object.assign(all, {json.dumps(store)}); localStorage.setItem('studio.peek', JSON.stringify(all)); showStart({{ ...S.startState, recent: [{json.dumps(real)}, ...{json.dumps(list(paths.values()))}] }}); }})(); 0")
        window_size(app, 1440, 900)
        time.sleep(1.2)
        seen = app.js(STACKS)
        hero_pages = app.js("peekRead(S.startState.recent[0]).pages")
        check(seen["hero"]["edges"] == min(hero_pages - 1, 10) and seen["hero"]["sheets"] == seen["hero"]["edges"], f"the hero stack should be as deep as its pages: {hero_pages} pages, {seen['hero']}")
        check(f"{hero_pages} pages" in seen["hero"]["meta"] or (hero_pages == 1 and "1 page" in seen["hero"]["meta"]), f"the hero should say its real page count: {seen['hero']}")
        by_path = {card["path"]: card for card in seen["cards"]}
        for name, pages in counts.items():
            card = by_path[paths[name]]
            want = min(pages - 1, 10) if pages else 2
            check(card["edges"] == want and card["sheets"] == want, f"{name} should draw {want} sheet edges: {card}")
            if pages:
                check(card["where"].startswith(f"{pages} {'page' if pages == 1 else 'pages'}"), f"{name} should say its real page count: {card['where']!r}")
            else:
                check("page" not in card["where"], f"an unknown page count must never be shown: {card['where']!r}")
        ribbons_clear(seen, "at 1440x900")
        for width, height in ((1280, 760), (1700, 1000), (1920, 1080), (900, 760), (640, 760), (420, 820)):
            window_size(app, width, height)
            ribbons_clear(app.js(STACKS), f"at {width}x{height}")
        window_size(app, 390, 844)
        app.js("document.documentElement.classList.add('phone'); homeTurned(); 0")
        time.sleep(0.8)
        phone = app.js(STACKS)
        ribbons_clear(phone, "on a phone")
        check(len(phone["cards"]) == 3 and max(card["width"] for card in phone["cards"]) <= phone["hero"]["width"], f"a phone should show one compact row of stacks, none larger than the hero: {phone}")
        app.js("document.documentElement.classList.remove('phone'); 0")
        window_size(app, 1280, 760)
        deep = by_path[paths["Forty pages"]]
        stack = app.js(f"(() => {{ const card = [...document.querySelectorAll('#recent button.sheet.stacked')].find((item) => item.dataset.path === {json.dumps(paths['Forty pages'])}); card.scrollIntoView({{ block: 'center' }}); const r = card.querySelector('.home-stack').getBoundingClientRect(); return [r.left + r.width * 0.2, r.top + r.height * 0.8]; }})()")
        for step in range(5):
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": stack[0] + step * 4, "y": stack[1]})
            time.sleep(0.05)
        time.sleep(1.0)
        ribbons_clear(app.js(STACKS), "while a stack is hovered and fanned")
        check(deep["edges"] == 10, f"forty pages should be capped at ten edges: {deep}")
    finally:
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 4, "y": 300})
        window_size(app, 1280, 760)
        app.js("showStart(S.startState); 0")


FOLD = """(() => {
  const cards = [...document.querySelectorAll('#recent button.sheet.stacked')].filter((card) => card.getClientRects().length);
  const lines = cards.map((card) => { const range = document.createRange(); range.selectNodeContents(card.querySelector('.sheet-title')); return new Set([...range.getClientRects()].filter((rect) => rect.width).map((rect) => Math.round(rect.top))).size; });
  return { shown: cards.length, bottom: Math.max(...cards.map((card) => card.querySelector('.sheet-where').getBoundingClientRect().bottom)), lines, height: innerHeight, scroll: document.getElementById('start').scrollTop };
})()"""


def test_recent_row_ends_above_the_fold_at_the_owner_size(app):
    app.fresh()
    home(app)
    names = ["Quarterly notes on the riverside project", "Field guide to the birds of the city", "Notes on a long and slow summer", "Enzyme activity and temperature", "Caffeine, a short history of a drug"]
    paths = [f"C:/x/{name}.txt" for name in names]
    store = {path: {"pages": 14, "words": 4000} for path in paths}
    try:
        app.js(f"(() => {{ const all = JSON.parse(localStorage.getItem('studio.peek') || '{{}}'); Object.assign(all, {json.dumps(store)}); localStorage.setItem('studio.peek', JSON.stringify(all)); }})(); 0")
        for width, height, scale in ((1700, 1000, 1.5), (1920, 1080, 1)):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})
            time.sleep(0.6)
            app.js(f"showStart({{ ...S.startState, recent: [S.startState.recent[0], ...{json.dumps(paths)}] }}); document.getElementById('start').scrollTop = 0; 0")
            time.sleep(1.8)
            seen = app.js(FOLD)
            check(seen["shown"] == 5 and max(seen["lines"]) == 2, f"the check needs five recent stacks with two-line titles at {width}x{height}: {seen}")
            check(seen["bottom"] <= seen["height"] - 16, f"the whole Recent row should sit above the fold at {width}x{height}: {seen}")
    finally:
        window_size(app, 1280, 760)
        app.js("showStart(S.startState); 0")


HOVER = """(() => {
  const card = document.querySelectorAll('#recent button.sheet.stacked')[0];
  const top = getComputedStyle(card.querySelector('.home-stack > .home-sheet'));
  const deep = card.querySelector('.home-stack-sheet');
  return { lift: top.translate, turn: top.rotate, fan: deep ? getComputedStyle(deep).rotate : 'none', scale: getComputedStyle(card.querySelector('.home-stack')).scale };
})()"""


def test_stacks_answer_hover_and_press_by_motion_level(app):
    app.fresh()
    home(app)
    more = ["C:/x/Stack one.txt", "C:/x/Stack two.txt"]
    try:
        app.js(f"(() => {{ const all = JSON.parse(localStorage.getItem('studio.peek') || '{{}}'); all[{json.dumps(more[0])}] = {{ pages: 7 }}; localStorage.setItem('studio.peek', JSON.stringify(all)); showStart({{ ...S.startState, recent: [S.startState.recent[0], ...{json.dumps(more)}] }}); }})(); 0")
        time.sleep(1.6)
        spot = app.js("(() => { const stack = document.querySelector('#recent button.sheet.stacked .home-stack'); stack.scrollIntoView({ block: 'center' }); const r = stack.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, matchMedia('(hover: hover)').matches]; })()")
        check(spot[2], "the desktop test window should report a hovering pointer")
        time.sleep(0.4)
        rest = app.js(HOVER)
        check(rest["fan"] in ("none", "0deg") and rest["lift"] in ("none", "0px", "0px 0px"), f"a stack at rest lies flat: {rest}")
        for step in range(6):
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0] - 10 + step * 4, "y": spot[1]})
            time.sleep(0.05)
        time.sleep(0.9)
        rich = app.js(HOVER)
        check(rich["lift"] not in ("none", "0px", "0px 0px") and rich["fan"] not in ("none", "0deg"), f"hovering should lift the top sheet and fan the stack on Heavy: {rich}")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": spot[0], "y": spot[1], "button": "left", "buttons": 1, "clickCount": 1})
        time.sleep(0.25)
        pressed = app.js(HOVER)
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 4, "y": 300, "buttons": 1})
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": 4, "y": 300, "button": "left", "clickCount": 1})
        check(pressed["scale"] not in ("none", "1"), f"pressing a stack should push it down: {pressed}")
        time.sleep(0.9)
        app.js("motionLevelSet('light'); 0")
        time.sleep(0.4)
        for step in range(6):
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0] - 10 + step * 4, "y": spot[1]})
            time.sleep(0.05)
        time.sleep(0.9)
        calm = app.js(HOVER)
        check(calm["fan"] in ("none", "0deg"), f"Light should lift without fanning the sheets: {calm}")
    finally:
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 4, "y": 300})
        app.js("motionLevelSet('heavy'); showStart(S.startState); 0")


META_DOTS = """((width) => {
  const meta = homeMeta(S.startState.recent[0], { subject: 'Lab report' }, 2470, 0);
  meta.style.width = width;
  document.querySelector('#homeHero .home-info').append(meta);
  const box = meta.getBoundingClientRect();
  const clips = getComputedStyle(meta).overflowX === 'hidden';
  const spans = [...meta.children];
  const out = spans.slice(1).map((span, k) => {
    const at = span.getBoundingClientRect();
    const dot = getComputedStyle(span, '::before');
    const left = at.left - parseFloat(dot.width);
    return { line: Math.abs(at.top - spans[k].getBoundingClientRect().top) < 2, shown: left >= box.left - 0.5 || !clips };
  });
  meta.remove();
  return out;
})"""


def test_meta_dots_sit_only_between_items_on_one_line(app):
    app.fresh()
    home(app)
    for width in ("auto", "9em", "6em"):
        dots = app.js(f"{META_DOTS}({json.dumps(width)})")
        check(dots and all(dot["line"] == dot["shown"] for dot in dots), f"a separator dot should show only between two items on the same line ({width}): {dots}")


def test_the_hero_quote_ends_at_the_caret_once(app):
    app.fresh()
    seen = app.js(
        """(() => {
      const one = homeQuote({ paras: ['The mill stood by the river. Water turned the wheel all year'] });
      const word = homeQuote({ paras: ['Mill'] });
      const long = homeQuote({ paras: ['Earlier text that ends here.', 'A short line.'] });
      return {
        one: [one.textContent, one.querySelector('mark').textContent, !!one.querySelector('mark + .home-caret')],
        word: [word.textContent, word.querySelector('mark').textContent],
        long: [long.textContent, long.querySelector('mark').textContent, long.querySelectorAll('mark').length],
      };
    })()"""
    )
    check(seen["one"][0] == "\u2026Water turned the wheel all year", f"the quote should be the short phrase before the caret, once: {seen}")
    check(seen["one"][1] == "Water turned the wheel all year" and seen["one"][2], f"the phrase should be marked with the caret after it: {seen}")
    check(seen["word"] == ["Mill", "Mill"], f"a one-word line should show once: {seen}")
    check(seen["long"] == ["A short line.", "A short line.", 1], f"only the last paragraph is quoted, never the one before it: {seen}")


THEMED = """(() => {
  const stack = document.querySelector('#homeHero .home-stack');
  const top = getComputedStyle(stack.querySelector(':scope > .home-sheet'));
  const leaf = stack.querySelector('.home-stack-sheet');
  return {
    shown: stack.getClientRects().length > 0 && document.querySelectorAll('#recent .home-stack').length > 0,
    leaf: leaf ? getComputedStyle(leaf).backgroundColor : '',
    outline: [top.outlineStyle, top.outlineColor],
    classic: document.getElementById('classicHome').getClientRects().length > 0,
  };
})()"""


STRAY = """(async (paras, width) => {
  const info = document.querySelector('#homeHero .home-info');
  let host = info.querySelector('.home-last');
  if (!host) {
    host = h('div', { class: 'home-last' });
    info.append(host);
  }
  const quote = homeQuote({ paras });
  host.style.maxWidth = `${width}px`;
  host.replaceChildren(quote);
  for (let i = 0; i < 3; i += 1) await new Promise((done) => requestAnimationFrame(done));
  const mark = quote.querySelector('mark');
  const rows = mark ? mark.getClientRects().length : 0;
  return { text: quote.textContent, mark: mark ? mark.textContent : '', rows };
})"""


def test_the_hero_quote_is_one_short_phrase(app):
    app.fresh()
    home(app)
    owns = ["The difference was not money but time. Volunteers who came every week knew which beds needed water first and which could wait a day.", "The difference was not money but time. Volunteers who came every week knew which beds needed water first."]
    befores = [
        "We planted the beds along the north wall and the long border by the gate this year.",
        "Spring came late, so the first sowing moved to May and the seed potatoes stayed in the shed until the frost had passed and the soil was warm enough this year.",
        "A long first season taught the group a great deal about the soil, the light and the water, and about how much one person can carry from the tap to the far beds before lunch. It was hard work for everyone involved this year.",
    ]
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1700, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
        time.sleep(0.8)
        for width in (580, 420):
            for own in owns:
                for before in befores:
                    seen = app.js(f"{STRAY}({json.dumps([before, own])}, {width})")
                    phrase = seen["mark"]
                    check(phrase and own.rstrip().endswith(phrase) and len(phrase.split()) <= 10, f"the quote should be a short phrase that ends the last paragraph ({width}px): {seen}")
                    check(seen["rows"] <= 2, f"the quote should fit one short line, two at most when narrow ({width}px): {seen}")
    finally:
        window_size(app, 1280, 760)
        app.js("showStart(S.startState); 0")


def test_hero_meta_skips_a_subject_that_repeats_the_title(app):
    app.fresh()
    home(app)
    seen = app.js(
        """(() => {
      const path = S.startState.recent[0];
      const text = (meta) => (meta ? [...meta.children].map((span) => span.textContent) : []);
      return {
        same: text(homeMeta(path, { subject: 'Mathematics  Extended Essay' }, 1200, 0, ' mathematics extended essay ')),
        other: text(homeMeta(path, { subject: 'Lab report' }, 1200, 0, 'Enzyme activity')),
      };
    })()"""
    )
    check(not any("Extended" in part for part in seen["same"]), f"a subject that repeats the title should be left out: {seen}")
    check(seen["other"] and seen["other"][0] == "Lab report", f"a different subject should still show: {seen}")


def test_stacks_take_each_theme_and_stay_readable(app):
    from test_classic import CONTRAST

    app.fresh()
    home(app)
    more = ["C:/x/Theme one.txt", "C:/x/Theme two.txt"]
    seen = {}
    try:
        app.js(f"(() => {{ const all = JSON.parse(localStorage.getItem('studio.peek') || '{{}}'); all[{json.dumps(more[0])}] = {{ pages: 5 }}; all[{json.dumps(more[1])}] = {{ pages: 2 }}; localStorage.setItem('studio.peek', JSON.stringify(all)); showStart({{ ...S.startState, recent: [S.startState.recent[0], ...{json.dumps(more)}] }}); }})(); 0")
        time.sleep(1.6)
        for theme in [item for item in app.js("THEMES.map((item) => item.id)") if item != "classic"]:
            app.js(f"UI.theme = {json.dumps(theme)}; applyAppearance(); 0")
            time.sleep(0.6)
            look = app.js(THEMED)
            weak = app.js(CONTRAST)
            check(look["shown"] and not look["classic"], f"{theme} should draw Home as stacks: {look}")
            check(not weak, f"Home text should meet WCAG AA in {theme}: {weak}")
            seen[theme] = look
        check(seen["periwinkle"]["leaf"] == "rgb(251, 250, 246)", f"the default desk keeps its own paper edges: {seen['periwinkle']}")
        check(len({look["leaf"] for look in seen.values()}) >= len(seen) - 2, f"each theme should colour its own paper edges: {seen}")
        for theme in ("dark", "ink"):
            parts = [float(part) for part in re.findall(r"[\d.]+", seen[theme]["leaf"])[:3]]
            shade = [part * 255 if "srgb" in seen[theme]["leaf"] else part for part in parts]
            check(max(shade) < 236, f"{theme} should shade its paper edges against the dark desk: {seen[theme]}")
        check(seen["contrast"]["outline"] == ["solid", "rgb(0, 0, 0)"], f"High contrast should outline every page in black: {seen['contrast']}")
    finally:
        app.js("UI.theme = 'periwinkle'; applyAppearance(); showStart(S.startState); 0")


FRAMES = """(() => {
  window.__frames = [];
  const tick = () => {
    const start = document.getElementById('start');
    const page = document.querySelector('.feel-page');
    const sheet = document.querySelector(%s);
    const face = sheet && (sheet.matches('img') ? sheet : sheet.querySelector('img'));
    window.__frames.push({ page: page ? page.style.backgroundImage : null, turn: page ? getComputedStyle(page).transform.startsWith('matrix3d') : false, width: page ? Math.round(page.getBoundingClientRect().width) : 0, landing: start.classList.contains('home-landing'), sheet: sheet ? Number(getComputedStyle(sheet).opacity) : null, src: face ? face.src : '', home: Number(getComputedStyle(document.getElementById('classicHome') || start).opacity) });
    if (window.__frames.length < 240) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  return 0;
})()"""


def landed_once(frames, label):
    flying = [frame for frame in frames if frame["landing"]]
    check(flying, f"the page should fly back {label}: {frames[:4]}")
    check(all(frame["sheet"] == 0 for frame in flying), f"the page it lands on must stay hidden while the page flies {label}: {[frame['sheet'] for frame in flying]}")
    pictures = {frame["page"] for frame in frames if frame["page"]}
    check(len(pictures) == 1, f"the flying page must keep its own picture from take-off to landing {label}: {pictures}")
    end = max(index for index, frame in enumerate(frames) if frame["landing"])
    last = [frame for frame in frames[end + 1 :] if frame["page"] is not None]
    same = bool(last) and bool(last[0]["src"]) and last[0]["src"] in last[0]["page"]
    check(last and (same or all(frame["turn"] for frame in last)), f"after landing, the page you were on should turn away to show the first page underneath {label}: {last[:3]}")


def test_going_home_never_shows_two_pages_at_once(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(1.2)
    home_open(app)
    app.js("openPath(S.startState.recent[0]); 0")
    app.wait("!document.documentElement.classList.contains('home') && S.pages.length && S.pages.every((page) => page.url) && !S.dirty && FLOW.marks && FLOW.marks.children.length && !FLOW.placing", 30, "the document to open")
    time.sleep(1.2)
    app.js(FRAMES % json.dumps("#homeHero .home-stack > .home-sheet"))
    app.js("goHome(); 0")
    time.sleep(2.2)
    landed_once(app.js("window.__frames"), "onto the stack")
    app.js(
        """(() => {
      window.__source = document.querySelector('#homeHero .home-stack > .home-sheet');
      window.__opening = [];
      const tick = () => {
        const scroll = document.getElementById('scroll');
        if (scroll.classList.contains('feel-flying')) window.__opening.push([...window.__source.children].every((child) => getComputedStyle(child).visibility === 'hidden') || Number(getComputedStyle(window.__source).opacity) === 0);
        if (window.__opening.length < 120 && !window.__stop) requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
      setTimeout(() => (window.__stop = true), 5000);
      return 0;
    })()"""
    )
    press(app, "#homeHero .home-go")
    app.wait("!document.documentElement.classList.contains('home') && !document.getElementById('start').classList.contains('feel-keep')", 15, "the document to open again")
    opening = app.js("window.__opening")
    check(opening and all(opening), f"the stack's page should hand over to the growing page without showing both texts: {opening}")


def test_the_sample_is_not_kept_unless_asked(app):
    app.fresh()
    home(app)
    kept = app.essays / "The Carbon Cycle"
    check(not kept.exists(), "the test needs a library without the sample")
    app.js("openSample(); 0")
    app.wait("S.sample === true && !document.documentElement.classList.contains('home')", 15, "the sample to open")
    time.sleep(1.2)
    where = Path(app.js("S.path"))
    check(app.essays.resolve() not in where.resolve().parents and not kept.exists(), f"looking at the sample must not put it in the documents folder: {where}")
    tag = app.js("(() => { const t = document.getElementById('fileTag'); return [t.hidden, t.textContent]; })()")
    check(tag == [False, "Sample"], f"the sample should say what it is: {tag}")
    check("Keep a copy" in app.js("[...document.querySelectorAll('#toast .toast-act')].map((b) => b.textContent).join('|')"), "the sample should offer to keep a copy")
    home_open(app)
    recent = app.js("(S.startState.recent || []).join('|')")
    check("Carbon Cycle" not in recent, f"the sample must not join the recent documents: {recent}")
    app.js("openSample(); 0")
    app.wait("S.sample === true && !document.documentElement.classList.contains('home')", 15, "the sample to open again")
    app.js("keepSample(); 0")
    app.wait("S.sample === false && S.name", 15, "the kept copy to open")
    time.sleep(0.6)
    where = Path(app.js("S.path"))
    check(app.essays.resolve() in where.resolve().parents and where.is_file(), f"Keep a copy should save the sample with the documents: {where}")
    check(app.js("document.getElementById('fileTag').textContent") != "Sample", "a kept copy is an ordinary document")
    home_open(app)
    check("Carbon Cycle" in app.js("(S.startState.recent || []).join('|')"), "a kept copy should be among the recent documents")


def test_show_all_lists_a_document_made_after_it_was_loaded(app):
    app.fresh()
    home(app)
    app.js("S.library = null; homeLibrary(); 0")
    app.wait("Array.isArray(S.library) && S.library.length > 0", 10, "the library list")
    app.js("createFrom({ id: '', name: 'Blank' }); 0")
    app.wait("!document.documentElement.classList.contains('home') && S.path && !GALLERY.busy", 15, "the new document")
    made = app.js("S.path")
    home_open(app)
    home(app)
    app.js("document.getElementById('homeAll').click(); 0")
    app.wait("document.getElementById('start').classList.contains('home-all')", 10, "the full list")
    time.sleep(0.6)
    shown = app.js("[...document.querySelectorAll('#recent [data-path]')].map((el) => el.dataset.path)")
    check(made in shown, f"Show all must list a document made after the list was first loaded: {made} not in {shown}")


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


def test_failed_requests_show_plain_words(app):
    app.fresh()
    home(app)
    stub(app, {"/api/sample": "reject"})
    app.js("document.getElementById('toast').textContent = ''; openSample(); 0")
    app.wait("document.getElementById('toast').textContent.trim()", 5, "the sample failure toast")
    said = app.js("document.getElementById('toast').textContent")
    check(said == "Could not open the sample", f"a failed sample should say so in plain words: {said!r}")
    app.js(UNSTUB)
    for raw in ["TypeError: Failed to fetch", "Failed to fetch", "Error: offline", "SyntaxError: Unexpected token '<'", "KeyError: 'path'", "[Errno 13] Permission denied", "Cannot read properties of undefined (reading 'x')", "'path'", "'NoneType' object has no attribute 'x'", "JSONDecodeError: Expecting value: line 1 column 1 (char 0)", "PermissionError: [WinError 32] The process cannot access the file"]:
        app.js(f"toast({json.dumps(raw)}, true); 0")
        said = app.js("document.getElementById('toast').textContent")
        check(said == "Something went wrong. Try again.", f"a toast must never show raw error text: {raw!r} became {said!r}")
    app.js("toast('Could not open the document', true); 0")
    check(app.js("document.getElementById('toast').textContent") == "Could not open the document", "plain messages should pass through")
    app.js("aiOpen(null, 'paste'); 0")
    app.wait("aiShown() && !!AIHUB.node.querySelector('.ai-state')", 5, "the paste pane")
    app.js("aiShow({ error: \"KeyError: 'text'\" }); 0")
    chip = app.js("AIHUB.node.querySelector('.ai-state').textContent.trim()")
    app.js("aiShow(null); aiClose(); 0")
    check(chip == "Something went wrong. Try again.", f"the reply check must not show raw error text: {chip!r}")
    leaks = [path.name for path in STUDIO.glob("*.js") if "error: String(error)" in path.read_text(encoding="utf-8")]
    check(not leaks, f"a failed request should carry a plain message, not String(error): {leaks}")


def look_show_all(app, recent, library):
    stub(app, {"/api/library": {"items": [{"path": path, "name": Path(path).stem, "folder": "x"} for path in library]}})
    app.js(f"HOME.paths = null; HOME.counting = false; showStart({{ ...S.startState, recent: {json.dumps(recent)} }}); 0")
    app.wait("(window.__calls || []).includes('/api/library') && !HOME.counting", 5, "the document count")
    time.sleep(0.3)
    return app.js("(() => { const a = document.getElementById('homeAll'); return { link: a.getClientRects().length > 0, text: a.textContent.trim(), box: !document.getElementById('recentBox').hidden }; })()")


def test_show_all_appears_only_when_home_hides_a_document(app):
    app.fresh()
    home(app)
    one = app.js("S.startState.recent[0]")
    other = str(Path(one).with_name("Another one.txt"))
    seen = look_show_all(app, [one], [one])
    check(not seen["link"] and not seen["box"], f"one document is already the hero, so there is nothing more to show: {seen}")
    seen = look_show_all(app, [one, other], [one])
    check(not seen["link"] and seen["box"], f"Show all must not lead to a list that only repeats Home: {seen}")
    seen = look_show_all(app, [one], [one, other])
    check(seen["link"] and seen["box"] and seen["text"] == "Show all 2", f"a document Home does not show should be reachable: {seen}")
    title = app.js("document.querySelector('#recentBox .recent-title').textContent")
    check(title == "Documents", f"a row without recent documents should not be titled Recent: {title}")
    seen = look_show_all(app, [], [one, other])
    check(not seen["link"] and not seen["box"], f"a first run must not show a documents row: {seen}")
    seen = app.js("showStart({ ...S.startState, recent: [] }); ({ cached: (HOME.paths || []).length, link: document.getElementById('homeAll').getClientRects().length > 0, box: !document.getElementById('recentBox').hidden })")
    check(seen["cached"] == 2 and not seen["link"] and not seen["box"], f"known documents must not bring a documents row to a first run: {seen}")
    app.js(UNSTUB)
    app.js("HOME.paths = null; showStart(S.startState); 0")


def test_toasts_keep_names_and_server_sentences(app):
    app.fresh()
    home(app)
    draft = app.folder / "Null draft.txt"
    notes = app.folder / "Notes.txt"
    renamed = app.folder / "Testing of null hypothesis.txt"
    try:
        draft.write_text("# Draft\n\nA line.\n", encoding="utf-8")
        notes.write_text("# Notes\n\nA line.\n", encoding="utf-8")
        app.js(f"window.__home = false; fetch('/api/state').then((reply) => reply.json()).then((state) => {{ const first = [{json.dumps(str(draft))}, {json.dumps(str(notes))}].map(homePathKey); const of = (item) => homePathKey(item.path || item); showStart({{ ...state, recent: [...state.recent].sort((a, b) => first.includes(of(b)) - first.includes(of(a))) }}); window.__home = true; }}); 0")
        app.wait("window.__home === true && !!document.querySelector('#recent [data-path]')", 5, "Home with the new documents")
        time.sleep(0.6)
        found = app.js(f"(() => {{ const want = homePathKey({json.dumps(str(draft))}); const card = [...document.querySelectorAll('#recent [data-path]')].find((el) => homePathKey(el.dataset.path) === want); if (!card) return false; document.getElementById('toast').textContent = ''; renameEssayCard(card, card.dataset.path, 'Null draft', S.startState); const input = card.parentElement.querySelector('.sheet-rename'); input.value = 'Testing of null hypothesis'; input.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', bubbles: true }})); return true; }})()")
        check(found, "the new document should have a card on Home")
        app.wait("document.getElementById('toast').textContent.trim()", 5, "the rename toast")
        said = app.js("document.getElementById('toast').textContent")
        check(renamed.exists(), "the card rename should reach the server")
        check(said == "Renamed to Testing of null hypothesis", f"a success toast must keep the name the user chose: {said!r}")
        for text, bad in [("Made Testing of null hypothesis copy", "ok"), ("Saved Love is not defined.pdf", False), ("Could not open Testing of null hypothesis", True), ("Love is not defined: a novel could not be opened", True)]:
            app.js(f"toast({json.dumps(text)}, {json.dumps(bad)}); 0")
            said = app.js("document.getElementById('toast').textContent")
            check(said == text, f"a toast that only names a document must stay as it is: {text!r} became {said!r}")
        reply = app.js(f"api('/api/rename_file', {{ path: {json.dumps(str(notes))}, name: 'Testing of null hypothesis' }}).then((answer) => answer.error)")
        check(reply == "There is already a document called Testing of null hypothesis", f"the server should refuse a taken name with a plain sentence and no error type: {reply!r}")
        for sent in (reply, f"ValueError: {reply}"):
            app.js(f"toast({json.dumps(sent)}, true); 0")
            said = app.js("document.getElementById('toast').textContent")
            check(said == "There is already a document called Testing of null hypothesis", f"a server sentence should reach the toast without an error type: {sent!r} became {said!r}")
    finally:
        for path in (draft, notes, renamed):
            path.unlink(missing_ok=True)
        app.js(UNSTUB)


def test_show_all_draws_without_waiting_for_the_library(app):
    app.fresh()
    home(app)
    one = app.js("S.startState.recent[0]")
    many = [one] + [str(Path(one).with_name(f"Doc {index}.txt")) for index in range(6)]
    look = "(() => { const a = document.getElementById('homeAll'); return { link: a.getClientRects().length > 0, text: a.textContent.trim(), box: !document.getElementById('recentBox').hidden }; })()"
    try:
        for rule in ("never", "reject"):
            stub(app, {"/api/library": rule})
            seen = app.js(f"HOME.paths = null; HOME.counting = false; showStart({{ ...S.startState, recent: {json.dumps(many)} }}); {look}")
            check(seen["link"] and seen["text"] == "Show all 7", f"Recent already shows there is more, so Show all should not wait for the library ({rule}): {seen}")
            time.sleep(0.4)
            seen = app.js(look)
            check(seen["link"] and seen["text"] == "Show all 7", f"Show all should stay when the library does not answer ({rule}): {seen}")
        stub(app, {"/api/library": "never"})
        seen = app.js(f"HOME.paths = {json.dumps([one, many[1]])}; HOME.counting = false; showStart({{ ...S.startState, recent: {json.dumps([one])} }}); {look}")
        check(seen["link"] and seen["box"] and seen["text"] == "Show all 2", f"a known library should draw the row with Home, not after it: {seen}")
    finally:
        app.js(UNSTUB)
        app.js("HOME.paths = null; HOME.counting = false; showStart(S.startState); 0")


def test_write_with_ai_fits_a_short_window(app):
    app.fresh()
    home(app)
    one = app.js("S.startState.recent[0]")
    try:
        for height in (680, 760):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": height, "deviceScaleFactor": 1, "mobile": False})
            look_show_all(app, [one], [one])
            time.sleep(0.6)
            spot = app.js("(() => { const r = document.getElementById('aiStart').getBoundingClientRect(); return [r.bottom, innerHeight]; })()")
            check(spot[0] <= spot[1], f"Write with AI should be on screen without scrolling at {height}px: {spot}")
            look_show_all(app, [one, str(Path(one).with_name("Another one.txt"))], [one])
            time.sleep(0.6)
            scale = app.js("getComputedStyle(document.querySelector('#homeHero .home-desk')).scale")
            check(scale == "none", f"with Recent cards the short window cannot reach Write with AI, so the desk should keep its size at {height}px: {scale}")
    finally:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
        app.js(UNSTUB)
        app.js("HOME.paths = null; showStart(S.startState); 0")


def window_size(app, width, height):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.9)


CARDS = """(() => {
  const list = document.getElementById('recent');
  const cols = getComputedStyle(list).gridTemplateColumns.split(' ').map(parseFloat);
  const zoom = list.getBoundingClientRect().width / list.offsetWidth || 1;
  const cards = [...list.children].filter((item) => item.getClientRects().length).map((item) => item.offsetWidth);
  return { cols: cols.length, col: cols[0], cards, zoom, hero: getComputedStyle(document.querySelector('.home-hero')).flexDirection };
})()"""


def test_home_keeps_its_shape_in_mid_windows(app):
    app.fresh()
    home(app)
    more = [f"C:/x/Document number {index}.txt" for index in range(6)]
    try:
        app.js(f"showStart({{ ...S.startState, recent: [...(S.startState.recent || []), ...{json.dumps(more)}] }}); 0")
        for width, height in ((820, 760), (700, 760)):
            window_size(app, width, height)
            seen = app.js(CARDS)
            check(seen["hero"] == "row", f"the hero should stay side by side at {width}px: {seen}")
            check(seen["cols"] >= 3 and max(seen["cards"]) * seen["zoom"] < 240, f"recent cards should stay card sized at {width}px: {seen}")
        for width, height in ((820, 760), (400, 820)):
            window_size(app, width, height)
            seen = app.js(CARDS)
            check(all(abs(card - seen["col"]) < 2 for card in seen["cards"]), f"recent cards should fill their columns at {width}px: {seen}")
        window_size(app, 420, 820)
        check(app.js(CARDS)["hero"] == "column", "a truly narrow window should stack the hero")
    finally:
        window_size(app, 1280, 760)
        app.js("showStart(S.startState); 0")


SPLITS = """(() => {
  const cards = [...document.getElementById('recent').children].filter((item) => item.getClientRects().length);
  const splits = [];
  cards.forEach((card) => {
    const title = card.querySelector('.sheet-title');
    if (!title) return;
    const box = title.getBoundingClientRect();
    const walker = document.createTreeWalker(title, NodeFilter.SHOW_TEXT);
    const chars = [];
    for (let node = walker.nextNode(); node; node = walker.nextNode()) for (let at = 0; at < node.length; at += 1) chars.push([node, at]);
    let last = null;
    chars.forEach(([node, at], index) => {
      const range = document.createRange();
      range.setStart(node, at);
      range.setEnd(node, at + 1);
      const r = range.getClientRects()[0];
      if (!r || r.top >= box.bottom - 2) return;
      if (last !== null && r.top > last + 4) {
        const [before, spot] = chars[index - 1];
        if (!' -'.includes(before.data[spot]) && node.data[at] !== ' ') splits.push(title.textContent);
      }
      last = r.top;
    });
  });
  return { shown: cards.length, cols: getComputedStyle(document.getElementById('recent')).gridTemplateColumns.split(' ').length, splits };
})()"""


def test_recent_titles_keep_their_words_whole(app):
    app.fresh()
    home(app)
    names = ["Photosynthesis in shade plants", "Understanding economics", "Document number three", "Marketing plan", "Reading notes"]
    try:
        app.js(f"showStart({{ ...S.startState, recent: [...(S.startState.recent || []).slice(0, 1), ...{json.dumps([f'C:/x/{name}.txt' for name in names])}] }}); 0")
        for width in (600, 700, 760, 820, 900, 960):
            window_size(app, width, 760)
            seen = app.js(SPLITS)
            check(not seen["splits"], f"recent titles should break between words at {width}px: {seen}")
            check(seen["shown"] >= 3 and (seen["cols"] != 2 or seen["shown"] == 4), f"recent cards should fill whole rows at {width}px: {seen}")
    finally:
        window_size(app, 1280, 760)
        app.js("showStart(S.startState); 0")


CARD_PICTURE = """((path) => {
  const card = [...document.querySelectorAll('#start [data-path]')].find((node) => node.dataset.path === path);
  const img = card && card.querySelector('img');
  return img ? { src: img.getAttribute('src'), done: img.complete, width: img.naturalWidth } : null;
})"""


def test_old_png_thumbnails_still_show(app):
    app.fresh()
    other = app.folder / "Older Notes.txt"
    other.write_text("title: Older Notes\ncover: no\ncontents: no\n---\n\n# Harbour\n\nThe harbour keeper wrote in the logbook every night.\n", encoding="utf-8")
    thumbs = app.data / "thumbs"
    thumbs.mkdir(exist_ok=True)
    old = thumbs / f"{hashlib.sha1(str(other.resolve()).lower().encode('utf-8')).hexdigest()[:16]}.png"
    Image.new("RGB", (369, 522), (52, 96, 70)).save(old)
    try:
        home_open(app)
        app.js("(() => { const all = document.getElementById('homeAll'); if (all && all.getClientRects().length) all.click(); return 0; })()")
        time.sleep(1.2)
        found = f"{CARD_PICTURE}({json.dumps(str(other))})"
        app.js(f"(() => {{ const card = [...document.querySelectorAll('#start [data-path]')].find((node) => node.dataset.path === {json.dumps(str(other))}); if (card) card.scrollIntoView({{ block: 'center' }}); }})()")
        app.wait(f"(() => {{ const seen = {found}; return !!seen && seen.done && seen.width > 0; }})()", 10, "the old PNG thumbnail on Home")
        seen = app.js(found)
        check(".png" in seen["src"] and seen["width"] == 369, f"a thumbnail saved before the update should still show on Home: {seen}")
        app.js(f"openPath({json.dumps(str(other))})")
        app.wait(f"S.path === {json.dumps(str(other))} && S.pages.length > 0", 30, "the older document to open")
        end = time.time() + 15
        while time.time() < end and not old.with_suffix(".webp").is_file():
            time.sleep(0.2)
        check(old.with_suffix(".webp").is_file() and not old.is_file(), "opening the document should redraw its thumbnail as WebP")
        with Image.open(old.with_suffix(".webp")) as picture:
            check(picture.width >= 800, f"the redrawn thumbnail should be sharp on a 2x screen: {picture.size}")
        home_open(app)
        app.js("(() => { const all = document.getElementById('homeAll'); if (all && all.getClientRects().length) all.click(); return 0; })()")
        time.sleep(1.2)
        app.js(f"(() => {{ const card = [...document.querySelectorAll('#start [data-path]')].find((node) => node.dataset.path === {json.dumps(str(other))}); if (card) card.scrollIntoView({{ block: 'center' }}); }})()")
        app.wait(f"(() => {{ const seen = {found}; return !!seen && seen.src.includes('.webp') && seen.done && seen.width > 0; }})()", 10, "the redrawn WebP thumbnail on Home")
        kept = app.js(f"fetch('/thumb/{old.name}').then((reply) => [reply.status, reply.headers.get('Content-Type')])")
        check(kept == [200, "image/webp"], f"an address saved before the update should still show a picture: {kept}")
    finally:
        other.unlink(missing_ok=True)


LATE_PAGE = """(async () => {
  const path = document.getElementById('homeHero').dataset.path;
  const info = essayInfo(S.startState || {}, path);
  delete info.thumb;
  showStart(S.startState);
  for (let k = 0; k < 4; k += 1) await new Promise((done) => requestAnimationFrame(done));
  const all = flowWhereAll();
  const paper = all[path].paper;
  all[path] = { ...all[path], paper: { ...paper, url: `${paper.url.split('?')[0]}?t=${Date.now()}` } };
  localStorage.setItem('studio.where', JSON.stringify(all));
  homeRefresh(path);
  const frames = [];
  for (let k = 0; k < 40; k += 1) {
    await new Promise((done) => requestAnimationFrame(done));
    const img = document.querySelector('#homeHero .home-sheet.front img');
    frames.push(img && img.complete && img.naturalWidth > 0 ? Number(getComputedStyle(img).opacity) : 0);
  }
  return { frames, now: document.querySelector('#homeHero .home-sheet.front img').getAttribute('src'), wanted: all[path].paper.url };
})()"""


def test_a_late_page_picture_swaps_in_without_a_blank(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(1.0)
    home_open(app)
    app.wait("(() => { const h = document.getElementById('homeHero'); const w = flowWhereAll()[h.dataset.path]; const i = h.querySelector('.home-sheet.front img'); return !!w && !!w.paper && !!i && i.complete && i.naturalWidth > 0; })()", 10, "the page where you stopped")
    seen = app.js(LATE_PAGE)
    check(seen["now"] == seen["wanted"], f"the late page should replace the earlier one: {seen['now']} vs {seen['wanted']}")
    check(min(seen["frames"]) > 0.99, f"a page that arrives late should replace the shown one without a blank or a fade from nothing: {seen['frames']}")


def test_first_launch_fits_a_short_window(app):
    app.fresh()
    home(app)
    try:
        window_size(app, 1264, 681)
        app.js("showStart({ ...S.startState, recent: [] }); 0")
        time.sleep(1.2)
        seen = app.js("(() => ({ first: document.getElementById('start').classList.contains('home-first'), bottom: Math.max(...[...document.querySelectorAll('#startTiles .home-tile')].map((tile) => tile.getBoundingClientRect().bottom)), h: innerHeight }))()")
        check(seen["first"] and seen["bottom"] <= seen["h"], f"the New row should fit a short first-launch window: {seen}")
        size = app.js("(() => { const root = document.documentElement; root.classList.add('phone'); const px = getComputedStyle(document.querySelector('.home-hello')).fontSize; root.classList.remove('phone'); return px; })()")
        check(size == "38px", f"a phone keeps its own greeting size on first run: {size}")
    finally:
        window_size(app, 1280, 760)
        app.js("showStart(S.startState); 0")


def test_the_greeting_has_room_in_a_small_window(app):
    app.fresh()
    app.caret_to_paragraph("")
    app.browser.type(" Steam changed how people worked and lived.")
    app.wait("/worked and lived/.test(S.source)", 8, "the typed words")
    time.sleep(1.5)
    home(app)
    app.wait("!!document.querySelector('.home-last')", 8, "the last line on Home")
    try:
        for width, height in ((1280, 680), (1100, 700), (1000, 620), (1707, 1000)):
            window_size(app, width, height)
            time.sleep(0.5)
            room = app.js("(() => { const hello = document.querySelector('.home-hello').getBoundingClientRect(); const kick = [...document.querySelectorAll('.home-kick')].find((node) => node.getClientRects().length); return kick ? kick.getBoundingClientRect().top - hello.bottom : 99; })()")
            check(room >= 10, f"the label under the greeting is too close at {width} by {height}: {room}")
    finally:
        window_size(app, 1280, 760)


UNTITLED = "title: Untitled document\n---\n\n# Introduction\n\nFirst line under the heading.\n"


def plain_docs(app, names):
    made = []
    for name in names:
        path = app.essays / f"{name}.txt"
        path.write_text(UNTITLED, encoding="utf-8")
        made.append(path)
    chain = "Promise.resolve()" + "".join(f".then(() => api('/api/open', {{ path: {json.dumps(str(path))} }}))" for path in made) + ".then(() => goHome())"
    app.js(chain)
    app.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 10, "home")
    time.sleep(1.4)
    return made


def drop(path):
    for _ in range(20):
        try:
            path.unlink(missing_ok=True)
            return
        except OSError:
            time.sleep(0.25)


def card(path):
    return f"[...document.querySelectorAll('#recent button.sheet[data-path]')].find((item) => item.dataset.path === {json.dumps(str(path))})"


def test_renaming_on_home_takes_spaces_and_opens_nothing(app):
    app.fresh()
    canal, mill = plain_docs(app, ["Canal notes", "Mill notes"])
    texts = {path: path.read_text(encoding="utf-8") for path in (canal, mill, app.essay)}
    target = canal
    try:
        for (width, height, scale), name in zip(SIZES, ("Coal and canals", "Steam and rail")):
            window(app, width, height, scale)
            app.js("S.showAll = false; S.recentQuery = ''; showStart(S.startState); 0")
            time.sleep(1.2)
            click(app, card(target), "right")
            app.wait(f"!!{menu_item('Rename')}", 5, "the card menu")
            click(app, menu_item("Rename"))
            app.wait("document.activeElement && document.activeElement.classList.contains('sheet-rename')", 5, "the rename box")
            inside = app.js("!!document.activeElement.closest('button')")
            check(not inside, "the rename box must not sit inside the card button")
            key(app, "a", CTRL)
            write(app, name, 0.12)
            key(app, "Enter")
            renamed = app.essays / f"{name}.txt"
            app.wait(f"!document.querySelector('.sheet-rename')", 8, "the rename to finish")
            time.sleep(1.0)
            seen = app.js("({ home: document.documentElement.classList.contains('home'), open: S.name || '' })")
            check(seen["home"], f"renaming must not open the document: {seen} at {width}x{height}")
            check(renamed.is_file() and not target.exists(), f"the file should take the whole name '{name}': {sorted(item.name for item in app.essays.glob('*.txt'))}")
            check(renamed.read_text(encoding="utf-8") == texts[canal], "the renamed document must not change")
            for path in (mill, app.essay):
                check(path.read_text(encoding="utf-8") == texts[path], f"{path.name} must not change while renaming")
            target = renamed
    finally:
        normal_window(app)
        for path in app.essays.glob("*.txt"):
            if path.stem in ("Canal notes", "Mill notes", "Coal and canals", "Steam and rail", "Coal", "Steam"):
                drop(path)


def test_home_card_menu_and_delete_key_delete_with_undo(app):
    app.fresh()
    canal, mill = plain_docs(app, ["Canal notes", "Mill notes"])
    try:
        click(app, card(canal), "right")
        app.wait(f"!!{menu_item('Delete')}", 5, "Delete in the card menu")
        click(app, menu_item("Delete"))
        app.wait(f"!{card(canal)}", 8, "the card to go")
        check(not canal.exists(), "Delete in the Home card menu should delete the document")
        app.wait("[...document.querySelectorAll('#toast button')].some((b) => b.textContent.trim() === 'Undo')", 5, "Undo in the toast")
        click(app, "[...document.querySelectorAll('#toast button')].find((b) => b.textContent.trim() === 'Undo')")
        end = time.time() + 8
        while time.time() < end and not canal.is_file():
            time.sleep(0.2)
        check(canal.is_file(), "Undo should bring the document back")
        time.sleep(1.0)
        target = next((path for path in (canal, mill, app.essay) if app.js(f"!!{card(path)}")), None)
        check(target is not None and target != app.essay, f"a test card should be on Home: {app.js('[...document.querySelectorAll(\'#recent [data-path]\')].map((n) => n.dataset.path)')}")
        app.js(f"{card(target)}.focus(); 0")
        key(app, "Delete")
        app.wait(f"!{card(target)}", 8, "the Delete key to delete the focused card")
        check(not target.exists(), "the Delete key on a Home card should delete it")
    finally:
        for path in (canal, mill):
            drop(path)


def test_a_one_word_quote_shows_once(app):
    app.fresh()
    seen = app.js("[homeQuote({ line: 'Mill', cut: true }).textContent, homeQuote({ line: 'Mill', cut: false }).textContent, homeQuote({ line: 'Mill owners built beside rivers', cut: false }).textContent]")
    check(seen[0] == "\u2026Mill" and seen[1] == "Mill", f"a one-word quote should show once: {seen}")
    check(seen[2] == "Mill owners built beside rivers", f"a longer quote should stay whole: {seen}")


def test_home_names_documents_by_their_file_when_the_title_is_a_placeholder(app):
    app.fresh()
    canal, mill = plain_docs(app, ["Canal notes", "Mill notes"])
    try:
        title = app.js(f"(({card(canal)}) || {{ querySelector: () => ({{ textContent: 'no card' }}) }}).querySelector('.sheet-title').textContent")
        hero = app.js("document.querySelector('#homeHero .home-title').textContent")
        check(hero == "Mill notes", f"the hero should be called by its file name, not 'Untitled document': {hero}")
        check(title == "Canal notes", f"cards should be told apart by file name: {title}")
    finally:
        for path in (canal, mill):
            drop(path)


def test_the_hero_knows_a_document_not_opened_here_yet(app):
    app.fresh()
    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home')", 10, "home")
    app.js("localStorage.removeItem('studio.peek'); localStorage.removeItem('studio.where'); S.startState.details = Object.fromEntries(Object.entries(S.startState.details || {}).map(([k, v]) => [k, { ...v, thumb: '' }])); HOME.peeks = {}; showStart(S.startState); 0")
    time.sleep(0.3)
    early = app.js("(document.querySelector('#homeHero .home-prog p') || {}).textContent || ''")
    check(not early.startswith("0 of"), f"the hero must not claim 0 words before it knows: {early}")
    app.wait("/^[1-9][\\d,]* of /.test((document.querySelector('#homeHero .home-prog p') || {}).textContent || '')", 20, "the real word count")
    app.wait("!document.querySelector('#homeHero .home-sheet.front.blank') && !!document.querySelector('#homeHero .home-sheet.front p')", 10, "a page with the document's words")
    app.js("showStart(S.startState); 0")
    time.sleep(0.4)
    seen = app.js("({ blank: !!document.querySelector('#homeHero .home-sheet.front.blank'), words: (document.querySelector('#homeHero .home-prog p') || {}).textContent || '' })")
    check(not seen["blank"] and not seen["words"].startswith("0 of"), f"Home drawn again should keep what it learned: {seen}")


def test_enter_after_the_logo_continues_writing(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    click(app, "document.getElementById('homeBtn')")
    app.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 10, "home")
    time.sleep(1.4)
    key(app, "Enter")
    app.wait("!document.documentElement.classList.contains('home') && typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor.state.doc.textContent.includes('Newcomen')", 10, "Enter on Home to continue writing")


def library_items(folder, rows):
    return [{"path": f"{folder}/{stem}.txt", "name": title, "file": stem, "folder": "x", "modified": time.time() - 60 * index, "thumb": "", "title": title} for index, (stem, title) in enumerate(rows)]


def show_all_of(app, items):
    stub(app, {"/api/library": {"items": items}})
    app.js("S.library = null; S.recentQuery = ''; S.recentPick = null; document.getElementById('recentSearch').value = ''; homeLibrary().then(() => { S.showAll = true; showStart(S.startState); }); 0")
    app.wait("document.getElementById('start').classList.contains('home-all') && document.querySelectorAll('#recent button.sheet').length", 10, "All documents")
    time.sleep(0.9)


def leave_all(app):
    app.js(UNSTUB)
    app.js("localStorage.setItem('studio.recentSort', 'opened'); localStorage.setItem('studio.recentView', 'grid'); S.library = null; S.showAll = false; S.recentQuery = ''; S.recentPick = null; document.getElementById('recentSearch').value = ''; showStart(S.startState); 0")
    time.sleep(0.4)


ALL_CARDS = """(() => [...document.querySelectorAll('#recent button.sheet')].filter((card) => card.getClientRects().length).map((card) => {
  const stack = card.querySelector('.home-stack');
  const title = card.querySelector('.sheet-title');
  const top = stack && stack.querySelector(':scope > .home-sheet');
  return {
    path: card.dataset.path,
    stacked: card.classList.contains('stacked') && !!stack,
    edges: stack ? Number(stack.dataset.edges) : -1,
    sheets: stack ? stack.querySelectorAll('.home-stack-sheet').length : -1,
    ribbon: !!(stack && stack.querySelector('.home-ribbon')),
    ruled: !!card.querySelector('.sheet-lines') || getComputedStyle(card, '::after').display !== 'none',
    fill: getComputedStyle(card).backgroundColor,
    where: card.querySelector('.sheet-where').textContent,
    file: (card.querySelector('.sheet-file') || {}).textContent || '',
    face: getComputedStyle(title).fontFamily,
    width: stack ? stack.getBoundingClientRect().width : 0,
    blank: !!(top && top.classList.contains('blank')),
    text: !!(top && top.querySelector('p')),
  };
}))()"""


def test_all_documents_draws_the_home_stacks(app):
    from test_classic import CONTRAST

    app.fresh()
    home(app)
    window_size(app, 1700, 1000)
    counts = {"One page": 1, "Three pages": 3, "Six pages": 6, "Forty pages": 40, "Never drawn": 0, "Kept apart": 9}
    items = library_items("C:/all", [(name, name) for name in counts])
    paths = {item["name"]: item["path"] for item in items}
    peek = {paths[name]: {"pages": pages} for name, pages in counts.items() if pages and name != "Kept apart"}
    try:
        app.js(f"(() => {{ const all = JSON.parse(localStorage.getItem('studio.peek') || '{{}}'); Object.assign(all, {json.dumps(peek)}); localStorage.setItem('studio.peek', JSON.stringify(all)); const kept = JSON.parse(localStorage.getItem('studio.stacks') || '{{}}'); kept[{json.dumps(paths['Kept apart'])}] = 9; localStorage.setItem('studio.stacks', JSON.stringify(kept)); }})(); 0")
        recent = app.js("showStart({ ...S.startState, recent: [S.startState.recent[0], 'C:/x/Recent one.txt', 'C:/x/Recent two.txt'] }); [...document.querySelectorAll('#recent button.sheet.stacked .home-stack')].map((stack) => stack.getBoundingClientRect().width)")
        show_all_of(app, items)
        cards = {card["path"]: card for card in app.js(ALL_CARDS)}
        display = app.js("getComputedStyle(document.getElementById('homeHello')).fontFamily")
        for name, pages in counts.items():
            card = cards[paths[name]]
            want = min(pages - 1, 10) if pages else 2
            check(card["stacked"] and card["ribbon"] and not card["ruled"], f"{name} should be a stack with a ribbon, not a ruled card: {card}")
            check(card["fill"] in ("rgba(0, 0, 0, 0)", "transparent"), f"{name} should lie on the desk, not on an index card: {card}")
            check(card["edges"] == want and card["sheets"] == want, f"{name} should draw {want} sheet edges from its page count: {card}")
            check(card["where"].startswith(f"{pages} {'page' if pages == 1 else 'pages'} · ") if pages else "page" not in card["where"], f"{name} should say its page count once: {card['where']!r}")
            check(card["face"] == display, f"titles should use the display face: {card['face']} vs {display}")
        smallest = min(recent)
        check(all(card["width"] < smallest for card in cards.values()), f"All documents should draw smaller stacks than the Recent row: {[card['width'] for card in cards.values()]} vs {recent}")
        for theme in [item for item in app.js("THEMES.map((item) => item.id)") if item != "classic"]:
            app.js(f"UI.theme = {json.dumps(theme)}; applyAppearance(); 0")
            time.sleep(0.5)
            weak = app.js(CONTRAST)
            check(not weak, f"All documents text should meet WCAG AA in {theme}: {weak}")
        app.js("UI.theme = 'periwinkle'; applyAppearance(); 0")
        kept = app.js("(() => { const before = localStorage.getItem('studio.peek'); peekSave('C:/all/Saved later.txt', { pages: 12 }); for (let k = 0; k < 13; k += 1) peekSave(`C:/all/Other ${k}.txt`, {}); const pages = [peekRead('C:/all/Saved later.txt').pages || 0, homePages('C:/all/Saved later.txt')]; localStorage.setItem('studio.peek', before); return pages; })()")
        check(kept == [0, 12], f"a page count saved on leaving a document should outlive the twelve-document peek store: {kept}")
    finally:
        app.js("UI.theme = 'periwinkle'; applyAppearance(); 0")
        leave_all(app)
        window_size(app, 1280, 760)


TITLE_LINES = """(() => [...document.querySelectorAll('#recent button.sheet .sheet-title')].filter((title) => title.getClientRects().length).map((title) => {
  const range = document.createRange();
  range.selectNodeContents(title);
  const box = title.getBoundingClientRect();
  const rows = new Set([...range.getClientRects()].filter((rect) => rect.width && rect.top < box.bottom - 2).map((rect) => Math.round(rect.top))).size;
  return { text: title.textContent, rows, clipped: title.scrollHeight > title.clientHeight + 1 || title.scrollWidth > title.clientWidth + 1, tip: title.closest('button').title };
}))()"""


def test_all_documents_titles_wrap_at_words(app):
    app.fresh()
    home(app)
    names = ["Photosynthesis in shade plants", "Understanding macroeconomics", "Notes", "Enzyme activity and temperature", "Macroeconomics", "The effects of caffeine on the short-term memory of teenagers who sleep less than seven hours"]
    items = library_items("C:/wrap", [(f"Doc {index}", name) for index, name in enumerate(names)])
    try:
        show_all_of(app, items)
        for width, height in ((1700, 1000), (1280, 760), (900, 760), (600, 760), (390, 844)):
            window_size(app, width, height)
            app.js("document.documentElement.classList.toggle('phone', innerWidth < 500); showStart(S.startState); 0")
            time.sleep(0.6)
            seen = app.js(SPLITS)
            check(not seen["splits"], f"All documents titles should break between words at {width}px: {seen}")
            for title in app.js(TITLE_LINES):
                check(title["rows"] <= 2, f"a title should take two lines at most at {width}px: {title}")
                if title["text"] == names[-1]:
                    check(title["clipped"] and title["tip"] == title["text"], f"a title longer than two lines should end in an ellipsis with the whole title as a tip at {width}px: {title}")
                elif width >= 900:
                    check(not title["clipped"], f"a title that fits two lines must not be cut at {width}px: {title}")
    finally:
        app.js("document.documentElement.classList.remove('phone'); 0")
        leave_all(app)
        window_size(app, 1280, 760)


def test_all_documents_names_files_only_when_it_helps(app):
    app.fresh()
    home(app)
    rows = [
        ("Untitled essay 3", "Caffeine and memory"),
        ("Document 2", "Bake sale plan"),
        ("Untitled 4", "Untitled 4"),
        ("Untitled document 5", "Enzyme activity"),
        ("EE draft 2026-12-01", "EE draft"),
        ("EE draft (final)", "EE draft"),
        ("Lab report v1", "Enzyme activity"),
        ("Lab report v2", "Enzyme activity"),
        ("History_notes", "History notes"),
        ("History notes 15 Dec 2026", "History notes"),
        ("A lonely file name", "A unique title"),
    ]
    items = library_items("C:/names", rows)
    try:
        show_all_of(app, items)
        files = {card["path"].split("/")[-1][:-4]: card for card in app.js(ALL_CARDS)}
        shown = {stem: card["file"] for stem, card in files.items() if card["file"]}
        check(shown == {"EE draft (final)": "EE draft (final)", "Lab report v1": "Lab report v1", "Lab report v2": "Lab report v2"}, f"only file names that tell two documents apart should show: {shown}")
        for stem, card in files.items():
            check(card["where"].count(stem) <= 1 and "·" not in card["file"], f"the file name should sit on its own quiet line: {card}")
        app.js("localStorage.setItem('studio.recentView', 'list'); showStart(S.startState); 0")
        time.sleep(0.6)
        row = app.js("(() => { const card = [...document.querySelectorAll('#recent button.sheet')].find((item) => item.dataset.path.endsWith('Lab report v1.txt')); const r = card.querySelector('.sheet-where').getBoundingClientRect(); return [card.querySelector('.sheet-where').textContent, Math.round(r.height)]; })()")
        check(row[0].startswith("Lab report v1") and row[1] < 24, f"in the list the file name should share the one meta line: {row}")
    finally:
        leave_all(app)


GATE = """(() => {
  if (!window.__api) window.__api = api;
  window.__gate = false;
  window.__flight = 0;
  window.__most = 0;
  window.__asked = [];
  api = (path, body) => {
    if (path !== '/api/first_page') return window.__api(path, body);
    window.__asked.push(body.path);
    return new Promise((done) => {
      const wait = () => {
        if (!window.__gate) return setTimeout(wait, 40);
        window.__flight += 1;
        window.__most = Math.max(window.__most, window.__flight);
        window.__api(path, body).then((got) => { window.__flight -= 1; done(got); }, (error) => { window.__flight -= 1; done({}); });
      };
      wait();
    });
  };
  return 0;
})()"""

SWAP_FRAMES = """((path) => {
  window.__frames = [];
  const tick = () => {
    const card = [...document.querySelectorAll('#recent button.sheet.stacked')].find((item) => item.dataset.path === path);
    const sheet = card && card.querySelector('.home-stack > .home-sheet');
    const img = sheet && sheet.querySelector('img');
    const picture = !!(img && img.complete && img.naturalWidth > 0 && Number(getComputedStyle(img).opacity) > 0.99);
    const words = !!(sheet && [...sheet.querySelectorAll('p')].some((p) => p.getClientRects().length && Number(getComputedStyle(p).opacity) > 0.01));
    window.__frames.push(picture && words ? 'both' : picture ? 'picture' : words ? 'text' : 'blank');
    if (window.__frames.length < 4000 && !window.__stopFrames) requestAnimationFrame(tick);
  };
  window.__stopFrames = false;
  requestAnimationFrame(tick);
  return 0;
})"""

PLAIN = "title: {title}\ncover: no\ncontents: no\n---\n\n# Harbour\n\n{body}\n"


def test_a_document_without_a_picture_shows_its_text_then_its_page(app):
    app.fresh()
    home(app)
    body = "The harbour keeper wrote in the logbook every night, and the harbour master read it each morning. " * 12
    made = []
    for index in range(6):
        path = app.essays / f"Unpictured {index}.txt"
        path.write_text(PLAIN.format(title=f"Unpictured {index}", body=body), encoding="utf-8")
        made.append(path)
    before = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in made}
    thumbs = app.data / "thumbs"
    target = str(made[0])
    try:
        app.js(GATE)
        app.js("S.library = null; homeLibrary().then(() => { S.showAll = true; showStart(S.startState); }); 0")
        app.wait("document.getElementById('start').classList.contains('home-all')", 10, "All documents")
        app.js(f"(() => {{ const card = [...document.querySelectorAll('#recent button.sheet')].find((item) => item.dataset.path === {json.dumps(target)}); card.scrollIntoView({{ block: 'center' }}); }})(); 0")
        app.wait(f"(() => {{ const card = [...document.querySelectorAll('#recent button.sheet.stacked')].find((item) => item.dataset.path === {json.dumps(target)}); const sheet = card && card.querySelector('.home-stack > .home-sheet'); return !!sheet && !!sheet.querySelector('p') && !sheet.classList.contains('blank'); }})()", 10, "the start of the document on its top sheet")
        seen = {card["path"]: card for card in app.js(ALL_CARDS)}
        check(not seen[target]["blank"] and seen[target]["text"], f"a document without a picture should show the start of its text, not a blank card: {seen[target]}")
        head = app.js(f"[...document.querySelectorAll('#recent button.sheet')].find((item) => item.dataset.path === {json.dumps(target)}).querySelector('.home-sheet h4').textContent")
        check(head == "Harbour", f"the text sheet should start where the document starts: {head!r}")
        check(app.js("window.__asked.length") >= 1, "a missing picture should be asked for in the background")
        time.sleep(1.5)
        app.js(f"{SWAP_FRAMES}({json.dumps(target)}); window.__gate = true; 0")
        app.wait(f"(() => {{ const card = [...document.querySelectorAll('#recent button.sheet.stacked')].find((item) => item.dataset.path === {json.dumps(target)}); const img = card && card.querySelector('.home-stack > .home-sheet img'); return !!img && img.complete && img.naturalWidth > 0; }})()", 60, "the real first page to arrive")
        time.sleep(0.3)
        app.js("window.__stopFrames = true; 0")
        frames = app.js("window.__frames")
        first = frames.index("picture") if "picture" in frames else -1
        check(first > 0 and all(frame == "text" for frame in frames[:first]) and all(frame == "picture" for frame in frames[first:]), f"the page should replace the text in place, with no blank frame and no frame showing both: {frames[:4]} ... {frames[max(0, first - 3):first + 3]}")
        card = {card["path"]: card for card in app.js(ALL_CARDS)}[target]
        check(card["where"].startswith(("1 page", "2 pages", "3 pages")) and card["edges"] == homeish_edges(card["where"]), f"the drawn page count should set the stack depth and the meta line: {card}")
        check(any(thumbs.glob("*.webp")), "the picture should be kept as a thumbnail")
        app.wait("window.__asked.length >= 6 && window.__flight === 0 && !HOME_DRAW.busy.picture", 90, "the other pictures")
        check(app.js("window.__most") == 1, f"pictures should be drawn one at a time, never dozens at once: {app.js('window.__most')}")
        app.js("showStart(S.startState); 0")
        again = app.js(f"(() => {{ const card = [...document.querySelectorAll('#recent button.sheet.stacked')].find((item) => item.dataset.path === {json.dumps(target)}); const img = card.querySelector('.home-stack > .home-sheet img'); return !!img; }})()")
        check(again, "drawing All documents again should keep the picture it learned")
        for path, (text, stamp) in before.items():
            check(path.read_bytes() == text and path.stat().st_mtime_ns == stamp, f"drawing a picture must never touch the document: {path.name}")
    finally:
        app.js("window.__stopFrames = true; window.__gate = true; 0")
        leave_all(app)
        for path in made:
            drop(path)


def homeish_edges(where):
    pages = int(where.split(" ")[0])
    return min(pages - 1, 10)


def test_all_documents_keeps_sort_search_select_and_list(app):
    app.fresh()
    home(app)
    rows = [("Mill notes", "Mill notes"), ("Canal notes", "Canal notes"), ("Bridge notes", "Bridge notes"), ("Lab report", "Lab report")]
    items = library_items("C:/keep", rows)
    shown = "[...document.querySelectorAll('#recent button.sheet')].filter((card) => card.getClientRects().length).map((card) => [card.querySelector('.sheet-title').textContent, card.classList.contains('stacked')])"
    try:
        show_all_of(app, items)
        click(app, "document.getElementById('recentSort')")
        app.wait(f"!!{menu_item('Name')}", 5, "the sort menu")
        click(app, menu_item("Name"))
        time.sleep(0.8)
        order = app.js(shown)
        check([row[0] for row in order] == sorted(row[0] for row in order) and all(row[1] for row in order), f"sorting by name should keep the stacks: {order}")
        app.js("document.getElementById('recentSearch').focus(); 0")
        write(app, "notes", 0.08)
        time.sleep(0.8)
        found = app.js(shown)
        check(sorted(row[0] for row in found) == ["Bridge notes", "Canal notes", "Mill notes"] and all(row[1] for row in found), f"search should narrow the stacks: {found}")
        app.js("(() => { const box = document.getElementById('recentSearch'); box.value = ''; box.dispatchEvent(new Event('input')); })(); 0")
        time.sleep(0.6)
        click(app, "document.getElementById('recentSelect')")
        time.sleep(0.5)
        first = "[...document.querySelectorAll('#recent button.sheet')].find((card) => card.getClientRects().length)"
        click(app, first)
        time.sleep(0.5)
        pick = app.js(f"(() => {{ const card = {first}; const mark = card.querySelector('.sheet-check'); const top = card.querySelector('.home-stack > .home-sheet'); const m = mark.getBoundingClientRect(); const t = top.getBoundingClientRect(); return {{ picked: card.classList.contains('picked'), shown: Number(getComputedStyle(mark).opacity), onPage: m.left >= t.left - 4 && m.top >= t.top - 4 && m.right <= t.right && m.bottom <= t.bottom, outline: getComputedStyle(top).outlineStyle, count: document.querySelector('#recentBar .recent-count').textContent, home: document.documentElement.classList.contains('home') }}; }})()")
        check(pick["picked"] and pick["shown"] == 1 and pick["onPage"] and pick["outline"] == "solid" and pick["count"] == "1 selected" and pick["home"], f"select mode should tick the stack and open nothing: {pick}")
        click(app, "document.getElementById('recentSelect')")
        time.sleep(0.5)
        click(app, "document.getElementById('recentView')")
        time.sleep(0.9)
        rows_seen = app.js("[...document.querySelectorAll('#recent.as-list button.sheet')].filter((card) => card.getClientRects().length).map((card) => { const r = card.getBoundingClientRect(); const s = card.querySelector('.home-stack').getBoundingClientRect(); const t = card.querySelector('.sheet-title'); return [Math.round(r.height), Math.round(s.width), t.scrollWidth <= t.clientWidth + 1 || card.title === t.textContent, card.classList.contains('stacked')]; })")
        check(rows_seen and all(row[0] < 72 and row[1] < 40 and row[2] and row[3] for row in rows_seen), f"the list view should be one row per document with a small stack: {rows_seen}")
        click(app, "document.getElementById('recentView')")
        time.sleep(0.9)
        check(not app.js("document.getElementById('recent').classList.contains('as-list')"), "the view switch should come back to the grid")
        app.js(f"{first}.focus(); 0")
        app.browser.key("ArrowRight")
        time.sleep(0.3)
        moved = app.js(f"document.activeElement !== {first} && document.activeElement.matches('#recent button.sheet.stacked')")
        check(moved, "arrow keys should move between stacks")
        spot = app.js(f"(() => {{ const card = {first}; card.scrollIntoView({{ block: 'center' }}); const r = card.querySelector('.home-stack').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        for step in range(5):
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0] - 10 + step * 4, "y": spot[1]})
            time.sleep(0.05)
        time.sleep(0.9)
        lift = app.js(f"(() => {{ const card = {first}; const more = card.parentElement.querySelector('.sheet-more').getBoundingClientRect(); const top = card.querySelector('.home-stack > .home-sheet'); const title = card.querySelector('.sheet-title').getBoundingClientRect(); const t = top.getBoundingClientRect(); const apart = (a, b) => a.right <= b.left || b.right <= a.left || a.bottom <= b.top || b.bottom <= a.top; return {{ lift: getComputedStyle(top).translate, card: getComputedStyle(card).translate, glow: getComputedStyle(card, '::before').display, clear: apart(more, title) && apart(more, t), more: Number(getComputedStyle(card.parentElement.querySelector('.sheet-more')).opacity) }}; }})()")
        check(lift["lift"] not in ("none", "0px", "0px 0px") and lift["card"] in ("none", "0px", "0px 0px") and lift["glow"] == "none", f"hovering should lift the top sheet once, not the whole card as well: {lift}")
        check(lift["clear"] and lift["more"] > 0.9, f"the card menu should show beside the stack, clear of the page and the title: {lift}")
    finally:
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 4, "y": 300})
        leave_all(app)


TESTS = [
    test_all_documents_draws_the_home_stacks,
    test_all_documents_titles_wrap_at_words,
    test_all_documents_names_files_only_when_it_helps,
    test_a_document_without_a_picture_shows_its_text_then_its_page,
    test_all_documents_keeps_sort_search_select_and_list,
    test_help_highlight_follows_an_open_answer,
    test_template_group_folds_with_motion,
    test_show_all_has_a_close_button,
    test_new_document_is_the_first_page_in_recent,
    test_one_document_puts_new_document_before_the_templates,
    test_the_welcome_can_be_skipped_and_never_comes_back,
    test_the_first_letters_survive_a_slow_computer,
    test_a_choice_in_the_welcome_leads_straight_to_the_first_page,
    test_templates_used_last_come_back_first,
    test_home_can_change_colours,
    test_cursor_light_hugs_the_tilted_page,
    test_cursor_light_stays_on_the_tile_paper,
    test_stacks_follow_the_page_count_and_ribbons_clear_the_titles,
    test_recent_row_ends_above_the_fold_at_the_owner_size,
    test_stacks_answer_hover_and_press_by_motion_level,
    test_the_hero_quote_ends_at_the_caret_once,
    test_the_hero_quote_is_one_short_phrase,
    test_hero_meta_skips_a_subject_that_repeats_the_title,
    test_meta_dots_sit_only_between_items_on_one_line,
    test_stacks_take_each_theme_and_stay_readable,
    test_going_home_never_shows_two_pages_at_once,
    test_the_sample_is_not_kept_unless_asked,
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
    test_show_all_lists_a_document_made_after_it_was_loaded,
    test_failed_requests_show_plain_words,
    test_show_all_appears_only_when_home_hides_a_document,
    test_toasts_keep_names_and_server_sentences,
    test_show_all_draws_without_waiting_for_the_library,
    test_write_with_ai_fits_a_short_window,
    test_home_keeps_its_shape_in_mid_windows,
    test_recent_titles_keep_their_words_whole,
    test_first_launch_fits_a_short_window,
    test_renaming_on_home_takes_spaces_and_opens_nothing,
    test_home_card_menu_and_delete_key_delete_with_undo,
    test_a_one_word_quote_shows_once,
    test_home_names_documents_by_their_file_when_the_title_is_a_placeholder,
    test_the_hero_knows_a_document_not_opened_here_yet,
    test_enter_after_the_logo_continues_writing,
    test_old_png_thumbnails_still_show,
    test_a_late_page_picture_swaps_in_without_a_blank,
    test_the_greeting_has_room_in_a_small_window,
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
