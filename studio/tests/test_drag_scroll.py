import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e2e import App, check  # noqa: E402
from hands import normal_window, window  # noqa: E402

WORDS = "Rivers carry grain and coal to the mills, and the mills send back cloth along the same water. "


def opened(app, title, body):
    path = app.essays / f"{title}.txt"
    path.write_text(f"title: {title}\ncover: no\ncontents: no\n---\n\n{body}", encoding="utf-8")
    app.js(f"openPath({json.dumps(str(path))}); 0")
    app.wait(f"(S.path || '').endsWith({json.dumps(path.name)}) && FLOW.on && FLOW.editor.state.doc.textContent.length > 5 && !FLOW.placing", 20, f"{title} to open")
    app.settled(90)


def long_text():
    parts = "# Rivers\n\n" + "".join(f"## Part {number}\n\nParagraph {number}. {WORDS * 2}\n\n" for number in range(1, 31))
    rows = "".join(f"| Row {number} | {number} |\n" for number in range(1, 31))
    return f"{parts}## Table\n\n:::table\nid: tbl-long\n---\n| Name | Value |\n|---|---|\n{rows}:::\n\nThe end.\n"


def mouse(app, kind, x, y, buttons=1):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left" if kind != "mouseMoved" or buttons else "none", "buttons": buttons, "clickCount": 1 if kind != "mouseMoved" else 0})


def grab(app, start, end):
    mouse(app, "mouseMoved", *start, buttons=0)
    time.sleep(0.15)
    mouse(app, "mousePressed", *start)
    for step in range(1, 13):
        mouse(app, "mouseMoved", start[0] + (end[0] - start[0]) * step / 12, start[1] + (end[1] - start[1]) * step / 12)
        time.sleep(0.02)
    time.sleep(0.5)


def wheel(app, x, y, down, scroller):
    was = app.js(f"{scroller}.scrollTop")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0, "deltaY": down, "buttons": 1})
    last = None
    for _ in range(40):
        time.sleep(0.12)
        now = app.js(f"{scroller}.scrollTop")
        if now == last and now != was:
            break
        last = now
    time.sleep(0.4)
    check(abs(app.js(f"{scroller}.scrollTop") - was) > 30, f"the wheel should scroll {scroller} during the drag")


def middle(app, finder, dx=0.5, dy=0.5):
    spot = app.js(f"(() => {{ const node = {finder}; if (!node) return null; const r = node.getBoundingClientRect(); return [r.left + r.width * {dx}, r.top + r.height * {dy}]; }})()")
    check(spot, f"nothing to take hold of: {finder}")
    return spot


def follows(app, name, start, end, down, scroller, place):
    grab(app, start, end)
    before = app.js(place)
    wheel(app, *end, down, scroller)
    seen = app.js(place)
    mouse(app, "mouseMoved", end[0] + 2, end[1])
    mouse(app, "mouseMoved", *end)
    time.sleep(0.4)
    right = app.js(place)
    mouse(app, "mouseReleased", *end, buttons=0)
    time.sleep(0.9)
    return None if seen == right != before else f"{name}: {before} before the wheel, {seen} after it, {right} for the same pointer"


def test_a_card_from_insert_lands_under_the_pointer_after_scrolling(app):
    app.fresh()
    opened(app, "Long", long_text())
    app.js("document.querySelector('#scroll').scrollTop = 200; flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    app.wait("document.querySelectorAll('#palette .iv-card').length > 3", 10, "the Insert cards")
    time.sleep(0.9)
    card = "[...document.querySelectorAll('#palette .iv-card')].find((c) => c.title === 'Timeline')"
    app.js(f"{card}.scrollIntoView({{ block: 'nearest' }}); 0")
    time.sleep(0.4)
    start = middle(app, card, 0.5, 0.33)
    page = app.js("(() => { const r = document.querySelector('.flow-doc').getBoundingClientRect(); const p = document.querySelector('#palette').getBoundingClientRect(); return [Math.max(r.left + 40, Math.min(r.right - 40, p.right + 60 < r.right ? p.right + 60 : p.left - 60)), innerHeight * 0.6]; })()")
    grab(app, start, page)
    line = "(() => { const on = document.querySelector('.iv-drop.on'); return on ? Math.round(on.getBoundingClientRect().top) : null; })()"
    check(app.js(line) is not None, "a card held over the text should show where it lands")
    wheel(app, *page, 700, "document.querySelector('#scroll')")
    under = app.js(f"grabUnder(() => {{ const hit = [-6, 6, -16, 16, -30, 30].map((dy) => document.elementFromPoint({page[0]}, {page[1]} + dy)).map((el) => el && el.closest('.flow-doc > p, .flow-doc > h2')).find(Boolean); return hit ? hit.textContent.slice(0, 14) : ''; }})")
    shown = app.js(line)
    mouse(app, "mouseReleased", *page, buttons=0)
    app.wait("document.querySelectorAll('.fb[data-kind=timeline]').length === 1", 10, "the dropped card")
    near = app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((n) => out.push(n.type.name === 'figureBlock' ? n.attrs.kind : n.textContent.slice(0, 14))); const i = out.indexOf('timeline'); return out.slice(Math.max(0, i - 2), i + 3); })()")
    check(under and under in near, f"the card was let go over {under!r} and landed in {near}")
    check(shown is not None and abs(shown - page[1]) < 160, f"the line of the drop place is at {shown}, the pointer at {page[1]:.0f}")


