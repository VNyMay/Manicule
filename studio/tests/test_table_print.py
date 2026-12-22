import json
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

from test_sheet_editor import DATA, check, fill, open_block  # noqa: E402

WIDE = [["Farm", "2022", "2023", "2024"], ["Ashby", "41.2", "44.8", "47.1"], ["Brook End", "38.5", "36.9", "40.2"], ["Calder", "52.0", "55.3", "58.9"]]


def draw(*specs):
    done = subprocess.run(["node", str(ROOT / "engine" / "charts.js")], input=json.dumps(list(specs)).encode("utf-8"), capture_output=True, timeout=60)
    check(done.returncode == 0, done.stderr.decode("utf-8", errors="replace")[-400:])
    out = json.loads(done.stdout.decode("utf-8"))
    check(all("svg" in item for item in out), f"every chart should draw: {out}")
    return [item["svg"] for item in out]


def texts(svg):
    return re.findall(r"<text[^>]*>([^<]*)</text>", svg)


def test_line_axis_has_no_empty_years():
    years = [2018, 2019, 2020, 2021, 2022, 2023]
    (svg,) = draw({"type": "line", "width": 620, "series": [{"name": "North", "x": years, "y": [610, 655, 590, 720, 680, 745]}, {"name": "South", "x": years, "y": [540, 560, 610, 640, 700, 690]}]})
    shown = [int(t) for t in texts(svg) if re.fullmatch(r"20\d\d", t)]
    check(shown == years, f"the year axis should run over the data only: {shown}")
    offsets = re.findall(r'stroke-dashoffset="([^"]+)"', svg)
    check(offsets == ["3"], f"the dashed legend sample should be centred on its marker: {offsets}")


def test_negative_bars_hang_from_zero():
    (svg,) = draw({"type": "bar", "width": 620, "series": [{"name": "Change", "y": [5, -3, 8, -6], "xlabels": ["A", "B", "C", "D"]}]})
    bars = [tuple(float(v) for v in m) for m in re.findall(r'<rect x="[^"]+" y="([^"]+)" width="[^"]+" height="([^"]+)" fill', svg)]
    zero = [float(m) for m in re.findall(r'<line x1="[^"]+" y1="([^"]+)" x2="[^"]+" y2="\1" stroke="#141414" stroke-width="1.2"/>', svg)]
    check(len(bars) == 4 and zero, f"bars and a zero line should draw: {bars} {zero}")
    base = zero[-1]
    check(abs(bars[0][0] + bars[0][1] - base) < 0.05 and abs(bars[1][0] - base) < 0.05, f"bars should grow up and down from zero at {base}: {bars}")
    check(svg.rfind(f'y1="{zero[-1]:g}"') > svg.rfind("<rect"), "the zero line should sit on top of the bars")
    check("−6" in texts(svg) or "−2" in texts(svg), f"negative ticks should use a true minus sign: {texts(svg)}")
    check(not any(t.startswith("-") for t in texts(svg)), f"no hyphen minus in printed numbers: {texts(svg)}")


def test_pie_is_centred_and_labels_stay_legible():
    (svg,) = draw({"type": "pie", "width": 620, "series": [{"name": "Share", "y": [42, 23, 25, 10], "xlabels": ["Wheat", "Barley", "Pasture", "Woodland"]}]})
    width = float(re.search(r'viewBox="0 0 ([\d.]+)', svg).group(1))
    first = re.search(r'<path d="M([\d.]+) ([\d.]+)L([\d.]+) ([\d.]+)A([\d.]+)', svg)
    cx, radius = float(first.group(1)), float(first.group(5))
    keys = [float(x) for x in re.findall(r'<rect x="([\d.]+)"', svg)]
    words = re.findall(r'<text x="([\d.]+)" y="[^"]+" fill="#141414">([^<]+)</text>', svg)
    right = max(float(x) + len(word) * 12 * 0.54 for x, word in words)
    left_gap, right_gap = cx - radius, width - right
    check(keys and abs(left_gap - right_gap) < 4, f"the pie and its key should sit in the middle: left {left_gap:.1f}, right {right_gap:.1f}")
    inks = re.findall(r'fill="([^"]+)" font-weight="700"', svg)
    check(inks[:3] == ["#fff"] * 3 and inks[3] == "#141414", f"slice labels should pick the ink that reads on their colour: {inks}")


