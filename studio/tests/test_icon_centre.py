import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from hands import click

LIMIT = 0.75
SIZES = {"desk": (1700, 1000, 1.5, False), "laptop": (1280, 720, 1, False), "tablet": (1180, 820, 2, True)}

MEASURE = r"""(() => {
  const W = innerWidth;
  const H = innerHeight;
  const pick = 'button, a[href], [role=button], [role=tab], [role=menuitem], [role=menuitemradio], [role=menuitemcheckbox], [role=option], [role=radio], [role=switch], [role=checkbox], summary, .chip, .card';
  const skip = '.ProseMirror [contenteditable=false] .fb-view, .fb-view, #pages, .pg-sheet, .sheet-peek, .flow-doc, svg, .tk-canvas, .sh-page, .pf-page';
  const thumbs = '.seg-thumb, .mode-thumb, .view-thumb, .fglide, .sheet-glide, .fp-place-glow, .sh-format-mark';
  const cache = new Map();
  const css = (n) => {
    let s = cache.get(n);
    if (!s) {
      s = getComputedStyle(n);
      cache.set(n, s);
    }
    return s;
  };
  const gone = (n) => {
    const s = css(n);
    return s.display === 'none' || s.visibility === 'hidden' || Number(s.opacity) < 0.05;
  };
  const shown = (el) => {
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) if (gone(n)) return false;
    return true;
  };
  const sr = (n) => {
    const s = css(n);
    if (s.clipPath && /^inset\(50%/.test(s.clipPath)) return true;
    if (s.clip && /^rect\(0(px)?,? 0/.test(s.clip)) return true;
    if (s.fontSize === '0px' || s.color === 'rgba(0, 0, 0, 0)') return true;
    const r = n.getBoundingClientRect();
    return r.width <= 1.5 || r.height <= 1.5;
  };
  const box = (r) => ({ l: r.left, t: r.top, r: r.right, b: r.bottom });
  const zoomOf = (n) => {
    let z = 1;
    for (let k = n; k && k.nodeType === 1; k = k.parentElement) z *= parseFloat(css(k).zoom) || 1;
    return z;
  };
  const cut = (b, c) => ({ l: Math.max(b.l, c.l), t: Math.max(b.t, c.t), r: Math.min(b.r, c.r), b: Math.min(b.b, c.b) });
  const union = (list) => (list.length ? { l: Math.min(...list.map((x) => x.l)), t: Math.min(...list.map((x) => x.t)), r: Math.max(...list.map((x) => x.r)), b: Math.max(...list.map((x) => x.b)) } : null);
  const mid = (b) => [(b.l + b.r) / 2, (b.t + b.b) / 2];
  const clipOf = (node, el) => {
    let c = box(el.getBoundingClientRect());
    for (let n = node; n && n !== el; n = n.parentElement) {
      const s = css(n);
      if (/(hidden|clip|auto|scroll)/.test(s.overflowX + s.overflowY)) c = cut(c, box(n.getBoundingClientRect()));
    }
    return c;
  };
  const textParts = (el) => {
    const parts = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (!node.textContent.trim()) continue;
      let hidden = false;
      for (let n = node.parentElement; n && n !== el.parentElement; n = n.parentElement) {
        if (n.namespaceURI === 'http://www.w3.org/2000/svg' || gone(n) || sr(n)) {
          hidden = true;
          break;
        }
      }
      if (hidden) continue;
      const range = document.createRange();
      range.selectNodeContents(node);
      const c = clipOf(node.parentElement, el);
      for (const r of range.getClientRects()) {
        if (r.width <= 1 || r.height <= 1) continue;
        const b = cut(box(r), c);
        if (b.r - b.l > 1 && b.b - b.t > 1) parts.push({ ...b, text: node.textContent.trim(), kind: 'text', host: node.parentElement });
      }
    }
    return parts;
  };
  const geo = (svg) => {
    try {
      const b = svg.getBBox();
      if (!b.width && !b.height) return null;
      const m = svg.getScreenCTM();
      if (!m) return null;
      const stroke = css(svg).stroke !== 'none' ? (parseFloat(svg.getAttribute('stroke-width')) || 0) / 2 : 0;
      const pts = [[b.x - stroke, b.y - stroke], [b.x + b.width + stroke, b.y - stroke], [b.x - stroke, b.y + b.height + stroke], [b.x + b.width + stroke, b.y + b.height + stroke]].map(([x, y]) => new DOMPoint(x, y).matrixTransform(m));
      return { l: Math.min(...pts.map((p) => p.x)), r: Math.max(...pts.map((p) => p.x)), t: Math.min(...pts.map((p) => p.y)), b: Math.max(...pts.map((p) => p.y)) };
    } catch (error) {
      return null;
    }
  };
  const graphicParts = (el, full) => {
    const parts = [];
    for (const n of el.querySelectorAll('svg, img, canvas, span, i, b, em, div')) {
      if (n.namespaceURI === 'http://www.w3.org/2000/svg' && n.tagName.toLowerCase() !== 'svg') continue;
      if (n.parentElement && n.parentElement.closest('svg')) continue;
      if (!shown(n)) continue;
      const r = n.getBoundingClientRect();
      if (r.width < 2 || r.height < 2) continue;
      const tag = n.tagName.toLowerCase();
      if (tag === 'svg') {
        const [mx, my] = mid(box(r));
        const hw = (parseFloat(css(n).width) || r.width) / 2;
        const hh = (parseFloat(css(n).height) || r.height) / 2;
        const scale = zoomOf(n);
        parts.push({ ...(geo(n) || box(r)), kind: 'svg', host: n, lay: { l: mx - hw * scale, r: mx + hw * scale, t: my - hh * scale, b: my + hh * scale } });
        continue;
      }
      if (tag === 'img' || tag === 'canvas') {
        parts.push({ ...box(r), kind: tag, host: n });
        continue;
      }
      if (n.textContent.trim() || n.querySelector('svg, img, canvas')) continue;
      if (r.width * r.height > full * 0.6) continue;
      const s = css(n);
      const paint = (s.backgroundColor !== 'rgba(0, 0, 0, 0)' && s.backgroundColor !== 'transparent') || s.backgroundImage !== 'none' || ['Top', 'Right', 'Bottom', 'Left'].some((side) => parseFloat(s[`border${side}Width`]) > 0 && s[`border${side}Color`] !== 'rgba(0, 0, 0, 0)');
      const b = cut(box(r), clipOf(n.parentElement, el));
      if (paint && b.r - b.l > 1 && b.b - b.t > 1) parts.push({ ...b, kind: 'deco', host: n });
    }
    return parts;
  };
  const desc = (el) => {
    const raw = el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className || '';
    const cls = String(raw).trim().split(/\s+/).filter(Boolean).slice(0, 3).join('.');
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : '');
  };
  const where = (el) => {
    const parts = [];
    for (let n = el; n && n !== document.body && parts.length < 4; n = n.parentElement) parts.unshift(desc(n));
    return parts.join(' > ');
  };
  const centred = (el, s) => {
    if (/flex/.test(s.display)) {
      if (s.flexDirection.startsWith('column')) return s.alignItems === 'center';
      return /center|space-around|space-evenly/.test(s.justifyContent);
    }
    if (/grid/.test(s.display)) return /center/.test(s.justifyItems + ' ' + s.justifyContent);
    return s.textAlign === 'center';
  };
  const rows = (parts) => {
    const sorted = [...parts].sort((a, b) => a.t - b.t);
    const groups = [];
    for (const p of sorted) {
      const g = groups.find((x) => Math.min(x.b, p.b) - Math.max(x.t, p.t) > Math.min(x.b - x.t, p.b - p.t) * 0.5);
      if (g) {
        g.t = Math.min(g.t, p.t);
        g.b = Math.max(g.b, p.b);
        g.items.push(p);
      } else groups.push({ t: p.t, b: p.b, items: [p] });
    }
    return groups;
  };
  const r2 = (v) => Math.round(v * 100) / 100;
  const out = [];
  const seen = new Set();
  for (const el of document.querySelectorAll(pick)) {
    if (seen.has(el)) continue;
    if (el.closest('[hidden], [inert], .leaving')) continue;
    if (el.closest(skip)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 8 || r.height < 8) continue;
    const cx = r.left + r.width / 2;
    const cy = r.top + r.height / 2;
    if (cx < 0 || cy < 0 || cx >= W || cy >= H) continue;
    if (!shown(el)) continue;
    const hit = document.elementFromPoint(Math.min(W - 1, Math.max(0, cx)), Math.min(H - 1, Math.max(0, cy)));
    if (!hit || !(hit === el || el.contains(hit) || hit.contains(el))) continue;
    seen.add(el);
    for (const inner of el.querySelectorAll(pick)) seen.add(inner);
    const s = css(el);
    const texts = textParts(el);
    const graphics = graphicParts(el, r.width * r.height);
    const all = [...texts, ...graphics];
    if (!all.length) continue;
    const words = texts.map((t) => t.text).join(' ');
    let kind;
    if (!texts.length) kind = 'icon';
    else if (!graphics.length && words.length <= 2 && !/[\p{L}\p{N}]/u.test(words)) kind = 'glyph';
    else kind = 'label';
    const lines = rows(all);
    const tall = r.height > 72 || lines.length > 2;
    if (kind === 'label' && tall) continue;
    const item = { kind, name: (el.getAttribute('aria-label') || el.title || el.textContent || '').trim().replace(/\s+/g, ' ').slice(0, 28), path: where(el), x: r2(r.left), y: r2(r.top), w: r2(r.width), h: r2(r.height), dx: 0, dy: 0, axis: '' };
    let ink;
    if (kind === 'glyph') {
      const t = texts[0];
      const fs = css(t.host);
      const z = zoomOf(t.host);
      const ctx = document.createElement('canvas').getContext('2d');
      ctx.font = `${fs.fontStyle} ${fs.fontWeight} ${parseFloat(fs.fontSize) * z}px ${fs.fontFamily}`;
      const m = ctx.measureText(t.text);
      const base = t.t + m.fontBoundingBoxAscent;
      ink = { l: t.l - m.actualBoundingBoxLeft, r: t.l + m.actualBoundingBoxRight, t: base - m.actualBoundingBoxAscent, b: base + m.actualBoundingBoxDescent };
      const [gx, gy] = mid(ink);
      item.dx = r2(gx - cx);
      item.dy = r2(gy - cy);
      item.axis = 'xy';
    } else if (kind === 'icon') {
      const marks = graphics.filter((p) => p.kind !== 'deco');
      if (marks.length > 1) {
        ink = union(all.map((p) => {
          if (p.kind !== 'svg') return p;
          let well = p.host;
          while (well.parentElement && well.parentElement !== el && well.parentElement.children.length === 1 && !well.parentElement.textContent.trim()) well = well.parentElement;
          return well === p.host ? p.lay : box(well.getBoundingClientRect());
        }));
      } else ink = union(all);
      const [gx, gy] = mid(ink);
      item.dx = r2(gx - cx);
      item.dy = r2(gy - cy);
      item.axis = 'xy';
    } else {
      const laid = all.map((p) => p.lay || p);
      const group = union(laid);
      if (lines.length === 1) {
        const tb = union(texts);
        const gb = union(graphics.map((p) => p.lay || p));
        const ty = mid(tb)[1] - cy;
        const gy = gb ? mid(gb)[1] - cy : 0;
        item.dy = r2(Math.abs(ty) >= Math.abs(gy) ? ty : gy);
        item.ty = r2(ty);
        if (gb) item.gy = r2(gy);
      } else item.dy = r2(mid(group)[1] - cy);
      item.axis = 'y';
      const pad = (parseFloat(s.paddingLeft) + parseFloat(s.paddingRight) + parseFloat(s.borderLeftWidth) + parseFloat(s.borderRightWidth)) * zoomOf(el);
      const room = r.width - pad - (group.r - group.l);
      if (centred(el, s) && room > 1) {
        item.dx = r2(mid(group)[0] - cx);
        item.axis = 'xy';
      }
    }
    item.off = r2(Math.max(Math.abs(item.dx), Math.abs(item.dy)));
    item.css = [s.display, s.flexDirection, s.alignItems, s.justifyContent, s.textAlign, s.padding, s.lineHeight, [s.borderTopWidth, s.borderRightWidth, s.borderBottomWidth, s.borderLeftWidth].join(' ')].join(' | ');
    const svg = el.querySelector('svg');
    if (svg) {
      const ss = css(svg);
      item.svg = [ss.display, ss.verticalAlign, ss.position, ss.transform !== 'none' ? ss.transform : '', ss.margin, desc(svg.parentElement)].join(' | ');
    }
    item.lh = [...new Set(texts.map((p) => `${desc(p.host)}:${css(p.host).lineHeight}`))].slice(0, 3);
    item.parts = all.map((p) => `${p.kind}${p.kind === 'text' ? ':' + p.text.slice(0, 10) : ''} ${r2(p.l)},${r2(p.t)} ${r2(p.r - p.l)}x${r2(p.b - p.t)}`).slice(0, 5);
    out.push(item);
  }
  const pills = [];
  for (const thumb of document.querySelectorAll(thumbs)) {
    if (thumb.closest('[hidden], .leaving') || !shown(thumb)) continue;
    const r = thumb.getBoundingClientRect();
    if (r.width < 4 || r.height < 4) continue;
    const host = thumb.parentElement;
    const cells = [...host.children].filter((c) => c !== thumb && c.matches('button, a, [role=tab], [role=radio], [role=option], .list-row, .fp-place'));
    const on = cells.find((c) => c.matches('.on, .sel, .active, .current, .checked, [aria-pressed=true], [aria-selected=true], [aria-checked=true], [aria-current]:not([aria-current=false])'));
    if (!on || !shown(on)) continue;
    const c = on.getBoundingClientRect();
    if (c.width < 4) continue;
    const d = { l: r.left - c.left, t: r.top - c.top, r: r.right - c.right, b: r.bottom - c.bottom };
    pills.push({ kind: 'pill', name: (on.getAttribute('aria-label') || on.title || on.textContent || '').trim().slice(0, 28), path: where(thumb), cell: where(on), d: Object.fromEntries(Object.entries(d).map(([k, v]) => [k, r2(v)])), dx: r2((d.l + d.r) / 2), dy: r2((d.t + d.b) / 2), off: r2(Math.max(...Object.values(d).map(Math.abs))) });
  }
  for (const grid of document.querySelectorAll('.cards')) {
    if (grid.closest('[hidden], .leaving') || !shown(grid)) continue;
    const s = getComputedStyle(grid, '::after');
    const on = grid.querySelector(':scope > .card.on');
    if (!on || s.content === 'none' || s.position !== 'absolute' || s.display === 'none') continue;
    const g = grid.getBoundingClientRect();
    const z = zoomOf(grid);
    const l = g.left + grid.clientLeft * z + parseFloat(s.left) * z;
    const t = g.top + grid.clientTop * z + parseFloat(s.top) * z;
    const r = { left: l, top: t, right: l + parseFloat(s.width) * z, bottom: t + parseFloat(s.height) * z };
    const c = on.getBoundingClientRect();
    if (c.width < 4 || c.top > H || c.bottom < 0) continue;
    const d = { l: r.left - c.left, t: r.top - c.top, r: r.right - c.right, b: r.bottom - c.bottom };
    pills.push({ kind: 'pill', name: (on.title || on.textContent || '').trim().slice(0, 28), path: where(grid) + '::after', cell: where(on), d: Object.fromEntries(Object.entries(d).map(([k, v]) => [k, r2(v)])), dx: r2((d.l + d.r) / 2), dy: r2((d.t + d.b) / 2), off: r2(Math.max(...Object.values(d).map(Math.abs))) });
  }
  return { items: out, pills };
})()"""

