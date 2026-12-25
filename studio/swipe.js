const SWIPE = { NS: 'http://www.w3.org/2000/svg', R: 4.5, K: 0.5523, flow: null, card: null, cardQueued: false };

function swipeStill() {
  return matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function swipeMake(layer) {
  const svg = document.createElementNS(SWIPE.NS, 'svg');
  svg.setAttribute('class', 'swipe');
  svg.setAttribute('aria-hidden', 'true');
  const path = document.createElementNS(SWIPE.NS, 'path');
  svg.append(path);
  layer.append(svg);
  return { layer, svg, path, lines: [], frame: 0, hide: 0, queued: false, moved: false, anchor: null, top: 0 };
}

function swipeOrigin(layer) {
  const box = layer.getBoundingClientRect();
  const k = layer.offsetWidth ? box.width / layer.offsetWidth : 0;
  return k > 0 && Number.isFinite(k) ? { x: box.left, y: box.top, k } : null;
}

function swipeLocal(rect, origin, block, rtl) {
  return {
    l: (rect.left - origin.x) / origin.k,
    r: (rect.right - origin.x) / origin.k,
    t: (rect.top - origin.y) / origin.k,
    b: (rect.bottom - origin.y) / origin.k,
    block,
    rtl,
  };
}

function swipeRects(root, range) {
  const out = [];
  const piece = document.createRange();
  const whole = document.createRange();
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
    acceptNode: (node) => {
      if (node.nodeType === Node.TEXT_NODE) return NodeFilter.FILTER_ACCEPT;
      const el = node;
      if (el.classList.contains('pg-gap')) return NodeFilter.FILTER_REJECT;
      if (el !== root && el.contentEditable === 'false') {
        whole.selectNode(el);
        if (range.compareBoundaryPoints(Range.START_TO_START, whole) <= 0 && range.compareBoundaryPoints(Range.END_TO_END, whole) >= 0) {
          for (const rect of el.getClientRects()) if (rect.width > 0.3 && rect.height > 0.3) out.push(rect);
        }
        return NodeFilter.FILTER_REJECT;
      }
      return NodeFilter.FILTER_SKIP;
    },
  });
  let node = walker.nextNode();
  while (node) {
    if (range.intersectsNode(node)) {
      const size = node.length;
      const from = node === range.startContainer ? range.startOffset : 0;
      const to = node === range.endContainer ? range.endOffset : size;
      if (to > from) {
        piece.setStart(node, from);
        piece.setEnd(node, to);
        for (const rect of piece.getClientRects()) if (rect.width > 0.3 && rect.height > 0.3) out.push(rect);
      }
    }
    node = walker.nextNode();
  }
  return out;
}

function swipeLines(rects, pad = 1.5, whole = null, near = null) {
  const lines = [];
  rects.sort((a, b) => a.t - b.t || a.l - b.l).forEach((rect) => {
    const tall = rect.b - rect.t;
    const line = lines.find((item) => Math.min(item.b, rect.b) - Math.max(item.t, rect.t) > Math.min(tall, item.b - item.t) * 0.5);
    if (!line) {
      lines.push({ ...rect, parts: [[rect.l, rect.r]] });
      return;
    }
    line.l = Math.min(line.l, rect.l);
    line.r = Math.max(line.r, rect.r);
    line.parts.push([rect.l, rect.r]);
    if (tall > line.b - line.t) {
      line.t = rect.t;
      line.b = rect.b;
    }
  });
  let all = null;
  const covered = (line, l, r) => {
    if (!whole) return false;
    all = all || whole();
    return all.some((rect) => Math.min(rect.b, line.b) - Math.max(rect.t, line.t) > (line.b - line.t) * 0.5 && Math.min(rect.r, r) - Math.max(rect.l, l) > 0.5);
  };
  const out = [];
  lines.forEach(({ parts, ...line }) => {
    const spans = [];
    parts.sort((a, b) => a[0] - b[0]).forEach(([l, r]) => {
      const last = spans[spans.length - 1];
      if (last && (l - last[1] < 1 || !covered(line, last[1], l))) last[1] = Math.max(last[1], r);
      else spans.push([l, r]);
    });
    spans.forEach(([l, r]) => {
      const mid = (line.t + line.b) / 2;
      const room = (x, side) => {
        const glyph = near && near(x + side * 0.4, mid, spans.length === 1);
        if (!glyph) return pad;
        const centre = (glyph.l + glyph.r) / 2;
        const gap = side > 0 ? centre - x : x - centre;
        return gap > 0 ? Math.max(0, Math.min(pad, gap - 0.35)) : pad;
      };
      out.push({ ...line, l: l - room(l, -1), r: r + room(r, 1), h: line.b - line.t });
    });
  });
  return out;
}

