import contextlib
import io
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, open_block, open_sources, press

STUDIO = ROOT / "studio"
MINE_CSS = ["sources.css", "check.css", "history.css", "panels.css", "fields.css", "rows.css"]
MINE_JS = ["sources.js", "check.js", "history.js", "panels.js", "fields.js", "rows.js", "pickers.js", "sheet.js", "controls.js"]

SHARED_LOOK = ".pill, .round, .list-row"
OWN_PARTS = ", ".join(
    [
        ".segments button",
        ".cards .card",
        ".swatch-dot",
        ".check-row",
        ".hv-main",
        ".drop",
        ".nf-date",
        ".nf-day",
        ".nf-cell",
        ".nf-cal-title",
        ".spill button",
        ".rw-file",
        ".layer-title",
        ".colour-swatch",
        ".cpop-dot",
        ".fpop-item",
        ".panel-help",
        ".srcs-face",
        ".numbox-arrow",
        ".theme",
    ]
)

OWN_SHEETS = ["panels.css", "fields.css", "check.css", "sources.css", "evidence.css"]

STILL_HOVERS = r"""((files) => {
  const out = [];
  const walk = (rules, name) => {
    for (const rule of rules) {
      if (!(rule instanceof CSSStyleRule)) {
        if (rule.media && !matchMedia(rule.media.mediaText).matches) continue;
        if (rule.cssRules) walk(rule.cssRules, name);
        continue;
      }
      const props = [...rule.style].filter((p) => /^(background-color|color|border-(top|right|bottom|left)-color|box-shadow|opacity)$/.test(p));
      if (!props.length) continue;
      rule.selectorText.split(/,(?![^(]*\))/).forEach((part) => {
        if (!part.includes(':hover') || part.includes('::')) return;
        const base = part.replace(/:where\(:not\(\[data-hover-still\] \*\)\)/g, '').replace(/:hover|:focus-within/g, '').replace(/:is\(\s*,\s*\)/g, '');
        let nodes = [];
        try {
          nodes = [...document.querySelectorAll(base)];
        } catch (error) {
          return;
        }
        nodes.filter((node) => node.getClientRects().length).slice(0, 2).forEach((node) => {
          const style = getComputedStyle(node);
          const names = style.transitionProperty.split(',').map((x) => x.trim());
          const times = style.transitionDuration.split(',').map(parseFloat);
          const moves = (p) => names.some((n, i) => times[i % times.length] > 0 && (n === 'all' || n === p || (n === 'border-color' && p.startsWith('border-'))));
          const still = props.filter((p) => !moves(p));
          if (still.length) out.push(`${name}: ${part.trim()} snaps ${still.join(' ')}`);
        });
      });
    }
  };
  [...document.styleSheets].forEach((sheet) => {
    const name = (sheet.href || '').split('/').pop().split('?')[0];
    if (files.includes(name)) walk(sheet.cssRules, name);
  });
  return [...new Set(out)];
})"""

GROUP_GAPS = """[...document.querySelectorAll('#checkSheet .check-group')].map((group) => {
  const title = group.querySelector('.check-group-title');
  const next = title.nextElementSibling;
  const control = next && next.querySelector('.drop, .check-own-row, .check-own-input');
  return [group.dataset.group, control ? Math.round(control.getBoundingClientRect().top - title.getBoundingClientRect().bottom) : null];
}).filter((row) => row[1] !== null)"""

BESPOKE = """((scopes, own) => {
  const out = [];
  document.querySelectorAll(scopes).forEach((scope) => scope.querySelectorAll('button').forEach((b) => {
    const r = b.getBoundingClientRect();
    if (!r.width || b.closest('[hidden]') || b.matches(%s) || b.matches(own)) return;
    out.push(`${b.className || '(no class)'} "${b.textContent.trim().slice(0, 24)}"`);
  }));
  return [...new Set(out)];
})""" % json.dumps(SHARED_LOOK)


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def api_hook(app, body):
    app.js(f"window.__api = window.__api || api; window.api = (route, data) => {{ {body} return window.__api(route, data); }}; 0")


def api_restore(app):
    app.js("if (window.__api) window.api = window.__api; 0")


def press_scale(app, selector):
    spot = app.js(f"(() => {{ document.querySelectorAll('[data-press]').forEach((x) => x.removeAttribute('data-press')); const el = [...document.querySelectorAll({json.dumps(selector)})].find((x) => x.getClientRects().length); if (!el) return null; el.dataset.press = '1'; el.scrollIntoView({{ block: 'center', behavior: 'instant' }}); return true; }})()")
    if not spot:
        return None
    time.sleep(0.4)
    spot = app.js("(() => { const r = document.querySelector('[data-press]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    scale = "getComputedStyle(document.querySelector('[data-press]')).scale"

    def mouse(kind, x, y):
        held = {"button": "left", "buttons": 1, "clickCount": 1} if kind != "mouseMoved" else {}
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **held})

    mouse("mouseMoved", spot[0], spot[1])
    time.sleep(0.25)
    rest = app.js(scale)
    mouse("mousePressed", spot[0], spot[1])
    time.sleep(0.25)
    held = app.js(scale)
    mouse("mouseMoved", 4, 4)
    mouse("mouseReleased", 4, 4)
    time.sleep(0.3)
    return rest, held


def test_check_keeps_school_tasks_for_ib_writers():
    sys.path.insert(0, str(ROOT / "engine"))
    from lib import checks

    file = STUDIO / "starters" / "history-ia.txt"
    text = file.read_text(encoding="utf-8")
    with contextlib.redirect_stdout(io.StringIO()):
        ib = checks.run(file, text, ib=True)
        other = checks.run(file, text, ib=False)
        essay = checks.run(STUDIO / "starters" / "essay.txt", (STUDIO / "starters" / "essay.txt").read_text(encoding="utf-8"), ib=False)
        none = checks.run(file, text, task="none", ib=True)
    check(ib["detected"] == "history-ia", f"an IB writer should still get the History IA checklist: {ib['detected']}")
    check(other["detected"] is None and other["task"] is None, f"everyone else should get no checklist by default: {other['task']}")
    check(essay["task"] is None, f"general documents should not be given a checklist either: {essay['task']}")
    check(none["task"] is None, "choosing None should stick even for IB writers")
    flags = {item["id"]: item["ib"] for item in checks.tasks()}
    check(flags["essay"] is False and flags["history-ia"] is True, f"tasks should say which ones are IB: {flags}")


