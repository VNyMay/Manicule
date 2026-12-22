import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

REPLY = """Here is your file.

````text
title: The Water Cycle
author: Sam Lee
---
# Introduction

Water moves between the oceans, the air and the land in a loop that never stops. The sun heats the sea, the vapour rises, cools and falls again as rain.

# Why it matters

Farmers, cities and forests all depend on rain arriving at the right time.
````
"""

BROKEN = """````text
title: Broken Notes
---
# Notes

:::nonsense
x: 1
:::
````
"""


def open_paste(app):
    app.js("aiOpen(null, 'paste')")
    app.wait("!!document.querySelector('#aiHub .ai-reply')", 10, "the paste step")


def paste(app, text):
    app.js("(() => { const r = document.querySelector('#aiHub .ai-reply'); r.value = " + json.dumps(text) + "; r.dispatchEvent(new Event('input')); })()")
    app.wait("AIHUB.checked && AIHUB.checked.reply === " + json.dumps(text), 15, "the reply to be checked")
    time.sleep(0.2)


def current_step(app):
    return app.js("(() => { const s = document.querySelector('#aiHub .ai-step.on'); return s ? Number(s.dataset.step) : 0; })()")


def test_one_surface_explains_itself_and_walks_three_steps(app):
    app.fresh()
    app.js("AIHUB.picked = false; AIHUB.copied = false; AIHUB.reply = ''; aiOpen(null)")
    app.wait("aiShown() && document.querySelectorAll('#aiHub .ai-kinds > button').length > 3 && !!AIHUB.made[AIHUB.kind]", 15, "the AI panel")
    purpose = app.js("document.querySelector('#aiHub .ai-purpose').textContent")
    check(purpose and len(purpose.split()) <= 8, f"the panel should say what it is for in a few words: {purpose!r}")
    check(app.js("document.querySelector('#aiHub .ai-title').textContent") == "Draft with AI", "the panel is called Draft with AI")
    heads = app.js("[...document.querySelectorAll('#aiHub .ai-step-head h3')].map((x) => x.textContent)")
    check(len(heads) == 3 and all(2 <= len(x.split()) <= 3 for x in heads), f"three short numbered steps on one surface: {heads}")
    hints = app.js("[...document.querySelectorAll('#aiHub .ai-kinds small')].map((x) => x.textContent)")
    check(hints and all(1 <= len(h.split()) <= 3 for h in hints), f"each kind hint stays at three words or fewer: {hints}")
    check(current_step(app) == 1, f"a new user starts on step 1, got {current_step(app)}")
    app.js("document.querySelectorAll('#aiHub .ai-kinds > button')[1].click()")
    time.sleep(0.3)
    check(current_step(app) == 2, f"choosing a kind moves to step 2, got {current_step(app)}")
    app.js("aiCopiedStep(document.querySelector('#aiHub .ai-copy-text'))")
    time.sleep(0.3)
    check(current_step(app) == 3, f"copying the prompt moves to step 3, got {current_step(app)}")
    check(app.js("document.querySelectorAll('#aiHub .ai-step.done').length") == 2, "the first two steps show as done")
    check(not app.js("!!document.querySelector('#aiHub .ai-honest')"), "the panel carries no Proof warning line")
    icons = app.js("""(() => { const b = document.querySelector('#aiHub .ai-kinds button.on'); const s = b.querySelector('svg'); const a = getComputedStyle(s).color; const c = getComputedStyle(b).backgroundColor; return [a, c, s.getBoundingClientRect().width]; })()""")
    check(icons[0] != icons[1] and icons[2] > 10, f"the chosen tile keeps a visible icon: {icons}")
    sizes = app.js("[...document.querySelectorAll('#aiHub .ai-copy-text, #aiHub .ai-create, #aiHub .ai-grab')].map((b) => b.getBoundingClientRect().height)")
    check(all(x >= 36 for x in sizes), f"the main buttons should be large: {sizes}")
    app.js("aiClose()")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_paste_reply_names_what_it_will_make_and_is_honest_about_problems(app):
    app.fresh()
    open_paste(app)
    paste(app, REPLY)
    what = app.js("(() => { const c = document.querySelector('#aiHub .ai-what'); return c ? c.innerText : ''; })()")
    check("The Water Cycle" in what and "word" in what, f"the reply should name the document it makes and its length: {what!r}")
    check(app.js("document.querySelector('#aiHub .ai-create').textContent.trim()") == "Create document", "a clean reply should say Create document")
    paste(app, BROKEN)
    errors = app.js("AIHUB.checked.errors")
    label = app.js("document.querySelector('#aiHub .ai-create').textContent.trim()")
    check(errors and label == "Create anyway", f"a reply with problems should say Create anyway, got {errors} {label!r}")
    paste(app, REPLY)
    check(app.js("document.querySelector('#aiHub .ai-create').textContent.trim()") == "Create document", "fixing the reply should bring back Create document")
    app.js("aiClose()")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_the_lessons_teach_drafting_with_an_ai_chat(app):
    app.fresh()
    lesson = app.js("(() => { const l = typeof LEARN_LESSONS !== 'undefined' && LEARN_LESSONS.find((x) => x.id === 'ai'); return l ? { title: l.title, steps: l.steps.length } : null; })()")
    check(lesson and lesson["steps"] == 3, f"Learn should hold an AI lesson with three steps: {lesson}")
    app.js("learnRun('ai')")
    app.wait("aiShown() && !!document.querySelector('.learn-card')", 15, "the AI lesson")
    time.sleep(0.6)
    check(app.js("aiShown()"), "the lesson should keep the AI panel open")
    app.js("typeof learnStop === 'function' && learnStop(false); aiClose()")


