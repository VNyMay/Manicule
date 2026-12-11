import json
import os
import shutil
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent
TEMP = Path(tempfile.mkdtemp(prefix="manicule-share-names-")).resolve()
DATA = TEMP / "data"
ESSAYS = TEMP / "essays"
DATA.mkdir()
ESSAYS.mkdir()
for key in [key for key in os.environ if key.startswith(("MANICULE_", "ESSAY_BUILDER_"))]:
    os.environ.pop(key)
os.environ["MANICULE_DATA"] = str(DATA)
os.environ["MANICULE_ESSAYS"] = str(ESSAYS)
sys.path.insert(0, str(STUDIO))
sys.path.insert(0, str(HERE))

import anchor  # noqa: E402
import ebfile  # noqa: E402
import record  # noqa: E402
import serve  # noqa: E402

APOSTROPHE = chr(0x2019)
BODY = "subject:\ncover: no\ncontents: no\n---\n\n# Introduction\n\nThe firm grew slowly.\n"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def made(folder, stem, title):
    essay = folder / f"{stem}.txt"
    essay.write_text(f"title: {title}\n{BODY}", encoding="utf-8")
    record.append(essay, {"kind": "open", "words": 0, "delta": 0, "detail": {"text": essay.read_text(encoding="utf-8")}})
    record.append(essay, {"kind": "type", "words": 4, "delta": 21, "detail": None})
    record.append(essay, {"kind": "paste", "words": 9, "delta": 40, "detail": {"chars": 40}})
    essay.with_name(f"{stem}.board.json").write_text('{"version": 1, "nodes": [], "inbox": []}', encoding="utf-8")
    evidence = essay.with_name(f"{stem}.evidence")
    evidence.mkdir()
    (evidence / "e1.json").write_text('{"id": "e1"}', encoding="utf-8")
    return essay


def files_of(essay):
    stem = essay.stem
    names = [f"{stem}.txt", f"{stem}.board.json", f"{stem}.record.jsonl", f"{stem}.evidence/e1.json"]
    return {name.replace(stem, "*", 1): (essay.parent / name).read_bytes() for name in names if (essay.parent / name).is_file()}


def fresh_folder(name):
    folder = ESSAYS / name
    folder.mkdir()
    return folder


def test_untitled_takes_the_title_and_never_overwrites():
    folder = fresh_folder("one")
    older = made(folder, "Business Management IA", "Old draft")
    older_files = files_of(older)
    untitled = made(folder, "Untitled document", "Business Management IA")
    ebfile.pack(untitled, untitled.with_suffix(".manicule"))
    shared = untitled.with_suffix(".manicule").read_bytes()
    before = files_of(untitled)
    head = record.verify(record.path_for(untitled))["head"]
    (DATA / "prefs.json").write_text(json.dumps({"studio.where": json.dumps({str(untitled): {"pos": 4}}), "studio.theme": "ink"}), encoding="utf-8")
    (DATA / "exports.json").write_text(json.dumps({"links": {str(untitled): "x.pdf", f"{untitled}#docx": "y.docx"}, "folder": ""}), encoding="utf-8")
    serve.STATE.open(untitled)
    target = folder / "Business Management IA 2.txt"
    check(serve.STATE.path == target, f"the untitled document should take a free name from its title, got {serve.STATE.path}")
    check(files_of(older) == older_files, "the older document with the same name must stay byte for byte")
    check(files_of(target) == before, "the document and every sidecar should move together, unchanged")
    check(not any(item.exists() for item in [untitled, untitled.with_suffix(".manicule"), *ebfile.sidecars(untitled).values()]), "nothing should stay behind under the old name")
    check(target.with_suffix(".manicule").read_bytes() == shared and ebfile.verify(target.with_suffix(".manicule"))["ok"], "an earlier share next to it should move along, byte for byte, and still verify")
    state = record.verify(record.path_for(target))
    check(state["ok"] and state["head"] == head, f"the writing record should still verify with the same head: {state}")
    shot = serve.STATE.snapshot()
    check(shot["path"] == str(target) and shot.get("retitled") == [[str(untitled), str(target)]], f"the snapshot should tell the editor about the rename: {shot.get('retitled')}")
    check("retitled" not in serve.STATE.snapshot(), "the rename should be reported once")
    prefs = json.loads((DATA / "prefs.json").read_text(encoding="utf-8"))
    check(json.loads(prefs["studio.where"]) == {str(target): {"pos": 4}} and prefs["studio.theme"] == "ink", f"saved places should follow the rename: {prefs}")
    links = json.loads((DATA / "exports.json").read_text(encoding="utf-8"))["links"]
    check(links == {str(target): "x.pdf", f"{target}#docx": "y.docx"}, f"export links should follow the rename: {links}")
    check(str(target) in serve.STATE.stored() and str(untitled) not in serve.STATE.stored(), "recent documents should follow the rename")
    count = state["count"]
    record.append(target, {"kind": "type", "words": 6, "delta": 9, "detail": None})
    check(record.verify(record.path_for(target))["ok"] and record.verify(record.path_for(target))["count"] == count + 1, "writing after the rename should extend the same chain")
    share = TEMP / "share.manicule"
    ebfile.pack(target, share)
    check(ebfile.verify(share)["ok"], f"a share sealed after the rename should verify: {ebfile.verify(share)}")
    serve.STATE.open(target)
    check(serve.STATE.path == target and "retitled" not in serve.STATE.snapshot(), "a named document should not be renamed again")