def test_area_has_no_banned_styles_or_copy():
    found = []
    for name in MINE_CSS:
        text = (STUDIO / name).read_text(encoding="utf-8")
        for number, line in enumerate(text.splitlines(), 1):
            if "backdrop-filter" in line:
                found.append(f"{name}:{number} backdrop-filter")
            if "--f-hand" in line:
                found.append(f"{name}:{number} handwriting face")
            if re.search(r"font:\s*[^;]*\S\s+inherit\s*;", line):
                found.append(f"{name}:{number} invalid font shorthand")
            if "#f1f1ec" in line or "#5d5d58" in line:
                found.append(f"{name}:{number} hard-coded light chip colour")
            if re.match(r"\.hv-(line|page|quote|item|set)\b", line):
                found.append(f"{name}:{number} dead text-diff rule")
            if re.match(r"\.(stepper|versions|version)\b", line):
                found.append(f"{name}:{number} dead panel rule")
        if len(re.findall(r"^\.hv-chip \{", text, re.M)) > 1:
            found.append(f"{name}: .hv-chip defined twice")
    for name in MINE_JS:
        text = (STUDIO / name).read_text(encoding="utf-8")
        for word in ["hand in", "teacher", "supervisor", "Pick task", "SRC_MARK", "citeAt("]:
            if word in text:
                found.append(f"{name}: {word}")
        if "—" in text:
            found.append(f"{name}: em dash")
    check(not found, "\n        " + "\n        ".join(found))


def test_sources_read_as_bibliography_lines(app):
    app.fresh()
    open_sources(app)
    look = app.js(
        """(() => {
      const hand = getComputedStyle(document.documentElement).getPropertyValue('--f-hand').trim().split(',')[0].replace(/['"]/g, '');
      return [...document.querySelectorAll('#panel .srcs-card')].map((card) => {
        const s = getComputedStyle(card);
        const year = card.querySelector('.srcs-year');
        return { border: s.borderTopWidth, shadow: s.boxShadow, tile: !!card.querySelector('.srcs-type'), hand: hand && getComputedStyle(year).fontFamily.includes(hand), nums: getComputedStyle(year).fontVariantNumeric };
      });
    })()"""
    )
    check(len(look) == 5, f"the demo has five sources: {look}")
    for row in look:
        check(row["border"] == "0px" and row["shadow"] == "none", f"source rows should not be boxed cards: {row}")
        check(not row["tile"] and not row["hand"], f"no icon tile and no handwritten year: {row}")
        check("tabular-nums" in row["nums"], f"years should use tabular figures: {row}")
    long = "A Very Long Title About Steam Engines, Mills, Canals, Railways and the Making of Industrial Towns Across Northern England and Scotland"
    for count in (0, 1, 5, 40):
        body = []
        for n in range(count):
            fields = [f"@s{n}", "type: book", f"title: {long if n % 3 == 0 else 'Short ' + str(n)}"]
            if n % 2:
                fields += [f"author: Writer{n}, Ann; Other, Bo; Third, Cy", "year: 1901"]
            if n % 4 == 1:
                fields.append("publisher: A Publisher With A Rather Long Name For Testing Overflow")
            body += fields + [""]
        started = app.js(f"(() => {{ const t = performance.now(); S.panel.model.body = {json.dumps(body)}; renderPanel(); return performance.now() - t; }})()")
        time.sleep(0.3)
        shape = app.js(
            """(() => {
          const cards = [...document.querySelectorAll('#panel .srcs-card')];
          const bad = cards.filter((card) => {
            const box = card.getBoundingClientRect();
            const year = card.querySelector('.srcs-year').getBoundingClientRect();
            const title = card.querySelector('.srcs-title').getBoundingClientRect();
            return card.scrollWidth > card.clientWidth + 1 || year.right > box.right + 0.5 || (year.width && title.right > year.left + 0.5 && title.top < year.bottom - 2);
          }).length;
          return { cards: cards.length, bad, empty: !!document.querySelector('#panel .srcs-empty') };
        })()"""
        )
        check(shape["cards"] == count and shape["bad"] == 0, f"{count} sources should lay out cleanly: {shape}")
        check(shape["empty"] == (count == 0), f"the empty line should show only with no sources: {shape}")
        check(started < 400, f"{count} sources took {started:.0f}ms to draw")
    app.js("closePanel(); 0")


def test_source_delete_undo_survives_a_redraw(app):
    app.fresh()
    open_sources(app)
    before = app.js("S.source")
    press(app, "#panel .srcs-card[data-key=hobsbawm1968] .srcs-cut")
    app.wait("!S.source.includes('@hobsbawm1968\\ntype')", 10, "the first source to go")
    app.js("S.panel.model = parseBlock('sources', linesOf(S.panel.range)); renderPanel(); 0")
    time.sleep(0.6)
    press(app, "#panel .srcs-card[data-key=mokyr2009] .srcs-cut")
    app.wait("!S.source.includes('@mokyr2009\\ntype')", 10, "the second source to go")
    app.js("document.querySelector('#toast .toast-act').click()")
    app.wait("S.source.includes('@mokyr2009\\ntype')", 10, "the second source to come back")
    check("@hobsbawm1968\ntype" not in app.js("S.source"), "undoing one delete must not bring back another")
    app.js("S.panel.model = parseBlock('sources', linesOf(S.panel.range)); renderPanel(); srcRestore('hobsbawm1968', " + json.dumps(["@hobsbawm1968", "type: book", "author: Hobsbawm, Eric J.", "title: Industry and Empire", "year: 1968", "publisher: Weidenfeld and Nicolson"]) + ", 3); 0")
    app.wait("S.source.includes('@hobsbawm1968\\ntype')", 10, "the first source to come back after a redraw")
    check(app.js("S.source") == before, "both undos together should restore the text exactly")
    app.js("closePanel(); 0")
    app.settled()