SETTLE = "!document.getAnimations().some((anim) => anim.playState === 'running' && Number.isFinite(anim.effect.getComputedTiming().endTime))"

CLOSE = """(() => {
  const run = (fn) => { try { fn(); } catch (error) {} };
  run(() => closeMenu());
  run(() => flowPopClose());
  run(() => { const p = document.getElementById('palette'); if (p && !p.hidden) conceal(p, true); });
  run(() => { const a = document.getElementById('appearance'); if (a && !a.hidden) conceal(a, true); });
  run(() => { if (SRC.root) closeSourceLookup(); });
  run(() => { if (S.settingsOpen) closeSettings(); });
  run(() => { if (S.panel) closePanel(); });
  run(() => { if (HIST.root) closeHistory(); });
  run(() => { if (CHECK.open) checkClose(); });
  run(() => { if (FV.node) filesClose(true); });
  run(() => { if (modeNow() === 'proof') closeProof(); });
  run(() => { if (modeNow() !== 'write') modeSet('write'); });
  return 0;
})()"""

SCROLLERS = """((sel) => {
  window.__scan = [];
  for (const root of document.querySelectorAll(sel)) for (const n of [root, ...root.querySelectorAll('*')]) {
    const s = getComputedStyle(n);
    if (/(auto|scroll)/.test(s.overflowY) && n.scrollHeight > n.clientHeight + 8 && n.clientHeight > 60) window.__scan.push(n);
  }
  return window.__scan.length;
})"""

