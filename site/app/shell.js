Object.assign(ICON_SET, {
  help: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
  keyboard: '<rect width="20" height="16" x="2" y="4" rx="2"/><path d="M6 8h.01"/><path d="M10 8h.01"/><path d="M14 8h.01"/><path d="M18 8h.01"/><path d="M8 12h.01"/><path d="M12 12h.01"/><path d="M16 12h.01"/><path d="M7 16h10"/>',
  gauge: '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
  news: '<path d="M15 18h-5"/><path d="M18 14h-8"/><path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-4 0v-9a2 2 0 0 1 2-2h2"/><rect width="8" height="4" x="10" y="6" rx="1"/>',
  chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/><path d="M13 8H7"/><path d="M17 12H7"/>',
  paste: '<path d="M15 2H9a1 1 0 0 0-1 1v2c0 .6.4 1 1 1h6c.6 0 1-.4 1-1V3c0-.6-.4-1-1-1Z"/><path d="M8 4H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2"/><path d="M16 4h2a2 2 0 0 1 2 2v2"/><path d="M11 14h10"/><path d="m17 10 4 4-4 4"/>',
  signpost: '<path d="M12 13v8"/><path d="M12 3v3"/><path d="M18 6a2 2 0 0 1 1.387.56l2.307 2.22a1 1 0 0 1 0 1.44l-2.307 2.22A2 2 0 0 1 18 13H6a2 2 0 0 1-1.387-.56l-2.306-2.22a1 1 0 0 1 0-1.44l2.306-2.22A2 2 0 0 1 6 6z"/>',
});

function menuMotion(node, pick = '.frow', list = false) {
  if (!node || node.menuMotion) return;
  node.menuMotion = true;
  const rows = () => [...node.querySelectorAll(pick)].filter((row) => !row.hidden && !row.closest('[hidden]') && menuOwner(row) === node);
  const hl = h('div', { class: 'menu-hl snap' });
  node.prepend(hl);
  node.classList.add('has-hl');
  let held = null;
  const hold = (row) => {
    if (held === row) return;
    if (held && sizes) sizes.unobserve(held);
    held = row;
    if (held && sizes) sizes.observe(held);
  };
  const sizes = typeof ResizeObserver === 'function' ? new ResizeObserver(() => {
    if (!held || !held.isConnected || !hl.classList.contains('on')) return;
    const wide = `${held.offsetWidth}px`;
    const tall = `${held.offsetHeight}px`;
    if (hl.style.width === wide && hl.style.height === tall) return;
    hl.classList.add('snap');
    hl.style.width = wide;
    hl.style.height = tall;
    clearTimeout(node.hlSnap);
    node.hlSnap = setTimeout(() => hl.classList.remove('snap'), 90);
  }) : null;
  node.menuMove = (row) => {
    if (!row || (list && menuPicked(row))) {
      hl.classList.remove('on');
      hold(null);
      return;
    }
    hold(row);
    let [x, y] = glideSpot(row, node);
    let out = false;
    for (let el = row.parentElement; el && el !== node; el = el.parentElement) {
      if (!el.scrollTop && !el.scrollLeft) continue;
      x -= el.scrollLeft;
      y -= el.scrollTop;
      const view = el.getBoundingClientRect();
      const at = row.getBoundingClientRect();
      out = out || at.top < view.top - at.height / 2 || at.bottom > view.bottom + at.height / 2;
    }
    if (out) {
      hl.classList.remove('on');
      return;
    }
    hl.style.width = `${row.offsetWidth}px`;
    hl.style.height = `${row.offsetHeight}px`;
    hl.style.borderRadius = getComputedStyle(row).borderRadius;
    hl.style.cornerShape = getComputedStyle(row).cornerShape || '';
    hl.style.transform = `translate(${x}px, ${y}px)`;
    if (!hl.classList.contains('on')) {
      hl.classList.add('snap', 'on');
      requestAnimationFrame(() => requestAnimationFrame(() => hl.classList.remove('snap')));
    }
  };
  node.addEventListener('mouseover', (event) => {
    const row = event.target.closest(pick);
    if (row && node.contains(row) && menuOwner(row) === node) {
      node.kbIndex = rows().indexOf(row);
      node.menuMove(row);
    } else if (list) {
      node.kbIndex = -1;
      node.menuMove(null);
    }
  });
  node.addEventListener('mouseleave', () => {
    node.kbIndex = -1;
    node.menuMove(null);
  });
  node.addEventListener('scroll', (event) => {
    if (event.target === node || !held || !held.isConnected) return;
    hl.classList.add('snap');
    node.menuMove(held);
    clearTimeout(node.hlSnap);
    node.hlSnap = setTimeout(() => hl.classList.remove('snap'), 90);
  }, { passive: true, capture: true });
  node.kbIndex = -1;
}

