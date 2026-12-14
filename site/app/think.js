const THINK = {
  path: null,
  board: null,
  sel: null,
  tool: 'select',
  zoom: 1,
  x: 0,
  y: 0,
  fitted: false,
  auto: false,
  touched: false,
  size: 0,
  sizer: 0,
  editing: null,
  drag: null,
  undos: [],
  redos: [],
  timer: 0,
  pending: null,
  loading: null,
  refs: {},
  refSource: null,
  els: new Map(),
  paths: new Map(),
  frozen: null,
  memo: null,
  lastCard: null,
};

const THINK_KINDS = {
  thesis: { label: 'Thesis', icon: 'tkStar', tone: 'accent', width: 466 },
  claim: { label: 'Claim', icon: 'tkClaim', tone: 'plain', width: 288 },
  counter: { label: 'Counterpoint', icon: 'tkCounter', tone: 'rose', width: 254 },
  note: { label: 'Note', icon: 'tkNote', tone: 'plain', width: 254 },
  source: { label: 'Source', icon: 'tkBook', tone: 'blue', width: 254 },
  quote: { label: 'Quote', icon: 'tkQuote', tone: 'gold', width: 254 },
  data: { label: 'Data', icon: 'tkChart', tone: 'accent', width: 254 },
  image: { label: 'Image', icon: 'tkImage', tone: 'plain', width: 254 },
};

const THINK_HINTS = {
  thesis: 'Thesis',
  claim: 'Claim',
  counter: 'Counterpoint',
  note: 'Note',
  source: 'Title or link',
  quote: 'Exact words',
  data: 'What it shows',
  image: 'Caption',
};

const THINK_KEYS = { select: 'V', claim: 'C', counter: 'X', note: 'N', source: 'S', quote: 'Q', data: 'D', image: 'I' };

const THINK_TOOLS = [['select'], ['claim', 'counter', 'note'], ['source', 'quote', 'data', 'image']];
const THINK_EVIDENCE = new Set(['source', 'quote', 'data', 'image']);
const THINK_STEPS = [0.25, 0.33, 0.5, 0.67, 0.75, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2];
const THINK_IMAGE = /\.(png|jpe?g|gif|webp|svg|bmp)(\?.*)?$/i;
const THINK_LAYOUT = 2;
const THINK_READABLE = 0.88;
const THINK_GRID = { claim: 288, gap: 55, rise: 89, first: 34, stack: 21, bus: 44, turn: 13, margin: 21, top: 34, dock: 110 };

Object.assign(ICON_SET, {
  tkThink: '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M8 7.5l3 8M16 7.5l-3 8"/>',
  tkWrite: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
  tkStar: '<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.3 6-5.4-3.1-5.4 3.1 1.3-6L3.4 9.3l6-.7z"/>',
  tkClaim: '<path d="M5 21V4h12l-2.5 4.5L17 13H5"/>',
  tkBook: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z"/><path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5"/>',
  tkQuote: '<path d="M10 11H6a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v6c0 2.7-1.3 4.3-4 5"/><path d="M19 11h-4a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h3a1 1 0 0 1 1 1v6c0 2.7-1.3 4.3-4 5"/>',
  tkCounter: '<path d="M5 3h10l4 4v14H5z"/><path d="M9 11h6M9 15h4"/>',
  tkNote: '<path d="M5 4h14v10l-6 6H5z"/><path d="M13 20v-6h6"/>',
  tkChart: '<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>',
  tkLink: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  tkFile: '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M9 13h6M9 17h4"/>',
  tkImage: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M21 17l-5-5-9 8"/>',
  tkCursor: '<path d="M4.5 4.5l15 6-6.5 2.5-2.5 6.5z"/>',
  tkInbox: '<path d="M3 13h5l1.5 3h5L16 13h5"/><path d="M5 5h14l2 8v6H3v-6z"/>',
  tkPlus: '<path d="M12 5v14M5 12h14"/>',
  tkMinus: '<path d="M5 12h14"/>',
});

function thinkOn() {
  return document.documentElement.classList.contains('think-mode') && !document.documentElement.classList.contains('home');
}

function thinkModes() {
  try {
    return JSON.parse(localStorage.getItem('studio.mode') || '{}');
  } catch (error) {
    return {};
  }
}

function thinkRemember(mode) {
  if (!S.path) return;
  const all = thinkModes();
  delete all[S.path];
  if (mode === 'think') all[S.path] = mode;
  const keys = Object.keys(all);
  keys.slice(0, Math.max(0, keys.length - 60)).forEach((key) => delete all[key]);
  localStorage.setItem('studio.mode', JSON.stringify(all));
}

function thinkSetMode(mode, remember = true) {
  const think = mode === 'think' && Boolean(S.name);
  const root = document.documentElement;
  if (remember) thinkRemember(think ? 'think' : 'write');
  if (think === root.classList.contains('think-mode')) return thinkPaintModes();
  if (!think) thinkEndEdit();
  root.classList.toggle('think-mode', think);
  thinkPaintModes();
  if (think) {
    if (typeof flowPopClose === 'function') flowPopClose();
    if (typeof flowSlashClose === 'function') flowSlashClose();
    if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
    THINK.canvas.focus({ preventScroll: true });
    thinkLoad();
    requestAnimationFrame(() => THINK.root.classList.contains('tk-enter') || thinkRender());
  } else {
    thinkFlush();
    if (typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor) FLOW.editor.commands.focus(null, { scrollIntoView: false });
  }
}

function thinkPaintModes() {
  const on = thinkOn();
  document.querySelectorAll('#modeSwitch .tk-mode').forEach((button) => button.classList.toggle('on', (button.dataset.mode === 'think') === on));
  requestAnimationFrame(thinkFitTitle);
}

function thinkFitBar(bar, box, modes, late = 0) {
  const steps = ['fit-check', 'fit-design', 'fit-export', 'fit-caret', 'fit-arrow', 'fit-files'];
  const spare = ['fit-help', 'fit-search'];
  bar.classList.remove(...steps, ...spare, 'fit-outline');
  bar.style.removeProperty('zoom');
  bar.style.removeProperty('height');
  const right = bar.querySelector('.right');
  if (!right || !modes || !box) return;
  thinkBarMore(bar);
  const tablet = matchMedia('(pointer: coarse)').matches && !document.documentElement.classList.contains('phone');
  const least = tablet ? 180 : 60;
  const tall = bar.offsetHeight;
  const lean = bar.classList.contains('tk-tight') ? modes.offsetWidth : modes.offsetWidth - 50;
  const gap = Math.max(12, 2 * (parseFloat(getComputedStyle(bar).columnGap) || 0)) + 24;
  const short = () => {
    const scale = bar.getBoundingClientRect().width / Math.max(1, bar.offsetWidth);
    const start = (box.getBoundingClientRect().left - bar.getBoundingClientRect().left) / scale;
    const end = bar.clientWidth - (parseFloat(getComputedStyle(bar).paddingRight) || 0);
    const shown = [...right.children].filter((el) => el.getClientRects().length);
    const need = late + shown.reduce((sum, el) => sum + el.offsetWidth, 0) + Math.max(0, shown.length - 1) * (parseFloat(getComputedStyle(right).columnGap) || 0);
    return least - (end - start - need - lean - gap);
  };
  const fit = () => Math.floor((1000 * bar.clientWidth) / (bar.clientWidth + Math.max(0, short()))) / 1000;
  for (const step of tablet ? [...spare, ...steps, 'fit-outline'] : steps) {
    if (short() <= 0) return;
    bar.classList.add(step);
  }
  for (const step of tablet ? [] : spare) {
    if (fit() >= 0.9) break;
    bar.classList.add(step);
  }
  const zoom = Math.max(0.9, fit());
  if (zoom >= 1) return;
  bar.style.zoom = `calc(var(--ui) * ${zoom})`;
  bar.style.height = `${Math.round(tall / zoom)}px`;
}

function thinkBarMore(bar) {
  if (document.getElementById('barMore') || !matchMedia('(pointer: coarse)').matches) return;
  const home = document.getElementById('homeBtn');
  if (!home || home.parentElement !== bar) return;
  const more = h('button', { id: 'barMore', class: 'round', type: 'button', title: 'More', 'aria-haspopup': 'menu', html: icon('more', 18) });
  more.addEventListener('click', () => {
    const choices = [
      { value: 'searchBtn', label: 'Search', fit: 'fit-search' },
      { value: 'helpBtn', label: 'Help', fit: 'fit-help' },
      { value: 'outlineBtn', label: 'Document tabs', fit: 'fit-outline' },
    ].filter((item) => document.getElementById(item.value) && bar.classList.contains(item.fit));
    showMenu(more, choices, null, (id) => {
      if (id === 'helpBtn' && typeof helpOpen === 'function') return helpOpen();
      const target = document.getElementById(id);
      if (target) target.click();
    });
  });
  home.before(more);
}

function thinkExportGrow() {
  const button = document.getElementById('export');
  if (!button || !button.getAnimations) return null;
  return button.getAnimations().find((move) => move.playState === 'running' && move.effect && move.effect.getKeyframes().some((frame) => frame.width)) || null;
}

function thinkExportSpare() {
  const text = document.querySelector('#export span');
  if (!text || !text.getClientRects().length || typeof EXPORT_LABELS === 'undefined') return 0;
  const style = getComputedStyle(text);
  const pen = thinkFitTitle.pen || (thinkFitTitle.pen = document.createElement('canvas').getContext('2d'));
  pen.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const widest = Math.max(...Object.values(EXPORT_LABELS).map((label) => pen.measureText(label).width));
  return Math.max(0, Math.ceil(widest - pen.measureText(text.textContent).width));
}

