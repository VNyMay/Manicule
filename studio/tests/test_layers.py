import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, files_open

STUDIO = Path(__file__).resolve().parent.parent

INSERT = "document.querySelector('#fbar .fpick.addmenu').dispatchEvent(new MouseEvent('mousedown', { bubbles: true })); document.querySelector('#fbar .fpick.addmenu').click()"
MORE = "document.querySelector('#fbar .fbtn.more').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }))"

WATCH = r"""((selector, act, span) => new Promise((done) => {
  const seen = [];
  const begin = performance.now();
  const alpha = (node) => {
    let value = 1;
    for (let at = node; at && at.nodeType === 1; at = at.parentElement) value *= parseFloat(getComputedStyle(at).opacity);
    return value;
  };
  const tick = () => {
    const node = document.querySelector(selector);
    if (node && node.getClientRects().length && !node.classList.contains('leaving')) {
      const box = node.getBoundingClientRect();
      if (box.width > 4 && box.height > 4) seen.push(Math.round(alpha(node) * 1000) / 1000);
    }
    if (performance.now() - begin < span) requestAnimationFrame(tick);
    else done(seen);
  };
  (0, eval)(act);
  requestAnimationFrame(tick);
}))"""

CROSS = r"""((act, leave, arrive, span) => new Promise((done) => {
  const both = [];
  const begin = performance.now();
  const alpha = (node) => {
    let value = 1;
    for (let at = node; at && at.nodeType === 1; at = at.parentElement) value *= parseFloat(getComputedStyle(at).opacity);
    return value;
  };
  const seen = (node) => {
    const rect = node.getBoundingClientRect();
    const scale = node.offsetWidth ? rect.width / node.offsetWidth : 1;
    const clip = getComputedStyle(node).clipPath.match(/^inset\(([^)]*)\)/);
    if (!clip) return rect;
    const parts = clip[1].split(/\s+/).filter((part) => /px$/.test(part)).map(parseFloat);
    const [top, right = top, bottom = top, left = right] = parts.length ? parts : [0];
    return { left: rect.left + left * scale, top: rect.top + top * scale, right: rect.right - right * scale, bottom: rect.bottom - bottom * scale };
  };
  const boxes = (selector, text) => {
    const out = [];
    document.querySelectorAll(selector).forEach((node) => {
      if (!node.getClientRects().length || node.hidden || getComputedStyle(node).visibility !== 'visible') return;
      if (text && !(node.childElementCount === 0 && node.textContent.trim())) return;
      let box = node.getBoundingClientRect();
      const frame = !text && node.closest('#scroll') ? seen(document.getElementById('scroll')) : null;
      if (frame) box = { left: Math.max(box.left, frame.left), right: Math.min(box.right, frame.right), top: Math.max(box.top, frame.top), bottom: Math.min(box.bottom, frame.bottom) };
      if (box.right - box.left < 4 || box.bottom - box.top < 4 || box.bottom < 0 || box.top > innerHeight) return;
      const value = alpha(node);
      if (value > 0.15) out.push([box, value, `${(node.className || node.tagName).toString().slice(0, 24)}: ${node.textContent.trim().slice(0, 20)}`]);
    });
    return out;
  };
  const meet = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
  const paper = document.querySelector('#homeHero:not([hidden]) .home-stack > .home-sheet');
  let spot = null;
  const inside = (b) => spot && b.left >= spot.left - 8 && b.right <= spot.right + 8 && b.top >= spot.top - 8 && b.bottom <= spot.bottom + 8;
  const tick = () => {
    if (paper && paper.isConnected) {
      const now = paper.getBoundingClientRect();
      spot = spot ? { left: Math.min(spot.left, now.left), top: Math.min(spot.top, now.top), right: Math.max(spot.right, now.right), bottom: Math.max(spot.bottom, now.bottom) } : now;
    }
    const outs = boxes(leave, true);
    const intos = boxes(arrive, false).filter(([b]) => !inside(b));
    for (const [a, x] of outs) {
      const hit = intos.find(([b]) => meet(a, b));
      if (hit) {
        both.push([Math.round(x * 100) / 100, Math.round(hit[1] * 100) / 100, outs.find(([b]) => b === a)[2]]);
        break;
      }
    }
    if (performance.now() - begin < span) requestAnimationFrame(tick);
    else done(both);
  };
  (0, eval)(act);
  requestAnimationFrame(tick);
}))"""


def slow(app, rate):
    app.browser.send("Animation.enable")
    app.browser.send("Animation.setPlaybackRate", {"playbackRate": rate})


def styles_counted(app, act):
    browser = app.browser
    browser.send("Tracing.start", {"categories": "devtools.timeline,disabled-by-default-devtools.timeline", "transferMode": "ReportEvents"})
    time.sleep(0.2)
    app.js(act)
    time.sleep(0.3)
    browser.counter += 1
    browser.socket.send(json.dumps({"id": browser.counter, "method": "Tracing.end", "params": {}, "sessionId": browser.target}))
    total = 0
    end = time.time() + 30
    while time.time() < end:
        message = json.loads(browser.socket.recv(timeout=30))
        if message.get("method") == "Tracing.dataCollected":
            for event in message["params"]["value"]:
                if event.get("name") == "UpdateLayoutTree" and event.get("ph") == "X":
                    total += (event.get("args") or {}).get("elementCount") or 0
        elif message.get("method") == "Tracing.tracingComplete":
            break
    return total


