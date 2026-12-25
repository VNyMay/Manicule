function flowViewLine(scroll) {
  const box = scroll.getBoundingClientRect();
  return box.top + Math.min(140, scroll.clientHeight / 4);
}

function flowPageHeight(page) {
  return (flowSheetPage(page) ? flowSheetPage(page).h * flowPageK(page) : 842) * FLOW_L;
}

function flowViewSpot(scroll) {
  if (!S.pages.length) return null;
  const line = flowViewLine(scroll);
  if (FLOW.on && FLOW.sheet && FLOW.zoomer) {
    const zoom = FLOW.zoomer.getBoundingClientRect().width / Math.max(1, FLOW.zoomer.offsetWidth);
    const y = (line - FLOW.sheet.getBoundingClientRect().top) / zoom;
    const first = FLOW.frontCount || 0;
    if (y < 0) {
      const fronts = FLOW.front && !FLOW.front.hidden ? [...FLOW.front.querySelectorAll(':scope > .flow-page-sheet')].slice(0, first) : [];
      const at = fronts.findIndex((sheet) => sheet.getBoundingClientRect().bottom > line);
      if (at < 0) return { page: first, frac: 0 };
      const box = fronts[at].getBoundingClientRect();
      return { page: at, frac: Math.max(0, Math.min(1, (line - box.top) / Math.max(1, box.height))) };
    }
    let page = first;
    while (page < S.pages.length - 1 && flowPageTop(page + 1) <= y) page += 1;
    return { page, frac: Math.max(0, Math.min(1, (y - flowPageTop(page)) / flowPageHeight(page))) };
  }
  const sheets = [...$('#pages').children];
  const at = sheets.findIndex((sheet) => sheet.getBoundingClientRect().bottom > line);
  if (at < 0) return null;
  const box = sheets[at].getBoundingClientRect();
  return { page: at, frac: Math.max(0, Math.min(1, (line - box.top) / Math.max(1, box.height))) };
}

function flowViewGo(scroll, spot) {
  if (!spot) return false;
  const line = flowViewLine(scroll);
  let target = null;
  if (FLOW.on && FLOW.sheet && FLOW.zoomer && spot.page < (FLOW.frontCount || 0)) {
    const sheet = FLOW.front && !FLOW.front.hidden ? FLOW.front.querySelectorAll(':scope > .flow-page-sheet')[spot.page] : null;
    if (!sheet) return false;
    const box = sheet.getBoundingClientRect();
    target = box.top + spot.frac * box.height;
  } else if (FLOW.on && FLOW.sheet && FLOW.zoomer) {
    if (spot.page >= S.pages.length) return false;
    const zoom = FLOW.zoomer.getBoundingClientRect().width / Math.max(1, FLOW.zoomer.offsetWidth);
    target = FLOW.sheet.getBoundingClientRect().top + (flowPageTop(spot.page) + spot.frac * flowPageHeight(spot.page)) * zoom;
  } else {
    const sheet = $('#pages').children[spot.page];
    if (!sheet) return false;
    const box = sheet.getBoundingClientRect();
    target = box.top + spot.frac * box.height;
  }
  scroll.scrollTop += target - line;
  return true;
}

