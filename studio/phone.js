const PHONE = {
  query: matchMedia('(pointer: coarse) and (max-width: 600px), (pointer: coarse) and (max-height: 500px) and (max-width: 1000px)'),
  sheets: '#phoneSheet, #aiHub, #checkSheet, #outline, #panel, #appearance, #palette, body > .menu, body > .fmenu, .keys-back > .keys-card, .cmd-back > .cmd-box, .fp-back > .fp-sheet, #flow .note-card.on',
  bare: '#phoneSheet, #aiHub, #checkSheet, #outline, #panel, #appearance, #palette, body > .menu, body > .fmenu',
  drag: null,
  pinch: null,
  frame: 0,
  text: 0,
  grow: null,
  calm: false,
  kb: 0,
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
  root.style.setProperty('--phone-crop-table', String(Math.max(Math.min(1, room / inner), 0.92)));
  requestAnimationFrame(() => root.querySelectorAll('.fb:is([data-kind=table], [data-kind=pipetable]) > .fb-view').forEach((view) => {
    if (!view.phoneCentred && view.scrollWidth > view.clientWidth + 4) {
      view.phoneCentred = true;
      view.scrollLeft = (view.scrollWidth - view.clientWidth) / 2;
    }
  }));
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
  if (typeof applyAppearance === 'function' && typeof UI !== 'undefined') applyAppearance();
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

function phoneSize() {
  if (typeof UI === 'undefined' || PHONE.sized) return;
  PHONE.sized = true;
  let raw = Number(UI.size) || 1.12;
  PHONE.raw = () => raw;
  Object.defineProperty(UI, 'size', {
    configurable: true,
    enumerable: true,
    get: () => (phoneOn() ? Math.round((raw / 1.12) * 1000) / 1000 : raw),
    set: (value) => {
      raw = Number(value) || raw;
    },
  });
  if (typeof applyAppearance === 'function') {
    const baseLook = applyAppearance;
    applyAppearance = function () {
      const out = baseLook.apply(this, arguments);
      if (phoneOn()) localStorage.setItem('studio.size', String(raw));
      return out;
    };
  }
  if (typeof tweenSize === 'function') {
    const baseTween = tweenSize;
    tweenSize = function (target) {
      if (!phoneOn()) return baseTween.apply(this, arguments);
      const root = document.documentElement;
      const from = UI.size;
      UI.size = target;
      const to = UI.size;
      localStorage.setItem('studio.size', String(target));
      const begin = performance.now();
      cancelAnimationFrame(PHONE.tween);
      const step = (now) => {
        const t = typeof motionCalm === 'function' && motionCalm() ? 1 : Math.max(0, Math.min(1, (now - begin) / 320));
        root.style.setProperty('--ui', String(from + (to - from) * (1 - (1 - t) ** 4)));
        if (t < 1) PHONE.tween = requestAnimationFrame(step);
        else {
          applyAppearance();
          if (typeof layout === 'function' && typeof S !== 'undefined' && S.pages.length) layout();
        }
      };
      PHONE.tween = requestAnimationFrame(step);
    };
  }
  if (typeof segmented === 'function') {
    const baseSeg = segmented;
    segmented = function (options, value) {
      const args = [...arguments];
      if (phoneOn() && value === UI.size && options.some((option) => option.value === raw)) args[1] = raw;
      return baseSeg.apply(this, args);
    };
  }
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
  ['flowResume', 'flowFocusStart'].forEach((name) => {
    if (typeof window[name] !== 'function') return;
    const base = window[name];
    window[name] = function () {
      if (phoneOn() && typeof FLOW !== 'undefined' && FLOW.editor && FLOW.editor.state.doc.textContent.trim().length > 40) phoneCalm();
      return base.apply(this, arguments);
    };
  });
  if (typeof openPanel === 'function') {
    const basePanel = openPanel;
    openPanel = function () {
      const out = basePanel.apply(this, arguments);
      phoneGrid();
      return out;
    };
  }
  if (typeof closePanel === 'function') {
    const baseClose = closePanel;
    closePanel = function () {
      document.documentElement.classList.remove('phone-grid');
      return baseClose.apply(this, arguments);
    };
  }
  if (typeof openSettings === 'function') {
    const baseSettings = openSettings;
    openSettings = function () {
      document.documentElement.classList.remove('phone-grid');
      return baseSettings.apply(this, arguments);
    };
  }
  if (typeof flowSheetIntoView === 'function') {
    const baseInto = flowSheetIntoView;
    flowSheetIntoView = function (sheet) {
      if (!phoneReflow()) return baseInto.apply(this, arguments);
      if (typeof SHEET !== 'undefined' && SHEET.root === sheet && SHEET.mode !== 'below') phoneLift(sheet);
    };
  }
  if (typeof flowSheetBarSide === 'function') {
    const baseSide = flowSheetBarSide;
    flowSheetBarSide = function () {
      if (!phoneReflow()) return baseSide.apply(this, arguments);
      if (typeof SHEET !== 'undefined' && SHEET.root && SHEET.mode !== 'below') phoneBarSide(SHEET.root);
    };
  }
  if (typeof flowBlockMenu === 'function') {
    const baseMenu = flowBlockMenu;
    flowBlockMenu = function () {
      const out = baseMenu.apply(this, arguments);
      if (phoneOn()) phoneMenuComment();
      return out;
    };
  }
  if (typeof fitScale === 'function') {
    const basePages = fitScale;
    fitScale = function () {
      return phoneOn() ? fit(document.getElementById('scroll').clientWidth) : basePages.apply(this, arguments);
    };
  }
}

function phoneCalm() {
  const dom = FLOW.editor.view.dom;
  PHONE.calm = true;
  if (!dom.phoneFocus) {
    dom.phoneFocus = true;
    dom.focus = function () {
      if (PHONE.calm && phoneOn()) return;
      return HTMLElement.prototype.focus.apply(this, arguments);
    };
  }
  const wake = (event) => {
    if (event.type === 'keydown' && !event.key) return;
    PHONE.calm = false;
    ['touchstart', 'mousedown', 'keydown'].forEach((name) => window.removeEventListener(name, wake, true));
  };
  ['touchstart', 'mousedown', 'keydown'].forEach((name) => window.addEventListener(name, wake, true));
  clearTimeout(PHONE.calmTimer);
  PHONE.calmTimer = setTimeout(() => wake({ type: 'timeout' }), 3200);
  if (document.activeElement === dom) dom.blur();
}

function phoneGrid() {
  const root = document.documentElement;
  const sheet = typeof SHEET !== 'undefined' && SHEET.root && SHEET.root.isConnected ? SHEET.root : null;
  root.classList.toggle('phone-grid', Boolean(phoneOn() && phoneReflow() && sheet));
  if (!root.classList.contains('phone-grid')) return;
  [0, 160, 480].forEach((wait) => setTimeout(() => requestAnimationFrame(() => phoneLift(sheet)), wait));
  [0, 160, 480, 900].forEach((wait) => setTimeout(() => requestAnimationFrame(() => phoneCell(sheet)), wait));
}

function phoneCell(sheet) {
  const cell = sheet.querySelector('td[data-r]');
  if (!cell || !sheet.isConnected || !document.documentElement.classList.contains('phone-grid') || (typeof SHEET !== 'undefined' && SHEET.root !== sheet)) return;
  if (sheet.contains(document.activeElement)) return;
  cell.focus({ preventScroll: true });
  const pick = getSelection();
  if (!pick) return;
  const range = document.createRange();
  range.selectNodeContents(cell);
  range.collapse(false);
  pick.removeAllRanges();
  pick.addRange(range);
}

function phoneLift(sheet) {
  if (!sheet || !sheet.isConnected) return;
  const scroll = document.getElementById('scroll');
  const bar = sheet.querySelector('.sheet-bar');
  phoneBarSide(sheet);
  const box = sheet.getBoundingClientRect();
  const head = bar && !sheet.classList.contains('bar-below') ? bar.getBoundingClientRect().height + 14 : 0;
  const top = (document.getElementById('bar') || scroll).getBoundingClientRect().bottom + 16 + head;
  if (scroll && Math.abs(box.top - top) > 24) scroll.scrollTop += box.top - top;
}

function phoneBarSide(sheet) {
  const bar = sheet && sheet.querySelector('.sheet-bar');
  const top = document.getElementById('bar');
  if (!bar || !top) return;
  sheet.classList.remove('bar-below');
  const room = sheet.getBoundingClientRect().top - bar.getBoundingClientRect().height - 12;
  sheet.classList.toggle('bar-below', room < top.getBoundingClientRect().bottom + 8 && sheet.getBoundingClientRect().bottom + bar.getBoundingClientRect().height + 80 < innerHeight);
}

function phoneMenuComment() {
  const menu = [...document.querySelectorAll('body > .fmenu')].find((node) => !node.classList.contains('leaving'));
  if (!menu || menu.querySelector('.phone-comment') || typeof flowNoteAdd !== 'function') return;
  const row = h('button', { type: 'button', class: 'frow phone-comment', role: 'menuitem', html: `<span class="frow-icon small">${icon('note', 16)}</span><span>Comment</span>` });
  row.addEventListener('mousedown', (event) => event.preventDefault());
  row.addEventListener('click', () => {
    if (typeof flowPopClose === 'function') flowPopClose();
    setTimeout(() => flowNoteAdd(), 60);
  });
  const rows = [...menu.querySelectorAll('.frow')];
  const twin = rows.find((node) => node.textContent.trim() === 'Duplicate');
  const gone = rows.find((node) => node.textContent.trim() === 'Delete');
  if (twin) twin.after(row);
  else if (gone) gone.before(row);
  else (rows.length ? rows[rows.length - 1].parentElement : menu).append(row);
}

function phoneCaret() {
  const kb = (typeof UI !== 'undefined' && UI.kb) || 0;
  if (kb === PHONE.kb) return;
  PHONE.kb = kb;
  if (!kb || !phoneReflow() || typeof FLOW === 'undefined' || !FLOW.editor || !FLOW.editor.view.hasFocus()) return;
  requestAnimationFrame(() => {
    const scroll = document.getElementById('scroll');
    const bar = document.getElementById('fbar');
    if (!scroll || !FLOW.editor) return;
    let spot;
    try {
      spot = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.head);
    } catch (error) {
      return;
    }
    const floor = (bar && bar.getClientRects().length ? bar.getBoundingClientRect().top : innerHeight - kb) - 16;
    const roof = scroll.getBoundingClientRect().top + 16;
    if (spot.bottom > floor) scroll.scrollTop += spot.bottom - floor;
    else if (spot.top < roof) scroll.scrollTop -= roof - spot.top;
  });
}

