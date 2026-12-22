const ARROW_STYLES = [
  { loops: [0.45], bend: 0.22, head: 'open' },
  { wiggle: [7, 3.5], bend: 0.14, head: 'barb' },
  { loops: [0.3, 0.6], bend: 0.3, head: 'open', size: 0.75 },
  { bend: 0.4, head: 'fill', dash: true },
  { loops: [0.58], wiggle: [4, 2], bend: -0.24, head: 'barb' },
  { curl: true, bend: 0.26, head: 'open' },
  { loops: [0.5], bend: -0.32, head: 'fill', size: 1.25 },
];

const TOUR_STEPS = [
  {
    title: 'This is Manicule',
    text: 'These pages are your PDF.',
    centre: true,
  },
  {
    title: 'Write on the page',
    text: 'Click and type. Ctrl+B for bold.',
    show: () => tourEdit(),
    hide: () => deselect(),
    points: [() => S.edit && S.edit.ta, () => $('.fmtbar .is-bold')],
  },
  {
    title: 'Add a block',
    text: 'Tables, charts, maps, equations.',
    show: () => reveal($('#palette')),
    hide: () => conceal($('#palette')),
    points: [() => [...document.querySelectorAll('#palette .palette-grid button')].find((tile) => tile.title === 'Chart'), () => $('#palette .palette-help')],
  },
  {
    title: 'Or add it right here',
    text: 'Point between blocks, press +.',
    show: () => {
      const strip = [...document.querySelectorAll('#pages .ins')].find((item) => item.getBoundingClientRect().top > 120);
      if (strip) {
        strip.classList.add('tour-show');
        TOUR.shown = strip;
      }
    },
    hide: () => TOUR.shown && TOUR.shown.classList.remove('tour-show'),
    points: [() => TOUR.shown && TOUR.shown.querySelector('.ins-plus')],
  },
  {
    title: 'Move, copy or delete',
    text: 'Drag the handle to move it.',
    show: () => tourEdit(),
    hide: () => deselect(),
    points: [() => $('#pages .grip'), () => unionOf(['Move up', 'Move down', 'Make a copy', 'Delete'].map((title) => $(`.fmtbar [title="${title}"]`)))],
  },
  {
    title: 'Pages',
    text: 'Add, copy or drag pages.',
    show: () => {
      const page = [...$('#pages').children].find((item) => item.querySelector('.page-move'));
      if (!page) return;
      page.classList.add('tour-tools');
      TOUR.page = page;
      const scroll = $('#scroll');
      glideScroll(scroll, scroll.scrollTop + scrollUnits(scroll, page.getBoundingClientRect().top - scroll.getBoundingClientRect().top - 120));
    },
    hide: () => TOUR.page && TOUR.page.classList.remove('tour-tools'),
    points: [() => TOUR.page && TOUR.page.querySelector('.page-dup'), () => TOUR.page && TOUR.page.querySelector('.page-move'), () => TOUR.page && TOUR.page.querySelector('.page-add')],
  },
  {
    title: 'Select many at once',
    text: 'Drag on empty space to box blocks.',
    show: () => demoMarquee(),
    hide: () => endMarqueeDemo(),
    points: [() => TOUR.demo],
  },
  { title: 'Get your PDF', text: 'It saves itself. Export when ready.', points: [() => $('#export')] },
];

function scrollUnits(scroll, px) {
  const seen = scroll.getBoundingClientRect().height;
  return seen && scroll.clientHeight ? (px * scroll.clientHeight) / seen : px;
}

function tourEdit() {
  const range = S.ranges.find((item) => item.kind === 'para') || S.ranges.find((item) => TEXT_KINDS.has(item.kind));
  if (!range) return;
  scrollToRange(range);
  select(range);
}

const TOUR = { index: 0, root: null, demo: null, arrows: 0 };

const TOUR_PHONE = {
  'This is Manicule': { text: 'Write here. It formats itself.' },
  'Just type': { text: 'Tap anywhere and write.', show: null, points: [() => (typeof flowTourLine === 'function' ? flowTourLine() : null)], avoid: [] },
  'Insert anything': { text: 'Tap Insert, or type / on an empty line.', points: [() => $('#palette')] },
  'Change a chart, table or picture': { text: 'Tap it to edit.' },
  'Your outline': null,
  'Word count': { show: () => tourBlur() },
  'Write or preview': { text: 'Preview shows the printed pages.', show: () => tourBlur(), points: [() => $('#dock .view-switch') || $('#dock')] },
  Export: { show: () => tourBlur() },
};

function tourPhone() {
  return typeof phoneOn === 'function' && phoneOn();
}

function tourBlur() {
  const here = document.activeElement;
  if (here && here.closest && here.closest('.ProseMirror') && here.blur) here.blur();
}

function tourPhoneSteps() {
  if (!tourPhone() || typeof FLOW === 'undefined' || !FLOW.on || TOUR_STEPS.every((step) => step.phone)) return;
  const current = TOUR_STEPS[TOUR.index];
  const steps = TOUR_STEPS.filter((step) => step.phone || TOUR_PHONE[step.title] !== null).map((step) => (step.phone ? step : { ...step, ...(TOUR_PHONE[step.title] || {}), phone: true }));
  TOUR_STEPS.splice(0, TOUR_STEPS.length, ...steps);
  const at = current ? TOUR_STEPS.findIndex((step) => step.title === current.title) : -1;
  TOUR.index = Math.max(0, Math.min(TOUR_STEPS.length - 1, at < 0 ? TOUR.index : at));
}