function swipeNear(origin) {
  return (x, y) => {
    const cx = origin.x + x * origin.k;
    const cy = origin.y + y * origin.k;
    let node = null;
    let offset = 0;
    if (document.caretPositionFromPoint) {
      const at = document.caretPositionFromPoint(cx, cy);
      if (at) ({ offsetNode: node, offset } = at);
    } else if (document.caretRangeFromPoint) {
      const at = document.caretRangeFromPoint(cx, cy);
      if (at) ({ startContainer: node, startOffset: offset } = at);
    }
    if (!node || node.nodeType !== Node.TEXT_NODE) return null;
    const range = document.createRange();
    for (const at of [offset - 1, offset]) {
      if (at < 0 || at >= node.length || /\s/.test(node.data[at])) continue;
      range.setStart(node, at);
      range.setEnd(node, at + 1);
      for (const box of range.getClientRects()) {
        if (box.width > 0.2 && cx >= box.left - 0.5 && cx <= box.right + 0.5 && cy >= box.top && cy <= box.bottom) {
          return { l: (box.left - origin.x) / origin.k, r: (box.right - origin.x) / origin.k };
        }
      }
    }
    return null;
  };
}

function swipeNearKept(ink, origin, doc, anchor) {
  const near = swipeNear(origin);
  const tall = ink.layer.offsetHeight;
  const kept = ink.glyphs;
  if (!kept || kept.doc !== doc || kept.anchor !== anchor || kept.tall !== tall) ink.glyphs = { doc, anchor, tall, found: new Map() };
  const { found } = ink.glyphs;
  return (x, y) => {
    const spot = `${x.toFixed(1)}|${y.toFixed(1)}`;
    if (!found.has(spot)) found.set(spot, near(x, y));
    return found.get(spot);
  };
}

const SWIPE_BIDI = /[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufefc]/;

function swipeBeside(view, node, start, a, b, origin, slow) {
  const { doc } = view.state;
  const before = a > start ? doc.resolve(a).nodeBefore : null;
  const after = b < start + node.content.size ? doc.resolve(b).nodeAfter : null;
  if ((before && !before.isText) || (after && !after.isText) || SWIPE_BIDI.test(node.textContent)) return slow;
  const glyph = (pos, side) => {
    const { node: text, offset } = view.domAtPos(pos, side);
    const at = side < 0 ? offset - 1 : offset;
    if (text.nodeType !== Node.TEXT_NODE || at < 0 || at >= text.length || /\s/.test(text.data[at])) return [];
    const range = document.createRange();
    range.setStart(text, at);
    range.setEnd(text, at + 1);
    return [...range.getClientRects()].filter((box) => box.width > 0.2);
  };
  let boxes = null;
  return (x, y, alone) => {
    if (!alone) return slow(x, y);
    boxes = boxes || [...(before ? glyph(a, -1) : []), ...(after ? glyph(b, 1) : [])];
    const cx = origin.x + x * origin.k;
    const cy = origin.y + y * origin.k;
    const box = boxes.find((item) => cx >= item.left - 0.5 && cx <= item.right + 0.5 && cy >= item.top && cy <= item.bottom);
    return box ? { l: (box.left - origin.x) / origin.k, r: (box.right - origin.x) / origin.k } : null;
  };
}