def test_escape_during_source_save_adds_nothing(app):
    app.fresh()
    before = app.js("S.source")
    app.js("openSourceLookup(); 0")
    app.wait("!!document.querySelector('.src-box [data-name=title]')", 5, "the add source dialog")
    app.js("(() => { const i = document.querySelector('.src-box input[data-name=title]'); i.value = 'A Book Nobody Asked For'; i.dispatchEvent(new Event('input', { bubbles: true })); })()")
    api_hook(app, "if (route === '/api/reference') return new Promise((done) => setTimeout(() => done(window.__api(route, data)), 900));")
    app.js("document.querySelector('.src-foot .pill.solid').click(); 0")
    time.sleep(0.2)
    check(app.js("!!document.querySelector('.src-foot .pill.busy')"), "the save button should show it is working")
    app.js("SRC.root.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); 0")
    time.sleep(1.6)
    api_restore(app)
    check(app.js("S.source") == before, "pressing Escape while saving must not add the source")
    check(app.js("SRC.draft && SRC.draft.title") == "A Book Nobody Asked For", "the draft should be kept for next time")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_source_viewer_does_not_poll():
    text = (STUDIO / "sources.js").read_text(encoding="utf-8")
    start = text.index("function srcViewChip(")
    body = text[start : text.index("\nfunction ", start + 10)]
    check("setInterval" not in body, "the quote chip should follow the selection by events, not a timer")


def test_check_runs_once_and_reports_failure(app):
    app.fresh()
    app.js("window.__checks = 0; 0")
    api_hook(app, "if (route === '/api/check') window.__checks += 1;")
    app.js("checkOpen(); 0")
    app.wait("!!document.querySelector('#checkSheet .check-score')", 20, "the check verdict")
    time.sleep(2.5)
    check(app.js("window.__checks") == 1, f"opening Check should run one check, ran {app.js('window.__checks')}")
    label = app.js("document.querySelector('#checkSheet .check-score').textContent")
    check("hand in" not in label, f"the verdict should not use school wording: {label}")
    api_hook(app, "if (route === '/api/check') return Promise.reject(new Error('down'));")
    app.js("checkRefresh(); 0")
    app.wait("!!document.querySelector('#checkSheet .check-fail')", 10, "the could-not-check line")
    check(app.js("document.querySelector('#checkSheet .check-body').classList.contains('stale')"), "old results should be dimmed")
    check(app.js("document.querySelector('#checkSheet .check-score').textContent") == label, "a failed check must not change the verdict")
    api_restore(app)
    app.js("document.querySelector('#checkSheet .check-fail .pill').click(); 0")
    app.wait("!document.querySelector('#checkSheet .check-fail')", 20, "the retry to succeed")
    app.js("window.__unhandled = 0; window.addEventListener('unhandledrejection', () => { window.__unhandled += 1; }); 0")
    api_hook(app, "if (route === '/api/check_save') return Promise.reject(new Error('down'));")
    app.js("(() => { const i = document.querySelector('#checkSheet .check-own-input'); i.value = 'Read it aloud'; i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); })()")
    time.sleep(0.8)
    api_restore(app)
    check(app.js("window.__unhandled") == 0, "a failed save must not throw an unhandled rejection")
    check("could not be saved" in app.js("document.querySelector('#toast').textContent"), "a failed save should say so")
    app.js("checkClose(); 0")


def test_check_has_no_checklist_for_general_writers(app):
    app.fresh()
    app.js("localStorage.setItem('studio.who', 'work'); 0")
    app.js("checkOpen(); 0")
    app.wait("!!document.querySelector('#checkSheet .check-task')", 20, "the checklist picker")
    time.sleep(0.5)
    shown = app.js("({ pick: document.querySelector('#checkSheet .check-task').textContent.trim(), crit: document.querySelectorAll('#checkSheet .check-crit:not(.check-own)').length })")
    check(shown["pick"] == "None" and shown["crit"] == 0, f"general writers should start with no checklist: {shown}")
    app.js("checkClose(); localStorage.setItem('studio.who', 'ib'); checkOpen(); 0")
    app.wait("document.querySelectorAll('#checkSheet .check-crit:not(.check-own)').length > 0", 20, "the IB checklist")
    app.js("checkClose(); 0")


def test_history_names_once_and_chips_follow_the_theme(app):
    app.fresh()
    app.js("window.__names = 0; 0")
    api_hook(app, "if (route === '/api/version_name') window.__names += 1;")
    app.js("openHistory(); 0")
    app.wait("!!document.querySelector('#history .hv-row')", 20, "version history")
    app.js("histStartNaming(); 0")
    app.wait("!!document.querySelector('#history .hv-namer input')", 5, "the namer")
    app.js("histNameCurrent('Draft one'); histNameCurrent('Draft one'); 0")
    app.wait("!HIST.saving && !HIST.naming", 20, "the name to save")
    api_restore(app)
    check(app.js("window.__names") == 1, f"a double submit should name the version once, sent {app.js('window.__names')}")
    app.js("document.documentElement.dataset.theme = 'dark'; histStartNaming(); 0")
    app.wait("!!document.querySelector('#history .hv-chip')", 5, "the name suggestions")
    chip = app.js("getComputedStyle(document.querySelector('#history .hv-chip')).backgroundColor")
    check(chip != "rgb(241, 241, 236)", f"suggestion chips should follow the theme: {chip}")
    words = app.js("[...document.querySelectorAll('#history .hv-chip')].map((b) => b.textContent).join('|')")
    check("supervisor" not in words.lower(), f"suggestions should suit any writer: {words}")
    app.js("closeHistory(); document.documentElement.dataset.theme = localStorage.getItem('studio.theme') || 'periwinkle'; 0")


def test_font_picker_retries_and_takes_keys(app):
    app.fresh()
    app.js("fontData = null; window.__picked = ''; 0")
    api_hook(app, "if (route === '/api/fonts') return Promise.reject(new Error('down'));")
    app.js("openFontPop(document.querySelector('#fbar .fbtn'), 'Cambria', (f) => { window.__picked = f; }); 0")
    app.wait("!!document.querySelector('.fpop .fpop-empty') && document.querySelector('.fpop .fpop-empty').textContent.includes('could not')", 10, "the font error")
    app.js("closeFontPop(); 0")
    api_restore(app)
    time.sleep(0.4)
    app.js("openFontPop(document.querySelector('#fbar .fbtn'), 'Cambria', (f) => { window.__picked = f; }); 0")
    app.wait("document.querySelectorAll('.fpop .fpop-item').length > 3", 20, "the fonts after a retry")
    second = app.js("document.querySelectorAll('.fpop .fpop-item')[1].dataset.family")
    for _ in range(2):
        app.js("document.querySelector('.fpop-search').dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true })); 0")
        time.sleep(0.1)
    check(app.js("document.querySelectorAll('.fpop .fpop-item')[1].classList.contains('active')"), "arrow keys should move the highlight")
    app.js("document.querySelector('.fpop-search').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); 0")
    time.sleep(0.3)
    check(app.js("window.__picked") == second, f"Enter should pick the highlighted font {second}, got {app.js('window.__picked')}")