function flowViewHold(scroll, spot, on) {
  const end = performance.now() + 320;
  let touched = false;
  const kinds = ['wheel', 'keydown', 'pointerdown', 'touchstart'];
  const stop = () => {
    touched = true;
  };
  kinds.forEach((kind) => window.addEventListener(kind, stop, { capture: true, passive: true }));
  let mine = scroll.scrollTop;
  const tick = () => {
    if (touched || FLOW.on !== on || performance.now() > end || Math.abs(scroll.scrollTop - mine) > 1) {
      kinds.forEach((kind) => window.removeEventListener(kind, stop, { capture: true }));
      return;
    }
    const now = flowViewSpot(scroll);
    if (!now || now.page !== spot.page || Math.abs(now.frac - spot.frac) > 0.004) flowViewGo(scroll, spot);
    mine = scroll.scrollTop;
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

function flowShow(on) {
  const scroll = $('#scroll');
  const turn = FLOW.root && FLOW.on !== on && S.name ? scroll.scrollTop / Math.max(1, scroll.scrollHeight - scroll.clientHeight) : null;
  const spot = turn !== null ? flowViewSpot(scroll) : null;
  if (FLOW.on !== on && typeof TOUR !== 'undefined' && TOUR.root) endTour();
  flowMount();
  FLOW.on = on;
  document.documentElement.classList.toggle('flow-mode', on);
  FLOW.root.classList.toggle('kept', !on && turn !== null);
  FLOW.root.hidden = !on;
  $('#pages').hidden = on;
  FLOW.bar.hidden = !on;
  localStorage.setItem('studio.view', on ? 'write' : 'pages');
  flowPaintToggle();
  if (on) {
    closeEditor(true);
    closePanel();
    S.sel = null;
    if (FLOW.lastSource !== S.source) {
      if (FLOW.lastSource === null) flowLoad();
      else flowPull();
    }
    flowStyle();
    flowAfterRender(S.lastSent);
  } else {
    flowSlashClose();
    flowPopClose();
    flowFindHide();
    closePanel();
    flowLeaveText();
    layout();
  }
  renderOutline();
  if (on && FLOW.zoomer) flowZoomBox();
  if (turn !== null && !flowViewGo(scroll, spot)) scroll.scrollTop = turn * Math.max(0, scroll.scrollHeight - scroll.clientHeight);
  else if (spot) flowViewHold(scroll, spot, on);
  if (on && turn !== null) FLOW.editor.commands.focus(null, { scrollIntoView: false });
}

async function flowTurn(on) {
  const waiting = FLOW.turn !== null && FLOW.turn !== undefined;
  FLOW.turn = on;
  document.dispatchEvent(new Event('flow-turn'));
  if (waiting) return;
  await afterPaint();
  const wanted = FLOW.turn;
  FLOW.turn = null;
  if (wanted !== FLOW.on && S.name && !document.documentElement.classList.contains('home')) flowShow(wanted);
  else document.dispatchEvent(new Event('flow-turn'));
}

function flowTurnBack() {
  flowTurn(!(FLOW.turn === null || FLOW.turn === undefined ? FLOW.on : FLOW.turn));
}

function flowPaintToggle() {
  const toggle = $('#viewBtn');
  if (!toggle) return;
  toggle.innerHTML = FLOW.on ? `${icon('page', 16)}<span>Pages</span>` : `${icon('paragraph', 16)}<span>Write</span>`;
  toggle.title = FLOW.on ? 'See the exact pages (Ctrl+Shift+P)' : 'Back to editing (Ctrl+Shift+P)';
}

function flowWhereAll() {
  try {
    return JSON.parse(localStorage.getItem('studio.where') || '{}');
  } catch (error) {
    return {};
  }
}

function flowPhrase(text) {
  const words = String(text || '').replace(/\s+/g, ' ').trim().split(' ').filter(Boolean);
  const near = words.slice(-8);
  let start = near.length - 1;
  while (start > 0 && !/[,;:.!?)–—]$/.test(near[start - 1])) start -= 1;
  const kept = near.length - start >= 3 ? near.slice(start) : words.slice(-6);
  while (kept.length > 3 && kept.join(' ').length > 48) kept.shift();
  return { line: kept.join(' '), cut: kept.length < words.length };
}

function flowPeekAt(pos) {
  try {
    const doc = FLOW.editor.state.doc;
    const $pos = doc.resolve(pos);
    if (!$pos.depth) return null;
    const index = $pos.index(0);
    const paras = [];
    let head = '';
    let size = 0;
    let extra = 0;
    const own = doc.child(index);
    const leaf = (node) => (node.type.spec.leafText ? node.type.spec.leafText(node) : ' ');
    if (own.type.name === 'heading') head = own.textContent.trim();
    else {
      const rest = (doc.textBetween(pos, $pos.end(1), ' ', leaf).match(/^[^\s]*/) || [''])[0];
      extra = rest.length;
      const mine = `${doc.textBetween($pos.start(1), pos, ' ', leaf)}${rest}`.replace(/\s+/g, ' ');
      if (mine.trim()) paras.unshift(mine);
      size += mine.length;
    }
    for (let at = index - 1; at >= 0 && index - at < 40; at -= 1) {
      const node = doc.child(at);
      if (node.type.name === 'heading') {
        head = head || node.textContent.trim();
        break;
      }
      if (paras.length < 2 && size < 420 && node.isTextblock && node.textContent.trim()) {
        const text = node.textBetween(0, node.content.size, ' ', leaf).replace(/\s+/g, ' ').trim();
        paras.unshift(text);
        size += text.length;
      }
    }
    const tail = paras.length ? paras[paras.length - 1] : '';
    const phrase = flowPhrase(tail);
    let line = phrase.line;
    const cut = phrase.cut;
    if (paras.length) paras[0] = paras[0].length > 360 ? `…${paras[0].slice(paras[0].length - 360).replace(/^\S*\s/, '')}` : paras[0];
    if (paras.length && paras[paras.length - 1].length && !paras[paras.length - 1].endsWith(line)) line = '';
    return { head: head.slice(0, 90), paras, line, cut, extra };
  } catch (error) {
    return null;
  }
}

function flowRemember() {
  clearTimeout(FLOW.rememberTimer);
  FLOW.rememberTimer = setTimeout(() => {
    if (!FLOW.on || !FLOW.editor || !S.path || !S.name || FLOW.resuming || FLOW.placing || document.documentElement.classList.contains('home')) return;
    const scroll = $('#scroll');
    if (!scroll.getClientRects().length || !FLOW.editor.view.dom.getClientRects().length) return;
    const pos = FLOW.editor.state.selection.from;
    let y = null;
    try {
      y = FLOW.editor.view.coordsAtPos(pos).top - scroll.getBoundingClientRect().top;
    } catch (error) {
      y = null;
    }
    const all = flowWhereAll();
    const paper = (all[S.path] || {}).paper;
    delete all[S.path];
    all[S.path] = { pos, y, top: scroll.scrollTop, tab: TABS.index, peek: flowPeekAt(pos), paper };
    const keys = Object.keys(all);
    keys.slice(0, Math.max(0, keys.length - 40)).forEach((key) => delete all[key]);
    localStorage.setItem('studio.where', JSON.stringify(all));
  }, 400);
}

function flowReading() {
  const { view, state } = FLOW.editor;
  const scroll = $('#scroll');
  const box = scroll.getBoundingClientRect();
  const y = (pos) => view.coordsAtPos(pos).top - box.top;
  try {
    const caret = state.selection.from;
    if (y(caret) > 0 && y(caret) < box.height) return { pos: caret, y: y(caret) };
    const sheet = view.dom.getBoundingClientRect();
    const seen = view.posAtCoords({ left: sheet.left + sheet.width / 2, top: flowViewLine(scroll) });
    return seen && { pos: seen.pos, y: y(seen.pos) };
  } catch (error) {
    return null;
  }
}

function flowReadBack(reading) {
  const now = flowSpotY(reading.pos);
  if (now !== null && Math.abs(now - reading.y) > 0.5) $('#scroll').scrollTop += now - reading.y;
}

function flowSpotY(pos) {
  try {
    return FLOW.editor.view.coordsAtPos(Math.min(pos, FLOW.editor.state.doc.content.size)).top - $('#scroll').getBoundingClientRect().top;
  } catch (error) {
    return null;
  }
}

function flowResume(held = null) {
  const saved = held || (S.path && flowWhereAll()[S.path]);
  const size = FLOW.editor.state.doc.content.size;
  if (!saved || !(saved.pos > 0 && saved.pos < size)) return held ? null : flowFocusStart();
  FLOW.resuming = true;
  const essay = S.path;
  const place = () => {
    if (S.path !== essay) {
      FLOW.resuming = false;
      return;
    }
    const shape = new DOMMatrix(getComputedStyle($('#scroll')).transform);
    if (shape.b || shape.c || !(shape.d > 0)) {
      setTimeout(() => FLOW.resuming && place(), 120);
      return;
    }
    if (shape.d !== 1) setTimeout(() => FLOW.resuming && place(), 120);
    try {
      if (!held) FLOW.editor.chain().setTextSelection(Math.min(saved.pos, FLOW.editor.state.doc.content.size - 1)).focus(null, { scrollIntoView: false }).run();
      const scroll = $('#scroll');
      const at = held ? Math.min(held.pos, FLOW.editor.state.doc.content.size) : FLOW.editor.state.selection.from;
      if (saved.y === null || saved.y === undefined) scroll.scrollTop = saved.top || 0;
      else scroll.scrollTop += (FLOW.editor.view.coordsAtPos(at).top - scroll.getBoundingClientRect().top) / shape.d - saved.y;
    } catch (error) {
      if (!held) flowFocusStart();
    }
  };
  const stop = () => {
    FLOW.resuming = false;
    if (FLOW.replace === place) FLOW.replace = null;
    ['wheel', 'mousedown', 'keydown', 'touchstart', 'beforeinput', 'paste', 'compositionstart'].forEach((name) => window.removeEventListener(name, stop, true));
  };
  ['wheel', 'mousedown', 'keydown', 'touchstart', 'beforeinput', 'paste', 'compositionstart'].forEach((name) => window.addEventListener(name, stop, true));
  FLOW.replace = place;
  place();
  if (!held) window.dispatchEvent(new Event('flow-placed'));
  [300, 1200, 2600].forEach((wait) => setTimeout(() => FLOW.resuming && place(), wait));
  setTimeout(stop, 2800);
}

function flowFocusStart() {
  let target = null;
  FLOW.editor.state.doc.descendants((node, pos) => {
    if (target !== null) return false;
    if (node.isTextblock) {
      target = pos + node.content.size + 1;
      return false;
    }
    return true;
  });
  const { doc } = FLOW.editor.state;
  if (target !== null && target === doc.content.size - 1 && doc.lastChild.type.name === 'heading') {
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.insert(doc.content.size, FLOW.editor.schema.nodes.paragraph.create()).setMeta('addToHistory', false));
    target += 2;
  }
  if (target === null) FLOW.editor.commands.focus('end', { scrollIntoView: false });
  else FLOW.editor.chain().setTextSelection(target).focus(null, { scrollIntoView: false }).run();
  const scroll = $('#scroll');
  scroll.scrollTop = 0;
  const start = FLOW.editor.state.selection.from;
  const essay = S.path;
  let active = true;
  let mine = scroll.scrollTop;
  const place = () => {
    if (!active || S.path !== essay || FLOW.editor.state.selection.from !== start) return;
    if (getComputedStyle(scroll).transform !== 'none') {
      setTimeout(place, 120);
      return;
    }
    if (Math.abs(scroll.scrollTop - mine) > 2) {
      active = false;
      return;
    }
    try {
      const at = FLOW.editor.view.coordsAtPos(start).top;
      const bar = document.getElementById('fbar');
      scroll.scrollTop = scrollAt(scroll, at) - 170 - (bar && bar.dataset.floating ? 46 : 0);
    } catch (error) {
      scroll.scrollTop = 0;
    }
    mine = scroll.scrollTop;
  };
  const stop = () => {
    active = false;
    if (FLOW.replace === place) FLOW.replace = null;
    ['wheel', 'mousedown', 'keydown', 'touchstart', 'beforeinput', 'paste', 'compositionstart'].forEach((name) => window.removeEventListener(name, stop, true));
  };
  ['wheel', 'mousedown', 'keydown', 'touchstart', 'beforeinput', 'paste', 'compositionstart'].forEach((name) => window.addEventListener(name, stop, true));
  FLOW.replace = place;
  setTimeout(() => {
    place();
    window.dispatchEvent(new Event('flow-placed'));
  }, 0);
  [300, 1200, 2600].forEach((wait) => setTimeout(place, wait));
  setTimeout(stop, 2800);
}

