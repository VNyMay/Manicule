import json
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from e2e import App, check, files_close, files_go, files_open
from hands import CTRL, SHIFT, click, key, menu_item, write
from test_home import UNSTUB, home

PICKED = "[...FV.picked].map((path) => path.split(/[\\\\/]/).pop()).sort()"
CLOSE_ALL = "{ if (FP.node) fpDone(null, true); if (FV.node) filesClose(true); FV.held.clear(); FP.held.clear(); localStorage.setItem('studio.files.view', 'list'); FV.view = 'list'; FP.view = 'list'; FV.sort = FP.sort = 'name'; FV.rev = FP.rev = false; }"
SLOW_LIST = "(() => { window.__plain = window.__plain || api; api = async (path, body) => { if (%s.includes(path)) await new Promise((done) => setTimeout(done, %d)); return __plain(path, body); }; return 0; })()"
PLAIN = "(() => { if (window.__plain) api = window.__plain; return 0; })()"


def card(name):
    return f"FV.cards.find((entry) => entry.dataset.path.endsWith({json.dumps(name)}))"


def pick_card(name):
    return f"FP.cards.find((entry) => entry.dataset.path.endsWith({json.dumps(name)}))"


def ready(app):
    app.js(f"{PLAIN}; {UNSTUB}; 0")
    if not app.js("typeof S !== 'undefined' && document.documentElement.classList.contains('home')"):
        app.fresh()
        home(app)
    app.js(f"(() => {CLOSE_ALL})(); 0")


def folder_with(app, folder, *names):
    place = app.essays / folder
    shutil.rmtree(place, ignore_errors=True)
    place.mkdir()
    for name in names:
        (place / name).write_text("title: Note\n---\n\nWords.\n", encoding="utf-8")
    return place


def seen_first(app, place):
    files_open(app)
    files_go(app, place)
    files_go(app, app.essays)


def test_delete_after_a_refresh_takes_only_what_was_picked(app):
    ready(app)
    place = folder_with(app, "Refresh", "B.txt", "C.txt", "D.txt")
    seen_first(app, place)
    (place / "A.txt").write_text("title: Note\n---\n\nWords.\n", encoding="utf-8")
    app.js(SLOW_LIST % (json.dumps(["/api/files_list"]), 1500))
    app.js(f"fvGo({json.dumps(str(place))}); 0")
    app.wait("FV.cards.length === 3 && FV.cards[0].isConnected", 1.2, "the kept listing")
    click(app, card("C.txt"))
    app.wait(f"!!{card('A.txt')}", 6, "A to appear")
    key(app, "ArrowDown", SHIFT)
    time.sleep(0.2)
    picked = app.js(PICKED)
    app.js(PLAIN)
    check(picked == ["C.txt", "D.txt"], f"Shift and Down from C should pick C and D, not {picked}")
    key(app, "Delete")
    app.wait("FV.cards.length === 2", 6, "the two files to go")
    left = sorted(file.name for file in place.iterdir())
    check(left == ["A.txt", "B.txt"], f"only C and D should be deleted, left: {left}")


def test_shift_click_after_a_new_order_starts_from_the_same_file(app):
    ready(app)
    place = folder_with(app, "Order", "B.txt", "C.txt", "D.txt", "E.txt")
    files_open(app)
    files_go(app, place)
    click(app, card("C.txt"))
    app.js("fpSortBy(FV, 'files', () => fvApply({ flip: true }), 'name', true); FV.rev = true; fvApply(); 0")
    time.sleep(0.4)
    order = app.js("FV.shown.map((item) => item.name)")
    check(order == ["E.txt", "D.txt", "C.txt", "B.txt"], f"the list should be turned round: {order}")
    key(app, "ArrowDown", SHIFT)
    time.sleep(0.2)
    picked = app.js(PICKED)
    check(picked == ["B.txt", "C.txt"], f"Shift and Down from C should pick C and B, not {picked}")


