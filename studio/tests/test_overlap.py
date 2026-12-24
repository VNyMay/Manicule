import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

AUDIT = r"""
(() => {
  const issues = [];
  const seen = (el) => {
    if (!el.isConnected) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) return false;
    if (r.bottom <= 0 || r.right <= 0 || r.top >= innerHeight || r.left >= innerWidth) return false;
    for (let e = el; e; e = e.parentElement) {
      const c = getComputedStyle(e);
      if (c.visibility === 'hidden' || c.display === 'none' || Number(c.opacity) < 0.05) return false;
      if (e.inert || e.hasAttribute('inert') || e.getAttribute('aria-hidden') === 'true') return false;
    }
    const mid = [r.left + r.width / 2, r.top + r.height / 2];
    for (let e = el.parentElement; e && e !== document.body; e = e.parentElement) {
      const c = getComputedStyle(e);
      if (c.overflowX === 'visible' && c.overflowY === 'visible') continue;
      const b = e.getBoundingClientRect();
      if (mid[0] < b.left || mid[0] > b.right || mid[1] < b.top || mid[1] > b.bottom) return false;
    }
    const shut = el.closest('details:not([open])');
    if (shut && !el.matches('summary') && el.closest('summary') !== shut.querySelector('summary')) return false;
    return true;
  };
  const name = (el) => (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className ? '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.') : '') + ' "' + (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 24) + '"';
  const skip = '.ProseMirror, .pg, .page, .fp-thumb, .ML__keyboard, svg, .mani, .mani-stage, .tour-dim, .learn-ring, [data-overlap-ok]';
  const controls = [...document.querySelectorAll('button, [role=button], [role=tab], [role=menuitem], a[href], select, input:not([type=hidden]), .pill, .round')]
    .filter((el) => !el.closest(skip) && seen(el))
    .filter((el, i, all) => !all.some((other) => other !== el && other.contains(el) && other.matches('button, a[href]')));
  const passive = '#tip, .tip, .toast, #toast, .menu-hl, .glide-hl, .ol-mark, .hv-mark, .seg-thumb, .mani, .mani-stage, .learn-ring, .learn-card, .tour-dim, .fp-place-glow';
  const layers = '#proof, .pf-sheet, #think, .fp-back, .fv-back, .keys-back, .src-back, .sview-back, .cmd-back, .an-back, .xp-sheet, #helpSheet, .help-sheet, #checkSheet, .set-wrap, #appearance, .menu, .fmenu, .fpop, .cpop, .chip-pop, #panel, #outline, #palette';
  const layerOf = (node) => node && node.closest(layers);
  const onBoard = (node) => Boolean(node && node.closest('#think .tk-world'));
  const overBoard = (node) => Boolean(node && node.closest('#think :is(.tk-rail, .tk-dock)'));
  for (const el of controls) {
    const r = el.getBoundingClientRect();
    const cx = Math.min(innerWidth - 1, Math.max(0, r.left + r.width / 2));
    const cy = Math.min(innerHeight - 1, Math.max(0, r.top + r.height / 2));
    const top = document.elementFromPoint(cx, cy);
    if (top && !el.contains(top) && !top.contains(el) && !top.closest(passive) && !(onBoard(el) && overBoard(top)) && !(layerOf(top) && layerOf(top) !== layerOf(el))) {
      const tr = top.getBoundingClientRect();
      if (!(tr.width >= innerWidth - 2 && tr.height >= innerHeight - 2)) issues.push('covered: ' + name(el) + ' by ' + name(top));
    }
    const text = (el.innerText || '').trim();
    if (text && el.tagName !== 'INPUT' && el.tagName !== 'SELECT') {
      const c = getComputedStyle(el);
      let clips = false;
      const tw = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      for (let t = tw.nextNode(); t && !clips; t = tw.nextNode()) {
        if (!t.textContent.trim() || t.parentElement.closest('svg')) continue;
        let gone = false;
        for (let e = t.parentElement; e && e !== el.parentElement; e = e.parentElement) {
          const ec = getComputedStyle(e);
          if (Number(ec.opacity) < 0.05 || parseFloat(ec.maxWidth) < 2 || ec.visibility === 'hidden') gone = true;
        }
        if (gone) continue;
        const tr = document.createRange();
        tr.selectNodeContents(t);
        for (let e = t.parentElement; e && e !== el.parentElement && !clips; e = e.parentElement) {
          const ec = getComputedStyle(e);
          if (ec.overflowX === 'visible' || ec.textOverflow === 'ellipsis') continue;
          const eb = e.getBoundingClientRect();
          for (const q of tr.getClientRects()) if (q.width > 1 && (q.right > eb.right + 1 || q.left < eb.left - 1)) clips = true;
        }
      }
      const inner = false;
      if (clips || inner) issues.push('clipped: ' + name(el));
      const range = document.createRange();
      range.selectNodeContents(el);
      const rects = [...range.getClientRects()].filter((q) => q.width > 1);
      const words = [];
      const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      for (let t = walk.nextNode(); t; t = walk.nextNode()) {
        if (!t.textContent.trim() || t.parentElement.closest('svg, kbd, .kbd, small')) continue;
        const tr = document.createRange();
        tr.selectNodeContents(t);
        for (const q of tr.getClientRects()) if (q.width > 1) words.push(q.top + q.height / 2);
      }
      words.sort((x, y) => x - y);
      const fs = parseFloat(c.fontSize) || 14;
      let lineCount = words.length ? 1 : 0;
      for (let k = 1; k < words.length; k++) if (words[k] - words[k - 1] > fs * 0.8) lineCount++;
      if (lineCount > 1 && el.matches('.pill, .round, [role=tab], .segments button') && !el.matches('.wrap-ok, .list-row, .home-go')) issues.push('wraps: ' + name(el));
      let outside = false;
      const ow = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
      for (let t = ow.nextNode(); t && !outside; t = ow.nextNode()) {
        if (!t.textContent.trim() || t.parentElement.closest('svg')) continue;
        let held = false;
        for (let e = t.parentElement; e && e !== el.parentElement; e = e.parentElement) {
          const ec = getComputedStyle(e);
          if (ec.overflowX !== 'visible' || Number(ec.opacity) < 0.05) held = true;
        }
        if (held) continue;
        const tr = document.createRange();
        tr.selectNodeContents(t);
        for (const q of tr.getClientRects()) if (q.width > 1 && (q.right > r.right + 2 || q.left < r.left - 2 || q.bottom > r.bottom + 8 || q.top < r.top - 3)) outside = true;
      }
      if (outside) issues.push('text outside: ' + name(el));
    }
  }
  for (let i = 0; i < controls.length; i++) {
    const a = controls[i].getBoundingClientRect();
    for (let j = i + 1; j < controls.length; j++) {
      const p = controls[i];
      const q = controls[j];
      if (p.contains(q) || q.contains(p) || layerOf(p) !== layerOf(q) || (onBoard(p) && overBoard(q)) || (onBoard(q) && overBoard(p))) continue;
      const b = q.getBoundingClientRect();
      const w = Math.min(a.right, b.right) - Math.max(a.left, b.left);
      const h = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
      if (w > 3 && h > 3 && w * h > 0.2 * Math.min(a.width * a.height, b.width * b.height)) issues.push('overlap: ' + name(p) + ' with ' + name(q));
    }
  }
  return [...new Set(issues)];
})()
"""

