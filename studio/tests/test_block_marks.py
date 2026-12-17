import json
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "engine"))

from test_kit_media import HEAD, kit_examples, pictures

PROBE = """JSON.stringify([...document.querySelectorAll('.mk')].map((mark) => {
  const block = mark.parentElement;
  const style = getComputedStyle(block);
  const box = block.getBoundingClientRect();
  const inner = box.top + parseFloat(style.borderTopWidth) + parseFloat(style.paddingTop);
  const at = mark.getBoundingClientRect().top;
  return [mark.textContent, at > inner ? at - inner : Math.min(0, at - box.top), style.display, String(block.className)];
}))"""


def with_pictures(lines):
    return [re.sub(r"(?<![\w/.])[\w./-]+\.(?:jpe?g|png|webp)\b", "pics/tall.jpg", line) for line in lines]


def read_marks(printable):
    from lib.cdp import Session

    session = Session()
    session.start()
    try:
        session.send("Emulation.setEmulatedMedia", {"media": "print"})
        session.events.clear()
        session.send("Page.navigate", {"url": Path(printable).as_uri()})
        session.wait("Page.loadEventFired")
        session.send("Runtime.evaluate", {"expression": "document.fonts.ready.then(() => true)", "awaitPromise": True})
        return json.loads(session.send("Runtime.evaluate", {"expression": PROBE, "returnByValue": True})["result"]["value"])
    finally:
        session.stop()


def measured(folder, blocks):
    import build

    text = HEAD
    starts = {}
    for kind, lines in blocks:
        starts[text.count("\n") + 1] = kind
        text += "\n".join(lines) + "\n\nWords between the blocks.\n\n"
    path = folder / "marks.txt"
    path.write_text(text, encoding="utf-8")
    rows = []
    real = build.paginate

    def spy(src, work, printable, *rest, **named):
        done = real(src, work, printable, *rest, **named)
        rows.extend(read_marks(printable))
        return done

    build.paginate = spy
    try:
        build.studio_build(path, text, folder / "marks.pdf")
    finally:
        build.paginate = real
    named = []
    for mark, offset, display, classes in rows:
        line = int(re.search(r"\d+", mark).group())
        named.append((starts.get(line, f"line {line}"), offset, display, classes))
    return named


def test_every_block_mark_sits_at_the_top_of_its_block():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        pictures(folder)
        blocks = []
        for kind, lines in kit_examples():
            if not lines:
                continue
            lines = with_pictures(lines)
            probe = folder / "probe.txt"
            text = HEAD + "\n".join(lines) + "\n"
            probe.write_text(text, encoding="utf-8")
            _, _, _, _, report = compile_text(probe, text)
            if not report.errors:
                blocks.append((kind, lines))
        kinds = {kind for kind, _ in blocks}
        assert {"portrait", "sidecap", "crop"} <= kinds, f"the picture blocks should be in the check: {sorted(kinds)[:20]}"
        assert len(blocks) > 150, f"most block kinds should build for the check, only {len(blocks)} did"
        rows = measured(folder, blocks)
        assert len(rows) > 150, f"every block should carry a mark, found {len(rows)}"
        off = [row for row in rows if abs(row[1]) > 1.5]
        assert not off, "these blocks mark their start away from their own top, so part of the block shows in the block above or below it in Write view: " + "; ".join(f"{kind} ({offset:+.0f}px, {display}, {classes})" for kind, offset, display, classes in off)


def main():
    failed = 0
    for test in [test_every_block_mark_sits_at_the_top_of_its_block]:
        try:
            test()
            print("PASS", test.__name__)
        except AssertionError as error:
            failed += 1
            print("FAIL", test.__name__, "\n    ", str(error)[:4000])
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
