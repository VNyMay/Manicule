import base64
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App

HERE = Path(__file__).resolve().parent
SHOTS = Path(r"C:\Users\radwa\Documents\IB Diploma\Tools\Manicule iPad\app\shots\413-cap")
BEFORE = json.loads((HERE / "panel_controls.json").read_text(encoding="utf-8"))

SWEEP = r"""((before) => {
  const out = { bad: [], late: [], lost: [], broke: [], seen: 0 };
  const keep = S.panel;
  const name = (node) => {
    if (!node) return 'nothing';
    if (node.classList.contains('cap-sec')) return 'caption';
    const label = node.querySelector('.line > label, .rw-head .group-title');
    return label ? label.textContent.trim() : node.className;
  };
  const done = new Set();
  TEMPLATES.filter((t) => t.kind && PANELS[t.kind] && t.lines).forEach((t) => {
    if (done.has(t.kind)) return;
    done.add(t.kind);
    const range = { kind: t.kind, id: -1, uid: null };
    const model = parseBlock(t.kind, t.lines);
    if (model.kind === 'raw') return;
    const body = h('div', { class: 'panel-body' });
    S.panel = { range, model };
    try {
      PANELS[t.kind](model, body, range);
    } catch (error) {
      out.broke.push(`${t.kind}: ${error.message}`);
      return;
    }
    out.seen += 1;
    const labels = new Set([...body.querySelectorAll('.line > label')].map((l) => l.textContent.trim()));
    const controls = body.querySelectorAll('input, textarea, select, button, [contenteditable], math-field').length;
    const was = before[t.kind];
    if (was) {
      const gone = was.labels.filter((label) => !labels.has(label));
      if (gone.length || controls < was.controls) out.lost.push(`${t.kind}: ${gone.join(', ') || controls + ' < ' + was.controls + ' controls'}`);
    }
    if (BLOCK_OWN.has(t.kind)) return;
    const things = (nodes) => {
      const found = new Set();
      nodes.forEach((root) => {
        root.querySelectorAll('.line > label, .card .cap, .segments button, .chip, .rw-head .group-title').forEach((node) => found.add((node.getAttribute('title') || node.textContent || '').trim()));
        root.querySelectorAll('input, textarea, select, button, [contenteditable], math-field').forEach((node) => found.add(`#${node.tagName}.${node.getAttribute('type') || ''}`));
      });
      found.delete('');
      return found;
    };
    const pre = things([body]);
    const { main, rare } = blockSplit([...body.children]);
    const post = things([...main, ...rare]);
    const hidden = [...pre].filter((item) => !post.has(item) && !['More options'].includes(item));
    if (hidden.length) out.lost.push(`${t.kind}: not reachable in the calm panel: ${hidden.join(', ')}`);
    const first = main[0];
    if (!first && !rare.length) return;
    if (!first || first.classList.contains('cap-sec') || first.classList.contains('more')) out.bad.push(`${t.kind}: opens on ${name(first)}`);
    const cap = main.findIndex((node) => node.classList.contains('cap-sec'));
    if (cap >= 0 && cap !== main.length - 1) out.late.push(`${t.kind}: ${main.slice(cap + 1).map(name).join(', ')} after the caption`);
  });
  S.panel = keep;
  return out;
})"""

FIRST = r"""(() => {
  const body = document.querySelector('#panel .panel-body');
  const face = body.querySelector('.rows-main') || body;
  const rows = [...face.querySelectorAll('.line, .sec.as-row')].filter((node) => node.getClientRects().length && !node.closest('.rows-more'));
  const first = rows[0] || null;
  const label = first && first.querySelector(':scope > label, :scope > .rw-head .group-title');
  const kids = [...face.children];
  const r = first ? first.getBoundingClientRect() : null;
  return {
    rows: body.classList.contains('rowsview'),
    pill: !!document.querySelector('#panel .spill'),
    label: label ? label.textContent.trim() : '',
    top: r ? r.top : 0,
    view: innerHeight,
    cap: kids.findIndex((node) => node.classList.contains('cap-sec')),
    count: kids.filter((node) => !node.classList.contains('rows-more')).length,
    more: !!face.querySelector(':scope > .rows-more:last-child'),
    flip: !!body.querySelector('.rows-foot .rows-flip'),
  };
})()"""

