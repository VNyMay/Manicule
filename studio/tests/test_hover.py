import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

REPORT = Path(os.environ.get("HOVER_REPORT", Path(__file__).resolve().parent / "out" / "hover-missing.md"))

W = "(document.documentElement.classList.contains('home') ? openPath(S.path) : Promise.resolve()).then(() => modeSet('write'))"

SURFACES = [
    ("Write", "modeSet('write')"),
    ("Find bar", "WRITE.then(() => flowFindOpen())"),
    ("Float bar", "WRITE.then(() => { FLOW.editor.commands.focus(); FLOW.editor.commands.setTextSelection({ from: 4, to: 24 }); })"),
    ("Context menu", "WRITE.then(() => { const p = document.querySelector('.flow-doc p'); const r = p.getBoundingClientRect(); p.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: r.left + 30, clientY: r.top + 8 })); })"),
    ("Insert", "WRITE.then(() => [...document.querySelectorAll('button')].find((b) => b.textContent.trim() === 'Insert' && b.offsetParent).click())"),
    ("Design", "WRITE.then(() => [...document.querySelectorAll('button')].find((b) => /^Design/.test(b.textContent.trim()) && b.offsetParent).click())"),
    ("Export menu", "WRITE.then(() => openExportMenu())"),
    ("Settings", "openSettings()"),
    ("Files", "openFiles()"),
    ("Check", "WRITE.then(() => checkOpen())"),
    ("Sources", "WRITE.then(() => openSourcesPanel())"),
    ("Search actions", "cmdOpen()"),
    ("Help", "helpOpen()"),
    ("Think", "modeSet('think')"),
    ("Board history", "modeSet('think').then(() => thinkHistoryOpen())"),
    ("Proof", "modeSet('proof')"),
    ("Document links", "WRITE.then(() => { const a = document.querySelector('.ProseMirror a[href]'); if (a) a.scrollIntoView({ block: 'center' }); })"),
    ("Figure toolbar", "WRITE.then(() => { const f = document.querySelector('.ProseMirror .fb img, .ProseMirror .fb svg'); f.scrollIntoView({ block: 'center' }); const r = f.getBoundingClientRect(); for (const type of ['mousedown', 'mouseup', 'click']) f.dispatchEvent(new MouseEvent(type, { bubbles: true, cancelable: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2 })); })"),
    ("Evidence panel", "modeSet('think').then(() => { const n = THINK.board.nodes.find((x) => x.kind === 'evidence' || (x.evidence && x.evidence.length)) || THINK.board.nodes.find((x) => x.kind === 'claim'); evOpen(n.id); })"),
    ("Playback", "modeSet('proof').then(() => new Promise((ok) => { const t = Date.now(); const go = () => (PROOF.data || Date.now() - t > 8000 ? ok(pbOpen()) : setTimeout(go, 200)); go(); }))"),
    ("Mark-up editor", "WRITE.then(() => { const img = document.querySelector('.ProseMirror .fb img'); annotateOpen({ image: img.currentSrc || img.src, width: img.naturalWidth || 800, height: img.naturalHeight || 600, title: 'Probe', onSave: () => {} }); })"),
    ("Home", "goHome()"),
    ("Maths keyboard", "WRITE.then(() => loadMathlive()).then(() => { const f = document.createElement('math-field'); f.id = 'hvProbe'; f.setAttribute('math-virtual-keyboard-policy', 'manual'); f.style.cssText = 'position:fixed;left:20px;top:80px;width:300px;z-index:9999'; document.body.append(f); f.focus(); mathVirtualKeyboard.show(); })"),
]

TAG = r"""(() => {
  document.documentElement.classList.remove('hv-still');
  document.querySelectorAll('[data-hv]').forEach((e) => e.removeAttribute('data-hv'));
  if (!document.getElementById('hvFreeze')) {
    const s = document.createElement('style');
    s.id = 'hvFreeze';
    s.textContent = '*,*::before,*::after{transition:none!important;animation:none!important}';
    document.head.append(s);
  }
  const want = 'button,a[href],[role=button],[role=menuitem],[role=menuitemradio],[role=menuitemcheckbox],[role=tab],[role=option],[role=switch],input[type=checkbox],input[type=radio],summary,select,[onclick],.MLK__keycap';
  const seen = new Set();
  const list = [];
  const vw = innerWidth, vh = innerHeight;
  const visible = (e) => {
    const r = e.getBoundingClientRect();
    if (r.width < 4 || r.height < 4 || r.bottom <= 0 || r.right <= 0 || r.top >= vh || r.left >= vw) return false;
    const st = getComputedStyle(e);
    if (st.visibility === 'hidden' || Number(st.opacity) === 0 || st.pointerEvents === 'none') return false;
    if (e.closest('[inert],[aria-hidden=true]') || e.matches(':disabled,[aria-disabled=true]')) return false;
    const x = Math.min(vw - 1, Math.max(0, r.left + r.width / 2)), y = Math.min(vh - 1, Math.max(0, r.top + r.height / 2));
    const top = document.elementFromPoint(x, y);
    return !!top && (top === e || e.contains(top) || top.contains(e));
  };
  const add = (e) => {
    if (seen.has(e) || !visible(e)) return;
    seen.add(e);
    e.setAttribute('data-hv', String(list.length));
    list.push(e);
  };
  document.querySelectorAll(want).forEach(add);
  document.querySelectorAll('div,span,li,label,svg,img').forEach((e) => {
    if (list.length > 900 || seen.has(e)) return;
    if (getComputedStyle(e).cursor !== 'pointer') return;
    const p = e.parentElement;
    if (p && getComputedStyle(p).cursor === 'pointer' && seen.has(p.closest('[data-hv]'))) return;
    if (e.closest('[data-hv]')) return;
    add(e);
  });
  return list.length;
})()"""

