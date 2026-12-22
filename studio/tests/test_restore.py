import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from e2e import App  # noqa: E402
from test_proof import check, open_proof, leave_proof, written  # noqa: E402

import record  # noqa: E402


def record_of(app):
    return app.essay.with_name(f"{app.essay.stem}.record.jsonl")


def playback_at_start(app):
    open_proof(app)
    app.js("pbOpen(); 0")
    app.wait("!!PB.root && !!PB.axis && PB.steps.length > 0", 15, "Playback")
    time.sleep(0.8)
    app.js("pbPlay(false); pbSeek(PB.axis.start + 1, 1); 0")
    time.sleep(0.6)


def test_playback_has_one_way_to_restore(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    original = app.js("S.source")
    written(app)
    app.wait("S.source !== " + json.dumps(original), 10, "the typing to land")
    before = record_of(app).read_text(encoding="utf-8")
    playback_at_start(app)
    target = app.js("pbText()")
    check(isinstance(target, str) and target != app.js("S.source"), "Playback at the start should hold the earlier text")
    shown = app.js("[...document.querySelectorAll('#proof .pb-restore')].map((b) => b.textContent.trim())")
    check(shown == ["Restore as a new document"], f"Playback should say its one way to restore in full: {shown}")
    now = app.js("S.source")
    app.js("document.querySelector('#proof .pb-restore').click(); 0")
    app.wait("S.path && S.path.includes(' restored ')", 20, "the restored document to open")
    check(app.js("!document.querySelector('.menu:not(.leaving)')"), "the button should act at once, without a menu")
    made = Path(app.js("S.path"))
    check(made.read_text(encoding="utf-8") == target and app.essay.read_text(encoding="utf-8").replace("\r\n", "\n") == now, "the new document holds the old text and the original keeps its own")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait(f"S.path === {json.dumps(str(app.essay))} && PR.started", 20, "the original to reopen")
    made.unlink()
    log = record_of(app).read_text(encoding="utf-8")
    check(log.startswith(before) and record.check(log)["ok"], "restoring a copy must leave the original record whole")


def test_a_restore_already_in_a_record_reads_as_restored(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    original = app.js("S.source")
    written(app)
    app.wait("S.source !== " + json.dumps(original), 10, "the typing to land")
    before = record_of(app).read_text(encoding="utf-8")
    app.js("proofFlush(); restoreSource(" + json.dumps(original) + "); proofTake(); proofEnsure(); proofSend('paste', 0, { restore: Date.now(), chars: S.source.length }); 0")
    app.wait("PR.chain.then(() => true)", 10, "the record to settle")
    time.sleep(1.5)
    after = record_of(app).read_text(encoding="utf-8")
    check(after.startswith(before), "restoring must only append to the record, never rewrite it")
    check(record.check(after)["ok"], "the record chain must stay whole after a restore")
    last = json.loads(after.splitlines()[-1])
    check(last["kind"] == "paste" and isinstance(last["detail"].get("restore"), int), f"the restore must be logged as its own event: {last['kind']} {list((last.get('detail') or {}).keys())}")
    steps = record.story(app.essay)["steps"]
    check(any(step[5] == "r" for step in steps), "Playback must show the restored text as Restored, not as typing")
    open_proof(app)
    app.js("pbOpen(); 0")
    app.wait("!!PB.root && !!PB.axis", 15, "Playback after the restore")
    rows = app.js("PB.moments.filter((m) => m.how === 'r').length")
    check(rows == 1, f"one restore must read as one moment, not one per change: {rows}")
    app.js("pbClose(); 0")
    time.sleep(0.5)
    leave_proof(app)


def test_restore_as_copy_writes_a_dated_document(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    original = app.js("S.source")
    written(app)
    app.wait("S.source !== " + json.dumps(original), 10, "the typing to land")
    folder = app.essay.parent
    had = set(folder.glob("*.txt"))
    playback_at_start(app)
    target = app.js("pbText()")
    app.js("pbRestoreCopy(pbText(), PB.T); 0")
    app.wait("S.path && S.path.includes(' restored ')", 20, "the restored copy to open")
    made = [path for path in set(folder.glob("*.txt")) - had]
    check(len(made) == 1 and " restored " in made[0].name, f"one dated copy should be written next to the original: {[p.name for p in made]}")
    check(made[0].read_text(encoding="utf-8") == target, "the copy must hold the text from that point")
    check(app.essay.read_text(encoding="utf-8").replace("\r\n", "\n") != target, "the original must keep its current text")
    check(record.check(record_of(app).read_text(encoding="utf-8"))["ok"], "the original record must stay whole")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait(f"S.path === {json.dumps(str(app.essay))}", 15, "the original to reopen")
    made[0].unlink()


def test_source_list_edits_are_named_not_counted(app):
    shown = app.js(
        "[pbSourceData('@lee2023\\ntype: website\\nauthor: Lee, Sung-eun\\ntitle: A long wait\\naccessed: 2026-12-14'),"
        " pbSourceData('accessed: 2026-12-14'), pbSourceData('The experiment was run in 1972.\\ntitle: no')]"
    )
    check(shown == ["A long wait", "", None], f"source list edits should read as Source details with their title, prose never: {shown}")


TESTS = [test_playback_has_one_way_to_restore, test_a_restore_already_in_a_record_reads_as_restored, test_restore_as_copy_writes_a_dated_document, test_source_list_edits_are_named_not_counted]


def main():
    app = App()
    failed = 0
    try:
        for test in TESTS:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(TESTS) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
