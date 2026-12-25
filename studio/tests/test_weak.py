import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from e2e import App, check
from test_opening import block
from e2e import right_click
from test_write_trust import lengthen

SHOTS = "performance.getEntriesByType('resource').filter((item) => item.name.includes('/pages/')).map((item) => item.name.split('/').pop())"
DRAWS = "performance.getEntriesByType('resource').filter((item) => item.name.endsWith('/api/render')).length"
SEEN = """(() => {
  const view = document.querySelector('#scroll').getBoundingClientRect();
  const inside = (node) => { const box = node.getBoundingClientRect(); return box.width > 0 && box.bottom > view.top && box.top < view.bottom; };
  const parts = FLOW.on ? [...document.querySelectorAll('.pg-band, .fb-crop')] : [...document.querySelectorAll('#pages > .page > img')];
  const shown = parts.filter(inside);
  return { shown: shown.length, blank: shown.filter((node) => (node.tagName === 'IMG' ? !node.complete || !node.naturalWidth : !node.style.backgroundImage)).length };
})()"""


def long_essay(app, words=9000):
    app.fresh()
    lengthen(app.essay, words)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    time.sleep(0.8)


def reopen(app):
    app.js(f"performance.clearResourceTimings(); performance.setResourceTimingBufferSize(4000); openPath({json.dumps(str(app.essay))}); 0")
    app.wait(f"S.path && S.path.endsWith({json.dumps(app.essay.name)}) && !document.documentElement.classList.contains('home')", 30, "the essay to open")


def test_pages_show_after_the_pictures_near_the_view_only(app):
    long_essay(app)
    app.js("(() => { window.__at = null; const base = flowAfterRender; flowAfterRender = function () { if (!__at && S.pages.length) __at = " + SHOTS + ".length; return base.apply(this, arguments); }; return 0; })()")
    reopen(app)
    app.settled(180)
    pages, first = app.js("[S.pages.length, __at]")
    check(pages > 15, f"the test document should be long: {pages} pages")
    check(first <= pages / 2, f"the pages should show once the pictures near the view are there, not all of them: {first} of {pages}")
    now = app.js(SEEN)
    check(now["shown"] and not now["blank"], f"nothing in view may stay without its picture: {now}")
    app.wait("S.pages.every((page) => SHOTS.have.has(page.url))", 60, "the other pictures to follow")
    app.wait("document.querySelectorAll('.pg-band').length > 0 && [...document.querySelectorAll('.pg-band, .fb-crop')].every((node) => node.style.backgroundImage)", 10, "every part to have its picture")
    app.js("flowShow(false); 0")
    app.wait("!FLOW.on && [...document.querySelectorAll('#pages > .page > img')].every((image) => image.complete && image.naturalWidth)", 10, "every page of Print view")
    app.js("flowShow(true); 0")
    app.wait("FLOW.on", 5, "Edit")


def test_a_letter_asks_only_for_pictures_that_changed(app):
    long_essay(app)
    reopen(app)
    app.settled(180)
    app.wait("S.pages.every((page) => SHOTS.have.has(page.url))", 60, "every picture")
    app.caret_to_paragraph("Newcomen")
    before = app.js("S.pages.map((page) => page.url)")
    app.js("performance.clearResourceTimings(); 0")
    sent = app.js("S.lastSent")
    app.browser.press_text("x")
    app.wait(f"S.lastSent !== {json.dumps(sent)}", 60, "the pages to follow")
    app.settled(120)
    changed = app.js(f"S.pages.filter((page) => !{json.dumps(before)}.includes(page.url)).length")
    time.sleep(2.5)
    asked = app.js(SHOTS)
    check(len(asked) <= changed, f"a letter that changed {changed} pages should not load {len(asked)} pictures")


def test_jumping_far_shows_the_pages_there(app):
    long_essay(app)
    reopen(app)
    app.settled(180)
    app.js("document.querySelector('#scroll').scrollTop = 1e6; 0")
    app.wait(f"(() => {{ const now = {SEEN}; return now.shown > 0 && now.blank === 0; }})()", 5, "the pictures at the end of the document")


def kept_at_home(app):
    app.fresh()
    end = time.time() + 30
    while time.time() < end and not list((app.data / "drawn").rglob("drawn.json")):
        time.sleep(0.3)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    time.sleep(0.8)


