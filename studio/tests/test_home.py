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


def test_help_highlight_follows_an_open_answer(app):
    app.fresh()
    app.js("helpOpen(); 0")
    app.wait("document.querySelectorAll('#helpSheet .help-q').length > 3", 8, "the Help questions")
    time.sleep(0.8)
    spot = app.js("(() => { const r = document.querySelector('#helpSheet .help-q summary').getBoundingClientRect(); return [r.left + 80, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0] - 6, "y": spot[1] - 2})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    time.sleep(0.6)
    sizes = "(() => { const row = document.querySelector('#helpSheet .help-q'); const hl = document.querySelector('#helpSheet .help-list > .menu-hl'); return [Math.round(row.getBoundingClientRect().height), Math.round(hl.getBoundingClientRect().height), hl.classList.contains('on')]; })()"
    shut = app.js(sizes)
    check(shut[2] and abs(shut[0] - shut[1]) <= 2, f"the highlight should cover the question under the pointer: {shut}")
    app.browser.click(*spot)
    time.sleep(0.9)
    opened = app.js(sizes)
    check(opened[0] > shut[0] + 10 and abs(opened[0] - opened[1]) <= 2, f"the highlight should grow with an open answer: {opened} after {shut}")
    app.browser.click(*spot)
    time.sleep(0.9)
    closed = app.js(sizes)
    check(abs(closed[0] - shut[0]) <= 2 and abs(closed[0] - closed[1]) <= 2, f"the highlight should shrink back when the answer closes: {closed}")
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
    seen = app.js("(() => { const b = document.getElementById('recentClose'); return [b.hidden, b.getClientRects().length, [...document.querySelectorAll('#recent .sheet-more-all span')].map((s) => s.textContent)]; })()")
    check(not seen[0] and seen[1] > 0, f"All documents should show a close button: {seen}")
    check(seen[2] == ["Back to home"], f"the way back should say where it goes: {seen[2]}")
    app.js("document.getElementById('recentClose').click(); 0")
    app.wait("!document.getElementById('start').classList.contains('home-all')", 8, "home after closing All documents")
    check(app.js("document.getElementById('recentClose').hidden"), "the close button should leave with the view")


def test_home_can_change_colours(app):
    app.fresh()
    check(app.js("!document.getElementById('coloursBtn') || !document.getElementById('coloursBtn').getClientRects().length"), "the colours button is for the home screen, a document has Design")
    home(app)
    check(app.js("document.getElementById('coloursBtn').getClientRects().length") > 0, "home should offer App colours")
    spot = app.js("(() => { const r = document.getElementById('coloursBtn').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(*spot)
    app.wait("!document.getElementById('appearance').hidden && !document.getElementById('appearance').classList.contains('leaving')", 5, "the colours panel")
    check(app.js("document.getElementById('appearance').classList.contains('mg')"), "the colours panel should grow from its button")
    time.sleep(0.5)
    on_top = app.js("(() => { const r = document.getElementById('appearance').getBoundingClientRect(); const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!el && !!el.closest('#appearance'); })()")
    check(on_top, "the colours panel should sit above the home screen, not behind it")
    time.sleep(0.5)
    app.browser.click(*spot)
    app.wait("document.getElementById('appearance').hidden || document.getElementById('appearance').classList.contains('leaving')", 5, "the colours panel to close")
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
    check(title == "Your documents", f"an empty Recent row should not be titled Recent: {title}")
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
        app.js("window.__home = false; fetch('/api/state').then((reply) => reply.json()).then((state) => { showStart(state); window.__home = true; }); 0")
        app.wait("window.__home === true && !!document.querySelector('#recent [data-path]')", 5, "Home with the new documents")
        time.sleep(0.6)
        found = app.js(f"(() => {{ const want = homePathKey({json.dumps(str(draft))}); const card = [...document.querySelectorAll('#recent [data-path]')].find((el) => homePathKey(el.dataset.path) === want); if (!card) return false; document.getElementById('toast').textContent = ''; renameEssayCard(card, card.dataset.path, 'Null draft', S.startState); const input = card.querySelector('.sheet-rename'); input.value = 'Testing of null hypothesis'; input.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', bubbles: true }})); return true; }})()")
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


TESTS = [
    test_help_highlight_follows_an_open_answer,
    test_template_group_folds_with_motion,
    test_show_all_has_a_close_button,
    test_home_can_change_colours,
    test_cursor_light_hugs_the_tilted_page,
    test_cursor_light_stays_on_the_tile_paper,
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
