const AN = { open: null };

const AN_COLOURS = ['#e5484d', '#ffd23f', '#3e63dd', '#30a46c', '#1c2024'];
const AN_RED = '#e5484d';
const AN_YELLOW = '#ffd23f';
const AN_FACE = 'Segoe UI, Helvetica Neue, Arial, sans-serif';
const AN_PICTURE = /\.(png|jpe?g|webp|gif|bmp)$/i;
const AN_TOOLS = [
  ['arrow', 'Arrow', '<path d="M5 19 18 6M9.5 6H18v8.5"/>', 'a'],
  ['box', 'Box', '<rect x="4" y="6" width="16" height="12" rx="2.5"/>', 'r'],
  ['highlight', 'Highlight', '<path d="M4 20h16"/><path d="m8 15 7.5-9.5 3 2.4L11 17.4H8z"/>', 'h'],
  ['text', 'Text', '<path d="M5 6h14M12 6v13M9 19h6"/>', 't'],
];
const AN_SNAP = 6;
const AN_STEP = Math.PI / 12;

function anSnapTo(value, list, reach) {
  let best = null;
  for (const option of list) {
    const gap = Math.abs(option - value);
    if (gap <= reach && (best === null || gap < Math.abs(best - value))) best = option;
  }
  return best;
}

function anAngle(fromX, fromY, toX, toY) {
  const length = Math.hypot(toX - fromX, toY - fromY);
  const turn = Math.round(Math.atan2(toY - fromY, toX - fromX) / AN_STEP) * AN_STEP;
  return { x: fromX + Math.cos(turn) * length, y: fromY + Math.sin(turn) * length };
}

function anNum(value) {
  const out = Math.floor(Number(value) * 10 + 0.5) / 10;
  return String(out === 0 ? 0 : out);
}

function anEscape(text) {
  return String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#x27;');
}

function anLine(width) {
  return Math.max(2, Math.round(width / 320));
}

function anSize(width) {
  return Math.max(14, Math.round(width / 42));
}

function anArrowParts(mark) {
  const { x1, y1, x2, y2, line } = mark;
  const length = Math.hypot(x2 - x1, y2 - y1) || 1;
  const ux = (x2 - x1) / length;
  const uy = (y2 - y1) / length;
  const head = Math.min(line * 4.4, length * 0.6);
  const half = head * 0.55;
  const bx = x2 - ux * head;
  const by = y2 - uy * head;
  return [
    [x1, y1, bx + ux * head * 0.3, by + uy * head * 0.3],
    [x2, y2, bx - uy * half, by + ux * half, bx + uy * half, by - ux * half],
  ];
}

function anPart(mark) {
  const c = mark.color;
  if (mark.kind === 'highlight') return `<rect x="${anNum(mark.x)}" y="${anNum(mark.y)}" width="${anNum(mark.w)}" height="${anNum(mark.h)}" rx="2" fill="${c}" fill-opacity="0.42" style="mix-blend-mode:multiply"/>`;
  if (mark.kind === 'box') return `<rect x="${anNum(mark.x)}" y="${anNum(mark.y)}" width="${anNum(mark.w)}" height="${anNum(mark.h)}" rx="${anNum(mark.line * 1.5)}" fill="none" stroke="${c}" stroke-width="${anNum(mark.line)}"/>`;
  if (mark.kind === 'arrow') {
    const [[a, b, d, e], tip] = anArrowParts(mark);
    return (
      `<line x1="${anNum(a)}" y1="${anNum(b)}" x2="${anNum(d)}" y2="${anNum(e)}" stroke="${c}" stroke-width="${anNum(mark.line)}" stroke-linecap="round"/>` +
      `<polygon points="${tip.map(anNum).join(' ')}" fill="${c}" stroke="${c}" stroke-width="${anNum(mark.line * 0.5)}" stroke-linejoin="round"/>`
    );
  }
  const text = anEscape(mark.text);
  const place = `x="${anNum(mark.x)}" y="${anNum(mark.y)}" font-size="${anNum(mark.size)}" font-family="${AN_FACE}" font-weight="650"`;
  return `<text ${place} fill="none" stroke="#ffffff" stroke-width="${anNum(mark.size * 0.22)}" stroke-linejoin="round">${text}</text><text ${place} fill="${c}">${text}</text>`;
}

