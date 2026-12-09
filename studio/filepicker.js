const FP = {
  node: null,
  opts: null,
  resolve: null,
  here: '',
  listing: null,
  items: [],
  shown: [],
  cards: [],
  focus: -1,
  picked: new Set(),
  anchor: -1,
  view: localStorage.getItem('studio.pick.view') || 'grid',
  sort: localStorage.getItem('studio.pick.sort') || 'name',
  filter: 'any',
  all: false,
  term: '',
  back: [],
  ahead: [],
  places: null,
  thumbs: new Map(),
  queue: [],
  running: 0,
  observer: null,
  seq: 0,
  typed: '',
  typedAt: 0,
  last: null,
  confirm: false,
  ui: {},
};

const FP_GROUPS = [
  ['Images', ['png', 'jpg', 'jpeg', 'gif', 'webp', 'bmp', 'svg', 'tif', 'tiff', 'ico']],
  ['Data', ['csv', 'tsv', 'xlsx', 'xlsm', 'json', 'geojson']],
  ['Documents', ['txt', 'manicule', 'eb']],
  ['PDF and Word', ['pdf', 'docx']],
];

const FP_MIME = {
  png: 'image/png',
  jpg: 'image/jpeg',
  jpeg: 'image/jpeg',
  gif: 'image/gif',
  webp: 'image/webp',
  bmp: 'image/bmp',
  svg: 'image/svg+xml',
  tif: 'image/tiff',
  tiff: 'image/tiff',
  ico: 'image/x-icon',
  csv: 'text/csv',
  tsv: 'text/tab-separated-values',
  json: 'application/json',
  geojson: 'application/geo+json',
  txt: 'text/plain',
  pdf: 'application/pdf',
  docx: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  xlsx: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
};

const FP_ICONS = {
  desktop: '<rect x="2.5" y="3.5" width="19" height="13" rx="2.2"/><path d="M8 20.5h8M12 16.5v4"/>',
  documents: '<path d="M14.5 2.5H6.5a2 2 0 0 0-2 2v15a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V7.5z"/><path d="M14 2.5v4a1.5 1.5 0 0 0 1.5 1.5h4"/><path d="M8.5 12.5h7M8.5 16.5h5"/>',
  downloads: '<path d="M12 3.5v11"/><path d="m7.5 10 4.5 4.5 4.5-4.5"/><path d="M4 15.5v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
  cloud: '<path d="M17.5 19H8.5a6 6 0 1 1 5.7-7.9h1.3a4 4 0 0 1 2 7.9z"/>',
  drive: '<path d="M21.5 12.5h-19"/><path d="M5.6 5.6 2.5 12.5v5a2 2 0 0 0 2 2h15a2 2 0 0 0 2-2v-5l-3.1-6.9A2 2 0 0 0 16.6 4.5H7.4a2 2 0 0 0-1.8 1.1z"/><path d="M6.5 16h.01M10 16h.01"/>',
  usb: '<rect x="7" y="9.5" width="10" height="12" rx="2"/><path d="M9 9.5v-6h6v6M10.5 6h.01M13.5 6h.01"/>',
  essays: '<path d="M6 3.5h9l3.5 3.5v13a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-15.5a1 1 0 0 1 1-1z"/><path d="M8.5 15.5c2-3.4 4.4-5.3 7-6.2-.7 2.6-2.5 5-6 6.4"/>',
  grid: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.6"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.6"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.6"/>',
  rows: '<path d="M3.5 6h17M3.5 12h17M3.5 18h17"/>',
  forward: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  back: '<path d="M19 12H5M11 6l-6 6 6 6"/>',
  parent: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  pictures: '<rect x="3" y="3" width="18" height="18" rx="2.5"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>',
};

const FP_FOLDER =
  '<svg viewBox="0 0 64 52" class="fp-folder-art" aria-hidden="true"><path class="fp-folder-back" d="M4 8a5 5 0 0 1 5-5h14.4a5 5 0 0 1 3.6 1.5l3.6 3.7a5 5 0 0 0 3.6 1.5H55a5 5 0 0 1 5 5V44a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z"/><rect class="fp-folder-sheet" x="11" y="9.5" width="42" height="14" rx="2.5"/><path class="fp-folder-front" d="M4 20.5a5 5 0 0 1 5-5h46a5 5 0 0 1 5 5V44a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z"/></svg>';

function fpIcon(name, size = 18) {
  if (FP_ICONS[name]) return `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="${size <= 16 ? 2 : 1.8}" stroke-linecap="round" stroke-linejoin="round">${FP_ICONS[name]}</svg>`;
  return icon(name, size);
}

function fpCalm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function fpExt(name) {
  const match = /\.([^.\\/]+)$/.exec(String(name || ''));
  return match ? match[1].toLowerCase() : '';
}

function fpAccepts(accept) {
  const tokens = String(accept || '')
    .split(',')
    .map((token) => token.trim().toLowerCase())
    .filter(Boolean);
  if (!tokens.length) return null;
  const out = new Set();
  tokens.forEach((token) => {
    if (token.startsWith('.')) out.add(token.slice(1));
    else if (token.endsWith('/*')) {
      const head = token.slice(0, -2);
      Object.entries(FP_MIME).forEach(([ext, mime]) => mime.startsWith(`${head}/`) && out.add(ext));
    } else Object.entries(FP_MIME).forEach(([ext, mime]) => mime === token && out.add(ext));
  });
  return out.size ? out : null;
}

function fpGroupsFor(accept) {
  if (!accept) return FP_GROUPS.map(([label, exts]) => ({ label, exts: new Set(exts) }));
  const groups = FP_GROUPS.map(([label, exts]) => ({ label, exts: new Set(exts.filter((ext) => accept.has(ext))) })).filter((group) => group.exts.size);
  const known = new Set(FP_GROUPS.flatMap(([, exts]) => exts));
  const rest = [...accept].filter((ext) => !known.has(ext));
  if (rest.length) groups.push({ label: 'Files', exts: new Set(rest) });
  return groups;
}

function fpFits(item) {
  const o = FP.opts;
  if (FP.all || (!o.accept && FP.filter === 'any')) return true;
  const ext = item.ext || fpExt(item.name);
  if (FP.filter === 'any') return !o.accept || o.accept.has(ext);
  const group = o.groups.find((entry) => entry.label === FP.filter);
  return Boolean(group && group.exts.has(ext));
}

function fpUsable(item) {
  if (!item || item.dir || FP.opts.mode === 'folder') return false;
  if (FP.opts.mode === 'save') return true;
  return fpFits(item);
}

function fpReachable(item) {
  return Boolean(item) && (item.dir || fpUsable(item));
}

function fpFirst(list = FP.shown) {
  if (FP.opts.mode === 'folder') return -1;
  return list.findIndex(fpReachable);
}