def test_sheet_matches_the_printed_table(app):
    open_block(app, "table")
    app.js(f"SHEET.grid.rows = {json.dumps(WIDE)}; SHEET.grid.sep = null; drawSheet(); sheetCommit(100); 0")
    app.wait("S.source.includes('Calder') && S.lastSent === S.source && !S.dirty", 20, "the table in the essay")
    time.sleep(0.6)
    shown = app.js(
        """(() => {
      const table = SHEET.root.querySelector('.sheet-table');
      const look = (el) => getComputedStyle(el);
      const cell = (r, c) => SHEET.root.querySelector(`td[data-r="${r}"][data-c="${c}"]`);
      const zoom = Math.max(0.5, Math.min(2, (parseFloat(S.settings['font-size']) || 11) / 12));
      const pt = parseFloat(SHEET.root.style.getPropertyValue('--pt'));
      const first = cell(0, 0).getBoundingClientRect();
      const last = cell(0, 3).getBoundingClientRect();
      const host = SHEET.root.parentNode.getBoundingClientRect();
      return {
        aligns: [0, 1, 2, 3].map((c) => look(cell(1, c)).textAlign),
        font: parseFloat(look(cell(1, 0)).fontSize),
        want: (parseFloat(S.settings['table-size']) || 10 * zoom) * pt,
        top: parseFloat(look(cell(0, 1)).borderTopWidth),
        head: parseFloat(look(cell(0, 1)).borderBottomWidth),
        guide: look(cell(2, 1)).borderLeftColor,
        span: [Math.round(first.left - host.left), Math.round(host.right - last.right)],
        looks: [...SHEET.root.classList].filter((name) => name.startsWith('look-')),
      };
    })()"""
    )
    check(shown["aligns"] == ["start", "right", "right", "right"], f"number columns should right-align like the printed table: {shown}")
    check(abs(shown["font"] - shown["want"]) < 0.3, f"the editing table should use the printed table size: {shown}")
    check(shown["looks"] == ["look-classic"], f"the sheet should carry the table style: {shown}")
    check(shown["top"] >= 2 and shown["head"] >= 1 and shown["top"] > shown["head"], f"the printed rules should show while editing: {shown}")
    check(abs(shown["span"][0] - shown["span"][1]) <= 2, f"the editing grid should sit on the printed table's edges: {shown}")
    app.js("rowSet(S.panel.model, 'align', 'c'); drawSheet(); 0")
    centred = app.js("[0, 1, 2, 3].map((c) => getComputedStyle(SHEET.root.querySelector(`td[data-r=\"1\"][data-c=\"${c}\"]`)).textAlign)")
    check(centred == ["center"] * 4, f"the align option should win like it does in print: {centred}")
    app.js("rowSet(S.panel.model, 'align', ''); rowSet(S.panel.model, 'style', 'grid'); drawSheet(); 0")
    check(app.js("SHEET.root.classList.contains('look-grid') && !SHEET.root.classList.contains('look-classic')"), "the grid style should switch the editing look")
    app.js("rowSet(S.panel.model, 'style', ''); drawSheet(); 0")


def table_settled(app, look):
    app.js("closeSheet(); if (typeof closePanel === 'function') closePanel(); 0")
    if look:
        app.js(f"setHeader('look', {json.dumps(look)}); 0")
    app.wait("!S.dirty && S.lastSent === S.source", 30, "the look to apply")
    time.sleep(3)
    app.settled(60)
    app.wait("S.ranges.some((r) => r.kind === 'table' && (S.regions[String(r.id)] || []).length) && !!document.querySelector('.fb[data-kind=\"table\"] .fb-crop')", 30, "the printed table")
    time.sleep(0.8)