STEP = """((first) => {
  let moved = false;
  for (const n of window.__scan || []) {
    const before = n.scrollTop;
    n.scrollTop = first ? 0 : before + n.clientHeight * 0.7;
    if (Math.abs(n.scrollTop - before) > 1) moved = true;
  }
  return moved;
})"""

PICK_BLOCK = """((kind) => {
  let at = null;
  FLOW.editor.state.doc.forEach((n, p) => {
    const d = FLOW.editor.view.nodeDOM(p);
    if (at === null && d && d.nodeType === 1 && (d.matches(`.fb[data-kind=${kind}]`) || d.querySelector(`.fb[data-kind=${kind}]`))) at = p;
  });
  if (at === null) return false;
  FLOW.editor.view.nodeDOM(at).scrollIntoView({ block: 'center' });
  FLOW.editor.chain().setNodeSelection(at).run();
  flowSelectionChanged(true);
  return true;
})"""

CALLOUT = """(() => {
  const p = document.querySelector('.fc-v .fcall-body p') || document.querySelectorAll('.flow-doc > p')[2];
  p.scrollIntoView({ block: 'center' });
  const r = p.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + Math.min(12, r.height / 2)];
})()"""

GRID_PILL = """(() => {
  const grid = document.querySelector('#panel .srcs-view .cards, #panel .rowsview .cards');
  if (!grid) return null;
  const s = getComputedStyle(grid, '::after');
  const g = grid.getBoundingClientRect();
  let z = 1;
  for (let n = grid; n; n = n.parentElement) z *= parseFloat(getComputedStyle(n).zoom) || 1;
  const box = (r) => [r.left, r.top, r.width, r.height].map((v) => Math.round(v * 100) / 100);
  const on = grid.querySelector(':scope > .card.on');
  return {
    pill: [g.left + parseFloat(s.left) * z, g.top + parseFloat(s.top) * z, parseFloat(s.width) * z, parseFloat(s.height) * z].map((v) => Math.round(v * 100) / 100),
    cell: on ? box(on.getBoundingClientRect()) : null,
    label: on ? on.textContent.trim() : null,
    cells: [...grid.querySelectorAll(':scope > .card')].map((c) => box(c.getBoundingClientRect())),
    labels: [...grid.querySelectorAll(':scope > .card')].map((c) => c.textContent.trim()),
  };
})()"""

