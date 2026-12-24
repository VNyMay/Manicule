import itertools
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, home_open
from hands import CTRL, click, key, window

BLIND = """(() => {
  const pick = 'a[href], button, input, select, textarea, [tabindex], [contenteditable=true]';
  const out = [];
  for (const el of document.querySelectorAll(pick)) {
    if (el.disabled || el.tabIndex < 0 || el.closest('[inert], [hidden]')) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || getComputedStyle(el).visibility === 'hidden') continue;
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    if (x < 0 || y < 0 || x >= innerWidth || y >= innerHeight) continue;
    const hit = document.elementFromPoint(x, y);
    if (!hit || !(hit === el || el.contains(hit) || hit.contains(el))) out.push(`${el.id || el.className || el.tagName} "${(el.getAttribute('aria-label') || el.title || el.textContent || '').trim().slice(0, 24)}"`);
  }
  return out;
})()"""

SIDES = """[...document.querySelectorAll('#outline, #panel')].filter((n) => !n.hidden && !n.classList.contains('leaving') && n.getBoundingClientRect().width > 0).map((n) => { const r = n.getBoundingClientRect(); return [n.id, r.left, r.right, r.top, r.bottom]; })"""

OPENERS = {
    "outline": "toggleOutline()",
    "app settings": "openColours()",
    "design": "openDesign()",
    "sources": "openSourcesPanel()",
}

SHUT = "(() => { if (S.settingsOpen) closeSettings(); closePanel(); if (!document.getElementById('outline').hidden) toggleOutline(); return 0; })()"

LONG_LABELS = """[...document.querySelectorAll('#panel :is(.rowsview .line, .set-row) > label')].filter((l) => l.getClientRects().length && l.textContent.trim()).filter((l) => { const style = getComputedStyle(l); const line = parseFloat(style.lineHeight) || parseFloat(style.fontSize) * 1.3; return l.scrollWidth > l.clientWidth + 1 || l.getBoundingClientRect().height > line * 1.6; }).map((l) => l.textContent.trim())"""


def big(app):
    window(app, 1707, 1000)


def shut(app):
    app.js(SHUT)
    time.sleep(0.6)


def test_hidden_surfaces_never_take_focus(app):
    app.fresh()
    big(app)
    check(app.js(BLIND) == [], f"Write has focusable controls you cannot see or press: {app.js(BLIND)}")
    app.js("modeSet('think'); 0")
    time.sleep(1.5)
    check(app.js(BLIND) == [], f"Think has focusable controls you cannot see or press: {app.js(BLIND)}")
    app.js("modeSet('write'); 0")
    home_open(app)
    check(app.js(BLIND) == [], f"Home has focusable controls you cannot see or press: {app.js(BLIND)}")
    check(app.js("['#scroll', '#dock', '#statusbar'].every((sel) => document.querySelector(sel).inert)"), "the editor should be inert under Home")


def test_escape_closes_the_top_side_panel_from_the_editor(app):
    app.fresh()
    big(app)
    for name in ("outline", "app settings", "design", "sources"):
        shut(app)
        app.js(f"{OPENERS[name]}; 0")
        time.sleep(0.9)
        check(app.js(SIDES), f"{name} should open")
        app.js("FLOW.editor.commands.focus(); 0")
        time.sleep(0.3)
        app.browser.key("Escape")
        time.sleep(0.9)
        check(app.js(SIDES) == [], f"Escape in the editor should close {name}: {app.js(SIDES)}")


def test_side_panels_never_stack_on_one_side(app):
    app.fresh()
    big(app)
    for first, second in itertools.permutations(OPENERS, 2):
        shut(app)
        app.js(f"{OPENERS[first]}; 0")
        time.sleep(0.8)
        app.js(f"{OPENERS[second]}; 0")
        time.sleep(0.9)
        shown = app.js(SIDES)
        clash = [(a[0], b[0]) for a, b in itertools.combinations(shown, 2) if min(a[2], b[2]) - max(a[1], b[1]) > 24 and min(a[4], b[4]) - max(a[3], b[3]) > 24]
        check(not clash, f"{first} then {second} left two panels on top of each other: {clash}")


