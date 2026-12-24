import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App

DATA = [
    ["Region", "Q1 sales", "Q2 sales", "Notes"],
    ["North", "1,204", "1,310", "Strong start after the spring launch"],
    ["South", "980", "1,045", "Steady"],
    ["East", "1,502", "1,488", "New store opened in March"],
    ["West", "760", "812", ""],
]
EDITOR = "!!SHEET.root && document.querySelectorAll('.sheet-table td[data-r]').length > 3"
BLOCK = "(() => { const lines = S.source.split(String.fromCharCode(10)); const i = lines.findIndex((l) => l.startsWith(':::table') || l.startsWith(':::chart')); const j = lines.findIndex((l, k) => k > i && l.trim() === ':::'); return lines.slice(i, j + 1).join(String.fromCharCode(10)); })()"
KEYS = {"Tab": 9, "Enter": 13, "Escape": 27, "ArrowLeft": 37, "ArrowUp": 38, "ArrowRight": 39, "ArrowDown": 40}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def size(app, width=1700, height=1000, scale=1.5, touch=False):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": touch})
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": touch, "maxTouchPoints": 5 if touch else 1})


def open_table(app, data=DATA, kind="table", **view):
    size(app, **view)
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js(f"flowInsertTemplate(TEMPLATES.find((t) => t.id === '{kind}'))")
    app.wait(EDITOR, 20, f"the {kind} editor")
    time.sleep(0.8)
    app.js(f"SHEET.grid.rows = {json.dumps(data)}; drawSheet(); sheetCommit(100); 0")
    app.wait(f"S.source.includes({json.dumps(data[-1][0])}) && S.lastSent === S.source && !S.dirty", 30, "the data in the essay")
    app.js("SHEET.root.scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.8)


def box(app, selector):
    return app.js(f"(() => {{ const el = document.querySelector({json.dumps(selector)}); if (!el) return null; const r = el.getBoundingClientRect(); return {{ x: r.left + r.width / 2, y: r.top + r.height / 2, left: r.left, top: r.top, right: r.right, bottom: r.bottom, w: r.width, h: r.height }}; }})()")


def cell(app, r, c):
    found = box(app, f'.sheet-scroll > .sheet-table td[data-r="{r}"][data-c="{c}"]')
    check(found, f"cell {r},{c} should exist")
    return found


def mouse(app, kind, x, y, button="none", buttons=0, count=0, mods=0):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": button, "buttons": buttons, "clickCount": count, "modifiers": mods})


def move(app, x, y, steps=1, start=None, held=False):
    if start:
        for i in range(1, steps + 1):
            mouse(app, "mouseMoved", start[0] + (x - start[0]) * i / steps, start[1] + (y - start[1]) * i / steps, "left" if held else "none", 1 if held else 0)
            time.sleep(0.025)
    else:
        mouse(app, "mouseMoved", x, y, "left" if held else "none", 1 if held else 0)


def click(app, x, y, count=1, mods=0):
    move(app, x, y)
    time.sleep(0.05)
    mouse(app, "mousePressed", x, y, "left", 1, count, mods)
    mouse(app, "mouseReleased", x, y, "left", 0, count, mods)


def drag(app, start, end, steps=16):
    move(app, *start)
    time.sleep(0.15)
    mouse(app, "mousePressed", start[0], start[1], "left", 1, 1)
    move(app, end[0], end[1], steps, start, held=True)
    time.sleep(0.3)
    mouse(app, "mouseReleased", end[0], end[1], "left", 0, 1)


def key(app, name, mods=0):
    code = KEYS.get(name) or ord(name.upper())
    base = {"key": name, "code": name if name in KEYS else f"Key{name.upper()}", "modifiers": mods, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="rawKeyDown"))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))


def undo(app):
    key(app, "z", 2)
    time.sleep(0.6)


def touch(app, x, y, hold=0.05):
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y, "id": 1}]})
    time.sleep(hold)
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


def grid(app):
    return app.js("SHEET.grid.rows.map((row) => row.slice())")


def dot(app, axis, at):
    selector = f'.row-handle[data-r="{at}"] .sheet-grip' if axis == "row" else f'.col-handle[data-c="{at}"] .sheet-grip'
    found = box(app, f".sheet-table {selector}")
    check(found, f"the {axis} {at} dot should exist")
    return found


def settle(app):
    app.wait("!S.dirty && S.lastSent === S.source", 30, "the essay to settle")
    time.sleep(0.3)


def no_errors(app):
    errors = [error for error in json.loads(app.errors() or "[]") if "ResizeObserver loop" not in error]
    check(not errors, f"no page errors: {errors}")


def sample_glide(app, act, wait=0.9):
    app.js("window.__glide = []; window.__glideOn = true; (function tick() { if (!window.__glideOn) return; const g = SHEET.glide; if (g && g.at) window.__glide.push([performance.now(), g.at.x, g.at.y, g.at.w, g.at.h]); requestAnimationFrame(tick); })(); 0")
    act()
    time.sleep(wait)
    return app.js("(() => { window.__glideOn = false; return window.__glide; })()")


def test_highlight_glides_between_cells(app):
    for view in ({"width": 1700, "height": 1000, "scale": 1.5}, {"width": 1280, "height": 720, "scale": 1}):
        open_table(app, **view)
        a = cell(app, 1, 1)
        click(app, a["x"], a["y"])
        time.sleep(0.7)
        b = cell(app, 3, 3)
        frames = sample_glide(app, lambda: click(app, b["x"], b["y"]))
        shown = app.js(
            """(() => {
          const look = (el) => getComputedStyle(el);
          const glides = [...SHEET.root.querySelectorAll('.sheet-glide')].filter((el) => Number(look(el).opacity) > 0.5);
          const g = glides[0].getBoundingClientRect();
          const td = SHEET.root.querySelector('td[data-r="3"][data-c="3"]').getBoundingClientRect();
          const row = [...SHEET.root.querySelectorAll('.sheet-cross')].map((el) => el.getBoundingClientRect());
          return { glides: glides.length, off: Math.max(Math.abs(g.left - td.left), Math.abs(g.top - td.top), Math.abs(g.right - td.right), Math.abs(g.bottom - td.bottom)), radius: parseFloat(look(glides[0]).borderTopLeftRadius), cross: row.filter((r) => r.width > 1 && r.height > 1).length, focus: document.activeElement.dataset.r + ',' + document.activeElement.dataset.c };
        })()"""
        )
        check(shown["glides"] == 1, f"{view}: one highlight, never two: {shown}")
        check(shown["off"] < 1.5, f"{view}: the highlight should rest exactly on the clicked cell: {shown}")
        check(shown["radius"] > 2, f"{view}: the highlight should be rounded: {shown}")
        check(shown["cross"] >= 3, f"{view}: the active row and column should carry a faint crosshair: {shown}")
        check(shown["focus"] == "3,3", f"{view}: the clicked cell should take the caret: {shown}")
        xs = [frame[1] for frame in frames]
        moving = [x for x in xs if abs(x - xs[0]) > 0.5 and abs(x - xs[-1]) > 0.5]
        check(len(moving) >= 4, f"{view}: the highlight should glide over several frames, not jump: {len(moving)} frames in motion")
        span = xs[-1] - xs[0]
        overshoot = max((x - xs[-1]) * (1 if span > 0 else -1) for x in xs)
        check(overshoot < 1.0, f"{view}: a critically damped glide should not overshoot: {overshoot:.2f}px")
        steps = [b - a for a, b in zip(xs, xs[1:])]
        check(all(step * span >= -0.01 for step in steps), f"{view}: the glide should travel one way only: {steps}")
    no_errors(app)


