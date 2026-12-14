const PHONE = {
  query: matchMedia('(pointer: coarse) and (max-width: 600px), (pointer: coarse) and (max-height: 500px) and (max-width: 1000px)'),
  sheets: '#phoneSheet, #checkSheet, #outline, #panel, #appearance, #palette, body > .menu, body > .fmenu, .keys-back > .keys-card, .cmd-back > .cmd-box, .fp-back > .fp-sheet, #flow .note-card.on',
  bare: '#phoneSheet, #checkSheet, #outline, #panel, #appearance, #palette, body > .menu, body > .fmenu',
  drag: null,
  pinch: null,
  frame: 0,
  text: 0,
  grow: null,
};

function phoneOn() {
  return document.documentElement.classList.contains('phone');
}

function phoneReflow() {
  return phoneOn() && document.documentElement.classList.contains('flow-mode');
}

function phoneTextSize() {
  if (!PHONE.text) PHONE.text = Math.max(14, Math.min(26, Number(localStorage.getItem('studio.phone-text')) || 17));
  return PHONE.text;
}

function phoneCrop() {
  const root = document.getElementById('flow');
  if (!root || typeof S === 'undefined' || !S.pages || !S.pages.length || typeof FLOW === 'undefined' || !FLOW.editor) return;
  const page = S.pages[0];
  const inner = (page.w - 2 * marginPt()) * FLOW_L;
  const room = FLOW.editor.view.dom.clientWidth;
  if (!inner || !room) return;
  root.style.setProperty('--phone-crop', String(Math.min(1, room / inner)));
}

function phoneTextAt(size, y) {
  const scroll = document.getElementById('scroll');
  const doc = typeof FLOW !== 'undefined' && FLOW.editor ? FLOW.editor.view.dom : null;
  const next = Math.max(14, Math.min(26, size));
  if (!scroll || !doc || Math.abs(next - phoneTextSize()) < 0.01) return;
  const anchor = [...doc.children].find((node) => node.getBoundingClientRect().bottom >= y);
  const before = anchor ? anchor.getBoundingClientRect() : null;
  const part = before ? (y - before.top) / Math.max(1, before.height) : 0;
  PHONE.text = next;
  document.documentElement.style.setProperty('--phone-text', `${next}px`);
  if (!before) return;
  const after = anchor.getBoundingClientRect();
  scroll.scrollTop += after.top + part * after.height - y;
}

function phoneTextDone() {
  clearTimeout(PHONE.grow);
  PHONE.grow = setTimeout(() => {
    const size = Math.round(phoneTextSize() * 2) / 2;
    localStorage.setItem('studio.phone-text', String(size));
    phoneTextAt(size, innerHeight / 2);
    if (typeof notesPlaceSoon === 'function') notesPlaceSoon();
  }, 220);
}

function phoneApply() {
  const root = document.documentElement;
  const on = PHONE.query.matches;
  root.classList.toggle('phone-wide', on && innerWidth > innerHeight);
  if (root.classList.contains('phone') === on) return;
  root.classList.toggle('phone', on);
  phoneWatch();
  if (!on) phoneSheetClose(true);
  requestAnimationFrame(() => {
    if (typeof layout === 'function' && typeof S !== 'undefined' && S.name) layout();
    phoneBlockButton();
    if (typeof FLOW !== 'undefined' && FLOW.bar && typeof flowFitBar === 'function') flowFitBar(FLOW.bar);
    if (!on && typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor && typeof flowMarkers === 'function') {
      FLOW.pageSign = null;
      flowMarkers();
    }
  });
}

function phoneWatch() {
  const scroll = document.getElementById('scroll');
  if (!scroll || typeof ResizeObserver !== 'function') return;
  if (!PHONE.watch) PHONE.watch = new ResizeObserver(() => phoneReflow() && phoneCrop());
  if (phoneOn()) PHONE.watch.observe(scroll);
  else PHONE.watch.unobserve(scroll);
}