def has_anchored_on_root():
    found = []
    for sheet in sorted(STUDIO.glob("*.css")):
        text = re.sub(r"/\*[\s\S]*?\*/", "", sheet.read_text(encoding="utf-8"))
        for selector in re.findall(r"([^{}]+)\{", text):
            for part in re.split(r",(?![^(]*\))", selector):
                first = re.split(r"\s+|\s*[>+~]\s*", part.strip())[0]
                if ":has(" in first and re.match(r"^(html|:root|body)\b", first):
                    found.append(f"{sheet.name}: {part.strip()[:90]}")
    return found


def test_no_has_rule_hangs_on_the_page_root(app):
    found = has_anchored_on_root()
    check(not found, f"a :has() on html, :root or body restyles the whole page on every change; mirror the state as a class instead (see hasMirror in feel.js): {found}")


def test_typing_and_searching_restyle_only_what_changed(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(1)
    typing = styles_counted(app, "(() => { for (const ch of 'abc') { FLOW.editor.commands.insertContent(ch); document.body.offsetHeight; } for (let i = 0; i < 3; i++) { const at = FLOW.editor.state.selection.from; FLOW.editor.commands.deleteRange({ from: at - 1, to: at }); document.body.offsetHeight; } return 1; })()")
    total = app.js("document.getElementsByTagName('*').length")
    check(typing < total * 0.4, f"six keystrokes restyled {typing} elements on a page of {total}; something is invalidating the whole page")
    app.settled(60)
    time.sleep(0.5)
    app.js("cmdOpen(); 1")
    time.sleep(0.8)
    search = styles_counted(app, "(() => { const i = document.querySelector('.cmd-input'); for (const v of ['t', 'ta', 'tab', '']) { i.value = v; i.dispatchEvent(new Event('input', { bubbles: true })); document.body.offsetHeight; } return 1; })()")
    app.js("cmdClose(); 1")
    check(search < total * 0.5, f"four keystrokes in Search actions restyled {search} elements on a page of {total}")


def test_search_keeps_up_with_typing(app):
    app.fresh()
    app.js("cmdOpen(); 1")
    time.sleep(0.8)
    costs = app.js("""(async () => { const i = document.querySelector('.cmd-input'); const out = []; for (const w of ['export', 'theme']) { let v = ''; for (const ch of w) { v += ch; const t = performance.now(); i.value = v; i.dispatchEvent(new Event('input', { bubbles: true })); document.body.offsetHeight; out.push(performance.now() - t); await new Promise((r) => requestAnimationFrame(r)); } } return out; })()""")
    app.js("cmdClose(); 1")
    costs.sort()
    check(costs[len(costs) // 2] < 16, f"Search actions should filter within a frame per key: {[round(c, 1) for c in costs]}")


def test_surfaces_open_opaque(app):
    app.fresh()
    time.sleep(1)
    for name, act, selector in (("Insert", INSERT, "#palette"), ("More menu", MORE, ".fmenu, .menu")):
        slow(app, 0.25)
        try:
            seen = app.js(f"{WATCH}({json.dumps(selector)}, {json.dumps(act)}, 900)")
        finally:
            slow(app, 1)
        check(seen, f"{name} never showed")
        faint = [value for value in seen if value < 0.98]
        check(not faint, f"{name} should open as an opaque surface revealed by clip or scale, never see-through over the page: {faint[:8]}")
        app.browser.key("Escape")
        time.sleep(0.3)
        app.browser.key("Escape")
        time.sleep(0.6)


def test_home_and_write_never_show_through_each_other(app):
    app.fresh()
    time.sleep(1)
    slow(app, 0.25)
    try:
        ghost = app.js(f"{WATCH}('.feel-page', 'goHome()', 2400)")
    finally:
        slow(app, 1)
    check(not [value for value in ghost if value < 0.98], f"the page flying home should stay opaque, never fade over Home: {ghost[:10]}")
    app.wait("document.documentElement.classList.contains('home') && !document.querySelector('.feel-page')", 10, "Home")
    time.sleep(2.5)
    slow(app, 0.25)
    try:
        both = app.js(f"{CROSS}('homeContinue()', '#start *:not(.home-desk *)', '#scroll .flow-page-sheet, #scroll .ProseMirror', 4000)")
    finally:
        slow(app, 1)
    app.wait("!document.documentElement.classList.contains('home') && typeof FLOW !== 'undefined' && FLOW.on", 20, "Write")
    check(not both, f"Home text should be gone before the growing page reaches it, never readable through or beside it: {both[:10]}")


def test_files_reopen_is_never_slower(app):
    app.fresh()
    time.sleep(1)
    costs = []
    for _ in range(3):
        cost = app.js("""(() => { const t = performance.now(); openFiles(); document.body.offsetHeight; return performance.now() - t; })()""")
        time.sleep(1.2)
        app.js("filesClose(); 1")
        time.sleep(1)
        costs.append(cost)
    check(costs[-1] <= max(costs[0] * 1.5, costs[0] + 20), f"opening Files should not get slower each time: {[round(c) for c in costs]}")
    check(min(costs) < 120, f"opening Files should take one short task: {[round(c) for c in costs]}")


TESTS = [
    test_no_has_rule_hangs_on_the_page_root,
    test_typing_and_searching_restyle_only_what_changed,
    test_search_keeps_up_with_typing,
    test_surfaces_open_opaque,
    test_home_and_write_never_show_through_each_other,
    test_files_reopen_is_never_slower,
]


def main():
    words = sys.argv[1:]
    if words == ["static"]:
        found = has_anchored_on_root()
        print("pass" if not found else f"FAIL {found}")
        sys.exit(1 if found else 0)
    app = App()
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            name = test.__name__[5:]
            if words and not any(word in name for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {name}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {name}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
