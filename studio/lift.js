const LIFT = { drag: null, hold: null, held: false };
const LIFT_HOLD = 380;

function liftCalm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function liftDirect(event) {
  return event.pointerType === 'touch' || event.pointerType === 'pen';
}

function liftCapture(event) {
  const el = event.currentTarget;
  if (liftDirect(event) && el && el.setPointerCapture) el.setPointerCapture(event.pointerId);
}

function liftPress(el, down, tap = false) {
  el.addEventListener('pointerdown', (event) => {
    if (liftDirect(event)) liftHold(event, down, tap);
    else down(event);
  });
  el.addEventListener('pointerup', (event) => {
    const hold = LIFT.hold;
    liftHoldOff();
    if (hold && hold.tap && hold.id === event.pointerId) hold.down(hold.event);
  });
  el.addEventListener(
    'touchmove',
    (event) => {
      if (LIFT.held && event.cancelable) event.preventDefault();
    },
    { passive: false },
  );
}

function liftHold(event, down, tap) {
  liftHoldOff();
  const hold = { id: event.pointerId, x: event.clientX, y: event.clientY, event, down, tap };
  hold.timer = setTimeout(() => {
    liftHoldOff();
    LIFT.held = Boolean(down(event));
  }, LIFT_HOLD);
  LIFT.hold = hold;
  window.addEventListener('pointermove', liftHoldMove, true);
  window.addEventListener('pointercancel', liftHoldOff, true);
}

function liftHoldMove(event) {
  const hold = LIFT.hold;
  if (hold && hold.id === event.pointerId && Math.hypot(event.clientX - hold.x, event.clientY - hold.y) > 8) liftHoldOff();
}

function liftHoldOff() {
  if (LIFT.hold) clearTimeout(LIFT.hold.timer);
  LIFT.hold = null;
  window.removeEventListener('pointermove', liftHoldMove, true);
  window.removeEventListener('pointercancel', liftHoldOff, true);
}

function liftDown(event, row, options) {
  if (event.button !== 0 || LIFT.drag || event.target.closest('input, textarea, [contenteditable=true], .no-lift')) return;
  LIFT.drag = { row, options, x: event.clientX, y: event.clientY, live: false, id: event.pointerId, off: grabFollow(liftMove) };
  window.addEventListener('pointermove', liftMove, true);
  window.addEventListener('pointerup', liftUp, true);
  window.addEventListener('pointercancel', liftCancel, true);
  window.addEventListener('keydown', liftKey, true);
  return true;
}

const LIFT_OWN = ['position', 'left', 'top', 'right', 'bottom', 'margin', 'margin-top', 'margin-bottom', 'margin-left', 'margin-right', 'z-index', 'pointer-events', 'transform', 'translate', 'scale', 'rotate', 'transition', 'transition-property', 'transition-duration', 'transition-timing-function', 'transition-delay', 'animation', 'animation-name', 'animation-duration', 'animation-delay', 'animation-fill-mode', 'opacity', 'box-shadow', 'background-color', 'background-image', 'border-radius', 'will-change', 'zoom', 'width', 'height', 'inset-block-start', 'inset-block-end', 'inset-inline-start', 'inset-inline-end', 'margin-block-start', 'margin-block-end', 'margin-inline-start', 'margin-inline-end', 'cursor'];

function liftCopyStyle(from, to) {
  const style = getComputedStyle(from);
  for (const name of style) if (name !== 'pointer-events') to.style.setProperty(name, style.getPropertyValue(name));
  [...from.children].forEach((child, at) => {
    if (to.children[at]) liftCopyStyle(child, to.children[at]);
  });
}