function phoneFit() {
  const fit = (width) => {
    const page = typeof S !== 'undefined' && S.pages.length ? S.pages[0] : { w: 595 };
    return Math.max(0.3, Math.min(1.6, zoomRound((width - 20) / page.w)));
  };
  if (typeof flowFitScale === 'function') {
    const baseFlow = flowFitScale;
    flowFitScale = function () {
      return phoneOn() ? FLOW_L : baseFlow.apply(this, arguments);
    };
  }
  if (typeof flowZoom === 'function') {
    const baseZoom = flowZoom;
    flowZoom = function () {
      return phoneReflow() ? 1 : baseZoom.apply(this, arguments);
    };
  }
  if (typeof flowFitPages === 'function') {
    const baseFit = flowFitPages;
    flowFitPages = function () {
      if (!phoneReflow()) return baseFit.apply(this, arguments);
    };
  }
  if (typeof flowSpill === 'function') {
    const baseSpill = flowSpill;
    flowSpill = function () {
      if (!phoneReflow()) return baseSpill.apply(this, arguments);
    };
  }
  if (typeof flowFitBar === 'function') {
    const baseBar = flowFitBar;
    flowFitBar = function (bar) {
      if (!phoneOn() || !bar) return baseBar.apply(this, arguments);
      bar.classList.remove('t1', 't2', 't3');
    };
  }
  if (typeof pinchWheel === 'function') {
    const basePinch = pinchWheel;
    pinchWheel = function (event) {
      if (!phoneReflow()) return basePinch.apply(this, arguments);
      phoneTextAt(phoneTextSize() * Math.exp(Math.max(-0.5, Math.min(0.5, -event.deltaY * 0.01))), event.clientY);
      phoneTextDone();
    };
  }
  if (typeof notesFocus === 'function') {
    const baseNote = notesFocus;
    notesFocus = function () {
      const out = baseNote.apply(this, arguments);
      phoneEditing();
      return out;
    };
  }
  if (typeof layout === 'function') {
    const baseLayout = layout;
    layout = function () {
      const out = baseLayout.apply(this, arguments);
      if (phoneReflow()) phoneCrop();
      return out;
    };
  }
  if (typeof flowSideWidth === 'function') {
    const baseSide = flowSideWidth;
    flowSideWidth = function () {
      return phoneOn() ? 0 : baseSide.apply(this, arguments);
    };
  }
  if (typeof insertLayout === 'function') {
    const baseLayout = insertLayout;
    insertLayout = function () {
      return phoneOn() ? 'side' : baseLayout.apply(this, arguments);
    };
  }
  if (typeof fitScale === 'function') {
    const basePages = fitScale;
    fitScale = function () {
      return phoneOn() ? fit(document.getElementById('scroll').clientWidth) : basePages.apply(this, arguments);
    };
  }
}

function phoneTap(id, kind = 'click') {
  const node = document.getElementById(id);
  if (!node) return;
  if (kind === 'press') node.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true, view: window }));
  else node.click();
}

function phoneRows() {
  const open = (run) => () => {
    phoneSheetClose();
    setTimeout(run, 160);
  };
  const rows = [
    ['Document tabs', 'list', open(() => typeof toggleOutline === 'function' && document.getElementById('outline').hidden && toggleOutline())],
    ['Search', 'search', open(() => phoneTap('searchBtn'))],
    ['Design', 'palette', open(() => phoneTap('designBtn', 'press'))],
    ['Check', 'check', open(() => phoneTap('checkBtn'))],
    ['Export as', 'export', open(() => phoneTap('exportMore'))],
    ['Files', 'folder', open(() => typeof openFiles === 'function' && openFiles())],
    ['App colours', 'sparkle', open(() => phoneTap('themeBtn'))],
    ['Help', 'help', open(() => (typeof helpOpen === 'function' ? helpOpen() : phoneTap('helpBtn')))],
  ];
  if (!document.documentElement.classList.contains('home')) return rows;
  return rows.filter(([label]) => ['Files', 'App colours', 'Help'].includes(label)).map(([label, name, run]) => (label === 'App colours' ? [label, name, open(() => phoneTap('coloursBtn'))] : [label, name, run]));
}

function phoneModes() {
  const source = document.querySelectorAll('#modeSwitch .tk-mode');
  if (!source.length) return null;
  const row = h('div', { class: 'ps-modes', role: 'group', 'aria-label': 'Mode' });
  source.forEach((button) => {
    if (button.hidden) return;
    const mode = button.dataset.mode;
    const pick = h('button', { type: 'button', class: `ps-mode${button.classList.contains('on') ? ' on' : ''}`, 'data-mode': mode, html: button.innerHTML });
    pick.addEventListener('click', () => {
      phoneSheetClose();
      if (typeof modeSet === 'function') setTimeout(() => modeSet(mode), 160);
    });
    row.append(pick);
  });
  return row;
}