function fpSize(bytes) {
  if (bytes === undefined || bytes === null) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / (1024 * 1024)).toFixed(bytes < 10 * 1024 * 1024 ? 1 : 0)} MB`;
  return `${(bytes / (1024 * 1024 * 1024)).toFixed(1)} GB`;
}

function fpDate(seconds) {
  if (!seconds) return '';
  const when = new Date(seconds * 1000);
  const today = new Date();
  if (when.toDateString() === today.toDateString()) return when.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' });
  return when.toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: when.getFullYear() === today.getFullYear() ? undefined : 'numeric' });
}

function fpKindLabel(item) {
  if (item.dir) return 'Folder';
  const ext = (item.ext || fpExt(item.name)).toUpperCase();
  return ext || 'File';
}

function fpSep(path) {
  return String(path).includes('\\') || /^[a-z]:/i.test(String(path)) ? '\\' : '/';
}

function fpJoin(folder, name) {
  const sep = fpSep(folder);
  return String(folder).endsWith(sep) ? `${folder}${name}` : `${folder}${sep}${name}`;
}

function fpParentOf(path) {
  const parts = String(path).split(/[\\/]/);
  parts.pop();
  const parent = parts.join(fpSep(path));
  return /^[a-z]:$/i.test(parent) ? `${parent}\\` : parent;
}

function fpSame(a, b) {
  const clean = (value) => String(value || '').replace(/[\\/]+$/, '').toLowerCase();
  return clean(a) === clean(b);
}

function fpInside(child, parent) {
  const c = String(child || '').toLowerCase().replace(/[\\/]+$/, '');
  const p = String(parent || '').toLowerCase().replace(/[\\/]+$/, '');
  return c === p || c.startsWith(`${p}\\`) || c.startsWith(`${p}/`);
}

function fpSorted(items) {
  const by = {
    name: (a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }),
    modified: (a, b) => (b.modified || 0) - (a.modified || 0),
    size: (a, b) => (b.size || 0) - (a.size || 0),
    kind: (a, b) => fpKindLabel(a).localeCompare(fpKindLabel(b)) || a.name.localeCompare(b.name, undefined, { numeric: true }),
  }[FP.sort];
  return [...items].sort((a, b) => (a.dir === b.dir ? by(a, b) || a.name.localeCompare(b.name) : a.dir ? -1 : 1));
}

function fpOrigin() {
  const recent = FP.last && performance.now() - FP.last.at < 1500 && FP.last.el;
  const el = recent && recent.isConnected ? recent : document.activeElement;
  if (!el || el === document.body || !el.getBoundingClientRect) return null;
  const box = el.getBoundingClientRect();
  return box.width && box.height ? { el, box } : null;
}

document.addEventListener(
  'pointerdown',
  (event) => {
    if (FP.node && FP.node.contains(event.target)) return;
    const el = event.target.closest && event.target.closest('button, [role="button"], a, .home-tile, .tile');
    FP.last = { el: el || event.target, at: performance.now() };
  },
  true,
);

async function chooseFiles({ accept = '', multiple = false, title = '', purpose = '', bytes = false, folder = false, save = false, name = '', ext = '', start = '', action = '' } = {}) {
  if (FP.node) fpDone(null, true);
  const accepted = save && ext ? new Set([ext]) : fpAccepts(accept);
  const images = new Set(FP_GROUPS[0][1]);
  const data = new Set(FP_GROUPS[1][1]);
  purpose = purpose || (accepted && [...accepted].every((item) => images.has(item)) ? 'image' : accepted && [...accepted].every((item) => data.has(item)) ? 'data' : 'file');
  const mode = folder ? 'folder' : save ? 'save' : 'open';
  const groups = mode === 'open' ? fpGroupsFor(accepted) : [];
  const verb = action || (mode === 'folder' ? 'Choose this folder' : mode === 'save' ? 'Save' : purpose === 'essay' ? 'Open' : 'Choose');
  FP.opts = { accept: accepted, raw: accept, multiple: multiple && mode === 'open', title: title || (mode === 'folder' ? 'Choose a folder' : mode === 'save' ? 'Save as' : 'Choose a file'), purpose, bytes, mode, groups, name, ext, verb };
  FP.filter = 'any';
  FP.all = false;
  FP.term = '';
  FP.back = [];
  FP.ahead = [];
  FP.picked = new Set();
  FP.focus = -1;
  FP.anchor = -1;
  FP.confirm = false;
  const origin = fpOrigin();
  return new Promise((resolve) => {
    FP.resolve = resolve;
    fpBuild(origin);
    fpStart(start);
  });
}

function fpBuild(origin) {
  const o = FP.opts;
  const ui = {};
  ui.title = h('div', { class: 'fp-title', text: o.title });
  ui.places = h('nav', { class: 'fp-places', 'aria-label': 'Places' });
  ui.drives = h('div', { class: 'fp-places fp-drives' });
  ui.recent = h('div', { class: 'fp-places fp-recents' });
  ui.side = h('aside', { class: 'fp-side' }, ui.title, ui.places, h('div', { class: 'fp-side-head', text: 'Drives' }), ui.drives, h('div', { class: 'fp-side-head fp-recent-head', text: 'Recent', hidden: true }), ui.recent);
  ui.backBtn = h('button', { type: 'button', class: 'fp-nav', title: 'Back (Alt+Left)', 'aria-label': 'Back', html: fpIcon('back', 17), onclick: () => fpHistory(-1) });
  ui.aheadBtn = h('button', { type: 'button', class: 'fp-nav', title: 'Forward (Alt+Right)', 'aria-label': 'Forward', html: fpIcon('forward', 17), onclick: () => fpHistory(1) });
  ui.upBtn = h('button', { type: 'button', class: 'fp-nav', title: 'Up (Backspace)', 'aria-label': 'Up', html: fpIcon('parent', 17), onclick: () => fpUp() });
  ui.crumbs = h('div', { class: 'fp-crumbs' });
  ui.search = h('input', { type: 'search', class: 'fp-search', placeholder: 'Search', spellcheck: 'false', 'aria-label': 'Search this folder' });
  ui.search.addEventListener('input', () => {
    FP.term = ui.search.value.trim().toLowerCase();
    fpApply(true);
  });
  ui.sort = dropdown({
    choices: [
      { value: 'name', label: 'Name' },
      { value: 'modified', label: 'Date' },
      { value: 'size', label: 'Size' },
      { value: 'kind', label: 'Type' },
    ],
    value: FP.sort,
    className: 'fp-sort',
    onPick: (value) => {
      FP.sort = value;
      localStorage.setItem('studio.pick.sort', value);
      fpApply(true);
    },
  });
  ui.sort.title = 'Sort by';
  ui.views = segmented(
    [
      { value: 'grid', icon: 'grid', title: 'Grid' },
      { value: 'list', icon: 'list', title: 'List' },
    ].map((item) => ({ ...item, icon: undefined, label: '' })),
    FP.view,
    (value) => fpView(value),
  );
  ui.views.classList.add('fp-views');
  [...ui.views.querySelectorAll('button')].forEach((button, index) => {
    button.innerHTML = fpIcon(index ? 'rows' : 'grid', 16);
    button.setAttribute('aria-label', index ? 'List' : 'Grid');
  });
  ui.bar = h('div', { class: 'fp-bar' }, ui.backBtn, ui.aheadBtn, ui.upBtn, ui.crumbs, ui.search);
  ui.tools = h('div', { class: 'fp-tools' });
  if (o.mode === 'open') {
    const options = [...(o.groups.length > 1 ? [{ value: 'any', label: 'All' }] : []), ...o.groups.map((group) => ({ value: o.groups.length > 1 ? group.label : 'any', label: group.label }))];
    ui.filter = segmented(options, 'any', (value) => {
      FP.filter = value;
      fpApply(true);
    });
    ui.filter.classList.add('fp-filter');
    ui.tools.append(ui.filter);
    if (o.accept) {
      ui.all = h('button', { type: 'button', class: 'fp-all', 'aria-pressed': 'false', html: `<span class="fp-all-box">${icon('check', 12)}</span><span>Show all files</span>` });
      ui.all.addEventListener('click', () => {
        FP.all = !FP.all;
        ui.all.setAttribute('aria-pressed', String(FP.all));
        ui.all.classList.toggle('on', FP.all);
        ui.root.classList.toggle('fp-showing-all', FP.all);
        fpApply(true);
      });
      ui.tools.append(ui.all);
    }
  }
  ui.count = h('span', { class: 'fp-status' });
  ui.tools.append(ui.count, ui.sort, ui.views);
  ui.grid = h('div', { class: `fp-grid ${FP.view}`, role: 'listbox', 'aria-label': 'Files', 'aria-multiselectable': o.multiple ? 'true' : 'false', tabindex: '0' });
  ui.glow = h('div', { class: 'fp-glow', 'aria-hidden': 'true' });
  ui.pane = h('div', { class: 'fp-pane' }, ui.grid);
  ui.empty = h('div', { class: 'fp-empty', hidden: true });
  ui.stage = h('div', { class: 'fp-stage' }, ui.pane, ui.empty);
  ui.system = h('button', { type: 'button', class: 'fp-nav fp-system', title: 'System dialog', 'aria-label': 'System dialog', html: fpIcon('desktop', 17), onclick: () => fpSystem() });
  const native = typeof nativeApi === 'function' && nativeApi();
  if (o.mode !== 'open' && !native) ui.system.hidden = true;
  ui.cancel = h('button', { type: 'button', class: 'pill ghost', text: 'Cancel', onclick: () => fpDone(null) });
  ui.go = h('button', { type: 'button', class: 'pill solid fp-go', text: o.verb, onclick: () => fpChoose() });
  ui.foot = h('div', { class: 'fp-foot' }, ui.system);
  if (o.mode === 'save') {
    ui.name = h('input', { type: 'text', class: 'fp-name-field', spellcheck: 'false', 'aria-label': 'File name', value: o.name || '' });
    ui.name.addEventListener('input', () => {
      FP.confirm = false;
      fpPaintGo();
    });
    ui.name.addEventListener('keydown', (event) => {
      if (event.key === 'Enter') {
        event.preventDefault();
        fpChoose();
      }
    });
    ui.foot.append(h('label', { class: 'fp-namebox' }, h('span', { text: 'Name' }), ui.name));
  }
  ui.foot.append(h('span', { class: 'fp-space' }), ui.cancel, ui.go);
  ui.main = h('section', { class: 'fp-main' }, ui.bar, ui.tools, ui.stage, ui.foot);
  ui.big = h('div', { class: 'fp-big' });
  ui.pname = h('div', { class: 'fp-pname' });
  ui.pmeta = h('div', { class: 'fp-pmeta' });
  ui.preview = h('aside', { class: 'fp-preview', 'aria-live': 'polite' }, ui.big, ui.pname, ui.pmeta);
  ui.drop = h('div', { class: 'fp-drop', html: `${fpIcon('downloads', 30)}<span>Drop to add</span>` });
  ui.sheet = h('div', { class: `fp-sheet fp-${o.mode}` }, ui.side, ui.main, ui.preview, ui.drop);
  ui.root = h('div', { class: 'fp-back', role: 'dialog', 'aria-modal': 'true', 'aria-label': o.title }, ui.sheet);
  ui.root.addEventListener('mousedown', (event) => {
    if (event.target === ui.root) fpDone(null);
  });
  fpDropZone(ui);
  FP.ui = ui;
  FP.node = ui.root;
  FP.origin = origin;
  document.documentElement.classList.add('fp-open');
  document.body.append(ui.root);
  window.addEventListener('keydown', fpKeys, true);
  fpGrow(origin);
  fpPaintGo();
  setTimeout(() => {
    if (FP.node === ui.root) (ui.name || ui.grid).focus({ preventScroll: true });
  }, 30);
}

function fpGrow(origin) {
  const { sheet, root } = FP.ui;
  if (fpCalm() || !sheet.animate) {
    root.animate && root.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'ease-out' });
    return;
  }
  root.animate([{ backgroundColor: 'rgb(var(--shadow) / 0)', backdropFilter: 'blur(0px)' }, {}], { duration: 360, easing: 'ease-out' });
  const to = sheet.getBoundingClientRect();
  const k = to.width / Math.max(1, sheet.offsetWidth) || 1;
  if (!origin) {
    sheet.animate([{ transform: 'translateY(18px) scale(0.96)', opacity: 0 }, { transform: 'none', opacity: 1 }], { duration: 380, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' });
    return;
  }
  const from = origin.box;
  const inset = (box) => `inset(${(box.top - to.top) / k}px ${(to.right - box.right) / k}px ${(to.bottom - box.bottom) / k}px ${(box.left - to.left) / k}px round ${Math.min(box.height / k / 2, 14)}px)`;
  const shift = `translate(${((from.left + from.width / 2 - (to.left + to.width / 2)) / k) * 0.08}px, ${((from.top + from.height / 2 - (to.top + to.height / 2)) / k) * 0.08}px) scale(0.985)`;
  sheet.animate([{ clipPath: inset(from), transform: shift, opacity: 0.35 }, { clipPath: 'inset(0px 0px 0px 0px round 20px)', transform: 'none', opacity: 1, offset: 1 }], { duration: 520, easing: 'cubic-bezier(0.2, 0.9, 0.1, 1)' });
  [FP.ui.side, FP.ui.main, FP.ui.preview].forEach((part, index) => part.animate([{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }], { duration: 360, delay: 120 + index * 50, easing: 'cubic-bezier(0.16, 1, 0.3, 1)', fill: 'backwards' }));
}

function fpShrink(root, sheet, origin, done) {
  const calm = fpCalm() || !sheet.animate;
  const fade = root.animate ? root.animate([{ opacity: 1 }, { opacity: 0 }], { duration: calm ? 140 : 300, easing: 'ease-in', fill: 'forwards' }) : null;
  const after = (ms) => (fade ? fade.finished.then(done, done) : setTimeout(done, ms));
  const target = origin && origin.el && origin.el.isConnected && origin.el.getClientRects().length ? origin.el.getBoundingClientRect() : null;
  if (calm || !target) {
    if (!calm) sheet.animate([{ transform: 'none' }, { transform: 'scale(0.97)' }], { duration: 200, easing: 'ease-in', fill: 'forwards' });
    after(calm ? 150 : 210);
    return;
  }
  const to = sheet.getBoundingClientRect();
  const k = to.width / Math.max(1, sheet.offsetWidth) || 1;
  const inset = `inset(${(target.top - to.top) / k}px ${(to.right - target.right) / k}px ${(to.bottom - target.bottom) / k}px ${(target.left - to.left) / k}px round ${Math.min(target.height / k / 2, 14)}px)`;
  if (fade) fade.effect.updateTiming({ duration: 340, delay: 40 });
  sheet.animate([{ clipPath: 'inset(0px 0px 0px 0px round 20px)', opacity: 1 }, { clipPath: inset, opacity: 0.2 }], { duration: 340, easing: 'cubic-bezier(0.5, 0, 0.2, 1)', fill: 'forwards' });
  after(350);
}

function fpDone(result, quick = false) {
  const root = FP.node;
  if (!root) return;
  const resolve = FP.resolve;
  const origin = FP.origin;
  const sheet = FP.ui.sheet;
  FP.node = null;
  FP.resolve = null;
  FP.seq += 1;
  FP.queue = [];
  if (FP.observer) FP.observer.disconnect();
  window.removeEventListener('keydown', fpKeys, true);
  document.documentElement.classList.remove('fp-open');
  root.inert = true;
  root.classList.add('leaving');
  const finish = () => root.remove();
  if (quick) finish();
  else fpShrink(root, sheet, origin, finish);
  if (origin && origin.el && origin.el.isConnected && result === null && origin.el.focus) origin.el.focus({ preventScroll: true });
  if (resolve) resolve(result);
}

async function fpStart(start) {
  const o = FP.opts;
  const token = FP.seq;
  let info = { places: [], drives: [], recent: [] };
  try {
    info = await api('/api/browse_places');
  } catch (error) {
    info = { places: [], drives: [], recent: [] };
  }
  if (token !== FP.seq || !FP.node) return;
  FP.places = info;
  fpSide(info);
  const remembered = localStorage.getItem(`studio.pick.${o.purpose}`) || '';
  const prefer = { image: 'pictures', cover: 'pictures', data: 'documents', essay: 'documents', storage: 'documents', export: 'documents', think: 'downloads' }[o.purpose] || 'documents';
  const place = (info.places || []).find((item) => item.id === prefer) || (info.places || [])[0] || (info.drives || [])[0];
  const first = start || remembered || (place && place.path) || '';
  if (!(await fpGo(first, 0, true)) && place && !fpSame(first, place.path)) await fpGo(place.path, 0, true);
}

function fpPlaceButton(item, iconName) {
  const button = h('button', { type: 'button', class: 'fp-place', 'data-path': item.path, title: item.path, html: `<span class="fp-place-icon">${fpIcon(iconName, 17)}</span><span class="fp-place-name"></span>` });
  button.querySelector('.fp-place-name').textContent = item.name;
  button.addEventListener('click', () => fpGo(item.path));
  return button;
}

function fpSide(info) {
  const ui = FP.ui;
  const icons = { desktop: 'desktop', documents: 'documents', downloads: 'downloads', pictures: 'pictures', cloud: 'cloud', essays: 'essays' };
  ui.places.replaceChildren(...(info.places || []).map((item) => fpPlaceButton(item, icons[item.icon] || 'folder')), h('span', { class: 'fp-place-glow', 'aria-hidden': 'true' }));
  ui.drives.replaceChildren(...(info.drives || []).map((item) => fpPlaceButton(item, item.icon === 'usb' ? 'usb' : 'drive')));
  fpRecent(info.recent || []);
}

function fpRecent(recent) {
  const ui = FP.ui;
  const files = recent.filter((item) => !item.dir && (FP.opts.mode !== 'open' || !FP.opts.accept || FP.opts.accept.has(item.ext || fpExt(item.name)))).slice(0, 6);
  const head = ui.side.querySelector('.fp-recent-head');
  head.hidden = !files.length || FP.opts.mode === 'folder';
  ui.recent.replaceChildren(
    ...(FP.opts.mode === 'folder' ? [] : files).map((item) => {
      const thumb = h('span', { class: 'fp-recent-thumb', html: fpIcon(item.kind === 'image' ? 'pictures' : item.kind === 'data' ? 'table' : 'file', 15) });
      const button = h('button', { type: 'button', class: 'fp-place fp-recent', title: item.path }, thumb, h('span', { class: 'fp-place-name', text: item.name }));
      if (item.kind === 'image') {
        fpThumb(item, 96).then((made) => {
          if (!made || made.type !== 'img') return;
          const img = h('img', { src: made.url, alt: '', draggable: 'false' });
          img.addEventListener('load', () => img.classList.add('in'));
          thumb.replaceChildren(img);
        });
      }
      button.addEventListener('click', () => fpReveal(item));
      button.addEventListener('dblclick', () => fpFinish([item]));
      return button;
    }),
  );
}

async function fpReveal(item) {
  const folder = fpParentOf(item.path);
  if (!fpSame(folder, FP.here)) await fpGo(folder);
  const index = FP.shown.findIndex((entry) => fpSame(entry.path, item.path));
  if (index >= 0) fpFocus(index, { select: true, scroll: true });
}

function fpSidePaint() {
  const ui = FP.ui;
  let best = null;
  ui.side.querySelectorAll('.fp-place:not(.fp-recent)').forEach((button) => {
    button.classList.remove('on');
    if (fpInside(FP.here, button.dataset.path) && (!best || button.dataset.path.length > best.dataset.path.length)) best = button;
  });
  const glow = ui.places.querySelector('.fp-place-glow');
  if (best) best.classList.add('on');
  if (glow) {
    const inside = best && best.parentNode === ui.places;
    glow.classList.toggle('shown', Boolean(inside));
    if (inside) {
      glow.style.transform = `translateY(${best.offsetTop}px)`;
      glow.style.height = `${best.offsetHeight}px`;
    }
  }
}

async function fpGo(path, direction = null, quiet = false) {
  if (!path) return false;
  const token = ++FP.seq;
  let answer;
  try {
    answer = await api('/api/browse', { path });
  } catch (error) {
    answer = { error: 'Could not open that folder' };
  }
  if (token !== FP.seq || !FP.node) return false;
  if (answer.error) {
    if (!quiet) toast(answer.error, true);
    return false;
  }
  const previous = FP.here;
  const dir = direction !== null ? direction : !previous ? 0 : fpInside(answer.path, previous) && !fpSame(answer.path, previous) ? 1 : fpInside(previous, answer.path) ? -1 : 0;
  if (previous && !fpSame(previous, answer.path) && direction === null) {
    FP.back.push(previous);
    FP.ahead = [];
  }
  const from = previous && fpInside(previous, answer.path) && !fpSame(previous, answer.path) ? previous : '';
  FP.here = answer.path;
  FP.listing = answer;
  FP.items = answer.items || [];
  FP.picked = new Set();
  FP.term = '';
  FP.ui.search.value = '';
  FP.confirm = false;
  localStorage.setItem(`studio.pick.${FP.opts.purpose}`, answer.path);
  fpCrumbs(answer);
  fpSidePaint();
  fpSlide(dir);
  const back = from ? FP.shown.findIndex((item) => fpSame(item.path, from)) : -1;
  fpFocus(back >= 0 ? back : fpFirst(), { scroll: true, select: back >= 0 || FP.opts.mode !== 'folder', instant: true });
  if (back >= 0) FP.picked = new Set();
  fpPaintNav();
  return true;
}

function fpHistory(step) {
  const from = step < 0 ? FP.back : FP.ahead;
  const to = step < 0 ? FP.ahead : FP.back;
  if (!from.length) return;
  const path = from.pop();
  to.push(FP.here);
  fpGo(path, fpInside(path, FP.here) ? 1 : -1);
}

function fpUp() {
  if (FP.listing && FP.listing.parent) fpGo(FP.listing.parent);
}

function fpPaintNav() {
  const ui = FP.ui;
  ui.backBtn.disabled = !FP.back.length;
  ui.aheadBtn.disabled = !FP.ahead.length;
  ui.upBtn.disabled = !(FP.listing && FP.listing.parent);
}

function fpCrumbs(answer) {
  const ui = FP.ui;
  const crumbs = answer.crumbs || [];
  const make = (crumb, last) => {
    const button = h('button', { type: 'button', class: `fp-crumb${last ? ' here' : ''}`, title: crumb.path });
    button.textContent = crumb.name;
    button.addEventListener('click', () => !last && fpGo(crumb.path));
    return button;
  };
  const parts = [];
  const shown = crumbs.length > 5 ? [crumbs[0], null, ...crumbs.slice(-3)] : crumbs;
  shown.forEach((crumb, index) => {
    if (index) parts.push(h('span', { class: 'fp-crumb-sep', html: icon('chevron', 13) }));
    if (crumb) parts.push(make(crumb, index === shown.length - 1));
    else {
      const hidden = crumbs.slice(1, -3);
      const more = h('button', { type: 'button', class: 'fp-crumb fp-crumb-more', title: hidden.map((item) => item.name).join(' / '), text: '…' });
      more.addEventListener('click', () => showMenu(more, hidden.map((item) => ({ value: item.path, label: item.name.replace(/</g, '&lt;') })), null, (value) => fpGo(value)));
      parts.push(more);
    }
  });
  ui.crumbs.replaceChildren(...parts);
  ui.crumbs.scrollLeft = ui.crumbs.scrollWidth;
}

function fpSlide(direction) {
  const ui = FP.ui;
  const oldGrid = ui.grid;
  const fresh = h('div', { class: `fp-grid ${FP.view}`, role: 'listbox', 'aria-label': 'Files', 'aria-multiselectable': FP.opts.multiple ? 'true' : 'false', tabindex: '0' });
  const hadFocus = oldGrid.contains(document.activeElement);
  ui.grid = fresh;
  fpApply(false);
  const hadCards = oldGrid.children.length > 1;
  const settleFocus = () => hadFocus && fresh.focus({ preventScroll: true });
  if (!hadCards || fpCalm() || !fresh.animate) {
    oldGrid.remove();
    ui.pane.prepend(fresh);
    ui.pane.scrollTop = 0;
    settleFocus();
    if (hadCards || fpCalm()) fresh.animate && fresh.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'ease-out' });
    return;
  }
  const height = ui.pane.clientHeight;
  const top = ui.pane.scrollTop;
  const ghost = oldGrid;
  ghost.classList.add('fp-ghost');
  ghost.style.top = `${-top}px`;
  ghost.style.minHeight = `${height}px`;
  ghost.removeAttribute('role');
  ui.stage.append(ghost);
  ui.pane.prepend(fresh);
  ui.pane.scrollTop = 0;
  settleFocus();
  const shift = direction === 0 ? 0 : 56 * direction;
  const ease = 'cubic-bezier(0.22, 1, 0.36, 1)';
  ghost.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: direction === 0 ? 'scale(0.985)' : `translateX(${-shift}px)` }], { duration: 220, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' }).finished.then(() => ghost.remove(), () => ghost.remove());
  fresh.animate([{ opacity: 0, transform: direction === 0 ? 'scale(1.015)' : `translateX(${shift}px)` }, { opacity: 1, transform: 'none' }], { duration: 380, delay: 60, easing: ease, fill: 'backwards' });
}

function fpView(value) {
  if (FP.view === value) return;
  FP.view = value;
  localStorage.setItem('studio.pick.view', value);
  const ui = FP.ui;
  const cards = FP.cards.filter((card) => card.isConnected);
  const before = new Map(cards.map((card) => [card, card.getBoundingClientRect()]));
  ui.grid.classList.toggle('grid', value === 'grid');
  ui.grid.classList.toggle('list', value === 'list');
  fpGlow(true);
  if (fpCalm()) return;
  cards.forEach((card) => {
    const was = before.get(card);
    const now = card.getBoundingClientRect();
    if (!was || !now.width || now.top > ui.pane.getBoundingClientRect().bottom + 200) return;
    card.animate([{ transform: `translate(${was.left - now.left}px, ${was.top - now.top}px)`, opacity: 0.6 }, { transform: 'none', opacity: 1 }], { duration: 360, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
  });
}

function fpApply(flip) {
  const ui = FP.ui;
  const focused = FP.shown[FP.focus];
  const before = flip && !fpCalm() ? new Map(FP.cards.filter((card) => card.isConnected && !card.hidden).map((card) => [card.dataset.path, card.getBoundingClientRect()])) : null;
  const list = fpSorted(FP.items).filter((item) => !FP.term || item.name.toLowerCase().includes(FP.term));
  FP.shown = list;
  const known = new Map(FP.cards.map((card) => [card.dataset.path, card]));
  const cards = list.map((item, index) => {
    const old = known.get(item.path);
    const card = old && old.parentNode === ui.grid ? old : fpCard(item);
    card.dataset.i = String(index);
    card.id = `fp-card-${index}`;
    const dim = !item.dir && !fpUsable(item);
    card.classList.toggle('dim', dim);
    card.setAttribute('aria-disabled', dim ? 'true' : 'false');
    return card;
  });
  ui.grid.replaceChildren(...cards, ui.glow);
  FP.cards = cards;
  if (FP.observer) FP.observer.disconnect();
  FP.observer = new IntersectionObserver((entries) => entries.forEach((entry) => entry.isIntersecting && fpLoad(entry.target)), { root: ui.pane, rootMargin: '240px 0px' });
  cards.forEach((card) => !card.dataset.loaded && FP.observer.observe(card));
  const index = focused ? list.indexOf(focused) : -1;
  FP.focus = index >= 0 && fpReachable(list[index]) ? index : fpFirst(list);
  FP.picked = new Set([...FP.picked].filter((item) => list.includes(item)));
  fpPaintPicked();
  fpGlow(true);
  fpEmpty();
  fpStatus();
  fpPreview();
  if (before) {
    cards.forEach((card) => {
      const was = before.get(card.dataset.path);
      if (!was) {
        card.animate([{ opacity: 0, transform: 'scale(0.94)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
        return;
      }
      const now = card.getBoundingClientRect();
      if (Math.abs(was.left - now.left) < 1 && Math.abs(was.top - now.top) < 1) return;
      card.animate([{ transform: `translate(${was.left - now.left}px, ${was.top - now.top}px)` }, { transform: 'none' }], { duration: 340, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
    });
  }
}

function fpEmpty() {
  const ui = FP.ui;
  const none = !FP.shown.length;
  ui.empty.hidden = !none;
  if (!none) return;
  ui.empty.innerHTML = `<span class="fp-empty-art">${FP_FOLDER}</span><span class="fp-empty-text"></span>`;
  ui.empty.querySelector('.fp-empty-text').textContent = FP.term && FP.items.length ? 'No matches' : 'This folder is empty';
}

function fpStatus() {
  const ui = FP.ui;
  const files = FP.shown.filter((item) => !item.dir).length;
  const folders = FP.shown.length - files;
  const picked = FP.picked.size;
  const parts = [];
  if (FP.opts.multiple && picked > 1) parts.push(`${picked} selected`);
  else {
    if (folders) parts.push(`${folders} ${folders === 1 ? 'folder' : 'folders'}`);
    if (files) parts.push(`${files} ${files === 1 ? 'file' : 'files'}`);
  }
  ui.count.textContent = parts.join(' · ');
}

function fpCard(item) {
  const thumb = h('div', { class: `fp-thumb${item.dir ? ' folder' : ' loading'}`, 'data-kind': item.dir ? 'folder' : item.kind || 'file' });
  if (item.dir) thumb.innerHTML = FP_FOLDER;
  else thumb.append(fpGlyph(item));
  const name = h('div', { class: 'fp-name', title: item.name });
  name.textContent = item.name;
  const meta = h('div', { class: 'fp-meta' });
  meta.textContent = item.dir ? fpDate(item.modified) : item.w ? `${item.w} × ${item.h}` : fpSize(item.size);
  const kind = h('div', { class: 'fp-kind', text: fpKindLabel(item) });
  const when = h('div', { class: 'fp-when', text: fpDate(item.modified) });
  const card = h('div', { class: `fp-card${item.dir ? ' is-dir' : ''}`, role: 'option', tabindex: '-1', 'data-path': item.path, 'aria-selected': 'false' }, thumb, h('div', { class: 'fp-text' }, name, meta), kind, when);
  if (item.cloud) card.classList.add('cloud');
  card.item = item;
  card.addEventListener('mousedown', (event) => {
    if (event.button !== 0) return;
    event.preventDefault();
    const index = Number(card.dataset.i);
    FP.ui.grid.focus({ preventScroll: true });
    if (!fpReachable(item)) {
      fpRefuse(card);
      return;
    }
    if (FP.opts.multiple && (event.ctrlKey || event.metaKey)) fpToggle(index);
    else if (FP.opts.multiple && event.shiftKey && FP.anchor >= 0) fpRange(index);
    else fpFocus(index, { select: true });
    FP.ui.grid.focus({ preventScroll: true });
  });
  card.addEventListener('dblclick', () => fpReachable(item) && fpOpenItem(item));
  if (item.dir) {
    card.addEventListener('dragover', (event) => event.preventDefault());
  }
  return card;
}

function fpRefuse(card) {
  if (fpCalm() || !card.animate) return;
  card.animate([{ transform: 'none' }, { transform: 'scale(0.97)' }, { transform: 'none' }], { duration: 240, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
}

function fpGlyph(item) {
  const ext = (item.ext || fpExt(item.name)).slice(0, 5);
  const name = item.kind === 'image' ? 'pictures' : item.kind === 'data' ? 'table' : item.kind === 'essay' ? 'essays' : item.cloud ? 'cloud' : 'file';
  return h('div', { class: 'fp-glyph', html: `${fpIcon(name, 26)}<span class="fp-ext">${ext.replace(/</g, '')}</span>` });
}

function fpThumb(item, box) {
  const key = `${item.path}|${item.modified}|${item.size}|${box}`;
  if (FP.thumbs.has(key)) return FP.thumbs.get(key);
  const made = (async () => {
    if (item.cloud || item.dir || !['image', 'pdf', 'data', 'essay', 'doc'].includes(item.kind)) return null;
    const reply = await fetch(`/api/thumb_file?path=${encodeURIComponent(item.path)}&box=${box}`);
    if (!reply.ok || reply.status === 204) return null;
    const type = reply.headers.get('Content-Type') || '';
    if (type.startsWith('image/')) return { type: 'img', url: URL.createObjectURL(await reply.blob()), paper: item.kind !== 'image' };
    const data = await reply.json();
    if (data.table) return { type: 'table', data };
    if (data.page) return { type: 'page', data: data.page };
    return null;
  })().catch(() => null);
  FP.thumbs.set(key, made);
  return made;
}

function fpLoad(card) {
  if (card.dataset.loaded) return;
  card.dataset.loaded = '1';
  if (FP.observer) FP.observer.unobserve(card);
  const item = card.item;
  const thumb = card.querySelector('.fp-thumb');
  if (item.dir) return;
  FP.queue.push({ card, item, thumb, token: FP.seq });
  fpPump();
}

function fpPump() {
  while (FP.running < 4 && FP.queue.length) {
    const job = FP.queue.shift();
    if (!job.card.isConnected) continue;
    FP.running += 1;
    fpThumb(job.item, 320)
      .then((made) => fpPaint(job.thumb, made, false))
      .finally(() => {
        FP.running -= 1;
        fpPump();
      });
  }
}

function fpPaint(holder, made, big) {
  if (!made) {
    holder.classList.remove('loading');
    holder.classList.add('plain');
    return;
  }
  let node;
  if (made.type === 'img') {
    node = h('img', { src: made.url, alt: '', draggable: 'false', class: made.paper ? 'fp-paper' : '' });
    node.addEventListener('load', () => {
      holder.classList.remove('loading');
      node.classList.add('in');
    });
    node.addEventListener('error', () => holder.classList.remove('loading'));
  } else if (made.type === 'table') node = fpTable(made.data, big ? 9 : 5, big ? 8 : 4);
  else node = fpPage(made.data, big);
  if (made.type !== 'img') {
    holder.classList.remove('loading');
    requestAnimationFrame(() => node.classList.add('in'));
  }
  holder.replaceChildren(node);
}

function fpTable(data, rows, cols) {
  const table = h('table', { class: 'fp-mini' });
  (data.table || []).slice(0, rows).forEach((row, r) => {
    const tr = h('tr', {});
    row.slice(0, cols).forEach((cell) => tr.append(h(r ? 'td' : 'th', { text: cell })));
    table.append(tr);
  });
  return h('div', { class: 'fp-tablewrap' }, table);
}

function fpPage(data, big) {
  const page = h('div', { class: 'fp-page' });
  if (data.title) page.append(h('div', { class: 'fp-page-title', text: data.title }));
  (data.lines || []).slice(0, big ? 14 : 7).forEach((line) => page.append(h('div', { class: 'fp-page-line', text: line })));
  return page;
}

function fpFocus(index, { select = false, scroll = true, instant = false } = {}) {
  FP.focus = index;
  if (select) {
    FP.picked = new Set(index >= 0 && FP.shown[index] && fpUsable(FP.shown[index]) ? [FP.shown[index]] : []);
    FP.anchor = index;
    FP.confirm = false;
  }
  fpPaintPicked();
  fpGlow(instant);
  const card = FP.cards[index];
  if (scroll && card) card.scrollIntoView({ block: 'nearest' });
  if (card) FP.ui.grid.setAttribute('aria-activedescendant', card.id);
  else FP.ui.grid.removeAttribute('aria-activedescendant');
  fpPreview();
  fpStatus();
  if (FP.opts.mode === 'save' && FP.shown[index] && !FP.shown[index].dir && select) {
    FP.ui.name.value = FP.shown[index].name;
  }
  fpPaintGo();
}

function fpToggle(index) {
  const item = FP.shown[index];
  if (!item || !fpUsable(item)) {
    fpFocus(index);
    return;
  }
  if (FP.picked.has(item)) FP.picked.delete(item);
  else FP.picked.add(item);
  FP.anchor = index;
  fpFocus(index);
}

function fpRange(index) {
  const [a, b] = [Math.min(FP.anchor, index), Math.max(FP.anchor, index)];
  FP.picked = new Set(FP.shown.slice(a, b + 1).filter(fpUsable));
  fpFocus(index);
}

function fpPaintPicked() {
  FP.cards.forEach((card, index) => {
    const on = FP.picked.has(card.item);
    card.classList.toggle('on', on);
    card.classList.toggle('focus', index === FP.focus);
    card.setAttribute('aria-selected', on || index === FP.focus ? 'true' : 'false');
  });
}

function fpGlow(instant) {
  const ui = FP.ui;
  const card = FP.cards[FP.focus];
  const glow = ui.glow;
  if (!card || !card.isConnected) {
    glow.classList.remove('shown');
    return;
  }
  if (instant || !glow.classList.contains('shown')) glow.classList.add('jump');
  glow.style.transform = `translate(${card.offsetLeft}px, ${card.offsetTop}px)`;
  glow.style.width = `${card.offsetWidth}px`;
  glow.style.height = `${card.offsetHeight}px`;
  glow.classList.toggle('picked', FP.picked.has(card.item));
  glow.classList.add('shown');
  if (glow.classList.contains('jump')) {
    void glow.offsetWidth;
    glow.classList.remove('jump');
  }
}

let fpPreviewTimer = 0;

function fpPreview() {
  clearTimeout(fpPreviewTimer);
  fpPreviewTimer = setTimeout(fpPreviewNow, 50);
}

function fpPreviewNow() {
  if (!FP.node) return;
  const ui = FP.ui;
  const item = FP.shown[FP.focus];
  const key = item ? item.path : FP.here;
  const sign = `${key}|${FP.shown.length}`;
  if (ui.preview.dataset.path === sign) return;
  ui.preview.dataset.path = sign;
  const big = h('div', { class: 'fp-big-in' });
  const meta = [];
  if (!item) {
    big.innerHTML = FP_FOLDER;
    big.classList.add('folder');
    ui.pname.textContent = FP.listing ? FP.listing.name : '';
    const folders = FP.shown.filter((entry) => entry.dir).length;
    const files = FP.shown.length - folders;
    meta.push(`${folders} ${folders === 1 ? 'folder' : 'folders'}`, `${files} ${files === 1 ? 'file' : 'files'}`);
  } else if (item.dir) {
    big.innerHTML = FP_FOLDER;
    big.classList.add('folder');
    ui.pname.textContent = item.name;
    meta.push('Folder', fpDate(item.modified));
  } else {
    ui.pname.textContent = item.name;
    big.classList.add('loading');
    big.append(fpGlyph(item));
    const token = sign;
    fpThumb(item, 900).then((made) => {
      if (ui.preview.dataset.path !== token) return;
      fpPaint(big, made, true);
    });
    meta.push(fpKindLabel(item), item.w ? `${item.w} × ${item.h}` : '', fpSize(item.size), fpDate(item.modified));
  }
  ui.pmeta.replaceChildren(...meta.filter(Boolean).map((text) => h('span', { text })));
  const old = ui.big.firstChild;
  ui.big.append(big);
  if (old) {
    old.classList.add('out');
    if (fpCalm() || !old.animate) old.remove();
    else old.animate([{ opacity: 1 }, { opacity: 0, transform: 'scale(0.98)' }], { duration: 160, easing: 'ease-in', fill: 'forwards' }).finished.then(() => old.remove(), () => old.remove());
  }
  if (!fpCalm() && big.animate) big.animate([{ opacity: 0, transform: 'scale(1.02)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
}

function fpChosen() {
  const picked = FP.shown.filter((item) => FP.picked.has(item));
  if (picked.length) return picked;
  const item = FP.shown[FP.focus];
  return item && fpUsable(item) ? [item] : [];
}

function fpPaintGo() {
  const ui = FP.ui;
  if (!ui.go) return;
  const o = FP.opts;
  if (o.mode === 'folder') {
    ui.go.disabled = !FP.here;
    ui.go.textContent = o.verb;
    return;
  }
  if (o.mode === 'save') {
    const name = ui.name.value.trim();
    ui.go.disabled = !name || !FP.here;
    ui.go.textContent = FP.confirm ? 'Replace' : o.verb;
    ui.go.classList.toggle('warn', FP.confirm);
    return;
  }
  const chosen = fpChosen();
  ui.go.disabled = !chosen.length;
  ui.go.textContent = chosen.length > 1 ? `${o.verb} ${chosen.length}` : o.verb;
}

function fpOpenItem(item) {
  if (!item) return;
  if (item.dir) {
    fpGo(item.path);
    return;
  }
  if (FP.opts.mode === 'save') {
    FP.ui.name.value = item.name;
    fpChoose();
    return;
  }
  if (fpUsable(item)) fpFinish(FP.opts.multiple && FP.picked.size > 1 && FP.picked.has(item) ? fpChosen() : [item]);
}

function fpChoose() {
  const o = FP.opts;
  if (o.mode === 'folder') {
    if (FP.here) fpFinish([{ path: FP.here, name: FP.listing ? FP.listing.name : FP.here, dir: true }]);
    return;
  }
  if (o.mode === 'save') {
    let name = FP.ui.name.value.trim().replace(/[\\/:*?"<>|]+/g, '');
    if (!name || !FP.here) return;
    if (o.ext && fpExt(name) !== o.ext.toLowerCase()) name = `${name}.${o.ext}`;
    const exists = FP.items.some((item) => !item.dir && item.name.toLowerCase() === name.toLowerCase());
    if (exists && !FP.confirm) {
      FP.confirm = true;
      fpPaintGo();
      if (!fpCalm() && FP.ui.go.animate) FP.ui.go.animate([{ transform: 'translateX(0)' }, { transform: 'translateX(-4px)' }, { transform: 'translateX(4px)' }, { transform: 'none' }], { duration: 260 });
      return;
    }
    fpFinish([{ path: fpJoin(FP.here, name), name }]);
    return;
  }
  const chosen = fpChosen();
  if (chosen.length) fpFinish(chosen);
  else {
    const item = FP.shown[FP.focus];
    if (item && item.dir) fpGo(item.path);
  }
}

async function fpFinish(entries) {
  const o = FP.opts;
  const paths = entries.filter((entry) => entry.path && o.mode !== 'save').map((entry) => entry.path);
  if (paths.length) api('/api/pick_recent', { paths }).catch(() => {});
  const resolve = FP.resolve;
  FP.resolve = null;
  fpDone(entries);
  if (!resolve) return;
  if (!o.bytes) {
    resolve(entries);
    return;
  }
  const files = (await Promise.all(entries.map(fpBytes))).filter(Boolean);
  resolve(files.length ? files : null);
}

async function fpBytes(entry) {
  if (entry.file) return entry.file;
  try {
    const reply = await fetch(`/api/file_bytes?path=${encodeURIComponent(entry.path)}`);
    if (!reply.ok || reply.status === 204) throw new Error('unreadable');
    const blob = await reply.blob();
    return new File([blob], entry.name, { type: FP_MIME[fpExt(entry.name)] || blob.type || '' });
  } catch (error) {
    toast(`Could not read ${entry.name}`, true);
    return null;
  }
}

function fpInput(accept, multiple) {
  return new Promise((resolve) => {
    const input = $('#file');
    input.value = '';
    input.accept = accept || '';
    input.multiple = Boolean(multiple);
    input.onchange = () => {
      const files = [...(input.files || [])];
      input.multiple = false;
      resolve(files);
    };
    input.oncancel = () => resolve([]);
    input.click();
  });
}

async function fpSystem() {
  const o = FP.opts;
  const native = typeof nativeApi === 'function' && nativeApi();
  let entries = [];
  if (o.mode === 'folder') {
    if (!native || !native.choose_folder) return;
    const folder = await native.choose_folder();
    if (folder) entries = [{ path: folder, name: folder.split(/[\\/]/).pop() || folder, dir: true }];
  } else if (o.mode === 'save') {
    if (!native || !native.choose_save) return;
    const target = await native.choose_save(FP.ui.name.value.trim() || o.name, FP.here || '', o.ext || 'pdf');
    if (target) entries = [{ path: target, name: target.split(/[\\/]/).pop() }];
  } else if (native && native.choose_open) {
    const patterns = o.accept ? [...o.accept].map((ext) => `.${ext}`).join(' ') : '';
    const paths = (await native.choose_open(patterns, o.multiple)) || [];
    entries = paths.map((path) => ({ path, name: path.split(/[\\/]/).pop() }));
  } else {
    const files = await fpInput(o.raw, o.multiple);
    entries = files.map((file) => ({ name: file.name, size: file.size, file }));
  }
  if (entries.length && FP.node) fpFinish(entries);
}

function fpDropZone(ui) {
  let depth = 0;
  const hasFiles = (event) => event.dataTransfer && [...(event.dataTransfer.types || [])].includes('Files');
  ui.root.addEventListener('dragenter', (event) => {
    if (!hasFiles(event) || FP.opts.mode !== 'open') return;
    event.preventDefault();
    depth += 1;
    ui.sheet.classList.add('dropping');
  });
  ui.root.addEventListener('dragover', (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    event.stopPropagation();
    if (event.dataTransfer) event.dataTransfer.dropEffect = FP.opts.mode === 'open' ? 'copy' : 'none';
  });
  ui.root.addEventListener('dragleave', () => {
    depth = Math.max(0, depth - 1);
    if (!depth) ui.sheet.classList.remove('dropping');
  });
  ui.root.addEventListener('drop', (event) => {
    if (!hasFiles(event)) return;
    event.preventDefault();
    event.stopPropagation();
    depth = 0;
    ui.sheet.classList.remove('dropping');
    if (FP.opts.mode !== 'open') return;
    let files = [...event.dataTransfer.files];
    if (FP.opts.accept && !FP.all) files = files.filter((file) => FP.opts.accept.has(fpExt(file.name)));
    if (!FP.opts.multiple) files = files.slice(0, 1);
    if (!files.length) {
      toast('That kind of file does not fit here', true);
      return;
    }
    fpFinish(files.map((file) => ({ name: file.name, size: file.size, file })));
  });
}

function fpColumns() {
  const cards = FP.cards.filter((card) => card.isConnected);
  if (FP.view === 'list' || cards.length < 2) return 1;
  const top = cards[0].offsetTop;
  const count = cards.findIndex((card) => card.offsetTop !== top);
  return count < 0 ? cards.length : count;
}

function fpTrap(event) {
  const items = [...FP.ui.sheet.querySelectorAll('button, input, [tabindex="0"], .fp-grid')].filter((el) => !el.disabled && !el.hidden && el.getClientRects().length && !el.closest('[hidden]'));
  if (!items.length) return;
  const index = items.indexOf(document.activeElement);
  const next = items[(index + (event.shiftKey ? -1 : 1) + items.length) % items.length];
  event.preventDefault();
  next.focus({ preventScroll: true });
}

function fpKeys(event) {
  if (!FP.node) return;
  if (typeof openMenu !== 'undefined' && openMenu) return;
  event.stopPropagation();
  const ui = FP.ui;
  const target = event.target;
  const typing = target && target.matches && target.matches('input, textarea');
  const key = event.key;
  if (!FP.node.contains(target) && key !== 'Escape') ui.grid.focus({ preventScroll: true });
  if (key === 'Escape') {
    event.preventDefault();
    if (typing && target === ui.search && ui.search.value) {
      ui.search.value = '';
      FP.term = '';
      fpApply(true);
      ui.grid.focus({ preventScroll: true });
      return;
    }
    fpDone(null);
    return;
  }
  if (key === 'Tab') {
    fpTrap(event);
    return;
  }
  if ((event.ctrlKey || event.metaKey) && key.toLowerCase() === 'f') {
    event.preventDefault();
    ui.search.focus();
    ui.search.select();
    return;
  }
  if (event.altKey && (key === 'ArrowLeft' || key === 'ArrowRight' || key === 'ArrowUp')) {
    event.preventDefault();
    if (key === 'ArrowUp') fpUp();
    else fpHistory(key === 'ArrowLeft' ? -1 : 1);
    return;
  }
  if (typing) {
    if (target === ui.search && (key === 'ArrowDown' || key === 'Enter')) {
      event.preventDefault();
      ui.grid.focus({ preventScroll: true });
      if (key === 'Enter' && FP.shown.length) fpFocus(Math.max(0, FP.focus), { select: true });
    }
    return;
  }
  if (target && target.classList && target.classList.contains('fp-place') && (key === 'ArrowDown' || key === 'ArrowUp')) {
    event.preventDefault();
    const places = [...ui.side.querySelectorAll('.fp-place')];
    const next = places[places.indexOf(target) + (key === 'ArrowDown' ? 1 : -1)];
    if (next) next.focus();
    return;
  }
  if (target !== ui.grid && !(target && target.closest && target.closest('.fp-grid'))) {
    return;
  }
  const count = FP.shown.length;
  const cols = fpColumns();
  const moves = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -cols, ArrowDown: cols };
  if (key in moves || key === 'Home' || key === 'End' || key === 'PageUp' || key === 'PageDown') {
    event.preventDefault();
    if (!count) return;
    const page = Math.max(1, Math.floor(ui.pane.clientHeight / ((FP.cards[0] && FP.cards[0].offsetHeight) || 60))) * cols;
    const from = FP.focus < 0 ? (key === 'ArrowLeft' || key === 'ArrowUp' ? count : -1) : FP.focus;
    let next = key === 'Home' ? 0 : key === 'End' ? count - 1 : key === 'PageUp' ? from - page : key === 'PageDown' ? from + page : from + moves[key];
    if (FP.view === 'list' && (key === 'ArrowLeft' || key === 'ArrowRight')) {
      if (key === 'ArrowLeft') fpUp();
      else if (FP.shown[FP.focus] && FP.shown[FP.focus].dir) fpGo(FP.shown[FP.focus].path);
      return;
    }
    next = Math.max(0, Math.min(count - 1, next));
    const step = next >= FP.focus ? 1 : -1;
    let probe = next;
    while (probe >= 0 && probe < count && !fpReachable(FP.shown[probe])) probe += step;
    if (probe < 0 || probe >= count) {
      probe = next;
      while (probe >= 0 && probe < count && !fpReachable(FP.shown[probe])) probe -= step;
    }
    if (probe < 0 || probe >= count) return;
    next = probe;
    if (FP.opts.multiple && event.shiftKey) {
      if (FP.anchor < 0) FP.anchor = Math.max(0, FP.focus);
      const [a, b] = [Math.min(FP.anchor, next), Math.max(FP.anchor, next)];
      FP.picked = new Set(FP.shown.slice(a, b + 1).filter(fpUsable));
      fpFocus(next);
    } else if (FP.opts.multiple && (event.ctrlKey || event.metaKey)) fpFocus(next);
    else fpFocus(next, { select: true });
    return;
  }
  if (key === 'Enter') {
    event.preventDefault();
    const item = FP.shown[FP.focus];
    if (event.ctrlKey || event.metaKey || !item) fpChoose();
    else fpOpenItem(item);
    return;
  }
  if (key === 'Backspace') {
    event.preventDefault();
    fpUp();
    return;
  }
  if (key === ' ') {
    event.preventDefault();
    if (FP.opts.multiple) fpToggle(FP.focus);
    else fpFocus(FP.focus, { select: true });
    return;
  }
  if ((event.ctrlKey || event.metaKey) && key.toLowerCase() === 'a' && FP.opts.multiple) {
    event.preventDefault();
    FP.picked = new Set(FP.shown.filter(fpUsable));
    fpFocus(FP.focus);
    return;
  }
  if (key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
    const now = performance.now();
    FP.typed = now - FP.typedAt < 700 ? FP.typed + key.toLowerCase() : key.toLowerCase();
    FP.typedAt = now;
    const start = FP.typed.length > 1 ? Math.max(0, FP.focus) : FP.focus + 1;
    const order = [...FP.shown.slice(start), ...FP.shown.slice(0, start)];
    const hit = order.find((item) => fpReachable(item) && item.name.toLowerCase().startsWith(FP.typed));
    if (hit) fpFocus(FP.shown.indexOf(hit), { select: true });
  }
}

window.addEventListener('resize', () => FP.node && fpGlow(true));