SURFACES = [
    ("home", "goHome()", 1.8),
    ("write", None, 0.6),
    ("help", "helpOpen()", 1.0),
    ("settings", "openSettings()", 1.2),
    ("export", "typeof xpOpen === 'function' ? xpOpen() : document.querySelector('#export').click()", 1.4),
    ("files", "openFiles()", 1.4),
    ("check", "checkOpen()", 1.2),
    ("think", "modeSet('think')", 1.8),
    ("proof", "modeSet('proof')", 1.8),
]

SIZES = [(1707, 1000, 1.5), (1440, 900, 1.25), (1280, 760, 1), (820, 1180, 2), (390, 844, 3)]
THEMES = ["light", "docs", "aqua", "notebook", "paper", "dark", "ink", "contrast", "classic"]


def close_all(app):
    for _ in range(2):
        app.js("(() => { document.dispatchEvent(new KeyboardEvent('keydown', {key: 'Escape', bubbles: true})); if (typeof helpClose === 'function') helpClose(); if (typeof xpClose === 'function') xpClose(); return 1; })()")
        time.sleep(0.45)


def back_to_write(app, path):
    app.js(f"(() => {{ if (document.documentElement.classList.contains('home')) openPath({json.dumps(path)}); else if (typeof modeSet === 'function') modeSet('write'); return 1; }})()")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && !document.documentElement.classList.contains('home')", 30, "the document")
    time.sleep(0.8)