RECORD = """((ms) => {
  const grid = document.querySelector('#panel .srcs-view .cards, #panel .rowsview .cards');
  window.__frames = [];
  const t0 = performance.now();
  const step = () => {
    const live = document.querySelector('#panel .srcs-view .cards, #panel .rowsview .cards') || grid;
    const s = getComputedStyle(live, '::after');
    window.__frames.push([performance.now() - t0, parseFloat(s.left), parseFloat(s.top), parseFloat(s.width), parseFloat(s.height)]);
    if (performance.now() - t0 < ms) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
  return 0;
})"""


def settle(app, wait=0.5):
    time.sleep(wait)
    try:
        app.wait(SETTLE, 8, "animations to finish")
    except AssertionError:
        pass
    time.sleep(0.25)


def measure(app, scan=None):
    found = {}
    pills = {}

    def take():
        data = app.js(MEASURE)
        for item in data["items"]:
            key = (item["path"], item["name"])
            if key not in found or item["off"] > found[key]["off"]:
                found[key] = item
        for item in data["pills"]:
            key = (item["path"], item["name"])
            if key not in pills or item["off"] > pills[key]["off"]:
                pills[key] = item

    take()
    if scan and app.js(f"{SCROLLERS}({json.dumps(scan)})"):
        for _ in range(12):
            if not app.js(f"{STEP}(false)"):
                break
            time.sleep(0.35)
            take()
        app.js(f"{STEP}(true)")
    return list(found.values()), list(pills.values())


