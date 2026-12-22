import json
import re
import shutil
import sys
import tempfile
import time
import types
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(ROOT / "engine"))
sys.path.insert(0, str(ROOT / "ai"))

import aihub  # noqa: E402
import build  # noqa: E402
import make_prompt  # noqa: E402
import record  # noqa: E402
from lib.parse import compile_text  # noqa: E402

REPLY = """Here is your file:

````text
title: The Harbour Town
look: document
# How it began

:::figure
src: C:\\Users\\Sam\\Pictures\\harbour-at-dawn.jpg
caption: The harbour at dawn.

The harbour grew after 1850.

  :::timeline
caption: Key dates.
---
1850: The railway arrives
:::end

#Today

![A boat](boat.png){#boat width=50%}
````

Copy it into Manicule.
"""


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def fake_app(folder):
    state = types.SimpleNamespace(opened=None)
    state.open = lambda path: setattr(state, "opened", Path(path))
    state.snapshot = lambda: {"open": True, "path": str(state.opened)}
    return types.SimpleNamespace(
        ROOT=ROOT, DATA=folder / "data", ESSAYS=folder / "essays", build=build, STATE=state,
        title_stem=lambda text: aihub.title_of(text), fresh_versions=lambda path: None, anchor=types.SimpleNamespace(nudge=lambda path, kind: None),
    )


def test_prompt_budgets():
    made = {ident: body for ident, name, body in make_prompt.prompts()}
    listed = json.loads((ROOT / "ai" / "prompts" / "index.json").read_text(encoding="utf-8"))
    for item in listed:
        on_disk = (ROOT / "ai" / "prompts" / f"{item['id']}.txt").read_text(encoding="utf-8")
        check(on_disk == made[item["id"]], f"ai/prompts/{item['id']}.txt is stale: run python ai/make_prompt.py")
        check(item["words"] == len(on_disk.split()), f"{item['id']} word count is out of date")
    words = {item["id"]: item["words"] for item in listed}
    check(1000 <= words["general"] <= 2200, f"the core guide should be about 2,000 words: {words['general']}")
    for ident, count in words.items():
        if ident not in {"general", "everything"}:
            check(2000 <= count <= 5000, f"the {ident} guide should be 2,000 to 5,000 words: {count}")
    check((ROOT / "AI Prompt.txt").read_text(encoding="utf-8").replace("\r\n", "\n") == made["general"], "AI Prompt.txt should be the short guide")
    check({item["id"]: item["name"] for item in listed}.get("everything") == "Full guide", "the full skill should be listed as the Full guide")
    skill = (ROOT / "ai" / "skill" / "manicule" / "SKILL.md").read_text(encoding="utf-8")
    for name, text in (("everything", made["everything"]), ("SKILL.md", skill)):
        check("# Manicule: turn your writing into a beautifully typeset PDF" in text and "a student's essay into" not in text, f"{name} should open by speaking to any writer")
    for ident, body in made.items():
        check("\u2014" not in body, f"{ident} has an em dash")
        if ident != "everything":
            check(not re.search(r"\bstudents?\b", body, re.I), f"{ident} should speak to any writer")


def test_core_examples_compile_clean():
    text = (ROOT / "ai" / "parts" / "guide.md").read_text(encoding="utf-8")
    sample = re.search(r"````text\n(.*?)\n````", text.replace("\r\n", "\n"), re.S).group(1)
    report = compile_text(ROOT / "engine" / "core.txt", sample, True)[4]
    check(not report.errors, f"the core guide's blocks must compile: {report.errors}")
    check(any("picture to add" in item for item in report.warnings), "the core guide should show a picture slot")


def test_slot_prints_a_box_and_warns():
    head, body = compile_text(ROOT / "engine" / "x.txt", "title: A\n---\n\n# One\n\n:::figure\nslot: Harbour at dawn\ncaption: The harbour.\n:::\n", True)[1:3]
    report = compile_text(ROOT / "engine" / "x.txt", "title: A\n---\n\n# One\n\n:::figure\nslot: Harbour at dawn\ncaption: The harbour.\n:::\n", True)[4]
    check('class="slot-box"' in body and "Harbour at dawn" in body and "Figure 1" in body, "a slot prints a numbered placeholder box")
    check(not report.errors and report.warnings == ["x.txt:6: picture to add: Harbour at dawn"], f"a slot is a warning, not an error: {report.errors} {report.warnings}")


