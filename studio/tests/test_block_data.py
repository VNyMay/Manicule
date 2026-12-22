import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App

HERE = Path(__file__).resolve().parent

PANELS = r"""(async () => {
  const keep = S.panel;
  const out = { seen: 0, mono: [], raw: [], code: [], broke: [], areas: [] };
  const done = new Set();
  const plain = '.wrap-text, .rw-in, .ms-cell, .script-text, .chord-text, .opt-lines, .data-text';
  for (const t of TEMPLATES) {
    if (!t.kind || !PANELS[t.kind] || !t.lines || BLOCK_OWN.has(t.kind) || done.has(t.kind)) continue;
    done.add(t.kind);
    const model = parseBlock(t.kind, t.lines);
    if (model.kind === 'raw') continue;
    S.panel = { range: { kind: t.kind, id: -1, uid: null, start: 1, end: t.lines.length }, model };
    try {
      renderPanel();
    } catch (error) {
      out.broke.push(`${t.kind}: ${error.message}`);
      continue;
    }
    out.seen += 1;
    const body = document.querySelector('#panel .panel-body');
    const mono = (node) => /mono|consol|courier|menlo/i.test(getComputedStyle(node).fontFamily.split(',')[0]);
    const fields = [...body.querySelectorAll('input, textarea')];
    if (fields.some(mono)) out.mono.push(t.kind);
    if (/:::/.test(body.textContent + fields.map((node) => node.value + node.placeholder).join(' '))) out.raw.push(t.kind);
    if (body.querySelector('.rows-flip, .rows-src, .rw-mode')) out.code.push(t.kind);
    if ([...body.querySelectorAll('textarea')].some((node) => !node.matches(plain))) out.areas.push(t.kind);
    if (out.seen % 40 === 0) await new Promise((next) => setTimeout(next));
  }
  S.panel = keep;
  if (keep) renderPanel();
  else document.querySelector('#panel').replaceChildren();
  return out;
})()"""


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def report():
    done = subprocess.run(["node", str(HERE / "blockdata_check.js")], capture_output=True, text=True, encoding="utf-8")
    check(done.returncode == 0, f"the block data check stopped: {done.stderr[-600:]}")
    return json.loads(done.stdout)


def test_every_sample_reads_and_writes_the_same_text(app):
    entries = report()
    check(len(entries) > 300, f"every block sample should be checked: {len(entries)}")
    closed = [entry["kind"] for entry in entries if entry.get("closed")]
    check(not closed, f"samples the editor could not open: {closed}")
    changed = [entry["kind"] for entry in entries if not entry["same"]]
    check(not changed, f"samples that change when opened and saved: {changed}")
    kept = [f"{entry['kind']}: {entry['raw']}" for entry in entries if entry["raw"]]
    check(not kept, f"sample lines the editor does not understand: {kept}")
    lost = [entry["kind"] for entry in entries if not entry["whole"]]
    check(not lost, f"samples that lose content in the editor: {lost}")