def test_controls_quick_dates_and_sheet_bar(app):
    app.fresh()
    shown = app.js(
        """(() => {
      const box = h('div', { style: 'position:fixed;left:40px;top:120px;width:220px;z-index:5000' });
      const past = h('input', { type: 'date', 'data-quick': 'past' });
      const due = h('input', { type: 'date' });
      box.append(past, due);
      document.body.append(box);
      fieldsUpgrade(box);
      const read = (input) => {
        input.previousElementSibling.click();
        const words = [...document.querySelectorAll('.nf-cal:not(.closing) .nf-cal-quick')].map((b) => b.textContent);
        fieldsCalClose(true);
        return words;
      };
      const out = { past: read(past), due: read(due) };
      box.remove();
      const bar = sheetBar('inline');
      const kids = [...bar.children];
      out.doubled = kids.some((kid, i) => kid.classList.contains('fmt-sep') && kids[i + 1] && kids[i + 1].classList.contains('fmt-sep'));
      out.bare = [...bar.querySelectorAll('button.fmt-btn')].filter((b) => !b.matches('.pill, .round')).length;
      return out;
    })()"""
    )
    check(shown["past"] == ["Today", "Yesterday"], f"past dates should offer Today and Yesterday: {shown}")
    check(shown["due"] == ["In a week", "In a month"], f"deadlines keep their quick picks: {shown}")
    check(not shown["doubled"] and shown["bare"] == 0, f"the table bar should use shared buttons and single separators: {shown}")


def test_row_editor_moves_rows(app):
    app.fresh()
    shown = app.js(
        """(async () => {
      const spec = rowSpec('timeline');
      const type = Object.keys(spec.types)[0];
      const items = ['1769', '1781', '1830'].map((when) => Object.assign(rowBlank(spec, type, null, []), { left: when, right: `Event ${when}` }));
      const host = h('div', { class: 'panel-body', style: 'position:fixed;left:40px;top:120px;width:320px;z-index:5000;background:#fff' });
      document.body.append(host);
      const editor = rowsEditor({ items, spec, model: { body: [], rows: [] }, onChange: () => {} });
      host.append(editor);
      await new Promise((done) => requestAnimationFrame(done));
      editor.querySelector('.rw-row[data-i="0"] .rw-cut').click();
      const ghost = !!editor.querySelector('.rw-ghost');
      const moving = [...editor.querySelectorAll('.rw-row:not(.rw-ghost)')].some((row) => row.getAnimations().length);
      await new Promise((done) => setTimeout(done, 450));
      const left = editor.querySelectorAll('.rw-ghost').length;
      const rows = editor.querySelectorAll('.rw-row[data-i]').length;
      const cut = editor.querySelector('.rw-cut');
      host.remove();
      return { ghost, moving, left, rows, shared: cut.matches('.round.small') };
    })()"""
    )
    check(shown["ghost"] and shown["moving"], f"removing a row should fade it out while the rest slide up: {shown}")
    check(shown["left"] == 0 and shown["rows"] == 2, f"nothing should be left behind: {shown}")
    check(shown["shared"], "row tools should use the shared round button")


def test_panels_use_shared_buttons_and_simple_settings_rows(app):
    app.fresh()
    open_sources(app)
    bad = app.js(f"{BESPOKE}('#panel', {json.dumps(OWN_PARTS)})")
    app.js("closePanel(); checkOpen(); 0")
    app.wait("!!document.querySelector('#checkSheet .check-score')", 20, "the check verdict")
    time.sleep(0.5)
    bad += app.js(f"{BESPOKE}('#checkSheet', {json.dumps(OWN_PARTS)})")
    app.js("checkClose(); openHistory(); 0")
    app.wait("!!document.querySelector('#history .hv-row')", 20, "version history")
    time.sleep(0.6)
    bad += app.js(f"{BESPOKE}('#history', {json.dumps(OWN_PARTS)})")
    app.js("closeHistory(); 0")
    for part in ["appearance", "writing", "essay", "page", "headings", "contents", "record", "file", "about"]:
        app.js(f"openSettings('{part}'); 0")
        time.sleep(0.6)
        bad += app.js(f"{BESPOKE}('#panel', {json.dumps(OWN_PARTS)})")
    rows = app.js("[...document.querySelectorAll('#panel .row')].map((r) => ({ label: r.querySelector('label').textContent, kids: r.children.length, stack: r.classList.contains('stack') }))")
    app.js("closeSettings(); 0")
    check(not bad, "buttons with their own look: " + "; ".join(sorted(set(bad))))
    check(all(row["kids"] == 2 for row in rows), f"settings rows should be a label and one control: {[r for r in rows if r['kids'] != 2]}")
    labels = {row["label"]: row for row in rows}
    check("Margins" in labels and labels["Title"]["stack"], f"Title should sit under its label and Margins should drop the unit: {sorted(labels)}")


