import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, open_place, press_on, tap  # noqa: E402

THEMES = ["periwinkle", "light", "docs", "aqua", "notebook", "paper", "dark", "ink", "contrast", "classic"]

ROWS = ".list-row, .cmd-row, .menu-list button, .fpop-item, .fmenu button, .mrow, .help-q > summary, .ol, .tab-row, .hv-row, .iv-fam, .fp-place, .tk-row"
STATES = ".on, .active, .now, .current, .open, [aria-selected='true'], [aria-current]:not([aria-current='false']), :hover"
MARKS = ".glide-hl.on, .menu-hl.on, .fp-place-glow.shown, .iv-mark, .ol-mark, .hv-mark, .feel-light.on, .cmd-glow"

MEASURE = """((rows, states, marks) => {
  const cv = document.createElement('canvas');
  cv.width = cv.height = 1;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  const rgba = (str) => {
    cx.clearRect(0, 0, 1, 1);
    cx.fillStyle = 'rgba(0, 0, 0, 0)';
    cx.fillStyle = str;
    cx.fillRect(0, 0, 1, 1);
    const d = cx.getImageData(0, 0, 1, 1).data;
    return [d[0], d[1], d[2], d[3] / 255];
  };
  const over = (top, base, fade = 1) => {
    const a = top[3] * fade;
    return [0, 1, 2].map((i) => top[i] * a + base[i] * (1 - a)).concat(1);
  };
  const lum = (c) => {
    const [r, g, b] = c.slice(0, 3).map((v) => {
      const s = v / 255;
      return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const ratio = (p, q) => {
    const [a, b] = [lum(p), lum(q)].sort((x, y) => y - x);
    return (a + 0.05) / (b + 0.05);
  };
  const fill = (el) => rgba(getComputedStyle(el).backgroundColor);
  const shown = (el) => el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  const name = (el) => (el.textContent || '').trim().replace(/\\s+/g, ' ').slice(0, 30) || el.getAttribute('aria-label') || el.className;
  const picked = [...document.querySelectorAll(rows)].filter((row) => {
    if (!shown(row) || row.closest('.leaving, [inert], [hidden]') || row.matches(':disabled, [aria-disabled=true]')) return false;
    if (!row.matches(states)) return false;
    if (row.matches(':hover') && [...row.querySelectorAll(rows)].some((inner) => inner.matches(':hover'))) return false;
    const r = row.getBoundingClientRect();
    return r.width > 8 && r.height > 8 && r.bottom > 0 && r.top < innerHeight;
  });
  const bad = [];
  picked.forEach((row) => {
    const r = row.getBoundingClientRect();
    const mx = r.left + r.width / 2;
    const my = r.top + r.height / 2;
    const chain = [];
    for (let el = row.parentElement; el; el = el.parentElement) chain.unshift(el);
    let base = [255, 255, 255, 1];
    chain.forEach((el) => { base = over(fill(el), base); });
    document.querySelectorAll(marks).forEach((mark) => {
      if (!shown(mark) || !row.parentElement.contains(mark)) return;
      const m = mark.getBoundingClientRect();
      if (mx < m.left || mx > m.right || my < m.top || my > m.bottom) return;
      base = over(fill(mark), base, +getComputedStyle(mark).opacity);
    });
    base = over(fill(row), base);
    const texts = [row, ...row.querySelectorAll('*')].filter((el) => shown(el) && (el.matches('svg') || [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())));
    texts.forEach((el) => {
      if (el.closest('svg') !== el && el.closest('svg')) return;
      let back = base;
      let fade = 1;
      for (let up = el; up && up !== row; up = up.parentElement) fade *= +getComputedStyle(up).opacity;
      const between = [];
      for (let up = el; up && up !== row; up = up.parentElement) between.unshift(up);
      between.forEach((up) => { back = over(fill(up), back); });
      const ink = over(rgba(getComputedStyle(el).color), back, fade);
      const need = el.matches('svg') ? 3 : 4.5;
      const got = ratio(ink, back);
      if (got < need) bad.push(`${name(row)} [${el.matches('svg') ? 'icon' : name(el)}] ${got.toFixed(2)}:1 ink ${ink.slice(0, 3).map(Math.round)} on ${back.slice(0, 3).map(Math.round)}`);
    });
  });
  return { rows: picked.length, bad };
})"""


def measure(app):
    return app.js(MEASURE + f"({json.dumps(ROWS)}, {json.dumps(STATES)}, {json.dumps(MARKS)})")