function swipeWhole(el, origin, block, rtl) {
  const range = document.createRange();
  range.selectNodeContents(el);
  return swipeRects(el, range).map((rect) => swipeLocal(rect, origin, block, rtl));
}

function swipeEdge(line, forward) {
  const start = line.rtl ? line.r1 : line.l1;
  const end = line.rtl ? line.l1 : line.r1;
  return forward ? start : end;
}

function swipeSet(ink, goals, how) {
  const now = performance.now();
  const still = swipeStill();
  clearTimeout(ink.hide);
  if (how.fresh) ink.lines = [];
  const left = new Set(ink.lines);
  const order = how.forward ? goals : [...goals].reverse();
  let born = 0;
  order.forEach((goal) => {
    const mid = (goal.t + goal.b) / 2;
    const line = ink.lines.find((item) => left.has(item) && item.block === goal.block && Math.abs((item.t + item.b) / 2 - mid) < Math.min(item.h, goal.h) * 0.5);
    if (line) {
      left.delete(line);
      Object.assign(line, { t: goal.t, b: goal.b, h: goal.h, rtl: goal.rtl, l0: line.l, r0: line.r, l1: goal.l, r1: goal.r, at: now, delay: 0, dur: still || !how.moved ? 1 : 110, dying: false });
      if (still) Object.assign(line, { l: goal.l, r: goal.r });
      return;
    }
    const made = { block: goal.block, rtl: goal.rtl, t: goal.t, b: goal.b, h: goal.h, l1: goal.l, r1: goal.r, at: now, delay: 0, dur: 1, dying: false };
    const edge = swipeEdge(made, how.forward);
    if (still || !how.moved) Object.assign(made, { l0: goal.l, r0: goal.r });
    else Object.assign(made, { l0: edge, r0: edge, dur: how.fresh ? 200 : 110, delay: how.fresh ? Math.min(born, 8) * 16 : 0 });
    made.l = made.l0;
    made.r = made.r0;
    born += 1;
    ink.lines.push(made);
  });
  left.forEach((line) => {
    if (still || !how.moved) {
      ink.lines.splice(ink.lines.indexOf(line), 1);
      return;
    }
    const edge = swipeEdge({ rtl: line.rtl, l1: line.l, r1: line.r }, how.forward);
    Object.assign(line, { l0: line.l, r0: line.r, l1: edge, r1: edge, at: now, delay: 0, dur: 100, dying: true });
  });
  ink.svg.classList.add('on');
  swipeRun(ink);
}

function swipeHide(ink) {
  ink.anchor = null;
  if (!ink.svg.classList.contains('on')) return;
  ink.svg.classList.remove('on');
  clearTimeout(ink.hide);
  const clear = () => {
    if (ink.svg.classList.contains('on')) return;
    cancelAnimationFrame(ink.frame);
    ink.frame = 0;
    ink.lines = [];
    ink.path.removeAttribute('d');
  };
  if (swipeStill()) clear();
  else ink.hide = setTimeout(clear, 160);
}

function swipeRun(ink) {
  if (ink.frame) return;
  const step = (now) => {
    ink.frame = 0;
    let busy = false;
    ink.lines = ink.lines.filter((line) => {
      const p = Math.min(1, Math.max(0, (now - line.at - line.delay) / line.dur));
      const e = 1 - (1 - p) ** 3;
      line.l = line.l0 + (line.l1 - line.l0) * e;
      line.r = line.r0 + (line.r1 - line.r0) * e;
      if (p < 1) busy = true;
      return !(line.dying && p >= 1);
    });
    swipeDraw(ink);
    if (busy) ink.frame = requestAnimationFrame(step);
  };
  ink.frame = requestAnimationFrame(step);
}