def test_panel_controls_answer_hover_and_press(app):
    app.fresh()
    app.js("checkOpen(); 0")
    app.wait("!!document.querySelector('#checkSheet .check-own-input')", 20, "the check sheet")
    time.sleep(0.6)
    gaps = dict(app.js(GROUP_GAPS))
    app.js("(() => { const input = document.querySelector('#checkSheet .check-own-input'); input.value = 'Read it aloud'; input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); })()")
    time.sleep(0.6)
    still = app.js(f"{STILL_HOVERS}({json.dumps(OWN_SHEETS)})")
    tick = press_scale(app, "#checkSheet .check-own-row .check-box")
    app.js("(() => { const drop = document.querySelector('#checkSheet .check-own-drop'); if (drop) drop.click(); })()")
    app.js("checkClose(); 0")
    open_sources(app)
    still += app.js(f"{STILL_HOVERS}({json.dumps(OWN_SHEETS)})")
    app.js("closePanel(); openSettings('writing'); 0")
    time.sleep(0.8)
    still += app.js(f"{STILL_HOVERS}({json.dumps(OWN_SHEETS)})")
    segment = press_scale(app, "#panel .segments button:not(.on)")
    drop = press_scale(app, "#panel .drop")
    app.browser.key("Escape")
    app.js("closeSettings(); 0")
    check(not still, "hover states that snap instead of easing:\n        " + "\n        ".join(sorted(set(still))))
    check(abs(gaps.get("Your list", 0) - gaps.get("Checklist", gaps.get("Your list", 0))) <= 3, f"Your list should sit as close to its title as the checklist does: {gaps}")
    for name, pair in [("dropdown", drop), ("segment", segment)]:
        check(pair and pair[1] not in ("none", "1"), f"a {name} should give under the pointer when pressed: {pair}")
    check(tick and tick[1] not in ("none", "1"), f"a tick box should press in: {tick}")


def test_more_row_shows_its_options_at_once(app):
    app.fresh()
    open_block(app, "figure")
    shown = app.js("(() => { const head = document.querySelector('#panel .rows-more > .more-head'); if (!head) return null; if (head.getAttribute('aria-expanded') !== 'true') head.click(); return true; })()")
    check(shown, "the picture panel should have a More row")
    time.sleep(0.8)
    look = app.js("(() => { const holder = document.querySelector('#panel .rows-more'); const body = holder.querySelector(':scope > .more-body'); return { heads: holder.querySelectorAll('.more-head').length, rows: [...body.children].filter((row) => row.getClientRects().length).length }; })()")
    app.js("closePanel(); 0")
    check(look["heads"] == 1 and look["rows"] > 0, f"the More row should list its options, not hide them behind another More options fold: {look}")


FRAMES = """((selector) => {
  const node = document.querySelector(selector);
  const rest = node.getBoundingClientRect().width;
  window.__frames = [];
  window.__framing = true;
  const tick = () => {
    if (!window.__framing) return;
    const style = getComputedStyle(node);
    window.__frames.push([node.getBoundingClientRect().width / rest, style.transform, style.scale]);
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  return true;
})"""


def test_tick_box_presses_with_one_eased_scale(app):
    app.fresh()
    app.js("checkOpen(); 0")
    app.wait("!!document.querySelector('#checkSheet .check-own-input')", 20, "the check sheet")
    time.sleep(0.6)
    app.js("(() => { const input = document.querySelector('#checkSheet .check-own-input'); input.value = 'Read it aloud'; input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); })()")
    time.sleep(0.6)
    selector = "#checkSheet .check-own-row .check-box"
    app.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'center', behavior: 'instant' }}); 0")
    time.sleep(0.3)
    spot = app.js(f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")

    def mouse(kind, x, y):
        held = {"button": "left", "buttons": 1, "clickCount": 1} if kind != "mouseMoved" else {}
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **held})

    mouse("mouseMoved", spot[0], spot[1])
    time.sleep(0.3)
    app.js(f"{FRAMES}({json.dumps(selector)})")
    time.sleep(0.05)
    mouse("mousePressed", spot[0], spot[1])
    time.sleep(0.35)
    held = app.js(f"(() => {{ const style = getComputedStyle(document.querySelector({json.dumps(selector)})); return [style.transform, style.scale]; }})()")
    mouse("mouseMoved", 4, 4)
    mouse("mouseReleased", 4, 4)
    time.sleep(0.4)
    frames = app.js("window.__framing = false; window.__frames")
    app.js("checkClose(); 0")
    sizes = [round(frame[0], 3) for frame in frames]
    check(held[0] == "none" and held[1] == "0.88", f"a pressed tick box should use one scale of 0.88, not a transform on top: {held}")
    check(min(sizes) > 0.85, f"the pressed tick box should shrink once, to about 0.88, not twice: {min(sizes)}")
    jumps = [round(abs(b - a), 3) for a, b in zip(sizes, sizes[1:])]
    check(max(jumps) < 0.07, f"the tick box should ease in and out of the press, not snap: {sizes}")


POPS = """((selector) => {
  const node = document.querySelector(selector);
  const rest = node.getBoundingClientRect().width;
  window.__pops = [];
  window.__popping = true;
  const tick = () => {
    if (!window.__popping) return;
    window.__pops.push([node.getBoundingClientRect().width / rest, node.classList.contains('pop')]);
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  return true;
})"""