function annotateMarkup(marks) {
  return (marks || []).map(anPart).join('');
}

function annotateOverlay(marks, width, height) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'an-over');
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.setAttribute('preserveAspectRatio', 'none');
  svg.setAttribute('aria-hidden', 'true');
  svg.innerHTML = annotateMarkup(marks);
  return svg;
}

function annotatePicture(url, marks, width, height) {
  const box = h('div', { class: 'an-pic' }, h('img', { src: url, alt: '', draggable: 'false' }));
  if (marks && marks.length && width && height) box.append(annotateOverlay(marks, width, height));
  return box;
}

function anIcon(paths) {
  return `<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">${paths}</svg>`;
}

function anBounds(mark) {
  if (mark.kind === 'arrow') return { x: Math.min(mark.x1, mark.x2), y: Math.min(mark.y1, mark.y2), w: Math.abs(mark.x2 - mark.x1), h: Math.abs(mark.y2 - mark.y1) };
  if (mark.kind === 'text') return { x: mark.x, y: mark.y - mark.size, w: mark.size * 0.56 * mark.text.length, h: mark.size * 1.25 };
  return { x: mark.x, y: mark.y, w: mark.w, h: mark.h };
}

function anTidy(mark) {
  if ((mark.kind === 'box' || mark.kind === 'highlight') && (mark.w < 0 || mark.h < 0)) {
    if (mark.w < 0) Object.assign(mark, { x: mark.x + mark.w, w: -mark.w });
    if (mark.h < 0) Object.assign(mark, { y: mark.y + mark.h, h: -mark.h });
  }
  return mark;
}

function anTiny(mark, unit) {
  if (mark.kind === 'arrow') return Math.hypot(mark.x2 - mark.x1, mark.y2 - mark.y1) < 10 * unit;
  if (mark.kind === 'box' || mark.kind === 'highlight') return Math.abs(mark.w) < 6 * unit || Math.abs(mark.h) < 6 * unit;
  return !String(mark.text || '').trim();
}