function swipeDraw(ink) {
  const lines = ink.lines.filter((line) => line.r - line.l > 0.5).sort((a, b) => a.t - b.t || a.l - b.l);
  const boxes = lines.map((line) => ({ l: line.l, r: line.r, t: line.t, b: line.b, h: line.h, block: line.block, top: line.t - line.h * 0.14, bot: line.b + line.h * 0.14 }));
  for (let i = 1; i < boxes.length; i += 1) {
    const up = boxes[i - 1];
    const down = boxes[i];
    const gap = down.t - up.b;
    const tall = Math.max(up.h, down.h);
    if (gap > -tall * 0.5 && gap < tall * (up.block === down.block ? 1.6 : 0.45)) {
      const meet = (up.b + down.t) / 2;
      up.bot = meet;
      down.top = meet;
    }
  }
  const runs = [];
  boxes.forEach((box) => {
    const run = runs[runs.length - 1];
    const last = run && run[run.length - 1];
    if (last && Math.abs(last.bot - box.top) < 0.5 && Math.min(last.r, box.r) - Math.max(last.l, box.l) > 1) run.push(box);
    else runs.push([box]);
  });
  ink.path.setAttribute('d', runs.map(swipeShape).join(''));
}

function swipeShape(boxes) {
  const run = boxes.map((box) => ({ ...box }));
  for (let i = 1; i < run.length; i += 1) {
    if (Math.abs(run[i].r - run[i - 1].r) < 0.75) run[i].r = run[i - 1].r;
    if (Math.abs(run[i].l - run[i - 1].l) < 0.75) run[i].l = run[i - 1].l;
  }
  const raw = [];
  run.forEach((box) => raw.push([box.r, box.top], [box.r, box.bot]));
  [...run].reverse().forEach((box) => raw.push([box.l, box.bot], [box.l, box.top]));
  let points = raw.filter((p, i) => {
    const q = raw[(i + raw.length - 1) % raw.length];
    return Math.abs(p[0] - q[0]) > 0.01 || Math.abs(p[1] - q[1]) > 0.01;
  });
  points = points.filter((p, i) => {
    const a = points[(i + points.length - 1) % points.length];
    const c = points[(i + 1) % points.length];
    return !((Math.abs(a[0] - p[0]) < 0.01 && Math.abs(c[0] - p[0]) < 0.01) || (Math.abs(a[1] - p[1]) < 0.01 && Math.abs(c[1] - p[1]) < 0.01));
  });
  const n = points.length;
  if (n < 3) return '';
  const f = (value) => Math.round(value * 100) / 100;
  const corners = points.map((p, i) => {
    const a = points[(i + n - 1) % n];
    const c = points[(i + 1) % n];
    const before = Math.hypot(a[0] - p[0], a[1] - p[1]);
    const after = Math.hypot(c[0] - p[0], c[1] - p[1]);
    const r = Math.min(SWIPE.R, before / 2, after / 2);
    const s = [p[0] + ((a[0] - p[0]) / before) * r, p[1] + ((a[1] - p[1]) / before) * r];
    const e = [p[0] + ((c[0] - p[0]) / after) * r, p[1] + ((c[1] - p[1]) / after) * r];
    return { p, s, e };
  });
  const k = SWIPE.K;
  let d = `M${f(corners[0].e[0])} ${f(corners[0].e[1])}`;
  for (let i = 1; i <= n; i += 1) {
    const { p, s, e } = corners[i % n];
    d += `L${f(s[0])} ${f(s[1])}C${f(s[0] + (p[0] - s[0]) * k)} ${f(s[1] + (p[1] - s[1]) * k)} ${f(e[0] + (p[0] - e[0]) * k)} ${f(e[1] + (p[1] - e[1]) * k)} ${f(e[0])} ${f(e[1])}`;
  }
  return `${d}Z`;
}

const CARET = { el: null, layer: null, frame: 0, blink: 0, x: null, y: null };

function caretMount(host) {
  const layer = h('div', { class: 'flow-caret-layer', 'aria-hidden': 'true' });
  const el = h('div', { class: 'flow-caret' });
  layer.append(el);
  host.after(layer);
  Object.assign(CARET, { el, layer });
  ['compositionstart', 'compositionend'].forEach((name) => FLOW.editor.view.dom.addEventListener(name, () => caretSoon()));
}

function caretSoon() {
  if (!CARET.el || CARET.frame) return;
  CARET.frame = requestAnimationFrame(() => {
    CARET.frame = 0;
    caretPaint();
  });
}