const TOUCH_SIDE = matchMedia('(pointer: coarse)');

TOUCH_SIDE.addEventListener('change', () => FLOW.zoomer && flowZoomSay(flowZoom()));

function flowSideFits(side) {
  const scroll = $('#scroll');
  const width = scroll && scroll.clientWidth ? scroll.clientWidth : innerWidth;
  const page = typeof S !== 'undefined' && S.pages && S.pages.length ? S.pages[0].w : 595;
  return (width - 90 - side) / page >= 0.75 * (96 / 72) - 0.001;
}

function flowSideRoom() {
  const root = document.documentElement;
  const touch = TOUCH_SIDE.matches && !root.classList.contains('phone');
  const ui = (typeof UI !== 'undefined' && UI.size) || 1;
  const sheet = touch && !flowSideFits(350 * ui);
  const float = touch && !flowSideFits(260);
  if (root.classList.contains('side-sheet') !== sheet) root.classList.toggle('side-sheet', sheet);
  if (root.classList.contains('notes-float') !== float) {
    root.classList.toggle('notes-float', float);
    if (typeof notesPlaceSoon === 'function') notesPlaceSoon();
  }
}

const ROOM = { gap: 24, edge: 45, bar: 16, rail: 266, least: 436, left: 0, right: 0, wide: 0, timer: 0, growing: 0, tucked: false, was: { left: 0, right: 0 } };

function flowSideEdge(node, side) {
  if (!node || node.hidden || node.classList.contains('leaving')) return 0;
  const ui = (typeof UI !== 'undefined' && UI.size) || 1;
  const scroll = $('#scroll');
  const track = side === 'right' && scroll ? scroll.offsetWidth - scroll.clientWidth : 0;
  return ((parseFloat(getComputedStyle(node)[side]) || 0) + node.offsetWidth) * ui + ROOM.gap - track;
}

function flowSides() {
  flowSideRoom();
  const root = document.documentElement.classList;
  if (root.contains('phone')) return { left: 0, right: 0, rail: false };
  const check = flowSideEdge(document.getElementById('checkSheet'), 'right');
  const right = check || (root.contains('side-sheet') ? 0 : flowSideEdge($('#panel'), 'right'));
  const notes = Boolean(FLOW.hadNotes || FLOW.notes?.length) && !root.contains('notes-float') && !root.contains('focus-mode');
  return { left: flowSideEdge($('#outline'), 'left'), right, rail: notes && !right };
}

function flowSideWidth(notes = true) {
  const sides = flowSides();
  return sides.left + sides.right + (notes && sides.rail ? ROOM.rail : 0);
}

function outlineWanted() {
  return localStorage.getItem('studio.outline') === '1' && !ROOM.tucked;
}

function sidePanelsClose() {
  if (typeof CHECK !== 'undefined' && CHECK.open && typeof checkClose === 'function') checkClose();
  if (S.settingsOpen && typeof closeSettings === 'function') closeSettings();
  if (!shut($('#panel'))) closePanel();
}

function flowMakeRoom(sides, width) {
  const was = ROOM.was;
  ROOM.was = { left: sides.left, right: sides.right };
  if (sides.left && sides.right && width - sides.left - sides.right < ROOM.least) {
    if (was.right) {
      if (!was.left) setTimeout(sidePanelsClose, 0);
      return sides;
    }
    ROOM.tucked = true;
    renderOutline();
    return { ...sides, left: 0 };
  }
  if (ROOM.tucked && was.right && !sides.right) {
    ROOM.tucked = false;
    renderOutline();
    return flowSides();
  }
  return sides;
}

function flowRoom(glide = false) {
  const scroll = $('#scroll');
  if (!FLOW.on || !FLOW.zoomer || !scroll || !scroll.clientWidth) return;
  const width = scroll.clientWidth;
  const sides = glide ? flowMakeRoom(flowSides(), width) : flowSides();
  const scale = S.zoom === 'fit' ? flowFitScale() : typeof S.zoom === 'number' ? S.zoom : S.scale;
  const page = (FLOW.zoomer.offsetWidth * scale) / FLOW_L;
  const right = sides.right || (sides.rail ? (ROOM.rail * scale) / FLOW_L : 0);
  const free = width - page;
  let padLeft = sides.left;
  let padRight = right;
  const fits = sides.left + right <= free;
  if (fits) {
    const shift = 2 * Math.max(sides.left, Math.min(free / 2, free - right)) - free;
    padLeft = Math.max(0, shift);
    padRight = Math.max(0, -shift);
  }
  const middle = (padLeft + width - padRight) / 2;
  const reach = (edge) => (edge ? edge - ROOM.gap + ROOM.bar : 20);
  const wide = 2 * Math.min(middle - reach(sides.left), width - reach(sides.right) - middle);
  const next = { left: Math.round(padLeft * 2) / 2, right: Math.round(padRight * 2) / 2, wide: Math.floor(wide) };
  if (FLOW.bar) FLOW.bar.classList.toggle('fits', fits && page <= width - 40);
  if (next.left === ROOM.left && next.right === ROOM.right && next.wide === ROOM.wide) return;
  const root = document.documentElement;
  if (glide && !(typeof motionCalm === 'function' && motionCalm())) {
    root.classList.add('room-glide');
    clearTimeout(ROOM.timer);
    ROOM.timer = setTimeout(() => root.classList.remove('room-glide'), 380);
    if (next.wide > ROOM.wide) ROOM.growing = performance.now() + 300;
  }
  [FLOW.root, FLOW.bar].filter(Boolean).forEach((node) => {
    node.style.setProperty('--pad-l', `${next.left}px`);
    node.style.setProperty('--pad-r', `${next.right}px`);
  });
  if (FLOW.bar) FLOW.bar.style.setProperty('--bar-room', `${next.wide}px`);
  Object.assign(ROOM, next);
  if (FLOW.bar) flowFitBar(FLOW.bar);
}

function flowOpenFit() {
  FLOW.openFit = false;
  const again = () => requestAnimationFrame(() => FLOW.on && FLOW.pageInfo && flowFitPages());
  again();
  const images = FLOW.root ? [...FLOW.root.querySelectorAll('img')] : [];
  Promise.all(images.map((img) => (img.decode ? img.decode().catch(() => 0) : 0))).then(again);
  [350, 900, 1800].forEach((wait) => setTimeout(again, wait));
}