function tourDock(note, union, height) {
  note.classList.remove('dock-top');
  note.classList.add('dock-bottom');
  const low = note.offsetHeight;
  const under = Math.max(0, union.bottom + 12 - (height - low));
  note.classList.replace('dock-bottom', 'dock-top');
  const high = note.offsetHeight;
  const over = Math.max(0, high + 12 - union.top);
  const left = Math.max(0, (window.innerWidth - note.offsetWidth) / 2);
  if (under <= over) {
    note.classList.replace('dock-top', 'dock-bottom');
    return [left, height - low];
  }
  return [left, 0];
}

function tourHold() {
  if (TOUR.held || typeof toast !== 'function') return;
  TOUR.held = true;
  const baseToast = toast;
  toast = function () {
    TOUR.lastToast = { args: [...arguments], at: performance.now() };
    if (TOUR.root && tourPhone()) {
      TOUR.pending = [...arguments];
      return;
    }
    return baseToast.apply(this, arguments);
  };
}

function tourHush() {
  const node = document.getElementById('toast');
  if (!tourPhone() || !node || node.hidden || node.classList.contains('leaving') || !TOUR.lastToast) return;
  TOUR.pending = TOUR.lastToast.args;
  conceal(node);
}

function tourReplay() {
  const seen = TOUR.lastToast;
  const acted = seen && Array.isArray(seen.args[2]) && seen.args[2].length && seen.at >= (TOUR.startedAt || 0) - 10000;
  const args = TOUR.pending || (acted ? seen.args : null);
  const path = S.path;
  TOUR.pending = null;
  if (args) setTimeout(() => !TOUR.root && S.path === path && !document.documentElement.classList.contains('home') && toast(...args), 420);
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', tourHold);
else setTimeout(tourHold);

function unionOf(items) {
  const rects = items.filter(Boolean).map((item) => item.getBoundingClientRect());
  if (!rects.length) return null;
  const left = Math.min(...rects.map((r) => r.left));
  const top = Math.min(...rects.map((r) => r.top));
  const right = Math.max(...rects.map((r) => r.right));
  const bottom = Math.max(...rects.map((r) => r.bottom));
  return { getBoundingClientRect: () => ({ left, top, right, bottom, width: right - left, height: bottom - top }) };
}

function demoMarquee() {
  const first = document.querySelector('#pages .hit[data-id]');
  if (!first) return;
  const page = first.closest('.page');
  const scroll = $('#scroll');
  glideScroll(scroll, scroll.scrollTop + scrollUnits(scroll, first.getBoundingClientRect().top - scroll.getBoundingClientRect().top - 160));
  const hits = [...page.querySelectorAll('.hit[data-id]')].slice(0, 3);
  if (!hits.length) return;
  const rects = hits.map((hit) => hit.getBoundingClientRect());
  const left = Math.min(...rects.map((r) => r.left)) - 26;
  const top = Math.min(...rects.map((r) => r.top)) - 16;
  const right = Math.max(...rects.map((r) => r.right)) - 60;
  const bottom = Math.max(...rects.map((r) => r.bottom)) + 14;
  const rect = { left, top, right, bottom, width: right - left, height: bottom - top };
  TOUR.demo = { getBoundingClientRect: () => rect };
  TOUR.demoHits = hits;
  const box = h('div', { class: 'tour-demo-box', style: `left:${left}px;top:${top}px;width:${rect.width}px;height:${rect.height}px` });
  TOUR.demoBox = box;
  document.body.append(box);
  hits.forEach((hit, index) => {
    hit.style.setProperty('--demo-delay', `${0.5 + index * 0.25}s`);
    hit.classList.add('tour-demo-hit');
  });
}

function endMarqueeDemo() {
  if (TOUR.demoBox) TOUR.demoBox.remove();
  (TOUR.demoHits || []).forEach((hit) => hit.classList.remove('tour-demo-hit'));
  TOUR.demo = TOUR.demoBox = null;
  TOUR.demoHits = [];
}

function arrowPath(a, b, side, style) {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const length = Math.hypot(dx, dy) || 1;
  if (length < 90) style = { ...style, loops: [], curl: false, wiggle: null, bend: style.bend * 0.6 };
  const nx = (-dy / length) * side;
  const ny = (dx / length) * side;
  const bend = Math.max(-120, Math.min(120, length * style.bend));
  const c = { x: (a.x + b.x) / 2 + nx * bend, y: (a.y + b.y) / 2 + ny * bend };
  const radius = Math.max(10, Math.min(30, length * 0.09)) * (style.size || 1);
  const points = [];
  const total = 180;
  for (let i = 0; i <= total; i += 1) {
    const t = i / total;
    let x = (1 - t) ** 2 * a.x + 2 * (1 - t) * t * c.x + t * t * b.x;
    let y = (1 - t) ** 2 * a.y + 2 * (1 - t) * t * c.y + t * t * b.y;
    let tx = 2 * (1 - t) * (c.x - a.x) + 2 * t * (b.x - c.x);
    let ty = 2 * (1 - t) * (c.y - a.y) + 2 * t * (b.y - c.y);
    const size = Math.hypot(tx, ty) || 1;
    tx /= size;
    ty /= size;
    let along = 0;
    let across = 0;
    (style.loops || []).forEach((at) => {
      const u = (t - at) / 0.16;
      if (u > 0 && u < 1) {
        along += radius * Math.sin(2 * Math.PI * u);
        across += radius * (1 - Math.cos(2 * Math.PI * u)) * side;
      }
    });
    if (style.wiggle) {
      const [amp, waves] = style.wiggle;
      across += amp * Math.sin(2 * Math.PI * waves * t) * Math.sin(Math.PI * t);
    }
    if (style.curl && t < 0.22) {
      const u = t / 0.22;
      const spin = (1 - u) * radius * 0.9;
      along += spin * Math.sin(4 * Math.PI * u);
      across += spin * (1 - Math.cos(4 * Math.PI * u)) * -side;
    }
    x += tx * along - ty * across;
    y += ty * along + tx * across;
    points.push(`${x.toFixed(1)} ${y.toFixed(1)}`);
  }
  const [px, py] = points[total - 6].split(' ').map(Number);
  let hx = b.x - px;
  let hy = b.y - py;
  const size = Math.hypot(hx, hy) || 1;
  hx /= size;
  hy /= size;
  const wing = (angle, reach = 15) => {
    const cos = Math.cos(angle);
    const sin = Math.sin(angle);
    return `${(b.x - reach * (hx * cos - hy * sin)).toFixed(1)} ${(b.y - reach * (hx * sin + hy * cos)).toFixed(1)}`;
  };
  const tip = `${b.x.toFixed(1)} ${b.y.toFixed(1)}`;
  let head = `M ${wing(0.48)} L ${tip} L ${wing(-0.48)}`;
  if (style.head === 'barb') head = `M ${wing(0.62, 17)} Q ${wing(0.25, 8)} ${tip} M ${tip} L ${wing(-0.4, 11)}`;
  if (style.head === 'fill') head = `M ${wing(0.42, 16)} L ${tip} L ${wing(-0.42, 16)} Q ${wing(0, 10)} ${wing(0.42, 16)} Z`;
  return { line: `M ${points.join(' L ')}`, head, fill: style.head === 'fill', dash: Boolean(style.dash), points };
}

function tourMerge(holes, width = window.innerWidth, height = window.innerHeight) {
  const list = holes.map((r) => ({ ...r }));
  const big = (r) => r.width * r.height > width * height * 0.18;
  for (let i = 0; i < list.length; i += 1) {
    for (let j = i + 1; j < list.length; j += 1) {
      const a = list[i];
      const b = list[j];
      const small = Math.min(a.width * a.height, b.width * b.height);
      const large = Math.max(a.width * a.height, b.width * b.height);
      if (big(a) || big(b) || large > small * 4) continue;
      const wide = Math.min(a.left + a.width, b.left + b.width) - Math.max(a.left, b.left);
      const tall = Math.min(a.top + a.height, b.top + b.height) - Math.max(a.top, b.top);
      if (wide <= 0 || tall <= 0 || wide * tall < small * 0.4) continue;
      const left = Math.min(a.left, b.left);
      const top = Math.min(a.top, b.top);
      list[i] = { left, top, width: Math.max(a.left + a.width, b.left + b.width) - left, height: Math.max(a.top + a.height, b.top + b.height) - top };
      list.splice(j, 1);
      j = i;
    }
  }
  return list;
}

function tourControls(holes, note) {
  const within = (r, box) => r.left >= box.left - 2 && r.top >= box.top - 2 && r.right <= box.left + box.width + 2 && r.bottom <= box.top + box.height + 2;
  return [...document.querySelectorAll('button, a[href], input, select, textarea, [role="button"], [role="tab"], [role="radio"], [role="menuitem"]')]
    .filter((item) => !item.closest('.tour, [hidden], [inert]'))
    .map((item) => item.getBoundingClientRect())
    .filter((r) => r.width > 2 && r.height > 2 && r.width * r.height < 60000 && r.bottom > 0 && r.top < window.innerHeight && r.right > 0 && r.left < window.innerWidth)
    .filter((r) => !holes.some((hole) => within(r, hole)) && !within(r, note));
}

function tourCrosses(points, blocks) {
  const hit = new Set();
  for (let i = 0; i < points.length; i += 2) {
    const [x, y] = points[i].split(' ').map(Number);
    blocks.forEach((r, index) => {
      if (x > r.left - 3 && x < r.right + 3 && y > r.top - 3 && y < r.bottom + 3) hit.add(index);
    });
  }
  return hit.size;
}

function tourArrow(start, end, side, style, blocks) {
  const plain = { ...style, loops: [], curl: false, wiggle: null };
  const tries = [
    [style, side],
    [style, -side],
    [plain, side],
    [plain, -side],
    [{ ...plain, bend: plain.bend * 0.35 }, side],
    [{ ...plain, bend: 0.5 }, side],
    [{ ...plain, bend: 0.5 }, -side],
  ];
  let best = null;
  for (const [shape, turn] of tries) {
    const path = arrowPath(start, end, turn, shape);
    const hits = tourCrosses(path.points, blocks);
    if (!best || hits < best.hits) best = { ...path, hits };
    if (!hits) break;
  }
  return best;
}

function rectOf(item) {
  if (!item || !item.getBoundingClientRect) return null;
  const r = item.getBoundingClientRect();
  if (!r.width && !r.height) return null;
  if (r.bottom < 40 || r.top > window.innerHeight - 20 || r.right < 0 || r.left > window.innerWidth) return null;
  return { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height };
}

function placeNote(union, noteWidth, noteHeight, width, height, avoid = [], spare = []) {
  const pad = 24;
  const gap = Math.round(Math.min(110, Math.max(56, Math.min(width, height) * 0.12)));
  const shift = Math.min(200, width * 0.14);
  const fits = (left, top) => left >= pad && top >= pad && left + noteWidth <= width - pad && top + noteHeight <= height - pad;
  const covers = (left, top) => avoid.reduce((sum, r) => sum + Math.max(0, Math.min(left + noteWidth, r.left + r.width) - Math.max(left, r.left)) * Math.max(0, Math.min(top + noteHeight, r.top + r.height) - Math.max(top, r.top)), 0);
  const spares = (left, top) => spare.reduce((sum, r) => sum + Math.max(0, Math.min(left + noteWidth, r.left + r.width + 8) - Math.max(left, r.left - 8)) * Math.max(0, Math.min(top + noteHeight, r.top + r.height + 8) - Math.max(top, r.top - 8)), 0);
  const clear = (left, top) => (left + noteWidth < union.left - 20 || left > union.right + 20 || top + noteHeight < union.top - 20 || top > union.bottom + 20) && !covers(left, top) && !spares(left, top);
  const centre = (union.left + union.right) / 2;
  const lean = centre > width / 2 ? -shift : shift;
  const options = [
    [centre - noteWidth / 2 + lean, union.bottom + gap],
    [centre - noteWidth / 2 + lean, union.top - gap - noteHeight],
    [union.right + gap, (union.top + union.bottom) / 2 - noteHeight / 2 + 60],
    [union.left - gap - noteWidth, (union.top + union.bottom) / 2 - noteHeight / 2 + 60],
    [union.right + 50, union.bottom + 40],
    [union.left - noteWidth - 50, union.bottom + 40],
  ];
  const good = options.find(([left, top]) => fits(left, top) && clear(left, top));
  if (good) return good;
  const near = (union.top + union.bottom) / 2 - noteHeight / 2;
  const across = centre - noteWidth / 2;
  [...avoid, ...spare].forEach((r) => options.push([r.left + r.width + 12, near], [r.left - noteWidth - 12, near], [across, r.top + r.height + 12], [across, r.top - noteHeight - 12]));
  const edge = 12;
  const pinned = options.map(([left, top]) => [Math.max(edge, Math.min(width - noteWidth - edge, left)), Math.max(edge, Math.min(height - noteHeight - edge, top))]);
  const hides = (left, top) => Math.max(0, Math.min(left + noteWidth, union.right + 20) - Math.max(left, union.left - 20)) * Math.max(0, Math.min(top + noteHeight, union.bottom + 20) - Math.max(top, union.top - 20));
  const far = (left, top) => Math.hypot(Math.max(0, union.left - left - noteWidth, left - union.right), Math.max(0, union.top - top - noteHeight, top - union.bottom));
  const cost = ([left, top]) => hides(left, top) * 4 + spares(left, top) * 4 + covers(left, top) * 0.3 + far(left, top) * 100;
  const open = pinned.filter(([left, top]) => !hides(left, top) && !spares(left, top));
  return (open.length ? open : pinned).reduce((best, spot) => (cost(spot) < cost(best) ? spot : best));
}

function anchor(from, rect, outward) {
  const cx = (rect.left + rect.right) / 2;
  const cy = (rect.top + rect.bottom) / 2;
  const dx = from.x - cx;
  const dy = from.y - cy;
  if (Math.abs(dy) * rect.width > Math.abs(dx) * rect.height) {
    const x = Math.max(rect.left + 14, Math.min(rect.right - 14, cx + dx * 0.25));
    return { x, y: dy < 0 ? rect.top - outward : rect.bottom + outward };
  }
  const y = Math.max(rect.top + 10, Math.min(rect.bottom - 10, cy + dy * 0.25));
  return { x: dx < 0 ? rect.left - outward : rect.right + outward, y };
}

function tourShape(root) {
  const svg = [...root.querySelectorAll('.tour-arrow')].find((node) => !node.classList.contains('tour-old'));
  const note = [...root.querySelectorAll('.tour-note')].find((node) => !node.classList.contains('tour-old'));
  if (!svg) return null;
  const holes = [...svg.querySelectorAll('.tour-ring')].map((ring) => ['x', 'y', 'width', 'height'].map((key) => Number(ring.getAttribute(key))));
  const box = note ? note.getBoundingClientRect() : null;
  return { holes, note: box && { left: box.left, top: box.top } };
}

function tourFade(root) {
  if (!root) return;
  const shape = tourShape(root);
  if (shape && (!TOUR.was || shape.note)) TOUR.was = shape;
  const calm = motionCalm();
  [...root.querySelectorAll('.tour-note')]
    .filter((node) => !node.classList.contains('tour-old'))
    .forEach((node) => {
      node.inert = true;
      node.classList.add('tour-old');
      node.fading = performance.now();
    });
  root.querySelectorAll('.tour-arrow:not(.tour-old) .tour-line').forEach((line) => line.animate([{ opacity: 1 }, { opacity: 0 }], { duration: calm ? 1 : 140, easing: 'ease', fill: 'forwards' }));
}

function tourMorph(svg, note, was) {
  if (!was || motionCalm()) return false;
  const easing = getComputedStyle(document.documentElement).getPropertyValue('--ease').trim() || 'cubic-bezier(0.22, 1, 0.36, 1)';
  const holes = [...svg.querySelectorAll('mask rect[fill="#000"]')];
  const rings = [...svg.querySelectorAll('.tour-ring')];
  const full = { x: 0, y: 0, width: window.innerWidth, height: window.innerHeight };
  const moves = rings.map((ring, index) => {
    const from = was.holes[index] || was.holes[was.holes.length - 1];
    const start = from ? { x: from[0], y: from[1], width: from[2], height: from[3] } : { x: full.width / 2, y: full.height / 2, width: 0, height: 0 };
    const end = { x: Number(ring.getAttribute('x')), y: Number(ring.getAttribute('y')), width: Number(ring.getAttribute('width')), height: Number(ring.getAttribute('height')) };
    return { ring, hole: holes[index], start, end };
  });
  const box = note && was.note ? note.getBoundingClientRect() : null;
  const travel = Math.max(0, ...moves.map(({ start, end }) => Math.hypot(end.x + end.width / 2 - start.x - start.width / 2, end.y + end.height / 2 - start.y - start.height / 2)), box ? Math.hypot(was.note.left - box.left, was.note.top - box.top) : 0);
  const duration = Math.round(Math.min(440, 300 + travel * 0.12));
  moves.forEach(({ ring, hole, start, end }) => {
    const frames = [Object.fromEntries(Object.entries(start).map(([key, value]) => [key, `${value}px`])), Object.fromEntries(Object.entries(end).map(([key, value]) => [key, `${value}px`]))];
    [ring, hole].filter(Boolean).forEach((rect) => rect.animate(frames, { duration, easing }));
  });
  if (box) note.animate([{ transform: `translate(${was.note.left - box.left}px, ${was.note.top - box.top}px)`, opacity: 0 }, { opacity: 1, offset: 0.4 }, { transform: 'none', opacity: 1 }], { duration, easing });
  return true;
}

function tourSwap(root, ...nodes) {
  const was = TOUR.was || tourShape(root);
  TOUR.was = null;
  [...root.children].forEach((old) => {
    if (old.fading) {
      const left = 260 - (performance.now() - old.fading);
      old.fading = 0;
      setTimeout(() => old.remove(), Math.max(0, left));
    }
    if (old.classList.contains('tour-old')) return;
    old.inert = true;
    if (was && old.classList.contains('tour-arrow')) {
      old.remove();
      return;
    }
    old.classList.add('tour-old');
    setTimeout(() => old.remove(), 260);
  });
  const svg = nodes.find((node) => node.classList && node.classList.contains('tour-arrow'));
  if (was && svg) svg.classList.add('tour-morph');
  root.append(...nodes);
  return was;
}

const TOUR_MOVES = ['transform', 'translate', 'scale', 'rotate', 'top', 'left', 'right', 'bottom', 'width', 'height', 'inset', 'margin'];

function tourMoves(run) {
  const effect = run.effect;
  if (run.playState !== 'running' || !effect || !(effect.target instanceof Element) || effect.pseudoElement) return false;
  if (effect.getComputedTiming().iterations === Infinity) return false;
  const keys = typeof run.transitionProperty === 'string' ? [run.transitionProperty] : effect.getKeyframes().flatMap((frame) => Object.keys(frame));
  return keys.some((key) => TOUR_MOVES.some((name) => key.toLowerCase().startsWith(name)));
}

async function paintTour(fresh = true) {
  if (TOUR.root) tourPhoneSteps();
  const step = TOUR_STEPS[TOUR.index];
  const root = TOUR.root;
  if (!root) return;
  [...root.children].forEach((old) => (old.inert = true));
  if (fresh) tourFade(root);
  if (step.centre) return paintCentre(step);
  if (fresh && step.show) step.show();
  const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
  const measure = () => step.points.map((get) => rectOf(get())).filter(Boolean);
  const scroller = $('#scroll');
  const moving = () => {
    const items = step.points.map((get) => get()).filter((item) => item instanceof Element);
    return items.length > 0 && document.getAnimations().some((run) => tourMoves(run) && items.some((item) => run.effect.target.contains(item)));
  };
  const settle = async () => {
    let rects = measure();
    let at = scroller ? scroller.scrollTop : 0;
    let still = 0;
    for (let tries = 0; tries < 56; tries += 1) {
      await wait(tries ? 45 : step.show ? 180 : 110);
      if (!TOUR.root || TOUR_STEPS[TOUR.index] !== step) return null;
      const next = measure();
      const now = scroller ? scroller.scrollTop : 0;
      const same = Math.abs(now - at) < 0.5 && next.length === rects.length && next.every((r, i) => Math.abs(r.top - rects[i].top) < 0.5 && Math.abs(r.left - rects[i].left) < 0.5);
      rects = next;
      at = now;
      still = same && !moving() ? still + 1 : 0;
      if (still >= 2 && (rects.length || tries > 8)) break;
    }
    return rects;
  };
  let rects = await settle();
  if (!rects) return;
  for (const behavior of motionCalm() ? ['instant'] : ['smooth', 'instant']) {
    const away = fresh && step.points.map((get) => get()).find((item) => item && typeof item.scrollIntoView === 'function' && item.getClientRects().length && !rectOf(item));
    if (!away) break;
    if (scroller) cancelAnimationFrame(scroller.glideFrame);
    away.scrollIntoView({ block: 'center', behavior });
    rects = await settle();
    if (!rects) return;
  }
  if (!rects.length) return nextTour();
  const width = window.innerWidth;
  const height = window.innerHeight;
  const seen = rects.filter((r) => r.width >= 2 && r.height >= 2);
  const holes = tourMerge(
    (seen.length ? seen : rects).map((r) => {
      const left = Math.max(6, r.left - 8);
      const top = Math.max(6, r.top - 8);
      return { left, top, width: Math.min(width - 6, r.right + 8) - left, height: Math.min(height - 6, r.bottom + 8) - top };
    }),
    width,
    height,
  );
  const big = (r) => r.width * r.height > width * height * 0.18;
  const aim = holes.some((r) => !big(r)) ? holes.filter((r) => !big(r)) : holes;
  const union = {
    left: Math.min(...aim.map((r) => r.left)),
    top: Math.min(...aim.map((r) => r.top)),
    right: Math.max(...aim.map((r) => r.left + r.width)),
    bottom: Math.max(...aim.map((r) => r.top + r.height)),
  };
  const note = tourNote(step);
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'tour-arrow');
  svg.setAttribute('width', width);
  svg.setAttribute('height', height);
  const cut = holes.map((r) => `<rect x="${r.left}" y="${r.top}" width="${r.width}" height="${r.height}" rx="14" fill="#000"/>`).join('');
  const ring = holes.map((r) => `<rect class="tour-ring" x="${r.left}" y="${r.top}" width="${r.width}" height="${r.height}" rx="14"/>`).join('');
  TOUR.masks = (TOUR.masks || 0) + 1;
  svg.innerHTML = `<defs><mask id="tourMask${TOUR.masks}"><rect width="100%" height="100%" fill="#fff"/>${cut}</mask></defs><rect class="tour-dim" width="100%" height="100%" mask="url(#tourMask${TOUR.masks})"/>${ring}`;
  const was = tourSwap(root, svg, note);
  const noteWidth = note.offsetWidth;
  const noteHeight = note.offsetHeight;
  const about = (step.avoid || []).map((get) => rectOf(get())).filter(Boolean);
  const [left, top] = tourPhone() ? tourDock(note, union, height) : placeNote(union, noteWidth, noteHeight, width, height, holes.filter((r) => !aim.includes(r)), about);
  note.style.left = `${left}px`;
  note.style.top = `${top}px`;
  const noteBox = { left, top, right: left + noteWidth, bottom: top + note.offsetHeight, width: noteWidth, height: note.offsetHeight };
  const noteCentre = { x: left + noteWidth / 2, y: top + noteHeight / 2 };
  const blocks = tourControls(aim, noteBox);
  aim.forEach((hole, index) => {
    const rect = { left: hole.left, top: hole.top, right: hole.left + hole.width, bottom: hole.top + hole.height, width: hole.width, height: hole.height };
    const mid = { x: (rect.left + rect.right) / 2, y: (rect.top + rect.bottom) / 2 };
    const ends = [anchor(noteCentre, rect, 8), { x: mid.x, y: rect.bottom + 8 }, { x: mid.x, y: rect.top - 8 }, { x: rect.left - 8, y: mid.y }, { x: rect.right + 8, y: mid.y }].filter((spot) => spot.y > 30 && spot.y < height - 10 && spot.x > 10 && spot.x < width - 10);
    const spread = (index - (aim.length - 1) / 2) * noteWidth * 0.32;
    const style = ARROW_STYLES[(TOUR.index * 2 + index) % ARROW_STYLES.length];
    let path = null;
    ends.flatMap((end) => [10, 16].map((reach) => [end, reach])).some(([end, reach]) => {
      const start = anchor(end, noteBox, reach);
      if (Math.abs(start.y - noteBox.top) < reach + 2 || Math.abs(start.y - noteBox.bottom) < reach + 2) start.x = Math.max(noteBox.left + 20, Math.min(noteBox.right - 20, noteCentre.x + spread));
      if (Math.hypot(end.x - start.x, end.y - start.y) < 28) return false;
      const side = (start.x < end.x) === (start.y < end.y) ? 1 : -1;
      const next = tourArrow(start, end, index % 2 ? -side : side, style, blocks);
      if (!path || next.hits < path.hits) path = next;
      return !next.hits;
    });
    if (!path) return;
    const group = document.createElementNS('http://www.w3.org/2000/svg', 'g');
    group.setAttribute('class', `tour-line${path.dash ? ' dash' : ''}`);
    const head = `<path class="${path.fill ? 'filled' : ''}" d="${path.head}"/>`;
    group.innerHTML = `<g class="halo"><path d="${path.line}"/>${head}</g><g class="ink"><path d="${path.line}"/>${head}</g>`;
    svg.append(group);
  });
  tourMorph(svg, note, was);
}