def test_tick_box_quick_click_pops_from_where_it_is(app):
    app.fresh()
    app.js("checkOpen(); 0")
    app.wait("!!document.querySelector('#checkSheet .check-own-input')", 20, "the check sheet")
    time.sleep(0.6)
    app.js("(() => { const input = document.querySelector('#checkSheet .check-own-input'); input.value = 'Ask a friend to read it'; input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); })()")
    time.sleep(0.6)
    selector = "#checkSheet .check-own-row .check-box"
    app.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'center', behavior: 'instant' }}); 0")
    time.sleep(0.3)
    spot = app.js(f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    time.sleep(0.3)
    steps = []
    for hold in (0.0, 0.03):
        app.js(f"{POPS}({json.dumps(selector)})")
        time.sleep(0.05)
        app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": spot[0], "y": spot[1], "button": "left", "buttons": 1, "clickCount": 1})
        time.sleep(hold)
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": spot[0], "y": spot[1], "button": "left", "buttons": 0, "clickCount": 1})
        time.sleep(0.6)
        frames = app.js("window.__popping = false; window.__pops")
        start = next((at for at, frame in enumerate(frames) if frame[1]), None)
        check(start, f"a quick click on a tick box should pop it: {frames[:12]}")
        steps.append(round(frames[start - 1][0] - frames[start][0], 3))
    app.js("checkClose(); 0")
    check(max(steps) < 0.02, f"a quick click should pop the tick box from where the press left it, not jump down first: {steps}")

def test_more_row_drops_its_fold(app):
    app.fresh()
    open_block(app, "figure")
    look = app.js("(() => { const holder = document.querySelector('#panel .rows-more'); if (!holder) return null; return { folds: holder.querySelectorAll('.more').length, panels: document.querySelectorAll('#panel .rows-main > .more:not(.rows-more), #panel .spill').length }; })()")
    app.js("closePanel(); 0")
    sheet = (STUDIO / "panels.css").read_text(encoding="utf-8")
    check(look and not look["folds"] and not look["panels"], f"the More row should not carry a second fold or tabs: {look}")
    check("!important" not in re.sub(r"/\*.*?\*/", "", sheet, flags=re.S).split(".spill-wrap .more > .more-body", 1)[-1].split("}", 1)[0], "the More tab should not need an !important override")


def test_auto_width_slider_shows_where_its_thumb_sits(app):
    app.fresh()
    open_block(app, "figure")
    app.js("(() => { const tab = [...document.querySelectorAll('#panel .spill .tk-mode')].find((b) => b.textContent.trim() === 'Layout'); if (tab) tab.click(); })()")
    time.sleep(0.6)
    seen = app.js(
        "(() => { const box = [...document.querySelectorAll('#panel .slider')].find((s) => s.querySelector('input[type=range]').max === '100'); if (!box) return null;"
        " const range = box.querySelector('input[type=range]'); const number = box.querySelector('input[type=number]'); const roll = box.querySelector('.nf-roll');"
        " return { range: range.value, number: number.value, roll: roll ? roll.textContent : null, auto: box.classList.contains('auto') }; })()"
    )
    app.js("closePanel(); 0")
    check(seen, "the picture Layout tab should have a width slider")
    near = lambda text: bool(re.fullmatch(r"\d+(\.\d+)?", text or "")) and abs(float(text) - float(seen["range"])) < 5
    check(near(seen["number"]) and (seen["roll"] is None or near(seen["roll"])), f"the width label should name the width the thumb shows: {seen}")
    check(not seen["auto"], f"a picture with a named width should not read as automatic: {seen}")
    sizes = app.js(
        "(() => { const at = (value) => layoutOf({ kind: 'figure', rows: value ? [{ key: 'width', value }] : [] }, 'figure');"
        " return ['small', 'Medium', 'large', 'full', '60', '55%', '8cm', ''].map((value) => { const info = at(value); return [value, info.width, info.set, info.auto]; }); })()"
    )
    want = {"small": (45, True, False), "Medium": (65, True, False), "large": (86, True, False), "full": (100, True, False), "60": (60, True, False), "55%": (55, True, False), "8cm": (86, False, "8 cm"), "": (86, False, True)}
    check(all(tuple(row[1:]) == want[row[0]] for row in sizes), f"widths should read the way the page draws them: {sizes}")
    kept = app.js(
        "(() => { const model = { kind: 'figure', name: 'figure', rows: [] }; const range = { kind: 'figure', from: 0, to: 0 };"
        " const old = window.commitPanel; window.commitPanel = () => {}; let box = null; try { box = layoutSection(model, 'figure', range); } finally { window.commitPanel = old; }"
        " document.body.append(box); const slider = box.querySelector('.slider'); const before = slider.classList.contains('auto');"
        " window.commitPanel = () => {}; try { const none = [...box.querySelectorAll('.layout-live button')].find((b) => (b.getAttribute('title') || '') === 'No text beside it'); none.click(); } finally { window.commitPanel = old; }"
        " const after = slider.classList.contains('auto'); box.remove(); return { before, after, rows: model.rows }; })()"
    )
    check(kept["before"] and kept["after"] and not kept["rows"], f"picking no wrap on a block with no width should keep the width automatic: {kept}")


def test_settings_and_cards_have_no_copy_and_answer_touch(app):
    app.fresh()
    look = app.js(
        "(() => { const head = document.createElement('div'); head.className = 'fcall-head'; const title = document.createElement('span'); title.className = 'fcall-title'; head.append(title); document.body.append(head);"
        " const names = getComputedStyle(title).transitionProperty; head.remove();"
        " const theme = [...document.styleSheets].filter((sheet) => (sheet.href || '').endsWith('depth.css')).flatMap((sheet) => [...sheet.cssRules]).find((rule) => rule.selectorText === '.theme:active');"
        " return { names, theme: theme ? theme.style.scale : null }; })()"
    )
    check("background-color" in look["names"], f"a callout title should ease its hover tint: {look}")
    check(look["theme"] == "0.98", f"theme cards should give under a press: {look}")
    quote = app.js("histFriendly('# Introduction\\nIn 1801 the painter set to work.\\n\\n## Is it real?\\nYes.').replace(/\\s+/g, ' ').trim()")
    check(quote.startswith("Introduction. In 1801") and "Is it real? Yes." in quote, f"a quote should keep a break after a heading: {quote}")
    titled = app.js(
        "(() => { const say = (text) => histFriendly(text).replace(/\\s+/g, ' ').trim();"
        " return { code: say('```\\n# add the totals\\nx = 1\\n```\\n# Method\\nWe counted.'), quoted: say('# Is it \\u201creal?\\u201d\\nYes.'), bracket: say('# Results (final)\\nDone.'), last: say('# Intro\\n'), more: say('# Intro\\nMore.'), open: say('# Intro') }; })()"
    )
    check("totals." not in titled["code"] and "Method. We counted." in titled["code"], f"a # line inside code should not read as a heading: {titled}")
    check("\u201d." not in titled["quoted"] and "Results (final). Done." in titled["bracket"], f"a heading that ends in a quote should not gain a stop after it: {titled}")
    check(titled["last"] == "Intro." and titled["more"].startswith("Intro.") and titled["open"] == "Intro", f"a finished heading should read the same whether or not text follows it: {titled}")
    probe = app.js(
        "(() => { const wrap = sectionPanel([{ id: 'one', label: 'One', icon: 'more', kids: [h('div', { text: 'a' })] }, { id: 'two', label: 'Two', icon: 'more', kids: [h('div', { text: 'b' })] }], { key: '' }); document.body.append(wrap); const pill = wrap.querySelector('.spill'); const tabs = [...pill.querySelectorAll('.tk-mode')]; const other = tabs.find((b) => !b.classList.contains('on'));"
        " const fake = []; const spy = (event) => { if (!event.isTrusted) fake.push(event.type); }; document.addEventListener('mouseout', spy, true);"
        " other.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, button: 0, pointerType: 'touch', isPrimary: true }));"
        " const touched = other.classList.contains('on');"
        " other.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, button: 0, pointerType: 'mouse', isPrimary: true }));"
        " const moused = other.classList.contains('on'); document.removeEventListener('mouseout', spy, true);"
        " wrap.remove(); return { touched, moused, fake }; })()"
    )
    check(not probe["touched"], f"a touch that starts on a section tab should wait for the tap before switching: {probe}")
    check(probe["moused"] and not probe["fake"], f"a mouse press should switch at once without faking a mouseout: {probe}")


RING = """(() => {
  openShape();
  const out = [];
  const start = performance.now();
  window.__ring = null;
  let painted = false;
  const tick = () => {
    const mark = document.querySelector('#shape .sh-strip-mark');
    const thumb = document.querySelector('#shape .sh-thumb.on');
    const frame = document.querySelector('#shape .sh-frame:not(.sh-ghost)');
    const options = document.querySelector('#shape .sh-options');
    const seen = (node) => (node ? +getComputedStyle(node).opacity : null);
    if (mark && thumb) out.push([Math.round(performance.now() - start), seen(mark), seen(thumb), seen(frame), seen(options)]);
    if (!painted && performance.now() - start > 160) {
      painted = true;
      shapePaint();
    }
    if (performance.now() - start < 1500) requestAnimationFrame(tick);
    else window.__ring = out;
  };
  requestAnimationFrame(tick);
  return true;
})()"""

SHAPE_BOX = """(() => {
  const box = (sel) => { const node = document.querySelector(sel); if (!node) return null; const r = node.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height)]; };
  return { frame: box('#shape .sh-frame:not(.sh-ghost)'), formats: box('#shape .sh-formats'), options: box('#shape .sh-options'), centre: box('#shape .sh-centre') };
})()"""


def test_shape_ring_follows_its_slide_and_small_windows_fit(app):
    app.fresh()
    app.js("localStorage.setItem('studio.shape.format', 'slides'); openShape(); 0")
    app.wait("!!SHAPE.deck && !SHAPE.waiting && !!document.querySelector('#shape .sh-thumb img')", 240, "the slides preview")
    time.sleep(0.8)
    app.js("closeShape(); 0")
    time.sleep(0.4)
    app.js(RING)
    app.wait("!!window.__ring", 10, "the ring samples")
    ring = app.js("window.__ring")
    time.sleep(0.4)
    cut = app.js("document.querySelector('#shape').getAnimations({ subtree: true }).filter((a) => a.playState === 'running').length")
    app.js("closeShape(); 0")
    sizes = {}
    clipped = {}
    named = {}
    try:
        for width, height in [(640, 480), (760, 500), (980, 640), (700, 900)]:
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
            time.sleep(0.5)
            app.js("openShape(); 0")
            time.sleep(1.4)
            sizes[(width, height)] = app.js(SHAPE_BOX)
            clipped[(width, height)] = app.js("[...document.querySelectorAll('#shape .sh-seg, #shape .sh-format')].filter((node) => node.scrollWidth > node.clientWidth + 1).map((node) => node.className)")
            named[(width, height)] = app.js("[...document.querySelectorAll('#shape .sh-format')].every((row) => row.querySelector('.sh-name').offsetWidth > 1 ? !row.title : !!row.title)")
            app.js("closeShape(); 0")
            time.sleep(0.3)
    finally:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.4)
    check(ring and len(ring) > 20, f"the strip should be on screen while Shape opens: {ring and len(ring)}")
    check(ring[0][2] < 0.5, f"reopening Shape with a cached deck should deal the slide strip in, not show it at once: {ring[:4]}")
    for column, name in ((2, "slide strip"), (3, "slide"), (4, "options column")):
        drops = [(a[0], a[column], b[column]) for a, b in zip(ring, ring[1:]) if a[column] is not None and b[column] is not None and b[column] < a[column] - 0.05]
        check(not drops, f"a repaint while Shape opens should carry the {name} on, not start its entrance again: {drops[:4]}")
    ahead = [frame for frame in ring if frame[1] - frame[2] > 0.2]
    check(not ahead, f"the selection ring should arrive with its slide, not before it: {ahead[:6]}")
    check(ring[-1][1] == 1 and ring[-1][2] == 1, f"the ring and its slide should both settle fully shown: {ring[-1]}")
    check(cut == 0, f"nothing should still be animating once Shape has settled: {cut}")
    for (width, height), box in sizes.items():
        check(box["frame"] and box["frame"][2] >= width * 0.38, f"at {width}x{height} the slide should get a fair share of the window: {box}")
        frame = box["frame"]
        for side in ("formats", "options"):
            other = box[side]
            if not other:
                continue
            apart = other[0] + other[2] <= frame[0] + 1 or frame[0] + frame[2] <= other[0] + 1 or other[1] + other[3] <= frame[1] + 1
            check(apart, f"at {width}x{height} the {side} column should not cover the slide: {box}")
    check(all(not row for row in clipped.values()), f"the side columns should fit their controls in small windows: {clipped}")
    check(all(named.values()), f"a format shown as an icon alone should name itself on hover: {named}")