function phoneSheetOpen() {
  phoneSheetClose(true);
  const list = h('div', { class: 'ps-list' });
  phoneRows().forEach(([label, name, run]) => {
    const row = h('button', { type: 'button', class: 'ps-row', html: `${icon(name, 20)}<span>${label}</span>` });
    row.addEventListener('click', run);
    list.append(row);
  });
  const home = document.documentElement.classList.contains('home');
  const title = home ? '' : (document.getElementById('title') || {}).value || '';
  const sheet = h('div', { id: 'phoneSheet', role: 'dialog', 'aria-label': 'More' });
  if (title) sheet.append(h('div', { class: 'ps-head' }, h('span', { class: 'ps-title', text: title })));
  const modes = home ? null : phoneModes();
  if (modes) sheet.append(modes);
  sheet.append(list);
  document.body.append(sheet);
  phoneScrim();
}

function phoneSheetClose(quick = false) {
  const sheet = document.querySelector('#phoneSheet:not(.leaving)');
  if (!sheet) return;
  if (quick) sheet.remove();
  else conceal(sheet, true);
  phoneScrim();
}

function phoneOpenSheets() {
  return [...document.querySelectorAll(PHONE.sheets)].filter((node) => !node.hidden && !node.classList.contains('leaving') && !node.closest('[hidden], .leaving') && node.getClientRects().length);
}

function phoneScrim() {
  cancelAnimationFrame(PHONE.frame);
  PHONE.frame = requestAnimationFrame(() => {
    const scrim = document.getElementById('phoneScrim');
    const want = phoneOn() && phoneOpenSheets().some((node) => node.matches(PHONE.bare));
    if (scrim) scrim.classList.toggle('on', want);
    if (want && phoneReflow() && typeof FLOW !== 'undefined' && FLOW.noteOn) phoneNoteClose();
    phoneEditing();
  });
}

function phoneCloseSheet(node) {
  if (!node) return;
  if (node.id === 'phoneSheet') return phoneSheetClose();
  if (node.matches('.note-card')) return phoneNoteClose();
  if (node.id === 'checkSheet' && typeof checkClose === 'function') return checkClose();
  if (node.id === 'outline' && typeof toggleOutline === 'function') return toggleOutline();
  if (node.id === 'panel' && typeof closeSettings === 'function') return closeSettings();
  if (node.closest('#helpSheet') && typeof helpClose === 'function') return helpClose();
  if (node.closest('.cmd-back') && typeof cmdClose === 'function') return cmdClose();
  if (node.closest('.fv-back') && typeof filesClose === 'function') return filesClose();
  if (node.matches('.fmenu') && typeof flowPopClose === 'function') return flowPopClose();
  if (node.matches('.menu') && typeof closeMenu === 'function') return closeMenu();
  if (node.id === 'appearance' || node.id === 'palette') {
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
    setTimeout(() => !node.hidden && !node.classList.contains('leaving') && conceal(node), 60);
    return;
  }
  document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true, cancelable: true }));
}

function phoneScroller(node, sheet) {
  for (let at = node; at && at !== sheet.parentElement; at = at.parentElement) {
    if (at.scrollHeight > at.clientHeight + 1 && /(auto|scroll)/.test(getComputedStyle(at).overflowY)) return at;
  }
  return null;
}

function phoneDragStart(event) {
  if (!phoneOn() || event.touches.length !== 1) return;
  const sheet = event.target.closest && event.target.closest(PHONE.sheets);
  if (!sheet || event.target.closest('input, textarea, select, [contenteditable=true], .tk-canvas')) return;
  const touch = event.touches[0];
  const box = sheet.getBoundingClientRect();
  const scroller = phoneScroller(event.target, sheet);
  const grip = touch.clientY - box.top < 44 * (UI.size || 1);
  if (!grip && scroller && scroller.scrollTop > 0) return;
  PHONE.drag = { sheet, y: touch.clientY, x: touch.clientX, t: performance.now(), dy: 0, live: false, grip, scroller };
}