PRIMARY = {
    "figure": ("Image", ".chooser"),
    "table": ("Data", ".grid-edit, .chooser"),
    "chart": ("Type", ".cards"),
    "map": ("Where", ".tags"),
    "timeline": ("Events", ".rw-list, .rw-row, textarea, input"),
    "flow": ("Steps", ".rw-list, .rw-row, textarea, input"),
    "code": ("Code", "textarea"),
    "math": ("Equation", ".math-edit, math-field, textarea"),
}

INSERT = {
    "map": "map",
    "code": "code",
    "math": "equation",
    "normal": "normal",
}


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def insert(app, template):
    app.caret_to_paragraph("This matters for the argument.")
    app.js(f"(() => {{ const t = TEMPLATES.find((t) => t.id === {json.dumps(template)}); flowInsertBlocks(t.lines, t.kind); }})(); 0")
    app.settled(60)
    app.js("deselect(); 0")
    time.sleep(0.4)


def block_spot(app, kind, inline, scroll):
    pick = "true" if inline else "false"
    move = "el.scrollIntoView({ block: 'center', behavior: 'instant' });" if scroll else ""
    return app.js(
        f"""(() => {{
      const e = FLOW.map.filter((item) => item && item.kind === '{kind}' && !({pick} && /^\\s*src\\s*:/m.test(FLOW.editor.state.doc.nodeAt(item.offset).attrs.src || '')))[0];
      const dom = FLOW.editor.view.nodeDOM(e.offset);
      const el = dom && dom.nodeType === 1 ? dom : dom && dom.parentElement;
      {move}
      const r = el.getBoundingClientRect();
      const spots = [0.5, 0.25, 0.75, 0.1, 0.9].map((k) => [r.left + r.width / 2, r.top + r.height * k]);
      const free = spots.find(([x, y]) => y > 0 && y < innerHeight && el.contains(document.elementFromPoint(x, y)));
      return free || [r.left + r.width / 2, r.top + Math.min(r.height / 2, 60)];
    }})()"""
    )


def click_block(app, kind, inline=False):
    app.wait(f"!!FLOW.map && FLOW.map.some((item) => item && item.kind === '{kind}')", 10, f"a {kind} block")
    for attempt in range(5):
        app.settled(60)
        block_spot(app, kind, inline, True)
        spot = None
        for _ in range(40):
            time.sleep(0.15)
            now = block_spot(app, kind, inline, False)
            if now == spot and 0 < now[1] < app.js("innerHeight"):
                break
            spot = now
        app.browser.click(*spot)
        try:
            app.wait(f"!!S.panel && S.panel.range.kind === '{kind}' && !!document.querySelector('#panel .panel-body .sec')", 10, f"the {kind} panel")
        except AssertionError:
            app.settled(30)
            continue
        time.sleep(0.9)
        if app.js(f"!!S.panel && S.panel.range.kind === '{kind}'"):
            return
    raise AssertionError(f"clicking the {kind} did not open its panel")


def size(app, width, height, scale):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})
    time.sleep(0.6)


def shot(app, name):
    SHOTS.mkdir(parents=True, exist_ok=True)
    data = app.browser.send("Page.captureScreenshot", {"format": "png"})["data"]
    (SHOTS / name).write_bytes(base64.b64decode(data))


def test_every_block_panel_keeps_its_controls_and_opens_on_the_main_one(app):
    app.fresh()
    found = app.js(f"{SWEEP}({json.dumps(BEFORE)})")
    check(found["seen"] > 300, f"the sweep should build every block panel: {found['seen']}")
    check(not found["broke"], f"block panels that fail to build: {found['broke']}")
    check(not found["lost"], f"block panels that lost a control: {found['lost']}")
    check(not found["bad"], f"block panels that open on a minor row: {found['bad']}")
    check(not found["late"], f"block panels with rows below the caption: {found['late']}")