function caretHide() {
  clearTimeout(CARET.blink);
  CARET.el.classList.remove('on', 'blink', 'off');
  if (FLOW.sheet) FLOW.sheet.classList.remove('own-caret');
  CARET.x = null;
}

function caretBlink() {
  CARET.el.classList.add('blink');
  CARET.el.classList.toggle('off');
  CARET.blink = setTimeout(caretBlink, 530);
}

function caretPaint() {
  const view = FLOW.editor && FLOW.editor.view;
  const sel = view && view.state.selection;
  const lite = document.documentElement.classList.contains('lite');
  if (!FLOW.on || lite || !view.hasFocus() || !document.hasFocus() || view.composing || !sel.empty || !(sel instanceof TT.TextSelection)) return caretHide();
  const origin = swipeOrigin(CARET.layer);
  let at = null;
  try {
    at = view.coordsAtPos(sel.head);
  } catch (error) {
    at = null;
  }
  if (!origin || !at || !(at.bottom > at.top)) return caretHide();
  const marks = view.state.storedMarks || sel.$head.marks();
  const has = (name) => marks.some((mark) => mark.type.name === name);
  const fmt = marks.find((mark) => mark.type.name === 'fmt');
  const ink = fmt ? (attrList(fmt.attrs.attrs).find((item) => item.key === 'color') || {}).value : '';
  const x = (at.left - origin.x) / origin.k;
  const y = (at.top - origin.y) / origin.k;
  const el = CARET.el;
  const typed = CARET.doc && CARET.doc !== view.state.doc && CARET.x !== null && Math.abs(y - CARET.y) < 1 && Math.abs(x - CARET.x) < 60;
  CARET.doc = view.state.doc;
  const far = CARET.x === null || Math.abs(y - CARET.y) > 200 || swipeStill() || typed;
  const tall = (at.bottom - at.top) / origin.k / 20;
  const wide = has('bold') ? 1 : 0.625;
  const set = (key, value) => {
    if (el.style[key] !== value) el.style[key] = value;
  };
  set('transitionDuration', far ? '0ms' : '');
  set('transform', `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px)${has('italic') ? ' skewX(-11deg)' : ''} scale(${wide}, ${tall.toFixed(4)})`);
  set('background', ink || '');
  if (el.classList.contains('bold') !== has('bold')) el.classList.toggle('bold', has('bold'));
  if (el.classList.contains('blink')) el.classList.remove('blink', 'off');
  if (!el.classList.contains('on')) el.classList.add('on');
  clearTimeout(CARET.blink);
  CARET.blink = setTimeout(caretBlink, 1050);
  if (!FLOW.sheet.classList.contains('own-caret')) FLOW.sheet.classList.add('own-caret');
  CARET.x = x;
  CARET.y = y;
}

function swipeFlowMount(host) {
  const layer = h('div', { class: 'flow-ink' });
  host.before(layer);
  SWIPE.flow = swipeMake(layer);
  caretMount(host);
  const view = FLOW.editor.view;
  view.dom.addEventListener('focus', () => swipeFlowSoon());
  view.dom.addEventListener('blur', () => swipeFlowSoon());
  window.addEventListener('focus', () => swipeFlowSoon());
  window.addEventListener('blur', () => swipeFlowSoon());
  new ResizeObserver(() => swipeFlowSoon()).observe(host);
  if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener('loadingdone', () => swipeFlowSoon());
  const scroll = document.getElementById('scroll');
  if (scroll) {
    scroll.addEventListener('scroll', () => {
      const ink = SWIPE.flow;
      if ((ink.lines.length || !FLOW.editor.state.selection.empty) && Math.abs(scroll.scrollTop - ink.top) > scroll.clientHeight / 2) swipeFlowSoon();
    }, { passive: true });
  }
}

