import json
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from e2e import App, check
from test_write_trust import lengthen

SPOT = "(() => { const at = FLOW.editor.state.selection.from; const top = document.querySelector('#scroll').getBoundingClientRect().top; return { at, y: Math.round(FLOW.editor.view.coordsAtPos(at).top - top), pages: S.pages.length, rects: Boolean(FLOW.lastRects), seen: !FLOW.holding && getComputedStyle(FLOW.zoomer).opacity === '1', drawn: S.lastSent === S.source }; })()"
MIDDLE = """(() => {
  const doc = FLOW.editor.state.doc;
  let at = 0;
  doc.forEach((node, offset) => { if (!at && offset > doc.content.size * 0.6 && node.type.name === 'paragraph' && node.textContent.length > 60) at = offset + 5; });
  FLOW.editor.commands.setTextSelection(at);
  FLOW.editor.view.focus();
  const scroll = document.querySelector('#scroll');
  scroll.scrollTop += FLOW.editor.view.coordsAtPos(at).top - scroll.getBoundingClientRect().top - 300;
  return at;
})()"""


def block(app, *routes):
    app.browser.send("Network.enable")
    app.browser.send("Network.setBlockedURLs", {"urls": [f"*{route}*" for route in routes]})


def leave_in_the_middle(app):
    app.fresh()
    app.js(MIDDLE)
    time.sleep(1)
    before = app.js(SPOT)
    end = time.time() + 20
    while time.time() < end and not list((app.data / "drawn").rglob("drawn.json")):
        time.sleep(0.3)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    time.sleep(0.8)
    return before


def reopen(app):
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait(f"S.path && S.path.endsWith({json.dumps(app.essay.name)}) && !document.documentElement.classList.contains('home') && !FLOW.resuming && !FLOW.holding", 20, "the text to show")


def test_an_opened_essay_shows_its_last_drawing_at_once(app):
    before = leave_in_the_middle(app)
    check(list((app.data / "drawn").rglob("drawn.json")), "the last drawing should be kept on disk")
    block(app, "/api/render")
    try:
        reopen(app)
        app.wait("Boolean(FLOW.lastRects) && S.pages.length > 0", 5, "the kept pages without drawing again")
        now = app.js(SPOT)
        loaded = app.js("Promise.all(S.pages.map((page) => fetch(page.url).then((answer) => answer.ok))).then((all) => all.every(Boolean))")
    finally:
        block(app)
    check(loaded, "every kept page picture should load")
    check(now["pages"] == before["pages"] and now["at"] == before["at"], f"the kept drawing should be the same essay at the same place: {before} {now}")
    check(abs(now["y"] - before["y"]) <= 3, f"the text should sit where it was left: {before} {now}")
    app.js("schedule(0)")
    app.settled(60)
    check(app.js(SPOT)["pages"] == before["pages"], "drawing again should agree with the kept pages")


def test_the_text_never_waits_for_the_pages(app):
    before = leave_in_the_middle(app)
    block(app, "/api/render", "/api/drawn")
    try:
        app.js(f"openPath({json.dumps(str(app.essay))}); 0")
        app.wait("S.path && !document.documentElement.classList.contains('home') && !FLOW.holding", 4, "the text while no page is drawn")
        time.sleep(1.5)
        early = app.js(SPOT)
    finally:
        block(app)
    check(early["pages"] == 0 and early["seen"], f"the text should show before the pages: {early}")
    check(early["at"] == before["at"] and abs(early["y"] - before["y"]) <= 3, f"the text should open where it was left: {before} {early}")
    time.sleep(1.8)
    app.js("schedule(0)")
    app.settled(60)
    late = app.js(SPOT)
    check(late["pages"] == before["pages"] and abs(late["y"] - early["y"]) <= 3, f"the text must not jump when the pages arrive: {early} {late}")


def test_a_changed_file_never_shows_an_old_drawing(app):
    leave_in_the_middle(app)
    head, mark, rest = app.essay.read_text(encoding="utf-8").partition("\n# ")
    title, line, body = rest.partition("\n")
    app.essay.write_text(f"{head}{mark}{title}{line}\nA line from another program.\n{body}", encoding="utf-8")
    block(app, "/api/render")
    try:
        reopen(app)
        time.sleep(1.2)
        now = app.js(SPOT)
        text = app.js("FLOW.editor.state.doc.textContent.includes('A line from another program')")
    finally:
        block(app)
    check(text and now["pages"] == 0, f"a changed file must be drawn again, not shown from before: {now}")


