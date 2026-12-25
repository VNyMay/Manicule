import json
import os
import stat
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, Browser, centre_of, check, open_source_page, open_sources, open_think, type_into

OPENED = "JSON.stringify({ opening: window.__opening, path: S.path, building: S.building, dirty: S.dirty, timer: Boolean(S.timer), stalls: S.stalls, stale: S.stale, same: S.lastSent === S.source, pages: S.pages.length, rects: Boolean(FLOW.lastRects), resuming: FLOW.resuming, holding: FLOW.holding, on: FLOW.on, status: S.shown, toast: document.getElementById('toast').textContent })"
PILL = "(document.querySelector('#statusPill .state') || {}).textContent || ''"
TOAST = "document.getElementById('toast').hidden || document.getElementById('toast').classList.contains('leaving') ? '' : document.getElementById('toast').textContent"
SHOTS = os.environ.get("SAVING_SHOTS")


def shot(app, name):
    if not SHOTS:
        return
    import base64

    Path(SHOTS).mkdir(parents=True, exist_ok=True)
    data = app.browser.send("Page.captureScreenshot", {"format": "png"})["data"]
    (Path(SHOTS) / f"{name}.png").write_bytes(base64.b64decode(data))


def words(path):
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def lands(path, text, message, timeout=8):
    end = time.time() + timeout
    while time.time() < end:
        if text in words(path):
            return
        time.sleep(0.1)
    raise AssertionError(message)


def post(app, route, body):
    request = urllib.request.Request(app.url + route.lstrip("/"), data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(request, timeout=60).read())


def write(app, text, start="Newcomen"):
    app.caret_to_paragraph(start)
    app.browser.type(text)


def leave(app):
    app.browser.send("Page.navigate", {"url": "about:blank"})


def second(app, name, text="Other words."):
    path = app.essays / name / f"{name}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"title: {name}\n---\n\n# One\n\n{text}\n", encoding="utf-8")
    return path


def show(app, path, timeout=60):
    want = json.dumps(str(path))
    app.js(f"window.__opening = `waiting`; openPath({want}).then(() => (window.__opening = `opened`), (error) => (window.__opening = String(error))); 0")
    end = time.time() + timeout
    while time.time() < end:
        if app.js(f"Boolean(S.path === {want} && typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor && S.pages.length && !S.dirty && S.lastSent === S.source && FLOW.lastRects && !FLOW.resuming && !FLOW.holding)"):
            time.sleep(0.6)
            return
        time.sleep(0.2)
    raise AssertionError(f"{path.name} did not open: {app.js(OPENED)}")