def open_printed_table(app):
    return app.js(
        """(() => {
      const fb = document.querySelector('.fb[data-kind="table"]');
      let next = fb.nextElementSibling;
      while (next && !next.textContent.trim()) next = next.nextElementSibling;
      const before = next.getBoundingClientRect().top;
      const entry = FLOW.map.find((item) => item && item.kind === 'table');
      openPanel(flowRangeFor(entry));
      const after = next.getBoundingClientRect().top;
      const td = SHEET.root.querySelector('td[data-r="1"][data-c="0"]');
      const crop = fb.querySelector('.fb-view > .fb-crop');
      const zoom = Math.max(0.5, Math.min(2, (parseFloat(S.settings['font-size']) || 11) / 12));
      const pt = parseFloat(SHEET.root.style.getPropertyValue('--pt'));
      return {
        moved: Math.abs(after - before),
        font: parseFloat(getComputedStyle(td).fontSize),
        want: (parseFloat(S.settings['table-size']) || 10 * zoom) * pt,
        size: S.settings['table-size'],
        caption: Boolean(crop && crop.getBoundingClientRect().height > 8 && getComputedStyle(fb.querySelector('.fb-view')).display !== 'none'),
        below: crop ? SHEET.root.querySelector('td[data-r="0"]').getBoundingClientRect().top - crop.getBoundingClientRect().bottom : null,
        clear: crop ? (() => {
          const real = S.ranges.find((range) => range.start === SHEET.range.start);
          const span = S.regions[String(real.id)][0];
          const text = Math.max(span.cap - 4, 2 * span.cap - span.grid);
          const ink = crop.getBoundingClientRect().top + (text - span.y0 + 2) * FLOW_L * flowZoom();
          return SHEET.root.querySelector('.sheet-handles').getBoundingClientRect().top - ink;
        })() : null,
        coarse: matchMedia('(pointer: coarse)').matches,
      };
    })()"""
    )


LONG = [WIDE[0][:3]] + [[f"Plot {n}", str(10 + n), f"{20.5 + n:.1f}"] for n in range(18)]


def open_long_table(app, caption=""):
    open_block(app, "table")
    named = f"captionTurn(S.panel.model, true); rowSet(S.panel.model, 'caption', {json.dumps(caption)}); " if caption else ""
    app.js(f"{named}SHEET.grid.rows = {json.dumps(LONG)}; SHEET.grid.sep = null; drawSheet(); sheetCommit(100); 0")
    app.wait(f"S.source.includes('Plot 17') && S.source.includes({json.dumps(caption)}) && S.lastSent === S.source && !S.dirty", 20, "the table in the essay")


def test_opening_a_table_keeps_the_page_still(app):
    open_long_table(app)
    table_settled(app, "")
    bare = open_printed_table(app)
    app.js("closeSheet(); if (typeof closePanel === 'function') closePanel(); 0")
    check(bare["moved"] < 2, f"opening a table without a caption should not move the text below: {bare}")
    check(not bare["caption"], f"a table without a caption keeps no caption strip while editing: {bare}")
    open_long_table(app, "Yields by plot.")
    seen = {}
    for look in ("", "compact"):
        table_settled(app, look)
        seen[look] = open_printed_table(app)
    app.js("closeSheet(); if (typeof closePanel === 'function') closePanel(); setHeader('look', ''); 0")
    check(seen["compact"]["size"] == "10.5", f"the look's table size should reach the editor: {seen}")
    for look, shown in seen.items():
        check(abs(shown["font"] - shown["want"]) < 0.3, f"{look or 'default'}: the editing table should use the printed table size: {shown}")
        check(shown["moved"] < 2, f"{look or 'default'}: opening the table should not move the text below: {shown}")
        check(shown["caption"] and shown["below"] is not None and shown["below"] > 0, f"{look or 'default'}: the caption should stay above the grid while editing: {shown}")
        check(shown["clear"] is not None and shown["clear"] >= -0.5, f"{look or 'default'}: the column handles should stay clear of the caption text: {shown}")


