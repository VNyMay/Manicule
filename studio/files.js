const FV = {
  node: null,
  later: null,
  ui: {},
  loc: '',
  listing: null,
  items: [],
  shown: [],
  cards: [],
  focus: -1,
  picked: new Set(),
  anchor: -1,
  view: localStorage.getItem('studio.files.view') || 'grid',
  sort: localStorage.getItem('studio.files.sort') || 'name',
  rev: localStorage.getItem('studio.files.rev') === '1',
  filter: 'any',
  term: '',
  back: [],
  ahead: [],
  places: null,
  root: '',
  clip: null,
  seq: 0,
  origin: null,
  press: null,
  drag: null,
  typed: '',
  typedAt: 0,
  queue: [],
  running: 0,
  observer: null,
  insert: false,
  look: null,
  busy: false,
  loading: 0,
  selecting: false,
  band: null,
  undo: [],
  typing: null,
  pend: null,
  caught: null,
  toasted: null,
  dropAt: null,
  ask: null,
};

const FV_RECENT = 'recent:';
const FV_DELETED = 'deleted:';
const FV_PINS = 'studio.files.pins';
const FV_OUTSIDE = "This can't be changed here";
const FV_STARTER = 'subject:\ncover: no\ncontents: no\nsection-breaks: no\n---\n\n';
const FV_PATH_KEYS = new Set(['/', '\\', '~']);
const FV_ART = {
  open: '<path d="M14 4.5h5.5V10"/><path d="M19.5 4.5 11 13"/><path d="M17.5 14v4a2 2 0 0 1-2 2h-9a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2h4"/>',
  rename: '<path d="M4.5 19.5h4l10-10a2.8 2.8 0 0 0-4-4l-10 10z"/><path d="m13.5 6.5 4 4"/>',
  move: '<path d="M3.5 7.5a2 2 0 0 1 2-2h3.6a2 2 0 0 1 1.5.7l1.2 1.3h6.7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/><path d="M9 13.5h6.5M13 11l2.5 2.5L13 16"/>',
  doc: '<path d="M14.5 3.5H7a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3.5v3.8a1.2 1.2 0 0 0 1.2 1.2H19"/><path d="M12 11.5v6M9 14.5h6"/>',
  more: '<path d="M6 12h.01M12 12h.01M18 12h.01" stroke-width="2.6"/>',
  restore: '<path d="M4.5 12a7.5 7.5 0 1 0 2.2-5.3L4.5 9"/><path d="M4.5 4.5V9H9"/>',
};
const FV_PLACE_ICONS = { essays: 'essays', recent: 'clock', desktop: 'desktop', documents: 'documents', downloads: 'downloads' };
const FV_INSERTS = { image: new Set(FP_GROUPS[0][1].filter((ext) => !['tif', 'tiff', 'ico'].includes(ext))), sheet: new Set(['csv', 'tsv', 'xlsx', 'xlsm']) };
const FV_NEW_FOLDER = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 7.5a2 2 0 0 1 2-2h3.6a2 2 0 0 1 1.5.7l1.2 1.3h6.7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/><path d="M12 11v5.5M9.25 13.75h5.5"/></svg>';
const FV_EASE = 'cubic-bezier(0.22, 1, 0.36, 1)';

function fvCalm() {
  return typeof fpCalm === 'function' ? fpCalm() : window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function fvWriting() {
  const root = document.documentElement;
  return Boolean(S.name) && !root.classList.contains('home') && !root.matches('.think-mode, .proof-open') && typeof FLOW !== 'undefined' && FLOW.on && Boolean(FLOW.editor);
}

function fvIsEssay(item) {
  return Boolean(item) && !item.dir && (item.ext || fpExt(item.name)) === 'txt';
}

function fvOpenable(item) {
  return Boolean(item) && !item.dir && ['txt', 'manicule', 'eb', 'docx', 'pdf'].includes(item.ext || fpExt(item.name));
}

function fvInsertKind(item) {
  if (!item || item.dir) return '';
  const ext = item.ext || fpExt(item.name);
  if (FV_INSERTS.image.has(ext)) return 'image';
  if (FV_INSERTS.sheet.has(ext)) return 'sheet';
  return '';
}

function fvLabel(item) {
  return fvIsEssay(item) ? item.name.replace(/\.txt$/i, '') : item.name;
}

function fvMine(item) {
  return Boolean(item && item.mine);
}

function fvVirtual(loc) {
  return loc === FV_RECENT || loc === FV_DELETED;
}

function fvReal(loc) {
  return Boolean(loc) && !fvVirtual(loc);
}

function fvBin() {
  return FV.loc === FV_DELETED;
}

function fvAsk(loc) {
  return loc === FV_RECENT ? { virtual: 'recent' } : loc === FV_DELETED ? { virtual: 'deleted' } : { path: loc };
}

function fvHereMine() {
  return Boolean(FV.listing && FV.listing.mine);
}

function fvArt(name, size = 17) {
  return FV_ART[name] ? `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${FV_ART[name]}</svg>` : fpIcon(name, size);
}

function fvErr(answer) {
  return String((answer && answer.error) || 'Could not do that').replace(/^\w+: /, '');
}

async function fvApi(path, body) {
  try {
    const answer = await api(path, body);
    return answer && typeof answer === 'object' ? answer : { error: 'Could not do that' };
  } catch (error) {
    return { error: 'Could not reach your files' };
  }
}

function filesButton() {
  const bar = document.querySelector('#bar .right');
  if (!bar || document.getElementById('filesBtn')) return;
  const button = h('button', { id: 'filesBtn', type: 'button', class: 'round', title: 'Files (Ctrl+O)', 'aria-label': 'Files', 'aria-haspopup': 'dialog', 'aria-expanded': 'false', html: icon('chevron', 15) });
  button.addEventListener('click', () => openFiles({ from: button }));
  bar.prepend(button);
}

function filesCommand() {
  if (typeof cmdItems !== 'function') return;
  const base = cmdItems;
  cmdItems = function () {
    const items = base.apply(this, arguments);
    items.splice(Math.min(2, items.length), 0, { label: 'Files', group: 'Go', run: () => openFiles(), words: 'files go folders explorer browse organise organize move rename delete open documents library', icon: 'folder' });
    return items;
  };
}

function openFiles({ from = null, start = '' } = {}) {
  if (FV.node) {
    filesClose();
    return;
  }
  if (typeof FP !== 'undefined' && FP.node) return;
  if (typeof closeMenu === 'function') closeMenu();
  if (typeof CMD !== 'undefined' && CMD.open) cmdClose();
  const button = from || document.getElementById('filesBtn');
  const origin = button && button.getClientRects().length ? { el: button, box: button.getBoundingClientRect() } : null;
  FV.insert = fvWriting();
  FV.back = [];
  FV.ahead = [];
  FV.picked = new Set();
  FV.selecting = false;
  FV.focus = -1;
  FV.anchor = -1;
  FV.term = '';
  FV.filter = 'any';
  FV.loc = '';
  FV.listing = null;
  FV.loading = 0;
  FV.items = [];
  FV.shown = [];
  FV.cards = [];
  FV.band = null;
  FV.typing = null;
  FV.pend = null;
  FV.later = null;
  FV.caught = null;
  fvBuild(origin);
  fvStart(start);
}

function fvBuild(origin) {
  const ui = {};
  ui.title = h('div', { class: 'fp-title', text: 'Files' });
  ui.places = h('nav', { class: 'fp-places', 'aria-label': 'Places' });
  ui.side = h('aside', { class: 'fp-side' }, ui.title, ui.places);
  ui.backBtn = h('button', { type: 'button', class: 'round small fp-nav', title: 'Back (Alt+Left)', 'aria-label': 'Back', html: fpIcon('back', 17), onclick: () => fvHistory(-1) });
  ui.aheadBtn = h('button', { type: 'button', class: 'round small fp-nav', title: 'Forward (Alt+Right)', 'aria-label': 'Forward', html: fpIcon('forward', 17), onclick: () => fvHistory(1) });
  ui.upBtn = h('button', { type: 'button', class: 'round small fp-nav', title: 'Up (Backspace)', 'aria-label': 'Up', html: fpIcon('parent', 17), onclick: () => fvUp() });
  ui.crumbs = h('div', { class: 'fp-crumbs' });
  ui.search = h('input', { type: 'search', class: 'fp-search', placeholder: 'Search', spellcheck: 'false', 'aria-label': 'Search this folder' });
  ui.search.addEventListener('input', () => {
    FV.term = ui.search.value.trim().toLowerCase();
    ui.pane.scrollTop = 0;
    fvApply({ flip: true });
  });
  ui.close = h('button', { type: 'button', class: 'round small fp-nav fv-close', title: 'Close', 'aria-label': 'Close', html: icon('close', 17), onclick: () => filesClose() });
  ui.make = h('button', { type: 'button', class: 'round small fp-nav fv-make', title: 'New folder (Ctrl+Shift+N)', 'aria-label': 'New folder', html: FV_NEW_FOLDER, onclick: () => fvNewFolder() });
  ui.fresh = h('button', { type: 'button', class: 'round small fp-nav fv-fresh', title: 'New document', 'aria-label': 'New document', html: fvArt('doc', 18), onclick: () => fvNewDoc() });
  ui.take = h('button', { type: 'button', class: 'round small fp-nav fv-take', title: 'Import', 'aria-label': 'Import', html: icon('upload', 17), onclick: () => fvImport() });
  ui.purge = h('button', { type: 'button', class: 'pill ghost small fv-purge', text: 'Empty', onclick: () => fvEmptyBin() });
  ui.path = h('input', { type: 'text', class: 'fv-path', spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Path', tabindex: '-1' });
  ui.suggest = h('div', { class: 'fv-suggest', role: 'listbox', 'aria-label': 'Suggestions' });
  ui.crumbs.addEventListener('click', (event) => {
    if (event.target.closest('.fp-crumb:not(.here), .fp-crumb-more')) return;
    fvPathOpen();
  });
  fvPathWire(ui);
  ui.bar = h('div', { class: 'fp-bar' }, ui.backBtn, ui.aheadBtn, ui.upBtn, ui.crumbs, ui.path, ui.suggest, ui.make, ui.fresh, ui.purge, ui.search, ui.close);
  const filters = [{ value: 'any', label: 'All' }, ...FP_GROUPS.map(([label]) => ({ value: label, label }))];
  ui.filter = fpFilterControl(filters, 'any', (value) => {
    FV.filter = value;
    ui.pane.scrollTop = 0;
    fvApply({ flip: true });
  });
  ui.sort = fpSortControl(FV, 'files', () => fvApply({ flip: true }));
  ui.views = segmented(
    [
      { value: 'grid', label: '' },
      { value: 'list', label: '' },
    ],
    FV.view,
    (value) => fvView(value),
  );
  ui.views.classList.add('fp-views');
  [...ui.views.querySelectorAll('button')].forEach((button, index) => {
    button.innerHTML = fpIcon(index ? 'rows' : 'grid', 16);
    button.title = index ? 'List' : 'Grid';
    button.setAttribute('aria-label', index ? 'List' : 'Grid');
  });
  ui.flip = h('button', { type: 'button', class: 'round small fp-nav fv-flip', onclick: () => ui.views.querySelectorAll('button')[FV.view === 'grid' ? 1 : 0].click() });
  fvFlipPaint(ui);
  ui.tools = h('div', { class: 'fp-tools' }, ui.filter, h('span', { class: 'fp-space' }), ui.sort, ui.views, ui.flip);
  ui.grid = fvGrid();
  ui.glow = h('div', { class: 'fp-glow', 'aria-hidden': 'true' });
  ui.more = h('div', { class: 'fp-more', hidden: true });
  ui.head = fpHead(FV, 'files', () => fvApply({ flip: true }));
  ui.pane = h('div', { class: 'fp-pane' }, ui.head, ui.grid, ui.more);
  ui.empty = h('div', { class: 'fp-empty', hidden: true });
  ui.note = h('div', { class: 'fp-note fv-note', role: 'status', 'aria-live': 'polite' });
  ui.selbar = fvBarBuild();
  ui.stage = h('div', { class: 'fp-stage' }, ui.pane, ui.empty, ui.note, ui.selbar);
  ui.main = h('section', { class: 'fp-main' }, ui.bar, ui.tools, ui.stage);
  ui.big = h('div', { class: 'fp-big' });
  ui.pname = h('div', { class: 'fp-pname' });
  ui.pmeta = h('div', { class: 'fp-pmeta' });
  ui.acts = h('div', { class: 'fv-acts' });
  ui.late = h('div', { class: 'fv-late', hidden: true });
  ui.preview = h('aside', { class: 'fp-preview' }, ui.big, ui.pname, ui.pmeta, ui.late, ui.acts);
  ui.sheet = h('div', { class: 'fp-sheet fv-sheet' }, ui.side, ui.main, ui.preview);
  fpSqueezeWatch(ui);
  ui.root = h('div', { class: 'fp-back fv-back', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Files' }, ui.sheet);
  ui.root.addEventListener('pointerdown', fvCatch, true);
  ui.root.addEventListener('mousedown', (event) => {
    if (event.target === ui.root && !fvOnSheet(event)) filesClose();
  });
  ui.root.addEventListener('contextmenu', fvContext);
  ui.root.addEventListener('dragover', fvDragOver);
  ui.root.addEventListener('dragleave', (event) => !ui.pane.contains(event.relatedTarget) && fvDropLit(null));
  ui.root.addEventListener('drop', fvTake);
  ui.pane.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || event.target.closest('.fp-card, .fp-head, .fv-selbar')) return;
    const box = ui.pane.getBoundingClientRect();
    if (event.clientX > box.left + ui.pane.clientWidth * (box.width / Math.max(1, ui.pane.offsetWidth) || 1)) return;
    fvBandStart(event);
    ui.grid.focus({ preventScroll: true });
  });
  FV.ui = ui;
  FV.node = ui.root;
  document.getElementById('filesBtn')?.setAttribute('aria-expanded', 'true');
  FV.origin = origin;
  document.documentElement.classList.add('fv-open');
  document.body.append(ui.root);
  setTimeout(fvLibrary, 0);
  fvGrow(origin);
  setTimeout(() => FV.node === ui.root && !ui.sheet.contains(document.activeElement) && ui.grid.focus({ preventScroll: true }), 30);
}

function fvOnSheet(event) {
  const box = FV.ui.sheet.getBoundingClientRect();
  return event.clientX >= box.left && event.clientX <= box.right && event.clientY >= box.top && event.clientY <= box.bottom;
}

function fvMoving() {
  if (!FV.node || !FV.node.getAnimations) return [];
  return FV.node.getAnimations({ subtree: true }).filter((anim) => {
    if (anim.playState !== 'running' || (typeof CSSTransition === 'function' && anim instanceof CSSTransition)) return false;
    const timing = anim.effect && anim.effect.getComputedTiming ? anim.effect.getComputedTiming() : null;
    return Boolean(timing) && Number.isFinite(timing.endTime) && !(anim.effect.target && anim.effect.target.closest && anim.effect.target.closest('.fv-selbar, .fv-ghost, .fv-band'));
  });
}

const FV_REPLAYED = new WeakSet();

function fvSeen(el) {
  let shown = 1;
  for (let node = el; node && node !== FV.ui.sheet; node = node.parentElement) shown *= parseFloat(getComputedStyle(node).opacity) || 0;
  return shown >= 0.6;
}

function fvCatch(event) {
  if (FV_REPLAYED.has(event) || !FV.node || !event.isTrusted) return;
  document.documentElement.classList.remove('kbd');
  const moving = fvMoving();
  const aimed = event.target.closest && event.target.closest('.fp-card, button, input, .fp-crumb, .fp-place, .fv-suggest-row');
  if (!moving.length || (aimed && FV.ui.sheet.contains(aimed) && fvSeen(aimed))) return;
  moving.forEach((anim) => {
    try {
      anim.finish();
    } catch (error) {
      anim.cancel();
    }
  });
  const real = document.elementFromPoint(event.clientX, event.clientY);
  const ui = FV.ui;
  if (!real || real === event.target || !ui.sheet.contains(real)) return;
  const hit = (el) => el && el.closest && el.closest('button, .fp-card, input, .fp-pane');
  if (hit(real) === hit(event.target)) return;
  event.stopImmediatePropagation();
  event.preventDefault();
  const press = real.closest('button, .fp-crumb, .fp-place');
  FV.caught = { id: event.pointerId, press: press && !press.closest('.fp-card') ? press : null };
  const copy = new PointerEvent('pointerdown', { bubbles: true, cancelable: true, composed: true, clientX: event.clientX, clientY: event.clientY, screenX: event.screenX, screenY: event.screenY, button: event.button, buttons: event.buttons, pointerId: event.pointerId, pointerType: event.pointerType, isPrimary: event.isPrimary, ctrlKey: event.ctrlKey, shiftKey: event.shiftKey, metaKey: event.metaKey, altKey: event.altKey });
  FV_REPLAYED.add(copy);
  real.dispatchEvent(copy);
  const field = real.closest('input, textarea');
  if (field) field.focus();
}

function fvFlipPaint(ui) {
  const label = FV.view === 'grid' ? 'List' : 'Grid';
  ui.flip.innerHTML = fpIcon(FV.view === 'grid' ? 'rows' : 'grid', 17);
  ui.flip.title = label;
  ui.flip.setAttribute('aria-label', label);
}

function fvGrid() {
  const grid = h('div', { class: `fp-grid ${FV.view}`, role: 'listbox', 'aria-label': 'Files', 'aria-multiselectable': 'true', tabindex: '0' });
  return fpGlowWatch(grid, () => FV.node && FV.ui.grid === grid && fvGlow(true));
}

function fvGrow(origin) {
  const { sheet, root } = FV.ui;
  if (fvCalm() || !sheet.animate) {
    if (root.animate) root.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'ease-out' });
    return;
  }
  root.animate([{ backgroundColor: 'rgb(var(--shadow) / 0)' }, {}], { duration: 360, easing: 'ease-out' });
  const to = sheet.getBoundingClientRect();
  const k = to.width / Math.max(1, sheet.offsetWidth) || 1;
  const parts = [FV.ui.side, FV.ui.main, FV.ui.preview];
  if (!origin) {
    sheet.animate([{ transform: 'translateY(18px) scale(0.96)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 380, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' });
  } else {
    const from = origin.box;
    const inset = `inset(${(from.top - to.top) / k}px ${(to.right - from.right) / k}px ${(to.bottom - from.bottom) / k}px ${(from.left - to.left) / k}px round ${Math.min(from.height / k / 2, 14)}px)`;
    const shift = `translate(${((from.left + from.width / 2 - (to.left + to.width / 2)) / k) * 0.08}px, ${((from.top + from.height / 2 - (to.top + to.height / 2)) / k) * 0.08}px) scale(0.985)`;
    sheet.animate([{ clipPath: inset, transform: shift, opacity: 0.35 }, { clipPath: 'inset(0px 0px 0px 0px round 20px)', transform: 'none', opacity: 1 }], { duration: 520, easing: 'cubic-bezier(0.2, 0.9, 0.1, 1)' });
  }
  parts.forEach((part, index) => part.animate([{ opacity: 0, transform: `translateY(${tierPace(8, 4)}px)` }, { opacity: 1, transform: 'none' }], { duration: tierPace(360, 260), delay: tierPace(120, 100) + index * tierPace(50, 40), easing: 'cubic-bezier(0.16, 1, 0.3, 1)', fill: 'backwards' }));
}

function filesClose(quick = false) {
  const root = FV.node;
  if (!root) return;
  const sheet = FV.ui.sheet;
  const origin = FV.origin;
  fvDragEnd(true);
  fvBandEnd();
  fvLookClose(true);
  if (FV.ask) FV.ask.finish(false);
  FV.node = null;
  document.getElementById('filesBtn')?.setAttribute('aria-expanded', 'false');
  FV.seq += 1;
  FV.band = null;
  FV.typing = null;
  FV.pend = null;
  FV.caught = null;
  FV.dropAt = null;
  FV.queue = [];
  if (FV.observer) FV.observer.disconnect();
  FV.observer = null;
  document.documentElement.classList.remove('fv-open');
  root.inert = true;
  root.classList.add('leaving');
  const finish = () => root.remove();
  if (quick) {
    if (fvCalm() || !root.animate) finish();
    else root.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 180, easing: 'ease-in', fill: 'forwards' }).finished.then(finish, finish);
  } else fpShrink(root, sheet, origin, finish);
  if (!quick && origin && origin.el && origin.el.isConnected && origin.el.focus) origin.el.focus({ preventScroll: true });
}

