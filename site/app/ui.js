const THEMES = [
  { id: 'periwinkle', name: 'Periwinkle', mat: '#6271bb', paper: '#ffffff', ink: '#ffe45c' },
  { id: 'light', name: 'Daylight', mat: '#e0eee4', paper: '#ffffff', ink: '#188038' },
  { id: 'docs', name: 'Sky', mat: '#d6e6fd', paper: '#ffffff', ink: '#0b57d0' },
  { id: 'aqua', name: 'Cloud', mat: '#eceff6', paper: '#ffffff', ink: '#007aff' },
  { id: 'notebook', name: 'Notebook', mat: '#dbe3f7', paper: '#fbfcff', ink: '#2848a8' },
  { id: 'paper', name: 'Kraft', mat: '#cdb48c', paper: '#fffaf0', ink: '#2f6b45' },
  { id: 'dark', name: 'Graphite', mat: '#111113', paper: '#2c2c2e', ink: '#0a84ff' },
  { id: 'ink', name: 'Midnight', mat: '#080c14', paper: '#111a29', ink: '#94b2ff' },
  { id: 'contrast', name: 'High contrast', mat: '#ffffff', paper: '#ffffff', ink: '#005c3f' },
  { id: 'classic', name: 'Classic', mat: '#f1f3f4', paper: '#ffffff', ink: '#2f6fd6' },
];

const SIZES = [
  { value: 1, label: 'S' },
  { value: 1.12, label: 'M' },
  { value: 1.25, label: 'L' },
  { value: 1.4, label: 'XL' },
];

const UI = {
  theme: localStorage.getItem('studio.theme') || 'periwinkle',
  size: Number(localStorage.getItem('studio.size')) || 1.12,
  kb: 0,
  touch: false,
};

const KEYS_APPLE = /mac|iphone|ipad|ipod/i.test((navigator.userAgentData && navigator.userAgentData.platform) || navigator.platform || '');
const KEYS_MAC = { Alt: '⌥', Shift: '⇧', Ctrl: '⌘' };
const KEYS_SIGNS = { Enter: '↩', Up: '↑', Down: '↓', Left: '←', Right: '→' };

function keyLabel(text) {
  if (!KEYS_APPLE || !text) return text;
  return String(text).replace(/(?:(?:Ctrl|Alt|Shift)\+)+([A-Za-z0-9]+|[^\s/A-Za-z0-9])?/g, (chord, key = '') => {
    const mods = chord.split('+').slice(0, -1);
    const marks = Object.keys(KEYS_MAC).filter((mod) => mods.includes(mod)).map((mod) => KEYS_MAC[mod]).join('');
    return key === 'click' ? `${marks}-click` : `${marks}${KEYS_SIGNS[key] || key}`;
  });
}

function pasteHint() {
  return matchMedia('(pointer: coarse)').matches ? 'Touch and hold to paste' : keyLabel('Press Ctrl+V to paste');
}

function viewHigh() {
  return UI.kb ? document.documentElement.clientHeight - UI.kb : window.innerHeight;
}

function viewKeyboard() {
  const view = window.visualViewport;
  if (!view) return;
  const root = document.documentElement;
  const fit = () => {
    const cover = Math.abs(view.scale - 1) < 0.01 ? Math.round(root.clientHeight - view.height - view.offsetTop) : 0;
    const kb = cover > 40 ? cover : 0;
    if (kb === UI.kb) return;
    UI.kb = kb;
    if (kb) root.style.setProperty('--kb', `${kb}px`);
    else root.style.removeProperty('--kb');
    root.classList.toggle('kb-up', kb > 0);
    if (typeof insertPlace === 'function') insertPlace();
    if (!kb || typeof FLOW === 'undefined' || !FLOW.editor || !FLOW.editor.isFocused) return;
    requestAnimationFrame(() => FLOW.editor && FLOW.editor.commands.scrollIntoView());
  };
  view.addEventListener('resize', fit);
  view.addEventListener('scroll', fit);
}

viewKeyboard();

window.addEventListener('pointerdown', (event) => (UI.touch = event.pointerType === 'touch'), true);

if (!localStorage.getItem('studio.periwinkled')) {
  if (UI.theme === 'light') UI.theme = 'periwinkle';
  localStorage.setItem('studio.periwinkled', '1');
}

if (!THEMES.some((theme) => theme.id === UI.theme)) UI.theme = 'periwinkle';

let openMenu = null;

function reveal(node) {
  if (!node) return;
  clearTimeout(node.leaveTimer);
  const leaving = node.classList.contains('leaving');
  node.classList.remove('leaving');
  node.inert = false;
  node.hidden = false;
  if (typeof hasMirror === 'function') hasMirror(node);
  if (leaving) {
    node.style.animationName = 'none';
    void node.offsetWidth;
    node.style.animationName = '';
  }
}

function leaveTime(node) {
  let longest = 0;
  node.getAnimations({ subtree: true }).forEach((anim) => {
    const timing = anim.effect && anim.effect.getComputedTiming();
    if (!timing || timing.iterations === Infinity || anim.playState !== 'running') return;
    longest = Math.max(longest, timing.endTime - (timing.localTime || 0));
  });
  return Math.max(90, Math.min(420, longest || 130));
}

function focusKeep(node) {
  const back = document.activeElement;
  node.focusBack = back && back !== document.body && !node.contains(back) ? back : null;
}

function focusReturn(node) {
  const back = node && node.focusBack;
  if (!back) return;
  node.focusBack = null;
  const here = document.activeElement;
  if (here && here !== document.body && !node.contains(here)) return;
  if (!back.isConnected || back.closest('[inert], [hidden]')) return;
  if (typeof FLOW !== 'undefined' && FLOW.editor && back === FLOW.editor.view.dom) FLOW.editor.commands.focus(null, { scrollIntoView: false });
  else back.focus({ preventScroll: true });
}

function conceal(node, remove = false) {
  if (!node) return;
  if (node.hidden || node.classList.contains('leaving')) {
    if (remove && !node.classList.contains('leaving')) node.remove();
    return;
  }
  if (node.focusBack) focusReturn(node);
  if (!node.isConnected || !node.getClientRects().length) {
    if (remove) node.remove();
    else node.hidden = true;
    return;
  }
  node.classList.add('leaving');
  node.inert = true;
  if (typeof hasMirror === 'function') hasMirror(node);
  clearTimeout(node.leaveTimer);
  node.leaveTimer = setTimeout(() => {
    node.classList.remove('leaving');
    node.inert = false;
    if (remove) node.remove();
    else node.hidden = true;
    if (typeof hasMirror === 'function') hasMirror(node);
  }, leaveTime(node));
}