def test_a_press_that_meets_a_refresh_keeps_its_file(app):
    ready(app)
    place = folder_with(app, "Press", "B.txt", "C.txt", "D.txt")
    files_open(app)
    files_go(app, place)
    click(app, card("C.txt"))
    x, y = app.js(f"(() => {{ const box = {card('D.txt')}.getBoundingClientRect(); return [box.left + 60, box.top + box.height / 2]; }})()")
    send = lambda kind, at, mods=0: app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": at[0], "y": at[1], "button": "left", "buttons": 1, "clickCount": 1, "modifiers": mods})
    send("mousePressed", (x, y), CTRL)
    send("mouseReleased", (x, y), CTRL)
    time.sleep(0.6)
    check(app.js(PICKED) == ["C.txt", "D.txt"], "two files should be picked")
    at = app.js(f"(() => {{ const box = {card('C.txt')}.getBoundingClientRect(); return [box.left + box.width - 40, box.top + box.height / 2]; }})()")
    send("mousePressed", at)
    (place / "A.txt").write_text("title: Note\n---\n\nWords.\n", encoding="utf-8")
    app.js("fvReload().then(() => 1)")
    send("mouseReleased", at)
    time.sleep(0.6)
    check(app.js(PICKED) == ["C.txt"], f"letting go on C should leave C picked, not {app.js(PICKED)}")


def test_after_delete_the_next_file_is_picked_not_another(app):
    ready(app)
    place = folder_with(app, "Next", "B.txt", "C.txt", "D.txt", "E.txt")
    files_open(app)
    files_go(app, place)
    click(app, card("C.txt"))
    (place / "A.txt").write_text("title: Note\n---\n\nWords.\n", encoding="utf-8")
    key(app, "Delete")
    app.wait(f"!{card('C.txt')} && !!{card('A.txt')}", 6, "C to go and A to appear")
    time.sleep(0.5)
    check(app.js(PICKED) == ["D.txt"], f"the file after the deleted one should be picked, not {app.js(PICKED)}")


def test_the_picker_keeps_its_files_through_a_refresh(app):
    ready(app)
    place = folder_with(app, "Choose", "B.txt", "C.txt", "D.txt")
    app.js("void chooseFiles({ title: 'Choose', multiple: true }); 0")
    app.wait("FP.node && FP.listing", 8, "the picker")
    app.js(f"fpGo({json.dumps(str(place))}).then(() => 1)")
    time.sleep(0.5)
    click(app, pick_card("C.txt"))
    (place / "A.txt").write_text("title: Note\n---\n\nWords.\n", encoding="utf-8")
    app.js("fpReload().then(() => 1)")
    app.wait(f"!!{pick_card('A.txt')}", 5, "A to appear")
    key(app, "ArrowDown", SHIFT)
    time.sleep(0.2)
    picked = app.js("fpChosen().map((item) => item.name)")
    check(picked == ["C.txt", "D.txt"], f"Shift and Down from C should pick C and D, not {picked}")
    click(app, pick_card("C.txt"))
    (place / "C.txt").unlink()
    app.js("fpReload().then(() => 1)")
    time.sleep(0.5)
    chosen = app.js("fpChosen().map((item) => item.name)")
    check(chosen == [], f"when the picked file goes away nothing else should be chosen for you, not {chosen}")


def test_two_folders_with_the_same_letters_stay_two(app):
    ready(app)
    app.js(
        """(() => { window.__plain = window.__plain || api; window.__asked = [];
        api = (path, body) => { if (path === '/api/browse' && String(body.path).startsWith('/case')) { __asked.push(body.path); const at = body.path; const up = at === '/case' ? '' : '/case';
          return Promise.resolve({ path: at, name: at.split('/').pop(), parent: up, crumbs: [{ name: 'case', path: '/case' }], items: at === '/case' ? [{ name: 'Draft', path: '/case/Draft', dir: true, modified: 1 }, { name: 'draft', path: '/case/draft', dir: true, modified: 1 }] : [{ name: at === '/case/Draft' ? 'big.txt' : 'small.txt', path: `${at}/x.txt`, dir: false, modified: 1, size: 1, kind: 'file', ext: 'txt' }], more: false, total: 1 }); }
          return __plain(path, body); }; return 0; })()"""
    )
    try:
        app.js("window.__saved = null; void chooseFiles({ save: true, title: 'Save as', name: 'Paper', ext: 'pdf', purpose: 'export' }).then((out) => (window.__saved = out)); 0")
        app.wait("FP.node && FP.listing", 8, "the picker")
        app.js("(async () => { await fpGo('/case'); await fpGo('/case/Draft'); await fpGo('/case'); await fpGo('/case/draft'); return 1; })()")
        time.sleep(0.4)
        here = app.js("[FP.here, FP.items.map((item) => item.name).join()]")
        check(here == ["/case/draft", "small.txt"], f"going into draft should show draft: {here}")
        app.js("__asked = []; fpReload().then(() => 1)")
        check(app.js("__asked") == ["/case/draft"], "the refresh should ask about the folder on screen")
        check(app.js("fpJoin(FP.here, 'Paper.pdf')") == "/case/draft/Paper.pdf", "the PDF should go into draft")
        same = app.js("[fpSame('/a/Draft', '/a/draft'), fpInside('/a/Draft/x.txt', '/a/draft'), fpSame('C:\\\\A\\\\Draft', 'c:\\\\a\\\\draft'), fpInside('C:\\\\A\\\\x.txt', 'c:\\\\a')]")
        check(same == [False, False, True, True], f"capitals should count where the system tells them apart, and not on Windows: {same}")
    finally:
        app.js(f"{PLAIN}; FP.node && fpDone(null, true); localStorage.removeItem('studio.pick.export'); 0")