async function fvStart(start) {
  const token = FV.seq;
  const info = await fvApi('/api/files_places');
  if (token !== FV.seq || !FV.node) return;
  if (info.error || !info.root) {
    fpFail(FV.ui, () => fvStart(start));
    return;
  }
  const pc = await fvApi('/api/browse_places');
  if (token !== FV.seq || !FV.node) return;
  info.drives = pc.drives || [];
  FV.places = info;
  FV.root = info.root;
  if (info.take && !FV.ui.take.isConnected) FV.ui.bar.insertBefore(FV.ui.take, FV.ui.make);
  fvSide(info);
  const open = info.open || '';
  const remembered = localStorage.getItem('studio.files.here') || '';
  const first = start || (open ? fpParentOf(open) : remembered || FV.root);
  if (!(await fvGo(first, { quiet: true, mark: open && !start ? open : '' })) && !fpSame(first, FV.root)) await fvGo(FV.root, { quiet: true });
  if (FV.node && !FV.listing && !FV.loading) fpFail(FV.ui, () => fvStart(start));
}

function fvPlace(where, name, art, { mine = false, kind = '', title = '' } = {}) {
  const button = h('button', { type: 'button', class: `list-row fp-place${kind ? ` ${kind}` : ''}`, 'data-loc': where, 'data-mine': mine ? '1' : '', html: `<span class="fp-place-icon">${art}</span><span class="fp-place-name"></span>` });
  if (title) button.title = title;
  button.querySelector('.fp-place-name').textContent = name;
  button.addEventListener('click', () => fvGo(where, { origin: button }));
  return button;
}

function fvPins() {
  try {
    const saved = JSON.parse(localStorage.getItem(FV_PINS) || '[]');
    return Array.isArray(saved) ? saved.filter((path) => typeof path === 'string' && path) : [];
  } catch (error) {
    return [];
  }
}

function fvPinned(path) {
  return fvPins().some((pin) => fpSame(pin, path));
}

