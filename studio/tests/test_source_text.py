import json
import re
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))

from e2e import App, check  # noqa: E402

WORD = "Newcomen's"


def note_lines(path):
    return [json.loads(line.split("%% comment:", 1)[1]) for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("%% comment:")]


def test_comment_on_an_apostrophe_word_keeps_the_source_and_anchors(app):
    app.fresh()
    check(WORD in app.essay.read_text(encoding="utf-8"), f"the demo should contain {WORD} with a straight apostrophe")
    shown = app.js("FLOW.editor.state.doc.textContent.includes('Newcomen\u2019s')")
    check(shown, "Write should show the printed apostrophe")
    app.js(
        """(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, pos) => { if (at === null && n.isText && n.text.includes('Newcomen')) at = pos + n.text.indexOf('Newcomen') + 3; });
        ed.commands.setTextSelection(at); ed.commands.focus(); flowNoteAdd(); })()"""
    )
    app.wait("NOTES.all.some((note) => note.fresh)", 10, "the new comment")
    app.js("(() => { const note = NOTES.all.find((item) => item.fresh); note.text = 'Check this'; note.fresh = false; notesWriteSoon(); })()")
    app.wait("S.source.includes('%% comment:')", 15, "the comment to be saved")
    app.settled(60)
    deadline = time.time() + 15
    notes = []
    while time.time() < deadline:
        notes = note_lines(app.essay)
        if notes:
            break
        time.sleep(0.3)
    check(notes, "the comment should reach the file")
    quote = notes[-1].get("q", "")
    check(quote == WORD, f"the comment quote should be the source text {WORD!r}, got {quote!r}")
    body = "\n".join(line for line in app.essay.read_text(encoding="utf-8").splitlines() if not line.startswith("%%"))
    check(quote in body, "the quote should be found in the source as written")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && NOTES.all.length > 0", 20, "the reopened comments")
    app.settled(60)
    anchored = app.js("(() => { const doc = FLOW.editor.state.doc; const ranges = flowNoteRanges(doc); return ranges.map((r) => flowPrintSourceBetween(doc, r.from, r.to)); })()")
    check(WORD in anchored, f"after reopening the comment should sit on {WORD}: {anchored}")
    from lib import docx_export

    with tempfile.TemporaryDirectory() as folder:
        target = Path(folder) / "out.docx"
        docx_export.export(app.essay, target)
        with zipfile.ZipFile(target) as bundle:
            body = bundle.read("word/document.xml").decode("utf-8")
            names = bundle.namelist()
    check("word/comments.xml" in names, "Word export should carry the comment")
    span = re.search(r"<w:commentRangeStart w:id=\"(\d+)\"/>([\s\S]*?)<w:commentRangeEnd w:id=\"\1\"/>", body)
    check(span, "the comment should be anchored in the Word document")
    words = "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", span.group(2))).replace("\u2019", "'")
    check(WORD in words, f"the Word comment should cover {WORD}: {words!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_inputs_seeded_from_a_selection_take_the_source(app):
    app.fresh()
    picked = app.js(
        """(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, pos) => { if (at === null && n.isText && n.text.includes('Newcomen')) at = pos + n.text.indexOf('Newcomen'); });
        return flowPrintSourceBetween(ed.state.doc, at, at + 10); })()"""
    )
    check(picked == WORD, f"a selection read for storage should give the source text: {picked!r}")
    index = app.js("(() => { const { text } = flowTextIndex(FLOW.editor.state.doc); return text.includes(\"Newcomen's\") && !text.includes('Newcomen\u2019s'); })()")
    check(index, "the comment text index should hold the source characters")


TESTS = [test_comment_on_an_apostrophe_word_keeps_the_source_and_anchors, test_inputs_seeded_from_a_selection_take_the_source]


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