function glideSpot(row, node) {
  let x = 0;
  let y = 0;
  for (let el = row; el && el !== node; el = el.offsetParent) {
    x += el.offsetLeft + (el === row ? 0 : el.clientLeft);
    y += el.offsetTop + (el === row ? 0 : el.clientTop);
    if (!node.contains(el.offsetParent)) break;
  }
  return [x, y];
}

function menuPicked(row) {
  if (!row.matches('.now, .on, .active, .tk-sel')) return false;
  const fill = getComputedStyle(row).backgroundColor;
  if (fill !== 'transparent' && !/^rgba\(.*,\s*0\)$/.test(fill)) return true;
  const mark = row.parentElement && row.parentElement.querySelector(':scope > :is(.ol-mark, .hv-mark, .glide-hl)');
  return Boolean(mark && mark.style.opacity !== '0');
}

function menuOwner(row) {
  for (let el = row.parentElement; el; el = el.parentElement) if (el.menuMotion) return el;
  return null;
}

const LIST_HOVER = [
  ['#outline .outline-list', '.ol, .tab-row'],
  ['#recent.as-list', 'button.sheet'],
  ['#helpSheet .help-list', '.help-q > summary, .help-all'],
  ['#checkSheet .check-body', '.check-row'],
  ['#panel .srcs-list', '.srcs-card'],
];

function listHover() {
  LIST_HOVER.forEach(([box, pick]) => document.querySelectorAll(box).forEach((node) => {
    if (node.menuMotion) return;
    menuMotion(node, pick, true);
    node.classList.add('list-hl');
  }));
}

const LIST_BOXES = LIST_HOVER.map(([box]) => box).join(', ');

function listHoverNeeded(records) {
  return records.some((record) => [...record.addedNodes].some((node) => node.nodeType === 1 && !node.closest('.ProseMirror') && (node.matches(LIST_BOXES) || node.querySelector(LIST_BOXES) || node.closest(LIST_BOXES))));
}

new MutationObserver((records) => {
  if (!listHoverNeeded(records)) return;
  clearTimeout(listHover.timer);
  listHover.timer = setTimeout(listHover, 30);
}).observe(document.documentElement, { childList: true, subtree: true });

function menuFit(node, limit = Infinity) {
  const style = getComputedStyle(node);
  const cap = Math.min(limit, parseFloat(style.maxHeight) || Infinity);
  if (!Number.isFinite(cap) || node.scrollHeight <= cap + 1) return null;
  const edge = (parseFloat(style.borderTopWidth) || 0) + (parseFloat(style.borderBottomWidth) || 0);
  const rows = [...node.children].filter((row) => row.matches('.frow, button') && row.offsetHeight);
  let fit = 0;
  rows.forEach((row) => {
    const bottom = row.offsetTop + row.offsetHeight + edge;
    if (bottom <= cap) fit = bottom;
  });
  if (!fit) return null;
  node.style.maxHeight = `${fit}px`;
  node.style.overflowY = 'auto';
  return fit;
}

function writeBack() {
  if (sheetHere()) sheetBack();
  else if (FLOW.on && FLOW.editor) FLOW.editor.view.dom.focus({ preventScroll: true });
}

function menuKeys(event) {
  const palette = document.getElementById('palette');
  if (event.key === 'Escape' && palette && !palette.hidden && !palette.classList.contains('leaving') && !document.querySelector('.help-view:not(.leaving)')) {
    event.preventDefault();
    event.stopImmediatePropagation();
    conceal(palette);
    writeBack();
    return;
  }
  const pop = typeof FLOW !== 'undefined' ? FLOW.pop : null;
  if (!pop || !pop.isConnected || pop.classList.contains('leaving')) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    event.stopImmediatePropagation();
    if (pop.popEscape) pop.popEscape();
    else flowPopClose();
    if (pop.popBack) pop.popBack();
    else writeBack();
    return;
  }
  if (pop.querySelector('input, textarea') || pop.classList.contains('fslash')) return;
  const rows = [...pop.querySelectorAll('.frow')].filter((row) => !row.hidden);
  if (!rows.length) return;
  const keys = { ArrowDown: 1, ArrowUp: -1, Home: 'first', End: 'last', Tab: event.shiftKey ? -1 : 1 };
  if (event.key in keys) {
    event.preventDefault();
    event.stopPropagation();
    const step = keys[event.key];
    let index = pop.kbIndex;
    if (index < 0) index = Math.max(-1, rows.findIndex((row) => row.classList.contains('on')));
    if (step === 'first') index = 0;
    else if (step === 'last') index = rows.length - 1;
    else index = index < 0 ? (step > 0 ? 0 : rows.length - 1) : (index + step + rows.length) % rows.length;
    pop.kbIndex = index;
    if (typeof feelReveal === 'function') feelReveal(rows[index]);
    else rows[index].scrollIntoView({ block: 'nearest' });
    pop.menuMove && pop.menuMove(rows[index]);
    return;
  }
  if ((event.key === 'Enter' || event.key === ' ') && pop.kbIndex >= 0 && rows[pop.kbIndex]) {
    event.preventDefault();
    event.stopPropagation();
    rows[pop.kbIndex].dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }));
  }
}

