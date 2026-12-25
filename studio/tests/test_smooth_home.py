import json
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import browse
from e2e import App, check, files_close, files_go, files_open
from hands import click, key, menu_item, write
from test_home import UNSTUB, calls, home, stub
from test_write_trust import trace

DOCS = 150
CLOSED = "{ S.showAll = false; S.recentQuery = ''; S.recentPick = null; document.getElementById('recentSearch').value = ''; localStorage.setItem('studio.recentSort', 'opened'); localStorage.setItem('studio.recentView', 'grid'); showStart(S.startState); }"


def shelf_items(app, count):
    now = time.time()
    return [{"path": f"{app.essays}/Many/Paper {n:03}.txt", "name": f"Paper {n:03}", "file": f"Paper {n:03}", "folder": "Many", "modified": now - 7200 * n, "thumb": "", "title": f"Paper {n:03}"} for n in range(count)]


def many(app):
    folder = app.essays / "Many"
    folder.mkdir(exist_ok=True)
    for n in range(DOCS):
        file = folder / f"Paper {n:03}.txt"
        if not file.exists():
            file.write_text(f"title: Paper {n:03}\nsubject: Things\ncover: no\ncontents: no\n---\n\nThe river number {n} runs past the mill.\n", encoding="utf-8")
            os.utime(file, (time.time() - 7200 * (n + 1),) * 2)
    return folder


def rested(app):
    many(app)
    app.js(f"{UNSTUB}; typeof FV !== 'undefined' && FV.node && filesClose(true); typeof FP !== 'undefined' && FP.node && fpDone(null, true); 0")
    if not app.js("typeof S !== 'undefined' && document.documentElement.classList.contains('home')"):
        app.fresh()
    home(app)
    app.js(f"(() => {CLOSED})(); document.getElementById('start').scrollTop = 0; S.library = null; showStart(S.startState); 0")
    app.wait(f"(S.library || []).length >= {DOCS}", 10, "Home to learn the list of documents")
    time.sleep(0.5)


def open_all(app):
    click(app, "document.getElementById('homeAll')")
    app.wait("document.getElementById('start').classList.contains('home-all') && document.querySelectorAll('#recent button.sheet').length > 6", 10, "All documents")
    time.sleep(0.9)


def widest_restyle(app, run, wait=1.0):
    def go():
        run()
        time.sleep(wait)

    return max(event.get("args", {}).get("elementCount", 0) for event in trace(app, go) if event.get("name") == "UpdateLayoutTree" and event.get("ph") in ("X", "B"))


SHELF = "({ slots: document.querySelectorAll('#recent > .sheet-slot').length, built: document.querySelectorAll('#recent button.sheet').length, far: document.querySelectorAll('#recent > .far').length })"
COUNT_BUILDS = "(() => { window.__built = 0; if (!window.__card) { window.__card = shelfCard; shelfCard = function (path) { __built += 1; (window.__names = window.__names || []).push(path.split(/[\\\\/]/).pop()); return __card.apply(this, arguments); }; } return 0; })()"


def test_all_documents_builds_only_what_shows(app):
    rested(app)
    open_all(app)
    seen = app.js(SHELF)
    check(seen["slots"] >= DOCS, f"every document should have its place: {seen}")
    check(seen["built"] <= 60, f"only the cards near the window should be built at first: {seen}")
    wrong = app.js("(() => { const slots = [...document.querySelectorAll('#recent > .sheet-slot')]; const full = slots.find((slot) => slot.firstElementChild).offsetHeight; const empty = slots.find((slot) => !slot.firstElementChild).offsetHeight; return Math.abs(full - empty); })()")
    check(wrong < 40, f"a place that waits should be about as high as a card, it is {wrong}px off")
    app.js("document.getElementById('start').scrollTop = document.getElementById('start').scrollHeight; 0")
    time.sleep(0.8)
    blank = app.js("[...document.querySelectorAll('#recent > .sheet-slot')].filter((slot) => { const box = slot.getBoundingClientRect(); return box.bottom > 0 && box.top < innerHeight && (!slot.firstElementChild || slot.classList.contains('far')); }).length")
    check(blank == 0, f"{blank} places in the window are still empty after scrolling to the end")
    last = app.js("[...document.querySelectorAll('#recent > .sheet-slot')].pop().querySelector('.sheet-title').textContent")
    check(last.strip() != "", "the last document should show its name")
    app.js(f"(() => {CLOSED})(); 0")