def test_touch_handles_stay_clear_of_the_caption(app):
    open_long_table(app, "Yields by plot.")
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    try:
        seen = {}
        for look in ("", "compact"):
            table_settled(app, look)
            seen[look] = open_printed_table(app)
    finally:
        app.js("closeSheet(); if (typeof closePanel === 'function') closePanel(); setHeader('look', ''); 0")
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
    for look, shown in seen.items():
        check(shown["coarse"], f"touch emulation should give a coarse pointer: {shown}")
        check(shown["caption"] and shown["below"] > 0, f"{look or 'default'}: the caption should stay above the grid on touch: {shown}")
        check(shown["clear"] is not None and shown["clear"] >= -0.5, f"{look or 'default'}: the touch column handles should not cross the caption text: {shown}")


DOTS = """(() => {
  const fb = document.querySelector('.fb[data-kind="table"]');
  const crop = fb.querySelector('.fb-view > .fb-crop');
  const real = S.ranges.find((range) => range.start === SHEET.range.start);
  const span = S.regions[String(real.id)][0];
  const text = Math.max(span.cap - 4, 2 * span.cap - span.grid);
  const ink = crop.getBoundingClientRect().top + (text - span.y0 + 2) * FLOW_L * flowZoom();
  const dots = [...SHEET.root.querySelectorAll('.col-handle .sheet-grip, .corner .sheet-grip')].filter((dot) => Number(getComputedStyle(dot).opacity) > 0.5).map((dot) => dot.getBoundingClientRect());
  const rule = SHEET.root.querySelector('td[data-r="0"]');
  const top = rule.getBoundingClientRect().top;
  return { shown: dots.length, clear: dots.length ? Math.min(...dots.map((dot) => dot.top)) - ink : null, off: dots.length ? Math.max(...dots.map((dot) => Math.abs((dot.top + dot.bottom) / 2 - top))) : null };
})()"""


def hover(app, x, y):
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "button": "none", "buttons": 0})
    time.sleep(0.5)