document.addEventListener('keydown', menuKeys, true);

function shellPressed() {
  return FLOW.pressed && performance.now() - FLOW.pressedAt < 700 ? FLOW.pressed : null;
}

function shellToggled(anchor) {
  const own = FLOW.closedFrom === anchor || Boolean(FLOW.closedBy && FLOW.closedBy === shellPressed());
  return Boolean(FLOW.closedFrom) && own && performance.now() - (FLOW.closedAt || 0) < 400;
}

function shellSources() {
  const check = document.getElementById('checkBtn');
  if (!check || document.getElementById('sourcesBtn') || typeof openSourceLookup !== 'function') return;
  const button = h('button', { id: 'sourcesBtn', class: 'pill soft', type: 'button', title: 'Sources', html: `${icon('quote', 17)}<span>Sources</span>` });
  button.addEventListener('click', () => (typeof openSourcesPanel === 'function' ? openSourcesPanel() : openSourceLookup()));
  check.before(button);
}

function shellDesign() {
  const check = document.getElementById('checkBtn');
  if (!check || document.getElementById('designBtn')) return;
  const button = h('button', { id: 'designBtn', class: 'pill soft', type: 'button', title: 'Design', html: `${icon('palette', 17)}<span>Design</span>` });
  button.addEventListener('click', openDesign);
  check.before(button);
}

function shellDock() {
  const dock = document.getElementById('dock');
  if (!dock || dock.querySelector('.view-switch')) return;
  const thumb = h('span', { class: 'view-thumb' });
  const write = h('button', { type: 'button', class: 'view-opt', 'data-view': 'write', title: 'Edit', html: `${icon('paragraph', 15)}<span class="view-word">Edit</span>` });
  const look = h('button', { type: 'button', class: 'view-opt', 'data-view': 'preview', title: 'Print view (Ctrl+Shift+P)', html: `${icon('page', 15)}<span class="view-word">Print view</span>` });
  const toggle = h('div', { class: 'view-switch', role: 'group', 'aria-label': 'View' }, thumb, write, look);
  write.addEventListener('click', () => flowTurn(true));
  look.addEventListener('click', () => flowTurn(false));
  const paint = () => {
    const on = FLOW.turn || (FLOW.turn !== false && document.documentElement.classList.contains('flow-mode')) ? write : look;
    write.classList.toggle('on', on === write);
    look.classList.toggle('on', on === look);
    write.setAttribute('aria-pressed', String(on === write));
    look.setAttribute('aria-pressed', String(on === look));
    if (!on.offsetWidth) return;
    thumb.style.width = `${on.offsetWidth}px`;
    thumb.style.transform = `translateX(${on.offsetLeft}px)`;
  };
  dock.prepend(toggle);
  document.addEventListener('keydown', (event) => {
    if (FLOW.on || !FLOW.editor || !S.name || document.documentElement.classList.contains('home')) return;
    if (event.key.length !== 1 || event.ctrlKey || event.metaKey || event.altKey || event.defaultPrevented) return;
    const target = event.target;
    if (target && target.closest && target.closest('input, textarea, select, [contenteditable="true"], .keys-back, #checkSheet, #panel, .cover-layer, .cvs')) return;
    if (typeof CV !== 'undefined' && CV.mode) return;
    event.preventDefault();
    flowShow(true);
    FLOW.editor.chain().focus(null, { scrollIntoView: true }).insertContent(event.key).run();
  });
  new MutationObserver(() => requestAnimationFrame(paint)).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  document.addEventListener('flow-turn', paint);
  requestAnimationFrame(paint);
  setTimeout(paint, 600);
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || event.defaultPrevented || !S.name || document.documentElement.classList.contains('home')) return;
    if (document.querySelector('.cmd-back:not(.leaving), #helpSheet:not(.leaving), .keys-back:not(.leaving), .menu:not([hidden]), .fmenu:not(.leaving)') || (typeof CV !== 'undefined' && CV.mode)) return;
    const panel = document.getElementById('panel');
    if (panel && !panel.hidden && !panel.classList.contains('leaving')) {
      event.preventDefault();
      if (S.settingsOpen) closeSettings();
      else closePanel();
      return;
    }
    if (!FLOW.on && !LAYERS.some((item) => item.open())) {
      event.preventDefault();
      flowShow(true);
    }
  });
}

function shellReadingLine(scroll) {
  const box = scroll.getBoundingClientRect();
  const zoomer = FLOW.zoomer.getBoundingClientRect();
  let y = box.top + box.height * 0.4;
  try {
    const sel = FLOW.editor.state.selection;
    const dom = sel.node ? FLOW.editor.view.nodeDOM(sel.from) : null;
    const caret = dom && dom.getBoundingClientRect ? dom.getBoundingClientRect().top + 20 : FLOW.editor.view.coordsAtPos(sel.from).top;
    if (caret >= box.top + 8 && caret <= box.bottom - 32) y = caret;
  } catch (error) {
    y = box.top + box.height * 0.4;
  }
  return { y, local: (y - zoomer.top) / flowZoom() };
}