def test_edge_plus_inserts_rows_and_columns(app):
    open_table(app)
    a = cell(app, 2, 1)
    click(app, a["x"], a["y"])
    before = app.js(BLOCK)
    east = cell(app, 3, 0)
    move(app, east["left"] - 14, east["top"] + 1)
    time.sleep(0.5)
    plus = box(app, '.sheet-plus.on[data-axis="row"]')
    guide = app.js("(() => { const g = SHEET.root.querySelector('.sheet-guide.on'); return g ? g.getBoundingClientRect().width : 0; })()")
    check(plus and plus["w"] < 30, f"a small round + should appear at the row border: {plus}")
    check(guide > east["w"] * 2, f"a thin guide should run across the table: {guide}")
    move(app, plus["x"], plus["y"])
    time.sleep(0.2)
    app.js("window.__east = []; window.__eastOn = true; (function tick() { if (!window.__eastOn) return; const td = [...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-c=\"0\"]')].find((cell) => cell.textContent === 'East'); if (td) window.__east.push(td.getBoundingClientRect().top); requestAnimationFrame(tick); })(); 0")
    click(app, plus["x"], plus["y"])
    time.sleep(0.05)
    growing = app.js("[...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r=\"3\"]')].filter((td) => td.getAnimations().length).length")
    time.sleep(0.9)
    tops = app.js("(() => { window.__eastOn = false; return window.__east; })()")
    rows = grid(app)
    check([row[0] for row in rows] == ["Region", "North", "South", "", "East", "West"], f"the new row should open between South and East: {[row[0] for row in rows]}")
    check(growing == 4, f"every cell of the new row should grow open: {growing}")
    check(len({round(top, 1) for top in tops}) >= 5 and tops[-1] > tops[0], f"the rows below should be pushed down over several frames, not jump: {tops}")
    check(app.js("document.activeElement.dataset.r") == "3", "the caret should land in the new row")
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should remove the inserted row")
    top = cell(app, 0, 2)
    move(app, top["left"] + 1, top["top"] - 13)
    time.sleep(0.5)
    plus = box(app, '.sheet-plus.on[data-axis="col"]')
    check(plus, "a + should appear at the column border along the top edge")
    move(app, plus["x"], plus["y"])
    click(app, plus["x"], plus["y"])
    time.sleep(0.9)
    check(grid(app)[0] == ["Region", "Q1 sales", "", "Q2 sales", "Notes"], f"the new column should open before Q2: {grid(app)[0]}")
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should remove the inserted column")
    no_errors(app)


def test_tab_in_the_last_cell_adds_a_row(app):
    open_table(app)
    last = cell(app, 4, 3)
    click(app, last["x"], last["y"])
    before = app.js(BLOCK)
    key(app, "Tab")
    time.sleep(0.05)
    growing = app.js("[...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r=\"5\"]')].filter((td) => td.getAnimations().length).length")
    time.sleep(0.8)
    check(len(grid(app)) == 6, f"Tab in the last cell should add a row: {len(grid(app))}")
    check(growing == 4, f"the new row should grow open: {growing}")
    check(app.js("document.activeElement.dataset.r + ',' + document.activeElement.dataset.c") == "5,0", "the caret should move to the first cell of the new row")
    app.browser.type("Total")
    settle(app)
    check("| Total |" in app.js(BLOCK), "typing in the new row should reach the essay")
    undo(app)
    settle(app)
    check("Total" not in app.js(BLOCK) and len(grid(app)) == 6, "the first undo should take back the typing only")
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "the second undo should take back the new row")
    no_errors(app)


def test_drag_reorders_rows_and_columns(app):
    open_table(app)
    a = cell(app, 3, 1)
    click(app, a["x"], a["y"])
    before = app.js(BLOCK)
    move(app, a["x"], a["y"])
    time.sleep(0.3)
    grip = dot(app, "row", 3)
    check(app.js("Number(getComputedStyle(SHEET.root.querySelector('.row-handle[data-r=\"3\"] .sheet-grip')).opacity)") > 0.9, "the row dot should show where the pointer is")
    target = cell(app, 1, 0)
    move(app, grip["x"], grip["y"])
    time.sleep(0.2)
    mouse(app, "mousePressed", grip["x"], grip["y"], "left", 1, 1)
    move(app, grip["x"], target["top"] + 3, 14, (grip["x"], grip["y"]), held=True)
    time.sleep(0.35)
    live = app.js(
        """(() => {
      const row = (r) => SHEET.root.querySelector(`.sheet-scroll > .sheet-table th.row-handle[data-r="${r}"]`).getBoundingClientRect().top;
      const flies = [...SHEET.root.querySelectorAll('.sheet-fly')].map((fly) => [Number(fly.dataset.line), fly.getBoundingClientRect().top - row(Number(fly.dataset.line))]);
      const east = SHEET.root.querySelector('.sheet-scroll > .sheet-table th.row-handle[data-r="3"]').parentNode.getBoundingClientRect().height;
      return { ghost: !!SHEET.root.querySelector('.sheet-ghost'), flies, east, slot: [...SHEET.root.querySelectorAll('td.sheet-slot')].map((td) => Number(td.dataset.r)), moved: [...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td')].filter((td) => td.style.transform || getComputedStyle(td).transform !== 'none').length };
    })()"""
    )
    check(live["ghost"] and live["slot"].count(3) == 4, f"the dragged row should lift off and leave a slot: {live}")
    check(sorted(line for line, _ in live["flies"]) == [1, 2] and all(abs(shift - live["east"]) < 3 for _, shift in live["flies"]), f"the other rows should slide out of the way live: {live}")
    check(live["moved"] == 0, f"no table cell should move, so the rules stay put: {live}")
    mouse(app, "mouseReleased", grip["x"], target["top"] + 3, "left", 0, 1)
    time.sleep(0.9)
    check([row[0] for row in grid(app)] == ["Region", "East", "North", "South", "West"], f"East should move to the top of the body: {[row[0] for row in grid(app)]}")
    check([row[3] for row in grid(app)][1] == "New store opened in March", "the whole row should travel together")
    check(not app.js("!!SHEET.root.querySelector('.sheet-ghost, td.sheet-slot')"), "the drag should leave nothing behind")
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should put the rows back")
    b = cell(app, 2, 1)
    move(app, b["x"], b["y"])
    time.sleep(0.3)
    grip = dot(app, "col", 1)
    after = cell(app, 0, 2)
    move(app, grip["x"], grip["y"])
    time.sleep(0.2)
    mouse(app, "mousePressed", grip["x"], grip["y"], "left", 1, 1)
    move(app, after["left"] + after["w"] * 0.85, grip["y"], 14, (grip["x"], grip["y"]), held=True)
    time.sleep(0.35)
    mouse(app, "mouseReleased", after["left"] + after["w"] * 0.85, grip["y"], "left", 0, 1)
    time.sleep(0.9)
    check(grid(app)[0] == ["Region", "Q2 sales", "Q1 sales", "Notes"], f"Q1 should move after Q2: {grid(app)[0]}")
    check(grid(app)[1][1:3] == ["1,310", "1,204"], f"the column values should travel with their heading: {grid(app)[1]}")
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should put the columns back")
    header = dot(app, "row", 0)
    check(app.js("!sheetMovable('row', 0)"), f"the header row should stay put: {header}")
    no_errors(app)