function phoneDragMove(event) {
  const drag = PHONE.drag;
  if (!drag) return;
  const touch = event.touches[0];
  const dy = touch.clientY - drag.y;
  const dx = touch.clientX - drag.x;
  if (!drag.live) {
    if (Math.abs(dy) < 8 && Math.abs(dx) < 8) return;
    if (dy <= 0 || Math.abs(dx) > Math.abs(dy) || (!drag.grip && drag.scroller && drag.scroller.scrollTop > 0)) {
      PHONE.drag = null;
      return;
    }
    drag.live = true;
    drag.sheet.classList.add('ps-dragging');
  }
  event.preventDefault();
  drag.dy = Math.max(0, dy);
  drag.sheet.style.setProperty('--pull', `${drag.dy / (UI.size || 1)}px`);
}

function phoneDragEnd() {
  const drag = PHONE.drag;
  PHONE.drag = null;
  if (!drag || !drag.live) return;
  const { sheet, dy, t } = drag;
  const fast = dy / Math.max(1, performance.now() - t) > 0.5;
  sheet.classList.remove('ps-dragging');
  if (dy > Math.min(120, sheet.offsetHeight * 0.3) || (fast && dy > 30)) {
    sheet.classList.add('ps-dropped');
    phoneCloseSheet(sheet);
    setTimeout(() => {
      sheet.classList.remove('ps-dropped');
      sheet.style.removeProperty('--pull');
    }, 400);
    return;
  }
  sheet.classList.add('ps-settle');
  sheet.style.removeProperty('--pull');
  setTimeout(() => sheet.classList.remove('ps-settle'), 320);
}

function phoneEditing() {
  const root = document.documentElement;
  const here = document.activeElement;
  const typing = root.classList.contains('kb-up') || Boolean(here && here.closest && here.closest('.ProseMirror, #fbar'));
  root.classList.toggle('phone-edit', phoneOn() && typing && root.classList.contains('flow-mode'));
  root.classList.toggle('phone-note', phoneReflow() && typeof FLOW !== 'undefined' && Boolean(FLOW.noteOn) && Boolean(document.querySelector('#flow .note-card.on')));
  phoneBlockButton();
}

function phoneBlockPos() {
  const { selection } = FLOW.editor.state;
  if (selection instanceof TT.NodeSelection && selection.$from.depth === 0) return selection.from;
  return selection.$from.depth ? selection.$from.before(1) : null;
}

function phoneBlockButton() {
  if (typeof FLOW === 'undefined' || !FLOW.bar) return;
  const old = FLOW.bar.querySelector('.phone-block');
  if (!phoneOn() && old) old.remove();
  if (!phoneOn() || old) return;
  const add = FLOW.bar.querySelector('.fpick.addmenu');
  const button = h('button', { type: 'button', tabindex: '-1', class: 'fbtn phone-block round small square', title: 'Block', 'aria-label': 'Block', html: icon('grip', 18) });
  button.addEventListener('mousedown', (event) => {
    event.preventDefault();
    if (!FLOW.editor || typeof flowBlockMenu !== 'function') return;
    const pos = phoneBlockPos();
    if (pos != null) flowBlockMenu(pos, button);
  });
  if (add) add.after(button);
  else FLOW.bar.prepend(button);
}

function phoneNoteClose() {
  if (typeof notesFocus === 'function') notesFocus(null);
  const here = document.activeElement;
  if (here && here.closest && here.closest('.note-card')) here.blur();
}

function phoneNoteTap(event) {
  if (!phoneReflow() || typeof FLOW === 'undefined' || !FLOW.editor || !event.target.closest || !event.target.closest('#flow .flow-doc')) return;
  const marks = document.elementsFromPoint(event.clientX, event.clientY).filter((el) => el.classList && el.classList.contains('note-mark'));
  if (marks.length && typeof flowNoteFocus === 'function') flowNoteFocus(marks[0].dataset.note);
  else if (FLOW.noteOn) phoneNoteClose();
}

function phonePinchStart(event) {
  if (!phoneOn() || event.touches.length !== 2 || 'ongesturestart' in window) return;
  if (typeof modeNow === 'function' && modeNow() !== 'write') return;
  const [a, b] = event.touches;
  const d = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
  const doc = phoneReflow() && typeof FLOW !== 'undefined' && FLOW.editor ? FLOW.editor.view.dom : null;
  if (!doc) {
    PHONE.pinch = { d };
    return;
  }
  const x = (a.clientX + b.clientX) / 2;
  const y = (a.clientY + b.clientY) / 2;
  const box = doc.getBoundingClientRect();
  doc.style.transformOrigin = `${x - box.left}px ${y - box.top}px`;
  doc.style.willChange = 'transform';
  PHONE.pinch = { d, start: d, size: phoneTextSize(), y, doc, k: 1 };
}