def test_no_block_panel_shows_code(app):
    app.fresh()
    found = app.js(PANELS)
    check(found["seen"] > 400, f"every block panel should open: {found['seen']}")
    check(not found["broke"], f"panels that fail to open: {found['broke']}")
    check(not found["mono"], f"panels with a monospace field: {found['mono']}")
    check(not found["raw"], f"panels that show block marks: {found['raw']}")
    check(not found["code"], f"panels with a code button: {found['code']}")
    check(not found["areas"], f"panels with a raw text box: {found['areas']}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def press(app, selector):
    spot = app.js(
        f"(() => {{ const b = document.querySelector({json.dumps(selector)}); if (!b) return null; b.scrollIntoView({{ block: 'nearest' }}); const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"
    )
    check(spot, f"nothing to press at {selector}")
    app.browser.click(*spot)
    time.sleep(0.5)


def test_unreadable_data_is_kept_and_can_be_fixed(app):
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.js("flowInsertBlocks([':::stackedbar', 'caption: Broken.', '---', 'only words here', ':::'], 'stackedbar'); 0")
    app.settled(60)
    app.wait("!!S.panel && S.panel.range.kind === 'stackedbar' && !!document.querySelector('#panel .data-lost')", 10, "the unreadable card")
    check("only words here" in app.js("S.source"), "the unreadable text should stay in the document")
    check(not app.js("!!document.querySelector('#panel .panel-body textarea.data-fix')"), "the text should not sit in the panel")
    press(app, "#panel .data-lost-do .pill.solid")
    app.wait("!!document.querySelector('.data-dialog .data-fix')", 5, "the text dialog")
    check(app.js("document.querySelector('.data-dialog .data-fix').value") == "only words here", "the dialog should hold exactly the unread text")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.data-dialog:not(.leaving)')", 5, "the dialog to close")
    check("only words here" in app.js("S.source"), "closing without saving should change nothing")
    press(app, "#panel .data-lost-do .pill.ghost")
    app.wait("!!document.querySelector('#panel .msheet') && !S.source.includes('only words here')", 8, "the fresh grid")
    press(app, "#toast .toast-act")
    app.wait("S.source.includes('only words here')", 8, "undo to bring the old text back")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def open_new(app, kind, lines):
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.js(f"flowInsertBlocks({json.dumps(lines)}, {json.dumps(kind)}); 0")
    app.settled(60)
    app.wait(f"!!S.panel && S.panel.range.kind === {json.dumps(kind)} && !!document.querySelector('#panel .data-sec')", 10, f"the {kind} panel")


def saved(app):
    return app.js("linesOf(S.panel.range)")


def test_rows_answer_enter_tab_and_backspace(app):
    open_new(app, "timeline", ["::: timeline", "1712: Engine", "1769: Condenser", ":::"])
    press(app, '#panel .rw-row[data-i="1"] .rw-in[data-k="b"]')
    app.browser.key("End")
    app.browser.key("Enter")
    app.wait("document.querySelectorAll('#panel .rw-row[data-i]').length === 3", 5, "Enter to add a row")
    app.browser.type("1830")
    app.browser.key("Tab")
    app.browser.type("Railway")
    app.wait("linesOf(S.panel.range).includes('1830: Railway')", 8, "the typed row in the document")
    app.browser.key("Enter")
    app.wait("document.querySelectorAll('#panel .rw-row[data-i]').length === 4", 5, "Enter to add a row again")
    app.browser.key("Backspace")
    app.wait("document.querySelectorAll('#panel .rw-row[data-i]:not(.rw-ghost)').length === 3", 5, "Backspace to remove the empty row")
    check(saved(app)[1:-1] == ["1712: Engine", "1769: Condenser", "1830: Railway"], f"the rows should be saved as typed: {saved(app)}")


def test_grid_takes_a_paste_from_a_spreadsheet(app):
    open_new(app, "cashflow", [":::cashflow", "months: Jan, Feb", "---", "Cash in:", "  Sales: 10, 20", ":::"])
    cell = '#panel .ms-cell[data-r="2"][data-c="1"]'
    press(app, cell)
    app.js(
        f"(() => {{ const d = new DataTransfer(); d.setData('text/plain', '1,200\\t2,5\\n30\\t40'); document.querySelector({json.dumps(cell)}).dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: d, bubbles: true, cancelable: true }})); }})(); 0"
    )
    app.wait("linesOf(S.panel.range).some((line) => line.trim() === 'Sales: 1200, 2.5')", 8, "the pasted numbers in the document")
    check("  : 30, 40" in saved(app), f"the second pasted row should be there: {saved(app)}")
    check(app.js("document.querySelector('#panel .ms-row.head .ms-cell').readOnly"), "a name the block cannot keep should not be editable")
    press(app, "#panel .data-wide")
    app.wait("!!document.querySelector('.data-dialog .msheet')", 5, "the large grid")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.data-dialog:not(.leaving)')", 5, "the large grid to close")


def test_clicking_a_map_places_a_marker(app):
    open_new(app, "map", ["::: map", "focus: Egypt", "caption: Egypt.", ":::"])
    app.wait("!!mapShown()", 40, "the drawn map")
    app.js("[...document.querySelectorAll('#panel .rw-add')].find((b) => b.textContent.trim() === 'Marker').click(); 0")
    app.wait("document.documentElement.classList.contains('map-aim')", 5, "the map to wait for a click")
    app.js("mapShown().host.scrollIntoView({ block: 'center', behavior: 'instant' }); 0")
    time.sleep(0.8)
    spot = app.js("(() => { const m = mapShown(); return [m.left + m.width / 2, m.top + m.height / 2]; })()")
    app.browser.click(*spot)
    app.wait("linesOf(S.panel.range).some((line) => /^point: 2\\d(\\.\\d+)?, (2|3)\\d(\\.\\d+)?/.test(line))", 10, "a marker in the middle of Egypt")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [
    test_every_sample_reads_and_writes_the_same_text,
    test_no_block_panel_shows_code,
    test_unreadable_data_is_kept_and_can_be_fixed,
    test_rows_answer_enter_tab_and_backspace,
    test_grid_takes_a_paste_from_a_spreadsheet,
    test_clicking_a_map_places_a_marker,
]


def main():
    words = sys.argv[1:]
    chosen = [test for test in TESTS if not words or any(word in test.__name__ for word in words)]
    app = None
    failed = 0
    try:
        for test in chosen:
            try:
                if app is None and test is not test_every_sample_reads_and_writes_the_same_text:
                    app = App()
                test(app)
                print(f"  ok    {test.__name__}", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}: {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