function zoomRound(scale) {
  const percent = Math.floor((scale / (96 / 72)) * 100 / 5 + 0.02) * 5;
  return (percent / 100) * (96 / 72);
}

function flowFitScale() {
  const page = S.pages.length ? S.pages[0] : { w: /letter/i.test(String((S.settings || {}).paper || '')) ? 612 : 595 };
  const scroll = $('#scroll');
  const sides = flowSides();
  const room = scroll.clientWidth - Math.max(ROOM.edge, sides.left) - (sides.rail ? 0 : Math.max(ROOM.edge, sides.right));
  return Math.max(0.45, Math.min(1.6, zoomRound(room / (page.w + (sides.rail ? ROOM.rail / FLOW_L : 0)))));
}

function flowWanted() {
  return localStorage.getItem('studio.view') !== 'pages';
}

function findPressed(replace) {
  const cover = coverTop();
  if (cover) {
    const field = cover.querySelector('input[type="search"], .cmd-input');
    if (field) field.select();
  } else if (document.documentElement.classList.contains('home')) {
    if (S.startState && !$('#start').classList.contains('home-first')) {
      S.showAll = true;
      homeFind('');
    }
  } else if (!S.name || (typeof HIST !== 'undefined' && HIST.root)) return;
  else if (typeof thinkOn === 'function' && thinkOn()) cmdOpen();
  else flowFindHere(replace);
}

function flowNearPages(result) {
  const { view } = FLOW.editor;
  const scroll = $('#scroll').getBoundingClientRect();
  const entries = FLOW.map.filter(Boolean);
  const reach = (y) => {
    let low = 0;
    let high = entries.length - 1;
    while (low < high) {
      const middle = (low + high) >> 1;
      const dom = view.nodeDOM(entries[middle].offset);
      if (dom && dom.getBoundingClientRect && dom.getBoundingClientRect().bottom < y) low = middle + 1;
      else high = middle;
    }
    return low;
  };
  const first = reach(scroll.top - scroll.height);
  const starts = new Set(entries.slice(first, reach(scroll.bottom + scroll.height) + 1).map((entry) => entry.start));
  const pages = new Set(result.ranges.filter((range) => starts.has(range.start)).flatMap((range) => (result.regions[String(range.id)] || []).map((rect) => rect.page)));
  if (!first && pages.size) for (let page = Math.min(...pages) - 1; page >= 0; page -= 1) pages.add(page);
  return [...pages].filter((page) => page < result.pages.length).sort((a, b) => a - b);
}