function tourNote(step, extra) {
  const last = TOUR.index === TOUR_STEPS.length - 1;
  return h(
    'div',
    tourPhone() ? { class: `tour-note phone dock-bottom${extra ? ` ${extra}` : ''}` } : { class: `tour-note${extra ? ` ${extra}` : ''}` },
    extra ? h('img', { class: 'tour-logo', src: 'brand-mark.png', alt: '' }) : null,
    h('div', { class: 'tour-title', text: step.title }),
    h('div', { class: 'tour-text', text: keyLabel(step.text) }),
    h(
      'div',
      { class: 'tour-foot' },
      h('div', { class: 'tour-dots' }, ...TOUR_STEPS.map((_, index) => h('span', { class: index === TOUR.index ? 'on' : '' }))),
      last ? null : h('button', { type: 'button', class: 'tour-skip pill quiet small', text: 'Skip', onclick: endTour }),
      h('button', { type: 'button', class: 'tour-next pill solid small', text: last ? 'Got it' : TOUR.index ? 'Next' : 'Show me', onclick: nextTour }),
    ),
  );
}

function paintCentre(step) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('class', 'tour-arrow');
  svg.setAttribute('width', window.innerWidth);
  svg.setAttribute('height', window.innerHeight);
  svg.innerHTML = '<rect class="tour-dim" width="100%" height="100%"/>';
  const note = tourNote(step, 'welcome');
  tourSwap(TOUR.root, svg, note);
  note.style.left = `${Math.max(0, (window.innerWidth - note.offsetWidth) / 2)}px`;
  note.style.top = tourPhone() ? `${window.innerHeight - note.offsetHeight}px` : `${(window.innerHeight - note.offsetHeight) / 2}px`;
}