function shellPlace() {
  return `${S.path}|${typeof TABS === 'undefined' ? 0 : TABS.index}`;
}

function shellFitTween() {
  const baseLayout = layout;
  layout = function () {
    const scroll = $('#scroll');
    const live = Boolean(FLOW.on && FLOW.zoomer && S.scale && FLOW.styled);
    const side = live && flowSideWidth(false) > 0;
    const place = shellPlace();
    const run = FLOW.fitRun && FLOW.fitRun.place === place ? FLOW.fitRun : null;
    let back = run && !side ? run.back : null;
    FLOW.fitRun = null;
    if (FLOW.sideMemo && FLOW.sideMemo.place !== place) FLOW.sideMemo = null;
    if (side && !FLOW.sideMemo) FLOW.sideMemo = { top: scroll.scrollTop, width: innerWidth, rest: scroll.scrollTop, place };
    if (!side && FLOW.sideMemo) {
      const memo = FLOW.sideMemo;
      FLOW.sideMemo = null;
      if (memo.width === innerWidth && (run || Math.abs(scroll.scrollTop - memo.rest) <= 1)) back = memo.top;
    }
    cancelAnimationFrame(FLOW.fitAnim);
    if (!live || S.zoom !== 'fit' || FLOW.resizing) return baseLayout();
    const target = flowFitScale();
    const from = S.scale;
    const finish = () => {
      FLOW.fitRun = null;
      baseLayout();
      if (shellPlace() !== place) return;
      if (back !== null) scroll.scrollTop = back;
      if (FLOW.sideMemo) FLOW.sideMemo.rest = scroll.scrollTop;
    };
    if (Math.abs(target - from) < 0.004) return run || back !== null ? finish() : baseLayout();
    const line = shellReadingLine(scroll);
    let start = 0;
    const step = (ease) => {
      S.scale = from + (target - from) * ease;
      flowZoomBox();
      if (shellPlace() === place) scroll.scrollTop += FLOW.zoomer.getBoundingClientRect().top + line.local * flowZoom() - line.y;
      if (zoomPick) zoomSay(`${Math.round((S.scale / (96 / 72)) * 100)}%`);
    };
    if (typeof motionCalm === 'function' && motionCalm()) {
      step(1);
      return finish();
    }
    const tick = (time) => {
      if (!start) start = time;
      const t = Math.min(1, (time - start) / 300);
      step(1 - Math.pow(1 - t, 4));
      if (t < 1) FLOW.fitAnim = requestAnimationFrame(tick);
      else if (S.zoom === 'fit' && Math.abs(flowFitScale() - target) > 0.004) layout();
      else finish();
    };
    FLOW.fitRun = { place, back };
    FLOW.fitAnim = requestAnimationFrame(tick);
  };
  window.addEventListener('resize', () => {
    FLOW.resizing = true;
    clearTimeout(FLOW.resizeTimer);
    FLOW.resizeTimer = setTimeout(() => {
      FLOW.resizing = false;
    }, 250);
  });
  matchMedia('(orientation: portrait)').addEventListener('change', () => {
    clearTimeout(FLOW.resizeTimer);
    FLOW.resizing = false;
    requestAnimationFrame(() => layout());
  });
}

function shellPopToggle() {
  document.addEventListener(
    'mousedown',
    (event) => {
      const inside = (owner) => Boolean(owner && owner.contains && owner.contains(event.target));
      FLOW.closedFrom = null;
      FLOW.closedBy = null;
      FLOW.pressed = event.target.closest ? event.target.closest('button') : null;
      FLOW.pressedAt = Infinity;
      if (FLOW.pop && (inside(FLOW.popAnchor) || inside(FLOW.popFrom))) {
        FLOW.closedFrom = FLOW.popAnchor;
        FLOW.closedBy = FLOW.popFrom;
        FLOW.closedAt = Infinity;
      }
    },
    true,
  );
  document.addEventListener('mouseup', () => {
    if (FLOW.closedAt === Infinity) FLOW.closedAt = performance.now();
    if (FLOW.pressedAt === Infinity) FLOW.pressedAt = performance.now();
  }, true);
}

function shellMenuRoles(node) {
  if (!node.hasAttribute('role')) node.setAttribute('role', 'menu');
  node.querySelectorAll('.frow:not([role])').forEach((row) => row.setAttribute('role', 'menuitem'));
}

function shellMenus() {
  new MutationObserver((records) => {
    records.forEach((record) =>
      record.addedNodes.forEach((node) => {
        if (node.nodeType !== 1 || !node.classList.contains('fmenu')) return;
        menuMotion(node);
        if (node.querySelector('.frow')) shellMenuRoles(node);
      }),
    );
  }).observe(document.body, { childList: true });
}