function fvPin(paths, on = true) {
  const keep = fvPins().filter((pin) => !paths.some((path) => fpSame(pin, path)));
  localStorage.setItem(FV_PINS, JSON.stringify(on ? [...keep, ...paths] : keep));
  if (!FV.node || !FV.places) return;
  fvSide(FV.places, false);
  fvSidePaint();
  if (!on || fvCalm()) return;
  FV.ui.places.querySelectorAll('.fv-pin').forEach((button) => paths.some((path) => fpSame(path, button.dataset.loc)) && button.animate([{ opacity: 0, transform: 'translateX(-6px)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: FV_EASE }));
}

function fvPinName(path) {
  const parts = String(path).replace(/[\\/]+$/, '').split(/[\\/]/);
  return parts[parts.length - 1] || path;
}

function fvSide(info, enter = true) {
  const ui = FV.ui;
  const head = (text) => h('div', { class: 'fp-side-head fv-side-head', text });
  const places = (info.places || []).map((item) => (item.id === 'recent' ? fvPlace(FV_RECENT, item.name, icon('clock', 17)) : fvPlace(item.path, item.name, fpIcon(FV_PLACE_ICONS[item.id] || 'folder', 17), { mine: item.id === 'essays' })));
  places.push(fvPlace(FV_DELETED, 'Recently deleted', icon('trash', 17), { kind: 'fv-bin' }));
  const pins = fvPins().map((path) => fvPlace(path, fvPinName(path), fpIcon('folder', 17), { mine: Boolean(FV.root) && fpInside(path, FV.root), kind: 'fv-pin', title: path }));
  const drives = (info.drives || []).map((item) => fvPlace(item.path, item.name, fpIcon(FP_ICONS[item.icon] || item.icon === 'folder' ? item.icon : 'drive', 17), { kind: 'fv-drive', title: item.mine ? item.name : item.path, mine: Boolean(item.mine) }));
  if (info.link) drives.push(fvLinkButton());
  const clouds = (info.clouds || []).map(fvCloudButton);
  ui.places.replaceChildren(...places, ...(pins.length ? [head('Pinned'), ...pins] : []), ...(drives.length ? [head(info.side || 'This PC'), ...drives] : []), ...(clouds.length ? [head('Cloud'), ...clouds] : []), h('span', { class: 'fp-place-glow', 'aria-hidden': 'true' }));
  if (!enter || fvCalm()) return;
  [...places, ...pins, ...drives, ...clouds].forEach((button, index) => button.animate([{ opacity: 0, transform: 'translateX(-6px)' }, { opacity: 1, transform: 'none' }], { duration: tierPace(320, 260), delay: tierPace(140, 120) + index * tierPace(30, 20), easing: FV_EASE, fill: 'backwards' }));
}

function fvLinkButton() {
  const button = h('button', { type: 'button', class: 'list-row fp-place fv-link', title: 'OneDrive, Google Drive, Dropbox, iCloud Drive or any folder', html: `<span class="fp-place-icon">${icon('plus', 17)}</span><span class="fv-link-text"><span class="fp-place-name"></span><small class="fv-link-sub"></small></span>` });
  button.querySelector('.fp-place-name').textContent = 'Add a folder';
  button.querySelector('.fv-link-sub').textContent = 'Synced or local';
  button.addEventListener('click', () => fvLink(button));
  return button;
}

function fvCloudButton(item) {
  if (item.connected && item.ready) {
    const place = fvPlace(item.path, item.name, fpIcon('cloud', 17), { kind: 'fv-drive fv-cloud', mine: true, title: item.account || item.name });
    place.dataset.cloud = item.kind;
    return place;
  }
  const button = h('button', { type: 'button', class: `list-row fp-place fv-link fv-cloud-off${item.connected ? ' fv-cloud-again' : ''}`, 'data-cloud': item.kind, html: `<span class="fp-place-icon">${fpIcon('cloud', 17)}</span><span class="fv-link-text"><span class="fp-place-name"></span><small class="fv-link-sub"></small></span>` });
  button.querySelector('.fp-place-name').textContent = item.name;
  button.querySelector('.fv-link-sub').textContent = item.connected ? 'Reconnect' : 'Connect';
  button.addEventListener('click', () => fvCloudConnect(item.kind, button));
  return button;
}

async function fvCloudConnect(kind, button) {
  if (typeof saveNow === 'function') await saveNow();
  const answer = await fvApi('/api/cloud_connect', { kind });
  if (answer.error) {
    fvNote(fvErr(answer));
    fpRefuseAt(button);
  }
}

async function fvCloudOff(kind, path) {
  const answer = await fvApi('/api/cloud_disconnect', { kind });
  if (answer.error) {
    fvNote(fvErr(answer));
    return;
  }
  await fvPlacesAgain();
  if (fvReal(FV.loc) && fpInside(FV.loc, path)) await fvGo(FV.root, { quiet: true });
}

async function fvPlacesAgain() {
  const info = await fvApi('/api/files_places');
  if (info.error || !FV.node) return;
  const pc = await fvApi('/api/browse_places');
  if (!FV.node) return;
  info.drives = pc.drives || [];
  FV.places = info;
  FV.root = info.root;
  fvSide(info, false);
  fvSidePaint();
}

async function fvLink(button) {
  const answer = await fvApi('/api/files_link', {});
  if (answer.cancelled || !FV.node) return;
  if (answer.error || !answer.made) {
    fvNote(fvErr(answer));
    fpRefuseAt(button);
    return;
  }
  await fvPlacesAgain();
  const place = [...FV.ui.places.querySelectorAll('.fv-drive')].find((item) => fpSame(item.dataset.loc, answer.made));
  await fvGo(answer.made, { origin: place || null });
}

async function fvUnlink(path) {
  const answer = await fvApi('/api/files_unlink', { path });
  if (answer.error) {
    fvNote(fvErr(answer));
    return;
  }
  await fvPlacesAgain();
  if (fvReal(FV.loc) && fpInside(FV.loc, path)) await fvGo(FV.root, { quiet: true });
}

function fvSidePaint() {
  const ui = FV.ui;
  let best = null;
  ui.places.querySelectorAll('.fp-place[data-loc]').forEach((button) => {
    button.classList.remove('on');
    button.removeAttribute('aria-current');
    const where = button.dataset.loc;
    const hit = fvVirtual(where) ? FV.loc === where : fvReal(FV.loc) && fpInside(FV.loc, where);
    if (hit && (!best || where.length > best.dataset.loc.length)) best = button;
  });
  const glow = ui.places.querySelector('.fp-place-glow');
  if (best) {
    best.classList.add('on');
    best.setAttribute('aria-current', 'page');
  }
  if (glow) {
    glow.classList.toggle('shown', Boolean(best));
    if (best) {
      glow.style.transform = `translateY(${best.offsetTop}px)`;
      glow.style.height = `${best.offsetHeight}px`;
    }
  }
}

async function fvGo(where, { direction = null, quiet = false, select = '', mark = '', keepHistory = false, origin = null } = {}) {
  if (!where) return false;
  const token = ++FV.seq;
  fpWait(FV, token);
  if (FV.pend) fvPendDrop();
  if (FV.ask) FV.ask.finish(false);
  const answer = await fvApi('/api/files_list', fvAsk(where));
  fpWaited(FV, token);
  if (token !== FV.seq || !FV.node) return false;
  if (answer.error) {
    if (!quiet) {
      fvNote(fvErr(answer));
      fpRefuseAt(origin);
    }
    return false;
  }
  const into = origin && origin.classList && origin.classList.contains('fp-card') && origin.isConnected ? origin.getBoundingClientRect() : null;
  const loc = answer.virtual === 'recent' ? FV_RECENT : answer.virtual === 'deleted' ? FV_DELETED : answer.path;
  const previous = FV.loc;
  const real = fvReal;
  const dir = direction !== null ? direction : !previous ? 0 : real(previous) && real(loc) && fpInside(loc, previous) && !fpSame(loc, previous) ? 1 : real(previous) && real(loc) && fpInside(previous, loc) && !fpSame(previous, loc) ? -1 : 0;
  if (previous && !fpSame(previous, loc) && direction === null && !keepHistory) {
    FV.back.push(previous);
    FV.ahead = [];
  }
  const from = real(previous) && real(loc) && fpInside(previous, loc) && !fpSame(previous, loc) ? previous : '';
  FV.loc = loc;
  FV.listing = answer;
  FV.items = answer.items || [];
  FV.picked = new Set();
  FV.anchor = -1;
  fvSelecting(false);
  if (previous) {
    FV.term = '';
    FV.ui.search.value = '';
  } else FV.term = FV.ui.search.value.trim().toLowerCase();
  if (real(loc)) localStorage.setItem('studio.files.here', loc);
  fvCrumbs(answer);
  fvSidePaint();
  fvPaintTools();
  fvSlide(dir, into, from);
  if (previous && !fpSame(previous, loc) && !fvCalm() && FV.ui.crumbs.animate) {
    FV.ui.crumbs.animate([{ opacity: 0, transform: `translateX(${10 * (dir || 0)}px)` }, { opacity: 1, transform: 'none' }], { duration: tierRich() ? 420 : 300, delay: 70, easing: 'cubic-bezier(0.22, 1, 0.36, 1)', fill: 'backwards' });
  }
  const goal = select || mark || from;
  const index = goal ? FV.shown.findIndex((item) => fpSame(item.path, goal) || (from && fpInside(from, item.path) && item.dir)) : -1;
  fvFocus(index, { select: Boolean(select) && index >= 0, scroll: true, instant: true });
  if (index >= 0) FV.anchor = index;
  fvPaintNav();
  if (FV.typing && !FV.typing.edited) fvPathFill(fvPathShown());
  return true;
}

function fvHistory(step) {
  const from = step < 0 ? FV.back : FV.ahead;
  const to = step < 0 ? FV.ahead : FV.back;
  if (!from.length) return;
  const where = from.pop();
  to.push(FV.loc);
  fvGo(where, { direction: fvReal(where) && fvReal(FV.loc) && fpInside(where, FV.loc) ? 1 : -1 });
}

function fvUp() {
  if (FV.listing && FV.listing.parent && fvReal(FV.loc)) fvGo(FV.listing.parent);
}

function fvPaintNav() {
  const ui = FV.ui;
  ui.backBtn.disabled = !FV.back.length;
  ui.aheadBtn.disabled = !FV.ahead.length;
  ui.upBtn.disabled = !(FV.listing && FV.listing.parent && fvReal(FV.loc));
}

function fvPaintTools() {
  const ui = FV.ui;
  const mine = fvHereMine();
  [ui.make, ui.fresh].forEach((button) => {
    button.classList.toggle('fv-off', !mine);
    button.setAttribute('aria-disabled', mine ? 'false' : 'true');
  });
  ui.take.classList.toggle('fv-off', !mine || !fvReal(FV.loc));
  ui.take.setAttribute('aria-disabled', mine && fvReal(FV.loc) ? 'false' : 'true');
  ui.sheet.classList.toggle('fv-outside', !mine);
  ui.sheet.classList.toggle('fv-in-recent', FV.loc === FV_RECENT);
  ui.sheet.classList.toggle('fv-in-deleted', fvBin());
  ui.purge.disabled = !(fvBin() && FV.items.length);
}

function fvCrumbs(answer) {
  const ui = FV.ui;
  const go = (path, button) => fvGo(path, { origin: button });
  if (answer.virtual) {
    const only = fpCrumb({ name: answer.name, path: answer.name }, true, go);
    only.removeAttribute('title');
    ui.crumbFit = () => {
      ui.crumbs.replaceChildren(only);
      ui.crumbWidth = ui.crumbs.clientWidth;
    };
    ui.crumbFit();
    return;
  }
  const make = (crumb, last) => {
    const button = fpCrumb(crumb, last, go);
    button.dataset.path = crumb.path;
    button.dataset.mine = crumb.mine ? '1' : '';
    return button;
  };
  fpCrumbRow(ui, answer.crumbs || [], make, go);
}

function fvSlide(direction, into = null, back = '') {
  const ui = FV.ui;
  const oldGrid = ui.grid;
  const fresh = fvGrid();
  ui.grid = fresh;
  fvApply({ stagger: !into && !back });
  fpSwap(ui, oldGrid, fresh, { direction, into, back: back ? FV.cards.find((card) => card.item.dir && fpInside(back, card.dataset.path)) : null });
}

function fvView(value) {
  if (FV.view === value) return;
  FV.view = value;
  localStorage.setItem('studio.files.view', value);
  const ui = FV.ui;
  const cards = FV.cards.filter((card) => card.isConnected);
  const before = new Map(cards.map((card) => [card, card.getBoundingClientRect()]));
  ui.grid.classList.toggle('grid', value === 'grid');
  ui.grid.classList.toggle('list', value === 'list');
  fvFlipPaint(ui);
  fvGlow(true);
  if (fvCalm()) return;
  const bottom = ui.pane.getBoundingClientRect().bottom + 200;
  cards.forEach((card) => {
    const was = before.get(card);
    const now = card.getBoundingClientRect();
    if (!was || !now.width || now.top > bottom) return;
    card.animate([{ transform: `translate(${was.left - now.left}px, ${was.top - now.top}px)`, opacity: 0.6 }, { transform: 'none', opacity: 1 }], { duration: tierPace(360, 280), easing: FV_EASE });
  });
}

function fvSorted(items) {
  const saved = [FP.sort, FP.rev];
  FP.sort = FV.sort;
  FP.rev = FV.rev;
  try {
    return fpSorted(items);
  } finally {
    [FP.sort, FP.rev] = saved;
  }
}

function fvWanted(item) {
  if (FV.term && !fvLabel(item).toLowerCase().includes(FV.term) && !String(item.title || '').toLowerCase().includes(FV.term)) return false;
  if (FV.filter === 'any' || item.dir) return true;
  const group = FP_GROUPS.find(([label]) => label === FV.filter);
  return Boolean(group && group[1].includes(item.ext || fpExt(item.name)));
}

function fvApply({ flip = false, stagger = false, moved = null } = {}) {
  const ui = FV.ui;
  const focused = FV.shown[FV.focus];
  const before = flip ? fpSeen(FV) : null;
  const list = (fvVirtual(FV.loc) ? FV.items : fvSorted(FV.items)).filter(fvWanted);
  FV.shown = list;
  const known = new Map(FV.cards.map((card) => [card.dataset.path, card]));
  const cards = list.map((item, index) => {
    const old = known.get(item.path);
    const card = old && old.parentNode === ui.grid && (old.dataset.sign === fvSign(item) || old.classList.contains('renaming')) ? old : fvCard(item);
    card.dataset.i = String(index);
    card.id = `fv-card-${index}`;
    card.classList.toggle('fv-cut', Boolean(FV.clip && FV.clip.mode === 'cut' && FV.clip.paths.some((path) => fpSame(path, item.path))));
    if (stagger && !fvCalm() && index < 40) {
      card.style.setProperty('--i', String(Math.round(Math.min(index, 18) * Math.min(1, 7 / Math.max(1, Math.min(list.length, 19) - 1)) * 100) / 100));
      card.classList.add('fv-in');
      card.addEventListener('animationend', () => card.classList.remove('fv-in'), { once: true });
    }
    return card;
  });
  ui.grid.replaceChildren(...cards, ui.glow, ...(FV.band && FV.band.el ? [FV.band.el] : []));
  fpObserve(FV, cards, fvLoad);
  FV.cards = cards;
  const keep = focused ? list.findIndex((item) => item.path === focused.path) : -1;
  FV.focus = keep;
  const present = new Set(list.map((item) => item.path));
  FV.picked = new Set([...FV.picked].filter((path) => present.has(path)));
  fvPaintPicked();
  fvGlow(true);
  fvEmpty();
  fpHeadPaint(FV);
  fvPreview();
  if (before) fpFlip(FV, cards, before, moved ? Object.fromEntries(Object.entries(moved).map(([a, b]) => [b, a])) : {});
}

function fvSign(item) {
  return `${item.name}|${item.modified}|${item.size || 0}|${item.title || ''}`;
}

function fvEmpty() {
  const ui = FV.ui;
  fpMore(ui, FV.listing);
  const text = !FV.items.length ? (FV.loc === FV_RECENT ? 'No recent documents' : fvBin() ? 'Nothing deleted' : 'This folder is empty') : FV.term ? `No matches for \u201c${ui.search.value.trim()}\u201d` : 'Nothing of this type here';
  fpEmptyPaint(ui, FV.listing, !FV.shown.length && Boolean(FV.listing), text);
}

function fvCard(item) {
  const thumb = h('div', { class: `fp-thumb${item.dir ? ' folder' : ' loading'}`, 'data-kind': item.dir ? 'folder' : item.kind || 'file' });
  if (item.dir) thumb.innerHTML = FP_FOLDER;
  else thumb.append(fpGlyph(item));
  const ext = fvIsEssay(item) && thumb.querySelector('.fp-ext');
  if (ext) ext.textContent = 'Document';
  const name = h('div', { class: 'fp-name', title: fvLabel(item) });
  name.textContent = fvLabel(item);
  const meta = h('div', { class: 'fp-meta' });
  meta.textContent = item.dir ? fpDate(item.modified) : fvIsEssay(item) ? fpDate(item.modified) : item.w ? `${item.w} × ${item.h}` : fpSize(item.size);
  const kind = h('div', { class: 'fp-kind', text: fvIsEssay(item) ? 'Document' : fpKindLabel(item) });
  const when = h('div', { class: 'fp-when', text: fpDate(item.modified) });
  const card = h('div', { class: `fp-card fv-card${item.dir ? ' is-dir' : ''}${fvIsEssay(item) ? ' is-essay' : ''}`, role: 'option', tabindex: '-1', 'data-path': item.path, 'aria-selected': 'false' }, thumb, h('div', { class: 'fp-text' }, name, meta, h('div', { class: 'fp-size', text: item.dir ? '' : fpSize(item.size) })), kind, when);
  card.dataset.sign = fvSign(item);
  if (FV.places && fpSame(FV.places.open, item.path)) {
    card.classList.add('fv-current');
    meta.textContent = 'Open now';
  }
  if (item.cloud) {
    card.classList.add('cloud');
    meta.textContent = 'Online only';
  }
  if (item.deleted) {
    const from = fvFolderName(item.from);
    card.classList.add('fv-gone-item');
    card.title = item.origin;
    meta.textContent = `${from} \u00b7 ${fpDate(item.modified)}`;
    kind.textContent = from;
    kind.title = item.from;
    card.querySelector('.fp-size').textContent = item.dir ? '' : fpSize(item.size);
  }
  card.item = item;
  liftPress(card, (event) => fvPress(event, card), true);
  card.addEventListener('dblclick', (event) => {
    if (event.target.closest('.fv-rename') || FV.selecting) return;
    clearTimeout(fvPointerUp.timer);
    fvActivate(card.item, card);
  });
  return card;
}

function fvFolderName(path) {
  const parts = String(path || '').replace(/[\\/]+$/, '').split(/[\\/]/);
  return parts[parts.length - 1] || String(path || '');
}

function fvLoad(card) {
  if (card.dataset.loaded) return;
  card.dataset.loaded = '1';
  if (FV.observer) FV.observer.unobserve(card);
  if (card.item.dir || card.item.pending) return;
  FV.queue.push({ card, token: FV.seq });
  fvPump();
}

function fvPump() {
  while (FV.running < 4 && FV.queue.length) {
    const job = FV.queue.shift();
    if (!job.card.isConnected) continue;
    FV.running += 1;
    const item = job.card.item;
    fpThumb(item, 320)
      .then((made) => made || (item.thumb && fvIsEssay(item) ? { type: 'img', url: item.thumb, paper: true } : null))
      .then((made) => job.card.isConnected && fpPaint(job.card.querySelector('.fp-thumb'), made, false))
      .finally(() => {
        FV.running -= 1;
        fvPump();
      });
  }
}

function fvFocus(index, { select = false, scroll = true, instant = false } = {}) {
  FV.focus = index;
  const item = FV.shown[index];
  if (select) {
    FV.picked = new Set(item ? [item.path] : []);
    FV.anchor = index;
  }
  fvPaintPicked();
  fvGlow(instant);
  const card = FV.cards[index];
  if (scroll && card) card.scrollIntoView({ block: 'nearest' });
  if (card) FV.ui.grid.setAttribute('aria-activedescendant', card.id);
  else FV.ui.grid.removeAttribute('aria-activedescendant');
  fvPreview();
}

function fvSelecting(on) {
  FV.selecting = Boolean(on);
  if (FV.ui && FV.ui.sheet) FV.ui.sheet.classList.toggle('fv-selecting', FV.selecting);
}

function fvToggle(index) {
  const item = FV.shown[index];
  if (!item) return;
  if (FV.picked.has(item.path)) FV.picked.delete(item.path);
  else FV.picked.add(item.path);
  FV.anchor = index;
  fvFocus(index);
}

function fvPaintPicked() {
  FV.cards.forEach((card, index) => {
    const on = FV.picked.has(card.dataset.path);
    card.classList.toggle('on', on);
    card.classList.toggle('focus', index === FV.focus);
    card.setAttribute('aria-selected', on ? 'true' : 'false');
  });
  fvBarPaint();
}

function fvGlow(instant) {
  const glow = FV.ui.glow;
  const card = FV.cards[FV.focus];
  if (!card || !card.isConnected) {
    glow.classList.remove('shown');
    return;
  }
  const fresh = !glow.classList.contains('shown');
  if (instant || fresh) glow.classList.add('jump');
  glow.style.transform = `translate(${card.offsetLeft}px, ${card.offsetTop}px)`;
  glow.style.width = `${card.offsetWidth}px`;
  glow.style.height = `${card.offsetHeight}px`;
  glow.classList.toggle('picked', FV.picked.has(card.dataset.path));
  if (glow.classList.contains('jump')) {
    void glow.offsetWidth;
    glow.classList.remove('jump');
  }
  glow.classList.add('shown');
}

function fvChosen() {
  return FV.shown.filter((item) => FV.picked.has(item.path) && !item.pending);
}

let fvPreviewTimer = 0;

function fvPreview() {
  clearTimeout(fvPreviewTimer);
  fvPreviewTimer = setTimeout(fvPreviewNow, 50);
}

function fvNewest() {
  if (!FV.listing || !FV.ui.preview.getClientRects().length) return [];
  const here = FV.items.filter((item) => !item.dir && !item.pending && !item.cloud);
  const docs = new Map(here.filter(fvIsEssay).map((item) => [item.path.toLowerCase(), item]));
  if (!fvVirtual(FV.loc)) {
    (FV.library || []).forEach((item) => {
      const key = item.path.toLowerCase();
      if (!docs.has(key) && fpInside(item.path, FV.loc)) docs.set(key, { path: item.path, name: `${item.file}.txt`, title: item.title, ext: 'txt', kind: 'essay', modified: item.modified, size: 0 });
    });
  }
  const found = docs.size ? [...docs.values()] : here;
  return found.sort((a, b) => (b.modified || 0) - (a.modified || 0)).slice(0, 3);
}

async function fvLibrary() {
  const node = FV.node;
  const answer = await api('/api/library').catch(() => null);
  if (!answer || !node || node !== FV.node) return;
  FV.library = answer.items || [];
  fvPreview();
}

function fvLatePaint(items) {
  const box = FV.ui.late;
  const known = !box.hidden;
  box.hidden = !items.length;
  if (!items.length) {
    box.replaceChildren();
    return;
  }
  const docs = items.every(fvIsEssay);
  const rows = items.map((item) => {
    const paper = h('span', { class: 'fv-late-paper loading' });
    fpThumb(item, 320).then((made) => paper.isConnected && fpPaint(paper, made, false));
    const name = fvIsEssay(item) && item.title ? item.title : fvLabel(item);
    return h(
      'button',
      { type: 'button', class: 'fv-late-row', title: name, onclick: () => fvActivate(item) },
      paper,
      h('span', { class: 'fv-late-text' }, mathFill(h('span', { class: `fv-late-name${fvIsEssay(item) ? ' doc' : ''}` }), name), h('span', { class: 'fv-late-when', text: fpDate(item.modified) })),
    );
  });
  box.replaceChildren(h('div', { class: 'fv-late-head', text: docs ? 'Newest documents' : 'Newest files' }), ...rows);
  if (fvCalm() || known) return;
  rows.forEach((row, index) => row.animate([{ opacity: 0, translate: '0 8px' }, { opacity: 1, translate: '0 0' }], { duration: 280, delay: 40 + index * 40, easing: FV_EASE, fill: 'backwards' }));
}

function fvPreviewNow() {
  if (!FV.node) return;
  const ui = FV.ui;
  const chosen = fvChosen();
  const item = chosen.length === 1 ? chosen[0] : null;
  const late = chosen.length || fvBin() ? [] : fvNewest();
  const sign = `${item ? `${item.path}|${fvSign(item)}` : `${FV.loc}|${chosen.length}`}|${FV.shown.length}|${FV.insert}|${late.map((entry) => entry.path + entry.modified).join()}`;
  if (ui.preview.dataset.sign === sign) return;
  ui.preview.dataset.sign = sign;
  const big = h('div', { class: 'fp-big-in' });
  if (chosen.length > 1) fpPreviewText(ui, { title: `${chosen.length} selected`, facts: [] });
  else if (!item) fpPreviewText(ui, { title: FV.listing ? (FV.loc === FV_RECENT ? 'Recent' : FV.listing.name) : '', facts: fvBin() ? [...fpCounts(FV.shown), `${fpSize(FV.listing.used || 0)} used`] : fpCounts(FV.shown) });
  else if (item.deleted) {
    if (!item.dir) {
      big.classList.add('loading');
      big.append(fpGlyph(item));
      fpThumb(item, 900).then((made) => ui.preview.dataset.sign === sign && fpPaint(big, made, true));
    }
    fpPreviewText(ui, { title: fvIsEssay(item) && item.title ? item.title : fvLabel(item), doc: Boolean(fvIsEssay(item) && item.title), file: item.from, facts: [item.dir ? 'Folder' : fvIsEssay(item) ? 'Document' : fpKindLabel(item), fpSize(item.size), fpDate(item.modified)] });
  }
  else if (item.dir) fpPreviewText(ui, { title: item.name, facts: ['Folder', fpDate(item.modified)] });
  else {
    const titled = fvIsEssay(item) && item.title;
    big.classList.add('loading');
    big.append(fpGlyph(item));
    fpThumb(item, 900).then((made) => {
      if (ui.preview.dataset.sign !== sign) return;
      fpPaint(big, made, true);
    });
    fpPreviewText(ui, {
      title: titled ? item.title : fvLabel(item),
      doc: Boolean(titled),
      file: titled && item.title !== fvLabel(item) ? fvLabel(item) : '',
      facts: [fvIsEssay(item) ? 'Document' : fpKindLabel(item), item.w ? `${item.w} × ${item.h}` : '', fvIsEssay(item) ? '' : fpSize(item.size), fpDate(item.modified)],
    });
  }
  ui.acts.replaceChildren(...fvActions(item, chosen));
  fvLatePaint(late);
  fpPreviewSwap(ui, item && !item.dir ? big : null);
  if (!fvCalm()) [...ui.acts.children].forEach((button, index) => button.animate([{ opacity: 0, translate: '0 4px' }, { opacity: 1, translate: '0 0' }], { duration: 260, delay: 60 + index * 30, easing: FV_EASE, fill: 'backwards' }));
}

function fvActions(item, chosen) {
  const out = [];
  const pill = (label, run, main = false, look = '') => h('button', { type: 'button', class: `pill ${look || (main ? 'cta' : 'ghost')} small`, text: label, onclick: run });
  if (fvBin()) {
    if (chosen.length) {
      out.push(pill('Restore', () => fvRestore(fvChosen()), true));
      out.push(pill('Delete for good', () => fvForget(fvChosen()), false, 'ghost danger'));
    } else if (FV.items.length) out.push(pill('Empty', () => fvEmptyBin(), false, 'ghost danger'));
    return out;
  }
  if (item && fvOpenable(item)) out.push(pill('Open', () => fvActivate(item), true));
  else if (item && item.dir) out.push(pill('Open', () => fvGo(item.path, { origin: FV.cards.find((entry) => entry.item === item) }), true));
  if (item && FV.insert && fvInsertKind(item)) out.push(pill('Insert', () => fvInsert(item), !fvOpenable(item)));
  if (item && !item.dir && !fvOpenable(item) && !(FV.insert && fvInsertKind(item))) out.push(pill('Preview', () => fvLookOpen(item)));
  if (item && !item.dir && chosen.length <= 1 && FV.places && FV.places.save) out.push(pill('Download', () => fvSaveCopy(item)));
  const cloud = !item && !chosen.length && FV.places ? (FV.places.clouds || []).find((entry) => entry.connected && entry.path && fpSame(entry.path, FV.loc)) : null;
  if (cloud) out.push(pill('Disconnect', () => fvCloudOff(cloud.kind, cloud.path)));
  if (chosen.length > 1) {
    if (chosen.every(fvMine)) out.push(pill('Move', () => fvSendTo(fvChosen(), 'move')));
    out.push(pill('Copy', () => fvSendTo(fvChosen(), 'copy')));
    if (chosen.every(fvMine)) out.push(pill('Delete', () => fvTrash(fvChosen()), false, 'ghost danger'));
  }
  return out;
}

function fvNote(text) {
  fpNote(FV.ui, text);
}

function fvGuard(items) {
  if (items.length && items.every(fvMine)) return true;
  fvNote(FV_OUTSIDE);
  return false;
}

async function fvActivate(item, card = null) {
  if (!item || item.pending) return;
  if (item.deleted) {
    if (!item.dir) fvLookOpen(item, card);
    return;
  }
  if (item.dir) {
    fvGo(item.path, { origin: card || FV.cards.find((entry) => entry.item === item) });
    return;
  }
  if (fvOpenable(item)) {
    fvOpenEssay(item);
    return;
  }
  if (FV.insert && fvInsertKind(item)) {
    fvInsert(item);
    return;
  }
  fvLookOpen(item, card);
}

async function fvOpenEssay(item) {
  if (FV.busy) return;
  FV.busy = true;
  const writing = Boolean(S.name) && !document.documentElement.classList.contains('home');
  try {
    if (writing && typeof settle === 'function') await settle();
    if (writing && S.path && fpSame(S.path, item.path)) {
      filesClose(true);
      return;
    }
    if (typeof flowQuiet === 'function' && writing) flowQuiet(true);
    let state;
    try {
      state = await api('/api/open', { path: item.path });
    } catch (error) {
      state = { error: 'Could not open that file' };
    }
    if (state.error || !state.open) {
      if (typeof flowQuiet === 'function' && writing) flowQuiet(false);
      fvNote(fvErr(state));
      return;
    }
    S.library = null;
    filesClose(true);
    load(state);
    if (writing && typeof feelOpen === 'function' && !fvCalm()) feelOpen(null);
  } finally {
    FV.busy = false;
  }
}

async function fvInsert(item) {
  const kind = fvInsertKind(item);
  if (!kind || !fvWriting()) return;
  const file = await fpBytes(item);
  if (!file) return;
  const path = await upload(file);
  if (!path) return;
  filesClose(true);
  if (kind === 'image') flowInsertBlocks([':::figure', `src: ${path}`, 'width: 70%', ':::'], 'figure');
  else flowInsertBlocks([':::table', `src: ${path}`, ':::'], 'table');
}

function fvLookOpen(item, card = null) {
  if (!item || item.dir) return;
  fvLookClose(true);
  const holder = h('div', { class: 'fv-look-in loading' }, fpGlyph(item));
  const look = h('div', { class: 'fv-look', role: 'dialog', 'aria-label': fvLabel(item) }, holder, h('div', { class: 'fv-look-name', text: fvLabel(item) }));
  look.addEventListener('mousedown', () => fvLookClose());
  FV.ui.sheet.append(look);
  FV.look = look;
  fpThumb(item, 900).then((made) => FV.look === look && fpPaint(holder, made, true));
  if (!look.animate) return;
  if (fvCalm()) {
    look.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'ease-out' });
    return;
  }
  const from = (card || FV.cards[FV.focus] || look).getBoundingClientRect();
  const to = look.getBoundingClientRect();
  const scale = Math.max(0.1, from.width / Math.max(1, to.width));
  look.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220, easing: 'ease-out' });
  holder.animate([{ transform: `translate(${from.left + from.width / 2 - (to.left + to.width / 2)}px, ${from.top + from.height / 2 - (to.top + to.height / 2)}px) scale(${scale})` }, { transform: 'none' }], { duration: 420, easing: 'cubic-bezier(0.2, 0.9, 0.1, 1)' });
}

