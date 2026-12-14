import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App

DATA = [["Tree", "Height", "Girth"], ["Rowan", "2", "5"], ["Birch", "4", "6"], ["Cedar", "3", "9"], ["Maple", "7", "4"]]
EDITOR = "!!SHEET.root && document.querySelectorAll('.sheet-table td[data-r]').length > 3"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def open_block(app, kind, width=1280):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 800, "deviceScaleFactor": 1, "mobile": False})
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js(f"flowInsertTemplate(TEMPLATES.find((t) => t.id === '{kind}'))")
    app.wait(EDITOR, 20, f"the {kind} data editor")
    time.sleep(0.8)


def fill(app):
    app.js(f"SHEET.grid.rows = {json.dumps(DATA)}; drawSheet(); sheetCommit(100); 0")
    app.wait("S.source.includes('Birch') && S.source.includes('Maple')", 10, "the data in the essay")
    time.sleep(0.8)
    app.js("commitHistory(); 0")


def menu_pick(app, words):
    picked = app.js(
        f"""(() => {{
      const row = [...document.querySelectorAll('.menu .list-row')].find((b) => b.textContent.replace(/\\s+/g, ' ').includes({json.dumps(words)}));
      if (!row || row.disabled) return [...document.querySelectorAll('.menu .list-row')].map((b) => b.textContent.trim());
      row.click();
      return true;
    }})()"""
    )
    check(picked is True, f"menu should offer '{words}': {picked}")


def block_text(app):
    return app.js("(() => { const lines = S.source.split(String.fromCharCode(10)); const i = lines.findIndex((l) => l.startsWith(':::chart') || l.startsWith(':::table')); const j = lines.findIndex((l, k) => k > i && l.trim() === ':::'); return lines.slice(i, j + 1).join(String.fromCharCode(10)); })()")


def bar_lines(app):
    return app.js(
        """(() => {
      const bar = SHEET.root.querySelector('.sheet-bar');
      const tops = [...bar.children].filter((k) => k.getBoundingClientRect().width).map((k) => Math.round(k.getBoundingClientRect().top + k.getBoundingClientRect().height / 2));
      return { rows: new Set(tops.map((t) => Math.round(t / 6))).size, spread: Math.max(...tops) - Math.min(...tops), height: Math.round(bar.getBoundingClientRect().height), solid: bar.querySelectorAll('.pill.danger:not(.ghost)').length, over: bar.scrollWidth - bar.clientWidth };
    })()"""
    )


def test_strip_never_wraps(app):
    for kind in ("chart", "table"):
        for width in (1280, 900, 700):
            open_block(app, kind, width)
            shown = bar_lines(app)
            check(shown["spread"] <= 4 and shown["height"] < 52, f"{kind} strip wrapped at {width}px: {shown}")
            check(shown["solid"] == 0, f"{kind} strip should not use solid red pills: {shown}")
            check(shown["over"] <= 1, f"{kind} strip overflows at {width}px instead of folding: {shown}")


def test_delete_a_named_row_and_undo(app):
    open_block(app, "chart")
    fill(app)
    app.js("sheetHandleMenu('row', 2); 0")
    time.sleep(0.4)
    lit = app.js("[...SHEET.root.querySelectorAll('.row-handle.lit')].map((th) => Number(th.dataset.r))")
    check(lit == [2], f"only the chosen row should light up: {lit}")
    menu_pick(app, "Delete row 3 Birch")
    app.wait("!S.source.includes('Birch')", 10, "row Birch gone from the essay")
    body = block_text(app)
    check(all(word in body for word in ("Rowan", "Cedar", "Maple", "Height", "Girth")), f"only row Birch should go: {body}")
    app.wait("S.lastSent === S.source && !S.dirty", 20, "the chart to re-render")
    app.js("closeSheet(); 0")
    app.js("undo(-1); 0")
    app.wait("S.source.includes('Birch')", 10, "undo to bring the row back")


def test_delete_a_named_column(app):
    open_block(app, "chart")
    fill(app)
    app.js("sheetHandleMenu('col', 1); 0")
    time.sleep(0.4)
    menu_pick(app, "Delete column B Height")
    app.wait("!S.source.includes('Height')", 10, "column Height gone from the essay")
    body = block_text(app)
    check(all(word in body for word in ("Tree", "Girth", "Rowan", "Maple")), f"only the Height column should go: {body}")


