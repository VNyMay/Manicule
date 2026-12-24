import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

LOOK = """(() => [...document.querySelectorAll('#panel *')].filter((el) => el.getClientRects().length).map((el) => {
  const s = getComputedStyle(el);
  return [el.tagName.toLowerCase() + '.' + [...el.classList].join('.'), s.color, s.backgroundColor, s.boxShadow, s.borderRadius, s.borderTopWidth, s.fontFamily, s.fontSize, s.fontWeight, Math.round(el.getBoundingClientRect().height)];
}))()"""

CALM_RULES = """((on) => {
  const link = document.querySelector('link[href^="calm.css"]');
  const root = document.documentElement;
  if (on) {
    link.disabled = false;
    (root.calmKept || []).forEach((name) => root.style.removeProperty(name));
    return true;
  }
  const names = new Set();
  [...link.sheet.cssRules].forEach((rule) => rule.style && [...rule.style].forEach((name) => name.startsWith('--calm-') && names.add(name)));
  const now = getComputedStyle(root);
  names.forEach((name) => root.style.setProperty(name, now.getPropertyValue(name)));
  root.calmKept = [...names];
  link.disabled = true;
  return names.size;
})"""

RATIO = """((a, b) => {
  const paint = document.createElement('canvas').getContext('2d');
  const lum = (colour) => {
    paint.fillStyle = '#000';
    paint.fillStyle = colour;
    const hex = paint.fillStyle;
    const parts = hex.startsWith('#') ? [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16)) : hex.startsWith('color(') ? hex.match(/[\\d.]+/g).slice(0, 3).map((v) => Number(v) * 255) : hex.match(/[\\d.]+/g).slice(0, 3).map(Number);
    const [r, g, b] = parts.map((v) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const [hi, lo] = [lum(a), lum(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
})"""

ROW = """((label) => {
  const menu = FLOW.pop;
  const hl = menu.querySelector(':scope > .menu-hl');
  const row = [...menu.querySelectorAll('.frow')].find((x) => x.textContent.trim().startsWith(label));
  const text = row.querySelector('.frow-main') || row;
  const svg = row.querySelector('svg');
  const r = row.getBoundingClientRect();
  return { x: r.left + Math.min(60, r.width / 2), y: r.top + r.height / 2, on: hl.classList.contains('on'), hl: getComputedStyle(hl).backgroundColor, menu: getComputedStyle(menu).backgroundColor, label: getComputedStyle(text).color, icon: svg ? getComputedStyle(svg).color : null };
})"""


DESK_TEXT = """((roots) => {
  const paint = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgba = (colour) => {
    paint.clearRect(0, 0, 1, 1);
    paint.fillStyle = 'rgba(0, 0, 0, 0)';
    paint.fillStyle = colour;
    paint.fillRect(0, 0, 1, 1);
    const d = paint.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const over = (top, base) => base.map((v, i) => top[i] * top[3] + v * (1 - top[3]));
  const lum = (rgb) => {
    const [r, g, b] = rgb.map((v) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const behind = (el) => {
    const chain = [];
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      chain.push(rgba(getComputedStyle(n).backgroundColor));
      const thumb = n.classList.contains('on') && n.parentElement && n.parentElement.querySelector(':scope > [class*="thumb"]');
      if (thumb) chain.push(rgba(getComputedStyle(thumb).backgroundColor));
    }
    return chain.reverse().reduce((base, top) => over(top, base), [255, 255, 255]);
  };
  const shown = (el) => {
    let alpha = 1;
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) alpha *= Number(getComputedStyle(n).opacity);
    return alpha;
  };
  const out = [];
  let seen = 0;
  document.querySelectorAll(roots).forEach((root) => root.querySelectorAll('*').forEach((el) => {
    if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) return;
    if (!el.getClientRects().length || el.closest('[aria-hidden=true], :disabled, .home-desk, .home-sheet')) return;
    const style = getComputedStyle(el);
    const alpha = shown(el);
    if (style.visibility !== 'visible' || alpha < 0.05) return;
    seen += 1;
    const back = behind(el);
    const ink = rgba(style.color);
    const size = parseFloat(style.fontSize);
    const need = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700) ? 3 : 4.5;
    const got = ratio(over([ink[0], ink[1], ink[2], ink[3] * alpha], back), back);
    if (got < need) out.push(`${el.textContent.trim().slice(0, 30)} ${Math.round(got * 100) / 100}`);
  }));
  return { seen, out };
})"""

def ratio(app, a, b):
    return app.js(f"{RATIO}({json.dumps(a)}, {json.dumps(b)})")


def test_text_on_the_desk_stays_readable(app):
    app.fresh()
    was = app.js("UI.theme")
    themes = app.js("THEMES.map((t) => t.id)")
    bad = {}
    try:
        for view, roots in (("write", "#bar, #statusPill, #dock"), ("home", "#bar, #start")):
            if view == "home":
                app.js("goHome(); 0")
                app.wait("document.documentElement.classList.contains('home')", 20, "Home")
                time.sleep(2)
            for theme in themes:
                app.js(f"UI.theme = {json.dumps(theme)}; applyAppearance(); 0")
                time.sleep(1.2)
                found = app.js(f"{DESK_TEXT}({json.dumps(roots)})")
                check(found["seen"] > 5, f"{view} in {theme} should show labels on the desk: {found}")
                if found["out"]:
                    bad[f"{view} {theme}"] = found["out"][:4]
    finally:
        app.js(f"UI.theme = {json.dumps(was)}; applyAppearance(); 0")
    check(not bad, f"text on the desk, the header and the floating bars should meet WCAG AA: {bad}")