def test_field_rules_stay_narrow():
    panels = re.sub(r"/\*.*?\*/", "", (STUDIO / "panels.css").read_text(encoding="utf-8"), flags=re.S)
    fields = re.sub(r"/\*.*?\*/", "", (STUDIO / "fields.css").read_text(encoding="utf-8"), flags=re.S)
    check(not re.search(r"(^|\n)\.num:(hover|focus)\s*\{", panels), "panels.css should not style .num hover or focus: every number box is drawn by fields.js")
    check(".field input:not(" not in fields, "the field input transition should name the inputs it is for, not every input in a field")
    check(".check-tick:active .check-box {" not in re.sub(r"/\*.*?\*/", "", (STUDIO / "check.css").read_text(encoding="utf-8"), flags=re.S), "check.css should leave the tick press to the one rule in fields.css")


CAPTION_NODE = "(() => { let at = null; FLOW.editor.state.doc.descendants((node, pos) => { if (node.type.name === 'figureBlock' && node.attrs.src.includes('| Tea |')) at = pos; }); return at; })()"

CAPTION_STATE = """(() => {
  const at = %s;
  const dom = at === null ? null : FLOW.editor.view.nodeDOM(at);
  const sec = document.querySelector('#panel .cap-sec');
  const box = sec && sec.querySelector('.cap-switch input[type=checkbox]');
  const field = sec && sec.querySelector('.cap-text');
  const view = dom && dom.querySelector(':scope > .fb-view');
  return {
    block: S.panel ? linesOf(S.panel.range).join('\\n') : '',
    on: !!box && box.checked,
    label: sec ? sec.querySelector('.cap-switch label').textContent.trim() : null,
    field: !!field && !field.hidden,
    focused: !!field && field.contains(document.activeElement),
    zone: !!dom && !!dom.querySelector(':scope > .fb-cap'),
    capped: !!dom && dom.classList.contains('capped'),
    sheet: !!dom && dom.classList.contains('sheeting'),
    tall: view ? view.offsetHeight : 0,
  };
})()""" % CAPTION_NODE