def sweep(app, sizes, themes, surfaces, found):
    path = app.js("S.path")
    for width, height, scale in sizes:
        touch = width < 900
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": touch})
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": touch, "maxTouchPoints": 5 if touch else 1})
        app.browser.send("Emulation.setEmitTouchEventsForMouse", {"enabled": touch, "configuration": "mobile"})
        app.js("location.reload(); 1")
        time.sleep(2)
        app.wait("document.readyState === 'complete' && typeof S !== 'undefined' && (Boolean(S.path) || document.documentElement.classList.contains('home'))", 60, "the app after reload")
        time.sleep(1.5)
        if not path:
            path = app.js("S.path")
        for theme in themes:
            app.js(f"(() => {{ document.documentElement.dataset.theme = {json.dumps(theme)}; return 1; }})()" if theme else "1")
            for label, opener, wait in surfaces:
                back_to_write(app, path)
                if opener:
                    try:
                        app.js(opener)
                    except Exception:
                        continue
                time.sleep(wait)
                for issue in app.js(AUDIT) or []:
                    found.setdefault(issue, set()).add(f"{width}x{height} {theme or 'periwinkle'} {label}")
                close_all(app)
    return found


def report(found):
    lines = [f"{issue}  [{', '.join(sorted(where)[:3])}{' +' + str(len(where) - 3) if len(where) > 3 else ''}]" for issue, where in sorted(found.items())]
    out = Path(__file__).resolve().parent / "out"
    out.mkdir(exist_ok=True)
    (out / "overlap.md").write_text("\n".join(lines) or "clean", encoding="utf-8")
    return lines, out / "overlap.md"


def test_no_control_is_covered_clipped_wrapped_or_overlapping_at_any_size(app):
    app.fresh()
    app.settled(60)
    found = sweep(app, SIZES, [""], SURFACES, {})
    lines, where = report(found)
    check(not lines, f"{len(lines)} layout problems; see {where}:\n" + "\n".join(lines[:25]))


def test_no_control_is_covered_clipped_wrapped_or_overlapping_in_any_theme(app):
    app.fresh()
    app.settled(60)
    found = sweep(app, [SIZES[0]], THEMES, SURFACES, {})
    lines, where = report(found)
    check(not lines, f"{len(lines)} layout problems; see {where}:\n" + "\n".join(lines[:25]))


LAYOUTS = r"""
(() => {
  const shown = (el) => el && el.getClientRects().length && getComputedStyle(el).display !== 'none' && getComputedStyle(el).visibility !== 'hidden' && el.getBoundingClientRect().height > 20;
  const layouts = [];
  const recent = document.getElementById('recent');
  if (shown(recent) && recent.querySelector('[data-path]')) layouts.push('recent');
  document.querySelectorAll('#classicHome .ch-recent').forEach((section) => { if (shown(section) && section.querySelector('[data-path], .ch-card')) layouts.push('classic'); });
  const hero = document.getElementById('homeHero');
  const paths = [...document.querySelectorAll('#start [data-path]')].filter((el) => shown(el) && !el.closest('#homeHero') && !el.closest('.home-hero')).map((el) => el.dataset.path);
  return {layouts, dupes: paths.length - new Set(paths).size};
})()
"""


def test_each_home_view_shows_exactly_one_recents_layout(app):
    app.fresh()
    app.settled(60)
    for theme in ("", "classic", "dark"):
        app.js(f"UI.theme = {json.dumps(theme or 'periwinkle')}; applyAppearance(); 1")
        time.sleep(0.8)
        app.js("S.showAll = false; goHome(); 1")
        time.sleep(2.2)
        home = app.js(LAYOUTS)
        check(len(home["layouts"]) <= 1 and home["dupes"] == 0, f"{theme or 'periwinkle'} Home shows {home}")
        app.js("(async () => { if (await homeLibrary()) { S.showAll = true; homeSwap(() => showStart(S.startState)); } return 1; })()")
        time.sleep(3)
        every = app.js(LAYOUTS)
        check(len(every["layouts"]) == 1 and every["dupes"] == 0, f"{theme or 'periwinkle'} All documents shows {every}")
        app.js("S.showAll = false; homeSwap(() => showStart(S.startState)); 1")
        time.sleep(2.2)
        back = app.js(LAYOUTS)
        check(len(back["layouts"]) <= 1 and back["dupes"] == 0, f"{theme or 'periwinkle'} back on Home shows {back}")