def test_layout_order_and_picking_keep_the_cards(app):
    rested(app)
    open_all(app)
    app.js("(async () => { const start = document.getElementById('start'); for (let at = 0; at < start.scrollHeight; at += 500) { start.scrollTop = at; await new Promise((done) => setTimeout(done, 60)); } start.scrollTop = 0; await new Promise((done) => setTimeout(done, 500)); return 0; })()")
    seen = app.js(SHELF)
    check(seen["built"] >= DOCS and seen["far"] > DOCS / 3, f"cards far from the window should rest: {seen}")
    app.js(COUNT_BUILDS)
    whole = app.js("document.querySelectorAll('#recent *').length")
    steps = [
        ("the list layout", lambda: click(app, "document.getElementById('recentView')"), "document.querySelector('#recent').classList.contains('as-list')"),
        ("the grid layout", lambda: click(app, "document.getElementById('recentView')"), "!document.querySelector('#recent').classList.contains('as-list')"),
        ("Select", lambda: click(app, "document.getElementById('recentSelect')"), "document.getElementById('recentBox').classList.contains('picking')"),
        ("Select all", lambda: click(app, "[...document.querySelectorAll('#recentBar button')].find((button) => button.textContent === 'Select all')"), f"S.recentPick.size >= {DOCS}"),
        ("Done", lambda: click(app, "document.getElementById('recentSelect')"), "!S.recentPick"),
    ]
    heavy = {}
    for name, run, done in steps:
        count = widest_restyle(app, run)
        check(app.js(f"Boolean({done})"), f"{name} should be on")
        if count > whole * 0.5:
            heavy[name] = count
    check(app.js("__built") == 0, f"changing the look of the list built {app.js('__built')} cards again: {app.js('window.__names')}")
    check(not heavy, f"a change of the list restyled more than the cards that show, in one go, of {whole} elements: {heavy}")
    app.js("window.__moved = 0; const __animate = Element.prototype.animate; Element.prototype.animate = function () { if (this.classList.contains('sheet-slot')) __moved += 1; return __animate.apply(this, arguments); }; 0")
    click(app, "document.getElementById('recentSort')")
    time.sleep(0.5)
    click(app, menu_item("Name"))
    time.sleep(0.8)
    names = app.js("[...document.querySelectorAll('#recent > .sheet-slot')].slice(0, 12).map((slot) => slot.querySelector('.sheet-title').textContent)")
    check(names == sorted(names, key=str.lower), f"the list should be in order of name: {names}")
    check(0 < app.js("__moved") <= 80, f"only cards in the window should fly to their new place, {app.js('__moved')} did")
    app.js(f"(() => {CLOSED})(); 0")


def test_text_that_comes_late_does_not_build_a_pictured_card_again(app):
    rested(app)
    seen = app.js(
        """(() => { const path = 'C:/x/late.txt'; const sign = (thumb) => shelfSign({ details: { [path]: { title: 'Late', modified: 5, thumb } } }, path);
        HOME.peeks = HOME.peeks || {}; delete HOME.peeks[path]; const before = [sign('/thumb/a.webp?t=1'), sign('')];
        HOME.peeks[path] = { paras: ['One', 'Two'], modified: 5 }; const after = [sign('/thumb/a.webp?t=1'), sign('')]; delete HOME.peeks[path];
        return [before[0] === after[0], before[1] === after[1], sign('/thumb/b.webp?t=2') === before[0]]; })()"""
    )
    check(seen == [True, False, False], f"only what a card shows should build it again: {seen}")