function thinkFitTitle() {
  const modes = document.getElementById('modeSwitch');
  const title = $('#title');
  const bar = $('#bar');
  const root = document.documentElement;
  if (bar && root.classList.contains('home')) {
    thinkFitBar(bar);
    delete bar.dataset.fit;
  }
  if (!modes || !title || !bar || root.classList.contains('home')) return;
  const fitKey = () => {
    const shown = [...bar.querySelectorAll('.right > *')].filter((el) => el.getClientRects().length);
    const lead = shown[0];
    return `${innerWidth}:${typeof UI !== 'undefined' ? UI.size : 1}:${title.value}:${lead ? Math.round(lead.getBoundingClientRect().left) : 0}:${shown.map((el) => `${el.id}${el.textContent.length}`).join()}`;
  };
  const key = fitKey();
  if (bar.dataset.fit === key && bar.dataset.fitWidth) {
    const kept = title.parentNode.classList.contains('title-wrap') ? title.parentNode : title;
    if (kept.style.width !== bar.dataset.fitWidth) kept.style.width = bar.dataset.fitWidth;
    if (typeof modeThumb === 'function') modeThumb();
    return;
  }
  const box = title.parentNode.classList.contains('title-wrap') ? title.parentNode : title;
  const style = getComputedStyle(title);
  const pen = thinkFitTitle.pen || (thinkFitTitle.pen = document.createElement('canvas').getContext('2d'));
  pen.font = `${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  const pad = parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
  const want = Math.ceil(pen.measureText(title.value || title.placeholder || '').width + pad + 4);
  const words = (title.value || '').split(/\s+/).filter(Boolean);
  const word = words.length ? Math.ceil(Math.max(...words.map((part) => pen.measureText(part).width)) + pad + 4) : 0;
  const before = box.style.width;
  box.style.transition = 'none';
  box.style.width = '60px';
  const grow = thinkExportGrow();
  const late = grow ? parseFloat(grow.effect.getKeyframes().at(-1).width) - document.getElementById('export').offsetWidth || 0 : 0;
  thinkFitBar(bar, box, modes, late);
  bar.dataset.fit = fitKey();
  const scale = bar.getBoundingClientRect().width / Math.max(1, bar.offsetWidth);
  const right = bar.querySelector('.right');
  const shown = right ? [...right.children].filter((el) => el.getClientRects().length) : [];
  const edge = shown.length ? Math.min(...shown.map((el) => el.getBoundingClientRect().left)) : bar.getBoundingClientRect().right;
  const spare = thinkExportSpare();
  const seen = (edge - title.getBoundingClientRect().left) / scale - late - spare;
  const steady = `${innerWidth}:${typeof UI !== 'undefined' ? UI.size : 1}:${S.path || ''}`;
  if (thinkFitTitle.steady !== steady) thinkFitTitle.free = seen - 24;
  thinkFitTitle.steady = steady;
  const free = (thinkFitTitle.free = Math.min(thinkFitTitle.free, seen));
  const padTo = spare ? `${spare}px` : '';
  if (right && right.style.paddingLeft !== padTo) {
    const padFrom = right.style.paddingLeft || '0px';
    right.style.paddingLeft = padTo;
    if (grow) {
      const timing = grow.effect.getTiming();
      const pad = right.animate([{ paddingLeft: padFrom }, { paddingLeft: padTo || '0px' }], { duration: timing.duration, easing: timing.easing });
      pad.startTime = grow.startTime;
    }
  }
  box.style.width = before;
  void box.offsetWidth;
  box.style.transition = '';
  const wide = (thinkFitTitle.wide = Math.max(thinkFitTitle.steady === thinkFitTitle.wideKey ? thinkFitTitle.wide : 0, bar.classList.contains('tk-tight') ? modes.offsetWidth + 50 : modes.offsetWidth));
  thinkFitTitle.wideKey = thinkFitTitle.steady;
  const tight = free - wide - 40 < 160;
  if (tight !== bar.classList.contains('tk-tight')) {
    modes.classList.add('mode-snap');
    bar.classList.toggle('tk-tight', tight);
    void modes.offsetWidth;
    requestAnimationFrame(() => requestAnimationFrame(() => modes.classList.remove('mode-snap')));
  }
  const room = Math.max(60, Math.floor(free - (bar.classList.contains('tk-tight') ? wide - 50 : wide) - Math.max(12, 2 * (parseFloat(getComputedStyle(bar).columnGap) || 0))));
  const wrap = title.parentNode.classList.contains('title-wrap') ? title.parentNode : title;
  const view = wrap.querySelector('.title-view');
  if (view && view.textContent !== title.value) view.textContent = title.value;
  wrap.style.width = `${Math.round(Math.min(want, room))}px`;
  bar.dataset.fitWidth = wrap.style.width;
  title.style.width = wrap === title ? wrap.style.width : '100%';
  title.style.maxWidth = 'none';
  const two = want > room && word <= room && room >= 140;
  wrap.classList.toggle('two', two);
  const across = parseFloat(getComputedStyle(bar).columnGap) || 0;
  const lead = two ? 0 : Math.floor((Math.min(seen, free + 24) - Math.min(want, room) - 2 * across - (bar.classList.contains('tk-tight') ? wide - 50 : wide)) / 2);
  const held = parseFloat(modes.style.marginLeft);
  modes.style.marginLeft = two ? '' : `${Math.abs(held - lead) <= 2 ? held : Math.max(0, lead)}px`;
  modes.style.marginRight = two ? '' : 'auto';
  requestAnimationFrame(() => (view ? tipIfClipped(view, title) : tipIfClipped(title)));
  if (typeof modeThumb === 'function') modeThumb();
}

function thinkBuildModes() {
  const bar = $('#bar');
  if (!bar || document.getElementById('modeSwitch')) return;
  const make = (mode, label, name) => h('button', { type: 'button', class: 'tk-mode', 'data-mode': mode, title: label, html: `${icon(name, 16)}<span>${label}</span>` });
  const modes = h('div', { id: 'modeSwitch', class: 'tk-modes', role: 'group', 'aria-label': 'Mode' }, make('think', 'Think', 'tkThink'), make('write', 'Write', 'tkWrite'));
  bar.querySelector('.right').before(modes);
  document.documentElement.classList.add('tk-has-modes');
  new ResizeObserver(() => requestAnimationFrame(thinkFitTitle)).observe(bar);
  const title = $('#title');
  const wrap = h('span', { class: 'title-wrap' });
  title.before(wrap);
  wrap.append(title, h('span', { class: 'title-view', 'aria-hidden': 'true' }));
  title.addEventListener('input', () => requestAnimationFrame(thinkFitTitle));
  const status = $('#status');
  if (status) new MutationObserver(() => requestAnimationFrame(thinkFitTitle)).observe(status, { childList: true, characterData: true, subtree: true });
  new MutationObserver(() => requestAnimationFrame(thinkFitTitle)).observe(bar.querySelector('.right'), { childList: true, attributes: true, attributeFilter: ['hidden'], subtree: true });
  thinkPaintModes();
}

function thinkBuild() {
  const well = h('div', { class: 'tk-modes spill vert', role: 'toolbar', 'aria-label': 'Tools', 'aria-orientation': 'vertical' }, h('span', { class: 'mode-thumb', 'aria-hidden': 'true' }));
  const rail = h('div', { class: 'tk-rail spill-rail on-mat' }, well);
  new ResizeObserver(() => thinkPaintRail()).observe(well);
  THINK_TOOLS.forEach((group, index) => {
    if (index) well.append(h('hr'));
    group.forEach((tool) => {
      const kind = THINK_KINDS[tool];
      const name = kind ? kind.label : 'Select';
      const button = h('button', { type: 'button', class: 'tk-tool round square', 'data-tool': tool, 'aria-label': name, 'aria-keyshortcuts': THINK_KEYS[tool], 'data-label': name, 'data-key': THINK_KEYS[tool], html: icon(kind ? kind.icon : 'tkCursor', 18) });
      button.addEventListener('click', () => thinkArm(THINK.tool === tool ? 'select' : tool));
      well.append(button);
    });
  });
  const label = h('button', { type: 'button', class: 'tk-zoom-label pill quiet small', title: 'Fit', text: '100%' });
  const out = h('button', { type: 'button', class: 'tk-zoom-btn round', title: 'Zoom out', 'aria-label': 'Zoom out', html: icon('tkMinus', 16) });
  const into = h('button', { type: 'button', class: 'tk-zoom-btn round', title: 'Zoom in', 'aria-label': 'Zoom in', html: icon('tkPlus', 16) });
  out.addEventListener('click', () => thinkStep(-1));
  into.addEventListener('click', () => thinkStep(1));
  label.addEventListener('click', () => thinkFit(true));
  const go = h('button', { type: 'button', class: 'tk-go pill solid tall', html: `${icon('tkWrite', 16)}<span>Write from this</span>` });
  go.addEventListener('click', thinkWriteFrom);
  const dock = h('div', { class: 'tk-dock on-mat' }, h('div', { class: 'tk-zoom' }, out, label, into), go);
  const wires = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  wires.setAttribute('class', 'tk-wires');
  const cards = h('div', { class: 'tk-cards' });
  const world = h('div', { class: 'tk-world' }, wires, cards);
  const canvas = h('div', { class: 'tk-canvas', tabindex: '-1' }, world, rail, dock);
  const add = h('button', { type: 'button', class: 'tk-add pill soft small', html: `${icon('tkPlus', 14)}<span>Add</span>` });
  add.addEventListener('click', async () => {
    const files = await chooseFiles({ multiple: true, title: 'Add to Inbox', purpose: 'think', action: 'Add', bytes: true });
    if (files && files.length) thinkTake({ files, getData: () => '' });
  });
  const list = h('div', { class: 'tk-list' });
  const placed = h('div', { class: 'tk-placed' });
  const count = h('span', { class: 'tk-count', hidden: 'hidden' });
  const inbox = h('aside', { class: 'tk-inbox', 'aria-label': 'Inbox' }, h('div', { class: 'tk-inbox-head' }, h('span', { class: 'tk-inbox-name', text: 'Inbox' }), count, add), list, placed);
  const root = h('section', { id: 'think', 'aria-label': 'Think' }, canvas, inbox);
  document.body.append(root);
  Object.assign(THINK, { root, canvas, world, wires, cards, rail, label, inbox, add, go, list, placed, count });
  if (typeof menuMotion === 'function') {
    menuMotion(inbox, '.tk-item, .tk-row', true);
    inbox.classList.add('list-hl');
  }
  thinkEvents();
}

function thinkArm(tool) {
  THINK.tool = tool;
  thinkPaintRail();
  THINK.canvas.focus({ preventScroll: true });
}

function thinkScale() {
  return THINK.canvas.getBoundingClientRect().width / Math.max(1, THINK.canvas.offsetWidth);
}

function thinkLocal(event) {
  const box = THINK.canvas.getBoundingClientRect();
  const scale = thinkScale();
  return { x: (event.clientX - box.left) / scale, y: (event.clientY - box.top) / scale };
}

function thinkPoint(event) {
  const local = thinkLocal(event);
  return { x: (local.x - THINK.x) / THINK.zoom, y: (local.y - THINK.y) / THINK.zoom };
}

function thinkNode(id) {
  const board = THINK.board;
  if (!board) return null;
  if (THINK.indexed !== board.nodes || THINK.indexSize !== board.nodes.length) {
    THINK.index = new Map(board.nodes.map((node) => [node.id, node]));
    THINK.indexed = board.nodes;
    THINK.indexSize = board.nodes.length;
  }
  return THINK.index.get(id) || null;
}

function thinkPlacedNodes() {
  if (!THINK.board) return [];
  const inbox = new Set(THINK.board.inbox);
  return THINK.board.nodes.filter((node) => !inbox.has(node.id));
}

function thinkThesis() {
  return THINK.board ? THINK.board.nodes.find((node) => node.kind === 'thesis') || null : null;
}

function thinkClaims() {
  return thinkRows().flat();
}

function thinkRows() {
  if (THINK.memo && THINK.memo.rows) return THINK.memo.rows;
  const rows = thinkRowsNow();
  if (THINK.memo) THINK.memo.rows = rows;
  return rows;
}

function thinkRowsNow() {
  const thesis = thinkThesis();
  if (!thesis) return [];
  const claims = thinkPlacedNodes()
    .filter((node) => node.kind === 'claim' && node.parent === thesis.id)
    .sort((a, b) => a.y - b.y || a.x - b.x);
  const rows = [];
  claims.forEach((node) => {
    const row = rows[rows.length - 1];
    if (row && node.y - row[0].y < THINK_GRID.rise) row.push(node);
    else rows.push([node]);
  });
  return rows.map((row) => row.sort((a, b) => a.x - b.x || a.y - b.y));
}

function thinkKids(id) {
  const memo = THINK.memo;
  if (!memo) return THINK.board.nodes.filter((node) => node.parent === id);
  if (!memo.kids) {
    memo.kids = new Map();
    THINK.board.nodes.forEach((node) => {
      if (!memo.kids.has(node.parent)) memo.kids.set(node.parent, []);
      memo.kids.get(node.parent).push(node);
    });
  }
  return memo.kids.get(id) || [];
}

function thinkDescendants(id) {
  const out = [];
  const seen = new Set();
  const walk = (parent) =>
    thinkKids(parent).forEach((node) => {
      if (seen.has(node)) return;
      seen.add(node);
      out.push(node);
      walk(node.id);
    });
  walk(id);
  return out;
}

function thinkClaimOf(node) {
  const claims = thinkClaims();
  let at = node;
  const seen = new Set();
  while (at && !seen.has(at.id)) {
    seen.add(at.id);
    const index = claims.indexOf(at);
    if (index >= 0) return index + 1;
    at = thinkNode(at.parent);
  }
  return 0;
}

function thinkMakeId() {
  return `n${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
}

function thinkRefTable() {
  if (THINK.refSource === S.source) return THINK.refs;
  const out = {};
  let at = null;
  (S.source || '').split('\n').forEach((line) => {
    const trimmed = line.trim();
    const key = trimmed.match(/^@([\w:.-]+)$/);
    if (key) {
      at = out[key[1]] = {};
      return;
    }
    const field = trimmed.match(/^([a-z][\w-]*)\s*:\s*(.*)$/i);
    if (at && field) at[field[1].toLowerCase()] = field[2];
    else if (!trimmed || trimmed.startsWith(':::')) at = null;
  });
  THINK.refs = out;
  THINK.refSource = S.source;
  return out;
}

function thinkRefLine(node, long = false) {
  const ref = (node.ref || '').trim();
  if (!ref) return '';
  if (ref.startsWith('@')) {
    const found = thinkRefTable()[ref.slice(1)];
    if (!found) return ref;
    const name = srcLead(found.author || found.publisher);
    const parts = [[name, found.year].filter(Boolean).join(', ')];
    if (long && found.type) parts.push(found.type);
    return parts.filter(Boolean).join(' · ') || ref;
  }
  if (/^https?:\/\//i.test(ref)) {
    try {
      return `${new URL(ref).hostname.replace(/^www\./, '')} · web`;
    } catch (error) {
      return ref;
    }
  }
  const name = ref.split('/').pop();
  const dot = name.lastIndexOf('.');
  return dot > 0 ? `${name.slice(dot + 1).toUpperCase()} · file` : name;
}

function thinkRefIcon(node) {
  const ref = node.ref || '';
  if (node.kind === 'image' || THINK_IMAGE.test(ref)) return 'tkImage';
  if (node.kind === 'quote') return 'tkQuote';
  if (node.kind === 'data') return 'tkChart';
  if (/^https?:\/\//i.test(ref)) return 'tkLink';
  if (ref && !ref.startsWith('@')) return 'tkFile';
  return THINK_KINDS[node.kind].icon;
}

function thinkImageUrl(node) {
  const ref = node.ref || '';
  if (!THINK_IMAGE.test(ref)) return '';
  if (/^https?:\/\//i.test(ref)) return ref;
  return `/Manicule/app/file/${ref.split('/').map(encodeURIComponent).join('/')}`;
}

function thinkCard(node) {
  const kind = THINK_KINDS[node.kind];
  const card = h('div', { class: `tk-card tk-${node.kind}${thinkIsPicked(node.id) ? ' tk-sel' : ''}`, 'data-id': node.id });
  const off = thinkOffset(node.id);
  card.style.left = `${node.x + off.x}px`;
  card.style.top = `${node.y + off.y}px`;
  card.style.width = `${kind.width}px`;
  if (THINK.dropped && THINK.dropped.has(node.id)) card.classList.add('tk-drop');
  if (THINK.drag && THINK.drag.lifted && THINK.drag.lifted.has(node.id)) card.classList.add('tk-lifted');
  let label = kind.label;
  if (node.kind === 'claim') {
    const number = thinkClaims().indexOf(node) + 1;
    if (number) label = `Claim ${number}`;
  }
  card.append(h('div', { class: `tk-tag tk-${kind.tone}` }, h('span', { text: label })));
  if (node.kind === 'image') {
    const url = thinkImageUrl(node);
    card.append(url ? h('div', { class: 'tk-thumb' }, h('img', { src: url, alt: '', draggable: 'false' })) : h('div', { class: 'tk-thumb tk-blank' }));
  }
  const text = h('div', { class: 'tk-text', 'data-ph': THINK_HINTS[node.kind] || kind.label });
  text.textContent = node.text;
  card.append(text);
  if (node.kind === 'data') card.append(thinkDataView(node));
  const from = node.kind === 'quote' && !node.ref && node.evidence ? thinkNode(node.evidence) : null;
  const line = from ? thinkRefLine(from) || from.text : thinkRefLine(node);
  if (line && !['thesis', 'claim', 'image'].includes(node.kind)) card.append(h('div', { class: 'tk-sub', text: line }));
  if (node.kind === 'claim') {
    const count = thinkDescendants(node.id).filter((item) => THINK_EVIDENCE.has(item.kind)).length;
    card.append(h('div', { class: `tk-meta${count ? '' : ' none'}`, text: count ? `${count} source${count === 1 ? '' : 's'}` : 'No sources' }));
  }
  if (typeof evidenceCard === 'function') evidenceCard(node, card);
  if (node.kind !== 'thesis') card.append(h('span', { class: 'tk-handle', title: 'Link' }));
  card.addEventListener('pointerenter', () => {
    THINK.hover = node.id;
    thinkWires();
  });
  card.addEventListener('pointerleave', () => {
    if (THINK.hover !== node.id) return;
    THINK.hover = null;
    thinkWires();
  });
  return card;
}

function thinkDataRows(node) {
  return Array.isArray(node.rows) ? node.rows.filter(Array.isArray).map((row) => [String(row[0] ?? ''), String(row[1] ?? '')]) : [];
}

function thinkNumber(value) {
  const clean = String(value).replace(/[\s, ]/g, '').replace(/%$/, '');
  return /^-?\d*\.?\d+$/.test(clean) ? Number(clean) : null;
}

function thinkDataView(node) {
  const rows = thinkDataRows(node).filter(([label, value]) => label || value);
  const unit = String(node.unit || '').trim();
  const box = h('div', { class: 'tk-data' });
  if (!rows.length) {
    box.append(h('div', { class: 'tk-dempty' }, ...[0.45, 0.8, 0.6].map((size) => h('i', { style: `--v:${size}` }))));
    return box;
  }
  if (rows.length === 1) {
    box.classList.add('one');
    box.append(h('div', { class: 'tk-dbig' }, h('b', { text: rows[0][1] }), unit ? h('span', { text: unit }) : null), rows[0][0] ? h('div', { class: 'tk-dlabel', text: rows[0][0] }) : null);
    return box;
  }
  const numbers = rows.map(([, value]) => thinkNumber(value));
  const top = Math.max(...numbers.map((value) => Math.abs(value || 0)), 0);
  rows.slice(0, 8).forEach(([label, value], index) => {
    const share = top && numbers[index] !== null ? Math.max(0.03, Math.abs(numbers[index]) / top) : 0;
    box.append(h('div', { class: 'tk-drow', style: `--v:${share.toFixed(3)};--i:${index}` }, h('span', { class: 'tk-dl', text: label }), h('span', { class: 'tk-dtrack' }, h('i')), h('span', { class: 'tk-dv', text: `${value}${unit && unit.length <= 3 ? unit : ''}` })));
  });
  if (unit && unit.length > 3) box.append(h('div', { class: 'tk-dunit', text: unit }));
  return box;
}

function thinkDataEdit(id, made = false, keep = null) {
  const el = thinkCardEl(id);
  const node = thinkNode(id);
  if (!el || !node) return;
  if (THINK.editing && THINK.editing.id !== id) thinkEndEdit();
  const draft = keep && keep.draft ? keep.draft : { text: node.text || '', rows: thinkDataRows(node), unit: node.unit || '', ref: node.ref || '' };
  while (draft.rows.length < 2) draft.rows.push(['', '']);
  const ghost = [['2019', '42'], ['2020', '57'], ['2021', '63']];
  const form = h('div', { class: 'tk-dform' });
  const title = h('input', { type: 'text', class: 'tk-dtitle', placeholder: 'What it shows', spellcheck: 'true', 'data-f': 'title' });
  title.value = draft.text;
  title.addEventListener('input', () => {
    draft.text = title.value;
  });
  const grid = h('div', { class: 'tk-dgrid' });
  const row = (pair, index) => {
    const label = h('input', { type: 'text', placeholder: (ghost[index] || ghost[2])[0], 'data-f': 'label', 'aria-label': 'Label' });
    const value = h('input', { type: 'text', inputmode: 'decimal', placeholder: (ghost[index] || ghost[2])[1], 'data-f': 'value', 'aria-label': 'Value' });
    label.value = pair[0];
    value.value = pair[1];
    label.addEventListener('input', () => {
      pair[0] = label.value;
    });
    value.addEventListener('input', () => {
      pair[1] = value.value;
    });
    return h('div', { class: 'tk-dpair' }, label, value);
  };
  draft.rows.forEach((pair, index) => grid.append(row(pair, index)));
  const addRow = () => {
    const pair = ['', ''];
    draft.rows.push(pair);
    const made = row(pair, draft.rows.length - 1);
    grid.append(made);
    if (typeof made.animate === 'function') made.animate([{ opacity: 0, transform: 'translateY(-6px)', height: '0px' }, { opacity: 1, transform: 'none', height: `${made.offsetHeight}px` }], { duration: 280, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' });
    made.querySelector('input').focus();
    thinkWires();
  };
  const more = h('button', { type: 'button', class: 'tk-dmore pill quiet small', html: `${icon('tkPlus', 13)}<span>Row</span>` });
  more.addEventListener('pointerdown', (event) => event.preventDefault());
  more.addEventListener('click', addRow);
  const unit = h('input', { type: 'text', class: 'tk-dunitin', placeholder: 'Unit', 'data-f': 'unit', 'aria-label': 'Unit' });
  unit.value = draft.unit;
  unit.addEventListener('input', () => {
    draft.unit = unit.value;
  });
  const refs = thinkRefTable();
  const choices = [{ value: '', label: 'No source' }, ...Object.keys(refs).map((key) => ({ value: `@${key}`, label: thinkRefLine({ ref: `@${key}` }) || key }))];
  if (draft.ref && !choices.some((choice) => choice.value === draft.ref)) choices.push({ value: draft.ref, label: thinkRefLine({ ref: draft.ref }) || draft.ref });
  const from = dropdown({ choices, value: draft.ref, leading: icon('tkBook', 14), className: 'tk-dfrom', onPick: (value) => {
    draft.ref = value;
  } });
  from.addEventListener('pointerdown', (event) => event.preventDefault());
  form.append(title, grid, h('div', { class: 'tk-dfoot' }, more, unit), from);
  el.querySelectorAll('.tk-text, .tk-data, .tk-sub').forEach((item) => {
    item.hidden = true;
  });
  el.querySelector('.tk-tag').after(form);
  el.classList.add('tk-editing', 'tk-dediting');
  const enter = (target, done) => {
    if (done) return thinkEndEdit();
    const inputs = [...form.querySelectorAll('input')];
    if (target === unit) return thinkEndEdit();
    if (target.dataset.f === 'value' && target.parentElement === grid.lastElementChild) return addRow();
    const next = inputs[inputs.indexOf(target) + 1];
    if (next) next.focus();
  };
  THINK.editing = { id, made, data: true, draft, el: form, enter };
  if (!keep && typeof form.animate === 'function') form.animate([{ opacity: 0, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' });
  const focus = keep && keep.focus ? form.querySelector(`[data-f="${keep.focus}"]`) : null;
  (focus || [...form.querySelectorAll('input')].find((input) => !input.value) || title).focus({ preventScroll: true });
  thinkWires();
  if (!keep) setTimeout(() => THINK.editing && THINK.editing.id === id && thinkShow([id]), 280);
}

function thinkDataTable(node) {
  const cell = (text) => String(text).replace(/\|/g, '/').trim();
  const unit = String(node.unit || '').trim();
  const head = unit ? `${unit.charAt(0).toUpperCase()}${unit.slice(1)}` : 'Value';
  const cite = String(node.ref || '').startsWith('@') ? ` [${node.ref}]` : '';
  const caption = `${cell(node.text || 'Data')}${cite}`;
  return [`Table: ${caption}`, '', `|  | ${head} |`, '| --- | --- |', ...thinkDataRows(node).map(([label, value]) => `| ${cell(label)} | ${cell(value)} |`), ''];
}

function thinkDataSave(editing, node) {
  const rows = editing.draft.rows.map(([label, value]) => [label.trim(), value.trim()]).filter(([label, value]) => label || value);
  const next = { text: editing.draft.text.replace(/\s+/g, ' ').trim(), unit: editing.draft.unit.trim(), ref: editing.draft.ref };
  if (editing.made && !next.text && !rows.length) return false;
  const same = next.text === node.text && next.unit === (node.unit || '') && next.ref === (node.ref || '') && JSON.stringify(rows) === JSON.stringify(thinkDataRows(node));
  if (!same) {
    thinkPush();
    Object.assign(node, next);
    if (rows.length) node.rows = rows;
    else delete node.rows;
    if (!next.unit) delete node.unit;
    thinkSave();
  }
  return true;
}

function thinkRender() {
  if (!THINK.root || !THINK.board) return;
  const editing = THINK.editing;
  if (editing && editing.data) editing.focus = document.activeElement && editing.el.contains(document.activeElement) ? document.activeElement.dataset.f : '';
  else if (editing) {
    editing.typed = editing.el.innerText;
    editing.caret = thinkCaret(editing.el);
  }
  thinkGlide();
  THINK.memo = {};
  const made = thinkPlacedNodes().map(thinkCard);
  THINK.memo = null;
  THINK.cards.replaceChildren(...made);
  THINK.els = new Map(made.map((el) => [el.dataset.id, el]));
  thinkSpin();
  thinkPaintGo();
  if (editing) {
    THINK.editing = null;
    thinkEdit(editing.id, editing.made, editing);
  }
  if (THINK.auto && THINK.fitted) thinkTidy();
  thinkWires();
  thinkPaintInbox();
  thinkPaintRail();
  thinkPaintView();
  if (!THINK.fitted && THINK.canvas.offsetWidth) {
    THINK.fitted = true;
    THINK.size = THINK.canvas.offsetWidth;
    thinkSettle();
    thinkFit();
  }
}

function thinkPaintGo() {
  if (THINK.go) THINK.go.disabled = !thinkClaims().some((node) => node.text.trim());
}

function thinkCaret(el) {
  const selection = window.getSelection();
  if (!selection.rangeCount || !el.contains(selection.anchorNode)) return null;
  const range = selection.getRangeAt(0);
  const head = document.createRange();
  head.selectNodeContents(el);
  head.setEnd(range.startContainer, range.startOffset);
  const start = head.toString().length;
  return [start, start + range.toString().length];
}

function thinkPlaceCaret(el, at) {
  const range = document.createRange();
  range.selectNodeContents(el);
  range.collapse(false);
  if (at) {
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    const spots = [];
    let seen = 0;
    for (let node = walk.nextNode(); node; node = walk.nextNode()) {
      at.forEach((goal, index) => {
        if (!spots[index] && goal <= seen + node.length) spots[index] = [node, goal - seen];
      });
      seen += node.length;
    }
    if (spots[0]) range.setStart(...spots[0]);
    if (spots[1]) range.setEnd(...spots[1]);
  }
  const selection = window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
}

function thinkSettle() {
  const board = THINK.board;
  if (board.layout === 0) {
    thinkTidy();
    THINK.auto = true;
  } else if (board.layout !== THINK_LAYOUT) {
    const messy = thinkOverlaps() || thinkSeedRow();
    if (messy) thinkTidy();
    board.layout = THINK_LAYOUT;
    if (messy) thinkSave();
  }
}

function thinkOverlaps() {
  const boxes = thinkPlacedNodes()
    .map((node) => thinkBox(node.id))
    .filter(Boolean);
  return boxes.some((a, index) => boxes.slice(index + 1).some((b) => a.x < b.x + b.w - 2 && b.x < a.x + a.w - 2 && a.y < b.y + b.h - 2 && b.y < a.y + a.h - 2));
}

function thinkSeedRow() {
  const claims = thinkClaims();
  if (claims.length < 2 || claims.length <= thinkColumns(claims.length)) return false;
  return claims.every((node, index) => node.y === claims[0].y && (!index || [240, THINK_GRID.claim + THINK_GRID.gap].includes(Math.round(node.x - claims[index - 1].x))));
}

function thinkRoom() {
  const rail = THINK.rail;
  const left = rail.offsetLeft + rail.offsetWidth + THINK_GRID.margin;
  return {
    left,
    top: THINK_GRID.top,
    width: THINK.canvas.offsetWidth - left - THINK_GRID.margin,
    height: THINK.canvas.offsetHeight - THINK_GRID.top - THINK_GRID.dock,
  };
}

function thinkColumns(count) {
  const room = thinkRoom().width;
  const pitch = THINK_GRID.claim + THINK_GRID.gap;
  let columns = 1;
  for (let next = 2; next <= count; next += 1) if (room / (next * pitch - THINK_GRID.gap) >= THINK_READABLE) columns = next;
  const rows = Math.ceil(count / columns) || 1;
  return Math.max(1, Math.ceil(count / rows));
}

function thinkStack(id) {
  const out = [];
  const walk = (parent) =>
    thinkKids(parent)
      .filter((node) => !THINK.board.inbox.includes(node.id) && !out.includes(node))
      .sort((a, b) => a.y - b.y || a.x - b.x)
      .forEach((node) => {
        out.push(node);
        walk(node.id);
      });
  walk(id);
  return out;
}

function thinkTidy() {
  const thesis = thinkThesis();
  if (!thesis) return;
  const { claim, gap, rise, first, stack } = THINK_GRID;
  const tall = (node) => {
    const el = thinkCardEl(node.id);
    return el ? el.offsetHeight : node.kind === 'claim' ? 123 : 89;
  };
  const wide = (node) => THINK_KINDS[node.kind].width;
  const claims = thinkClaims();
  const owned = new Set([thesis.id]);
  claims.forEach((node) => [node, ...thinkStack(node.id)].forEach((item) => owned.add(item.id)));
  const loose = thinkPlacedNodes()
    .filter((node) => !owned.has(node.id) && (!node.parent || !thinkNode(node.parent) || THINK.board.inbox.includes(node.parent) || node.parent === thesis.id))
    .sort((a, b) => a.y - b.y || a.x - b.x);
  const columns = thinkColumns(claims.length);
  const pitch = claim + gap;
  const span = columns * pitch - gap;
  const moves = new Map();
  const put = (node, x, y) => moves.set(node.id, [Math.round(x), Math.round(y)]);
  put(thesis, (span - wide(thesis)) / 2, 0);
  let top = tall(thesis) + rise;
  const place = (row) => {
    const left = (span - (row.length * pitch - gap)) / 2;
    let bottom = top;
    row.forEach((node, index) => {
      const x = left + index * pitch;
      put(node, x + (claim - wide(node)) / 2, top);
      let y = top + tall(node) + first;
      thinkStack(node.id).forEach((item) => {
        if (moves.has(item.id)) return;
        put(item, x + (claim - wide(item)) / 2, y);
        y += tall(item) + stack;
      });
      bottom = Math.max(bottom, y - stack, top + tall(node));
    });
    top = bottom + rise;
  };
  for (let index = 0; index < claims.length; index += columns) place(claims.slice(index, index + columns));
  for (let index = 0; index < loose.length; index += columns) place(loose.slice(index, index + columns));
  let moved = false;
  moves.forEach(([x, y], id) => {
    const node = thinkNode(id);
    if (node.x === x && node.y === y) return;
    node.x = x;
    node.y = y;
    moved = true;
    const el = thinkCardEl(id);
    if (el) {
      el.style.left = `${x}px`;
      el.style.top = `${y}px`;
    }
  });
  THINK.board.layout = THINK_LAYOUT;
  if (moved) thinkWires();
}

function thinkMakeRoom(id, depth = 0) {
  const box = thinkBox(id);
  const node = thinkNode(id);
  if (!box || !node || depth > 30) return false;
  const above = new Set();
  for (let at = thinkNode(node.parent); at && !above.has(at.id); at = thinkNode(at.parent)) above.add(at.id);
  const others = thinkPlacedNodes().filter((item) => item.id !== id && !above.has(item.id));
  const across = (item) => {
    const other = thinkBox(item.id);
    return other && other.x < box.x + box.w && box.x < other.x + other.w;
  };
  const hits = others.filter((item) => across(item) && item.y >= box.y && item.y < box.y + box.h + THINK_GRID.stack);
  if (!hits.length) return false;
  const top = Math.min(...hits.map((item) => item.y));
  const row = hits.some((item) => item.kind === 'claim');
  const shift = box.y + box.h + (row ? THINK_GRID.rise : THINK_GRID.stack) - top;
  const limit = Math.min(Infinity, ...others.filter((item) => item.kind === 'claim' && across(item) && item.y >= top).map((item) => item.y));
  const moving = others.filter((item) => item.y >= top && (row || (across(item) && item.y < limit)));
  moving.forEach((item) => {
    item.y = Math.round(item.y + shift);
  });
  if (!row && moving.length) {
    const low = moving.reduce((best, item) => (thinkBox(item.id).y + thinkBox(item.id).h > thinkBox(best.id).y + thinkBox(best.id).h ? item : best));
    thinkMakeRoom(low.id, depth + 1);
  }
  return true;
}

function thinkCardEl(id) {
  const el = THINK.els.get(id);
  return el && el.parentNode === THINK.cards ? el : null;
}

function thinkBox(id) {
  const node = thinkNode(id);
  const size = THINK.frozen && THINK.frozen.get(id);
  if (node && size) return { x: node.x, y: node.y, w: size[0], h: size[1] };
  const el = thinkCardEl(id);
  if (!node || !el) return null;
  return { x: node.x, y: node.y, w: el.offsetWidth, h: el.offsetHeight };
}

function thinkFreeze() {
  THINK.frozen = new Map([...THINK.els].filter(([, el]) => el.parentNode === THINK.cards).map(([id, el]) => [id, [el.offsetWidth, el.offsetHeight]]));
}

function thinkSeen(id) {
  const box = thinkBox(id);
  if (!box) return null;
  const off = thinkOffset(id);
  return { ...box, x: box.x + off.x, y: box.y + off.y };
}

function thinkOffset(id) {
  const spring = THINK.springs && THINK.springs.get(id);
  return spring ? { x: spring.x, y: spring.y } : { x: 0, y: 0 };
}

function thinkCalm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function thinkNudge(id, dx, dy, kind) {
  if (thinkCalm() || (!dx && !dy)) return;
  const springs = THINK.springs || (THINK.springs = new Map());
  const spring = springs.get(id) || { x: 0, y: 0, vx: 0, vy: 0, tx: 0, ty: 0 };
  spring.x += dx;
  spring.y += dy;
  spring.kind = kind;
  springs.set(id, spring);
}

function thinkAim(id, tx, ty) {
  if (thinkCalm()) return;
  const springs = THINK.springs || (THINK.springs = new Map());
  const spring = springs.get(id) || { x: 0, y: 0, vx: 0, vy: 0, tx: 0, ty: 0 };
  spring.tx = tx;
  spring.ty = ty;
  spring.kind = 'push';
  springs.set(id, spring);
}

function thinkGlide() {
  const before = THINK.drawn;
  const now = new Map(thinkPlacedNodes().map((node) => [node.id, [node.x, node.y]]));
  THINK.drawn = now;
  if (!before || THINK.root.classList.contains('tk-enter')) return;
  const held = new Set(THINK.drag && THINK.drag.from ? THINK.drag.from.map(([node]) => node.id) : []);
  now.forEach(([x, y], id) => {
    const was = before.get(id);
    if (!was || held.has(id) || (THINK.dropped && THINK.dropped.has(id)) || (was[0] === x && was[1] === y)) return;
    if (Math.hypot(was[0] - x, was[1] - y) > 1600) return;
    thinkNudge(id, was[0] - x, was[1] - y, 'glide');
  });
}

function thinkSpin() {
  if (THINK.spinning || !THINK.springs || !THINK.springs.size) return;
  THINK.spinning = true;
  let last = performance.now();
  const feel = { follow: [1400, 0.92], push: [420, 0.78], glide: [260, 0.8], home: [340, 0.72] };
  const step = (now) => {
    const dt = Math.min(1 / 30, Math.max(0.001, (now - last) / 1000));
    last = now;
    THINK.springs.forEach((spring, id) => {
      const node = thinkNode(id);
      const el = node && thinkCardEl(id);
      if (!node) {
        THINK.springs.delete(id);
        return;
      }
      const [k, z] = feel[spring.kind] || feel.glide;
      springStep(spring, { x: spring.tx, y: spring.ty }, k, z, dt);
      const still = Math.abs(spring.x - spring.tx) < 0.25 && Math.abs(spring.y - spring.ty) < 0.25 && Math.abs(spring.vx) + Math.abs(spring.vy) < 4;
      if (still) {
        spring.x = spring.tx;
        spring.y = spring.ty;
        spring.vx = 0;
        spring.vy = 0;
        if (!spring.tx && !spring.ty) THINK.springs.delete(id);
      }
      if (el) {
        el.style.left = `${node.x + spring.x}px`;
        el.style.top = `${node.y + spring.y}px`;
      }
    });
    thinkWires();
    const busy = [...THINK.springs.values()].some((spring) => spring.vx || spring.vy || spring.x !== spring.tx || spring.y !== spring.ty);
    if (busy || (THINK.drag && THINK.drag.kind === 'move')) requestAnimationFrame(step);
    else THINK.spinning = false;
  };
  requestAnimationFrame(step);
}

function thinkStagger() {
  const cards = [...THINK.cards.querySelectorAll('.tk-card')].sort((a, b) => parseFloat(a.style.top) - parseFloat(b.style.top) || parseFloat(a.style.left) - parseFloat(b.style.left));
  cards.forEach((el, index) => {
    el.style.setProperty('--i', Math.min(index, 7));
    el.classList.add('tk-in');
  });
  THINK.root.style.setProperty('--n', Math.min(cards.length, 7));
  THINK.list.querySelectorAll('.tk-item').forEach((el, index) => {
    el.style.setProperty('--i', Math.min(index, 8));
    el.classList.add('tk-in');
  });
}

function thinkMakeWay(drag) {
  const box = thinkBox(drag.id);
  if (!box) return;
  const held = new Set(drag.from.map(([node]) => node.id));
  thinkPlacedNodes().forEach((node) => {
    if (held.has(node.id)) return;
    const other = thinkBox(node.id);
    if (!other) return;
    const left = box.x + box.w + 14 - other.x;
    const right = other.x + other.w + 14 - box.x;
    const up = box.y + box.h + 14 - other.y;
    const down = other.y + other.h + 14 - box.y;
    if (left <= 0 || right <= 0 || up <= 0 || down <= 0) {
      if (THINK.springs && THINK.springs.has(node.id)) thinkAim(node.id, 0, 0);
      return;
    }
    const least = Math.min(left, right, up, down);
    const push = Math.min(30, least * 0.45 + 8);
    if (least === left) thinkAim(node.id, push, 0);
    else if (least === right) thinkAim(node.id, -push, 0);
    else if (least === up) thinkAim(node.id, 0, push);
    else thinkAim(node.id, 0, -push);
  });
}

function thinkLetGo() {
  if (!THINK.springs) return;
  THINK.springs.forEach((spring) => {
    if (spring.kind === 'push') {
      spring.tx = 0;
      spring.ty = 0;
    }
  });
  thinkSpin();
}

function thinkCurve(x1, y1, x2, y2) {
  const bend = Math.max(28, Math.abs(y2 - y1) / 2);
  return `M${x1} ${y1} C${x1} ${y1 + bend}, ${x2} ${y2 - bend}, ${x2} ${y2}`;
}

function thinkWirePath(d, kind, a, b) {
  const hot = THINK.hot && (THINK.hot.has(a) || THINK.hot.has(b));
  return { key: `${a}>${b}`, kind, cls: `${kind}${hot ? ' hot' : ''}`, d, a, b };
}

function thinkDrawWires(specs) {
  const paths = THINK.paths;
  const first = !THINK.drewWires;
  THINK.drewWires = true;
  const keep = new Set();
  specs.forEach((spec) => {
    keep.add(spec.key);
    let path = paths.get(spec.key);
    if (!path) {
      path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
      path.dataset.a = spec.a;
      path.dataset.b = spec.b;
      path.fresh = !first && spec.kind !== 'live' && spec.key !== THINK.settled && !thinkCalm();
      if (path.fresh && spec.kind === 'main') path.setAttribute('pathLength', '1');
      path.addEventListener('animationend', () => {
        if (!path.fresh) return;
        path.fresh = false;
        path.removeAttribute('pathLength');
        path.classList.remove('fresh');
      });
      paths.set(spec.key, path);
      THINK.wires.append(path);
    }
    path.leaving = false;
    const cls = `${spec.cls}${path.fresh ? ' fresh' : ''}`;
    if (path.getAttribute('class') !== cls) path.setAttribute('class', cls);
    if (spec.kind === 'live') {
      path.style.d = `path("${spec.d}")`;
    } else if (path.getAttribute('d') !== spec.d) path.setAttribute('d', spec.d);
  });
  paths.forEach((path, key) => {
    if (keep.has(key) || path.leaving) return;
    path.leaving = true;
    if (key === 'live' || thinkCalm()) {
      paths.delete(key);
      path.remove();
      return;
    }
    path.classList.add('gone');
    setTimeout(() => {
      if (paths.get(key) !== path || !path.leaving) return;
      paths.delete(key);
      path.remove();
    }, 220);
  });
}

function thinkClearWires() {
  THINK.paths.clear();
  THINK.drewWires = false;
  if (THINK.wires) THINK.wires.replaceChildren();
}

function thinkSpine(thesis, rows) {
  const from = thinkSeen(thesis.id);
  const first = rows[0].map((node) => thinkSeen(node.id)).filter(Boolean);
  if (!from || !first.length) return [];
  const { bus, turn } = THINK_GRID;
  const tx = from.x + from.w / 2;
  const ty = from.y + from.h;
  const top = Math.min(...first.map((box) => box.y));
  const gutters = first.slice(1).map((box, index) => (first[index].x + first[index].w + box.x) / 2);
  if (!gutters.length) gutters.push(first[0].x + first[0].w + THINK_GRID.gap / 2);
  const gx = gutters.reduce((best, x) => (Math.abs(x - tx) < Math.abs(best - tx) ? x : best));
  const later = rows
    .slice(1)
    .map((row) => row.map((node) => ({ ...thinkSeen(node.id), id: node.id })).filter((box) => Number.isFinite(box.x)))
    .filter((boxes) => boxes.length);
  const paths = [];
  let end = top;
  let jog = '';
  later.forEach((boxes, index) => {
    const level = Math.round(Math.min(...boxes.map((box) => box.y)) - bus);
    let jx = gx;
    if (index === later.length - 1 && Math.abs(tx - gx) >= turn * 2) {
      const jy = level - turn * 2;
      const side = tx < gx ? -1 : 1;
      jx = tx;
      end = Math.max(end, jy - turn);
      jog = ` Q${gx} ${jy} ${gx + side * turn} ${jy} H${tx - side * turn} Q${tx} ${jy} ${tx} ${jy + turn}`;
    } else end = Math.max(end, level - turn);
    boxes.forEach((box) => {
      const cx = box.x + box.w / 2;
      const side = cx < jx ? -1 : 1;
      if (Math.abs(cx - jx) < turn * 2) paths.push(thinkWirePath(`M${jx} ${level - turn} C${jx} ${level}, ${cx} ${level}, ${cx} ${level + turn} V${box.y}`, 'main', thesis.id, box.id));
      else paths.push(thinkWirePath(`M${jx} ${level - turn} Q${jx} ${level} ${jx + side * turn} ${level} H${cx - side * turn} Q${cx} ${level} ${cx} ${level + turn} V${box.y}`, 'main', thesis.id, box.id));
    });
  });
  const bend = Math.max(28, (top - ty) / 2);
  paths.unshift(thinkWirePath(`M${tx} ${ty} C${tx} ${ty + bend}, ${gx} ${top - bend}, ${gx} ${top} V${end}${jog}`, 'main', thesis.id, 'spine'));
  return paths;
}

function thinkWires() {
  if (!THINK.board || !THINK.wires) return;
  THINK.hot = new Set([...(THINK.picked || []), THINK.sel, THINK.hover].filter(Boolean));
  const paths = [];
  const thesis = thinkThesis();
  const rows = thinkRows();
  const later = new Set(rows.slice(1).flat().map((node) => node.id));
  if (thesis && later.size) paths.push(...thinkSpine(thesis, rows));
  thinkPlacedNodes().forEach((node) => {
    if (!node.parent || later.has(node.id)) return;
    const from = thinkSeen(node.parent);
    const to = thinkSeen(node.id);
    if (!from || !to) return;
    const parent = thinkNode(node.parent);
    const main = node.kind === 'claim' || parent.kind === 'thesis';
    paths.push(thinkWirePath(thinkCurve(from.x + from.w / 2, from.y + from.h, to.x + to.w / 2, to.y), main ? 'main' : 'ev', node.parent, node.id));
  });
  const drag = THINK.drag;
  if (drag && drag.kind === 'link' && drag.to) {
    const from = thinkSeen(drag.id);
    const target = drag.target ? thinkSeen(drag.target) : null;
    const start = target ? { x: target.x + target.w / 2, y: target.y + target.h } : drag.to;
    if (from) paths.push({ key: 'live', kind: 'live', cls: `live${target ? ' snap' : ''}${drag.easing ? ' easing' : ''}`, d: thinkCurve(start.x, start.y, from.x + from.w / 2, from.y), a: '', b: '' });
  }
  thinkDrawWires(paths);
}

function thinkPaintView() {
  const { zoom, x, y } = THINK;
  THINK.world.style.transform = `translate(${x}px, ${y}px) scale(${zoom})`;
  const major = 120 * zoom;
  const minor = 24 * zoom;
  THINK.canvas.style.backgroundPosition = `${Math.round(x) - 1}px ${Math.round(y) - 1}px`;
  THINK.canvas.style.backgroundSize = `${major}px ${major}px, ${major}px ${major}px, ${minor}px ${minor}px, ${minor}px ${minor}px`;
  THINK.canvas.style.setProperty('--tk-minor', String(Math.max(0, Math.min(1, (minor - 7) / 9))));
  THINK.label.textContent = `${Math.round(zoom * 100)}%`;
}

function thinkPaintRail() {
  if (!THINK.root) return;
  const was = THINK.root.querySelector('.tk-tool.on');
  THINK.root.querySelectorAll('.tk-tool').forEach((button) => button.classList.toggle('on', button.dataset.tool === THINK.tool));
  THINK.canvas.classList.toggle('tk-placing', THINK.tool !== 'select');
  const on = THINK.root.querySelector('.tk-tool.on');
  const thumb = THINK.rail.querySelector('.mode-thumb');
  if (!on || !thumb || !on.offsetWidth) return;
  const spot = pillSpot(on, thumb.parentElement);
  pillGlide(thumb, spot.x, spot.y, spot.width, spot.height);
  if (was === on || THINK.tool === 'select') return;
  THINK.rail.querySelectorAll('.tk-tool.flag').forEach((button) => button.classList.remove('flag'));
  on.classList.add('flag');
  clearTimeout(THINK.flagTimer);
  THINK.flagTimer = setTimeout(() => on.classList.remove('flag'), 1100);
}

function thinkPaintInbox() {
  const board = THINK.board;
  const total = board.inbox.length;
  const was = Number(THINK.count.dataset.n) || 0;
  THINK.count.dataset.n = String(total);
  if (total) {
    const shown = !THINK.count.hidden && !THINK.count.classList.contains('leaving');
    THINK.count.textContent = String(total);
    reveal(THINK.count);
    if (shown && was && was !== total) countText(THINK.count, was, total);
  } else conceal(THINK.count);
  const focused = document.activeElement && THINK.list.contains(document.activeElement) ? document.activeElement.dataset.id : null;
  THINK.list.replaceChildren(
    ...board.inbox.map((id) => {
      const node = thinkNode(id);
      const kind = THINK_KINDS[node.kind];
      const item = h(
        'div',
        { class: `tk-item${THINK.sel === id ? ' tk-sel' : ''}${THINK.drag && THINK.drag.id === id ? ' tk-lift' : ''}`, 'data-id': id, tabindex: '0' },
        h('div', { class: 'tk-item-text' }, h('b', { text: node.text || kind.label }), h('small', {}, h('span', { class: `tk-glyph tk-${kind.tone}`, html: icon(thinkRefIcon(node), 13) }), h('span', { class: 'tk-by', text: thinkRefLine(node, true) || kind.label }))),
      );
      if (typeof evidenceItem === 'function') evidenceItem(node, item);
      requestAnimationFrame(() => item.querySelectorAll('b, .tk-by').forEach((line) => tipIfClipped(line)));
      return item;
    }),
  );
  if (focused) {
    const again = THINK.list.querySelector(`.tk-item[data-id="${CSS.escape(focused)}"]`);
    if (again) again.focus({ preventScroll: true });
  }
  const evidence = thinkPlacedNodes().filter((node) => THINK_EVIDENCE.has(node.kind) || node.kind === 'counter');
  if (!evidence.length) {
    THINK.placed.replaceChildren();
    return;
  }
  THINK.placed.replaceChildren(
    h('div', { class: 'tk-sub-head' }, h('span', { text: 'On the board' }), h('span', { text: String(evidence.length) })),
    ...evidence.map((node) => {
      const number = thinkClaimOf(node);
      const row = h('button', { type: 'button', class: 'tk-row list-row', 'data-id': node.id, html: icon(thinkRefIcon(node), 15) }, h('span', { class: 'tk-row-text', text: (node.ref && node.ref.startsWith('@') && thinkRefLine(node)) || node.text || THINK_KINDS[node.kind].label }), h('em', { text: number ? `Claim ${number}` : '' }));
      row.addEventListener('click', () => thinkReveal(node.id));
      return row;
    }),
  );
}

function thinkCameraTo(zoom, x, y, after = null, quick = false) {
  cancelAnimationFrame(THINK.camera);
  const from = { zoom: THINK.zoom, x: THINK.x, y: THINK.y };
  const far = Math.hypot(x - from.x, y - from.y) + Math.abs(Math.log(zoom / from.zoom)) * 600;
  if (motionCalm() || far < 2) {
    Object.assign(THINK, { zoom, x, y });
    thinkPaintView();
    if (after) after();
    return;
  }
  THINK.aim = zoom;
  const span = quick ? 260 : Math.min(760, 280 + Math.sqrt(far) * 14);
  const began = performance.now();
  const turn = Math.abs(zoom / from.zoom - 1) > 0.002;
  const wx = turn ? (from.x - x) / (zoom - from.zoom) : 0;
  const wy = turn ? (from.y - y) / (zoom - from.zoom) : 0;
  const px = from.x + wx * from.zoom;
  const py = from.y + wy * from.zoom;
  const stop = () => {
    cancelAnimationFrame(THINK.camera);
    THINK.camera = 0;
    THINK.aim = 0;
    THINK.canvas.removeEventListener('wheel', stop);
    THINK.canvas.removeEventListener('pointerdown', stop);
  };
  THINK.canvas.addEventListener('wheel', stop, { once: true, passive: true });
  THINK.canvas.addEventListener('pointerdown', stop, { once: true });
  const step = (now) => {
    const t = Math.max(0, Math.min(1, (now - began) / span));
    const eased = quick ? 1 - Math.pow(1 - t, 3) : t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
    THINK.zoom = t < 1 ? from.zoom * Math.pow(zoom / from.zoom, eased) : zoom;
    THINK.x = t >= 1 ? x : turn ? px - wx * THINK.zoom : from.x + (x - from.x) * eased;
    THINK.y = t >= 1 ? y : turn ? py - wy * THINK.zoom : from.y + (y - from.y) * eased;
    thinkPaintView();
    if (t < 1) THINK.camera = requestAnimationFrame(step);
    else {
      stop();
      if (after) after();
    }
  };
  THINK.camera = requestAnimationFrame(step);
}

function thinkPulse(id) {
  const card = thinkCardEl(String(id));
  if (!card || thinkCalm()) return;
  card.classList.remove('tk-raise');
  void card.offsetWidth;
  card.classList.add('tk-raise');
  setTimeout(() => card.classList.remove('tk-raise'), 900);
}

function thinkReveal(id) {
  const box = thinkBox(id);
  if (!box) return;
  THINK.sel = id;
  THINK.touched = true;
  const width = THINK.canvas.offsetWidth;
  const height = THINK.canvas.offsetHeight;
  thinkRender();
  thinkCameraTo(THINK.zoom, width / 2 - (box.x + box.w / 2) * THINK.zoom, height / 2 - (box.y + box.h / 2) * THINK.zoom, () => thinkPulse(id));
}

function thinkBounds() {
  const boxes = thinkPlacedNodes().map((node) => thinkBox(node.id)).filter(Boolean);
  if (!boxes.length) return null;
  const left = Math.min(...boxes.map((box) => box.x));
  const top = Math.min(...boxes.map((box) => box.y));
  const right = Math.max(...boxes.map((box) => box.x + box.w));
  const bottom = Math.max(...boxes.map((box) => box.y + box.h));
  return { x: left, y: top, w: right - left, h: bottom - top };
}

function thinkFit(glide = false) {
  const bounds = thinkBounds();
  const room = thinkRoom();
  if (!bounds || room.width <= 0) return;
  THINK.touched = false;
  const across = room.width / bounds.w;
  const down = room.height / bounds.h;
  let zoom = Math.min(1, across);
  if (down < zoom && down >= THINK_READABLE) zoom = down;
  zoom = Math.max(0.5, zoom);
  const x = room.left + Math.max(0, (room.width - bounds.w * zoom) / 2) - bounds.x * zoom;
  const y = room.top + Math.max(0, Math.min(THINK_GRID.rise, (room.height - bounds.h * zoom) / 2)) - bounds.y * zoom;
  if (glide) {
    thinkCameraTo(zoom, x, y);
    return;
  }
  cancelAnimationFrame(THINK.camera);
  Object.assign(THINK, { zoom, x, y });
  thinkPaintView();
}

function thinkResized() {
  clearTimeout(THINK.sizer);
  THINK.sizer = setTimeout(() => {
    const width = THINK.canvas.offsetWidth;
    if (!thinkOn() || !THINK.board || !THINK.fitted || !width || width === THINK.size) return;
    const before = THINK.size;
    THINK.size = width;
    if (THINK.touched) {
      thinkKeepIn(before);
      return thinkWires();
    }
    if (THINK.auto) thinkTidy();
    thinkFit();
    thinkWires();
  }, 150);
}

function thinkShow(ids) {
  const boxes = ids.map((id) => thinkBox(id)).filter(Boolean);
  if (!boxes.length || !THINK.canvas.offsetWidth) return;
  const room = thinkRoom();
  const zoom = THINK.zoom;
  const left = Math.min(...boxes.map((box) => box.x)) * zoom + THINK.x;
  const top = Math.min(...boxes.map((box) => box.y)) * zoom + THINK.y;
  const right = Math.max(...boxes.map((box) => box.x + box.w)) * zoom + THINK.x;
  const bottom = Math.max(...boxes.map((box) => box.y + box.h)) * zoom + THINK.y;
  const limit = { left: room.left, top: room.top, right: room.left + room.width, bottom: room.top + room.height };
  let dx = 0;
  let dy = 0;
  if (right > limit.right) dx = limit.right - right;
  if (left + dx < limit.left) dx = limit.left - left;
  if (bottom > limit.bottom) dy = limit.bottom - bottom;
  if (top + dy < limit.top) dy = limit.top - top;
  if (dx || dy) thinkCameraTo(THINK.zoom, THINK.x + dx, THINK.y + dy);
}

function thinkKeepIn(before) {
  const bounds = thinkBounds();
  if (!bounds) return;
  const room = thinkRoom();
  const left = THINK.x + bounds.x * THINK.zoom;
  const right = left + bounds.w * THINK.zoom;
  const over = right - (room.left + room.width);
  if (over <= 0) return;
  const seen = left >= room.left - 1 && right <= before - THINK_GRID.margin + 1;
  if (seen && bounds.w * THINK.zoom > room.width) return thinkFit();
  thinkCameraTo(THINK.zoom, THINK.x - Math.min(over, Math.max(0, left - room.left)), THINK.y);
}

function thinkZoomTo(zoom, at) {
  THINK.touched = true;
  const next = Math.max(0.25, Math.min(2, zoom));
  const point = at || { x: THINK.canvas.offsetWidth / 2, y: THINK.canvas.offsetHeight / 2 };
  const wx = (point.x - THINK.x) / THINK.zoom;
  const wy = (point.y - THINK.y) / THINK.zoom;
  THINK.zoom = next;
  THINK.x = point.x - wx * next;
  THINK.y = point.y - wy * next;
  thinkPaintView();
}

function thinkStep(direction) {
  const now = THINK.camera && THINK.aim ? THINK.aim : THINK.zoom;
  const next = direction > 0 ? THINK_STEPS.find((step) => step > now + 0.001) : [...THINK_STEPS].reverse().find((step) => step < now - 0.001);
  const zoom = Math.max(0.25, Math.min(2, next || now));
  const point = { x: THINK.canvas.offsetWidth / 2, y: THINK.canvas.offsetHeight / 2 };
  THINK.touched = true;
  thinkCameraTo(zoom, point.x - ((point.x - THINK.x) / THINK.zoom) * zoom, point.y - ((point.y - THINK.y) / THINK.zoom) * zoom, null, true);
}

function thinkSnapshot() {
  return JSON.stringify({ nodes: THINK.board.nodes, inbox: THINK.board.inbox });
}

function thinkPush() {
  THINK.auto = false;
  THINK.undos.push(thinkSnapshot());
  if (THINK.undos.length > 100) THINK.undos.shift();
  THINK.redos = [];
}

function thinkHistory(direction) {
  const from = direction < 0 ? THINK.undos : THINK.redos;
  const to = direction < 0 ? THINK.redos : THINK.undos;
  if (!from.length) return;
  to.push(thinkSnapshot());
  const saved = JSON.parse(from.pop());
  THINK.board.nodes = saved.nodes;
  THINK.board.inbox = saved.inbox;
  if (THINK.sel && !thinkNode(THINK.sel)) THINK.sel = null;
  thinkChanged();
}

function thinkChanged() {
  thinkRender();
  thinkSave();
}

function thinkSave() {
  if (!THINK.board || !THINK.path) return;
  THINK.auto = false;
  THINK.pending = { path: THINK.path, board: { version: 1, layout: THINK.board.layout, nodes: THINK.board.nodes, inbox: THINK.board.inbox } };
  clearTimeout(THINK.timer);
  THINK.timer = setTimeout(thinkFlush, 400);
}

function thinkFlush(leaving = null) {
  clearTimeout(THINK.timer);
  const pending = THINK.pending;
  THINK.pending = null;
  if (!pending) return Promise.resolve();
  const body = JSON.stringify(pending);
  const closing = Boolean(leaving && (leaving.type === 'pagehide' || leaving.type === 'visibilitychange'));
  if (closing && navigator.sendBeacon && new TextEncoder().encode(body).length < 60000 && navigator.sendBeacon('/api/board_save', new Blob([body], { type: 'application/json' }))) return Promise.resolve(true);
  return fetch('/api/board_save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, keepalive: closing && body.length < 60000 })
    .then((response) => response.json())
    .then((reply) => {
      if (!reply || !(reply.ok || reply.stale)) throw new Error('not saved');
      THINK.failed = 0;
      return true;
    })
    .catch(() => thinkRetry(pending));
}

function thinkRetry(pending) {
  if (THINK.pending || pending.path !== THINK.path) return false;
  THINK.pending = { path: pending.path, board: { ...pending.board, nodes: THINK.board.nodes, inbox: THINK.board.inbox, layout: THINK.board.layout } };
  THINK.failed = (THINK.failed || 0) + 1;
  if (THINK.failed === 2 && typeof toast === 'function') toast('The board could not be saved', true);
  clearTimeout(THINK.timer);
  THINK.timer = setTimeout(thinkFlush, Math.min(8000, 1000 * 2 ** THINK.failed));
  return false;
}

async function thinkLoad() {
  const essay = S.path;
  if (!essay || THINK.loading === essay || (THINK.board && THINK.path === essay)) return;
  THINK.loading = essay;
  let reply = null;
  try {
    reply = await api('/api/board', { path: essay });
  } catch (error) {
    reply = null;
  }
  if (S.path !== essay || THINK.loading !== essay) return;
  THINK.loading = null;
  if (!reply || !reply.board) return;
  THINK.path = essay;
  THINK.board = reply.board;
  thinkClearWires();
  THINK.sel = null;
  THINK.undos = [];
  THINK.redos = [];
  THINK.fitted = false;
  THINK.drawn = null;
  THINK.auto = false;
  THINK.touched = false;
  if (thinkOn()) thinkRender();
}

function thinkOpened(state) {
  const path = state && state.open ? S.path : null;
  if (path !== THINK.path) {
    thinkFlush();
    THINK.board = null;
    THINK.path = null;
    THINK.sel = null;
    THINK.editing = null;
    THINK.drag = null;
    THINK.tool = 'select';
    THINK.lastCard = null;
    if (THINK.cards) THINK.cards.replaceChildren();
    THINK.els = new Map();
    thinkClearWires();
  }
  if (!path) {
    document.documentElement.classList.remove('think-mode');
    return thinkPaintModes();
  }
  thinkSetMode(thinkModes()[path] === 'think' ? 'think' : 'write', false);
  if (thinkOn()) thinkLoad();
}

function thinkGuessParent(x, y, kind) {
  const thesis = thinkThesis();
  if (kind === 'claim') return thesis ? thesis.id : null;
  let best = null;
  thinkPlacedNodes().forEach((node) => {
    if (node.kind === 'thesis') return;
    const box = thinkBox(node.id);
    if (!box || x < box.x - 20 || x > box.x + box.w + 20 || box.y + box.h > y + 12) return;
    if (!best || box.y + box.h > best.bottom) best = { id: node.id, bottom: box.y + box.h };
  });
  return best ? best.id : null;
}

function thinkBelow(id, width) {
  const box = thinkBox(id);
  let bottom = box.y + box.h;
  thinkDescendants(id).forEach((node) => {
    const kid = thinkBox(node.id);
    if (kid && Math.abs(kid.x + kid.w / 2 - (box.x + box.w / 2)) < box.w / 2) bottom = Math.max(bottom, kid.y + kid.h);
  });
  return { x: Math.round(box.x + (box.w - width) / 2), y: Math.round(bottom + (bottom === box.y + box.h ? 34 : 21)) };
}

function thinkLowest(id) {
  const chain = [thinkNode(id), ...thinkDescendants(id)].filter((node) => thinkBox(node.id));
  let low = chain[0];
  chain.forEach((node) => {
    const a = thinkBox(node.id);
    const b = thinkBox(low.id);
    if (a.y + a.h > b.y + b.h) low = node;
  });
  return low.id;
}

function thinkLinkEvidence(node) {
  const parent = thinkNode(node.parent);
  if (node.kind === 'quote' && parent && parent.kind === 'source') node.evidence = parent.id;
  else if (!node.capture || !thinkNode(node.evidence)) delete node.evidence;
}

function thinkCreate(kind, point, onto) {
  const width = THINK_KINDS[kind].width;
  thinkPush();
  const node = { id: thinkMakeId(), kind, text: '', ref: '', x: Math.round(point.x - width / 2), y: Math.round(point.y - 20), parent: null };
  if (onto && kind !== 'claim') {
    node.parent = thinkLowest(onto);
    Object.assign(node, thinkBelow(onto, width));
  } else node.parent = thinkGuessParent(point.x, point.y, kind);
  thinkLinkEvidence(node);
  THINK.board.nodes.push(node);
  THINK.sel = node.id;
  THINK.lastCard = node.id;
  THINK.tool = 'select';
  THINK.dropped = new Set([node.id]);
  if (onto) thinkLanded(node.id);
  else thinkChanged();
  THINK.dropped = null;
  thinkEdit(node.id, true);
  requestAnimationFrame(() => thinkShow([node.id]));
}

function thinkLanded(id) {
  thinkRender();
  if (thinkMakeRoom(id)) thinkRender();
  thinkSave();
}

function thinkEdit(id, made = false, keep = null) {
  const el = thinkCardEl(id);
  const node = thinkNode(id);
  if (!el || !node) return;
  if (node.kind === 'data') return thinkDataEdit(id, made, keep);
  if (THINK.editing && THINK.editing.id !== id) thinkEndEdit();
  const text = el.querySelector('.tk-text');
  text.contentEditable = 'plaintext-only';
  el.classList.add('tk-editing');
  THINK.editing = keep ? { ...keep, el: text } : { id, text: node.text, made, el: text };
  if (keep) text.textContent = keep.typed;
  text.focus({ preventScroll: true });
  thinkPlaceCaret(text, keep && keep.caret);
}

function thinkEndEdit() {
  const editing = THINK.editing;
  if (!editing) return;
  THINK.editing = null;
  const node = thinkNode(editing.id);
  if (!node) return;
  const kept = editing.data ? thinkDataSave(editing, node) : true;
  const text = editing.data ? (kept ? 'kept' : '') : editing.el.innerText.replace(/\u00a0/g, ' ').replace(/\n{3,}/g, '\n\n').trim();
  if (editing.data && kept) {
    thinkRender();
    if (node.parent && thinkMakeRoom(node.id)) {
      thinkRender();
      thinkSave();
    }
    THINK.canvas.focus({ preventScroll: true });
    return;
  }
  if (!editing.data) node.text = editing.text;
  if (editing.made && !text && node.kind !== 'thesis') {
    const saved = THINK.undos.pop();
    if (saved) {
      const before = JSON.parse(saved);
      THINK.board.nodes = before.nodes;
      THINK.board.inbox = before.inbox;
    }
    THINK.sel = null;
    thinkChanged();
    THINK.canvas.focus({ preventScroll: true });
    return;
  }
  if (text !== editing.text) {
    thinkPush();
    node.text = text;
    thinkSave();
  }
  thinkRender();
  if (text !== editing.text && node.parent && thinkMakeRoom(node.id)) {
    thinkRender();
    thinkSave();
  }
  THINK.canvas.focus({ preventScroll: true });
}

function thinkIsPicked(id) {
  return THINK.sel === id || Boolean(THINK.picked && THINK.picked.has(id));
}

function thinkPickedIds() {
  const ids = new Set(THINK.picked || []);
  if (THINK.sel && thinkNode(THINK.sel)) ids.add(THINK.sel);
  return [...ids].filter((id) => thinkNode(id));
}

function thinkPick(ids, primary = null) {
  THINK.picked = new Set(ids);
  THINK.sel = primary && THINK.picked.has(primary) ? primary : ids.length ? ids[ids.length - 1] : null;
  thinkPaintPicked();
}

function thinkPaintPicked() {
  if (!THINK.cards) return;
  THINK.cards.querySelectorAll('.tk-card').forEach((el) => el.classList.toggle('tk-sel', thinkIsPicked(el.dataset.id)));
  thinkWires();
  thinkPaintInbox();
}

function thinkCopy(cut = false) {
  const ids = thinkPickedIds().filter((id) => thinkNode(id).kind !== 'thesis');
  if (!ids.length) return false;
  const held = new Set(ids);
  const nodes = ids.map((id) => {
    const copy = JSON.parse(JSON.stringify(thinkNode(id)));
    if (!held.has(copy.parent)) copy.parent = null;
    if (!held.has(copy.evidence)) delete copy.evidence;
    return copy;
  });
  const text = nodes.map((node) => [node.text, thinkDataRows(node).map(([label, value]) => `${label}\t${value}`).join('\n')].filter(Boolean).join('\n')).filter(Boolean).join('\n\n');
  THINK.clip = { nodes, text, at: Date.now() };
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text || ' ').catch(() => {});
  if (cut) thinkDeleteMany(ids);
  return true;
}

function thinkPaste(at = null) {
  const clip = THINK.clip;
  if (!clip || !clip.nodes.length || !THINK.board) return;
  const left = Math.min(...clip.nodes.map((node) => node.x));
  const top = Math.min(...clip.nodes.map((node) => node.y));
  const shift = at ? { x: at.x - left, y: at.y - top } : { x: 34, y: 34 };
  const ids = new Map(clip.nodes.map((node) => [node.id, thinkMakeId()]));
  const made = clip.nodes.map((node) => ({ ...JSON.parse(JSON.stringify(node)), id: ids.get(node.id), parent: node.parent ? ids.get(node.parent) : null, evidence: node.evidence ? ids.get(node.evidence) : undefined, x: Math.round(node.x + shift.x), y: Math.round(node.y + shift.y) }));
  made.forEach((node) => {
    if (!node.evidence) delete node.evidence;
  });
  thinkPush();
  THINK.board.nodes.push(...made);
  if (!at) clip.nodes = clip.nodes.map((node) => ({ ...node, x: node.x + shift.x, y: node.y + shift.y }));
  const fresh = made.map((node) => node.id);
  THINK.picked = new Set(fresh);
  THINK.sel = fresh[fresh.length - 1];
  THINK.dropped = new Set(fresh);
  thinkRender();
  THINK.dropped = null;
  thinkSave();
  requestAnimationFrame(() => thinkShow(fresh));
}

function thinkDeleteMany(ids) {
  const gone = new Set(ids.filter((id) => thinkNode(id) && thinkNode(id).kind !== 'thesis'));
  if (!gone.size) return;
  THINK.picked = new Set();
  THINK.sel = null;
  const leaving = thinkCalm() ? [] : [...gone].map(thinkCardEl).filter(Boolean);
  thinkPush();
  THINK.board.nodes.forEach((item) => {
    if (gone.has(item.id)) return;
    let parent = item.parent;
    while (parent && gone.has(parent)) parent = (thinkNode(parent) || {}).parent || null;
    item.parent = parent;
    if (gone.has(item.evidence)) delete item.evidence;
  });
  THINK.board.nodes = THINK.board.nodes.filter((item) => !gone.has(item.id));
  THINK.board.inbox = THINK.board.inbox.filter((item) => !gone.has(item));
  thinkChanged();
  leaving.forEach((el) => {
    el.classList.remove('tk-sel', 'tk-in', 'tk-drop', 'tk-pressed', 'tk-lifted');
    el.classList.add('tk-gone');
    el.removeAttribute('data-id');
    el.setAttribute('aria-hidden', 'true');
    THINK.cards.append(el);
    setTimeout(() => el.remove(), 240);
  });
}

function thinkNudgePicked(dx, dy, again = false) {
  const ids = thinkPickedIds();
  if (!ids.length) return;
  if (!again) thinkPush();
  ids.forEach((id) => {
    const node = thinkNode(id);
    node.x += dx;
    node.y += dy;
  });
  thinkChanged();
}

function thinkUrlTitle(url) {
  try {
    const link = new URL(url);
    const tail = decodeURIComponent(link.pathname.split('/').filter(Boolean).pop() || '')
      .replace(/\.[a-z0-9]{2,5}$/i, '')
      .replace(/[-_+]+/g, ' ')
      .trim();
    if (tail && /[a-z]{3}/i.test(tail) && !/^\d+$/.test(tail)) return tail.charAt(0).toUpperCase() + tail.slice(1);
    return link.hostname.replace(/^www\./, '');
  } catch (error) {
    return url;
  }
}

function thinkRead(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',').pop());
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });
}

async function thinkTake(data, point = null) {
  if (!THINK.board) return;
  const essay = THINK.path;
  const made = [];
  const files = [...(data.files || [])];
  if (files.length) THINK.add.classList.add('busy');
  for (const file of files) {
    let ref = '';
    try {
      const reply = await api('/api/upload', { name: file.name, data: await thinkRead(file) });
      ref = (reply && reply.path) || '';
    } catch (error) {
      ref = '';
    }
    if (ref) made.push({ kind: /^image\//.test(file.type) ? 'image' : 'source', text: file.name.replace(/\.[^.]+$/, ''), ref });
    else if (typeof toast === 'function') toast(`Could not add ${file.name}`, true);
  }
  if (files.length) THINK.add.classList.remove('busy');
  if (!files.length) {
    const uri = (data.getData('text/uri-list') || '').split(/\r?\n/).find((line) => line.trim() && !line.startsWith('#')) || '';
    const text = (data.getData('text/plain') || '').trim();
    const url = (uri || text).trim();
    if (/^https?:\/\/\S+$/i.test(url)) made.push({ kind: THINK_IMAGE.test(url) ? 'image' : 'source', text: thinkUrlTitle(url), ref: url });
    else if (text) made.push({ kind: 'quote', text, ref: '' });
  }
  if (!made.length || THINK.path !== essay || !THINK.board) return;
  thinkPush();
  made.forEach((item, index) => {
    const node = { id: thinkMakeId(), kind: item.kind, text: item.text, ref: item.ref, x: 0, y: 0, parent: null };
    THINK.board.nodes.push(node);
    if (point) {
      const width = THINK_KINDS[node.kind].width;
      node.x = Math.round(point.x - width / 2);
      node.y = Math.round(point.y - 20 + index * 24);
      node.parent = thinkGuessParent(point.x, point.y, node.kind);
      thinkLinkEvidence(node);
    } else THINK.board.inbox.unshift(node.id);
    if (typeof evidenceMade === 'function') evidenceMade(node);
  });
  thinkChanged();
}

function thinkCardAt(event, skip) {
  const hit = document.elementFromPoint(event.clientX, event.clientY);
  const card = hit && hit.closest && hit.closest('#think .tk-card');
  if (!card || card.dataset.id === skip) return null;
  return card;
}

function thinkMarkTarget(card) {
  THINK.cards.querySelectorAll('.tk-target').forEach((el) => el !== card && el.classList.remove('tk-target'));
  if (card) card.classList.add('tk-target');
}

function thinkDown(event) {
  if ((event.button !== 0 && event.button !== 1) || !THINK.board) return;
  const target = event.target;
  if (event.button === 1 || (THINK.space && !target.closest('.tk-rail, .tk-dock'))) {
    event.preventDefault();
    if (THINK.editing) thinkEndEdit();
    cancelAnimationFrame(THINK.camera || 0);
    THINK.drag = { kind: 'pan', start: thinkLocal(event), x: THINK.x, y: THINK.y };
    THINK.canvas.classList.add('tk-panning');
    return;
  }
  if (target.closest('.tk-rail, .tk-dock')) return;
  if (THINK.editing && THINK.editing.el.contains(target)) return;
  if (THINK.editing) thinkEndEdit();
  THINK.canvas.focus({ preventScroll: true });
  const hit = target.closest('.tk-card');
  const card = hit && thinkCardEl(hit.dataset.id);
  const local = thinkLocal(event);
  const point = thinkPoint(event);
  if (THINK.tool !== 'select') {
    event.preventDefault();
    thinkCreate(THINK.tool, point, card ? card.dataset.id : null);
    return;
  }
  if (card && target.closest('.tk-handle')) {
    event.preventDefault();
    THINK.drag = { kind: 'link', id: card.dataset.id, to: point };
    THINK.canvas.classList.add('tk-linking');
    thinkWires();
    return;
  }
  if (card) {
    event.preventDefault();
    const id = card.dataset.id;
    THINK.lastCard = id;
    if (event.shiftKey || event.ctrlKey || event.metaKey) {
      const ids = thinkPickedIds();
      thinkPick(ids.includes(id) ? ids.filter((item) => item !== id) : [...ids, id]);
      return;
    }
    const group = THINK.picked && THINK.picked.size > 1 && thinkIsPicked(id) ? thinkPickedIds() : [id];
    const seen = new Set();
    const moving = [];
    group.forEach((gid) => {
      const node = thinkNode(gid);
      [node, ...(node.kind === 'thesis' || event.altKey ? [] : thinkDescendants(gid))].forEach((item) => {
        if (seen.has(item.id)) return;
        seen.add(item.id);
        moving.push(item);
      });
    });
    if (group.length > 1) THINK.sel = id;
    else thinkPick([id], id);
    THINK.cards.querySelectorAll('.tk-card').forEach((el) => el.classList.toggle('tk-sel', thinkIsPicked(el.dataset.id)));
    thinkPaintInbox();
    THINK.drag = { kind: 'move', id, start: local, moved: false, from: moving.map((item) => [item, item.x, item.y]) };
    if (!thinkCalm()) group.forEach((gid) => thinkCardEl(gid) && thinkCardEl(gid).classList.add('tk-pressed'));
    return;
  }
  event.preventDefault();
  const add = event.shiftKey || event.ctrlKey || event.metaKey;
  if (!add && thinkPickedIds().length) thinkPick([]);
  THINK.drag = { kind: 'marquee', start: local, base: add ? thinkPickedIds() : [], box: null };
}

function thinkInboxDown(event) {
  const item = event.target.closest('.tk-item');
  if (event.button !== 0 || !item || !THINK.board) return;
  event.preventDefault();
  if (THINK.editing) thinkEndEdit();
  THINK.canvas.focus({ preventScroll: true });
  THINK.sel = item.dataset.id;
  THINK.cards.querySelectorAll('.tk-sel').forEach((el) => el.classList.remove('tk-sel'));
  THINK.list.querySelectorAll('.tk-sel').forEach((el) => el.classList.remove('tk-sel'));
  item.classList.add('tk-sel');
  THINK.drag = { kind: 'inbox', id: item.dataset.id, x: event.clientX, y: event.clientY, ghost: null, item };
  return true;
}

function thinkCancelDrag(home = false) {
  const drag = THINK.drag;
  if (!drag) return;
  THINK.drag = null;
  THINK.frozen = null;
  if (drag.kind === 'inbox') thinkGhostHome(drag);
  if (drag.box) thinkMarqueeOff(drag.box);
  if (drag.kind === 'marquee' && home === true) thinkPick(drag.base);
  THINK.canvas.classList.remove('tk-panning', 'tk-moving', 'tk-linking');
  thinkSlotOff();
  THINK.cards.querySelectorAll('.tk-pressed').forEach((el) => el.classList.remove('tk-pressed'));
  thinkMarkTarget(null);
  thinkLetGo();
  if (drag.kind === 'move' && drag.moved && home === true) {
    drag.from.forEach(([node, x, y]) => {
      thinkNudge(node.id, node.x - x, node.y - y, 'home');
      node.x = x;
      node.y = y;
    });
    THINK.undos.pop();
    THINK.drawn = null;
    THINK.dropped = drag.lifted;
    thinkRender();
    THINK.dropped = null;
  } else if (drag.kind === 'move' && drag.moved) thinkDropped(drag);
  else thinkWires();
}

function thinkMarqueeOff(box) {
  box.classList.add('leaving');
  setTimeout(() => box.remove(), 220);
}

function thinkGhostHome(drag) {
  const ghost = drag.ghost;
  const item = (THINK.list && THINK.list.querySelector(`.tk-item[data-id="${CSS.escape(drag.id)}"]`)) || drag.item;
  const done = () => {
    if (ghost) ghost.remove();
    if (item) item.classList.remove('tk-lift');
    if (drag.item) drag.item.classList.remove('tk-lift');
  };
  if (!ghost || !item || !item.isConnected || thinkCalm()) return done();
  const from = ghost.getBoundingClientRect();
  const to = item.getBoundingClientRect();
  const scale = thinkScale();
  const motion = ghost.animate(
    [
      { translate: '0 0', rotate: '-2deg', scale: '1.03' },
      { translate: `${(to.left - from.left) / scale}px ${(to.top - from.top) / scale}px`, rotate: '0deg', scale: '1' },
    ],
    { duration: 280, easing: 'cubic-bezier(0.16, 1, 0.3, 1)', fill: 'forwards' },
  );
  motion.onfinish = done;
  motion.oncancel = done;
}

function thinkPlace(id, onto, point, from = null) {
  const node = thinkNode(id);
  if (!node) return;
  const width = THINK_KINDS[node.kind].width;
  thinkPush();
  THINK.board.inbox = THINK.board.inbox.filter((item) => item !== id);
  if (onto) {
    node.parent = thinkLowest(onto);
    Object.assign(node, thinkBelow(onto, width));
  } else {
    node.x = Math.round(point.x - width / 2);
    node.y = Math.round(point.y - 20);
    node.parent = thinkGuessParent(point.x, point.y, node.kind);
  }
  thinkLinkEvidence(node);
  THINK.sel = id;
  THINK.picked = new Set();
  THINK.lastCard = id;
  if (from) thinkNudge(id, Math.round(from.x - node.x), Math.round(from.y - node.y), 'home');
  THINK.dropped = new Set([id]);
  if (onto) thinkLanded(id);
  else thinkChanged();
  THINK.dropped = null;
}

function thinkPlaceKeyed(id) {
  const onto = THINK.lastCard && thinkCardEl(THINK.lastCard) ? THINK.lastCard : null;
  const box = THINK.canvas.getBoundingClientRect();
  thinkPlace(id, onto, thinkPoint({ clientX: box.left + box.width / 2, clientY: box.top + box.height / 2 }));
  THINK.canvas.focus({ preventScroll: true });
  requestAnimationFrame(() => thinkShow([id]));
}

function thinkDropped(drag) {
  const moved = drag.from.map(([node]) => node);
  const shift = thinkFreeSpot(moved);
  if (shift) {
    moved.forEach((node) => {
      node.x = Math.round(node.x + shift.x);
      node.y = Math.round(node.y + shift.y);
      thinkNudge(node.id, -shift.x, -shift.y, 'glide');
    });
  }
  THINK.dropped = drag.lifted;
  thinkChanged();
  THINK.dropped = null;
}

function thinkSlotSoon(drag) {
  if (drag.slotting) return;
  drag.slotting = requestAnimationFrame(() => {
    drag.slotting = 0;
    if (THINK.drag !== drag) return;
    const moved = drag.from.map(([node]) => node);
    const shift = thinkFreeSpot(moved);
    const boxes = shift ? moved.map((node) => thinkBox(node.id)).filter(Boolean) : [];
    const slot = THINK.slot || (THINK.slot = h('div', { class: 'tk-slots' }));
    if (!slot.isConnected) THINK.world.insertBefore(slot, THINK.cards);
    const left = boxes.length ? Math.min(...boxes.map((box) => box.x)) + shift.x : 0;
    const top = boxes.length ? Math.min(...boxes.map((box) => box.y)) + shift.y : 0;
    const right = boxes.length ? Math.max(...boxes.map((box) => box.x + box.w)) + shift.x : 0;
    const bottom = boxes.length ? Math.max(...boxes.map((box) => box.y + box.h)) + shift.y : 0;
    slot.classList.toggle('on', boxes.length > 0);
    if (boxes.length) Object.assign(slot.style, { left: `${left}px`, top: `${top}px`, width: `${right - left}px`, height: `${bottom - top}px` });
  });
}

function thinkSlotOff() {
  if (THINK.slot) THINK.slot.classList.remove('on');
}

function thinkFreeSpot(moved) {
  const held = new Set(moved.map((node) => node.id));
  const mine = moved.map((node) => thinkBox(node.id)).filter(Boolean);
  const others = thinkPlacedNodes()
    .filter((node) => !held.has(node.id))
    .map((node) => thinkBox(node.id))
    .filter(Boolean);
  const gap = 16;
  const clash = (dx, dy) => mine.some((a) => others.some((b) => a.x + dx < b.x + b.w + gap && b.x < a.x + dx + a.w + gap && a.y + dy < b.y + b.h + gap && b.y < a.y + dy + a.h + gap));
  if (!mine.length || !clash(0, 0)) return null;
  for (let ring = 12; ring <= 900; ring += 12) {
    let best = null;
    for (let step = 0; step < 32; step += 1) {
      const angle = (step / 32) * Math.PI * 2;
      const dx = Math.round(Math.cos(angle) * ring);
      const dy = Math.round(Math.sin(angle) * ring);
      if (!clash(dx, dy) && (!best || Math.abs(dy) < Math.abs(best.y))) best = { x: dx, y: dy };
    }
    if (best) return best;
  }
  return null;
}

function thinkMove(event) {
  THINK.pointer = { clientX: event.clientX, clientY: event.clientY };
  const drag = THINK.drag;
  if (!drag) return;
  if (!event.buttons) return thinkCancelDrag();
  if (drag.kind === 'marquee') {
    const local = thinkLocal(event);
    if (!drag.box && Math.hypot(local.x - drag.start.x, local.y - drag.start.y) < 4) return;
    if (!drag.box) {
      drag.box = h('div', { class: 'tk-marquee' });
      THINK.canvas.append(drag.box);
    }
    const x = Math.min(local.x, drag.start.x);
    const y = Math.min(local.y, drag.start.y);
    const w = Math.abs(local.x - drag.start.x);
    const hgt = Math.abs(local.y - drag.start.y);
    Object.assign(drag.box.style, { left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${hgt}px` });
    const wx = (x - THINK.x) / THINK.zoom;
    const wy = (y - THINK.y) / THINK.zoom;
    const ww = w / THINK.zoom;
    const wh = hgt / THINK.zoom;
    const hits = thinkPlacedNodes()
      .filter((node) => {
        const box = thinkBox(node.id);
        return box && box.x < wx + ww && box.x + box.w > wx && box.y < wy + wh && box.y + box.h > wy;
      })
      .map((node) => node.id);
    const next = [...new Set([...drag.base, ...hits])];
    if (next.join() !== thinkPickedIds().join()) thinkPick(next);
    return;
  }
  if (drag.kind === 'pan') {
    const local = thinkLocal(event);
    THINK.touched = true;
    THINK.x = drag.x + local.x - drag.start.x;
    THINK.y = drag.y + local.y - drag.start.y;
    thinkPaintView();
  } else if (drag.kind === 'move') {
    const local = thinkLocal(event);
    const dx = (local.x - drag.start.x) / THINK.zoom;
    const dy = (local.y - drag.start.y) / THINK.zoom;
    if (!drag.moved && Math.hypot(dx * THINK.zoom, dy * THINK.zoom) < 3) return;
    if (!drag.moved) {
      drag.moved = true;
      thinkPush();
      thinkFreeze();
      THINK.canvas.classList.add('tk-moving');
      drag.lifted = new Set(drag.from.map(([node]) => node.id));
      drag.lifted.forEach((id) => {
        const el = thinkCardEl(id);
        if (el) {
          el.classList.remove('tk-pressed');
          el.classList.add('tk-lifted');
        }
      });
    }
    drag.from.forEach(([node, x, y]) => {
      const nx = Math.round(x + dx);
      const ny = Math.round(y + dy);
      thinkNudge(node.id, node.x - nx, node.y - ny, 'follow');
      node.x = nx;
      node.y = ny;
      const el = thinkCardEl(node.id);
      const off = thinkOffset(node.id);
      if (el) {
        el.style.left = `${node.x + off.x}px`;
        el.style.top = `${node.y + off.y}px`;
      }
    });
    thinkMakeWay(drag);
    thinkSlotSoon(drag);
    thinkSpin();
    thinkWires();
  } else if (drag.kind === 'link') {
    drag.to = thinkPoint(event);
    const card = thinkCardAt(event, drag.id);
    const id = card && card.dataset.id;
    const target = id && !thinkDescendants(drag.id).some((item) => item.id === id) ? id : null;
    if (target !== drag.target && !thinkCalm()) {
      drag.easing = true;
      clearTimeout(drag.easeTimer);
      drag.easeTimer = setTimeout(() => {
        drag.easing = false;
        if (THINK.drag === drag) thinkWires();
      }, 200);
    }
    drag.target = target;
    thinkMarkTarget(target ? card : null);
    thinkWires();
  } else if (drag.kind === 'inbox') {
    if (!drag.ghost && Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;
    if (!drag.ghost) {
      const box = drag.item.getBoundingClientRect();
      drag.ghost = drag.item.cloneNode(true);
      drag.ghost.classList.add('tk-ghost');
      drag.ghost.classList.remove('tk-sel');
      drag.ghost.style.width = `${drag.item.offsetWidth}px`;
      drag.dx = event.clientX - box.left;
      drag.dy = event.clientY - box.top;
      THINK.root.append(drag.ghost);
      drag.item.classList.add('tk-lift');
    }
    const scale = thinkScale();
    const rootBox = THINK.root.getBoundingClientRect();
    drag.ghost.style.left = `${(event.clientX - drag.dx - rootBox.left) / scale}px`;
    drag.ghost.style.top = `${(event.clientY - drag.dy - rootBox.top) / scale}px`;
    const over = document.elementFromPoint(event.clientX, event.clientY);
    const onBoard = Boolean(over && over.closest && over.closest('#think .tk-canvas') && !over.closest('.tk-rail, .tk-dock'));
    drag.ghost.classList.toggle('tk-over', onBoard);
    thinkMarkTarget(onBoard ? thinkCardAt(event, drag.id) : null);
  }
}

function thinkUp(event) {
  const drag = THINK.drag;
  if (!drag) return;
  THINK.drag = null;
  THINK.frozen = null;
  THINK.canvas.classList.remove('tk-panning', 'tk-moving', 'tk-linking');
  thinkSlotOff();
  THINK.cards.querySelectorAll('.tk-pressed').forEach((el) => el.classList.remove('tk-pressed'));
  thinkMarkTarget(null);
  thinkLetGo();
  if (drag.kind === 'marquee') {
    if (drag.box) thinkMarqueeOff(drag.box);
    return;
  }
  if (drag.kind === 'move') {
    if (drag.moved) thinkDropped(drag);
  } else if (drag.kind === 'link') {
    const card = thinkCardAt(event, drag.id);
    const node = thinkNode(drag.id);
    const parent = card ? card.dataset.id : null;
    const loop = parent && thinkDescendants(drag.id).some((item) => item.id === parent);
    const over = document.elementFromPoint(event.clientX, event.clientY);
    const inside = Boolean(over && over.closest && over.closest('#think .tk-canvas'));
    if (node && inside && !loop && parent !== node.parent) {
      thinkPush();
      node.parent = parent;
      thinkLinkEvidence(node);
      THINK.settled = `${parent}>${node.id}`;
      thinkChanged();
      THINK.settled = null;
    } else thinkWires();
  } else if (drag.kind === 'inbox') {
    const over = document.elementFromPoint(event.clientX, event.clientY);
    const onBoard = drag.ghost && over && over.closest && over.closest('#think .tk-canvas') && !over.closest('.tk-rail, .tk-dock');
    const tapped = thinkNode(drag.id);
    if (!drag.ghost && tapped && tapped.kind === 'source' && /^@/.test(tapped.ref || '') && typeof openSourcePeek === 'function' && !event.target.closest('.ev-btn')) {
      drag.item.classList.remove('tk-lift');
      openSourcePeek(tapped.ref.slice(1), drag.item);
      return;
    }
    if (!onBoard || !tapped) return thinkGhostHome(drag);
    const card = thinkCardAt(event, drag.id);
    const spot = drag.ghost.getBoundingClientRect();
    const from = thinkPoint({ clientX: spot.left, clientY: spot.top });
    drag.ghost.remove();
    drag.item.classList.remove('tk-lift');
    thinkPlace(drag.id, card ? card.dataset.id : null, thinkPoint(event), from);
  }
}

function thinkWheel(event) {
  cancelAnimationFrame(THINK.camera || 0);
  if (!thinkOn() || !THINK.board) return;
  event.preventDefault();
  if (event.ctrlKey || event.metaKey) {
    thinkZoomTo(THINK.zoom * Math.exp(-event.deltaY * 0.0022), thinkLocal(event));
    return;
  }
  const scale = event.deltaMode === 1 ? 32 : 1;
  THINK.touched = true;
  THINK.x -= (event.shiftKey ? event.deltaY : event.deltaX) * scale;
  THINK.y -= (event.shiftKey ? 0 : event.deltaY) * scale;
  thinkPaintView();
}

function thinkKeys(event) {
  if (!thinkOn()) return;
  if (typeof HIST !== 'undefined' && HIST.root) return;
  if (document.querySelector('.cmd-back:not(.leaving), #helpSheet:not(.leaving), .keys-back:not(.leaving), #keysSheet:not(.leaving)')) return;
  const mod = event.ctrlKey || event.metaKey;
  const key = event.key.toLowerCase();
  if (THINK.editing) {
    if (!THINK.editing.el.contains(event.target)) return;
    if (THINK.editing.data) {
      if (event.key === 'Escape') {
        event.preventDefault();
        thinkEndEdit();
      } else if (event.key === 'Enter' && !event.isComposing) {
        event.preventDefault();
        THINK.editing.enter(event.target, event.shiftKey || event.ctrlKey);
      }
      event.stopImmediatePropagation();
      return;
    }
    if (event.key === 'Escape' || (event.key === 'Enter' && !event.shiftKey)) {
      event.preventDefault();
      thinkEndEdit();
    }
    event.stopImmediatePropagation();
    return;
  }
  const target = event.target;
  if (target && target.closest && target.closest('input, textarea, select, [contenteditable="true"], [contenteditable="plaintext-only"], #panel, #checkSheet, #palette, #outline, .fmenu, .menu, #appearance')) return;
  if (event.key === 'Escape' && document.querySelector('.fmenu:not(.leaving), #panel:not([hidden]):not(.leaving), #checkSheet:not([hidden]), #appearance:not([hidden]), #palette:not([hidden])')) return;
  const stop = () => {
    event.preventDefault();
    event.stopImmediatePropagation();
  };
  if (event.key === 'Escape' && THINK.drag) {
    stop();
    thinkCancelDrag(true);
    return;
  }
  const item = target && target.closest && target.closest('#think .tk-item');
  if (item && (event.key === 'Enter' || event.key === ' ') && !mod) {
    stop();
    thinkPlaceKeyed(item.dataset.id);
    return;
  }
  if (mod && (key === 'z' || key === 'y')) {
    stop();
    thinkHistory(key === 'y' || event.shiftKey ? 1 : -1);
  } else if (mod && !event.altKey && ['=', '+', '-', '0'].includes(event.key)) {
    stop();
    if (event.key === '0') thinkFit(true);
    else thinkStep(event.key === '-' ? -1 : 1);
  } else if (mod && event.shiftKey && (key === 'p' || key === 'f')) {
    stop();
  } else if (mod && key === 'a' && !event.altKey) {
    stop();
    thinkPick(thinkPlacedNodes().map((node) => node.id));
  } else if (mod && (key === 'c' || key === 'x') && !event.altKey && thinkPickedIds().length) {
    stop();
    thinkCopy(key === 'x');
  } else if (mod && key === 'd' && !event.altKey && thinkPickedIds().length) {
    stop();
    if (thinkCopy()) thinkPaste();
  } else if (mod && key === 'v' && !event.altKey && THINK.clip && THINK.clip.nodes.length && !(navigator.clipboard && navigator.clipboard.readText)) {
    stop();
    thinkPaste(THINK.pointer ? thinkPoint(THINK.pointer) : null);
  } else if (!mod && event.key.startsWith('Arrow') && thinkPickedIds().length) {
    stop();
    const step = event.shiftKey ? 40 : 8;
    thinkNudgePicked(event.key === 'ArrowLeft' ? -step : event.key === 'ArrowRight' ? step : 0, event.key === 'ArrowUp' ? -step : event.key === 'ArrowDown' ? step : 0, event.repeat);
  } else if (event.key === ' ' && !mod) {
    stop();
    THINK.space = true;
    THINK.canvas.classList.add('tk-space');
  } else if ((event.key === 'Delete' || event.key === 'Backspace') && thinkPickedIds().length) {
    stop();
    thinkDeleteMany(thinkPickedIds());
  } else if (event.key === 'Escape') {
    if (THINK.tool !== 'select') THINK.tool = 'select';
    else if (thinkPickedIds().length) {
      THINK.sel = null;
      THINK.picked = new Set();
    } else return;
    stop();
    thinkRender();
  } else if (event.key === 'Enter' && THINK.sel && thinkCardEl(THINK.sel)) {
    stop();
    thinkEdit(THINK.sel);
  } else if (event.key === 'Enter' && THINK.sel && THINK.board.inbox.includes(THINK.sel)) {
    stop();
    thinkPlaceKeyed(THINK.sel);
  } else if (!mod && !event.altKey && event.key.length === 1) {
    event.stopImmediatePropagation();
    const tool = Object.keys(THINK_KEYS).find((name) => THINK_KEYS[name] === event.key.toUpperCase());
    if (!tool || event.repeat) return;
    event.preventDefault();
    thinkArm(tool !== 'select' && THINK.tool === tool ? 'select' : tool);
  }
}

function thinkEvents() {
  const { canvas, root, inbox } = THINK;
  canvas.addEventListener('pointerdown', thinkDown);
  liftPress(inbox, thinkInboxDown, true);
  window.addEventListener('pointermove', thinkMove);
  window.addEventListener('pointerup', thinkUp);
  window.addEventListener('pointercancel', () => thinkCancelDrag(true));
  window.addEventListener('blur', () => {
    thinkCancelDrag();
    THINK.space = false;
    THINK.canvas.classList.remove('tk-space');
  });
  canvas.addEventListener('wheel', thinkWheel, { passive: false });
  canvas.addEventListener('dblclick', (event) => {
    const card = event.target.closest('.tk-card');
    if (card && THINK.tool === 'select') thinkEdit(card.dataset.id);
  });
  canvas.addEventListener('input', () => thinkWires());
  inbox.addEventListener('focusin', (event) => {
    const item = event.target.closest && event.target.closest('.tk-item');
    if (item && inbox.menuMove) inbox.menuMove(item);
  });
  canvas.addEventListener('focusout', (event) => {
    if (THINK.editing && THINK.editing.el.contains(event.target)) setTimeout(() => THINK.editing && !THINK.editing.el.contains(document.activeElement) && !document.querySelector('.menu') && thinkEndEdit(), 0);
  });
  root.addEventListener('dragover', (event) => {
    event.preventDefault();
    event.stopPropagation();
    inbox.classList.toggle('tk-over', inbox.contains(event.target));
  });
  root.addEventListener('dragleave', (event) => {
    if (!inbox.contains(event.relatedTarget)) inbox.classList.remove('tk-over');
  });
  root.addEventListener('drop', (event) => {
    event.preventDefault();
    event.stopPropagation();
    inbox.classList.remove('tk-over');
    thinkTake(event.dataTransfer, canvas.contains(event.target) && !event.target.closest('.tk-rail, .tk-dock') ? thinkPoint(event) : null);
  });
  window.addEventListener('keydown', thinkKeys, true);
  window.addEventListener('keyup', (event) => {
    if (event.key !== ' ' || !THINK.space) return;
    THINK.space = false;
    THINK.canvas.classList.remove('tk-space');
  });
  document.addEventListener(
    'focusin',
    (event) => {
      if (!thinkOn() || !event.target.closest || !event.target.closest('#scroll, #fbar, #dock, #statusbar')) return;
      event.target.blur();
      THINK.canvas.focus({ preventScroll: true });
    },
    true,
  );
  window.addEventListener(
    'paste',
    (event) => {
      if (!thinkOn() || THINK.editing) return;
      const target = event.target;
      if (target && target.closest && target.closest('input, textarea, [contenteditable="true"], #panel, #palette')) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      const pasted = event.clipboardData ? event.clipboardData.getData('text/plain') : '';
      if (THINK.clip && THINK.clip.nodes.length && (pasted || ' ').trim() === (THINK.clip.text || ' ').trim()) {
        thinkPaste(THINK.pointer && THINK.canvas.matches(':hover') ? thinkPoint(THINK.pointer) : null);
        return;
      }
      if (typeof evidencePaste === 'function' && evidencePaste(event.clipboardData)) return;
      thinkTake(event.clipboardData);
    },
    true,
  );
  window.addEventListener('pagehide', thinkFlush);
  document.addEventListener('visibilitychange', (event) => document.visibilityState === 'hidden' && thinkFlush(event));
  new ResizeObserver(thinkResized).observe(canvas);
}

async function thinkWriteFrom() {
  if (!THINK.board || typeof FLOW === 'undefined') return;
  thinkEndEdit();
  thinkFlush();
  const claims = thinkClaims()
    .map((node) => node.text.replace(/\s+/g, ' ').trim())
    .filter(Boolean);
  if (!claims.length) return;
  if (typeof modeSet === 'function') await modeSet('write');
  else thinkSetMode('write');
  if (thinkOn()) return;
  if (!FLOW.on) flowShow(true);
  const { tabs } = tabsList();
  if (tabs.length) {
    const main = tabs.find((tab) => tab.print) || tabs[0];
    if (TABS.index !== main.index) tabsOpen(main.index);
  }
  const plain = (text) => inlinePlain(text).toLowerCase();
  const have = new Set();
  (S.source || '').split('\n').forEach((line) => {
    const found = line.match(/^#\s+(.+?)\s*$/);
    if (found) have.add(plain(found[1]));
  });
  const wanted = [];
  claims.forEach((text) => {
    if (have.has(plain(text))) return;
    have.add(plain(text));
    wanted.push(text);
  });
  const editor = FLOW.editor;
  if (!editor) return;
  const placed = thinkWriteData(wanted.map(plain));
  if (!wanted.length && placed !== null) return thinkScrollTo(placed);
  if (!wanted.length) {
    const first = claims[0] && plain(claims[0]);
    let at = null;
    editor.state.doc.forEach((node, offset) => {
      if (at === null && first && node.type.name === 'heading' && plain(node.textContent) === first) at = offset;
    });
    if (at !== null) thinkScrollTo(at + 1);
    return;
  }
  const { state } = editor;
  const { schema } = state;
  let at = null;
  state.doc.forEach((node, offset) => {
    if (at !== null) return;
    const title = node.textContent.trim().toLowerCase();
    if (node.type.name === 'heading' && node.attrs.level === 1 && FLOW_END.some((word) => title.startsWith(word))) at = offset;
    else if (node.attrs && ['sources', 'bibliography', 'references'].includes(node.attrs.kind)) at = offset;
  });
  if (at === null) at = state.doc.content.size;
  const nodes = [];
  wanted.forEach((text) => {
    nodes.push(schema.nodes.heading.create({ level: 1 }, schema.text(text)), schema.nodes.paragraph.create());
    const claim = thinkClaims().find((node) => node.text.replace(/\s+/g, ' ').trim() === text);
    const tables = (claim ? thinkDescendants(claim.id) : []).filter((node) => node.kind === 'data' && thinkDataRows(node).length).map(thinkDataTable);
    tables.forEach((lines) => {
      try {
        flowDocFrom(flowBlocks(lines, 0)).content.forEach((made) => nodes.push(made));
      } catch (error) {
        return;
      }
    });
  });
  const tr = state.tr.insert(at, nodes);
  const caret = at + nodes[0].nodeSize + 1;
  tr.setSelection(TT.TextSelection.create(tr.doc, caret));
  editor.view.dispatch(tr.scrollIntoView());
  editor.view.focus();
  thinkScrollTo(caret);
  let pos = at;
  const heads = [];
  nodes.forEach((node) => {
    if (node.type.name === 'heading') heads.push(pos);
    pos += node.nodeSize;
  });
  thinkMarkNew(heads);
}

function thinkMarkNew(spots) {
  if (motionCalm()) return;
  const tint = getComputedStyle(document.documentElement).getPropertyValue('--accent-rgb').trim() || '98 113 187';
  setTimeout(() => {
    spots.forEach((pos, index) => {
      let dom = null;
      try {
        dom = FLOW.editor.view.nodeDOM(pos);
      } catch (error) {
        return;
      }
      if (!dom || dom.nodeType !== 1) return;
      dom.animate([{ backgroundColor: `rgb(${tint} / 0.18)` }, { backgroundColor: `rgb(${tint} / 0)` }], { duration: 1600, delay: index * 90, easing: 'cubic-bezier(0.3, 0, 0.2, 1)' });
    });
  }, 380);
}

function thinkWriteData(skip) {
  const editor = FLOW.editor;
  const source = String(S.source || '');
  const jobs = [];
  thinkClaims().forEach((claim) => {
    const name = inlinePlain(claim.text).toLowerCase();
    if (!name || skip.includes(name)) return;
    const tables = thinkDescendants(claim.id).filter((node) => node.kind === 'data' && thinkDataRows(node).length && !source.includes(`Table: ${String(node.text || 'Data').replace(/\|/g, '/').trim()}`));
    if (tables.length) jobs.push({ name, tables });
  });
  if (!jobs.length) return null;
  const heads = [];
  editor.state.doc.forEach((node, offset) => {
    if (node.type.name === 'heading' && node.attrs.level === 1) heads.push({ name: inlinePlain(node.textContent).toLowerCase(), offset });
  });
  const spots = [];
  jobs.forEach((job) => {
    const index = heads.findIndex((head) => head.name === job.name);
    if (index < 0) return;
    const end = index + 1 < heads.length ? heads[index + 1].offset : editor.state.doc.content.size;
    const made = [];
    job.tables.forEach((node) => {
      try {
        flowDocFrom(flowBlocks(thinkDataTable(node), 0)).content.forEach((item) => made.push(item));
      } catch (error) {
        return;
      }
    });
    if (made.length) spots.push({ at: end, made });
  });
  if (!spots.length) return null;
  spots.sort((a, b) => b.at - a.at);
  let tr = editor.state.tr;
  spots.forEach((spot) => {
    tr = tr.insert(spot.at, spot.made);
  });
  editor.view.dispatch(tr);
  return Math.max(1, spots[spots.length - 1].at);
}

function thinkScrollTo(pos) {
  const editor = FLOW.editor;
  const place = () => {
    try {
      const scroll = $('#scroll');
      const top = editor.view.coordsAtPos(Math.min(pos, editor.state.doc.content.size)).top;
      glideScroll(scroll, scroll.scrollTop + top - scroll.getBoundingClientRect().top - 170);
    } catch (error) {
      return;
    }
  };
  editor.chain().setTextSelection(pos).focus(null, { scrollIntoView: false }).run();
  place();
  [120, 600].forEach((wait) => setTimeout(place, wait));
}

function thinkInit() {
  thinkBuildModes();
  thinkBuild();
  const baseLoad = load;
  load = function (state) {
    baseLoad(state);
    thinkOpened(state);
  };
  const baseHome = goHome;
  goHome = async function () {
    thinkFlush();
    return baseHome.apply(this, arguments);
  };
  if (S.path && !document.documentElement.classList.contains('home')) thinkOpened({ open: true });
  thinkFitWatch();
}

function thinkFitWatch() {
  const root = document.documentElement;
  const touch = matchMedia('(pointer: coarse)');
  const names = ['home', 'bar-in', 'bar-out', 'bar-hold', 'flow-mode', 'think-mode'];
  const flags = () => names.filter((name) => root.classList.contains(name)).join();
  let was = flags();
  let timer = 0;
  let tries = 0;
  const refit = () => {
    clearTimeout(timer);
    timer = setTimeout(() => {
      const bar = $('#bar');
      if (!bar || !touch.matches || root.classList.contains('home') || !S.name) return;
      const busy = root.classList.contains('bar-in') || root.classList.contains('bar-hold') || root.classList.contains('bar-out') || bar.getAnimations({ subtree: true }).some((run) => run.playState === 'running' && Number.isFinite(run.effect.getComputedTiming().endTime));
      if (busy && (tries += 1) < 40) return refit();
      tries = 0;
      delete bar.dataset.fit;
      thinkFitTitle();
    }, 140);
  };
  new MutationObserver(() => {
    const now = flags();
    if (now === was) return;
    const shown = was.split(',').includes('bar-hold') && !root.classList.contains('bar-hold');
    was = now;
    if (shown) thinkFitShown();
    if (touch.matches) refit();
  }).observe(root, { attributes: true, attributeFilter: ['class'] });
}

function thinkFitShown() {
  const bar = $('#bar');
  const root = document.documentElement;
  if (!bar || root.classList.contains('home') || root.classList.contains('bar-out') || !S.name) return;
  const moving = root.classList.contains('bar-in');
  root.classList.remove('bar-in');
  delete bar.dataset.fit;
  try {
    thinkFitTitle();
  } finally {
    if (moving) root.classList.add('bar-in');
  }
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', thinkInit);
else thinkInit();
