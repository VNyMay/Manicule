import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

TEXT = """title: Tea, Coffee and Sleep
font: Cambria
section-breaks: no
---
# Introduction

Most people have a drink before bed. This report asks whether the choice of drink makes a difference to the night that follows.

# Method

Twelve volunteers kept a sleep diary for three weeks. Each week they changed one thing only: the last drink of the day.

# Results

The results were clear. People slept longest in the week they drank water, and shortest in the week they drank coffee.

Tea sat in the middle. Most of the group said they had expected it to be closer to coffee, but the diaries showed a smaller change than that.

# Discussion

A diary depends on memory, so the times are close rather than exact. The pattern was the same for almost everyone, and it did not depend on age.
"""

WATCH = """(() => {
  window.SEEN = { tables: 1, moved: 0 };
  const place = () => document.querySelector('.sheet.below').closest('.fb').getBoundingClientRect().top;
  const top = place();
  const until = performance.now() + 1800;
  const tick = () => {
    const sheets = [...document.querySelectorAll('#flow .sheet')];
    SEEN.tables = Math.max(SEEN.tables, sheets.length);
    if (sheets.length) SEEN.moved = Math.max(SEEN.moved, Math.abs(place() - top));
    if (performance.now() < until) requestAnimationFrame(tick);
    else SEEN.done = true;
  };
  tick();
  return 1;
})()"""

BLOCKS = """(() => {
  const list = [...document.querySelectorAll('.flow-doc > :is(p, h1, .fb), .flow-doc .ProseMirror > :is(p, h1, .fb)')].filter((e) => e.getClientRects().length);
  return list.map((e, i) => {
    const r = e.getBoundingClientRect();
    return [e.classList.contains('fb') ? 'chart' : e.tagName, e.textContent.trim().slice(0, 18), i ? r.top - list[i - 1].getBoundingClientRect().bottom : 99];
  });
})()"""


def chart(app):
    app.fresh()
    folder = app.essays / "Tea"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "Tea.txt"
    path.write_text(TEXT, encoding="utf-8")
    app.js(f"openPath({json.dumps(str(path))})")
    app.wait("FLOW.editor && FLOW.editor.state.doc.textContent.includes('volunteers')", 20)
    app.settled(30)
    app.js("Object.keys(LEARN_TIPS).forEach((k) => delete LEARN_TIPS[k]); window.learnTip = () => {}; 0")
    app.caret_to_paragraph("The results were")
    time.sleep(0.4)
    app.browser.key("Enter")
    time.sleep(0.2)
    for char in "/chart":
        app.browser.type(char)
        time.sleep(0.06)
    time.sleep(0.6)
    app.browser.key("Enter")
    app.wait("!!document.querySelector('.sheet.below td')", 10)
    time.sleep(0.8)
    for i, word in enumerate(["Drink", "Hours", "Water", "8", "Tea", "7", "Coffee", "5"]):
        app.browser.type(word)
        if i < 7:
            app.browser.key("Tab")
        time.sleep(0.05)
    app.wait("!!document.querySelector('#flow .fb svg')", 15)
    time.sleep(2.5)


def pick(app, name):
    spot = app.js(f"(() => {{ const b = [...document.querySelectorAll('#panel button.card')].find((b) => b.textContent.trim() === {json.dumps(name)}); const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()")
    app.js(WATCH)
    app.browser.click(*spot)
    app.wait("SEEN.done", 6)
    return app.js("SEEN")


def test_text_stays_below_the_open_table(app):
    chart(app)
    for kind, text, gap in app.js(BLOCKS)[1:]:
        check(gap > -1, f"{kind} '{text}' sits {-gap:.0f}px over the block above it")


def test_pushed_text_keeps_its_spacing(app):
    rows = app.js(BLOCKS)
    pairs = [row for prev, row in zip(rows, rows[1:]) if prev[0] == "H1" and row[0] == "P"]
    check(len(pairs) >= 3, f"expected headings with text under them: {rows}")
    gaps = [round(row[2]) for row in pairs]
    check(max(gaps) - min(gaps) <= 6, f"space under headings differs: {gaps}")


def test_a_new_chart_type_never_doubles_or_moves_the_table(app):
    for name in ("Bar", "Pie", "Line"):
        seen = pick(app, name)
        check(seen["tables"] == 1, f"{name}: {seen['tables']} tables were on the page at once")
        check(seen["moved"] <= 4, f"{name}: the page jumped {seen['moved']:.0f}px")
    errors = app.errors()
    check(errors == "[]", f"errors on the page: {errors}")


TESTS = [test_text_stays_below_the_open_table, test_pushed_text_keeps_its_spacing, test_a_new_chart_type_never_doubles_or_moves_the_table]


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