def open_block(app, kind):
    app.js("(() => { if (S.panel) closePanel(); return 0; })()")
    time.sleep(0.4)
    check(app.js(f"{PICK_BLOCK}({json.dumps(kind)})"), f"no {kind} block in the demo essay")
    app.wait("!!S.panel && !!document.querySelector('#panel .panel-body')", 10, f"the {kind} panel")
    settle(app, 1.2)


def add_map(app):
    if app.js("!!document.querySelector('.fb[data-kind=map]')"):
        return
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertBlocks([':::map', 'focus: Egypt', 'point: Cairo | Cairo', 'caption: Map caption.', ':::'], 'map'); 0")
    app.wait("!!document.querySelector('.fb[data-kind=map]')", 10, "the map block")
    time.sleep(1)


def write(app):
    app.caret_to_paragraph("Newcomen")
    settle(app, 0.8)


def block(app):
    app.js(CALLOUT)
    time.sleep(0.5)
    x, y = app.js(CALLOUT)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    app.browser.click(x, y)
    settle(app, 0.8)


def press(app, css):
    click(app, f"document.querySelector({json.dumps(css)})")
    settle(app, 0.8)


def mousedown(app, css):
    app.js(f"document.querySelector({json.dumps(css)}).dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true, cancelable: true }})); 0")
    settle(app, 0.8)