def test_a_picture_on_its_way_does_not_build_its_card_again(app):
    rested(app)
    open_all(app)
    app.wait("HOME_DRAW.busy.picture === 0 || HOME_DRAW.want.picture.length > 0", 10, "Home to settle")
    app.js("window.__draw = homeDrawNext; homeDrawNext = () => {}; 0")
    app.wait("HOME_DRAW.busy.picture === 0 && HOME_DRAW.busy.peek === 0", 30, "the drawing to rest")
    path = app.js("(() => { const card = [...document.querySelectorAll('#recent > .sheet-slot button.sheet')].find((item) => !item.querySelector('.home-sheet img')); return card ? card.dataset.path : ''; })()")
    check(path, "one card should still wait for its picture")
    card = f"[...document.querySelectorAll('#recent button.sheet')].find((item) => item.dataset.path === {json.dumps(path)})"
    url = app.js("GALLERY.items.find((item) => item.thumb).thumb")
    stub(app, {"/api/first_page": {"thumb": url, "pages": 1}})
    app.js("window.__decode = HTMLImageElement.prototype.decode; window.__let = null; const gate = new Promise((done) => (window.__let = done)); HTMLImageElement.prototype.decode = function () { return gate.then(() => __decode.call(this)); }; 0")
    try:
        app.js(f"window.__drawn = homeFetch('picture', {json.dumps(path)}); 0")
        time.sleep(0.5)
        app.js(COUNT_BUILDS)
        app.js(f"window.__same = {card}; 0")
        click(app, "document.getElementById('recentView')")
        time.sleep(0.8)
        check(app.js("__built") == 0, f"a card was built again while its picture was on its way: {app.js('window.__names')}")
        app.js("__let(); __drawn.then(() => 1)")
        time.sleep(0.3)
        check(app.js(f"{card} === __same && Boolean(__same.querySelector('.home-sheet img'))"), "the same card should take the picture when it is ready")
        click(app, "document.getElementById('recentView')")
        time.sleep(0.8)
        check(app.js("__built") == 0, "a card that took its picture should be known by it")
    finally:
        app.js(f"HTMLImageElement.prototype.decode = __decode; homeDrawNext = __draw; {UNSTUB}; (() => {CLOSED})(); 0")


def test_picked_cards_show_it_when_they_come_into_view(app):
    rested(app)
    open_all(app)
    click(app, "document.getElementById('recentSelect')")
    time.sleep(0.4)
    click(app, "[...document.querySelectorAll('#recentBar button')].find((button) => button.textContent === 'Select all')")
    time.sleep(0.4)
    app.js("document.getElementById('start').scrollTop = document.getElementById('start').scrollHeight; 0")
    time.sleep(0.8)
    plain = app.js("[...document.querySelectorAll('#recent button.sheet')].filter((card) => { const box = card.parentElement.getBoundingClientRect(); return box.bottom > 0 && box.top < innerHeight && !card.classList.contains('picked'); }).length")
    check(plain == 0, f"{plain} cards in the window do not show that they are picked")
    app.js(f"(() => {CLOSED})(); 0")


def test_all_documents_opens_before_the_server_answers(app):
    rested(app)
    stub(app, {"/api/library": "never"})
    try:
        open_all(app)
        seen = app.js(SHELF)
        check(seen["slots"] >= DOCS, f"the known documents should show at once, with no answer yet: {seen}")
        check(calls(app, "/api/library") <= 1, "one look at the disk is enough")
    finally:
        app.js(f"{UNSTUB}; HOME.asking = false; HOME.counting = false; (() => {CLOSED})(); 0")


def test_the_known_list_follows_the_disk(app):
    rested(app)
    folder = many(app)
    fresh = folder / "Brand new paper.txt"
    gone = folder / "Paper 004.txt"
    kept = gone.read_text(encoding="utf-8")
    try:
        fresh.write_text("title: Brand new paper\ncover: no\ncontents: no\n---\n\nHello.\n", encoding="utf-8")
        gone.unlink()
        time.sleep(1.6)
        open_all(app)
        app.wait("[...document.querySelectorAll('#recent > .sheet-slot')].some((slot) => slot.dataset.doc.endsWith('Brand new paper.txt'))", 6, "the new file to join the list")
        check(app.js("![...document.querySelectorAll('#recent > .sheet-slot')].some((slot) => slot.dataset.doc.endsWith('Paper 004.txt'))"), "a file that went away should leave the list")
    finally:
        fresh.unlink(missing_ok=True)
        gone.write_text(kept, encoding="utf-8")
        app.js(f"(() => {CLOSED})(); 0")