function shellPalette() {
  const palette = document.getElementById('palette');
  if (!palette) return;
  const place = (grow) => {
    const add = document.querySelector('#fbar .fpick.addmenu');
    const bar = document.getElementById('fbar');
    if (palette.hidden || !document.documentElement.classList.contains('flow-mode') || !add || !bar) {
      palette.classList.remove('dropped', 'mg');
      ['left', 'top', 'bottom', 'transform', 'transformOrigin', 'maxHeight'].forEach((key) => (palette.style[key] = ''));
      return;
    }
    palette.style.animation = 'none';
    const zoom = palette.offsetHeight ? palette.getBoundingClientRect().height / palette.offsetHeight : 1;
    const width = palette.getBoundingClientRect().width;
    const from = FLOW.paletteAnchor && FLOW.paletteAnchor.isConnected && FLOW.paletteAnchor !== add ? FLOW.paletteAnchor : add;
    const at = from.getBoundingClientRect();
    const top = from === add ? bar.getBoundingClientRect().bottom + 8 : Math.max(bar.getBoundingClientRect().bottom + 8, Math.min(at.bottom + 8, window.innerHeight - 380));
    const left = Math.max(8, Math.min(window.innerWidth - width - 8, at.left));
    palette.classList.add('dropped');
    palette.style.left = `${left / zoom}px`;
    palette.style.top = `${top / zoom}px`;
    palette.style.bottom = 'auto';
    palette.style.transform = 'none';
    palette.style.maxHeight = `${(window.innerHeight - top - 16) / zoom}px`;
    palette.style.animation = 'none';
    const real = palette.getBoundingClientRect();
    const scale = palette.offsetWidth ? real.width / palette.offsetWidth : 1;
    const over = real.right - (window.innerWidth - 8);
    if (over > 0) palette.style.left = `${parseFloat(palette.style.left) - over / scale}px`;
    const under = 8 - palette.getBoundingClientRect().left;
    if (under > 0) palette.style.left = `${parseFloat(palette.style.left) + under / scale}px`;
    palette.style.animation = '';
    const cards = typeof insertTrim === 'function' ? palette.querySelector('.iv-scroll') : null;
    if (cards) insertTrim(cards);
    if (grow !== false) menuGrow(palette, from, '.palette-grid:not(.ins-deep) button');
  };
  new MutationObserver(place).observe(palette, { attributes: true, attributeFilter: ['hidden'] });
  let dropped = null;
  new MutationObserver(() => {
    const open = !palette.hidden && !palette.classList.contains('leaving');
    const from = open ? (FLOW.paletteAnchor && FLOW.paletteAnchor.isConnected ? FLOW.paletteAnchor : document.querySelector('#fbar .fpick.addmenu')) : null;
    if (from === dropped) return;
    popState(dropped, false);
    popState(from, true);
    dropped = from;
  }).observe(palette, { attributes: true, attributeFilter: ['hidden', 'class'] });
  new MutationObserver(() => {
    if (!palette.hidden || FLOW.betweenAt == null) return;
    const at = FLOW.betweenAt;
    FLOW.betweenAt = null;
    setTimeout(() => {
      if (!FLOW.editor || FLOW.slash || document.querySelector('.fpick-list, .finput, .src-box')) return;
      const node = FLOW.editor.state.doc.nodeAt(at);
      const { from } = FLOW.editor.state.selection;
      if (!node || node.type.name !== 'paragraph' || node.content.size || from !== at + 1) return;
      const tr = FLOW.editor.state.tr.delete(at, at + node.nodeSize).setMeta('addToHistory', false);
      FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.near(tr.doc.resolve(Math.max(0, at - 1)), -1)));
    }, 60);
  }).observe(palette, { attributes: true, attributeFilter: ['hidden'] });
  palette.addEventListener('replace', place);
  window.addEventListener('resize', () => place(false));
}

function shellRefit() {
  const again = (force = true) => {
    cancelAnimationFrame(FLOW.refitFrame);
    FLOW.refitFrame = requestAnimationFrame(() => {
      if (!FLOW.on || !FLOW.pageInfo) return;
      const dom = FLOW.editor && FLOW.editor.view.dom;
      if (!force && dom && FLOW.fitSize === `${dom.offsetWidth}x${dom.offsetHeight}`) return;
      flowFitPages();
    });
  };
  document.addEventListener(
    'load',
    (event) => {
      if (event.target && event.target.tagName === 'IMG' && FLOW.root && FLOW.root.contains(event.target)) again();
    },
    true,
  );
  if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener('loadingdone', () => again(true));
  let watched = null;
  const watch = new ResizeObserver(() => {
    const dom = watched;
    if (!dom || !FLOW.fitSize || !FLOW.on || !FLOW.pageInfo) {
      again(false);
      return;
    }
    if (FLOW.fitSize === `${dom.offsetWidth}x${dom.offsetHeight}`) {
      if (FLOW.fitLoose) flowFitSettle();
      return;
    }
    if (!flowSeen()) return;
    watch.unobserve(dom);
    flowFitGrown();
    requestAnimationFrame(() => {
      if (dom === watched) watch.observe(dom);
    });
  });
  setInterval(() => {
    const dom = FLOW.editor && FLOW.editor.view && FLOW.editor.view.dom;
    if (dom && dom !== watched) {
      if (watched) watch.unobserve(watched);
      watch.observe(dom);
      watched = dom;
    }
  }, 1000);
}

