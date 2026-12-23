import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

POPS = ".menu, .fmenu, .cpop, .fpop:not(.iv-snap), .hv-menu, #palette, .xp-sheet, .tab-emos"
LEAVE = "close|delete|remove|export|print|back to|home|new document|quit|save a|restore|download|update|undo|redo|open file|browse|full screen|focus mode|read aloud|cut|install"
PAGE = (
    "title: Rivers\ncontents: no\ncover: no\n---\n# Opening\n\nThe first line of the page with [a site](https://example.com) in it.\n\n"
    "::: table\ncaption: River lengths\n| River | Length |\n|---|---|\n| Nile | 6650 |\n| Amazon | 6400 |\n:::\n\nA line in the middle.\n\n"
    "::: note\nWater finds the easiest way down.\n:::\n\n"
    "The last line of the page [@moss2020].\n\n"
    "::: sources\n@moss2020\ntype: book\nauthor: Ada Moss\ntitle: Small rivers\nyear: 2020\npublisher: Reed\n:::\n\n# References\n\n::: bibliography\n:::\n"
)
LIST = """((scope, leave) => {
  const bad = new RegExp(leave, 'i');
  document.querySelectorAll('[data-twice]').forEach((el) => el.removeAttribute('data-twice'));
  document.querySelectorAll('.more-head[aria-expanded=false]').forEach((el) => el.click());
  const out = [];
  document.querySelectorAll(scope).forEach((root) => root.querySelectorAll('button, [aria-haspopup]').forEach((el) => {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || el.disabled || el.dataset.twice || el.closest('[hidden], .leaving') || getComputedStyle(el).visibility === 'hidden') return;
    const name = (el.getAttribute('aria-label') || el.title || el.textContent || el.className).trim().replace(/\\s+/g, ' ').slice(0, 40);
    if (bad.test(name)) return;
    el.dataset.twice = String(out.length);
    out.push(name);
  }));
  return out;
})(%s, %s)"""
SPOT = """((n) => {
  const el = document.querySelector(`[data-twice="${n}"]`);
  if (!el) return null;
  const box = el.getBoundingClientRect();
  if (box.top < 0 || box.bottom > innerHeight || box.left < 0 || box.right > innerWidth) el.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  const r = el.getBoundingClientRect();
  const x = r.left + r.width / 2;
  const y = r.top + r.height / 2;
  const hit = document.elementFromPoint(x, y);
  return hit && (el.contains(hit) || hit.contains(el)) ? [x, y] : null;
})(%d)"""
OPEN = """(() => [...document.querySelectorAll(%s)].filter((el) => !el.hidden && !el.classList.contains('leaving') && el.getClientRects().length).length)()""" % json.dumps(POPS)
WHAT = """(() => [...document.querySelectorAll(%s)].filter((el) => !el.hidden).map((el) => `${el.id}.${el.className}`).concat(BORN.kinds).join(' '))()""" % json.dumps(POPS)
BORN = """(() => {
  if (window.BORN) BORN.watch.disconnect();
  window.BORN = { count: 0, kinds: [] };
  BORN.watch = new MutationObserver((list) => list.forEach((item) => item.addedNodes.forEach((el) => {
    if (el.matches && el.matches(%s) && !el.hidden) {
      BORN.count += 1;
      BORN.kinds.push(el.className);
    }
  })));
  BORN.watch.observe(document.body, { childList: true, subtree: true });
  return 1;
})()""" % json.dumps(POPS)


def mouse(app, kind, x, y, held=False):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "none" if kind == "mouseMoved" else "left", "buttons": 1 if held else 0, "clickCount": 0 if kind == "mouseMoved" else 1})


def press(app, at, hold=0.0):
    mouse(app, "mouseMoved", *at)
    mouse(app, "mousePressed", *at, held=True)
    if hold:
        time.sleep(hold)
    mouse(app, "mouseReleased", *at)


def twice(app, scope, start, hold=0.0, leave=LEAVE, least=1):
    start()
    listing = LIST % (json.dumps(scope), json.dumps(leave))
    names = app.js(listing)
    if not names and not least:
        return []
    check(names, f"no buttons found in {scope}")
    opened, bad, missed = [], [], []
    for n, name in enumerate(names):
        now = app.js(listing)
        if now != names:
            start()
            now = app.js(listing)
            if name not in now:
                missed.append(name)
                continue
        n = now.index(name) if name in now else n
        at = app.js(SPOT % n)
        if not at or app.js(OPEN):
            app.browser.key("Escape")
            time.sleep(0.25)
            now = app.js(listing)
            at = app.js(SPOT % now.index(name)) if name in now else None
            if not at or app.js(OPEN):
                missed.append(name)
                continue
        time.sleep(0.12)
        at = app.js(SPOT % n) or at
        press(app, at)
        time.sleep(0.4)
        if not app.js(OPEN):
            start()
            continue
        app.js(BORN)
        at = app.js(SPOT % n) or at
        press(app, at, hold)
        time.sleep(0.45)
        left, born = app.js(OPEN), app.js("BORN.count")
        opened.append(name)
        if left or born:
            bad.append(f"{name}: {left} still open, {born} built again {app.js(WHAT)}")
            app.browser.key("Escape")
            time.sleep(0.25)
    if os.environ.get("SAY"):
        print(f"     {scope}: {len(names)} buttons ({'; '.join(names)}), {len(opened)} open something: {', '.join(opened)}; not reached: {', '.join(missed)}", flush=True)
    if bad:
        return [f"{scope} / {item}" for item in bad]
    check(len(opened) >= least, f"{scope}: only {len(opened)} of {len(names)} buttons opened something")
    return []