def test_an_unchanged_essay_is_not_drawn_again(app):
    kept_at_home(app)
    reopen(app)
    app.settled(30)
    time.sleep(3)
    check(app.js(DRAWS) == 0, f"an essay that was drawn before should not be drawn again: {app.js(DRAWS)} drawings")
    check(app.js("S.pages.length > 3 && !S.dirty && !S.building"), "its pages should be there and calm")
    app.caret_to_paragraph("Newcomen")
    sent = app.js("S.lastSent")
    app.browser.press_text("x")
    app.wait(f"S.lastSent !== {json.dumps(sent)}", 60, "the pages to follow the first letter")
    app.settled(60)
    check(app.js(DRAWS) >= 1, "a letter should be drawn")


def test_a_picture_changed_outside_is_drawn_again(app):
    kept_at_home(app)
    images = app.folder / "images"
    shutil.copyfile(images / "manchester.jpg", images / "coalbrookdale.jpg")
    reopen(app)
    app.wait(f"{DRAWS} > 0", 20, "the changed picture to be drawn")
    app.settled(60)


def test_another_day_or_version_is_drawn_again(_):
    import drawn
    from lib.identity import identity

    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        shelf = drawn.Drawn(folder / "drawn")
        pages, picture = folder / "p.pdf", folder / "used.csv"
        pages.write_bytes(b"%PDF-1.7\npages\n%%EOF\n")
        picture.write_text("1,2", encoding="utf-8")
        facts, wanted = picture.stat(), folder / "wanted.csv"
        uses = [[str(picture), identity(picture)], [str(wanted), identity(wanted)]]
        put = lambda result: (shelf.later("essay", "text", result, [], [], 144, pages, ["v1", "monday"], uses), shelf.keep())
        same = lambda made: shelf.find("essay", "text", made)["same"]
        put({"pages": []})
        check(same(["v1", "monday"]), "nothing changed, so it is the same drawing")
        check(not same(["v2", "monday"]) and not same(["v1", "tuesday"]) and not same(None), "another version or another day is not the same drawing")
        put({"pages": [], "warnings": ["the font could not be loaded"]})
        check(not same(["v1", "monday"]), "a drawing with a warning is made again")
        wanted.write_text("9", encoding="utf-8")
        check(shelf.find("essay", "text", ["v1", "monday"]) is None, "a file that was missing and is there now makes the kept pages old")
        wanted.unlink()
        check(shelf.find("essay", "text", ["v1", "monday"]), "and they are right again without it")
        picture.write_text("1,3", encoding="utf-8")
        os.utime(picture, ns=(facts.st_atime_ns, facts.st_mtime_ns + 1000))
        check(shelf.find("essay", "text", ["v1", "monday"]) is None, "a changed file makes the kept pages old")
        picture.unlink()
        check(shelf.find("essay", "text", ["v1", "monday"]) is None, "a missing file makes the kept pages old")


COUNT = """(() => { window.__n = {}; const count = (name, owner, key) => { const base = owner[key]; if (base.__counted) return; owner[key] = function () { __n[name] = (__n[name] || 0) + 1; return base.apply(this, arguments); }; owner[key].__counted = true; };
  count('updates', FLOW.editor.view, 'updateState'); count('fits', window, 'flowFitPagesNow'); count('numbers', window, 'flowHeadingNumbers'); return 0; })()"""


def typed(app, text):
    app.js("window.__n = {}; 0")
    for char in text:
        app.browser.press_text(char)
        time.sleep(0.12)
    return app.js("__n")