function flowHook() {
  flowPaletteActions();
  document.addEventListener('selectionchange', () => FLOW.on && flowRemember());
  $('#scroll').addEventListener('scroll', () => FLOW.on && flowRemember(), { passive: true });
  const baseLoad = load;
  load = function (state) {
    FLOW.loading = true;
    try {
      baseLoad(state);
    } finally {
      FLOW.loading = false;
    }
    if (!state.open) {
      flowQuiet(true);
      if (FLOW.root) {
        FLOW.root.hidden = true;
        FLOW.bar.hidden = true;
        document.documentElement.classList.remove('flow-mode');
      }
      return;
    }
    flowMount();
    FLOW.root.classList.remove('kept');
    flowQuiet(false);
    flowHoldStart();
    clearTimeout(FLOW.rememberTimer);
    FLOW.placing = true;
    FLOW.lastSource = null;
    FLOW.crops = new Map();
    FLOW.lastRects = null;
    FLOW.pageInfo = null;
    FLOW.gaps = null;
    FLOW.paintSign = null;
    FLOW.pageSign = null;
    FLOW.openFit = TOUCH_SIDE.matches;
    if (FLOW.marks) FLOW.marks.replaceChildren();
    if (FLOW.sheet) FLOW.sheet.classList.remove('paged');
    if (FLOW.front) FLOW.front.replaceChildren();
    S.lastSent = undefined;
    tabsPick();
    const repaired = flowFixNested(S.source);
    const fixing = repaired !== S.source;
    if (fixing) S.source = repaired;
    flowLoad();
    if (fixing) setTimeout(() => schedule(300), 400);
    flowNotesLoad();
    FLOW.noteOn = null;
    flowShow(flowWanted());
    if (FLOW.on) layout();
    flowFindSend({ from: 0 });
    flowNotesRefresh();
    flowHush(true);
    setTimeout(() => {
      flowHush(false);
      FLOW.settlingInput = true;
      FLOW.placing = false;
      if (FLOW.on) flowResume();
      requestAnimationFrame(() => requestAnimationFrame(() => {
        if (FLOW.editor && FLOW.editor.view.hasFocus()) FLOW.editor.view.dispatch(FLOW.editor.state.tr.setSelection(FLOW.editor.state.selection).setMeta('addToHistory', false));
        FLOW.settlingInput = false;
        flowTypeHeld();
      }));
    }, 60);
  };
  const baseApply = applyResult;
  applyResult = async function (result, sent) {
    const bare = !S.pages.length;
    const put = await baseApply(result, sent);
    if (put === null) return null;
    const late = put === false;
    if (!late && !result.fatal && result.pages && result.pages.length) S.lastSent = sent;
    if (FLOW.on) {
      flowPull();
      const reading = bare && !late && !FLOW.holding && !FLOW.resuming ? flowReading() : null;
      if (!late) flowAfterRender(sent);
      if (reading) flowReadBack(reading);
      else if (FLOW.resuming && FLOW.replace) FLOW.replace();
      if (FLOW.openFit && FLOW.pageInfo) flowOpenFit();
    }
    if (FLOW.holding) flowHoldSettle(result);
  };
  const baseNear = shotsNear;
  shotsNear = function (result) {
    if (!FLOW.on || !FLOW.editor || !result.regions) return baseNear(result);
    const near = flowNearPages(result);
    return near.length ? near : baseNear(result);
  };
  const baseInsert = insertTemplate;
  insertTemplate = function (template) {
    if (FLOW.on) return flowInsertTemplate(template);
    return baseInsert(template);
  };
  const baseCommit = commitPanel;
  commitPanel = function (delay) {
    baseCommit(delay);
    if (FLOW.on) flowPull();
  };
  const baseSchedule = schedule;
  schedule = function (delay) {
    baseSchedule(delay);
    if (FLOW.on && !FLOW.loading && S.source !== FLOW.lastSource) flowPull();
  };
  const baseScroll = scrollToRange;
  scrollToRange = function (range) {
    if (!FLOW.on) return baseScroll(range);
    if (FLOW.header.length && range.start <= FLOW.header.length) {
      openSettings('essay');
      return;
    }
    tabsShowLine(range.start);
    const entries = FLOW.map.filter(Boolean);
    const entry = entries.find((item) => item.start <= range.start && range.start <= item.end) || entries.find((item) => item.start >= range.start) || entries[entries.length - 1];
    if (!entry) return;
    if (entry.kind && !['paragraph', 'heading', 'bulletList', 'orderedList', 'blockquote', 'callout'].includes(entry.kind)) {
      const dom = FLOW.editor.view.nodeDOM(entry.offset);
      const scroll = $('#scroll');
      if (dom) glideScroll(scroll, scrollAt(scroll, dom.getBoundingClientRect().top) - 140);
      FLOW.editor.chain().setNodeSelection(entry.offset).run();
      if (dom) {
        dom.classList.add('flow-new');
        setTimeout(() => dom.classList.remove('flow-new'), 1200);
      }
      return;
    }
    const dom = FLOW.editor.view.nodeDOM(entry.offset);
    if (!dom) return;
    const scroll = $('#scroll');
    glideScroll(scroll, scrollAt(scroll, dom.getBoundingClientRect().top) - 140, dom);
    FLOW.editor.chain().setTextSelection(entry.offset + 1).focus(null, { scrollIntoView: false }).run();
  };
  const baseExitPage = cvExitPage;
  cvExitPage = function () {
    baseExitPage();
    if (FLOW.backToWrite) {
      FLOW.backToWrite = false;
      flowShow(true);
    }
  };
  const baseSelect = select;
  select = function (range) {
    if (FLOW.on || !range || ['blank', 'design'].includes(range.kind) || (typeof CV !== 'undefined' && CV.mode)) return baseSelect(range);
    if ((FLOW.previewClicks || 0) < 2 || Date.now() - (FLOW.previewAt || 0) > 800) return;
    const texty = TEXT_KINDS.has(range.kind) || (typeof isRichText === 'function' && isRichText(range)) || (typeof isProse === 'function' && isProse(range));
    const start = range.start;
    flowShow(true);
    requestAnimationFrame(() => scrollToRange(texty ? { start, end: start, kind: 'para' } : range));
  };
  $('#pages').addEventListener('mousedown', (event) => {
    FLOW.previewClicks = event.detail;
    FLOW.previewAt = Date.now();
    if (event.button !== 0 || (S.edit && S.edit.ta && S.edit.ta.contains && S.edit.ta.contains(event.target))) return;
    S.clickAt = { x: event.clientX, y: event.clientY, t: Date.now() };
  }, true);
  const basePosition = positionSheet;
  positionSheet = function () {
    if (!FLOW.on) return basePosition();
    if (!SHEET.root || !SHEET.range) return;
    const host = flowDomFor(SHEET.range.uid);
    if (!host) return;
    if (SHEET.root.parentNode !== host) host.append(SHEET.root);
    host.classList.toggle('sheeting', SHEET.mode !== 'below');
    SHEET.root.style.left = '';
    SHEET.root.style.top = '';
    SHEET.root.style.width = '';
    SHEET.root.style.minHeight = '';
    SHEET.root.style.fontFamily = docFont();
    SHEET.root.style.fontSize = `${(parseFloat(S.settings['font-size']) || 12) * 0.92 * FLOW_L}px`;
    SHEET.root.style.setProperty('--pt', `${FLOW_L}px`);
    SHEET.root.style.setProperty('--doc-zoom', flowZoom());
    if (typeof sheetCaption === 'function') sheetCaption();
    flowSheetBarSide();
    if (!SHEET.root.dataset.shown) {
      SHEET.root.dataset.shown = '1';
      const root = SHEET.root;
      [60, 380, 760].forEach((wait) => setTimeout(() => flowSheetIntoView(root), wait));
    }
  };
  const baseCloseSheet = closeSheet;
  closeSheet = function () {
    const uid = SHEET.range && SHEET.range.uid;
    const active = document.activeElement;
    const inside = Boolean(SHEET.root && (!active || active === document.body || SHEET.root.contains(active)));
    baseCloseSheet();
    if (FLOW.root) FLOW.root.querySelectorAll('.fb.sheeting').forEach((node) => node.classList.remove('sheeting'));
    if (!FLOW.on || !FLOW.editor || !uid || !inside) return;
    let at = null;
    FLOW.editor.state.doc.forEach((node, offset) => {
      if (at === null && node.attrs.uid === uid) at = offset;
    });
    if (at !== null) FLOW.editor.chain().setNodeSelection(at).focus(null, { scrollIntoView: false }).run();
  };
  const pageTour = TOUR_STEPS.slice();
  const baseTour = startTour;
  startTour = function (again = false) {
    TOUR_STEPS.splice(0, TOUR_STEPS.length, ...(FLOW.on ? FLOW_TOUR.filter((step) => !step.needs || step.needs()) : pageTour));
    return baseTour(again);
  };
  const baseOutline = renderOutline;
  renderOutline = function () {
    if (FLOW.on && FLOW.editor) return flowOutline();
    return baseOutline();
  };
  let outlineTimer = 0;
  FLOW.outlineSoon = () => {
    clearTimeout(outlineTimer);
    outlineTimer = setTimeout(() => FLOW.on && flowOutline(), 400);
  };
  ['pointerdown', 'keydown', 'wheel', 'touchmove'].forEach((name) => document.addEventListener(name, () => {
    FLOW.outlineGoal = null;
  }, { capture: true, passive: true }));
  $('#scroll').addEventListener('scroll', () => {
    FLOW.scrolledAt = Date.now();
    if (typeof SHEET !== 'undefined' && SHEET.root) requestAnimationFrame(flowSheetBarSide);
    if (FLOW.on) requestAnimationFrame(flowOutlineActive);
    if (FLOW.on) flowDuckSoon();
    if (FLOW.popFollow) requestAnimationFrame(flowPopFollow);
  }, { passive: true });
  const baseHeadings = headingList;
  headingList = function () {
    if (!FLOW.on || !FLOW.editor) return baseHeadings();
    const out = [];
    FLOW.editor.state.doc.forEach((node, offset) => {
      if (node.type.name !== 'heading') return;
      const entry = FLOW.map.find((item) => item && item.offset === offset);
      if (entry) out.push({ level: node.attrs.level, text: node.textContent, range: flowRangeFor(entry) });
    });
    return out;
  };
  const baseLayout = layout;
  layout = function () {
    if (FLOW.on) {
      S.scale = S.zoom === 'fit' ? flowFitScale() : S.zoom === 'page' ? pageScale() : S.zoom;
      if (zoomPick) zoomSay(`${Math.round((S.scale / (96 / 72)) * 100)}%`);
      flowZoomBox();
      if (!FLOW.styled) {
        FLOW.styled = true;
        flowStyle();
      }
      return;
    }
    baseLayout();
  };
  const zoomAt = (scale, x, y, anchor = null) => {
    const scroll = $('#scroll');
    const before = FLOW.zoomer.getBoundingClientRect();
    const old = flowZoom();
    const lx = anchor ? anchor.lx : (x - before.left) / old;
    const ly = anchor ? anchor.ly : (y - before.top) / old;
    S.zoom = scale;
    S.scale = scale;
    flowZoomBox();
    const after = FLOW.zoomer.getBoundingClientRect();
    const now = flowZoom();
    scroll.scrollLeft += after.left + lx * now - x;
    scroll.scrollTop += after.top + ly * now - y;
    if (zoomPick) zoomSay(`${Math.round((scale / PX) * 100)}%`);
    clearTimeout(FLOW.sharpTimer);
    FLOW.sharpTimer = setTimeout(async () => {
      const dpi = S.dpi;
      await sharpen();
      if (S.dpi === dpi || !FLOW.on) return;
      FLOW.paintSign = null;
      flowPaintPages();
      FLOW.root.querySelectorAll('.fb').forEach((dom) => dom.flowRepaint && dom.flowRepaint());
      FLOW.front.querySelectorAll('img').forEach((img, index) => {
        const { url } = S.pages[index] || {};
        if (url && img.getAttribute('src') !== url) shotShow(img, url, () => (img.src = url));
      });
    }, 400);
  };
  const holdAt = (x, y) => {
    const box = FLOW.zoomer.getBoundingClientRect();
    return { x, y, lx: (x - box.left) / flowZoom(), ly: (y - box.top) / flowZoom() };
  };
  const glideTo = (target, hold, ms, done = null) => {
    cancelAnimationFrame(FLOW.zoomAnim);
    cancelAnimationFrame(FLOW.fitAnim);
    const from = S.scale || PX;
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    FLOW.glide = { target };
    let start = 0;
    const tick = (time) => {
      if (!start) start = time - 16;
      const t = still ? 1 : Math.min(1, (time - start) / ms);
      const ease = 1 - Math.pow(1 - t, 3);
      zoomAt(t < 1 ? from + (target - from) * ease : target, hold.x, hold.y, hold);
      if (t < 1) FLOW.zoomAnim = requestAnimationFrame(tick);
      else {
        FLOW.glide = null;
        if (done) done();
      }
    };
    FLOW.zoomAnim = requestAnimationFrame(tick);
  };
  const basePinch = pinchWheel;
  pinchWheel = function (event) {
    if (!FLOW.on || !FLOW.zoomer) return basePinch(event);
    FLOW.sideMemo = null;
    FLOW.fitRun = null;
    if (!FLOW.pinch && wheelNotch(event)) {
      const base = FLOW.glide ? FLOW.glide.target : S.scale || PX;
      glideTo(Math.max(0.25 * PX, Math.min(4 * PX, base * Math.exp(wheelZoomStep(event)))), holdAt(event.clientX, event.clientY), 240);
      return;
    }
    cancelAnimationFrame(FLOW.zoomAnim);
    cancelAnimationFrame(FLOW.fitAnim);
    FLOW.glide = null;
    const held = FLOW.pinchHold;
    const box = FLOW.zoomer.getBoundingClientRect();
    const near = held && Math.abs(held.x - event.clientX) < 4 && Math.abs(held.y - event.clientY) < 4;
    FLOW.pinchHold = near ? held : { x: event.clientX, y: event.clientY, lx: (event.clientX - box.left) / flowZoom(), ly: (event.clientY - box.top) / flowZoom() };
    const pending = FLOW.pinch || (FLOW.pinch = { step: 0, frame: 0 });
    pending.step += wheelZoomStep(event);
    FLOW.zoomer.style.willChange = 'transform';
    if (!pending.frame) {
      pending.frame = requestAnimationFrame(() => {
        FLOW.pinch = null;
        const hold = FLOW.pinchHold;
        if (!FLOW.zoomer || !hold) return;
        zoomAt(Math.max(0.25 * PX, Math.min(4 * PX, (S.scale || PX) * Math.exp(pending.step))), hold.x, hold.y, hold);
      });
    }
    clearTimeout(FLOW.pinchEnd);
    FLOW.pinchEnd = setTimeout(() => {
      FLOW.pinchHold = null;
      if (FLOW.zoomer) FLOW.zoomer.style.willChange = '';
    }, 150);
  };
  const baseSetZoom = setZoom;
  setZoom = function (value) {
    if (!FLOW.on || !FLOW.zoomer) return baseSetZoom(value);
    FLOW.sideMemo = null;
    FLOW.fitRun = null;
    const scroll = $('#scroll');
    const box = scroll.getBoundingClientRect();
    const to = value === 'fit' ? flowFitScale() : value === 'page' ? pageScale() : value;
    glideTo(to, holdAt(box.left + box.width / 2, box.top + box.height / 2), 260, () => {
      S.zoom = value;
      if (FLOW.editor) FLOW.editor.commands.focus(null, { scrollIntoView: false });
    });
  };
  let sideTimer = 0;
  const sideChanged = () => {
    if (FLOW.bar) flowFitBar(FLOW.bar);
    clearTimeout(sideTimer);
    sideTimer = setTimeout(() => {
      if (FLOW.on && S.zoom === 'fit') layout();
      if (Number.isFinite(flowPanelFloor())) [0, 320].forEach((wait) => setTimeout(flowPanelReveal, wait));
    }, 60);
  };
  const sides = new MutationObserver(sideChanged);
  ['#outline', '#panel'].forEach((selector) => {
    const node = $(selector);
    if (node) sides.observe(node, { attributes: true, attributeFilter: ['hidden', 'class'] });
  });
  new MutationObserver((records) => {
    if (!records.some((record) => [...record.addedNodes, ...record.removedNodes].some((node) => node.id === 'checkSheet'))) return;
    const sheet = document.getElementById('checkSheet');
    if (sheet) sides.observe(sheet, { attributes: true, attributeFilter: ['hidden', 'class'] });
    sideChanged();
  }).observe(document.body, { childList: true });
  FLOW.sideChanged = sideChanged;
  const baseHome = goHome;
  goHome = async function () {
    flowQuiet(true);
    flowSlashClose();
    flowPopClose();
    flowFindHide();
    const calm = motionCalm();
    if (calm) {
      await baseHome();
      if (S.name) return flowQuiet(false);
    }
    if (FLOW.root) {
      FLOW.root.hidden = true;
      FLOW.bar.hidden = true;
    }
    document.documentElement.classList.remove('flow-mode');
    if (!calm) return baseHome();
  };
  let markTimer = 0;
  FLOW_HOOKED = true;
  document.addEventListener('keydown', (event) => {
    const open = S.name && !document.documentElement.classList.contains('home');
    const mod = event.ctrlKey || event.metaKey;
    if (mod && event.shiftKey && event.key.toLowerCase() === 'p' && open) {
      event.preventDefault();
      event.stopPropagation();
      flowTurnBack();
    } else if (mod && !event.shiftKey && !event.altKey && ['p', 'e'].includes(event.key.toLowerCase())) {
      event.preventDefault();
      if (!open || event.repeat) return;
      event.stopPropagation();
      exportPdf();
    } else if (mod && !event.shiftKey && !event.altKey && ['f', 'h'].includes(event.key.toLowerCase())) {
      event.preventDefault();
      event.stopPropagation();
      if (!event.repeat) findPressed(event.key.toLowerCase() === 'h');
    } else if (mod && !event.shiftKey && !event.altKey && event.key.toLowerCase() === 'w' && open) {
      event.preventDefault();
      event.stopPropagation();
      if (!event.repeat && !coverTop()) goHome();
    } else if (mod && event.shiftKey && event.key.toLowerCase() === 'f' && open) {
      event.preventDefault();
      event.stopPropagation();
      flowFocusMode();
    } else if (mod && !event.shiftKey && event.key === '/') {
      event.preventDefault();
      event.stopPropagation();
      flowShortcuts();
    } else if (mod && !event.altKey && open && ['=', '+', '-', '0'].includes(event.key) && typeof zoomStep === 'function') {
      event.preventDefault();
      event.stopPropagation();
      if (event.key === '0') setZoom('fit');
      else zoomStep(event.key === '-' ? -1 : 1);
      if (FLOW.on) FLOW.editor.commands.focus(null, { scrollIntoView: false });
    } else if (event.key === 'Escape' && document.querySelector('#keysSheet:not(.leaving), #statsSheet:not(.leaving)')) {
      event.preventDefault();
      event.stopPropagation();
      conceal(document.querySelector('#statsSheet:not(.leaving)') || document.querySelector('#keysSheet:not(.leaving)'), true);
    } else if (event.key === 'Escape' && document.documentElement.classList.contains('focus-mode') && !FLOW.slash && !FLOW.pop) {
      event.preventDefault();
      event.stopPropagation();
      flowFocusMode(false);
    }
  }, true);
  const baseItems = cmdItems;
  cmdItems = function () {
    const items = baseItems();
    const open = Boolean(S.name) && !document.documentElement.classList.contains('home');
    const add = (label, group, run, words, iconName) => items.unshift({ label, group, run, words: `${label} ${group} ${words}`.toLowerCase(), icon: iconName });
    const fold = (...args) => items.push(cmdFamily(...args));
    fold('Motion', 'Look', 'effects animation performance speed slow fast device laptop blur lag smooth battery', 'gauge', () => (motionLevels().auto ? 'auto' : motionLevels().level), [['Auto', 'auto'], ['Heavy', 'heavy', 'full'], ['Medium', 'medium'], ['Light', 'light', 'lite']].map(([name, value, more]) => [name, value, () => motionLevelSet(value), more]));
    add('Keyboard shortcuts', 'Help', flowShortcuts, 'keys hotkeys help', 'keyboard');
    if (typeof whatsNew === 'function') add("What's new", 'Help', () => whatsNew(true), 'update version release changes', 'news');
    if (typeof helpOpen === 'function') add('Help', 'Help', helpOpen, 'questions faq how support guide f1', 'info');
    if (open && typeof saveAsTemplate === 'function') add('Save as template', 'Document', saveAsTemplate, 'reuse my own starter layout', 'copy');
    if (open) {
      add('Find and replace', 'Edit', () => flowFindHere(true), 'search replace swap ctrl h', 'search');
      add('Focus mode', 'View', () => flowFocusMode(), 'zen distraction free typewriter', 'eye');
      if (typeof quizCanConvert === 'function' && quizCanConvert()) add('Turn selection into questions', 'Edit', () => quizFromSelection(), 'quiz worksheet convert mcq multiple choice exam answers', 'quiz');
      if (typeof spellOn === 'function' && spellOn() && spellLang() === 'en') fold('Spelling', 'Edit', 'spell check english dictionary language', 'check', spellMode, [['Automatic', 'auto'], ['British', 'en-GB', 'uk'], ['American', 'en-US', 'us']].map(([name, value, more]) => [name, value, () => spellPick(value), more]));
      add(`Turn -> into arrows: ${flowSmartOn() ? 'On' : 'Off'}`, 'Edit', () => flowSmartToggle(), 'smart symbols auto correct substitution arrows dashes quotes fractions typography typing', 'textIcon');
      add(FLOW.on ? 'Print view' : 'Back to editing', 'View', () => flowShow(!FLOW.on), 'print preview pages view layout exact pdf image', 'page');
    }
    return items;
  };
  window.addEventListener('resize', () => {
    clearTimeout(markTimer);
    markTimer = setTimeout(() => FLOW.on && flowMarkers(), 120);
  });
  const dock = $('#dock');
  if (dock) {
    const toggle = h('button', { id: 'viewBtn', class: 'pill soft', type: 'button' });
    toggle.addEventListener('click', flowTurnBack);
    dock.insertBefore(toggle, dock.querySelector('.sep'));
    flowPaintToggle();
  }
}