def test_column_options_follow_their_columns(app):
    open_table(app)
    app.js("rowSet(S.panel.model, 'align', 'l r c l'); rowSet(S.panel.model, 'widths', '20 15 25 40'); drawSheet(); sheetCommit(100); 0")
    settle(app)
    before = app.js(BLOCK)
    a = cell(app, 2, 1)
    move(app, a["x"], a["y"])
    time.sleep(0.3)
    grip = dot(app, "col", 1)
    after = cell(app, 0, 2)
    move(app, grip["x"], grip["y"])
    time.sleep(0.2)
    mouse(app, "mousePressed", grip["x"], grip["y"], "left", 1, 1)
    move(app, after["left"] + after["w"] * 0.85, grip["y"], 14, (grip["x"], grip["y"]), held=True)
    time.sleep(0.35)
    mouse(app, "mouseReleased", after["left"] + after["w"] * 0.85, grip["y"], "left", 0, 1)
    time.sleep(0.9)
    check(grid(app)[0] == ["Region", "Q2 sales", "Q1 sales", "Notes"], f"Q1 should move after Q2: {grid(app)[0]}")
    options = app.js("[rowGet(S.panel.model, 'align'), rowGet(S.panel.model, 'widths')]")
    check(options == ["l c r l", "20 25 15 40"], f"the align list and widths should travel with their columns: {options}")
    settle(app)
    top = cell(app, 0, 1)
    move(app, top["left"] + 1, top["top"] - 13)
    time.sleep(0.5)
    plus = box(app, '.sheet-plus.on[data-axis="col"]')
    check(plus, "a + should appear at the column border")
    move(app, plus["x"], plus["y"])
    click(app, plus["x"], plus["y"])
    time.sleep(0.9)
    options = app.js("[rowGet(S.panel.model, 'align').split(' ').length, rowGet(S.panel.model, 'widths').split(' ').length]")
    check(options == [5, 5], f"a new column should get its own align and width: {options}")
    settle(app)
    check(not [i for i in app.js("S.issues") if i["level"] == "error"], f"the table should build without errors: {app.js('S.issues')}")
    undo(app)
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "two undos should restore the columns and their options")
    no_errors(app)


def test_range_selection_and_merge(app):
    open_table(app)
    a = cell(app, 1, 1)
    click(app, a["x"], a["y"])
    before = app.js(BLOCK)
    b = cell(app, 2, 2)
    drag(app, (a["x"], a["y"]), (b["x"], b["y"]), 8)
    time.sleep(0.6)
    shown = app.js(
        """(() => {
      const g = SHEET.root.querySelector('.sheet-glide').getBoundingClientRect();
      const tl = SHEET.root.querySelector('td[data-r="1"][data-c="1"]').getBoundingClientRect();
      const br = SHEET.root.querySelector('td[data-r="2"][data-c="2"]').getBoundingClientRect();
      const pill = SHEET.root.querySelector('.sheet-pill');
      const buttons = [...pill.querySelectorAll('.sheet-pill-btn')].filter((b) => !b.hidden).map((b) => b.dataset.kind);
      const paint = [...SHEET.root.querySelectorAll('td.picked')].map((td) => getComputedStyle(td).backgroundColor);
      return { picked: SHEET.picked.size, off: Math.max(Math.abs(g.left - tl.left), Math.abs(g.top - tl.top), Math.abs(g.right - br.right), Math.abs(g.bottom - br.bottom)), range: SHEET.layer.classList.contains('range'), pill: pill.classList.contains('on'), buttons, paint: [...new Set(paint)] };
    })()"""
    )
    check(shown["picked"] == 4 and shown["range"], f"dragging across cells should pick a range: {shown}")
    check(shown["off"] < 1.5, f"one rounded region should cover the range exactly: {shown}")
    check(shown["paint"] == ["rgb(255, 255, 255)"], f"cells should not paint their own selection boxes: {shown}")
    check(shown["pill"] and shown["buttons"][:1] == ["merge"] and "clear" in shown["buttons"], f"the action pill should appear with merge first: {shown}")
    key(app, "ArrowDown", 8)
    time.sleep(0.4)
    check(app.js("SHEET.picked.size") == 6, f"Shift+Down should grow the range: {app.js('[...SHEET.picked]')}")
    key(app, "ArrowUp", 8)
    time.sleep(0.4)
    merge = box(app, '.sheet-pill.on .sheet-pill-btn[data-kind="merge"]')
    check(merge, "the merge button should be visible")
    move(app, merge["x"], merge["y"])
    time.sleep(0.2)
    click(app, merge["x"], merge["y"])
    time.sleep(0.8)
    merged = app.js("(() => { const td = SHEET.root.querySelector('td[data-r=\"1\"][data-c=\"1\"]'); return [td.colSpan, td.rowSpan, td.textContent]; })()")
    check(merged[:2] == [2, 2], f"the four cells should merge into one: {merged}")
    check(all(word in merged[2] for word in ("1,204", "1,310", "980", "1,045")), f"merging should keep every value: {merged}")
    settle(app)
    check("<<" in app.js(BLOCK) and "^^" in app.js(BLOCK), "the merge should save in the essay")
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should unmerge")
    no_errors(app)


def test_column_resize_and_fit(app):
    open_table(app)
    a = cell(app, 1, 3)
    click(app, a["x"], a["y"])
    before = app.js(BLOCK)
    border = cell(app, 2, 3)
    move(app, border["left"] + 1, border["y"])
    time.sleep(0.4)
    check(app.js("SHEET.hover && SHEET.hover.edge") == 3, "hovering a column border should offer resizing")
    check(app.js("getComputedStyle(SHEET.root.querySelector('.sheet-scroll')).cursor") == "col-resize", "the cursor should show a column resize")
    q2 = cell(app, 1, 2)["w"]
    mouse(app, "mousePressed", border["left"] + 1, border["y"], "left", 1, 1)
    move(app, border["left"] + 61, border["y"], 12, (border["left"] + 1, border["y"]), held=True)
    live = app.js("(() => { const g = SHEET.root.querySelector('.sheet-guide.on.held'); return g ? g.getBoundingClientRect().height : 0; })()")
    mouse(app, "mouseReleased", border["left"] + 61, border["y"], "left", 0, 1)
    time.sleep(0.6)
    check(live > border["h"] * 3, f"a guide line should follow the border while dragging: {live}")
    widths = app.js("rowGet(S.panel.model, 'widths')")
    check(widths and len(widths.split()) == 4, f"the new widths should save with the table: {widths}")
    grown = cell(app, 1, 2)["w"]
    check(grown > q2 + 40, f"the column should grow with the drag: {q2} -> {grown}")
    settle(app)
    printed = app.js("(() => { const lines = S.source.split(String.fromCharCode(10)); return lines.some((line) => /^widths: [\\d. ]+$/.test(line)); })()")
    check(printed, "the widths line should be in the essay so print matches")
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should restore the column widths")
    first = cell(app, 2, 1)
    move(app, first["left"] + 1, first["y"])
    time.sleep(0.3)
    click(app, first["left"] + 1, first["y"], 1)
    click(app, first["left"] + 1, first["y"], 2)
    time.sleep(1.0)
    fit = app.js("(() => { const td = SHEET.root.querySelector('td[data-r=\"1\"][data-c=\"0\"]'); const probe = document.createElement('span'); probe.style.cssText = 'position:absolute;white-space:nowrap;visibility:hidden'; probe.style.font = getComputedStyle(td).font; probe.textContent = 'Region'; document.body.append(probe); const w = probe.getBoundingClientRect().width; probe.remove(); return [td.getBoundingClientRect().width, w]; })()")
    check(fit[0] < fit[1] * 2.2, f"double clicking a border should fit the column to its content: {fit}")
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should restore the fitted column")
    no_errors(app)


def paste(app, r, c, text, html=""):
    app.js(
        f"""(() => {{ const td = SHEET.root.querySelector('td[data-r="{r}"][data-c="{c}"]'); td.focus(); const data = new DataTransfer(); data.setData('text/plain', {json.dumps(text)}); {f"data.setData('text/html', {json.dumps(html)});" if html else ''}
        td.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: data, bubbles: true, cancelable: true }})); return 0; }})()"""
    )