def serve(app):
    env = dict(os.environ, ESSAY_BUILDER_DATA=str(app.data), ESSAY_BUILDER_ESSAYS=str(app.essays), MANICULE_STAMPS="off")
    app.server = subprocess.Popen(
        [sys.executable, str(ROOT / "studio" / "serve.py"), "--port", str(app.port), "--no-window", "--keep-running"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    for _ in range(120):
        try:
            urllib.request.urlopen(app.url, timeout=1)
            return
        except OSError:
            time.sleep(0.25)
    raise AssertionError("the server did not come back")


def press_toast(app, label):
    app.wait(f"[...document.querySelectorAll('#toast:not([hidden]) .toast-act')].some((b) => b.textContent === {json.dumps(label)})", 10, f"{label} to be offered")
    time.sleep(0.4)
    spot = app.js(
        f"(() => {{ const r = [...document.querySelectorAll('#toast .toast-act')].find((b) => b.textContent === {json.dumps(label)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"
    )
    app.browser.click(*spot)


def test_writing_without_a_pause_is_saved(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    began = time.time()
    count = 0
    while time.time() - began < 4:
        app.browser.type(" flow" if count else " Steady")
        count += 1
        time.sleep(0.03)
    check("Steady flow" in words(app.essay), "four seconds of writing without a pause should already be on the disk")


def test_leaving_at_once_keeps_the_last_words(app):
    app.fresh()
    other = second(app, "Second")
    write(app, " Words before home.")
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home') && !S.name", 30, "home")
    check("Words before home." in words(app.essay), "words typed just before Home should be saved")
    show(app, app.essay)
    write(app, " Words before the other one.")
    app.js(f"openPath({json.dumps(str(other))}); 0")
    app.wait("S.name.includes('Second')", 30, "the other document")
    check("Words before the other one." in words(app.essay), "words typed just before opening another document should be saved")
    check("Words before" not in words(other), "and never in the other document")
    show(app, app.essay)
    write(app, " Words before closing.")
    leave(app)
    lands(app.essay, "Words before closing.", "words typed just before closing the window should be saved")


def test_a_long_document_closes_with_its_last_words(app):
    app.fresh()
    path = second(app, "Long", "Start here. " + "\n\n".join("Many words make a long document, and this one is long enough. " * 6 for _ in range(260)))
    check(path.stat().st_size > 70000, "the document should be too big for one goodbye message")
    show(app, path, 90)
    write(app, " The very last words.", "Start here.")
    leave(app)
    lands(path, "The very last words.", "the last words of a long document should be saved when the window closes")
    check(words(path).count("Many words make") == 260 * 6, "and nothing else may change")


def test_fields_beside_the_page_are_saved_when_closing(app):
    app.fresh()
    open_sources(app)
    open_source_page(app, "allen2009")
    type_into(app, "#panel input[data-name=title]", "A title typed at the last moment")
    leave(app)
    lands(app.essay, "A title typed at the last moment", "a source edited just before closing should be saved")
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const at = FLOW.editor.state.selection.from; FLOW.editor.commands.setTextSelection({ from: at - 6, to: at }); flowNoteAdd(); })()")
    app.wait("!!document.activeElement && document.activeElement.classList.contains('note-body')", 8, "a new comment")
    app.browser.type("A thought for later")
    leave(app)
    lands(app.essay, "A thought for later", "a comment typed just before closing should be saved")


def test_a_reply_is_kept_when_closing(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const at = FLOW.editor.state.selection.from; FLOW.editor.commands.setTextSelection({ from: at - 6, to: at }); flowNoteAdd(); })()")
    app.wait("!!document.activeElement && document.activeElement.classList.contains('note-body')", 8, "a new comment")
    app.browser.type("First")
    app.js("[...NOTES.cards.values()][0].reply.focus(); 0")
    app.browser.type("An answer not sent yet")
    leave(app)
    lands(app.essay, "An answer not sent yet", "a reply typed just before closing should be saved")


def test_a_cover_line_is_kept_when_closing(app):
    app.fresh()
    app.js("openCoverFree()")
    app.wait("!!CV.page && CV.boxes.some((b) => b.kind === 'text')", 15, "the cover designer")
    app.wait("!S.dirty && !S.building && !S.timer", 40, "the cover to settle")
    app.js("cvEditText(CV.boxes.findIndex((b) => b.kind === 'text' && !/^\\{/.test(b.text))); 0")
    app.wait("!!(S.edit && S.edit.cover)", 5, "the cover line to open for writing")
    app.browser.type("Cover words")
    leave(app)
    lands(app.essay, "Cover words", "a cover line typed just before closing should be saved")


def test_a_board_card_is_kept_while_it_is_written(app):
    app.fresh()
    board = app.essay.with_name(f"{app.essay.stem}.board.json")
    open_think(app)
    app.js("thinkEdit(THINK.board.nodes.find((n) => n.kind === 'claim').id); 0")
    app.browser.type(" An idea in the middle")
    lands(board, "An idea in the middle", "a card should be saved while it is still being written", 4)
    app.browser.type(" and its end")
    leave(app)
    lands(board, "and its end", "and its last words when the window closes")


def test_the_status_never_claims_too_much(app):
    app.fresh()
    app.js(
        "window.__real = window.fetch; window.__hold = []; window.fetch = (url, init) => /api.(save|render)$/.test(String(url)) ? new Promise((go) => __hold.push(go)).then(() => __real(url, init)) : __real(url, init); 0"
    )
    write(app, " Not there yet")
    time.sleep(1.2)
    check(app.js(PILL) == "Saving", f"while a save waits the status should say Saving: {app.js(PILL)!r}")
    app.js("window.fetch = window.__real; __hold.forEach((go) => go()); 0")
    app.wait(f"({PILL}).startsWith('Saved')", 20, "the status to say Saved")
    check("Not there yet" in words(app.essay), "Saved must mean it is on the disk")
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 30, "home")


