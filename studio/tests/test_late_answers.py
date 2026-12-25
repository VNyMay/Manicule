import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e2e import ROOT, App, check  # noqa: E402
from hands import click, key  # noqa: E402

sys.path[:0] = [str(ROOT / "studio"), str(ROOT / "engine")]
import record  # noqa: E402

LATE = "title: Late\n---\n\n# Late\n\nWords of the other document.\n"
COPY = {"open": True, "source": LATE, "name": "Late copy.txt", "path": "Late copy.txt", "made": "Late copy.txt", "rev": ""}
HOLD = """(() => {
  window.__api = window.__api || api;
  window.__settle = window.__settle || settle;
  settle = window.__settle;
  Object.assign(window, { __route: ROUTE, __fake: FAKE, __held: false, __go: null, __asked: [] });
  api = async function (path, ...rest) {
    __asked.push(path);
    if (path !== window.__route) return __api(path, ...rest);
    window.__route = '';
    const fake = window.__fake;
    const answer = fake === null ? await __api(path, ...rest) : fake;
    window.__held = true;
    await new Promise((go) => { window.__go = go; });
    return answer;
  };
  return 0;
})()"""


def written(app, title, first, later):
    path = app.essays / f"{title}.txt"
    text = f"title: {title}\n---\n\n# {title}\n\n{first}\n"
    longer = f"{text}\n{later}\n"
    path.write_text(longer, encoding="utf-8")
    clock = record.CLOCK
    try:
        for moment, kind, said in ((1700000000, "open", text), (1700000300, "type", longer)):
            record.CLOCK = lambda moment=moment: float(moment)
            record.append(path, {"kind": kind, "words": len(said.split()), "delta": 1, "detail": {"text": said}})
    finally:
        record.CLOCK = clock
    return path


def opened(app, path):
    app.js(f"openPath({json.dumps(str(path))}); 0")
    app.wait(f"(S.path || '').endsWith({json.dumps(path.name)}) && FLOW.on && FLOW.editor.state.doc.textContent.includes({json.dumps(path.stem)}) && !FLOW.placing", 20, f"{path.stem} to open")
    app.settled(60)


def pair(app):
    return written(app, "Rivers", "Rivers carry grain.", "Boats carried coal and wool."), written(app, "Clouds", "Clouds carry rain.", "Winds pushed them over the hills.")


def hold(app, route, fake=None):
    app.js(HOLD.replace("ROUTE", json.dumps(route)).replace("FAKE", json.dumps(fake)))


def release(app):
    app.js("window.__go(true); 0")
    time.sleep(0.8)


def proof(app):
    app.js("modeSet('proof'); 0")
    app.wait("modeNow() === 'proof' && !!document.querySelector('#proof .pb-go') && !document.documentElement.classList.contains('mode-in')", 15, "Proof")


def test_playback_belongs_to_the_document_on_the_page(app):
    app.fresh()
    first, second = pair(app)
    opened(app, first)
    proof(app)
    hold(app, "/api/record_story")
    click(app, "document.querySelector('#proof .pb-go')")
    app.wait("window.__held", 10, "the answer for Rivers")
    key(app, "Escape")
    app.wait("modeNow() === 'write'", 10, "Write again")
    opened(app, second)
    proof(app)
    release(app)
    check(not app.js("Boolean(PB.root)"), f"a late answer opened Playback over Clouds with: {app.js('PB.root && pbText()')!r}")
    opened(app, first)
    proof(app)
    hold(app, "/api/record_story")
    click(app, "document.querySelector('#proof .pb-go')")
    app.wait("window.__held", 10, "the answer for Rivers")
    opened(app, second)
    proof(app)
    click(app, "document.querySelector('#proof .pb-go')")
    app.wait("Boolean(PB.root)", 10, "Playback of Clouds while the answer for Rivers is still on its way")
    release(app)
    app.js("pbPlay(false); pbSeek(PB.axis.end); 0")
    time.sleep(0.8)
    said = app.js("pbText()")
    check(said and "Clouds" in said and "Rivers" not in said, f"Playback of Clouds shows {said!r}")


def after_the_switch(app, cases):
    app.fresh()
    first, second = pair(app)
    kept = {path: path.read_bytes() for path in (first, second)}
    wrong = []
    for name, start, route, fake in cases:
        for path, words in kept.items():
            path.write_bytes(words)
        opened(app, first)
        hold(app, route, fake)
        app.js(f"window.__got = null; {start}; 0")
        app.wait("window.__held", 15, f"the request of {name}")
        opened(app, second)
        app.js("window.__before = S.source; 0")
        release(app)
        seen = app.js("({ path: (S.path || '').split(/[\\\\/]/).pop(), same: S.source === __before, history: Boolean(HIST.root), check: JSON.stringify(CHECK.data || null).includes('Late'), got: __got })")
        if seen != {"path": second.name, "same": True, "history": False, "check": False, "got": None}:
            wrong.append(f"{name}: {seen}")
        app.js("closeHistory(); if (CHECK.open) checkClose(); 0")
    check(not wrong, "late answers changed the next document: " + "; ".join(wrong))