function leaveStep() {
  const step = TOUR_STEPS[TOUR.index];
  if (step && step.hide) step.hide();
}

function nextTour() {
  if (TOUR.root) tourPhoneSteps();
  if (TOUR.index >= TOUR_STEPS.length - 1) return endTour();
  leaveStep();
  TOUR.index += 1;
  paintTour();
}

function endTour() {
  leaveStep();
  localStorage.setItem('studio.toured', '1');
  const back = TOUR.back;
  TOUR.back = null;
  if (TOUR.root) {
    conceal(TOUR.root, true);
    const mode = tourMode();
    if (!tourLeaving(mode)) queueMicrotask(() => !tourLeaving(mode) && tourReturn(back));
  }
  TOUR.root = null;
  TOUR.was = null;
  clearTimeout(TOUR.resizing);
  clearTimeout(TOUR.later);
  window.removeEventListener('resize', tourResize);
  document.removeEventListener('keydown', tourKeys, true);
  tourReplay();
}

function tourMode() {
  return typeof FLOW !== 'undefined' && Boolean(FLOW.on);
}

function tourLeaving(mode) {
  const root = document.documentElement;
  if (root.classList.contains('home') || root.classList.contains('bar-out') || !S.name) return true;
  if (typeof MODE !== 'undefined' && MODE.leaving) return true;
  return tourMode() !== mode || (mode && !root.classList.contains('flow-mode'));
}