def test_deleting_keeps_the_rest_of_the_list(app):
    rested(app)
    open_all(app)
    before = app.js("document.querySelectorAll('#recent > .sheet-slot').length")
    app.js("window.__least = 1e9; window.__look = setInterval(() => { __least = Math.min(__least, document.querySelectorAll('#recent > .sheet-slot').length); }, 5); 0")
    card = "document.querySelector('#recent > .sheet-slot[data-doc$=\"Paper 003.txt\"] button.sheet')"
    click(app, card, "right")
    time.sleep(0.5)
    click(app, menu_item("Delete"))
    app.wait(f"document.querySelectorAll('#recent > .sheet-slot').length === {before - 1}", 6, "the document to leave the list")
    time.sleep(1)
    least = app.js("clearInterval(__look); __least")
    check(least == before - 1, f"deleting one of {before} documents should leave {before - 1} on screen all the time, it fell to {least}")
    click(app, "[...document.querySelectorAll('#toast button')].find((button) => button.textContent.trim() === 'Undo')")
    app.wait(f"document.querySelectorAll('#recent > .sheet-slot').length === {before}", 6, "Undo to bring it back")
    app.js(f"(() => {CLOSED})(); 0")


def test_renaming_in_all_documents_leaves_no_field_behind(app):
    rested(app)
    open_all(app)
    card = "document.querySelector('#recent > .sheet-slot[data-doc$=\"Paper 002.txt\"] button.sheet')"
    click(app, card, "right")
    time.sleep(0.5)
    click(app, menu_item("Rename"))
    app.wait("!!document.querySelector('#recent .sheet-rename')", 5, "the name field")
    time.sleep(0.2)
    key(app, "Escape")
    time.sleep(0.5)
    seen = app.js("({ fields: document.querySelectorAll('#recent .sheet-rename').length, naming: document.querySelectorAll('#recent .sheet-naming, #recent .renaming').length })")
    check(seen == {"fields": 0, "naming": 0}, f"Escape should put the card back: {seen}")
    app.js(f"(() => {CLOSED})(); 0")


def test_long_lists_read_the_memory_and_the_calendar_once(app):
    rested(app)
    app.js(
        """(() => { window.__parsed = 0; window.__made = 0; const parse = JSON.parse; const mark = 'smooth-home-mark';
        localStorage.setItem('studio.peek', JSON.stringify({ 'C:/x/one.txt': { words: 5, seen: 5, labels: { a: mark } } }));
        JSON.parse = function (text) { if (typeof text === 'string' && text.includes(mark)) __parsed += 1; return parse.apply(this, arguments); };
        const own = Date.prototype.toLocaleDateString; Date.prototype.toLocaleDateString = function () { __made += 1; return own.apply(this, arguments); };
        window.__back = () => { JSON.parse = parse; Date.prototype.toLocaleDateString = own; localStorage.removeItem('studio.peek'); }; return 0; })()"""
    )
    try:
        open_all(app)
        app.js("document.getElementById('start').scrollTop = 3000; 0")
        time.sleep(0.8)
        parsed, made = app.js("[__parsed, __made]")
        check(parsed <= 3, f"showing the list read the same memory {parsed} times")
        check(made == 0, f"the cards asked the slow calendar {made} times")
        said = app.js("[homeDay(Date.UTC(2020, 4, 9, 12) / 1000).word, new Date(Date.UTC(2020, 4, 9, 12)).toLocaleDateString([], { month: 'short', day: 'numeric', year: 'numeric' })]")
        check(said[0] == said[1], f"the date should read as before: {said}")
    finally:
        app.js(f"__back(); (() => {CLOSED})(); 0")


def test_files_show_before_the_side_answers(app):
    rested(app)
    app.js("FV.places = null; FV.held.clear(); FV.library = null; 0")
    app.js("(() => { const base = fvApi; window.__base = base; fvApi = (path, body) => (path === '/api/browse_places' ? new Promise((done) => setTimeout(done, 2500)).then(() => base(path, body)) : base(path, body)); return 0; })()")
    try:
        app.browser.key("o", 2)
        app.wait("FV.node && FV.cards.length > 0 && FV.cards[0].isConnected", 1.6, "the folder to show while the drives still answer")
        app.wait("document.querySelectorAll('.fv-back .fp-place').length > 3", 1.5, "the places to show while the drives still answer")
        app.wait("document.querySelectorAll('.fv-back .fv-drive').length > 0", 5, "the drives to join the side")
    finally:
        app.js("fvApi = __base; 0")
        files_close(app)


