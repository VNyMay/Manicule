import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

WORDS = "Rivers carry sand and small stones a long way before they reach the sea, and the shape of the valley changes with them. "
LONG = " ".join(WORDS for _ in range(9)).strip()
PAGE = (
    "title: Rivers\ncontents: no\ncover: no\n---\n# Opening\n\nThe first line of the page.\n\n"
    "::: table\ncaption: River lengths\n| River | Length |\n|---|---|\n| Nile | 6650 |\n| Amazon | 6400 |\n:::\n\n::: pagebreak\n:::\n\n"
    f"# Second\n\n{LONG}\n\n::: note\nWater finds the easiest way down.\n:::\n\n::: pagebreak\n:::\n\n"
    "# Third\n\nA short line sits here.\n\n::: chart\ntype: bar\ncaption: Flow\nx: A, B, C\nFlow: 3, 5, 4\n:::\n\n::: pagebreak\n:::\n\n"
    f"# Fourth\n\n{LONG}\n\n{LONG}\n\n{LONG}\n\n{LONG}\n\n# Fifth\n\nThe last line of the page.\n"
)
REFS = (
    "title: Rivers\ncontents: no\ncover: no\n---\nThe first line of the page.\n\n"
    "::: table\ncaption: River lengths\n| River | Length |\n|---|---|\n| Nile | 6650 |\n| Amazon | 6400 |\n:::\n\n"
    "# References\n\n::: bibliography\n:::\n\nThe last line of the page.\n"
)
HEADS = ("Second", "Third", "Fourth", "Fifth", "References")
WATCH = """(() => {
  window.STEADY = { on: true, seen: {} };
  const note = () => {
    const zoom = flowZoom();
    const top = FLOW.sheet.getBoundingClientRect().top;
    [...FLOW.editor.view.dom.querySelectorAll('h1')].forEach((el) => {
      const name = el.textContent.trim().replace(/^[\\d.\\s]+/, '');
      (STEADY.seen[name] = STEADY.seen[name] || []).push(Math.round((el.getBoundingClientRect().top - top) / zoom));
    });
  };
  const look = () => {
    if (!STEADY.on) return;
    const drawn = new ResizeObserver(() => {
      drawn.disconnect();
      note();
    });
    drawn.observe(document.body);
    requestAnimationFrame(look);
  };
  look();
  return 1;
})()"""
CELL = "[...document.querySelectorAll('.fb .sheet td[data-r]')].find((td) => td.textContent.trim() === %s)"


def open_page(app, page=PAGE, pages=4):
    app.fresh()
    app.essay.write_text(page, encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + "); 0")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('The last line of the page')", 30, "the river page")
    app.settled(90)
    app.wait(f"S.pages.length >= {pages} && FLOW.gaps && FLOW.gaps.length > 3", 30, "its pages")
    time.sleep(0.8)


def spot(app, found):
    app.js(f"{found}.scrollIntoView({{ block: 'center' }}); 0")
    time.sleep(0.25)
    return app.js(f"(() => {{ const r = {found}.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")


def jumps(app, act, slack=8, still=False):
    app.js(WATCH)
    time.sleep(0.1)
    act()
    time.sleep(0.5)
    app.settled(60)
    time.sleep(0.4)
    seen = app.js("(() => { STEADY.on = false; return STEADY.seen; })()")
    bad = {}
    for name in HEADS:
        line = seen.get(name) or []
        if not line:
            continue
        low, high = min(line[0], line[-1]) - slack, max(line[0], line[-1]) + slack
        out = [at for at in line if not low <= at <= high]
        if still and abs(line[-1] - line[0]) > slack:
            out = [line[-1]]
        if out:
            bad[name] = {"from": line[0], "to": line[-1], "went": [min(out), max(out)], "frames": len(out)}
    return bad


def steady(app, name, act, slack=8, still=False):
    bad = jumps(app, act, slack, still)
    if bad:
        return f"{name}: {json.dumps(bad)}"
    return None


def report(found):
    found = [item for item in found if item]
    check(not found, "the page below jumped away and came back:\n      " + "\n      ".join(found))


def tool(app, title):
    app.js(f"(() => {{ const b = [...document.querySelectorAll('.sheet-bar button')].find((el) => (el.getAttribute('aria-label') || '').startsWith({json.dumps(title)})); b.click(); return 1; }})()")


def pick(app, label):
    app.wait(f"[...document.querySelectorAll('.menu:not(.leaving) button')].some((el) => el.textContent.trim().startsWith({json.dumps(label)}))", 5, label)
    app.js(f"[...document.querySelectorAll('.menu:not(.leaving) button')].find((el) => el.textContent.trim().startsWith({json.dumps(label)})).click(); 0")