SNAP = r"""((i) => {
  const e = document.querySelector('[data-hv="' + i + '"]');
  if (!e) return null;
  const keys = ['background-color', 'background-image', 'color', 'box-shadow', 'border-top-color', 'border-bottom-color', 'outline-color', 'outline-style', 'opacity', 'scale', 'rotate', 'translate', 'transform', 'text-decoration-line', 'filter', 'fill', 'stroke'];
  const pick = (st) => keys.map((k) => st.getPropertyValue(k)).join('|');
  const parts = [pick(getComputedStyle(e)), pick(getComputedStyle(e, '::before')), pick(getComputedStyle(e, '::after'))];
  [...e.querySelectorAll('*')].slice(0, 8).forEach((c) => parts.push(pick(getComputedStyle(c))));
  return parts.join('#');
})"""

REAL = r"""((i) => {
  const e = document.querySelector('[data-hv="' + i + '"]');
  if (!e) return null;
  const keys = ['background-color', 'color', 'box-shadow', 'border-top-color', 'opacity', 'scale', 'rotate', 'translate', 'transform', 'filter', 'text-decoration-line'];
  const pick = (el) => keys.map((k) => getComputedStyle(el).getPropertyValue(k)).join('|');
  const pseudo = (el, at) => { const st = getComputedStyle(el, at); return [st.boxShadow, st.backgroundColor, st.opacity, st.borderColor, st.transform].join('|'); };
  const parts = [pick(e), String(e.className), pseudo(e, '::before'), pseudo(e, '::after')];
  [...e.querySelectorAll('*')].slice(0, 8).forEach((c) => parts.push(pick(c)));
  for (let n = e.parentElement, d = 0; n && d < 3; n = n.parentElement, d++) parts.push(pick(n));
  const list = e.closest('.has-glide, .has-hl');
  const hl = list && list.querySelector(':scope > .glide-hl, :scope > .menu-hl');
  [...e.querySelectorAll('*')].slice(0, 12).forEach((c) => parts.push(pick(c) + getComputedStyle(c, '::after').scale + getComputedStyle(c, '::before').opacity));
  if (hl) parts.push(hl.className + JSON.stringify(hl.getBoundingClientRect()) + getComputedStyle(hl).opacity + getComputedStyle(hl).filter);
  const places = e.closest('.fp-places');
  const glow = places && places.querySelector(':scope > .fp-place-glow');
  if (glow) parts.push(pick(glow));
  return parts.join('#');
})"""

SHOW = r"""((i) => {
  const e = document.querySelector('[data-hv="' + i + '"]');
  if (!e) return false;
  e.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  return true;
})"""

SPOT = r"""((i) => {
  const e = document.querySelector('[data-hv="' + i + '"]');
  if (!e) return null;
  const r = e.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2];
})"""

NAME = r"""((i) => {
  const e = document.querySelector('[data-hv="' + i + '"]');
  if (!e) return null;
  const path = [];
  let n = e;
  for (let d = 0; n && n !== document.body && d < 3; d++, n = n.parentElement) {
    let s = n.tagName.toLowerCase();
    if (n.id) { s += '#' + n.id; path.unshift(s); break; }
    const cls = [...n.classList].filter((c) => !/^(on|hv|is-|active)/.test(c)).slice(0, 2);
    if (cls.length) s += '.' + cls.join('.');
    path.unshift(s);
  }
  const text = (e.getAttribute('aria-label') || e.title || e.textContent || '').replace(/\s+/g, ' ').trim().slice(0, 40);
  return [path.join(' > '), text];
})"""