def test_names_that_stay():
    folder = fresh_folder("two")
    cases = {
        "Untitled document 3": "Untitled document",
        "Essay": "A real title",
        "Untitled document 4": "CON",
        "Untitled document 5": "",
    }
    for stem, title in cases.items():
        essay = made(folder, stem, title)
        serve.STATE.open(essay)
        check(serve.STATE.path == essay and essay.is_file(), f"{stem} titled {title!r} should keep its name, got {serve.STATE.path}")
    outside = TEMP / "outside"
    outside.mkdir()
    lone = made(outside, "Untitled document", "Somewhere else")
    serve.STATE.open(lone)
    check(serve.STATE.path == lone, "a document outside the documents folder should never be renamed")
    odd = made(folder, "Untitled document 6", "Costs: wages/prices? *2026*")
    serve.STATE.open(odd)
    check(serve.STATE.path == folder / "Costs wagesprices 2026.txt", f"characters a file name cannot hold should be left out: {serve.STATE.path}")
    serve.STATE.path = None


def test_free_name_skips_every_taken_sidecar():
    folder = fresh_folder("three")
    (folder / "Tides.record.jsonl").write_text("orphan\n", encoding="utf-8")
    (folder / "Tides 2.manicule").write_bytes(b"share")
    (folder / "Tides 3.evidence").mkdir()
    untitled = made(folder, "Untitled document", "Tides")
    serve.STATE.open(untitled)
    check(serve.STATE.path == folder / "Tides 4.txt", f"a name whose record, share or evidence already exists is taken: {serve.STATE.path}")
    check((folder / "Tides.record.jsonl").read_text(encoding="utf-8") == "orphan\n" and (folder / "Tides 2.manicule").read_bytes() == b"share", "existing files must stay as they were")
    serve.STATE.path = None


def test_a_failed_move_puts_everything_back():
    folder = fresh_folder("four")
    untitled = made(folder, "Untitled document", "Rollback")
    before = files_of(untitled)
    real = serve.os.rename
    calls = []

    def flaky(old, new):
        calls.append((old, new))
        if len(calls) == 3:
            raise PermissionError("in use")
        return real(old, new)

    serve.os.rename = flaky
    try:
        moved = serve.STATE.retitle(untitled)
    finally:
        serve.os.rename = real
    check(moved is None, f"a failed move should give up, got {moved}")
    check(files_of(untitled) == before, "every file should be back under its old name, unchanged")
    check(not list(folder.glob("Rollback*")), f"no half-moved files should remain: {list(folder.glob('Rollback*'))}")
    check(record.verify(record.path_for(untitled))["ok"], "the record should still verify after a rollback")