def test_a_read_only_file_says_so_and_offers_a_copy(app):
    app.fresh()
    pages = app.js("S.pages[0].url")
    os.chmod(app.essay, stat.S_IREAD)
    try:
        write(app, " Kept somewhere else.")
        app.wait(f"({PILL}) === 'Not saved'", 15, "the status to say Not saved")
        said = app.js(TOAST)
        check("Not saved. The file is read-only." in said and "Save a copy" in said, f"the reason and a way out should be shown: {said!r}")
        shot(app, "read-only")
        app.wait(f"S.pages[0].url !== {json.dumps(pages)} && !S.dirty", 20, "the pages to follow the writing")
        check(app.js(PILL) == "Not saved", "drawing the pages must not turn it into Saved")
        press_toast(app, "Save a copy")
        app.wait(f"S.path !== {json.dumps(str(app.essay))} && S.name", 20, "the copy to open")
        check("Kept somewhere else." in words(Path(app.js("S.path"))), "the copy should hold the new words")
        shot(app, "saved-copy")
    finally:
        os.chmod(app.essay, stat.S_IREAD | stat.S_IWRITE)
    show(app, app.essay)
    time.sleep(1.5)
    check("Unsaved writing" not in app.js(TOAST), "nothing should be offered again after the copy")


def test_a_killed_app_gives_the_writing_back(app):
    app.fresh()
    app.server.kill()
    app.server.wait(10)
    write(app, " Typed after the crash.")
    app.wait(f"({PILL}) === 'Not saved'", 15, "the status to say Not saved")
    app.js("['beforeunload', 'pagehide'].forEach((kind) => window.removeEventListener(kind, saveOnLeave)); 0")
    leave(app)
    time.sleep(3.2)
    serve(app)
    app.browser.go(app.url)
    app.wait("document.documentElement.classList.contains('home') && document.getElementById('toast').textContent.includes('Unsaved writing')", 20, "home to offer the writing")
    time.sleep(0.6)
    shot(app, "home-offer")
    check("Typed after the crash." not in words(app.essay), "nothing is put back before the answer")
    time.sleep(4)
    check("Unsaved writing" in app.js(TOAST), "the offer should wait for an answer")
    press_toast(app, "Open")
    app.wait("S.name && document.getElementById('toast').textContent.includes('Restore')", 30, "the document to offer it")
    time.sleep(0.6)
    shot(app, "document-offer")
    press_toast(app, "Restore")
    lands(app.essay, "Typed after the crash.", "Restore should put the words back and save them", 15)
    app.settled(60)
    app.browser.go(app.url)
    app.wait("document.readyState === 'complete' && (S.name || document.documentElement.classList.contains('home'))", 20, "the app again")
    time.sleep(2.5)
    check("Unsaved writing" not in app.js(TOAST), "an answered offer must never come back")


def test_older_writing_never_replaces_newer(app):
    app.fresh()
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 30, "home")
    source = words(app.essay)
    post(app, "/api/unsaved", {"path": str(app.essay), "source": source + "\nOlder words.\n", "at": (time.time() - 3600) * 1000})
    app.essay.write_text(source + "\nNewer words.\n", encoding="utf-8")
    app.js(f"openPath({json.dumps(str(app.essay))})")
    press_toast(app, "Restore as a copy")
    app.wait(f"S.name && S.path !== {json.dumps(str(app.essay))}", 20, "the copy to open")
    check("Older words." in words(Path(app.js("S.path"))), "the copy should hold the older writing")
    check("Newer words." in words(app.essay) and "Older words." not in words(app.essay), "the newer text must stay as it is")