def test_dragged_rows_follow_the_wheel(app):
    app.fresh()
    wrong = []
    window(app, 1280, 460)
    try:
        opened(app, "Long", long_text())
        app.js("localStorage.setItem('studio.outline', '1'); renderOutline(); 0")
        app.wait("document.querySelectorAll('#outline .ol').length > 25", 10, "the outline")
        time.sleep(0.8)
        row = "document.querySelectorAll('#outline .ol')[2]"
        start = middle(app, row)
        end = [start[0], start[1] + 28]
        wrong.append(follows(app, "a part in the outline", start, end, 300, f"flowScrollParent({row} || document.querySelector('#outline .ol'))", "LIFT.drag.slot"))
        tabs = "".join(f"%% tab: Leaf {number}\n\nWords of leaf {number}.\n\n" for number in range(1, 31))
        opened(app, "Leaves", tabs)
        app.wait("document.querySelectorAll('#outline .tab-row').length === 30", 10, "the tabs")
        time.sleep(0.8)
        row = "document.querySelectorAll('#outline .tab-row')[2]"
        start = middle(app, row, 0.4)
        end = [start[0], start[1] + 28]
        wrong.append(follows(app, "a tab", start, end, 300, "flowScrollParent(document.querySelector('#outline .tabs-box'))", "[LIFT.drag.slot, LIFT.drag.into]"))
    finally:
        normal_window(app)
    check(not any(wrong), "; ".join(item for item in wrong if item))


def test_dragged_blocks_and_table_rows_follow_the_wheel(app):
    app.fresh()
    opened(app, "Long", long_text())
    wrong = []
    scroll = "document.querySelector('#scroll')"
    app.js(f"{scroll}.scrollTop = 300; 0")
    time.sleep(0.6)
    para = app.js("(() => { const p = [...document.querySelectorAll('.flow-doc > p')].find((node) => node.getBoundingClientRect().top > 200); p.scrollIntoView({ block: 'center', behavior: 'instant' }); const r = p.getBoundingClientRect(); return [r.left + 60, r.top + 10]; })()")
    time.sleep(0.6)
    mouse(app, "mouseMoved", para[0] + 4, para[1], buttons=0)
    mouse(app, "mouseMoved", *para, buttons=0)
    app.wait("!!document.querySelector('.flow-handle.on .fh-grip')", 5, "the dots of the block")
    time.sleep(0.3)
    start = middle(app, "document.querySelector('.flow-handle .fh-grip')")
    wrong.append(follows(app, "a block", start, [start[0] + 60, start[1] + 90], 500, scroll, "FLOW.blockDrag.slot"))
    app.js("(() => { const t = document.querySelector('.fb[data-kind=table]'); t.scrollIntoView({ block: 'start', behavior: 'instant' }); return 0; })()")
    time.sleep(0.8)
    app.settled(60)
    for turn in range(3):
        x, y = app.js("(() => { const t = document.querySelector('.fb[data-kind=table]'); t.scrollIntoView({ block: 'start', behavior: 'instant' }); const r = t.getBoundingClientRect(); return [r.left + 120, r.top + 240]; })()")
        app.browser.click(x, y)
        time.sleep(1)
        if app.js("!!SHEET.root"):
            break
    app.wait("!!SHEET.root && !!SHEET.root.querySelector('.row-handle')", 10, "the table to open")
    time.sleep(1)
    handle = "[...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table th.row-handle')].find((th) => Number(th.dataset.r) > 0 && th.getBoundingClientRect().top > 200)"
    start = middle(app, handle)
    wrong.append(follows(app, "a table row", start, [start[0], start[1] + 40], 200, scroll, "SHEET.drag.to"))
    check(not any(wrong), "; ".join(item for item in wrong if item))


