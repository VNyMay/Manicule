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
    "# Third\n\nA short line sits here.\n\n::: chart\ntype: bar\ncaption: Flow\n---\n| Year | Flow |\n|---|---|\n| 1 | 3 |\n| 2 | 5 |\n| 3 | 4 |\n:::\n\n::: pagebreak\n:::\n\n"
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


def open_page(app, page=PAGE, pages=4, beside=()):
    app.fresh()
    for name, text in beside:
        app.essay.parent.joinpath(name).write_text(text, encoding="utf-8")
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


FAULTS = """(() => {
  const zoom = flowSeenZoom();
  const top = FLOW.sheet.getBoundingClientRect().top;
  const y = (value) => (value - top) / zoom;
  const pager = flowSpillPager();
  const twice = [];
  const over = [];
  document.querySelectorAll('.pg-sheet').forEach((sheet) => {
    const page = Number(sheet.dataset.page);
    sheet.querySelectorAll('.pg-band').forEach((band) => {
      const from = parseFloat(band.style.top);
      const to = from + parseFloat(band.style.height);
      Object.values(S.regions).flat().forEach((r) => {
        if (r.page === page && r.y1 - r.y0 >= 9 && Math.min(to, r.y1 * FLOW_L) - Math.max(from, r.y0 * FLOW_L) > 7) twice.push([page, Math.round(r.y0)]);
      });
    });
  });
  [...FLOW.editor.view.dom.children].filter((el) => el.matches('p, .fb')).forEach((el) => {
    const range = document.createRange();
    const boxes = [];
    if (el.matches('.fb')) el.querySelectorAll('.fb-view > .fb-crop').forEach((part) => boxes.push(part.getBoundingClientRect()));
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    while (!el.matches('.fb') && walk.nextNode()) {
      range.selectNodeContents(walk.currentNode);
      if (!walk.currentNode.parentElement.closest('.pg-gap')) boxes.push(...[...range.getClientRects()].filter((r) => r.width > 3 && r.height > 6));
    }
    boxes.forEach((r) => {
      const box = pager.box(pager.at(y(r.top)));
      if (y(r.bottom) > box.bottom + 8 || y(r.top) < box.top - 8) over.push([pager.at(y(r.top)), Math.round(y(r.bottom) - box.bottom), el.textContent.trim().slice(0, 24)]);
    });
  });
  return { twice, over };
})()"""
LINE = "The valley keeps its shape for many years while the water runs down to the sea without a stop. "
HILL = '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="330"><rect width="600" height="330" fill="#dfe6ff"/><path d="M0 330L300 40 600 330z" fill="#3f51b5"/></svg>'
PICTURE = ":::figure\nsrc: hill.svg\nid: hill\nwidth: 80%\ncaption: The hill.\n:::"


def open_valley(app, lines, order, one=3, two=6):
    full, rest = divmod(lines, 4)
    fill = "\n\n".join([LINE * 4] * full + ([LINE * rest] if rest else []))
    parts = {"fill": "# Opening\n\n" + fill, "picture": PICTURE, "one": "First of two shows @fig:hill. " + LINE * one, "two": "Second of two. " + LINE * two}
    body = "\n\n".join(parts[part] for part in order)
    open_page(app, f"title: Rivers\ncontents: no\ncover: no\nline-spacing: 1.3\n---\n{body}\n\n## Ending\n\nThe last line of the page.\n", 2, [("hill.svg", HILL)])


def test_text_above_a_picture_is_never_drawn_twice(app):
    crossed = 0
    for lines in (28, 30, 32):
        open_valley(app, lines, ("fill", "picture", "one", "two"))
        app.wait("FLOW.pageInfo && FLOW.pageInfo.lifts.length", 20, "text printed above the picture")
        time.sleep(0.4)
        crossed += app.js("FLOW.lastRects.some((rects) => rects.length === 2 && rects[1].page === 1 && rects[1].y0 < 90)")
        found = app.js(FAULTS)
        check(not found["twice"], f"with {lines} lines before the picture the print shows through behind the text: {found['twice']}")
        check(not found["over"], f"with {lines} lines before the picture text leaves its page: {found['over']}")
    check(crossed, "no text above the picture crossed the page end, so this page proves nothing")


def mouse(app, kind, x, y, held):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": 1 if held else 0, "clickCount": 1})


def block(app, words):
    return app.js("(() => { const v = FLOW.editor.view; let at = null; v.state.doc.forEach((node, offset) => { if (at === null && (node.textContent || node.attrs.src || '').includes(%s)) at = offset; }); const r = v.nodeDOM(at).getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()" % json.dumps(words))