def test_paste_repairs_common_mistakes():
    text, fixes = aihub.extract(REPLY)
    text, more = aihub.repair(text)
    fixes += more
    check(text.startswith("title: The Harbour Town\nlook: document\n---\n"), f"settings should end with ---: {text[:80]!r}")
    check("Copy it into Manicule" not in text and "Here is your file" not in text, "chat text around the block is dropped")
    check("C:\\Users" not in text and "slot: Harbour at dawn" in text and "slot: Boat" in text, f"picture paths become slots: {text}")
    check(":::end" not in text and "\n:::timeline" in text and "# Today" in text, "closers, indents and headings are fixed")
    check(text.count(":::figure") == 2 and text.count("\n:::\n") + text.endswith("\n:::\n") >= 3, f"every block is closed: {text}")
    check(aihub.slots(text) == ["Harbour at dawn", "Boat"], f"slots in order: {aihub.slots(text)}")
    check(len(fixes) >= 4, f"each fix is listed for the AI: {fixes}")
    report = compile_text(ROOT / "engine" / "x.txt", text, True)[4]
    check(not report.errors, f"the repaired file compiles: {report.errors}")


def test_fixes_message_names_the_problems():
    folder = Path(tempfile.mkdtemp(prefix="manicule-ai-"))
    try:
        checked = aihub.check(fake_app(folder), "title: X\n---\n\n# Hi\n\n:::figur\nslot: a\n:::\n")
        check(checked["errors"] == 1, f"one problem: {checked['problems']}")
        check("Line 6 (:::figur): unknown block" in checked["message"] and "whole file again" in checked["message"], checked["message"])
        clean = aihub.check(fake_app(folder), "title: X\n---\n\n# Hi\n\nText.\n")
        check(clean["errors"] == 0 and clean["message"] == "", f"a clean reply needs no message: {clean}")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_paste_from_ai_is_recorded_as_a_paste():
    folder = Path(tempfile.mkdtemp(prefix="manicule-ai-"))
    try:
        app = fake_app(folder)
        aihub.create(app, REPLY)
        path = app.STATE.opened
        check(path and path.is_file() and path.name == "The Harbour Town.txt", f"the document is created and opened: {path}")
        events = record.events(record.read(record.path_for(path)))
        check([event["kind"] for event in events] == ["open", "paste"], f"an open from nothing, then one paste: {events}")
        check(record.verify(record.path_for(path))["ok"], "the record chain is valid")
        summary = record.summary(path)
        text = path.read_text(encoding="utf-8")
        check(summary["typed"] == 0 and summary["pasted"] == 0 and summary["ai_chars"] == len(text) and summary["pastes"] == 0 and summary["ai"] == 1 and summary["outside"] == 0, f"an AI start is counted on its own, never as typed or pasted: {summary}")
        check(bytes(record.final(events)) == record.units(text), "replaying the record gives the document")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_copy_as_file_puts_a_file_on_the_clipboard():
    folder = Path(tempfile.mkdtemp(prefix="manicule-ai-"))
    try:
        made = aihub.prompt(fake_app(folder), "essay")
        check(made["file"] == "Manicule Essay guide.txt" and Path(made["path"]).read_text(encoding="utf-8") == made["text"], f"the guide is written as a named file: {made['file']}")
        if sys.platform != "win32":
            return
        aihub.copy_files([made["path"]])
        import ctypes

        user = ctypes.windll.user32
        shell = ctypes.windll.shell32
        user.GetClipboardData.restype = ctypes.c_void_p
        shell.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
        for _ in range(40):
            if user.OpenClipboard(None):
                break
            time.sleep(0.025)
        try:
            handle = user.GetClipboardData(15)
            check(handle, "the clipboard should hold a file (CF_HDROP)")
            buffer = ctypes.create_unicode_buffer(1024)
            shell.DragQueryFileW(handle, 0, buffer, 1024)
            check(Path(buffer.value) == Path(made["path"]).resolve(), f"the copied file is the guide: {buffer.value}")
        finally:
            user.CloseClipboard()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_hub_copy_drag_and_slot_fill(app):
    app.fresh()
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home') && !!document.getElementById('aiStart')", 15, "Home with Write with AI")
    app.js("document.getElementById('aiStart').click(); 0")
    app.wait("aiShown() && document.querySelectorAll('#aiHub .ai-kinds > button').length >= 10", 10, "the AI hub")
    app.js("document.querySelector('#aiHub .ai-kinds button[data-kind=report]').click(); 0")
    app.wait("!!AIHUB.made.report && document.querySelector('#aiHub .ai-name').textContent === 'Report prompt'", 10, "the Report guide card")
    drag = app.js(
        "(() => { const card = document.querySelector('#aiHub .ai-card'); const dt = new DataTransfer();"
        " card.dispatchEvent(new DragEvent('dragstart', { dataTransfer: dt, bubbles: true, cancelable: true }));"
        " return { draggable: card.draggable, url: dt.getData('DownloadURL'), text: dt.getData('text/plain').slice(0, 15) }; })()"
    )
    check(drag["draggable"] and drag["url"].startswith("text/plain:Manicule Report guide.txt:http://127.0.0.1:") and drag["url"].endswith("/api/ai_file?id=report"), f"drag carries a DownloadURL: {drag}")
    check(drag["text"] == "# Manicule guid", f"drag also carries the text: {drag}")
    served = app.js("fetch('/api/ai_file?id=report').then(async (r) => [r.headers.get('Content-Disposition'), (await r.text()).length])")
    check("Manicule Report guide.txt" in served[0] and served[1] > 10000, f"the drag URL serves the file: {served}")
    copied = app.js("api('/api/ai_copy_file', { id: 'report' })")
    check(copied.get("ok") or sys.platform != "win32", f"Copy file works: {copied}")
    app.wait("!!document.querySelector('#aiHub .ai-step[data-step=\"3\"] .ai-reply')", 5, "the paste step")
    app.js(f"(() => {{ const area = document.querySelector('#aiHub .ai-reply'); area.value = {json.dumps(REPLY)}; area.dispatchEvent(new Event('input')); }})()")
    app.wait("AIHUB.checked && !document.querySelector('#aiHub .ai-create').disabled", 10, "the reply to be checked")
    check(app.js("AIHUB.checked.slots.length") == 2, "two picture slots found")
    app.js("document.querySelector('#aiHub .ai-create').click(); 0")
    app.wait("S.name === 'The Harbour Town.txt' && typeof FLOW !== 'undefined' && !!document.querySelector('.ai-slot')", 60, "the new document with slots")
    app.settled()
    app.js(
        "(() => { const bytes = Uint8Array.from(atob('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=='), (c) => c.charCodeAt(0));"
        " const dt = new DataTransfer(); dt.items.add(new File([bytes], 'dawn.png', { type: 'image/png' }));"
        " document.querySelector('.ai-slot').dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); })()"
    )
    app.wait("S.source.includes('src: assets/dawn.png') && document.querySelectorAll('.ai-slot').length === 1", 20, "the dropped picture to fill its slot")
    check((app.essays / "assets" / "dawn.png").is_file() or any(app.essays.rglob("dawn.png")), "the picture is stored beside the document")
    events = [json.loads(line) for line in next(app.essays.rglob("The Harbour Town.record.jsonl")).read_text(encoding="utf-8").splitlines() if line.strip()]
    check([event["kind"] for event in events][:2] == ["open", "paste"] and not any(event["kind"] == "type" and event.get("delta") for event in events), f"AI text is a paste: {[event['kind'] for event in events]}")


TESTS = [
    test_prompt_budgets,
    test_core_examples_compile_clean,
    test_slot_prints_a_box_and_warns,
    test_paste_repairs_common_mistakes,
    test_fixes_message_names_the_problems,
    test_paste_from_ai_is_recorded_as_a_paste,
    test_copy_as_file_puts_a_file_on_the_clipboard,
]
APP_TESTS = [test_hub_copy_drag_and_slot_fill]


def main():
    words = sys.argv[1:]
    failed = ran = 0
    app = None
    try:
        for test in TESTS + APP_TESTS:
            if words and not any(word in test.__name__ for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                if test in APP_TESTS:
                    from e2e import App

                    app = app or App()
                    test(app)
                else:
                    test()
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