def test_a_late_copy_never_takes_the_place_of_the_next_document(app):
    after_the_switch(
        app,
        [
            ("Restore in history", "histRestore({ name: 'x' })", "/api/version_restore", {"source": LATE, "rev": "", "versions": []}),
            ("Copy in history", "histCopy({ name: 'x' })", "/api/version_copy", COPY),
            ("Make a copy", "makeCopy()", "/api/copy", COPY),
            ("Save a copy", "saveCopy()", "/api/save_copy", COPY),
            ("Restore unsaved writing", f"keptRestore(S.path, {{ newer: true, at: 1, source: {json.dumps(LATE)} }})", "/api/restore_copy", COPY),
        ],
    )


def test_a_late_answer_never_opens_in_the_next_document(app):
    found = {"findings": [{"level": "error", "text": "Late", "line": 1}], "tasks": [], "criteria": [], "ticks": []}
    after_the_switch(
        app,
        [
            ("Open to add reflections", "pdOpenDoc()", "/api/process_doc", COPY),
            ("Version history", "openHistory()", "/api/versions", {"versions": []}),
            ("Check", "checkOpen()", "/api/check", found),
            ("A picture", "upload(new File(['x'], 'late.png')).then((path) => { window.__got = path; })", "/api/upload", {"path": "assets/late.png"}),
        ],
    )


def test_waiting_work_never_moves_to_the_next_document(app):
    app.fresh()
    first, second = pair(app)
    app.js("window.showSaveFilePicker = undefined; 0")
    cases = [
        ("Export", "exportAs('pdf')", "/api/export"),
        ("Copy in history", "histCopy({ name: 'x' })", "/api/version_copy"),
        ("Make a copy", "makeCopy()", "/api/copy"),
        ("Open to add reflections", "pdOpenDoc()", "/api/process_doc"),
        ("Export of the writing record", "PD.node = document.createElement('div'); PD.parts = {}; pdExport()", "/api/process_export"),
    ]
    wrong = []
    for name, start, route in cases:
        opened(app, first)
        hold(app, route, {"error": "Late"})
        app.js(f"settle = () => new Promise((go) => {{ window.__held = true; window.__go = go; }}); {start}; 0")
        app.wait("window.__held", 10, f"{name} to wait for the pages")
        app.js("settle = window.__settle; window.__first = window.__go; 0")
        opened(app, second)
        app.js("window.__first(true); 0")
        time.sleep(0.8)
        if app.js(f"__asked.includes({json.dumps(route)})"):
            wrong.append(name)
            app.js("window.__go(true); 0")
            time.sleep(0.4)
        app.js("PD.node = null; 0")
    check(not wrong, f"work asked for in one document went on in the next one: {', '.join(wrong)}")


def test_a_quote_lands_on_the_board_of_its_own_document(app):
    app.fresh()
    first, second = pair(app)
    opened(app, first)
    hold(app, "/api/source_quote", {"id": "late"})
    app.js("window.__fetch = window.__fetch || fetch; window.__saved = []; fetch = (path, ...rest) => { if (path === '/api/board_save') __saved.push(JSON.parse(rest[0].body).path); return __fetch(path, ...rest); }; srcPeekQuote('someone', 'Words of the other document.'); 0")
    app.wait("window.__held", 10, "the quote to be sent")
    opened(app, second)
    release(app)
    saved = app.js("__saved")
    check(all(Path(path).name == first.name for path in saved), f"the quote from {first.name} went to {saved}")


def test_a_picture_for_a_closed_cover_is_thrown_away(app):
    app.fresh()
    app.settled(60)
    app.js("openCoverFree(); 0")
    app.wait("CV.mode === 'page' && !!CV.boxes.length", 15, "the cover designer")
    time.sleep(1)
    hold(app, "/api/upload", {"path": "assets/late.png"})
    app.js("window.__choose = chooseFiles; chooseFiles = async () => [new File(['x'], 'late.png')]; cvAddImage(); 0")
    app.wait("window.__held", 10, "the picture to be sent")
    app.js("cvExitPage(); 0")
    time.sleep(0.8)
    app.js("window.__before = S.source; 0")
    release(app)
    check(app.js("S.source === __before && !S.source.includes('late.png')"), "a picture that came after the cover designer was closed changed the cover")


TESTS = [
    test_playback_belongs_to_the_document_on_the_page,
    test_a_late_copy_never_takes_the_place_of_the_next_document,
    test_a_late_answer_never_opens_in_the_next_document,
    test_waiting_work_never_moves_to_the_next_document,
    test_a_quote_lands_on_the_board_of_its_own_document,
    test_a_picture_for_a_closed_cover_is_thrown_away,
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
                print(f"  FAIL  {test.__name__}  ({time.time() - started:.1f}s)  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