function liftStart(drag) {
  const rows = drag.options.rows().filter((el) => el.getClientRects().length);
  const index = rows.indexOf(drag.row);
  if (index < 0) return false;
  drag.live = true;
  drag.rows = rows.map((el) => ({ el, rect: el.getBoundingClientRect(), shift: 0, anim: null }));
  drag.index = index;
  drag.slot = index;
  drag.into = null;
  const rect = drag.rows[index].rect;
  const next = drag.rows[index + 1];
  const prev = drag.rows[index - 1];
  drag.gap = next ? next.rect.top - rect.top : prev ? rect.top - prev.rect.top : rect.height;
  const carried = drag.options.carry ? Math.max(0, Math.min(drag.rows.length - 1 - index, drag.options.carry(index) || 0)) : 0;
  drag.last = index + carried;
  if (carried) {
    const tail = drag.rows[drag.last];
    const after = drag.rows[drag.last + 1];
    drag.gap = (after ? after.rect.top : tail.rect.bottom + Math.max(0, drag.gap - rect.height)) - rect.top;
    drag.carried = drag.rows.slice(index + 1, drag.last + 1).map((item) => item.el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 160, easing: 'ease-out', fill: 'forwards' }));
  }
  drag.scroller = drag.options.scroller ? drag.options.scroller() : null;
  drag.scroll0 = drag.scroller ? drag.scroller.scrollTop : 0;
  drag.px = drag.x;
  drag.py = drag.y;
  drag.grabY = drag.y - rect.top;
  drag.home = { x: rect.left, y: rect.top };
  drag.at = { x: rect.left, y: rect.top, vx: 0, vy: 0 };
  drag.goal = { x: rect.left, y: rect.top };
  const ghost = drag.row.cloneNode(true);
  liftCopyStyle(drag.row, ghost);
  LIFT_OWN.forEach((name) => ghost.style.removeProperty(name));
  ghost.className = carried ? 'lift-ghost lift-stack' : 'lift-ghost';
  if (carried) ghost.dataset.more = `+${carried}`;
  ghost.removeAttribute('id');
  ghost.setAttribute('aria-hidden', 'true');
  const zoom = rect.width / Math.max(1, drag.row.offsetWidth) || 1;
  drag.zoom = zoom;
  ghost.style.zoom = String(zoom);
  ghost.style.width = `${drag.row.offsetWidth}px`;
  ghost.style.height = `${drag.row.offsetHeight}px`;
  ghost.style.transform = `translate(${rect.left / zoom}px, ${rect.top / zoom}px)`;
  document.body.append(ghost);
  drag.ghost = ghost;
  drag.dim = drag.row.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 140, easing: 'ease-out', fill: 'forwards' });
  drag.row.classList.add('lift-source');
  document.body.classList.add('lift-dragging');
  grabCover(true);
  requestAnimationFrame(() => ghost.classList.add('up'));
  if (drag.options.line) {
    drag.line = document.createElement('div');
    drag.line.className = 'lift-line';
    drag.line.setAttribute('aria-hidden', 'true');
    document.body.append(drag.line);
  }
  liftSpin(drag);
  return true;
}

function liftShift(drag) {
  return drag.scroller ? drag.scroller.scrollTop - drag.scroll0 : 0;
}

function liftLanding(drag, slot) {
  const { rows, index } = drag;
  const last = drag.last === undefined ? index : drag.last;
  if (slot <= index) return rows[slot].rect.top;
  const above = rows[slot - 1];
  const pitch = rows[slot] ? rows[slot].rect.top - above.rect.top : above.rect.height + Math.max(0, drag.gap - (rows[last].rect.bottom - rows[index].rect.top));
  return slot > last ? above.rect.top + pitch - drag.gap : rows[index].rect.top;
}

function liftLine(drag) {
  if (!drag.line) return;
  const { rows, slot, index } = drag;
  const last = drag.last === undefined ? index : drag.last;
  const still = drag.into !== null || (slot >= index && slot <= last + 1) || (drag.options.allow && !drag.options.allow(index, slot));
  drag.line.classList.toggle('on', !still);
  if (still) return;
  const near = rows[Math.min(slot, rows.length - 1)].rect;
  const y = liftLanding(drag, slot) - liftShift(drag) - 2;
  drag.line.style.left = `${near.left + 6}px`;
  drag.line.style.width = `${Math.max(24, near.width - 12)}px`;
  drag.line.style.transform = `translateY(${y.toFixed(1)}px)`;
}

function liftEdge(drag, dt) {
  if (!drag.scroller || drag.settling || LIFT.drag !== drag) return;
  const step = edgeStep(drag.scroller, drag.py, 44, Math.max(1, Math.min(32, dt * 1000)));
  if (!step) return;
  const before = drag.scroller.scrollTop;
  drag.scroller.scrollTop = before + step;
  if (drag.scroller.scrollTop !== before) liftAim(drag, drag.px, drag.py);
}