def test_files_open_with_what_is_known_and_then_check(app):
    rested(app)
    files_open(app)
    files_go(app, app.essays / "Many")
    count = app.js("FV.cards.length")
    check(count >= DOCS, f"the folder should list its documents: {count}")
    files_close(app)
    fresh = app.essays / "Many" / "Paper late.txt"
    fresh.write_text("title: Paper late\n---\n\nHi.\n", encoding="utf-8")
    app.js("(() => { window.__base = fvApi; window.__plain = api; window.__open = null; const wait = new Promise((done) => (window.__open = done)); fvApi = async (path, body) => { await wait; return __base(path, body); }; api = async (path, body) => { if (/files_/.test(path)) await wait; return __plain(path, body); }; return 0; })()")
    try:
        app.browser.key("o", 2)
        app.wait(f"FV.node && FV.cards.length === {count} && FV.cards[0].isConnected", 2, "the known folder to show with no answer yet")
        app.js("__open(); 0")
        app.wait(f"FV.cards.length === {count + 1} && FV.cards.some((card) => card.dataset.path.endsWith('Paper late.txt'))", 5, "the new file to join the folder")
    finally:
        app.js("__open(); fvApi = __base; api = __plain; 0")
        fresh.unlink(missing_ok=True)
        files_close(app)


def test_a_known_folder_stays_when_the_server_is_away(app):
    rested(app)
    files_open(app)
    files_go(app, app.essays / "Many")
    count = app.js("FV.cards.length")
    files_close(app)
    app.js("window.__plain = api; api = (path, body) => (/files_|browse/.test(path) ? Promise.reject(new Error('offline')) : __plain(path, body)); 0")
    try:
        app.browser.key("o", 2)
        app.wait("FV.node && document.querySelector('.fv-note').classList.contains('shown')", 5, "a word that the files can not be reached")
        check(app.js("FV.cards.filter((card) => card.isConnected).length") == count, "the known files should stay on screen")
    finally:
        app.js("api = __plain; 0")
        files_close(app)


def test_a_known_folder_that_went_away_says_so(app):
    rested(app)
    lost = app.essays / "Going away"
    lost.mkdir(exist_ok=True)
    files_open(app)
    files_go(app, app.essays)
    files_go(app, lost)
    files_go(app, app.essays)
    lost.rmdir()
    app.js(f"fvGo({json.dumps(str(lost))}); 0")
    app.wait(f"fpSame(FV.loc, {json.dumps(str(app.essays))}) && !FV.loading && document.querySelector('.fv-note.shown')", 6, "Files to come back and say it")
    check(app.js(f"![...FV.held.keys()].some((name) => name.endsWith('Going away'))"), "a folder that went away should be forgotten")
    files_close(app)


def test_big_folders_fill_their_cards_in_pieces(app):
    rested(app)
    files_open(app)
    app.js("(() => { window.__filled = []; const base = fvCardFill; window.__fill = base; fvCardFill = function () { __filled.push(performance.now()); return base.apply(this, arguments); }; return 0; })()")
    try:
        app.js("FV.held.clear(); window.__synced = 0; const __apply = fvApply; window.__oldApply = __apply; fvApply = function () { const at = __filled.length; const out = __apply.apply(this, arguments); __synced = Math.max(__synced, __filled.length - at); return out; }; 0")
        files_go(app, app.essays / "Many")
        time.sleep(1.2)
        synced, left = app.js("[__synced, FV.cards.filter((card) => card.fill).length]")
        check(synced <= 40, f"{synced} cards were filled in one go")
        check(left == 0, f"{left} cards are still empty a second later")
        names = app.js("FV.cards.slice(-1)[0].querySelector('.fp-name').textContent")
        check(names.startswith("Paper"), f"the last card should have its name: {names}")
    finally:
        app.js("fvCardFill = __fill; fvApply = __oldApply; 0")
        files_close(app)


def test_searching_then_changing_a_folder_loses_no_files(app):
    rested(app)
    files_open(app)
    files_go(app, app.essays / "Many")
    whole = app.js("FV.shown.length")
    click(app, "FV.ui.search")
    write(app, "007")
    time.sleep(0.6)
    check(app.js("FV.shown.length") == 1, "the search should find one file")
    app.js("fvReload(); 0")
    time.sleep(0.8)
    for _ in range(3):
        key(app, "Backspace")
        time.sleep(0.08)
    time.sleep(0.6)
    check(app.js("FV.shown.length") == whole, f"clearing the search should bring all {whole} files back, there are {app.js('FV.shown.length')}")
    files_close(app)


