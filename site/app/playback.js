const PB = {
  root: null,
  side: null,
  steps: [],
  cps: [],
  cur: null,
  points: [],
  curve: [],
  moments: [],
  stops: [],
  axis: null,
  tape: null,
  from: null,
  T: 0,
  u: 0,
  x: 0,
  speed: 0,
  playing: false,
  seek: null,
  scrub: null,
  raf: 0,
  last: 0,
  blocks: [],
  shown: null,
  done: 0,
  flash: new Map(),
  sy: 0,
  syTo: 0,
  free: 0,
  caret: null,
  caretTo: null,
  measure: false,
  movedAt: 0,
  pace: 0,
  zoom: 1,
  busy: false,
  watch: null,
  drawn: {},
  items: null,
  part: false,
  at: null,
  tipTo: null,
};

const PB_SPEEDS = [0, 1, 2, 4, 8];
const PB_STRIDE = 64;
const PB_SLACK = 60000;
const PB_CARET = 0xe000;
const PB_END = 0xe001;
const PB_START = 0xe100;
const PB_PRIVATE = new RegExp(`[${String.fromCharCode(0xe000)}-${String.fromCharCode(0xf8ff)}]`, 'g');
const PB_TEXT = new Set(['para', 'heading', 'list', 'quote', 'text']);
const PB_NAMES = { p: 'Pasted', c: 'Pasted and cited', x: 'Outside Manicule', b: 'Earlier text', o: 'Inserted', r: 'Restored', a: 'Started from an AI draft', u: 'Started from an AI outline' };
const PB_OBJECTS = { fence: 'Code', math: 'Equation', image: 'Image', pipetable: 'Table' };
const PB_PARAS = [6, 4, 7, 5, 8, 3, 6, 5];
const PB_PER_LINE = 12;
const PB_FEW = 12;

Object.assign(ICON_SET, {
  pbPlay: '<path d="M8.5 5.6v12.8a.6.6 0 0 0 .92.5l9.9-6.4a.6.6 0 0 0 0-1L9.42 5.1a.6.6 0 0 0-.92.5z"/>',
  pbPause: '<rect x="6.5" y="5" width="4" height="14" rx="1.2"/><rect x="13.5" y="5" width="4" height="14" rx="1.2"/>',
  pbBack: '<path d="M18.5 6.2v11.6a.5.5 0 0 1-.79.41L10 12.8"/><path d="M10 12.8v5a.5.5 0 0 1-.79.41L1.6 12.4a.5.5 0 0 1 0-.82L9.2 5.8a.5.5 0 0 1 .8.4v5"/><path d="M10 11.2l7.71-5.41a.5.5 0 0 1 .79.41"/>',
  pbNext: '<path d="M5.5 6.2v11.6a.5.5 0 0 0 .79.41L14 12.8"/><path d="M14 12.8v5a.5.5 0 0 0 .79.41l7.61-5.81a.5.5 0 0 0 0-.82L14.8 5.8a.5.5 0 0 0-.8.4v5"/><path d="M14 11.2L6.29 5.79a.5.5 0 0 0-.79.41"/>',
});

function pbClamp(value, low, high) {
  return Math.min(high, Math.max(low, value));
}

function pbZoom(node, box) {
  return node.offsetWidth ? box.width / node.offsetWidth || 1 : 1;
}

function pbPin(node, box, base, zoom) {
  const px = (value) => `${(value / zoom).toFixed(2)}px`;
  Object.assign(node.style, { position: 'absolute', left: px(box.left - base.left), top: px(box.top - base.top), width: px(box.width), height: px(box.height), margin: '0', pointerEvents: 'none' });
}

function pbFind(list, value, read) {
  let low = 0;
  let high = list.length;
  while (low < high) {
    const mid = (low + high) >> 1;
    if (read(list[mid]) <= value) low = mid + 1;
    else high = mid;
  }
  return low;
}

function pbAxis(data, points, steps) {
  const starts = [...(data.spans || (data.sessions || []).map((item) => item.start))];
  if (!starts.length) starts.push(points.length ? points[0][0] : 0);
  const parts = starts.map((start) => ({ start, end: start, points: [] }));
  const owner = (t) => Math.max(0, pbFind(starts, t + PB_SLACK, (start) => start) - 1);
  steps.forEach((step) => {
    const part = parts[owner(step.t)];
    part.start = Math.min(part.start, step.t);
    part.end = Math.max(part.end, step.end);
  });
  points.forEach((point) => {
    const part = parts[owner(point[0])];
    const last = part.points[part.points.length - 1];
    if (point[0] - part.end > PROOF_GAP || (last && point[0] > part.end && point[1] === last[1])) return;
    part.points.push(point);
    part.end = Math.max(part.end, point[0]);
  });
  parts.forEach((part, index) => {
    if (index && part.start <= parts[index - 1].end) part.start = parts[index - 1].end + 1;
    part.end = Math.max(part.end, part.start);
  });
  const spans = parts.reduce((sum, part) => sum + (part.end - part.start), 0);
  const floor = Math.max(spans * 0.02, 1000);
  const gap = parts.length > 1 ? Math.max(spans * 0.05, 1000) : 0;
  let at = 0;
  parts.forEach((part, index) => {
    part.from = at + (index ? gap : 0);
    part.width = part.end > part.start ? Math.max(part.end - part.start, floor) : 0;
    at = part.from + part.width;
  });
  const total = Math.max(1, at);
  const x = (t) => {
    const index = pbClamp(pbFind(parts, t, (part) => part.start) - 1, 0, parts.length - 1);
    const part = parts[index];
    const next = parts[index + 1];
    if (t <= part.end || !next) return (part.from + pbClamp((t - part.start) / Math.max(1, part.end - part.start), 0, 1) * part.width) / total;
    const edge = part.from + part.width;
    return (edge + ((t - part.end) / Math.max(1, next.start - part.end)) * (next.from - edge)) / total;
  };
  const t = (share) => {
    const spot = pbClamp(share, 0, 1) * total;
    const index = pbClamp(pbFind(parts, spot, (part) => part.from) - 1, 0, parts.length - 1);
    const part = parts[index];
    const next = parts[index + 1];
    const edge = part.from + part.width;
    if (spot <= edge || !next) return part.start + pbClamp((spot - part.from) / Math.max(1, part.width), 0, 1) * (part.end - part.start);
    return part.end + ((spot - edge) / Math.max(1, next.from - edge)) * (next.start - part.end);
  };
  return { parts, x, t, start: parts[0].start, end: parts[parts.length - 1].end };
}