def test_paste_fills_and_grows_the_table(app):
    open_table(app)
    a = cell(app, 3, 2)
    click(app, a["x"], a["y"])
    before = app.js(BLOCK)
    paste(app, 3, 2, "11\t12\t13\n21\t22\t23\n31\t32\t33\n")
    time.sleep(0.05)
    inked = app.js("[...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td')].filter((td) => td.getAnimations().length).length")
    time.sleep(0.9)
    rows = grid(app)
    check(len(rows) == 6 and len(rows[0]) == 5, f"the paste should grow the table to fit: {len(rows)}x{len(rows[0])}")
    check(rows[3][2:5] == ["11", "12", "13"] and rows[5][2:5] == ["31", "32", "33"], f"pasted values should land from the cell: {rows}")
    check(rows[1][0] == "North" and rows[3][1] == "1,502", f"cells outside the paste should stay: {rows}")
    check(inked >= 9, f"the new and filled cells should ease in: {inked}")
    check(app.js("SHEET.picked.size") == 9, "the pasted block should stay selected")
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should take back the whole paste")
    paste(app, 4, 0, 'Name,Score\n"Ada, Countess",91\nAlan,88\n')
    time.sleep(0.9)
    rows = grid(app)
    check(rows[4][:2] == ["Name", "Score"] and rows[5][:2] == ["Ada, Countess", "91"] and rows[6][:2] == ["Alan", "88"], f"CSV should paste as cells with quoted commas kept: {rows[4:]}")
    no_errors(app)


def test_line_menu_sorts_aligns_and_names_the_header(app):
    open_table(app)
    a = cell(app, 2, 1)
    click(app, a["x"], a["y"])
    move(app, a["x"], a["y"])
    time.sleep(0.3)
    grip = dot(app, "col", 1)
    move(app, grip["x"], grip["y"])
    mouse(app, "mousePressed", grip["x"], grip["y"], "right", 2, 1)
    mouse(app, "mouseReleased", grip["x"], grip["y"], "right", 0, 1)
    time.sleep(0.5)
    labels = app.js("[...document.querySelectorAll('.menu .list-row')].map((b) => b.textContent.replace(/\\s+/g, ' ').trim())")
    check(labels[:4] == ["Insert column left", "Insert column right", "Sort A to Z", "Sort Z to A"], f"right click on a column dot should open the column menu: {labels}")
    check(any(label.startswith("Delete column") for label in labels), f"the menu should offer delete: {labels}")
    app.js("[...document.querySelectorAll('.menu .list-row')].find((b) => b.textContent.includes('Sort Z to A')).click(); 0")
    time.sleep(0.9)
    check([row[1] for row in grid(app)] == ["Q1 sales", "1,502", "1,204", "980", "760"], f"sorting should order the numbers and keep the header: {[row[1] for row in grid(app)]}")
    check([row[0] for row in grid(app)] == ["Region", "East", "North", "South", "West"], "whole rows should travel with the sort")
    undo(app)
    settle(app)
    check([row[0] for row in grid(app)] == ["Region", "North", "South", "East", "West"], "one undo should take back the sort")
    no_errors(app)


def test_touch_long_press_opens_the_line_menu(app):
    for width, height in ((1180, 820), (390, 844)):
        open_table(app, width=width, height=height, scale=2, touch=True)
        a = cell(app, 2, 1)
        touch(app, a["x"], a["y"])
        time.sleep(0.8)
        shown = app.js("({ touch: SHEET.touch, held: [...SHEET.root.querySelectorAll('.held .sheet-grip')].map((d) => Number(getComputedStyle(d).opacity)), plus: [...SHEET.root.querySelectorAll('.sheet-plus.on')].map((b) => { const r = b.getBoundingClientRect(); const hit = parseFloat(getComputedStyle(b, '::before').width); return [b.dataset.axis, Math.round(r.width), Math.round(hit)]; }) })")
        check(shown["touch"] and len(shown["held"]) == 2 and min(shown["held"]) > 0.9, f"{width}px: tapping a cell should show its row and column dots: {shown}")
        check(len(shown["plus"]) == 2 and all(p[1] <= 24 and p[2] >= 40 for p in shown["plus"]), f"{width}px: the + targets should look small but take a thumb: {shown}")
        hit = app.js("parseFloat(getComputedStyle(SHEET.root.querySelector('.row-handle[data-r=\"2\"] .sheet-grip'), '::before').width)")
        check(hit >= 40, f"{width}px: the dot should take a thumb: {hit}")
        grip = dot(app, "row", 2)
        touch(app, grip["x"], grip["y"], hold=0.8)
        time.sleep(0.6)
        labels = app.js("[...document.querySelectorAll('.menu .list-row')].map((b) => b.textContent.replace(/\\s+/g, ' ').trim())")
        check(labels[:2] == ["Insert row above", "Insert row below"] and any(label.startswith("Delete row") for label in labels), f"{width}px: a long press on the dot should open the row menu: {labels}")
        check(app.js("pickedAxis()") == "row", f"{width}px: the long pressed row should be picked")
        app.js("closeMenu(); 0")
        time.sleep(0.3)
    no_errors(app)


def test_typing_stays_quick(app):
    rows = [["Region", "Q1 sales", "Q2 sales", "Q3 sales", "Notes"]] + [[f"Region {n}", f"{1000 + n * 37:,}", f"{1100 + n * 41:,}", f"{900 + n * 29:,}", "A longer note that wraps across the cell when it grows" if n % 3 == 0 else "Short"] for n in range(1, 13)]
    open_table(app, rows)
    a = cell(app, 6, 4)
    click(app, a["x"], a["y"])
    app.js("(() => { window.__lat = []; window.__work = []; let t0 = 0; let shared = 0; const save = window.commitPanel; window.commitPanel = function () { const at = performance.now(); try { return save.apply(this, arguments); } finally { shared += performance.now() - at; } }; document.addEventListener('input', () => { t0 = performance.now(); shared = 0; }, true); window.addEventListener('input', () => window.__work.push(performance.now() - t0 - shared)); document.addEventListener('keydown', () => { const at = performance.now(); requestAnimationFrame(() => setTimeout(() => window.__lat.push(performance.now() - at), 0)); }, true); return 0; })()")
    for char in "the quick brown fox jumps over the lazy dog":
        code = 32 if char == " " else ord(char.upper())
        base = {"key": char, "code": "Space" if char == " " else f"Key{char.upper()}", "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown", text=char))
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
        time.sleep(0.06)
    time.sleep(1.2)
    lat = sorted(app.js("window.__lat"))
    work = sorted(app.js("window.__work"))
    check(len(lat) >= 30 and len(work) >= 30, f"every key should be measured: {len(lat)}, {len(work)}")
    median = statistics.median(lat)
    p90 = lat[int(len(lat) * 0.9)]
    print(f"        typing: median {median:.1f}ms, p90 {p90:.1f}ms to the next frame; table work per key median {statistics.median(work):.2f}ms, worst {work[-1]:.2f}ms over {len(lat)} keys")
    check(statistics.median(work) < 1.5 and work[-1] < 8, f"the table's own work for a typed key should cost almost nothing: median {statistics.median(work):.2f}ms, worst {work[-1]:.2f}ms")
    check(median < 40 and p90 < 60, f"typing in a cell should reach the screen within a frame or two: median {median:.1f}ms, p90 {p90:.1f}ms")
    text = app.js("SHEET.root.querySelector('td[data-r=\"6\"][data-c=\"4\"]').textContent")
    check("the quick brown fox jumps over the lazy dog" in text, f"the typing should land in the cell: {text}")
    no_errors(app)