def test_a_letter_costs_one_small_update(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js(COUNT)
    typed(app, "warm")
    time.sleep(0.5)
    seen = typed(app, "x")
    check(seen.get("updates", 0) <= 1, f"one letter should update the editor once: {seen}")
    check(not seen.get("fits"), f"a letter that moves no line should not fit the pages again: {seen}")
    check(not seen.get("numbers"), f"a letter in a paragraph should not number the headings again: {seen}")


GAPS = "FLOW.gaps.filter((gap) => gap.el.isConnected).map((gap) => [gap.kind, Math.round(gap.el.getBoundingClientRect().height)])"
MARKS = "[...document.querySelectorAll('.flow-doc .hnum, .flow-doc .ref-entry, .flow-doc [dir=rtl]')].map((el) => [el.className, el.textContent.slice(0, 20), Math.round(el.getBoundingClientRect().top)])"


def test_new_lines_and_numbers_stay_right_while_typing(app):
    app.fresh()
    for start, text in (("Newcomen", " and a few more words that run on until the paragraph needs at least one more line on the page than it had before"), ("The evidence supports", "x")):
        app.caret_to_paragraph(start)
        typed(app, text[:60])
        app.browser.type(text[60:])
        time.sleep(0.4)
        now = app.js(f"[{GAPS}, {MARKS}]")
        app.js("flowRenumber(); flowFitPages(true); 0")
        time.sleep(0.3)
        again = app.js(f"[{GAPS}, {MARKS}]")
        check(now == again, f"typing at {start} should leave the page gaps and numbers as a full pass does")
    app.js("(() => { let at = 0; FLOW.editor.state.doc.forEach((node, offset) => { if (!at && offset && node.type.name === 'heading' && node.attrs.level === 1) at = offset + node.nodeSize; }); FLOW.editor.view.dispatch(FLOW.editor.state.tr.insert(at, FLOW.editor.schema.nodes.heading.create({ level: 1 }, FLOW.editor.schema.text('Extra')))); return 0; })()")
    time.sleep(0.4)
    numbers = app.js("[...document.querySelectorAll('.flow-doc .hnum')].map((el) => el.textContent)")
    check(len(set(numbers)) == len(numbers) and numbers[:2] == ["1", "2"], f"a new heading should number the ones after it: {numbers}")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" \u0645\u0631\u062d\u0628\u0627")
    app.browser.key("Enter")
    app.browser.type("\u0645\u0631\u062d\u0628\u0627")
    time.sleep(0.4)
    check(app.js("[...document.querySelectorAll('.flow-doc [dir=rtl]')].some((el) => el.textContent === '\u0645\u0631\u062d\u0628\u0627')"), "an Arabic line should turn to the right as soon as it is typed")


def test_the_server_starts_without_the_whole_parser(_):
    root = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory() as folder:
        env = dict(os.environ, ESSAY_BUILDER_DATA=folder, ESSAY_BUILDER_ESSAYS=folder, MANICULE_HOME=folder, MANICULE_STAMPS="off")
        code = "import sys; sys.path[:0] = ['studio', 'engine']; import serve; from lib import setup; setup.python_packages(); print([name for name in ('lib.parse', 'lib.kits', 'pymupdf', 'PIL', 'docx') if name in sys.modules])"
        said = subprocess.run([sys.executable, "-c", code], cwd=root, env=env, capture_output=True, text=True, timeout=60)
    check(said.stdout.strip() == "[]", f"these should load when they are needed, not at the start: {said.stdout} {said.stderr[-300:]}")


def test_every_package_of_the_kits_is_checked(_):
    from lib import setup
    from lib.kits import KIT_PIP

    missing = [item for item in KIT_PIP if item not in setup.PYTHON]
    check(not missing, f"setup should know the packages the kits need: {missing}")


WATCH_SPELL = "(() => { const worker = spellWorker(); const base = worker.postMessage; window.__asked = []; worker.postMessage = function (data) { __asked.push(data); return base.apply(this, arguments); }; return 0; })()"
SPELL_MENU = "[...document.querySelectorAll('.menu.ctx-menu .menu-label')].map((el) => el.textContent)"


