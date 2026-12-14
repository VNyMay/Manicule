const TOUCH = {
  hosts: '.page, .qz-card, .qz-pick-row, .rw-row, .srcf-person, .srcs-card, .check-own-row, .hv-row, #gallery .g-slot, .iv-card, .iv-look.zoomable',
  held: null,
  pinch: 0,
  coarse: matchMedia('(pointer: coarse)'),
};

function touchHold(node) {
  if (TOUCH.held === node) return;
  if (TOUCH.held) TOUCH.held.classList.remove('touched');
  TOUCH.held = node;
  if (node) node.classList.add('touched');
}

function touchBlock(event) {
  if (typeof FLOW === 'undefined' || !FLOW.handle || !FLOW.editor || !FLOW.sheet.contains(event.target)) return;
  if (event.target.closest('.flow-handle, .note-rail')) return;
  FLOW.handle.classList.remove('typing');
  flowHandleTrack(event);
}

function touchPointer(event) {
  const tapping = event.pointerType === 'touch';
  if (event.type === 'pointermove' && tapping) return;
  if (!tapping && typeof UI !== 'undefined') UI.touch = false;
  document.documentElement.classList.toggle('tapping', tapping);
}

function touchDown(event) {
  touchPointer(event);
  if (event.pointerType === 'mouse') return;
  touchHold(event.target.closest(TOUCH.hosts));
  touchBlock(event);
}

function touchApart(event) {
  const [a, b] = event.touches;
  return { d: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY), x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2 };
}

function touchPinchStart(event) {
  TOUCH.pinch = 0;
  if (event.touches.length !== 2 || 'ongesturestart' in window || typeof pinchWheel !== 'function') return;
  if (typeof phoneOn === 'function' && phoneOn()) return;
  if (typeof modeNow === 'function' && modeNow() !== 'write') return;
  if (typeof S === 'undefined' || !S.name || document.documentElement.classList.contains('home')) return;
  TOUCH.pinch = touchApart(event).d;
}

function touchPinchMove(event) {
  if (!TOUCH.pinch || event.touches.length !== 2) return;
  if (event.cancelable) event.preventDefault();
  const spot = touchApart(event);
  const step = Math.log(spot.d / TOUCH.pinch);
  TOUCH.pinch = spot.d;
  if (!Number.isFinite(step) || !step) return;
  pinchWheel({ deltaY: -step * 100, deltaMode: 0, clientX: spot.x, clientY: spot.y });
}

function touchPinchEnd(event) {
  if (event.touches.length < 2) TOUCH.pinch = 0;
}

function touchDock() {
  if (typeof ResizeObserver === 'undefined' || typeof raisePill !== 'function') return;
  const watch = new ResizeObserver(() => requestAnimationFrame(raisePill));
  ['dock', 'statusPill'].forEach((id) => {
    const node = document.getElementById(id);
    if (node) watch.observe(node);
  });
}

function touchKeys() {
  const kb = typeof UI !== 'undefined' ? UI.kb || 0 : 0;
  document.documentElement.classList.toggle('kb-tall', kb > Math.min(150, innerHeight * 0.2));
}

function touchInit() {
  document.addEventListener('touchstart', () => {}, { passive: true });
  const view = window.visualViewport;
  if (view) {
    view.addEventListener('resize', touchKeys);
    view.addEventListener('scroll', touchKeys);
  }
  touchKeys();
  document.addEventListener('pointerdown', touchDown, true);
  document.addEventListener('pointermove', touchPointer, { capture: true, passive: true });
  const scroll = document.getElementById('scroll');
  if (scroll) {
    scroll.addEventListener('touchstart', touchPinchStart, { passive: true });
    scroll.addEventListener('touchmove', touchPinchMove, { passive: false });
    scroll.addEventListener('touchend', touchPinchEnd, { passive: true });
    scroll.addEventListener('touchcancel', touchPinchEnd, { passive: true });
  }
  touchDock();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', touchInit);
else touchInit();