function swipeFlowSoon(moved = false) {
  const ink = SWIPE.flow;
  if (!ink || !FLOW.editor) return;
  caretSoon();
  if (moved) ink.moved = true;
  if (ink.queued) return;
  if (FLOW.editor.state.selection.empty && !ink.lines.length && !ink.svg.classList.contains('on')) {
    ink.moved = false;
    return;
  }
  ink.queued = true;
  requestAnimationFrame(() => {
    ink.queued = false;
    swipeFlowPaint();
  });
}

function swipeInUse() {
  return Boolean(FLOW.pop || (openMenu && (openMenu.node.classList.contains('ctx-menu') || openMenu.button.closest('#fbar'))));
}

function swipeFlowPaint() {
  const ink = SWIPE.flow;
  const view = FLOW.editor.view;
  const sel = view.state.selection;
  const moved = ink.moved;
  ink.moved = false;
  ink.svg.classList.toggle('idle', !((view.hasFocus() || swipeInUse()) && document.hasFocus()));
  if (!FLOW.on || sel.empty || !(sel instanceof TT.TextSelection || sel instanceof TT.AllSelection)) return swipeHide(ink);
  const goals = swipeFlowGoals(view, sel);
  if (!goals) return;
  const scroll = document.getElementById('scroll');
  ink.top = scroll ? scroll.scrollTop : 0;
  const fresh = !ink.svg.classList.contains('on') || ink.anchor !== sel.anchor;
  ink.anchor = sel.anchor;
  if (!goals.length && fresh) return;
  swipeSet(ink, goals, { fresh, moved: moved || fresh, forward: sel.head >= sel.anchor });
}

function swipeFlowGoals(view, sel) {
  const origin = swipeOrigin(SWIPE.flow.layer);
  if (!origin) return null;
  const scroll = document.getElementById('scroll');
  const port = (scroll || document.documentElement).getBoundingClientRect();
  const low = port.top - port.height;
  const high = port.bottom + port.height;
  const { from, to } = sel;
  const out = [];
  const near = swipeNearKept(SWIPE.flow, origin, view.state.doc, sel.anchor);
  view.state.doc.nodesBetween(from, to, (node, pos) => {
    if (!node.isTextblock) return true;
    const dom = view.nodeDOM(pos);
    if (!dom || dom.nodeType !== Node.ELEMENT_NODE) return false;
    const el = dom;
    const box = el.getBoundingClientRect();
    if (box.bottom < low || box.top > high) return false;
    const rtl = getComputedStyle(el).direction === 'rtl';
    const start = pos + 1;
    const end = pos + node.nodeSize - 1;
    const a = Math.max(from, start);
    const b = Math.min(to, end);
    let rects = [];
    if (a < b) {
      const range = document.createRange();
      try {
        const head = view.domAtPos(a);
        const tail = view.domAtPos(b);
        range.setStart(head.node, head.offset);
        range.setEnd(tail.node, tail.offset);
        rects = swipeRects(el, range);
      } catch (error) {
        rects = [];
      }
    }
    const lines = swipeLines(rects.map((rect) => swipeLocal(rect, origin, pos, rtl)), 1.5, () => swipeWhole(el, origin, pos, rtl), a < b ? swipeBeside(view, node, start, a, b, origin, near) : near);
    if (to > end) {
      const last = lines.reduce((best, line) => (!best || line.t > best.t + 0.5 || (line.t > best.t - 0.5 && (rtl ? line.l < best.l : line.r > best.r)) ? line : best), null);
      if (last) {
        if (rtl) last.l -= last.h * 0.32;
        else last.r += last.h * 0.32;
      } else {
        let caret = null;
        try {
          caret = view.coordsAtPos(a);
        } catch (error) {
          caret = null;
        }
        if (caret && caret.bottom > caret.top) {
          const spot = swipeLocal({ left: caret.left, right: caret.left, top: caret.top, bottom: caret.bottom }, origin, pos, rtl);
          const wide = (spot.b - spot.t) * 0.32;
          lines.push({ ...spot, l: rtl ? spot.l - wide : spot.l - 1, r: rtl ? spot.l + 1 : spot.l + wide, h: spot.b - spot.t });
        }
      }
    }
    out.push(...lines);
    return false;
  });
  return out;
}