def test_hover_dots_stay_clear_of_the_caption(app):
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 1})
    open_long_table(app, "Yields by plot.")
    seen = {}
    try:
        for look in ("", "compact"):
            table_settled(app, look)
            open_printed_table(app)
            time.sleep(1.4)
            spot = app.js("(() => { const r = SHEET.root.querySelector('td[data-r=\"2\"][data-c=\"1\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
            hover(app, spot[0] - 20, spot[1])
            hover(app, *spot)
            seen[look] = [app.js(DOTS)]
            corner = app.js("(() => { const r = SHEET.root.querySelector('td[data-r=\"0\"][data-c=\"0\"]').getBoundingClientRect(); return [r.left - 8, r.top - 8]; })()")
            hover(app, *corner)
            seen[look].append(app.js(DOTS))
    finally:
        app.js("closeSheet(); if (typeof closePanel === 'function') closePanel(); setHeader('look', ''); 0")
    for look, both in seen.items():
        for shown in both:
            check(shown["shown"] >= 1, f"{look or 'default'}: hovering should show a dot: {both}")
            check(shown["clear"] >= -0.5, f"{look or 'default'}: hover dots should stay clear of the caption text: {both}")
            check(shown["off"] < 1.5, f"{look or 'default'}: column dots should sit on the top rule: {both}")


def test_preview_sheet_covers_its_caption(app):
    open_block(app, "table")
    app.js(f"SHEET.grid.rows = {json.dumps([row[:3] for row in WIDE])}; SHEET.grid.sep = null; drawSheet(); sheetCommit(100); 0")
    app.wait("S.source.includes('Calder') && S.lastSent === S.source && !S.dirty", 20, "the table in the essay")
    app.js("closeSheet(); if (typeof closePanel === 'function') closePanel(); 0")
    time.sleep(3)
    app.js("flowShow(false); 0")
    try:
        app.wait("!FLOW.on && !S.dirty && S.ranges.some((r) => r.kind === 'table' && (S.regions[String(r.id)] || []).some((span) => span.cap > span.y0))", 60, "the preview pages")
        time.sleep(1)
        shown = app.js(
            """(() => {
          const range = S.ranges.find((r) => r.kind === 'table' && (S.regions[String(r.id)] || []).length);
          const span = S.regions[String(range.id)][0];
          openPanel(range);
          const page = $('#pages').children[span.page].getBoundingClientRect();
          const root = SHEET.root.getBoundingClientRect();
          const bar = SHEET.root.querySelector('.sheet-bar').getBoundingClientRect();
          const lid = page.top + span.y0 * S.scale;
          return { root: root.top, lid, bar: bar.bottom, below: SHEET.root.classList.contains('bar-below'), on: SHEET.root.parentNode === $('#pages').children[span.page] };
        })()"""
        )
    finally:
        app.js("closeSheet(); if (typeof closePanel === 'function') closePanel(); flowShow(true); 0")
    check(shown["on"], f"the editing table should sit on its preview page: {shown}")
    check(shown["root"] <= shown["lid"] + 1, f"in Preview the editing table should cover the printed caption, not cut through it: {shown}")
    check(shown["below"] or shown["bar"] <= shown["root"] + 1, f"in Preview the strip should sit above the editing table: {shown}")


def test_editor_matches_print_spacing_bands_and_aligns(app):
    open_block(app, "table")
    app.js(f"SHEET.grid.rows = {json.dumps(WIDE)}; SHEET.grid.sep = null; drawSheet(); 0")
    pad = lambda: app.js("(() => { const cell = (r) => SHEET.root.querySelector(`td[data-r=\"${r}\"][data-c=\"1\"]`); const td = cell(1); const u = parseFloat(SHEET.root.style.getPropertyValue('--pt')) * parseFloat(SHEET.root.style.getPropertyValue('--sheet-zoom')); const pitch = (cell(3).getBoundingClientRect().top - cell(1).getBoundingClientRect().top) / 2 / flowZoom(); return [(pitch - parseFloat(getComputedStyle(td).lineHeight)) / u / 2, parseFloat(getComputedStyle(td).paddingLeft) / u]; })()")
    wide = pad()
    app.js("rowSet(S.panel.model, 'width', 'auto'); drawSheet(); 0")
    auto = pad()
    app.js("rowSet(S.panel.model, 'wrap', 'no'); drawSheet(); 0")
    unwrapped = pad()
    app.js("rowSet(S.panel.model, 'wrap', 'right'); drawSheet(); 0")
    wrapped = pad()
    app.js("rowSet(S.panel.model, 'wrap', ''); drawSheet(); 0")
    check(abs(unwrapped[1] - 16) < 0.05, f"wrap: no prints like an unwrapped auto table and should edit the same: {unwrapped}")
    check(abs(wrapped[1] - 6) < 0.05, f"a wrapped table prints full width inside its box and should edit the same: {wrapped}")
    app.js("rowSet(S.panel.model, 'width', ''); rowSet(S.panel.model, 'size', 'small'); drawSheet(); 0")
    small = pad()
    app.js("rowSet(S.panel.model, 'size', ''); rowSet(S.panel.model, 'style', 'grid'); drawSheet(); 0")
    grid = pad()
    app.js("rowSet(S.panel.model, 'style', 'minimal'); drawSheet(); 0")
    minimal = pad()
    app.js("rowSet(S.panel.model, 'style', ''); drawSheet(); 0")
    check(abs(wide[0] - 2.6) < 0.2 and abs(wide[1] - 6) < 0.05, f"a full-width table should edit at the printed row pitch with 2.6pt 6pt padding: {wide}")
    check(abs(minimal[0] - 2.6) < 0.2, f"a look with no printed row rules should edit at the printed row pitch: {minimal}")
    check(abs(grid[0] - 2.85) < 0.2, f"the grid look prints 0.5pt row rules and should edit at that pitch: {grid}")
    check(abs(auto[1] - 16) < 0.05, f"an auto-width table prints with 16pt sides and should edit the same: {auto}")
    check(abs(small[0] - 2.2) < 0.2 and abs(small[1] - 5) < 0.05, f"a small table prints with 2.2pt 5pt padding and should edit the same: {small}")
    banded = lambda: app.js("[...SHEET.root.querySelectorAll('.sheet-table tr:not(.sheet-handles)')].map((tr) => getComputedStyle(tr.querySelector('td')).backgroundColor !== 'rgb(255, 255, 255)')")
    app.js("rowSet(S.panel.model, 'bands', 'yes'); drawSheet(); 0")
    with_head = banded()
    app.js("rowSet(S.panel.model, 'header', 'no'); drawSheet(); 0")
    without_head = banded()
    app.js("rowSet(S.panel.model, 'header', ''); rowSet(S.panel.model, 'bands', ''); drawSheet(); 0")
    check(with_head[1:] == [False, True, False], f"bands should start on the second body row like print: {with_head}")
    check(without_head == [False, True, False, True], f"with the header off, bands should still start on the second body row: {without_head}")
    lit = lambda: app.js("(() => { SHEET.picked = new Set(); SHEET.active = SHEET.root.querySelector('td[data-r=\"2\"][data-c=\"1\"]'); paintPicked(); return [...SHEET.root.querySelectorAll('.sheet-bar [data-side].on')].map((b) => b.dataset.side); })()")
    automatic = lit()
    app.js("rowSet(S.panel.model, 'align', 'c'); drawSheet(); 0")
    option = lit()
    app.js("rowSet(S.panel.model, 'align', ''); drawSheet(); 0")
    check(automatic == ["right"], f"a number column that right-aligns by itself should light Align right: {automatic}")
    check(option == ["center"], f"a column centred by the align option should light Centre: {option}")


def test_negative_value_labels_sit_at_the_bar_end():
    vertical, horizontal = draw(
        {"type": "bar", "width": 620, "labels": True, "series": [{"name": "Change", "y": [5, -3], "xlabels": ["A", "B"]}]},
        {"type": "hbar", "width": 620, "labels": True, "series": [{"name": "Change", "y": [5, -3], "xlabels": ["A", "B"]}]},
    )
    bars = [tuple(float(v) for v in m) for m in re.findall(r'<rect x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)" fill', vertical)]
    label = re.search(r'<text x="[^"]+" y="([^"]+)"[^>]*font-size="[^"]+">\u22123</text>', vertical)
    check(label and float(label.group(1)) > bars[1][1] + bars[1][3], f"a negative bar's value should sit below its end: {label and label.group(0)} {bars}")
    bars = [tuple(float(v) for v in m) for m in re.findall(r'<rect x="([^"]+)" y="([^"]+)" width="([^"]+)" height="([^"]+)" fill', horizontal)]
    label = re.search(r'<text x="([^"]+)" y="[^"]+" text-anchor="end"[^>]*font-size="[^"]+">\u22123</text>', horizontal)
    names = [float(x) for x in re.findall(r'<text x="([^"]+)" y="[^"]+" text-anchor="end" fill="[^"]+">[AB]</text>', horizontal)]
    check(label and float(label.group(1)) <= bars[1][0], f"a negative bar's value should sit left of its end: {label and label.group(0)} {bars}")
    check(names and float(label.group(1)) - 20 > max(names), f"the value should clear the category names: {label.group(0)} {names}")


def test_sheet_css_uses_the_house_motion_and_ui_face():
    css = (ROOT / "studio" / "press.css").read_text(encoding="utf-8")
    blocks = dict((name.strip(), body) for name, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css))
    check("--f-hand" not in blocks[".sheet .sheet-name"] and "--f-ui" in blocks[".sheet .sheet-name"], f"the data label uses the UI face: {blocks['.sheet .sheet-name']}")
    grip = blocks[".sheet-table .sheet-grip"]
    check("ms" not in grip and "var(--fast)" in grip and "var(--mid)" in grip, f"grip motion should use the motion tokens: {grip}")
    check("border-bottom" not in blocks[".sheet-table tr.head td"], f"the printed head rule comes from rows.css only: {blocks['.sheet-table tr.head td']}")
    check("text-wrap: pretty" in blocks[".tour-text"], "tour text should wrap evenly")
    for name in ("press.css", "rows.css"):
        text = (ROOT / "studio" / name).read_text(encoding="utf-8")
        check("tr:nth-child(even):not(.head)" not in text, f"{name} should band rows the way print does")
    flow = (ROOT / "studio" / "flow.css").read_text(encoding="utf-8")
    check(".fb.sheeting > .fb-view {\n  display: none;" not in flow, "editing a table should keep its caption")
    check(not any(".capped" in name and ":first-child" in name for name, _ in re.findall(r"([^{}]+)\{([^{}]*)\}", flow)), "the kept caption crop must not depend on being the first child, a page gap can sit before it")