def test_a_block_dropped_at_a_page_end_goes_to_the_next_page(app):
    for lines in (34, 36):
        open_valley(app, lines, ("fill", "one", "picture", "two"), 2, 3)
        app.js("(() => { const base = window.fetch; window.fetch = async (...args) => { if (String(args[0]).includes('/api/render')) await new Promise((done) => setTimeout(done, 3000)); return base(...args); }; window.FETCHED = base; return 1; })()")
        app.js("(() => { const v = FLOW.editor.view; let at = null; v.state.doc.forEach((node, offset) => { if ((node.attrs.src || '').includes('hill.svg')) at = offset; }); const scroll = document.querySelector('#scroll'); scroll.scrollTop += v.nodeDOM(at).getBoundingClientRect().top - scroll.getBoundingClientRect().top - 90; return 1; })()")
        time.sleep(0.4)
        x, y, _, _ = block(app, "Second of two")
        mouse(app, "mouseMoved", x + 60, y + 14, False)
        beside = f"(() => {{ const r = document.querySelector('.flow-handle').getBoundingClientRect(); return Boolean(r.height && Math.abs(r.top - {y}) < 40); }})()"
        until = time.time() + 10
        while not app.js(beside) and time.time() < until:
            mouse(app, "mouseMoved", x + 60 + int(time.time() * 10) % 2, y + 14, False)
            time.sleep(0.2)
        seen = app.js(f"(() => {{ const h = document.querySelector('.flow-handle'); const r = h.getBoundingClientRect(); const at = document.elementFromPoint({x + 60}, {y + 14}); return JSON.stringify({{ handle: [r.left, r.top, r.width, r.height].map(Math.round), hidden: h.hidden, cls: h.className, pos: FLOW.handlePos, at: at && at.outerHTML.slice(0, 120), still: document.documentElement.hasAttribute('data-hover-still'), drag: Boolean(FLOW.blockDrag), menu: Boolean(document.querySelector('.menu, .fmenu')), focus: document.hasFocus(), html: document.documentElement.className, over: [innerWidth, innerHeight] }}); }})()")
        check(app.js(beside), f"the handle should come beside the paragraph at {x + 60:.0f}, {y + 14:.0f} under a moving pointer: {seen}")
        time.sleep(0.2)
        grip = app.js("(() => { const r = document.querySelector('.flow-handle .fh-grip').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        goal = block(app, "hill.svg")[1] + 4
        mouse(app, "mousePressed", *grip, True)
        for step in range(1, 13):
            mouse(app, "mouseMoved", grip[0] + step, grip[1] + (goal - grip[1]) * step / 12, True)
            time.sleep(0.02)
        app.wait("FLOW.blockDrag && FLOW.blockDrag.live && FLOW.blockDrag.blocks[FLOW.blockDrag.slot].node.type.name === 'figureBlock'", 10, "the picture to make room")
        mouse(app, "mouseReleased", grip[0] + 12, goal, False)
        time.sleep(0.2)
        glides = app.js("FLOW.editor.view.dom.getAnimations({ subtree: true }).filter((move) => move.playState === 'running' && move.effect.getKeyframes().some((frame) => 'transform' in frame)).length")
        time.sleep(0.7)
        order = app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((node) => out.push(node.textContent.slice(0, 6) || node.type.name)); return out; })()")
        check(order.index("Second") < order.index("figureBlock"), f"the paragraph did not move above the picture: {order}")
        check(app.js("S.source !== FLOW.rectsSource"), "the new pages came too early to test the time before them")
        found = app.js(FAULTS)
        app.js("window.fetch = window.FETCHED; 0")
        check(glides, "the dropped paragraph should glide to its place")
        check(not found["over"], f"after a drop with {lines} lines before, text leaves its page: {found['over']}")
        app.settled(60)


def test_a_late_result_never_repaints_the_page(app):
    open_page(app)
    late = app.js("""(async () => {
      const load = loadImage;
      const after = flowAfterRender;
      const wrong = [];
      let typed = 0;
      flowAfterRender = (sent) => {
        if (sent !== S.wordsOf) wrong.push(sent.length);
        return after(sent);
      };
      loadImage = (url) => {
        if (!typed) {
          typed = 1;
          FLOW.editor.commands.insertContentAt(4, 'new words ');
        }
        return load(url);
      };
      FLOW.editor.commands.insertContentAt(4, 'some words ');
      for (let i = 0; i < 150 && !(typed && S.wordsOf === S.source && FLOW.rectsSource === S.source); i += 1) await new Promise((done) => setTimeout(done, 100));
      loadImage = load;
      flowAfterRender = after;
      return { typed, wrong, same: FLOW.rectsSource === S.source };
    })()""")
    check(late["typed"] and late["same"], f"the page never caught up: {late}")
    check(not late["wrong"], f"a result for older words was painted: {late}")


TESTS = [
    test_table_tools_never_move_the_pages_below,
    test_table_tools_right_above_the_references,
    test_writing_tools_never_move_the_pages_below,
    test_changes_from_a_panel_or_undo_never_move_the_pages_below,
    test_text_above_a_picture_is_never_drawn_twice,
    test_a_block_dropped_at_a_page_end_goes_to_the_next_page,
    test_a_late_result_never_repaints_the_page,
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