function pbTape(speed) {
  const { start, end } = PB.axis;
  const raw = PB.steps.map((step) => [step.t - 250, step.end + 450]);
  PB.points.forEach((point) => {
    if (PB.from === null || point[0] < PB.from) raw.push([point[0] - 150, point[0] + 150]);
  });
  raw.push([start, start + 1], [end - 1, end]);
  raw.sort((a, b) => a[0] - b[0]);
  const busy = [];
  raw.forEach(([from, to]) => {
    const a = pbClamp(from, start, end);
    const b = pbClamp(to, start, end);
    const last = busy[busy.length - 1];
    if (last && a <= last[1] + 1200) last[1] = Math.max(last[1], b);
    else busy.push([a, b]);
  });
  const segs = [];
  let at = start;
  busy.forEach(([a, b]) => {
    if (a > at) segs.push({ a: at, b: a, idle: true });
    if (b > a) segs.push({ a, b, idle: false });
    at = Math.max(at, b);
  });
  if (end > at) segs.push({ a: at, b: end, idle: true });
  const idle = segs.filter((seg) => seg.idle);
  const hop = speed ? 0.4 : Math.min(0.4, 14 / Math.max(1, idle.length));
  const work = segs.reduce((sum, seg) => sum + (seg.idle ? 0 : seg.b - seg.a), 0) / 1000;
  const spare = idle.reduce((sum, seg) => sum + Math.min((seg.b - seg.a) / 1000, hop), 0);
  const rate = speed || Math.max(1, work / Math.max(8, 60 - spare));
  let u = 0;
  segs.forEach((seg) => {
    const real = (seg.b - seg.a) / 1000;
    seg.u = u;
    seg.d = Math.max(0.0001, seg.idle ? Math.min(real / rate, hop) : real / rate);
    u += seg.d;
  });
  if (!segs.length) segs.push({ a: start, b: end, u: 0, d: 0.0001, idle: true });
  const time = (spot) => {
    const seg = segs[pbClamp(pbFind(segs, spot, (item) => item.u) - 1, 0, segs.length - 1)];
    return seg.a + pbClamp((spot - seg.u) / seg.d, 0, 1) * (seg.b - seg.a);
  };
  const place = (t) => {
    const seg = segs[pbClamp(pbFind(segs, t, (item) => item.a) - 1, 0, segs.length - 1)];
    return seg.u + pbClamp((t - seg.a) / Math.max(1, seg.b - seg.a), 0, 1) * seg.d;
  };
  return { segs, total: u, rate, t: time, u: place };
}

function pbShift(marks, pos, del, size, how, index) {
  const end = pos + del;
  const by = size - del;
  const out = [];
  let placed = !size || !'pcx'.includes(how);
  const fresh = { a: pos, b: pos + size, how, i: index };
  marks.forEach((mark) => {
    if (mark.b <= pos) {
      out.push(mark);
      return;
    }
    if (!placed) {
      if (mark.a < pos) out.push({ ...mark, b: pos });
      out.push(fresh);
      placed = true;
      if (mark.a >= end) out.push(by ? { ...mark, a: mark.a + by, b: mark.b + by } : mark);
      else if (mark.b > end) out.push({ ...mark, a: end + by, b: mark.b + by });
      return;
    }
    if (mark.a >= end) out.push(by ? { ...mark, a: mark.a + by, b: mark.b + by } : mark);
    else {
      if (mark.a < pos) out.push({ ...mark, b: pos });
      if (mark.b > end) out.push({ ...mark, a: end + by, b: mark.b + by });
    }
  });
  if (!placed) out.push(fresh);
  return out;
}

function pbApply(state, step, index) {
  const count = index + 1;
  if (step.how === 'l') return { text: null, marks: [], count };
  if (step.how === 'b') return { text: step.ins, marks: step.ins ? [{ a: 0, b: step.ins.length, how: 'b', i: index }] : [], count };
  if (state.text === null) return { text: null, marks: [], count };
  return { text: state.text.slice(0, step.pos) + step.ins + state.text.slice(step.pos + step.del), marks: pbShift(state.marks, step.pos, step.del, step.ins.length, step.how, index), count };
}

function pbAt(count) {
  let state = PB.cur;
  if (!state || state.count > count || count - state.count > PB_STRIDE) state = PB.cps[Math.floor(count / PB_STRIDE)];
  for (let index = state.count; index < count; index += 1) state = pbApply(state, PB.steps[index], index);
  PB.cur = state;
  return state;
}

function pbState(T) {
  const done = pbFind(PB.steps, T, (step) => step.end);
  const base = pbAt(done);
  const last = PB.steps[done - 1];
  const step = PB.steps[done];
  const rest = last && base.text !== null && !'bl'.includes(last.how) ? last.pos + last.ins.length : null;
  if (!step || step.how !== 't' || step.t >= T || base.text === null) return { text: base.text, marks: base.marks, caret: rest, done, key: String(done) };
  const part = (T - step.t) / (step.end - step.t);
  if (step.ins) {
    let shown = Math.floor(part * step.ins.length);
    if (shown && (step.ins.charCodeAt(shown - 1) & 0xfc00) === 0xd800) shown -= 1;
    return {
      text: base.text.slice(0, step.pos) + step.ins.slice(0, shown) + base.text.slice(step.pos + step.del),
      marks: pbShift(base.marks, step.pos, step.del, shown, 't', done),
      caret: step.pos + shown,
      done,
      key: `${done}+${shown}`,
    };
  }
  const gone = Math.floor(part * step.del);
  const from = step.pos + step.del - gone;
  return { text: base.text.slice(0, from) + base.text.slice(step.pos + step.del), marks: pbShift(base.marks, from, gone, 0, 't', done), caret: from, done, key: `${done}-${gone}` };
}

function pbCurve(points, steps) {
  const out = [];
  let next = 0;
  points.forEach((point, index) => {
    const prev = points[index - 1];
    const mine = [];
    while (next < steps.length && steps[next].end <= point[0] + 1) {
      if (!'blx'.includes(steps[next].how)) mine.push(steps[next]);
      next += 1;
    }
    const size = mine.reduce((sum, step) => sum + step.ins.length + step.del, 0);
    if (prev && size && mine[0].t >= prev[0]) {
      let done = 0;
      mine.forEach((step) => {
        out.push([step.t, prev[1] + (done / size) * (point[1] - prev[1])]);
        done += step.ins.length + step.del;
        if (step.end > step.t && step.end < point[0]) out.push([step.end, prev[1] + (done / size) * (point[1] - prev[1])]);
      });
    }
    out.push(point);
  });
  return out;
}

function pbWords(T) {
  const points = PB.curve;
  if (!points.length) return 0;
  const index = pbFind(points, T, (point) => point[0]) - 1;
  if (index < 0) return Math.round(points[0][1]);
  const now = points[index];
  const next = points[index + 1];
  if (!next || next[0] - now[0] > PB_SLACK * 10 || next[0] === now[0]) return Math.round(now[1]);
  return Math.round(now[1] + ((T - now[0]) / (next[0] - now[0])) * (next[1] - now[1]));
}