def test_merge_is_offered_only_when_it_can_work(app):
    open_block(app, "table")
    fill(app)
    app.js("SHEET.picked = new Set(); SHEET.active = SHEET.root.querySelector('td[data-r=\"1\"][data-c=\"0\"]'); 0")
    check(app.js("!canMerge() && !canUnmerge()"), "one plain cell can neither merge nor unmerge")
    app.js("SHEET.picked = new Set(['1,0', '1,1']); paintPicked(); 0")
    check(app.js("canMerge() && !canUnmerge()"), "two cells can merge")
    app.js("mergeCells(); 0")
    app.js("SHEET.picked = new Set(); SHEET.active = SHEET.root.querySelector('td[data-r=\"1\"][data-c=\"0\"]'); 0")
    check(app.js("canUnmerge()"), "a merged cell can unmerge")


def test_strip_shows_the_cell_state(app):
    open_block(app, "table")
    fill(app)
    app.js("SHEET.picked = new Set(['1,1', '2,1']); paintPicked(); restyle({ flag: 'bold' }); alignColumns('right'); 0")
    time.sleep(0.3)
    lit = app.js("[...SHEET.root.querySelectorAll('.sheet-bar .fmt-btn.on')].map((b) => b.dataset.flag || b.dataset.side)")
    check(sorted(lit) == ["bold", "right"], f"bold and right-aligned cells should light their buttons: {lit}")
    app.js("SHEET.picked = new Set(); SHEET.active = SHEET.root.querySelector('td[data-r=\"1\"][data-c=\"0\"]'); paintPicked(); 0")
    lit = app.js("[...SHEET.root.querySelectorAll('.sheet-bar .fmt-btn.on')].map((b) => b.dataset.flag || b.dataset.side)")
    check(lit == [], f"a plain cell should light nothing: {lit}")


