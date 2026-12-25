const FEEL = {
  x: -1,
  y: -1,
  queued: false,
  item: null,
  panel: null,
  tilted: null,
  anchor: null,
  anchorAt: 0,
  lit: null,
  litPanel: null,
  lights: { item: [], panel: [] },
  calm: window.matchMedia('(prefers-reduced-motion: reduce)'),
};

const FEEL_ITEMS = [
  '#bar .pill',
  '#bar .round',
  '#bar .wbtn',
  '#modeSwitch .tk-mode',
  '#statusbar .pill',
  '#statusbar .round',
  '#statusPill > button',
  '#dock .view-opt',
  '#dock .drop',
  '#dock button',
  '#fbar[data-floating] .fbtn',
  '#fbar[data-floating] .fpick',
  '.menu-list button',
  '.fmenu .frow',
  '#panel .pill',
  '#panel .seg button',
  '#panel .srcs-card:not(.editing)',
  '.cmd-box .pill',
  '#start .pill',
  '#start .round',
  '#start .home-doc',
  '#start .home-tile',
  '#start .home-desk',
  '#start .home-all-link',
  '#homeTools .round',
  '#think .tk-card',
  '#think .tk-item',
  '#think .tk-tool',
  '#think .tk-zoom-btn',
  '#think .tk-go',
  '.ev-btn',
  '#proof .pill',
  '#proof .round',
  '#proof .pf-row',
  '#proof .pb-moment',
  '#gallery .g-close',
  '.fp-sheet :is(.fp-place, .fp-crumb, .fp-nav, .pill)',
  '.stat-tile',
  '.stat-chip',
  '.news-row.live',
  '.hv-chip',
  '#panel .card',
  '.page-tool',
  '.page-add',
].join(', ');

const FEEL_PANELS = ['#statusPill', '#fbar[data-floating]', '.fmenu', '.menu', '#think .tk-rail', '#think .tk-inbox', '#proof .pf-share', '.ev-panel', '#statusbar', '#dock'].join(', ');

const FEEL_LISTS = '.fmenu, .menu-list, .fpop-list, .cmd-list, .fpick-rows, .outline-list, .tk-list';

const FEEL_EDGE = { list: null, vy: 0, movedAt: 0, zoneAt: 0, dwellRow: null, speed: 0, last: 0, raf: 0 };

const FEEL_TILT = { '#think .tk-card': TILT.card };

const FEEL_QUIET = '#pages, .pb-track, .ProseMirror, [contenteditable="true"], [contenteditable="plaintext-only"], input, textarea, select, .tk-editing';

const STILL = { x: NaN, y: NaN, on: false, here: null, kind: 'mouse', item: null, held: [], replaying: false, sheets: new WeakSet() };

const STILL_ITEMS = 'button, a, label, li, [role="option"], [role="menuitem"], [role="tab"], [role="radio"], .fp-card, .iv-card, .iv-chip, .frow, .list-row, .home-doc, .home-tile, .tk-card';

const STILL_MARK = 'data-hover-still';

const STILL_HERE = 'data-hover-still-here';

const STILL_BREAKS = ' >+~,';

function hoverLive() {
  return !STILL.on;
}

function stillPlace(target) {
  let here = target instanceof Element && document.body.contains(target) ? target : document.body;
  while (here !== document.body && here.parentElement !== document.body) here = here.parentElement;
  if (STILL.here === here || STILL.here === document.body) return;
  if (STILL.here) STILL.here.removeAttribute(STILL_HERE);
  STILL.here = here;
  here.setAttribute(STILL_HERE, '');
}

function stillSet(on, target = null) {
  if (on) stillPlace(target);
  if (STILL.on === on) return;
  STILL.on = on;
  document.documentElement.toggleAttribute(STILL_MARK, on);
  if (on || !STILL.here) return;
  STILL.here.removeAttribute(STILL_HERE);
  STILL.here = null;
}

function stillMouse(event) {
  if (event.pointerType) return event.pointerType === 'mouse';
  return STILL.kind === 'mouse' && !(event.sourceCapabilities && event.sourceCapabilities.firesTouchEvents);
}

function stillOver(event) {
  if (STILL.replaying || !event.isTrusted) return;
  const moved = Math.abs(event.clientX - STILL.x) >= 1 || Math.abs(event.clientY - STILL.y) >= 1;
  if (STILL.on && !moved) stillPlace(event.target);
  if (event.buttons || !stillMouse(event) || moved) return;
  if (!STILL.on && STILL.item && STILL.item.isConnected && STILL.item.contains(event.target)) return;
  event.stopImmediatePropagation();
  STILL.held = [...STILL.held.slice(-40), { type: event.type, target: event.target }];
  stillSet(true, event.target);
}

function stillMove(event) {
  STILL.kind = event.pointerType || 'mouse';
  if (STILL.kind !== 'mouse' || (event.clientX === STILL.x && event.clientY === STILL.y && event.type === 'pointermove')) return;
  STILL.x = event.clientX;
  STILL.y = event.clientY;
  STILL.item = event.target instanceof Element ? event.target.closest(STILL_ITEMS) : null;
  if (STILL.on) stillWake(event);
}

function stillWake(event) {
  const held = STILL.held;
  const under = event.target instanceof Node ? event.target : null;
  STILL.held = [];
  stillSet(false);
  if (!under) return;
  const done = [];
  STILL.replaying = true;
  try {
    held.forEach(({ type, target }) => {
      if (!target.isConnected || !target.contains(under) || done.some((item) => item.type === type && item.target === target)) return;
      done.push({ type, target });
      const Kind = type.startsWith('pointer') ? PointerEvent : MouseEvent;
      const bubbles = type.endsWith('over');
      target.dispatchEvent(new Kind(type, { bubbles, cancelable: bubbles, composed: true, view: window, clientX: event.clientX, clientY: event.clientY, screenX: event.screenX, screenY: event.screenY, pointerId: event.pointerId || 1, pointerType: 'mouse', isPrimary: true }));
    });
  } finally {
    STILL.replaying = false;
  }
}

function stillFollow(under, x, y) {
  STILL.item = under.closest(STILL_ITEMS);
  if (STILL.on && STILL.item) stillWake({ target: under, clientX: x, clientY: y, screenX: 0, screenY: 0 });
}

function stillShut(text, open) {
  let depth = 0;
  for (let at = open; at < text.length; at += 1) {
    if (text[at] === '(' || text[at] === '[') depth += 1;
    if ((text[at] === ')' || text[at] === ']') && (depth -= 1) === 0) return at + 1;
  }
  return text.length;
}

function stillBack(text, end, stops) {
  let at = end;
  for (let depth = 0; at > 0; at -= 1) {
    const char = text[at - 1];
    if (char === ')' || char === ']') depth += 1;
    else if ((char === '(' || char === '[') && !depth) break;
    else if (char === '(' || char === '[') depth -= 1;
    else if (!depth && stops.includes(char)) break;
  }
  return at;
}