function fvLookClose(quick = false) {
  const look = FV.look;
  if (!look) return;
  FV.look = null;
  if (quick || !look.animate) {
    look.remove();
    return;
  }
  look.classList.add('leaving');
  look.animate([{ opacity: 1 }, fvCalm() ? { opacity: 0 } : { opacity: 0, transform: 'scale(0.98)' }], { duration: 180, easing: 'ease-in', fill: 'forwards' }).finished.then(() => look.remove(), () => look.remove());
}

async function fvSettleEssay() {
  if (S.name && typeof settle === 'function') await settle();
}

function fvShiftValue(value, moved, nested = true) {
  const shift = (text) => {
    for (const [old, fresh] of Object.entries(moved)) {
      if (text === old || text.startsWith(`${old}\\`) || text.startsWith(`${old}/`)) return fresh + text.slice(old.length);
    }
    return text;
  };
  if (Array.isArray(value)) return value.map((item) => fvShiftValue(item, moved));
  if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([key, item]) => [shift(key), fvShiftValue(item, moved)]));
  if (typeof value === 'string') {
    if (nested && /^[[{]/.test(value)) {
      try {
        return JSON.stringify(fvShiftValue(JSON.parse(value), moved));
      } catch (error) {
        return shift(value);
      }
    }
    return shift(value);
  }
  return value;
}

function fvShiftStore(moved) {
  if (!moved || !Object.keys(moved).length) return;
  for (let i = 0; i < localStorage.length; i += 1) {
    const key = localStorage.key(i);
    if (!key || !key.startsWith('studio.')) continue;
    const value = localStorage.getItem(key);
    const next = fvShiftValue(value, moved);
    if (next !== value) localStorage.setItem(key, next);
  }
}

async function fvSynced(moved = null) {
  S.library = null;
  if (moved) fvShiftStore(moved);
  let state = null;
  try {
    state = await (await fetch('/api/state')).json();
  } catch (error) {
    state = null;
  }
  if (!state) return;
  if (state.open && S.path && !fpSame(state.path, S.path)) {
    if (typeof flowQuiet === 'function') flowQuiet(true);
    load(state);
  } else if (!state.open && document.documentElement.classList.contains('home') && typeof showStart === 'function') showStart(state);
  if (FV.places) FV.places.open = state.open ? state.path : '';
}

function fvLater() {
  const later = FV.later;
  FV.later = null;
  if (later) requestAnimationFrame(() => fvReload(later));
}

async function fvReload({ focus = '', moved = null, flip = true } = {}) {
  if (!FV.node || !FV.loc) return;
  const token = ++FV.seq;
  let answer;
  try {
    answer = await api('/api/files_list', fvAsk(FV.loc));
  } catch (error) {
    answer = { error: 'Could not open that folder' };
  }
  if (token !== FV.seq || !FV.node) return;
  if (answer.error) {
    fvGo(FV.root, { quiet: true });
    return;
  }
  if (FV.ui.grid.querySelector('.fp-card.renaming .fv-rename:not([readonly])')) {
    FV.later = { moved: FV.later && FV.later.moved ? { ...FV.later.moved, ...(moved || {}) } : moved, flip };
    return;
  }
  FV.listing = answer;
  FV.items = [...(answer.items || []), ...(FV.pend && fpSame(FV.pend.loc, FV.loc) ? [FV.pend.item] : [])];
  if (moved) FV.picked = new Set([...FV.picked].map((path) => fvMapped(moved, path) || path));
  fvCrumbs(answer);
  fvPaintTools();
  fvApply({ flip, moved });
  const index = focus ? FV.shown.findIndex((item) => fpSame(item.path, focus)) : -1;
  if (index < 0) return;
  const keep = FV.picked.has(FV.shown[index].path);
  if (keep) FV.anchor = index;
  fvFocus(index, { select: !keep, scroll: true });
}

function fvNewFolder() {
  fvPend(true);
}

function fvNewDoc() {
  fvPend(false);
}

function fvFreeName(stem, ext) {
  const taken = new Set(FV.items.map((item) => item.name.toLowerCase()));
  let name = stem;
  for (let number = 2; taken.has(`${name}${ext}`.toLowerCase()); number += 1) name = `${stem} ${number}`;
  return name;
}

function fvPend(dir) {
  if (!FV.node || !FV.listing) return;
  if (!fvHereMine() || !fvReal(FV.loc)) {
    fvNote(FV_OUTSIDE);
    fpRefuseAt(dir ? FV.ui.make : FV.ui.fresh);
    return;
  }
  if (FV.pend) fvPendDrop();
  const stem = fvFreeName(dir ? 'New folder' : 'Untitled document', dir ? '' : '.txt');
  const name = dir ? stem : `${stem}.txt`;
  const item = { name, path: fpJoin(FV.loc, name), dir, ext: dir ? undefined : 'txt', kind: dir ? undefined : 'essay', modified: Math.floor(Date.now() / 1000), size: 0, mine: true, pending: true };
  FV.pend = { item, loc: FV.loc };
  FV.items = [...FV.items, item];
  FV.term = '';
  FV.ui.search.value = '';
  FV.picked = new Set([item.path]);
  fvApply({ flip: true });
  const index = FV.shown.indexOf(item);
  fvFocus(index, { scroll: true, instant: true });
  FV.anchor = index;
  const card = FV.cards[index];
  if (card) fvRename(card);
}

function fvPendDrop() {
  const pend = FV.pend;
  if (!pend) return;
  FV.pend = null;
  FV.items = FV.items.filter((item) => item !== pend.item);
  FV.picked.delete(pend.item.path);
  if (FV.node && fpSame(FV.loc, pend.loc)) fvApply({ flip: true });
}

function fvBase64(text) {
  const bytes = new TextEncoder().encode(text);
  let out = '';
  for (let i = 0; i < bytes.length; i += 0x8000) out += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(out);
}

async function fvPendSave(item, typed) {
  const pend = FV.pend;
  if (!pend || pend.item !== item) return { error: 'Could not do that' };
  const answer = item.dir ? await fvApi('/api/files_folder', { parent: pend.loc, name: typed }) : await fvApi('/api/files_take', { parent: pend.loc, name: `${typed}.txt`, data: fvBase64(`title: ${typed}\n${FV_STARTER}`) });
  if (answer.error) return answer;
  FV.pend = null;
  FV.items = FV.items.filter((entry) => entry !== item);
  FV.picked = new Set([answer.made]);
  fvRemember({ run: () => fvTrashQuiet([answer.made]) });
  if (FV.node && fpSame(FV.loc, pend.loc)) await fvReload({ focus: answer.made });
  return answer;
}

function fvSplitName(item) {
  if (fvIsEssay(item)) return { stem: fvLabel(item), ext: '' };
  if (item.dir) return { stem: item.name, ext: '' };
  const found = item.name.match(/^(.+?)(\.[^.\s]{1,12})$/);
  return found ? { stem: found[1], ext: found[2] } : { stem: item.name, ext: '' };
}

function fvShake(el) {
  if (el && !fvCalm() && el.animate) el.animate([{ translate: '0 0' }, { translate: '-4px 0' }, { translate: '4px 0' }, { translate: '0 0' }], { duration: 260 });
}

function fvRename(card) {
  if (!card || !card.isConnected || card.classList.contains('renaming')) return;
  const item = card.item;
  if (!item.pending && !fvGuard([item])) return;
  const { stem, ext } = fvSplitName(item);
  const name = card.querySelector('.fp-name');
  const input = h('input', { type: 'text', class: 'fv-rename', value: stem, spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Name' });
  const field = h('span', { class: 'fv-rename-wrap' }, input);
  if (ext) field.append(h('span', { class: 'fv-rename-ext', text: ext, 'aria-hidden': 'true' }));
  name.replaceChildren(field);
  card.classList.add('renaming');
  ['pointerdown', 'mousedown', 'click', 'dblclick'].forEach((kind) => field.addEventListener(kind, (event) => event.stopPropagation()));
  let done = false;
  let busy = false;
  const close = () => {
    done = true;
    card.classList.remove('renaming');
    name.textContent = fvLabel(item);
    fvLater();
  };
  const finish = async (save, stay = false) => {
    if (done || busy) return;
    if (item.pending && (!FV.pend || FV.pend.item !== item)) {
      close();
      return;
    }
    let typed = input.value.trim();
    if (ext && typed.toLowerCase().endsWith(ext.toLowerCase())) typed = typed.slice(0, -ext.length).trim();
    if (fvIsEssay(item) && /\.txt$/i.test(typed)) typed = typed.slice(0, -4).trim();
    const refocus = document.activeElement === input || !FV.ui.sheet.contains(document.activeElement);
    if (!save || !typed || (typed === stem && !item.pending)) {
      close();
      if (item.pending) fvPendDrop();
      if (refocus && FV.node) FV.ui.grid.focus({ preventScroll: true });
      return;
    }
    busy = true;
    input.readOnly = true;
    let answer;
    if (item.pending) answer = await fvPendSave(item, typed);
    else {
      await fvSettleEssay();
      answer = await fvApi('/api/files_rename', { path: item.path, name: `${typed}${ext}` });
    }
    busy = false;
    input.readOnly = false;
    if (answer.error) {
      fvNote(fvErr(answer));
      fvShake(field);
      if (stay && input.isConnected) {
        input.focus();
        input.select();
        return;
      }
      close();
      if (item.pending) fvPendDrop();
      return;
    }
    done = true;
    fvLater();
    if (item.pending) return;
    card.classList.remove('renaming');
    name.textContent = typed;
    if (refocus) FV.ui.grid.focus({ preventScroll: true });
    if (answer.moved && Object.keys(answer.moved).length) {
      const was = item.path;
      const before = fvSplitName(item);
      fvRemember({ run: () => fvRenameBack(answer.path, `${before.stem}${before.ext}`, was) });
      FV.picked = new Set([answer.path]);
      await fvSynced(answer.moved);
      await fvReload({ focus: answer.path, moved: answer.moved });
      const fresh = FV.cards.find((entry) => fpSame(entry.dataset.path, answer.path));
      if (fresh && !fvCalm()) fresh.querySelector('.fp-name').animate([{ opacity: 0, translate: '0 4px' }, { opacity: 1, translate: '0 0' }], { duration: 300, easing: FV_EASE });
    }
  };
  input.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Enter') {
      event.preventDefault();
      finish(true, true);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      finish(false);
    } else if (event.key === 'Tab') {
      event.preventDefault();
      finish(true, true);
    }
  });
  input.addEventListener('blur', () => input.dataset.ready && finish(true));
  input.focus({ preventScroll: true });
  input.select();
  setTimeout(() => {
    if (done || !input.isConnected) return;
    input.dataset.ready = '1';
    if (document.activeElement !== input) {
      input.focus({ preventScroll: true });
      input.select();
    }
  }, 0);
}