def test_the_picker_starts_where_it_was_before_the_places_answer(app):
    rested(app)
    folder = str(app.essays / "Many")
    app.js(f"localStorage.setItem('studio.pick.file', {json.dumps(folder)}); FP.places = null; FP.held.clear(); 0")
    stub(app, {"/api/browse_places": "never"})
    try:
        app.js("void chooseFiles({ title: 'Choose' }); 0")
        app.wait(f"FP.node && FP.cards.length >= {DOCS} && FP.cards[0].isConnected", 4, "the last folder to show while the places still answer")
    finally:
        app.js(f"{UNSTUB}; FP.node && fpDone(null, true); localStorage.removeItem('studio.pick.file'); 0")
        time.sleep(0.4)


def test_the_backup_menu_and_the_storage_page_do_not_wait(app):
    rested(app)
    app.wait("STORE.info && STORE.backup && document.querySelectorAll('#storageLine button').length > 0", 10, "the storage line")
    stub(app, {"/api/backup_info": "never", "/api/storage": "never"})
    try:
        app.js("STORE.looking = null; 0")
        last = "[...document.querySelectorAll('#storageLine button')].pop()"
        click(app, last)
        app.wait("document.querySelectorAll('.menu:not(.leaving) button').length > 1", 1.5, "the backup menu with no answer yet")
        key(app, "Escape")
        time.sleep(0.4)
        app.js("openAppSettings('file'); 0")
        app.wait("[...document.querySelectorAll('#set-page-file .cloud-where')].filter((row) => row.getClientRects().length && row.childElementCount > 1).length === 2", 1.5, "where the documents are and their backup, with no answer yet")
        app.js("closeSettings(); 0")
    finally:
        app.js(f"{UNSTUB}; STORE.looking = null; 0")
        time.sleep(0.4)


def test_a_tab_comes_back_without_being_built_twice(app):
    app.fresh()
    app.js("tabsAdd(); 0")
    time.sleep(1.2)
    key(app, "Enter")
    time.sleep(0.6)
    row = "document.querySelectorAll('#outline .tab-row')[0]"
    click(app, row)
    app.wait("TABS.index === 0 && FLOW.editor.state.doc.textContent.includes('Newcomen')", 10, "the first tab")
    time.sleep(0.8)
    app.js("FLOW.editor.commands.insertContentAt(FLOW.editor.state.doc.content.size - 1, ' More words.'); 0")
    time.sleep(0.8)
    click(app, "document.querySelectorAll('#outline .tab-row')[1]")
    app.wait("TABS.index === 1", 10, "the second tab")
    time.sleep(0.8)
    app.js("(() => { const view = FLOW.editor.view; window.__draws = 0; const base = view.updateState; view.updateState = function (state) { if (state.doc !== view.state.doc) __draws += 1; return base.apply(this, arguments); }; return 0; })()")
    click(app, row)
    app.wait("TABS.index === 0", 10, "the first tab again")
    draws = app.js("delete FLOW.editor.view.updateState; __draws")
    time.sleep(0.8)
    check(draws == 1, f"the page of the tab was built {draws} times")
    check(app.js("FLOW.cameBack"), "a tab that did not change should come back with its own memory")
    check(app.js("FLOW.editor.state.doc.textContent.includes('More words.')"), "the tab should keep its last words")
    app.browser.key("z", 2)
    time.sleep(0.5)
    check(not app.js("FLOW.editor.state.doc.textContent.includes('More words.')"), "undo should still work after coming back to a tab")


def test_a_late_question_never_opens_the_document_again(app):
    app.fresh()
    app.js("window.__fetch = window.fetch; window.fetch = function (where, how) { const sent = __fetch.apply(this, arguments); return String(where) === '/api/close' ? sent.then(async (reply) => { await new Promise((done) => setTimeout(done, 700)); return reply; }) : sent; }; 0")
    try:
        app.js("goHome(); 0")
        app.wait("S.closing", 6, "the document to close")
        time.sleep(0.25)
        app.js("Promise.all([api('/api/library'), diskCheck()]).then(() => 1)")
        app.wait("document.documentElement.classList.contains('home')", 10, "Home")
        check(app.js("fetch('/api/state').then((reply) => reply.json()).then((state) => state.open)") is False, "a question sent while a document closes should not open it again behind Home")
    finally:
        app.js("window.fetch = __fetch; 0")