SALES = [
    "| Region | Q1 sales | Q2 sales | Notes |",
    "|---|---|---|---|",
    "| North | 1,204 | 1,310 | Strong start after the spring launch, with a second wave of orders in May that lasted well into the summer |",
    "| South | 980 | 1,045 | Steady |",
    "| East | 1,502 | 1,488 | New store opened in March |",
    "| West and Far West | 760 | << | Merged across both quarters |",
    "| Islands | 410 | 455 | Ferry delays |",
    "| ^^ | 12 | 14 | Late returns |",
    "| Total | 4,868 | 4,302 | |",
]
SURVEY = ["Name,Score,Comment", '"Lovelace, Ada",91,Excellent', "Turing,88,Very good", "Hopper,95,Outstanding"]
TARGET = """(() => {
  const g = SHEET.root.querySelector('.sheet-glide').getBoundingClientRect();
  const cells = SHEET.picked.size ? [...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td.picked')] : [SHEET.active];
  const rects = cells.map((td) => td.getBoundingClientRect());
  const box = { left: Math.min(...rects.map((r) => r.left)), top: Math.min(...rects.map((r) => r.top)), right: Math.max(...rects.map((r) => r.right)), bottom: Math.max(...rects.map((r) => r.bottom)) };
  return Math.max(Math.abs(g.left - box.left), Math.abs(g.top - box.top), Math.abs(g.right - box.right), Math.abs(g.bottom - box.bottom));
})()"""
RULES = """(() => {
  const table = SHEET.root.querySelector('.sheet-scroll > .sheet-table');
  const rows = [...table.querySelectorAll(':scope > tr:not(.sheet-handles)')];
  const head = rows.find((tr) => tr.classList.contains('head'));
  const last = rows[rows.length - 1];
  const box = table.getBoundingClientRect();
  const at = (tr, side) => {
    const r = tr.querySelector('td').getBoundingClientRect();
    return side === 'top' ? r.top + 1.5 : r.bottom - 1.5;
  };
  const lines = [[rows[0], at(rows[0], 'top')], [last, at(last, 'bottom')]];
  if (head) lines.push([head, at(head, 'bottom')]);
  let broken = 0;
  lines.forEach(([tr, y]) => {
    for (let i = 1; i < 16; i += 1) {
      const hit = document.elementFromPoint(box.left + (box.width * i) / 16, y);
      if (!(hit && hit.closest && (hit.closest('tr') === tr || hit.closest('.sheet-grip')))) broken += 1;
    }
  });
  const moved = [...table.querySelectorAll('td')].filter((td) => getComputedStyle(td).transform !== 'none' || getComputedStyle(td).translate !== 'none').length;
  return [broken, moved];
})()"""


def setup(app, options, body, kind="table", **view):
    size(app, **view)
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js(f"flowInsertTemplate(TEMPLATES.find((t) => t.id === '{kind}'))")
    app.wait(EDITOR, 20, f"the {kind} editor")
    time.sleep(0.8)
    app.js(f"(() => {{ const model = S.panel.model; const given = {json.dumps(options)}; if (given.caption && typeof captionTurn === 'function') captionTurn(model, true); Object.entries(given).forEach(([key, value]) => rowSet(model, key, value)); model.body = {json.dumps(body)}; commitPanel(100); openSheet(S.panel.range); return 0; }})()")
    app.wait(EDITOR, 20, "the editor to reopen")
    app.wait(f"S.source.includes({json.dumps(body[-1])}) && S.lastSent === S.source && !S.dirty", 30, "the data in the essay")
    app.js("SHEET.root.scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.9)


def type_text(app, text, pause=0.05):
    for char in text:
        code = 32 if char == " " else ord(char.upper())
        base = {"key": char, "code": "Space" if char == " " else f"Key{char.upper()}", "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown", text=char))
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
        time.sleep(pause)


def raw_key(app, name, code):
    base = {"key": name, "code": name, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="rawKeyDown"))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))


def tdrag(app, start, end, steps=14):
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": start[0], "y": start[1], "id": 1}]})
    time.sleep(0.05)
    for i in range(1, steps + 1):
        app.browser.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": start[0] + (end[0] - start[0]) * i / steps, "y": start[1] + (end[1] - start[1]) * i / steps, "id": 1}]})
        time.sleep(0.03)
    time.sleep(0.35)
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})


def watch(app, code):
    app.js(f"window.__seen = []; window.__on = true; (function tick() {{ if (!window.__on) return; try {{ window.__seen.push({code}); }} catch (e) {{ window.__seen.push(String(e)); }} requestAnimationFrame(tick); }})(); 0")


def seen(app):
    return app.js("(() => { window.__on = false; return window.__seen; })()")


def show_dots(app, r, c):
    spot = cell(app, r, c)
    move(app, spot["x"], spot["y"])
    time.sleep(0.4)


def test_csv_with_quoted_commas_survives_editing(app):
    setup(app, {}, SURVEY)
    before = app.js(BLOCK)
    check(app.js("SHEET.grid.rows.map((row) => row.length)") == [3, 3, 3, 3] and app.js("SHEET.grid.rows[1][0]") == "Lovelace, Ada", f"a quoted comma should stay inside its cell: {app.js('SHEET.grid.rows')}")
    turing = cell(app, 2, 0)
    click(app, turing["right"] - 4, turing["y"])
    time.sleep(0.3)
    type_text(app, "s")
    settle(app)
    lines = app.js(BLOCK).split("\n")
    check('"Lovelace, Ada",91,Excellent' in lines and "Turings,88,Very good" in lines, f"the table should stay CSV with the quoted field intact: {lines}")
    check(app.js("sheetRead(S.panel.model.body).rows") == [["Name", "Score", "Comment"], ["Lovelace, Ada", "91", "Excellent"], ["Turings", "88", "Very good"], ["Hopper", "95", "Outstanding"]], "the saved block should read back as the same three columns")
    check(not [i for i in app.js("S.issues") if i["level"] == "error"], f"the CSV table should still build: {app.js('S.issues')}")
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, f"one undo should return the exact original text: {app.js(BLOCK)}")
    check(app.js("sheetRead(['Farm;Yield;Note', 'Ashby;1,5;\"wet; late\"']).rows") == [["Farm", "Yield", "Note"], ["Ashby", "1,5", "wet; late"]], "semicolon CSV should read the way print reads it")
    check(app.js("sheetWrite({ rows: [['a, b', 'say \"hi\"', 'c']], csv: true, delim: ',' })") == ['"a, b","say ""hi""",c'], "fields with commas or quotes should be quoted")
    no_errors(app)


def test_highlight_rests_on_the_cell_after_every_change(app):
    open_table(app)
    steps = (
        ("delete row", "changeShape('delRows')"),
        ("delete column", "changeShape('delCols')"),
        ("insert column", "changeShape('colRight')"),
        ("insert row", "changeShape('rowBelow')"),
        ("sort", "sheetSort(1, true)"),
        ("paste", "(() => { const td = SHEET.root.querySelector('td[data-r=\"2\"][data-c=\"1\"]'); const data = new DataTransfer(); data.setData('text/plain', '7\\t8\\t9\\t10\\n11\\t12\\t13\\t14\\n'); td.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true })); return 0; })()"),
    )
    for name, act in steps:
        spot = cell(app, 2, 1)
        click(app, spot["x"], spot["y"])
        time.sleep(0.5)
        watch(app, RULES)
        app.js(f"{act}; 0")
        time.sleep(1.0)
        frames = seen(app)
        off = app.js(TARGET)
        check(off < 1.5, f"{name}: the highlight should rest on its cell a second later: {off:.2f}px off")
        check(len(frames) >= 10 and all(f == [0, 0] for f in frames), f"{name}: the rules should stay whole and no cell should move: {[f for f in frames if f != [0, 0]][:4]}")
    no_errors(app)