async function fvRenameBack(path, name, was) {
  await fvSettleEssay();
  const answer = await fvApi('/api/files_rename', { path, name });
  if (answer.error) {
    toast(fvErr(answer), true);
    return;
  }
  await fvSynced(answer.moved);
  if (FV.node) {
    FV.picked = new Set([answer.path || was]);
    await fvReload({ focus: answer.path || was, moved: answer.moved });
  }
}

function fvRemember(entry) {
  FV.undo.push(entry);
  if (FV.undo.length > 30) FV.undo.shift();
  return entry;
}

async function fvUndoRun(entry) {
  const at = FV.undo.indexOf(entry);
  if (at < 0) return;
  FV.undo.splice(at, 1);
  if (FV.toasted === entry) {
    FV.toasted = null;
    const node = document.getElementById('toast');
    if (node && !node.hidden && typeof conceal === 'function') conceal(node);
  }
  await entry.run();
}

function fvUndoLast() {
  const entry = FV.undo[FV.undo.length - 1];
  if (!entry) {
    fvNote('Nothing to undo');
    return;
  }
  fvUndoRun(entry);
}

function fvTold(text, entry = null) {
  FV.toasted = entry;
  toast(text, false, entry ? [{ label: 'Undo', run: () => fvUndoRun(entry) }] : []);
}

async function fvTrashQuiet(paths) {
  await fvSettleEssay();
  const answer = await fvApi('/api/files_trash', { paths });
  if (answer.error) {
    toast(fvErr(answer), true);
    return;
  }
  if (FV.node) await fvReload();
  await fvSynced();
}

async function fvTrash(items) {
  items = items.filter((item) => item && !item.pending);
  if (!items.length || !fvGuard(items)) return;
  const paths = items.map((item) => item.path);
  const cards = FV.cards.filter((card) => paths.includes(card.dataset.path));
  const at = Math.max(0, Math.min(...items.map((item) => FV.shown.indexOf(item)).filter((index) => index >= 0)));
  if (S.path && items.some((item) => fpSame(item.path, S.path) || fpInside(S.path, item.path))) {
    fvNote('Close this document before deleting it');
    return;
  }
  cards.forEach((card) => card.animate(fvCalm() ? [{ opacity: 1 }, { opacity: 0 }] : [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(0.86)' }], { duration: fvCalm() ? 160 : 220, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' }));
  const [answer] = await Promise.all([fvApi('/api/files_trash', { paths }), new Promise((done) => setTimeout(done, fvCalm() ? 140 : 200))]);
  if (answer.error) {
    cards.forEach((card) => card.getAnimations().forEach((anim) => anim.cancel()));
    fvNote(fvErr(answer));
    return;
  }
  const tokens = answer.undo || [];
  const entry = tokens.length ? fvRemember({ run: () => fvUndo(tokens, paths) }) : null;
  FV.picked = new Set([...FV.picked].filter((path) => !paths.includes(path)));
  if (!FV.picked.size) fvSelecting(false);
  await fvReload();
  if (FV.node && FV.shown.length && !FV.picked.size) fvFocus(Math.min(at, FV.shown.length - 1), { select: true, scroll: true });
  cards.filter((card) => card.isConnected).forEach((card) => card.getAnimations().forEach((anim) => anim.cancel()));
  const count = answer.failed ? tokens.length : items.length;
  const text = count === 1 && !answer.failed ? `${items[0].dir ? 'Folder' : fvIsEssay(items[0]) ? 'Document' : 'File'} deleted` : `${count} items deleted`;
  if (!entry || FV.undo.includes(entry)) fvTold(text, entry);
  if (answer.failed) fvNote(answer.failed);
  await fvSynced();
}

async function fvUndo(tokens, paths) {
  const back = await fvApi('/api/untrash', { tokens });
  if (back.error) {
    toast(fvErr(back), true);
    return;
  }
  S.library = null;
  if (FV.node) {
    FV.picked = new Set(back.restored || paths);
    await fvReload({ focus: (back.restored || paths)[0] });
  }
  await fvSynced();
  toast(back.failed ? `${(back.restored || []).length} restored, ${back.failed} could not be` : 'Restored', Boolean(back.failed));
}

function fvClipboard(mode) {
  const items = fvChosen();
  if (!items.length || items.some((item) => item.deleted)) return;
  if (mode === 'cut' && !fvGuard(items)) return;
  FV.clip = { mode, paths: items.map((item) => item.path) };
  FV.cards.forEach((card) => card.classList.toggle('fv-cut', mode === 'cut' && FV.clip.paths.includes(card.dataset.path)));
  fvNote(mode === 'cut' ? `${items.length === 1 ? 'Cut' : `${items.length} cut`}` : `${items.length === 1 ? 'Copied' : `${items.length} copied`}`);
}

async function fvPaste(into = '') {
  const clip = FV.clip;
  const target = into || FV.loc;
  if (!clip || !clip.paths.length || !fvReal(target)) return;
  const mine = into ? true : fvHereMine();
  if (!mine) {
    fvNote(FV_OUTSIDE);
    return;
  }
  if (clip.mode === 'cut') {
    const moved = await fvMove(clip.paths, target);
    if (moved === null) return;
    FV.clip = null;
    const made = clip.paths.map((path) => fvMapped(moved, path)).filter(Boolean);
    FV.picked = new Set(made);
    await fvReload({ focus: made[made.length - 1] || '', moved });
    return;
  }
  await fvCopyInto(clip.paths, target);
}

function fvMapped(moved, path) {
  const hit = Object.keys(moved || {}).find((key) => fpSame(key, path));
  return hit ? moved[hit] : '';
}

function fvMovedTold(paths, moved) {
  const pairs = paths.map((path) => [fvMapped(moved, path), path]).filter(([now]) => now);
  if (!pairs.length) return;
  fvTold(pairs.length === 1 ? 'Moved' : `${pairs.length} items moved`, fvRemember({ run: () => fvUnmove(pairs) }));
}

async function fvCopyInto(paths, target) {
  await fvSettleEssay();
  const answer = await fvApi('/api/files_copy', { paths, to: target });
  if (answer.error) {
    fvNote(fvErr(answer));
    return [];
  }
  const made = answer.made || [];
  if (made.length) fvRemember({ run: () => fvTrashQuiet(made) });
  if (FV.node && fpSame(FV.loc, target)) {
    FV.picked = new Set(made);
    await fvReload({ focus: made.slice(-1)[0] || '' });
  } else if (made.length) fvTold(made.length === 1 ? 'Copied' : `${made.length} items copied`);
  await fvSynced();
  if (answer.failed) fvNote(answer.failed);
  return made;
}

function fvNameFor(path) {
  const name = String(path).split(/[\\/]/).pop();
  return /\.txt$/i.test(name) ? name.slice(0, -4) : name;
}

async function fvUnmove(pairs) {
  await fvSettleEssay();
  const groups = new Map();
  pairs.forEach(([now, was]) => {
    const parent = fpParentOf(was);
    groups.set(parent, [...(groups.get(parent) || []), [now, was]]);
  });
  const back = {};
  let problem = '';
  for (const [parent, list] of groups) {
    const answer = await fvApi('/api/files_move', { paths: list.map(([now]) => now), to: parent });
    if (answer.error) {
      problem = fvErr(answer);
      continue;
    }
    Object.assign(back, answer.moved || {});
    for (const [now, was] of list) {
      const landed = fvMapped(answer.moved, now) || now;
      if (fpSame(landed, was)) continue;
      const renamed = await fvApi('/api/files_rename', { path: landed, name: fvNameFor(was) });
      if (renamed.error) problem = fvErr(renamed);
      else Object.assign(back, renamed.moved || {});
    }
  }
  await fvSynced(back);
  if (FV.node) {
    FV.picked = new Set(pairs.map(([, was]) => was));
    await fvReload({ focus: pairs[0][1], moved: back });
  }
  if (problem) fvNote(problem);
}

async function fvSendTo(items, mode) {
  items = items.filter((item) => item && !item.pending);
  if (!items.length || (mode === 'move' && !fvGuard(items))) return;
  const paths = items.map((item) => item.path);
  const start = fvReal(FV.loc) ? FV.loc : FV.root;
  const out = await chooseFiles({ folder: true, title: mode === 'copy' ? 'Copy to' : 'Move to', purpose: 'files-move', start, action: mode === 'copy' ? 'Copy here' : 'Move here' });
  const dest = out && out[0] && out[0].path;
  if (!dest || !FV.node) return;
  const look = await fvApi('/api/files_list', { path: dest });
  if (look.error || !look.mine) {
    fvNote(look.error ? fvErr(look) : FV_OUTSIDE);
    return;
  }
  if (mode === 'copy') {
    await fvCopyInto(paths, look.path || dest);
    return;
  }
  const moved = await fvMove(paths, look.path || dest);
  if (moved === null) return;
  const made = paths.map((path) => fvMapped(moved, path)).filter(Boolean);
  FV.picked = new Set(made);
  await fvReload({ focus: made[made.length - 1] || '', moved });
}

async function fvDuplicate(items) {
  if (!fvGuard(items)) return;
  const groups = new Map();
  items.forEach((item) => {
    const parent = fpParentOf(item.path);
    groups.set(parent, [...(groups.get(parent) || []), item.path]);
  });
  const made = [];
  let problem = '';
  for (const [parent, paths] of groups) {
    const answer = await fvApi('/api/files_copy', { paths, to: parent });
    made.push(...(answer.made || []));
    problem = answer.error ? fvErr(answer) : answer.failed || '';
    if (problem) break;
  }
  if (made.length) {
    fvRemember({ run: () => fvTrashQuiet(made) });
    FV.picked = new Set(made);
    await fvReload({ focus: made[made.length - 1] || '' });
    await fvSynced();
  }
  if (problem) fvNote(problem);
}

async function fvMove(paths, target) {
  await fvSettleEssay();
  const answer = await fvApi('/api/files_move', { paths, to: target });
  if (answer.error) {
    fvNote(fvErr(answer));
    return null;
  }
  const moved = answer.moved || {};
  fvMovedTold(paths, moved);
  await fvSynced(moved);
  if (answer.failed) fvNote(answer.failed);
  return moved;
}

function fvPress(event, card) {
  if (event.button !== 0 || card.classList.contains('renaming') || card.item.pending) return;
  event.preventDefault();
  if (FV.typing) fvPathClose(false);
  const index = Number(card.dataset.i);
  const item = card.item;
  FV.ui.grid.focus({ preventScroll: true });
  const wasPicked = FV.picked.has(item.path);
  const mouse = !event.pointerType || event.pointerType === 'mouse';
  const mod = event.ctrlKey || event.metaKey;
  const toggle = FV.selecting && !mouse;
  if (toggle) {
    FV.press = { x: event.clientX, y: event.clientY, card, item, index, single: false, slow: false, toggle, id: event.pointerId, at: event.timeStamp };
    return true;
  }
  if (event.shiftKey && FV.anchor >= 0) fvRange(index, mod);
  else if (mod) {
    if (!wasPicked) {
      FV.picked.add(item.path);
      FV.anchor = index;
    }
    fvFocus(index);
  } else if (!wasPicked) fvFocus(index, { select: true });
  else fvFocus(index);
  const slow = mouse && wasPicked && FV.picked.size === 1 && !mod && !event.shiftKey && event.target.closest('.fp-name') && performance.now() - (card.pickedAt || 0) > 600;
  if (!wasPicked) card.pickedAt = performance.now();
  FV.press = { x: event.clientX, y: event.clientY, card, item, index, single: wasPicked && !mod && !event.shiftKey, unpick: wasPicked && mod && !event.shiftKey, slow, id: event.pointerId, at: event.timeStamp, mouse };
  return true;
}

function fvRange(index, add = false) {
  const anchor = FV.anchor >= 0 ? FV.anchor : Math.max(0, FV.focus);
  const [a, b] = [Math.min(anchor, index), Math.max(anchor, index)];
  const span = FV.shown.slice(a, b + 1).filter((item) => !item.pending).map((item) => item.path);
  FV.picked = new Set(add ? [...FV.picked, ...span] : span);
  FV.anchor = anchor;
  fvFocus(index);
}

function fvPointerMove(event) {
  if (FV.band) {
    fvBandMove(event);
    return;
  }
  const press = FV.press;
  if (FV.drag) {
    fvDragMove(event);
    return;
  }
  if (!press || !(event.buttons & 1)) return;
  if (Math.hypot(event.clientX - press.x, event.clientY - press.y) < 6) return;
  const items = FV.picked.has(press.item.path) ? FV.shown.filter((item) => FV.picked.has(item.path) && !item.pending) : [press.item];
  FV.press = null;
  if (items.some((item) => item.deleted)) return;
  fvDragStart(event, press, items);
}

function fvPointerUp(event) {
  const caught = FV.caught;
  if (caught && caught.id === event.pointerId) {
    FV.caught = null;
    if (caught.press && caught.press.isConnected && caught.press.contains(event.target)) caught.press.click();
  }
  if (FV.band) {
    fvBandEnd(event);
    return;
  }
  if (FV.drag) {
    fvDrop(event);
    return;
  }
  const press = FV.press;
  FV.press = null;
  if (!press) return;
  if (press.toggle) {
    if (typeof HOLD !== 'undefined' && HOLD.held && HOLD.held.id === press.id) return;
    fvToggle(press.index);
    if (!FV.picked.size) fvSelecting(false);
    return;
  }
  if (!press.mouse && typeof HOLD !== 'undefined' && HOLD.held && HOLD.held.id === press.id) return;
  if (event.pointerType !== 'mouse' && event.timeStamp - press.at < LIFT_HOLD && !event.ctrlKey && !event.metaKey && !event.shiftKey) {
    clearTimeout(fvPointerUp.timer);
    fvActivate(press.item, press.card);
    return;
  }
  if (press.unpick) {
    FV.picked.delete(press.item.path);
    FV.anchor = press.index;
    fvFocus(press.index);
    return;
  }
  if (press.slow && event.detail < 2) {
    clearTimeout(fvPointerUp.timer);
    fvPointerUp.timer = setTimeout(() => FV.node && FV.picked.size === 1 && FV.picked.has(press.item.path) && fvRename(press.card), 420);
  } else if (press.single && FV.picked.size > 1) fvFocus(press.index, { select: true });
}

function fvBandStart(event) {
  const mod = event.ctrlKey || event.metaKey;
  if (FV.typing) fvPathClose(false);
  if (event.pointerType === 'touch') return;
  if (!mod && !event.shiftKey) {
    FV.picked = new Set();
    fvSelecting(false);
    fvFocus(-1);
  }
  const grid = FV.ui.grid;
  const box = grid.getBoundingClientRect();
  const k = box.width / Math.max(1, grid.offsetWidth) || 1;
  FV.band = { id: event.pointerId, x: (event.clientX - box.left) / k, y: (event.clientY - box.top) / k, cx: event.clientX, cy: event.clientY, sx: event.clientX, sy: event.clientY, base: new Set(FV.picked), toggle: mod, live: false, el: null, frame: 0, last: -1 };
}

function fvBandMove(event) {
  const band = FV.band;
  if (!band || event.pointerId !== band.id) return;
  band.cx = event.clientX;
  band.cy = event.clientY;
  if (!band.live) {
    if (Math.hypot(event.clientX - band.sx, event.clientY - band.sy) < 5) return;
    band.live = true;
    band.el = h('div', { class: 'fv-band', 'aria-hidden': 'true' });
    FV.ui.grid.append(band.el);
    FV.ui.sheet.classList.add('fv-banding');
    try {
      FV.ui.pane.setPointerCapture(band.id);
    } catch (error) {
      band.capture = false;
    }
  }
  fvBandPaint();
  fvBandScroll();
}

