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
  fingers: new Map(),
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
  thesis: 'Your main point',
  claim: 'One reason',
  counter: 'The other side',
  note: 'A thought',
  source: 'Title or link',
  quote: 'Exact words',
  data: 'What it shows',
  image: 'Caption',
};

const THINK_TYPING = new Set([...'acvxzybiu']);
const THINK_KEYS = { select: 'V', claim: 'C', counter: 'X', note: 'N', source: 'S', quote: 'Q', data: 'D', image: 'I' };

const THINK_TOOLS = [['select'], ['claim', 'counter', 'note'], ['source', 'quote', 'data', 'image']];
const THINK_EVIDENCE = new Set(['source', 'quote', 'data', 'image']);
const THINK_GIVE = ['quote', 'data', 'image'];
const THINK_TABLES = new Set(['table', 'pipetable', 'confusion', 'metrics']);
const THINK_IMAGES = new Set(['figure', 'figures', 'image']);
const THINK_MET = 320;
const THINK_STEPS = [0.25, 0.33, 0.5, 0.67, 0.75, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2];
const THINK_IMAGE = /\.(png|jpe?g|gif|webp|svg|bmp)(\?.*)?$/i;
const THINK_LAYOUT = 2;
const THINK_READABLE = 0.85;
const THINK_GRID = { claim: 288, gap: 55, rise: 89, first: 34, stack: 21, bus: 44, turn: 13, margin: 21, top: 34, dock: 110 };

Object.assign(ICON_SET, {
  tkThink: '<circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><circle cx="12" cy="18" r="2.5"/><path d="M8 7.5l3 8M16 7.5l-3 8"/>',
  tkWrite: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
  tkStar: '<path d="M12 3l2.6 5.6 6 .7-4.5 4.1 1.3 6-5.4-3.1-5.4 3.1 1.3-6L3.4 9.3l6-.7z"/>',
  tkClaim: '<path d="M5 21V4h12l-2.5 4.5L17 13H5"/>',
  tkBook: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z"/><path d="M4 19.5A2.5 2.5 0 0 0 6.5 22H20v-5"/>',
  tkQuote: '<path d="M10.5 12.5H5a1.5 1.5 0 0 1-1.5-1.5V6.5A1.5 1.5 0 0 1 5 5h4a1.5 1.5 0 0 1 1.5 1.5V13c0 3.4-1.8 5.4-5 6.2"/><path d="M20.5 12.5H15a1.5 1.5 0 0 1-1.5-1.5V6.5A1.5 1.5 0 0 1 15 5h4a1.5 1.5 0 0 1 1.5 1.5V13c0 3.4-1.8 5.4-5 6.2"/>',
  tkCounter: '<path d="M3.5 8.5h16M15.5 4.5l4 4-4 4"/><path d="M20.5 15.5h-16M8.5 11.5l-4 4 4 4"/>',
  tkNote: '<path d="M5 4h14v10l-6 6H5z"/><path d="M13 20v-6h6"/>',
  tkChart: '<path d="M4 20V10M10 20V4M16 20v-7M21 20H3"/>',
  tkLink: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  tkFile: '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M9 13h6M9 17h4"/>',
  tkImage: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M21 17l-5-5-9 8"/>',
  tkCursor: '<path d="M4.5 4.5l15 6-6.5 2.5-2.5 6.5z"/>',
  tkInbox: '<path d="M3 13h5l1.5 3h5L16 13h5"/><path d="M5 5h14l2 8v6H3v-6z"/>',
  tkPlus: '<path d="M12 5v14M5 12h14"/>',
  tkMinus: '<path d="M5 12h14"/>',
  tkHistory: '<path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3L4.5 9"/><path d="M4.5 4.5V9H9"/><path d="M12 8.2v4.3l2.9 1.8"/>',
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

function thinkKeepPage(think) {
  const scroll = document.getElementById('scroll');
  const page = think && [...scroll.children].find((el) => !el.hidden);
  const ready = Boolean(page) && S.pages.length > 0 && !FLOW.holding && !FLOW.placing && !FLOW.resuming && page.offsetHeight > 0;
  if (ready) page.style.containIntrinsicSize = `${page.offsetWidth}px ${page.offsetHeight}px`;
  scroll.classList.toggle('page-kept', ready);
}

function thinkSetMode(mode, remember = true) {
  const think = mode === 'think' && Boolean(S.name);
  const root = document.documentElement;
  if (remember) thinkRemember(think ? 'think' : 'write');
  if (think === root.classList.contains('think-mode')) return thinkPaintModes();
  if (!think) thinkEndEdit();
  thinkKeepPage(think);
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
    thinkFlush({ type: 'mode' });
    if (typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor) FLOW.editor.commands.focus(null, { scrollIntoView: false });
  }
}

function thinkPaintModes() {
  const on = thinkOn();
  document.querySelectorAll('#modeSwitch .tk-mode').forEach((button) => button.classList.toggle('on', (button.dataset.mode === 'think') === on));
  if (!on) thinkHistoryClose();
  if (typeof exportMain === 'function') exportMain();
  requestAnimationFrame(thinkFitTitle);
}

function thinkFitBar(bar, box, modes, late = 0) {
  const steps = ['fit-sources', 'fit-check', 'fit-design', 'fit-export', 'fit-caret', 'fit-files'];
  const spare = ['fit-search'];
  bar.classList.remove(...steps, ...spare, 'fit-outline');
  bar.style.removeProperty('zoom');
  bar.style.removeProperty('height');
  bar.style.removeProperty('--hit');
  const right = bar.querySelector('.right');
  if (!right || !modes || !box) return;
  thinkBarMore(bar);
  const tablet = matchMedia('(pointer: coarse)').matches && !document.documentElement.classList.contains('phone');
  const least = tablet ? 180 : 60;
  const tall = bar.offsetHeight;
  if (tablet) bar.style.setProperty('--hit', 'calc(44px / (var(--ui) * 0.9))');
  const lean = thinkModeWidths(modes).tight;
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
    if (short() <= 0) {
      bar.style.removeProperty('--hit');
      return;
    }
    bar.classList.add(step);
  }
  for (const step of tablet ? [] : spare) {
    if (fit() >= 0.9) break;
    bar.classList.add(step);
  }
  if (!tablet && fit() < 0.9) bar.classList.add('fit-outline');
  const zoom = Math.max(0.9, fit());
  if (zoom >= 1) {
    bar.style.removeProperty('--hit');
    return;
  }
  bar.style.zoom = `calc(var(--ui) * ${zoom})`;
  bar.style.height = `${Math.round(tall / zoom)}px`;
  if (tablet) bar.style.setProperty('--hit', `calc(44px / (var(--ui) * ${zoom}))`);
}

function thinkModeWidths(modes) {
  const buttons = modes ? [...modes.querySelectorAll('.tk-mode:not([hidden])')] : [];
  const count = Math.max(1, buttons.length || 3);
  const style = modes ? getComputedStyle(modes) : null;
  const pad = style ? (parseFloat(style.paddingLeft) || 0) + (parseFloat(style.paddingRight) || 0) + (parseFloat(style.borderLeftWidth) || 0) + (parseFloat(style.borderRightWidth) || 0) : 6;
  const unit = buttons.length ? Math.max(38, ...buttons.map((button) => parseFloat(getComputedStyle(button).minWidth) || 0)) : 38;
  const label = Math.max(88, unit);
  return { tight: pad + unit * count, normal: pad + label + unit * (count - 1), labelled: pad + label * count };
}

