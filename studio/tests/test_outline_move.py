import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

ALT_SHIFT = 1 | 8
HEADINGS = "flowSections().map((item) => `${item.level} ${item.text}`)"
STEAM = "1 Steam and the location of industry"
MILLS = "2 Mills by the coalfield"
SCALE = "1 The scale of urban growth"
EVIDENCE = "1 Evidence from the city"


def open_with_subsections(app, extra=0):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8").replace("\r\n", "\n")
    more = "".join(f"\n## Street {n}\n\nA short note on street {n}.\n" for n in range(1, extra + 1))
    text = text.replace("# The scale of urban growth", "## Mills by the coalfield\n\nMills moved to the coal and the canals.\n\n# The scale of urban growth", 1)
    text = text.replace("# Evaluation: was steam the cause?", more.lstrip("\n") + "\n# Evaluation: was steam the cause?" if more else "# Evaluation: was steam the cause?", 1)
    app.essay.write_text(text, encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('Mills by the coalfield')", 30, "the essay with sub-sections")
    app.settled(90)
    app.js("if ($('#outline').hidden) toggleOutline()")
    app.wait("document.querySelectorAll('#outline .flow-outline .ol').length > 8", 10, "the outline rows")
    time.sleep(0.6)


def row_index(app, heading):
    return app.js(f"flowSections().findIndex((item) => `${{item.level}} ${{item.text}}` === {json.dumps(heading)})")


def row_centre(app, index):
    return app.js(f"(() => {{ const r = document.querySelector('#outline .flow-outline .ol[data-i=\"{index}\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.bottom]; }})()")


def figure_numbers(app):
    return app.js("(() => { const out = []; FLOW.editor.state.doc.descendants((node) => { if (node.type.name !== 'figureBlock') return; const id = (String(node.attrs.src).match(/^\\s*id\\s*:\\s*(\\S+)/im) || [])[1]; if (id && S.labels['fig:' + id]) out.push(Number(S.labels['fig:' + id].replace(/\\D+/g, ''))); }); return out; })()")


def mouse(app, kind, x, y, buttons=1):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": buttons, "clickCount": 1})


def test_outline_keys_move_a_section_with_its_sub_sections(app):
    open_with_subsections(app)
    before = app.js(HEADINGS)
    doc = app.js("JSON.stringify(FLOW.editor.state.doc.toJSON())")
    check(before.index(MILLS) == before.index(STEAM) + 1, f"the fixture should nest Mills under Steam: {before}")
    index = row_index(app, STEAM)
    app.js(f"document.querySelector('#outline .flow-outline .ol[data-i=\"{index}\"]').focus()")
    app.browser.key("ArrowDown", ALT_SHIFT)
    app.wait(f"{HEADINGS}.indexOf({json.dumps(STEAM)}) > {HEADINGS}.indexOf({json.dumps(SCALE)})", 5, "the section to move down")
    after = app.js(HEADINGS)
    check(after.index(SCALE) < after.index(STEAM) < after.index(EVIDENCE), f"Steam should land between Scale and Evidence: {after}")
    check(after.index(MILLS) == after.index(STEAM) + 1, f"Mills should travel with Steam: {after}")
    focused = app.js("document.activeElement && document.activeElement.classList.contains('ol') ? document.activeElement.querySelector('.ol-text').textContent : ''")
    check(focused == STEAM[2:], f"focus should follow the moved row, got {focused!r}")
    app.settled(90)
    numbers = figure_numbers(app)
    check(numbers == sorted(numbers) and len(numbers) >= 5, f"figure numbers should follow the new order: {numbers}")
    app.js("FLOW.editor.commands.undo()")
    check(app.js("JSON.stringify(FLOW.editor.state.doc.toJSON())") == doc, "one undo should restore the whole move")
    first = row_index(app, "1 Introduction")
    app.js(f"document.querySelector('#outline .flow-outline .ol[data-i=\"{first}\"]').focus()")
    app.browser.key("ArrowUp", ALT_SHIFT)
    time.sleep(0.4)
    check(app.js(HEADINGS) == before, "the first section cannot move up")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_editor_keys_move_the_section_or_the_paragraph(app):
    open_with_subsections(app)
    before = app.js(HEADINGS)
    start = app.js(f"flowSections().find((item) => `${{item.level}} ${{item.text}}` === {json.dumps(SCALE)}).offset")
    app.js(f"FLOW.editor.chain().setTextSelection({start} + 4).focus().run()")
    app.browser.key("ArrowUp", ALT_SHIFT)
    app.wait(f"{HEADINGS}.indexOf({json.dumps(SCALE)}) < {HEADINGS}.indexOf({json.dumps(STEAM)})", 5, "the caret's section to move up")
    after = app.js(HEADINGS)
    check(after.index(MILLS) == after.index(STEAM) + 1, f"Mills should stay with Steam: {after}")
    caret = app.js("(() => { const { $from } = FLOW.editor.state.selection; return [$from.parent.type.name, $from.parentOffset, $from.parent.textContent]; })()")
    check(caret == ["heading", 3, SCALE[2:]], f"the caret should stay where it was in the heading: {caret}")
    app.js("FLOW.editor.commands.undo()")
    check(app.js(HEADINGS) == before, "undo should put the section back")
    para = app.js("(() => { let at = -1; FLOW.editor.state.doc.forEach((node, offset) => { if (at < 0 && node.type.name === 'paragraph' && node.textContent.startsWith('Mills moved')) at = offset; }); return at; })()")
    app.js(f"FLOW.editor.chain().setTextSelection({para} + 3).focus().run()")
    app.browser.key("ArrowUp", ALT_SHIFT)
    time.sleep(0.3)
    moved = app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((node) => out.push(node.textContent.slice(0, 20))); return out; })()")
    check(moved.index("Mills moved to the c") == moved.index("Mills by the coalfie") - 1, f"outside a heading the paragraph moves on its own: {moved}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_dragging_a_heading_carries_its_sub_sections_with_a_drop_line(app):
    open_with_subsections(app)
    index = row_index(app, STEAM)
    target = row_index(app, EVIDENCE)
    x, y, _ = row_centre(app, index)
    _, ty, bottom = row_centre(app, target)
    mouse(app, "mouseMoved", x, y, 0)
    mouse(app, "mousePressed", x, y)
    steps = 14
    for n in range(1, steps + 1):
        mouse(app, "mouseMoved", x, y + (bottom - 2 - y) * n / steps)
        time.sleep(0.03)
    time.sleep(0.35)
    ghost = app.js("(() => { const g = document.querySelector('.lift-ghost'); return g ? [g.classList.contains('lift-stack'), g.dataset.more || ''] : null; })()")
    check(ghost == [True, "+1"], f"the ghost should show the heading carrying one sub-section: {ghost}")
    line = app.js("(() => { const l = document.querySelector('.lift-line'); return l ? [l.classList.contains('on'), l.getBoundingClientRect().width] : null; })()")
    check(line and line[0] and line[1] > 40, f"a drop line should show where it lands: {line}")
    mouse(app, "mouseReleased", x, bottom - 2, 0)
    app.wait(f"{HEADINGS}.indexOf({json.dumps(STEAM)}) > {HEADINGS}.indexOf({json.dumps(EVIDENCE)})", 6, "the dragged section to land")
    after = app.js(HEADINGS)
    check(after.index(MILLS) == after.index(STEAM) + 1, f"Mills should travel with the drag: {after}")
    app.wait("!document.querySelector('.lift-ghost') && !document.querySelector('.lift-line')", 3, "the drag to clean up")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_dragging_near_the_edge_scrolls_the_outline(app):
    open_with_subsections(app, extra=30)
    scroller = "flowScrollParent(document.querySelector('#outline .flow-outline'))"
    room = app.js(f"(() => {{ const s = {scroller}; return s ? s.scrollHeight - s.clientHeight : 0; }})()")
    check(room > 100, f"the long outline should scroll: {room}")
    app.js(f"{scroller}.scrollTop = 0")
    x, y, _ = row_centre(app, 1)
    edge = app.js(f"{scroller}.getBoundingClientRect().bottom")
    mouse(app, "mouseMoved", x, y, 0)
    mouse(app, "mousePressed", x, y)
    for n in range(1, 11):
        mouse(app, "mouseMoved", x, y + (edge - 6 - y) * n / 10)
        time.sleep(0.03)
    time.sleep(1.2)
    top = app.js(f"{scroller}.scrollTop")
    mouse(app, "mouseReleased", x, edge - 6, 0)
    check(top > 40, f"holding near the bottom edge should scroll the outline: {top}")
    app.wait("!document.querySelector('.lift-ghost')", 3, "the drag to end")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_touch_hold_and_drag_moves_a_section(app):
    open_with_subsections(app)
    index = row_index(app, STEAM)
    target = row_index(app, EVIDENCE)
    x, y, _ = row_centre(app, index)
    _, _, bottom = row_centre(app, target)
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y, "id": 1}]})
    time.sleep(0.55)
    for n in range(1, 13):
        app.browser.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x, "y": y + (bottom - 2 - y) * n / 12, "id": 1}]})
        time.sleep(0.03)
    time.sleep(0.3)
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    app.wait(f"{HEADINGS}.indexOf({json.dumps(STEAM)}) > {HEADINGS}.indexOf({json.dumps(EVIDENCE)})", 6, "the touch drag to move the section")
    after = app.js(HEADINGS)
    check(after.index(MILLS) == after.index(STEAM) + 1, f"Mills should travel with the touch drag: {after}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [
    test_outline_keys_move_a_section_with_its_sub_sections,
    test_editor_keys_move_the_section_or_the_paragraph,
    test_dragging_a_heading_carries_its_sub_sections_with_a_drop_line,
    test_dragging_near_the_edge_scrolls_the_outline,
    test_touch_hold_and_drag_moves_a_section,
]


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