const MENU_ROWS = '.frow, .menu-list > button, .menu-tool, .fpop-item, .hv-menu > button, .fx-toggle, .swatch, .tab-emo, .palette-grid button, .swatch-dot, .swatch-reset, .mathpal > button';

function menuGrow(node, anchor, pick = MENU_ROWS, retry = true, again = false) {
  if (!node || !node.isConnected) return;
  if (!again) node.style.animationName = 'none';
  node.querySelectorAll('.mrow').forEach((row) => row.classList.remove('mrow'));
  const box = node.getBoundingClientRect();
  const scale = node.offsetWidth ? box.width / node.offsetWidth : 1;
  const raw = anchor && anchor.getBoundingClientRect ? (typeof anchor.getClientRects !== 'function' || anchor.getClientRects().length ? anchor.getBoundingClientRect() : null) : anchor;
  const right = raw && (Number.isFinite(raw.right) ? raw.right : raw.left + (raw.width || 0));
  const bottom = raw && (Number.isFinite(raw.bottom) ? raw.bottom : raw.top + (raw.height || 0));
  const spot = raw && Number.isFinite(raw.left) && Number.isFinite(raw.top) ? { left: raw.left, top: raw.top, right, bottom, width: right - raw.left, height: bottom - raw.top } : null;
  const edge = 14 * scale;
  const clamp = (value, size) => Math.max(Math.min(edge, size / 2), Math.min(size - Math.min(edge, size / 2), value));
  let side = 'down';
  let x = box.width / 2;
  let y = 0;
  if (spot && Number.isFinite(spot.left)) {
    const cx = spot.left + spot.width / 2 - box.left;
    const cy = spot.top + spot.height / 2 - box.top;
    if (spot.bottom <= box.top + 4) {
      x = clamp(cx, box.width);
    } else if (spot.top >= box.bottom - 4) {
      side = 'up';
      x = clamp(cx, box.width);
      y = box.height;
    } else if (spot.right <= box.left + 4) {
      side = 'right';
      x = 0;
      y = clamp(cy, box.height);
    } else if (spot.left >= box.right - 4) {
      side = 'left';
      x = box.width;
      y = clamp(cy, box.height);
    } else {
      side = cy > box.height / 2 ? 'up' : 'down';
      x = clamp(cx, box.width);
      y = clamp(cy, box.height);
    }
  }
  const spell = (value, size) => (value >= size - 0.5 ? '100%' : value <= 0.5 ? '0' : `${Math.round(value / scale)}px`);
  node.style.transformOrigin = `${spell(x, box.width)} ${spell(y, box.height)}`;
  node.dataset.from = side;
  node.classList.add('mg');
  const seen = [];
  const tops = [];
  for (const row of node.querySelectorAll(pick)) {
    if (row.hidden) continue;
    const rect = row.getBoundingClientRect();
    if (!rect.width && !rect.height) continue;
    if (rect.top >= box.bottom && seen.length) break;
    if (rect.bottom > box.top && rect.top < box.bottom) {
      seen.push(row);
      tops.push(Math.round(rect.top));
    }
  }
  const lines = [...new Set(tops)].sort((a, b) => (side === 'up' ? b - a : a - b));
  const count = Math.min(8, lines.length);
  node.style.setProperty('--mstep', `${Math.round((tierRich() ? Math.min(16, 84 / Math.max(1, count - 1)) : Math.min(12, 60 / Math.max(1, count - 1))) * 10) / 10}ms`);
  const rows = seen.map((row, index) => {
    row.style.setProperty('--mi', String(Math.min(count - 1, lines.indexOf(tops[index]))));
    row.classList.add('mrow');
    return row;
  });
  if (!again) {
    void node.offsetWidth;
    node.style.animationName = '';
  }
  if (!rows.length && retry) requestAnimationFrame(() => node.isConnected && !node.classList.contains('leaving') && menuGrow(node, anchor, pick, false, true));
}

const MOTION_EASE = 'cubic-bezier(0.16, 1, 0.3, 1)';

const TILT = { sheet: [8, 7], desk: [4, 3], card: [2.5, 2], other: [6, 5] };

const TILT_CALM = 0.62;

function motionCalm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function motionAfter(roots, wait) {
  roots.filter(Boolean).forEach((root) => root.getAnimations({ subtree: true }).forEach((anim) => {
    const timing = anim.effect && anim.effect.getComputedTiming();
    if (!timing || !Number.isFinite(timing.endTime) || (anim.currentTime || 0) > 40) return;
    if (timing.fill === 'none') anim.effect.updateTiming({ fill: 'backwards' });
    if (timing.fill === 'forwards') anim.effect.updateTiming({ fill: 'both' });
    anim.currentTime = (anim.currentTime || 0) - wait;
  }));
}

function motionSettle(runs, done) {
  const live = runs().filter((run) => run instanceof CSSAnimation && run.playState === 'running' && run.effect && run.effect.getComputedTiming().iterations !== Infinity);
  if (!live.length) {
    done();
    return;
  }
  Promise.allSettled(live.map((run) => run.finished)).then(() => motionSettle(runs, done));
}

function replayClass(node, name) {
  if (node.classList.contains(name)) {
    node.classList.remove(name);
    void node.offsetWidth;
  }
  node.classList.add(name);
}

function soonest(answer, known, wait = 90) {
  return Promise.race([answer, new Promise((done) => setTimeout(done, wait, known))]);
}

const DATE_FORMS = new Map();

function dateText(date, options) {
  if (Number.isNaN(date.getTime())) return '';
  const key = JSON.stringify(options);
  if (!DATE_FORMS.has(key)) DATE_FORMS.set(key, new Intl.DateTimeFormat([], options));
  return DATE_FORMS.get(key).format(date);
}

function afterPaint() {
  return new Promise((done) => requestAnimationFrame(() => setTimeout(done, 0)));
}

const GRAB = { cover: null };