const FlowSwipe = () => TT.Extension.create({
  name: 'flowSwipe',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      props: {
        decorations(state) {
          const sel = state.selection;
          if (sel.empty || sel instanceof TT.NodeSelection) return null;
          const out = [];
          state.doc.nodesBetween(sel.from, sel.to, (node, pos) => {
            if (node.isTextblock) return false;
            if (node.type.name === 'figureBlock' && pos >= sel.from && pos + node.nodeSize <= sel.to) out.push(TT.Decoration.node(pos, pos + node.nodeSize, { class: 'fb-swiped' }));
            return !node.isAtom;
          });
          return out.length ? TT.DecorationSet.create(state.doc, out) : null;
        },
      },
    })];
  },
});

function swipeCardSoon() {
  if (SWIPE.cardQueued) return;
  const sel = window.getSelection();
  if ((!sel || sel.isCollapsed) && !(SWIPE.card && SWIPE.card.svg.classList.contains('on'))) return;
  SWIPE.cardQueued = true;
  requestAnimationFrame(() => {
    SWIPE.cardQueued = false;
    swipeCardPaint();
  });
}

function swipeCardPaint() {
  const sel = window.getSelection();
  const at = sel && sel.rangeCount && !sel.isCollapsed ? sel.anchorNode : null;
  const el = at ? (at.nodeType === Node.ELEMENT_NODE ? at : at.parentElement) : null;
  const text = el ? el.closest('.tk-editing .tk-text, .swipe-text') : null;
  if (!text || !text.contains(sel.focusNode)) {
    if (SWIPE.card) swipeHide(SWIPE.card);
    return;
  }
  const card = text.parentElement;
  let layer = card.querySelector(':scope > .tk-ink');
  if (!layer) {
    layer = h('div', { class: 'tk-ink' });
    card.prepend(layer);
  }
  if (!SWIPE.card || SWIPE.card.layer !== layer) {
    if (SWIPE.card) swipeHide(SWIPE.card);
    SWIPE.card = swipeMake(layer);
  }
  const ink = SWIPE.card;
  const origin = swipeOrigin(layer);
  if (!origin) return;
  const rtl = getComputedStyle(text).direction === 'rtl';
  const lines = swipeLines(swipeRects(text, sel.getRangeAt(0)).map((rect) => swipeLocal(rect, origin, 0, rtl)), 1.5, () => swipeWhole(text, origin, 0, rtl), swipeNear(origin));
  if (!lines.length) return swipeHide(ink);
  const same = sel.anchorNode === sel.focusNode;
  const forward = same ? sel.anchorOffset <= sel.focusOffset : !(sel.anchorNode.compareDocumentPosition(sel.focusNode) & Node.DOCUMENT_POSITION_PRECEDING);
  const anchor = `${Array.prototype.indexOf.call(text.childNodes, sel.anchorNode)}:${sel.anchorOffset}`;
  const fresh = !ink.svg.classList.contains('on') || ink.anchor !== anchor;
  ink.anchor = anchor;
  ink.svg.classList.toggle('idle', !document.hasFocus());
  swipeSet(ink, lines, { fresh, moved: true, forward });
}

function swipeInherits() {
  const child = h('b');
  const probe = h('i', { class: 'swipe-probe' }, child);
  document.body.append(probe);
  const seen = getComputedStyle(child, '::selection').backgroundColor;
  probe.remove();
  return seen === 'rgb(1, 2, 3)';
}

function swipeSpread(rules) {
  [...rules].forEach((rule) => {
    const text = rule.selectorText;
    if (text && text.includes('::selection')) rule.selectorText = `${text}, ${text.replace(/::selection/g, ' ::selection')}`;
    if (rule.cssRules && rule.cssRules.length) swipeSpread(rule.cssRules);
  });
}

if (!swipeInherits()) {
  [...document.styleSheets].forEach((sheet) => {
    try {
      swipeSpread(sheet.cssRules);
    } catch (error) {
      return;
    }
  });
}

document.addEventListener('selectionchange', swipeCardSoon);
if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener('loadingdone', () => swipeCardSoon());
