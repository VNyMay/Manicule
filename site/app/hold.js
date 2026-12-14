const HOLD = {
  wait: 460,
  slop: 8,
  tick: 12,
  menu: '.menu:not(.leaving, [hidden])',
  spots: [],
  press: null,
  held: null,
};

function holdOn(selector) {
  HOLD.spots.push(selector);
}

function holdSpot(target) {
  if (!(target instanceof Element)) return false;
  const edit = target.closest('input, textarea, select, [contenteditable]:not([contenteditable=false])');
  if (edit && !edit.classList.contains('ProseMirror')) return false;
  return HOLD.spots.some((selector) => target.closest(selector));
}

function holdDrop() {
  if (HOLD.press) clearTimeout(HOLD.press.timer);
  HOLD.press = null;
}

function holdDown(event) {
  const second = Boolean(HOLD.press);
  holdDrop();
  HOLD.held = null;
  if (second || !event.isPrimary || (event.pointerType !== 'touch' && event.pointerType !== 'pen') || !holdSpot(event.target)) return;
  const box = event.target.getBoundingClientRect();
  const press = { id: event.pointerId, kind: event.pointerType, target: event.target, x: event.clientX, y: event.clientY, screenX: event.screenX, screenY: event.screenY, left: box.left, top: box.top };
  press.timer = setTimeout(() => holdFire(press), HOLD.wait);
  HOLD.press = press;
}

function holdMove(event) {
  const press = HOLD.press;
  if (press && event.pointerId === press.id && Math.hypot(event.clientX - press.x, event.clientY - press.y) > HOLD.slop) holdDrop();
}

function holdScroll() {
  const press = HOLD.press;
  if (!press || !press.target.isConnected) return;
  const box = press.target.getBoundingClientRect();
  if (Math.hypot(box.left - press.left, box.top - press.top) > HOLD.slop) holdDrop();
}

function holdUp(event) {
  const held = HOLD.held;
  if (HOLD.press && event.pointerId === HOLD.press.id) holdDrop();
  if (!held || event.pointerId !== held.id) return;
  setTimeout(() => {
    if (HOLD.held === held) HOLD.held = null;
  }, 700);
}

function holdFire(press) {
  if (HOLD.press !== press) return;
  HOLD.press = null;
  const target = press.target.isConnected ? press.target : document.elementFromPoint(press.x, press.y);
  if (!target) return;
  HOLD.held = press;
  const before = document.querySelector(HOLD.menu);
  target.dispatchEvent(
    new PointerEvent('contextmenu', {
      bubbles: true,
      cancelable: true,
      composed: true,
      view: window,
      screenX: press.screenX,
      screenY: press.screenY,
      clientX: press.x,
      clientY: press.y,
      button: 2,
      buttons: 0,
      pointerId: press.id,
      pointerType: press.kind,
      isPrimary: true,
    }),
  );
  const menu = document.querySelector(HOLD.menu);
  if (menu && menu !== before) holdTick(press);
}

function holdTick(press) {
  const active = navigator.userActivation ? navigator.userActivation.hasBeenActive : true;
  if (press.kind === 'touch' && active && typeof navigator.vibrate === 'function') navigator.vibrate(HOLD.tick);
}

function holdSwallow(event) {
  if (!event.isTrusted) return;
  if (event.type === 'contextmenu' && HOLD.press) {
    holdDrop();
    return;
  }
  if (!HOLD.held) return;
  if (event.type === 'click') HOLD.held = null;
  event.preventDefault();
  event.stopImmediatePropagation();
}

function holdEnd(event) {
  if (HOLD.held && event.cancelable) event.preventDefault();
}

window.addEventListener('pointerdown', holdDown, { passive: true, capture: true });
window.addEventListener('pointermove', holdMove, { passive: true, capture: true });
window.addEventListener('pointerup', holdUp, { passive: true, capture: true });
window.addEventListener('pointercancel', holdUp, { passive: true, capture: true });
window.addEventListener('scroll', holdScroll, { passive: true, capture: true });
window.addEventListener('dragstart', holdDrop, { passive: true, capture: true });
window.addEventListener('blur', holdDrop);
window.addEventListener('touchend', holdEnd, { passive: false, capture: true });
window.addEventListener('contextmenu', holdSwallow, true);
window.addEventListener('click', holdSwallow, true);