function stillGuard(text, end) {
  const start = stillBack(text, end, STILL_BREAKS);
  let group = '';
  let tag = '';
  for (let at = start; at < end; ) {
    if (text.startsWith('::', at)) return '*';
    if (text[at] === '[') return text.slice(at, stillShut(text, at));
    const name = text.slice(at, end).match(/^(?:[#.:]?[\w-]+|\*)/);
    if (!name) return '*';
    const next = at + name[0].length;
    const shut = text[next] === '(' ? stillShut(text, next) : next;
    if (/^[#.]/.test(name[0])) return name[0];
    if (/^[\w-]/.test(name[0])) tag = name[0];
    if (/^:(?:is|where)$/.test(name[0]) && shut <= end) group = group || text.slice(at, shut);
    at = shut;
  }
  if (tag || group) return tag || group;
  const outer = !text.slice(stillBack(text, start, ','), start).trim() && text.slice(0, stillBack(text, start, '')).match(/:(?:is|where|not)\($/);
  return outer ? stillGuard(text, outer.index) : '*';
}

function stillText(text) {
  return text.replace(/:hover(?![\w-])/g, (hover, at) => {
    const guard = stillGuard(text, at);
    return `${hover}:where(:not([${STILL_HERE}] ${guard}, ${guard}[${STILL_HERE}]))`;
  });
}

function stillRules(rules) {
  [...rules].forEach((rule) => {
    const text = rule.selectorText;
    if (text && text.includes(':hover') && !text.includes(STILL_MARK)) rule.selectorText = stillText(text);
    if (rule.cssRules && rule.cssRules.length) stillRules(rule.cssRules);
  });
}

function stillSheets() {
  [...document.styleSheets].forEach((sheet) => {
    if (STILL.sheets.has(sheet)) return;
    STILL.sheets.add(sheet);
    try {
      stillRules(sheet.cssRules);
    } catch (error) {
      return;
    }
  });
}

function stillInit() {
  stillSet(true);
  stillSheets();
  ['pointerover', 'pointerenter', 'mouseover', 'mouseenter'].forEach((type) => window.addEventListener(type, stillOver, true));
  window.addEventListener('pointermove', stillMove, { capture: true, passive: true });
  document.addEventListener('load', (event) => event.target instanceof HTMLLinkElement && stillSheets(), true);
  new MutationObserver(() => requestAnimationFrame(stillSheets)).observe(document.head, { childList: true, subtree: true, characterData: true });
}

function feelCalm() {
  return FEEL.calm.matches || tierLite() || document.documentElement.dataset.theme === 'contrast';
}

function feelScale(el) {
  const rect = el.getBoundingClientRect();
  return { rect, scale: el.offsetWidth ? rect.width / el.offsetWidth : 1 };
}

function feelRadius(el, scale) {
  const radius = getComputedStyle(el).borderRadius || '0px';
  if (radius.includes('/')) return radius;
  return radius
    .split(' ')
    .map((part) => (part.endsWith('px') ? `${(parseFloat(part) * scale).toFixed(2)}px` : part))
    .join(' ');
}

const FEEL_SHAPES = { '#start .home-desk': '.home-sheet.front', '#start .home-tile': '.home-tile-page' };

function feelQuad(target) {
  const pick = Object.keys(FEEL_SHAPES).find((selector) => target.matches(selector));
  const body = pick && target.querySelector(FEEL_SHAPES[pick]);
  if (!body) return null;
  if (getComputedStyle(body).position === 'static') body.style.position = 'relative';
  if (!body.feelProbes || body.feelProbes.some((probe) => probe.parentNode !== body)) {
    body.feelProbes = [[0, 0], [100, 0], [100, 100], [0, 100]].map(([x, y]) => {
      const probe = h('i', { class: 'feel-probe', 'aria-hidden': 'true', style: `left:${x}%;top:${y}%` });
      body.append(probe);
      return probe;
    });
  }
  return body.feelProbes.map((probe) => {
    const box = probe.getBoundingClientRect();
    return [box.left, box.top];
  });
}

function feelLight(kind) {
  const pool = FEEL.lights[kind];
  let light = pool.find((item) => !item.target);
  if (!light) {
    const el = h('div', { class: `feel-light feel-${kind}`, 'aria-hidden': 'true' });
    document.body.append(el);
    light = { el, target: null, timer: 0 };
    pool.push(light);
  }
  return light;
}

function feelAim(kind, target) {
  const pool = FEEL.lights[kind];
  const now = pool.find((item) => item.target === target);
  pool.forEach((item) => {
    if (item === now || !item.target) return;
    item.el.classList.remove('on');
    const gone = item.target;
    clearTimeout(item.timer);
    item.timer = setTimeout(() => {
      if (item.target === gone && !item.el.classList.contains('on')) item.target = null;
    }, 260);
    item.leaving = true;
  });
  if (!target) return null;
  if (now) {
    clearTimeout(now.timer);
    now.el.classList.add('on');
    return now;
  }
  const light = feelLight(kind);
  clearTimeout(light.timer);
  light.target = target;
  light.leaving = false;
  feelPlace(light, true);
  requestAnimationFrame(() => light.target === target && light.el.classList.add('on'));
  return light;
}

function feelGone(target) {
  if (!target || !target.isConnected || target.closest('.leaving, [inert], [hidden]')) return true;
  return !target.getClientRects().length;
}

function feelClip(target, rect) {
  let top = rect.top;
  let left = rect.left;
  let bottom = rect.bottom;
  let right = rect.right;
  let round = 0;
  for (let node = target.parentElement; node && node !== document.body; node = node.parentElement) {
    const style = getComputedStyle(node);
    if (style.overflowY === 'visible' && style.overflowX === 'visible') continue;
    const box = node.getBoundingClientRect();
    const scale = node.offsetWidth ? box.width / node.offsetWidth : 1;
    const inner = { top: box.top + node.clientTop * scale, left: box.left + node.clientLeft * scale, bottom: box.top + (node.clientTop + node.clientHeight) * scale, right: box.left + (node.clientLeft + node.clientWidth) * scale };
    if (inner.top > top || inner.bottom < bottom) round = Math.max(round, Math.min(14, parseFloat(style.borderTopLeftRadius) * scale || 0));
    top = Math.max(top, inner.top);
    left = Math.max(left, inner.left);
    bottom = Math.min(bottom, inner.bottom);
    right = Math.min(right, inner.right);
  }
  if (top <= rect.top + 0.5 && bottom >= rect.bottom - 0.5 && left <= rect.left + 0.5 && right >= rect.right - 0.5) return 'none';
  const t = Math.max(0, top - rect.top);
  const l = Math.max(0, left - rect.left);
  const b = Math.max(0, rect.bottom - bottom);
  const r = Math.max(0, rect.right - right);
  return `inset(${t.toFixed(1)}px ${r.toFixed(1)}px ${b.toFixed(1)}px ${l.toFixed(1)}px${round ? ` round ${round.toFixed(1)}px` : ''})`;
}

function feelPlace(light, fresh = false) {
  const target = light.target;
  if (feelGone(target)) {
    light.el.classList.remove('on');
    light.target = null;
    return;
  }
  const whole = feelScale(target);
  const scale = whole.scale;
  const quad = feelQuad(target);
  let rect = whole.rect;
  if (quad) {
    const xs = quad.map((point) => point[0]);
    const ys = quad.map((point) => point[1]);
    rect = { left: Math.min(...xs), top: Math.min(...ys), width: Math.max(...xs) - Math.min(...xs), height: Math.max(...ys) - Math.min(...ys) };
    light.el.style.clipPath = `polygon(${quad.map(([x, y]) => `${(x - rect.left).toFixed(1)}px ${(y - rect.top).toFixed(1)}px`).join(', ')})`;
    light.clipped = false;
  } else if (fresh || FEEL.reclip || !light.clipped) {
    light.el.style.clipPath = feelClip(target, rect);
    light.clipped = true;
  }
  const style = light.el.style;
  if (fresh) {
    style.borderRadius = feelRadius(target, scale);
    style.cornerShape = getComputedStyle(target).cornerShape || '';
    style.setProperty('--size', `${Math.max(46, Math.min(260, Math.max(rect.width, rect.height) * 0.95))}px`);
  }
  style.transform = `translate(${rect.left}px, ${rect.top}px)`;
  style.width = `${rect.width}px`;
  style.height = `${rect.height}px`;
  style.setProperty('--x', `${FEEL.x - rect.left}px`);
  style.setProperty('--y', `${FEEL.y - rect.top}px`);
}

function feelTilt(target) {
  if (FEEL.tilted && FEEL.tilted !== target) {
    FEEL.tilted.style.setProperty('--rx', '0deg');
    FEEL.tilted.style.setProperty('--ry', '0deg');
    FEEL.tilted.classList.remove('feel-tilt');
    FEEL.tilted = null;
  }
  if (!target) return;
  const match = Object.keys(FEEL_TILT).find((selector) => target.matches(selector));
  if (!match || target.closest('.tk-moving') || target.classList.contains('tk-editing')) return;
  const k = tierRich() ? 1 : TILT_CALM;
  const [ry, rx] = FEEL_TILT[match].map((spread) => spread * k);
  const rect = target.getBoundingClientRect();
  const x = Math.max(0, Math.min(1, (FEEL.x - rect.left) / rect.width));
  const y = Math.max(0, Math.min(1, (FEEL.y - rect.top) / rect.height));
  target.style.setProperty('--ry', `${((x - 0.5) * 2 * ry).toFixed(2)}deg`);
  target.style.setProperty('--rx', `${((0.5 - y) * 2 * rx).toFixed(2)}deg`);
  if (!target.classList.contains('feel-tilt')) target.classList.add('feel-tilt');
  FEEL.tilted = target;
}

function feelFrame() {
  FEEL.queued = false;
  const moved = FEEL.moved;
  FEEL.moved = false;
  const calm = feelCalm();
  const none = !moved && !FEEL.item && !FEEL.panel;
  const over = FEEL.x < 0 || FEEL.pressed || none || !hoverLive() ? null : moved && FEEL.over && FEEL.over.isConnected ? FEEL.over : document.elementFromPoint(FEEL.x, FEEL.y);
  FEEL.over = null;
  const quiet = !over || calm || FEEL.pressed || over.closest(FEEL_QUIET) || over.closest('.leaving, [inert]');
  const aim = (found, now) => (found === now || moved ? found : null);
  const item = quiet ? null : aim(over.closest(FEEL_ITEMS), FEEL.item);
  const panel = quiet ? null : aim(over.closest(FEEL_PANELS), FEEL.panel);
  const glow = document.documentElement.classList.contains('glow');
  const lit = glow ? item : null;
  const litPanel = glow ? panel : null;
  if (lit !== FEEL.lit) feelAim('item', lit);
  if (litPanel !== FEEL.litPanel) feelAim('panel', litPanel);
  FEEL.lit = lit;
  FEEL.litPanel = litPanel;
  FEEL.item = item;
  FEEL.panel = panel;
  Object.values(FEEL.lights)
    .flat()
    .forEach((light) => light.target && feelPlace(light));
  FEEL.reclip = false;
  feelTilt(calm || FEEL.pressed ? null : item);
}

function feelReclip() {
  FEEL.reclip = true;
  feelQueue();
}

function feelQueue() {
  if (FEEL.queued) return;
  FEEL.queued = true;
  requestAnimationFrame(feelFrame);
}

function feelDragging() {
  const think = document.getElementById('think');
  return [document.documentElement, document.body].some((node) => node.classList.contains('feel-dragging')) || Boolean(think && !think.hidden && think.querySelector('.tk-moving, .tk-ghost'));
}

function feelMove(event) {
  if (event.pointerType === 'touch') return;
  const now = performance.now();
  if (FEEL.y >= 0 && now > FEEL_EDGE.movedAt) FEEL_EDGE.vy = FEEL_EDGE.vy * 0.5 + ((event.clientY - FEEL.y) / Math.max(4, now - FEEL_EDGE.movedAt)) * 0.5;
  FEEL_EDGE.movedAt = now;
  FEEL.moved = FEEL.moved || event.clientX !== FEEL.x || event.clientY !== FEEL.y;
  FEEL.x = event.clientX;
  FEEL.y = event.clientY;
  FEEL.over = event.target instanceof Element && (!event.buttons || event.target.closest(FEEL_QUIET)) ? event.target : null;
  feelEdgeWatch(event.target);
  FEEL.pressed = event.buttons > 0 && feelDragging();
  feelQueue();
}

function feelLeave(event) {
  if (event.relatedTarget) return;
  FEEL.x = -1;
  FEEL.y = -1;
  feelQueue();
}

function feelDown(event) {
  stillMove(event);
  const button = event.target.closest && event.target.closest('button, [role="button"], .pill, .round');
  if (!button) return;
  FEEL.anchor = button;
  FEEL.anchorAt = performance.now();
  button.classList.remove('feel-spring');
}

function feelUp(event) {
  const button = FEEL.anchor;
  if (!button || !button.isConnected || feelCalm() || performance.now() - FEEL.anchorAt > 1500) return;
  if (button.closest('.menu-list, .fmenu, .fpop-list, .cmd-list, #pages')) return;
  if (!button.contains(event.target)) return;
  button.classList.remove('feel-spring');
  void button.offsetWidth;
  button.classList.add('feel-spring');
  button.addEventListener('animationend', () => button.classList.remove('feel-spring'), { once: true });
}

function feelKey(event) {
  if (event.ctrlKey || event.metaKey || event.altKey || event.key.length !== 1) return;
  if (!FEEL.item && !FEEL.panel) return;
  FEEL.x = -1;
  FEEL.y = -1;
  feelQueue();
}

function feelOrigin(menu) {
  const anchor = FEEL.anchor;
  if (!anchor || !anchor.isConnected || performance.now() - FEEL.anchorAt > 800) return;
  requestAnimationFrame(() => {
    const box = menu.getBoundingClientRect();
    if (!box.width) return;
    const at = anchor.getBoundingClientRect();
    const scale = box.width / menu.offsetWidth;
    const x = Math.max(12, Math.min(box.width - 12, at.left + at.width / 2 - box.left)) / scale;
    const y = at.top + at.height / 2 < box.top + box.height / 2 ? 0 : box.height / scale;
    menu.style.transformOrigin = `${x.toFixed(1)}px ${y.toFixed(1)}px`;
  });
}

function feelWatch(records) {
  records.forEach((record) =>
    record.addedNodes.forEach((node) => {
      if (node.nodeType !== 1) return;
      if (node.matches('.menu, .chip-pop') && !node.style.transformOrigin) feelOrigin(node);
      if (node.matches('.menu, .fmenu, .fpop, .cmd-back')) {
        requestAnimationFrame(() => {
          feelFades(node);
          Promise.allSettled(node.getAnimations({ subtree: true }).map((anim) => anim.finished)).then(() => node.isConnected && feelFades(node));
        });
      }
    }),
  );
  if (FEEL.item || FEEL.panel) feelReclip();
}

function feelFades(root) {
  [root, ...root.querySelectorAll(FEEL_LISTS)].filter((node) => node.matches(FEEL_LISTS)).forEach(feelFade);
}

function feelFade(list) {
  const room = list.scrollHeight - list.clientHeight;
  if (room <= 1 || list.closest('.menu.whole')) {
    list.classList.remove('feel-edge');
    return;
  }
  list.classList.add('feel-edge');
  list.style.setProperty('--edge-t', Math.min(1, list.scrollTop / 20).toFixed(2));
  list.style.setProperty('--edge-b', Math.min(1, (room - list.scrollTop) / 20).toFixed(2));
}

function feelGlide(list, top) {
  const goal = Math.max(0, Math.min(list.scrollHeight - list.clientHeight, top));
  if (feelCalm()) {
    list.scrollTop = goal;
    return;
  }
  const glide = list.feelGlide || (list.feelGlide = { v: 0, to: goal, raf: 0, last: 0, at: goal });
  glide.to = goal;
  if (glide.raf) return;
  glide.last = performance.now();
  glide.at = list.scrollTop;
  const step = (now) => {
    const dt = Math.max(0, Math.min(32, now - glide.last));
    glide.last = now;
    const gap = glide.to - glide.at;
    if (!list.isConnected || (Math.abs(gap) < 0.4 && Math.abs(glide.v) < 0.02)) {
      if (list.isConnected) list.scrollTop = glide.to;
      glide.raf = 0;
      glide.v = 0;
      return;
    }
    const omega = 0.02;
    const n = frameSteps(dt);
    for (let i = 0; i < n; i += 1) {
      glide.v += (omega * omega * (glide.to - glide.at) - 2 * omega * glide.v) * (dt / n);
      glide.at += glide.v * (dt / n);
    }
    list.scrollTop = glide.at;
    glide.raf = requestAnimationFrame(step);
  };
  glide.raf = requestAnimationFrame(step);
}

function feelStop(list) {
  if (list && list.feelGlide && list.feelGlide.raf) {
    cancelAnimationFrame(list.feelGlide.raf);
    list.feelGlide.raf = 0;
    list.feelGlide.v = 0;
  }
}

function feelReveal(row, pad = 4) {
  const list = row && row.parentElement && row.parentElement.closest(FEEL_LISTS);
  if (!list || list.scrollHeight <= list.clientHeight + 1) return;
  const box = list.getBoundingClientRect();
  const scale = list.offsetWidth ? box.width / list.offsetWidth : 1;
  const at = row.getBoundingClientRect();
  const goal = list.feelGlide && list.feelGlide.raf ? list.feelGlide.to : list.scrollTop;
  const shift = list.scrollTop - goal;
  const top = (at.top - box.top) / scale + shift - list.clientTop;
  const bottom = (at.bottom - box.top) / scale + shift - list.clientTop;
  if (top < pad) feelGlide(list, goal + top - pad);
  else if (bottom > list.clientHeight - pad) feelGlide(list, goal + bottom - list.clientHeight + pad);
}

function feelEdgeWatch(target) {
  const list = target && target.closest ? target.closest(FEEL_LISTS) : null;
  const scroller = list && list.scrollHeight > list.clientHeight + 1 ? list : null;
  if (scroller !== FEEL_EDGE.list) {
    FEEL_EDGE.list = scroller;
    FEEL_EDGE.speed = 0;
    FEEL_EDGE.zoneAt = 0;
    FEEL_EDGE.dwellRow = null;
  }
  if (scroller && !FEEL_EDGE.raf) {
    FEEL_EDGE.last = performance.now();
    FEEL_EDGE.raf = requestAnimationFrame(feelEdgeTick);
  }
}

function feelEdgeTick(now) {
  const edge = FEEL_EDGE;
  const list = edge.list;
  const dt = Math.max(0, Math.min(32, now - edge.last));
  edge.last = now;
  if (!list || !list.isConnected || feelCalm() || list.closest('.leaving')) {
    edge.raf = 0;
    edge.list = null;
    return;
  }
  const box = list.getBoundingClientRect();
  const inside = FEEL.x >= box.left && FEEL.x <= box.right && FEEL.y >= box.top && FEEL.y <= box.bottom;
  if (!inside) {
    edge.raf = 0;
    edge.list = null;
    edge.speed = 0;
    return;
  }
  const zone = Math.min(28, box.height * 0.16);
  const down = FEEL.y - (box.bottom - zone);
  const up = box.top + zone - FEEL.y;
  const depth = down > 0 ? down / zone : up > 0 ? -up / zone : 0;
  const fresh = now - edge.movedAt < 110;
  const toward = fresh && ((depth > 0 && edge.vy > 0.04) || (depth < 0 && edge.vy < -0.04));
  const away = fresh && ((depth > 0 && edge.vy < -0.02) || (depth < 0 && edge.vy > 0.02));
  if (!depth || away) edge.zoneAt = 0;
  else if (!edge.zoneAt) edge.zoneAt = now;
  const room = list.scrollHeight - list.clientHeight;
  const open = depth > 0 ? list.scrollTop < room - 0.5 : list.scrollTop > 0.5;
  const drive = depth && open && !away && edge.zoneAt && now - edge.zoneAt > 120 && (toward || edge.speed > 0.02);
  if (drive && (toward || now - edge.movedAt < 260)) {
    const want = 0.06 + 0.42 * Math.pow(Math.min(1, Math.abs(depth)), 1.6);
    edge.speed += (want - edge.speed) * frameBlend(0.18, dt);
    feelStop(list);
    scrollNudge(list, Math.sign(depth) * edge.speed * dt);
  } else {
    edge.speed = away || !depth ? 0 : edge.speed * frameFade(0.6, dt);
    if (edge.speed > 0.02) scrollNudge(list, Math.sign(depth) * edge.speed * dt);
  }
  if (now - edge.movedAt > 170 && edge.speed < 0.02) {
    const over = document.elementFromPoint(FEEL.x, FEEL.y);
    const row = over && list.contains(over) ? [...list.children].find((child) => child.contains(over)) : null;
    if (row && row !== edge.dwellRow) {
      edge.dwellRow = row;
      stillFollow(over, FEEL.x, FEEL.y);
      feelReveal(row, 2);
    }
  } else if (now - edge.movedAt < 60) edge.dwellRow = null;
  edge.raf = requestAnimationFrame(feelEdgeTick);
}

const FEEL_EASE = 'cubic-bezier(0.22, 1, 0.36, 1)';

function feelCard() {
  const card = FEEL.anchor && FEEL.anchor.closest && FEEL.anchor.closest('#recent button.sheet, #start .tile, #start .home-doc, #start .home-hero, #classicHome :is(.ch-card, .ch-tile)');
  if (!card || !card.isConnected || performance.now() - FEEL.anchorAt > 5000) return null;
  const paper = card.querySelector('.home-stack > .home-sheet, .home-sheet.front, .ch-thumb, .ch-paper');
  const rect = (paper || card).getBoundingClientRect();
  const mark = paper && paper.querySelector('.home-mark');
  const spot = mark && mark.getBoundingClientRect();
  return { left: rect.left, top: rect.top, width: rect.width, height: rect.height, line: spot && spot.height ? spot.top + spot.height / 2 : null, paper };
}

function feelTarget(path) {
  const card = [...document.querySelectorAll('#start [data-path]')].find((item) => item.dataset.path === path && item.getClientRects().length);
  if (!card) return null;
  return card.matches('.home-sheet') ? card : card.querySelector('.home-sheet.front, .ch-thumb > img') || card.querySelector('.ch-thumb') || card;
}

function feelSheet(scroll) {
  const view = scroll.getBoundingClientRect();
  return [...scroll.querySelectorAll('.flow-page-sheet, .flow-sheet')].find((item) => {
    const rect = item.getBoundingClientRect();
    return rect.width && rect.bottom > view.top + 40 && rect.top < view.bottom - 40;
  });
}

function feelHold(anim) {
  anim.pause();
  let done = false;
  const go = () => {
    if (done) return;
    done = true;
    window.removeEventListener('flow-placed', go);
    requestAnimationFrame(() => anim.play());
  };
  window.addEventListener('flow-placed', go);
  setTimeout(go, 450);
}

function feelGrow(from) {
  const scroll = document.getElementById('scroll');
  const box = scroll.getBoundingClientRect();
  const sheet = feelSheet(scroll);
  const rect = sheet && sheet.getBoundingClientRect();
  const page = rect && rect.width ? rect : { left: box.left + box.width * 0.2, top: box.top + 72, width: box.width * 0.6 };
  const scale = from.width / page.width;
  let caret = null;
  try {
    const spot = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from);
    caret = (spot.top + spot.bottom) / 2;
  } catch (error) {
    caret = null;
  }
  const lined = from.line !== null && from.line !== undefined && caret !== null && caret > box.top && caret < box.bottom;
  const anchorY = lined ? caret : Math.max(page.top, box.top);
  const landY = lined ? from.line : from.top;
  const origin = `${page.left - box.left}px ${anchorY - box.top}px`;
  const ox = page.left - box.left;
  const oy = anchorY - box.top;
  const tx = from.left - page.left;
  const ty = landY - anchorY;
  const localX = (x) => ox + (x - box.left - tx - ox) / scale;
  const localY = (y) => oy + (y - box.top - ty - oy) / scale;
  const bottom = from.height ? from.top + from.height : from.top + from.width * (page.height ? page.height / page.width : 1.414);
  const shut = `inset(${Math.max(0, localY(from.top))}px ${Math.max(0, box.width - localX(from.left + from.width))}px ${Math.max(0, box.height - localY(bottom))}px ${Math.max(0, localX(from.left))}px)`;
  return scroll.animate(
    [
      { transformOrigin: origin, transform: `translate(${tx}px, ${ty}px) scale(${scale})`, clipPath: shut },
      { transformOrigin: origin, transform: 'none', clipPath: 'inset(0px)' },
    ],
    { duration: tierPace(600, 520), delay: 70, easing: FEEL_EASE, fill: 'backwards' },
  );
}

function feelSettled(done) {
  const began = performance.now();
  let last = null;
  let calmFrom = 0;
  let placed = false;
  const mark = () => {
    placed = true;
  };
  window.addEventListener('flow-placed', mark);
  const tick = (now = performance.now()) => {
    let y = null;
    try {
      y = Math.round(FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from).top);
    } catch (error) {
      y = null;
    }
    if (y === null || y !== last) calmFrom = now;
    last = y;
    const long = !drawnAsked() && !S.pages.length && !(S.pagesGuess > 0 && S.pagesGuess < 5);
    const ready = placed && y !== null && now - calmFrom >= 4 * FRAME_MS - 1 && FLOW.sheet && (long || FLOW.sheet.classList.contains('paged')) && !FLOW.holding;
    if (ready || performance.now() - began > 1100) {
      window.removeEventListener('flow-placed', mark);
      done();
      return;
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

function feelBarItems() {
  return [...document.querySelectorAll('#outlineBtn, #searchBtn, #title, #fileTag, #modeSwitch, #bar .right > :not(#winctl)')]
    .filter((el) => el.getClientRects().length)
    .sort((a, b) => a.getBoundingClientRect().left - b.getBoundingClientRect().left);
}

function feelBarMarks() {
  return new Map(['#searchBtn', '#homeBtn .logo'].map((selector) => document.querySelector(selector)).filter((el) => el && el.getClientRects().length).map((el) => [el, el.getBoundingClientRect().left]));
}

function feelBarFlip(before) {
  if (!before || feelCalm()) return;
  before.forEach((left, el) => {
    if (!el.isConnected || !el.getClientRects().length) return;
    const dx = left - el.getBoundingClientRect().left;
    if (Math.abs(dx) < 1) return;
    const target = el.matches('.logo') ? el.closest('#homeBtn') : el;
    target.animate([{ transform: `translateX(${dx.toFixed(1)}px)` }, { transform: 'none' }], { duration: tierPace(480, 420), easing: FEEL_EASE, composite: 'add' });
  });
}

function feelBarIn() {
  const root = document.documentElement;
  clearTimeout(FEEL.barHold);
  const before = feelBarMarks();
  root.classList.remove('bar-hold', 'bar-out', 'bar-in');
  feelBarItems().forEach((el, index) => el.style.setProperty('--b', index));
  void root.offsetWidth;
  root.classList.add('bar-in');
  feelBarFlip(before);
  clearTimeout(FEEL.barTimer);
  const timer = setTimeout(() => motionSettle(() => document.getAnimations().filter((run) => /^bar-/.test(run.animationName)), () => FEEL.barTimer === timer && root.classList.remove('bar-in')), 1200);
  FEEL.barTimer = timer;
}

function feelBarHold() {
  const root = document.documentElement;
  root.classList.add('bar-hold');
  clearTimeout(FEEL.barHold);
  FEEL.barHold = setTimeout(() => root.classList.contains('bar-hold') && feelBarIn(), 2600);
}

function feelOpen(from) {
  const scroll = document.getElementById('scroll');
  if (!scroll) return;
  const bar = document.getElementById('fbar');
  const drop = () => bar && bar.dataset.floating && bar.animate([{ opacity: 0, transform: tierPace('translateY(-10px) scale(0.97)', 'translateY(-6px) scale(0.985)') }, { opacity: 1, transform: 'none' }], { duration: tierPace(380, 340), delay: 160, easing: FEEL_EASE, fill: 'backwards' });
  if (!(from && from.width)) {
    feelBarIn();
    feelHold(scroll.animate([{ opacity: 0, transform: tierPace('translateY(16px) scale(0.99)', 'translateY(10px) scale(0.993)') }, { opacity: 1, transform: 'none' }], { duration: tierPace(420, 360), easing: FEEL_EASE }));
    drop();
    return;
  }
  const start = document.getElementById('start');
  reveal(start);
  start.classList.remove('entering');
  start.classList.add('feel-keep');
  const hide = scroll.animate([{ opacity: 0 }, { opacity: 0 }], { duration: 2000, fill: 'both' });
  const veil = bar && bar.animate([{ opacity: 0 }, { opacity: 0 }], { duration: 2000, fill: 'both' });
  const essay = S.path;
  feelSettled(() => {
    hide.cancel();
    if (veil) veil.cancel();
    if (S.path !== essay || document.documentElement.classList.contains('home')) {
      start.classList.remove('feel-keep');
      document.documentElement.classList.remove('bar-hold');
      return;
    }
    let barred = false;
    const barIn = () => {
      if (barred || document.documentElement.classList.contains('home')) return;
      barred = true;
      feelBarIn();
    };
    scroll.classList.add('feel-flying');
    const fades = [...start.children].map((child) => child.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 70, easing: 'ease-in', fill: 'forwards' }));
    if (fades.length) fades[fades.length - 1].finished.then(barIn, barIn);
    else barIn();
    const now = from.paper && from.paper.isConnected ? from.paper.getBoundingClientRect() : null;
    const grow = feelGrow(now && now.width ? { ...from, left: now.left, top: now.top, width: now.width, height: now.height } : from);
    if (from.paper) {
      from.paper.animate([{ opacity: 0 }, { opacity: 0 }], { duration: tierPace(600, 520), fill: 'forwards' });
    }
    drop();
    const finish = () => {
      barIn();
      scroll.classList.remove('feel-flying');
      start.classList.remove('feel-keep');
      if (!document.documentElement.classList.contains('home')) start.hidden = true;
      fades.forEach((fade) => fade.cancel());
    };
    grow.onfinish = finish;
    grow.oncancel = finish;
  });
}

function feelPage() {
  const scroll = document.getElementById('scroll');
  if (!scroll || document.documentElement.classList.contains('think-mode')) return null;
  const view = scroll.getBoundingClientRect();
  const marks = typeof FLOW !== 'undefined' && FLOW.marks ? [...FLOW.marks.children] : [];
  let best = null;
  let seen = 0;
  marks.forEach((item) => {
    const rect = item.getBoundingClientRect();
    const shown = Math.min(rect.bottom, view.bottom) - Math.max(rect.top, view.top);
    if (shown > seen) {
      seen = shown;
      best = item;
    }
  });
  const shot = best && S.pages[Number(best.dataset.page)];
  if (best && shot && shot.url && seen > 80) {
    const rect = best.getBoundingClientRect();
    return { left: rect.left, top: rect.top, width: rect.width, height: rect.height, url: shot.url, clip: Math.max(0, view.top - rect.top), index: Number(best.dataset.page) };
  }
  const sheet = feelSheet(scroll);
  if (!sheet) return null;
  const rect = sheet.getBoundingClientRect();
  if (sheet.classList.contains('flow-page-sheet')) return { left: rect.left, top: rect.top, width: rect.width, height: rect.height, clip: Math.max(0, view.top - rect.top), under: Math.max(0, rect.bottom - view.bottom) };
  const top = Math.max(rect.top, view.top);
  return { left: rect.left, top, width: rect.width, height: Math.min(rect.bottom, view.bottom) - top };
}

function feelPaper(rect) {
  const page = h('div', { class: `feel-page${rect.url ? ' shot' : ''}`, 'aria-hidden': 'true' });
  Object.assign(page.style, { left: `${rect.left}px`, top: `${rect.top}px`, width: `${rect.width}px`, height: `${rect.height}px` });
  if (rect.url) {
    page.style.backgroundImage = `url("${rect.url}")`;
    page.style.clipPath = `inset(${rect.clip}px 0 0 0)`;
    page.dataset.clip = rect.clip;
    page.dataset.index = rect.index;
  } else if (rect.clip !== undefined) {
    page.style.clipPath = `inset(${rect.clip}px 0 ${rect.under || 0}px 0)`;
    page.style.animation = 'none';
  }
  document.body.append(page);
  return page;
}

function feelLand(page, sheet) {
  const start = document.getElementById('start');
  start.classList.add('home-landing');
  sheet.classList.add('feel-landing');
  const desk = sheet.parentElement;
  const box = desk.getBoundingClientRect();
  const zoom = box.width / Math.max(1, desk.offsetWidth);
  const to = { left: box.left + sheet.offsetLeft * zoom, top: box.top + sheet.offsetTop * zoom, width: sheet.offsetWidth * zoom, height: sheet.offsetHeight * zoom };
  const from = { left: parseFloat(page.style.left), top: parseFloat(page.style.top), width: parseFloat(page.style.width), height: parseFloat(page.style.height) };
  const scale = to.width / from.width;
  const clip = Number(page.dataset.clip) || 0;
  const top = Math.max(0, (box.top - to.top) / scale);
  const bottom = Math.max(0, (to.top + from.height * scale - box.bottom) / scale);
  const left = Math.max(0, (box.left - to.left) / scale);
  const turn = getComputedStyle(sheet).rotate;
  const move = `translate(${to.left - from.left}px, ${to.top - from.top}px) scale(${scale}) rotate(${turn && turn !== 'none' ? turn : '0deg'})`;
  const edge = `inset(${top}px 0 ${bottom}px ${left}px)`;
  const flight = page.animate(
    [
      { transformOrigin: '0 0', transform: 'none', clipPath: `inset(${clip}px 0 0 0)`, boxShadow: '0 20px 60px -20px rgb(10 14 50 / 0.5)' },
      { transformOrigin: '0 0', transform: move, clipPath: edge, boxShadow: '0 26px 50px -18px rgb(10 14 50 / 0.55)' },
    ],
    { duration: 520, easing: 'cubic-bezier(0.3, 0.75, 0.25, 1.06)', fill: 'forwards' },
  );
  const settle = () => {
    start.classList.remove('home-landing');
    sheet.classList.remove('feel-landing');
  };
  flight.oncancel = () => {
    settle();
    page.remove();
  };
  flight.onfinish = () => {
    settle();
    if (!page.isConnected) return;
    if (Number(page.dataset.index) === 0) {
      page.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 160, fill: 'forwards' }).onfinish = () => page.remove();
      return;
    }
    const hinge = (turn) => `${move} translate(0px, ${from.height / 2}px) perspective(${Math.round(from.width * 3.6)}px) rotateY(${turn}deg) translate(0px, ${-from.height / 2}px)`;
    const leaf = page.animate(
      [
        { transformOrigin: '0 0', transform: hinge(0), clipPath: edge, filter: 'brightness(1)', boxShadow: '0 26px 50px -18px rgb(10 14 50 / 0.55)' },
        { transformOrigin: '0 0', transform: hinge(-90), clipPath: edge, filter: 'brightness(0.82)', boxShadow: '0 40px 70px -24px rgb(10 14 50 / 0.3)' },
      ],
      { duration: tierPace(340, 280), easing: 'cubic-bezier(0.5, 0, 0.75, 0.35)', fill: 'forwards' },
    );
    leaf.onfinish = () => page.remove();
    leaf.oncancel = () => page.remove();
  };
}

function feelClose(page, path) {
  const card = feelTarget(path);
  if (card && card.matches('.home-sheet.front, .ch-thumb > img') && page.classList.contains('shot')) {
    feelLand(page, card);
    return;
  }
  const from = page.getBoundingClientRect();
  const to = card ? (card.closest('.ch-thumb') || card).getBoundingClientRect() : null;
  if (!to || !to.width) {
    page.animate([{ opacity: 1 }, { opacity: 0, transform: 'scale(0.94)' }], { duration: 260, easing: FEEL_EASE }).onfinish = () => page.remove();
    return;
  }
  const scale = to.width / from.width;
  const height = (to.height / scale / from.height).toFixed(3);
  const art = card.matches('img') ? card : card.querySelector(':scope > img');
  const look = art && art.currentSrc ? h('img', { class: 'feel-page-art', src: art.currentSrc, alt: '', draggable: 'false' }) : card.matches('.home-sheet.text') ? card.cloneNode(true) : null;
  if (look) {
    look.classList.add('feel-page-art');
    look.style.cssText += ';position:absolute;inset:0;width:100%;height:100%;margin:0;object-fit:fill;border-radius:inherit;';
    page.append(look);
    look.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 200, delay: 40, easing: 'ease-out', fill: 'backwards' });
  }
  const done = () => {
    page.remove();
    hold.cancel();
  };
  const hold = card.animate([{ opacity: 0 }, { opacity: 0 }], { duration: 10000 });
  const flight = page.animate(
    [
      { transformOrigin: '0 0', transform: 'none', clipPath: page.style.clipPath || 'inset(0px)', boxShadow: '0 20px 60px -20px rgb(10 14 50 / 0.5)' },
      { transformOrigin: '0 0', transform: `translate(${to.left - from.left}px, ${to.top - from.top}px) scale(${scale}, ${scale * height})`, clipPath: 'inset(0px)', boxShadow: '0 6px 14px -8px rgb(10 14 50 / 0.4)' },
    ],
    { duration: 460, easing: FEEL_EASE, fill: 'forwards' },
  );
  flight.onfinish = done;
  flight.oncancel = done;
}

function feelUnId(copy) {
  copy.querySelectorAll('[id]').forEach((el) => el.removeAttribute('id'));
  copy.querySelectorAll('[for], [aria-labelledby], [aria-describedby], [aria-controls]').forEach((el) => ['for', 'aria-labelledby', 'aria-describedby', 'aria-controls'].forEach((name) => el.removeAttribute(name)));
  return copy;
}

function feelViewGhost(el) {
  if (!el || !el.getClientRects().length) return null;
  const copy = feelUnId(el.cloneNode(true));
  copy.classList.add('mode-ghost', 'view-ghost');
  copy.setAttribute('aria-hidden', 'true');
  copy.inert = true;
  return copy;
}

function feelViewDrop() {
  clearTimeout(FEEL.viewTimer);
  document.documentElement.classList.remove('view-in');
}

function feelViewIn(ghosts) {
  const root = document.documentElement;
  if (root.classList.contains('mode-in')) return;
  ghosts.forEach((copy) => {
    document.body.append(copy);
    const done = () => copy.remove();
    copy.addEventListener('animationend', (event) => event.target === copy && done());
    setTimeout(done, 480);
  });
  root.classList.remove('view-in');
  void root.offsetWidth;
  root.classList.add('view-in');
  clearTimeout(FEEL.viewTimer);
  FEEL.viewTimer = setTimeout(() => root.classList.remove('view-in'), 520);
}

function feelOneLine(text) {
  if (!text || !text.firstChild) return false;
  const range = document.createRange();
  range.selectNodeContents(text);
  const rects = [...range.getClientRects()].filter((rect) => rect.width > 0);
  return rects.length > 0 && rects.every((rect) => Math.abs(rect.top - rects[0].top) < rects[0].height / 2);
}

function feelToastWidth(node, width) {
  const to = node.offsetWidth;
  const text = node.querySelector('.toast-text');
  if (Math.abs(to - width) < 1 || feelCalm() || !feelOneLine(text) || width < to - text.offsetWidth) return;
  if (node.widthTween) node.widthTween.cancel();
  Object.assign(text.style, { minWidth: '0px', overflow: 'hidden', whiteSpace: 'nowrap' });
  const tween = node.animate([{ width: `${width}px`, overflow: 'hidden' }, { width: `${to}px`, overflow: 'hidden' }], { duration: 280, easing: FEEL_EASE });
  const done = () => ['minWidth', 'overflow', 'whiteSpace'].forEach((name) => (text.style[name] = ''));
  tween.finished.then(done, done);
  node.widthTween = tween;
}

function feelPlaces() {
  if (typeof toast === 'function') {
    const baseToast = toast;
    toast = function () {
      const node = document.getElementById('toast');
      const showing = node && !node.hidden && !node.classList.contains('leaving') && node.getClientRects().length > 0;
      if (node && node.widthTween) node.widthTween.cancel();
      const width = showing ? node.offsetWidth : 0;
      const result = baseToast.apply(this, arguments);
      if (showing) feelToastWidth(node, width);
      return result;
    };
  }
  if (typeof flowShow === 'function') {
    const baseShow = flowShow;
    flowShow = function (on) {
      const root = document.documentElement;
      const live = typeof FLOW !== 'undefined' && FLOW.root && FLOW.on !== on && S.name && !root.classList.contains('home') && !root.classList.contains('think-mode') && !root.classList.contains('mode-in') && !feelCalm();
      const bar = document.getElementById('fbar');
      const ghosts = live && !on && bar && bar.dataset.floating ? [feelViewGhost(bar)].filter(Boolean) : [];
      const scroll = FLOW.on !== on ? document.getElementById('scroll') : null;
      if (scroll) scroll.style.transition = 'none';
      const result = baseShow.apply(this, arguments);
      if (scroll) {
        void getComputedStyle(scroll).paddingTop;
        scroll.style.transition = '';
      }
      if (live) feelViewIn(ghosts);
      return result;
    };
  }
  const baseLoad = load;
  load = function (state) {
    const home = document.documentElement.classList.contains('home');
    const from = home ? feelCard() : null;
    const opening = home && state && state.open;
    if (opening && !feelCalm() && from && from.width) feelBarHold();
    const result = baseLoad.apply(this, arguments);
    if (opening && !feelCalm()) feelOpen(from);
    else if (opening) feelBarIn();
    return result;
  };
  const baseHome = goHome;
  goHome = async function () {
    const path = S.path;
    const root = document.documentElement;
    const leaving = Boolean(S.name) && !root.classList.contains('home');
    const before = leaving ? feelBarMarks() : null;
    if (leaving) {
      root.classList.remove('bar-in', 'bar-hold');
      root.classList.add('bar-out');
    }
    const rect = S.name && !feelCalm() ? feelPage() : null;
    const page = rect && feelPaper(rect);
    try {
      return await baseHome.apply(this, arguments);
    } finally {
      root.classList.remove('bar-out');
      if (leaving && root.classList.contains('home')) feelBarFlip(before);
      if (page && root.classList.contains('home')) feelClose(page, path);
      else if (page) page.remove();
    }
  };
}

function feelScrolled(event) {
  const list = event.target;
  if (list && list.nodeType === 1 && list.matches(FEEL_LISTS)) feelFade(list);
  const lit = Object.values(FEEL.lights).flat().map((light) => light.target);
  if ([FEEL.item, FEEL.panel, ...lit].some((target) => target && list && list.contains(target))) feelReclip();
}

function feelChanged(records) {
  if (!FEEL.item && !FEEL.panel) return;
  const seen = records.filter(({ target }) => target !== FEEL.tilted && !target.classList.contains('feel-light') && !target.classList.contains('menu-hl'));
  if (seen.some(({ target }) => [FEEL.item, FEEL.panel].some((lit) => lit && target.contains(lit)))) feelReclip();
  else if (seen.length && !FEEL.later) {
    FEEL.later = setTimeout(() => {
      FEEL.later = 0;
      feelReclip();
    }, 120);
  }
}

function feelWheeled(event) {
  if ([FEEL.item, FEEL.panel].some((target) => target && target.contains(event.target))) feelReclip();
}

const HAS_IDS = new Set(['outline', 'panel', 'checkSheet', 'aiHub']);
const HAS_PARTS = '.flow-sheet, .fv-selbar, .fb, .sheet, .set-wrap, .panel-body, #outline, #panel, #checkSheet, #aiHub';
const HAS_NO_ROOM = new Set(['with-fv-picked', 'with-fb-sheet']);
const HAS_LIVE = { notes: document.getElementsByClassName('has-notes'), picked: document.getElementsByClassName('fv-selbar'), sheets: document.getElementsByClassName('sheet') };

function hasShown(id, live = false) {
  const node = document.getElementById(id);
  return !!node && !node.hidden && !(live && node.classList.contains('leaving'));
}

function hasMirror(node = null) {
  const root = document.documentElement;
  const panel = document.getElementById('panel');
  const two = hasShown('panel') && !!panel.querySelector(':scope > .panel-body > .set-wrap.set-two');
  const states = {
    'with-outline': hasShown('outline'),
    'with-outline-on': hasShown('outline', true),
    'with-panel': hasShown('panel'),
    'with-panel-on': hasShown('panel', true),
    'with-check': hasShown('checkSheet'),
    'with-check-on': hasShown('checkSheet', true),
    'with-set-two': two,
    'with-set-two-on': two && !panel.classList.contains('leaving'),
    'with-notes': [...HAS_LIVE.notes].some((node) => node.classList.contains('flow-sheet')),
    'with-ai-on': hasShown('aiHub', true),
    'with-fv-picked': [...HAS_LIVE.picked].some((node) => node.classList.contains('shown')),
    'with-fb-sheet': [...HAS_LIVE.sheets].some((node) => node.parentElement && node.parentElement.classList.contains('fb')),
  };
  const turned = Object.keys(states).filter((name) => root.classList.contains(name) !== states[name]);
  turned.forEach((name) => root.classList.toggle(name, states[name]));
  if ((!node || turned.some((name) => !HAS_NO_ROOM.has(name)) || HAS_IDS.has(node.id)) && typeof flowRoom === 'function') flowRoom(true);
  hasLit(panel);
}

function hasLit(panel) {
  const open = hasShown('panel', true);
  const design = open && panel.classList.contains('design-doc') && !!panel.querySelector(':scope > .panel-body > .set-wrap');
  const lit = { designBtn: design, sourcesBtn: open && !!panel.querySelector(':scope > .srcs-view') };
  for (const id in lit) {
    const button = document.getElementById(id);
    if (button) button.classList.toggle('on', lit[id]);
  }
}

const HAS_KEYS = /\b(has-notes|flow-sheet|fv-selbar|shown|set-wrap|set-two)\b/g;
const HAS_ADDED = '.has-notes, .fv-selbar, .sheet, .set-wrap, .panel-body, #outline, #panel, #checkSheet, #aiHub';
const HAS_FRAME = { id: 0 };

function hasTouches(node) {
  if (node.nodeType !== 1) return false;
  if (HAS_IDS.has(node.id) || node.matches(HAS_ADDED)) return true;
  return node.firstElementChild ? !!node.querySelector(HAS_ADDED) : false;
}

function hasMatters(record) {
  const target = record.target;
  if (record.type === 'attributes') {
    if (HAS_IDS.has(target.id)) return true;
    if (record.attributeName !== 'class') return false;
    const picked = target.classList.contains('fv-selbar');
    const keys = (text) => (String(text || '').match(HAS_KEYS) || []).filter((word) => word !== 'shown' || picked).join(' ');
    return keys(target.className) !== keys(record.oldValue);
  }
  for (const node of record.addedNodes) if (hasTouches(node)) return true;
  for (const node of record.removedNodes) if (hasTouches(node)) return true;
  return false;
}

function hasWatch(records) {
  if (HAS_FRAME.id) return;
  for (const record of records) {
    if (hasMatters(record)) {
      HAS_FRAME.id = requestAnimationFrame(() => {
        HAS_FRAME.id = 0;
        hasMirror();
      });
      return;
    }
  }
}

function hasInit() {
  new MutationObserver(hasWatch).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'hidden'], attributeOldValue: true });
  hasMirror();
}