def test_slow_network_drives_do_not_hold_the_places():
    if sys.platform != "win32":
        return
    held = threading.Event()
    saved = browse.drive_name

    def slow(root):
        held.wait(8)
        return "School"

    browse.drive_name = slow
    browse.FAR.update(names={}, asking=set())
    try:
        began = time.monotonic()
        first = browse.far_names(["Q:\\"])
        took = time.monotonic() - began
        check(took < 1.5, f"a network drive that does not answer held the places for {took:.1f}s")
        check(first == {"Q:\\": None}, f"a drive that did not answer yet should wait outside: {first}")
        held.set()
        time.sleep(0.3)
        check(browse.far_names(["Q:\\"]) == {"Q:\\": "School"}, "the drive should be there once it answers")
    finally:
        held.set()
        browse.drive_name = saved
        browse.FAR.update(names={}, asking=set())


def test_the_list_of_documents_settles_each_folder_once():
    with tempfile.TemporaryDirectory() as raw:
        temp = Path(raw)
        os.environ["ESSAY_BUILDER_DATA"] = str(temp / "data")
        os.environ["ESSAY_BUILDER_ESSAYS"] = str(temp / "essays")
        os.environ["MANICULE_HOME"] = str(temp / "home")
        folder = temp / "essays" / "Many"
        folder.mkdir(parents=True)
        (temp / "data").mkdir()
        for n in range(40):
            (folder / f"Paper {n}.txt").write_text(f"title: Paper {n}\n---\n\nHi.\n", encoding="utf-8")
        import serve

        serve.folder_now.cache_clear()
        count = [0]
        base = os.path.realpath

        def counted(*args, **kwargs):
            count[0] += 1
            return base(*args, **kwargs)

        os.path.realpath = counted
        try:
            names = [serve.thumb_name(folder / f"Paper {n}.txt") for n in range(40)]
        finally:
            os.path.realpath = base
        check(count[0] <= 2, f"40 documents in one folder looked the folder up {count[0]} times")
        import hashlib

        right = [hashlib.sha1(str((folder / f"Paper {n}.txt").resolve()).lower().encode("utf-8")).hexdigest()[:16] + ".webp" for n in range(40)]
        check(names == right, "the pictures should keep their old names")


SERVER_TESTS = [test_slow_network_drives_do_not_hold_the_places, test_the_list_of_documents_settles_each_folder_once]

TESTS = [
    test_all_documents_builds_only_what_shows,
    test_layout_order_and_picking_keep_the_cards,
    test_text_that_comes_late_does_not_build_a_pictured_card_again,
    test_a_picture_on_its_way_does_not_build_its_card_again,
    test_picked_cards_show_it_when_they_come_into_view,
    test_all_documents_opens_before_the_server_answers,
    test_the_known_list_follows_the_disk,
    test_deleting_keeps_the_rest_of_the_list,
    test_renaming_in_all_documents_leaves_no_field_behind,
    test_long_lists_read_the_memory_and_the_calendar_once,
    test_files_show_before_the_side_answers,
    test_files_open_with_what_is_known_and_then_check,
    test_a_known_folder_stays_when_the_server_is_away,
    test_a_known_folder_that_went_away_says_so,
    test_big_folders_fill_their_cards_in_pieces,
    test_searching_then_changing_a_folder_loses_no_files,
    test_the_picker_starts_where_it_was_before_the_places_answer,
    test_the_backup_menu_and_the_storage_page_do_not_wait,
    test_a_tab_comes_back_without_being_built_twice,
    test_a_late_question_never_opens_the_document_again,
]


def main():
    only = sys.argv[1:]
    wanted = lambda test: not only or any(word in test.__name__ for word in only)
    chosen = [test for test in TESTS if wanted(test)]
    server = [test for test in SERVER_TESTS if wanted(test)]
    app = App() if chosen else None
    failed = 0
    try:
        for test in [*chosen, *server]:
            started = time.time()
            try:
                test(app) if test in TESTS else test()
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"{len(chosen) + len(server) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