def spell_ready(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.words'); localStorage.setItem('studio.smart', '0'); spellPick('auto'); SPELL.skipped.clear(); 0")
    app.wait("SPELL.known.size > 50 && !spellBusy()", 30, "the spelling check")
    app.js(WATCH_SPELL)


def test_a_word_in_the_making_is_never_sent(app):
    spell_ready(app)
    app.js("(() => { let at = 0; FLOW.editor.state.doc.forEach((node, offset) => { if (!at && node.type.name === 'paragraph' && node.textContent.startsWith('Newcomen')) at = offset + 1; }); const text = FLOW.editor.state.doc.nodeAt(at - 1).textContent; FLOW.editor.commands.setTextSelection(at + text.indexOf(' ', 40) + 1); FLOW.editor.commands.focus(); return 0; })()")
    app.browser.type("quite")
    time.sleep(0.8)
    asked = app.js("__asked.filter((data) => data.kind === 'check').flatMap((data) => data.words)")
    check(not asked, f"letters typed right before a word should not be checked one by one: {asked}")
    app.browser.type(" ")
    app.wait("SPELL.known.has('quite')", 10, "the finished word to be checked")


def test_suggestions_are_made_for_the_word_in_question_only(app):
    spell_ready(app)
    app.caret_to_paragraph("Newcomen")
    app.browser.key("Enter")
    app.browser.type("We recieve the goverment report becuase of it ")
    app.wait("[...document.querySelectorAll('.flow-doc .sp-miss')].length === 3 && !spellBusy()", 20, "three marks")
    time.sleep(0.6)
    check(app.js("__asked.filter((data) => data.kind === 'hurry').length") == 0, "marked words should wait with their suggestions")
    app.browser.key("ArrowLeft", 2)
    app.browser.key("ArrowLeft", 2)
    app.browser.key("ArrowLeft", 2)
    app.wait("(SPELL.known.get('becuase').gb || []).includes('because')", 5, "the suggestions for the word at the caret")
    spot = app.js("(() => { const el = [...document.querySelectorAll('.flow-doc .sp-miss')].find((node) => node.textContent === 'goverment'); el.scrollIntoView({ block: 'center' }); const box = el.getBoundingClientRect(); return [box.left + box.width / 2, box.top + box.height / 2]; })()")
    time.sleep(0.4)
    app.js("(() => { window.__menu = null; document.addEventListener('contextmenu', () => { __menu = document.querySelectorAll('.menu.ctx-menu').length; }, { once: true }); return 0; })()")
    right_click(app, *spot)
    app.wait("document.querySelectorAll('.menu.ctx-menu').length === 1", 2, "the menu")
    app.wait(f"{SPELL_MENU}[0] === 'government'", 5, "the suggestion in the open menu")
    shown = app.js(SPELL_MENU)
    check("Add to dictionary" in shown and "Cut" in shown and len([item for item in shown if item == "Cut"]) == 1, f"the menu should be whole: {shown}")
    app.browser.key("Escape")


def test_node_rests_with_the_print_engine(_):
    import build
    from lib import cdp

    essay = Path(__file__).resolve().parent / "demo" / "Demo Essay" / "Industrial Revolution Essay.txt"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        build.studio_build(essay, essay.read_text(encoding="utf-8"), Path(folder) / "out.pdf")
        node = build.WORKER.process
        build.WORKER.rest()
        check(build.WORKER.process is None and node.poll() is not None, "Node should stop when the print engine rests")
        again = build.studio_build(essay, essay.read_text(encoding="utf-8"), Path(folder) / "again.pdf")
        check(again.get("pages"), "drawing should start both again")
    cdp.SESSION.stop()
    build.WORKER.rest()


def test_pictures_of_the_shown_pages_outlive_newer_drawings(app):
    long_essay(app, 3000)
    app.js("SHOTS.typed = 1e12; 0")
    reopen(app)
    app.settled(120)
    found = app.js("""(async () => {
      const page = S.pages[S.pages.length - 1].url;
      const drawn = SHOTS.have.has(page);
      for (let turn = 1; turn < 6; turn += 1) await api('/api/render', { source: `${S.source.trimEnd()}\\n\\nA line that is thrown away, number ${turn}.\\n`, dpi: 144, path: S.path, page: PING_ID, rev: S.rev, stamp: saveStamp(), shown: S.drawing });
      const answer = await fetch(page);
      return { drawn, ok: answer.ok, kind: answer.headers.get('Content-Type') };
    })()""")
    app.js("SHOTS.typed = 0; 0")
    check(not found["drawn"], "the last page should not have its picture yet, or this test proves nothing")
    check(found["ok"] and found["kind"] == "image/png", f"a page on the screen must keep its picture while newer drawings are thrown away: {found}")


def test_a_lost_picture_is_drawn_again(app):
    long_essay(app, 3000)
    app.js("SHOTS.typed = 1e12; 0")
    reopen(app)
    app.settled(120)
    app.js("performance.clearResourceTimings(); window.__first = S.pages[S.pages.length - 1].url; S.pages[S.pages.length - 1].url = '/pages/r0-p0-144.png'; SHOTS.typed = 0; shotsFor(S.pages, 0); 0")
    app.wait(f"{DRAWS} >= 1", 30, "a new drawing after a picture did not come")
    app.settled(60)
    app.wait("S.pages.every((page) => SHOTS.have.has(page.url))", 60, "every picture")
    time.sleep(3)
    check(app.js(DRAWS) <= 2, f"one lost picture should not draw again and again: {app.js(DRAWS)}")


def test_a_changed_linked_file_never_shows_the_old_pages(app):
    kept_at_home(app)
    table = app.folder / "data" / "population.csv"
    table.write_text(table.read_text(encoding="utf-8").replace("8.9", "9.8"), encoding="utf-8")
    block(app, "/api/render")
    try:
        reopen(app)
        app.wait("!FLOW.holding", 10, "the text")
        time.sleep(1.5)
        check(app.js("S.pages.length") == 0, "pages with the old numbers must not show, not even for a moment")
    finally:
        block(app)
    app.js("schedule(0)")
    app.settled(60)
    check(app.js("fetch('/api/peek_page', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{\"page\": 0}' }).then((answer) => answer.ok)"), "the new pages should be there")


def test_page_pictures_of_closed_essays_leave_the_working_folder(app):
    app.fresh()
    work = next(Path(tempfile.gettempdir()).glob(f"essay-studio-{app.server.pid}-*"))
    others = {item.name for item in work.glob("d*.pdf")}
    essays = []
    for number in range(6):
        file = app.essays / f"Short {number}" / f"Short {number}.txt"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"title: Short {number}\n---\n\n# One\n\nWords of essay number {number}.\n", encoding="utf-8")
        essays.append(file)
    for turn in range(2):
        for file in essays:
            app.js(f"openPath({json.dumps(str(file))}); 0")
            app.wait(f"S.path === {json.dumps(str(file))}", 20, "the essay")
            app.settled(60)
            home = time.time() + 8
            while turn == 0 and time.time() < home and len(list((app.data / "drawn").rglob("drawn.json"))) < essays.index(file) + 1:
                time.sleep(0.3)
    left = sorted(item.name for item in work.glob("d*.pdf") if item.name not in others)
    check(1 <= len(left) <= 2, f"only the essay on the screen may keep pages in the working folder: {left}")
    check(app.js("Promise.all(S.pages.map((page) => fetch(page.url).then((answer) => answer.ok))).then((all) => all.length > 0 && all.every(Boolean))"), "the essay on the screen keeps its pictures")


