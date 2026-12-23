import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402
from test_press_twice import LEAVE, LIST, SPOT, block, middle, mouse, open_page, press, words  # noqa: E402

LISTS = ".glide-hl, .menu-hl, .fp-place-glow"
SPOTS = """(() => {
  const out = [];
  document.querySelectorAll(%s).forEach((mark) => {
    const box = mark.parentElement;
    if (!box || !box.closest('.menu, .fmenu, .fpop, .hv-menu, .cpop, .fv-sheet') || box.closest('[hidden], .leaving') || !box.getClientRects().length) return;
    box.querySelectorAll('button, .frow, .fpop-item, [role^=menuitem], [role=option]').forEach((el) => {
      if (el.disabled || el.getAttribute('aria-disabled') === 'true' || el.querySelector('button')) return;
      const r = el.getBoundingClientRect();
      const x = r.left + r.width / 2;
      const y = r.top + r.height / 2;
      const hit = r.width && r.height && document.elementFromPoint(x, y);
      if (hit && el.contains(hit)) out.push([x, y, (el.getAttribute('aria-label') || el.title || el.textContent || el.className).trim().replace(/\\s+/g, ' ').slice(0, 30)]);
    });
  });
  return out;
})()""" % json.dumps(LISTS)
WRONG = """((x, y) => {
  const hit = document.elementFromPoint(x, y);
  const out = [];
  document.querySelectorAll('.glide-hl, .menu-hl').forEach((mark) => {
    const box = mark.parentElement;
    if (!box || !box.contains(hit) || Number(getComputedStyle(mark).opacity) < 0.5 || mark.hidden) return;
    const a = mark.getBoundingClientRect();
    if (!a.width || !a.height) return;
    for (let el = hit; el && el !== box; el = el.parentElement) {
      const b = el.getBoundingClientRect();
      if (Math.abs(a.left - b.left) < 3 && Math.abs(a.top - b.top) < 3 && Math.abs(a.width - b.width) < 5 && Math.abs(a.height - b.height) < 5) return;
    }
    const held = box.querySelector('.active, .on, .now');
    out.push(`the highlight is at ${[a.left, a.top, a.width, a.height].map(Math.round)}${held ? '' : ', nothing is chosen'}`);
  });
  return out;
})(%f, %f)"""


def sweep(app, name):
    spots = app.js(SPOTS)
    ways = [*spots, *spots[::-2]] if len(spots) < 40 else spots[:40]
    bad = []
    for x, y, label in ways:
        mouse(app, "mouseMoved", x, y)
        time.sleep(0.3)
        wrong = app.js(WRONG % (x, y))
        until = time.time() + 4
        while wrong and time.time() < until:
            time.sleep(0.4)
            wrong = app.js(WRONG % (x, y))
        if wrong:
            bad.append(f"{name} / {label} at {round(x)},{round(y)}: {wrong[0]}")
    if os.environ.get("SAY"):
        print(f"     {name}: {len(spots)} items, {len(bad)} wrong", flush=True)
    return bad, len(spots)


def right_click(app, at):
    mouse(app, "mouseMoved", *at)
    for kind in ("mousePressed", "mouseReleased"):
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": at[0], "y": at[1], "button": "right", "buttons": 2 if kind == "mousePressed" else 0, "clickCount": 1})
    time.sleep(0.5)


def shut(app):
    app.browser.key("Escape")
    time.sleep(0.3)


def finish(app, bad):
    check(not bad, "the highlight must sit on what the mouse is on:\n      " + "\n      ".join(bad[:20]))
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_right_click_menus(app):
    open_page(app)
    app.caret_to_paragraph("A line in the middle")
    app.browser.key("End")
    app.browser.type(" It was a miscuer of rivers today")
    time.sleep(3)
    spot = "((word) => { const walk = document.createTreeWalker(FLOW.editor.view.dom, 4); let node; while ((node = walk.nextNode())) { const i = node.data.indexOf(word); if (i < 0) continue; const range = document.createRange(); range.setStart(node, i); range.setEnd(node, i + word.length); const r = range.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; } })"
    right_click(app, app.js(f"{spot}('miscuer')"))
    rows = app.js("[...document.querySelectorAll('.ctx-menu .menu-list > *')].findIndex((el) => el.classList.contains('menu-strip'))")
    check(rows > 0, f"the icons should have rows above them in this menu: {rows}")
    bad, count = sweep(app, "a misspelled word")
    check(count > 8, f"the right-click menu should have many items: {count}")
    shut(app)
    for name, where in (("a table", ".fb[data-kind='table']"), ("a source", ".cite, [data-cite], .flow-cite"), ("a tab", "#outline .tab-row"), ("a heading", "#outline .ol")):
        if not app.js(f"!!document.querySelector({json.dumps(where)})"):
            continue
        right_click(app, middle(app, f"document.querySelector({json.dumps(where)})"))
        bad += sweep(app, name)[0]
        shut(app)
    finish(app, bad)


def opened(app, scope, start, least):
    start()
    listing = LIST % (json.dumps(scope), json.dumps(LEAVE))
    names = app.js(listing)
    bad, swept = [], 0
    for name in names:
        start()
        now = app.js(listing)
        at = app.js(SPOT % now.index(name)) if name in now else None
        if not at:
            continue
        press(app, at)
        time.sleep(0.5)
        wrong, count = sweep(app, f"{scope} / {name}")
        bad += wrong
        swept += bool(count)
        shut(app)
    check(swept >= least, f"{scope}: only {swept} menus were tried")
    return bad


def test_toolbar_menus(app):
    open_page(app)
    finish(app, opened(app, "#fbar", lambda: words(app), 4))


def test_table_menus(app):
    open_page(app)
    finish(app, opened(app, ".sheet-bar", block(app, "table", "Nile"), 2))


def test_all_documents(app):
    open_page(app)

    def files():
        if not app.js("!!document.querySelector('.fv-back:not(.leaving)')"):
            app.js("openFiles(); 0")
            app.wait("!!document.querySelector('.fv-back .fp-card')", 20, "All documents")
            time.sleep(1)

    files()
    bad = opened(app, ".fv-back .fp-tools", files, 1)
    files()
    right_click(app, middle(app, "document.querySelector('.fv-back .fp-card')"))
    wrong, count = sweep(app, "a file")
    check(count > 3, f"the menu of a file should open: {count}")
    finish(app, bad + wrong)


TESTS = [test_right_click_menus, test_toolbar_menus, test_table_menus, test_all_documents]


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