def line(app, start, end=False):
    app.js(
        f"(() => {{ let at = null; FLOW.editor.state.doc.descendants((node, pos) => {{ if (at === null && node.isTextblock && node.textContent.startsWith({json.dumps(start)})) at = [pos + 1, pos + node.nodeSize - 1]; }});"
        f" FLOW.editor.chain().focus().setTextSelection({'at[1]' if end else '{ from: at[0], to: at[1] }'}).run(); return 1; }})()"
    )
    time.sleep(0.4)


def table_tools(app, page, pages):
    open_page(app, page, pages)
    found = []

    def opened():
        app.browser.click(*spot(app, "document.querySelector(\".fb[data-kind='table']\")"))
        app.wait("document.querySelectorAll('.fb .sheet td[data-r]').length > 3", 10, "the table to open")
        time.sleep(0.8)

    found.append(steady(app, "Opening the table", opened, still=True))
    app.browser.click(*spot(app, CELL % json.dumps("Nile")))
    time.sleep(0.5)
    for title in ("Bold", "Italic", "Underline", "Strikethrough", "Centre column", "Align column left"):
        found.append(steady(app, title, lambda title=title: tool(app, title)))

    def fill():
        tool(app, "Colours")
        pick(app, "Cell fill")
        time.sleep(0.2)
        app.js("document.querySelector('.menu.swatches:not(.leaving) .swatch-dot').click(); 0")

    found.append(steady(app, "Cell fill", fill))
    found.append(steady(app, "Insert row below", lambda: app.js("changeShape('rowBelow'); 0")))
    found.append(steady(app, "Table look", lambda: app.js("(rowSet(S.panel.model, 'style', 'grid'), drawSheet(), sheetCommit(0), 0)")))
    room = app.js("parseFloat(getComputedStyle(SHEET.root.parentNode).marginTop)")
    check(room < 70, f"the space above an open table should stay small: {room}")
    found.append(steady(app, "Closing the table", lambda: (app.browser.click(*spot(app, "[...document.querySelectorAll('.flow-doc p')].find((p) => p.textContent.startsWith('The first'))")), time.sleep(0.6))))
    report(found)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_table_tools_never_move_the_pages_below(app):
    table_tools(app, PAGE, 4)


def test_table_tools_right_above_the_references(app):
    table_tools(app, REFS, 2)


def test_writing_tools_never_move_the_pages_below(app):
    open_page(app)
    found = []
    line(app, "The first line")
    for name, code in (
        ("bold", "FLOW.editor.chain().focus().toggleBold().run()"),
        ("centre", "flowAlign('center')"),
        ("left", "flowAlign('left')"),
        ("heading", "flowSetBlock('h2')"),
        ("text", "flowSetBlock('p')"),
        ("list", "FLOW.editor.chain().focus().toggleBulletList().run()"),
        ("list off", "FLOW.editor.chain().focus().toggleBulletList().run()"),
        ("size", "flowSetFmt('size', '14')"),
        ("colour", "flowSetFmt('color', '#c0392b')"),
    ):
        found.append(steady(app, name, lambda code=code: app.js(f"({code}, 0)"), 40))
    line(app, "A short line")
    found.append(steady(app, "centre before a chart", lambda: app.js("(flowAlign('center'), 0)")))
    line(app, "Rivers carry")
    found.append(steady(app, "a paragraph over a page end", lambda: app.js("(flowSetFmt('color', '#1f4e79'), 0)")))
    found.append(steady(app, "typing", lambda: (line(app, "The first line", True), app.browser.type(" More words here.")), 40))
    report(found)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_changes_from_a_panel_or_undo_never_move_the_pages_below(app):
    open_page(app)
    found = []
    edit = "(S.source = S.source.replace(%s, %s), typeof commitHistory === 'function' && commitHistory(), flowPull(), typeof schedule === 'function' ? schedule(0) : 0, 0)"
    for name, old, new in (
        ("note words", "easiest way down.", "easiest way down hill."),
        ("chart kind", "type: bar", "type: line"),
        ("caption", "caption: River lengths", "caption: Long rivers"),
        ("a line added", "The first line of the page.", "The first line of the page.\n\nOne more line."),
        ("a line removed", "One more line.\n\n", ""),
        ("a block added", "A short line sits here.", "A short line sits here.\n\n::: tip\nLook closely.\n:::"),
    ):
        found.append(steady(app, name, lambda old=old, new=new: app.js(edit % (json.dumps(old), json.dumps(new))), 40))
    for name, step in (("undo", -1), ("undo again", -1), ("undo once more", -1), ("redo", 1), ("redo again", 1)):
        found.append(steady(app, name, lambda step=step: app.js(f"(undo({step}), 0)"), 60))
    report(found)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [
    test_table_tools_never_move_the_pages_below,
    test_table_tools_right_above_the_references,
    test_writing_tools_never_move_the_pages_below,
    test_changes_from_a_panel_or_undo_never_move_the_pages_below,
]


def main():
    app = App()
    only = sys.argv[1:]
    failed = 0
    try:
        for test in TESTS:
            if only and not any(word in test.__name__ for word in only):
                continue
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