def test_chart_data_label_uses_the_ui_face(app):
    open_block(app, "chart")
    face = app.js("getComputedStyle(SHEET.root.querySelector('.sheet-name')).fontFamily")
    hand = app.js("getComputedStyle(document.documentElement).getPropertyValue('--f-hand').trim()")
    check(hand.split(",")[0].strip("'\" ") not in face, f"handwriting is only for margin notes: {face}")
    align = app.js("(() => { SHEET.grid.rows = " + json.dumps(DATA) + "; drawSheet(); return getComputedStyle(SHEET.root.querySelector('td[data-r=\"1\"][data-c=\"1\"]')).textAlign; })()")
    check(align == "right", f"numbers in the chart data should right-align: {align}")


def test_strip_keeps_its_size_at_any_zoom(app):
    open_block(app, "table")
    app.settled(60)
    sizes = []
    for zoom in (1, 1.25, 0.8):
        app.js(f"S.scale = FLOW_L * {zoom}; flowZoomBox(); 0")
        time.sleep(0.4)
        sizes.append(app.js("(() => { const r = SHEET.root.querySelector('.sheet-bar').getBoundingClientRect(); const s = SHEET.root.getBoundingClientRect(); return [Math.round(r.height), flowZoom(), Math.round(r.right - s.right)]; })()"))
    app.js("S.scale = FLOW_L; flowZoomBox(); 0")
    check(abs(sizes[0][0] - sizes[1][0]) <= 1 and sizes[1][1] > 1.2, f"the table strip should stay UI-sized when the page zooms in: {sizes}")
    check(sizes[1][2] <= sizes[0][2] + 2 and sizes[2][2] <= sizes[0][2] + 2, f"zooming should never push the strip further past the table: {sizes}")