def test_kinds_move_with_arrow_keys(app):
    app.fresh()
    app.js("aiOpen(null, 'ask')")
    app.wait("document.querySelectorAll('#aiHub .ai-kinds > button').length > 3", 15, "the kinds")
    first = app.js("document.querySelector('#aiHub .ai-kinds > button').dataset.kind")
    app.js("aiPick(" + json.dumps(first) + ", false)")
    app.js("document.querySelector('#aiHub .ai-kinds > button.on').focus()")
    tabbable = app.js("[...document.querySelectorAll('#aiHub .ai-kinds > button')].filter((b) => b.tabIndex === 0).length")
    check(tabbable == 1, f"only the chosen kind should be a tab stop, got {tabbable}")
    app.browser.key("ArrowRight")
    time.sleep(0.2)
    second = app.js("document.activeElement.dataset.kind")
    check(second and second != first and app.js("AIHUB.kind") == second, f"ArrowRight should choose the next kind: {first} -> {second}")
    app.browser.key("ArrowDown")
    time.sleep(0.2)
    order = app.js("[...document.querySelectorAll('#aiHub .ai-kinds > button')].map((b) => b.dataset.kind)")
    check(app.js("AIHUB.kind") == order[3], f"ArrowDown should move one row down: {app.js('AIHUB.kind')}")
    app.js("aiClose()")


def test_a_document_from_an_ai_reply_says_so_in_proof_and_playback(app):
    app.fresh()
    state = app.js("api('/api/ai_open', { text: " + json.dumps(REPLY) + " }).then((s) => (load(s), s.path))")
    app.wait("S.path && S.path.endsWith('The Water Cycle.txt')", 20, "the new document")
    path = Path(app.js("S.path"))
    lines = [json.loads(line) for line in path.with_name(f"{path.stem}.record.jsonl").read_text(encoding="utf-8").splitlines()]
    check(any(e.get("kind") == "paste" and (e.get("detail") or {}).get("from") == "ai" for e in lines), f"the record should keep where the text came from: {state}")
    app.js("modeSet('proof')")
    app.wait("!!document.querySelector('#proof .pf-mix-name.ai')", 20, "the AI part of the bar")
    check(app.js("document.querySelector('#proof .pf-mix-name.ai span').textContent") == "AI outline", "the bar should name the AI outline")
    ledger = app.js("document.querySelector('#proof .pf-rest').innerText")
    check("Started from an AI outline" in ledger, f"Proof should name the AI start on its own: {ledger!r}")
    check("paste" not in ledger.lower(), f"an AI reply should not be counted as a plain paste: {ledger!r}")
    check(app.js("!!document.querySelector('#proof .pf-paste.ai')"), "the chart should mark the AI reply")
    check(app.js("[...document.querySelectorAll('#proof .pf-chip.ai')].some((c) => c.textContent === 'Started from an AI outline')"), "the session should say it started from an AI outline")
    app.js("pbOpen()")
    app.wait("[...document.querySelectorAll('.pb-moment b')].some((b) => b.textContent === 'Started from an AI outline')", 20, "the AI start in Playback")
    row = app.js("(() => { const b = [...document.querySelectorAll('.pb-moment b')].find((x) => x.textContent === 'Started from an AI outline'); return b ? b.closest('.pb-moment').innerText : ''; })()")
    check("title:" not in row and "---" not in row and "Water moves" in row, f"the AI reply row should show the text, not the settings: {row!r}")
    app.js("typeof pbClose === 'function' && pbClose()")
    app.js("api('/api/process_doc')")
    target = path.with_name(f"{path.stem} - How I wrote this.txt")
    for _ in range(60):
        if target.is_file():
            break
        time.sleep(0.25)
    made = target.read_text(encoding="utf-8") if target.is_file() else ""
    check("Started from an AI outline" in made, f"the process document should name the AI start: {made[:400]!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_process_document_names_ai_replies():
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root))
    text = (root / "process.py").read_text(encoding="utf-8")
    check('detail.get("from") == "ai"' in text and "Started from an AI" in text, "the process document should name the AI start apart from pastes")
    import importlib
    sys.path.insert(0, str(root))
    record = importlib.import_module("record")
    def made(text):
        return {"ops": [[0, 0, text, 0, 0]], "from": "ai"}
    outline = "title: Plan\n---\n# Introduction\n\n# Method\n\n# Results\n\nA short note here.\n"
    draft = "title: Essay\n---\n# Introduction\n\n" + ("The engine changed how towns grew and where people worked. " * 12) + "\n"
    check(record.outline(made(outline)), "headings with a few words read as an AI outline")
    check(not record.outline(made(draft)), "real paragraphs read as an AI draft")


TESTS = [
    test_one_surface_explains_itself_and_walks_three_steps,
    test_paste_reply_names_what_it_will_make_and_is_honest_about_problems,
    test_the_lessons_teach_drafting_with_an_ai_chat,
    test_kinds_move_with_arrow_keys,
    test_a_document_from_an_ai_reply_says_so_in_proof_and_playback,
]


def main():
    failed = 0
    started = time.time()
    try:
        test_process_document_names_ai_replies()
        print(f"  pass  test_process_document_names_ai_replies  ({time.time() - started:.1f}s)", flush=True)
    except Exception as error:
        failed += 1
        print(f"  FAIL  test_process_document_names_ai_replies  {error}", flush=True)
    app = App()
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
    print(f"{len(TESTS) + 1 - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