def test_kept_drawings_stay_small_and_survive_damage(_):
    import drawn

    was = drawn.MOST, drawn.ROOM
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        shelf = drawn.Drawn(folder / "drawn")
        pages = folder / "d1.pdf"
        pages.write_bytes(b"%PDF-1.7\n" + b"y" * 1000 + b"\n%%EOF\n")
        result = {"pages": [{"w": 1, "h": 1}]}

        def keep(name, text="one"):
            key = drawn.mark_of(f"{name}{text}")
            (folder / drawn.picture_name(key, 144)).write_bytes(drawn.FIRST + b"x" * 1000 + drawn.LAST)
            shelf.later(name, text, result, [key], [[1, 1, ""]], 144, pages)
            check(shelf.keep(), "the drawing should be kept")

        def picture():
            found = shelf.find("essay 4", "two")
            return found["home"] / drawn.picture_name(found["keys"][0], found["dpi"])

        try:
            drawn.MOST = 3
            for number in range(5):
                keep(f"essay {number}")
                os.utime(shelf.home(f"essay {number}"), (number + 1, number + 1))
            check(len(list((folder / "drawn").iterdir())) == 3, "only the newest drawings should stay")
            check(shelf.find("essay 4", "one") and not shelf.find("essay 0", "one"), "the oldest should go first")
            check(shelf.find("essay 4", "two") is None, "other text must not match")
            keep("essay 4", "two")
            check(len(list(shelf.home("essay 4").glob("*.png"))) == 1, "pictures of the older text should go")
            next(shelf.home("essay 4").glob("*.png")).unlink()
            check(shelf.find("essay 4", "two"), "a missing picture is drawn again from the kept pages")
            next(shelf.home("essay 4").glob("*.pdf")).unlink()
            check(shelf.find("essay 4", "two") is None, "missing pages mean no kept drawing")
            keep("essay 4", "two")
            (shelf.home("essay 4") / "drawn.json").write_text("{", encoding="utf-8")
            check(shelf.find("essay 4", "two") is None, "a damaged file means no kept drawing")
            keep("essay 4", "two")
            page = next(shelf.home("essay 4").glob("*.png"))
            page.unlink()
            page.write_bytes(bytes(1000))
            check(not drawn.whole(picture()), "a picture a crash left empty is known as broken")
            keep("essay 4", "two")
            check(drawn.whole(picture()), "drawing again should mend the empty picture")
            sheets = next(shelf.home("essay 4").glob("*.pdf"))
            sheets.unlink()
            sheets.write_bytes(bytes(1000))
            check(shelf.find("essay 4", "two") is None, "pages a crash left empty mean no kept drawing")
            keep("essay 4", "two")
            check(shelf.find("essay 4", "two"), "drawing again should mend the empty pages")
        finally:
            drawn.MOST, drawn.ROOM = was


def test_a_deleted_document_leaves_no_page_pictures(app):
    app.fresh()
    shelf = app.data / "drawn"
    folder = app.essays / "Private"
    folder.mkdir(parents=True, exist_ok=True)
    gone = []
    for name in ("One", "Two"):
        file = folder / f"{name}.txt"
        file.write_text(f"title: {name}\ncover: no\n---\n\nPrivate words.\n", encoding="utf-8")
        before = {item.name for item in shelf.iterdir()} if shelf.is_dir() else set()
        app.js(f"openPath({json.dumps(str(file))}); 0")
        app.wait(f"S.name === {json.dumps(file.name)} && S.pages.length > 0", 20, "the private document")
        end = time.time() + 20
        while time.time() < end and not [item for item in shelf.iterdir() if item.name not in before and (item / "drawn.json").is_file()]:
            time.sleep(0.3)
        gone += [item for item in shelf.iterdir() if item.name not in before]
    check(len(gone) == 2, f"both documents should have kept drawings: {gone}")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait(f"S.name === {json.dumps(app.essay.name)}", 20, "the other essay")
    app.settled(60)
    said = app.js(f"fetch('/api/trash', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: JSON.stringify({{ path: {json.dumps(str(folder / 'One.txt'))} }}) }}).then((answer) => answer.text())")
    check(not (folder / "One.txt").exists() and not gone[0].exists(), f"the page pictures should go with the document: {said[:200]}")
    said = app.js(f"fetch('/api/files_trash', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: JSON.stringify({{ paths: [{json.dumps(str(folder))}] }}) }}).then((answer) => answer.text())")
    check(not folder.exists() and not gone[1].exists(), f"and with the folder it was in: {said[:200]}")