function feelInit() {
  hasInit();
  stillInit();
  feelPlaces();
  document.addEventListener('motionlevel', () => {
    FEEL.moved = true;
    feelQueue();
  });
  window.addEventListener('pointermove', feelMove, { passive: true });
  window.addEventListener('pointerdown', feelDown, { passive: true, capture: true });
  window.addEventListener('pointerup', feelUp, { passive: true, capture: true });
  document.addEventListener('pointerout', feelLeave, { passive: true });
  window.addEventListener('scroll', feelScrolled, { passive: true, capture: true });
  window.addEventListener('wheel', (event) => feelStop(event.target.closest && event.target.closest(FEEL_LISTS)), { passive: true, capture: true });
  window.addEventListener('keydown', feelKey, { passive: true, capture: true });
  window.addEventListener('wheel', feelWheeled, { passive: true });
  window.addEventListener('resize', feelReclip, { passive: true });
  new MutationObserver(feelWatch).observe(document.body, { childList: true });
  new MutationObserver(() => {
    const root = document.documentElement;
    if (root.classList.contains('mode-in') && root.classList.contains('view-in')) feelViewDrop();
  }).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  new MutationObserver(feelChanged).observe(document.body, { subtree: true, attributes: true, attributeFilter: ['class', 'hidden', 'inert'] });
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', feelInit);
else feelInit();