def node_ids(app):
    root = app.browser.send("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
    found = app.browser.send("DOM.querySelectorAll", {"nodeId": root, "selector": "[data-hv]"})["nodeIds"]
    out = {}
    for node in found:
        attrs = app.browser.send("DOM.getAttributes", {"nodeId": node})["attributes"]
        pairs = dict(zip(attrs[::2], attrs[1::2]))
        if "data-hv" in pairs:
            out[int(pairs["data-hv"])] = node
    return out


def scan(app):
    app.js("typeof stillSet === 'function' && stillSet(false)")
    count = app.js(TAG)
    nodes = node_ids(app)
    missing = []
    for index in range(count):
        node = nodes.get(index)
        if node is None:
            continue
        app.js(f"{SHOW}({index})")
        before = app.js(f"{SNAP}({index})")
        try:
            app.browser.send("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": ["hover"]})
            after = app.js(f"{SNAP}({index})")
        finally:
            try:
                app.browser.send("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": []})
            except Exception:
                pass
        if before is not None and before == after:
            missing.append(index)
    confirmed = []
    for index in missing:
        app.js(f"{SHOW}({index})")
        time.sleep(0.05)
        spot = app.js(f"{SPOT}({index})")
        if not spot:
            continue
        mouse = lambda x, y: app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
        mouse(spot[0] + 400, 2)
        mouse(spot[0] + 403, 3)
        time.sleep(0.08)
        before = app.js(f"{REAL}({index})")
        mouse(spot[0] - 2, spot[1] - 1)
        mouse(spot[0], spot[1])
        time.sleep(0.12)
        after = app.js(f"{REAL}({index})")
        if before is not None and before == after:
            name = app.js(f"{NAME}({index})")
            if name and "home-desk.quiet" not in name[0]:
                confirmed.append(name)
    return count, confirmed


def reset(app):
    for _ in range(3):
        app.browser.key("Escape")
        time.sleep(0.15)
    app.js("(() => { document.getElementById('hvProbe')?.remove(); try { window.mathVirtualKeyboard && mathVirtualKeyboard.hide(); } catch (e) {} document.getElementById('hvFreeze')?.remove(); })()")


def survey(app):
    app.fresh()
    app.browser.send("DOM.enable")
    app.browser.send("CSS.enable")
    results = []
    for label, opener in SURFACES:
        reset(app)
        try:
            app.js("window.__hvPath = window.__hvPath || S.path")
            app.js(f"Promise.resolve({opener.replace('WRITE', W.replace('S.path', '__hvPath'))}).catch((e) => String(e))")
        except Exception as error:
            results.append((label, None, [], f"could not open: {str(error)[:120]}"))
            continue
        time.sleep(1.4)
        try:
            count, missing = scan(app)
            results.append((label, count, missing, ""))
        except Exception as error:
            results.append((label, None, [], f"scan failed: {str(error)[:120]}"))
    reset(app)
    return results


def write_report(results):
    lines = ["# Interactive elements with no hover change", ""]
    total = sum(len(m) for _, _, m, _ in results)
    scanned = sum(c or 0 for _, c, _, _ in results)
    lines.append(f"{total} of {scanned} scanned elements show no hover change.")
    lines.append("")
    for label, count, missing, note in results:
        lines.append(f"## {label} ({len(missing)} of {count if count is not None else '?'}){' ' + note if note else ''}")
        seen = set()
        for item in missing:
            if not item:
                continue
            key = tuple(item)
            if key in seen:
                continue
            seen.add(key)
            lines.append(f"- `{item[0]}` {item[1]}")
        lines.append("")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    return total, scanned


def test_every_control_shows_a_hover(app):
    results = survey(app)
    total, scanned = write_report(results)
    opened = [label for label, count, _, note in results if count]
    check(len(opened) >= len(SURFACES) - 4, f"most surfaces should open for the scan: {[(l, n) for l, _, _, n in results if n]}")
    limit = int(os.environ.get("HOVER_LIMIT", "0"))
    check(total <= limit, f"{total} of {scanned} controls show no hover change; see {REPORT}")


def test_hover_waits_for_a_moving_cursor(app):
    app.fresh()
    ungated = app.js(r"""(() => {
      const out = [];
      const walk = (rules, href) => [...rules].forEach((r) => {
        if (r.selectorText && r.selectorText.includes(':hover') && !r.selectorText.includes('data-hover-still') && !/::[\w-]+(\([^)]*\))?:hover/.test(r.selectorText)) out.push(href + ' ' + r.selectorText.slice(0, 80));
        if (r.cssRules) walk(r.cssRules, href);
      });
      [...document.styleSheets].forEach((s) => { try { walk(s.cssRules, (s.href || 'inline').split('/').pop().split('?')[0]); } catch (e) {} });
      return out;
    })()""")
    check(not ungated, f"every hover rule should wait for a moving cursor: {ungated[:8]}")
    check(app.js("document.documentElement.hasAttribute('data-hover-still')"), "hover should stay off until the cursor really moves")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 640, "y": 700})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 646, "y": 704})
    app.wait("!document.documentElement.hasAttribute('data-hover-still')", 3, "a real move to wake hover")
    sheet = (Path(__file__).resolve().parent.parent / "hover.css").read_text(encoding="utf-8")
    check("@media (hover: hover)" in sheet and ":where(" in sheet, "the default hover should only apply to real pointers and lose to component rules")


TESTS = [test_hover_waits_for_a_moving_cursor, test_every_control_shows_a_hover]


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