def test_many_openings_at_once_all_answer(app):
    app.fresh()
    paths = [str(app.essay)]
    for name in ("Second", "Third", "Fourth"):
        file = app.essays / name / f"{name}.txt"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(f"title: {name}\n---\n\n# One\n\nOther words.\n", encoding="utf-8")
        paths.append(str(file))
    said = app.js(f"""(async () => {{
      const paths = {json.dumps(paths)};
      const post = (route, body) => fetch(route, {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: JSON.stringify(body) }}).then((answer) => answer.json());
      const bad = [];
      for (let turn = 0; turn < 25; turn += 1) {{
        const states = await Promise.all(paths.map((path) => post('/api/open', {{ path }})));
        states.forEach((state, at) => {{ if (state.path !== paths[at]) bad.push(state.error || state.path); }});
      }}
      return bad;
    }})()""")
    check(not said, f"{len(said)} of 100 openings failed: {said[:3]}")
    kept = json.loads((app.data / "recent.json").read_text(encoding="utf-8"))
    check(set(paths) <= set(kept), f"every opened document should be in the recent list: {kept}")


def test_two_quick_openings_end_in_the_last_one(app):
    app.fresh()
    other = app.essays / "Second" / "Second.txt"
    other.parent.mkdir(parents=True, exist_ok=True)
    other.write_text("title: Second\n---\n\n# One\n\nOther words.\n", encoding="utf-8")
    first, second = json.dumps(str(app.essay)), json.dumps(str(other))
    for wait in (0, 15, 40, 80, 150, 300):
        app.js(f"openPath({second}).then(() => new Promise((done) => setTimeout(done, {wait}))).then(() => openPath({first})).then(() => (window.__at = {wait} + 1)); 0")
        app.wait(f"window.__at === {wait} + 1", 30, "both openings")
        time.sleep(0.5)
        check(app.js(f"S.path === {first} && FLOW.editor.state.doc.textContent.includes('Newcomen')"), f"the last opened essay should be on screen after {wait} ms, not {app.js('S.name')}")
    app.settled(60)


def test_the_server_answers_with_the_essay_it_opened(app):
    app.fresh()
    other = app.essays / "Second" / "Second.txt"
    other.parent.mkdir(parents=True, exist_ok=True)
    other.write_text("title: Second\n---\n\n# One\n\nOther words.\n", encoding="utf-8")
    first, second = json.dumps(str(app.essay)), json.dumps(str(other))
    wrong = app.js(f"""(async () => {{
      const post = (route, body) => fetch(route, {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: JSON.stringify(body) }}).then((answer) => answer.json());
      let wrong = 0;
      for (let turn = 0; turn < 25; turn += 1) {{
        const late = [0, 1, 2, 3].map(() => post('/api/words', {{ of: {second}, path: {second}, source: 'a' }}));
        const state = await post('/api/open', {{ path: {first} }});
        await Promise.all(late);
        if (state.path !== {first}) wrong += 1;
      }}
      for (let turn = 0; turn < 8; turn += 1) {{
        const late = [0, 1, 2, 3].map(() => post('/api/words', {{ of: {second}, path: {second}, source: 'a' }}));
        const state = await post('/api/new', {{}});
        await Promise.all(late);
        if (!state.path || state.path === {second} || state.path === {first}) wrong += 1;
      }}
      return wrong;
    }})()""")
    check(wrong == 0, f"{wrong} of 33 openings answered with another essay")


HOLD_DRAWN = """(() => {
  const real = window.fetch;
  window.__sent = [];
  window.__held = 0;
  let open;
  const gate = new Promise((done) => (open = done));
  window.__release = () => open();
  window.fetch = async (...args) => {
    const route = String(args[0].url || args[0]);
    if (route.includes('/api/render')) window.__sent.push(JSON.parse(args[1].body).source);
    const answer = real(...args);
    if (route.includes('/api/drawn') && !window.__held) {
      window.__held = 1;
      await gate;
    }
    return answer;
  };
  return 0;
})()"""