def test_two_windows_share_one_app(app):
    app.fresh()
    other = second(app, "Second")
    browser = Browser()
    browser.start()
    try:
        browser.go(app.url)
        show(browser, other)
        write(app, " From the first window.")
        app.settled(60)
        lands(app.essay, "From the first window.", "the first window should still save its own document")
        browser.js("FLOW.editor.commands.focus('end'); 0")
        browser.type(" From the second window.")
        lands(other, "From the second window.", "the second window should save its own document")
        check("window." not in words(other).replace("From the second window.", ""), "no words may cross over")
        show(browser, app.essay)
        check(browser.js("S.source.includes('From the first window.')"), "the second window should open the words of the first")
        write(app, " First again.")
        lands(app.essay, "First again.", "the first window should save again")
        browser.js("(() => { S.source += '\\nSecond on the same.\\n'; schedule(); })()")
        for _ in range(50):
            if browser.js("!!document.getElementById('conflictSheet')"):
                break
            time.sleep(0.2)
        check(browser.js("!!document.getElementById('conflictSheet')"), "two windows on one document should ask, not overwrite")
        check(browser.js(PILL) == "Not saved", "and say Not saved until it is answered")
        check("First again." in words(app.essay), "the first window's words must still be there")
        app.js("goHome(); 0")
        app.wait("document.documentElement.classList.contains('home') && !S.name", 30, "home while the other window is open")
    finally:
        browser.stop()


def test_taking_words_back_in_the_other_window_is_asked_about(app):
    app.fresh()
    write(app, " One")
    lands(app.essay, " One", "the first words")
    app.settled(60)
    app.browser.type(" two")
    lands(app.essay, " One two", "the next words")
    app.settled(60)
    app.js("diskCheck = async () => {}; 0")
    browser = Browser()
    browser.start()
    try:
        browser.go(app.url)
        show(browser, app.essay)
        browser.js("(() => { S.source = S.source.replace(' One two', ' One'); schedule(); })()")
        end = time.time() + 15
        while " two" in words(app.essay) and time.time() < end:
            time.sleep(0.2)
        check(" One" in words(app.essay) and " One two" not in words(app.essay), "the second window should take its words back")
        app.browser.type("!")
        app.wait("!!document.getElementById('conflictSheet')", 15, "the question")
        check(" One two" not in words(app.essay), "the change of the second window must not vanish")
        app.browser.click(*centre_of(app, "#conflictSheet .pill.solid"))
        lands(app.essay, " One two!", "Keep both should save this window", 10)
        copies = [words(item) for item in app.folder.glob("*(other version)*.txt")]
        check(len(copies) == 1 and " One two" not in copies[0], f"and keep the other one: {len(copies)}")
    finally:
        browser.stop()


def test_a_failed_choice_is_not_called_saved(app):
    app.fresh()
    app.essay.write_text(words(app.essay) + "\nFrom elsewhere.\n", encoding="utf-8")
    write(app, " Mine as well.")
    app.wait("!!document.getElementById('conflictSheet')", 15, "the question")
    check(app.js(PILL) == "Not saved", f"an open question is not Saved: {app.js(PILL)!r}")
    shot(app, "conflict")
    app.js("window.__api = api; api = (path, body) => path === '/api/resolve' ? Promise.resolve({ error: 'The disk is full' }) : __api(path, body); 0")
    app.browser.click(*centre_of(app, "#conflictSheet .pill.solid"))
    time.sleep(0.8)
    check("The disk is full" in app.js(TOAST) and app.js(PILL) == "Not saved", f"a failed choice must say so: {app.js(TOAST)!r}")
    app.js("api = window.__api; saveNow(); 0")
    app.wait("!!document.getElementById('conflictSheet:not(.leaving)') || !!document.querySelector('#conflictSheet:not(.leaving)')", 15, "the question again")
    app.browser.click(*centre_of(app, "#conflictSheet:not(.leaving) .pill.solid"))
    lands(app.essay, "Mine as well.", "Keep both should save this version", 10)
    check(any("From elsewhere." in words(item) for item in app.folder.glob("*(other version)*.txt")), "and keep the other one")


def test_using_the_other_version_is_never_undone(app):
    app.fresh()
    app.essay.write_text(words(app.essay) + "\nTheirs to keep.\n", encoding="utf-8")
    write(app, " Mine to leave.")
    app.wait("!!document.getElementById('conflictSheet')", 15, "the question")
    app.js("clearTimeout(S.timer); S.timer = setTimeout(run, 500); 0")
    app.browser.click(*centre_of(app, "#conflictSheet .pill.ghost"))
    app.wait("S.source.includes('Theirs to keep.')", 15, "the other version on the page")
    app.settled(60)
    time.sleep(1)
    check("Theirs to keep." in words(app.essay) and "Mine to leave." not in words(app.essay), "the chosen version must stay on the disk")
    check("Theirs to keep." in app.js("S.source"), "and on the page")