function grabWheel(event) {
  const { cover } = GRAB;
  if (!cover || event.ctrlKey) return;
  const unit = event.deltaMode === 1 ? 40 : event.deltaMode === 2 ? window.innerHeight : 1;
  let box = grabUnder(() => document.elementFromPoint(event.clientX, event.clientY));
  while (box && !(box.scrollHeight > box.clientHeight + 1 && /auto|scroll/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
  if (box) box.scrollBy({ top: event.deltaY * unit, behavior: Math.abs(event.deltaY * unit) < 50 || motionCalm() ? 'auto' : 'smooth' });
}

function grabCover(on) {
  if (on === Boolean(GRAB.cover)) return;
  if (!on) {
    GRAB.cover.remove();
    GRAB.cover = null;
    return;
  }
  GRAB.cover = h('div', { class: 'grab-cover', 'aria-hidden': 'true' });
  GRAB.cover.addEventListener('wheel', grabWheel, { passive: true });
  document.body.append(GRAB.cover);
}

function grabUnder(look) {
  if (!GRAB.cover) return look();
  GRAB.cover.style.pointerEvents = 'none';
  try {
    return look();
  } finally {
    GRAB.cover.style.pointerEvents = '';
  }
}

function grabFollow(move, event = null) {
  let last = event;
  const hear = (next) => {
    last = next;
  };
  const again = () => last && move(last);
  window.addEventListener('pointermove', hear, { capture: true, passive: true });
  window.addEventListener('scroll', again, { capture: true, passive: true });
  return () => {
    window.removeEventListener('pointermove', hear, { capture: true });
    window.removeEventListener('scroll', again, { capture: true });
  };
}

function afterPress(run) {
  let due = true;
  const go = (event) => {
    if (!due) return;
    due = false;
    window.removeEventListener('keydown', go, true);
    run(event);
  };
  window.addEventListener('keydown', go, true);
  afterPaint().then(() => go(null));
}

const FRAME_MS = 1000 / 60;
const FRAME_SUB_MS = 1000 / 720;

function frameBlend(k, ms) {
  return 1 - Math.pow(1 - k, ms / FRAME_MS);
}

function frameFade(k, ms) {
  return Math.pow(k, ms / FRAME_MS);
}

function frameSteps(ms) {
  return Math.max(1, Math.ceil(ms / FRAME_SUB_MS - 1e-6));
}

function scrollNudge(scroller, step) {
  const exact = scroller.scrollExact;
  const from = exact !== undefined && Math.abs(scroller.scrollTop - exact) < 1.5 ? exact : scroller.scrollTop;
  scroller.scrollExact = Math.max(0, Math.min(scroller.scrollHeight - scroller.clientHeight, from + step));
  scroller.scrollTop = scroller.scrollExact;
}

function springStep(at, goal, k, z, dt) {
  const c = 2 * Math.sqrt(k) * z;
  const n = frameSteps(dt * 1000);
  const h = dt / n;
  for (let i = 0; i < n; i += 1) {
    at.vx += (-k * (at.x - goal.x) - c * at.vx) * h;
    at.vy += (-k * (at.y - goal.y) - c * at.vy) * h;
    at.x += at.vx * h;
    at.y += at.vy * h;
  }
}

function countText(node, from, to, format = (value) => Math.round(value).toLocaleString()) {
  if (!node) return;
  cancelAnimationFrame(node.countFrame);
  node.style.minWidth = '';
  if (!Number.isFinite(from) || !Number.isFinite(to) || from === to || motionCalm()) return;
  const final = format(to);
  const text = node.textContent;
  const at = text.indexOf(final);
  if (at < 0) return;
  const head = text.slice(0, at);
  const tail = text.slice(at + final.length);
  const began = performance.now();
  const span = Math.min(720, 280 + Math.abs(to - from) * 1.5);
  const end = node.offsetWidth;
  const step = (now) => {
    const t = Math.max(0, Math.min(1, (now - began) / span));
    const eased = 1 - Math.pow(1 - t, 3);
    node.textContent = head + format(from + (to - from) * eased) + tail;
    if (t < 1) node.countFrame = requestAnimationFrame(step);
    else node.style.minWidth = '';
  };
  node.textContent = head + format(from) + tail;
  if (end > node.offsetWidth) node.style.minWidth = `${end}px`;
  node.countFrame = requestAnimationFrame(step);
}

function growIn(node) {
  if (!node || !node.isConnected || motionCalm()) return;
  const height = node.offsetHeight;
  if (!height) return;
  node.animate(
    [
      { height: '0px', opacity: 0, overflow: 'hidden' },
      { height: `${height}px`, opacity: 1, overflow: 'hidden' },
    ],
    { duration: 300, easing: MOTION_EASE },
  );
}

function growOut(node, done) {
  if (!node || !node.isConnected || motionCalm() || !node.offsetHeight) {
    done();
    return;
  }
  const anim = node.animate(
    [
      { height: `${node.offsetHeight}px`, opacity: 1, overflow: 'hidden' },
      { height: '0px', opacity: 0, overflow: 'hidden' },
    ],
    { duration: 200, easing: 'cubic-bezier(0.4, 0, 1, 1)' },
  );
  anim.onfinish = done;
}

function flipMove(nodes, change) {
  const before = new Map(nodes.map((node) => [node, node.getBoundingClientRect()]));
  change();
  if (motionCalm()) return;
  before.forEach((rect, node) => {
    if (!node.isConnected) return;
    const now = node.getBoundingClientRect();
    const dx = rect.left - now.left;
    const dy = rect.top - now.top;
    if (Math.abs(dx) + Math.abs(dy) < 1) return;
    node.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: 'none' }], { duration: 340, easing: MOTION_EASE });
  });
}

function glidePulse(target) {
  if (!target || !target.classList || motionCalm()) return;
  target.classList.remove('glide-pulse');
  void target.offsetWidth;
  target.classList.add('glide-pulse');
  clearTimeout(target.pulseTimer);
  target.pulseTimer = setTimeout(() => target.classList.remove('glide-pulse'), 1000);
}

function scrollZoom(scroller) {
  const seen = scroller.getBoundingClientRect().height / Math.max(1, scroller.offsetHeight) || 1;
  return [scroller.currentCSSZoom, 1].find((exact) => exact && Math.abs(seen - exact) * scroller.offsetHeight < 1) || seen;
}

function scrollAt(scroller, y) {
  return scroller.scrollTop + (y - scroller.getBoundingClientRect().top) / scrollZoom(scroller);
}

function glideScroll(scroller, top, target = null) {
  if (!scroller) return;
  cancelAnimationFrame(scroller.glideFrame);
  const goal = Math.max(0, Math.min(scroller.scrollHeight - scroller.clientHeight, top));
  const from = scroller.scrollTop;
  const far = Math.abs(goal - from);
  if (motionCalm() || far < 2) {
    scroller.scrollTop = goal;
    glidePulse(target);
    return;
  }
  const span = Math.min(720, 260 + Math.sqrt(far) * 12);
  const began = performance.now();
  const stop = () => {
    cancelAnimationFrame(scroller.glideFrame);
    scroller.removeEventListener('wheel', stop);
    scroller.removeEventListener('pointerdown', stop);
  };
  scroller.addEventListener('wheel', stop, { once: true, passive: true });
  scroller.addEventListener('pointerdown', stop, { once: true });
  const step = (now) => {
    const t = Math.max(0, Math.min(1, (now - began) / span));
    const eased = t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    scroller.scrollTop = from + (goal - from) * eased;
    if (t < 1) scroller.glideFrame = requestAnimationFrame(step);
    else {
      stop();
      glidePulse(target);
    }
  };
  scroller.glideFrame = requestAnimationFrame(step);
}