def test_new_folder_works_after_many_folders(app):
    ready(app)
    place = folder_with(app, "Crowd")
    for number in range(1, 37):
        (place / f"A{number:02}").mkdir()
    app.js("void chooseFiles({ folder: true, title: 'Choose a folder' }); 0")
    app.wait("FP.node && FP.listing", 8, "the picker")
    app.js(f"fpGo({json.dumps(str(place))}).then(() => 1)")
    time.sleep(0.4)
    click(app, "[...FP.ui.bar.querySelectorAll('button')].find((button) => button.getAttribute('aria-label') === 'New folder')")
    app.wait("document.activeElement.classList.contains('fv-rename')", 3, "the name field of the new folder")
    write(app, "Zoo")
    key(app, "Enter")
    app.wait("FP.here.endsWith('Zoo')", 6, "the new folder to open")
    check((place / "Zoo").is_dir(), "the folder should be made")
    app.js("fpDone(null, true); window.__errors = []; window.addEventListener('error', (event) => __errors.push(event.message)); window.addEventListener('unhandledrejection', (event) => __errors.push(String(event.reason))); 0")
    files_open(app)
    files_go(app, place)
    app.js("fpFillCards = ((base) => (state, cards) => { base(state, cards); state.filling += 1; })(window.__fillAll = fpFillCards); 0")
    try:
        app.js(f"fvRename({card('A05')}); 0")
        time.sleep(0.2)
        write(app, "Zz last")
        key(app, "Enter")
        app.wait(f"!!{card('Zz last')}", 6, "the new name")
        time.sleep(0.4)
        check(app.js("__errors") == [], f"a new name far down the list should not break: {app.js('__errors')}")
    finally:
        app.js("fpFillCards = __fillAll; 0")


def shelf_of_eight(app):
    app.js(f"{PLAIN}; 0")
    for name in [f"Lately {number}" for number in range(8)]:
        (app.essays / f"{name}.txt").write_text(f"title: {name}\ncover: no\ncontents: no\n---\n\nWords.\n", encoding="utf-8")
    (app.essays / "Kept elsewhere.txt").write_text("title: Kept elsewhere\ncover: no\ncontents: no\n---\n\nThe far one.\n", encoding="utf-8")
    recent = [str(app.essays / f"Lately {number}.txt") for number in range(8)]
    app.js(f"window.__opened = []; window.__open = window.__open || openPath; openPath = (path) => {{ __opened.push(path.split(/[\\\\/]/).pop()); return new Promise(() => {{}}); }}; 0")
    app.js(SLOW_LIST % (json.dumps(["/api/library"]), 1500))
    app.js(f"S.showAll = false; S.recentQuery = ''; document.getElementById('recentSearch').value = ''; S.libraryLoading = false; libraryLost(); HOME.asked = null; HOME.paths = []; showStart({{ ...S.startState, recent: {json.dumps(recent)} }}); 0")