let FLOW_HOOKED = false;
flowHook();

function flowPanelFloor() {
  const panel = $('#panel');
  if (!document.documentElement.classList.contains('side-sheet') || !panel || panel.hidden || panel.classList.contains('leaving')) return Infinity;
  return innerHeight - ((typeof UI !== 'undefined' && UI.kb) || 0) - panel.getBoundingClientRect().height;
}

function flowPanelReveal() {
  const floor = flowPanelFloor() - 16;
  if (!Number.isFinite(floor) || !FLOW.on || !FLOW.editor || (typeof SHEET !== 'undefined' && SHEET.root)) return;
  const sel = FLOW.editor.state.selection;
  const dom = sel.node ? FLOW.editor.view.nodeDOM(sel.from) : null;
  if (!dom || !dom.getBoundingClientRect) return;
  const scroll = $('#scroll');
  const bar = document.getElementById('fbar');
  const top = (bar && bar.getClientRects().length ? bar.getBoundingClientRect().bottom : scroll.getBoundingClientRect().top) + 16;
  const box = dom.getBoundingClientRect();
  const shift = box.top < top ? box.top - top : box.bottom > floor ? Math.min(box.top - top, box.bottom - floor) : 0;
  if (Math.abs(shift) < 2) return;
  scroll.scrollBy({ top: shift / scrollZoom(scroll), behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}

function flowSheetIntoView(root) {
  if (typeof SHEET === 'undefined' || SHEET.root !== root || !root.isConnected) return;
  const host = root.parentNode;
  const top = document.getElementById('fbar');
  const scroll = $('#scroll');
  if (!host || !top) return;
  const bar = root.querySelector('.sheet-bar');
  const barH = bar && SHEET.mode !== 'below' && !root.classList.contains('bar-below') ? bar.getBoundingClientRect().height + 14 : 0;
  const want = top.getBoundingClientRect().bottom + barH + 16;
  const box = (SHEET.mode === 'below' ? root : host).getBoundingClientRect();
  const floor = Math.min(flowFloor(24), flowPanelFloor() - 24);
  if (box.top < want) scroll.scrollTop -= (want - box.top) / scrollZoom(scroll);
  else if (box.top > floor - 140) scroll.scrollTop += Math.min(box.top - want, box.bottom - floor) / scrollZoom(scroll);
  flowSheetBarSide();
}

function flowSheetBarSide() {
  if (typeof SHEET === 'undefined' || !SHEET.root || !SHEET.root.isConnected || SHEET.mode === 'below') return;
  const bar = SHEET.root.querySelector('.sheet-bar');
  const top = document.getElementById('fbar');
  if (!bar || !top) return;
  const limit = top.getBoundingClientRect().bottom + 8;
  const above = (parseFloat(SHEET.root.style.getPropertyValue('--sheet-above')) || 0) * flowZoom();
  const tall = bar.getBoundingClientRect().height;
  const box = SHEET.root.getBoundingClientRect();
  const room = box.top - above - tall - 12;
  const host = SHEET.root.parentNode;
  const lines = (node, last) => {
    if (!node || !node.getBoundingClientRect || !node.textContent.trim()) return null;
    const range = document.createRange();
    range.selectNodeContents(node);
    const rects = [...range.getClientRects()].filter((rect) => rect.width && rect.height);
    if (!rects.length) return null;
    return last ? Math.max(...rects.map((rect) => rect.bottom)) : Math.min(...rects.map((rect) => rect.top));
  };
  const zoom = flowZoom() || 1;
  const held = (parseFloat(host && host.dataset.sheetRoom) || 0) * zoom;
  const walk = (node, step, last) => {
    for (let i = 0; node && i < 6; i += 1, node = node[step]) {
      const found = lines(node, last);
      if (found !== null) return found;
    }
    return null;
  };
  const prev = walk(host && host.previousElementSibling, 'previousElementSibling', true);
  const next = walk(host && host.nextElementSibling, 'nextElementSibling', false);
  const natural = prev === null ? 10 : box.top - held - above - tall - prev - 3;
  const fitsBelow = next === null || box.bottom + 10 + tall + 3 <= next;
  let below = room < limit;
  let spare = 0;
  if (!below && natural < 2) {
    if (fitsBelow && !held) below = true;
    else spare = 6 - natural;
  }
  const offset = below ? 10 : spare ? 6 : Math.min(10, natural);
  bar.style.bottom = !below && offset < 10 ? `calc(100% + ${offset.toFixed(1)}px + var(--sheet-above, 0px))` : '';
  flowSheetRoom(host, spare / zoom);
  SHEET.root.classList.toggle('bar-below', below);
}

function flowSheetRoom(host, room) {
  if (!host || !host.style) return;
  const now = parseFloat(host.dataset.sheetRoom) || 0;
  if (Math.abs(now - room) < 0.5) return;
  const scroll = $('#scroll');
  const before = host.getBoundingClientRect().top;
  if (!room) {
    host.style.removeProperty('margin-top');
    delete host.dataset.sheetRoom;
  } else {
    host.style.transition = 'none';
    if (!now) {
      host.style.removeProperty('margin-top');
      host.dataset.sheetBase = getComputedStyle(host).marginTop;
    }
    host.dataset.sheetRoom = room.toFixed(1);
    host.style.marginTop = `calc(${host.dataset.sheetBase || '0px'} + ${room.toFixed(1)}px)`;
  }
  const moved = host.getBoundingClientRect().top - before;
  if (scroll && Math.abs(moved) > 0.1) scroll.scrollTop += moved;
  if (FLOW.roomFit) return;
  FLOW.roomFit = true;
  queueMicrotask(() => {
    FLOW.roomFit = false;
    if (FLOW.on && FLOW.pageInfo) flowFitGrown(host.isConnected ? host : null);
  });
}

function flowLeaveBlock(uid, dir) {
  if (!FLOW.editor) return false;
  let at = null;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (at === null && node.attrs.uid === uid) at = offset;
  });
  if (at === null) return false;
  closePanel();
  const { view } = FLOW.editor;
  const { doc } = view.state;
  const edge = dir > 0 ? at + doc.nodeAt(at).nodeSize : at;
  const $edge = doc.resolve(edge);
  const near = dir > 0 ? $edge.nodeAfter : $edge.nodeBefore;
  const sel = near && !near.isAtom ? TT.Selection.findFrom($edge, dir, true) : null;
  if (!sel) {
    flowAddLine(edge);
    return true;
  }
  view.dispatch(view.state.tr.setSelection(sel).scrollIntoView());
  view.focus();
  flowCaretStays();
  return true;
}