function fvBandPaint() {
  const band = FV.band;
  if (!band || !band.el) return;
  const grid = FV.ui.grid;
  const box = grid.getBoundingClientRect();
  const k = box.width / Math.max(1, grid.offsetWidth) || 1;
  const x = Math.max(0, Math.min(grid.offsetWidth, (band.cx - box.left) / k));
  const y = Math.max(0, Math.min(grid.offsetHeight, (band.cy - box.top) / k));
  const left = Math.min(band.x, x);
  const top = Math.min(band.y, y);
  const right = Math.max(band.x, x);
  const bottom = Math.max(band.y, y);
  band.el.style.transform = `translate(${left}px, ${top}px)`;
  band.el.style.width = `${right - left}px`;
  band.el.style.height = `${bottom - top}px`;
  const next = new Set(band.base);
  let last = -1;
  FV.cards.forEach((card, index) => {
    if (!card.isConnected || card.item.pending) return;
    if (card.offsetLeft >= right || card.offsetLeft + card.offsetWidth <= left || card.offsetTop >= bottom || card.offsetTop + card.offsetHeight <= top) return;
    const path = card.dataset.path;
    if (band.toggle && band.base.has(path)) next.delete(path);
    else next.add(path);
    last = index;
  });
  const same = next.size === FV.picked.size && [...next].every((path) => FV.picked.has(path));
  if (same && last === band.last) return;
  band.last = last;
  FV.picked = next;
  if (last >= 0) FV.anchor = last;
  fvFocus(last >= 0 ? last : FV.focus, { scroll: false });
}

function fvBandScroll() {
  const band = FV.band;
  if (!band || !band.live || band.frame || !edgeStep(FV.ui.pane, band.cy, 48, 16)) return;
  let last = performance.now();
  const tick = (now) => {
    band.frame = 0;
    if (FV.band !== band || !FV.node) return;
    const pane = FV.ui.pane;
    const step = edgeStep(pane, band.cy, 48, Math.max(1, Math.min(32, now - last)));
    last = now;
    const room = step < 0 ? pane.scrollTop > 0 : pane.scrollTop < pane.scrollHeight - pane.clientHeight - 0.5;
    if (!step || !room) return;
    scrollNudge(pane, step);
    fvBandPaint();
    band.frame = requestAnimationFrame(tick);
  };
  band.frame = requestAnimationFrame(tick);
}

function fvBandEnd() {
  const band = FV.band;
  if (!band) return;
  FV.band = null;
  cancelAnimationFrame(band.frame);
  if (!FV.node) return;
  FV.ui.sheet.classList.remove('fv-banding');
  if (band.el) {
    const el = band.el;
    if (fvCalm() || !el.animate) el.remove();
    else el.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 120, easing: 'ease-out', fill: 'forwards' }).finished.then(() => el.remove(), () => el.remove());
  }
  try {
    if (FV.ui.pane.hasPointerCapture && FV.ui.pane.hasPointerCapture(band.id)) FV.ui.pane.releasePointerCapture(band.id);
  } catch (error) {
    band.capture = false;
  }
  fvPreview();
}

function fvDragStart(event, press, items) {
  const ui = FV.ui;
  const cards = FV.cards.filter((card) => items.some((item) => item.path === card.dataset.path));
  const source = press.card;
  const box = source.getBoundingClientRect();
  const thumb = source.querySelector('.fp-thumb').cloneNode(true);
  const ghost = h('div', { class: 'fv-ghost', 'aria-hidden': 'true' }, thumb, h('div', { class: 'fv-ghost-name', text: fvLabel(press.item) }));
  if (items.length > 1) {
    ghost.classList.add('many');
    ghost.classList.toggle('pair', items.length === 2);
    ghost.append(h('span', { class: 'fv-ghost-count', text: `${items.length - 1} more` }));
  }
  ghost.style.width = `${Math.min(170, box.width)}px`;
  ghost.append(h('span', { class: 'fv-ghost-plus', 'aria-hidden': 'true', html: icon('plus', 14) }));
  document.body.append(ghost);
  const dx = Math.min(box.width, 170) / 2;
  FV.drag = { items, cards, ghost, dx, dy: 30, target: null, spring: 0, springOn: null, copy: Boolean(event.ctrlKey || event.metaKey), start: { x: box.left + box.width / 2, y: box.top + box.height / 2 } };
  ghost.classList.toggle('copy', FV.drag.copy);
  cards.forEach((card) => card.classList.add('fv-lifted'));
  document.documentElement.classList.add('feel-dragging', 'fv-dragging');
  clearTimeout(fvPointerUp.timer);
  fvDragMove(event);
  if (!fvCalm()) ghost.animate([{ transform: `${ghost.style.transform} scale(0.9) rotate(0deg)`, opacity: 0.4 }, { opacity: 1 }], { duration: 220, easing: FV_EASE });
}

function fvDropTarget(event) {
  const drag = FV.drag;
  drag.ghost.style.visibility = 'hidden';
  const under = document.elementFromPoint(event.clientX, event.clientY);
  drag.ghost.style.visibility = '';
  if (!under || !FV.node || !FV.node.contains(under)) return null;
  const card = under.closest('.fp-card.is-dir');
  if (card && !drag.items.some((item) => item.path === card.dataset.path)) return { el: card, path: card.dataset.path, mine: fvMine(card.item), spring: true };
  const crumb = under.closest('.fp-crumb[data-path]');
  if (crumb) return { el: crumb, path: crumb.dataset.path, mine: crumb.dataset.mine === '1', spring: !crumb.classList.contains('here') };
  const place = under.closest('.fp-place[data-loc]');
  if (place && place.dataset.loc === FV_DELETED) return { el: place, path: FV_DELETED, mine: true, spring: false, bin: true };
  if (place && place.dataset.loc !== FV_RECENT) return { el: place, path: place.dataset.loc, mine: place.dataset.mine === '1', spring: true };
  if (under.closest('.fp-side') && drag.items.every((item) => item.dir)) return { el: FV.ui.side, path: '', mine: true, spring: false, pin: true };
  if (under.closest('.fp-pane') && fvReal(FV.loc)) return { el: FV.ui.pane, path: FV.loc, mine: fvHereMine(), spring: false };
  return null;
}

function fvDragMove(event) {
  const drag = FV.drag;
  if (!drag) return;
  const x = event.clientX - drag.dx;
  const y = event.clientY - drag.dy;
  const tilt = Math.max(-3, Math.min(3, (event.clientX - (drag.lastX || event.clientX)) * 0.3));
  drag.lastX = event.clientX;
  drag.ghost.style.transform = `translate(${x}px, ${y}px) rotate(${tilt.toFixed(2)}deg)`;
  const target = fvDropTarget(event);
  const same = target && drag.target && target.el === drag.target.el;
  if (!same) {
    if (drag.target) drag.target.el.classList.remove('fv-target', 'fv-refuse');
    drag.target = target;
  }
  fvDragMode(Boolean(event.ctrlKey || event.metaKey));
  fvSpring(event, !same);
}

function fvDragOk(drag, target) {
  if (!target || target.pin) return Boolean(target);
  if (target.bin) return !drag.copy && drag.items.every(fvMine) && !fvBin();
  if (!target.mine) return false;
  if (drag.copy) return true;
  const inside = drag.items.every((item) => fpSame(fpParentOf(item.path), target.path));
  return drag.items.every(fvMine) && !(inside && target.el === FV.ui.pane);
}

function fvDragMode(copy) {
  const drag = FV.drag;
  if (!drag) return;
  drag.copy = copy;
  drag.ghost.classList.toggle('copy', copy);
  const target = drag.target;
  if (!target) return;
  const ok = fvDragOk(drag, target);
  target.el.classList.toggle('fv-target', ok);
  target.el.classList.toggle('fv-refuse', !ok);
}

function fvSpring(event, fresh) {
  const drag = FV.drag;
  const target = drag.target;
  const still = drag.rest && Math.hypot(event.clientX - drag.rest.x, event.clientY - drag.rest.y) < 10;
  if (!fresh && still) return;
  clearTimeout(drag.spring);
  drag.rest = { x: event.clientX, y: event.clientY };
  if (!target || !target.spring) return;
  drag.spring = setTimeout(() => {
    if (!FV.drag || FV.drag.target !== target) return;
    target.el.classList.add('fv-spring');
    setTimeout(() => FV.drag && FV.drag.target === target && fvGo(target.path, { origin: target.el }), fvCalm() ? 0 : 180);
  }, 650);
}

function fvDragEnd(quick = false) {
  const drag = FV.drag;
  if (!drag) return;
  FV.drag = null;
  clearTimeout(drag.spring);
  if (drag.target) drag.target.el.classList.remove('fv-target', 'fv-refuse', 'fv-spring');
  document.documentElement.classList.remove('feel-dragging', 'fv-dragging');
  drag.cards.forEach((card) => card.classList.remove('fv-lifted'));
  if (quick) drag.ghost.remove();
  return drag;
}

async function fvDrop(event) {
  const drag = FV.drag;
  const target = drag.target;
  const ghost = drag.ghost;
  const fly = (to, shrink, then) => {
    if (fvCalm() || !ghost.animate) {
      ghost.remove();
      then();
      return;
    }
    const now = ghost.getBoundingClientRect();
    const dx = to.x - (now.left + now.width / 2);
    const dy = to.y - (now.top + now.height / 2);
    ghost.animate([{ transform: ghost.style.transform, opacity: 1 }, { transform: `${ghost.style.transform.replace(/rotate\([^)]*\)/, '')} translate(${dx}px, ${dy}px) scale(${shrink})`, opacity: shrink < 1 ? 0 : 0.4 }], { duration: shrink < 1 ? 300 : 340, easing: 'cubic-bezier(0.5, 0, 0.2, 1)', fill: 'forwards' }).finished.then(() => ghost.remove(), () => ghost.remove());
    setTimeout(then, shrink < 1 ? 180 : 300);
  };
  if (target && target.bin && fvDragOk(drag, target)) {
    fvDragEnd();
    const spot = target.el.getBoundingClientRect();
    fly({ x: spot.left + 24, y: spot.top + spot.height / 2 }, 0.25, () => {});
    await fvTrash(drag.items);
    return;
  }
  if (target && target.pin) {
    fvDragEnd();
    fvPin(drag.items.map((item) => item.path));
    const pins = [...FV.ui.places.querySelectorAll('.fv-pin')];
    const spot = (pins[pins.length - 1] || target.el).getBoundingClientRect();
    fly({ x: spot.left + spot.width / 2, y: spot.top + spot.height / 2 }, 0.25, () => {});
    return;
  }
  const copy = Boolean(drag.copy || event.ctrlKey || event.metaKey);
  drag.copy = copy;
  if (!target || !fvDragOk(drag, target)) {
    fvDragEnd();
    if (target && (!target.mine || (!copy && !drag.items.every(fvMine)))) fvNote(FV_OUTSIDE);
    const home = drag.cards.find((card) => card.isConnected);
    const box = home ? home.getBoundingClientRect() : null;
    fly(box ? { x: box.left + box.width / 2, y: box.top + box.height / 2 } : drag.start, 1, () => {});
    return;
  }
  const box = target.el.getBoundingClientRect();
  const point = target.el === FV.ui.pane ? { x: event.clientX, y: event.clientY } : { x: box.left + box.width / 2, y: box.top + box.height / 2 };
  fvDragEnd();
  if (!fvCalm() && target.el !== FV.ui.pane) target.el.animate([{ transform: 'none' }, { transform: tierRich() ? 'scale(1.06)' : 'scale(1.03)' }, { transform: 'none' }], { duration: tierPace(360, 260), delay: 160, easing: tierRich() ? motionEase('swing') : FV_EASE });
  const paths = drag.items.map((item) => item.path);
  fly(point, 0.25, () => {});
  if (copy) {
    await fvCopyInto(paths, target.path);
    return;
  }
  const leaving = drag.cards.filter((card) => card.isConnected);
  leaving.forEach((card) => {
    if (!fvCalm()) card.animate([{ opacity: 0.35, transform: 'scale(0.96)' }, { opacity: 0, transform: 'scale(0.8)' }], { duration: 200, easing: 'ease-in', fill: 'forwards' });
  });
  const moved = await fvMove(paths, target.path);
  if (moved === null) {
    leaving.forEach((card) => card.getAnimations().forEach((anim) => anim.cancel()));
    return;
  }
  const made = paths.map((path) => fvMapped(moved, path)).filter(Boolean);
  FV.picked = new Set(made);
  await fvReload({ focus: made.find((path) => FV.shown.some((item) => fpSame(item.path, path))) || '', moved });
  leaving.filter((card) => card.isConnected).forEach((card) => card.getAnimations().forEach((anim) => anim.cancel()));
}

function fvOutsideFiles(event) {
  return Boolean(event.dataTransfer) && [...event.dataTransfer.types].includes('Files');
}

function fvDropLit(spot) {
  const was = FV.dropAt;
  if (was && (!spot || was.el !== spot.el)) was.el.classList.remove('fv-target');
  FV.dropAt = spot;
  if (spot) spot.el.classList.add('fv-target');
}

function fvDropSpot(event) {
  const at = event.target && event.target.closest ? event.target : null;
  if (!at) return null;
  const card = at.closest('.fp-card.is-dir');
  if (card && FV.ui.grid.contains(card) && fvMine(card.item) && !card.item.pending) return { el: card, path: card.dataset.path };
  if (at.closest('.fp-pane, .fp-empty') && fvHereMine() && fvReal(FV.loc)) return { el: FV.ui.pane, path: FV.loc };
  return null;
}

function fvDragOver(event) {
  if (!fvOutsideFiles(event)) return;
  event.preventDefault();
  const spot = fvDropSpot(event);
  event.dataTransfer.dropEffect = spot ? 'copy' : 'none';
  fvDropLit(spot);
}

async function fvTake(event) {
  if (!fvOutsideFiles(event)) return;
  event.preventDefault();
  event.stopPropagation();
  const spot = FV.dropAt || fvDropSpot(event);
  fvDropLit(null);
  if (!spot) {
    fvNote(FV_OUTSIDE);
    return;
  }
  await fvBring([...event.dataTransfer.files], spot.path);
}

function fvImport() {
  if (!fvHereMine() || !fvReal(FV.loc)) {
    fvNote(FV_OUTSIDE);
    return;
  }
  const where = FV.loc;
  const input = h('input', { type: 'file', class: 'fv-import', hidden: true });
  input.multiple = true;
  input.addEventListener('change', () => {
    const files = [...(input.files || [])];
    input.remove();
    if (files.length && FV.node) fvBring(files, where);
  });
  input.addEventListener('cancel', () => input.remove());
  document.body.append(input);
  input.click();
}

async function fvSaveCopy(item) {
  const answer = await fvApi('/api/files_save_copy', { path: item.path });
  if (answer.error) fvNote(fvErr(answer));
}

async function fvBring(files, where) {
  const made = [];
  let problem = '';
  for (const file of files) {
    const data = await new Promise((done) => {
      const reader = new FileReader();
      reader.onload = () => done(String(reader.result).split(',')[1] || '');
      reader.onerror = () => done(null);
      reader.readAsDataURL(file);
    });
    const answer = data === null ? { error: 'Folders cannot be brought in this way' } : await fvApi('/api/files_take', { parent: where, name: file.name, data });
    if (answer.made) made.push(answer.made);
    else problem = fvErr(answer);
  }
  if (made.length) fvRemember({ run: () => fvTrashQuiet(made) });
  if (made.length && FV.node && fpSame(FV.loc, where)) {
    FV.picked = new Set(made);
    await fvReload({ focus: made[made.length - 1] });
    await fvSynced();
  } else if (made.length && FV.node) {
    await fvReload();
    fvTold(made.length === 1 ? 'Added' : `${made.length} items added`);
  }
  if (problem) fvNote(problem);
}

