const FV = {
  node: null,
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
};

const FV_RECENT = 'recent:';
const FV_PINS = 'studio.files.pins';
const FV_OUTSIDE = 'Only your Manicule folder can be changed here';
const FV_PLACE_ICONS = { essays: 'essays', recent: 'clock', desktop: 'desktop', documents: 'documents', downloads: 'downloads' };
const FV_INSERTS = { image: new Set(FP_GROUPS[0][1].filter((ext) => !['tif', 'tiff', 'ico'].includes(ext))), sheet: new Set(['csv', 'tsv', 'xlsx', 'xlsm']) };
const FV_NEW_FOLDER = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 7.5a2 2 0 0 1 2-2h3.6a2 2 0 0 1 1.5.7l1.2 1.3h6.7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/><path d="M12 11v5.5M9.25 13.75h5.5"/></svg>';
const FV_EASE = 'cubic-bezier(0.22, 1, 0.36, 1)';

function fvCalm() {
  return typeof fpCalm === 'function' ? fpCalm() : window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function fvWriting() {
  const root = document.documentElement;
  return Boolean(S.name) && !root.classList.contains('home') && !root.matches('.think-mode, .shape-open, .proof-open') && typeof FLOW !== 'undefined' && FLOW.on && Boolean(FLOW.editor);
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

function fvHereMine() {
  return Boolean(FV.listing && FV.listing.mine);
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
  const button = h('button', { id: 'filesBtn', type: 'button', class: 'round', title: 'Files (Ctrl+O)', 'aria-label': 'Files', html: icon('folder', 18) });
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
  ui.take = h('button', { type: 'button', class: 'round small fp-nav fv-take', title: 'Import', 'aria-label': 'Import', html: icon('upload', 17), onclick: () => fvImport() });
  ui.bar = h('div', { class: 'fp-bar' }, ui.backBtn, ui.aheadBtn, ui.upBtn, ui.crumbs, ui.make, ui.search, ui.close);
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
  ui.stage = h('div', { class: 'fp-stage' }, ui.pane, ui.empty, ui.note);
  ui.main = h('section', { class: 'fp-main' }, ui.bar, ui.tools, ui.stage);
  ui.big = h('div', { class: 'fp-big' });
  ui.pname = h('div', { class: 'fp-pname' });
  ui.pmeta = h('div', { class: 'fp-pmeta' });
  ui.acts = h('div', { class: 'fv-acts' });
  ui.preview = h('aside', { class: 'fp-preview' }, ui.big, ui.pname, ui.pmeta, ui.acts);
  ui.sheet = h('div', { class: 'fp-sheet fv-sheet' }, ui.side, ui.main, ui.preview);
  fpSqueezeWatch(ui);
  ui.root = h('div', { class: 'fp-back fv-back', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Files' }, ui.sheet);
  ui.root.addEventListener('mousedown', (event) => {
    if (event.target === ui.root) filesClose();
  });
  ui.root.addEventListener('contextmenu', fvContext);
  ui.root.addEventListener('dragover', fvDragOver);
  ui.root.addEventListener('dragleave', (event) => !ui.pane.contains(event.relatedTarget) && ui.pane.classList.remove('fv-target'));
  ui.root.addEventListener('drop', fvTake);
  ui.pane.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || event.target.closest('.fp-card')) return;
    fvSelecting(false);
    FV.picked = new Set();
    fvFocus(-1);
    ui.grid.focus({ preventScroll: true });
  });
  FV.ui = ui;
  FV.node = ui.root;
  FV.origin = origin;
  document.documentElement.classList.add('fv-open');
  document.body.append(ui.root);
  fvGrow(origin);
  setTimeout(() => FV.node === ui.root && ui.grid.focus({ preventScroll: true }), 30);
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
  fvLookClose(true);
  FV.node = null;
  FV.seq += 1;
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
  if (!(await fvGo(first, { quiet: true, select: open && !start ? open : '' })) && !fpSame(first, FV.root)) await fvGo(FV.root, { quiet: true });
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
  const pins = fvPins().map((path) => fvPlace(path, fvPinName(path), fpIcon('folder', 17), { mine: Boolean(FV.root) && fpInside(path, FV.root), kind: 'fv-pin', title: path }));
  const drives = (info.drives || []).map((item) => fvPlace(item.path, item.name, fpIcon(FP_ICONS[item.icon] || item.icon === 'folder' ? item.icon : 'drive', 17), { kind: 'fv-drive', title: item.mine ? item.name : item.path, mine: Boolean(item.mine) }));
  if (info.link) drives.push(fvLinkButton());
  ui.places.replaceChildren(...places, ...(pins.length ? [head('Pinned'), ...pins] : []), ...(drives.length ? [head(info.side || 'This PC'), ...drives] : []), h('span', { class: 'fp-place-glow', 'aria-hidden': 'true' }));
  if (!enter || fvCalm()) return;
  [...places, ...pins, ...drives].forEach((button, index) => button.animate([{ opacity: 0, transform: 'translateX(-6px)' }, { opacity: 1, transform: 'none' }], { duration: tierPace(320, 260), delay: tierPace(140, 120) + index * tierPace(30, 20), easing: FV_EASE, fill: 'backwards' }));
}

function fvLinkButton() {
  const button = h('button', { type: 'button', class: 'list-row fp-place fv-link', html: `<span class="fp-place-icon">${icon('plus', 17)}</span><span class="fp-place-name"></span>` });
  button.querySelector('.fp-place-name').textContent = 'Add a folder';
  button.addEventListener('click', () => fvLink(button));
  return button;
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
  if (FV.loc !== FV_RECENT && fpInside(FV.loc, path)) await fvGo(FV.root, { quiet: true });
}

function fvSidePaint() {
  const ui = FV.ui;
  let best = null;
  ui.places.querySelectorAll('.fp-place[data-loc]').forEach((button) => {
    button.classList.remove('on');
    button.removeAttribute('aria-current');
    const where = button.dataset.loc;
    const hit = where === FV_RECENT ? FV.loc === FV_RECENT : FV.loc !== FV_RECENT && fpInside(FV.loc, where);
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

async function fvGo(where, { direction = null, quiet = false, select = '', keepHistory = false, origin = null } = {}) {
  if (!where) return false;
  const token = ++FV.seq;
  fpWait(FV, token);
  const answer = await fvApi('/api/files_list', where === FV_RECENT ? { virtual: 'recent' } : { path: where });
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
  const loc = answer.virtual === 'recent' ? FV_RECENT : answer.path;
  const previous = FV.loc;
  const real = (value) => value && value !== FV_RECENT;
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
  fvSelecting(false);
  FV.term = '';
  FV.ui.search.value = '';
  if (real(loc)) localStorage.setItem('studio.files.here', loc);
  fvCrumbs(answer);
  fvSidePaint();
  fvPaintTools();
  fvSlide(dir, into, from);
  const goal = select || from;
  const index = goal ? FV.shown.findIndex((item) => fpSame(item.path, goal) || (from && fpInside(from, item.path) && item.dir)) : -1;
  fvFocus(index, { select: index >= 0, scroll: true, instant: true });
  fvPaintNav();
  return true;
}

function fvHistory(step) {
  const from = step < 0 ? FV.back : FV.ahead;
  const to = step < 0 ? FV.ahead : FV.back;
  if (!from.length) return;
  const where = from.pop();
  to.push(FV.loc);
  fvGo(where, { direction: where !== FV_RECENT && FV.loc !== FV_RECENT && fpInside(where, FV.loc) ? 1 : -1 });
}

function fvUp() {
  if (FV.listing && FV.listing.parent && FV.loc !== FV_RECENT) fvGo(FV.listing.parent);
}

function fvPaintNav() {
  const ui = FV.ui;
  ui.backBtn.disabled = !FV.back.length;
  ui.aheadBtn.disabled = !FV.ahead.length;
  ui.upBtn.disabled = !(FV.listing && FV.listing.parent && FV.loc !== FV_RECENT);
}

function fvPaintTools() {
  const ui = FV.ui;
  const mine = fvHereMine();
  ui.make.classList.toggle('fv-off', !mine);
  ui.make.setAttribute('aria-disabled', mine ? 'false' : 'true');
  ui.take.classList.toggle('fv-off', !mine || FV.loc === FV_RECENT);
  ui.take.setAttribute('aria-disabled', mine && FV.loc !== FV_RECENT ? 'false' : 'true');
  ui.sheet.classList.toggle('fv-outside', !mine);
  ui.sheet.classList.toggle('fv-in-recent', FV.loc === FV_RECENT);
}

function fvCrumbs(answer) {
  const ui = FV.ui;
  const go = (path, button) => fvGo(path, { origin: button });
  if (answer.virtual === 'recent') {
    const only = fpCrumb({ name: 'Recent', path: 'Recent' }, true, go);
    only.removeAttribute('title');
    ui.crumbs.replaceChildren(only);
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
  const list = (FV.loc === FV_RECENT ? FV.items : fvSorted(FV.items)).filter(fvWanted);
  FV.shown = list;
  const known = new Map(FV.cards.map((card) => [card.dataset.path, card]));
  const cards = list.map((item, index) => {
    const old = known.get(item.path);
    const card = old && old.parentNode === ui.grid && (old.dataset.sign === fvSign(item) || old.classList.contains('renaming')) ? old : fvCard(item);
    card.dataset.i = String(index);
    card.id = `fv-card-${index}`;
    card.classList.toggle('fv-cut', Boolean(FV.clip && FV.clip.mode === 'cut' && FV.clip.paths.some((path) => fpSame(path, item.path))));
    if (stagger && !fvCalm() && index < 40) {
      card.style.setProperty('--i', String(Math.min(index, 18)));
      card.classList.add('fv-in');
      card.addEventListener('animationend', () => card.classList.remove('fv-in'), { once: true });
    }
    return card;
  });
  ui.grid.replaceChildren(...cards, ui.glow);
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
  const text = !FV.items.length ? (FV.loc === FV_RECENT ? 'No recent documents' : 'This folder is empty') : FV.term ? `No matches for \u201c${ui.search.value.trim()}\u201d` : 'Nothing of this type here';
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
  card.item = item;
  liftPress(card, (event) => fvPress(event, card), true);
  card.addEventListener('dblclick', (event) => {
    if (event.target.closest('.fv-rename') || FV.selecting) return;
    clearTimeout(fvPointerUp.timer);
    fvActivate(card.item, card);
  });
  return card;
}

function fvLoad(card) {
  if (card.dataset.loaded) return;
  card.dataset.loaded = '1';
  if (FV.observer) FV.observer.unobserve(card);
  if (card.item.dir) return;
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

function fvRange(index) {
  const [a, b] = [Math.min(FV.anchor, index), Math.max(FV.anchor, index)];
  FV.picked = new Set(FV.shown.slice(a, b + 1).map((item) => item.path));
  fvFocus(index);
}

function fvPaintPicked() {
  FV.cards.forEach((card, index) => {
    const on = FV.picked.has(card.dataset.path);
    card.classList.toggle('on', on);
    card.classList.toggle('focus', index === FV.focus);
    card.setAttribute('aria-selected', on ? 'true' : 'false');
  });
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
  const picked = FV.shown.filter((item) => FV.picked.has(item.path));
  if (picked.length) return picked;
  const item = FV.shown[FV.focus];
  return item ? [item] : [];
}

let fvPreviewTimer = 0;

function fvPreview() {
  clearTimeout(fvPreviewTimer);
  fvPreviewTimer = setTimeout(fvPreviewNow, 50);
}

function fvPreviewNow() {
  if (!FV.node) return;
  const ui = FV.ui;
  const chosen = fvChosen();
  const item = chosen.length === 1 ? chosen[0] : null;
  const sign = `${item ? `${item.path}|${fvSign(item)}` : `${FV.loc}|${chosen.length}`}|${FV.shown.length}|${FV.insert}`;
  if (ui.preview.dataset.sign === sign) return;
  ui.preview.dataset.sign = sign;
  const big = h('div', { class: 'fp-big-in' });
  if (chosen.length > 1) fpPreviewText(ui, { title: `${chosen.length} selected`, facts: [] });
  else if (!item) fpPreviewText(ui, { title: FV.listing ? (FV.loc === FV_RECENT ? 'Recent' : FV.listing.name) : '', facts: fpCounts(FV.shown) });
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
  fpPreviewSwap(ui, item && !item.dir ? big : null);
  if (!fvCalm()) [...ui.acts.children].forEach((button, index) => button.animate([{ opacity: 0, translate: '0 4px' }, { opacity: 1, translate: '0 0' }], { duration: 260, delay: 60 + index * 30, easing: FV_EASE, fill: 'backwards' }));
}

function fvActions(item, chosen) {
  const out = [];
  const pill = (label, run, main = false, look = '') => h('button', { type: 'button', class: `pill ${look || (main ? 'cta' : 'ghost')} small`, text: label, onclick: run });
  if (item && fvOpenable(item)) out.push(pill('Open', () => fvActivate(item), true));
  else if (item && item.dir) out.push(pill('Open', () => fvGo(item.path, { origin: FV.cards.find((entry) => entry.item === item) }), true));
  if (item && FV.insert && fvInsertKind(item)) out.push(pill('Insert', () => fvInsert(item), !fvOpenable(item)));
  if (item && !item.dir && !fvOpenable(item) && !(FV.insert && fvInsertKind(item))) out.push(pill('Preview', () => fvLookOpen(item)));
  if (item && !item.dir && chosen.length <= 1 && FV.places && FV.places.save) out.push(pill('Download', () => fvSaveCopy(item)));
  if (chosen.length > 1 && chosen.every(fvMine)) out.push(pill('Delete', () => fvTrash(chosen), false, 'ghost danger'));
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
  if (!item) return;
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

async function fvReload({ focus = '', moved = null, flip = true } = {}) {
  if (!FV.node || !FV.loc) return;
  const token = ++FV.seq;
  let answer;
  try {
    answer = await api('/api/files_list', FV.loc === FV_RECENT ? { virtual: 'recent' } : { path: FV.loc });
  } catch (error) {
    answer = { error: 'Could not open that folder' };
  }
  if (token !== FV.seq || !FV.node) return;
  if (answer.error) {
    fvGo(FV.root, { quiet: true });
    return;
  }
  FV.listing = answer;
  FV.items = answer.items || [];
  if (moved) FV.picked = new Set([...FV.picked].map((path) => moved[path] || path));
  fvCrumbs(answer);
  fvApply({ flip, moved });
  const index = focus ? FV.shown.findIndex((item) => fpSame(item.path, focus)) : -1;
  if (index < 0) return;
  const keep = FV.picked.has(FV.shown[index].path);
  if (keep) FV.anchor = index;
  fvFocus(index, { select: !keep, scroll: true });
}

async function fvNewFolder() {
  if (!fvHereMine()) {
    fvNote(FV_OUTSIDE);
    return;
  }
  const answer = await fvApi('/api/files_folder', { parent: FV.loc });
  if (answer.error) {
    fvNote(fvErr(answer));
    return;
  }
  FV.term = '';
  FV.ui.search.value = '';
  await fvReload({ focus: answer.made });
  const card = FV.cards.find((item) => fpSame(item.dataset.path, answer.made));
  if (card) fvRename(card);
}

function fvRename(card) {
  if (!card || !card.isConnected || card.classList.contains('renaming')) return;
  const item = card.item;
  if (!fvGuard([item])) return;
  const label = fvLabel(item);
  const name = card.querySelector('.fp-name');
  const input = h('input', { type: 'text', class: 'fv-rename', value: label, spellcheck: 'false', 'aria-label': 'Name' });
  name.replaceChildren(input);
  card.classList.add('renaming');
  ['pointerdown', 'mousedown', 'click', 'dblclick'].forEach((kind) => input.addEventListener(kind, (event) => event.stopPropagation()));
  let done = false;
  const finish = async (save) => {
    if (done) return;
    done = true;
    const typed = input.value.trim();
    card.classList.remove('renaming');
    if (!save || !typed || typed === label) {
      name.textContent = label;
      FV.ui.grid.focus({ preventScroll: true });
      return;
    }
    name.textContent = typed;
    await fvSettleEssay();
    const answer = await fvApi('/api/files_rename', { path: item.path, name: typed });
    if (answer.error) {
      name.textContent = label;
      fvNote(fvErr(answer));
      if (!fvCalm()) name.animate([{ transform: 'translateX(0)' }, { transform: 'translateX(-4px)' }, { transform: 'translateX(4px)' }, { transform: 'none' }], { duration: 260 });
      return;
    }
    FV.ui.grid.focus({ preventScroll: true });
    if (answer.moved && Object.keys(answer.moved).length) {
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
      finish(true);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      finish(false);
    }
  });
  input.addEventListener('blur', () => finish(true));
  setTimeout(() => {
    input.focus();
    const dot = item.dir ? -1 : label.lastIndexOf('.');
    if (dot > 0) input.setSelectionRange(0, dot);
    else input.select();
  }, 0);
}

async function fvTrash(items) {
  if (!items.length || !fvGuard(items)) return;
  const cards = FV.cards.filter((card) => items.some((item) => item.path === card.dataset.path));
  const at = Math.max(0, Math.min(...items.map((item) => FV.shown.indexOf(item)).filter((index) => index >= 0)));
  if (S.path && items.some((item) => fpSame(item.path, S.path) || fpInside(S.path, item.path))) {
    fvNote('Close this document before deleting it');
    return;
  }
  cards.forEach((card) => card.animate(fvCalm() ? [{ opacity: 1 }, { opacity: 0 }] : [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(0.86)' }], { duration: fvCalm() ? 160 : 220, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' }));
  await new Promise((done) => setTimeout(done, fvCalm() ? 140 : 200));
  const answer = await fvApi('/api/files_trash', { paths: items.map((item) => item.path) });
  if (answer.error) {
    cards.forEach((card) => card.getAnimations().forEach((anim) => anim.cancel()));
    fvNote(fvErr(answer));
    return;
  }
  FV.picked = new Set();
  fvSelecting(false);
  FV.focus = -1;
  await fvReload();
  if (FV.node && FV.shown.length) fvFocus(Math.min(at, FV.shown.length - 1), { select: true, scroll: true });
  cards.filter((card) => card.isConnected).forEach((card) => card.getAnimations().forEach((anim) => anim.cancel()));
  await fvSynced();
  const tokens = answer.undo || [];
  const count = answer.failed ? tokens.length : items.length;
  const text = count === 1 && !answer.failed ? `${items[0].dir ? 'Folder' : fvIsEssay(items[0]) ? 'Document' : 'File'} deleted` : `${count} items deleted`;
  toast(text, false, tokens.length ? [{ label: 'Undo', run: () => fvUndo(tokens, items.map((item) => item.path)) }] : []);
  if (answer.failed) fvNote(answer.failed);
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
  if (!items.length) return;
  if (mode === 'cut' && !fvGuard(items)) return;
  FV.clip = { mode, paths: items.map((item) => item.path) };
  FV.cards.forEach((card) => card.classList.toggle('fv-cut', mode === 'cut' && FV.clip.paths.includes(card.dataset.path)));
  fvNote(mode === 'cut' ? `${items.length === 1 ? 'Cut' : `${items.length} cut`}` : `${items.length === 1 ? 'Copied' : `${items.length} copied`}`);
}

async function fvPaste(into = '') {
  const clip = FV.clip;
  const target = into || FV.loc;
  if (!clip || !clip.paths.length || target === FV_RECENT) return;
  const mine = into ? true : fvHereMine();
  if (!mine) {
    fvNote(FV_OUTSIDE);
    return;
  }
  await fvSettleEssay();
  if (clip.mode === 'cut') {
    const answer = await fvApi('/api/files_move', { paths: clip.paths, to: target });
    if (answer.error) {
      fvNote(fvErr(answer));
      return;
    }
    FV.clip = null;
    await fvSynced(answer.moved);
    const made = Object.values(answer.moved || {});
    FV.picked = new Set(made);
    await fvReload({ focus: made[made.length - 1] || '', moved: answer.moved });
    if (answer.failed) fvNote(answer.failed);
    return;
  }
  const answer = await fvApi('/api/files_copy', { paths: clip.paths, to: target });
  if (answer.error) {
    fvNote(fvErr(answer));
    return;
  }
  FV.picked = new Set(answer.made || []);
  await fvReload({ focus: (answer.made || []).slice(-1)[0] || '' });
  await fvSynced();
  if (answer.failed) fvNote(answer.failed);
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
  await fvSynced(answer.moved);
  if (answer.failed) fvNote(answer.failed);
  return answer.moved || {};
}

function fvPress(event, card) {
  if (event.button !== 0 || card.classList.contains('renaming')) return;
  event.preventDefault();
  const index = Number(card.dataset.i);
  const item = card.item;
  FV.ui.grid.focus({ preventScroll: true });
  const wasPicked = FV.picked.has(item.path);
  const toggle = FV.selecting && event.pointerType !== 'mouse';
  if (toggle) {
    FV.press = { x: event.clientX, y: event.clientY, card, item, index, single: false, slow: false, toggle, id: event.pointerId };
    return true;
  }
  if (event.ctrlKey || event.metaKey) fvToggle(index);
  else if (event.shiftKey && FV.anchor >= 0) fvRange(index);
  else if (!wasPicked) fvFocus(index, { select: true });
  else fvFocus(index);
  const slow = wasPicked && FV.picked.size === 1 && !event.ctrlKey && !event.shiftKey && event.target.closest('.fp-name') && performance.now() - (card.pickedAt || 0) > 600;
  if (!wasPicked) card.pickedAt = performance.now();
  FV.press = { x: event.clientX, y: event.clientY, card, item, index, single: wasPicked && !event.ctrlKey && !event.metaKey && !event.shiftKey, slow, id: event.pointerId };
  return true;
}

function fvPointerMove(event) {
  const press = FV.press;
  if (FV.drag) {
    fvDragMove(event);
    return;
  }
  if (!press || !(event.buttons & 1)) return;
  if (Math.hypot(event.clientX - press.x, event.clientY - press.y) < 6) return;
  const items = FV.picked.has(press.item.path) ? FV.shown.filter((item) => FV.picked.has(item.path)) : [press.item];
  FV.press = null;
  if (!items.every(fvMine)) {
    fvNote(FV_OUTSIDE);
    return;
  }
  fvDragStart(event, press, items);
}

function fvPointerUp(event) {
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
  if (press.slow && event.detail < 2) {
    clearTimeout(fvPointerUp.timer);
    fvPointerUp.timer = setTimeout(() => FV.node && FV.picked.size === 1 && FV.picked.has(press.item.path) && fvRename(press.card), 420);
  } else if (press.single && FV.picked.size > 1) fvFocus(press.index, { select: true });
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
  document.body.append(ghost);
  const dx = Math.min(box.width, 170) / 2;
  FV.drag = { items, cards, ghost, dx, dy: 30, target: null, spring: 0, springOn: null, start: { x: box.left + box.width / 2, y: box.top + box.height / 2 } };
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
  if (place && place.dataset.loc !== FV_RECENT) return { el: place, path: place.dataset.loc, mine: place.dataset.mine === '1', spring: true };
  if (under.closest('.fp-side') && drag.items.every((item) => item.dir)) return { el: FV.ui.side, path: '', mine: true, spring: false, pin: true };
  if (under.closest('.fp-pane') && FV.loc !== FV_RECENT) return { el: FV.ui.pane, path: FV.loc, mine: fvHereMine(), spring: false };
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
    if (target) {
      const inside = drag.items.every((item) => fpSame(fpParentOf(item.path), target.path));
      target.el.classList.add(target.mine && !(inside && target.el === FV.ui.pane) ? 'fv-target' : 'fv-refuse');
    }
  }
  fvSpring(event, !same);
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
  const inside = target && drag.items.every((item) => fpSame(fpParentOf(item.path), target.path));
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
  if (target && target.pin) {
    fvDragEnd();
    fvPin(drag.items.map((item) => item.path));
    const pins = [...FV.ui.places.querySelectorAll('.fv-pin')];
    const spot = (pins[pins.length - 1] || target.el).getBoundingClientRect();
    fly({ x: spot.left + spot.width / 2, y: spot.top + spot.height / 2 }, 0.25, () => {});
    return;
  }
  if (!target || !target.mine || inside) {
    fvDragEnd();
    if (target && !target.mine) fvNote(FV_OUTSIDE);
    const home = drag.cards.find((card) => card.isConnected);
    const box = home ? home.getBoundingClientRect() : null;
    fly(box ? { x: box.left + box.width / 2, y: box.top + box.height / 2 } : drag.start, 1, () => {});
    return;
  }
  const box = target.el.getBoundingClientRect();
  const point = target.el === FV.ui.pane ? { x: event.clientX, y: event.clientY } : { x: box.left + box.width / 2, y: box.top + box.height / 2 };
  fvDragEnd();
  if (!fvCalm() && target.el !== FV.ui.pane) target.el.animate([{ transform: 'none' }, { transform: tierRich() ? 'scale(1.06)' : 'scale(1.03)' }, { transform: 'none' }], { duration: tierPace(360, 260), delay: 160, easing: tierRich() ? motionEase('swing') : FV_EASE });
  const leaving = drag.cards.filter((card) => card.isConnected);
  fly(point, 0.25, () => {});
  leaving.forEach((card) => {
    if (!fvCalm()) card.animate([{ opacity: 0.35, transform: 'scale(0.96)' }, { opacity: 0, transform: 'scale(0.8)' }], { duration: 200, easing: 'ease-in', fill: 'forwards' });
  });
  const moved = await fvMove(drag.items.map((item) => item.path), target.path);
  if (moved === null) {
    leaving.forEach((card) => card.getAnimations().forEach((anim) => anim.cancel()));
    return;
  }
  const made = Object.values(moved);
  FV.picked = new Set(made);
  await fvReload({ focus: made.find((path) => FV.shown.some((item) => fpSame(item.path, path))) || '', moved });
  leaving.filter((card) => card.isConnected).forEach((card) => card.getAnimations().forEach((anim) => anim.cancel()));
}

function fvOutsideFiles(event) {
  return Boolean(event.dataTransfer) && [...event.dataTransfer.types].includes('Files');
}

function fvDragOver(event) {
  if (!fvOutsideFiles(event)) return;
  event.preventDefault();
  const ok = Boolean(event.target.closest && event.target.closest('.fp-pane, .fp-empty')) && fvHereMine() && FV.loc !== FV_RECENT;
  event.dataTransfer.dropEffect = ok ? 'copy' : 'none';
  FV.ui.pane.classList.toggle('fv-target', ok);
}

async function fvTake(event) {
  if (!fvOutsideFiles(event)) return;
  event.preventDefault();
  event.stopPropagation();
  const ui = FV.ui;
  const ok = ui.pane.classList.contains('fv-target');
  ui.pane.classList.remove('fv-target');
  if (!ok) {
    fvNote(FV_OUTSIDE);
    return;
  }
  await fvBring([...event.dataTransfer.files], FV.loc);
}

function fvImport() {
  if (!fvHereMine() || FV.loc === FV_RECENT) {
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
  if (made.length && FV.node && fpSame(FV.loc, where)) {
    FV.picked = new Set(made);
    await fvReload({ focus: made[made.length - 1] });
    await fvSynced();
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
  const linked = event.target.closest('.fv-drive[data-mine="1"]');
  if (linked) {
    ctxOpen(event, [{ label: 'Open', run: () => fvGo(linked.dataset.loc, { origin: linked }) }, { label: 'Remove from sidebar', run: () => fvUnlink(linked.dataset.loc) }]);
    return;
  }
  const card = event.target.closest('.fp-card');
  let items = [];
  if (card && FV.ui.grid.contains(card)) {
    const index = Number(card.dataset.i);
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
  const mine = fvHereMine() || items.every(fvMine);
  const one = items.length === 1 ? items[0] : null;
  const touch = event.pointerType === 'touch' || event.pointerType === 'pen';
  const menu = [];
  if (one) {
    if (one.dir || fvOpenable(one)) menu.push({ label: 'Open', run: () => fvActivate(one) });
    if (FV.insert && fvInsertKind(one)) menu.push({ label: 'Insert', run: () => fvInsert(one) });
    if (!one.dir && !fvOpenable(one)) menu.push({ label: 'Preview', run: () => fvLookOpen(one) });
  }
  if (items.length) {
    if (touch && !FV.selecting) menu.push({ label: 'Select', run: () => fvSelecting(true) });
    if (one && fvMine(one)) menu.push({ label: 'Rename', run: () => fvRename(FV.cards.find((entry) => fpSame(entry.dataset.path, one.path))) });
    if (items.every(fvMine)) menu.push({ label: 'Duplicate', run: () => fvDuplicate(items) });
    if (items.every(fvMine)) menu.push({ label: 'Cut', run: () => fvClipboard('cut') });
    menu.push({ label: 'Copy', run: () => fvClipboard('copy') });
    if (one && one.dir && fvMine(one) && FV.clip) menu.push({ label: 'Paste into', run: () => fvPaste(one.path) });
    if (items.every((item) => item.dir)) menu.push(items.every((item) => fvPinned(item.path)) ? { label: 'Unpin', run: () => fvPin(items.map((item) => item.path), false) } : { label: 'Pin to sidebar', run: () => fvPin(items.map((item) => item.path)) });
    if (one && !one.dir && FV.places && FV.places.save) menu.push({ label: 'Download a copy', run: () => fvSaveCopy(one) });
    if (one && !(FV.places && FV.places.reveal === false)) menu.push({ label: 'Show in folder', run: () => api('/api/reveal', { path: one.path }) });
    if (items.every(fvMine)) menu.push({ label: 'Delete', danger: true, run: () => fvTrash(items) });
  } else {
    if (mine && FV.loc !== FV_RECENT) menu.push({ label: 'New folder', run: () => fvNewFolder() });
    if (mine && FV.loc !== FV_RECENT && FV.places && FV.places.take) menu.push({ label: 'Import', run: () => fvImport() });
    if (mine && FV.clip && FV.loc !== FV_RECENT) menu.push({ label: 'Paste', run: () => fvPaste() });
    menu.push({ label: FV.view === 'grid' ? 'View as list' : 'View as grid', run: () => fvViewPick(FV.view === 'grid' ? 'list' : 'grid') });
  }
  ctxOpen(event, menu);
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
  const ui = FV.ui;
  const target = event.target;
  if (target && target.classList && target.classList.contains('fv-rename')) return;
  event.stopPropagation();
  if (fpDropKey(event, ui.sheet)) return;
  const typing = Boolean(target && FV.node.contains(target) && target.matches && target.matches('input, textarea'));
  const key = event.key;
  const mod = event.ctrlKey || event.metaKey;
  const lower = key.toLowerCase();
  const stray = !FV.node.contains(target);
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
    if (typing && target === ui.search && ui.search.value) {
      ui.search.value = '';
      FV.term = '';
      fvApply({ flip: true });
      ui.grid.focus({ preventScroll: true });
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
      fvRange(next);
    } else if (mod) fvFocus(next);
    else fvFocus(next, { select: true });
    return;
  }
  const chosen = fvChosen();
  if (key === 'Enter') {
    event.preventDefault();
    if (chosen.length === 1) fvActivate(chosen[0], FV.cards[FV.focus]);
    return;
  }
  if (key === 'Backspace') {
    event.preventDefault();
    fvUp();
    return;
  }
  if (key === 'Delete') {
    event.preventDefault();
    if (chosen.length) fvTrash(chosen);
    return;
  }
  if (key === 'F2') {
    event.preventDefault();
    if (chosen.length === 1) fvRename(FV.cards[FV.shown.indexOf(chosen[0])]);
    return;
  }
  if (key === ' ' && !(FV.typed && performance.now() - FV.typedAt < 700)) {
    event.preventDefault();
    const item = FV.shown[FV.focus];
    if (item && !item.dir) fvLookOpen(item, FV.cards[FV.focus]);
    return;
  }
  if (mod && lower === 'a') {
    event.preventDefault();
    FV.picked = new Set(FV.shown.map((item) => item.path));
    fvFocus(Math.max(0, FV.focus));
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
window.addEventListener('pointermove', (event) => FV.node && fvPointerMove(event), { passive: true });
window.addEventListener('pointerup', (event) => FV.node && fvPointerUp(event));
window.addEventListener('pointercancel', () => {
  FV.press = null;
  if (FV.node) fvDragEnd(true);
});
window.addEventListener('resize', () => {
  if (!FV.node) return;
  fvGlow(true);
  if (FV.listing) fvCrumbs(FV.listing);
});

function filesInit() {
  holdOn('.fv-back .fp-pane, .fv-back .fp-empty');
  filesButton();
  filesCommand();
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', filesInit);
else filesInit();