def run(app, code, wait=1.2, ready=None):
    app.js(f"{code}; 0")
    if ready:
        app.wait(ready, 15, code)
    settle(app, wait)


def home(app):
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20, "home")
    settle(app, 1.5)
    app.js("(() => { S.showAll = true; showStart(S.startState); return 0; })()")
    settle(app, 1.5)


def mode(app, name):
    app.js(f"modeSet('{name}'); 0")
    app.wait(f"modeNow() === '{name}' && !MODE.pending", 25, f"the {name} mode")
    settle(app, 1.5)


def block_menu(app):
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'paragraph' && n.textContent.startsWith('Newcomen')) at = p; }); flowBlockMenu(at, FLOW.editor.view.nodeDOM(at)); return 0; })()")
    settle(app, 0.8)


STATES = [
    ("write", write, None),
    ("block", block, None),
    ("style menu", lambda app: (write(app), press(app, "#fbar .fpick.style")), ".fmenu, .fpop, .menu"),
    ("more menu", lambda app: (write(app), press(app, "#fbar .fbtn.more")), ".fmenu, .fpop, .menu"),
    ("highlight colours", lambda app: (write(app), press(app, "#fbar .fmark .fcaret")), None),
    ("block menu", block_menu, ".fmenu, .fpop, .menu"),
    ("design menu", lambda app: mousedown(app, "#designBtn"), None),
    ("export menu", lambda app: press(app, "#exportMore"), None),
    ("zoom menu", lambda app: press(app, "#zoomHolder .drop"), None),
    ("colours", lambda app: run(app, "openColours(document.getElementById('designBtn'))", 1), "#appearance"),
    ("insert", lambda app: (write(app), press(app, "#fbar .fpick.addmenu")), "#palette"),
    ("figure panel", lambda app: open_block(app, "figure"), "#panel"),
    ("table panel", lambda app: open_block(app, "table"), "#panel"),
    ("chart panel", lambda app: open_block(app, "chart"), "#panel"),
    ("map panel", lambda app: (add_map(app), open_block(app, "map")), "#panel"),
    ("sources panel", lambda app: open_block(app, "sources"), "#panel"),
    ("references panel", lambda app: open_block(app, "bibliography"), "#panel"),
    ("add source", lambda app: run(app, "openSourceLookup()", 1), ".src-back, .src-box"),
    ("settings", lambda app: run(app, "openSettings('appearance')"), "#panel"),
    ("page settings", lambda app: run(app, "openSettings('page')"), "#panel"),
    ("files", lambda app: run(app, "openFiles()", 1.2, "!!document.querySelector('.fp-place.list-row.on')"), ".fv-back, .fp-sheet"),
    ("check", lambda app: run(app, "checkOpen()", 2.5), "#checkSheet"),
    ("history", lambda app: run(app, "openHistory()", 1.2, "!!document.querySelector('#history .hv-row.on')"), "#history"),
    ("think", lambda app: mode(app, "think"), None),
    ("shape", lambda app: mode(app, "shape"), None),
    ("proof", lambda app: mode(app, "proof"), None),
    ("home", home, None),
]