function thinkBarMore(bar) {
  if (document.getElementById('barMore') || !matchMedia('(pointer: coarse)').matches) return;
  const home = document.getElementById('homeBtn');
  if (!home || home.parentElement !== bar) return;
  const more = h('button', { id: 'barMore', class: 'round', type: 'button', title: 'More', 'aria-haspopup': 'menu', html: icon('more', 18) });
  more.addEventListener('click', () => {
    const choices = [
      { value: 'searchBtn', label: 'Search', fit: 'fit-search' },
      { value: 'outlineBtn', label: 'Outline', fit: 'fit-outline' },
    ].filter((item) => document.getElementById(item.value) && bar.classList.contains(item.fit));
    showMenu(more, choices, null, (id) => {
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

function thinkFitTag(tag, free, gap) {
  if (!tag || !tag.getClientRects().length) return 0;
  const most = Math.max(64, Math.floor(free - 240));
  if (tag.offsetWidth > most) tag.style.maxWidth = `${most}px`;
  return tag.offsetWidth + gap - 4;
}

function thinkFitTitle() {
  const modes = document.getElementById('modeSwitch');
  const title = $('#title');
  const bar = $('#bar');
  const root = document.documentElement;
  const tag = document.getElementById('fileTag');
  if (bar && root.classList.contains('home')) {
    thinkFitBar(bar);
    delete bar.dataset.fit;
  }
  if (!modes || !title || !bar || root.classList.contains('home')) return;
  const fitKey = () => {
    const shown = [...bar.querySelectorAll('.right > *')].filter((el) => el.getClientRects().length);
    const lead = shown[0];
    return `${innerWidth}:${typeof UI !== 'undefined' ? UI.size : 1}:${title.value}:${tag && !tag.hidden ? tag.textContent : ''}:${lead ? Math.round(lead.getBoundingClientRect().left) : 0}:${shown.map((el) => `${el.id}${el.textContent.length}`).join()}`;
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
  const face = mathFlat(title.value);
  const want = Math.ceil(pen.measureText(face || title.placeholder || '').width + pad + 4);
  const words = (face || '').split(/\s+/).filter(Boolean);
  const word = words.length ? Math.ceil(Math.max(...words.map((part) => pen.measureText(part).width)) + pad + 4) : 0;
  const before = box.style.width;
  box.style.transition = 'none';
  box.style.width = '60px';
  if (tag) tag.style.maxWidth = '';
  const grow = thinkExportGrow();
  const late = grow ? parseFloat(grow.effect.getKeyframes().at(-1).width) - document.getElementById('export').offsetWidth || 0 : 0;
  thinkFitBar(bar, box, modes, late);
  bar.dataset.fit = fitKey();
  const scale = bar.getBoundingClientRect().width / Math.max(1, bar.offsetWidth);
  const right = bar.querySelector('.right');
  const shown = right ? [...right.children].filter((el) => el.getClientRects().length) : [];
  const edge = shown.length ? Math.min(...shown.map((el) => el.getBoundingClientRect().left)) : bar.getBoundingClientRect().right;
  const reach = (edge - title.getBoundingClientRect().left) / scale - late;
  const sizes = thinkModeWidths(modes);
  const across = parseFloat(getComputedStyle(bar).columnGap) || 0;
  const tagged = thinkFitTag(tag, reach - sizes.normal, across);
  const seen = reach - tagged;
  const free = (thinkFitTitle.free = seen - (matchMedia('(pointer: coarse)').matches ? 0 : 24));
  box.style.width = before;
  void box.offsetWidth;
  box.style.transition = '';
  const tight = free - sizes.normal - 40 < 160;
  if (tight !== bar.classList.contains('tk-tight')) {
    modes.classList.add('mode-snap');
    bar.classList.toggle('tk-tight', tight);
    void modes.offsetWidth;
    requestAnimationFrame(() => requestAnimationFrame(() => modes.classList.remove('mode-snap')));
  }
  const slack = matchMedia('(pointer: coarse)').matches ? 120 : 0;
  const labelled = !tight && !document.documentElement.classList.contains('phone') && free - sizes.labelled - 40 - slack >= Math.min(want, 360);
  if (labelled !== bar.classList.contains('tk-wide')) {
    if (!labelled) modes.classList.add('mode-snap');
    bar.classList.toggle('tk-wide', labelled);
    if (!labelled) {
      void modes.offsetWidth;
      requestAnimationFrame(() => requestAnimationFrame(() => modes.classList.remove('mode-snap')));
    }
  }
  const shownModes = labelled ? sizes.labelled : tight ? sizes.tight : sizes.normal;
  const start = (box.getBoundingClientRect().left - bar.getBoundingClientRect().left) / scale;
  const centred = Math.floor((bar.clientWidth - shownModes) / 2 - start - tagged - Math.max(12, 2 * across));
  const middle = !tight && centred >= Math.min(want, 280) && (bar.clientWidth + shownModes) / 2 + 12 <= start + reach;
  const room = Math.max(60, Math.min(middle ? centred : Infinity, Math.floor(free - shownModes - Math.max(12, 2 * across))));
  const wrap = title.parentNode.classList.contains('title-wrap') ? title.parentNode : title;
  const view = wrap.querySelector('.title-view');
  if (view && view.dataset.src !== title.value) {
    view.dataset.src = title.value;
    mathFill(view, title.value);
  }
  wrap.style.width = `${Math.round(Math.min(want, room))}px`;
  bar.dataset.fitWidth = wrap.style.width;
  title.style.width = wrap === title ? wrap.style.width : '100%';
  title.style.maxWidth = 'none';
  const two = want > room && word <= room && room >= 140;
  wrap.classList.toggle('two', two);
  const lead = middle ? (bar.clientWidth - shownModes) / 2 - start - tagged - Math.min(want, room) - across : two ? 0 : Math.floor((Math.min(seen, free + 24) - Math.min(want, room) - 2 * across - shownModes) / 2);
  const held = parseFloat(modes.style.marginLeft);
  const free2 = two && !middle;
  modes.style.marginLeft = free2 ? '' : `${Math.abs(held - lead) <= (middle ? 0.5 : 2) ? held : Math.max(0, lead)}px`;
  modes.style.marginRight = free2 ? '' : 'auto';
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
  const rail = h('div', { class: 'tk-rail spill-rail' }, well);
  new ResizeObserver(() => thinkPaintRail()).observe(well);
  THINK_TOOLS.forEach((group, index) => {
    if (index) well.append(h('hr'));
    group.forEach((tool) => {
      const kind = THINK_KINDS[tool];
      const name = kind ? kind.label : 'Select';
      const button = h('button', { type: 'button', class: 'tk-tool round square', 'data-tool': tool, 'aria-label': name, 'aria-keyshortcuts': THINK_KEYS[tool], title: `${name}, key ${THINK_KEYS[tool]}`, html: `${icon(kind ? kind.icon : 'tkCursor', 19)}<span>${name}</span>` });
      button.addEventListener('click', () => thinkArm(THINK.tool === tool ? 'select' : tool));
      well.append(button);
    });
  });
  const label = h('button', { type: 'button', class: 'tk-zoom-label pill quiet small', title: 'Fit', text: '100%' });
  const out = h('button', { type: 'button', class: 'tk-zoom-btn round', title: 'Zoom out', 'aria-label': 'Zoom out', html: icon('tkMinus', 16) });
  const into = h('button', { type: 'button', class: 'tk-zoom-btn round', title: 'Zoom in', 'aria-label': 'Zoom in', html: icon('tkPlus', 16) });
  out.addEventListener('click', () => thinkStep(-1));
  into.addEventListener('click', () => thinkStep(1));
  label.addEventListener('click', () => thinkFit(true, true));
  const go = h('button', { type: 'button', class: 'tk-go pill solid tall', html: `${icon('tkWrite', 16)}<span>Turn into a draft</span>` });
  go.addEventListener('click', thinkWriteFrom);
  const past = h('button', { type: 'button', class: 'tk-past round', title: 'Version history', 'aria-label': 'Version history', html: icon('tkHistory', 17) });
  past.addEventListener('click', thinkHistoryOpen);
  const health = h('button', { type: 'button', class: 'tk-health pill quiet small', hidden: 'hidden', html: '<i class="tk-need-dot" aria-hidden="true"></i><span></span>' });
  health.addEventListener('click', thinkHealthStep);
  const rule = () => h('span', { class: 'tk-dock-rule', 'aria-hidden': 'true' });
  const dock = h('div', { class: 'tk-dock' }, health, h('div', { class: 'tk-zoom' }, rule(), past, rule(), out, label, into, rule()), go);
  const wires = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  wires.setAttribute('class', 'tk-wires');
  const cards = h('div', { class: 'tk-cards' });
  const world = h('div', { class: 'tk-world' }, wires, cards);
  const canvas = h('div', { class: 'tk-canvas', tabindex: '-1' }, world, rail, dock);
  const add = h('button', { type: 'button', class: 'tk-add round', title: 'Add', 'aria-label': 'Add', html: icon('tkPlus', 17) });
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
  Object.assign(THINK, { root, canvas, world, wires, cards, rail, label, inbox, add, go, list, placed, count, health });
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
  mathFill(text, node.text);
  card.append(text);
  if (node.kind === 'data') card.append(thinkDataView(node));
  const from = node.kind === 'quote' && !node.ref && node.evidence ? thinkNode(node.evidence) : null;
  const line = from ? thinkRefLine(from) || from.text : thinkRefLine(node);
  if (line && !['thesis', 'claim', 'image'].includes(node.kind)) card.append(h('div', { class: 'tk-sub', text: line }));
  const part = node.kind === 'claim' && !THINK.plain ? thinkPart(node) : null;
  if (node.kind === 'claim') card.append(thinkFoot(node, card));
  if (part || (node.kind !== 'claim' && thinkInEssay(node))) {
    const words = part ? `${part.words.toLocaleString()} ${part.words === 1 ? 'word' : 'words'}` : 'In the text';
    const jump = thinkCardButton('tk-in pill', `${icon('tkWrite', 12)}<span>${words}</span>`, () => thinkJump(node.id));
    jump.title = 'Show in Write';
    card.querySelector('.tk-tag').append(jump);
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

function thinkCardButton(name, html, run) {
  const button = h('button', { type: 'button', class: name, html });
  button.addEventListener('pointerdown', (event) => event.stopPropagation());
  button.addEventListener('mousedown', (event) => event.preventDefault());
  button.addEventListener('dblclick', (event) => event.stopPropagation());
  button.addEventListener('click', (event) => {
    event.stopPropagation();
    run(button);
  });
  return button;
}

function thinkLead(key, dated = false) {
  const ref = thinkRefTable()[key] || {};
  const name = srcLead(ref.author || ref.publisher) || inlinePlain(ref.title || '') || key;
  return dated && ref.year ? `${name}, ${ref.year}` : name;
}

function thinkCase(claim) {
  const kids = thinkDescendants(claim.id);
  const refs = thinkRefTable();
  const part = THINK.plain ? null : thinkPart(claim);
  const keys = new Set();
  let loose = 0;
  kids.forEach((node) => {
    const key = thinkCiteKey(node);
    if (key && refs[key]) keys.add(key);
    else if (node.kind === 'source') loose += 1;
  });
  if (part) part.keys.forEach((key) => keys.add(key));
  const rest = [];
  const say = (count, one, many = `${one}s`) => count && rest.push(`${count} ${count === 1 ? one : many}`);
  const placed = (kind) => kids.filter((node) => node.kind === kind).length;
  say(loose, 'source');
  say(placed('quote'), 'quote');
  say(placed('data'), 'data set');
  if (part) {
    say(part.tables, 'table');
    say(part.charts, 'chart');
  }
  say(placed('image') + (part && !keys.size && !rest.length ? part.images : 0), 'image');
  return { keys: [...keys], rest, any: Boolean(keys.size || rest.length) };
}

function thinkFoot(node, card) {
  const found = thinkCase(node);
  const foot = h('div', { class: 'tk-meta tk-foot' });
  const weak = THINK.weak || (THINK.weak = new Map());
  if (!found.any) {
    card.classList.add('tk-weak');
    foot.append(thinkNeed(node.id));
    if (!THINK.plain) weak.set(node.id, 0);
    return foot;
  }
  if (!THINK.plain && weak.has(node.id)) {
    const now = performance.now();
    const at = weak.get(node.id) || now;
    if (now - at < THINK_MET && !motionCalm()) {
      weak.set(node.id, at);
      foot.classList.add('tk-met');
      foot.style.setProperty('--tk-met', `${Math.round(at - now)}ms`);
      const ghost = h('span', { class: 'tk-met-was', 'aria-hidden': 'true' }, thinkNeed(node.id));
      ghost.inert = true;
      foot.append(ghost);
    } else weak.delete(node.id);
  }
  const names = found.keys.map((key) => thinkLead(key));
  const twice = new Set(names.filter((name, index) => names.indexOf(name) !== index));
  const label = (key) => thinkLead(key, twice.has(thinkLead(key)));
  const open = (key, anchor) => typeof openSourcePeek === 'function' && openSourcePeek(key, anchor);
  const line = h('span', { class: 'tk-foot-line' });
  found.keys.slice(0, 2).forEach((key, index) => {
    if (index) line.append(', ');
    line.append(thinkCardButton('ev-link tk-cite', thinkEsc(label(key)), (button) => open(key, button)));
  });
  if (found.keys.length > 2) {
    const more = found.keys.slice(2);
    line.append(' ', thinkCardButton('ev-link tk-cite tk-more', `+${more.length}`, (button) => showMenu(button, more.map((key) => ({ value: key, label: thinkEsc(thinkLead(key, true)) })), null, (key) => open(key, button))));
  }
  const rest = found.rest.join(' \u00b7 ');
  if (rest) line.append(`${found.keys.length ? ' \u00b7 ' : ''}${rest}`);
  foot.append(line);
  const add = thinkCardButton('tk-give round', icon('tkPlus', 14), (button) => thinkGiveMenu(button, node.id));
  add.title = 'Add evidence';
  add.setAttribute('aria-label', 'Add evidence');
  foot.append(add);
  return foot;
}

function thinkNeed(id) {
  const button = thinkCardButton('tk-need pill', '<i class="tk-need-dot" aria-hidden="true"></i><span>Add evidence</span>', () => thinkGiveMenu(button, id));
  button.setAttribute('aria-haspopup', 'menu');
  return button;
}

function thinkGiveMenu(button, id) {
  if (openMenu && openMenu.button === button) return closeMenu();
  if (THINK.editing) {
    thinkEndEdit();
    button = thinkCardEl(id).querySelector('.tk-need, .tk-give');
  }
  thinkPick([id], id);
  THINK.lastCard = id;
  const waiting = thinkInboxOrder();
  const choices = waiting.map((item) => {
    const node = thinkNode(item);
    const line = thinkRefLine(node) || THINK_KINDS[node.kind].label;
    return { value: `inbox:${item}`, icon: thinkRefIcon(node), label: `<span class="tk-pick"><b>${thinkEsc(inlinePlain(node.text) || line)}</b>${node.text ? `<small>${thinkEsc(line)}</small>` : ''}</span>` };
  });
  const kinds = waiting.length ? THINK_GIVE : ['source', ...THINK_GIVE];
  kinds.forEach((kind, index) => choices.push({ value: kind, icon: THINK_KINDS[kind].icon, label: THINK_KINDS[kind].label, rule: !index && waiting.length > 0 }));
  showMenu(button, choices, null, (value) => {
    if (value.startsWith('inbox:')) thinkGive(id, value.slice(6));
    else thinkQuick(value, id);
  });
  if (openMenu && openMenu.button === button) openMenu.node.classList.add('tk-give-menu');
  button.focus({ preventScroll: true });
}

function thinkGive(id, item) {
  const row = THINK.list.querySelector(`.tk-item[data-id="${CSS.escape(item)}"]`);
  const box = row && row.getClientRects().length ? row.getBoundingClientRect() : null;
  thinkPlace(item, id, null, box && thinkPoint({ clientX: box.left, clientY: box.top }));
  THINK.canvas.focus({ preventScroll: true });
  requestAnimationFrame(() => (THINK.touched ? thinkShow([id, item]) : thinkFit(true)));
}

function thinkPlain(text) {
  return thinkEven(inlinePlain(String(text || '')));
}

function thinkName(node) {
  return thinkEven(
    mathRuns(node.text)
      .map((run) => (run.tex ? mathTex(run.tex) : run.text.replace(/\\\$/g, '$')))
      .join(''),
  );
}

function thinkEven(text) {
  return text
    .toLowerCase()
    .replace(/[\u2018\u2019]/g, "'")
    .replace(/[\u201c\u201d]/g, '"')
    .replace(/[\u2013\u2014]/g, '-')
    .replace(/\s+/g, ' ')
    .trim();
}

function thinkBlockSort(name) {
  if (THINK_TABLES.has(name)) return 'tables';
  if (THINK_IMAGES.has(name)) return 'images';
  if (!THINK.charts) {
    THINK.charts = new Set(['chart']);
    if (typeof TEMPLATES !== 'undefined') TEMPLATES.forEach((item) => ['Charts', 'Statistics'].includes(item.group) && item.kind && THINK.charts.add(item.kind));
  }
  return THINK.charts.has(name) ? 'charts' : '';
}

function thinkEssayText() {
  const source = (typeof S !== 'undefined' && S.source) || '';
  const exact = (typeof S !== 'undefined' && S.sectionWords) || null;
  if (THINK.essayMemo && THINK.essayMemo.source === source && THINK.essayMemo.exact === exact) return THINK.essayMemo;
  const refs = thinkRefTable();
  const heads = new Set();
  const body = [];
  const parts = new Map();
  const cited = new Set();
  let open = [];
  let cursor = 0;
  const count = (sort) => open.forEach((part) => (part[sort] += 1));
  source.split('\n').forEach((line) => {
    const found = line.match(/^(#{1,4})\s+(.+?)\s*(\{[^}]*\})?\s*$/);
    if (found) {
      const name = thinkPlain(found[2]);
      const level = found[1].length;
      heads.add(name);
      const part = { level, keys: new Set(), tables: 0, charts: 0, images: 0, words: 0 };
      const at = (exact || []).findIndex((row, index) => index >= cursor && row[0] === level && thinkPlain(row[1]) === name);
      if (at >= 0) {
        cursor = at + 1;
        part.exact = true;
        part.words = exact[at][2];
      }
      open = [...open.filter((item) => item.level < level), part];
      if (!parts.has(name)) parts.set(name, part);
      return;
    }
    const block = line.match(/^:::\s*([a-z][\w-]*)/i);
    const sort = block ? thinkBlockSort(block[1].toLowerCase()) : /^Table:\s*\S/.test(line) ? 'tables' : /^!\[[^\]]*\]\(/.test(line) ? 'images' : '';
    if (sort) count(sort);
    if (!/^@[\w:.-]+\s*$/.test(line.trim())) {
      for (const [, key] of line.matchAll(/(?<![\w.])@([\w:-]+(?:\.[\w:-]+)*)/g)) {
        if (!refs[key]) continue;
        cited.add(key);
        open.forEach((part) => part.keys.add(key));
      }
    }
    if (/^[a-z-]+:\s/i.test(line)) return;
    body.push(line);
    const plain = open.length && !line.startsWith(':::') ? thinkPlain(line) : '';
    if (plain) open.forEach((part) => part.exact || (part.words += plain.split(' ').length));
  });
  const flat = thinkPlain(body.join(' '));
  THINK.essayMemo = { source, exact, heads, parts, cited, flat, words: flat ? flat.split(' ').length : 0 };
  return THINK.essayMemo;
}

function thinkPart(claim) {
  return (claim.text && thinkEssayText().parts.get(thinkName(claim))) || null;
}

function thinkUsedIn(node, names = thinkClaims().map(thinkName)) {
  const { parts } = thinkEssayText();
  const key = thinkCiteKey(node);
  const spots = key ? names.flatMap((name, index) => (parts.has(name) && parts.get(name).keys.has(key) ? [index + 1] : [])) : [];
  if (spots.length > 2) return `${spots.length} claims`;
  if (spots.length) return `${spots.length === 1 ? 'Claim' : 'Claims'} ${spots.join(', ')}`;
  return thinkInEssay(node) ? 'In the text' : '';
}

function thinkInboxOrder() {
  const names = thinkClaims().map(thinkName);
  const used = new Map(THINK.board.inbox.map((id) => [id, thinkUsedIn(thinkNode(id), names)]));
  THINK.used = used;
  return [...THINK.board.inbox].sort((a, b) => Boolean(used.get(a)) - Boolean(used.get(b)));
}

function thinkCiteKey(node) {
  const ref = String((node && node.ref) || '');
  return ref.startsWith('@') ? ref.slice(1) : '';
}

function thinkInEssay(node) {
  if (!node || !node.text) return false;
  const essay = thinkEssayText();
  if (!essay.source) return false;
  if (node.kind === 'claim') return essay.heads.has(thinkName(node));
  if (node.kind === 'source') {
    return essay.cited.has(thinkCiteKey(node));
  }
  if (node.kind === 'quote') {
    const words = thinkName(node).split(' ').slice(0, 8).join(' ');
    return words.length > 14 && essay.flat.includes(words);
  }
  if (node.kind === 'image') return Boolean(node.ref) && !String(node.ref).startsWith('@') && essay.source.includes(node.ref);
  return false;
}

function thinkHealth() {
  const weak = thinkClaims().filter((claim) => !thinkCase(claim).any);
  const essay = thinkEssayText();
  const unused = essay.words >= 120 ? thinkPlacedNodes().filter((node) => (node.kind === 'source' || node.kind === 'quote') && node.text && !thinkInEssay(node)) : [];
  return { weak, unused, all: [...weak, ...unused] };
}

function thinkPaintHealth() {
  const chip = THINK.health;
  if (!chip) return;
  const { weak, unused, all } = thinkHealth();
  const parts = [];
  if (weak.length) parts.push(`${weak.length} claim${weak.length === 1 ? '' : 's'} need${weak.length === 1 ? 's' : ''} evidence`);
  if (unused.length) parts.push(`${unused.length} not used yet`);
  chip.hidden = !all.length;
  chip.title = parts.join(', ');
  chip.querySelector('span').textContent = weak.length ? parts[0] : parts.join(', ');
  chip.classList.toggle('tk-health-quiet', !weak.length);
  THINK.healthList = all.map((node) => node.id);
}

function thinkHealthStep() {
  const ids = (THINK.healthList || []).filter((id) => thinkCardEl(id));
  if (!ids.length) return;
  const at = (ids.indexOf(THINK.healthAt) + 1) % ids.length;
  const id = ids[at];
  THINK.healthAt = id;
  thinkPick([id], id);
  thinkShow([id]);
  thinkPulse(id);
}

async function thinkJump(id) {
  const node = thinkNode(id);
  if (!node || typeof FLOW === 'undefined') return;
  thinkEndEdit();
  thinkFlush();
  if (typeof modeSet === 'function') await modeSet('write');
  else thinkSetMode('write');
  if (thinkOn() || !FLOW.editor) return;
  const doc = FLOW.editor.state.doc;
  const want = thinkName(node);
  const key = thinkCiteKey(node);
  const words = want.split(' ').slice(0, 6).join(' ');
  let at = null;
  doc.descendants((item, pos) => {
    if (at !== null) return false;
    if (node.kind === 'claim' && item.type.name === 'heading' && thinkPlain(flowInlineMd(item)) === want) at = pos + 1;
    else if (node.kind === 'source' && key && !item.isTextblock && item.attrs && JSON.stringify(item.attrs).includes(key)) at = pos;
    else if (node.kind === 'source' && key && item.isText && item.text.includes(`@${key}`)) at = pos;
    else if (node.kind === 'quote' && item.isTextblock && words && thinkPlain(flowInlineMd(item)).includes(words)) at = pos + 1;
    else if (node.kind === 'image' && item.attrs && item.attrs.src && node.ref && String(item.attrs.src).includes(node.ref)) at = pos;
    return at === null;
  });
  if (at !== null) thinkScrollTo(Math.max(1, at));
}

function thinkQuickKind(node, sibling) {
  if (!node || node.kind === 'thesis') return 'claim';
  if (sibling) return node.kind;
  if (node.kind === 'claim') {
    const kids = thinkKids(node.id).filter((item) => !THINK.board.inbox.includes(item.id));
    return kids.length ? kids[kids.length - 1].kind : 'note';
  }
  if (node.kind === 'source') return 'quote';
  return node.kind;
}

function thinkQuick(kind, from, sibling = false) {
  const thesis = thinkThesis();
  if (!THINK.board || !thesis) return false;
  const node = from && !THINK.board.inbox.includes(from) ? thinkNode(from) : null;
  const make = kind && kind !== 'select' ? kind : thinkQuickKind(node, sibling);
  const claims = thinkClaims();
  if (make === 'claim' || !claims.length) {
    const ref = node && node.kind === 'claim' ? node : claims[claims.length - 1];
    const row = ref ? thinkRows().find((line) => line.includes(ref)) || [ref] : [];
    const last = row[row.length - 1];
    const box = last ? thinkBox(last.id) : thinkBox(thesis.id);
    if (!box) return false;
    const width = THINK_KINDS.claim.width;
    const point = last ? { x: box.x + box.w + THINK_GRID.gap + width / 2, y: box.y + 20 } : { x: box.x + box.w / 2, y: box.y + box.h + THINK_GRID.rise + 20 };
    thinkCreate('claim', point, null);
    return true;
  }
  let onto = null;
  if (!node) onto = (THINK.lastCard && thinkNode(THINK.lastCard) && thinkNode(THINK.lastCard).kind === 'claim' ? THINK.lastCard : claims[claims.length - 1].id);
  else if (node.kind === 'claim') onto = node.id;
  else if (node.kind === 'source' && make === 'quote' && !sibling) onto = node.id;
  else {
    const parent = thinkNode(node.parent);
    onto = parent && parent.kind !== 'thesis' ? parent.id : node.id;
  }
  const box = thinkBox(onto);
  if (!box) return false;
  thinkCreate(make, { x: box.x + box.w / 2, y: box.y + box.h + 40 }, onto);
  return true;
}

function thinkDataRows(node) {
  return Array.isArray(node.rows) ? node.rows.filter(Array.isArray).map((row) => [String(row[0] ?? ''), String(row[1] ?? '')]) : [];
}

function thinkNumber(value) {
  const clean = String(value)
    .replace(/\s/g, '')
    .replace(/^\u2212/, '-')
    .replace(/%$/, '')
    .replace(/^(-?\d+),(\d{1,2})$/, '$1.$2')
    .replace(/,/g, '');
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
  if (rows.length > 8) box.append(h('div', { class: 'tk-dunit', text: `+${rows.length - 8}` }));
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

function thinkSame(old, made, built = false) {
  made.tkHtml = made.innerHTML;
  if (!old || made.tkHtml !== (built ? old.tkHtml : old.innerHTML) || made.querySelector('input, textarea, select')) return made;
  if (old.className !== made.className) old.className = made.className;
  if (old.style.cssText !== made.style.cssText) old.style.cssText = made.style.cssText;
  return old;
}

function thinkPut(box, nodes) {
  const keep = new Set(nodes);
  [...box.childNodes].forEach((node) => keep.has(node) || node.remove());
  let at = box.firstChild;
  nodes.forEach((node) => {
    if (node === at) at = at.nextSibling;
    else box.insertBefore(node, at);
  });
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
  const made = thinkPlacedNodes().map((node) => thinkSame(THINK.els.get(node.id), thinkCard(node)));
  THINK.memo = null;
  thinkPut(THINK.cards, made);
  THINK.els = new Map(made.map((el) => [el.dataset.id, el]));
  thinkPaintNext();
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
  thinkPaintHealth();
  thinkPaintView();
  if (!THINK.fitted && THINK.canvas.offsetWidth) {
    THINK.fitted = true;
    THINK.size = THINK.canvas.offsetWidth;
    thinkSettle();
    thinkFit();
    thinkStart();
  }
}

function thinkStart() {
  const thesis = thinkThesis();
  if (!thesis || thesis.text || THINK.editing || !THINK.next || !window.matchMedia('(pointer: fine)').matches) return;
  thinkPick([thesis.id], thesis.id);
  thinkEdit(thesis.id);
}

function thinkPaintNext() {
  const thesis = thinkThesis();
  const el = thesis && thinkCardEl(thesis.id);
  THINK.next = null;
  if (!el || thinkClaims().length) return;
  const next = thinkCardButton('tk-next pill', `${icon('tkPlus', 17)}<span>Add a claim</span>`, () => {
    thinkEndEdit();
    thinkQuick('claim', thesis.id);
  });
  next.style.width = `${THINK_KINDS.claim.width}px`;
  THINK.next = next;
  THINK.cards.append(next);
  thinkPlaceNext();
}

function thinkPlaceNext() {
  const box = THINK.next && thinkSeen(thinkThesis().id);
  if (!box) return null;
  const spot = { x: box.x + (box.w - THINK_KINDS.claim.width) / 2, y: box.y + box.h + THINK_GRID.rise };
  THINK.next.style.left = `${spot.x}px`;
  THINK.next.style.top = `${spot.y}px`;
  return spot;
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
  const flat = rail.offsetWidth > rail.offsetHeight;
  const left = flat ? THINK_GRID.margin : rail.offsetLeft + rail.offsetWidth + THINK_GRID.margin;
  const top = flat ? rail.offsetTop + rail.offsetHeight + THINK_GRID.margin : THINK_GRID.top;
  return {
    left,
    top,
    width: THINK.canvas.offsetWidth - left - THINK_GRID.margin,
    height: THINK.canvas.offsetHeight - top - THINK_GRID.dock,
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
    return el ? el.offsetHeight : node.kind === 'claim' ? 100 : 89;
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
    if (THINK.drawn) THINK.drawn.set(id, [x, y]);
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
  const lines = rows.map((row) => row.map((node) => ({ ...thinkSeen(node.id), id: node.id })).filter((box) => Number.isFinite(box.x))).filter((boxes) => boxes.length);
  if (!from || !lines.length) return [];
  const [first, ...later] = lines;
  const tx = from.x + from.w / 2;
  const ty = from.y + from.h;
  const top = Math.min(...first.map((box) => box.y));
  const gutters = first.slice(1).map((box, index) => (first[index].x + first[index].w + box.x) / 2);
  if (!gutters.length) gutters.push(first[0].x + first[0].w + THINK_GRID.gap / 2);
  const gx = gutters.reduce((best, x) => (Math.abs(x - tx) < Math.abs(best - tx) ? x : best));
  const paths = [];
  let end = top;
  later.forEach((boxes, index) => {
    const high = Math.min(...boxes.map((box) => box.y));
    const floor = Math.max(...lines[index].map((box) => box.y + box.h));
    const start = Math.min(high - THINK_GRID.bus, Math.max(top, floor));
    end = Math.max(end, start);
    boxes.forEach((box) => paths.push(thinkWirePath(thinkCurve(gx, start, box.x + box.w / 2, box.y), 'main', thesis.id, box.id)));
  });
  const bend = Math.max(28, (top - ty) / 2);
  paths.unshift(thinkWirePath(`M${tx} ${ty} C${tx} ${ty + bend}, ${gx} ${top - bend}, ${gx} ${top} V${end}`, 'main', thesis.id, 'spine'));
  return paths;
}

function thinkWires() {
  if (!THINK.board || !THINK.wires) return;
  THINK.hot = new Set([...(THINK.picked || []), THINK.sel, THINK.hover].filter(Boolean));
  const paths = thinkWireSpecs();
  const drag = THINK.drag;
  if (drag && drag.kind === 'link' && drag.to) {
    const from = thinkSeen(drag.id);
    const target = drag.target ? thinkSeen(drag.target) : null;
    const start = target ? { x: target.x + target.w / 2, y: target.y + target.h } : drag.to;
    if (from) paths.push({ key: 'live', kind: 'live', cls: `live${target ? ' snap' : ''}${drag.easing ? ' easing' : ''}`, d: thinkCurve(start.x, start.y, from.x + from.w / 2, from.y), a: '', b: '' });
  }
  thinkDrawWires(paths);
}

function thinkWireSpecs() {
  const paths = [];
  const thesis = thinkThesis();
  const rows = thinkRows();
  const later = new Set(rows.slice(1).flat().map((node) => node.id));
  if (thesis && later.size) paths.push(...thinkSpine(thesis, rows));
  if (thesis && THINK.next && THINK.next.parentNode === THINK.cards) {
    const from = thinkSeen(thesis.id);
    const spot = thinkPlaceNext();
    if (from && spot) paths.push(thinkWirePath(thinkCurve(from.x + from.w / 2, from.y + from.h, spot.x + THINK_KINDS.claim.width / 2, spot.y), 'ev', thesis.id, 'next'));
  }
  thinkPlacedNodes().forEach((node) => {
    if (!node.parent || later.has(node.id)) return;
    const from = thinkSeen(node.parent);
    const to = thinkSeen(node.id);
    if (!from || !to) return;
    const parent = thinkNode(node.parent);
    const main = node.kind === 'claim' || parent.kind === 'thesis';
    paths.push(thinkWirePath(thinkCurve(from.x + from.w / 2, from.y + from.h, to.x + to.w / 2, to.y), main ? 'main' : 'ev', node.parent, node.id));
  });
  return paths;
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
  thinkSharpen();
}

function thinkSharpen() {
  clearTimeout(THINK.sharpTimer);
  if (THINK.sharpZoom === THINK.zoom) return;
  THINK.sharpTimer = setTimeout(() => {
    if (!THINK.world || THINK.camera || (THINK.drag && THINK.drag.kind === 'pan')) return thinkSharpen();
    THINK.sharpZoom = THINK.zoom;
    THINK.world.classList.add('tk-sharp');
    requestAnimationFrame(() => requestAnimationFrame(() => THINK.world.classList.remove('tk-sharp')));
  }, 220);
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
  if (!total && typeof blankArt === 'function') {
    if (!THINK.list.querySelector(':scope > .tk-blank')) THINK.list.replaceChildren(h('div', { class: 'tk-blank' }, blankArt('inbox'), h('span', { class: 'bk-text', text: 'Your sources and quotes appear here' })));
  } else {
    const olds = new Map([...THINK.list.children].map((item) => [item.dataset.id, item]));
    thinkPut(THINK.list, thinkInboxOrder().map((id) => {
      const node = thinkNode(id);
      const used = THINK.used.get(id);
      const kind = THINK_KINDS[node.kind];
      const item = h(
        'div',
        { class: `tk-item${THINK.sel === id ? ' tk-sel' : ''}${THINK.drag && THINK.drag.id === id ? ' tk-lift' : ''}`, 'data-id': id, tabindex: '0' },
        h('div', { class: 'tk-item-text' }, mathFill(h('b'), node.text || kind.label), h('small', {}, h('span', { class: `tk-glyph tk-${kind.tone}`, html: icon(thinkRefIcon(node), 13) }), h('span', { class: 'tk-by', text: thinkRefLine(node, true) || kind.label }), used ? h('em', { class: 'tk-used', text: used }) : null)),
      );
      if (typeof evidenceItem === 'function') evidenceItem(node, item);
      const same = thinkSame(olds.get(id), item, true);
      if (same === item) requestAnimationFrame(() => item.querySelectorAll('b, .tk-by').forEach((line) => tipIfClipped(line)));
      return same;
    }));
  }
  if (focused) {
    const again = THINK.list.querySelector(`.tk-item[data-id="${CSS.escape(focused)}"]`);
    if (again) again.focus({ preventScroll: true });
  }
  const evidence = thinkPlacedNodes().filter((node) => THINK_EVIDENCE.has(node.kind) || node.kind === 'counter');
  if (!evidence.length) {
    THINK.placed.replaceChildren();
    return;
  }
  const rows = new Map([...THINK.placed.children].map((row) => [row.dataset.id, row]));
  thinkPut(THINK.placed, [
    h('div', { class: 'tk-sub-head' }, h('span', { text: 'On the board' }), h('span', { text: String(evidence.length) })),
    ...evidence.map((node) => {
      const number = thinkClaimOf(node);
      const row = h('button', { type: 'button', class: 'tk-row list-row', 'data-id': node.id, html: icon(thinkRefIcon(node), 15) }, mathFill(h('span', { class: 'tk-row-text' }), (node.ref && node.ref.startsWith('@') && thinkRefLine(node)) || node.text || THINK_KINDS[node.kind].label), h('em', { text: number ? `Claim ${number}` : '' }));
      row.addEventListener('click', () => thinkReveal(node.id));
      return thinkSame(rows.get(node.id), row, true);
    }),
  ]);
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

function thinkFindItems() {
  return thinkPlacedNodes()
    .filter((node) => node.text)
    .map((node) => {
      const label = inlinePlain(node.text);
      const { icon: iconName, label: hint } = THINK_KINDS[node.kind];
      const run = () => {
        thinkPick([node.id], node.id);
        thinkShow([node.id]);
        thinkPulse(node.id);
      };
      return { label, group: 'Go to', words: label.toLowerCase(), icon: iconName, hint, run };
    });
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

function thinkFit(glide = false, whole = false) {
  const bounds = thinkBounds();
  const room = thinkRoom();
  if (!bounds || room.width <= 0) return;
  THINK.touched = false;
  const across = room.width / bounds.w;
  const down = room.height / bounds.h;
  let zoom = Math.min(1, across);
  if (whole) zoom = Math.max(0.25, Math.min(1, across, down));
  else {
    if (down < zoom) zoom = Math.max(down, Math.min(zoom, THINK_READABLE));
    zoom = Math.max(0.5, zoom);
  }
  const x = room.left + Math.max(0, (room.width - bounds.w * zoom) / 2) - bounds.x * zoom;
  const y = room.top + Math.max(0, Math.min(whole ? room.height : THINK_GRID.rise, (room.height - bounds.h * zoom) / 2)) - bounds.y * zoom;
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

function thinkCaretBox() {
  const { editing } = THINK;
  if (!editing || !editing.el.contains(document.activeElement)) return null;
  if (editing.data) return document.activeElement.getBoundingClientRect();
  const { focusNode, focusOffset } = window.getSelection();
  if (!focusNode || !editing.el.contains(focusNode)) return null;
  const range = document.createRange();
  range.setStart(focusNode, focusOffset);
  return range.getClientRects()[0] || null;
}

function thinkFollow() {
  const box = thinkCaretBox();
  if (!box) return;
  const room = thinkRoom();
  const top = thinkLocal({ clientX: box.left, clientY: box.top }).y;
  const bottom = thinkLocal({ clientX: box.left, clientY: box.bottom }).y;
  const shift = Math.min(0, room.top + room.height - bottom) || Math.max(0, room.top - top);
  if (shift) thinkCameraTo(THINK.zoom, THINK.x, THINK.y + shift, null, true);
}

function thinkScrolled() {
  const { scrollLeft, scrollTop } = THINK.canvas;
  if (!scrollLeft && !scrollTop) return;
  cancelAnimationFrame(THINK.camera || 0);
  THINK.canvas.scrollTo(0, 0);
  THINK.touched = true;
  THINK.x -= scrollLeft;
  THINK.y -= scrollTop;
  thinkPaintView();
  thinkFollow();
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
  saveShown();
}

function thinkTyped(editing) {
  return editing.el.innerText.replace(/\u00a0/g, ' ').replace(/\n{3,}/g, '\n\n').trim();
}

function thinkLive(nodes) {
  const { editing } = THINK;
  const text = editing && !editing.data ? thinkTyped(editing) : '';
  return text ? nodes.map((node) => (node.id === editing.id ? { ...node, text } : node)) : nodes;
}

function thinkFlush(leaving = null) {
  if (leaving && ['pagehide', 'home', 'leave', 'switch', 'mode'].includes(leaving.type)) thinkEndEdit();
  clearTimeout(THINK.timer);
  const pending = THINK.pending;
  if (pending) pending.board.nodes = thinkLive(pending.board.nodes);
  THINK.pending = null;
  const settle = Boolean(leaving && leaving.type);
  if (!pending && !(settle && THINK.unsettled)) return Promise.resolve();
  const body = JSON.stringify(pending ? { ...pending, settle } : { path: THINK.unsettled, settle: true });
  THINK.unsettled = settle ? null : pending.path;
  const closing = Boolean(leaving && (leaving.type === 'pagehide' || leaving.type === 'visibilitychange'));
  if (closing && navigator.sendBeacon && new TextEncoder().encode(body).length < 60000 && navigator.sendBeacon('/api/board_save', new Blob([body], { type: 'application/json' }))) return Promise.resolve(true);
  return thinkSend(pending, body, closing && body.length < 60000);
}

function thinkSend(pending, body, keepalive = false, tries = 0) {
  THINK.sending = (THINK.sending || 0) + 1;
  return fetch('/api/board_save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body, keepalive })
    .then((response) => response.json())
    .then((reply) => {
      if (!reply || !reply.ok) throw new Error('not saved');
      if (!pending || pending.path === THINK.path) THINK.failed = 0;
      return true;
    })
    .catch(() => thinkRetry(pending, body, tries))
    .finally(() => {
      THINK.sending -= 1;
      saveShown();
    });
}

function thinkRetry(pending, body, tries) {
  if (!pending) return false;
  if (pending.path !== THINK.path) {
    if (tries < 5) setTimeout(() => thinkSend(pending, body, false, tries + 1), 2000);
    else toast('The board could not be saved', true);
    return false;
  }
  if (THINK.pending) return false;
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
  if (!reply || !reply.board) {
    setTimeout(() => S.path === essay && thinkOn() && thinkLoad(), 1500);
    return;
  }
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
    thinkFlush({ type: 'switch' });
    thinkHistoryClose();
    THINK.board = null;
    THINK.failed = 0;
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
  THINK.picked = new Set();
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
  text.textContent = keep ? keep.typed : node.text;
  text.classList.remove('has-math');
  text.oninput = thinkSave;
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
  const text = editing.data ? (kept ? 'kept' : '') : thinkTyped(editing);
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
  thinkMarkInbox();
}

function thinkMarkInbox() {
  THINK.list.querySelectorAll('.tk-item').forEach((item) => item.classList.toggle('tk-sel', item.dataset.id === THINK.sel));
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

function thinkPinchAt() {
  const [a, b] = [...THINK.fingers.values()].map(thinkLocal);
  return { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2, apart: Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)) };
}

function thinkFingers(event) {
  if (event.pointerType !== 'touch' || !THINK.board) return;
  if (event.isPrimary) THINK.fingers.clear();
  THINK.fingers.set(event.pointerId, { clientX: event.clientX, clientY: event.clientY });
  if (THINK.fingers.size < 2) return;
  event.preventDefault();
  event.stopPropagation();
  if (THINK.fingers.size === 2) {
    cancelAnimationFrame(THINK.camera || 0);
    thinkCancelDrag(true);
    THINK.drag = { kind: 'pinch', ...thinkPinchAt() };
  }
}

function thinkPinch(drag) {
  const now = thinkPinchAt();
  const ratio = 'ongesturestart' in window ? 1 : now.apart / drag.apart;
  THINK.x += now.x - drag.x;
  THINK.y += now.y - drag.y;
  Object.assign(drag, now);
  thinkZoomTo(THINK.zoom * ratio, now);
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
    thinkMarkInbox();
    THINK.drag = { kind: 'move', id, start: local, moved: false, from: moving.map((item) => [item, item.x, item.y]) };
    if (!thinkCalm()) group.forEach((gid) => thinkCardEl(gid) && thinkCardEl(gid).classList.add('tk-pressed'));
    return;
  }
  event.preventDefault();
  const add = event.shiftKey || event.ctrlKey || event.metaKey;
  if (!add && thinkPickedIds().length) thinkPick([]);
  if (event.pointerType === 'touch') {
    cancelAnimationFrame(THINK.camera || 0);
    THINK.drag = { kind: 'pan', start: local, x: THINK.x, y: THINK.y };
    return;
  }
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
  const finger = THINK.fingers.has(event.pointerId);
  if (finger) THINK.fingers.set(event.pointerId, THINK.pointer);
  const drag = THINK.drag;
  if (!drag) return;
  if (!event.buttons) return thinkCancelDrag();
  if (drag.kind === 'pinch') {
    if (finger) thinkPinch(drag);
    return;
  }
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
  THINK.fingers.delete(event.pointerId);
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
  const { x, y, zoom } = THINK;
  if (event.ctrlKey || event.metaKey) thinkZoomTo(THINK.zoom * Math.exp(-event.deltaY * 0.0022), thinkLocal(event));
  else {
    const scale = event.deltaMode === 1 ? 32 : 1;
    THINK.touched = true;
    THINK.x -= (event.shiftKey ? event.deltaY : event.deltaX) * scale;
    THINK.y -= (event.shiftKey ? 0 : event.deltaY) * scale;
    thinkPaintView();
  }
  const { drag } = THINK;
  if (!drag || drag.kind === 'pinch') return;
  if (drag.kind === 'pan') Object.assign(drag, { start: thinkLocal(event), x: THINK.x, y: THINK.y });
  else if (drag.start) drag.start = { x: ((drag.start.x - x) / zoom) * THINK.zoom + THINK.x, y: ((drag.start.y - y) / zoom) * THINK.zoom + THINK.y };
  thinkMove({ clientX: event.clientX, clientY: event.clientY, buttons: 1 });
}

function thinkKeys(event) {
  if (!thinkOn()) return;
  if (typeof HIST !== 'undefined' && HIST.root) return;
  if (openMenu && THINK.root.contains(openMenu.button)) return;
  if (document.querySelector('.cmd-back:not(.leaving), #helpSheet:not(.leaving), .keys-back:not(.leaving), #keysSheet:not(.leaving)')) return;
  const mod = event.ctrlKey || event.metaKey;
  const key = event.key.toLowerCase();
  if (THINK.editing) {
    if (!THINK.editing.el.contains(event.target)) return;
    if (event.isComposing) {
      event.stopImmediatePropagation();
      return;
    }
    if (mod && key.length === 1 && !THINK_TYPING.has(key)) {
      thinkEndEdit();
      return;
    }
    if (THINK.editing.data) {
      if (event.key === 'Escape') {
        event.preventDefault();
        thinkEndEdit();
      } else if (event.key === 'Enter') {
        event.preventDefault();
        THINK.editing.enter(event.target, event.shiftKey || event.ctrlKey);
      }
      event.stopImmediatePropagation();
      return;
    }
    if ((event.key === 'Tab' && !event.shiftKey) || (event.key === 'Enter' && (event.ctrlKey || event.metaKey))) {
      event.preventDefault();
      event.stopImmediatePropagation();
      const from = THINK.editing.id;
      const sibling = event.key === 'Enter';
      thinkEndEdit();
      if (thinkNode(from)) thinkQuick(null, from, sibling);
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
  if ((event.key === 'Enter' || event.key === ' ') && !mod && target && target.closest && target.closest('#think button')) return;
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
    if (event.key === '0') thinkFit(true, true);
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
  } else if (event.key === 'Tab' && !event.shiftKey && !mod && THINK.sel && thinkCardEl(THINK.sel)) {
    stop();
    thinkQuick(null, THINK.sel);
  } else if (event.key === 'Enter' && !mod && THINK.tool !== 'select') {
    stop();
    thinkQuick(THINK.tool, THINK.sel);
  } else if (event.key === 'Enter' && mod && THINK.sel && thinkCardEl(THINK.sel)) {
    stop();
    thinkQuick(null, THINK.sel, true);
  } else if (event.key === 'Enter' && THINK.sel && thinkCardEl(THINK.sel)) {
    stop();
    thinkEdit(THINK.sel);
  } else if (event.key === 'Enter' && THINK.sel && THINK.board.inbox.includes(THINK.sel)) {
    stop();
    thinkPlaceKeyed(THINK.sel);
  } else if (!mod && !event.altKey && keyLatin(event).length === 1) {
    event.stopImmediatePropagation();
    const tool = Object.keys(THINK_KEYS).find((name) => THINK_KEYS[name] === keyLatin(event).toUpperCase());
    if (!tool || event.repeat) return;
    event.preventDefault();
    thinkArm(tool !== 'select' && THINK.tool === tool ? 'select' : tool);
  }
}

function thinkEvents() {
  const { canvas, root, inbox } = THINK;
  canvas.addEventListener('pointerdown', thinkFingers, true);
  canvas.addEventListener('pointerdown', thinkDown);
  liftPress(inbox, thinkInboxDown, true);
  window.addEventListener('pointermove', thinkMove);
  window.addEventListener('pointerup', thinkUp);
  window.addEventListener('pointercancel', (event) => {
    THINK.fingers.delete(event.pointerId);
    thinkCancelDrag(true);
  });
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
  canvas.addEventListener('input', () => {
    thinkWires();
    thinkFollow();
  });
  canvas.addEventListener('keyup', thinkFollow);
  canvas.addEventListener('scroll', thinkScrolled);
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
  const claims = thinkClaims().filter((node) => node.text.trim());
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
  const have = new Set();
  (S.source || '').split('\n').forEach((line) => {
    const found = line.match(/^#{1,4}\s+(.+?)\s*(\{[^}]*\})?\s*$/);
    if (found) have.add(thinkPlain(found[1]));
  });
  const wanted = [];
  claims.forEach((claim) => {
    const name = thinkName(claim);
    if (have.has(name)) return;
    have.add(name);
    wanted.push(claim);
  });
  const editor = FLOW.editor;
  if (!editor) return;
  const placed = thinkWriteData(wanted.map(thinkName));
  if (!wanted.length && placed !== null) return thinkScrollTo(placed);
  if (!wanted.length) {
    const first = thinkName(claims[0]);
    let at = null;
    editor.state.doc.forEach((node, offset) => {
      if (at === null && node.type.name === 'heading' && thinkPlain(flowInlineMd(node)) === first) at = offset;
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
  wanted.forEach((claim) => {
    nodes.push(schema.nodes.heading.create({ level: 1 }, thinkInline(schema, claim.text.replace(/\s+/g, ' ').trim())), schema.nodes.paragraph.create());
    const tables = thinkDescendants(claim.id).filter((node) => node.kind === 'data' && thinkDataRows(node).length).map(thinkDataTable);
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

function thinkInline(schema, text) {
  return mathRuns(text).map((run) => (run.tex ? schema.nodes.chip.create({ kind: 'math', src: `$${run.tex}$`, label: run.tex }) : schema.text(run.text.replace(/\\\$/g, '$'))));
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
    const name = thinkName(claim);
    if (!name || skip.includes(name)) return;
    const tables = thinkDescendants(claim.id).filter((node) => node.kind === 'data' && thinkDataRows(node).length && !source.includes(`Table: ${String(node.text || 'Data').replace(/\|/g, '/').trim()}`));
    if (tables.length) jobs.push({ name, tables });
  });
  if (!jobs.length) return null;
  const heads = [];
  editor.state.doc.forEach((node, offset) => {
    if (node.type.name === 'heading') heads.push({ name: thinkPlain(flowInlineMd(node)), offset, level: node.attrs.level });
  });
  const spots = [];
  jobs.forEach((job) => {
    const index = heads.findIndex((head) => head.name === job.name);
    if (index < 0) return;
    const next = heads.slice(index + 1).find((head) => head.level <= heads[index].level);
    const end = next ? next.offset : editor.state.doc.content.size;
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
    thinkFlush({ type: 'home' });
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

const THINK_PAGES = { a4: [1123, 794], slide: [1280, 720] };
const THINK_STRIP = 'button, input, textarea, form, .ev-tools, .tk-handle';
const THINK_TILT = { note: -0.6 };
const THINK_MARKS = [
  ['added', 'Added'],
  ['dropped', 'Dropped'],
  ['moved', 'Moved'],
  ['reworded', 'Reworded'],
];
const THINK_XP = { format: 'png', area: 'all', size: 'fit', bg: 'white' };
const THINK_PAST = { root: null, versions: [], from: 0, to: 0, view: null, zoom: 1, x: 0, y: 0, w: 0, h: 0, seq: 0, scene: null };
const THINK_DATA = new Map();

function thinkEsc(text) {
  return String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function thinkNum(value) {
  return String(Math.round(value * 100) / 100);
}

function thinkRgb(value) {
  const cache = thinkRgb.cache || (thinkRgb.cache = new Map());
  if (cache.has(value)) return cache.get(value);
  const pen = thinkRgb.pen || (thinkRgb.pen = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true }));
  pen.clearRect(0, 0, 1, 1);
  pen.fillStyle = '#000000';
  pen.fillStyle = value;
  pen.fillRect(0, 0, 1, 1);
  const [r, g, b, a] = pen.getImageData(0, 0, 1, 1).data;
  const found = a ? { hex: `#${[r, g, b].map((part) => part.toString(16).padStart(2, '0')).join('')}`, a: Math.round((a / 255) * 1000) / 1000 } : { hex: '#000000', a: 0 };
  if (!value || value === 'transparent' || /^rgba\(.*,\s*0\)$/.test(value)) found.a = 0;
  cache.set(value, found);
  return found;
}

function thinkPaint(attr, value) {
  const color = thinkRgb(value);
  if (!color.a) return '';
  return ` ${attr}="${color.hex}"${color.a < 1 ? ` ${attr}-opacity="${color.a}"` : ''}`;
}

function thinkRound(x, y, w, h, r, squircle) {
  r = Math.max(0, Math.min(r, w / 2, h / 2));
  if (!r) return `M${thinkNum(x)} ${thinkNum(y)}h${thinkNum(w)}v${thinkNum(h)}h${thinkNum(-w)}z`;
  const s = squircle ? 0.16 : 0.4477;
  const t = r * s;
  const n = thinkNum;
  return [
    `M${n(x + r)} ${n(y)}`,
    `H${n(x + w - r)}`,
    `C${n(x + w - t)} ${n(y)} ${n(x + w)} ${n(y + t)} ${n(x + w)} ${n(y + r)}`,
    `V${n(y + h - r)}`,
    `C${n(x + w)} ${n(y + h - t)} ${n(x + w - t)} ${n(y + h)} ${n(x + w - r)} ${n(y + h)}`,
    `H${n(x + r)}`,
    `C${n(x + t)} ${n(y + h)} ${n(x)} ${n(y + h - t)} ${n(x)} ${n(y + h - r)}`,
    `V${n(y + r)}`,
    `C${n(x)} ${n(y + t)} ${n(x + t)} ${n(y)} ${n(x + r)} ${n(y)}Z`,
  ].join('');
}

function thinkShadows(value) {
  if (!value || value === 'none') return [];
  const parts = [];
  let depth = 0;
  let start = 0;
  for (let i = 0; i < value.length; i += 1) {
    if (value[i] === '(') depth += 1;
    else if (value[i] === ')') depth -= 1;
    else if (value[i] === ',' && !depth) {
      parts.push(value.slice(start, i));
      start = i + 1;
    }
  }
  parts.push(value.slice(start));
  return parts
    .map((part) => {
      const inset = /\binset\b/.test(part);
      const color = (part.match(/(?:rgba?|color|oklab|oklch|lab|lch|hsla?)\([^)]*\)|#[0-9a-f]{3,8}\b/i) || ['transparent'])[0];
      const sizes = part.replace(color, '').replace('inset', '').trim().split(/\s+/).map(parseFloat).filter(Number.isFinite);
      const [x = 0, y = 0, blur = 0, spread = 0] = sizes;
      return { inset, color, x, y, blur, spread };
    })
    .filter((shadow) => !shadow.inset && thinkRgb(shadow.color).a);
}

function thinkMetrics(cs) {
  const cache = thinkMetrics.cache || (thinkMetrics.cache = new Map());
  const font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  if (cache.has(font)) return cache.get(font);
  const pen = thinkMetrics.pen || (thinkMetrics.pen = document.createElement('canvas').getContext('2d'));
  pen.font = font;
  const probe = pen.measureText('Hg…');
  const ascent = probe.fontBoundingBoxAscent || parseFloat(cs.fontSize) * 0.9;
  const descent = probe.fontBoundingBoxDescent || parseFloat(cs.fontSize) * 0.25;
  const found = { ascent, descent, ratio: ascent / (ascent + descent), dots: pen.measureText('…').width };
  cache.set(font, found);
  return found;
}

function thinkFontAttrs(cs, ctx) {
  ctx.fonts.add(cs.fontFamily);
  const parts = [` font-family="${thinkEsc(cs.fontFamily)}"`, ` font-size="${thinkNum(parseFloat(cs.fontSize))}"`];
  if (cs.fontWeight !== '400') parts.push(` font-weight="${cs.fontWeight}"`);
  if (cs.fontStyle !== 'normal') parts.push(` font-style="${cs.fontStyle}"`);
  if (cs.letterSpacing && cs.letterSpacing !== 'normal' && parseFloat(cs.letterSpacing)) parts.push(` letter-spacing="${thinkNum(parseFloat(cs.letterSpacing))}"`);
  if (cs.fontVariationSettings && cs.fontVariationSettings !== 'normal') parts.push(` style="font-variation-settings:${thinkEsc(cs.fontVariationSettings)}"`);
  if (cs.fontVariantNumeric && cs.fontVariantNumeric !== 'normal') parts.push(` font-variant-numeric="${cs.fontVariantNumeric}"`);
  return parts.join('');
}

function thinkBoxOf(rect, ctx) {
  return { x: (rect.left - ctx.origin.left) / ctx.k, y: (rect.top - ctx.origin.top) / ctx.k, w: rect.width / ctx.k, h: rect.height / ctx.k };
}

function thinkTextLines(node, ctx, limit) {
  const range = document.createRange();
  const data = node.data;
  const lines = [];
  let line = null;
  let index = 0;
  for (const ch of data) {
    const size = ch.length;
    range.setStart(node, index);
    range.setEnd(node, index + size);
    index += size;
    if (ch === '\n' || ch === '\r') continue;
    const rect = range.getClientRects()[0];
    if (!rect || (!rect.width && !rect.height)) continue;
    const box = thinkBoxOf(rect, ctx);
    if (!line || Math.abs(box.y - line.y) > line.h * 0.5) {
      line = { x: box.x, y: box.y, h: box.h, right: box.x + box.w, chars: [] };
      lines.push(line);
    }
    line.chars.push({ ch, x: box.x, right: box.x + box.w });
    line.right = Math.max(line.right, box.x + box.w);
  }
  return lines
    .map((item) => {
      let chars = item.chars;
      let cut = false;
      if (limit != null && chars.some((one) => one.right > limit + 0.5)) {
        chars = chars.filter((one) => one.right <= limit - ctx.dots);
        cut = true;
      }
      while (chars.length && /\s/.test(chars[0].ch)) chars = chars.slice(1);
      while (chars.length && /\s/.test(chars[chars.length - 1].ch)) chars = chars.slice(0, -1);
      if (!chars.length) return null;
      return { x: chars[0].x, y: item.y, h: item.h, right: chars[chars.length - 1].right, text: chars.map((one) => one.ch).join('') + (cut ? '…' : '') };
    })
    .filter(Boolean);
}

function thinkSvgText(node, cs, ctx, limit) {
  const metrics = thinkMetrics(cs);
  ctx.dots = metrics.dots;
  const fill = thinkPaint('fill', cs.color);
  if (!fill) return '';
  const strike = /line-through/.test(cs.textDecorationLine || cs.textDecoration || '');
  const size = parseFloat(cs.fontSize);
  return thinkTextLines(node, ctx, limit)
    .map((line) => {
      const base = line.y + line.h * metrics.ratio;
      const rtl = /[\u0590-\u08ff\ufb1d-\ufdff\ufe70-\ufeff]/.test(line.text);
      let out = `<text x="${thinkNum(rtl ? line.right : line.x)}" y="${thinkNum(base)}"${thinkFontAttrs(cs, ctx)}${fill}${rtl ? ' direction="rtl" unicode-bidi="embed"' : ''} xml:space="preserve">${thinkEsc(line.text)}</text>`;
      if (strike) {
        const mid = base - size * 0.3;
        out += `<path d="M${thinkNum(line.x)} ${thinkNum(mid)}H${thinkNum(line.right)}" fill="none"${thinkPaint('stroke', cs.textDecorationColor || cs.color)} stroke-width="${thinkNum(Math.max(1, size / 12))}" stroke-linecap="round"/>`;
      }
      return out;
    })
    .join('');
}

function thinkSvgEl(el, ctx) {
  const cs = getComputedStyle(el);
  if (cs.display === 'none' || cs.visibility === 'hidden' || Number(cs.opacity) === 0) return '';
  const tag = el.tagName.toLowerCase();
  const box = thinkBoxOf(el.getBoundingClientRect(), ctx);
  const squircle = /squircle|superellipse/.test(cs.cornerShape || '');
  const radius = parseFloat(cs.borderTopLeftRadius) || 0;
  const shape = thinkRound(box.x, box.y, box.w, box.h, radius, squircle);
  const out = [];
  const opacity = Number(cs.opacity);
  if (opacity < 1) out.push(`<g opacity="${thinkNum(opacity)}">`);
  const card = el.classList.contains('tk-card');
  const tilt = card ? THINK_TILT[[...el.classList].map((name) => name.slice(3)).find((name) => name in THINK_TILT)] || 0 : 0;
  if (tilt) out.push(`<g transform="rotate(${tilt} ${thinkNum(box.x + box.w / 2)} ${thinkNum(box.y + box.h / 2)})">`);
  if (tag === 'svg') {
    const clone = el.cloneNode(true);
    clone.setAttribute('x', thinkNum(box.x));
    clone.setAttribute('y', thinkNum(box.y));
    clone.setAttribute('width', thinkNum(box.w));
    clone.setAttribute('height', thinkNum(box.h));
    clone.removeAttribute('class');
    const color = thinkRgb(cs.color);
    out.push(clone.outerHTML.replace(/currentColor/g, color.hex));
  } else {
    const shadows = thinkShadows(cs.boxShadow);
    const fill = thinkPaint('fill', cs.backgroundColor);
    const inline = cs.display === 'inline';
    if (!inline) {
      shadows
        .filter((one) => one.blur || one.x || one.y)
        .forEach((one) => {
          const id = `s${ctx.ids++}`;
          const color = thinkRgb(one.color);
          const deviation = Math.max(0.1, one.blur / 2);
          const lift = Math.max(0, one.blur + Math.abs(one.spread)) * 3 + Math.abs(one.y) + 4;
          ctx.defs.push(`<filter id="${id}" x="${thinkNum(box.x - lift)}" y="${thinkNum(box.y - lift)}" width="${thinkNum(box.w + lift * 2)}" height="${thinkNum(box.h + lift * 2)}" filterUnits="userSpaceOnUse"><feGaussianBlur stdDeviation="${thinkNum(deviation)}"/></filter>`);
          const grow = one.spread;
          out.push(`<path d="${thinkRound(box.x - grow + one.x, box.y - grow + one.y, box.w + grow * 2, box.h + grow * 2, radius + grow, squircle)}" fill="${color.hex}" fill-opacity="${thinkNum(color.a * (one.spread < 0 ? 0.6 : 1))}" filter="url(#${id})"/>`);
        });
    }
    if (fill) {
      if (inline) [...el.getClientRects()].forEach((rect) => {
        const part = thinkBoxOf(rect, ctx);
        out.push(`<path d="${thinkRound(part.x, part.y, part.w, part.h, radius, squircle)}"${fill}/>`);
      });
      else out.push(`<path d="${shape}"${fill}/>`);
    }
    if (!inline) {
      shadows
        .filter((one) => !one.blur && !one.x && !one.y && one.spread > 0)
        .forEach((one) => {
          const half = one.spread / 2;
          out.push(`<path d="${thinkRound(box.x - half, box.y - half, box.w + one.spread, box.h + one.spread, radius + half, squircle)}" fill="none"${thinkPaint('stroke', one.color)} stroke-width="${thinkNum(one.spread)}"/>`);
        });
      const sides = ['Top', 'Right', 'Bottom', 'Left'].map((side) => ({ side, width: parseFloat(cs[`border${side}Width`]) || 0, color: cs[`border${side}Color`], style: cs[`border${side}Style`] }));
      const even = sides.every((one) => one.width === sides[0].width && one.color === sides[0].color && one.style === sides[0].style);
      if (even && sides[0].width && sides[0].style !== 'none' && thinkRgb(sides[0].color).a) {
        const half = sides[0].width / 2;
        out.push(`<path d="${thinkRound(box.x + half, box.y + half, box.w - sides[0].width, box.h - sides[0].width, Math.max(0, radius - half), squircle)}" fill="none"${thinkPaint('stroke', sides[0].color)} stroke-width="${thinkNum(sides[0].width)}"${sides[0].style === 'dashed' ? ' stroke-dasharray="6 5"' : ''}/>`);
      } else
        sides.forEach((one) => {
          if (!one.width || one.style === 'none' || !thinkRgb(one.color).a) return;
          const rect = { Top: [box.x, box.y, box.w, one.width], Bottom: [box.x, box.y + box.h - one.width, box.w, one.width], Left: [box.x, box.y, one.width, box.h], Right: [box.x + box.w - one.width, box.y, one.width, box.h] }[one.side];
          out.push(`<rect x="${thinkNum(rect[0])}" y="${thinkNum(rect[1])}" width="${thinkNum(rect[2])}" height="${thinkNum(rect[3])}"${thinkPaint('fill', one.color)}/>`);
        });
    }
    if (tag === 'img') {
      const data = THINK_DATA.get(el.currentSrc || el.src);
      if (data) {
        const fit = cs.objectFit === 'cover' ? 'xMidYMid slice' : cs.objectFit === 'fill' ? 'none' : 'xMidYMid meet';
        out.push(`<image href="${data}" x="${thinkNum(box.x)}" y="${thinkNum(box.y)}" width="${thinkNum(box.w)}" height="${thinkNum(box.h)}" preserveAspectRatio="${fit}"/>`);
      }
    } else {
      const clip = !inline && /hidden|clip/.test(`${cs.overflowX} ${cs.overflowY}`);
      if (clip) {
        const id = `c${ctx.ids++}`;
        ctx.defs.push(`<clipPath id="${id}"><path d="${shape}"/></clipPath>`);
        out.push(`<g clip-path="url(#${id})">`);
      }
      const limit = cs.textOverflow === 'ellipsis' && el.scrollWidth > el.clientWidth + 1 ? box.x + box.w - (parseFloat(cs.paddingRight) || 0) : null;
      el.childNodes.forEach((child) => {
        if (child.nodeType === Node.TEXT_NODE) {
          if (child.data.trim()) out.push(thinkSvgText(child, cs, ctx, limit));
        } else if (child.nodeType === Node.ELEMENT_NODE) out.push(thinkSvgEl(child, ctx));
      });
      if (clip) out.push('</g>');
    }
  }
  if (tilt) out.push('</g>');
  if (opacity < 1) out.push('</g>');
  return out.join('');
}

function thinkStage(board, { decorate = null, print = false } = {}) {
  const fields = ['plain', 'board', 'els', 'cards', 'springs', 'frozen', 'memo', 'hot', 'picked', 'sel', 'drag', 'dropped', 'hover', 'editing'];
  const keep = Object.fromEntries(fields.map((key) => [key, THINK[key]]));
  const cards = h('div', { class: 'tk-cards' });
  const probe = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  probe.setAttribute('class', 'tk-wires');
  probe.innerHTML = '<path class="main" d="M0 0"/><path class="ev" d="M0 0"/>';
  const stage = h('div', { class: `tk-stage${print ? ' tk-print' : ''}`, 'aria-hidden': 'true' }, probe, cards);
  if (print && ['dark', 'ink'].includes(document.documentElement.dataset.theme)) stage.dataset.theme = 'light';
  document.body.append(stage);
  try {
    Object.assign(THINK, { plain: board !== keep.board, board, els: new Map(), cards, springs: null, frozen: null, memo: {}, hot: new Set(), picked: new Set(), sel: null, drag: null, dropped: null, hover: null, editing: null });
    const made = thinkPlacedNodes().map((node) => {
      const card = thinkCard(node);
      card.querySelectorAll('.tk-cite').forEach((el) => el.replaceWith(h('span', { text: el.textContent })));
      card.querySelectorAll(THINK_STRIP).forEach((el) => el.remove());
      if (decorate) decorate(node, card);
      return card;
    });
    cards.append(...made);
    THINK.els = new Map(made.map((el) => [el.dataset.id, el]));
    const wires = thinkWireSpecs();
    const boxes = new Map();
    made.forEach((el) => {
      const box = thinkSeen(el.dataset.id);
      if (box) boxes.set(el.dataset.id, box);
    });
    return { stage, cards, probe, wires, boxes };
  } finally {
    Object.assign(THINK, keep);
  }
}

async function thinkDataUrl(url) {
  if (THINK_DATA.has(url)) return THINK_DATA.get(url);
  let data = '';
  try {
    const blob = await (await fetch(url)).blob();
    data = await new Promise((done) => {
      const reader = new FileReader();
      reader.onload = () => done(String(reader.result || ''));
      reader.onerror = () => done('');
      reader.readAsDataURL(blob);
    });
  } catch (error) {
    data = '';
  }
  THINK_DATA.set(url, data);
  return data;
}

async function thinkFontCss(families) {
  const wanted = new Set();
  families.forEach((list) => list.split(',').forEach((name) => wanted.add(name.replace(/['"]/g, '').trim().toLowerCase())));
  const rules = [];
  for (const sheet of [...document.styleSheets]) {
    let list = [];
    try {
      list = [...sheet.cssRules];
    } catch (error) {
      continue;
    }
    for (const rule of list) {
      if (!(rule instanceof CSSFontFaceRule)) continue;
      const family = rule.style.getPropertyValue('font-family').replace(/['"]/g, '').trim();
      if (!wanted.has(family.toLowerCase())) continue;
      const found = rule.style.getPropertyValue('src').match(/url\(\s*["']?([^"')]+)["']?\s*\)/);
      if (!found) continue;
      const data = await thinkDataUrl(new URL(found[1], sheet.href || location.href).href);
      if (!data) continue;
      const weight = rule.style.getPropertyValue('font-weight') || 'normal';
      const style = rule.style.getPropertyValue('font-style') || 'normal';
      rules.push(`@font-face{font-family:'${family}';src:url(${data}) format('woff2');font-weight:${weight};font-style:${style}}`);
    }
  }
  return rules.join('');
}

function thinkDiff(older, newer) {
  const placed = (board) => {
    const inbox = new Set((board && board.inbox) || []);
    return new Map(((board && board.nodes) || []).filter((node) => !inbox.has(node.id)).map((node) => [node.id, node]));
  };
  const before = placed(older);
  const after = placed(newer);
  const out = { added: [], dropped: [], moved: [], reworded: [] };
  after.forEach((node, id) => {
    const was = before.get(id);
    if (!was) return out.added.push(id);
    if (Math.hypot((node.x || 0) - (was.x || 0), (node.y || 0) - (was.y || 0)) > 40 || (node.parent || null) !== (was.parent || null)) out.moved.push(id);
    if (String(node.text || '').trim() !== String(was.text || '').trim()) out.reworded.push(id);
  });
  before.forEach((node, id) => after.has(id) || out.dropped.push(id));
  return out;
}

function thinkMerge(older, newer) {
  const diff = older ? thinkDiff(older, newer) : { added: [], dropped: [], moved: [], reworded: [] };
  const inbox = new Set(newer.inbox || []);
  const nodes = (newer.nodes || []).filter((node) => !inbox.has(node.id)).map((node) => ({ ...node }));
  if (older) diff.dropped.forEach((id) => nodes.push({ ...older.nodes.find((node) => node.id === id) }));
  const was = new Map(older ? older.nodes.map((node) => [node.id, node]) : []);
  return { board: { version: 1, layout: newer.layout, nodes, inbox: [] }, diff, was };
}

function thinkMarker(diff, was) {
  const marks = new Map();
  Object.entries(diff).forEach(([kind, ids]) => ids.forEach((id) => marks.set(id, [...(marks.get(id) || []), kind])));
  return (node, card) => {
    const kinds = marks.get(node.id);
    if (!kinds) return;
    card.classList.add('tk-x', ...kinds.map((kind) => `tk-x-${kind}`));
    const tag = card.querySelector('.tk-tag');
    if (tag) tag.append(...kinds.map((kind) => h('span', { class: `tk-x-chip tk-x-${kind}`, text: THINK_MARKS.find(([key]) => key === kind)[1] })));
    if (kinds.includes('reworded')) {
      const text = card.querySelector('.tk-text');
      const old = was.get(node.id);
      if (text && old) text.before(mathFill(h('div', { class: 'tk-was' }), String(old.text || '').trim()));
    }
  };
}

function thinkExtent(boxes) {
  const list = [...boxes];
  if (!list.length) return { x: 0, y: 0, w: 400, h: 240 };
  const left = Math.min(...list.map((box) => box.x));
  const top = Math.min(...list.map((box) => box.y));
  const right = Math.max(...list.map((box) => box.x + box.w));
  const bottom = Math.max(...list.map((box) => box.y + box.h));
  return { x: left, y: top, w: right - left, h: bottom - top };
}

function thinkEdgePoint(box, toward) {
  const cx = box.x + box.w / 2;
  const cy = box.y + box.h / 2;
  const dx = toward.x - cx;
  const dy = toward.y - cy;
  if (!dx && !dy) return { x: cx, y: cy };
  const scale = Math.min(Math.abs((box.w / 2 + 6) / (dx || 1e-9)), Math.abs((box.h / 2 + 6) / (dy || 1e-9)));
  return { x: cx + dx * scale, y: cy + dy * scale };
}

async function thinkScene(board, { older = null, print = false, picked = null } = {}) {
  let source = board;
  if (picked && picked.size) {
    const keepIds = new Set(picked);
    source = { ...board, nodes: board.nodes.filter((node) => keepIds.has(node.id)), inbox: [] };
  }
  const merged = older !== undefined && older !== null ? thinkMerge(older, source) : null;
  const staged = thinkStage(merged ? merged.board : source, { decorate: merged ? thinkMarker(merged.diff, merged.was) : null, print });
  try {
    await Promise.all([...staged.cards.querySelectorAll('img')].map((img) => thinkDataUrl(img.currentSrc || img.src)));
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    const origin = staged.cards.getBoundingClientRect();
    const ctx = { origin, k: origin.width / Math.max(1, staged.cards.offsetWidth) || 1, defs: [], ids: 0, fonts: new Set(), dots: 0 };
    const parts = [];
    const arrows = [];
    const extents = [...staged.boxes.values()];
    const stage = getComputedStyle(staged.stage);
    const move = thinkRgb(stage.getPropertyValue('--tk-x-arrow').trim() || '#4f46e5');
    if (merged) {
      merged.diff.moved.forEach((id) => {
        const old = merged.was.get(id);
        const now = staged.boxes.get(id);
        if (!old || !now) return;
        const ghost = { x: old.x, y: old.y, w: now.w, h: now.h };
        extents.push(ghost);
        parts.push(`<path d="${thinkRound(ghost.x, ghost.y, ghost.w, ghost.h, 18, true)}" fill="${move.hex}" fill-opacity="0.06" stroke="${move.hex}" stroke-opacity="0.55" stroke-width="1.5" stroke-dasharray="6 5"/>`);
        const a = thinkEdgePoint(ghost, { x: now.x + now.w / 2, y: now.y + now.h / 2 });
        const b = thinkEdgePoint(now, { x: ghost.x + ghost.w / 2, y: ghost.y + ghost.h / 2 });
        const bend = Math.min(60, Math.hypot(b.x - a.x, b.y - a.y) / 4);
        const mx = (a.x + b.x) / 2 - ((b.y - a.y) / Math.max(1, Math.hypot(b.x - a.x, b.y - a.y))) * bend;
        const my = (a.y + b.y) / 2 + ((b.x - a.x) / Math.max(1, Math.hypot(b.x - a.x, b.y - a.y))) * bend;
        ctx.arrow = true;
        const overlap = ghost.x < now.x + now.w && now.x < ghost.x + ghost.w && ghost.y < now.y + now.h && now.y < ghost.y + ghost.h;
        (overlap ? parts : arrows).push(`<path d="M${thinkNum(a.x)} ${thinkNum(a.y)}Q${thinkNum(mx)} ${thinkNum(my)} ${thinkNum(b.x)} ${thinkNum(b.y)}" fill="none" stroke="${move.hex}" stroke-width="2.2" stroke-linecap="round" marker-end="url(#tkArrow)"/>`);
      });
      if (ctx.arrow) ctx.defs.push(`<marker id="tkArrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" stroke="${move.hex}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></marker>`);
    }
    const [main, ev] = staged.probe.querySelectorAll('path');
    const looks = { main: getComputedStyle(main), ev: getComputedStyle(ev) };
    const wires = staged.wires
      .map((spec) => {
        const look = looks[spec.kind === 'ev' ? 'ev' : 'main'];
        const dash = look.strokeDasharray && look.strokeDasharray !== 'none' ? ` stroke-dasharray="${look.strokeDasharray.replace(/px/g, '')}"` : '';
        return `<path d="${spec.d}" fill="none"${thinkPaint('stroke', look.stroke)} stroke-width="${thinkNum(parseFloat(look.strokeWidth) || 2)}" stroke-linecap="round"${dash}/>`;
      })
      .join('');
    parts.unshift(wires);
    const cards = [...staged.cards.querySelectorAll(':scope > .tk-card')];
    cards.sort((a, b) => Number(b.classList.contains('tk-x-dropped')) - Number(a.classList.contains('tk-x-dropped'))).forEach((card) => parts.push(thinkSvgEl(card, ctx)));
    parts.push(...arrows);
    const fonts = await thinkFontCss(ctx.fonts);
    return { body: parts.join(''), defs: ctx.defs.join(''), fonts, bounds: thinkExtent(extents), diff: merged ? merged.diff : null };
  } finally {
    staged.stage.remove();
  }
}

function thinkWhen(at, short = false, exact = false) {
  const date = new Date(at);
  if (Number.isNaN(date.getTime())) return '';
  const options = short ? { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' } : { day: 'numeric', month: 'short', year: 'numeric', hour: 'numeric', minute: '2-digit' };
  if (exact) options.second = '2-digit';
  return dateText(date, options);
}

function thinkSpan(from, to) {
  const exact = thinkWhen(from.at) === thinkWhen(to.at);
  return `${thinkWhen(from.at, false, exact)}  →  ${thinkWhen(to.at, false, exact)}`;
}

function thinkHeader(head, width, ctx) {
  if (!head) return { svg: '', height: 0 };
  const face = "'Segoe UI', system-ui, sans-serif";
  ctx.fonts.add(face);
  const parts = [`<text x="0" y="22" font-family="${thinkEsc(face)}" font-size="20" font-weight="700" fill="#1f2328">${thinkEsc(head.title)}</text>`];
  if (head.sub) parts.push(`<text x="0" y="44" font-family="${thinkEsc(face)}" font-size="13" fill="#5f6368">${thinkEsc(head.sub)}</text>`);
  const tones = { added: '#1e8e3e', dropped: '#d93025', moved: thinkRgb(head.move || '#4f46e5').hex, reworded: '#c25e00' };
  const pen = thinkMetrics.pen || (thinkMetrics.pen = document.createElement('canvas').getContext('2d'));
  pen.font = `600 12px ${face}`;
  let right = width;
  [...THINK_MARKS].reverse().forEach(([kind, label]) => {
    const count = head.diff ? head.diff[kind].length : 0;
    if (!count) return;
    const text = `${label} ${count}`;
    const w = pen.measureText(text).width + 22;
    right -= w;
    parts.push(`<rect x="${thinkNum(right)}" y="12" width="${thinkNum(w)}" height="24" rx="12" fill="${tones[kind]}" fill-opacity="0.12"/>`);
    parts.push(`<text x="${thinkNum(right + 11)}" y="28.5" font-family="${thinkEsc(face)}" font-size="12" font-weight="600" fill="${tones[kind]}">${thinkEsc(text)}</text>`);
    right -= 8;
  });
  return { svg: parts.join(''), height: head.sub ? 72 : 48 };
}

function thinkPage(scene, { size = 'fit', bg = 'white', head = null, wide = null } = {}) {
  const ctx = { fonts: new Set() };
  const pad = 28;
  const bounds = { x: scene.bounds.x - pad, y: scene.bounds.y - pad, w: scene.bounds.w + pad * 2, h: scene.bounds.h + pad * 2 };
  let width;
  let height;
  let margin;
  if (size === 'fit') {
    margin = 24;
    width = Math.max(bounds.w + margin * 2, head ? 560 : 0);
    const top = thinkHeader(head, width - margin * 2, ctx).height;
    height = bounds.h + margin * 2 + top;
  } else {
    const [long, short] = THINK_PAGES[size] || THINK_PAGES.a4;
    const across = size === 'slide' || (wide === null ? bounds.w >= bounds.h : wide);
    width = across ? long : short;
    height = across ? short : long;
    margin = size === 'slide' ? 40 : 48;
  }
  const header = thinkHeader(head, width - margin * 2, ctx);
  const areaW = width - margin * 2;
  const areaH = height - margin * 2 - header.height;
  const scale = size === 'fit' ? 1 : Math.min(1.5, areaW / bounds.w, areaH / bounds.h);
  const tx = margin + (areaW - bounds.w * scale) / 2 - bounds.x * scale;
  const ty = margin + header.height + (areaH - bounds.h * scale) / 2 - bounds.y * scale;
  const style = `${scene.fonts}text{text-rendering:geometricPrecision}`;
  const svg = [
    `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="${thinkNum(width)}" height="${thinkNum(height)}" viewBox="0 0 ${thinkNum(width)} ${thinkNum(height)}">`,
    `<defs><style>${style}</style>${scene.defs}</defs>`,
    bg === 'white' ? `<rect width="100%" height="100%" fill="#ffffff"/>` : '',
    header.svg ? `<g transform="translate(${margin} ${margin})">${header.svg}</g>` : '',
    `<g transform="translate(${thinkNum(tx)} ${thinkNum(ty)}) scale(${thinkNum(scale * 1000) / 1000})">${scene.body}</g>`,
    '</svg>',
  ].join('');
  return { svg, w: width, h: height };
}

async function thinkPng(page, density) {
  const img = new Image();
  img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(page.svg)}`;
  await img.decode();
  const most = 12000;
  const scale = Math.min(density, most / Math.max(page.w, page.h));
  const canvas = Object.assign(document.createElement('canvas'), { width: Math.round(page.w * scale), height: Math.round(page.h * scale) });
  const pen = canvas.getContext('2d');
  pen.imageSmoothingQuality = 'high';
  pen.drawImage(img, 0, 0, canvas.width, canvas.height);
  return canvas.toDataURL('image/png');
}

function thinkFileBase(suffix) {
  return `${String(S.title || S.name || 'Document').replace(/\.txt$/i, '').replace(/[\\/:*?"<>|]+/g, '').trim() || 'Document'}${suffix}`;
}

async function thinkDeliver(format, base, make) {
  if (S.busyExport) return;
  const types = { png: ['PNG image', 'image/png'], svg: ['SVG image', 'image/svg+xml'], pdf: ['PDF', 'application/pdf'] };
  let handle = null;
  let target = null;
  const native = typeof nativeApi === 'function' && nativeApi();
  if (native && native.choose_save) {
    const where = await api('/api/export_target', { kind: 'map' }).catch(() => ({}));
    const last = String(where.path || '');
    const parts = last.split(/[\\/]/);
    const lastName = parts.pop();
    const lastBase = lastName ? lastName.replace(/\.(png|svg|pdf)$/i, '') : '';
    const name = `${lastBase && lastBase.startsWith(base.split(' - ')[0]) && lastBase.endsWith(base.split(' - ').pop()) ? lastBase : base}.${format}`;
    const [chosen] = (await chooseFiles({ save: true, title: `Save ${types[format][0]}`, purpose: 'export', ext: format, name, start: last ? parts.join('\\') : where.folder || '' })) || [];
    target = chosen && chosen.path;
    if (!target) return;
  } else if (window.showSaveFilePicker) {
    try {
      handle = await window.showSaveFilePicker({ suggestedName: `${base}.${format}`, types: [{ description: types[format][0], accept: { [types[format][1]]: [`.${format}`] } }] });
    } catch (error) {
      if (error && error.name === 'AbortError') return;
      handle = null;
    }
  }
  S.busyExport = true;
  if (typeof exportBusy === 'function') exportBusy(true);
  toast('Making your map…');
  try {
    const payload = await make();
    const answer = (await api('/api/map_export', { format, name: base, ...payload }).catch(() => null)) || { error: 'Could not export the map' };
    if (answer.error) {
      toast(String(answer.error), true);
      return;
    }
    const url = exportUrl(answer);
    if (target) {
      const copied = await api('/api/copy_export', { name: answer.name, job: answer.job, path: target, kind: 'map' }).catch(() => ({ error: 'Could not save the file there' }));
      if (copied.error) toast(String(copied.error).replace(/^\w+: /, ''), true);
      else
        toast(`Saved ${String(target).split(/[\\/]/).pop()}`, 'ok', [
          { label: 'Open', run: () => api('/api/open_path', { path: target }) },
          { label: 'Show in folder', run: () => api('/api/reveal', { path: target }) },
        ]);
      return;
    }
    if (handle) {
      try {
        const blob = await (await fetch(url)).blob();
        const writer = await handle.createWritable();
        await writer.write(blob);
        await writer.close();
      } catch (error) {
        toast(`Could not save ${handle.name}`, true);
        return;
      }
      toast(`Saved ${handle.name}`, 'ok');
      return;
    }
    const link = h('a', { href: url, download: answer.name });
    document.body.append(link);
    link.click();
    link.remove();
    toast(`Saved ${answer.name}`, 'ok');
  } catch (error) {
    toast('Could not export the map', true);
  } finally {
    S.busyExport = false;
    if (typeof exportBusy === 'function') exportBusy(false);
  }
}

function thinkPayload(format, pages, density) {
  if (format === 'pdf') return Promise.resolve({ pages: pages.map((page) => ({ svg: page.svg, w: page.w, h: page.h })) });
  if (format === 'svg') return Promise.resolve({ svg: `<?xml version="1.0" encoding="UTF-8"?>\n${pages[0].svg}` });
  return thinkPng(pages[0], density).then((png) => ({ png }));
}

function thinkXpPrefs() {
  try {
    return { ...THINK_XP, ...JSON.parse(localStorage.getItem('studio.map-export') || '{}') };
  } catch (error) {
    return { ...THINK_XP };
  }
}

function thinkExportMap(options = {}) {
  if (!THINK.board) return;
  thinkEndEdit();
  const prefs = { ...thinkXpPrefs(), ...options };
  const picked = prefs.area === 'picked' ? new Set(thinkPickedIds()) : null;
  const format = prefs.format;
  const bg = format === 'pdf' ? 'white' : prefs.bg;
  const density = prefs.size === 'fit' ? 2 : 3;
  return thinkDeliver(format, thinkFileBase(' - Idea board'), async () => {
    const scene = await thinkScene(THINK.board, { print: true, picked });
    return thinkPayload(format, [thinkPage(scene, { size: prefs.size, bg })], density);
  });
}

function thinkPastCounts(version, previous) {
  if (!previous) return null;
  return thinkDiff(previous.board, version.board);
}

function thinkPastRow(version, index) {
  const versions = THINK_PAST.versions;
  const previous = index ? versions[index - 1] : null;
  const diff = thinkPastCounts(version, previous);
  const count = version.board.nodes.filter((node) => !(version.board.inbox || []).includes(node.id)).length;
  const meta = h('span', { class: 'hv-meta' }, h('span', { text: `${count} ${count === 1 ? 'card' : 'cards'}` }));
  if (diff) {
    const plus = diff.added.length;
    const minus = diff.dropped.length;
    const shifted = diff.moved.length + diff.reworded.length;
    if (plus) meta.append(h('span', { class: 'hv-plus', text: `+${plus}` }));
    if (minus) meta.append(h('span', { class: 'hv-minus', text: `−${minus}` }));
    if (shifted) meta.append(h('span', { class: 'tk-past-shift', text: `~${shifted}` }));
  }
  const on = version.n === THINK_PAST.to;
  const row = h('div', { class: `hv-row${on ? ' on' : ''}`, 'data-key': String(version.n) });
  const main = h('button', { type: 'button', class: 'hv-main' });
  main.addEventListener('click', () => thinkPastPick(version.n, previous ? previous.n : version.n));
  const top = h('span', { class: 'hv-top' }, h('b', { class: 'hv-time', text: index === versions.length - 1 ? 'Latest' : new Date(version.at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) }));
  if (index === versions.length - 1) top.append(h('span', { class: 'hv-time', text: new Date(version.at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) }));
  main.append(top, meta);
  if (!version.ok) main.append(h('span', { class: 'hv-tag tk-past-bad', text: 'Changed after saving' }));
  else if (!index) main.append(h('span', { class: 'hv-tag', text: 'First version' }));
  row.append(main);
  return row;
}

function thinkPastDay(at) {
  return typeof histDay === 'function' ? histDay(new Date(at).getTime() / 1000) : new Date(at).toLocaleDateString();
}

function thinkPastDraw() {
  const root = THINK_PAST.root;
  if (!root) return;
  const list = root.querySelector('.hv-list');
  const old = list.querySelector('.hv-mark');
  const was = old && old.style.width ? { transform: old.style.transform, width: old.style.width, height: old.style.height } : null;
  list.replaceChildren(h('span', { class: 'hv-mark', 'aria-hidden': 'true' }));
  let day = null;
  [...THINK_PAST.versions.entries()].reverse().forEach(([index, version]) => {
    const label = thinkPastDay(version.at);
    if (label !== day) {
      day = label;
      list.append(h('div', { class: 'hv-day', text: label }));
    }
    list.append(thinkPastRow(version, index));
  });
  if (!THINK_PAST.versions.length) list.append(h('div', { class: 'hv-empty', text: 'No versions yet' }));
  const mark = list.querySelector('.hv-mark');
  if (was) {
    mark.classList.add('snap');
    Object.assign(mark.style, was);
    mark.getBoundingClientRect();
    mark.classList.remove('snap');
  }
  thinkPastMark(Boolean(was));
}

function thinkPastMark(glide) {
  const root = THINK_PAST.root;
  if (!root) return;
  const list = root.querySelector('.hv-list');
  const mark = list.querySelector('.hv-mark');
  const row = list.querySelector(`.hv-row[data-key="${THINK_PAST.to}"]`);
  list.querySelectorAll('.hv-row').forEach((one) => one.classList.toggle('on', one === row));
  if (!mark) return;
  mark.hidden = !row;
  if (!row) return;
  const snap = !glide || motionCalm();
  if (snap) mark.classList.add('snap');
  mark.style.width = `${row.offsetWidth}px`;
  mark.style.height = `${row.offsetHeight}px`;
  mark.style.transform = `translate(${row.offsetLeft}px, ${row.offsetTop}px)`;
  if (snap) {
    mark.getBoundingClientRect();
    mark.classList.remove('snap');
  }
}

function thinkPastFind(n) {
  return THINK_PAST.versions.find((version) => version.n === n) || null;
}

function thinkPastPick(to, from) {
  THINK_PAST.to = to;
  THINK_PAST.from = Math.min(from, to);
  thinkPastMark(true);
  const row = THINK_PAST.root && THINK_PAST.root.querySelector(`.hv-row[data-key="${to}"]`);
  if (row) row.scrollIntoView({ block: 'nearest', behavior: motionCalm() ? 'instant' : 'smooth' });
  thinkPastShow();
}

function thinkPastBar() {
  const root = THINK_PAST.root;
  const bar = root.querySelector('.hv-bar');
  const to = thinkPastFind(THINK_PAST.to);
  const from = thinkPastFind(THINK_PAST.from);
  const same = !from || !to || from.n === to.n;
  const pickFrom = h('button', { type: 'button', class: 'pill ghost small tk-past-from', html: `<span>${same ? 'Compare with' : `Since ${thinkWhen(from.at, true, thinkWhen(from.at) === thinkWhen(to.at))}`}</span>${icon('chevron', 14)}` });
  pickFrom.addEventListener('click', () => {
    const earlier = THINK_PAST.versions.filter((version) => version.n < THINK_PAST.to).reverse();
    if (!earlier.length) return;
    showMenu(pickFrom, [{ value: THINK_PAST.to, label: 'Nothing' }, ...earlier.map((version) => ({ value: version.n, label: thinkWhen(version.at) }))], THINK_PAST.from, (n) => {
      THINK_PAST.from = n;
      thinkPastShow();
    });
  });
  pickFrom.disabled = !THINK_PAST.versions.some((version) => version.n < THINK_PAST.to);
  const title = h('div', { class: 'hv-title' }, h('b', { text: same ? 'Idea board' : 'Changes' }), same && to ? h('span', { text: thinkWhen(to.at) }) : null);
  const diff = THINK_PAST.scene && THINK_PAST.scene.diff;
  const legend = h('div', { class: 'hv-legend tk-past-legend' });
  if (diff && !same)
    THINK_MARKS.forEach(([kind, label]) => {
      if (diff[kind].length) legend.append(h('span', { class: `tk-x-chip tk-x-${kind}`, text: `${label} ${diff[kind].length}` }));
    });
  if (diff && !same && !legend.children.length) legend.append(h('span', { text: 'No changes' }));
  const out = h('button', { type: 'button', class: 'pill ghost small tk-past-export', html: `${icon('export', 16)}<span>Export</span>` });
  out.addEventListener('click', () =>
    showMenu(
      out,
      [
        { value: 'png', label: same ? 'Idea board (.png)' : 'Changes (.png)', icon: 'image' },
        { value: 'svg', label: same ? 'Idea board (.svg)' : 'Changes (.svg)', icon: 'diagram' },
        { value: 'pdf', label: same ? 'Idea board (.pdf)' : 'Changes (.pdf)', icon: 'page' },
        { value: 'timeline', label: 'Timeline (.pdf)', icon: 'timeline', rule: true, disabled: THINK_PAST.versions.length < 2 },
      ],
      null,
      (value) => (value === 'timeline' ? thinkPastTimeline() : thinkPastExport(value)),
    ),
  );
  bar.replaceChildren(title, pickFrom, legend, h('span', { class: 'hv-grow' }), out);
}

function thinkPastHead(from, to, diff) {
  const move = getComputedStyle(document.documentElement).getPropertyValue('--tk-accent').trim();
  if (!from || from.n === to.n) return { title: `Idea board · ${thinkWhen(to.at)}`, sub: '', diff: null, move };
  return { title: 'Changes', sub: thinkSpan(from, to), diff, move };
}

async function thinkPastShow() {
  const root = THINK_PAST.root;
  if (!root) return;
  const seq = (THINK_PAST.seq += 1);
  const to = thinkPastFind(THINK_PAST.to);
  const from = thinkPastFind(THINK_PAST.from);
  const view = root.querySelector('.tk-past-view');
  if (!to) {
    view.replaceChildren();
    root.querySelector('.hv-bar').replaceChildren();
    return;
  }
  const scene = await thinkScene(to.board, { older: from && from.n !== to.n ? from.board : null });
  if (seq !== THINK_PAST.seq || THINK_PAST.root !== root) return;
  THINK_PAST.scene = scene;
  const page = thinkPage(scene, { size: 'fit', bg: 'none' });
  const holder = h('div', { class: 'tk-past-art', html: page.svg });
  const before = [...view.querySelectorAll('.tk-past-art')];
  view.append(holder);
  THINK_PAST.w = page.w;
  THINK_PAST.h = page.h;
  const keep = THINK_PAST.kept === `${to.n}`;
  if (!keep) thinkPastFit(false);
  else thinkPastPaint();
  THINK_PAST.kept = `${to.n}`;
  if (!motionCalm()) holder.animate([{ opacity: 0, transform: `${holder.style.transform} scale(0.985)` }, { opacity: 1, transform: holder.style.transform }], { duration: 300, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
  before.forEach((old) => {
    if (motionCalm()) return old.remove();
    old.classList.add('leaving');
    old.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 200, easing: 'ease-out', fill: 'forwards' }).finished.then(() => old.remove(), () => old.remove());
  });
  thinkPastBar();
}

function thinkPastPaint() {
  const view = THINK_PAST.root && THINK_PAST.root.querySelector('.tk-past-view');
  if (!view) return;
  view.querySelectorAll('.tk-past-art:not(.leaving)').forEach((art) => {
    art.style.width = `${THINK_PAST.w}px`;
    art.style.height = `${THINK_PAST.h}px`;
    art.style.transform = `translate(${thinkNum(THINK_PAST.x)}px, ${thinkNum(THINK_PAST.y)}px) scale(${thinkNum(THINK_PAST.zoom * 1000) / 1000})`;
  });
}

function thinkPastFit(glide = true) {
  const view = THINK_PAST.root && THINK_PAST.root.querySelector('.tk-past-view');
  if (!view || !THINK_PAST.w) return;
  const k = typeof UI !== 'undefined' ? UI.size : 1;
  const width = view.clientWidth || view.getBoundingClientRect().width / k;
  const height = view.clientHeight || view.getBoundingClientRect().height / k;
  const zoom = Math.min(1.25, (width - 64) / THINK_PAST.w, (height - 64) / THINK_PAST.h);
  THINK_PAST.zoom = Math.max(0.1, zoom);
  THINK_PAST.x = (width - THINK_PAST.w * THINK_PAST.zoom) / 2;
  THINK_PAST.y = (height - THINK_PAST.h * THINK_PAST.zoom) / 2;
  const art = view.querySelector('.tk-past-art:not(.leaving)');
  if (art && glide && !motionCalm()) {
    art.classList.add('glide');
    setTimeout(() => art.classList.remove('glide'), 420);
  }
  thinkPastPaint();
}

function thinkPastZoom(factor, at) {
  const zoom = Math.max(0.1, Math.min(4, THINK_PAST.zoom * factor));
  THINK_PAST.x = at.x - ((at.x - THINK_PAST.x) / THINK_PAST.zoom) * zoom;
  THINK_PAST.y = at.y - ((at.y - THINK_PAST.y) / THINK_PAST.zoom) * zoom;
  THINK_PAST.zoom = zoom;
  thinkPastPaint();
}

function thinkPastViewEvents(view) {
  const local = (event) => {
    const rect = view.getBoundingClientRect();
    const k = rect.width / Math.max(1, view.offsetWidth);
    return { x: (event.clientX - rect.left) / k, y: (event.clientY - rect.top) / k };
  };
  view.addEventListener(
    'wheel',
    (event) => {
      event.preventDefault();
      if (event.ctrlKey || event.metaKey) thinkPastZoom(Math.exp(-event.deltaY * 0.0022), local(event));
      else {
        THINK_PAST.x -= event.deltaX;
        THINK_PAST.y -= event.deltaY;
        thinkPastPaint();
      }
    },
    { passive: false },
  );
  let drag = null;
  view.addEventListener('pointerdown', (event) => {
    if (event.button !== 0) return;
    drag = { x: event.clientX, y: event.clientY, ox: THINK_PAST.x, oy: THINK_PAST.y };
    view.setPointerCapture(event.pointerId);
    view.classList.add('grabbing');
  });
  view.addEventListener('pointermove', (event) => {
    if (!drag) return;
    const k = view.getBoundingClientRect().width / Math.max(1, view.offsetWidth);
    THINK_PAST.x = drag.ox + (event.clientX - drag.x) / k;
    THINK_PAST.y = drag.oy + (event.clientY - drag.y) / k;
    thinkPastPaint();
  });
  const end = () => {
    drag = null;
    view.classList.remove('grabbing');
  };
  view.addEventListener('pointerup', end);
  view.addEventListener('pointercancel', end);
  view.addEventListener('dblclick', () => thinkPastFit(true));
  new ResizeObserver(() => THINK_PAST.root && thinkPastFit(false)).observe(view);
}

function thinkPastKeys(event) {
  if (!THINK_PAST.root || (event.target && event.target.matches && event.target.matches('input, textarea'))) return;
  if (document.querySelector('.menu')) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    event.stopImmediatePropagation();
    thinkHistoryClose();
  } else if (event.key === 'ArrowUp' || event.key === 'ArrowDown') {
    event.preventDefault();
    const order = THINK_PAST.versions.map((version) => version.n);
    const at = order.indexOf(THINK_PAST.to) + (event.key === 'ArrowUp' ? 1 : -1);
    if (at < 0 || at >= order.length) return;
    thinkPastPick(order[at], order[Math.max(0, at - 1)]);
  }
}

async function thinkHistoryOpen() {
  if (THINK_PAST.root) return thinkHistoryClose();
  if (!THINK.path || !THINK.board) return;
  const still = docStill();
  const { path } = THINK;
  thinkEndEdit();
  await thinkFlush({ type: 'history' });
  const reply = await api('/api/map_versions', { path }).catch(() => null);
  if (THINK_PAST.root || !still() || !thinkOn()) return;
  if (!reply || !Array.isArray(reply.versions)) {
    toast('Could not open version history', true);
    return;
  }
  THINK_PAST.versions = reply.versions.filter((version) => version && version.board);
  const last = THINK_PAST.versions[THINK_PAST.versions.length - 1];
  const before = THINK_PAST.versions[THINK_PAST.versions.length - 2];
  THINK_PAST.to = last ? last.n : 0;
  THINK_PAST.from = before ? before.n : THINK_PAST.to;
  THINK_PAST.scene = null;
  THINK_PAST.kept = null;
  const view = h('div', { class: 'hv-view tk-past-view' });
  const close = h('button', { type: 'button', class: 'round', title: 'Close', 'aria-label': 'Close', html: icon('close', 16) });
  close.addEventListener('click', thinkHistoryClose);
  const root = h(
    'div',
    { id: 'history', class: last ? 'tk-past' : 'tk-past bare', role: 'dialog', 'aria-label': 'Version history' },
    h('section', { class: 'hv-stage' }, h('div', { class: 'hv-bar' }), view),
    h('aside', { class: 'hv-sheet' }, h('div', { class: 'hv-head' }, h('span', { text: 'Version history' }), close), h('div', { class: 'hv-list' })),
  );
  THINK_PAST.root = root;
  document.body.classList.toggle('tk-past-bare', !last);
  document.body.append(root);
  thinkPastViewEvents(view);
  document.addEventListener('keydown', thinkPastKeys, true);
  thinkPastDraw();
  thinkPastShow();
}

function thinkHistoryClose() {
  const root = THINK_PAST.root;
  if (!root) return;
  THINK_PAST.root = null;
  document.body.classList.remove('tk-past-bare');
  THINK_PAST.seq += 1;
  document.removeEventListener('keydown', thinkPastKeys, true);
  conceal(root, true);
}

function thinkPastExport(format) {
  const to = thinkPastFind(THINK_PAST.to);
  const from = thinkPastFind(THINK_PAST.from);
  if (!to) return;
  const same = !from || from.n === to.n;
  const prefs = thinkXpPrefs();
  return thinkDeliver(format, thinkFileBase(same ? ' - Idea board' : ' - Idea board changes'), async () => {
    const scene = await thinkScene(to.board, { older: same ? null : from.board, print: true });
    const page = thinkPage(scene, { size: format === 'pdf' && prefs.size === 'fit' ? 'a4' : prefs.size, bg: format === 'pdf' ? 'white' : prefs.bg, head: thinkPastHead(from, to, scene.diff) });
    return thinkPayload(format, [page], prefs.size === 'fit' ? 2 : 3);
  });
}

async function thinkTimelinePages(versions) {
  const scenes = [];
  for (const [index, version] of versions.entries()) {
    const previous = index ? versions[index - 1] : null;
    scenes.push({ version, previous, scene: await thinkScene(version.board, { older: previous ? previous.board : null, print: true }) });
  }
  const wide = scenes.filter(({ scene }) => scene.bounds.w >= scene.bounds.h).length * 2 >= scenes.length;
  const move = getComputedStyle(document.documentElement).getPropertyValue('--tk-accent').trim();
  const pages = scenes.map(({ version, previous, scene }, index) => {
    const head = { title: `Version ${index + 1} of ${scenes.length}`, sub: previous ? thinkSpan(previous, version) : `${thinkWhen(version.at)}  ·  First version`, diff: scene.diff, move };
    return thinkPage(scene, { size: 'a4', bg: 'white', head, wide });
  });
  return { pages: pages.map((page) => ({ svg: page.svg, w: pages[0].w, h: pages[0].h })) };
}

function thinkPastTimeline() {
  const versions = THINK_PAST.versions.slice();
  if (versions.length < 2) return;
  return thinkDeliver('pdf', thinkFileBase(' - Idea board timeline'), () => thinkTimelinePages(versions));
}