function flowCaretStays(tries = 4) {
  const scroll = document.getElementById('scroll');
  const at = FLOW.editor.state.selection.from;
  const settle = (left) => {
    if (!FLOW.editor || !FLOW.on || FLOW.editor.state.selection.from !== at) return;
    let spot = null;
    try {
      spot = FLOW.editor.view.coordsAtPos(at);
    } catch (error) {
      return;
    }
    const box = scroll.getBoundingClientRect();
    const pad = 96;
    if (spot.top < box.top + pad) glideScroll(scroll, scrollAt(scroll, spot.top) - pad);
    else if (spot.bottom > box.bottom - pad) glideScroll(scroll, scrollAt(scroll, spot.bottom - box.height) + pad);
    if (left > 0) setTimeout(() => settle(left - 1), 240);
  };
  setTimeout(() => settle(tries), 140);
}

document.addEventListener('beforeinput', (event) => {
  if (!FLOW.settlingInput || !FLOW.root || !FLOW.root.contains(event.target)) return;
  if (event.inputType === 'insertText' && event.data) FLOW.heldInput = (FLOW.heldInput || '') + event.data;
  event.preventDefault();
}, true);

function flowTypeHeld() {
  const text = FLOW.heldInput || '';
  FLOW.heldInput = '';
  if (!text || !FLOW.editor || !FLOW.editor.view.hasFocus()) return;
  const { view } = FLOW.editor;
  const { from, to } = view.state.selection;
  const plain = () => view.state.tr.insertText(text, from, to).scrollIntoView();
  if (!view.someProp('handleTextInput', (handle) => handle(view, from, to, text, plain))) view.dispatch(plain());
}