def test_main_kinds_open_as_one_calm_panel(app):
    app.fresh()
    try:
        for kind, template in INSERT.items():
            if not app.js(f"FLOW.map.some((item) => item && item.kind === '{kind}')"):
                insert(app, template)
        for width, height, scale in ((1700, 1000, 1.5), (1280, 720, 1)):
            size(app, width, height, scale)
            for kind, (label, selector) in PRIMARY.items():
                where = f"{kind} at {width}x{height}"
                click_block(app, kind)
                first = app.js(FIRST)
                check(first["rows"] and not first["pill"], f"{where}: one panel without a tab pill: {first}")
                check(first["label"] == label, f"{where}: the first row should be {label}: {first}")
                holder = app.js(
                    f"(() => {{ const face = document.querySelector('#panel .rows-main'); const row = [...face.querySelectorAll('.line, .sec.as-row')].find((n) => n.getClientRects().length); return !!(row && row.querySelector({json.dumps(selector)})); }})()"
                )
                check(holder, f"{where}: the first row should hold {selector}: {first}")
                check(first["top"] < first["view"] - 60, f"{where}: the first row should be in view: {first}")
                check(first["cap"] < 0 or first["cap"] == first["count"] - 1, f"{where}: caption and source close the main view: {first}")
                check(first["flip"], f"{where}: the block text button should be there: {first}")
                app.js("deselect(); 0")
                time.sleep(0.4)
    finally:
        size(app, 1280, 760, 1)


def test_small_data_edits_in_the_panel(app):
    app.fresh()
    size(app, 1700, 1000, 1.5)
    try:
        insert(app, "table")
        click_block(app, "table", inline=True)
        check(not app.js("!!document.querySelector('#panel .msheet')"), "a table is edited on the page, so its panel has no data sheet")
        app.js("deselect(); 0")
        time.sleep(0.5)
        for kind in ("chart",):
            insert(app, kind)
            click_block(app, kind, inline=True)
            app.wait("!!document.querySelector('#panel .rows-main .msheet input.ms-cell[data-r=\"1\"]')", 5, f"the {kind} mini sheet in the panel")
            spot = app.js(
                "(() => { const cell = document.querySelector('#panel .msheet input.ms-cell[data-r=\"1\"][data-c=\"1\"]'); cell.scrollIntoView({ block: 'nearest' }); const r = cell.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"
            )
            app.browser.click(*spot)
            time.sleep(0.4)
            glide = app.js("(() => { const hi = document.querySelector('#panel .msheet .ms-hi'); const cell = document.activeElement.getBoundingClientRect(); const r = hi.getBoundingClientRect(); return { on: hi.classList.contains('on'), dx: Math.abs(r.left - cell.left), dw: Math.abs(r.width - cell.width) }; })()")
            check(glide["on"] and glide["dx"] < 2 and glide["dw"] < 2, f"{kind}: the active cell highlight should sit on the cell: {glide}")
            app.js("(() => { const i = document.activeElement; i.setSelectionRange(i.value.length, i.value.length); })(); 0")
            app.browser.type("7")
            app.wait("S.source.split('\\n').some((line) => /\\|\\s*(17|27|47)\\s*\\|/.test(line))", 8, f"the {kind} cell to reach the document")
            rows = app.js("document.querySelectorAll('#panel .msheet .ms-row').length")
            app.js("(() => { const cells = [...document.querySelectorAll('#panel .msheet input.ms-cell')]; cells[cells.length - 1].focus(); })(); 0")
            app.browser.key("Tab")
            app.wait(f"document.querySelectorAll('#panel .msheet .ms-row').length === {rows + 1}", 5, f"Tab at the last {kind} cell to add a row")
            check(app.js("document.activeElement.matches('#panel .msheet input.ms-cell[data-c=\"0\"]')"), f"{kind}: the caret should move into the new row")
            app.js("(() => { const cell = document.activeElement; const data = new DataTransfer(); data.setData('text/plain', 'Pear\\t9\\nPlum\\t4'); cell.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true })); })(); 0")
            app.wait("S.source.includes('Plum') && S.source.includes('Pear')", 8, f"pasted {kind} rows to reach the document")
            app.js("deselect(); 0")
            time.sleep(0.5)
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        size(app, 1280, 760, 1)


