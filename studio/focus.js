const FOCUS_KEY = 'studio.focus';
const FOCUS = { wake: 0, tween: 0, inWrite: false, over: false };

function focusWanted() {
  return localStorage.getItem(FOCUS_KEY) === '1';
}

function focusOn() {
  return document.documentElement.classList.contains('focus-mode');
}

function focusInWrite() {
  const root = document.documentElement;
  if (!root.classList.contains('flow-mode') || root.classList.contains('home') || root.classList.contains('phone')) return false;
  if (typeof S === 'undefined' || !S.name || typeof FLOW === 'undefined' || !FLOW.editor || !FLOW.on) return false;
  return typeof modeNow !== 'function' || modeNow() === 'write';
}

function focusSleep() {
  clearTimeout(FOCUS.wake);
  document.documentElement.classList.remove('focus-awake');
}

function focusWake(target) {
  const root = document.documentElement;
  if (!focusOn()) return;
  root.classList.add('focus-awake');
  clearTimeout(FOCUS.wake);
  FOCUS.over = Boolean(target instanceof Element && target.closest('#bar, #fbar, #statusPill, #focusExit, .menu, .fmenu, .fpop, .cpop'));
  if (!FOCUS.over) FOCUS.wake = setTimeout(focusSleep, 2400);
}

function focusScrollTo(scroll, top) {
  cancelAnimationFrame(FOCUS.tween);
  const start = scroll.scrollTop;
  const span = top - start;
  if (Math.abs(span) < 2) return;
  if (typeof motionCalm === 'function' && motionCalm()) {
    scroll.scrollTo({ top, behavior: 'instant' });
    return;
  }
  const began = performance.now();
  const length = Math.min(260, 140 + Math.abs(span) * 0.25);
  const step = (now) => {
    const t = Math.max(0, Math.min(1, (now - began) / length));
    const eased = 1 - (1 - t) ** 3;
    scroll.scrollTo({ top: start + span * eased, behavior: 'instant' });
    if (t < 1) FOCUS.tween = requestAnimationFrame(step);
  };
  FOCUS.tween = requestAnimationFrame(step);
}

function focusAlign() {
  if (!focusOn() || !FLOW.editor) return;
  const scroll = document.getElementById('scroll');
  if (!scroll) return;
  const view = FLOW.editor.view;
  let at;
  try {
    at = view.coordsAtPos(view.state.selection.head);
  } catch {
    return;
  }
  const box = scroll.getBoundingClientRect();
  const off = at.top - (box.top + box.height * 0.42);
  if (Math.abs(off) >= 3) focusScrollTo(scroll, scroll.scrollTop + off);
}

function focusTypewriter(now = false) {
  if (now) {
    cancelAnimationFrame(FOCUS.pending);
    FOCUS.pending = 0;
    return focusAlign();
  }
  if (FOCUS.pending) return;
  FOCUS.pending = requestAnimationFrame(() => {
    FOCUS.pending = 0;
    focusAlign();
  });
}

function focusSync() {
  const inWrite = focusInWrite();
  if (inWrite === FOCUS.inWrite && inWrite === focusOn()) return;
  FOCUS.inWrite = inWrite;
  if (focusOn() && !inWrite) {
    focusSleep();
    flowFocusMode(false, true);
  } else if (!focusOn() && inWrite && focusWanted()) {
    flowFocusMode(true, true);
  }
}

function focusSetup() {
  if (typeof flowFocusMode !== 'function') return;
  let queued = 0;
  new MutationObserver(() => {
    if (queued) return;
    queued = requestAnimationFrame(() => {
      queued = 0;
      focusSync();
    });
  }).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  document.addEventListener(
    'pointermove',
    (event) => {
      if (!focusOn() || event.pointerType === 'touch') return;
      if (Math.abs(event.movementX) + Math.abs(event.movementY) < 3) return;
      focusWake(event.target);
    },
    { passive: true },
  );
  document.addEventListener('pointerleave', () => focusOn() && !FOCUS.over && focusSleep());
  document.addEventListener(
    'keydown',
    (event) => {
      if (!focusOn() || event.ctrlKey || event.metaKey || event.altKey || event.key === 'Escape') return;
      if (event.key.length === 1 || ['Backspace', 'Delete', 'Enter', 'Tab'].includes(event.key)) focusSleep();
    },
    true,
  );
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', focusSetup);
else focusSetup();