def test_a_file_follows_the_wheel(app):
    app.fresh()
    shelf = app.essays / "Shelf"
    for number in range(1, 61):
        (shelf / f"Box {number:02}").mkdir(parents=True, exist_ok=True)
    (shelf / "Aaa.txt").write_text("title: Aaa\n---\n\nWords.\n", encoding="utf-8")
    app.js(f"openFiles({{ start: {json.dumps(str(shelf))} }}); 0")
    app.wait("FV.node && FV.listing && !FV.loading && FV.cards.length === 61", 15, "the files")
    time.sleep(1)
    app.js("fvSpring = () => {}; FV.cards.find((card) => card.item.name.startsWith('Aaa')).scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.6)
    start = middle(app, "FV.cards.find((card) => card.item.name.startsWith('Aaa')).querySelector('.fp-thumb')")
    pane = app.js("(() => { const r = FV.ui.pane.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()")
    end = [(pane[0] + pane[2]) / 2 + 10, (pane[1] + pane[3]) / 2]
    way = "FV.ui.pane.scrollTop < 200 ? 300 : -300"
    wrong = follows(app, "a file", start, end, app.js(way), "FV.ui.pane", "FV.drag.target ? FV.drag.target.path.split(/[\\\\/]/).pop() : ''")
    app.js("FV.node && filesClose(true); 0")
    check(not wrong, wrong)


def test_a_card_in_think_stays_in_the_hand(app):
    app.fresh()
    opened(app, "Ideas", "# One\n\nWords.\n\n# Two\n\nMore words.\n")
    app.js("modeSet('think'); 0")
    app.wait("thinkOn() && !!THINK.board && !document.documentElement.classList.contains('mode-in')", 15, "Think")
    time.sleep(0.8)
    made = app.js("(() => { const spot = thinkPoint({ clientX: innerWidth * 0.4, clientY: innerHeight * 0.45 }); thinkCreate('note', spot, null); if (THINK.editing) thinkEndEdit(); return THINK.board.nodes[THINK.board.nodes.length - 1].id; })()")
    time.sleep(0.8)
    app.js(f"(() => {{ const node = thinkNode({json.dumps(made)}); node.text = 'A card in the hand'; thinkRender(); return 0; }})()")
    time.sleep(0.6)
    card = f"thinkCardEl({json.dumps(made)})"
    start = middle(app, card, 0.3, 0.5)
    end = [start[0] + 80, start[1] + 40]
    grab(app, start, end)
    far = f"(() => {{ const r = {card}.getBoundingClientRect(); return [{end[0]} - r.left, {end[1]} - r.top]; }})()"
    before = app.js(far)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": end[0], "y": end[1], "deltaX": 0, "deltaY": 160, "buttons": 1})
    time.sleep(0.7)
    panned = app.js(far)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": end[0], "y": end[1], "deltaX": 0, "deltaY": -120, "buttons": 1, "modifiers": 2})
    time.sleep(0.7)
    zoomed = app.js(f"(() => {{ const r = {card}.getBoundingClientRect(); return {end[0]} > r.left && {end[0]} < r.right && {end[1]} > r.top && {end[1]} < r.bottom; }})()")
    mouse(app, "mouseReleased", *end, buttons=0)
    check(all(abs(a - b) < 8 for a, b in zip(before, panned)), f"the card left the pointer when the board moved: {before} then {panned}")
    check(zoomed, "the card left the pointer when the board was made bigger")


def test_panel_rows_follow_the_wheel(app):
    app.fresh()
    app.js("""(() => {
      const spec = rowSpec('timeline');
      const type = Object.keys(spec.types)[0];
      const items = Array.from({ length: 30 }, (_, at) => Object.assign(rowBlank(spec, type, null, []), { left: String(1801 + at), right: `Event ${at + 1}` }));
      const host = h('div', { id: 'rowsHost', style: 'position:fixed;left:40px;top:120px;width:340px;height:320px;overflow-y:auto;z-index:5000;background:#fff' });
      document.body.append(host);
      host.append(rowsEditor({ items, spec, model: { body: [], rows: [] }, onChange: () => {} }));
      return 0;
    })()""")
    time.sleep(0.8)
    rows = "document.querySelectorAll('#rowsHost .rw-row[data-i]')"
    start = middle(app, f"{rows}[1].querySelector('.rw-grip')")
    end = [start[0], start[1] + 60]
    grab(app, start, end)
    wheel(app, *end, 400, "document.querySelector('#rowsHost')")
    mouse(app, "mouseReleased", *end, buttons=0)
    time.sleep(0.9)
    landed = app.js(f"[...{rows}].findIndex((row) => row.rowItem.left === '1802')")
    app.js("document.querySelector('#rowsHost').remove(); 0")
    check(landed > 6, f"a row carried two rows down and then four hundred pixels by the wheel landed at place {landed + 1}")


TESTS = [
    test_a_card_from_insert_lands_under_the_pointer_after_scrolling,
    test_dragged_rows_follow_the_wheel,
    test_dragged_blocks_and_table_rows_follow_the_wheel,
    test_panel_rows_follow_the_wheel,
    test_a_file_follows_the_wheel,
    test_a_card_in_think_stays_in_the_hand,
]


def main():
    only = sys.argv[1:]
    app = App()
    failed = 0
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    try:
        for test in chosen:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  ({time.time() - started:.1f}s)  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