def test_block_panels_keep_their_own_look(app):
    app.fresh()
    for _ in range(2):
        app.js("document.querySelector('.fb[data-kind=chart]').scrollIntoView({ block: 'center' })")
        time.sleep(1)
    spot = app.js("(() => { const r = document.querySelector('.fb[data-kind=chart]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(spot[0], spot[1])
    app.wait("!!S.panel && !!document.querySelector('#panel .panel-body') && !document.querySelector('#panel .set-wrap')", 10, "the chart panel")
    time.sleep(1.5)
    calm = app.js(LOOK)
    try:
        check(app.js(f"{CALM_RULES}(false)") > 10, "the calm tokens should be readable")
        time.sleep(1.2)
        plain = app.js(LOOK)
    finally:
        app.js(f"{CALM_RULES}(true)")
    check(len(calm) == len(plain) and len(calm) > 20, f"the chart panel should show the same parts either way: {len(calm)} and {len(plain)}")
    changed = [f"{a[0]}: {a[1:]} instead of {b[1:]}" for a, b in zip(calm, plain) if a != b]
    check(not changed, f"menu and sheet styles must not reach block panels: {changed[:4]}")


def test_high_contrast_highlights_keep_labels_readable(app):
    app.fresh()
    was = app.js("UI.theme")
    app.js("UI.theme = 'contrast'; applyAppearance(); 0")
    time.sleep(0.8)
    try:
        app.caret_to_paragraph("Newcomen")
        app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'paragraph' && n.textContent.startsWith('Newcomen')) at = p; }); flowBlockMenu(at, FLOW.editor.view.nodeDOM(at)); })(); 0")
        time.sleep(1)
        rest = app.js(f"{ROW}('Text')")
        check(ratio(app, rest["icon"], rest["menu"]) >= 3, f"the current row's icon should stay visible at rest: {rest}")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": rest["x"], "y": rest["y"]})
        time.sleep(0.6)
        hover = app.js(f"{ROW}('Text')")
        check(hover["on"], f"hovering a row should light it: {hover}")
        check(ratio(app, hover["label"], hover["hl"]) >= 4.5, f"a hovered current row should keep a readable label: {hover}")
        check(ratio(app, hover["icon"], hover["hl"]) >= 3, f"a hovered current row should keep a visible icon: {hover}")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 4, "y": hover["y"]})
        time.sleep(0.4)
        app.browser.key("ArrowDown")
        app.browser.key("ArrowDown")
        time.sleep(0.5)
        keyed = app.js(f"{ROW}('Move down')")
        check(keyed["on"] and ratio(app, keyed["label"], keyed["hl"]) >= 4.5, f"a row reached with the keyboard should keep a readable label: {keyed}")
        app.js("flowPopClose(); 0")
        time.sleep(0.5)
        app.js("openColours(); 0")
        time.sleep(1)
        cards = app.js("[...document.querySelectorAll('#panel .theme')].map((t) => [t.classList.contains('on'), getComputedStyle(t).boxShadow])")
        picked = {look for on, look in cards if on}
        others = {look for on, look in cards if not on}
        check(picked and not picked & others, f"the chosen colours should stand out from the others: {cards}")
        app.js("closeSettings(); 0")
        time.sleep(0.6)
        app.js("openHistory(); 0")
        app.wait("!!document.querySelector('#history .hv-row.on')", 15, "the chosen version")
        time.sleep(1)
        version = app.js("(() => { const row = document.querySelector('#history .hv-row.on'); const mark = document.querySelector('#history .hv-mark'); return { mark: getComputedStyle(mark).backgroundColor, title: getComputedStyle(row.querySelector('.hv-top b') || row).color }; })()")
        check(ratio(app, version["title"], version["mark"]) >= 4.5, f"the chosen version should keep a readable title: {version}")
        app.js("closeHistory(); 0")
        time.sleep(0.8)
        app.js("openFiles(); 0")
        app.wait("!!document.querySelector('.fp-place.list-row.on')", 15, "the current place in Files")
        time.sleep(1)
        place = app.js("(() => { const row = document.querySelector('.fp-place.list-row.on'); const glow = document.querySelector('.fp-place-glow.shown'); return { glow: getComputedStyle(glow || row).backgroundColor, name: getComputedStyle(row.querySelector('.fp-place-name') || row).color }; })()")
        check(ratio(app, place["name"], place["glow"]) >= 4.5, f"the current place in Files should keep a readable name: {place}")
        app.js("filesClose(true); 0")
        time.sleep(0.6)
    finally:
        app.js(f"UI.theme = {json.dumps(was)}; applyAppearance(); 0")


TESTS = [test_block_panels_keep_their_own_look, test_high_contrast_highlights_keep_labels_readable, test_text_on_the_desk_stays_readable]


def main():
    words = sys.argv[1:]
    chosen = [test for test in TESTS if not words or any(word in test.__name__ for word in words)]
    app = App()
    failed = 0
    try:
        for test in chosen:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__[5:]}  ({time.time() - started:.1f}s)", flush=True)
            except AssertionError as error:
                failed += 1
                print(f"  FAIL  {test.__name__[5:]}  {error}", flush=True)
    finally:
        app.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