function annotateOpen({ image, width, height, marks = [], title = '', onSave }) {
  if (AN.open) AN.open.close(false);
  const state = {
    marks: JSON.parse(JSON.stringify(marks || [])),
    past: [],
    future: [],
    tool: marks && marks.length ? null : 'arrow',
    color: AN_RED,
    picked: -1,
    drag: null,
    busy: false,
    typing: null,
    guides: [],
    knobs: '',
    queued: false,
    coarse: window.matchMedia('(pointer: coarse)').matches,
  };
  const ink = h('div', { class: 'an-ink' });
  const swatch = h('div', { class: 'an-swatches', role: 'radiogroup', 'aria-label': 'Colour' });
  const tools = h('div', { class: 'an-tools', role: 'radiogroup', 'aria-label': 'Tool' }, h('span', { class: 'an-thumb' }));
  AN_TOOLS.forEach(([name, label, paths, key]) => tools.append(h('button', { type: 'button', class: 'an-tool', 'data-tool': name, title: `${label} (${key.toUpperCase()})`, 'aria-label': label, 'aria-keyshortcuts': key.toUpperCase(), role: 'radio', html: anIcon(paths) })));
  AN_COLOURS.forEach((colour) => swatch.append(h('button', { type: 'button', class: 'an-swatch', 'data-color': colour, title: colour, 'aria-label': colour, role: 'radio', style: `--an-c:${colour}` })));
  const undo = h('button', { type: 'button', class: 'round small square an-undo', title: 'Undo (Ctrl+Z)', 'aria-label': 'Undo', html: anIcon('<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/>') });
  const drop = h('button', { type: 'button', class: 'round small square an-drop', title: 'Delete (Del)', 'aria-label': 'Delete', html: icon('trash', 16) });
  const cancel = h('button', { type: 'button', class: 'pill small quiet an-cancel', text: 'Cancel' });
  const done = h('button', { type: 'button', class: 'pill small solid an-done' }, h('span', { text: 'Done' }));
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'an-svg');
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  svg.setAttribute('preserveAspectRatio', 'none');
  const img = h('img', { class: 'an-img', src: image, alt: '', draggable: 'false' });
  const frame = h('div', { class: 'an-frame', style: `aspect-ratio:${width} / ${height}` }, img, svg, ink);
  const stage = h('div', { class: 'an-stage' }, frame);
  const head = h('div', { class: 'an-head' }, title ? h('b', { class: 'an-title', text: title }) : null, tools, h('span', { class: 'an-rule' }), swatch, h('span', { class: 'an-gap' }), undo, drop, cancel, done);
  const sheet = h('div', { class: 'an-sheet', role: 'dialog', 'aria-modal': 'true', 'aria-label': title || 'Mark up' }, head, stage);
  const back = h('div', { class: 'an-back' }, sheet);
  const unit = () => width / Math.max(1, frame.getBoundingClientRect().width);
  const fit = () => {
    const room = stage.getBoundingClientRect();
    const k = Math.min((room.width - 48) / width, (room.height - 48) / height, 2);
    frame.style.width = `${Math.max(120, width * k) / (UI.size || 1)}px`;
  };
  const point = (event) => {
    const box = frame.getBoundingClientRect();
    return { x: ((event.clientX - box.left) / box.width) * width, y: ((event.clientY - box.top) / box.height) * height };
  };
  const record = () => {
    state.past.push(JSON.stringify(state.marks));
    if (state.past.length > 80) state.past.shift();
    state.future = [];
  };
  const thumb = () => {
    const on = state.tool && tools.querySelector(`[data-tool="${state.tool}"]`);
    const glide = tools.querySelector('.an-thumb');
    glide.style.opacity = on ? '1' : '0';
    if (on) {
      glide.style.left = `${on.offsetLeft}px`;
      glide.style.width = `${on.offsetWidth}px`;
    }
  };
  const paint = () => {
    const u = unit();
    const reach = state.coarse ? 2 : 1;
    const mark = state.marks[state.picked];
    const knobs = mark && !state.typing ? `${state.picked}:${mark.kind}` : '';
    const still = knobs && knobs === state.knobs ? ' still' : '';
    state.knobs = knobs;
    const handle = (x, y, name) => `<circle class="an-handle${still}" data-h="${name}" cx="${anNum(x)}" cy="${anNum(y)}" r="${anNum(6.5 * u * (state.coarse ? 1.5 : 1))}" stroke-width="${anNum(2 * u)}"/><circle class="an-knob-hit" data-h="${name}" cx="${anNum(x)}" cy="${anNum(y)}" r="${anNum(14 * u * reach)}"/>`;
    const parts = state.marks.map((mark, index) => {
      let hit = '';
      if (mark.kind === 'arrow') hit = `<line class="an-hit" x1="${anNum(mark.x1)}" y1="${anNum(mark.y1)}" x2="${anNum(mark.x2)}" y2="${anNum(mark.y2)}" stroke-width="${anNum(mark.line + 14 * u * reach)}"/>`;
      else if (mark.kind === 'box') hit = `<rect class="an-hit" x="${anNum(mark.x)}" y="${anNum(mark.y)}" width="${anNum(mark.w)}" height="${anNum(mark.h)}" stroke-width="${anNum(mark.line + 14 * u * reach)}" fill="none"/>`;
      else if (mark.kind === 'text') {
        const b = anBounds(mark);
        hit = `<rect class="an-hit an-fill" x="${anNum(b.x)}" y="${anNum(b.y)}" width="${anNum(b.w)}" height="${anNum(b.h)}"/>`;
      }
      return `<g class="an-mark${index === state.picked ? ' on' : ''}" data-i="${index}">${state.typing && state.typing.index === index ? '' : anPart(mark)}${hit}</g>`;
    });
    let handles = '';
    if (mark && !state.typing) {
      if (mark.kind === 'arrow') handles = handle(mark.x1, mark.y1, 'a') + handle(mark.x2, mark.y2, 'b');
      else if (mark.kind === 'box' || mark.kind === 'highlight') {
        const { x, y, w, h: tall } = mark;
        const side = (cx, cy, name) => `<rect class="an-edge${still}" data-h="${name}" x="${anNum(cx - (name === 'n' || name === 's' ? 7 : 2.5) * u)}" y="${anNum(cy - (name === 'n' || name === 's' ? 2.5 : 7) * u)}" width="${anNum((name === 'n' || name === 's' ? 14 : 5) * u)}" height="${anNum((name === 'n' || name === 's' ? 5 : 14) * u)}" rx="${anNum(2.5 * u)}" stroke-width="${anNum(1.5 * u)}"/><circle class="an-knob-hit" data-h="${name}" cx="${anNum(cx)}" cy="${anNum(cy)}" r="${anNum(12 * u * reach)}"/>`;
        const sides = Math.abs(w) > 40 * u && Math.abs(tall) > 40 * u ? side(x + w / 2, y, 'n') + side(x + w / 2, y + tall, 's') + side(x, y + tall / 2, 'w') + side(x + w, y + tall / 2, 'e') : '';
        handles = sides + handle(x, y, 'nw') + handle(x + w, y, 'ne') + handle(x, y + tall, 'sw') + handle(x + w, y + tall, 'se');
      }
      else {
        const b = anBounds(mark);
        handles = `<rect class="an-outline" x="${anNum(b.x - 4 * u)}" y="${anNum(b.y - 3 * u)}" width="${anNum(b.w + 8 * u)}" height="${anNum(b.h + 6 * u)}" rx="${anNum(4 * u)}" stroke-width="${anNum(1.5 * u)}"/>`;
      }
    }
    const guides = state.guides.map((guide) => ('x' in guide ? `<line class="an-guide" x1="${anNum(guide.x)}" y1="0" x2="${anNum(guide.x)}" y2="${height}" stroke-width="${anNum(u)}"/>` : `<line class="an-guide" x1="0" y1="${anNum(guide.y)}" x2="${width}" y2="${anNum(guide.y)}" stroke-width="${anNum(u)}"/>`)).join('');
    svg.innerHTML = parts.join('') + guides + handles;
    tools.querySelectorAll('.an-tool').forEach((button) => button.setAttribute('aria-checked', String(button.dataset.tool === state.tool)));
    const colour = mark ? mark.color : state.color;
    swatch.querySelectorAll('.an-swatch').forEach((button) => button.setAttribute('aria-checked', String(button.dataset.color === colour)));
    undo.disabled = !state.past.length;
    drop.disabled = !mark;
    frame.dataset.tool = state.tool || 'pick';
    thumb();
  };
  const typeAt = (index, before = JSON.stringify(state.marks)) => {
    const mark = state.marks[index];
    if (!mark || mark.kind !== 'text') return;
    const box = frame.getBoundingClientRect();
    const k = box.width / width / (UI.size || 1);
    const field = h('input', { class: 'an-type', type: 'text', maxlength: '160', spellcheck: 'true', 'aria-label': 'Text' });
    field.value = mark.text;
    field.style.left = `${mark.x * k}px`;
    field.style.top = `${(mark.y - mark.size) * k}px`;
    field.style.fontSize = `${mark.size * k}px`;
    field.style.color = mark.color;
    state.typing = { index, field, before };
    ink.replaceChildren(field);
    paint();
    requestAnimationFrame(() => {
      field.focus();
      field.select();
    });
    const finish = (keep) => {
      if (!state.typing || state.typing.field !== field) return;
      const { before } = state.typing;
      state.typing = null;
      field.remove();
      const text = field.value.replace(/\s+/g, ' ').trim();
      if (!keep || !text) {
        if (!text && keep) {
          state.marks.splice(index, 1);
          state.picked = -1;
        } else if (!keep && !mark.text) state.marks.splice(index, 1);
      } else mark.text = text;
      if (before !== JSON.stringify(state.marks)) {
        state.past.push(before);
        state.future = [];
      }
      if (!state.marks[state.picked]) state.picked = -1;
      paint();
    };
    field.addEventListener('keydown', (event) => {
      event.stopPropagation();
      if (event.key === 'Enter') {
        event.preventDefault();
        finish(true);
      } else if (event.key === 'Escape') {
        event.preventDefault();
        finish(false);
      }
    });
    field.addEventListener('input', () => {
      mark.text = field.value;
    });
    field.addEventListener('blur', () => finish(true));
  };
  const choose = (tool) => {
    state.tool = state.tool === tool ? null : tool;
    state.picked = -1;
    paint();
  };
  tools.addEventListener('click', (event) => {
    const button = event.target.closest('.an-tool');
    if (button) choose(button.dataset.tool);
  });
  swatch.addEventListener('click', (event) => {
    const button = event.target.closest('.an-swatch');
    if (!button) return;
    state.color = button.dataset.color;
    const mark = state.marks[state.picked];
    if (mark && mark.color !== state.color) {
      record();
      mark.color = state.color;
    }
    paint();
  });
  const stepBack = () => {
    if (!state.past.length) return;
    state.future.push(JSON.stringify(state.marks));
    state.marks = JSON.parse(state.past.pop());
    state.picked = -1;
    paint();
  };
  const stepOn = () => {
    if (!state.future.length) return;
    state.past.push(JSON.stringify(state.marks));
    state.marks = JSON.parse(state.future.pop());
    state.picked = -1;
    paint();
  };
  const remove = () => {
    if (!state.marks[state.picked]) return;
    record();
    state.marks.splice(state.picked, 1);
    state.picked = -1;
    paint();
  };
  undo.addEventListener('click', stepBack);
  drop.addEventListener('click', remove);
  svg.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || state.busy) return;
    if (state.typing) {
      state.typing.field.blur();
      return;
    }
    event.preventDefault();
    const at = point(event);
    const before = JSON.stringify(state.marks);
    state.coarse = event.pointerType === 'touch' || event.pointerType === 'pen' || window.matchMedia('(pointer: coarse)').matches;
    const knob = event.target.closest('.an-handle, .an-edge, .an-knob-hit');
    const hit = event.target.closest('.an-mark');
    let drag = null;
    if (knob && state.marks[state.picked]) drag = { kind: 'handle', name: knob.dataset.h, index: state.picked };
    else if (hit && (!state.tool || hit.classList.contains('on'))) {
      state.picked = Number(hit.dataset.i);
      drag = { kind: 'move', index: state.picked };
    } else if (state.tool === 'text') {
      const size = anSize(width);
      state.marks.push({ kind: 'text', color: state.color, x: at.x, y: at.y + size * 0.36, size, text: '' });
      state.picked = state.marks.length - 1;
      typeAt(state.picked, before);
      return;
    } else if (state.tool) {
      const line = anLine(width);
      const colour = state.tool === 'highlight' && state.color === AN_RED ? AN_YELLOW : state.color;
      const made = state.tool === 'arrow' ? { kind: 'arrow', color: colour, x1: at.x, y1: at.y, x2: at.x, y2: at.y, line } : { kind: state.tool, color: colour, x: at.x, y: at.y, w: 0, h: 0, ...(state.tool === 'box' ? { line } : {}) };
      state.marks.push(made);
      state.picked = state.marks.length - 1;
      drag = { kind: 'draw', index: state.picked };
    } else if (hit) {
      state.picked = Number(hit.dataset.i);
      drag = { kind: 'move', index: state.picked };
    } else {
      state.picked = -1;
      paint();
      return;
    }
    drag.start = at;
    drag.before = before;
    drag.origin = JSON.parse(JSON.stringify(state.marks[drag.index]));
    drag.moved = false;
    drag.lines = lines(drag.index);
    state.drag = drag;
    svg.setPointerCapture(event.pointerId);
    paint();
  });
  const lines = (skip) => {
    const xs = [0, width / 2, width];
    const ys = [0, height / 2, height];
    state.marks.forEach((item, index) => {
      if (index === skip) return;
      if (item.kind === 'arrow') {
        xs.push(item.x1, item.x2);
        ys.push(item.y1, item.y2);
        return;
      }
      const b = anBounds(item);
      xs.push(b.x, b.x + b.w / 2, b.x + b.w);
      ys.push(b.y, b.y + b.h / 2, b.y + b.h);
    });
    return { xs, ys };
  };
  const snapPoint = (spot, drag, free) => {
    if (free) return spot;
    const reach = AN_SNAP * unit() * (state.coarse ? 1.6 : 1);
    const x = anSnapTo(spot.x, drag.lines.xs, reach);
    const y = anSnapTo(spot.y, drag.lines.ys, reach);
    if (x !== null) state.guides.push({ x });
    if (y !== null) state.guides.push({ y });
    return { x: x === null ? spot.x : x, y: y === null ? spot.y : y };
  };
  const snapShift = (edges, list, free) => {
    if (free) return 0;
    const reach = AN_SNAP * unit() * (state.coarse ? 1.6 : 1);
    let best = null;
    for (const edge of edges) {
      const found = anSnapTo(edge, list, reach);
      if (found !== null && (best === null || Math.abs(found - edge) < Math.abs(best.to - best.from))) best = { from: edge, to: found };
    }
    return best ? best.to - best.from : 0;
  };
  const steer = (event) => {
    const drag = state.drag;
    if (!drag) return;
    const free = event.altKey;
    const square = event.shiftKey;
    state.guides = [];
    const raw = point(event);
    let dx = raw.x - drag.start.x;
    let dy = raw.y - drag.start.y;
    if (Math.hypot(dx, dy) > 2 * unit()) drag.moved = true;
    const mark = state.marks[drag.index];
    const o = drag.origin;
    if (!mark) return;
    if (drag.kind === 'draw') {
      if (mark.kind === 'arrow') {
        const end = square ? anAngle(o.x1, o.y1, raw.x, raw.y) : snapPoint(raw, drag, free);
        Object.assign(mark, { x2: end.x, y2: end.y });
      } else {
        const end = snapPoint(raw, drag, free || square);
        let w = end.x - o.x;
        let tall = end.y - o.y;
        if (square) {
          const side = Math.max(Math.abs(w), Math.abs(tall));
          w = Math.sign(w || 1) * side;
          tall = Math.sign(tall || 1) * side;
        }
        Object.assign(mark, { w, h: tall });
      }
    } else if (drag.kind === 'move') {
      if (square) {
        if (Math.abs(dx) > Math.abs(dy)) dy = 0;
        else dx = 0;
      }
      if (mark.kind === 'arrow') {
        const xs = [o.x1 + dx, o.x2 + dx];
        const ys = [o.y1 + dy, o.y2 + dy];
        const sx = square && dx === 0 ? 0 : snapShift(xs, drag.lines.xs, free);
        const sy = square && dy === 0 ? 0 : snapShift(ys, drag.lines.ys, free);
        if (sx) state.guides.push({ x: xs.find((edge) => drag.lines.xs.includes(edge + sx)) + sx });
        if (sy) state.guides.push({ y: ys.find((edge) => drag.lines.ys.includes(edge + sy)) + sy });
        Object.assign(mark, { x1: o.x1 + dx + sx, y1: o.y1 + dy + sy, x2: o.x2 + dx + sx, y2: o.y2 + dy + sy });
      } else {
        const b = anBounds(o);
        const xs = [b.x + dx, b.x + b.w / 2 + dx, b.x + b.w + dx];
        const ys = [b.y + dy, b.y + b.h / 2 + dy, b.y + b.h + dy];
        const sx = square && dx === 0 ? 0 : snapShift(xs, drag.lines.xs, free);
        const sy = square && dy === 0 ? 0 : snapShift(ys, drag.lines.ys, free);
        if (sx) state.guides.push({ x: xs.find((edge) => drag.lines.xs.includes(edge + sx)) + sx });
        if (sy) state.guides.push({ y: ys.find((edge) => drag.lines.ys.includes(edge + sy)) + sy });
        Object.assign(mark, { x: o.x + dx + sx, y: o.y + dy + sy });
      }
    } else if (mark.kind === 'arrow') {
      const fixed = drag.name === 'a' ? { x: o.x2, y: o.y2 } : { x: o.x1, y: o.y1 };
      const end = square ? anAngle(fixed.x, fixed.y, raw.x, raw.y) : snapPoint(raw, drag, free);
      if (drag.name === 'a') Object.assign(mark, { x1: end.x, y1: end.y });
      else Object.assign(mark, { x2: end.x, y2: end.y });
    } else {
      const name = drag.name;
      const left = name.includes('w');
      const right = name.includes('e');
      const top = name.includes('n');
      const bottom = name.includes('s');
      const end = snapPoint(raw, drag, free || (square && name.length === 2));
      let x0 = o.x;
      let y0 = o.y;
      let x1 = o.x + o.w;
      let y1 = o.y + o.h;
      if (left) x0 = end.x;
      if (right) x1 = end.x;
      if (top) y0 = end.y;
      if (bottom) y1 = end.y;
      if (square && name.length === 2 && o.w && o.h) {
        const ratio = Math.abs(o.w / o.h);
        const w = x1 - x0;
        const tall = y1 - y0;
        if (Math.abs(w) / ratio > Math.abs(tall)) {
          const fit = (Math.sign(tall || 1) * Math.abs(w)) / ratio;
          if (top) y0 = y1 - fit;
          else y1 = y0 + fit;
        } else {
          const fit = Math.sign(w || 1) * Math.abs(tall) * ratio;
          if (left) x0 = x1 - fit;
          else x1 = x0 + fit;
        }
      }
      Object.assign(mark, { x: x0, y: y0, w: x1 - x0, h: y1 - y0 });
    }
    if (!state.queued) {
      state.queued = true;
      requestAnimationFrame(() => {
        state.queued = false;
        paint();
      });
    }
  };
  svg.addEventListener('pointermove', steer);
  const release = () => {
    const drag = state.drag;
    if (!drag) return;
    state.drag = null;
    state.guides = [];
    const mark = state.marks[drag.index];
    if (mark) anTidy(mark);
    if (drag.kind === 'draw' && mark && anTiny(mark, unit())) {
      state.marks.splice(drag.index, 1);
      state.picked = -1;
    } else if (drag.before !== JSON.stringify(state.marks)) {
      state.past.push(drag.before);
      state.future = [];
    }
    paint();
  };
  svg.addEventListener('pointerup', release);
  svg.addEventListener('pointercancel', release);
  svg.addEventListener('dblclick', (event) => {
    const hit = event.target.closest('.an-mark');
    if (!hit) return;
    const index = Number(hit.dataset.i);
    if (state.marks[index] && state.marks[index].kind === 'text') {
      state.picked = index;
      typeAt(index);
    }
  });
  const keys = (event) => {
    if (!back.isConnected || state.typing) return;
    if (event.key === 'Shift' || event.key === 'Alt') {
      if (state.drag) event.preventDefault();
      restyle(event);
      return;
    }
    const mod = event.ctrlKey || event.metaKey;
    if (mod && event.key.toLowerCase() === 'z') {
      event.preventDefault();
      event.shiftKey ? stepOn() : stepBack();
    } else if (mod && event.key.toLowerCase() === 'y') {
      event.preventDefault();
      stepOn();
    } else if (event.key === 'Delete' || event.key === 'Backspace') {
      event.preventDefault();
      remove();
    } else if (event.key === 'Escape') {
      event.preventDefault();
      if (state.picked >= 0) {
        state.picked = -1;
        paint();
      } else close(false);
    } else if (!mod && /^[1-4]$/.test(event.key)) {
      choose(AN_TOOLS[Number(event.key) - 1][0]);
    } else if (!mod && !event.altKey && AN_TOOLS.some((tool) => tool[3] === event.key.toLowerCase())) {
      const tool = AN_TOOLS.find((item) => item[3] === event.key.toLowerCase())[0];
      if (state.tool !== tool) choose(tool);
    } else if (!mod && event.key.toLowerCase() === 'v') {
      state.tool = null;
      paint();
    } else if (mod && event.key.toLowerCase() === 'd' && state.marks[state.picked]) {
      event.preventDefault();
      record();
      const copy = JSON.parse(JSON.stringify(state.marks[state.picked]));
      const shift = 12 * unit();
      if (copy.kind === 'arrow') Object.assign(copy, { x1: copy.x1 + shift, y1: copy.y1 + shift, x2: copy.x2 + shift, y2: copy.y2 + shift });
      else Object.assign(copy, { x: copy.x + shift, y: copy.y + shift });
      state.marks.push(copy);
      state.picked = state.marks.length - 1;
      paint();
    } else if (event.key.startsWith('Arrow') && state.marks[state.picked]) {
      event.preventDefault();
      const step = (event.shiftKey ? 10 : 1) * unit();
      const dx = event.key === 'ArrowLeft' ? -step : event.key === 'ArrowRight' ? step : 0;
      const dy = event.key === 'ArrowUp' ? -step : event.key === 'ArrowDown' ? step : 0;
      const mark = state.marks[state.picked];
      if (!event.repeat || !state.nudging) record();
      state.nudging = true;
      if (mark.kind === 'arrow') Object.assign(mark, { x1: mark.x1 + dx, y1: mark.y1 + dy, x2: mark.x2 + dx, y2: mark.y2 + dy });
      else Object.assign(mark, { x: mark.x + dx, y: mark.y + dy });
      paint();
    } else return;
    event.stopPropagation();
  };
  const close = (saved) => {
    window.removeEventListener('keydown', keys, true);
    window.removeEventListener('keyup', settle, true);
    window.removeEventListener('resize', fit);
    document.documentElement.classList.remove('an-open');
    if (AN.open && AN.open.back === back) AN.open = null;
    conceal(back, true);
    return saved;
  };
  cancel.addEventListener('click', () => close(false));
  back.addEventListener('pointerdown', (event) => {
    if (event.target === back) close(false);
  });
  done.addEventListener('click', async () => {
    if (state.busy) return;
    if (state.typing) state.typing.field.blur();
    state.busy = true;
    done.classList.add('busy');
    let ok = false;
    try {
      ok = await onSave(state.marks.map(anTidy));
    } catch (error) {
      toast(plainError(error && error.message) || 'Could not save the marks', true);
    }
    state.busy = false;
    done.classList.remove('busy');
    if (ok !== false) close(true);
  });
  const restyle = (event) => {
    if ((event.key === 'Shift' || event.key === 'Alt') && state.drag && state.last) steer({ clientX: state.last.clientX, clientY: state.last.clientY, shiftKey: event.shiftKey, altKey: event.altKey });
  };
  const settle = (event) => {
    if (event.key.startsWith('Arrow')) state.nudging = false;
    restyle(event);
  };
  const remember = (event) => {
    state.last = { clientX: event.clientX, clientY: event.clientY };
  };
  svg.addEventListener('pointermove', remember);
  window.addEventListener('keydown', keys, true);
  window.addEventListener('keyup', settle, true);
  window.addEventListener('resize', fit);
  focusKeep(back);
  document.body.append(back);
  document.documentElement.classList.add('an-open');
  AN.open = { back, close, state, paint };
  fit();
  paint();
  requestAnimationFrame(() => {
    fit();
    paint();
    tools.classList.add('ready');
    done.focus({ preventScroll: true });
  });
  return AN.open;
}

