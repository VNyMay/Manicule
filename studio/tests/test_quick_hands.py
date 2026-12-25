import json
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from hands import CTRL, SHIFT, key

INSIDE = "FLOW.editor.view.dom.contains(document.activeElement)"
PAGES = """(() => {
  const sheets = [...document.querySelectorAll('.pg-sheet')].map((sheet) => sheet.getBoundingClientRect());
  const out = {};
  FLOW.editor.state.doc.forEach((node, offset) => {
    const box = FLOW.editor.view.nodeDOM(offset).getBoundingClientRect();
    const middle = (box.top + box.bottom) / 2;
    out[node.textContent.trim()] = sheets.findIndex((sheet) => middle > sheet.top && middle < sheet.bottom);
  });
  return out;
})()"""


def test_letters_typed_right_after_print_view_are_kept(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    check(app.js(INSIDE), "the caret should be in the text")
    left = app.js(f"(() => {{ flowShow(false); return {INSIDE}; }})()")
    check(not left, "the hidden text must not hold the keys in Print view")
    app.js("flowShow(true); 0")
    time.sleep(0.6)
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    key(app, "p", CTRL | SHIFT)
    for letter in "qzqzqz":
        key(app, letter)
        time.sleep(0.03)
    app.wait("FLOW.on && S.source.includes('qzqzqz')", 10, "every letter in the text")


def test_a_list_of_dots_then_numbers_keeps_the_pages(app):
    app.fresh()
    for name, number in (("Plain", "1"), ("Arabic", "\u0661")):
        essay = app.essays / name / f"{name}.txt"
        essay.parent.mkdir(parents=True, exist_ok=True)
        essay.write_text(f"cover: no\ncontents: no\nsection-breaks: yes\n---\n# One\n\n- Alpha\n{number}. Beta\n\n# Two\n\nEnd\n", encoding="utf-8")
        app.js(f"openPath({json.dumps(str(essay))}); 0")
        app.wait(f"S.name === {json.dumps(essay.name)}", 20, "the document")
        app.settled(60)
        found = app.js(PAGES)
        check(found == {"One": 0, "Alpha": 0, "Beta": 0, "Two": 1, "End": 1}, f"{name}: every line should stand on its printed page: {found}")


def opened(app, name, text):
    essay = app.essays / name / f"{name}.txt"
    essay.parent.mkdir(parents=True, exist_ok=True)
    essay.write_text(text, encoding="utf-8")
    app.js(f"openPath({json.dumps(str(essay))}); 0")
    app.wait(f"S.name === {json.dumps(essay.name)}", 20, "the document")
    app.settled(60)
    return essay


def on_disk(essay, words, what):
    end = time.time() + 12
    text = ""
    while time.time() < end:
        text = essay.read_text(encoding="utf-8-sig")
        if words in text:
            return text
        time.sleep(0.3)
    raise AssertionError(f"{what} should reach the file: {text!r}")


def test_changing_two_copied_blocks_never_stops_the_saving(app):
    app.fresh()
    essay = opened(app, "Copies", "title: Copies\ncover: no\ncontents: no\n---\n\n:::code python\nprint(1)\n:::\n\nAfter\n")
    app.js("flowDuplicate(0); 0")
    time.sleep(0.6)
    app.js("flowDuplicate(0); 0")
    time.sleep(0.6)
    for at, language in ((1, "java"), (2, "css")):
        app.js(f"FLOW.editor.chain().focus().setNodeSelection({at}).run(); flowSelectionChanged(true); 0")
        app.wait("S.panel && S.panel.model && S.panel.model.args === 'python'", 10, "the settings of the copy")
        app.js(f"S.panel.model.args = {json.dumps(language)}; commitPanel(150); 0")
        time.sleep(0.6)
    app.caret_to_paragraph("After")
    app.browser.press_text("z")
    text = on_disk(essay, "Afterz", "a letter typed after changing two copies")
    check([line for line in text.splitlines() if line.startswith(":::code")] == [":::code python", ":::code java", ":::code css"], f"each copy should have its own language: {text!r}")
    check(app.js("REPORT.errors.length") == 0, f"nothing should go wrong on the way: {app.js('REPORT.errors')}")


def test_a_failure_on_the_way_never_keeps_words_from_the_file(app):
    app.fresh()
    essay = opened(app, "Failing", "title: Failing\ncover: no\ncontents: no\n---\n\nFirst\n\n- one\n- two\n\n:::code python\nprint(1)\n:::\n\nAfter\n")
    typed = ""
    for name in ("flowWriteBack", "flowSerialize", "flowEndLine", "flowNodeLinesFresh", "flowSpillMark", "tabsCounters", "flowNodeLines"):
        app.js(f"window.__real = window.{name}; window.{name} = () => {{ throw new Error('a test of {name}'); }}; REPORT.errors.length = 0; 0")
        app.caret_to_paragraph("After")
        typed += "z"
        app.browser.press_text("z")
        time.sleep(0.3)
        app.js(f"window.{name} = window.__real; 0")
        source = app.js("S.source")
        check(f"After{typed}" in source and all(words in source for words in ("First", "- one", "- two", ":::code python", "print(1)")), f"the text should be whole although {name} failed: {source!r}")
        check("a test of" in str(app.js("REPORT.errors")), f"the failure of {name} should be reported")
    app.js("window.__real = flowCommit; window.flowCommit = () => { throw new Error('a test'); }; 0")
    app.browser.press_text("y")
    time.sleep(0.3)
    app.js("window.flowCommit = window.__real; 0")
    key(app, "s", CTRL)
    on_disk(essay, f"After{typed}y", "everything typed meanwhile, after Ctrl+S")
    app.js("window.__real = flowPullNow; window.flowPullNow = () => { FLOW.pulling = true; throw new Error('a test of the pull'); }; REPORT.errors.length = 0; 0")
    app.js("S.source = S.source.replace('First', 'First changed'); schedule(150); 0")
    app.js("window.flowPullNow = window.__real; 0")
    check("First changed" in app.js("FLOW.editor.state.doc.textContent") and "a test of the pull" in str(app.js("REPORT.errors")), "a change from a panel should show although taking it over failed")
    app.caret_to_paragraph("After")
    app.browser.press_text("x")
    text = on_disk(essay, f"After{typed}yx", "a letter typed after the failure")
    check("First changed" in text, f"both changes should be in the file: {text!r}")


def test_undo_takes_back_the_letter_that_made_a_reference(app):
    app.fresh()
    opened(app, "Reference", "title: Reference\ncover: no\ncontents: no\n---\n\n# X\n\nSee @sec: here.\n\nLast and @sec:x too\n")
    source = lambda: app.js("S.source").split("# X")[1].strip()
    check(not app.js("FLOW.editor.can().undo()"), "a document just opened has nothing to undo")
    chips = "[...FLOW.editor.view.dom.querySelectorAll('p')].map((line) => line.querySelectorAll('.fchip.ref').length).join()"
    app.caret_to_paragraph("Last")
    app.browser.press_text("q")
    app.settled(60)
    app.js("(() => { let at = 0; FLOW.editor.state.doc.descendants((node, pos) => { if (node.isText && node.text.includes('@sec:')) at = pos + node.text.indexOf('@sec:') + 5; }); FLOW.editor.chain().setTextSelection(at).focus().run(); })()")
    app.browser.press_text("x")
    app.js("FLOW.editor.commands.setTextSelection(FLOW.editor.state.selection.$from.end()); 0")
    app.wait(f"{chips} === '1,1'", 20, "the reference to show as a chip")
    app.settled(60)
    key(app, "z", CTRL)
    time.sleep(0.4)
    check(source() == "See @sec: here.\n\nLast and @sec:x tooq", f"one undo should take back the letter and nothing older: {source()!r}")
    key(app, "z", CTRL)
    time.sleep(0.4)
    check(source() == "See @sec: here.\n\nLast and @sec:x too", f"the next undo takes back the edit before it: {source()!r}")
    for _ in range(3):
        key(app, "y", CTRL)
        time.sleep(0.2)
    check(source() == "See @sec:x here.\n\nLast and @sec:x tooq", f"redo should bring both back: {source()!r}")


TESTS = [
    test_undo_takes_back_the_letter_that_made_a_reference,
    test_letters_typed_right_after_print_view_are_kept,
    test_a_list_of_dots_then_numbers_keeps_the_pages,
    test_changing_two_copied_blocks_never_stops_the_saving,
    test_a_failure_on_the_way_never_keeps_words_from_the_file,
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
                if not isinstance(error, AssertionError):
                    traceback.print_exc()
    finally:
        app.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