def test_keyboard_deletes_the_picked_row(app):
    open_block(app, "table")
    fill(app)
    app.js("pickLine('row', 3, 3); SHEET.root.querySelector('td[data-r=\"3\"][data-c=\"0\"]').focus(); 0")
    app.js("SHEET.root.querySelector('td[data-r=\"3\"][data-c=\"0\"]').dispatchEvent(new KeyboardEvent('keydown', { key: '_', code: 'Minus', ctrlKey: true, shiftKey: true, bubbles: true })); 0")
    app.wait("!S.source.includes('Cedar')", 10, "Ctrl+Shift+minus to delete row Cedar")
    check(app.js("S.source.includes('Birch') && S.source.includes('Maple')"), "only Cedar should go")


def test_colours_save_in_the_essay(app):
    open_block(app, "chart")
    fill(app)
    app.js("pickLine('col', 2, 2); chartPaint('col', '#2e7d32'); 0")
    app.wait("/colors: auto, #2e7d32/.test(S.source)", 10, "the series colour in the essay")
    shade = app.js("getComputedStyle(SHEET.root.querySelector('.col-handle[data-c=\"2\"] .sheet-grip')).backgroundColor")
    check("46, 125, 50" in shade, f"the column handle should show the series colour: {shade}")
    open_block(app, "table")
    fill(app)
    app.js("pickLine('row', 1, 1); restyle({ key: 'fill', value: '#c9e4ff' }); 0")
    app.wait("S.source.includes('[Rowan]{fill=#c9e4ff}')", 10, "the row fill in the essay")
    app.js("readSheet(); rowSet(S.panel.model, 'head-color', '#1f4e79'); rowSet(S.panel.model, 'bands', '#fff3a3'); drawSheet(); sheetCommit(100); 0")
    app.wait("/head-color: #1f4e79/.test(S.source) && /bands: #fff3a3/.test(S.source)", 10, "header and band colours in the essay")
    time.sleep(1.2)
    filled = app.js("(() => { const td = SHEET.root.querySelector('td[data-r=\"1\"][data-c=\"0\"]'); return [getComputedStyle(td).backgroundColor, td.className, td.dataset.fill || ''].join(' | '); })()")
    check("201, 228, 255" in filled, f"the filled cell should show its colour in the editor: {filled}")


def test_editing_grid_is_one_sheet(app):
    open_block(app, "table")
    fill(app)
    app.js("(() => { const td = SHEET.root.querySelector('td[data-r=\"2\"][data-c=\"1\"]'); td.focus(); return 0; })()")
    time.sleep(0.5)
    shown = app.js(
        """(() => {
      const table = SHEET.root.querySelector('.sheet-table');
      const cells = [...table.querySelectorAll('td[data-r]')];
      const look = (el) => getComputedStyle(el);
      const grips = [...table.querySelectorAll('.row-handle, .col-handle')].filter((th) => Number(look(th.querySelector('.sheet-grip')).opacity) > 0).map((th) => (th.dataset.r !== undefined ? `r${th.dataset.r}` : `c${th.dataset.c}`));
      return {
        collapse: look(table).borderCollapse,
        round: cells.filter((td) => look(td).borderTopLeftRadius !== '0px').length,
        widths: [...new Set(cells.filter((td) => !td.closest('tr.head')).map((td) => look(td).borderLeftWidth))],
        outlined: cells.filter((td) => look(td).outlineStyle !== 'none').length,
        grips,
      };
    })()"""
    )
    check(shown["collapse"] == "collapse" and shown["round"] == 0, f"the grid should be one sheet with square cells: {shown}")
    check(shown["widths"] == ["1px"], f"cells should share one hairline: {shown}")
    check(shown["outlined"] == 1, f"only the active cell should be outlined: {shown}")
    check(sorted(shown["grips"]) == ["c1", "r2"], f"handles should show only on the active row and column: {shown}")


TESTS = [
    test_editing_grid_is_one_sheet,
    test_strip_never_wraps,
    test_delete_a_named_row_and_undo,
    test_delete_a_named_column,
    test_keyboard_deletes_the_picked_row,
    test_colours_save_in_the_essay,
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