def test_each_window_asks_about_its_own_document(app):
    app.fresh()
    other = second(app, "Second")
    write(app, " Only in the first.")
    app.settled(60)
    post(app, "/api/open", {"path": str(other)})
    names = app.js("api('/api/versions').then(({ versions }) => Promise.all(versions.map((item) => api('/api/version', { name: item.name })))).then((all) => all.map((item) => item.source))")
    check(names and all("Newcomen" in text for text in names), f"Version history should show this document: {[(len(text), text[:60], text[-60:]) for text in names if 'Newcomen' not in text] or names}")
    post(app, "/api/open", {"path": str(other)})
    check(app.js("api('/api/export_docx', {}).then((answer) => answer.name)") == f"{app.essay.stem}.docx", "and Export should make this document")


def test_closing_waits_when_nothing_could_be_saved(app):
    app.fresh()
    app.js("window.proofBefore = () => new Promise((done) => setTimeout(done, 3000)); window.__shut = 0; window.pywebview = { api: { minimize() {}, stay() {}, close() { window.__shut += 1; } } }; window.__api = api; api = (path, body) => path === '/api/save' ? Promise.resolve({ error: 'The disk is full' }) : __api(path, body); 0")
    write(app, " Nowhere to go.")
    app.js("nativeLeave(); 0")
    time.sleep(1.5)
    check(app.js("window.__shut") == 0 and "The disk is full" in app.js(TOAST), f"the window should stay and say why: {app.js(TOAST)!r}")
    app.js("nativeLeave(); 0")
    until = time.time() + 8
    while not app.js("window.__shut") and time.time() < until:
        time.sleep(0.1)
    check(app.js("window.__shut") == 1, f"a second press should close it anyway: {app.js('JSON.stringify({ shut: window.__shut, leaving: S.leaving, anyway: S.leaveAnyway, failed: S.saveFailed, source: S.source === savedSource })')} {app.js(TOAST)!r}")
    app.js("delete window.pywebview; api = window.__api; S.leaving = false; saveNow(); 0")
    lands(app.essay, "Nowhere to go.", "and it is saved as soon as there is room")


def test_an_older_save_never_hides_a_failed_one(app):
    app.fresh()
    app.js("window.__was = S.source; window.__old = saveStamp(); window.__api = api; api = (path, body) => ['/api/save', '/api/render'].includes(path) ? Promise.resolve({ error: 'The disk is full', unsaved: 'The disk is full' }) : __api(path, body); 0")
    write(app, " Newest words.")
    app.wait("S.saveFailed === 'The disk is full'", 8, "the failed save")
    app.js("saveLanded(S.path, window.__was, S.rev, window.__old); 0")
    seen = app.js("({ failed: S.saveFailed, pill: saveTruth('ok'), toast: document.getElementById('toast').textContent })")
    check(seen["failed"] and seen["pill"] == "unsaved" and seen["toast"] != "Saved", f"an older save that arrives late must not say Saved: {seen}")
    app.js("api = window.__api; saveNow(); 0")
    lands(app.essay, "Newest words.", "and the newest words are saved as soon as there is room")
    app.wait("!S.saveFailed && saveTruth('ok') !== 'unsaved'", 10, "Saved again")


def test_a_late_reload_never_takes_you_back(app):
    slow = "window.__api = window.__api || api; api = async (path, body) => { const answer = await __api(path, body); if (path === '/api/open' && String((body || {}).path) === %s) await sleep(2500); return answer; }; diskCheck(); 0"
    for leaving in ("another", "home"):
        app.fresh()
        other = second(app, "Second", "Words of the second one.")
        app.essay.write_text(words(app.essay) + "\nFrom elsewhere.\n", encoding="utf-8")
        app.js(slow % json.dumps(str(app.essay)))
        time.sleep(1)
        app.js(f"openPath({json.dumps(str(other))}); 0" if leaving == "another" else "goHome(); 0")
        app.wait("S.path.endsWith('Second.txt')" if leaving == "another" else "document.documentElement.classList.contains('home')", 15, leaving)
        time.sleep(3.5)
        if leaving == "home":
            check(app.js("document.documentElement.classList.contains('home') && !S.name"), "a late reload must not throw you out of Home")
            continue
        check(app.js("S.path.endsWith('Second.txt') && FLOW.editor.state.doc.textContent.includes('Words of the second one.')"), f"a late reload must not bring the old document back: {app.js(OPENED)}")
        check(app.js("api('/api/export_docx', {}).then((answer) => answer.name)") == "Second.docx", "and Export should make the document on the screen")
        app.js("FLOW.editor.commands.focus('end'); 0")
        app.browser.type(" Typed after.")
        lands(other, "Typed after.", "and it keeps saving")
    check(app.js("api = window.__api || api, true") and app.errors() == "[]", f"page errors: {app.errors()}")