function pbBuild(story, data) {
  let floor = -Infinity;
  PB.steps = (story.steps || []).map(([t, span, pos, del, ins, how]) => {
    const start = Math.max(t, floor);
    floor = start + span;
    return { t: start, end: floor, pos, del, ins, how };
  });
  PB.from = story.from === undefined ? null : story.from;
  PB.points = (data.points || []).filter((point) => Array.isArray(point));
  PB.curve = pbCurve(PB.points, PB.steps);
  PB.axis = pbAxis(data, PB.points, PB.steps);
  let state = { text: null, marks: [], count: 0 };
  PB.cps = [state];
  PB.steps.forEach((step, index) => {
    state = pbApply(state, step, index);
    if ((index + 1) % PB_STRIDE === 0) PB.cps.push(state);
  });
  PB.cur = null;
  PB.moments = [];
  PB.steps.forEach((step, index) => {
    if (!PB_NAMES[step.how] || (!step.ins && !step.del) || (step.how === 'o' && step.ins.length < 120)) return;
    if (step.how === 'b' && !pbBody(step.ins).trim()) return;
    const last = PB.moments[PB.moments.length - 1];
    if (step.how === 'r' && last && last.how === 'r' && PB.steps[last.index].t === step.t) {
      last.index = index;
      last.t = step.end;
      last.text += step.ins ? `${last.text ? '\n' : ''}${step.ins}` : '';
      last.gone += step.del;
      return;
    }
    PB.moments.push({ index, t: step.end, how: step.how, text: step.how === 'b' || step.how === 'a' || step.how === 'u' ? pbBody(step.ins) : step.ins, gone: step.del });
  });
  const stops = PB.steps.length ? PB.steps.map((step) => step.end) : PB.points.map((point) => point[0]);
  PB.stops = [...new Set([PB.axis.start, ...stops, PB.axis.end])].sort((a, b) => a - b);
  PB.tape = pbTape(PB.speed);
  PB.T = PB.axis.start;
  PB.u = 0;
  PB.x = 0;
}

function pbBody(text) {
  const lines = text.split('\n');
  return lines.slice(flowHeaderCut(lines) + 1).join('\n');
}