function tourSpot() {
  if (typeof FLOW === 'undefined' || !FLOW.on || !FLOW.editor) return null;
  const { from, to } = FLOW.editor.state.selection;
  const scroll = $('#scroll');
  return { from, to, doc: FLOW.editor.state.doc, top: scroll ? scroll.scrollTop : 0, focused: FLOW.editor.view.hasFocus() };
}

function tourReturn(back) {
  if (typeof FLOW === 'undefined' || !FLOW.on || !FLOW.editor || document.documentElement.classList.contains('home')) return;
  const chain = FLOW.editor.chain();
  if (back && back.doc === FLOW.editor.state.doc) chain.setTextSelection({ from: back.from, to: back.to });
  if (!tourPhone() || (back && back.focused)) chain.focus(null, { scrollIntoView: false });
  chain.run();
  const scroll = $('#scroll');
  if (back && scroll && Math.abs(scroll.scrollTop - back.top) > 2) glideScroll(scroll, back.top);
}

function tourResize() {
  clearTimeout(TOUR.resizing);
  TOUR.resizing = setTimeout(() => paintTour(false), 160);
}

function tourKeys(event) {
  if (!TOUR.root) return;
  if (event.key && event.key.length === 1 && event.key !== ' ' && !event.ctrlKey && !event.metaKey && !event.altKey && !(event.target.closest && event.target.closest('.tour-note'))) {
    const back = TOUR.back;
    endTour();
    tourReturn(back);
    return;
  }
  event.preventDefault();
  event.stopPropagation();
  const button = event.target && event.target.closest ? event.target.closest('.tour-note:not(.tour-old) button') : null;
  if (button && (event.key === 'Enter' || event.key === ' ')) button.click();
  else if (event.key === 'Escape') endTour();
  else if (event.key === 'ArrowRight' || event.key === 'Enter' || event.key === ' ') nextTour();
  else if (event.key === 'ArrowLeft' && TOUR.index > 0) {
    leaveStep();
    TOUR.index -= 1;
    paintTour();
  }
}