function shellKeyboard() {
  const root = document.documentElement;
  window.addEventListener('keydown', (event) => {
    if (event.key === 'Tab') root.classList.add('kbd');
  }, true);
  window.addEventListener('mousedown', () => root.classList.remove('kbd'), true);
  window.addEventListener('keydown', (event) => {
    if (!root.classList.contains('kbd') || (event.key !== 'Enter' && event.key !== ' ')) return;
    const button = event.target.closest && event.target.closest('#fbar button, #designBtn, .fpick');
    if (!button || (typeof FLOW !== 'undefined' && FLOW.pop && FLOW.pop.contains(button))) return;
    event.preventDefault();
    event.stopPropagation();
    button.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }));
    requestAnimationFrame(() => {
      const pop = FLOW.pop;
      const rows = pop ? [...pop.querySelectorAll('.frow')] : [];
      if (rows.length && pop.menuMove) {
        pop.kbIndex = 0;
        pop.menuMove(rows[0]);
      }
    });
  }, true);
}

function shellPillWatch() {
  const watch = new MutationObserver(() => {
    if (FLOW.on && S.zoom === 'fit') requestAnimationFrame(() => layout());
    setTimeout(() => typeof raisePill === 'function' && raisePill(), 360);
  });
  ['panel', 'outline', 'checkSheet'].forEach((id) => {
    const node = document.getElementById(id);
    if (node) watch.observe(node, { attributes: true, attributeFilter: ['hidden'] });
  });
  setTimeout(() => {
    const sheet = document.getElementById('checkSheet');
    if (sheet) watch.observe(sheet, { attributes: true, attributeFilter: ['hidden'] });
  }, 3000);
}

function shellBetween() {
  const scroll = document.getElementById('scroll');
  if (!scroll) return;
  const plus = h('button', { type: 'button', class: 'flow-between', title: 'Add something here', tabindex: '-1', html: `<span class="flow-between-dot">${icon('plus', 15)}</span>` });
  let spot = null;
  let frame = 0;
  const hide = () => {
    spot = null;
    if (plus.classList.contains('on')) plus.classList.remove('on');
  };
  const blocks = () => {
    const dom = FLOW.editor && FLOW.editor.view.dom;
    return dom ? [...dom.children].filter((el) => !el.classList.contains('pg-gap') && el.offsetParent) : [];
  };
  const onBlock = (el, y) => {
    const box = el.getBoundingClientRect();
    return y >= box.top - 4 && y <= box.bottom + 4;
  };
  const deep = (target, y) => {
    const block = FLOW.editor && target instanceof Element ? flowTopBlock(target) : null;
    if (!block || block.classList.contains('wraps')) return false;
    const box = block.getBoundingClientRect();
    return y > box.top + 10 && y < box.bottom - 10;
  };
  const check = (x, y, target) => {
    if (!FLOW.on || deep(target, y) || !FLOW.editor || FLOW.pop || FLOW.slash || document.querySelector('#palette:not([hidden])')) return hide();
    const list = blocks();
    const sheet = FLOW.sheet && FLOW.sheet.getBoundingClientRect();
    if (!sheet || x < sheet.left || x > sheet.right) return hide();
    const busy = [...document.querySelectorAll('.fb-bar, .flow-handle, .fcap-edit')].some((el) => {
      if (!el.offsetParent || getComputedStyle(el).opacity === '0' || getComputedStyle(el).visibility === 'hidden') return false;
      const r = el.getBoundingClientRect();
      return r.width && y >= r.top - 6 && y <= r.bottom + 6 && x >= r.left - 6 && x <= r.right + 6;
    });
    if (busy || list.some((el) => el.classList.contains('fb') && el.offsetHeight < 40 && onBlock(el, y))) return hide();
    for (let i = 0; i < list.length - 1; i += 1) {
      const a = list[i].getBoundingClientRect();
      const b = list[i + 1].getBoundingClientRect();
      if (b.top - a.bottom > 140 || b.top < a.bottom - 2) continue;
      const mid = (a.bottom + b.top) / 2;
      const half = (b.top - a.bottom) / 2;
      const reach = Math.min(Math.max(7, half + 3), half + (y < mid ? a : b).height * 0.3);
      if (Math.abs(y - mid) <= reach) {
        spot = list[i + 1];
        if (!plus.isConnected) document.body.append(plus);
        const zoom = parseFloat(getComputedStyle(plus).zoom) || 1;
        const left = Math.max(a.left, b.left);
        const width = Math.min(a.right, b.right) - left;
        plus.style.left = `${left / zoom}px`;
        plus.style.width = `${Math.max(40, width) / zoom}px`;
        plus.style.top = `${mid / zoom}px`;
        plus.style.setProperty('--near', Math.min(1, flowSeenZoom()));
        plus.classList.add('on');
        return;
      }
    }
    hide();
  };
  scroll.addEventListener('mousemove', (event) => {
    if (event.buttons || UI.touch) return hide();
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => check(event.clientX, event.clientY, event.target));
  });
  scroll.addEventListener('mouseleave', (event) => {
    if (event.relatedTarget !== plus && !plus.contains(event.relatedTarget)) hide();
  });
  scroll.addEventListener('scroll', hide, { passive: true });
  window.addEventListener('keydown', hide, true);
  plus.addEventListener('mousedown', (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (!spot || !FLOW.editor) return;
    const { view, state } = FLOW.editor;
    let at = null;
    state.doc.forEach((node, offset) => {
      if (at === null && view.nodeDOM(offset) === spot) at = offset;
    });
    if (at === null) return;
    const blank = state.schema.nodes.paragraph.create();
    const tr = state.tr.insert(at, blank);
    view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, at + 1)));
    FLOW.betweenAt = at;
    view.dom.focus({ preventScroll: true });
    const anchor = plus.querySelector('.flow-between-dot');
    requestAnimationFrame(() => {
      flowAddMenu(anchor);
      hide();
    });
  });
}