def test_a_late_answer_never_writes_old_words_over_newer_ones(app):
    app.fresh()
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    path = json.dumps(str(app.essay))
    text = app.essay.read_text(encoding="utf-8")
    fresh = text.replace("# Introduction", "# Introduction\n\nWritten on another computer.", 1)
    try:
        app.js(HOLD_DRAWN)
        app.js(f"openPath({path}); 0")
        app.wait("window.__held === 1 && S.name", 20, "the first opening to ask for its kept pages")
        app.js("goHome(); 0")
        app.wait("document.documentElement.classList.contains('home')", 20, "Home again")
        app.essay.write_text(fresh, encoding="utf-8")
        app.js(f"openPath({path}); 0")
        app.wait("S.source.includes('Written on another computer.')", 20, "the newer text to open")
        app.js("window.__sent.length = 0; window.__release(); 0")
        end = time.time() + 6
        while time.time() < end:
            check("Written on another computer." in app.essay.read_text(encoding="utf-8"), "the old text was written over the newer file")
            time.sleep(0.05)
        old = app.js("window.__sent.filter((source) => !source.includes('Written on another computer.')).length")
        check(old == 0, f"{old} drawings were asked with the old text")
    finally:
        app.essay.write_text(text, encoding="utf-8")
        app.browser.go(app.url)


def test_words_typed_before_the_kept_pages_come_are_drawn_and_saved(app):
    app.fresh()
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    app.js(HOLD_DRAWN)
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait("window.__held === 1 && FLOW.editor && FLOW.editor.state.doc.textContent.includes('Newcomen')", 20, "the text on screen")
    time.sleep(1.5)
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" quickwords")
    app.wait("S.source.includes('quickwords')", 10, "the typed words")
    app.js("window.__sent.length = 0; window.__release(); 0")
    app.wait("window.__sent.length > 0", 20, "a drawing")
    check(app.js("window.__sent.every((source) => source.includes('quickwords'))"), "a drawing was asked and saved without the words typed meanwhile")
    app.settled(60)
    check("quickwords" in app.essay.read_text(encoding="utf-8"), "the typed words are not in the file")
    app.browser.go(app.url)


def test_late_page_pictures_stay_with_their_own_document(app):
    from PIL import Image

    app.fresh()
    text = "title: Twin\n---\n\n# One\n\nThe same words in both.\n\n![Plot](plot.png)\n\nMore of the same words.\n"
    twins = []
    for name, colour in (("Left twin", "red"), ("Right twin", "blue")):
        file = app.essays / name / "Twin.txt"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")
        Image.new("RGB", (400, 300), colour).save(file.parent / "plot.png")
        twins.append(json.dumps(str(file)))
    app.js("""(() => {
      const real = window.loadImage;
      let open;
      const gate = new Promise((done) => (open = done));
      window.__hold = true;
      window.__waits = 0;
      window.__let = () => open();
      window.loadImage = (url) => {
        if (!window.__hold) return real(url);
        window.__waits += 1;
        return gate.then(() => real(url));
      };
      return 0;
    })()""")
    try:
        app.js(f"openPath({twins[0]}); 0")
        app.wait("window.__waits > 0", 60, "the pages of the first twin to be on their way")
        app.js("window.__hold = false; goHome(); 0")
        app.wait("document.documentElement.classList.contains('home')", 20, "Home")
        app.js(f"openPath({twins[1]}); 0")
        app.wait(f"S.path === {twins[1]} && S.pages.length > 0 && !S.dirty", 60, "the second twin with its pages")
        app.settled(60)
        look = "JSON.stringify([S.path, S.pages.map((page) => page.url), S.regions])"
        before = app.js(look)
        app.js("window.__let(); 0")
        time.sleep(1.5)
        check(app.js(look) == before, "the pages of the first document took the place of the second one's")
    finally:
        app.browser.go(app.url)


def test_slow_drawing_waits_longer_between_draws(app):
    app.fresh()
    times = app.js("[0, 900, 3000, 30000].map((took) => { S.drawTook = took; return drawPause(); })")
    check(times == [450, 450, 1200, 2000], f"the pause before drawing should follow the speed of the computer: {times}")


