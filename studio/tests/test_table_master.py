import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App
from test_table_editor import DATA, cell, check, click, mouse, move, open_table

FIT = """(() => {
  const rect = (el) => { const r = el.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; };
  const td = SHEET.active;
  if (!td || !SHEET.glide.layer.classList.contains('on')) return { error: 'no active cell' };
  const r = Number(td.dataset.r);
  const c = Number(td.dataset.c);
  const row = [...document.querySelectorAll(`.sheet-scroll > .sheet-table td[data-r="${r}"]`)];
  const col = [...document.querySelectorAll(`.sheet-scroll > .sheet-table td[data-c="${c}"]`)];
  const union = (list) => { const b = list.map(rect); const x = Math.min(...b.map((q) => q.x)); const y = Math.min(...b.map((q) => q.y)); return { x, y, w: Math.max(...b.map((q) => q.x + q.w)) - x, h: Math.max(...b.map((q) => q.y + q.h)) - y }; };
  const live = rect(td);
  const rowBox = union(row);
  const colBox = union(col);
  const [left, right, above, below] = SHEET.glide.cross.map(rect);
  const bad = [];
  const near = (a, b, what) => { if (Math.abs(a - b) > 1.5) bad.push(`${what}: ${a.toFixed(1)} vs ${b.toFixed(1)}`); };
  const glide = rect(SHEET.glide.el);
  near(glide.x, live.x, 'outline left'); near(glide.w, live.w, 'outline width'); near(glide.y, live.y, 'outline top'); near(glide.h, live.h, 'outline height');
  if (left.w > 0.5) { near(left.x, rowBox.x, 'row band left'); near(left.x + left.w, live.x, 'row band to the cell'); near(left.h, live.h, 'row band height'); }
  if (right.w > 0.5) { near(right.x, live.x + live.w, 'row band after the cell'); near(right.x + right.w, rowBox.x + rowBox.w, 'row band right'); }
  if (above.h > 0.5) { near(above.y, colBox.y, 'column band top'); near(above.x, live.x, 'column band left'); near(above.w, live.w, 'column band width'); }
  return { bad };
})()"""


COVER = """(() => {
  const bar = SHEET.root.querySelector('.sheet-bar').getBoundingClientRect();
  const hits = [];
  document.querySelectorAll('#flow p, #flow h1, #flow h2, #flow h3, #flow li, #flow figcaption').forEach((node) => {
    if (SHEET.root.contains(node)) return;
    const range = document.createRange();
    range.selectNodeContents(node);
    [...range.getClientRects()].forEach((r) => { if (r.width && r.height && r.left < bar.right && r.right > bar.left && r.top < bar.bottom - 1 && r.bottom > bar.top + 1) hits.push(node.textContent.slice(0, 40)); });
  });
  return [...new Set(hits)];
})()"""


def settle(app, seconds=0.9):
    time.sleep(seconds)


def bands_fit(app, label):
    found = app.js(FIT)
    check(not found.get("error"), f"{label}: {found}")
    check(not found["bad"], f"{label}: highlights should sit exactly on the cells: {found['bad']}")


def key(app, name, code, vk, mods=0):
    for kind in ("keyDown", "keyUp"):
        app.browser.send("Input.dispatchKeyEvent", {"type": kind, "key": name, "code": code, "windowsVirtualKeyCode": vk, "modifiers": mods})


def grip_point(app, axis, index):
    selector = f'.row-handle[data-r="{index}"] .sheet-grip' if axis == "row" else f'.col-handle[data-c="{index}"] .sheet-grip'
    return app.js(f"(() => {{ const e = document.querySelector('{selector}'); const r = e.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.width, r.height]; }})()")


def test_highlights_sit_on_the_cells_at_every_zoom(app):
    open_table(app, width=1707, height=1000, scale=1.5)
    for zoom in (1.0, 1.2, 1.5):
        app.js(f"setZoom({zoom}); 0")
        settle(app, 1.4)
        app.js("SHEET.root.scrollIntoView({ block: 'center' }); 0")
        settle(app, 0.6)
        for r, c in ((1, 1), (3, 3), (0, 2)):
            spot = cell(app, r, c)
            click(app, spot["x"], spot["y"])
            settle(app)
            bands_fit(app, f"zoom {zoom}, cell {r},{c}")
            covered = app.js(COVER)
            check(not covered, f"zoom {zoom}: the table's format bar must not cover document text: {covered}")
    app.js("setZoom(1.2); 0")
    settle(app, 1.2)
    spot = cell(app, 2, 1)
    click(app, spot["x"], spot["y"])
    settle(app)
    app.js("sheetApplyWidths([10, 50, 15, 25]); 0")
    settle(app, 0.8)
    bands_fit(app, "after the column widths change under the cursor")
    app.js("document.querySelector('.sheet-scroll > .sheet-table').style.fontSize = '120%'; 0")
    settle(app, 0.8)
    bands_fit(app, "after the text size changes")