function liftSpin(drag) {
  let last = performance.now();
  const step = (now) => {
    if (LIFT.drag !== drag && !drag.settling) return;
    const dt = Math.min(1 / 30, Math.max(0.001, (now - last) / 1000));
    last = now;
    liftEdge(drag, dt);
    const [k, z] = drag.settling ? [520, 0.82] : [1100, 0.9];
    const at = drag.at;
    if (liftCalm()) {
      at.x = drag.goal.x;
      at.y = drag.goal.y;
    } else springStep(at, drag.goal, k, z, dt);
    const zoom = parseFloat(drag.ghost.style.zoom) || 1;
    drag.ghost.style.transform = `translate(${(at.x / zoom).toFixed(2)}px, ${(at.y / zoom).toFixed(2)}px)`;
    const still = Math.abs(at.x - drag.goal.x) < 0.3 && Math.abs(at.y - drag.goal.y) < 0.3 && Math.abs(at.vx) + Math.abs(at.vy) < 6;
    if (drag.settling && still) return drag.done();
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function liftAim(drag, x, y) {
  drag.px = x;
  drag.py = y;
  drag.goal.x = drag.home.x + (x - drag.x) * 0.18;
  drag.goal.y = y - drag.grabY;
  const last = drag.last === undefined ? drag.index : drag.last;
  const shifted = y + liftShift(drag);
  let into = null;
  let slot = drag.rows.length;
  for (let index = 0; index < drag.rows.length; index += 1) {
    if (index >= drag.index && index <= last) continue;
    const { rect, el } = drag.rows[index];
    const part = (shifted - rect.top) / rect.height;
    if (part >= 0 && part <= 1 && drag.options.nest && drag.options.nest(el, part)) {
      into = index;
      break;
    }
    if (shifted < rect.top + rect.height / 2) {
      slot = index;
      break;
    }
  }
  if (slot > drag.index && slot <= last + 1) slot = drag.index;
  if (into !== drag.into) {
    if (drag.into !== null) drag.rows[drag.into].el.classList.remove('lift-into');
    drag.into = into;
    if (into !== null) drag.rows[into].el.classList.add('lift-into');
  }
  if (into !== null) slot = drag.index;
  if (slot === drag.slot) return liftLine(drag);
  drag.slot = slot;
  liftRoom(drag);
  liftLine(drag);
}

function liftRoom(drag) {
  const last = drag.last === undefined ? drag.index : drag.last;
  drag.rows.forEach((item, index) => {
    if (index >= drag.index && index <= last) return;
    let shift = 0;
    if (index > last && index < drag.slot) shift = -drag.gap;
    if (index < drag.index && index >= drag.slot) shift = drag.gap;
    if (shift === item.shift) return;
    const from = item.anim ? getComputedStyle(item.el).transform : 'none';
    if (item.anim) item.anim.cancel();
    item.shift = shift;
    item.anim = item.el.animate([{ transform: from === 'none' ? 'translateY(0px)' : from }, { transform: `translateY(${shift / drag.zoom}px)` }], { duration: liftCalm() ? 1 : 240, easing: 'cubic-bezier(0.22, 1, 0.36, 1)', fill: 'forwards' });
  });
}

function liftMove(event) {
  const drag = LIFT.drag;
  if (!drag) return;
  if (!event.buttons) return liftCancel();
  if (!drag.live) {
    if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;
    if (!liftStart(drag)) return liftOff();
  }
  event.preventDefault();
  liftAim(drag, event.clientX, event.clientY);
}

function liftKey(event) {
  if (event.key !== 'Escape' || !LIFT.drag) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  liftCancel();
}

function liftOff() {
  grabCover(false);
  if (LIFT.drag) LIFT.drag.off();
  window.removeEventListener('pointermove', liftMove, true);
  window.removeEventListener('pointerup', liftUp, true);
  window.removeEventListener('pointercancel', liftCancel, true);
  window.removeEventListener('keydown', liftKey, true);
  LIFT.drag = null;
}

function liftSwallowClick() {
  const swallow = (event) => {
    event.preventDefault();
    event.stopImmediatePropagation();
  };
  window.addEventListener('click', swallow, true);
  setTimeout(() => window.removeEventListener('click', swallow, true), 60);
}

function liftSettle(drag, x, y, then) {
  drag.goal = { x, y };
  if (drag.line) drag.line.classList.remove('on');
  drag.ghost.classList.remove('up');
  drag.settling = true;
  drag.done = () => {
    drag.settling = false;
    if (then) then();
    drag.rows.forEach((item) => item.anim && item.anim.cancel());
    if (drag.dim) drag.dim.cancel();
    (drag.carried || []).forEach((anim) => anim.cancel());
    if (drag.line) drag.line.remove();
    if (drag.into !== null) drag.rows[drag.into].el.classList.remove('lift-into');
    drag.row.classList.remove('lift-source');
    document.body.classList.remove('lift-dragging');
    drag.ghost.remove();
  };
}

function liftBack(drag) {
  drag.slot = drag.index;
  if (drag.into !== null) drag.rows[drag.into].el.classList.remove('lift-into');
  drag.into = null;
  liftRoom(drag);
  liftSettle(drag, drag.home.x, drag.home.y - liftShift(drag), null);
}

function liftCancel() {
  const drag = LIFT.drag;
  liftOff();
  if (drag && drag.live) {
    liftSwallowClick();
    liftBack(drag);
  }
}

function liftUp(event) {
  const drag = LIFT.drag;
  if (drag && drag.live) liftAim(drag, event.clientX, event.clientY);
  liftOff();
  if (!drag || !drag.live) return;
  liftSwallowClick();
  const { index, slot, into, rows } = drag;
  if (into !== null) {
    const rect = rows[into].rect;
    liftSettle(drag, rect.left + 18, rect.top - liftShift(drag) + rect.height * 0.35, () => drag.options.onDrop({ from: index, into }));
    drag.ghost.classList.add('into');
    return;
  }
  const last = drag.last === undefined ? index : drag.last;
  if ((slot >= index && slot <= last + 1) || (drag.options.allow && !drag.options.allow(index, slot))) return liftBack(drag);
  const height = rows[index].rect.height;
  const y = last > index ? liftLanding(drag, slot) - liftShift(drag) : (slot > index ? rows[slot - 1].rect.bottom - height : rows[slot].rect.top) - liftShift(drag);
  liftSettle(drag, drag.home.x, y, () => drag.options.onDrop({ from: index, slot }));
}

['pointerup', 'pointercancel'].forEach((name) => window.addEventListener(name, () => (LIFT.held = false), true));