function tourReady() {
  if (typeof FLOW !== 'undefined' && FLOW.on) return Boolean(FLOW.editor);
  return S.pages.length > 0;
}

function tourCovered() {
  return document.documentElement.classList.contains('home') || Boolean(document.querySelector('.keys-back:not(.leaving), .cmd-back:not(.leaving), .help-view:not(.leaving), .fp-back:not(.leaving), .theme-pick, #gallery:not([hidden]), #history:not([hidden]), [aria-modal="true"]:not([hidden]):not(.leaving), dialog[open]'));
}

function tourLater() {
  clearTimeout(TOUR.later);
  if (localStorage.getItem('studio.toured') || document.documentElement.classList.contains('home')) return;
  TOUR.later = setTimeout(() => startTour(), 900);
}

const TOUR_CALM = 4000;

function tourBusy() {
  TOUR.busyAt = performance.now();
}

['keydown', 'beforeinput', 'pointerdown', 'wheel'].forEach((name) => document.addEventListener(name, tourBusy, { capture: true, passive: true }));

function tourCalm() {
  return performance.now() - (TOUR.busyAt || -Infinity) >= TOUR_CALM;
}

window.addEventListener('flow-placed', () => {
  if (localStorage.getItem('studio.toured') || TOUR.root) return;
  clearTimeout(TOUR.later);
  TOUR.later = setTimeout(() => startTour(), 700);
});