def test_a_slow_start_never_takes_you_back(app):
    app.fresh()
    other = second(app, "Second", "Words of the second one.")
    slow = "(() => { const real = window.fetch; let first = true; window.fetch = async (...args) => { const answer = await real(...args); if (String(args[0]) === '/api/state' && first) { first = false; await new Promise((done) => setTimeout(done, 5000)); window.__late = true; } return answer; }; })()"
    script = app.browser.send("Page.addScriptToEvaluateOnNewDocument", {"source": slow})["identifier"]
    try:
        app.browser.go(app.url)
        app.wait("document.readyState === 'complete' && typeof openPath === 'function' && typeof flowLoad === 'function'", 20, "the scripts")
        app.js(f"openPath({json.dumps(str(other))}); 0")
        app.wait("S.path.endsWith('Second.txt')", 15, "the document")
        app.wait("window.__late === true", 15, "the late answer")
        time.sleep(1.5)
        check(app.js("S.path.endsWith('Second.txt') && FLOW.editor.state.doc.textContent.includes('Words of the second one.')"), f"a late start must not bring the old document back: {app.js(OPENED)}")
    finally:
        app.browser.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": script})


def test_undo_right_after_a_save_is_saved(app):
    app.fresh()
    app.js("window.__was = S.source; S.source += '\\nPassing words.\\n'; saveNow(); S.source = window.__was; schedule(5000); 0")
    time.sleep(1.5)
    check("Passing words." not in words(app.essay), "taking words back during a save should be saved too")
    app.js("clearTimeout(S.timer); schedule(0); 0")
    app.settled()


def test_a_board_that_cannot_be_saved_says_so(app):
    app.fresh()
    open_think(app)
    app.js(
        "window.__real = window.fetch; window.fetch = (url, init) => String(url).includes('board_save') ? Promise.resolve(new Response('{\"error\":\"The disk is full\"}')) : __real(url, init); thinkSave(); 0"
    )
    app.wait("THINK.failed > 0", 5, "the board save to fail")
    check(app.js("saveTruth('ok')") == "unsaved", "the status must not say Saved for a board that is not")
    app.js("window.fetch = window.__real; 0")
    app.wait("!THINK.failed && saveTruth('ok') === 'ok'", 12, "the board to be saved again")


TESTS = [
    test_writing_without_a_pause_is_saved,
    test_leaving_at_once_keeps_the_last_words,
    test_a_long_document_closes_with_its_last_words,
    test_fields_beside_the_page_are_saved_when_closing,
    test_a_reply_is_kept_when_closing,
    test_a_cover_line_is_kept_when_closing,
    test_a_board_card_is_kept_while_it_is_written,
    test_the_status_never_claims_too_much,
    test_a_read_only_file_says_so_and_offers_a_copy,
    test_a_killed_app_gives_the_writing_back,
    test_older_writing_never_replaces_newer,
    test_two_windows_share_one_app,
    test_taking_words_back_in_the_other_window_is_asked_about,
    test_a_failed_choice_is_not_called_saved,
    test_using_the_other_version_is_never_undone,
    test_each_window_asks_about_its_own_document,
    test_closing_waits_when_nothing_could_be_saved,
    test_an_older_save_never_hides_a_failed_one,
    test_a_late_reload_never_takes_you_back,
    test_a_slow_start_never_takes_you_back,
    test_undo_right_after_a_save_is_saved,
    test_a_board_that_cannot_be_saved_says_so,
]


def main():
    names = sys.argv[1:]
    app = App()
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            if names and not any(name in test.__name__ for name in names):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
                if app.server.poll() is not None:
                    serve(app)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