def open_page(app):
    app.fresh()
    app.essay.write_text(PAGE, encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + "); 0")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('The last line of the page')", 30, "the river page")
    app.settled(90)
    time.sleep(0.4)


def middle(app, found, down=0.5):
    app.js(f"{found}.scrollIntoView({{ block: 'center' }}); 0")
    time.sleep(0.25)
    return app.js(f"(() => {{ const r = {found}.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height * {down}]; }})()")


def block(app, kind, cell):
    def start():
        inside = f"[...document.querySelectorAll('.fb[data-kind=\"{kind}\"] td[data-r]')].find((td) => td.textContent.trim() === {json.dumps(cell)})"
        if not app.js(f"!!({inside})"):
            press(app, middle(app, f"document.querySelector(\".fb[data-kind='{kind}']\")"))
            app.wait(f"!!({inside})", 10, f"the {kind} to open")
            time.sleep(0.6)
        press(app, middle(app, inside))
        time.sleep(0.4)

    return start


def chart(app):
    if not app.js("!!document.querySelector('.sheet.below td[data-r]')"):
        app.caret_to_paragraph("A line in the middle")
        app.js("flowInsertTemplate(TEMPLATES.find((item) => item.id === 'chart')); 0")
        app.wait("!!document.querySelector('.sheet.below td[data-r]')", 20, "the chart data")
        time.sleep(0.8)
    press(app, middle(app, "document.querySelectorAll('.sheet.below td[data-r]')[1]"))
    time.sleep(0.4)


def finish(app, bad):
    check(not bad, "pressing a button again must close what it opened:\n      " + "\n      ".join(bad))
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def words(app):
    app.js(
        "(() => { closePanel(); let at = null; FLOW.editor.state.doc.descendants((node, pos) => { if (at === null && node.isTextblock && node.textContent.startsWith('A line in')) at = [pos + 1, pos + node.nodeSize - 1]; });"
        " FLOW.editor.chain().focus().setTextSelection({ from: at[0], to: at[1] }).run(); return 1; })()"
    )
    time.sleep(0.7)


def test_table_and_chart_tools(app):
    open_page(app)
    bad = twice(app, ".sheet-bar", block(app, "table", "Nile"), least=4)
    bad += twice(app, "#panel", block(app, "table", "Nile"), least=0)
    bad += twice(app, ".sheet-bar", lambda: chart(app), least=2)
    bad += twice(app, "#panel", lambda: chart(app), least=0)
    finish(app, bad)


def test_writing_tools(app):
    open_page(app)
    bad = twice(app, "#fbar", lambda: words(app), least=5)
    bad += twice(app, "#fbar", lambda: words(app), hold=0.6, least=5)
    bad += twice(app, ".floatbar, #floatbar", lambda: words(app), least=0) if app.js("!!document.querySelector('.floatbar button, #floatbar button')") else []
    bad += twice(app, "#bar, #dock, #statusbar", lambda: words(app), least=0)
    finish(app, bad)


def test_side_panels(app):
    open_page(app)

    def sources():
        app.js("openSourcesPanel(); 0")
        time.sleep(0.7)

    def source():
        app.js("openSource('moss2020'); 0")
        time.sleep(0.7)

    def outline():
        app.js("if ($('#outline').hidden) toggleOutline(); 0")
        time.sleep(0.6)

    def settings(part):
        def start():
            app.js(f"openSettings({json.dumps(part)}); 0")
            time.sleep(0.7)

        return start

    bad = twice(app, "#panel", sources)
    bad += twice(app, "#panel", source)
    for part in ("page", "headings"):
        bad += twice(app, "#panel", settings(part))
    app.js("closeSettings(); 0")
    time.sleep(0.5)
    bad += twice(app, "#outline", outline, least=0)
    finish(app, bad)


def test_versions_files_and_home(app):
    open_page(app)
    words(app)
    for text in ("One. ", "Two. "):
        app.browser.key("End")
        app.browser.type(text)
        app.settled()
        app.js("typeof saveNow === 'function' ? saveNow() : 0; 0")
        time.sleep(1)

    def history():
        if not app.js("!!document.querySelector('#history:not(.leaving) .hv-row')"):
            app.js("openHistory(); 0")
            app.wait("!!document.querySelector('#history .hv-row')", 15, "the versions")
            time.sleep(0.6)

    def files():
        if not app.js("!!document.querySelector('.fv-back:not(.leaving)')"):
            app.js("openFiles(); 0")
            app.wait("!!document.querySelector('.fv-back button')", 15, "All documents")
            time.sleep(1)

    def home():
        if not app.js("document.documentElement.classList.contains('home')"):
            app.js("goHome(); 0")
            app.wait("document.documentElement.classList.contains('home')", 15, "Home")
            time.sleep(1.5)

    bad = twice(app, "#history", history, least=0)
    app.browser.key("Escape")
    time.sleep(0.6)
    bad += twice(app, ".fv-back", files, leave=LEAVE + "|open|upload|new folder|manicule|recent|desktop|documents|downloads|c:|forward|^up$|images|data|pdf|^all$|grid|^list$", least=1)
    app.browser.key("Escape")
    time.sleep(0.6)
    bad += twice(app, "#start", home, leave=LEAVE + "|essay|blank|sample|start|open|create", least=0)
    finish(app, bad)


TESTS = [
    test_table_and_chart_tools,
    test_writing_tools,
    test_side_panels,
    test_versions_files_and_home,
]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    app = App()
    only = sys.argv[1:]
    failed = 0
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
    print(f"{failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