function fvContext(event) {
  if (event.target.closest('input')) return;
  const pin = event.target.closest('.fv-pin');
  if (pin) {
    ctxOpen(event, [{ label: 'Open', run: () => fvGo(pin.dataset.loc, { origin: pin }) }, { label: 'Unpin', run: () => fvPin([pin.dataset.loc], false) }]);
    return;
  }
  const cloud = event.target.closest('.fv-cloud[data-cloud]');
  if (cloud) {
    ctxOpen(event, [{ label: 'Open', run: () => fvGo(cloud.dataset.loc, { origin: cloud }) }, { label: 'Disconnect', run: () => fvCloudOff(cloud.dataset.cloud, cloud.dataset.loc) }]);
    return;
  }
  const linked = event.target.closest('.fv-drive[data-mine="1"]');
  if (linked) {
    ctxOpen(event, [{ label: 'Open', run: () => fvGo(linked.dataset.loc, { origin: linked }) }, { label: 'Remove from sidebar', run: () => fvUnlink(linked.dataset.loc) }]);
    return;
  }
  const card = event.target.closest('.fp-card');
  const touch = event.pointerType === 'touch' || event.pointerType === 'pen';
  let items = [];
  if (card && FV.ui.grid.contains(card)) {
    if (card.item.pending || card.classList.contains('renaming')) return;
    const index = Number(card.dataset.i);
    if (touch && !FV.selecting) {
      event.preventDefault();
      event.stopPropagation();
      clearTimeout(fvPointerUp.timer);
      fvSelecting(true);
      FV.picked = new Set([card.dataset.path]);
      FV.anchor = index;
      fvFocus(index);
      if (!fvCalm() && card.animate) card.animate([{ scale: 1 }, { scale: 0.96 }, { scale: 1 }], { duration: 260, easing: FV_EASE });
      return;
    }
    if (!FV.picked.has(card.dataset.path)) {
      if (FV.selecting) fvToggle(index);
      else fvFocus(index, { select: true });
    }
    items = fvChosen();
  } else if (!event.target.closest('.fp-pane, .fp-empty')) {
    event.preventDefault();
    event.stopPropagation();
    return;
  }
  ctxOpen(event, fvMenuFor(items));
}

function fvMenuFor(items) {
  if (fvBin()) {
    const menu = items.length ? [{ label: 'Restore', run: () => fvRestore(items) }, { label: 'Delete for good', danger: true, run: () => fvForget(items) }] : [];
    if (!items.length && FV.shown.length) menu.push({ label: 'Select all', run: () => fvSelectAll() }, { label: 'Empty', danger: true, run: () => fvEmptyBin() });
    if (!items.length) menu.push({ label: FV.view === 'grid' ? 'View as list' : 'View as grid', run: () => fvViewPick(FV.view === 'grid' ? 'list' : 'grid') });
    return menu;
  }
  const mine = fvHereMine() || (items.length && items.every(fvMine));
  const one = items.length === 1 ? items[0] : null;
  const here = fvReal(FV.loc);
  const menu = [];
  if (one) {
    if (one.dir || fvOpenable(one)) menu.push({ label: 'Open', run: () => fvActivate(one) });
    if (FV.insert && fvInsertKind(one)) menu.push({ label: 'Insert', run: () => fvInsert(one) });
    if (!one.dir && !fvOpenable(one)) menu.push({ label: 'Preview', run: () => fvLookOpen(one) });
  }
  if (items.length) {
    if (one && fvMine(one)) menu.push({ label: 'Rename', run: () => fvRename(FV.cards.find((entry) => fpSame(entry.dataset.path, one.path))) });
    if (items.every(fvMine)) menu.push({ label: 'Make a copy', run: () => fvDuplicate(items) });
    if (items.every(fvMine)) menu.push({ label: 'Cut', run: () => fvClipboard('cut') });
    menu.push({ label: 'Copy', run: () => fvClipboard('copy') });
    if (one && one.dir && fvMine(one) && FV.clip) menu.push({ label: 'Paste into', run: () => fvPaste(one.path) });
    if (items.every((item) => item.dir)) menu.push(items.every((item) => fvPinned(item.path)) ? { label: 'Unpin', run: () => fvPin(items.map((item) => item.path), false) } : { label: 'Pin to sidebar', run: () => fvPin(items.map((item) => item.path)) });
    if (one && !one.dir && FV.places && FV.places.save) menu.push({ label: 'Download a copy', run: () => fvSaveCopy(one) });
    if (one && !(FV.places && FV.places.reveal === false)) menu.push({ label: 'Show in folder', run: () => api('/api/reveal', { path: one.path }) });
    if (items.every(fvMine)) menu.push({ label: 'Delete', danger: true, run: () => fvTrash(items) });
  } else {
    if (mine && here) menu.push({ label: 'New folder', run: () => fvNewFolder() });
    if (mine && here) menu.push({ label: 'New document', run: () => fvNewDoc() });
    if (mine && here && FV.places && FV.places.take) menu.push({ label: 'Import', run: () => fvImport() });
    if (mine && FV.clip && here) menu.push({ label: 'Paste', run: () => fvPaste() });
    if (FV.shown.length) menu.push({ label: 'Select all', run: () => fvSelectAll() });
    menu.push({ label: FV.view === 'grid' ? 'View as list' : 'View as grid', run: () => fvViewPick(FV.view === 'grid' ? 'list' : 'grid') });
  }
  return menu;
}

function fvSelectAll() {
  FV.picked = new Set(FV.shown.filter((item) => !item.pending).map((item) => item.path));
  if (FV.anchor < 0) FV.anchor = 0;
  fvFocus(Math.max(0, FV.focus), { scroll: false });
}

function fvClear() {
  FV.picked = new Set();
  fvSelecting(false);
  fvFocus(FV.focus, { scroll: false });
}

function fvViewPick(value) {
  const button = FV.ui.views.querySelectorAll('button')[value === 'list' ? 1 : 0];
  if (button) button.click();
}

function fvColumns() {
  const cards = FV.cards.filter((card) => card.isConnected);
  if (FV.view === 'list' || cards.length < 2) return 1;
  const top = cards[0].offsetTop;
  const count = cards.findIndex((card) => card.offsetTop !== top);
  return count < 0 ? cards.length : count;
}

function fvTrap(event) {
  const items = [...FV.ui.sheet.querySelectorAll('button, input, .fp-grid')].filter((el) => !el.disabled && el.getClientRects().length && !el.closest('[hidden], .fv-look, .fp-ghost'));
  if (!items.length) return;
  const index = items.indexOf(document.activeElement);
  const next = items[(index + (event.shiftKey ? -1 : 1) + items.length) % items.length];
  event.preventDefault();
  next.focus({ preventScroll: true });
}

function fvKeys(event) {
  if (!FV.node) return;
  if (typeof openMenu !== 'undefined' && openMenu) return;
  if (typeof FP !== 'undefined' && FP.node) return;
  if (FV.ask) {
    fvAskKey(event);
    return;
  }
  const ui = FV.ui;
  const target = event.target;
  if (target && target.classList && (target.classList.contains('fv-rename') || target === ui.path)) return;
  event.stopPropagation();
  if (fpDropKey(event, ui.sheet)) return;
  const typing = Boolean(target && FV.node.contains(target) && target.matches && target.matches('input, textarea'));
  const key = event.key;
  const mod = event.ctrlKey || event.metaKey;
  const lower = key.toLowerCase();
  const stray = !FV.node.contains(target);
  if (FV.drag && (key === 'Control' || key === 'Meta')) {
    fvDragMode(true);
    return;
  }
  if (stray && key !== 'Escape') ui.grid.focus({ preventScroll: true });
  if (FV.look && (key === 'Escape' || key === ' ')) {
    event.preventDefault();
    fvLookClose();
    return;
  }
  if (key === 'Escape') {
    event.preventDefault();
    if (FV.drag) {
      fvDragEnd(true);
      return;
    }
    if (FV.band) {
      fvBandEnd();
      return;
    }
    if (typing && target === ui.search && ui.search.value) {
      ui.search.value = '';
      FV.term = '';
      fvApply({ flip: true });
      ui.grid.focus({ preventScroll: true });
      return;
    }
    if (FV.picked.size || FV.selecting) {
      fvClear();
      return;
    }
    filesClose();
    return;
  }
  if (mod && lower === 'o' && !event.shiftKey) {
    event.preventDefault();
    filesClose();
    return;
  }
  if (key === 'Tab') {
    fvTrap(event);
    return;
  }
  if (mod && lower === 'f') {
    event.preventDefault();
    ui.search.focus();
    ui.search.select();
    return;
  }
  if ((mod && lower === 'l' && !event.shiftKey) || (event.altKey && lower === 'd') || key === 'F4') {
    event.preventDefault();
    fvPathOpen();
    return;
  }
  if (event.altKey && (key === 'ArrowLeft' || key === 'ArrowRight' || key === 'ArrowUp')) {
    event.preventDefault();
    if (key === 'ArrowUp') fvUp();
    else fvHistory(key === 'ArrowLeft' ? -1 : 1);
    return;
  }
  if (mod && event.shiftKey && lower === 'n') {
    event.preventDefault();
    fvNewFolder();
    return;
  }
  if (typing) {
    if (target === ui.search && (key === 'ArrowDown' || key === 'Enter')) {
      event.preventDefault();
      ui.grid.focus({ preventScroll: true });
      if (FV.shown.length) fvFocus(Math.max(0, FV.focus), { select: true });
    }
    return;
  }
  if (mod && lower === 'z' && !event.shiftKey) {
    event.preventDefault();
    fvUndoLast();
    return;
  }
  if (target && target.classList && target.classList.contains('fp-place') && (key === 'ArrowDown' || key === 'ArrowUp')) {
    event.preventDefault();
    const places = [...ui.places.querySelectorAll('.fp-place')];
    const next = places[places.indexOf(target) + (key === 'ArrowDown' ? 1 : -1)];
    if (next) next.focus();
    return;
  }
  if (!stray && target !== ui.grid && !(target && target.closest && target.closest('.fp-grid'))) return;
  if (key === 'ContextMenu' || (event.shiftKey && key === 'F10')) {
    event.preventDefault();
    const card = FV.cards[FV.focus];
    const box = (card || ui.pane).getBoundingClientRect();
    fvContext({ target: card || ui.pane, clientX: box.left + Math.min(box.width / 2, 60), clientY: box.top + Math.min(box.height / 2, 60), preventDefault() {}, stopPropagation() {} });
    return;
  }
  const count = FV.shown.length;
  const cols = fvColumns();
  const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -cols, ArrowDown: cols };
  if (key in moves || key === 'Home' || key === 'End' || key === 'PageUp' || key === 'PageDown') {
    event.preventDefault();
    document.documentElement.classList.add('kbd');
    if (!count) return;
    if (FV.view === 'list' && (key === 'ArrowLeft' || key === 'ArrowRight')) {
      if (key === 'ArrowLeft') fvUp();
      else if (FV.shown[FV.focus] && FV.shown[FV.focus].dir) fvGo(FV.shown[FV.focus].path, { origin: FV.cards[FV.focus] });
      return;
    }
    const page = Math.max(1, Math.floor(ui.pane.clientHeight / ((FV.cards[0] && FV.cards[0].offsetHeight) || 60))) * cols;
    const from = FV.focus < 0 ? (key === 'ArrowLeft' || key === 'ArrowUp' ? count : -1) : FV.focus;
    let next = key === 'Home' ? 0 : key === 'End' ? count - 1 : key === 'PageUp' ? from - page : key === 'PageDown' ? from + page : from + moves[key];
    next = Math.max(0, Math.min(count - 1, next));
    if (event.shiftKey) {
      if (FV.anchor < 0) FV.anchor = Math.max(0, FV.focus);
      fvRange(next, mod);
    } else if (mod) fvFocus(next);
    else {
      fvFocus(next, { select: true });
      fvSelecting(false);
    }
    return;
  }
  const chosen = fvChosen();
  const focused = FV.shown[FV.focus];
  if (key === 'Enter') {
    event.preventDefault();
    const one = chosen.length === 1 ? chosen[0] : !chosen.length && focused ? focused : null;
    if (one) fvActivate(one, FV.cards[FV.shown.indexOf(one)]);
    return;
  }
  if (key === 'Backspace') {
    event.preventDefault();
    fvUp();
    return;
  }
  if (key === 'Delete') {
    event.preventDefault();
    if (chosen.length) (fvBin() ? fvForget : fvTrash)(chosen);
    return;
  }
  if (key === 'F2') {
    event.preventDefault();
    if (chosen.length === 1) fvRename(FV.cards[FV.shown.indexOf(chosen[0])]);
    return;
  }
  if (mod && key === ' ') {
    event.preventDefault();
    if (focused) {
      document.documentElement.classList.add('kbd');
      fvToggle(FV.focus);
    }
    return;
  }
  if (key === ' ' && !(FV.typed && performance.now() - FV.typedAt < 700)) {
    event.preventDefault();
    if (focused && !focused.dir) fvLookOpen(focused, FV.cards[FV.focus]);
    return;
  }
  if (mod && lower === 'a') {
    event.preventDefault();
    fvSelectAll();
    return;
  }
  if (mod && (lower === 'x' || lower === 'c')) {
    event.preventDefault();
    fvClipboard(lower === 'x' ? 'cut' : 'copy');
    return;
  }
  if (mod && lower === 'v') {
    event.preventDefault();
    fvPaste();
    return;
  }
  if (!mod && !event.altKey && FV_PATH_KEYS.has(key)) {
    event.preventDefault();
    const here = fvPathShown();
    fvPathOpen(key === '~' || !here ? key : `${here.replace(/[\\/]+$/, '')}${fpSep(here)}`);
    return;
  }
  if (key.length === 1 && !mod && !event.altKey) {
    if (key === ' ') event.preventDefault();
    const now = performance.now();
    FV.typed = now - FV.typedAt < 700 ? FV.typed + lower : lower;
    FV.typedAt = now;
    const start = FV.typed.length > 1 ? Math.max(0, FV.focus) : FV.focus + 1;
    const order = [...FV.shown.slice(start), ...FV.shown.slice(0, start)];
    const hit = order.find((item) => fvLabel(item).toLowerCase().startsWith(FV.typed));
    if (hit) fvFocus(FV.shown.indexOf(hit), { select: true });
  }
}

function fvConfirm(text, verb) {
  if (FV.ask) FV.ask.finish(false);
  return new Promise((done) => {
    const ui = FV.ui;
    const cancel = h('button', { type: 'button', class: 'pill ghost small', text: 'Cancel' });
    const go = h('button', { type: 'button', class: 'pill small danger fv-ask-go', text: verb });
    const box = h('div', { class: 'fv-ask', role: 'alertdialog', 'aria-label': text }, h('div', { class: 'fv-ask-text', text }), h('div', { class: 'fv-ask-row' }, cancel, go));
    const back = h('div', { class: 'fv-ask-back' }, box);
    const ask = {
      cancel,
      go,
      finish: (yes) => {
        if (FV.ask !== ask) return;
        FV.ask = null;
        back.classList.add('leaving');
        if (fvCalm() || !back.animate) back.remove();
        else back.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 140, easing: 'ease-in', fill: 'forwards' }).finished.then(() => back.remove(), () => back.remove());
        if (FV.node) ui.grid.focus({ preventScroll: true });
        done(yes);
      },
    };
    cancel.addEventListener('click', () => ask.finish(false));
    go.addEventListener('click', () => ask.finish(true));
    back.addEventListener('pointerdown', (event) => event.target === back && ask.finish(false));
    FV.ask = ask;
    ui.stage.append(back);
    go.focus({ preventScroll: true });
    if (!fvCalm() && box.animate) box.animate([{ opacity: 0, transform: 'translateY(6px) scale(0.97)' }, { opacity: 1, transform: 'none' }], { duration: tierPace(260, 200), easing: FV_EASE });
  });
}

function fvAskKey(event) {
  const ask = FV.ask;
  const key = event.key;
  event.stopPropagation();
  if (key === 'Escape') {
    event.preventDefault();
    ask.finish(false);
  } else if (key === 'Enter' || key === ' ') {
    event.preventDefault();
    ask.finish(document.activeElement !== ask.cancel);
  } else if (key === 'Tab' || key === 'ArrowLeft' || key === 'ArrowRight') {
    event.preventDefault();
    (document.activeElement === ask.go ? ask.cancel : ask.go).focus({ preventScroll: true });
  }
}

async function fvRestore(items) {
  items = items.filter((item) => item && item.deleted);
  if (!items.length) return;
  const answer = await fvApi('/api/files_restore', { tokens: items.map((item) => item.token) });
  if (answer.error) {
    fvNote(fvErr(answer));
    return;
  }
  const back = [...(answer.restored || [])];
  let failed = answer.failed || 0;
  if ((answer.missing || []).length && FV.node) {
    const out = await chooseFiles({ folder: true, title: 'Restore to', purpose: 'files-restore', start: FV.root, action: 'Restore here' });
    const dest = out && out[0] && out[0].path;
    if (dest && FV.node) {
      const look = await fvApi('/api/files_list', { path: dest });
      const again = look.error || !look.mine ? { error: look.error || FV_OUTSIDE } : await fvApi('/api/files_restore', { tokens: answer.missing, to: look.path || dest });
      if (again.error) fvNote(fvErr(again));
      back.push(...(again.restored || []));
      failed += again.failed || 0;
    }
  }
  if (!FV.node) return;
  if (back.length) fvTold(back.length === 1 ? 'Restored' : `${back.length} items restored`, fvRemember({ run: () => fvTrashQuiet(back) }));
  FV.picked = new Set([...FV.picked].filter((path) => !items.some((item) => item.path === path)));
  await fvReload();
  await fvSynced();
  if (failed) fvNote(failed === 1 ? 'One item could not be restored' : `${failed} items could not be restored`);
}