function anFigureSrc(text) {
  const lines = String(text || '').split('\n');
  const line = lines.find((item) => /^\s*src\s*:/i.test(item));
  if (line) return line.replace(/^\s*src\s*:\s*/i, '').trim();
  const short = String(text || '').match(/!\[[^\]]*\]\(([^)\s]+)/);
  return short ? short[1] : '';
}

function anFigureWith(text, src) {
  const lines = String(text || '').split('\n');
  const at = lines.findIndex((item) => /^\s*src\s*:/i.test(item));
  if (at >= 0) {
    lines[at] = lines[at].replace(/^(\s*src\s*:\s*).*$/i, `$1${src}`);
    return lines.join('\n');
  }
  return String(text || '').replace(/(!\[[^\]]*\]\()([^)\s]+)/, (whole, lead) => `${lead}${src}`);
}

function annotateCan(node) {
  if (!node || node.type.name !== 'figureBlock' || !['figure', 'image'].includes(node.attrs.kind)) return false;
  const src = anFigureSrc(node.attrs.src);
  return AN_PICTURE.test(src) || /\.marked\.svg$/i.test(src);
}

async function annotateFigure(pos) {
  const node = FLOW.editor && FLOW.editor.state.doc.nodeAt(pos);
  if (!annotateCan(node) || !S.path) return;
  const essay = S.path;
  const uid = node.attrs.uid;
  const src = anFigureSrc(node.attrs.src);
  let found = null;
  try {
    found = await api('/api/annotate_load', { path: essay, src });
  } catch (error) {
    found = null;
  }
  if (S.path !== essay) return;
  if (!found || found.error) {
    toast((found && found.error) || 'Could not open the picture', true);
    return;
  }
  annotateOpen({
    image: found.image,
    width: found.width,
    height: found.height,
    marks: found.marks,
    title: 'Mark up',
    onSave: async (marks) => {
      const reply = await api('/api/annotate_save', { path: essay, src, marks });
      if (!reply || reply.error) {
        toast((reply && reply.error) || 'Could not save the marks', true);
        return false;
      }
      if (S.path !== essay || !FLOW.editor) return true;
      let at = null;
      FLOW.editor.state.doc.descendants((item, offset) => {
        if (at === null && item.type.name === 'figureBlock' && item.attrs.uid === uid) at = offset;
      });
      const current = at === null ? null : FLOW.editor.state.doc.nodeAt(at);
      if (!current) return true;
      const text = anFigureWith(current.attrs.src, reply.src);
      const old = FLOW.crops.get(current.attrs.src);
      if (old) FLOW.crops.set(text, { ...old, stale: true });
      if (text !== current.attrs.src) FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(at, null, { ...current.attrs, src: text }));
      else schedule(0);
      return true;
    },
  });
}