const GLIDE_LISTS = [
  ['.menu-list', 'button', 'active'],
  ['.fpop-list', '.fpop-item', 'active'],
];

function glide(list, itemSelector, activeClass) {
  if (!list || list.glide) return;
  list.glide = true;
  if (getComputedStyle(list).position === 'static') list.style.position = 'relative';
  const hl = h('div', { class: 'glide-hl snap' });
  list.prepend(hl);
  list.classList.add('has-glide');
  let group = null;
  const move = (item) => {
    if (!item || item.hidden || !item.offsetParent) {
      if (hl.classList.contains('on')) hl.classList.remove('on');
      return;
    }
    const [x, y] = glideSpot(item, list);
    const look = getComputedStyle(item);
    const shown = hl.classList.contains('on');
    const jump = shown && group !== item.parentElement;
    group = item.parentElement;
    if (jump || !shown) hl.classList.add('snap', 'on');
    hl.style.width = `${item.offsetWidth}px`;
    hl.style.height = `${item.offsetHeight}px`;
    hl.style.borderRadius = look.borderRadius;
    hl.style.cornerShape = look.cornerShape || '';
    hl.style.transform = `translate(${x}px, ${y}px)`;
    if (jump && !motionCalm()) hl.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 140, easing: 'ease-out' });
    if (jump || !shown) requestAnimationFrame(() => requestAnimationFrame(() => hl.classList.remove('snap')));
  };
  list.addEventListener('mouseover', (event) => {
    const item = event.target.closest(itemSelector);
    if (item && list.contains(item)) move(item);
  });
  list.addEventListener('mouseleave', () => move(list.querySelector(`${itemSelector}.${activeClass}`)));
  new MutationObserver((records) => {
    if (records.every((record) => record.target === hl)) return;
    const active = list.querySelector(`${itemSelector}.${activeClass}`);
    if (active && !list.matches(':hover')) move(active);
    if (!list.contains(hl)) list.prepend(hl);
  }).observe(list, { subtree: true, childList: true, attributes: true, attributeFilter: ['class'] });
  requestAnimationFrame(() => move(list.querySelector(`${itemSelector}.${activeClass}`)));
}

function shellGlide() {
  const scan = (root) => {
    if (!root.querySelectorAll || (root.closest && root.closest('.ProseMirror'))) return;
    GLIDE_LISTS.forEach(([listSelector, item, active]) => {
      if (root.matches && root.matches(listSelector)) glide(root, item, active);
      root.querySelectorAll(listSelector).forEach((list) => glide(list, item, active));
    });
  };
  new MutationObserver((records) => records.forEach((record) => record.addedNodes.forEach((node) => node.nodeType === 1 && scan(node)))).observe(document.body, { childList: true, subtree: true });
  scan(document.body);
}

function shellSizeKeys() {
  window.addEventListener(
    'keydown',
    (event) => {
      if (!(event.ctrlKey || event.metaKey) || !event.shiftKey || event.altKey) return;
      if (event.code !== 'Period' && event.code !== 'Comma') return;
      if (typeof FLOW === 'undefined' || !FLOW.on || !FLOW.editor || !FLOW.editor.isFocused) return;
      event.preventDefault();
      event.stopPropagation();
      const sizes = FLOW_SIZES.map(Number);
      const step = (now) => (event.code === 'Period' ? sizes.find((size) => size > now) : [...sizes].reverse().find((size) => size < now));
      const now = parseFloat(flowSizeNow());
      if (!now) {
        flowSetFmt('size', (list, block, at) => {
          const size = parseFloat((list.find((item) => item.key === 'size') || {}).value) || parseFloat(flowBlockSize(block, at));
          return String(step(size) || size);
        });
      } else if (step(now)) flowSetFmt('size', String(step(now)));
    },
    true,
  );
}