def test_tips_wait_for_open_sheets_and_never_cover_controls(app):
    app.fresh()
    app.settled(60)
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1707, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.8)
    app.js("(() => { const s = learnState(); learnSave({ tips: { ...s.tips, sources: false }, tipAt: 0 }); return 1; })()")
    app.js("xpOpen()")
    time.sleep(1.2)
    app.js("learnTip('sources', document.querySelector('#modeSwitch'))")
    time.sleep(1.0)
    check(not app.js("!!document.querySelector('.learn-tip.on')"), "a tip must wait while a sheet is open")
    app.js("xpClose()")
    app.wait("!!document.querySelector('.learn-tip.on')", 8, "the waiting tip to show after the sheet closed")
    time.sleep(0.6)
    hits = app.js("""(() => { const t = document.querySelector('.learn-tip.on').getBoundingClientRect(); return [...document.querySelectorAll('button, .pill, .round, a[href], input')].filter((b) => b.getClientRects().length && !b.closest('.learn-tip, .ProseMirror')).map((b) => [b, b.getBoundingClientRect()]).filter(([b, r]) => r.width > 4 && Math.min(r.right, t.right) - Math.max(r.left, t.left) > 2 && Math.min(r.bottom, t.bottom) - Math.max(r.top, t.top) > 2).map(([b]) => (b.id || b.className || b.tagName).toString().slice(0, 40)); })()""")
    check(not hits, f"the tip covers controls: {hits}")


LOGO_REST = """(() => {
  const logo = document.querySelector('#homeBtn .logo');
  const files = document.querySelector('#homeBtn + #filesBtn');
  const l = getComputedStyle(logo);
  const f = files && getComputedStyle(files);
  const light = /rgba?\\((2[0-9]{2}|1[89][0-9]), ?(2[0-9]{2}|1[89][0-9]), ?(2[0-9]{2}|1[89][0-9])/;
  return {
    shadow: l.boxShadow,
    outline: l.outlineStyle === 'none' ? '' : l.outlineStyle,
    border: parseFloat(l.borderTopWidth) || 0,
    lightGlow: light.test(l.filter) ? l.filter : '',
    filesBox: f ? [f.backgroundColor, f.boxShadow, parseFloat(f.borderTopWidth) || 0] : null,
    filesHeight: files ? Math.round(files.getBoundingClientRect().height) : 0,
    logoHeight: Math.round(logo.getBoundingClientRect().height),
  };
})()"""


def test_logo_and_files_chevron_are_clean_at_rest_in_every_theme(app):
    app.fresh()
    app.settled(60)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 900, "y": 600})
    for theme in ("periwinkle", "light", "docs", "aqua", "notebook", "paper", "dark", "ink", "contrast", "classic"):
        app.js(f"UI.theme = {json.dumps(theme)}; applyAppearance(); 1")
        time.sleep(0.5)
        look = app.js(LOGO_REST)
        check(look["shadow"] in ("none", ""), f"{theme} logo has a ring at rest: {look['shadow']}")
        check(not look["outline"] and look["border"] == 0, f"{theme} logo has an outline or border at rest: {look}")
        check(not look["lightGlow"], f"{theme} logo has a light fringe at rest: {look['lightGlow']}")
        if look["filesBox"]:
            bg, shadow, border = look["filesBox"]
            check(bg in ("rgba(0, 0, 0, 0)", "transparent") and shadow in ("none", "") and border == 0, f"{theme} Files chevron sits in a box at rest: {look['filesBox']}")
            check(look["filesHeight"] == look["logoHeight"], f"{theme} Files chevron is {look['filesHeight']}px next to a {look['logoHeight']}px logo")


TESTS = [test_logo_and_files_chevron_are_clean_at_rest_in_every_theme, test_tips_wait_for_open_sheets_and_never_cover_controls, test_each_home_view_shows_exactly_one_recents_layout, test_no_control_is_covered_clipped_wrapped_or_overlapping_at_any_size, test_no_control_is_covered_clipped_wrapped_or_overlapping_in_any_theme]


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