def test_a_fit_in_pieces_is_always_finished(app):
    long_essay(app, 6000)
    reopen(app)
    app.settled(180)
    block(app, "/api/render")
    try:
        app.caret_to_paragraph("In 1801")
        app.js(COUNT)
        app.js("window.__pieces = 0; const later = flowFitLater; flowFitLater = function () { if (FLOW.spillRange) __pieces += 1; return later.apply(this, arguments); }; 0")
        app.browser.type(" and a few more words that run on until the paragraph needs at least one more line on the page than it had before, and then another one too")
        app.wait("!FLOW.fitQueued && !FLOW.spillRange", 10, "every piece to be fitted")
        time.sleep(0.5)
        now = app.js(GAPS)
        app.js("flowFitPages(); 0")
        time.sleep(0.4)
        again = app.js(GAPS)
        worst = max((abs(a[1] - b[1]) for a, b in zip(now, again)), default=0)
        check(len(now) == len(again) and worst <= 2, f"the page gaps should be whole once the pieces are done, the worst is {worst} px off")
    finally:
        block(app)


TESTS = [
    test_pages_show_after_the_pictures_near_the_view_only,
    test_a_letter_asks_only_for_pictures_that_changed,
    test_jumping_far_shows_the_pages_there,
    test_an_unchanged_essay_is_not_drawn_again,
    test_a_picture_changed_outside_is_drawn_again,
    test_another_day_or_version_is_drawn_again,
    test_a_letter_costs_one_small_update,
    test_new_lines_and_numbers_stay_right_while_typing,
    test_the_server_starts_without_the_whole_parser,
    test_every_package_of_the_kits_is_checked,
    test_a_word_in_the_making_is_never_sent,
    test_suggestions_are_made_for_the_word_in_question_only,
    test_node_rests_with_the_print_engine,
    test_pictures_of_the_shown_pages_outlive_newer_drawings,
    test_a_lost_picture_is_drawn_again,
    test_a_changed_linked_file_never_shows_the_old_pages,
    test_page_pictures_of_closed_essays_leave_the_working_folder,
    test_a_fit_in_pieces_is_always_finished,
]


def main():
    wanted = sys.argv[1:]
    picked = [test for test in TESTS if not wanted or any(word in test.__name__ for word in wanted)]
    app = App()
    failed = 0
    try:
        for test in picked:
            try:
                test(app)
                print(f"pass {test.__name__}", flush=True)
            except Exception as error:
                failed += 1
                print(f"FAIL {test.__name__}: {error}", flush=True)
    finally:
        app.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