WATCH_DRAWS = """(() => { const real = window.api; window.__answers = []; window.api = async (route, body) => {
  const answer = await real(route, body); if (route === '/api/render') window.__answers.push(answer.dropped ? 'dropped' : answer.pages ? 'pages' : JSON.stringify(answer).slice(0, 200)); return answer; }; return 0; })()"""


def test_words_typed_during_a_drawing_stop_it_and_are_drawn_next(app):
    app.fresh()
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    lengthen(app.essay, 9000)
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait("S.pages.length > 15", 60, "the long essay")
    app.settled(120)
    app.js(WATCH_DRAWS)
    app.caret_to_paragraph("Newcomen")
    typed = 0
    while typed < 6 and app.js("window.__answers.indexOf('dropped')") < 0:
        typed += 1
        app.browser.type(f" first{typed}")
        app.wait("S.building", 20, "a drawing to start")
        app.browser.type(f" second{typed}")
        app.wait("!S.building", 60, "the answer")
    app.settled(120)
    answers = app.js("window.__answers")
    check("dropped" in answers, f"newer words should stop the drawing of the older ones: {answers}")
    check(answers[-1] == "pages" and set(answers) == {"dropped", "pages"}, f"and be drawn next: {answers}")
    check(app.js("S.lastSent === S.source && !S.stalls && !S.saveFailed && !document.querySelector('.modal, .toast')"), "nothing about it should reach the writer")
    text = app.essay.read_text(encoding="utf-8")
    check(all(f"first{number} second{number}" in text for number in range(1, typed + 1)), "every word should be in the file")
    check(app.js("S.words") == app.js("api('/api/words', { source: S.source, path: S.path }).then((got) => got.words)"), "the count should be the one of the last words")
    app.browser.go(app.url)


STEP_ASIDE = """(() => { const real = window.fetch; window.__cards = 0; window.fetch = (route, options) => {
  if (String(route).endsWith('/api/first_page') && String(options && options.body).includes('Unseen.txt') && (window.__cards += 1) < 3) return Promise.resolve(new Response('{"later": true}', { headers: { 'Content-Type': 'application/json' } }));
  return real(route, options); }; })()"""


def test_a_card_that_stepped_aside_gets_its_picture_later(app):
    app.fresh()
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "Home")
    file, recent = app.essays / "Unseen.txt", app.data / "recent.json"
    file.write_text("title: Unseen\ncover: no\n---\n\n# One\n\nWords for the card.\n", encoding="utf-8")
    before = recent.read_text(encoding="utf-8")
    recent.write_text(json.dumps([str(app.essay), str(file)]), encoding="utf-8")
    script = app.browser.send("Page.addScriptToEvaluateOnNewDocument", {"source": STEP_ASIDE})["identifier"]
    try:
        app.browser.go(app.url)
        app.wait("[...document.querySelectorAll('#recent button.sheet.stacked')].some((card) => card.dataset.path.endsWith('Unseen.txt') && card.querySelector('img'))", 40, "the picture of the card")
        check(app.js("window.__cards") >= 3, "the card should ask again after it stepped aside")
    finally:
        app.browser.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": script})
        file.unlink(missing_ok=True)
        recent.write_text(before, encoding="utf-8")
        app.browser.go(app.url)


TESTS = [
    test_kept_drawings_stay_small_and_survive_damage,
    test_an_opened_essay_shows_its_last_drawing_at_once,
    test_the_text_never_waits_for_the_pages,
    test_a_changed_file_never_shows_an_old_drawing,
    test_a_deleted_document_leaves_no_page_pictures,
    test_many_openings_at_once_all_answer,
    test_two_quick_openings_end_in_the_last_one,
    test_the_server_answers_with_the_essay_it_opened,
    test_a_late_answer_never_writes_old_words_over_newer_ones,
    test_words_typed_before_the_kept_pages_come_are_drawn_and_saved,
    test_late_page_pictures_stay_with_their_own_document,
    test_words_typed_during_a_drawing_stop_it_and_are_drawn_next,
    test_a_card_that_stepped_aside_gets_its_picture_later,
    test_slow_drawing_waits_longer_between_draws,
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