def test_delete_clears_cells_lines_and_ranges_in_one_undo(app):
    open_table(app, width=1707, height=1000, scale=1.5)
    grip = grip_point(app, "row", 2)
    first = cell(app, 2, 0)
    move(app, first["left"] - 10, first["y"])
    settle(app, 0.4)
    move(app, grip[0], grip[1])
    settle(app, 0.4)
    click(app, grip[0], grip[1])
    settle(app, 0.7)
    labels = app.js("[...document.querySelectorAll('.menu .menu-label')].map((e) => e.textContent)")
    check(any("Clear" in label for label in labels), f"clicking the row grip should open a menu with Clear: {labels}")
    key(app, "Delete", "Delete", 46)
    settle(app, 0.6)
    check(app.js("SHEET.grid.rows[2].every((v) => !String(v).trim())"), f"Delete should clear the picked row: {app.js('SHEET.grid.rows[2]')}")
    key(app, "z", "KeyZ", 90, 2)
    settle(app, 0.6)
    check(app.js("SHEET.grid.rows[2][0]") == DATA[2][0], f"one Ctrl+Z should bring the whole row back: {app.js('SHEET.grid.rows[2]')}")
    a = cell(app, 1, 1)
    b = cell(app, 3, 2)
    move(app, a["x"], a["y"])
    mouse(app, "mousePressed", a["x"], a["y"], "left", 1, 1)
    move(app, b["x"], b["y"], 8, (a["x"], a["y"]), held=True)
    mouse(app, "mouseReleased", b["x"], b["y"], "left", 0, 1)
    settle(app, 0.6)
    key(app, "Backspace", "Backspace", 8)
    settle(app, 0.6)
    check(app.js("[1, 2, 3].every((r) => [1, 2].every((c) => !String(SHEET.grid.rows[r][c]).trim()))"), "Backspace should clear a dragged range")
    check(app.js("SHEET.grid.rows[1][0]") == DATA[1][0], "cells outside the range stay")
    key(app, "z", "KeyZ", 90, 2)
    settle(app, 0.6)
    target = cell(app, 4, 3)
    mouse(app, "mousePressed", target["x"], target["y"], "right", 2, 1)
    mouse(app, "mouseReleased", target["x"], target["y"], "right", 0, 1)
    settle(app, 0.7)
    labels = app.js("[...document.querySelectorAll('.menu .menu-label')].map((e) => e.textContent)")
    check(labels and labels[0].startswith("Clear"), f"a cell's right-click menu should start with Clear: {labels}")
    app.js("[...document.querySelectorAll('.menu .menu-item, .menu button')].find((e) => /Clear/.test(e.textContent)).click(); 0")
    settle(app, 0.6)
    check(app.js("SHEET.grid.rows[4][2]") == DATA[4][2] and app.js("!String(SHEET.grid.rows[4][3]).trim()") , f"Clear cell should empty only that cell: {app.js('SHEET.grid.rows[4]')}")


def test_grips_explain_themselves_and_preview_the_line(app):
    open_table(app, width=1707, height=1000, scale=1.5)
    first = cell(app, 2, 0)
    move(app, first["left"] - 10, first["y"])
    settle(app, 0.5)
    grip = grip_point(app, "row", 2)
    check(grip[2] >= 10 and grip[3] >= 18, f"the row grip should be a clear pill, not a dot: {grip}")
    tip = app.js("document.querySelector('.row-handle[data-r=\"2\"] .sheet-grip').dataset.tip")
    check("Drag" in tip and "options" in tip, f"the grip should say what it does: {tip}")
    move(app, grip[0], grip[1])
    settle(app, 0.5)
    preview = app.js("(() => { const p = SHEET.preview.getBoundingClientRect(); const row = [...document.querySelectorAll('.sheet-scroll > .sheet-table td[data-r=\"2\"]')].map((td) => td.getBoundingClientRect()); return { on: SHEET.preview.classList.contains('on'), top: p.top, h: p.height, left: p.left, rowTop: Math.min(...row.map((r) => r.top)), rowH: row[0].height, rowLeft: Math.min(...row.map((r) => r.left)) }; })()")
    check(preview["on"], "hovering the grip should outline the row that will move")
    check(abs(preview["top"] - preview["rowTop"]) <= 1.5 and abs(preview["h"] - preview["rowH"]) <= 1.5 and abs(preview["left"] - preview["rowLeft"]) <= 1.5, f"the outline should sit on the row: {preview}")
    col = cell(app, 0, 2)
    move(app, col["x"], col["top"] - 8)
    settle(app, 0.5)
    cgrip = grip_point(app, "col", 2)
    check(cgrip[2] >= 18 and cgrip[3] >= 10, f"the column grip should be a clear pill: {cgrip}")


def test_alt_shift_arrows_move_rows_and_columns(app):
    open_table(app, width=1707, height=1000, scale=1.5)
    spot = cell(app, 1, 1)
    click(app, spot["x"], spot["y"])
    settle(app, 0.5)
    key(app, "ArrowDown", "ArrowDown", 40, 9)
    settle(app, 0.7)
    check(app.js("SHEET.grid.rows.map((r) => r[0])") == ["Region", "South", "North", "East", "West"], f"Alt+Shift+Down should move the row down: {app.js('SHEET.grid.rows.map((r) => r[0])')}")
    key(app, "ArrowRight", "ArrowRight", 39, 9)
    settle(app, 0.7)
    check(app.js("SHEET.grid.rows[0]")[:3] == ["Region", "Q2 sales", "Q1 sales"], f"Alt+Shift+Right should move the column right: {app.js('SHEET.grid.rows[0]')}")
    key(app, "z", "KeyZ", 90, 2)
    settle(app, 0.6)
    check(app.js("SHEET.grid.rows[0]")[:3] == ["Region", "Q1 sales", "Q2 sales"], "one undo should put the column back")
    key(app, "ArrowUp", "ArrowUp", 38, 9)
    settle(app, 0.6)
    check(app.js("SHEET.grid.rows[0][0]") == "Region", "the header row never moves")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [
    test_highlights_sit_on_the_cells_at_every_zoom,
    test_delete_clears_cells_lines_and_ranges_in_one_undo,
    test_grips_explain_themselves_and_preview_the_line,
    test_alt_shift_arrows_move_rows_and_columns,
]


def main():
    app = App()
    failed = 0
    only = sys.argv[1:]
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
    print(f"{len(TESTS) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
