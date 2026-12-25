const PRESS_HIT = {
  set: '',
  sheets: -1,
  heads: new Set(),
  read: new WeakSet(),
  press: null,
  armed: null,
  slop: 6,
};

function pressHitParts(text) {
  const parts = [];
  let depth = 0;
  let from = 0;
  for (let at = 0; at < text.length; at += 1) {
    const ch = text[at];
    if (ch === '(' || ch === '[') depth += 1;
    else if (ch === ')' || ch === ']') depth -= 1;
    else if (ch === ',' && depth === 0) {
      parts.push(text.slice(from, at));
      from = at + 1;
    }
  }
  parts.push(text.slice(from));
  return parts.map((part) => part.trim());
}

function pressHitHead(part) {
  let depth = 0;
  for (let at = 0; at < part.length; at += 1) {
    const ch = part[at];
    if (ch === '(' || ch === '[') depth += 1;
    else if (ch === ')' || ch === ']') depth -= 1;
    else if (depth === 0 && part.startsWith(':active', at) && !/[\w-]/.test(part[at + 7] || '')) {
      const rest = part.slice(at + 7).match(/^(?:[^\s>+~(]|\([^)]*\))*/)[0];
      return (part.slice(0, at) + rest).trim();
    }
  }
  return '';
}

function pressHitRules(list, heads) {
  for (const rule of list) {
    if (rule instanceof CSSStyleRule) {
      const style = rule.style;
      const moves = ['transform', 'scale', 'translate'].some((name) => style.getPropertyValue(name));
      if (!moves || !rule.selectorText.includes(':active')) continue;
      pressHitParts(rule.selectorText).forEach((part) => {
        const head = pressHitHead(part);
        if (!head || head.includes('::')) return;
        try {
          document.documentElement.matches(head);
          heads.add(head);
        } catch {}
      });
    } else if (rule.cssRules) pressHitRules(rule.cssRules, heads);
  }
}

function pressHitSet() {
  if (PRESS_HIT.sheets === document.styleSheets.length) return PRESS_HIT.set;
  const { heads, read } = PRESS_HIT;
  for (const sheet of document.styleSheets) {
    if (read.has(sheet)) continue;
    read.add(sheet);
    try {
      pressHitRules(sheet.cssRules, heads);
    } catch {}
  }
  PRESS_HIT.sheets = document.styleSheets.length;
  PRESS_HIT.set = [...heads].join(', ');
  return PRESS_HIT.set;
}

function pressHitBox(el) {
  const now = el.getBoundingClientRect();
  const box = { left: now.left, top: now.top, right: now.right, bottom: now.bottom };
  const width = el.offsetWidth;
  const height = el.offsetHeight;
  if (!width || !height) return box;
  try {
    const style = getComputedStyle(el);
    const [ox, oy] = style.transformOrigin.split(' ').map(parseFloat);
    const scale = style.scale === 'none' ? [1] : style.scale.split(' ').map(Number);
    const move = style.translate === 'none' ? [0] : style.translate.split(' ').map(parseFloat);
    const own = new DOMMatrix(style.transform === 'none' ? undefined : style.transform);
    const all = new DOMMatrix()
      .translate(ox + move[0], oy + (move[1] || 0))
      .scale(scale[0], scale.length > 1 ? scale[1] : scale[0])
      .multiply(own)
      .translate(-ox, -oy);
    if (all.b || all.c || all.a <= 0 || all.d <= 0) return box;
    const kx = now.width / (all.a * width);
    const ky = now.height / (all.d * height);
    const left = now.left - kx * all.e;
    const top = now.top - ky * all.f;
    box.left = Math.min(box.left, left);
    box.top = Math.min(box.top, top);
    box.right = Math.max(box.right, left + kx * width);
    box.bottom = Math.max(box.bottom, top + ky * height);
  } catch {}
  return box;
}

function pressHitInside(box, x, y) {
  return x >= box.left && x <= box.right && y >= box.top && y <= box.bottom;
}

function pressHitDown(event) {
  PRESS_HIT.press = null;
  PRESS_HIT.armed = null;
  if (event.button !== 0 || !event.isPrimary || !(event.target instanceof Element)) return;
  const set = pressHitSet();
  const el = set && event.target.closest(set);
  if (!el) return;
  PRESS_HIT.press = { el, id: event.pointerId, x: event.clientX, y: event.clientY, box: pressHitBox(el), far: false };
}

function pressHitMove(event) {
  const press = PRESS_HIT.press;
  if (press && event.pointerId === press.id && Math.hypot(event.clientX - press.x, event.clientY - press.y) > PRESS_HIT.slop) press.far = true;
}

function pressHitDrop() {
  PRESS_HIT.press = null;
  PRESS_HIT.armed = null;
}

function pressHitUp(event) {
  const press = PRESS_HIT.press;
  PRESS_HIT.press = null;
  if (!press || event.pointerId !== press.id || event.button !== 0) return;
  if (press.far || Math.hypot(event.clientX - press.x, event.clientY - press.y) > PRESS_HIT.slop) return;
  if (!pressHitInside(press.box, event.clientX, event.clientY)) return;
  const under = event.pointerType === 'touch' ? document.elementFromPoint(event.clientX, event.clientY) : event.target;
  const parent = press.el.parentElement;
  if (!under || !parent || press.el.contains(under) || !(under.contains(press.el) || parent.contains(under))) return;
  PRESS_HIT.armed = press;
  setTimeout(() => {
    if (PRESS_HIT.armed !== press) return;
    PRESS_HIT.armed = null;
    if (event.pointerType !== 'touch' && press.el.isConnected && !press.el.matches(':disabled')) pressHitFire(press.el, event, 1);
  }, 0);
}

function pressHitFire(el, from, detail) {
  el.dispatchEvent(
    new PointerEvent('click', {
      bubbles: true,
      cancelable: true,
      composed: true,
      view: window,
      detail,
      screenX: from.screenX,
      screenY: from.screenY,
      clientX: from.clientX,
      clientY: from.clientY,
      ctrlKey: from.ctrlKey,
      shiftKey: from.shiftKey,
      altKey: from.altKey,
      metaKey: from.metaKey,
      button: 0,
      buttons: 0,
      pointerId: from.pointerId,
      pointerType: from.pointerType,
      isPrimary: true,
    }),
  );
}

function pressHitClick(event) {
  const armed = PRESS_HIT.armed;
  if (!armed || !event.isTrusted) return;
  PRESS_HIT.armed = null;
  const target = event.target;
  if (!(target instanceof Node) || target === armed.el || !target.contains(armed.el)) return;
  if (!pressHitInside(armed.box, event.clientX, event.clientY) || armed.el.matches(':disabled')) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  pressHitFire(armed.el, event, event.detail);
}

window.addEventListener('pointerdown', pressHitDown, { passive: true, capture: true });
window.addEventListener('load', () => (window.requestIdleCallback || setTimeout)(pressHitSet));
window.addEventListener('pointermove', pressHitMove, { passive: true, capture: true });
window.addEventListener('pointerup', pressHitUp, { passive: true, capture: true });
window.addEventListener('pointercancel', pressHitDrop, { passive: true, capture: true });
window.addEventListener('dragstart', pressHitDrop, { passive: true, capture: true });
window.addEventListener('contextmenu', pressHitDrop, { passive: true, capture: true });
window.addEventListener('click', pressHitClick, true);