function flipNear(box) {
  return Boolean(box) && box.bottom > -300 && box.top < window.innerHeight + 300;
}

function flipKeyed(selector, key, change, part) {
  const targets = () => [...document.querySelectorAll(selector)].map((item) => [part ? item.querySelector(part) : item, item.getAttribute(key)]).filter(([node]) => node);
  const items = targets();
  const before = new Map(items.map(([node, id]) => [id, node.getBoundingClientRect()]).filter(([, rect]) => rect.width));
  if (part) items.forEach(([node]) => node.flipRun?.cancel());
  change();
  if (motionCalm()) return;
  const nodes = targets().map(([node, id]) => [node, node.getBoundingClientRect(), before.get(id)]);
  const moved = nodes.some(([, now, rect]) => {
    if (!now.width) return false;
    return rect && Math.abs(rect.left - now.left) + Math.abs(rect.top - now.top) >= 1;
  });
  nodes.forEach(([node, now, rect], index) => {
    if (!now.width) return;
    if (!flipNear(now) && !flipNear(rect)) return;
    if (!rect) {
      node.animate([{ opacity: 0, transform: 'translateY(8px) scale(0.98)' }, { opacity: 1, transform: 'none' }], { duration: 320, delay: (moved ? 120 : 0) + Math.min(index, 8) * 18, easing: MOTION_EASE, fill: 'backwards' });
      return;
    }
    const dx = rect.left - now.left;
    const dy = rect.top - now.top;
    const sx = rect.width / now.width;
    if (Math.abs(dx) + Math.abs(dy) < 1 && Math.abs(sx - 1) < 0.01) return;
    const zoom = part ? UI.size : 1;
    const move = (left) => `translate(${dx * left / zoom}px, ${dy * left / zoom}px)`;
    const frames = [{ transform: `${move(1)} scale(${sx}, ${part ? sx : rect.height / now.height})` }];
    if (part) {
      const at = sx > 1 ? 0.75 : 0.25;
      frames.push({ offset: at, transform: `${move(1 - at)} scale(${Math.min(1, sx)})` });
    }
    frames.push({ transform: 'none' });
    const run = node.animate(frames, { duration: 380, easing: MOTION_EASE });
    const rest = () => {
      if (node.flipRun === run) node.style.transformOrigin = '';
    };
    node.flipRun = run;
    node.style.transformOrigin = '0 0';
    run.finished.then(rest, rest);
  });
}

function foldTo(node, open) {
  if (!node) return;
  node.getAnimations().forEach((anim) => anim.cancel());
  if (open) {
    node.hidden = false;
    growIn(node);
  } else growOut(node, () => (node.hidden = true));
}

function filterList(items, keep, after = null) {
  const show = new Set(items.filter(keep));
  const box = items[0] && items[0].parentElement;
  if (!box) return after && after();
  const token = (box.filterToken = (box.filterToken || 0) + 1);
  const settle = () => {
    if (box.filterToken !== token) return;
    const coming = items.filter((item) => item.hidden && show.has(item));
    flipMove(items.filter((item) => !item.hidden), () => {
      items.forEach((item) => {
        item.style.opacity = '';
        item.hidden = !show.has(item);
      });
      if (after) after();
    });
    if (!motionCalm()) coming.forEach((item) => item.animate([{ opacity: 0, transform: 'scale(0.96)' }, { opacity: 1, transform: 'none' }], { duration: 240, easing: MOTION_EASE }));
  };
  const going = items.filter((item) => !item.hidden && !show.has(item));
  if (!going.length || motionCalm()) return settle();
  going.forEach((item) => item.animate([{ opacity: 1 }, { opacity: 0, transform: 'scale(0.97)' }], { duration: 110, easing: 'ease-in', fill: 'forwards' }).finished.then((anim) => anim.cancel(), () => {}));
  going.forEach((item) => (item.style.opacity = '0'));
  setTimeout(settle, 110);
}

function accordionClick(event) {
  const summary = event.target.closest && event.target.closest('summary');
  const box = summary && summary.parentElement;
  if (!box || box.tagName !== 'DETAILS' || motionCalm()) return;
  event.preventDefault();
  box.getAnimations().forEach((anim) => anim.cancel());
  const from = box.offsetHeight;
  if (box.open && !box.classList.contains('folding')) {
    box.classList.add('folding');
    const anim = box.animate([{ height: `${from}px`, overflow: 'hidden' }, { height: `${summary.offsetHeight}px`, overflow: 'hidden' }], { duration: 220, easing: 'cubic-bezier(0.4, 0, 0.2, 1)' });
    anim.onfinish = () => {
      box.classList.remove('folding');
      box.open = false;
    };
    return;
  }
  box.classList.remove('folding');
  box.open = true;
  box.animate([{ height: `${from}px`, overflow: 'hidden' }, { height: `${box.offsetHeight}px`, overflow: 'hidden' }], { duration: 300, easing: MOTION_EASE });
}

document.addEventListener('click', accordionClick);

function edgeStep(scroller, y, zone = 70, dt = 16) {
  const box = scroller.getBoundingClientRect();
  const edge = Math.max(18, Math.min(zone, box.height * 0.2));
  const down = y - (box.bottom - edge);
  const up = box.top + edge - y;
  const depth = down > 0 ? Math.min(1.5, down / edge) : up > 0 ? -Math.min(1.5, up / edge) : 0;
  if (!depth) return 0;
  return Math.sign(depth) * (0.1 + 1.3 * Math.pow(Math.abs(depth), 1.6)) * dt;
}

function edgeScroll(scroller, read, onStep = null) {
  let last = performance.now();
  let frame = 0;
  const tick = (now) => {
    const point = read();
    const step = point ? edgeStep(scroller, point.y, point.zone || 70, Math.max(1, Math.min(32, now - last))) : 0;
    last = now;
    if (!step) {
      frame = 0;
      return;
    }
    scrollNudge(scroller, step);
    if (onStep) onStep();
    frame = requestAnimationFrame(tick);
  };
  return {
    poke() {
      if (frame) return;
      last = performance.now();
      frame = requestAnimationFrame(tick);
    },
    stop() {
      cancelAnimationFrame(frame);
      frame = 0;
    },
  };
}

