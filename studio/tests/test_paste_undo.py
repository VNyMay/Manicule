import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

BIG = ("The engine changed the town. " * 12 + "\n\n") * 120


def lengthen(app, words):
    source = app.essay.read_text(encoding="utf-8")
    head, body = source.split("\n---\n", 1)
    paragraphs = [part for part in body.split("\n\n") if part and part[0].isalpha() and len(part.split()) > 30]
    extra, count, index = [], 0, 0
    while count < words:
        if index % 6 == 0:
            extra.append(f"# Added section {index // 6 + 1}")
        part = paragraphs[index % len(paragraphs)]
        extra.append(part)
        count += len(part.split())
        index += 1
    app.essay.write_text(head + "\n---\n" + body.rstrip() + "\n\n" + "\n\n".join(extra) + "\n", encoding="utf-8")


def test_undo_of_a_big_paste_is_instant_and_refits_cheaply(app):
    plain = App.reset_essay

    def longer(self):
        plain(self)
        lengthen(self, 9000)

    App.reset_essay = longer
    try:
        app.fresh()
        app.settled(180)
    finally:
        App.reset_essay = plain
    app.caret_to_paragraph("Early mechanised")
    app.js(f"(() => {{ const dt = new DataTransfer(); dt.setData('text/plain', {json.dumps(BIG)}); FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: dt, bubbles: true, cancelable: true }})); return 1; }})()")
    app.settled(180)
    time.sleep(1)
    app.js("(() => { window.__long = []; window.__obs = new PerformanceObserver((list) => list.getEntries().forEach((entry) => __long.push(Math.round(entry.duration)))); __obs.observe({ type: 'longtask' }); window.__t2 = 0; window.__t0 = performance.now(); FLOW.editor.commands.undo(); requestAnimationFrame(() => requestAnimationFrame(() => { window.__t2 = performance.now(); })); return 1; })()")
    app.wait("window.__t2 > 0", 30, "the undo to paint")
    shown = app.js("Math.round(__t2 - __t0)")
    check(not app.js("FLOW.editor.state.doc.textContent.includes('The engine changed the town.')"), "undo should take the whole paste back")
    check(shown < 400, f"the undone text should leave the screen at once, it took {shown} ms")
    app.settled(180)
    time.sleep(1)
    worst = max(app.js("__long") or [0])
    check(worst < 300, f"redrawing after the undo froze the page for {worst} ms")
    writes = app.js(
        "(() => { let n = 0; const seen = new Set(); const watch = new MutationObserver((list) => list.forEach((item) => seen.add(item.target))); "
        "FLOW.gaps.forEach((gap) => gap.el.isConnected && watch.observe(gap.el, { attributes: true, attributeFilter: ['style'] })); "
        "flowFitPages(); watch.takeRecords().forEach((item) => seen.add(item.target)); watch.disconnect(); return [seen.size, FLOW.gaps.length]; })()"
    )
    check(writes[0] * 5 <= writes[1], f"refitting pages that already fit should leave almost every gap alone, it rewrote {writes[0]} of {writes[1]}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [test_undo_of_a_big_paste_is_instant_and_refits_cheaply]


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
