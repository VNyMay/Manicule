import contextlib
import io
import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, open_sources, press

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
    ]
)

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
    for part in ["essay", "page", "headings", "contents", "file"]:
        app.js(f"openSettings('{part}'); 0")
        time.sleep(0.6)
        bad += app.js(f"{BESPOKE}('#panel', {json.dumps(OWN_PARTS)})")
    rows = app.js("[...document.querySelectorAll('#panel .row')].map((r) => ({ label: r.querySelector('label').textContent, kids: r.children.length, stack: r.classList.contains('stack') }))")
    app.js("closeSettings(); 0")
    check(not bad, "buttons with their own look: " + "; ".join(sorted(set(bad))))
    check(all(row["kids"] == 2 for row in rows), f"settings rows should be a label and one control: {[r for r in rows if r['kids'] != 2]}")
    labels = {row["label"]: row for row in rows}
    check("Margins" in labels and labels["Title"]["stack"], f"Title should sit under its label and Margins should drop the unit: {sorted(labels)}")


TESTS = [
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