def screen(app, size):
    width, height, scale, touch = SIZES[size]
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": touch, "maxTouchPoints": 5 if touch else 1})
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})


def desk(app):
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 1})
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


def survey(app, size="desk", theme=None, only=None):
    screen(app, size)
    app.fresh()
    was = app.js("UI.theme")
    if theme:
        app.js(f"UI.theme = {json.dumps(theme)}; applyAppearance(); 0")
    settle(app, 1.2)
    result = {}
    try:
        for name, enter, scan in STATES:
            if only and name not in only:
                continue
            try:
                enter(app)
                items, pills = measure(app, scan)
                result[name] = {"items": items, "pills": pills}
            except Exception as error:
                result[name] = {"error": str(error)[:300], "items": [], "pills": []}
            app.js(CLOSE)
            settle(app, 0.8)
            if name in ("think", "shape", "proof"):
                app.wait("modeNow() === 'write' && !MODE.pending", 20, "write mode again")
                settle(app, 1)
    finally:
        app.js(f"UI.theme = {json.dumps(was)}; applyAppearance(); 0")
        desk(app)
    return result


def misses(result, tag):
    out = []
    for state, data in result.items():
        if data.get("error"):
            out.append(f"{tag} / {state}: could not open ({data['error']})")
        for item in data["items"] + data["pills"]:
            if item["off"] > LIMIT:
                where = item["path"].split(" > ")[-1]
                if item["kind"] == "pill":
                    out.append(f"{tag} / {state}: {item['kind']} {where} on {item['name']!r} is off its cell by {item['d']}")
                else:
                    out.append(f"{tag} / {state}: {item['kind']} {where} {item['name']!r} is off centre by {item['dx']}, {item['dy']} px")
    return out