def hover_row(app, selector, index=1):
    spot = app.js(
        f"(() => {{ const rows = [...document.querySelectorAll({json.dumps(selector)})].filter((r) => r.checkVisibility() && r.getBoundingClientRect().height > 8 && r.getBoundingClientRect().top > 0 && r.getBoundingClientRect().bottom < innerHeight); const row = rows[Math.min({index}, rows.length - 1)]; if (!row) return null; const r = row.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"
    )
    if spot:
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    return spot


def park(app):
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 2, "y": 700})


def close_all(app):
    app.js(
        "(() => { try { cmdClose(); } catch (e) {} try { flowPopClose(); } catch (e) {} try { closeMenu(); } catch (e) {} try { xpClose(); } catch (e) {} try { conceal(document.getElementById('palette')); } catch (e) {} try { filesClose(); } catch (e) {} try { closeSettings(); } catch (e) {} try { closeHistory(); } catch (e) {} try { const help = document.getElementById('helpSheet'); if (help && !help.hidden) document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })); } catch (e) {} return 0; })()"
    )
    time.sleep(0.5)


SURFACES = [
    ("search actions", "write", "cmdOpen()", ".cmd-row", "ArrowDown"),
    ("help", "write", "helpOpen()", ".help-q > summary, #helpSheet .list-row", None),
    ("settings", "write", "openSettings('appearance')", ".set-tab", None),
    ("files", "write", "openFiles()", ".fp-place, .fv-sheet .list-row", None),
    ("insert", "write", press_on("#fbar .fpick.addmenu"), "#palette .list-row, #palette .iv-fam", None),
    ("outline", "write", "localStorage.setItem('studio.outline', '1'); renderOutline()", "#outline .ol, #outline .tab-row", None),
    ("zoom menu", "write", tap("#zoomHolder .drop"), ".menu-list button", "ArrowDown"),
    ("style menu", "write", press_on("#fbar .fpick.style"), ".fmenu button", None),
    ("history", "write", "openHistory()", ".hv-row", None),
    ("recent sort", "home", tap("#recentSort"), ".menu-list button", "ArrowDown"),
]


def test_active_hovered_and_selected_rows_stay_readable_in_every_theme(app):
    app.fresh()
    problems = []
    counted = 0
    for theme in THEMES:
        app.js(f"UI.theme = '{theme}'; applyAppearance(); 0")
        place = None
        for label, where, opener, rows, key in SURFACES:
            if where != place:
                close_all(app)
                open_place(app, where)
                place = where
            park(app)
            try:
                app.js(f"(() => {{ {opener}; }})(); 0")
            except RuntimeError as error:
                problems.append(f"{theme} {label}: could not open ({str(error)[:80]})")
                continue
            time.sleep(0.9)
            seen = measure(app)
            counted += seen["rows"]
            problems += [f"{theme} {label} selected: {row}" for row in seen["bad"]]
            if key:
                app.browser.key(key)
                app.browser.key(key)
                time.sleep(0.5)
                seen = measure(app)
                counted += seen["rows"]
                problems += [f"{theme} {label} keyboard: {row}" for row in seen["bad"]]
            for index in (1, 3):
                if hover_row(app, rows, index):
                    time.sleep(0.5)
                    seen = measure(app)
                    counted += seen["rows"]
                    problems += [f"{theme} {label} hover: {row}" for row in seen["bad"]]
            park(app)
            close_all(app)
            if where == "write" and app.js("document.documentElement.classList.contains('home')"):
                place = None
    app.js("UI.theme = 'periwinkle'; applyAppearance(); 0")
    check(not problems, f"{len(problems)} unreadable rows: {sorted(set(problems))[:60]}")
    check(counted > 200, f"too few active rows were measured ({counted}); the surfaces did not open")


def test_search_actions_never_scroll_sideways(app):
    app.fresh()
    open_place(app, "write")
    for theme in THEMES:
        app.js(f"UI.theme = '{theme}'; applyAppearance(); cmdOpen(); 0")
        time.sleep(0.8)
        app.browser.key("ArrowDown")
        time.sleep(0.3)
        hover_row(app, ".cmd-row", 2)
        time.sleep(0.4)
        sideways = app.js("(() => { const list = document.querySelector('.cmd-list'); return [list.scrollWidth, list.clientWidth, getComputedStyle(list).overflowX]; })()")
        close_all(app)
        check(sideways[0] <= sideways[1] and sideways[2] in ("hidden", "clip"), f"{theme}: the search actions list should never scroll sideways: {sideways}")
    app.js("UI.theme = 'periwinkle'; applyAppearance(); 0")


TESTS = [
    test_active_hovered_and_selected_rows_stay_readable_in_every_theme,
    test_search_actions_never_scroll_sideways,
]


def main():
    app = App()
    failed = 0
    try:
        for test in TESTS:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(TESTS) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