function phoneFade() {
  const bar = document.getElementById('fbar');
  let fade = document.querySelector('body > .phone-fade');
  if (!bar || !phoneOn()) return fade && fade.classList.remove('on');
  if (!fade) {
    fade = h('span', { class: 'phone-fade', 'aria-hidden': 'true' });
    document.body.append(fade);
  }
  if (!bar.phoneFade) {
    bar.phoneFade = true;
    bar.addEventListener('scroll', phoneFade, { passive: true });
  }
  const on = document.documentElement.classList.contains('phone-edit') && bar.scrollWidth > bar.clientWidth + 4;
  fade.classList.toggle('on', on);
  if (!on) return;
  const paint = getComputedStyle(bar).backgroundColor;
  if (paint && !/rgba\(0, 0, 0, 0\)|transparent/.test(paint)) fade.style.setProperty('--fade', paint);
  fade.classList.toggle('end', bar.scrollLeft + bar.clientWidth >= bar.scrollWidth - 4);
}

function phoneWords() {
  const pill = document.getElementById('statusPill');
  if (!pill) return;
  const tight = phoneOn() && innerWidth <= 360;
  pill.querySelectorAll('.pill > span').forEach((span) => {
    const text = span.textContent;
    if (tight && / words?$/.test(text)) {
      span.dataset.phoneFull = text;
      span.textContent = text.replace(/ words?$/, '');
    }
  });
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
    ['Settings', 'gear', open(() => openSettings())],
    ['Help', 'help', open(() => (typeof helpOpen === 'function' ? helpOpen() : phoneTap('helpBtn')))],
  ];
  if (!document.documentElement.classList.contains('home')) return rows;
  return rows.filter(([label]) => ['Files', 'Settings', 'Help'].includes(label)).map(([label, name, run]) => (label === 'Settings' ? ['App colours', 'sparkle', open(() => phoneTap('coloursBtn'))] : [label, name, run]));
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
  if (node.id === 'aiHub' && typeof aiClose === 'function') return aiClose();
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
  const was = root.classList.contains('phone-edit');
  root.classList.toggle('phone-edit', phoneOn() && typing && root.classList.contains('flow-mode'));
  const bar = document.getElementById('fbar');
  if (!was && bar && root.classList.contains('phone-edit')) bar.scrollLeft = 0;
  root.classList.toggle('phone-note', phoneReflow() && typeof FLOW !== 'undefined' && Boolean(FLOW.noteOn) && Boolean(document.querySelector('#flow .note-card.on')));
  phoneBlockButton();
  requestAnimationFrame(phoneFade);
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
  phoneSize();
  phoneApply();
  if (phoneOn() && typeof applyAppearance === 'function') applyAppearance();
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
  new MutationObserver(() => {
    phoneEditing();
    phoneCaret();
  }).observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'style'] });
  if (window.visualViewport) visualViewport.addEventListener('resize', () => requestAnimationFrame(phoneCaret));
  const pill = document.getElementById('statusPill');
  if (pill) new MutationObserver(phoneWords).observe(pill, { childList: true, subtree: true, characterData: true });
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', phoneInit);
else phoneInit();