function phonePinchMove(event) {
  const pinch = PHONE.pinch;
  if (!pinch || event.touches.length !== 2) return;
  event.preventDefault();
  const [a, b] = event.touches;
  const d = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY);
  if (pinch.doc) {
    pinch.k = Math.max(14, Math.min(26, (pinch.size * d) / Math.max(1, pinch.start))) / pinch.size;
    pinch.doc.style.transform = `scale(${pinch.k})`;
    return;
  }
  const step = Math.log(d / pinch.d);
  pinch.d = d;
  if (!Number.isFinite(step) || !step || typeof pinchWheel !== 'function') return;
  pinchWheel({ deltaY: -step * 100, deltaMode: 0, clientX: (a.clientX + b.clientX) / 2, clientY: (a.clientY + b.clientY) / 2 });
}

function phonePinchEnd() {
  const pinch = PHONE.pinch;
  PHONE.pinch = null;
  if (!pinch || !pinch.doc) return;
  pinch.doc.style.removeProperty('transform');
  pinch.doc.style.removeProperty('transform-origin');
  pinch.doc.style.removeProperty('will-change');
  if (Math.abs(pinch.k - 1) < 0.01) return;
  const size = Math.round(pinch.size * pinch.k * 2) / 2;
  phoneTextAt(size, pinch.y);
  localStorage.setItem('studio.phone-text', String(size));
  if (typeof notesPlaceSoon === 'function') notesPlaceSoon();
}

function phoneInit() {
  phoneApply();
  if (phoneOn() && localStorage.getItem('studio.outline') === '1') localStorage.setItem('studio.outline', '0');
  PHONE.query.addEventListener('change', phoneApply);
  addEventListener('resize', phoneApply);
  phoneFit();
  document.documentElement.style.setProperty('--phone-text', `${phoneTextSize()}px`);
  const bar = document.querySelector('#bar .right');
  if (bar && !document.getElementById('phoneMore')) {
    const more = h('button', { id: 'phoneMore', type: 'button', class: 'round', title: 'More', 'aria-label': 'More', html: icon('more', 22) });
    more.addEventListener('click', () => (document.querySelector('#phoneSheet:not(.leaving)') ? phoneSheetClose() : phoneSheetOpen()));
    bar.parentElement.append(more);
  }
  const scrim = h('div', { id: 'phoneScrim' });
  scrim.addEventListener('click', () => {
    const open = phoneOpenSheets().filter((node) => node.matches(PHONE.bare));
    phoneCloseSheet(open[open.length - 1]);
  });
  document.body.append(scrim);
  document.addEventListener('touchstart', phoneDragStart, { passive: true });
  document.addEventListener('touchmove', phoneDragMove, { passive: false });
  document.addEventListener('touchend', phoneDragEnd);
  document.addEventListener('touchcancel', phoneDragEnd);
  const scroll = document.getElementById('scroll');
  if (scroll) {
    scroll.addEventListener('touchstart', phonePinchStart, { passive: true });
    scroll.addEventListener('touchmove', phonePinchMove, { passive: false });
    scroll.addEventListener('touchend', phonePinchEnd);
    scroll.addEventListener('touchcancel', phonePinchEnd);
  }
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && document.querySelector('#phoneSheet:not(.leaving)')) {
      event.stopPropagation();
      phoneSheetClose();
    }
  }, true);
  document.addEventListener('click', phoneNoteTap);
  document.addEventListener('focusin', phoneEditing);
  document.addEventListener('focusout', () => requestAnimationFrame(phoneEditing));
  const watch = new MutationObserver(phoneScrim);
  const track = (node) => node.nodeType === 1 && watch.observe(node, { attributes: true, attributeFilter: ['hidden', 'class'] });
  [...document.body.children].forEach(track);
  new MutationObserver((list) => {
    list.forEach((item) => item.addedNodes.forEach(track));
    phoneScrim();
  }).observe(document.body, { childList: true });
  new MutationObserver(phoneEditing).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', phoneInit);
else phoneInit();