def shelf_done(app):
    app.js(f"openPath = window.__open; {PLAIN}; S.showAll = false; S.recentQuery = ''; document.getElementById('recentSearch').value = ''; document.querySelectorAll('.opening').forEach((node) => node.classList.remove('opening')); document.getElementById('homeHero').classList.remove('home-going'); showStart(S.startState); 0")
    time.sleep(1.6)


def test_enter_in_search_opens_a_result_or_waits(app):
    ready(app)
    shelf_of_eight(app)
    try:
        app.js("libraryLost(); HOME.asked = null; document.getElementById('homeAll').onclick(); 0")
        app.wait("document.getElementById('start').classList.contains('home-all')", 3, "All documents")
        app.js("document.getElementById('recentSearch').focus(); 0")
        write(app, "elsewhere", 0.02)
        key(app, "Enter")
        time.sleep(0.3)
        check(app.js("__opened") == [], f"Enter should not open a document that does not match: {app.js('__opened')}")
        app.wait("__opened.length > 0", 6, "Enter to open the result when it comes")
        check(app.js("__opened") == ["Kept elsewhere.txt"], f"Enter should open the first result: {app.js('__opened')}")
    finally:
        shelf_done(app)


def test_letters_typed_on_home_are_a_search_even_when_the_list_is_slow(app):
    ready(app)
    shelf_of_eight(app)
    try:
        app.js("libraryLost(); HOME.asked = null; document.activeElement.blur(); 0")
        write(app, "elsewhere", 0.02)
        key(app, "Enter")
        time.sleep(0.3)
        seen = app.js("[__opened, document.getElementById('recentSearch').value]")
        check(seen == [[], "elsewhere"], f"the letters should land in the search and Enter should not open the last document: {seen}")
        app.wait("__opened.length > 0", 6, "Enter to open the result when it comes")
        check(app.js("__opened") == ["Kept elsewhere.txt"], f"Enter should open the first result: {app.js('__opened')}")
    finally:
        shelf_done(app)


def test_a_search_given_up_opens_nothing(app):
    ready(app)
    shelf_of_eight(app)
    try:
        app.js("libraryLost(); HOME.asked = null; document.getElementById('homeAll').onclick(); 0")
        app.js("document.getElementById('recentSearch').focus(); 0")
        write(app, "elsewhere", 0.02)
        key(app, "Enter")
        key(app, "Escape")
        time.sleep(2.2)
        check(app.js("__opened") == [], f"Escape should give up the waiting Enter: {app.js('__opened')}")
    finally:
        shelf_done(app)


def test_a_renamed_card_keeps_the_focus_far_down_the_list(app):
    ready(app)
    place = folder_with(app, "Long shelf", *[f"Aaa {number:02}.txt" for number in range(60)])
    for file in place.iterdir():
        file.write_text(f"cover: no\ncontents: no\n---\n\nWords of {file.stem}.\n", encoding="utf-8")
    app.js("S.libraryLoading = false; libraryLost(); HOME.asked = null; localStorage.setItem('studio.recentSort', 'name'); S.showAll = true; showStart(S.startState); 0")
    shelf = lambda name: f"document.querySelector('#recent > .sheet-slot[data-doc$={json.dumps(name)}] button.sheet')"
    try:
        app.wait(f"!!{shelf('Aaa 00.txt')}", 8, "the list by name")
        time.sleep(1.8)
        app.js(f"{shelf('Aaa 00.txt')}.focus({{ preventScroll: true }}); 0")
        key(app, "F2")
        app.wait("document.activeElement.classList.contains('sheet-rename')", 4, "the name field")
        write(app, "Zz end")
        key(app, "Enter")
        app.wait("document.activeElement.dataset.path && document.activeElement.dataset.path.endsWith('Zz end.txt')", 6, "the renamed card to keep the focus")
    finally:
        app.js("localStorage.setItem('studio.recentSort', 'opened'); S.showAll = false; showStart(S.startState); 0")


TAB_NAMES = "tabsList().tabs.map((tab) => tab.name)"


def two_tabs(app):
    app.js(f"{PLAIN}; 0")
    app.fresh()
    app.js("tabsAdd(); 0")
    time.sleep(1)
    write(app, "Notes")
    key(app, "Enter")
    app.wait("!TABS.renaming && !S.dirty && S.source === savedSource", 10, "the two tabs to be saved")
    check(app.js(TAB_NAMES) == ["Main", "Notes"], f"two tabs: {app.js(TAB_NAMES)}")