def caption_panel(app):
    for attempt in range(5):
        if attempt:
            app.settled(30)
        app.js(f"(() => {{ const at = {CAPTION_NODE}; FLOW.openNext = true; FLOW.editor.commands.setNodeSelection(at); }})()")
        try:
            app.wait("!!S.panel && S.panel.range.kind === 'table' && linesOf(S.panel.range).join('\\n').includes('| Tea |') && !!document.querySelector('#panel .cap-sec')", 10, "the new table's panel")
        except AssertionError:
            continue
        time.sleep(0.8)
        if app.js("!!S.panel && linesOf(S.panel.range).join('\\n').includes('| Tea |')"):
            return
    raise AssertionError("the new table's panel kept closing")


def caption_click(app):
    app.js("document.querySelector('#panel .cap-sec .cap-switch input[type=checkbox]').click()")
    time.sleep(0.5)
    return app.js(CAPTION_STATE)


def test_caption_switch_writes_and_removes_the_caption(app):
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.js("flowInsertBlocks([':::table', '---', '| Drink | Cups |', '|---|---|', '| Tea | 3 |', '| Coffee | 2 |', ':::'], 'table'); 0")
    app.wait("S.source.includes('| Tea | 3 |')", 10, "the new table")
    app.settled(60)
    caption_panel(app)
    bare = app.js(CAPTION_STATE)
    check(bare["label"] == "Caption", f"the switch is labelled Caption: {bare['label']}")
    check(not bare["on"] and not bare["field"] and not bare["zone"], f"a table without a caption shows the switch off, no field and no caption zone: {bare}")
    check(not re.search(r"^\s*(caption|id)\s*:", bare["block"], re.M), f"a new table has no caption and no automatic id: {bare['block']}")
    check(not bare["sheet"] or not bare["capped"], f"the grid editor keeps no caption strip for a table without a caption: {bare}")
    on = caption_click(app)
    check(re.search(r"^caption:$", on["block"], re.M), f"turning the caption on writes an empty caption line: {on['block']}")
    check(on["on"] and on["field"] and on["focused"] and on["zone"], f"turning it on shows and focuses the caption field and the inline zone: {on}")
    app.settled(60)
    time.sleep(0.6)
    app.caret_to_paragraph("This matters for the argument.")
    time.sleep(0.8)
    grown = app.js(CAPTION_STATE)
    app.js("(() => { window.__capRuns = []; const base = Element.prototype.animate; Element.prototype.animate = function (frames, options) { if (this.classList && this.classList.contains('fb-view')) window.__capRuns.push(JSON.stringify(frames)); return base.call(this, frames, options); }; return 0; })()")
    caption_panel(app)
    off = caption_click(app)
    check(not re.search(r"^\s*caption\s*:", off["block"], re.M), f"turning the caption off removes the caption line: {off['block']}")
    check(not off["on"] and not off["field"] and not off["zone"], f"with the caption off the field and the inline caption zone are gone: {off}")
    app.caret_to_paragraph("This matters for the argument.")
    app.settled(60)
    time.sleep(0.8)
    shut = app.js(CAPTION_STATE)
    check(grown["tall"] > shut["tall"] + 8, f"the table closes up where its caption was: {grown['tall']} -> {shut['tall']}")
    runs = app.js("window.__capRuns")
    check(any("height" in run for run in runs), f"the table eases to its new height: {runs}")
    check(not app.js(f"(() => {{ const dom = FLOW.editor.view.nodeDOM({CAPTION_NODE}); return !!dom.querySelector('.ph, :scope > .fb-cap'); }})()"), "no caption placeholder is left in Write")
    words = app.js("(() => { const off = (line) => captionOn(parseBlock('table', [':::table', line, '---', '| a |', '|---|', '| 1 |', ':::'])); return [off('caption: none'), off('caption: Off'), off('caption: no'), off('caption:'), off('caption: Hi')]; })()")
    check(words == [False, False, False, True, True], f"none, off and no read as no caption: {words}")
    check(app.errors() == "[]", f"the switch raises no errors: {app.errors()}")


TESTS = [
    test_caption_switch_writes_and_removes_the_caption,
    test_check_keeps_school_tasks_for_ib_writers,
    test_area_has_no_banned_styles_or_copy,
    test_source_viewer_does_not_poll,
    test_sources_read_as_bibliography_lines,
    test_source_delete_undo_survives_a_redraw,
    test_escape_during_source_save_adds_nothing,
    test_check_runs_once_and_reports_failure,
    test_check_has_no_checklist_for_general_writers,
    test_history_names_once_and_chips_follow_the_theme,
    test_font_picker_retries_and_takes_keys,
    test_controls_quick_dates_and_sheet_bar,
    test_row_editor_moves_rows,
    test_panels_use_shared_buttons_and_simple_settings_rows,
    test_panel_controls_answer_hover_and_press,
    test_more_row_shows_its_options_at_once,
    test_tick_box_presses_with_one_eased_scale,
    test_tick_box_quick_click_pops_from_where_it_is,
    test_more_row_drops_its_fold,
    test_auto_width_slider_shows_where_its_thumb_sits,
    test_settings_and_cards_have_no_copy_and_answer_touch,
    test_shape_ring_follows_its_slide_and_small_windows_fit,
    test_field_rules_stay_narrow,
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
                if test.__code__.co_argcount:
                    app = app or App()
                    test(app)
                else:
                    test()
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