const KEY_SIGNS = { Slash: '/', Period: '.', Comma: ',', Semicolon: ';', Quote: "'", BracketLeft: '[', BracketRight: ']', Backslash: '\\', Backquote: '`', Minus: '-', Equal: '=' };

function keyLatin(event) {
  if (!/[^\u0000-\u024f]/.test(event.key || '')) return event.key || '';
  const known = event.keyCode >= 48 && event.keyCode <= 90 ? String.fromCharCode(event.keyCode) : KEY_SIGNS[event.code] || event.key;
  return event.shiftKey ? known : known.toLowerCase();
}

window.addEventListener(
  'keydown',
  (event) => {
    if (!(event.ctrlKey || event.metaKey) || event.getModifierState('AltGraph')) return;
    const key = keyLatin(event);
    if (key !== event.key) Object.defineProperty(event, 'key', { value: key });
  },
  true,
);

const COVERS = '[aria-modal="true"], .cmd-back, .keys-back, #helpSheet, #gallery';

function coverTop() {
  return [...document.querySelectorAll(COVERS)].filter((el) => !el.closest('[hidden], .leaving') && el.getClientRects().length).pop() || null;
}

const OWN_UNDO = '.data-dialog, .an-sheet, .fv-back';
const TYPED = { el: null, was: '', past: [], next: [], at: 0, longer: false, own: false };

function typedField(el) {
  return Boolean(el && el.matches && el.matches('textarea, input:not([type=checkbox], [type=radio], [type=range], [type=file], [type=color])') && el.closest(`#title, #palette, #ffind, #recentSearch, .fpop, .cpop, .menu, .fmenu, ${COVERS}`) && !el.closest('.data-dialog, .an-sheet'));
}

function typedInput(event) {
  const el = event.target;
  if (TYPED.own || !typedField(el)) return;
  if (event.type === 'beforeinput') {
    if (TYPED.el !== el) Object.assign(TYPED, { el, past: [], next: [], at: 0 });
    TYPED.was = el.value;
    return;
  }
  if (TYPED.el !== el || el.value === TYPED.was) return;
  const longer = el.value.length > TYPED.was.length;
  if (!TYPED.past.length || longer !== TYPED.longer || event.timeStamp - TYPED.at > 700) TYPED.past.push(TYPED.was);
  Object.assign(TYPED, { next: [], at: event.timeStamp, longer });
}

function typedUndo(event) {
  const key = String(event.key).toLowerCase();
  if (!(event.ctrlKey || event.metaKey) || event.altKey || !['z', 'y'].includes(key)) return;
  const el = event.target;
  const field = typedField(el);
  const top = coverTop();
  if (!field && (!top || top.matches(OWN_UNDO))) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  const back = key === 'z' && !event.shiftKey;
  const from = back ? TYPED.past : TYPED.next;
  if (!field || TYPED.el !== el || !from.length) return;
  (back ? TYPED.next : TYPED.past).push(el.value);
  el.value = from.pop();
  Object.assign(TYPED, { at: 0, own: true });
  el.dispatchEvent(new Event('input', { bubbles: true }));
  TYPED.own = false;
}

['beforeinput', 'input'].forEach((name) => window.addEventListener(name, typedInput, true));
document.addEventListener('focusin', () => (TYPED.el = null));
window.addEventListener('keydown', typedUndo, true);

const LAYERS = [];

function layer(open, close) {
  LAYERS.push({ open, close });
}

window.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape' || event.defaultPrevented) return;
  const top = [...LAYERS].reverse().find((item) => item.open());
  if (!top) return;
  event.preventDefault();
  top.close();
});

function pillBox(el, host) {
  const outer = host.getBoundingClientRect();
  const inner = el.getBoundingClientRect();
  const hs = getComputedStyle(host);
  const es = getComputedStyle(el);
  const k = outer.width / parseFloat(hs.width) || 1;
  const w = parseFloat(es.width);
  const h = parseFloat(es.height);
  return { x: ((inner.left + inner.right) / 2 - outer.left) / k - parseFloat(hs.borderLeftWidth) - w / 2, y: ((inner.top + inner.bottom) / 2 - outer.top) / k - parseFloat(hs.borderTopWidth) - h / 2, w, h };
}

function glideMark(box, target, kind, before = null) {
  if (!box) return null;
  let mark = [...box.children].find((child) => child.classList.contains(kind));
  if (!target) {
    if (mark) mark.style.opacity = '0';
    return mark;
  }
  const place = () => {
    const at = pillBox(target, box);
    mark.style.opacity = '';
    mark.style.width = `${at.w}px`;
    mark.style.height = `${at.h}px`;
    mark.style.borderRadius = getComputedStyle(target).borderRadius;
    mark.style.cornerShape = getComputedStyle(target).cornerShape || '';
    mark.style.transform = `translate(${at.x}px, ${at.y}px)`;
  };
  const fresh = !mark;
  if (fresh) {
    mark = h('span', { class: kind, 'aria-hidden': 'true' });
    box.prepend(mark);
  }
  if (fresh && (!before || !before.width || motionCalm())) {
    mark.classList.add('snap');
    place();
    mark.getBoundingClientRect();
    mark.classList.remove('snap');
    return mark;
  }
  if (fresh) {
    mark.classList.add('snap');
    Object.assign(mark.style, before);
    mark.getBoundingClientRect();
    mark.classList.remove('snap');
  }
  place();
  return mark;
}

function zoomSay(text) {
  zoomPick.setLabel(text);
}

function shut(node) {
  return !node || !node.isConnected || node.hidden || node.classList.contains('leaving');
}

function tipIfClipped(el, holder = el) {
  if (!el || !el.isConnected) return;
  const raw = el.value !== undefined ? el.value : el.dataset && el.dataset.flat ? el.dataset.flat : el.textContent || '';
  const text = (typeof mathFlat === 'function' && el.value !== undefined ? mathFlat(raw) : raw).trim();
  const clipped = el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1;
  if (clipped && text) holder.title = text;
  else if (holder.title === text) holder.removeAttribute('title');
}

function toggleShown(node) {
  if (node.hidden || node.classList.contains('leaving')) reveal(node);
  else conceal(node);
}

const THEME_TOUCH = { x: 0, y: 0, at: -1e9, held: false };