function shellPinch() {
  const root = document.documentElement;
  root.style.touchAction = 'pan-x pan-y';
  window.addEventListener(
    'wheel',
    (event) => {
      if (!event.ctrlKey) return;
      event.preventDefault();
      const target = event.target instanceof Element ? event.target : null;
      if (typeof thinkOn === 'function' && thinkOn()) {
        if (typeof THINK !== 'undefined' && THINK.board && THINK.canvas && !(target && THINK.canvas.contains(target))) thinkZoomTo(THINK.zoom * Math.exp(wheelZoomStep(event)));
        return;
      }
      const scroll = document.getElementById('scroll');
      if (!scroll || !scroll.getClientRects().length || !S.name || root.classList.contains('home')) return;
      if (typeof modeNow === 'function' && modeNow() !== 'write') return;
      if (target && scroll.contains(target)) {
        pinchWheel(event);
        return;
      }
      const box = scroll.getBoundingClientRect();
      pinchWheel({ deltaY: event.deltaY, deltaMode: event.deltaMode, clientX: box.left + box.width / 2, clientY: box.top + box.height / 2 });
    },
    { capture: true, passive: false },
  );
  let pinched = 1;
  const gesture = (event) => {
    const step = Math.log(event.scale / pinched);
    pinched = event.scale;
    if (!Number.isFinite(step) || !step) return;
    const spot = Number.isFinite(event.clientX) && Number.isFinite(event.clientY);
    if (typeof thinkOn === 'function' && thinkOn()) {
      if (typeof THINK !== 'undefined' && THINK.board && THINK.canvas) thinkZoomTo(THINK.zoom * Math.exp(step), spot ? thinkLocal(event) : null);
      return;
    }
    const scroll = document.getElementById('scroll');
    if (!scroll || !scroll.getClientRects().length || !S.name || root.classList.contains('home')) return;
    if (typeof modeNow === 'function' && modeNow() !== 'write') return;
    const box = scroll.getBoundingClientRect();
    pinchWheel({ deltaY: -step * 100, deltaMode: 0, clientX: spot ? event.clientX : box.left + box.width / 2, clientY: spot ? event.clientY : box.top + box.height / 2 });
  };
  window.addEventListener(
    'gesturestart',
    (event) => {
      event.preventDefault();
      pinched = 1;
    },
    { passive: false },
  );
  window.addEventListener(
    'gesturechange',
    (event) => {
      event.preventDefault();
      gesture(event);
    },
    { passive: false },
  );
  window.addEventListener('gestureend', (event) => event.preventDefault(), { passive: false });
  window.addEventListener(
    'keydown',
    (event) => {
      if (!(event.ctrlKey || event.metaKey) || event.altKey) return;
      if (['=', '+', '-', '_', '0'].includes(event.key) || ['NumpadAdd', 'NumpadSubtract', 'Numpad0'].includes(event.code)) event.preventDefault();
    },
    true,
  );
}

function shellFiles() {
  const files = document.getElementById('filesBtn');
  const home = document.getElementById('homeBtn');
  if (files && home && home.nextElementSibling !== files) home.after(files);
}

function shellFocus() {
  if (typeof flowFocusMode !== 'function') return;
  const base = flowFocusMode;
  flowFocusMode = function () {
    const root = document.documentElement;
    const was = root.classList.contains('focus-mode');
    const result = base.apply(this, arguments);
    if (was !== root.classList.contains('focus-mode') && !motionCalm()) {
      clearTimeout(shellFocus.timer);
      shellFocus.timer = setTimeout(() => root.classList.contains('focus-mode') && flowFocusPaint(), 480);
    }
    return result;
  };
}

function shellOutsideTap() {
  document.addEventListener(
    'pointerdown',
    (event) => {
      const target = event.target;
      if (event.pointerType !== 'touch' || !(target instanceof Element) || target.closest('.menu, .fmenu, .fpop, .cpop, .keys-back, .cmd-back')) return;
      if (!shut(document.getElementById('outline')) && !target.closest('#outline, #outlineBtn')) toggleOutline();
      if (typeof CHECK !== 'undefined' && CHECK.open && !target.closest('#checkSheet, #checkBtn')) checkClose();
    },
    true,
  );
}

function shellInit() {
  shellFiles();
  shellFocus();
  shellPinch();
  shellOutsideTap();
  shellSizeKeys();
  shellGlide();
  shellBetween();
  shellPillWatch();
  shellKeyboard();
  shellRefit();
  shellPalette();
  shellDesign();
  shellSources();
  shellDock();
  shellFitTween();
  shellPopToggle();
  shellMenus();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', shellInit);
else shellInit();