def test_rules_stay_whole_while_a_merged_table_moves(app):
    setup(app, {"caption": "Sales by region", "total": "yes"}, SALES)
    for name, act, r, c in (("insert column", "changeShape('colRight')", 2, 3), ("delete column", "changeShape('delCols')", 2, 4), ("delete row", "changeShape('delRows')", 2, 3), ("insert row", "changeShape('rowAbove')", 2, 3)):
        spot = cell(app, r, c)
        click(app, spot["x"], spot["y"])
        time.sleep(0.5)
        watch(app, RULES)
        app.js(f"{act}; 0")
        time.sleep(1.0)
        frames = seen(app)
        check(len(frames) >= 10 and all(f == [0, 0] for f in frames), f"{name}: the top, header and bottom rules should stay whole in every frame: {[f for f in frames if f != [0, 0]][:4]}")
        check(app.js(TARGET) < 1.5, f"{name}: the highlight should land on its cell")
    check([row[0] for row in grid(app)][-1] == "Total", f"the total row should stay last: {grid(app)}")
    no_errors(app)


def test_backspace_on_a_picked_line_clears_it(app):
    open_table(app)
    a = cell(app, 3, 1)
    click(app, a["x"], a["y"])
    before = app.js(BLOCK)
    show_dots(app, 3, 1)
    grip = dot(app, "row", 3)
    target = cell(app, 1, 0)
    move(app, grip["x"], grip["y"])
    time.sleep(0.2)
    app.js("window.__land = []; window.__lon = true; (function tick() { if (!window.__lon) return; const td = SHEET.root.querySelector('.sheet-scroll > .sheet-table td[data-r=\"1\"][data-c=\"0\"]'); window.__land.push([td ? td.textContent : '', td ? getComputedStyle(td).color : '', SHEET.root.querySelectorAll('.sheet-ghost, .sheet-fly').length]); requestAnimationFrame(tick); })(); 0")
    mouse(app, "mousePressed", grip["x"], grip["y"], "left", 1, 1)
    move(app, grip["x"], target["top"] + 3, 14, (grip["x"], grip["y"]), held=True)
    time.sleep(0.35)
    mouse(app, "mouseReleased", grip["x"], target["top"] + 3, "left", 0, 1)
    time.sleep(0.9)
    land = app.js("(() => { window.__lon = false; return window.__land; })()")
    blinks = [frame for frame in land if frame[0] == "East" and not frame[2] and frame[1] != "rgb(20, 20, 20)"]
    check(not blinks, f"the landed row should never blink empty: {blinks[:3]}")
    check([row[0] for row in grid(app)] == ["Region", "East", "North", "South", "West"], "East should move up first")
    caret = app.js("getComputedStyle(document.activeElement).caretColor")
    check(caret in ("transparent", "rgba(0, 0, 0, 0)"), f"no text caret should blink while a whole row is picked: {caret}")
    check(not app.js("SHEET.pill.classList.contains('on')"), "the action pill should not pop up after a drag")
    settle(app)
    moved = app.js(BLOCK)
    raw_key(app, "Backspace", 8)
    time.sleep(0.6)
    rows = grid(app)
    check(len(rows) == 5 and rows[1] == ["", "", "", ""], f"Backspace should clear the picked row, not delete it: {rows}")
    check(app.js("SHEET.picked.size") == 0, "clearing should drop the pick")
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == moved, "one undo should bring the cleared row back")
    show_dots(app, 2, 1)
    grip = dot(app, "row", 2)
    click(app, grip["x"], grip["y"])
    time.sleep(0.4)
    check(app.js("pickedAxis()") == "row", "clicking a row dot should pick the row")
    type_text(app, "x")
    time.sleep(0.4)
    check(app.js("SHEET.picked.size") == 0 and app.js("getComputedStyle(document.activeElement).caretColor") not in ("transparent", "rgba(0, 0, 0, 0)"), "the first typed key should drop the pick and show the caret")
    check(len(grid(app)) == 5 and grid(app)[2][0] == "Northx", f"the key should type into the first cell of the row: {grid(app)}")
    settle(app)
    undo(app)
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "undo should walk back to the start")
    no_errors(app)


def test_pill_stays_off_the_table(app):
    for view in ({"width": 1700, "height": 1000, "scale": 1.5}, {"width": 1280, "height": 720, "scale": 1}):
        setup(app, {"caption": "Sales by region", "total": "yes"}, SALES, **view)
        for start, end in (((2, 1), (3, 2)), ((1, 1), (2, 2)), ((2, 3), (4, 3))):
            a = cell(app, *start)
            b = cell(app, *end)
            drag(app, (a["x"], a["y"]), (b["x"], b["y"]), 8)
            time.sleep(0.7)
            shown = app.js(
                """(() => {
              const pill = SHEET.pill.querySelector('.sheet-pill-in').getBoundingClientRect();
              const hits = [...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r]')].filter((td) => { const r = td.getBoundingClientRect(); return r.left < pill.right - 1 && r.right > pill.left + 1 && r.top < pill.bottom - 1 && r.bottom > pill.top + 1; }).map((td) => td.textContent);
              return { on: SHEET.pill.classList.contains('on'), hits, kinds: [...SHEET.pill.querySelectorAll('.sheet-pill-btn')].filter((b) => !b.hidden).map((b) => b.dataset.kind) };
            })()"""
            )
            check(shown["on"] and not shown["hits"], f"{view} {start}-{end}: the pill should float clear of every cell: {shown}")
            check(("unmerge" in shown["kinds"]) == app.js("canUnmerge()"), f"{view}: unmerge should show only when it can act: {shown}")
    app.js("SHEET.picked = new Set(['2,1', '2,2', '3,1', '3,2']); paintPicked(); 0")
    check(not app.js("canUnmerge()"), "cells beside a merge have nothing to unmerge")
    app.js("SHEET.picked = new Set(); SHEET.active = SHEET.root.querySelector('td[data-r=\"4\"][data-c=\"1\"]'); 0")
    check(app.js("canUnmerge()"), "a merged cell can unmerge")
    app.js("SHEET.picked = new Set(['4,1', '4,2', '5,1', '5,2']); unmergeCells(); 0")
    check(grid(app)[4][2] == "", f"unmerging a range should open the merge inside it: {grid(app)[4]}")
    no_errors(app)


def test_cells_sit_like_the_printed_table(app):
    setup(app, {"caption": "Sales by region", "total": "yes"}, SALES)
    shown = app.js(
        """(() => {
      const td = (r, c) => SHEET.root.querySelector(`.sheet-scroll > .sheet-table td[data-r="${r}"][data-c="${c}"]`);
      const ink = (el) => { const range = document.createRange(); range.selectNodeContents(el); const rects = [...range.getClientRects()].filter((r) => r.width); return (Math.min(...rects.map((r) => r.top)) + Math.max(...rects.map((r) => r.bottom))) / 2; };
      const mid = (el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el); return (r.top + parseFloat(s.borderTopWidth) / 2 + r.bottom - parseFloat(s.borderBottomWidth) / 2) / 2; };
      const body = [...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table tr:not(.head) td[data-r]')];
      return {
        notes: Math.round(td(1, 3).getBoundingClientRect().height / parseFloat(getComputedStyle(td(1, 3)).lineHeight)),
        north: Math.abs(ink(td(1, 0)) - mid(td(1, 0))),
        figure: Math.abs(ink(td(1, 1)) - mid(td(1, 1))),
        merged: [td(4, 1).colSpan, getComputedStyle(td(4, 1)).textAlign],
        islands: [td(5, 0).rowSpan, Math.abs(ink(td(5, 0)) - mid(td(5, 0)))],
        hairlines: [...new Set(body.filter((td) => !td.closest('tr.total')).flatMap((td) => [getComputedStyle(td).borderLeftColor, getComputedStyle(td).borderTopColor]))],
      };
    })()"""
    )
    check(shown["notes"] >= 2, f"the notes cell should wrap to two lines for this check: {shown}")
    check(shown["north"] < 1.5 and shown["figure"] < 1.5, f"one-line cells in a two-line row should sit in the middle like print: {shown}")
    check(shown["merged"] == [2, "center"], f"a cell merged across columns should centre like print: {shown}")
    check(shown["islands"][0] == 2 and shown["islands"][1] < 1.5, f"a cell merged down should sit in the middle like print: {shown}")
    check(all(color in ("rgba(0, 0, 0, 0)", "transparent") for color in shown["hairlines"]), f"the classic look prints no inner lines, so the editor should draw none: {shown}")
    no_errors(app)