def test_ctrl_n_starts_a_document_from_anywhere(app):
    app.fresh()
    big(app)
    made = []
    home_open(app)
    check(app.js("getComputedStyle(document.getElementById('newDocBtn')).display !== 'none'"), "Home should show a New button in its header")
    for where in ("home", "write", "think"):
        if where == "think":
            app.js("modeSet('think'); 0")
            time.sleep(1.2)
        before = app.js("S.name || ''")
        key(app, "n", CTRL)
        if where != "home":
            time.sleep(0.5)
            check(app.js("S.name") == before, f"one Ctrl+N from {where} should not leave the open document")
            key(app, "n", CTRL)
        app.wait(f"(S.name || '') !== {json.dumps(before)} && /Untitled/.test(S.name) && !document.documentElement.classList.contains('home')", 15, f"Ctrl+N from {where}")
        made.append(app.js("S.name"))
        time.sleep(1.2)
    check(len(set(made)) == 3, f"each Ctrl+N should make its own document: {made}")
    check(app.js("getComputedStyle(document.getElementById('newDocBtn')).display") == "none", "the New button belongs to Home only")
    home_open(app)
    before = app.js("S.startState.recent.length")
    click(app, "document.getElementById('newDocBtn')")
    app.wait("/Untitled/.test(S.name) && !document.documentElement.classList.contains('home')", 15, "the Home New button")


def test_ctrl_n_by_accident_keeps_you_in_your_document(app):
    app.fresh()
    big(app)
    files = lambda: sorted(item.name for item in app.essays.glob("*.txt"))
    before, name = files(), app.js("S.name")
    app.js("FLOW.editor.commands.focus('end'); 0")
    key(app, "n", CTRL)
    time.sleep(0.4)
    said = app.js("(() => { const n = document.getElementById('toast'); return n.hidden ? '' : n.textContent; })()")
    check(said == "Press Ctrl+N again for a new document", f"the first Ctrl+N should say how to go on: {said!r}")
    check(app.js("Boolean(document.activeElement.closest('.ProseMirror'))"), "the caret should stay in the page")
    app.browser.type("still here")
    time.sleep(0.6)
    check(app.js("FLOW.editor.getText().includes('still here')"), "typing should go on after the message")
    app.wait("document.getElementById('toast').hidden", 8, "the message to leave by itself")
    key(app, "n", CTRL)
    time.sleep(1.2)
    check(app.js("S.name") == name and files() == before, f"presses far apart should make nothing: {files()}")
    key(app, "n", CTRL)
    app.wait("/Untitled/.test(S.name)", 15, "the second press in a row to make the document")
    time.sleep(0.8)
    check(len(files()) == len(before) + 1, f"two presses should make one document: {files()}")
    check(app.js("document.getElementById('toast').hidden || document.getElementById('toast').classList.contains('leaving')"), "the message should go once the document is there")


def test_dates_say_what_they_mean_in_one_style(app):
    app.fresh()
    now = app.js("Date.now() / 1000")
    said = app.js(f"[homeAgo({now} - 5), homeAgo({now} - 300), fpDate({now} - 300), homeWhenCap({now} - 300)]")
    check(said == ["just now", "5 min ago", "5 min ago", "5 min ago"], f"recent times should read the same everywhere: {said}")
    old = app.js("(() => { const d = new Date(); d.setFullYear(d.getFullYear() - 2); return homeAgo(d.getTime() / 1000); })()")
    check(any(char.isdigit() for char in old[-4:]), f"a date from another year should name the year: {old}")
    second = app.essays / "Dates bench.txt"
    second.write_text("title: Dates bench\n---\n# One\n\nSome words here.\n", encoding="utf-8")
    app.js("api('/api/open', { path: " + json.dumps(str(second)) + " }).then(() => 0)")
    home_open(app)
    app.wait("document.querySelectorAll('#recent > :not(.home-new) .sheet-where').length > 0", 10, "the recent cards")
    lines = app.js("[...document.querySelectorAll('#recent > :not(.home-new) .sheet-where')].map((n) => n.textContent)")
    check(lines and all(("Opened " in line or "Edited " in line) for line in lines), f"every recent card should say what its date means: {lines}")
    check(all(len(line.split(" · ")) <= 3 for line in lines), f"recent card lines should stay short: {lines}")