def test_long_labels_stay_on_the_page():
    long = "A very long category name that keeps going and going"
    bar, pie = draw(
        {"type": "hbar", "width": 600, "series": [{"name": "a", "y": [3, 5], "xlabels": [long, "Short"]}]},
        {"type": "pie", "width": 600, "series": [{"name": "s", "y": [1, 2], "xlabels": [long * 2, "B"]}]},
    )
    for svg in (bar, pie):
        cut = [word for word in texts(svg) if word.endswith("…")]
        check(len(cut) == 1 and len(cut[0]) * 12 * 0.54 <= 600, f"an over-long label should end in an ellipsis inside the chart: {cut}")


def test_hover_reveals_fade_in():
    css = (ROOT / "studio" / "rows.css").read_text(encoding="utf-8")
    blocks = {}
    for names, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        for name in names.split(","):
            blocks[" ".join(name.split())] = blocks.get(" ".join(name.split()), "") + body
    for name in (".rw-grip", ".ms-grab", ".rw-cut", ".sheet-table td", ".sheet-table .sheet-grip"):
        check("transition" in blocks.get(name, "") and ("opacity" in blocks.get(name, "") or "background-color" in blocks.get(name, "")), f"{name} should ease between states, not jump: {blocks.get(name)}")


def test_widths_apply_only_where_the_editor_shows_them():
    import tempfile

    from lib.parse import compile_text

    def build(options):
        text = "---\ntitle: T\n---\n\n:::table\n" + options + "\n| A | B | C |\n|---|---|---|\n| 1 | 2 | 3 |\n:::\n"
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "t.txt"
            path.write_text(text, encoding="utf-8")
            _, _, body, _, report = compile_text(path, text)
            return "<colgroup>" in body, [str(error) for error in report.errors]

    check(build("widths: 20 30 50") == (True, []), "widths should set the printed columns")
    check(build("widths: 20 30 50\ntranspose: yes") == (False, []), "a turned table edits without widths, so it should print without them")
    check(build("widths: 20 30\ncols: A, B") == (False, []), "a table with picked columns edits without widths, so it should print without them")
    check(build("widths: 20 30")[1], "a widths list that does not match the columns should be reported")


PLAIN = [test_widths_apply_only_where_the_editor_shows_them, test_line_axis_has_no_empty_years, test_negative_bars_hang_from_zero, test_negative_value_labels_sit_at_the_bar_end, test_pie_is_centred_and_labels_stay_legible, test_long_labels_stay_on_the_page, test_hover_reveals_fade_in, test_sheet_css_uses_the_house_motion_and_ui_face]
TESTS = [test_sheet_matches_the_printed_table, test_opening_a_table_keeps_the_page_still, test_touch_handles_stay_clear_of_the_caption, test_hover_dots_stay_clear_of_the_caption, test_preview_sheet_covers_its_caption, test_editor_matches_print_spacing_bands_and_aligns, test_strip_keeps_its_size_at_any_zoom, test_merge_is_offered_only_when_it_can_work, test_strip_shows_the_cell_state, test_chart_data_label_uses_the_ui_face]


def main():
    from e2e import App

    words = sys.argv[1:]
    pick = lambda tests: [test for test in tests if not words or any(word in test.__name__ for word in words)]
    app = None
    passed = failed = 0
    started = time.time()
    try:
        for test in pick(PLAIN) + pick(TESTS):
            began = time.time()
            name = test.__name__[5:]
            try:
                if test in PLAIN:
                    test()
                else:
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