def printed(app):
    app.js("closeSheet(); if (typeof closePanel === 'function') closePanel(); 0")
    app.wait("!S.dirty && S.lastSent === S.source", 30, "the essay to settle")
    time.sleep(3)
    app.settled(60)
    app.wait("S.ranges.some((r) => r.kind === 'table' && (S.regions[String(r.id)] || []).length) && !!document.querySelector('.fb[data-kind=\"table\"] .fb-crop')", 30, "the printed table")
    app.js("document.querySelector('.fb[data-kind=\"table\"]').scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.8)


def host_box(app):
    return app.js("(() => { const r = document.querySelector('.fb[data-kind=\"table\"]').getBoundingClientRect(); return { left: r.left, top: r.top, w: r.width, h: r.height }; })()")


def ink_bands(png, x0, x1, thick=1):
    import base64
    import io

    from PIL import Image

    image = Image.open(io.BytesIO(base64.b64decode(png))).convert("L")
    w, h = image.size
    dark = [any(image.getpixel((x, y)) < 110 for x in range(int(x0 * w), int(x1 * w))) for y in range(h)]
    bands = []
    for y, on in enumerate(dark):
        if on and (not bands or bands[-1][1] != y - 1):
            bands.append([y, y])
        elif on:
            bands[-1][1] = y
    return [((a + b) / 2) / h for a, b in bands if b - a >= thick]


def open_ours(app):
    app.js("(() => { const range = S.ranges.find((r) => r.kind === 'table' && lines().slice(r.start - 1, r.end).join(' ').includes('Q1 sales')); const entry = FLOW.map.find((item) => item && item.start === range.start); openPanel(flowRangeFor(entry)); return 0; })()")
    app.wait(EDITOR, 20, "the editor")


def test_text_sits_where_print_puts_it(app):
    setup(app, {"caption": "Sales by region", "total": "yes"}, SALES)
    printed(app)
    box = host_box(app)
    closed = app.browser.send("Page.captureScreenshot", {"format": "png", "clip": {"x": box["left"], "y": box["top"], "width": box["w"], "height": box["h"], "scale": 1}})["data"]
    open_ours(app)
    time.sleep(1.4)
    app.js("document.activeElement && document.activeElement.blur && document.activeElement.blur(); 0")
    time.sleep(0.5)
    box = host_box(app)
    opened = app.browser.send("Page.captureScreenshot", {"format": "png", "clip": {"x": box["left"], "y": box["top"], "width": box["w"], "height": box["h"], "scale": 1}})["data"]
    td = cell(app, 1, 0)
    strip = [(td["left"] + 4 - box["left"]) / box["w"], (td["left"] + td["w"] * 0.5 - box["left"]) / box["w"]]
    a = ink_bands(closed, *strip, thick=0)
    b = ink_bands(opened, *strip)
    drift = sorted(min(abs(y - z) for z in a) * box["h"] for y in b)
    check(len(a) >= 8 and len(b) >= 8, f"both views should show the region column's lines and rules: {len(a)} {len(b)}")
    check(drift[-1] < 3.5 and drift[len(drift) // 2] < 2, f"opening the table should not move any line of text or rule: {[round(d, 1) for d in drift]}")
    no_errors(app)


def test_saved_widths_never_break_words(app):
    setup(app, {"caption": "Sales by region", "widths": "15.4 8.9 20 55.7"}, SALES, width=390, height=844, scale=3, touch=True)
    broken = app.js(
        """(() => {
      const out = [];
      SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r]').forEach((td) => {
        const walker = document.createTreeWalker(td, NodeFilter.SHOW_TEXT);
        for (let node = walker.nextNode(); node; node = walker.nextNode()) {
          const words = /\\S+/g;
          let m;
          while ((m = words.exec(node.nodeValue))) {
            const range = document.createRange();
            range.setStart(node, m.index);
            range.setEnd(node, m.index + m[0].length);
            if (new Set([...range.getClientRects()].map((r) => Math.round(r.top))).size > 1) out.push(m[0]);
          }
        }
      });
      return out;
    })()"""
    )
    check(not broken, f"no word should break across lines on a phone: {broken}")
    size(app, 1700, 1000, 1.5)
    time.sleep(0.6)
    app.js("drawSheet(); 0")
    time.sleep(0.6)
    check(app.js("SHEET.root.querySelector('.sheet-scroll > .sheet-table').style.tableLayout") == "fixed", "on a wide screen the saved widths should still apply")
    no_errors(app)


def test_first_click_lands_in_the_clicked_cell(app):
    for view in ({"width": 1700, "height": 1000, "scale": 1.5}, {"width": 1180, "height": 820, "scale": 2, "touch": True}):
        setup(app, {"caption": "Sales by region", "total": "yes"}, SALES, **view)
        printed(app)
        open_ours(app)
        time.sleep(1.2)
        spot = app.js("(() => { const fb = document.querySelector('.fb[data-kind=\"table\"]'); const host = fb.getBoundingClientRect(); const k = host.width / fb.offsetWidth; const td = SHEET.root.querySelector('td[data-r=\"2\"][data-c=\"0\"]').getBoundingClientRect(); return [(td.left + 12 - host.left) / k, (td.top + td.height / 2 - host.top) / k]; })()")
        printed(app)
        box = host_box(app)
        k = app.js("(() => { const fb = document.querySelector('.fb[data-kind=\"table\"]'); return fb.getBoundingClientRect().width / fb.offsetWidth; })()")
        if view.get("touch"):
            touch(app, box["left"] + spot[0] * k, box["top"] + spot[1] * k)
        else:
            click(app, box["left"] + spot[0] * k, box["top"] + spot[1] * k)
        app.wait(EDITOR, 20, "the editor to open")
        time.sleep(0.8)
        where = app.js("document.activeElement.dataset.r + ',' + document.activeElement.dataset.c")
        check(where == "2,0", f"{view}: the first click on South should put the caret in South: {where}")
    no_errors(app)


def test_total_row_stays_last(app):
    open_table(app, [["Item", "Count"], ["Pens", "12"], ["Paper", "400"], ["Total", "412"]])
    app.js("rowSet(S.panel.model, 'total', 'yes'); drawSheet(); sheetCommit(100); 0")
    settle(app)
    before = app.js(BLOCK)
    last = cell(app, 3, 1)
    click(app, last["right"] - 4, last["y"])
    time.sleep(0.3)
    key(app, "Tab")
    time.sleep(0.8)
    check([row[0] for row in grid(app)] == ["Item", "Pens", "Paper", "", "Total"], f"Tab in the total row should add the row above it: {grid(app)}")
    check(app.js("document.activeElement.dataset.r") == "3", "the caret should move into the new row")
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should take the row back")
    bottom = cell(app, 3, 0)
    move(app, bottom["left"] - 14, bottom["bottom"] - 1)
    time.sleep(0.5)
    check(not app.js("!!SHEET.root.querySelector('.sheet-plus.on[data-axis=\"row\"]')"), "no + should offer a row below the total row")
    app.js("SHEET.picked = new Set(); SHEET.root.querySelector('td[data-r=\"3\"][data-c=\"0\"]').focus(); changeShape('rowBelow'); 0")
    time.sleep(0.8)
    check(grid(app)[-1][0] == "Total", f"insert row below on the total row should keep the total last: {grid(app)}")
    no_errors(app)


def test_chart_data_keeps_the_same_language(app):
    data = [["Farm", "2022", "2023"], ["Ashby", "41.2", "44.8"], ["Brook End", "38.5", "36.9"], ["Calder", "52.0", "55.3"]]
    open_table(app, data, kind="chart")
    a = cell(app, 2, 1)
    click(app, a["x"], a["y"])
    time.sleep(0.4)
    show_dots(app, 2, 1)
    shown = app.js("(() => { const bar = SHEET.root.querySelector('.sheet-bar').getBoundingClientRect(); const dots = [...SHEET.root.querySelectorAll('.col-handle .sheet-grip')].filter((d) => Number(getComputedStyle(d).opacity) > 0.5).map((d) => d.getBoundingClientRect()); return { bar: bar.bottom, dots: dots.map((d) => d.top) }; })()")
    check(shown["dots"] and min(shown["dots"]) > shown["bar"] + 6, f"series dots should stay clear of the chart data bar: {shown}")
    top = cell(app, 0, 2)
    move(app, top["left"] + 1, top["top"] - 12)
    time.sleep(0.5)
    under = app.js(f"document.elementFromPoint({top['left'] + 1}, {top['top'] - 12}).closest('.sheet-bar') ? 'bar' : 'sheet'")
    plus = box(app, '.sheet-plus.on[data-axis="col"]')
    check(under == "sheet" and plus, f"pointing just above the data should offer a column +: {under} {plus}")
    before = app.js(BLOCK)
    move(app, plus["x"], plus["y"])
    click(app, plus["x"], plus["y"])
    time.sleep(0.9)
    check(len(grid(app)[0]) == 4, f"the + should add a series column: {grid(app)[0]}")
    settle(app)
    undo(app)
    settle(app)
    check(app.js(BLOCK) == before, "one undo should take the column back")
    no_errors(app)


def test_touch_drag_reorders_rows(app):
    open_table(app, width=1180, height=820, scale=2, touch=True)
    a = cell(app, 3, 1)
    touch(app, a["x"], a["y"])
    time.sleep(0.8)
    grip = dot(app, "row", 3)
    target = cell(app, 1, 0)
    tdrag(app, (grip["x"], grip["y"]), (grip["x"], target["top"] + 3))
    time.sleep(0.9)
    check([row[0] for row in grid(app)] == ["Region", "East", "North", "South", "West"], f"a touch drag on the row dot should move the row: {[row[0] for row in grid(app)]}")
    check(not app.js("!!document.querySelector('.menu')"), "a drag should not open the line menu")
    no_errors(app)


def reload(app):
    app.wait("!S.dirty && S.lastSent === S.source", 30, "the essay to save")
    time.sleep(1.5)
    app.browser.go(app.url)
    app.wait("document.readyState === 'complete' && typeof flowLoad === 'function' && typeof flowResume === 'function'", 20, "the app to load")
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait("typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor && FLOW.editor.state.doc.textContent.includes('Newcomen') && S.pages.length && !S.dirty", 60, "the essay to reopen")
    time.sleep(1)


def test_edits_survive_a_reload(app):
    setup(app, {"caption": "Sales by region", "total": "yes"}, SALES)
    east = cell(app, 3, 0)
    click(app, east["right"] - 3, east["y"])
    time.sleep(0.3)
    type_text(app, " Coast")
    a = cell(app, 3, 3)
    click(app, a["x"], a["y"])
    time.sleep(0.3)
    app.js("changeShape('rowBelow'); 0")
    time.sleep(0.6)
    type_text(app, "Harbour")
    settle(app)
    want = grid(app)
    reload(app)
    open_ours(app)
    time.sleep(0.8)
    check(grid(app) == want, f"every edit should be there after a reload: {grid(app)} vs {want}")
    no_errors(app)


def test_typing_reaches_the_screen_quickly(app):
    rows = [["Region", "Q1 sales", "Q2 sales", "Q3 sales", "Notes"]] + [[f"Region {n}", f"{1000 + n * 37:,}", f"{1100 + n * 41:,}", f"{900 + n * 29:,}", "A longer note that wraps across the cell when it grows" if n % 3 == 0 else "Short"] for n in range(1, 13)]
    open_table(app, rows)
    a = cell(app, 6, 4)
    click(app, a["x"], a["y"])
    time.sleep(0.4)
    app.js("(() => { window.__paint = []; window.__keys = 0; document.addEventListener('keydown', () => { window.__keys += 1; }, true); new PerformanceObserver((list) => list.getEntries().forEach((e) => { if (e.name === 'keydown') window.__paint.push(e.duration); })).observe({ type: 'event', buffered: false, durationThreshold: 16 }); return 0; })()")
    text = "pack my box with five dozen liquor jugs"
    type_text(app, text, 0.07)
    time.sleep(1.2)
    slow = sorted(app.js("window.__paint"))
    keys = app.js("window.__keys")
    worst = slow[-1] if slow else 0
    print(f"        input to paint: {keys} keys, {len(slow)} took a frame or more, median of those {statistics.median(slow) if slow else 0:.0f}ms, worst {worst:.0f}ms")
    check(len([value for value in slow if value > 50]) <= 1 and worst < 120, f"a typed key should reach the screen within a few frames: {slow}")
    check(text in app.js("SHEET.root.querySelector('td[data-r=\"6\"][data-c=\"4\"]').textContent"), "the typing should land in the cell")
    no_errors(app)


def test_typing_is_never_lost_when_leaving_at_once(app):
    rows = [["Item", "Note"], ["Alpha", "One"], ["Beta", "Two"]]
    for leave in ("closePanel()", "saveOnLeave()", "document.activeElement.blur()"):
        open_table(app, rows)
        a = cell(app, 2, 1)
        click(app, a["x"], a["y"])
        time.sleep(0.3)
        word = {"closePanel()": "zebra", "saveOnLeave()": "walrus", "document.activeElement.blur()": "yak"}[leave]
        for char in word:
            code = ord(char.upper())
            base = {"key": char, "code": f"Key{char.upper()}", "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
            app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown", text=char))
            app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
        kept = app.js(f"(() => {{ {leave}; return S.source.includes({json.dumps(word)}); }})()")
        check(kept, f"text typed just before {leave} must already be in the document")
    no_errors(app)


TESTS = [
    test_highlight_glides_between_cells,
    test_edge_plus_inserts_rows_and_columns,
    test_tab_in_the_last_cell_adds_a_row,
    test_drag_reorders_rows_and_columns,
    test_column_options_follow_their_columns,
    test_range_selection_and_merge,
    test_column_resize_and_fit,
    test_paste_fills_and_grows_the_table,
    test_line_menu_sorts_aligns_and_names_the_header,
    test_touch_long_press_opens_the_line_menu,
    test_typing_stays_quick,
    test_typing_is_never_lost_when_leaving_at_once,
    test_csv_with_quoted_commas_survives_editing,
    test_highlight_rests_on_the_cell_after_every_change,
    test_rules_stay_whole_while_a_merged_table_moves,
    test_backspace_on_a_picked_line_clears_it,
    test_pill_stays_off_the_table,
    test_cells_sit_like_the_printed_table,
    test_text_sits_where_print_puts_it,
    test_saved_widths_never_break_words,
    test_first_click_lands_in_the_clicked_cell,
    test_total_row_stays_last,
    test_chart_data_keeps_the_same_language,
    test_touch_drag_reorders_rows,
    test_edits_survive_a_reload,
    test_typing_reaches_the_screen_quickly,
]


def main():
    words = sys.argv[1:]
    chosen = [test for test in TESTS if not words or any(word in test.__name__ for word in words)]
    app = None
    passed = failed = 0
    started = time.time()
    try:
        for test in chosen:
            began = time.time()
            name = test.__name__[5:]
            try:
                app = app or App()
                test(app)
                passed += 1
                print(f"  pass  {name}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {name}  {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"\n{passed} passed, {failed} failed in {time.time() - started:.0f}s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