function startTour(again = false) {
  if (TOUR.root || TOUR.picker || (!again && localStorage.getItem('studio.toured')) || !tourReady()) return;
  if (!again && tourCovered()) return tourLater();
  if (!again && !tourCalm()) {
    clearTimeout(TOUR.later);
    TOUR.later = setTimeout(() => startTour(), Math.max(200, TOUR_CALM - (performance.now() - TOUR.busyAt)));
    return;
  }
  clearTimeout(TOUR.later);
  TOUR.startedAt = performance.now();
  TOUR.back = tourSpot();
  TOUR.index = 0;
  tourPhoneSteps();
  tourHush();
  TOUR.root = h('div', { class: `tour${tourPhone() ? ' phone' : ''}` });
  TOUR.root.addEventListener('mousedown', (event) => {
    if (!event.target.closest('.tour-note')) event.preventDefault();
  });
  document.body.append(TOUR.root);
  window.addEventListener('resize', tourResize);
  document.addEventListener('keydown', tourKeys, true);
  paintTour();
}

function pickTheme() {
  if (localStorage.getItem('studio.themed') || TOUR.picker) return;
  if (!localStorage.getItem('studio.welcomed') && typeof welcomeSheet === 'function') {
    const home = document.documentElement.classList.contains('home');
    localStorage.setItem('studio.welcomed', '1');
    localStorage.setItem('studio.themed', '1');
    welcomeSheet(home ? (typeof learnOfferHome === 'function' ? learnOfferHome : null) : () => startTour());
    return;
  }
  const tiles = THEMES.map((theme) => {
    const tile = h(
      'button',
      { type: 'button', class: `theme-tile${UI.theme === theme.id ? ' on' : ''}`, 'data-pick': theme.id, style: `--mat:${theme.mat};--paper:${theme.paper};--ink:${theme.ink}` },
      h('span', { class: 'theme-mock' }, h('span', { class: 'theme-sheet' }, h('i'), h('i'), h('i'))),
      h('span', { class: 'theme-name', text: theme.name }),
    );
    tile.addEventListener('click', () => {
      UI.theme = theme.id;
      applyAppearance();
      tiles.forEach((item) => item.classList.toggle('on', item === tile));
    });
    return tile;
  });
  const was = UI.theme;
  const keys = (event) => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    event.stopPropagation();
    if (UI.theme !== was) {
      UI.theme = was;
      applyAppearance();
    }
    done();
  };
  const done = () => {
    document.removeEventListener('keydown', keys, true);
    if (!TOUR.picker) return;
    localStorage.setItem('studio.themed', '1');
    conceal(TOUR.picker, true);
    TOUR.picker = null;
    if (typeof welcomeAsk === 'function' && document.documentElement.classList.contains('home')) setTimeout(welcomeAsk, 180);
    else startTour();
  };
  TOUR.picker = h(
    'div',
    { class: 'tour theme-pick' },
    h(
      'div',
      { class: 'theme-card' },
      h('div', { class: 'tour-title', text: 'Pick your look' }),
      h('div', { class: 'theme-grid' }, ...tiles),
      h('div', { class: 'tour-foot' }, h('button', { type: 'button', class: 'tour-next pill solid small', text: 'Continue', onclick: done })),
    ),
  );
  document.body.append(TOUR.picker);
  document.addEventListener('keydown', keys, true);
}