async function fvForget(items) {
  items = items.filter((item) => item && item.deleted);
  if (!items.length) return;
  if (!(await fvConfirm(items.length === 1 ? 'Delete for good?' : `Delete ${items.length} items for good?`, 'Delete'))) return;
  const answer = await fvApi('/api/files_forget', { tokens: items.map((item) => item.token) });
  if (answer.error) fvNote(fvErr(answer));
  if (!FV.node) return;
  FV.picked = new Set();
  await fvReload();
}

async function fvEmptyBin() {
  if (!fvBin() || !FV.items.length) return;
  if (!(await fvConfirm('Empty Recently deleted?', 'Empty'))) return;
  const answer = await fvApi('/api/files_empty', {});
  if (answer.error) fvNote(fvErr(answer));
  if (!FV.node) return;
  FV.picked = new Set();
  await fvReload();
}

function fvPathShown() {
  return fvReal(FV.loc) ? FV.loc : '';
}

function fvPathBase() {
  return fvPathShown() || FV.root || '';
}

function fvPathSep() {
  return fpSep(fvPathBase() || '/');
}

function fvPathAbs(raw) {
  let text = String(raw || '').trim().replace(/^"(.*)"$/, '$1').trim();
  if (!text) return '';
  const base = fvPathBase();
  const sep = fvPathSep();
  const home = (FV.places && FV.places.home) || FV.root || base;
  if (text === '~' || /^~[\\/]/.test(text)) text = `${home}${sep}${text.slice(1)}`;
  else if (/^[a-z]:$/i.test(text)) text = `${text}\\`;
  else if (/^[a-z]:[\\/]/i.test(text)) text = String(text);
  else if (/^[\\/]/.test(text)) text = sep === '\\' ? `${(base.match(/^[a-z]:/i) || ['C:'])[0]}${text}` : text;
  else text = `${base}${sep}${text}`;
  const drive = (text.match(/^[a-z]:/i) || [''])[0];
  const parts = [];
  text
    .slice(drive.length)
    .split(/[\\/]+/)
    .forEach((part) => {
      if (!part || part === '.') return;
      if (part === '..') parts.pop();
      else parts.push(part);
    });
  return drive ? `${drive.toUpperCase()}\\${parts.join('\\')}` : `/${parts.join('/')}`;
}

function fvPathSplit(text) {
  const raw = String(text || '').replace(/^"/, '');
  if (!raw.trim() || /^[a-z]:$/i.test(raw.trim()) || raw.trim() === '~') return null;
  const cut = Math.max(raw.lastIndexOf('/'), raw.lastIndexOf('\\'));
  const head = cut >= 0 ? raw.slice(0, cut + 1) : '';
  const part = raw.slice(cut + 1);
  if (part === '.' || part === '..') return null;
  const folder = head ? fvPathAbs(head) : fvPathBase();
  return folder ? { folder, head, part } : null;
}

function fvPathList(folder) {
  const typing = FV.typing;
  const key = String(folder).toLowerCase();
  if (typing && typing.cache.has(key)) return typing.cache.get(key);
  const asked = fvApi('/api/files_list', { path: folder, peek: true }).then((answer) => (answer.error ? [] : answer.items || []));
  if (typing) typing.cache.set(key, asked);
  return asked;
}

function fvPathWire(ui) {
  ui.path.addEventListener('input', (event) => {
    if (!FV.typing) return;
    FV.typing.edited = true;
    fvPathSuggest(Boolean(event.inputType && event.inputType.startsWith('insert')));
  });
  ui.path.addEventListener('keydown', fvPathKey);
  ui.path.addEventListener('blur', () => setTimeout(() => FV.typing && FV.node && document.activeElement !== FV.ui.path && fvPathClose(false), 0));
  ui.suggest.addEventListener('pointerdown', (event) => {
    event.preventDefault();
    event.stopPropagation();
    const row = event.target.closest('.fv-suggest-row');
    if (row && FV.typing) fvPathTake(Number(row.dataset.i), true);
  });
}

function fvPathOpen(seed = null) {
  if (!FV.node) return;
  const ui = FV.ui;
  if (FV.pend) fvPendDrop();
  if (!FV.typing) {
    FV.typing = { edited: false, cache: new Map(), list: [], at: -1, token: 0 };
    ui.sheet.classList.add('fv-typing');
    ui.path.tabIndex = 0;
    if (!fvCalm() && ui.path.animate) ui.path.animate([{ opacity: 0, transform: 'translateY(2px) scale(0.99)' }, { opacity: 1, transform: 'none' }], { duration: tierPace(220, 160), easing: FV_EASE });
  }
  fvPathFill(seed === null ? fvPathShown() : seed);
  ui.path.focus({ preventScroll: true });
  if (seed === null) {
    ui.path.select();
    ui.path.scrollLeft = ui.path.scrollWidth;
  } else {
    FV.typing.edited = true;
    ui.path.setSelectionRange(ui.path.value.length, ui.path.value.length);
    fvPathSuggest(false);
  }
}

function fvPathFill(text) {
  FV.ui.path.value = text;
}

function fvPathClose(focus = true) {
  if (!FV.typing) return;
  const ui = FV.ui;
  FV.typing = null;
  ui.sheet.classList.remove('fv-typing');
  ui.path.tabIndex = -1;
  fvSuggestPaint([]);
  if (FV.listing) fvCrumbs(FV.listing);
  if (focus) ui.grid.focus({ preventScroll: true });
  if (!fvCalm() && ui.crumbs.animate) ui.crumbs.animate([{ opacity: 0 }, { opacity: 1 }], { duration: tierPace(200, 150), easing: 'ease-out' });
}

async function fvPathSuggest(grow) {
  const typing = FV.typing;
  if (!typing) return;
  const input = FV.ui.path;
  const text = input.value;
  const end = input.selectionStart === text.length && input.selectionEnd === text.length;
  const token = ++typing.token;
  const split = fvPathSplit(text);
  if (!split) {
    typing.list = [];
    fvSuggestPaint([]);
    return;
  }
  const items = await fvPathList(split.folder);
  if (FV.typing !== typing || token !== typing.token || input.value !== text) return;
  const part = split.part.toLowerCase();
  const found = items.filter((item) => (item.dir || fvOpenable(item)) && item.name.toLowerCase().startsWith(part));
  found.sort((a, b) => (a.dir === b.dir ? a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }) : a.dir ? -1 : 1));
  typing.list = found.slice(0, 8).map((item) => ({ item, text: `${split.head}${item.name}` }));
  typing.at = -1;
  fvSuggestPaint(typing.list);
  const first = typing.list[0];
  if (grow && end && part && first && first.text.length > text.length && first.text.toLowerCase().startsWith(text.toLowerCase())) {
    input.value = `${text}${first.text.slice(text.length)}`;
    input.setSelectionRange(text.length, input.value.length);
  }
}

function fvSuggestPaint(list) {
  const ui = FV.ui;
  const box = ui.suggest;
  const typing = FV.typing;
  if (!list.length || !typing) {
    box.classList.remove('shown');
    box.replaceChildren();
    return;
  }
  box.replaceChildren(
    ...list.map((entry, index) => {
      const row = h('div', { class: `fv-suggest-row${index === typing.at ? ' on' : ''}`, role: 'option', 'data-i': String(index), 'aria-selected': index === typing.at ? 'true' : 'false', html: `<span class="fv-suggest-icon">${entry.item.dir ? fpIcon('folder', 15) : fvArt('doc', 15)}</span><span class="fv-suggest-name"></span>` });
      row.querySelector('.fv-suggest-name').textContent = fvIsEssay(entry.item) ? fvLabel(entry.item) : entry.item.name;
      return row;
    }),
  );
  const bar = ui.bar.getBoundingClientRect();
  const field = ui.path.getBoundingClientRect();
  const k = bar.width / Math.max(1, ui.bar.offsetWidth) || 1;
  box.style.left = `${(field.left - bar.left) / k}px`;
  box.style.top = `${(field.bottom - bar.top) / k + 4}px`;
  box.style.width = `${Math.max(220, field.width / k)}px`;
  const fresh = !box.classList.contains('shown');
  box.classList.add('shown');
  if (fresh && !fvCalm() && box.animate) box.animate([{ opacity: 0, transform: 'translateY(-4px)' }, { opacity: 1, transform: 'none' }], { duration: tierPace(200, 150), easing: FV_EASE });
}

function fvPathTake(index, go = false) {
  const typing = FV.typing;
  const entry = typing && typing.list[index];
  if (!entry) return;
  const input = FV.ui.path;
  if (go) {
    fvPathGo(entry.text);
    return;
  }
  typing.at = index;
  input.value = entry.text;
  input.setSelectionRange(input.value.length, input.value.length);
  fvSuggestPaint(typing.list);
}

function fvPathKey(event) {
  const typing = FV.typing;
  if (!typing) return;
  event.stopPropagation();
  const input = FV.ui.path;
  const key = event.key;
  if (key === 'Escape') {
    event.preventDefault();
    fvPathClose();
    return;
  }
  if (key === 'Enter') {
    event.preventDefault();
    fvPathGo(input.value);
    return;
  }
  if (key === 'Tab') {
    event.preventDefault();
    const inline = input.selectionStart < input.selectionEnd && input.selectionEnd === input.value.length;
    const entry = inline ? typing.list.find((item) => item.text.toLowerCase() === input.value.toLowerCase()) : typing.list[Math.max(0, typing.at)];
    if (!entry && !inline) return;
    const text = entry ? entry.text : input.value;
    input.value = entry && entry.item.dir ? `${text}${fvPathSep()}` : text;
    input.setSelectionRange(input.value.length, input.value.length);
    typing.edited = true;
    fvPathSuggest(false);
    return;
  }
  if ((key === 'ArrowDown' || key === 'ArrowUp') && typing.list.length) {
    event.preventDefault();
    const count = typing.list.length;
    const next = typing.at < 0 ? (key === 'ArrowDown' ? 0 : count - 1) : (typing.at + (key === 'ArrowDown' ? 1 : -1) + count) % count;
    fvPathTake(next);
    return;
  }
  if ((event.ctrlKey || event.metaKey) && key.toLowerCase() === 'l') {
    event.preventDefault();
    input.select();
  }
}

async function fvPathGo(text) {
  const typing = FV.typing;
  if (!typing) return;
  const target = fvPathAbs(text);
  if (!target) {
    fvPathClose();
    return;
  }
  typing.token += 1;
  fvSuggestPaint([]);
  if (fpSame(target, FV.loc)) {
    fvPathClose();
    return;
  }
  const went = await fvGo(target, { quiet: true });
  if (!FV.node || FV.typing !== typing) return;
  if (went) {
    fvPathClose();
    return;
  }
  const parent = fpParentOf(target);
  const leaf = String(target).split(/[\\/]/).pop().toLowerCase();
  const items = parent && !fpSame(parent, target) ? await fvApi('/api/files_list', { path: parent, peek: true }).then((answer) => (answer.error ? [] : answer.items || [])) : [];
  if (!FV.node || FV.typing !== typing) return;
  const item = items.find((entry) => !entry.dir && entry.name.toLowerCase() === leaf) || items.find((entry) => !entry.dir && fvIsEssay(entry) && fvLabel(entry).toLowerCase() === leaf);
  if (item) {
    fvPathClose();
    if (fvOpenable(item)) {
      fvActivate(item);
      return;
    }
    await fvGo(parent, { select: item.path });
    return;
  }
  fvNote("Can't find that");
  fvShake(FV.ui.path);
  FV.ui.path.focus({ preventScroll: true });
}

function fvBarBuild() {
  const button = (act, art, label, run) => {
    const made = h('button', { type: 'button', class: `fv-sel-btn fv-sel-${act}`, 'data-act': act, title: label, 'aria-label': label, html: `${fvArt(art, 16)}<span class="fv-sel-label"></span>` });
    made.querySelector('.fv-sel-label').textContent = label;
    made.addEventListener('click', run);
    return made;
  };
  const one = () => {
    const chosen = fvChosen();
    return chosen.length === 1 ? chosen[0] : null;
  };
  const count = h('span', { class: 'fv-sel-count', 'aria-live': 'polite' });
  const bar = h(
    'div',
    { class: 'fv-selbar', role: 'toolbar', 'aria-label': 'Selection', 'aria-hidden': 'true' },
    count,
    h('span', { class: 'fv-sel-rule', 'aria-hidden': 'true' }),
    button('open', 'open', 'Open', () => one() && fvActivate(one(), FV.cards[FV.shown.indexOf(one())])),
    button('rename', 'rename', 'Rename', () => one() && fvRename(FV.cards[FV.shown.indexOf(one())])),
    button('move', 'move', 'Move', () => fvSendTo(fvChosen(), 'move')),
    button('copy', 'copy', 'Copy', () => fvSendTo(fvChosen(), 'copy')),
    button('delete', 'trash', 'Delete', () => fvTrash(fvChosen())),
    button('restore', 'restore', 'Restore', () => fvRestore(fvChosen())),
    button('forget', 'trash', 'Delete for good', () => fvForget(fvChosen())),
    button('more', 'more', 'More', (event) => fvMoreMenu(event.currentTarget)),
    button('clear', 'close', 'Clear', () => {
      fvClear();
      FV.ui.grid.focus({ preventScroll: true });
    }),
  );
  bar.inert = true;
  bar.count = count;
  return bar;
}

function fvBarPaint() {
  const ui = FV.ui;
  const bar = ui && ui.selbar;
  if (!bar) return;
  const chosen = fvChosen();
  const on = chosen.length > 0;
  if (on) {
    const one = chosen.length === 1 ? chosen[0] : null;
    const mine = chosen.every(fvMine);
    const show = fvBin() ? { restore: true, forget: true, clear: true } : { open: Boolean(one), rename: Boolean(one && mine), move: mine, copy: true, delete: mine, more: true, clear: true };
    bar.querySelectorAll('.fv-sel-btn').forEach((button) => {
      button.hidden = !show[button.dataset.act];
    });
    bar.count.textContent = `${chosen.length} selected`;
  }
  if (bar.classList.contains('shown') === on) return;
  bar.classList.toggle('shown', on);
  bar.inert = !on;
  bar.setAttribute('aria-hidden', on ? 'false' : 'true');
  ui.sheet.classList.toggle('fv-picking', on);
}

function fvMoreMenu(button) {
  const items = fvChosen();
  if (!items.length) return;
  const box = button.getBoundingClientRect();
  ctxOpen({ target: button, clientX: box.left + box.width / 2, clientY: box.top, preventDefault() {}, stopPropagation() {} }, fvMenuFor(items));
}

function filesShortcut(event) {
  if (FV.node) {
    fvKeys(event);
    return;
  }
  if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey || event.key.toLowerCase() !== 'o' || event.repeat) return;
  if ((typeof FP !== 'undefined' && FP.node) || document.querySelector('.welcome:not(.leaving), .tour')) return;
  event.preventDefault();
  event.stopPropagation();
  openFiles();
}

window.addEventListener('keydown', filesShortcut, true);
window.addEventListener('keyup', (event) => FV.node && FV.drag && (event.key === 'Control' || event.key === 'Meta') && fvDragMode(false), true);
window.addEventListener('pointermove', (event) => FV.node && fvPointerMove(event), { passive: true });
window.addEventListener('pointerup', (event) => FV.node && fvPointerUp(event));
window.addEventListener('pointercancel', () => {
  FV.press = null;
  FV.caught = null;
  if (FV.node) {
    fvBandEnd();
    fvDragEnd(true);
  }
});
window.addEventListener('resize', () => {
  if (!FV.node) return;
  fvGlow(true);
  if (FV.listing) fvCrumbs(FV.listing);
  if (FV.typing) fvSuggestPaint(FV.typing.list);
});

function filesInit() {
  holdOn('.fv-back .fp-pane, .fv-back .fp-empty');
  filesButton();
  filesCommand();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', filesInit);
else filesInit();