function flowHoldStart() {
  clearTimeout(FLOW.holdTimer);
  clearTimeout(FLOW.holdEarly);
  FLOW.holding = true;
  document.documentElement.classList.add('flow-holding');
  FLOW.holdTimer = setTimeout(flowHoldEnd, 15000);
  FLOW.holdEarly = setTimeout(flowHoldEarly, 250);
}

async function flowHoldEarly() {
  const path = S.path;
  if (!FLOW.holding || !FLOW.on || !FLOW.editor || S.pages.length) return;
  await Promise.race([document.fonts.ready, sleep(450)]);
  for (let wait = 0; wait < 900 && FLOW.holding && S.path === path && drawnAsked(); wait += 30) await sleep(30);
  if (!FLOW.holding || !FLOW.on || S.path !== path || S.pages.length) return;
  flowFrontWait();
  if (FLOW.resuming && FLOW.replace) FLOW.replace();
  flowHoldEnd();
}

async function flowHoldSettle(result) {
  const path = S.path;
  const done = result.fatal || !(result.pages && result.pages.length) || !FLOW.on || tabsPageless();
  if (!done && !(FLOW.lastRects && FLOW.pageInfo)) return;
  for (let round = 0; round < 3; round += 1) {
    const images = FLOW.root ? [...FLOW.root.querySelectorAll('img')] : [];
    await Promise.all([document.fonts.ready, ...images.map((img) => (img.decode ? img.decode().catch(() => 0) : 0))]);
    if (!FLOW.holding || S.path !== path) return;
    if (FLOW.on && FLOW.pageInfo) {
      FLOW.pageSign = null;
      flowMarkers();
    }
    if (document.fonts.status === 'loaded') break;
  }
  flowHoldEnd();
}

function flowHoldEnd() {
  clearTimeout(FLOW.holdTimer);
  clearTimeout(FLOW.holdEarly);
  FLOW.holding = false;
  document.documentElement.classList.remove('flow-holding');
}

function flowLeaveText() {
  if (FLOW.editor && FLOW.editor.view.dom.contains(document.activeElement)) document.activeElement.blur();
}

function flowQuiet(on) {
  if (!FLOW.root) return;
  if (on) flowLeaveText();
  if (FLOW.root.inert !== Boolean(on)) FLOW.root.inert = Boolean(on);
}

function flowHush(on) {
  if (on) flowLeaveText();
  FLOW.hushed = on;
}

['pointerdown', 'mousedown', 'mouseup', 'click', 'dblclick', 'contextmenu'].forEach((name) => window.addEventListener(name, (event) => {
  if ((!FLOW.hushed && !FLOW.holding) || !FLOW.zoomer || !FLOW.zoomer.contains(event.target)) return;
  event.preventDefault();
  event.stopImmediatePropagation();
}, true));

function flowWriting() {
  return Boolean(typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor);
}

function flowPasteLost(event) {
  event.preventDefault();
  if ([...document.querySelectorAll('[aria-modal="true"]')].some((box) => box.getClientRects().length)) return;
  const find = FLOW.find && !FLOW.find.box.hidden && !FLOW.find.box.classList.contains('leaving') ? FLOW.find.input : null;
  if (find) {
    find.focus();
    find.setRangeText(event.clipboardData.getData('text/plain').replace(/\s*\n\s*/g, ' ').trim(), 0, find.value.length, 'end');
    find.dispatchEvent(new Event('input', { bubbles: true }));
    return;
  }
  FLOW.editor.view.focus();
  FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', { clipboardData: event.clipboardData, bubbles: true, cancelable: true }));
}