def centred_everywhere(app, size, theme=None):
    found = misses(survey(app, size, theme), f"{size}{' ' + theme if theme else ''}")
    check(not found, f"{len(found)} controls are not centred:\n        " + "\n        ".join(found))


def test_controls_are_centred_on_the_desk(app):
    centred_everywhere(app, "desk")


def test_controls_are_centred_on_a_laptop(app):
    centred_everywhere(app, "laptop")


def test_controls_are_centred_on_a_tablet(app):
    centred_everywhere(app, "tablet")


def test_controls_are_centred_in_light_graphite_and_high_contrast(app):
    found = []
    for theme in ("light", "dark", "contrast"):
        found += misses(survey(app, "desk", theme), f"desk {theme}")
    check(not found, f"{len(found)} controls are not centred:\n        " + "\n        ".join(found))


def test_the_citation_pill_glides_to_its_cell(app):
    screen(app, "desk")
    app.fresh()
    try:
        open_block(app, "sources")
        app.js("(() => { const g = document.querySelector('#panel .cards'); g && g.scrollIntoView({ block: 'center' }); return 0; })()")
        settle(app, 0.8)
        start = app.js(GRID_PILL)
        check(start and start["cell"], f"the citation style grid should have a chosen cell: {start}")
        check(max(abs(a - b) for a, b in zip(start["pill"], start["cell"])) <= LIMIT, f"the pill should rest on the chosen cell: {start['pill']} vs {start['cell']}")
        far = max(range(len(start["cells"])), key=lambda n: abs(start["cells"][n][0] - start["cell"][0]) + abs(start["cells"][n][1] - start["cell"][1]))
        label = start["labels"][far]
        app.js(f"{RECORD}(900)")
        click(app, f"[...document.querySelectorAll('#panel .cards > .card')].find((c) => c.textContent.trim() === {json.dumps(label)})")
        time.sleep(1.4)
        frames = app.js("window.__frames")
        end = app.js(GRID_PILL)
        check(end["label"] == label, f"{label} should be the chosen style: {end}")
        xs = [f[1] for f in frames]
        ys = [f[2] for f in frames]
        x0, x1, y0, y1 = xs[0], xs[-1], ys[0], ys[-1]
        check(abs(x1 - x0) > 20 and abs(y1 - y0) > 20, f"the pill should travel across and down to {label}: {frames[0]} -> {frames[-1]}")
        between = [f for f in frames if min(x0, x1) + 2 < f[1] < max(x0, x1) - 2 and min(y0, y1) + 2 < f[2] < max(y0, y1) - 2]
        check(len(between) >= 5, f"the pill should glide over several frames, not jump: {len(between)} frames in between ({[[round(v, 1) for v in f] for f in frames[:12]]})")
        steps = [max(abs(b[1] - a[1]) / max(1, abs(x1 - x0)), abs(b[2] - a[2]) / max(1, abs(y1 - y0))) for a, b in zip(frames, frames[1:])]
        check(max(steps) < 0.6, f"the pill should not leap most of the way in one frame: {max(steps):.2f}")
        check(max(abs(a - b) for a, b in zip(end["pill"], end["cell"])) <= LIMIT, f"the pill should end exactly on {label}: {end['pill']} vs {end['cell']}")
    finally:
        try:
            app.js("setCitationStyle('apa'); 0")
            time.sleep(0.8)
        finally:
            desk(app)


TESTS = [
    test_controls_are_centred_on_the_desk,
    test_controls_are_centred_on_a_laptop,
    test_controls_are_centred_on_a_tablet,
    test_controls_are_centred_in_light_graphite_and_high_contrast,
    test_the_citation_pill_glides_to_its_cell,
]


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