function themeTurnTouch(event) {
  const turn = applyAppearance.turn;
  const down = event.type === 'pointerdown';
  if (down) Object.assign(THEME_TOUCH, { x: event.clientX, y: event.clientY, at: performance.now() });
  if (down) {
    THEME_TOUCH.held = Boolean(turn && event.target === document.documentElement);
    if (THEME_TOUCH.held) turn.skipTransition();
  }
  if (!THEME_TOUCH.held) return;
  if (event.type !== 'click') {
    event.stopPropagation();
    return;
  }
  THEME_TOUCH.held = false;
  const under = document.elementFromPoint(event.clientX, event.clientY);
  const button = under && under.closest('button, a, [role="radio"], [role="switch"], input');
  if (button && !button.contains(event.target)) {
    event.stopPropagation();
    button.click();
  }
}

['pointerdown', 'mousedown', 'click'].forEach((type) => window.addEventListener(type, themeTurnTouch, true));

function themePour(turn) {
  const near = performance.now() - THEME_TOUCH.at < 1200;
  const x = near ? THEME_TOUCH.x : innerWidth / 2;
  const y = near ? THEME_TOUCH.y : innerHeight / 2;
  const reach = Math.ceil(Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y))) + 8;
  turn.ready
    .then(() => {
      const pour = document.documentElement.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${reach}px at ${x}px ${y}px)`] },
        { duration: 720, easing: 'cubic-bezier(0.45, 0.02, 0.2, 1)', fill: 'both', pseudoElement: '::view-transition-new(root)' },
      );
      const done = () => pour.cancel();
      turn.finished.then(done, done);
    })
    .catch(() => {});
}

function applyAppearance() {
  const root = document.documentElement;
  const turning = !!root.dataset.theme && root.dataset.theme !== UI.theme;
  const paint = () => {
    root.dataset.theme = UI.theme;
    root.style.setProperty('--ui', UI.size);
  };
  localStorage.setItem('studio.theme', UI.theme);
  localStorage.setItem('studio.size', String(UI.size));
  themeMarks();
  if (turning && typeof document.startViewTransition === 'function' && !motionCalm() && !root.classList.contains('lite') && !document.hidden) {
    if (applyAppearance.turn) applyAppearance.turn.skipTransition();
    root.classList.add('theme-turning');
    const turn = document.startViewTransition(paint);
    applyAppearance.turn = turn;
    themePour(turn);
    turn.finished.finally(() => {
      if (applyAppearance.turn !== turn) return;
      applyAppearance.turn = null;
      root.classList.remove('theme-turning');
    });
    return;
  }
  paint();
}

function popState(anchor, on) {
  if (!anchor || !anchor.setAttribute) return;
  anchor.setAttribute('aria-expanded', on ? 'true' : 'false');
}

function closeMenu() {
  if (!openMenu) return;
  const { node, button, move, from, gone } = openMenu;
  openMenu = null;
  if (move) button.removeEventListener('keydown', move);
  conceal(node, true);
  button.classList.remove('open');
  popState(button, false);
  if (from) popState(from, false);
  if (gone) gone();
}

function menuAgain(button) {
  const menu = Boolean(openMenu) && (openMenu.button === button || openMenu.from === button);
  const colour = typeof colourPop !== 'undefined' && Boolean(colourPop) && colourPop.anchor === button;
  const font = typeof fontPop !== 'undefined' && Boolean(fontPop) && fontPop.anchor === button;
  closeMenu();
  if (colour) closeColourPop();
  if (font) closeFontPop();
  return menu || colour || font;
}

window.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape' || !openMenu) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  closeMenu();
}, true);

function menuItems(choices) {
  return choices.map((choice) => (typeof choice === 'object' ? choice : { value: choice, label: choice === '' ? 'auto' : choice }));
}

function menuFace(item) {
  return `${item.icon ? `<span class="menu-icon">${icon(item.icon, 16)}</span>` : ''}<span class="menu-label" style="${item.style || ''}">${item.label}</span>${item.hint ? `<kbd class="menu-hint">${keyLabel(item.hint)}</kbd>` : ''}<span class="tick">${icon('check', 15)}</span>`;
}

function menuPlace(node, button, up, long) {
  const k = UI.size;
  const gap = 8;
  const rect = button.getBoundingClientRect();
  if (!long) node.style.maxHeight = 'none';
  const box = node.getBoundingClientRect();
  const over = rect.top - 16;
  const under = window.innerHeight - rect.bottom - 16;
  const above = (up && over >= box.height) || (under < box.height && over > under);
  const space = above ? over : under;
  const tall = !long && box.height > space && box.height <= window.innerHeight - 2 * gap;
  if (box.height > space && !tall) node.style.maxHeight = `${Math.max(96, space) / k}px`;
  const { width, height } = node.getBoundingClientRect();
  let left = rect.left + width > window.innerWidth - 16 ? rect.right - width : rect.left;
  let top = above ? Math.max(gap, rect.top - height - gap) : rect.bottom + gap;
  if (tall) {
    top = Math.max(gap, Math.min(above ? rect.bottom - height : rect.top, window.innerHeight - height - gap));
    if (rect.right + gap + width <= window.innerWidth - 16) left = rect.right + gap;
    else if (rect.left - gap - width >= 12) left = rect.left - gap - width;
  }
  node.style.left = `${Math.max(12, Math.min(left, window.innerWidth - width - 16)) / k}px`;
  node.style.top = `${top / k}px`;
  menuWhole(node);
}

function menuWhole(node) {
  const list = node.querySelector(':scope > .menu-list');
  node.querySelectorAll('.mrow').forEach((row) => row.classList.remove('mrow'));
  node.classList.toggle('whole', Boolean(list) && list.scrollHeight <= list.clientHeight + 1);
}

function popLayer(trigger, base = 90) {
  let top = base;
  for (let el = trigger; el && el !== document.body; el = el.parentElement) {
    const z = parseInt(getComputedStyle(el).zIndex, 10);
    if (Number.isFinite(z) && z >= top) top = z + 1;
  }
  return top;
}

function showMenu(button, choices, current, onPick, up) {
  if (menuAgain(button)) return;
  let items = menuItems(typeof choices === 'function' ? choices() : choices);
  const node = h('div', { class: 'menu', role: 'menu' });
  const list = h('div', { class: 'menu-list', role: 'none' });
  const radio = items.some((item) => item.value === current);
  const usable = (index) => index >= 0 && !items[index].disabled;
  let active = items.findIndex((item) => item.value === current);
  if (!usable(active)) active = Math.max(0, items.findIndex((item) => !item.disabled));
  const strip = items.some((item) => item.tool) ? h('div', { class: 'menu-strip', role: 'group' }) : null;
  const buttons = items.map((item, index) => {
    if (item.tool) {
      const tool = h('button', {
        type: 'button',
        class: `menu-tool${item.on ? ' on' : ''}${item.swatch ? ' inked' : ''}`,
        role: 'menuitemcheckbox',
        'aria-checked': String(Boolean(item.on)),
        'aria-label': item.label,
        title: keyLabel(item.hint ? `${item.label} (${item.hint})` : item.label),
        html: `${icon(item.icon, 17)}${item.swatch ? '<span class="menu-tool-ink"></span>' : ''}`,
        onclick: () => {
          closeMenu();
          onPick(item.value);
        },
        onmouseenter: () => highlight(index, false),
      });
      if (item.swatch) tool.style.setProperty('--swatch', item.swatch);
      return tool;
    }
    const entry = h(
      'button',
      {
        type: 'button',
        class: `list-row${item.value === current ? ' on' : ''}${item.rule || (item.danger && index && !items[index - 1].danger) ? ' ruled' : ''}${item.danger ? ' danger' : ''}`,
        role: radio ? 'menuitemradio' : 'menuitem',
        'aria-checked': radio ? String(item.value === current) : null,
        disabled: item.disabled ? 'disabled' : null,
        'data-value': String(item.value),
        html: menuFace(item),
        onclick: () => {
          if (items[index].disabled) return;
          if (items[index].stay) {
            stay(item.value);
            return;
          }
          closeMenu();
          onPick(item.value);
        },
        onmouseenter: () => !items[index].disabled && highlight(index, false),
      },
    );
    return entry;
  });
  const renew = () => {
    const next = new Map(menuItems(choices()).map((item) => [item.value, item]));
    items = items.map((item, index) => {
      const fresh = next.get(item.value) || { ...item, disabled: true };
      if (menuFace(fresh) !== menuFace(item)) buttons[index].innerHTML = menuFace(fresh);
      buttons[index].disabled = Boolean(fresh.disabled);
      return fresh;
    });
  };
  const stay = (value) => {
    const held = document.activeElement;
    onPick(value);
    if (!openMenu || openMenu.node !== node) return;
    renew();
    if (held && held !== document.activeElement && (node.contains(held) || button.contains(held))) held.focus({ preventScroll: true });
  };
  const highlight = (index, reveal = true) => {
    if (!buttons[index]) return;
    active = index;
    buttons.forEach((entry, i) => entry.classList.toggle('active', i === index));
    if (!reveal) return;
    if (typeof feelReveal === 'function') feelReveal(buttons[index]);
    else buttons[index].scrollIntoView({ block: 'nearest' });
  };
  let search = null;
  if (items.length > 24) {
    search = h('input', { type: 'text', class: 'menu-search', spellcheck: 'false', placeholder: 'Search' });
    search.addEventListener('input', () => {
      const term = search.value.trim().toLowerCase();
      filterList(buttons, (entry) => term === '' || items[buttons.indexOf(entry)].label.toLowerCase().includes(term), () => {
        const first = buttons.findIndex((entry) => !entry.hidden);
        if (buttons[active].hidden && first >= 0) highlight(first);
      });
    });
    node.append(search);
  }
  buttons.forEach((entry, index) => {
    if (!items[index].tool) return list.append(entry);
    strip.append(entry);
    if (!strip.parentNode) list.append(strip);
  });
  node.append(list);
  node.addEventListener('mousedown', (event) => {
    if (event.target.tagName !== 'INPUT') event.preventDefault();
  });
  node.style.zIndex = String(popLayer(button));
  node.style.animationName = 'none';
  document.body.append(node);
  node.style.minWidth = `${Math.max(button.getBoundingClientRect().width / UI.size, 150)}px`;
  menuPlace(node, button, up, radio && list.scrollHeight > 480);
  if (typeof choices === 'function') node.style.minWidth = `${node.offsetWidth}px`;
  button.classList.add('open');
  popState(button, true);
  if (buttons[active] && (radio || search || document.documentElement.classList.contains('kbd'))) buttons[active].classList.add('active');
  menuGrow(node, button);
  const move = (event) => {
    if (!openMenu || openMenu.node !== node) return;
    if (event.target !== search && event.target.matches && event.target.matches('input, textarea')) {
      if (event.key === 'Enter') closeMenu();
      return;
    }
    const visible = buttons.map((entry, i) => (entry.hidden || items[i].disabled ? -1 : i)).filter((i) => i >= 0);
    if (!visible.length) return;
    const at = visible.indexOf(active);
    const last = visible.length - 1;
    const lit = at >= 0 && buttons[active].classList.contains('active');
    const tools = visible.filter((i) => items[i].tool);
    const across = tools.indexOf(active);
    const step = (way) => {
      const lines = visible.filter((i) => !items[i].tool || i === tools[0]);
      const line = lines.indexOf(across >= 0 ? tools[0] : active);
      return lines[(line + way + lines.length) % lines.length];
    };
    if (lit && across >= 0 && (event.key === 'ArrowRight' || event.key === 'ArrowLeft')) highlight(tools[(across + (event.key === 'ArrowRight' ? 1 : -1) + tools.length) % tools.length]);
    else if (!lit && (event.key === 'ArrowDown' || event.key === 'Enter' || (event.key === ' ' && event.target !== search))) highlight(visible[at < 0 ? 0 : at]);
    else if (event.key === 'ArrowDown') highlight(at < 0 ? visible[0] : step(1));
    else if (event.key === 'ArrowUp') highlight(at < 0 ? visible[last] : step(-1));
    else if (event.key === 'Home') highlight(visible[0]);
    else if (event.key === 'End') highlight(visible[last]);
    else if (event.key === 'Enter' || (event.key === ' ' && event.target !== search)) {
      const pick = at < 0 ? visible[0] : active;
      if (items[pick] && !items[pick].disabled) buttons[pick].click();
    }
    else if (event.key.length === 1 && event.target !== search && !event.ctrlKey && !event.metaKey && !event.altKey) {
      const starts = visible.filter((i) => String(items[i].label || '').toLowerCase().startsWith(event.key.toLowerCase()));
      if (starts.length) highlight(starts[(starts.indexOf(active) + (lit ? 1 : 0)) % starts.length] ?? starts[0]);
    } else return;
    event.preventDefault();
    event.stopPropagation();
  };
  openMenu = { node, button, move, renew: typeof choices === 'function' ? renew : null };
  node.addEventListener('keydown', move);
  button.addEventListener('keydown', move);
  if (search) search.focus();
}

function dropdown({ choices, value, onPick, label, className = '', keep = false, up = false, leading = '', now = null }) {
  const text = h('span', { class: 'drop-text' });
  const button = h('button', { type: 'button', class: `drop ${className}`.trim() });
  let current = value;
  const caption = () => {
    if (label !== undefined && keep) return label;
    const hit = menuItems(choices).find((item) => item.value === current);
    return hit ? hit.label : String(current || 'auto');
  };
  const paint = () => {
    text.textContent = caption();
  };
  button.append(leading ? h('span', { class: 'drop-icon', html: leading }) : '', text, h('span', { class: 'drop-chevron', html: icon('chevron', 16) }));
  button.addEventListener('click', () => {
    if (openMenu && openMenu.button === button) closeMenu();
    else {
      if (now) current = now();
      showMenu(button, choices, current, (picked) => {
        current = picked;
        paint();
        onPick(picked);
      }, up);
    }
  });
  button.addEventListener('keydown', (event) => {
    if (!openMenu && ['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(event.key)) {
      event.preventDefault();
      button.click();
    }
  });
  button.setLabel = (next) => {
    label = next;
    paint();
  };
  button.setValue = (next) => {
    current = next;
    paint();
  };
  paint();
  return button;
}

function numberBox({ value = '', choices = [], onPick, min = 1, max = 400, base = () => 11, empty = '', className = '', title = '', unit = '' }) {
  const box = h('div', { class: `numbox ${className}`.trim(), title });
  const input = h('input', { type: 'text', class: 'numbox-in', inputmode: 'decimal', spellcheck: 'false', autocomplete: 'off', 'aria-label': (title || empty || 'Number').split(':')[0] });
  const arrow = h('button', { type: 'button', class: 'numbox-arrow', tabindex: '-1', 'aria-label': 'Choose from a list', html: icon('chevron', 14) });
  let current = value === null || value === undefined ? '' : String(value);
  const paint = () => {
    input.value = current;
    input.placeholder = empty;
  };
  const clean = (raw) => {
    const number = parseFloat(String(raw).replace(',', '.'));
    if (!Number.isFinite(number)) return null;
    return String(Math.round(Math.min(max, Math.max(min, number)) * 10) / 10);
  };
  const pick = (next) => {
    current = next;
    paint();
    onPick(next);
  };
  const commit = () => {
    const raw = input.value.trim();
    if (!raw) {
      if (empty && current !== '') pick('');
      else paint();
      return;
    }
    const next = clean(raw);
    if (next === null) paint();
    else if (next !== current) pick(next);
    else paint();
  };
  input.addEventListener('focus', () => setTimeout(() => input.select(), 0));
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      commit();
      box.dispatchEvent(new Event('numbox-done'));
    } else if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      paint();
      box.dispatchEvent(new Event('numbox-done'));
    } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
      event.preventDefault();
      const now = parseFloat(input.value) || parseFloat(current) || base();
      const next = clean(event.key === 'ArrowUp' ? Math.floor(now) + 1 : Math.ceil(now) - 1);
      if (next !== null) {
        pick(next);
        input.select();
      }
    }
  });
  input.addEventListener('change', commit);
  arrow.addEventListener('mousedown', (event) => event.preventDefault());
  arrow.addEventListener('click', () => {
    if (openMenu && openMenu.button === box) closeMenu();
    else showMenu(box, choices, current, pick);
  });
  box.append(input, unit ? h('span', { class: 'numbox-unit', text: unit }) : '', choices.length ? arrow : '');
  box.input = input;
  box.setValue = (next) => {
    current = next === null || next === undefined ? '' : String(next);
    if (document.activeElement !== input) paint();
  };
  paint();
  return box;
}

const SIZE_VARS = ['--ui', '--status-h', '--home-w'];

function sizeGlide(size) {
  const page = typeof FLOW !== 'undefined' && FLOW.editor && FLOW.editor.view.dom;
  if (page && !page.style.getPropertyValue('--ui')) {
    const now = getComputedStyle(page);
    SIZE_VARS.map((name) => [name, now.getPropertyValue(name)]).forEach(([name, value]) => page.style.setProperty(name, value));
  }
  document.body.style.setProperty('--ui', String(size));
}

function sizeLand() {
  const page = typeof FLOW !== 'undefined' && FLOW.editor && FLOW.editor.view.dom;
  if (page) SIZE_VARS.forEach((name) => page.style.removeProperty(name));
  document.body.style.removeProperty('--ui');
  applyAppearance();
  if (typeof srcSteadySoon === 'function') srcSteadySoon();
}

function tweenSize(target) {
  const from = UI.size;
  UI.size = target;
  localStorage.setItem('studio.size', String(target));
  const begin = performance.now();
  const span = 320;
  cancelAnimationFrame(tweenSize.frame);
  const step = (now) => {
    const t = Math.max(0, Math.min(1, (now - begin) / span));
    const eased = 1 - (1 - t) ** 4;
    sizeGlide(from + (target - from) * eased);
    if (t < 1) tweenSize.frame = requestAnimationFrame(step);
    else {
      sizeLand();
      if (typeof layout === 'function' && S.pages.length) layout();
    }
  };
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
    applyAppearance();
    if (typeof layout === 'function' && S.pages.length) layout();
    return;
  }
  tweenSize.frame = requestAnimationFrame(step);
}

function themeMarks() {
  document.querySelectorAll('.themes .theme[data-pick]').forEach((card) => {
    const on = card.dataset.pick === UI.theme;
    card.classList.toggle('on', on);
    card.setAttribute('aria-checked', String(on));
  });
}

function themePick(id) {
  UI.theme = id;
  applyAppearance();
}

function themeGrid() {
  return h(
    'div',
    { class: 'themes', role: 'radiogroup', 'aria-label': 'Theme' },
    THEMES.map((theme) =>
      h(
        'button',
        {
          type: 'button',
          class: `theme${theme.id === UI.theme ? ' on' : ''}`,
          role: 'radio',
          'aria-checked': String(theme.id === UI.theme),
          'data-pick': theme.id,
          onclick: () => themePick(theme.id),
        },
        h('span', { class: 'scene', style: `--m:${theme.mat};--p:${theme.paper};--k:${theme.ink}` }, h('i'), h('b')),
        h('span', { class: 'theme-label', text: theme.name }),
      ),
    ),
  );
}

function sizePicker() {
  return segmented(
    SIZES.map((size) => ({ value: size.value, label: size.label, title: `Interface size ${size.label}` })),
    UI.size,
    (value) => tweenSize(value),
  );
}

document.addEventListener('mousedown', (event) => {
  if (openMenu && !event.target.closest('.menu') && ![openMenu.button, openMenu.from].some((owner) => owner && owner.contains(event.target))) closeMenu();
});

applyAppearance();