function pbSafe(src, at) {
  const from = src.lastIndexOf('\n', at - 1) + 1;
  const stop = src.indexOf('\n', at);
  const to = stop < 0 ? src.length : stop;
  const line = src.slice(from, to);
  if (line.startsWith(':::')) return from ? from - 1 : Math.min(src.length, to + 1);
  const lead = /^\s*(?:#{1,6}\s+|(?:[-*+]|\d+[.)])\s+|>\s?)/.exec(line);
  return lead && at - from < lead[0].length ? Math.min(to, from + lead[0].length) : at;
}

function pbSentinels(src, marks, caret) {
  const points = [];
  marks.forEach((mark, index) => {
    const a = pbSafe(src, mark.a);
    points.push({ at: a, rank: 2, code: PB_START + index }, { at: Math.max(a, pbSafe(src, mark.b)), rank: 0, code: PB_END });
  });
  if (caret >= 0) points.push({ at: pbSafe(src, caret), rank: 1, code: PB_CARET });
  points.sort((a, b) => a.at - b.at || a.rank - b.rank);
  let out = '';
  let from = 0;
  points.forEach((point) => {
    out += src.slice(from, point.at) + String.fromCharCode(point.code);
    from = point.at;
  });
  return out + src.slice(from);
}

function pbMark(mark, text, now) {
  const age = now - (PB.flash.get(mark.i) || -Infinity);
  const live = age < 1300 && mark.how !== 'b';
  return h('span', { class: `pb-mark pb-${mark.how}${live ? ' pb-flash' : ''}`, style: live ? `animation-delay:${-Math.round(age)}ms` : null, text });
}

function pbDecorate(el, marks, now) {
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  const seen = new Set();
  let open = -1;
  let anchor = null;
  nodes.forEach((node) => {
    const text = node.nodeValue;
    let plain = true;
    for (let i = 0; i < text.length && plain; i += 1) plain = text.charCodeAt(i) < PB_CARET || text.charCodeAt(i) > 0xf8ff;
    if (plain && open < 0) return;
    const piece = document.createDocumentFragment();
    let buffer = '';
    const flush = () => {
      if (buffer) piece.append(open >= 0 ? pbMark(marks[open], buffer, now) : document.createTextNode(buffer));
      buffer = '';
    };
    for (let i = 0; i < text.length; i += 1) {
      const code = text.charCodeAt(i);
      if (code === PB_CARET) {
        flush();
        anchor = h('i', { class: 'pb-at' });
        piece.append(anchor);
      } else if (code === PB_END) {
        flush();
        open = -1;
      } else if (code >= PB_START && code < PB_START + marks.length) {
        flush();
        open = code - PB_START;
        seen.add(open);
      } else if (code < PB_CARET || code > 0xf8ff) buffer += text[i];
    }
    flush();
    node.replaceWith(piece);
  });
  return { anchor, seen };
}

function pbObject(kind, src) {
  const known = typeof BLOCKS !== 'undefined' && BLOCKS[kind];
  const name = (known && known.label) || PB_OBJECTS[kind] || kind.replace(/^./, (first) => first.toUpperCase()).replace(/-/g, ' ');
  const said = /^(?:caption|title):\s*(.+)$/m.exec(src) || /^Table:\s*(.+)$/m.exec(src);
  const glyph = ICON_SET[kind] || ICONS[kind] ? kind : kind === 'pipetable' ? 'table' : kind === 'fence' ? 'code' : kind === 'math' ? 'equation' : 'file';
  return h('div', { class: 'pb-obj' }, h('span', { class: 'pb-obj-ic', html: icon(glyph, 15) }), h('b', { text: name }), said ? h('span', { text: inlinePlain(said[1]).slice(0, 120) }) : null);
}

function pbBlock(item, now) {
  const src = item.src.replace(PB_PRIVATE, '?');
  const whole = item.marks.length === 1 && item.marks[0].a <= 0 && item.marks[0].b >= src.length ? item.marks[0] : null;
  const marks = whole && whole.how === 'b' ? [] : item.marks;
  const texty = PB_TEXT.has(item.kind) || item.kind in FLOW_CALLOUTS;
  const plain = item.kind === 'raw' || item.kind === 'notedef';
  let el = null;
  let found = { anchor: null, seen: new Set() };
  if (texty || plain) {
    const text = pbSentinels(src, marks, item.caret);
    try {
      el = plain ? h('p', { class: 'pb-raw', text }) : flowBlockDom({ kind: item.kind, lines: text.split('\n') });
    } catch (error) {
      el = h('p', { text });
    }
    if (el.hasAttribute('data-fb')) el = null;
    else found = pbDecorate(el, marks, now);
  }
  if (!el) el = pbObject(item.kind, src);
  el.classList.add('pb-block');
  if (whole && whole.how === 'b') el.classList.add('pb-old');
  marks.forEach((mark, index) => {
    if (!found.seen.has(index)) el.classList.add('pb-all', `pb-${mark.how}`);
  });
  if (item.caret >= 0 && !found.anchor) {
    const holders = el.querySelectorAll('p, li, h1, h2, h3');
    (holders.length ? holders[holders.length - 1] : el).append(h('i', { class: 'pb-at' }));
    if (el.classList.contains('pb-obj')) el.classList.add('pb-here');
  }
  el.querySelectorAll('.chip').forEach((chip) => chip.classList.add('fchip'));
  return el;
}

function pbItems(state) {
  const lines = state.text.split('\n');
  const cut = flowHeaderCut(lines);
  const blocks = flowBlocks(lines.slice(cut + 1), cut + 1);
  const starts = [];
  let at = 0;
  lines.forEach((line) => {
    starts.push(at);
    at += line.length + 1;
  });
  let next = 0;
  let holder = -1;
  const items = blocks.map((block, index) => {
    const a = starts[block.start - 1];
    const b = starts[block.end - 1] + lines[block.end - 1].length;
    while (next < state.marks.length && state.marks[next].b <= a) next += 1;
    const marks = [];
    for (let k = next; k < state.marks.length && state.marks[k].a < b; k += 1) {
      const mark = state.marks[k];
      if (mark.b > a) marks.push({ a: Math.max(mark.a, a) - a, b: Math.min(mark.b, b) - a, how: mark.how, i: mark.i });
    }
    if (state.caret !== null && state.caret >= a) holder = index;
    return { kind: block.kind, src: state.text.slice(a, b), a, b, marks, caret: -1 };
  });
  if (holder >= 0) items[holder].caret = pbClamp(state.caret - items[holder].a, 0, items[holder].b - items[holder].a);
  items.forEach((item) => {
    item.key = `${item.kind}\n${item.caret}\n${item.marks.map((mark) => `${mark.a}-${mark.b}${mark.how}${mark.i}`).join(',')}\n${item.src}`;
  });
  return items;
}

function pbPaint(state, now) {
  const known = state.text !== null;
  PB.view.classList.toggle('pb-unknown', !known);
  const items = PB.part && PB.items ? PB.items : known ? pbItems(state) : [];
  const old = PB.blocks;
  let head = 0;
  while (head < old.length && head < items.length && old[head].key === items[head].key) head += 1;
  let tail = 0;
  while (tail < old.length - head && tail < items.length - head && old[old.length - 1 - tail].key === items[items.length - 1 - tail].key) tail += 1;
  const before = tail ? old[old.length - tail].el : null;
  const gone = old.slice(head, old.length - tail);
  const wanted = items.slice(head, items.length - tail);
  PB.part = wanted.length > PB_FEW * 2;
  PB.items = PB.part ? items : null;
  const fresh = wanted.slice(0, PB.part ? PB_FEW : wanted.length).map((item, index) => {
    const el = pbBlock(item, now);
    if (index < gone.length) gone[index].el.replaceWith(el);
    else {
      el.classList.add('pb-in');
      PB.doc.insertBefore(el, before);
    }
    return { key: item.key, el, at: item.caret < 0 ? null : el.querySelector('.pb-at') };
  });
  const spare = gone.slice(fresh.length);
  if (!PB.part) spare.forEach((item) => item.el.remove());
  PB.blocks = [...old.slice(0, head), ...fresh, ...(PB.part ? spare : []), ...old.slice(old.length - tail)];
  PB.at = (PB.blocks.find((block) => block.at) || {}).at || null;
  PB.measure = !PB.part;
  PB.pace = now - PB.movedAt;
  PB.movedAt = now;
}

function pbParaEnd(k) {
  let at = 0;
  for (let i = 0; at <= k; i += 1) {
    at += PB_PARAS[i % PB_PARAS.length];
    if (at - 1 === k) return true;
  }
  return false;
}

function pbLines(words) {
  const want = Math.min(180, Math.ceil(words / PB_PER_LINE));
  const lines = PB.lines.children;
  while (lines.length > want) lines[lines.length - 1].remove();
  while (lines.length < want) {
    const k = lines.length;
    PB.lines.append(h('i', { class: k && pbParaEnd(k - 1) ? 'gap' : null }));
  }
  [...lines].forEach((line, k) => {
    const width = k === want - 1 ? pbClamp((words - PB_PER_LINE * k) / PB_PER_LINE, 0.08, pbParaEnd(k) ? 0.45 + ((k * 37) % 40) / 100 : 1) : pbParaEnd(k) ? 0.45 + ((k * 37) % 40) / 100 : 1;
    const shown = width.toFixed(3);
    if (line.style.getPropertyValue('--w') !== shown) line.style.setProperty('--w', shown);
  });
}

function pbMeasure() {
  PB.measure = false;
  const { at } = PB;
  const box = PB.sheet.getBoundingClientRect();
  const zoom = pbZoom(PB.sheet, box);
  PB.zoom = zoom;
  PB.sheetH = PB.sheet.offsetHeight;
  PB.viewH = PB.view.clientHeight;
  if (!at || PB.view.classList.contains('pb-unknown')) {
    PB.caretTo = null;
    return;
  }
  const spot = at.getBoundingClientRect();
  PB.caretTo = { x: (spot.left - box.left) / zoom, y: (spot.top - box.top) / zoom, h: spot.height / zoom || 18 };
}

function pbGlide(now, dt) {
  const to = PB.caretTo;
  const mark = PB.caretEl;
  if (!to) {
    mark.classList.remove('on');
    PB.caret = null;
  } else {
    if (!PB.caret) PB.caret = { ...to };
    const pull = 1 - Math.exp(-dt / pbClamp(PB.pace / 2 - 2, 7, 38));
    PB.caret.x += (to.x - PB.caret.x) * pull;
    PB.caret.y += (to.y - PB.caret.y) * pull;
    PB.caret.h += (to.h - PB.caret.h) * pull;
    mark.style.transform = `translate3d(${PB.caret.x.toFixed(2)}px,${PB.caret.y.toFixed(2)}px,0)`;
    mark.style.height = `${PB.caret.h.toFixed(2)}px`;
    mark.classList.add('on');
    mark.classList.toggle('still', now - PB.movedAt > 520);
  }
  const most = Math.max(0, (PB.sheetH || 0) + 64 - (PB.viewH || 0));
  if (to && now > PB.free) {
    const seen = to.y - PB.syTo;
    if (seen < PB.viewH * 0.16 || seen > PB.viewH * 0.6) PB.syTo = to.y - PB.viewH * 0.46;
  } else if (!to && now > PB.free && PB.view.classList.contains('pb-unknown')) PB.syTo = 0;
  PB.syTo = pbClamp(PB.syTo, 0, most);
  const ease = 1 - Math.exp(-dt / 170);
  PB.sy += (PB.syTo - PB.sy) * ease;
  if (Math.abs(PB.syTo - PB.sy) < 0.05) PB.sy = PB.syTo;
  const slide = `translate3d(0,${(-PB.sy).toFixed(2)}px,0)`;
  if (PB.drawn.slide !== slide) {
    PB.drawn.slide = slide;
    PB.sheet.style.transform = slide;
  }
}

function pbWhen(T) {
  const second = Math.floor(T / 1000);
  if (second === PB.drawn.second) return;
  PB.drawn.second = second;
  const parts = PB.axis.parts;
  const index = pbClamp(pbFind(parts, T + 1, (part) => part.start) - 1, 0, parts.length - 1);
  const label = `${proofDay(T)}, ${proofTime(T)}`;
  if (label !== PB.drawn.when) {
    PB.drawn.when = label;
    PB.whenEl.textContent = label;
  }
  PB.track.setAttribute('aria-valuenow', String(Math.round(PB.x * 100)));
  PB.track.setAttribute('aria-valuetext', `${label}, ${proofCount(pbWords(T), 'word')}`);
  const session = parts.length > 1 ? `Session ${index + 1} of ${parts.length}` : '';
  if (session !== PB.drawn.session) {
    PB.drawn.session = session;
    PB.sessionEl.textContent = session;
    PB.sessionEl.hidden = !session;
    if (session && !modeCalm()) PB.sessionEl.animate([{ opacity: 0.2, translate: '0 5px' }, { opacity: 1, translate: '0 0' }], { duration: 320, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
  }
}

function pbDraw(now, dt) {
  const px = PB.pad + PB.x * (PB.wide - PB.pad * 2);
  const spot = px.toFixed(2);
  if (spot !== PB.drawn.spot) {
    PB.drawn.spot = spot;
    PB.headEl.style.transform = `translate3d(${spot}px,0,0)`;
    PB.clip.setAttribute('width', spot);
  }
  pbWhen(PB.T);
  const words = pbWords(PB.T);
  if (words !== PB.drawn.words) {
    PB.drawn.words = words;
    PB.countEl.firstChild.textContent = words.toLocaleString();
    PB.countEl.lastChild.textContent = words === 1 ? 'word' : 'words';
  }
  const state = pbState(PB.T);
  if (state.text === null && words !== PB.drawn.lines) {
    PB.drawn.lines = words;
    pbLines(words);
  }
  if (state.key !== PB.shown) {
    if (state.done > PB.done && PB.shown !== null) {
      for (let index = Math.max(PB.done, state.done - 8); index < state.done; index += 1) {
        if ('pcx'.includes(PB.steps[index].how)) PB.flash.set(index, now);
      }
    }
    PB.done = state.done;
    if (state.key !== PB.partOf) PB.part = false;
    PB.partOf = state.key;
    pbPaint(state, now);
    PB.shown = PB.part ? '' : state.key;
  }
  if (PB.rows.length < PB.moments.length) pbRows(PB_FEW);
  if (PB.measure) pbMeasure();
  pbGlide(now, dt);
  const passed = pbFind(PB.moments, PB.T, (moment) => moment.t);
  if (passed !== PB.drawn.passed) {
    PB.drawn.passed = passed;
    PB.rows.forEach((row, index) => {
      row.classList.toggle('next', index >= passed);
      row.classList.toggle('on', index === passed - 1);
    });
    const row = PB.rows[passed - 1];
    if (row && PB.listEl.scrollHeight > PB.listEl.clientHeight) row.scrollIntoView({ block: 'nearest', behavior: modeCalm() ? 'auto' : 'smooth' });
  }
}

function pbResting(now) {
  const caret = !PB.caretTo || (PB.caret && Math.abs(PB.caret.x - PB.caretTo.x) < 0.05 && Math.abs(PB.caret.y - PB.caretTo.y) < 0.05);
  return !PB.playing && !PB.seek && !PB.scrub && !PB.measure && !PB.part && PB.rows.length === PB.moments.length && caret && PB.sy === PB.syTo && now - PB.movedAt > 700 && now > PB.free;
}

function pbWake() {
  if (!PB.root || PB.raf) return;
  PB.last = performance.now();
  PB.raf = requestAnimationFrame(pbFrame);
}

function pbFrame(now) {
  PB.raf = 0;
  if (!PB.root) return;
  const dt = pbClamp(now - PB.last, 0, 120);
  PB.last = now;
  if (PB.tipTo !== null) pbTip(PB.tipTo);
  if (PB.scrub) {
    const pull = 1 - Math.exp(-dt / 42);
    PB.x += (PB.scrub.to - PB.x) * pull;
    PB.T = PB.axis.t(PB.x);
  } else if (PB.seek) {
    const part = pbClamp((now - PB.seek.at) / PB.seek.dur, 0, 1);
    const eased = part < 0.5 ? 4 * part ** 3 : 1 - (2 - 2 * part) ** 3 / 2;
    PB.x = PB.seek.from + (PB.seek.to - PB.seek.from) * eased;
    PB.T = part >= 1 ? PB.seek.exact : PB.axis.t(PB.x);
    if (part >= 1) {
      if (PB.seek.flash !== undefined) {
        PB.flash.set(PB.seek.flash, now);
        PB.shown = '';
      }
      PB.seek = null;
      PB.u = PB.tape.u(PB.T);
    }
  } else if (PB.playing) {
    PB.u = Math.min(PB.tape.total, PB.u + dt / 1000);
    PB.T = PB.tape.t(PB.u);
    PB.x = PB.axis.x(PB.T);
    if (PB.u >= PB.tape.total) pbPlay(false);
  }
  pbDraw(now, dt);
  if (!pbResting(now)) PB.raf = requestAnimationFrame(pbFrame);
}

function pbSeek(T, dur = 420, flash) {
  const exact = pbClamp(T, PB.axis.start, PB.axis.end);
  PB.scrub = null;
  PB.free = 0;
  PB.seek = { from: PB.x, to: PB.axis.x(exact), exact, at: performance.now(), dur: modeCalm() ? 1 : dur, flash };
  pbWake();
}

function pbPlay(on) {
  PB.playing = Boolean(on);
  if (PB.playing && !PB.seek && PB.T >= PB.axis.end - 1) pbSeek(PB.axis.start, 380);
  PB.u = PB.tape.u(PB.T);
  PB.free = 0;
  PB.root.classList.toggle('playing', PB.playing);
  PB.playEl.title = PB.playing ? 'Pause (Space)' : 'Play (Space)';
  PB.playEl.setAttribute('aria-label', PB.playing ? 'Pause' : 'Play');
  pbWake();
}

function pbStep(way) {
  const here = PB.seek ? PB.seek.exact : PB.T;
  const index = way > 0 ? pbFind(PB.stops, here + 1, (stop) => stop) : pbFind(PB.stops, here - 1, (stop) => stop) - 1;
  if (PB.playing) pbPlay(false);
  pbSeek(PB.stops[pbClamp(index, 0, PB.stops.length - 1)], 240);
}

function pbSpeed(speed) {
  PB.speed = speed;
  PB.tape = pbTape(speed);
  PB.u = PB.tape.u(PB.T);
  pbSpeedPaint();
  pbWake();
}

function pbSpeedPaint() {
  const box = PB.speedEl;
  const buttons = [...box.querySelectorAll('button')];
  buttons.forEach((button) => button.classList.toggle('on', Number(button.dataset.speed) === PB.speed));
  const on = buttons.find((button) => button.classList.contains('on'));
  if (on && box.offsetWidth) pillGlide(box.querySelector('.pb-thumb'), on.offsetLeft, undefined, on.offsetWidth);
}

function pbShare(event) {
  const box = PB.track.getBoundingClientRect();
  return pbClamp(((event.clientX - box.left) / pbZoom(PB.track, box) - PB.pad) / Math.max(1, PB.wide - PB.pad * 2), 0, 1);
}

function pbTip(share) {
  const T = PB.axis.t(share);
  PB.tipTo = null;
  PB.track.classList.add('hover');
  PB.tipEl.replaceChildren(h('b', { text: proofCount(pbWords(T), 'word') }), h('span', { text: `${proofDay(T)}, ${proofTime(T)}` }));
  PB.tipEl.classList.add('on');
  const px = PB.pad + share * (PB.wide - PB.pad * 2);
  PB.tipEl.style.left = `${pbClamp(px, 64, PB.wide - 64)}px`;
  PB.ghostEl.style.transform = `translate3d(${px.toFixed(1)}px,0,0)`;
}

function pbTrackBind() {
  const track = PB.track;
  track.addEventListener('pointerdown', (event) => {
    if (event.button !== 0) return;
    event.preventDefault();
    track.setPointerCapture(event.pointerId);
    PB.seek = null;
    PB.free = 0;
    PB.scrub = { to: pbShare(event) };
    track.classList.add('scrubbing');
    PB.tipTo = PB.scrub.to;
    pbWake();
  });
  track.addEventListener('pointermove', (event) => {
    const share = pbShare(event);
    if (PB.scrub) PB.scrub.to = share;
    PB.tipTo = share;
    pbWake();
  });
  const lift = () => {
    if (!PB.scrub) return;
    const to = PB.scrub.to;
    PB.scrub = null;
    PB.seek = { from: PB.x, to, exact: PB.axis.t(to), at: performance.now(), dur: 140 };
    track.classList.remove('scrubbing');
    pbWake();
  };
  track.addEventListener('pointerup', lift);
  track.addEventListener('pointercancel', lift);
  track.addEventListener('pointerleave', () => {
    PB.tipTo = null;
    track.classList.remove('hover');
    PB.tipEl.classList.remove('on');
  });
}

function pbTrackDraw(room) {
  const wide = Math.max(200, room);
  const tall = 78;
  const top = 10;
  const plot = 40;
  const lane = 66;
  PB.wide = wide;
  PB.pad = 12;
  const x = (t) => PB.pad + PB.axis.x(t) * (wide - PB.pad * 2);
  const peak = proofNice(Math.max(10, ...PB.points.map((point) => point[1])));
  const y = (words) => top + plot - (Math.max(0, words) / peak) * plot;
  const bands = [];
  const curves = [];
  PB.axis.parts.forEach((part) => {
    const from = x(part.start);
    const to = Math.max(from + 6, x(part.end));
    bands.push(`<rect class="pb-band" x="${(from - 3).toFixed(1)}" y="${top - 6}" width="${(to - from + 6).toFixed(1)}" height="${plot + 12}" rx="9"/>`);
    if (!part.points.length) return;
    const line = part.points.map((point, index) => `${index ? 'L' : 'M'}${x(point[0]).toFixed(1)} ${y(point[1]).toFixed(1)}`).join(' ');
    const first = x(part.points[0][0]).toFixed(1);
    const last = x(part.points[part.points.length - 1][0]).toFixed(1);
    curves.push(`<path class="pb-area" d="${line} L${last} ${top + plot} L${first} ${top + plot} Z"/><path class="pb-line" d="${line}${part.points.length === 1 ? ` L${(Number(first) + 0.1).toFixed(1)} ${y(part.points[0][1]).toFixed(1)}` : ''}"/>`);
  });
  const marks = PB.moments.map((moment) => {
    const cx = x(moment.t);
    if (moment.how === 'x') return `<rect class="pb-dot x" x="${(cx - 4).toFixed(1)}" y="${lane - 4}" width="8" height="8" rx="1.5" transform="rotate(45 ${cx.toFixed(1)} ${lane})"/>`;
    if (moment.how === 'b' || moment.how === 'o') return `<circle class="pb-dot ${moment.how}" cx="${cx.toFixed(1)}" cy="${lane}" r="3.5"/>`;
    return `<rect class="pf-paste${moment.how === 'c' ? ' cited' : moment.how === 'r' ? ' restored' : moment.how === 'a' || moment.how === 'u' ? ' ai' : ''}" x="${(cx - 5).toFixed(1)}" y="${lane - 4}" width="10" height="8" rx="2"/>`;
  });
  const miles = ((PROOF.data && PROOF.data.milestones) || []).map((item) => `<circle class="pf-mile" cx="${x(item.t).toFixed(1)}" cy="${y(item.words).toFixed(1)}" r="4"/>`);
  PB.svgEl.setAttribute('viewBox', `0 0 ${wide} ${tall}`);
  PB.svgEl.innerHTML = [
    `<defs><linearGradient id="pbFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="rgb(var(--accent-rgb))" stop-opacity=".28"/><stop offset="1" stop-color="rgb(var(--accent-rgb))" stop-opacity="0"/></linearGradient><clipPath id="pbPlayed"><rect x="0" y="0" width="0" height="${tall}"/></clipPath></defs>`,
    `<g class="pb-rest">${bands.join('')}${curves.join('')}</g>`,
    `<g class="pb-lit" clip-path="url(#pbPlayed)">${bands.join('')}${curves.join('')}</g>`,
    `<path class="pb-rule" d="M${PB.pad} ${lane} H${wide - PB.pad}"/>`,
    marks.join(''),
    miles.join(''),
  ].join('');
  PB.clip = PB.svgEl.querySelector('#pbPlayed rect');
  PB.drawn.spot = null;
}

function pbLayout() {
  if (!PB.root) return;
  const page = typeof FLOW !== 'undefined' && FLOW.root ? FLOW.root.style : null;
  const read = (name) => (page && page.getPropertyValue(name)) || '';
  const full = parseFloat(read('--sheet-w')) || 794;
  const wide = pbClamp(PB.view.clientWidth - 64, 300, full);
  const track = PB.track.clientWidth;
  pbSpeedPaint();
  const scale = wide / full;
  const look = PB.sheet.style;
  look.width = `${wide.toFixed(1)}px`;
  look.setProperty('--u', `${((parseFloat(read('--u')) || 1.22) * scale).toFixed(4)}px`);
  look.setProperty('--pt', `${((parseFloat(read('--pt')) || 1.33) * scale).toFixed(4)}px`);
  look.setProperty('--pad', `${((parseFloat(read('--pad')) || 96) * scale).toFixed(2)}px`);
  ['--doc-font', '--lh', '--flow-accent', '--head-font'].forEach((name) => {
    if (read(name)) look.setProperty(name, read(name));
  });
  if (read('--doc-font')) PB.side.style.setProperty('--pb-font', read('--doc-font'));
  pbTrackDraw(track);
  PB.measure = !PB.part;
  pbWake();
}

function pbSourceData(text) {
  const lines = text.split('\n').map((line) => line.trim()).filter(Boolean);
  if (!lines.length || !lines.every((line) => /^(@[\w:.\-/]+|[a-z][\w-]*:\s.*|[a-z][\w-]*:)$/i.test(line))) return null;
  if (!lines.some((line) => /^(type|author|title|url|accessed|site|doi|publisher|isbn):/i.test(line))) return null;
  const title = lines.find((line) => /^title:/i.test(line));
  const key = lines.find((line) => line.startsWith('@'));
  return title ? title.replace(/^title:\s*/i, '') : key ? key.slice(1) : '';
}

function pbRow(moment, index) {
  const step = PB.steps[moment.index];
  const source = moment.how === 'o' ? pbSourceData(moment.text) : null;
  if (source !== null) {
    return h(
      'button',
      { type: 'button', class: `list-row pb-moment pb-o pb-src next`, 'data-step': moment.index, style: `--i:${Math.min(index, 12)}`, onclick: () => pbSeek(step.end, 520, moment.index) },
      h('span', { class: 'pb-row' }, h('b', { text: 'Source details' }), h('small', { text: `${proofDay(step.t)}, ${proofTime(step.t)}` })),
      source ? h('span', { class: 'pb-quote', text: source }) : null,
    );
  }
  const said = moment.text.replace(/\s+/g, ' ').trim();
  const plain = histFriendly(moment.text.replace(/^\s*:::.*$/gm, '')).replace(/\s+/g, ' ').trim() || said;
  const size = said ? proofCount(moment.how === 'b' ? pbWords(step.end) : histWordsOf(`---\n${moment.text}`) || 0, 'word') : `${proofCount(moment.gone, 'character')} removed`;
  const days = new Set(PB.axis.parts.map((part) => new Date(part.start).toDateString())).size > 1;
  return h(
    'button',
    { type: 'button', class: `list-row pb-moment pb-${moment.how} next`, 'data-step': moment.index, style: `--i:${Math.min(index, 12)}`, onclick: () => pbSeek(step.end, 520, moment.index) },
    h('span', { class: 'pb-row' }, h('b', { text: PB_NAMES[moment.how] }), h('small', { text: days ? `${proofDay(step.t)}, ${proofTime(step.t)}` : proofTime(step.t) })),
    said ? mathFill(h('span', { class: 'pb-quote' }), mathHas(plain) ? plain : plain.slice(0, 240)) : null,
    h('em', { text: size }),
  );
}

function pbRows(most) {
  const from = PB.rows.length;
  const more = PB.moments.slice(from, from + most).map((moment, index) => pbRow(moment, from + index));
  PB.rows.push(...more);
  PB.listEl.append(...more);
  PB.drawn.passed = null;
}

function pbMount() {
  const speeds = PB_SPEEDS.map((speed) =>
    h('button', { type: 'button', 'data-speed': speed, title: speed ? `${speed}× speed` : 'Watch in a minute', html: speed ? `<span>${speed}×</span>` : `${icon('clock', 14)}<span>1 min</span>`, onclick: () => pbSpeed(speed) }),
  );
  PB.speedEl = h('div', { class: 'pb-speeds' }, h('i', { class: 'pb-thumb' }), ...speeds);
  PB.playEl = h('button', { type: 'button', class: 'round large solid pb-play', title: 'Play (Space)', 'aria-label': 'Play', html: `${icon('pbPlay', 20)}${icon('pbPause', 20)}`, onclick: () => pbPlay(!PB.playing) });
  PB.countEl = h('div', { class: 'pb-count' }, h('b', { text: '0' }), h('span', { text: 'words' }));
  PB.restoreEl = h('button', { type: 'button', class: 'pill soft wide pb-restore', html: `${icon('copy', 15)}<span>Restore as a new document</span>`, onclick: () => pbRestoreCopy(pbText(), PB.T) });
  PB.sessionEl = h('small', { hidden: true });
  PB.whenEl = h('span');
  PB.svgEl = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  PB.svgEl.setAttribute('class', 'pb-plot');
  PB.svgEl.setAttribute('preserveAspectRatio', 'none');
  PB.headEl = h('i', { class: 'pb-playhead' });
  PB.ghostEl = h('i', { class: 'pb-ghost' });
  PB.tipEl = h('div', { class: 'pf-tip', 'aria-hidden': 'true' });
  PB.track = h('div', { class: 'pb-track', tabindex: '0', role: 'slider', 'aria-label': 'Playback position', 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-valuenow': '0' }, PB.svgEl, PB.ghostEl, PB.headEl, PB.tipEl);
  PB.doc = h('div', { class: 'flow-doc pb-doc' });
  PB.caretEl = h('i', { class: 'pb-caret' });
  PB.lines = h('div', { class: 'pb-lines', 'aria-hidden': 'true' });
  const since = PB.from === null ? null : h('span', { text: `Text recorded from ${proofShort(PB.from)}, ${proofTime(PB.from)}` });
  PB.sheet = h('div', { class: 'pb-sheet' }, PB.doc, PB.lines, PB.caretEl, h('div', { class: 'pb-note' }, h('b', { text: 'Words only' }), since));
  PB.view = h('div', { class: 'pb-view' }, PB.sheet);
  const deck = h(
    'div',
    { class: 'pb-deck' },
    h(
      'div',
      { class: 'pb-bar' },
      h('button', { type: 'button', class: 'round pb-leave', title: 'Back (Esc)', html: icon('arrowLeft', 17), onclick: () => pbClose() }),
      PB.playEl,
      h('button', { type: 'button', class: 'round pb-step pb-prev', title: 'Step back (Left arrow)', html: icon('pbBack', 18), onclick: () => pbStep(-1) }),
      h('button', { type: 'button', class: 'round pb-step pb-fwd', title: 'Step forward (Right arrow)', html: icon('pbNext', 18), onclick: () => pbStep(1) }),
      PB.speedEl,
      h('div', { class: 'pb-when' }, PB.sessionEl, PB.whenEl),
      PB.countEl,
    ),
    PB.track,
  );
  PB.rows = [];
  PB.listEl = h('div', { class: 'pb-list' }, PB.moments.length ? null : h('div', { class: 'pf-none', text: 'Nothing pasted' }));
  pbRows(PB_FEW);
  const loose = PB.moments.filter((moment) => moment.how !== 'o' || pbSourceData(moment.text) === null).length;
  PB.side = h(
    'aside',
    { class: 'pf-share pb-side' },
    h('div', { class: 'pf-head' }, h('h3', {}, 'Not typed', loose ? h('span', { class: 'pb-total', text: String(loose) }) : null)),
    PB.listEl,
    PB.restoreEl,
  );
  PB.root = h('section', { class: 'pb pb-enter' }, PB.view, deck);
  PB.view.addEventListener(
    'wheel',
    (event) => {
      event.preventDefault();
      PB.syTo = pbClamp(PB.syTo + event.deltaY / (PB.zoom || 1), 0, Math.max(0, (PB.sheetH || 0) + 64 - (PB.viewH || 0)));
      PB.free = performance.now() + 2600;
      pbWake();
    },
    { passive: false },
  );
  pbTrackBind();
}

function pbSwap(show) {
  const calm = modeCalm();
  const base = PROOF.root.getBoundingClientRect();
  const zoom = pbZoom(PROOF.root, base);
  const nodes = [...PROOF.root.children].filter((node) => !node.classList.contains('pb') && !node.classList.contains('pb-side'));
  const boxes = nodes.map((node) => node.getBoundingClientRect());
  nodes.forEach((node, index) => {
    node.getAnimations().forEach((anim) => anim.cancel());
    if (show) {
      node.style.cssText = '';
      node.inert = false;
      if (!calm) node.animate([{ opacity: 0, translate: '0 12px' }, { opacity: 1, translate: '0 0' }], { duration: 360, delay: 120, fill: 'backwards', easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
      return;
    }
    node.inert = true;
    if (calm) {
      node.style.display = 'none';
      return;
    }
    pbPin(node, boxes[index], base, zoom);
    node.animate([{ opacity: 1, scale: 1 }, { opacity: 0, scale: 0.985 }], { duration: 160, easing: 'cubic-bezier(0.4, 0, 1, 1)' }).onfinish = () => {
      if (node.inert) node.style.display = 'none';
    };
  });
}

async function pbOpen(at) {
  const { root } = PROOF;
  if (PB.root || !root || PB.busy === root || !PROOF.data) return;
  const still = docStill();
  const here = () => still() && PROOF.root === root && Boolean(PROOF.data) && !PB.root;
  PB.busy = root;
  const story = await api('/api/record_story').catch(() => null);
  if (story && here()) {
    pbBuild(story, PROOF.data);
    await afterPaint();
  }
  if (PB.busy === root) PB.busy = null;
  if (!story || !here()) return;
  if (!PB.cps.length) pbBuild(story, PROOF.data);
  if (Number.isFinite(at)) {
    PB.T = pbClamp(at, PB.axis.start, PB.axis.end);
    PB.x = PB.axis.x(PB.T);
    PB.u = PB.tape.u(PB.T);
  }
  pbMount();
  pbSwap(false);
  PROOF.root.classList.add('pb-on');
  PROOF.root.append(PB.root, PB.side);
  PB.blocks = [];
  PB.part = false;
  PB.shown = null;
  PB.done = 0;
  PB.drawn = {};
  PB.flash.clear();
  PB.caret = null;
  PB.sy = 0;
  PB.syTo = 0;
  PB.seek = null;
  PB.scrub = null;
  pbLayout();
  PB.watch = new ResizeObserver(() => pbLayout());
  PB.watch.observe(PB.view);
  PB.watch.observe(PB.track);
  PB.raf = 0;
  pbWake();
  clearTimeout(PB.timer);
  PB.timer = setTimeout(() => {
    if (!PB.root) return;
    PB.root.classList.remove('pb-enter');
    if (!PB.seek && !PB.scrub && PB.T < PB.axis.end - 1) pbPlay(true);
  }, 620);
}

function pbText() {
  if (!PB.steps.length) return null;
  const state = pbAt(pbFind(PB.steps, PB.T, (step) => step.end));
  return typeof state.text === 'string' && state.text.trim() ? state.text : null;
}

async function pbRestoreCopy(text, at) {
  const { root } = PROOF;
  if (!root || PB.busy === root) return;
  if (text === null) {
    toast('Only the word count was recorded here', true);
    return;
  }
  pbPlay(false);
  const still = docStill();
  PB.busy = root;
  try {
    if (typeof settle === 'function') await settle();
    if (typeof saveNow === 'function') await saveNow();
    if (!still() || PROOF.root !== root) return;
    const state = await api('/api/restore_copy', { source: text, at: Math.round(at) }).catch(() => null);
    if (!still()) return;
    if (!state || state.error) {
      toast((state && state.error) || 'Could not restore', true);
      return;
    }
    pbClose();
    load(state);
    if (typeof modeSet === 'function') modeSet('write');
    toast(`Opened ${state.made.replace(/\.txt$/, '')}`, 'ok');
  } finally {
    if (PB.busy === root) PB.busy = null;
  }
}

function pbDrop() {
  cancelAnimationFrame(PB.raf);
  PB.raf = 0;
  clearTimeout(PB.timer);
  if (PB.watch) PB.watch.disconnect();
  PB.watch = null;
  PB.root = null;
  PB.side = null;
  PB.playing = false;
  PB.seek = null;
  PB.scrub = null;
  PB.blocks = [];
  PB.at = null;
  PB.tipTo = null;
  PB.cur = null;
  PB.cps = [];
}

function pbClose() {
  if (!PB.root) return;
  const nodes = [PB.root, PB.side];
  const boxes = nodes.map((node) => (node.isConnected ? [node.getBoundingClientRect(), node.parentElement.getBoundingClientRect()] : null));
  const calm = modeCalm();
  pbDrop();
  if (PROOF.root) {
    PROOF.root.classList.remove('pb-on');
    pbSwap(true);
  }
  nodes.forEach((node, index) => {
    node.inert = true;
    if (calm || !node.isConnected || !boxes[index]) {
      node.remove();
      return;
    }
    const [box, base] = boxes[index];
    pbPin(node, box, base, pbZoom(node.parentElement, base));
    node.animate([{ opacity: 1, scale: 1 }, { opacity: 0, scale: 0.985 }], { duration: 160, easing: 'cubic-bezier(0.4, 0, 1, 1)' }).onfinish = () => node.remove();
  });
}

function pbKeys(event) {
  if (!PB.root || event.ctrlKey || event.metaKey || event.altKey) return false;
  const focus = document.activeElement;
  if ((event.key === ' ' || event.key === 'Enter') && focus && focus.matches('button, a, input, select, textarea')) return false;
  const runs = {
    ' ': () => pbPlay(!PB.playing),
    ArrowLeft: () => pbStep(-1),
    ArrowRight: () => pbStep(1),
    Home: () => pbSeek(PB.axis.start),
    End: () => pbSeek(PB.axis.end),
    Escape: () => pbClose(),
  };
  const run = runs[event.key];
  if (!run) return false;
  event.preventDefault();
  event.stopPropagation();
  if (!event.repeat || event.key.startsWith('Arrow')) run();
  return true;
}