def test_settings_show_everyday_editing_options(app):
    app.fresh()
    big(app)
    app.js("openSettings('editing'); 0")
    time.sleep(1)
    rows = app.js("[...document.querySelectorAll('#panel .set-page:not([hidden]) .set-row > label')].map((l) => l.textContent)")
    check(rows[:2] == ["Spelling", "Turn -> into arrows"] and "Focus mode" in rows, f"Settings should gather the editing options: {rows}")
    was = app.js("flowSmartOn()")
    app.js("document.querySelector('#panel .set-smart input').click(); 0")
    time.sleep(0.3)
    check(app.js("flowSmartOn()") != was, "the arrows switch should change the setting")
    app.js("document.querySelector('#panel .set-smart input').click(); 0")
    time.sleep(0.3)
    check(app.js("flowSmartOn()") == was, "the switch should turn it back")
    shut(app)


def test_panel_labels_fit_on_one_line(app):
    app.fresh()
    big(app)
    long = []
    app.js("openSourcesPanel(); 0")
    time.sleep(1.2)
    long += app.js(LONG_LABELS)
    shut(app)
    for part in ("appearance", "editing", "mani", "record", "file", "page", "cover", "headings", "contents"):
        app.js(f"openSettings('{part}'); 0")
        time.sleep(0.8)
        long += [f"{part}: {label}" for label in app.js(LONG_LABELS)]
        shut(app)
    check(not long, f"panel labels that wrap or get cut: {long}")


def test_check_counts_unticked_items_in_its_headline(app):
    app.fresh()
    big(app)
    app.js("checkOpen(); 0")
    app.wait("!!CHECK.data && !!document.querySelector('.check-score')", 90, "the check")
    tasks = app.js("(CHECK.data.tasks || []).map((t) => t.id)")
    check(tasks, "the check should offer checklists")
    app.js(f"checkSave({{ task: {json.dumps(tasks[0])} }}).then(() => checkRefresh()); 0")
    app.wait(f"CHECK.data.task === {json.dumps(tasks[0])} && !!document.querySelector('.check-crit .check-tick input')", 30, "the checklist")
    time.sleep(0.6)
    score = app.js("document.querySelector('.check-score').textContent")
    findings = app.js("(CHECK.data.findings || []).filter((f) => f.level === 'error' || f.level === 'warn').length")
    if not findings:
        check("to tick" in score and "Nothing to fix" not in score, f"an unticked checklist should show in the headline: {score}")
    before = app.js("checkTicks(CHECK.data).done")
    app.js("document.querySelector('.check-crit .check-tick input:not(:checked)').click(); 0")
    time.sleep(0.6)
    check(app.js("checkTicks(CHECK.data).done") == before + 1, "a tick should be kept at once")
    if not findings:
        left = int(app.js("document.querySelector('.check-score-num').textContent"))
        check(left == app.js("(() => { const t = checkTicks(CHECK.data); return t.all - t.done; })()"), f"ticking should count the headline down at once: {left}")
    app.js("document.querySelector('.check-crit .check-tick input:checked').click(); checkSave({ task: 'none' }); checkClose(); 0")
    time.sleep(0.5)


def test_page_errors_reach_the_log(app):
    app.fresh()
    app.js("reportNote('probe failure ' + 4242, location.origin + '/probe.js:1'); 0")
    app.wait("api('/api/report').then((d) => d.log.some((l) => l.includes('probe failure 4242'))).catch(() => false)", 10, "the error in studio.log")


TESTS = [
    test_hidden_surfaces_never_take_focus,
    test_escape_closes_the_top_side_panel_from_the_editor,
    test_side_panels_never_stack_on_one_side,
    test_ctrl_n_starts_a_document_from_anywhere,
    test_ctrl_n_by_accident_keeps_you_in_your_document,
    test_dates_say_what_they_mean_in_one_style,
    test_settings_show_everyday_editing_options,
    test_panel_labels_fit_on_one_line,
    test_check_counts_unticked_items_in_its_headline,
    test_page_errors_reach_the_log,
]


def main():
    words = sys.argv[1:]
    app = App()
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            if words and not any(word in test.__name__ for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