def front_tab_from_outside(app):
    text = app.essay.read_text(encoding="utf-8")
    app.essay.write_text(text.replace("%% tab: Main", "%% tab: Front\n\nFirst words.\n\n%% tab: Main", 1), encoding="utf-8")
    app.js("diskCheck().then(() => 1)")
    app.wait(f"{TAB_NAMES}.includes('Front')", 10, "the change from outside")
    time.sleep(0.8)


def test_a_name_typed_for_a_tab_never_lands_on_another(app):
    two_tabs(app)
    app.js("tabsRename(1); document.querySelector('.tab-rename').value = 'Ideas'; 0")
    front_tab_from_outside(app)
    names = app.js(TAB_NAMES)
    check(names[:2] == ["Front", "Main"] and names[2] in ("Ideas", "Notes"), f"only the tab with the open name field may change: {names}")


def test_a_dragged_tab_is_the_one_that_moves(app):
    two_tabs(app)
    spots = app.js("[...document.querySelectorAll('#outline .tab-row')].map((row) => { const box = row.getBoundingClientRect(); return [box.left + 60, box.top + box.height / 2]; })")
    send = lambda kind, at: app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": at[0], "y": at[1], "button": "left", "buttons": 1, "clickCount": 1})
    send("mousePressed", spots[1])
    for step in range(1, 9):
        send("mouseMoved", (spots[1][0], spots[1][1] + (spots[0][1] - 16 - spots[1][1]) * step / 8))
        time.sleep(0.03)
    check(app.js("Boolean(LIFT.drag && LIFT.drag.live)"), "the tab should be in the hand")
    front_tab_from_outside(app)
    send("mouseReleased", (spots[0][0], spots[0][1] - 16))
    time.sleep(1.2)
    names = app.js(TAB_NAMES)
    check(names == ["Front", "Notes", "Main"], f"Notes should move before Main and nothing else should move: {names}")


def test_a_source_field_keeps_the_caret_when_the_source_changes_elsewhere(app):
    app.js(f"{PLAIN}; 0")
    app.fresh()
    app.js("openSourcesPanel(); srcGo('source', { key: 'allen2009' }); 0")
    field = "document.activeElement.closest('[data-name]')"
    app.wait("!!document.querySelector('#panel .srcs-page:not(.leaving) [data-name=publisher] input')", 6, "the source page")
    time.sleep(0.8)
    app.js("document.querySelector('#panel .srcs-page:not(.leaving) [data-name=publisher] input').focus(); 0")
    check(app.js(f"{field}.dataset.name") == "publisher", "the publisher field should have the caret")
    app.js("S.source = S.source.replace('author: Allen, Robert C.', 'author: Allen, Robert C.; Weisdorf, Jacob'); srcSourceSync(); 0")
    time.sleep(0.6)
    seen = app.js(f"{field} ? {field}.dataset.name : document.activeElement.tagName")
    check(seen == "publisher", f"the caret should stay in the publisher field, it went to {seen}")


TESTS = [
    test_delete_after_a_refresh_takes_only_what_was_picked,
    test_shift_click_after_a_new_order_starts_from_the_same_file,
    test_a_press_that_meets_a_refresh_keeps_its_file,
    test_after_delete_the_next_file_is_picked_not_another,
    test_the_picker_keeps_its_files_through_a_refresh,
    test_two_folders_with_the_same_letters_stay_two,
    test_new_folder_works_after_many_folders,
    test_enter_in_search_opens_a_result_or_waits,
    test_letters_typed_on_home_are_a_search_even_when_the_list_is_slow,
    test_a_search_given_up_opens_nothing,
    test_a_renamed_card_keeps_the_focus_far_down_the_list,
    test_a_name_typed_for_a_tab_never_lands_on_another,
    test_a_dragged_tab_is_the_one_that_moves,
    test_a_source_field_keeps_the_caret_when_the_source_changes_elsewhere,
]


def main():
    only = sys.argv[1:]
    app = App()
    failed = 0
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    try:
        for test in chosen:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
                try:
                    app.js(f"(() => {CLOSE_ALL})(); 0")
                except Exception:
                    app.recover()
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