def post(base, route, body):
    request = urllib.request.Request(base + route.lstrip("/"), json.dumps(body).encode("utf-8"), {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        return json.loads(error.read())


def test_leaving_renames_and_share_goes_where_chosen():
    folder = fresh_folder("five")
    untitled = made(folder, "Untitled document", "Untitled document")
    serve.STATE.snapshot()
    server, base = serve.create(str(untitled), watching=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        check(serve.STATE.path == untitled, "a document still called Untitled should open as it is")
        untitled.write_text(untitled.read_text(encoding="utf-8").replace("title: Untitled document", "title: Market Research"), encoding="utf-8")
        closed = post(base, "/api/close", {})
        target = folder / "Market Research.txt"
        check(closed.get("retitled") == [[str(untitled), str(target)]] and target.is_file() and not untitled.exists(), f"going home should name the file after its title: {closed.get('retitled')}")
        check(record.verify(record.path_for(target))["ok"], "the record should verify after the rename")
        opened = post(base, "/api/open", {"path": str(target)})
        check(opened["path"] == str(target), f"the renamed document should open: {opened.get('path')}")
        nowhere = post(base, "/api/export_target", {"kind": "manicule"})
        check(nowhere["path"] == "" and nowhere["exists"] is False, f"no share yet: {nowhere}")
        out = TEMP / "shared"
        out.mkdir()
        answer = post(base, "/api/eb_export", {"path": str(target), "target": str(out / "Market Research")})
        made_file = out / "Market Research.manicule"
        check(answer.get("path") == str(made_file) and made_file.is_file(), f"the share should be written where the user chose: {answer}")
        check(not target.with_suffix(".manicule").exists(), "nothing should be written next to the document")
        check(ebfile.verify(made_file)["ok"], f"the chosen share should verify: {ebfile.verify(made_file)}")
        check(ebfile.title(made_file) == "Market Research", f"the share should carry the title: {ebfile.title(made_file)}")
        last = post(base, "/api/export_target", {"kind": "manicule"})
        check(last["path"] == str(made_file.resolve()) and last["exists"] is True, f"the last share should be remembered for next time: {last}")
        again = post(base, "/api/eb_export", {"path": str(target), "target": str(made_file)})
        check(again.get("path") == str(made_file) and ebfile.verify(made_file)["ok"], "sharing again to the same file should replace it with a fresh seal")
        relative = post(base, "/api/eb_export", {"path": str(target), "target": "Market Research.manicule"})
        missing = post(base, "/api/eb_export", {"path": str(target), "target": str(TEMP / "no such folder" / "x.manicule")})
        check("error" in relative and "error" in missing, f"a target without a real folder should be refused: {relative} / {missing}")
        plain = post(base, "/api/eb_export", {"path": str(target)})
        check(plain.get("path") == str(target.with_suffix(".manicule")), f"without a target the old default should still work: {plain}")
        check(record.verify(record.path_for(target))["ok"], "sealing should keep the chain valid")
    finally:
        server.shutdown()
        server.server_close()
        serve.STATE.path = None


def paste(essay, text, words, ops=True, chars=True, cite=None):
    detail = {}
    if chars:
        detail["chars"] = len(text)
    if ops:
        detail["ops"] = [[0, 0, text, 40, 0, 1]]
    if cite:
        detail["ref"] = cite
    return record.append(essay, {"kind": "paste", "words": words, "delta": len(text), "detail": detail})


def test_tiny_pastes_are_not_uncited_pastes():
    folder = fresh_folder("six")
    essay = folder / "Pastes.txt"
    essay.write_text("title: Pastes\n---\n", encoding="utf-8")
    long_text = "High wages and cheap coal made machines worth building."
    record.append(essay, {"kind": "open", "words": 0, "delta": 0, "detail": {"text": essay.read_text(encoding="utf-8")}})
    record.append(essay, {"kind": "type", "words": 30, "delta": 200, "detail": None})
    paste(essay, APOSTROPHE, 30)
    paste(essay, "abc", 30)
    paste(essay, "?!...;;!?", 30)
    record.append(essay, {"kind": "paste", "words": 30, "delta": 1, "detail": None})
    paste(essay, long_text, 40)
    paste(essay, long_text, 50)
    paste(essay, APOSTROPHE, 50)
    record.append(essay, {"kind": "cite", "words": 51, "delta": 0, "detail": {"ref": "allen2009"}})
    raw = record.path_for(essay).read_bytes()
    found = record.summary(essay)
    check(found["pastes"] == 2 and found["cited"] == 1, f"only the two real pastes should count, the last one cited: {found['pastes']}, {found['cited']}")
    check([(mark["chars"], mark["cited"]) for mark in found["marks"]] == [(len(long_text), False), (len(long_text), True)], f"chart marks and session badges: {found['marks']}")
    check(found["pasted"] == 2 * len(long_text) and found["typed"] == 200 + 1 + 3 + 9 + 1 + 1, f"tiny pastes should count as typing: {found['typed']}, {found['pasted']}")
    hows = [step[5] for step in record.story(essay)["steps"]]
    check(hows.count("p") == 1 and hows.count("c") == 1, f"playback should only name the two real pastes: {hows}")
    check(record.path_for(essay).read_bytes() == raw and record.verify(record.path_for(essay))["ok"], "the raw record must stay untouched")
    events = [event for event in record.events(raw.decode("utf-8")) if event["kind"] == "paste"]
    check(len(events) == 7 and events[0]["detail"]["chars"] == 1 and events[0]["detail"]["ops"][0][2] == APOSTROPHE, "the tiny paste events stay in the record as written")
    check(record.slight({"kind": "paste", "delta": 3, "detail": {"chars": 3}}), "three characters is a tiny paste")
    check(not record.slight({"kind": "paste", "delta": 4, "detail": {"chars": 4, "ops": [[0, 0, "abcd", 0, 0, 1]]}}), "four letters is a real paste")
    check(not record.slight({"kind": "paste", "delta": 12, "detail": {"chars": 12}}), "a longer paste with no text kept is a real paste")
    check(not record.slight({"kind": "type", "delta": 1}), "typing is never a paste")


def test_rename_moves_a_waiting_timestamp():
    folder = fresh_folder("seven")
    untitled = made(folder, "Untitled document", "Harbour Walls")
    kept = (anchor.ENABLED, anchor.AUTO)
    anchor.ENABLED, anchor.AUTO = True, False
    try:
        anchor.nudge(untitled, "close")
        moved = serve.STATE.retitle(untitled)
        check(moved is not None and str(moved) in anchor.WANT and str(untitled) not in anchor.WANT, f"a waiting timestamp should follow the renamed document: {list(anchor.WANT)}")
    finally:
        anchor.WANT.clear()
        anchor.ENABLED, anchor.AUTO = kept
        serve.STATE.path = None


def test_received_file_shows_its_seal_and_is_never_written():
    folder = fresh_folder("eight")
    writer = made(folder, "Harbour", "Harbour")
    good = TEMP / "From a friend.manicule"
    ebfile.pack(writer, good)
    bent = TEMP / "Bent.manicule"
    with zipfile.ZipFile(good) as source, zipfile.ZipFile(bent, "w") as copy:
        for info in source.infolist():
            data = source.read(info.filename)
            copy.writestr(info, data.replace(b"slowly", b"QUICKLY") if info.filename == "essay.txt" else data)
    server, base = serve.create(str(writer), watching=False)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        before = record.path_for(writer).read_bytes()
        refused = post(base, "/api/record_event", {"kind": "milestone", "words": 9, "detail": {"sealed": "x" * 64}, "path": str(writer)})
        check(refused.get("ok") is False and record.path_for(writer).read_bytes() == before, f"the app must refuse milestone events from the page: {refused}")
        shown = post(base, "/api/record", {})
        check(shown.get("received") is None, "the writer's own document is not a received file")
        opened = post(base, "/api/open", {"path": str(good)})
        landed = Path(opened["path"])
        log = record.path_for(landed).read_bytes()
        for kind in ("open", "type", "close"):
            post(base, "/api/record_event", {"kind": kind, "words": 40, "delta": 10, "detail": None, "path": str(landed)})
        check(record.path_for(landed).read_bytes() == log, "a reviewer's opens and typing must never write into the writer's record")
        shown = post(base, "/api/record", {})
        check(shown["received"] and shown["received"]["verify"]["ok"] and shown["received"]["name"] == good.name, f"a received file should show its seal result: {shown.get('received')}")
        again = post(base, "/api/eb_export", {"path": str(landed), "target": str(TEMP / "Again.manicule")})
        check("error" in again and not (TEMP / "Again.manicule").exists() and record.path_for(landed).read_bytes() == log, f"a received file must not be sealed again: {again}")
        opened = post(base, "/api/open", {"path": str(bent)})
        shown = post(base, "/api/record", {})
        check(shown["received"] and not shown["received"]["verify"]["ok"] and "edited after it was sealed" in " ".join(shown["received"]["verify"]["reasons"]), f"a broken seal must be reported: {shown.get('received')}")
    finally:
        server.shutdown()
        server.server_close()
        serve.STATE.path = None


ESSAY_TESTS = [
    test_untitled_takes_the_title_and_never_overwrites,
    test_names_that_stay,
    test_free_name_skips_every_taken_sidecar,
    test_a_failed_move_puts_everything_back,
    test_leaving_renames_and_share_goes_where_chosen,
    test_tiny_pastes_are_not_uncited_pastes,
    test_rename_moves_a_waiting_timestamp,
    test_received_file_shows_its_seal_and_is_never_written,
]


def app_share_asks_where_and_uses_the_title(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    title = app.js("headerValue('title')")
    app.js("openProof()")
    app.wait("!!document.querySelector('#proof .pf-big')", 10, "the Proof view")
    shown = app.js("document.querySelector('#proof .pf-name b').textContent")
    check(shown == f"{title}.manicule", f"the share should be named after the title {title!r}, got {shown!r}")
    app.js("document.querySelector('#proof .pf-big').click()")
    app.wait("typeof FP !== 'undefined' && !!FP.node && FP.opts.mode === 'save'", 10, "the save picker")
    check(app.js("FP.ui.name.value") in (title, f"{title}.manicule"), f"the picker should suggest the title: {app.js('FP.ui.name.value')}")
    on_top = app.js("(() => { const r = FP.node.querySelector('.fp-title').getBoundingClientRect(); return FP.node.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); })()")
    check(on_top, "the picker should sit above the Proof view")
    app.browser.key("Escape")
    app.wait("!FP.node", 5, "Escape to close the picker")
    time.sleep(0.4)
    check(app.js("!!document.querySelector('#proof')"), "Escape in the picker must not close the Proof view")
    check(not app.essay.with_suffix(".manicule").exists(), "cancelling should write nothing")
    out = app.temp / "shares"
    out.mkdir(exist_ok=True)
    app.js("document.querySelector('#proof .pf-big').click()")
    app.wait("typeof FP !== 'undefined' && !!FP.node && FP.opts.mode === 'save'", 10, "the save picker again")
    app.js(f"fpGo({json.dumps(str(out))}); 0")
    app.wait(f"FP.here && FP.here.toLowerCase() === {json.dumps(str(out).lower())}", 10, "the picker to open the chosen folder")
    app.js("fpChoose(); 0")
    target = out / f"{title}.manicule"
    app.wait(f"[...document.querySelectorAll('#toast .toast-act')].some((b) => b.textContent === 'Show in folder')", 30, "the saved toast")
    check(target.is_file() and ebfile.verify(target)["ok"], f"the share should be saved, sealed, where the user chose: {sorted(item.name for item in out.iterdir())}")
    check(not app.essay.with_suffix(".manicule").exists(), "nothing should be dropped next to the document")
    app.js(
        "window.__revealed = []; window.__api = window.__api || api; api = (p, b) => (p === '/api/reveal' ? (window.__revealed.push(b.path), Promise.resolve({ ok: true })) : window.__api(p, b)); 0"
    )
    try:
        app.js("[...document.querySelectorAll('#toast .toast-act')].find((b) => b.textContent === 'Show in folder').click(); 0")
        app.wait("!!document.querySelector('#proof .pf-where')", 10, "the Show in folder button in the panel")
        app.js("document.querySelector('#proof .pf-where').click(); 0")
        revealed = app.js("window.__revealed")
        check([os.path.normcase(str(Path(item).resolve())) for item in revealed] == [os.path.normcase(str(target.resolve()))] * 2, f"both ways should show the saved file: {revealed}")
    finally:
        app.js("api = window.__api; 0")
    check(app.js("document.querySelector('#proof .pf-code b').textContent") == ebfile.verify(target)["code"], "the panel code should match the saved file")
    app.js("closeProof(); 0")
    shutil.rmtree(out, ignore_errors=True)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def app_single_character_paste_is_not_flagged(app):
    from e2e import record_lines

    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.caret_to_paragraph("Newcomen")
    app.js(
        "(() => { const dt = new DataTransfer(); dt.setData('text/plain', "
        + json.dumps(APOSTROPHE)
        + "); FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); })()"
    )
    end = time.time() + 15
    while time.time() < end and not [event for event in record_lines(app) if event["kind"] == "paste"]:
        time.sleep(0.3)
    pasted = [event for event in record_lines(app) if event["kind"] == "paste"]
    check(pasted and pasted[-1]["detail"]["chars"] == 1, f"the paste should still be in the record as written: {pasted}")
    app.js("openProof()")
    app.wait("!!document.querySelector('#proof .pf-ledger')", 10, "the Proof view")
    facts = app.js("[...document.querySelectorAll('#proof .pf-ledger .pf-fact')].map((f) => f.textContent)")
    check(not any("paste" in fact for fact in facts), f"a single pasted character should not count as a paste: {facts}")
    check(app.js("document.querySelectorAll('#proof .pf-paste, #proof .pf-chip.loose').length") == 0, "no paste markers or uncited badges for one character")
    app.js("closeProof(); 0")


def app_untitled_document_is_named_on_leaving(app):
    app.fresh()
    older = app.essays / "Business Management IA.txt"
    older.write_text("title: Older work\n---\n\n# Old\n", encoding="utf-8")
    kept = older.read_bytes()
    app.js("api('/api/new', {}).then(load)")
    app.wait("(S.path || '').endsWith('Untitled document.txt') && typeof FLOW !== 'undefined' && !!FLOW.editor", 20, "a new untitled document")
    untitled = Path(app.js("S.path"))
    app.settled(60)
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.js("setHeader('title', 'Business Management IA'); 0")
    app.wait("!S.dirty && S.lastSent === S.source", 20, "the title to be saved")
    check("title: Business Management IA" in untitled.read_text(encoding="utf-8"), "the title should be on disk before leaving")
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "the home screen")
    target = app.essays / "Business Management IA 2.txt"
    end = time.time() + 20
    while time.time() < end and not target.is_file():
        time.sleep(0.3)
    check(target.is_file() and not untitled.exists(), f"leaving should name the file after its title: {sorted(item.name for item in app.essays.iterdir())}")
    listed = [item["path"] for item in app.js("api('/api/library')")["items"]]
    check(str(target) in listed and str(untitled) not in listed, f"the library should list the renamed document: {listed}")
    check(older.read_bytes() == kept, "the older document with the same name must stay as it was")
    check(record.verify(record.path_for(target))["ok"] and record.path_for(target).is_file() and not record.path_for(untitled).exists(), "the writing record should move with it and still verify")
    stale = app.js(f"Object.keys(localStorage).filter((k) => k.startsWith('studio.') && (localStorage.getItem(k) || '').includes({json.dumps(json.dumps(str(untitled))[1:-1])}))")
    check(not stale, f"saved places should not point at the old name: {stale}")
    for item in app.essays.glob("Business Management IA*"):
        shutil.rmtree(item, ignore_errors=True) if item.is_dir() else item.unlink(missing_ok=True)


APP_TESTS = [app_share_asks_where_and_uses_the_title, app_single_character_paste_is_not_flagged, app_untitled_document_is_named_on_leaving]


def main():
    only = sys.argv[1:]
    failed, passed = [], 0
    try:
        for test in ESSAY_TESTS:
            if only and not any(word in test.__name__ for word in only):
                continue
            began = time.time()
            try:
                test()
                passed += 1
                print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)")
            except AssertionError as error:
                failed.append(test.__name__)
                print(f"  FAIL  {test.__name__}  {error}")
        chosen = [test for test in APP_TESTS if not only or any(word in test.__name__ for word in only)]
        if chosen and "--no-app" not in only:
            from e2e import App

            os.environ.pop("MANICULE_DATA", None)
            os.environ.pop("MANICULE_ESSAYS", None)
            app = App()
            try:
                for test in chosen:
                    began = time.time()
                    try:
                        test(app)
                        passed += 1
                        print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)")
                    except AssertionError as error:
                        failed.append(test.__name__)
                        print(f"  FAIL  {test.__name__}  {error}")
            finally:
                app.close()
    finally:
        shutil.rmtree(TEMP, ignore_errors=True)
    print(f"{passed} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