def test_block_text_flips_and_round_trips(app):
    app.fresh()
    size(app, 1700, 1000, 1.5)
    try:
        insert(app, "chart")
        click_block(app, "chart", inline=True)
        before = app.js("S.source")
        saved = app.js("linesOf(S.panel.range).join('\\n')")
        app.browser.click(*app.js("(() => { const b = document.querySelector('#panel .rows-flip'); b.scrollIntoView({ block: 'nearest' }); const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"))
        app.wait("!!document.querySelector('#panel .rows-src')", 5, "the block text")
        check(app.js("document.querySelector('#panel .rows-src').value") == saved, "the block text should be exactly the saved block")
        app.js("(() => { const a = document.querySelector('#panel .rows-src'); a.value = a.value.replace(/\\n:::\\s*$/, ''); a.dispatchEvent(new Event('input')); })(); 0")
        time.sleep(0.9)
        check(app.js("document.querySelector('#panel .rows-src').classList.contains('bad')"), "a broken block should be marked and not saved")
        check(app.js("S.source") == before, "a broken block should not reach the document")
        app.js("(() => { const a = document.querySelector('#panel .rows-src'); a.value = linesOf(S.panel.range).join('\\n').replace('caption: Chart caption.', 'caption: Cups a day.'); a.dispatchEvent(new Event('input')); })(); 0")
        app.wait("S.source.includes('caption: Cups a day.')", 8, "the edited block text to reach the document")
        app.browser.click(*app.js("(() => { const r = document.querySelector('#panel .rows-flip').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"))
        app.wait("!!document.querySelector('#panel .rows-main')", 5, "the panel again")
        check(app.js("[...document.querySelectorAll('#panel .cap-sec textarea')].some((a) => a.value === 'Cups a day.')"), "the panel should show the edited caption")
        after = app.js("S.source")
        app.js("(() => { document.querySelector('#panel .rows-flip').click(); })(); 0")
        time.sleep(0.6)
        app.js("(() => { document.querySelector('#panel .rows-flip').click(); })(); 0")
        time.sleep(0.6)
        check(app.js("S.source") == after, "flipping without edits should leave the block untouched")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        size(app, 1280, 760, 1)


def test_more_opens_in_place_and_is_remembered(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.sections'); SPILL.last = null; 0")
    click_block(app, "figure")
    check(app.js("document.querySelector('#panel .rows-more > .more-body').hidden"), "More starts closed")
    app.browser.click(*app.js("(() => { const b = document.querySelector('#panel .rows-more > .more-head'); b.scrollIntoView({ block: 'nearest' }); const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()"))
    time.sleep(0.2)
    check(app.js("document.querySelector('#panel .rows-more > .more-body').getAnimations().length > 0 || window.matchMedia('(prefers-reduced-motion: reduce)').matches"), "More should spring open")
    time.sleep(0.6)
    labels = app.js("[...document.querySelectorAll('#panel .rows-more .line > label')].map((l) => l.textContent.trim())")
    check({"Width", "Align", "Alt text"} <= set(labels), f"More should hold layout and alt text: {labels}")
    app.js("deselect(); 0")
    time.sleep(0.5)
    click_block(app, "figure")
    check(not app.js("document.querySelector('#panel .rows-more > .more-body').hidden"), "More should stay open for figures next time")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_equation_entry_is_structured(app):
    app.fresh()
    size(app, 1700, 1000, 1.5)
    try:
        served = app.js("fetch('/vendor/mathlive/mathlive.min.js', { cache: 'no-store' }).then((r) => r.status)")
        if served != 200:
            print(f"        skip: MathLive is not served here ({served}), so the structured field cannot load", flush=True)
            return
        insert(app, "equation")
        click_block(app, "math")
        app.wait("(() => { const f = document.querySelector('#panel math-field'); return !!(f && f.shadowRoot && f.getClientRects().length); })()", 15, "the equation field")
        check(not app.js("[...document.querySelectorAll('#panel .rows-main textarea')].some((a) => a.getClientRects().length)"), "no raw equation text in the panel")
        app.js("(() => { const f = document.querySelector('#panel math-field'); f.focus(); f.executeCommand('selectAll'); f.executeCommand('deleteBackward'); })(); 0")
        time.sleep(0.3)
        for key in ["a", "^", "2"]:
            app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "text": key})
            app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key})
        app.browser.key("ArrowRight")
        for key in ["+", "b", "^", "2"]:
            app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "text": key})
            app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key})
        app.wait("S.source.includes('a^2+b^2')", 8, "a^2+b^2 to be saved")
        sup = app.js("(() => { const f = document.querySelector('#panel math-field'); return !!f.shadowRoot.querySelector('.ML__msubsup, .msubsup, [class*=sup]'); })()")
        check(sup, "the equation field should show a superscript")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        size(app, 1280, 760, 1)


TESTS = [
    test_equation_entry_is_structured,
    test_every_block_panel_keeps_its_controls_and_opens_on_the_main_one,
    test_main_kinds_open_as_one_calm_panel,
    test_small_data_edits_in_the_panel,
    test_block_text_flips_and_round_trips,
    test_more_opens_in_place_and_is_remembered,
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
