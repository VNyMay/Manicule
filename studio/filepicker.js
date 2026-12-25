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
  rev: localStorage.getItem('studio.pick.rev') === '1',
  filter: 'any',
  all: false,
  term: '',
  back: [],
  ahead: [],
  places: null,
  thumbs: new Map(),
  thumbCap: 360,
  held: new Map(),
  queue: [],
  running: 0,
  observer: null,
  seq: 0,
  typed: '',
  typedAt: 0,
  last: null,
  confirm: false,
  loading: 0,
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

const FP_NEW_FOLDER = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 7.5a2 2 0 0 1 2-2h3.6a2 2 0 0 1 1.5.7l1.2 1.3h6.7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/><path d="M12 11v5.5M9.25 13.75h5.5"/></svg>';

const FP_SIDECARS = ['.board.json', '.record.jsonl', '.evidence', '.linked'];

const FP_ICONS = {
  desktop: '<rect x="2.5" y="3.5" width="19" height="13" rx="2.2"/><path d="M8 20.5h8M12 16.5v4"/>',
  documents: '<path d="M14.5 2.5H6.5a2 2 0 0 0-2 2v15a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V7.5z"/><path d="M14 2.5v4a1.5 1.5 0 0 0 1.5 1.5h4"/><path d="M8.5 12.5h7M8.5 16.5h5"/>',
  downloads: '<path d="M12 3.5v11"/><path d="m7.5 10 4.5 4.5 4.5-4.5"/><path d="M4 15.5v3a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-3"/>',
  cloud: '<path d="M17.5 19H8.5a6 6 0 1 1 5.7-7.9h1.3a4 4 0 0 1 2 7.9z"/>',
  drive: '<path d="M21.5 12.5h-19"/><path d="M5.6 5.6 2.5 12.5v5a2 2 0 0 0 2 2h15a2 2 0 0 0 2-2v-5l-3.1-6.9A2 2 0 0 0 16.6 4.5H7.4a2 2 0 0 0-1.8 1.1z"/><path d="M6.5 16h.01M10 16h.01"/>',
  usb: '<rect x="7" y="9.5" width="10" height="12" rx="2"/><path d="M9 9.5v-6h6v6M10.5 6h.01M13.5 6h.01"/>',
  network: '<rect x="3" y="3.5" width="18" height="7" rx="1.8"/><rect x="3" y="13.5" width="18" height="7" rx="1.8"/><path d="M7 7h.01M7 17h.01"/>',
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

function fpOwnFiles(items) {
  const names = new Set(items.map((item) => item.name.toLowerCase()));
  return (item) => {
    const lower = item.name.toLowerCase();
    return FP_SIDECARS.some((ending) => lower.endsWith(ending) && names.has(`${lower.slice(0, -ending.length)}.txt`));
  };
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
  if (FP.opts.mode === 'save') return list.findIndex((item) => item.dir);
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
  if (typeof homeWhenCap === 'function') return homeWhenCap(seconds);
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

function fpNameOf(path) {
  return String(path).split(/[\\/]/).pop();
}

function fpParentOf(path) {
  const parts = String(path).split(/[\\/]/);
  parts.pop();
  const parent = parts.join(fpSep(path));
  return /^[a-z]:$/i.test(parent) ? `${parent}\\` : parent;
}

function fpKey(path) {
  const text = String(path || '').replace(/[\\/]+$/, '');
  return KEYS_APPLE || /^(?:[a-z]:|\\)/i.test(text) ? text.toLowerCase() : text;
}

function fpSame(a, b) {
  return fpKey(a) === fpKey(b);
}

function fpInside(child, parent) {
  const c = fpKey(child);
  const p = fpKey(parent);
  return c === p || c.startsWith(`${p}\\`) || c.startsWith(`${p}/`);
}

function fpSorted(items) {
  const by = {
    name: (a, b) => a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }),
    modified: (a, b) => (b.modified || 0) - (a.modified || 0),
    size: (a, b) => (b.size || 0) - (a.size || 0),
    kind: (a, b) => fpKindLabel(a).localeCompare(fpKindLabel(b)) || a.name.localeCompare(b.name, undefined, { numeric: true }),
  }[FP.sort];
  const turn = FP.rev ? -1 : 1;
  return [...items].sort((a, b) => (a.dir === b.dir ? turn * (by(a, b) || a.name.localeCompare(b.name)) : a.dir ? -1 : 1));
}

function fpSortControl(state, key, apply) {
  const control = dropdown({
    choices: [
      { value: 'name', label: 'Name' },
      { value: 'modified', label: 'Date' },
      { value: 'size', label: 'Size' },
      { value: 'kind', label: 'Type' },
    ],
    value: state.sort,
    className: 'fp-sort',
    onPick: (value) => fpSortBy(state, key, apply, value, false),
  });
  control.title = 'Sort by';
  return control;
}

function fpFilterControl(options, value, onPick) {
  const choices = options.map((option) => ({ value: option.value, label: option.value === 'any' && options.length > 1 ? 'All types' : option.label }));
  const wrap = h('div', { class: 'fp-filter-wrap' });
  let quiet = false;
  const makeDrop = (current) => {
    const drop = dropdown({
      choices,
      value: current,
      className: 'fp-sort fp-filter-drop',
      onPick: (picked) => {
        const index = options.findIndex((option) => option.value === picked);
        const button = wrap.seg.querySelectorAll('button')[index];
        quiet = true;
        if (button) button.click();
        quiet = false;
      },
    });
    drop.title = 'Type';
    return drop;
  };
  wrap.seg = segmented(options, value, (picked) => {
    if (!quiet) {
      const fresh = makeDrop(picked);
      wrap.drop.replaceWith(fresh);
      wrap.drop = fresh;
    }
    onPick(picked);
  });
  wrap.seg.classList.add('fp-filter');
  wrap.drop = makeDrop(value);
  wrap.append(wrap.seg, wrap.drop);
  const fit = () => {
    const tools = wrap.parentNode;
    if (!wrap.isConnected || !tools) return;
    const over = () => wrap.seg.scrollWidth > wrap.seg.clientWidth + 1;
    const crowded = () => {
      const boxes = [...tools.children].map((el) => el.getBoundingClientRect()).filter((box) => box.width && box.height);
      return tools.scrollWidth > tools.clientWidth + 1 || boxes.some((a) => boxes.some((b) => a.top >= b.bottom - 0.5));
    };
    const held = wrap.classList.contains('tight');
    wrap.classList.remove('tight');
    tools.classList.remove('fp-hush');
    if (!over()) return;
    tools.classList.add('fp-hush');
    if (!over()) return;
    tools.classList.remove('fp-hush');
    wrap.classList.toggle('held', held);
    wrap.classList.add('tight');
    if (crowded()) tools.classList.add('fp-hush');
  };
  wrap.fit = fit;
  if (typeof ResizeObserver !== 'function') return wrap;
  requestAnimationFrame(() => {
    const tools = wrap.parentNode;
    if (!tools) return;
    const watch = new ResizeObserver(fit);
    [tools.parentNode || tools, ...tools.children].forEach((el) => el !== wrap && !el.classList.contains('fp-status') && watch.observe(el));
  });
  return wrap;
}

function fpSortBy(state, key, apply, value, flip = true) {
  state.rev = flip && state.sort === value ? !state.rev : false;
  state.sort = value;
  localStorage.setItem(`studio.${key}.sort`, value);
  localStorage.setItem(`studio.${key}.rev`, state.rev ? '1' : '');
  const fresh = fpSortControl(state, key, apply);
  state.ui.sort.replaceWith(fresh);
  state.ui.sort = fresh;
  fpWiden(state);
  apply();
}

function fpHead(state, key, apply) {
  const head = h('div', { class: 'fp-head' });
  [['name', 'Name'], ['size', 'Size'], ['kind', 'Type'], ['modified', 'Modified']].forEach(([value, label]) => {
    const button = h('button', { type: 'button', class: `pill quiet small fp-col fp-col-${value}`, 'data-sort': value }, h('span', { text: label }), h('span', { class: 'fp-col-turn', html: icon('chevron', 12) }));
    button.addEventListener('click', () => fpSortBy(state, key, apply, value));
    head.append(button);
  });
  return head;
}

function fpHeadPaint(state) {
  if (!state.ui.head) return;
  state.ui.head.querySelectorAll('.fp-col').forEach((button) => {
    const on = button.dataset.sort === state.sort;
    button.classList.toggle('on', on);
    button.classList.toggle('rev', on && Boolean(state.rev));
    button.setAttribute('aria-pressed', on ? 'true' : 'false');
  });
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
  FP.here = '';
  FP.listing = null;
  FP.items = [];
  FP.shown = [];
  FP.cards = [];
  FP.loading = 0;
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
  ui.recent = h('div', { class: 'fp-places fp-recents' });
  ui.side = h('aside', { class: 'fp-side' }, ui.title, ui.places, h('div', { class: 'fp-side-head fp-recent-head', text: 'Recent', hidden: true }), ui.recent);
  ui.backBtn = h('button', { type: 'button', class: 'round small fp-nav', title: 'Back (Alt+Left)', 'aria-label': 'Back', html: fpIcon('back', 17), onclick: () => fpHistory(-1) });
  ui.aheadBtn = h('button', { type: 'button', class: 'round small fp-nav', title: 'Forward (Alt+Right)', 'aria-label': 'Forward', html: fpIcon('forward', 17), onclick: () => fpHistory(1) });
  ui.upBtn = h('button', { type: 'button', class: 'round small fp-nav', title: 'Up (Backspace)', 'aria-label': 'Up', html: fpIcon('parent', 17), onclick: () => fpUp() });
  ui.crumbs = h('div', { class: 'fp-crumbs' });
  ui.search = h('input', { type: 'search', class: 'fp-search', placeholder: 'Search', spellcheck: 'false', 'aria-label': 'Search this folder' });
  ui.search.addEventListener('input', () => {
    FP.term = ui.search.value.trim().toLowerCase();
    fpWiden(FP);
    fpApply(true);
  });
  ui.sort = fpSortControl(FP, 'pick', () => fpApply(true));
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
    button.title = index ? 'List' : 'Grid';
    button.setAttribute('aria-label', index ? 'List' : 'Grid');
  });
  fpPathBuild(FP, ui, fpPathHost());
  ui.make = o.mode === 'open' ? '' : h('button', { type: 'button', class: 'round small fp-nav', title: 'New folder (Ctrl+Shift+N)', 'aria-label': 'New folder', html: FP_NEW_FOLDER, onclick: () => fpNewFolder() });
  ui.bar = h('div', { class: 'fp-bar' }, ui.backBtn, ui.aheadBtn, ui.upBtn, ui.crumbs, ui.path, ui.suggest, ui.make, ui.search);
  ui.tools = h('div', { class: 'fp-tools' });
  if (o.mode === 'open') {
    const options = [...(o.groups.length > 1 ? [{ value: 'any', label: 'All' }] : []), ...o.groups.map((group) => ({ value: o.groups.length > 1 ? group.label : 'any', label: group.label }))];
    ui.filter = fpFilterControl(options, 'any', (value) => {
      FP.filter = value;
      fpApply(true);
    });
    ui.tools.append(ui.filter);
    if (o.accept) {
      ui.all = h('button', { type: 'button', class: 'pill quiet small fp-all', 'aria-pressed': 'false', text: 'Show all files' });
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
  fpGlowWatch(ui.grid, () => FP.ui.grid === ui.grid && fpGlow(true));
  ui.glow = h('div', { class: 'fp-glow', 'aria-hidden': 'true' });
  ui.head = fpHead(FP, 'pick', () => fpApply(true));
  ui.pane = h('div', { class: 'fp-pane' }, ui.head, ui.grid);
  ui.empty = h('div', { class: 'fp-empty', hidden: true });
  ui.note = h('div', { class: 'fp-note', role: 'status', 'aria-live': 'polite' });
  ui.more = h('div', { class: 'fp-more', hidden: true });
  ui.grid.after(ui.more);
  ui.stage = h('div', { class: 'fp-stage' }, ui.pane, ui.empty, ui.note);
  ui.system = h('button', { type: 'button', class: 'round small fp-nav fp-system', title: 'System dialog', 'aria-label': 'System dialog', html: fpIcon('desktop', 17), onclick: () => fpSystem() });
  const native = typeof nativeApi === 'function' && nativeApi();
  if (o.mode !== 'open' && !native) ui.system.hidden = true;
  ui.cancel = h('button', { type: 'button', class: 'pill ghost', text: 'Cancel', onclick: () => fpDone(null) });
  ui.go = h('button', { type: 'button', class: 'pill cta fp-go', text: o.verb, onclick: () => fpChoose() });
  ui.foot = h('div', { class: 'fp-foot' }, ui.system);
  if (o.mode === 'save') {
    ui.name = h('input', { type: 'text', class: 'fp-name-field', spellcheck: 'false', 'aria-label': 'File name', value: fpStem(o.name || '') });
    ui.name.addEventListener('input', () => {
      FP.confirm = false;
      fpPaintGo();
    });
    const field = h('span', { class: 'fp-name-wrap' }, ui.name);
    if (o.ext) field.append(h('span', { class: 'fp-name-ext', 'aria-hidden': 'true', text: `.${o.ext.toLowerCase()}` }));
    ui.foot.append(h('label', { class: 'fp-namebox' }, h('span', { text: 'Name' }), field));
  }
  ui.foot.append(h('span', { class: 'fp-space' }), ui.cancel, ui.go);
  ui.main = h('section', { class: 'fp-main' }, ui.bar, ui.tools, ui.stage, ui.foot);
  ui.big = h('div', { class: 'fp-big' });
  ui.pname = h('div', { class: 'fp-pname' });
  ui.pmeta = h('div', { class: 'fp-pmeta' });
  ui.preview = h('aside', { class: 'fp-preview' }, ui.big, ui.pname, ui.pmeta);
  ui.drop = h('div', { class: 'fp-drop', html: `${fpIcon('downloads', 30)}<span>Drop to add</span>` });
  ui.sheet = h('div', { class: `fp-sheet fp-${o.mode}` }, ui.side, ui.main, ui.preview, ui.drop);
  fpSqueezeWatch(ui);
  ui.root = h('div', { class: 'fp-back', role: 'dialog', 'aria-modal': 'true', 'aria-label': o.title }, ui.sheet);
  ui.root.addEventListener('mousedown', (event) => {
    if (event.target === ui.root) fpDone(null);
  });
  ui.root.addEventListener('paste', (event) => {
    if (event.target.matches && event.target.matches('input, textarea')) return;
    const text = event.clipboardData ? event.clipboardData.getData('text/plain').trim() : '';
    if (!fpPathLike(text) || text.includes('\n')) return;
    event.preventDefault();
    event.stopPropagation();
    fpPathOpen(FP, text);
  });
  ui.root.addEventListener('contextmenu', fpContext);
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
    if (FP.node !== ui.root) return;
    (ui.name || ui.grid).focus({ preventScroll: true });
    if (ui.name) ui.name.select();
  }, 30);
}

function fpStem(name) {
  const ext = FP.opts && FP.opts.ext ? `.${FP.opts.ext.toLowerCase()}` : '';
  return ext && String(name).toLowerCase().endsWith(ext) ? String(name).slice(0, -ext.length) : String(name);
}

function fpGrow(origin) {
  const { sheet, root } = FP.ui;
  if (fpCalm() || !sheet.animate) {
    root.animate && root.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'ease-out' });
    return;
  }
  root.animate([{ backgroundColor: 'rgb(var(--shadow) / 0)' }, {}], { duration: 360, easing: 'ease-out' });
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
  FP.typing = null;
  FP.resolve = null;
  FP.seq += 1;
  FP.queue = [];
  if (FP.observer) FP.observer.disconnect();
  FP.observer = null;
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

function fpFail(ui, retry) {
  ui.empty.hidden = false;
  ui.empty.classList.add('fp-failed');
  delete ui.empty.dataset.text;
  const again = h('button', { type: 'button', class: 'pill ghost small fp-retry', text: 'Try again' });
  again.addEventListener('click', () => {
    ui.empty.hidden = true;
    ui.empty.classList.remove('fp-failed');
    retry();
  });
  ui.empty.replaceChildren(h('span', { class: 'fp-empty-text', text: 'Could not reach your files' }), again);
}

const FP_HELD = 24;

function fpHold(state, where, answer) {
  state.held.delete(where);
  if (!answer || answer.error || answer.more || state.term || state.filter !== 'any') return;
  state.held.set(answer.path || where, answer);
  while (state.held.size > FP_HELD) state.held.delete(state.held.keys().next().value);
}

function fpHeld(state, where) {
  return state.filter === 'any' ? state.held.get(where) || null : null;
}

function fpFirstPlace(info) {
  const prefer = { image: 'pictures', cover: 'pictures', data: 'documents', essay: 'documents', storage: 'documents', export: 'documents', think: 'downloads' }[FP.opts.purpose] || 'documents';
  const places = (info && info.places) || [];
  return places.find((item) => item.id === prefer) || places[0] || ((info && info.drives) || [])[0] || null;
}

async function fpStart(start) {
  const ui = FP.ui;
  const known = FP.places;
  const asked = api('/api/browse_places').catch(() => null);
  const wanted = (info) => start || localStorage.getItem(`studio.pick.${FP.opts.purpose}`) || (fpFirstPlace(info) || {}).path || '';
  if (known) fpSide(known);
  const early = wanted(known);
  const going = early ? fpGo(early, 0, true, null, true) : null;
  const info = await asked;
  if (!FP.node || FP.ui !== ui) return;
  if (!info || info.error) {
    if (going) await going;
    if (FP.ui === ui && FP.node && !FP.listing && !FP.loading) fpFail(ui, () => fpStart(start));
    return;
  }
  if (!known || JSON.stringify(known) !== JSON.stringify(info)) {
    FP.places = info;
    fpSide(info);
    if (FP.here) fpSidePaint();
  }
  const first = early || wanted(info);
  const place = fpFirstPlace(info);
  const there = await (going || fpGo(first, 0, true));
  if (!FP.node || FP.ui !== ui || there || FP.listing || FP.loading) return;
  if (place && !fpSame(first, place.path)) await fpGo(place.path, 0, true);
  if (FP.node && FP.ui === ui && !FP.listing && !FP.loading) fpFail(ui, () => fpStart(start));
}

function fpPlaceButton(item, iconName) {
  const button = h('button', { type: 'button', class: 'list-row fp-place', 'data-path': item.path, title: item.path, html: `<span class="fp-place-icon">${fpIcon(iconName, 17)}</span><span class="fp-place-name"></span>` });
  button.querySelector('.fp-place-name').textContent = item.name;
  button.addEventListener('click', () => fpGo(item.path, null, false, button));
  return button;
}

function fpSide(info) {
  const ui = FP.ui;
  const icons = { desktop: 'desktop', documents: 'documents', downloads: 'downloads', pictures: 'pictures', cloud: 'cloud', essays: 'essays' };
  const places = (info.places || []).map((item) => fpPlaceButton(item, icons[item.icon] || 'folder'));
  const clouds = (info.clouds || []).filter((item) => item.connected && item.ready && item.path);
  const drives = [...(info.drives || []).map((item) => fpPlaceButton(item, item.icon === 'usb' ? 'usb' : item.icon === 'folder' ? 'folder' : 'drive')), ...clouds.map((item) => fpPlaceButton(item, 'cloud'))];
  const head = drives.length ? [h('div', { class: 'fp-side-head fp-drives-head', text: info.side || 'This PC' })] : [];
  ui.places.replaceChildren(...places, ...head, ...drives, h('span', { class: 'fp-place-glow', 'aria-hidden': 'true' }));
  fpRecent(info.recent || []);
}

function fpRecent(recent) {
  const ui = FP.ui;
  const files = recent.filter((item) => !item.dir && (FP.opts.mode !== 'open' || !FP.opts.accept || FP.opts.accept.has(item.ext || fpExt(item.name)))).slice(0, 6);
  const head = ui.side.querySelector('.fp-recent-head');
  head.hidden = !files.length || FP.opts.mode === 'folder';
  ui.recent.replaceChildren(
    ...(FP.opts.mode === 'folder' ? [] : files).map((item) => {
      const art = typeof fileArtKind === 'function' && fileArtKind(item.ext || fpExt(item.name || ''));
      const thumb = h('span', { class: 'fp-place-icon', html: art ? fileArt(art, 20) : fpIcon(item.kind === 'image' ? 'pictures' : item.kind === 'data' ? 'table' : 'file', 17) });
      const button = h('button', { type: 'button', class: 'list-row fp-place fp-recent', title: item.path }, thumb, h('span', { class: 'fp-place-name', text: item.name }));
      if (item.kind === 'image') {
        fpThumb(item, 96).then((made) => {
          if (!made || made.type !== 'img') return;
          const img = h('img', { class: 'fp-recent-thumb', src: made.url, alt: '', draggable: 'false' });
          img.addEventListener('load', () => {
            thumb.replaceChildren(img);
            img.classList.add('in');
          });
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

function fpSidePaint(where = FP.here) {
  const reach = (button) => button.dataset.path.length;
  const best = [...FP.ui.places.querySelectorAll('.fp-place')].filter((button) => fpInside(where, button.dataset.path)).reduce((top, button) => (top && reach(top) >= reach(button) ? top : button), null);
  fpSideGlide(FP.ui.places, best);
}

function fpSideGlide(places, best) {
  const was = places.querySelector('.fp-place.on');
  if (was && best && was !== best) places.style.setProperty('--late', `${Math.round(Math.min(70, Math.max(0, Math.abs(best.offsetTop - was.offsetTop) / best.offsetHeight - 1.3) * 45))}ms`);
  places.querySelectorAll('.fp-place').forEach((button) => {
    button.classList.toggle('on', button === best);
    if (button === best) button.setAttribute('aria-current', 'page');
    else button.removeAttribute('aria-current');
  });
  const glow = places.querySelector('.fp-place-glow');
  if (!glow) return;
  const jump = best && !glow.classList.contains('shown');
  glow.classList.toggle('jump', Boolean(jump));
  if (best) {
    glow.style.transform = `translateY(${best.offsetTop}px)`;
    glow.style.height = `${best.offsetHeight}px`;
  }
  if (jump) {
    void glow.offsetWidth;
    glow.classList.remove('jump');
  }
  glow.classList.toggle('shown', Boolean(best));
}

function fpNote(ui, text) {
  const note = ui.note;
  if (!note) return;
  note.textContent = text;
  note.classList.remove('shown');
  void note.offsetWidth;
  note.classList.add('shown');
  clearTimeout(note.timer);
  note.timer = setTimeout(() => note.classList.remove('shown'), 2800);
}

function fpWait(state, token) {
  state.loading = token;
  setTimeout(() => state.node && state.loading === token && state.ui.stage.classList.add('fp-busy'), 250);
}

function fpWaited(state, token) {
  if (state.loading !== token) return;
  state.loading = 0;
  if (state.ui.stage) state.ui.stage.classList.remove('fp-busy');
}

function fpRefuseAt(el) {
  if (!el || fpCalm() || !el.animate) return;
  el.animate([{ translate: '0 0' }, { translate: '-4px 0' }, { translate: '4px 0' }, { translate: '-2px 0' }, { translate: '0 0' }], { duration: 300, easing: 'ease-out' });
}

function fpNewFolder() {
  const ui = FP.ui;
  if (FP.opts.mode === 'open' || !FP.here || !FP.listing || ui.grid.querySelector('.fv-rename')) return;
  const taken = new Set(FP.items.map((item) => item.name.toLowerCase()));
  let name = 'New folder';
  for (let number = 2; taken.has(name.toLowerCase()); number += 1) name = `New folder ${number}`;
  const item = { name, path: fpJoin(FP.here, name), dir: true, modified: Math.floor(Date.now() / 1000), pending: true };
  FP.items = [...FP.items, item];
  FP.term = '';
  ui.search.value = '';
  fpApply(true);
  fpFocus(FP.shown.indexOf(item), { instant: true });
  const card = fpFill(FP.cards[FP.focus]);
  const input = h('input', { type: 'text', class: 'fv-rename', value: name, spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Name' });
  const field = h('span', { class: 'fv-rename-wrap' }, input);
  card.querySelector('.fp-name').replaceChildren(field);
  card.classList.add('renaming');
  ['pointerdown', 'mousedown', 'click', 'dblclick'].forEach((kind) => field.addEventListener(kind, (event) => event.stopPropagation()));
  const drop = (focus) => {
    if (!FP.node || !FP.items.includes(item)) return;
    FP.items = FP.items.filter((entry) => entry !== item);
    fpApply(true);
    if (focus) FP.ui.grid.focus({ preventScroll: true });
  };
  let busy = false;
  const make = async (enter) => {
    const typed = input.value.trim();
    if (busy || !FP.items.includes(item)) return;
    if (!typed) {
      drop(true);
      return;
    }
    busy = true;
    const where = FP.here;
    const seen = await api('/api/files_list', { path: where, peek: false }).catch(() => ({ error: 'Could not reach your files' }));
    const answer = seen.error ? seen : await api('/api/files_folder', { parent: where, name: typed }).catch(() => ({ error: 'Could not reach your files' }));
    busy = false;
    if (!FP.node || !fpSame(FP.here, where) || !FP.items.includes(item)) return;
    if (answer.error) {
      fpNote(FP.ui, answer.error);
      fpRefuseAt(field);
      if (!enter) {
        drop(false);
        return;
      }
      input.focus();
      input.select();
      return;
    }
    if (enter) fpGo(answer.made, null, false, card);
    else fpReload(true);
  };
  input.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Enter') {
      event.preventDefault();
      make(true);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      drop(true);
    } else if (event.key === 'Tab') event.preventDefault();
  });
  input.addEventListener('blur', () => setTimeout(() => document.hasFocus() && document.activeElement !== input && make(false), 0));
  input.focus({ preventScroll: true });
  input.select();
}

function fpCopyPath(paths, ui) {
  navigator.clipboard.writeText(paths.join('\n')).then(() => fpNote(ui, paths.length === 1 ? 'Path copied' : `${paths.length} paths copied`), () => fpNote(ui, 'Could not copy'));
}

function fpContext(event) {
  if (event.target.closest('input')) return;
  const el = event.target.closest('.fp-card');
  const card = el && FP.ui.grid.contains(el) ? el : null;
  if (card && card.classList.contains('renaming')) return;
  if (!card && !event.target.closest('.fp-pane, .fp-empty')) {
    event.preventDefault();
    event.stopPropagation();
    return;
  }
  const view = { label: FP.view === 'grid' ? 'View as list' : 'View as grid', run: () => FP.ui.views.querySelectorAll('button')[FP.view === 'grid' ? 1 : 0].click() };
  if (!card) {
    ctxOpen(event, [FP.opts.mode === 'open' ? null : { label: 'New folder', run: () => fpNewFolder() }, view]);
    return;
  }
  const item = card.item;
  if (fpReachable(item)) fpFocus(Number(card.dataset.i), { select: !fpPicked(item) });
  ctxOpen(event, [
    item.dir ? { label: 'Open', run: () => fpOpenItem(item) } : fpUsable(item) ? { label: FP.opts.mode === 'save' ? 'Replace' : FP.opts.verb, run: () => fpOpenItem(item) } : null,
    { label: 'Show in folder', run: () => api('/api/reveal', { path: item.path }) },
    { label: 'Copy path', run: () => fpCopyPath([item.path], FP.ui) },
  ]);
}

function fpPicked(item) {
  return [...FP.picked].some((entry) => entry.path === item.path);
}

function fpBody(state, path, wide = state.wide) {
  return { path, by: state.sort, rev: Boolean(state.rev), term: wide ? state.term : '' };
}

function fpWiden(state) {
  if (!state.wide) return;
  state.ui.stage.classList.add('fp-busy');
  clearTimeout(state.widening);
  state.widening = setTimeout(() => {
    state.widening = 0;
    if (state.node) state.reload();
  }, 160);
}

function fpKeepSame(was, items) {
  const known = new Map(was.map((item) => [item.path, item]));
  return items.map((item) => {
    const old = known.get(item.path);
    return old && old.modified === item.modified && old.size === item.size ? old : item;
  });
}

function fpUnchanged(was, items) {
  return was.length === items.length && was.every((item, index) => item.path === items[index].path && item.modified === items[index].modified && item.size === items[index].size);
}

async function fpReload(told = false, held = false) {
  if (!FP.node || !FP.here) return;
  const token = ++FP.seq;
  let answer;
  try {
    answer = await api('/api/browse', fpBody(FP, FP.here));
  } catch (error) {
    answer = { error: 'Could not reach your files' };
  }
  if (token !== FP.seq || !FP.node) return;
  FP.ui.stage.classList.remove('fp-busy');
  fpHold(FP, FP.here, answer);
  if (answer.error) {
    fpNote(FP.ui, answer.error);
    if (held && FP.back.length) {
      fpGo(FP.back.pop(), -1, true, null, true);
      return;
    }
    const place = ((FP.places && FP.places.places) || []).find((item) => !fpInside(item.path, FP.here));
    if (/not there/.test(answer.error) && place) fpGo(fpParentOf(FP.here), null, true).then((went) => went || fpGo(place.path, null, true));
    return;
  }
  if (!told && fpUnchanged(FP.listing.items || [], answer.items || [])) return;
  const paths = new Set([...FP.picked].map((item) => item.path));
  FP.listing = answer;
  FP.items = fpKeepSame(FP.items, answer.items || []);
  FP.picked = new Set(FP.items.filter((item) => paths.has(item.path)));
  fpApply(true, true);
  fpPaintGo();
}

FP.reload = fpReload;

async function fpPlacesAgain() {
  const info = await api('/api/browse_places').catch(() => null);
  if (!info || info.error || !FP.node || JSON.stringify(info) === JSON.stringify(FP.places)) return;
  FP.places = info;
  fpSide(info);
  fpSidePaint();
}

function fpRefresh(told = false) {
  if (!FP.node || !FP.listing || FP.loading || FP.typing || FP.ui.grid.querySelector('.fv-rename')) return;
  fpReload(told);
  fpPlacesAgain();
}

function fpRefreshKey(event) {
  return event.key === 'F5' || ((event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey && event.key.toLowerCase() === 'r');
}

function fpSearchKey(event) {
  return event.key === 'F3' || ((event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey && ['f', 'e'].includes(event.key.toLowerCase()));
}

function fpSideButtons(event) {
  if (event.button !== 3 && event.button !== 4) return;
  const picker = Boolean(FP.node);
  const files = !picker && typeof FV !== 'undefined' && Boolean(FV.node);
  if (!picker && !files) return;
  event.preventDefault();
  if (event.type !== 'mouseup') return;
  if (picker) fpHistory(event.button === 3 ? -1 : 1);
  else fvHistory(event.button === 3 ? -1 : 1);
}

async function fpGo(path, direction = null, quiet = false, origin = null, known = !quiet) {
  if (!path) return false;
  const token = ++FP.seq;
  const held = known ? fpHeld(FP, path) : null;
  let answer = held;
  if (!held) {
    fpWait(FP, token);
    if (!quiet) fpSidePaint(path);
    try {
      answer = await api('/api/browse', { ...fpBody(FP, path), term: '' });
    } catch (error) {
      answer = { error: 'Could not reach your files' };
    }
  }
  fpWaited(FP, token);
  if (token !== FP.seq || !FP.node) return false;
  if (answer.error) {
    FP.refused = answer.error;
    fpSidePaint();
    if (!quiet) {
      fpNote(FP.ui, answer.error);
      fpRefuseAt(origin);
    }
    return false;
  }
  const into = origin && origin.classList && origin.classList.contains('fp-card') && origin.isConnected ? origin.getBoundingClientRect() : null;
  const previous = FP.here;
  const dir = direction !== null ? direction : !previous ? 0 : fpInside(answer.path, previous) && !fpSame(answer.path, previous) ? 1 : fpInside(previous, answer.path) ? -1 : 0;
  if (previous && !fpSame(previous, answer.path) && direction === null) {
    FP.back.push(previous);
    FP.ahead = [];
  }
  const from = previous && fpInside(previous, answer.path) && !fpSame(previous, answer.path) ? previous : '';
  FP.here = answer.path;
  FP.listing = answer;
  FP.wide = Boolean(answer.more);
  FP.items = answer.items || [];
  FP.picked = new Set();
  FP.term = '';
  FP.ui.search.value = '';
  FP.confirm = false;
  if (!held) fpHold(FP, path, answer);
  localStorage.setItem(`studio.pick.${FP.opts.purpose}`, answer.path);
  fpCrumbs(answer);
  fpSidePaint();
  fpSlide(dir, into, from);
  const back = from ? FP.shown.findIndex((item) => fpSame(item.path, from)) : -1;
  fpFocus(back >= 0 ? back : fpFirst(), { scroll: true, select: back >= 0 || FP.opts.mode !== 'folder', instant: true });
  if (back >= 0) FP.picked = new Set();
  fpPaintNav();
  if (held) fpReload(false, true);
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

function fpCrumb(crumb, last, go) {
  const button = h('button', { type: 'button', class: `pill quiet small fp-crumb${last ? ' here on' : ''}`, title: crumb.path }, h('span', { class: 'fp-crumb-text', text: crumb.name }));
  if (last) button.setAttribute('aria-current', 'location');
  button.addEventListener('click', () => !last && go(crumb.path, button));
  return button;
}

function fpCrumbRow(ui, crumbs, make, go) {
  const build = (hide, bare = false) => {
    const shown = bare ? [null, crumbs[crumbs.length - 1]] : hide ? [crumbs[0], null, ...crumbs.slice(hide + 1)] : crumbs;
    const parts = [];
    shown.forEach((crumb, index) => {
      if (index) parts.push(h('span', { class: 'fp-crumb-sep', html: icon('chevron', 13) }));
      if (crumb) {
        parts.push(make(crumb, index === shown.length - 1));
        return;
      }
      const hidden = bare ? crumbs.slice(0, -1) : crumbs.slice(1, hide + 1);
      const more = h('button', { type: 'button', class: 'pill quiet small fp-crumb fp-crumb-more', title: hidden.map((item) => item.name).join(' / '), 'aria-label': 'More folders', html: icon('more', 16) });
      more.addEventListener('click', () => showMenu(more, hidden.map((item) => ({ value: item.path, label: item.name.replace(/&/g, '&amp;').replace(/</g, '&lt;') })), null, (value) => go(value, more)));
      parts.push(more);
    });
    ui.crumbs.replaceChildren(...parts);
  };
  const over = () => {
    const last = ui.crumbs.lastElementChild;
    if (!last) return 0;
    const box = ui.crumbs.getBoundingClientRect();
    const style = getComputedStyle(ui.crumbs);
    return Math.max(0, last.getBoundingClientRect().right - (box.right - parseFloat(style.paddingRight) - parseFloat(style.borderRightWidth)));
  };
  const roomFromSearch = () => {
    const search = ui.search;
    if (!search || !search.isConnected) return;
    const row = ui.crumbs.getBoundingClientRect();
    for (let tries = 0; tries < 4 && over() > 0.01; tries += 1) {
      const box = search.getBoundingClientRect();
      if (!box.width || box.top >= row.bottom || box.bottom <= row.top) return;
      const scale = box.width / (search.offsetWidth || box.width) || 1;
      const least = parseFloat(getComputedStyle(search).minWidth) || 0;
      const width = box.width / scale;
      if (width <= least + 0.01) return;
      search.style.maxWidth = `${Math.max(least, width - over() / scale - 0.5)}px`;
    }
  };
  const fit = () => {
    let hide = 0;
    if (ui.search) ui.search.style.maxWidth = '';
    build(hide);
    const excess = over();
    if (excess > 0.01 && crumbs.length > 2) {
      const widths = [...ui.crumbs.querySelectorAll(':scope > .fp-crumb')].map((node) => node.getBoundingClientRect().width);
      const sep = ui.crumbs.querySelector(':scope > .fp-crumb-sep');
      const step = sep ? sep.getBoundingClientRect().width + 2 * (parseFloat(getComputedStyle(ui.crumbs).columnGap) || 0) : 0;
      hide = 1;
      build(hide);
      const more = ui.crumbs.querySelector(':scope > .fp-crumb-more');
      const cost = (more ? more.getBoundingClientRect().width : 0) + step;
      let saved = 0;
      for (let count = 1; count <= crumbs.length - 2; count += 1) {
        saved += widths[count] + step;
        hide = count;
        if (saved - cost >= excess - 0.01) break;
      }
      if (hide > 1) build(hide);
      while (over() > 0.01 && hide < crumbs.length - 2) {
        hide += 1;
        build(hide);
      }
    }
    if (over() > 0.01 && crumbs.length > 1) build(0, true);
    if (over() > 0.01) roomFromSearch();
  };
  ui.crumbFit = () => {
    cancelAnimationFrame(ui.crumbFrame);
    ui.crumbs.classList.add('fitting');
    fit();
    ui.crumbs.classList.remove('fitting');
    ui.crumbWidth = ui.crumbs.clientWidth;
  };
  ui.crumbFit();
  if (ui.crumbWatch || typeof ResizeObserver !== 'function') return;
  ui.crumbWatch = new ResizeObserver(() => {
    cancelAnimationFrame(ui.crumbFrame);
    ui.crumbFrame = requestAnimationFrame(() => ui.crumbs.isConnected && ui.crumbs.clientWidth !== ui.crumbWidth && ui.crumbFit());
  });
  ui.crumbWatch.observe(ui.crumbs);
}

function fpSqueezeWatch(ui) {
  const fold = () => {
    const k = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--ui')) || 1;
    ui.sheet.classList.toggle('fp-squeeze', innerWidth / k <= 1100);
  };
  fold();
  if (typeof ResizeObserver === 'function') new ResizeObserver(fold).observe(ui.sheet);
}

function fpCrumbs(answer) {
  const go = (path, button) => fpGo(path, null, false, button);
  fpCrumbRow(FP.ui, answer.crumbs || [], (crumb, last) => fpCrumb(crumb, last, go), go);
}

const FP_PATH_KEYS = new Set(['/', '\\', '~']);
const FP_SHUT = new Set(['No access to this folder', 'That place is a link', 'Could not read this folder']);

function fpPathPlain(raw) {
  let text = String(raw || '').replace(/[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff]/g, '').trim().replace(/^(["'])(.*)\1$/, '$2').trim();
  if (/^file:/i.test(text)) {
    text = text.slice(5).replace(/^\/\/localhost(?=\/)/i, '//').replace(/^\/\/(?=\/)/, '').replace(/^\/(?=[a-z]:)/i, '');
    try {
      text = decodeURIComponent(text);
    } catch (error) {
      return text;
    }
  }
  return text.replace(/^\\\\\?\\(?=[a-z]:)/i, '');
}

function fpPathLike(text) {
  return /^["']?(?:[a-z]:[\\/]|~[\\/]|[\\/][^\\/]|\\\\[^\\]|%[^%\\/]+%(?:[\\/]|$))/i.test(fpPathPlain(text));
}

function fpPathFar(state, text) {
  return fpPathSep(state) === '\\' && /^[\\/]{2}[^\\/]/.test(fpPathPlain(text).replace(/^"/, ''));
}

function fpPathBase(state) {
  return state.pathHost.here() || state.pathHost.root();
}

function fpPathSep(state) {
  return fpSep(fpPathBase(state) || '/');
}

function fpPathAbs(state, raw) {
  let text = fpPathPlain(raw);
  if (!text || /^%[^%\\/]+%(?:[\\/]|$)/.test(text)) return text;
  const base = fpPathBase(state);
  const sep = fpPathSep(state);
  if (text === '~' || /^~[\\/]/.test(text)) text = `${state.pathHost.home() || base}${sep}${text.slice(1)}`;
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

function fpPathSplit(state, text) {
  const raw = String(text || '').replace(/^"/, '');
  if (!raw.trim() || /^[a-z]:$/i.test(raw.trim()) || raw.trim() === '~' || fpPathFar(state, raw)) return null;
  const cut = Math.max(raw.lastIndexOf('/'), raw.lastIndexOf('\\'));
  const head = cut >= 0 ? raw.slice(0, cut + 1) : '';
  const part = raw.slice(cut + 1);
  if (part === '.' || part === '..') return null;
  const folder = head ? fpPathAbs(state, head) : fpPathBase(state);
  return folder ? { folder, head, part } : null;
}

function fpPathAsk(folder) {
  return api('/api/files_list', { path: folder, peek: true }).then((answer) => (answer.error ? [] : answer.items || []), () => []);
}

function fpPathList(state, folder) {
  const typing = state.typing;
  const key = String(folder);
  if (typing && typing.cache.has(key)) return typing.cache.get(key);
  const asked = fpPathAsk(folder);
  if (typing) typing.cache.set(key, asked);
  return asked;
}

function fpPathBuild(state, ui, host) {
  state.typing = null;
  state.pathHost = host;
  ui.path = h('input', { type: 'text', class: 'fp-path', spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Path', tabindex: '-1' });
  ui.suggest = h('div', { class: 'fp-suggest', role: 'listbox', 'aria-label': 'Suggestions' });
  ui.crumbs.addEventListener('click', (event) => {
    if (event.target.closest('.fp-crumb:not(.here), .fp-crumb-more')) return;
    fpPathOpen(state);
  });
  ui.path.addEventListener('input', (event) => {
    if (!state.typing) return;
    state.typing.edited = true;
    fpPathSuggest(state, Boolean(event.inputType && event.inputType.startsWith('insert')));
  });
  ui.path.addEventListener('keydown', (event) => fpPathKey(state, event));
  ui.path.addEventListener('blur', () => setTimeout(() => state.typing && state.node && document.activeElement !== state.ui.path && fpPathClose(state, false), 0));
  ui.suggest.addEventListener('pointerdown', (event) => {
    event.preventDefault();
    event.stopPropagation();
    const row = event.target.closest('.fp-suggest-row');
    if (row && state.typing) fpPathTake(state, Number(row.dataset.i), true);
  });
}

function fpPathOpen(state, seed = null) {
  if (!state.node) return;
  const ui = state.ui;
  state.pathHost.ready();
  if (!state.typing) {
    state.typing = { edited: false, cache: new Map(), list: [], at: -1, token: 0 };
    ui.sheet.classList.add('fp-typing');
    ui.path.tabIndex = 0;
    if (!fpCalm() && ui.path.animate) ui.path.animate([{ opacity: 0, transform: 'translateY(2px) scale(0.99)' }, { opacity: 1, transform: 'none' }], { duration: tierPace(220, 160), easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
  }
  ui.path.value = seed === null ? state.pathHost.here() : seed;
  ui.path.focus({ preventScroll: true });
  if (seed === null) {
    ui.path.select();
    ui.path.scrollLeft = ui.path.scrollWidth;
    return;
  }
  state.typing.edited = true;
  ui.path.setSelectionRange(ui.path.value.length, ui.path.value.length);
  fpPathSuggest(state, false);
}

function fpPathClose(state, focus = true) {
  if (!state.typing) return;
  const ui = state.ui;
  state.typing = null;
  ui.sheet.classList.remove('fp-typing');
  ui.path.tabIndex = -1;
  fpSuggestPaint(state, []);
  state.pathHost.paint();
  if (focus) ui.grid.focus({ preventScroll: true });
  if (!fpCalm() && ui.crumbs.animate) ui.crumbs.animate([{ opacity: 0 }, { opacity: 1 }], { duration: tierPace(200, 150), easing: 'ease-out' });
}

async function fpPathSuggest(state, grow) {
  const typing = state.typing;
  if (!typing) return;
  const input = state.ui.path;
  const text = input.value;
  const end = input.selectionStart === text.length && input.selectionEnd === text.length;
  const token = ++typing.token;
  const split = fpPathSplit(state, text);
  if (!split) {
    typing.list = [];
    fpSuggestPaint(state, []);
    return;
  }
  const items = await fpPathList(state, split.folder);
  if (state.typing !== typing || token !== typing.token || input.value !== text) return;
  const part = split.part.toLowerCase();
  const found = items.filter((item) => (item.dir || state.pathHost.fits(item)) && item.name.toLowerCase().startsWith(part));
  found.sort((a, b) => (a.dir === b.dir ? a.name.localeCompare(b.name, undefined, { numeric: true, sensitivity: 'base' }) : a.dir ? -1 : 1));
  typing.list = found.slice(0, 8).map((item) => ({ item, text: `${split.head}${item.name}` }));
  typing.at = -1;
  fpSuggestPaint(state, typing.list);
  const first = typing.list[0];
  if (grow && end && part && first && first.text.length > text.length && first.text.toLowerCase().startsWith(text.toLowerCase())) {
    input.value = `${text}${first.text.slice(text.length)}`;
    input.setSelectionRange(text.length, input.value.length);
  }
}

function fpSuggestPaint(state, list) {
  const ui = state.ui;
  const box = ui.suggest;
  const typing = state.typing;
  if (!list.length || !typing) {
    box.classList.remove('shown');
    box.replaceChildren();
    return;
  }
  box.replaceChildren(
    ...list.map((entry, index) => {
      const row = h('div', { class: `fp-suggest-row${index === typing.at ? ' on' : ''}`, role: 'option', 'data-i': String(index), 'aria-selected': index === typing.at ? 'true' : 'false', html: `<span class="fp-suggest-icon">${entry.item.dir ? fpIcon('folder', 15) : state.pathHost.art(entry.item)}</span><span class="fp-suggest-name"></span>` });
      row.querySelector('.fp-suggest-name').textContent = state.pathHost.label(entry.item);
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
  if (fresh && !fpCalm() && box.animate) box.animate([{ opacity: 0, transform: 'translateY(-4px)' }, { opacity: 1, transform: 'none' }], { duration: tierPace(200, 150), easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
}

function fpPathTake(state, index, go = false) {
  const typing = state.typing;
  const entry = typing && typing.list[index];
  if (!entry) return;
  if (go) {
    fpPathGo(state, entry.text);
    return;
  }
  const input = state.ui.path;
  typing.at = index;
  input.value = entry.text;
  input.setSelectionRange(input.value.length, input.value.length);
  fpSuggestPaint(state, typing.list);
}

function fpPathKey(state, event) {
  const typing = state.typing;
  if (!typing) return;
  event.stopPropagation();
  const input = state.ui.path;
  const key = event.key;
  if (key === 'Escape') {
    event.preventDefault();
    fpPathClose(state);
    return;
  }
  if (key === 'Enter') {
    event.preventDefault();
    fpPathGo(state, input.value);
    return;
  }
  if (key === 'Tab') {
    event.preventDefault();
    const inline = input.selectionStart < input.selectionEnd && input.selectionEnd === input.value.length;
    const entry = inline ? typing.list.find((item) => item.text.toLowerCase() === input.value.toLowerCase()) : typing.list[Math.max(0, typing.at)];
    if (!entry && !inline) return;
    const text = entry ? entry.text : input.value;
    input.value = entry && entry.item.dir ? `${text}${fpPathSep(state)}` : text;
    input.setSelectionRange(input.value.length, input.value.length);
    typing.edited = true;
    fpPathSuggest(state, false);
    return;
  }
  if ((key === 'ArrowDown' || key === 'ArrowUp') && typing.list.length) {
    event.preventDefault();
    const count = typing.list.length;
    const next = typing.at < 0 ? (key === 'ArrowDown' ? 0 : count - 1) : (typing.at + (key === 'ArrowDown' ? 1 : -1) + count) % count;
    fpPathTake(state, next);
    return;
  }
  if ((event.ctrlKey || event.metaKey) && key.toLowerCase() === 'l') {
    event.preventDefault();
    input.select();
  }
}

function fpPathCall(state, event) {
  const mod = event.ctrlKey || event.metaKey;
  const lower = event.key.toLowerCase();
  if (!((mod && lower === 'l' && !event.shiftKey) || (event.altKey && lower === 'd') || event.key === 'F4')) return false;
  event.preventDefault();
  fpPathOpen(state);
  return true;
}

function fpPathStart(state, event) {
  if (event.ctrlKey || event.metaKey || event.altKey || !FP_PATH_KEYS.has(event.key)) return false;
  event.preventDefault();
  const here = state.pathHost.here();
  fpPathOpen(state, event.key === '~' || !here ? event.key : `${here.replace(/[\\/]+$/, '')}${fpSep(here)}`);
  return true;
}

async function fpPathGo(state, text) {
  const typing = state.typing;
  if (!typing) return;
  const host = state.pathHost;
  const target = fpPathAbs(state, text);
  const lost = (why) => {
    fpNote(state.ui, why);
    fpRefuseAt(state.ui.path);
    state.ui.path.focus({ preventScroll: true });
  };
  typing.token += 1;
  fpSuggestPaint(state, []);
  if (fpPathFar(state, text)) {
    lost('Network folders need a drive letter');
    return;
  }
  if (!target || fpSame(target, host.here())) {
    fpPathClose(state);
    return;
  }
  const went = await host.go(target);
  if (!state.node || state.typing !== typing) return;
  if (went) {
    fpPathClose(state);
    return;
  }
  const why = FP_SHUT.has(state.refused) ? state.refused : "Can't find that";
  const parent = fpParentOf(target);
  const leaf = fpNameOf(target);
  const lower = leaf.toLowerCase();
  const items = parent && !fpSame(parent, target) ? await fpPathAsk(parent) : [];
  if (!state.node || state.typing !== typing) return;
  const item = items.find((entry) => !entry.dir && entry.name.toLowerCase() === lower) || items.find((entry) => !entry.dir && host.label(entry).toLowerCase() === lower);
  if (item) {
    fpPathClose(state);
    host.take(item, parent);
    return;
  }
  if (host.fresh && (await host.fresh(parent, leaf))) return;
  if (state.node && state.typing === typing) lost(why);
}

function fpPathHost() {
  const move = async (parent) => fpSame(parent, FP.here) || fpGo(parent, null, true);
  const call = (name) => {
    FP.ui.name.value = fpStem(name);
    FP.confirm = false;
    fpPaintGo();
    FP.ui.name.focus({ preventScroll: true });
  };
  return {
    here: () => FP.here || '',
    root: () => ((FP.places && FP.places.places) || []).map((item) => item.path)[0] || '',
    home: () => (FP.places && FP.places.home) || '',
    fits: (item) => FP.opts.mode === 'open' && fpFits(item),
    label: (item) => item.name,
    art: (item) => fpIcon({ image: 'pictures', data: 'table' }[item.kind] || 'file', 15),
    ready: () => {},
    paint: () => FP.listing && fpCrumbs(FP.listing),
    go: (path) => fpGo(path, null, true),
    take: async (item, parent) => {
      if (!(await move(parent)) || !FP.node) return;
      const found = FP.items.find((entry) => fpSame(entry.path, item.path));
      if (FP.opts.mode === 'save') call(item.name);
      else if (fpUsable(found)) fpFinish([found]);
      else fpNote(FP.ui, "Can't use that here");
    },
    fresh: async (parent, leaf) => {
      const typed = FP.typing;
      if (FP.opts.mode !== 'save' || !(typed.named || (FP.opts.ext && fpExt(leaf) === FP.opts.ext.toLowerCase()))) return false;
      if (!(await move(parent)) || !FP.node) return false;
      fpPathClose(FP, false);
      call(leaf);
      return true;
    },
  };
}

function fpSlide(direction, into = null, back = '') {
  const ui = FP.ui;
  const oldGrid = ui.grid;
  const fresh = h('div', { class: `fp-grid ${FP.view}`, role: 'listbox', 'aria-label': 'Files', 'aria-multiselectable': FP.opts.multiple ? 'true' : 'false', tabindex: '0' });
  fpGlowWatch(fresh, () => FP.ui.grid === fresh && fpGlow(true));
  ui.grid = fresh;
  fpApply(false);
  fpSwap(ui, oldGrid, fresh, { direction, into, back: back ? FP.cards.find((card) => card.item.dir && fpInside(back, card.dataset.path)) : null });
}

function fpCentre(box, stage) {
  return `${box.left + box.width / 2 - stage.left}px ${box.top + box.height / 2 - stage.top}px`;
}

function fpSwap(ui, oldGrid, fresh, { direction = 0, into = null, back = null } = {}) {
  const hadFocus = oldGrid.contains(document.activeElement) || document.activeElement === oldGrid;
  const hadCards = oldGrid.querySelectorAll('.fp-card').length > 0;
  const settle = () => hadFocus && fresh.focus({ preventScroll: true });
  const now = getComputedStyle(oldGrid);
  const start = { opacity: Number(now.opacity) };
  oldGrid.getAnimations().forEach((anim) => anim.cancel());
  if (!hadCards || fpCalm() || !fresh.animate) {
    oldGrid.remove();
    ui.more.before(fresh);
    ui.pane.scrollTop = 0;
    settle();
    if (back) back.scrollIntoView({ block: 'nearest' });
    if (hadCards && fresh.animate) fresh.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'ease-out' });
    return;
  }
  const stage = ui.stage.getBoundingClientRect();
  const top = ui.pane.scrollTop;
  oldGrid.classList.add('fp-ghost');
  oldGrid.style.top = `${oldGrid.offsetTop - top}px`;
  oldGrid.style.minHeight = `${ui.pane.clientHeight}px`;
  oldGrid.removeAttribute('role');
  oldGrid.inert = true;
  ui.stage.append(oldGrid);
  ui.more.before(fresh);
  ui.pane.scrollTop = 0;
  if (back) back.scrollIntoView({ block: 'nearest' });
  settle();
  const gone = () => oldGrid.remove();
  const rich = tierRich();
  const out = { duration: 100, easing: 'ease-out', fill: 'forwards' };
  const enter = { duration: rich ? 420 : 300, delay: 70, easing: 'cubic-bezier(0.22, 1, 0.36, 1)', fill: 'backwards' };
  if (into && direction > 0) {
    const centre = fpCentre(into, stage);
    const [x, y] = centre.split(' ').map(parseFloat);
    oldGrid.style.transformOrigin = `${x}px ${y + top}px`;
    fresh.style.transformOrigin = centre;
    oldGrid.animate([{ opacity: start.opacity, transform: 'none' }, { opacity: 0, transform: rich ? 'scale(1.12)' : 'scale(1.05)' }], out).finished.then(gone, gone);
    fresh.animate([{ opacity: 0, transform: rich ? 'scale(0.6)' : 'scale(0.9)' }, { opacity: 1, transform: 'none' }], enter);
    return;
  }
  if (back && direction < 0) {
    const centre = fpCentre(back.getBoundingClientRect(), stage);
    const [x, y] = centre.split(' ').map(parseFloat);
    oldGrid.style.transformOrigin = `${x}px ${y + top}px`;
    fresh.style.transformOrigin = `${x}px ${y + ui.pane.scrollTop}px`;
    oldGrid.animate([{ opacity: start.opacity, transform: 'none' }, { opacity: 0, transform: rich ? 'scale(0.6)' : 'scale(0.92)' }], out).finished.then(gone, gone);
    fresh.animate([{ opacity: 0, transform: rich ? 'scale(1.08)' : 'scale(1.03)' }, { opacity: 1, transform: 'none' }], enter);
    return;
  }
  const shift = 24 * direction;
  oldGrid.style.transformOrigin = '';
  oldGrid.animate([{ opacity: start.opacity, transform: 'none' }, { opacity: 0, transform: direction === 0 ? 'scale(0.985)' : `translateX(${-shift}px)` }], out).finished.then(gone, gone);
  fresh.animate([{ opacity: 0, transform: direction === 0 ? 'scale(1.015)' : `translateX(${shift}px)` }, { opacity: 1, transform: 'none' }], enter);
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

function fpSeen(state) {
  const view = state.ui.pane.getBoundingClientRect();
  const out = new Map();
  state.seen = new Map();
  state.cards.forEach((card) => {
    if (!card.isConnected) return;
    const box = card.getBoundingClientRect();
    if (box.bottom <= view.top - 80 || box.top >= view.bottom + 80) return;
    out.set(card.dataset.path, box);
    state.seen.set(card.dataset.path, card);
  });
  return out;
}

function fpLeave(state, cards, before, back) {
  const kept = new Set([...cards.map((card) => card.dataset.path), ...Object.values(back)]);
  const grid = state.ui.grid;
  const base = grid.getBoundingClientRect();
  const k = base.width / Math.max(1, grid.offsetWidth) || 1;
  const calm = fpCalm();
  (state.seen || new Map()).forEach((card, path) => {
    const was = before.get(path);
    if (kept.has(path) || !was || card.isConnected || !card.animate || card.getAnimations().length) return;
    card.classList.add('fp-gone');
    card.classList.remove('focus', 'on');
    card.setAttribute('aria-hidden', 'true');
    card.style.left = `${(was.left - base.left) / k}px`;
    card.style.top = `${(was.top - base.top) / k}px`;
    card.style.width = `${was.width / k}px`;
    card.style.height = `${was.height / k}px`;
    grid.append(card);
    card.animate(calm ? [{ opacity: 1 }, { opacity: 0 }] : [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(0.96)' }], { duration: 160, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' }).finished.then(() => card.remove(), () => card.remove());
  });
  state.seen = null;
}

function fpFlip(state, cards, before, back = {}) {
  const view = state.ui.pane.getBoundingClientRect();
  const calm = fpCalm();
  fpLeave(state, cards, before, back);
  cards.forEach((card) => {
    const now = card.getBoundingClientRect();
    if (now.bottom < view.top - 80 || now.top > view.bottom + 80) return;
    const was = before.get(card.dataset.path) || before.get(back[card.dataset.path]);
    if (!was) {
      card.animate(calm ? [{ opacity: 0 }, { opacity: 1 }] : [{ opacity: 0, transform: 'scale(0.96)' }, { opacity: 1, transform: 'none' }], { duration: 200, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
      return;
    }
    if (calm) return;
    if (Math.abs(was.left - now.left) < 1 && Math.abs(was.top - now.top) < 1) return;
    card.animate([{ transform: `translate(${was.left - now.left}px, ${was.top - now.top}px)` }, { transform: 'none' }], { duration: tierPace(340, 260), easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
  });
}

function fpObserve(state, cards, load) {
  if (!state.observer) state.observer = new IntersectionObserver((entries) => entries.forEach((entry) => entry.isIntersecting && load(entry.target)), { root: state.ui.pane, rootMargin: '240px 0px' });
  const keep = new Set(cards);
  state.cards.forEach((card) => !keep.has(card) && state.observer.unobserve(card));
  cards.forEach((card) => !card.dataset.loaded && state.observer.observe(card));
}

function fpApply(flip, fresh = false) {
  const ui = FP.ui;
  const focused = FP.shown[FP.focus];
  const anchored = FP.shown[FP.anchor];
  const before = flip ? fpSeen(FP) : null;
  const own = fpOwnFiles(FP.items);
  const list = fpSorted(FP.items).filter((item) => (FP.all || !own(item)) && (!FP.term || item.name.toLowerCase().includes(FP.term)));
  FP.shown = list;
  const known = new Map(FP.cards.map((card) => [card.dataset.path, card]));
  const cards = list.map((item, index) => {
    const old = known.get(item.path);
    const card = old && old.item === item && old.parentNode === ui.grid ? old : fpCard(item);
    card.dataset.i = String(index);
    card.id = `fp-card-${index}`;
    const dim = !item.dir && !fpUsable(item);
    card.classList.toggle('dim', dim);
    card.setAttribute('aria-disabled', dim ? 'true' : 'false');
    return card;
  });
  fpFillCards(FP, cards);
  ui.grid.replaceChildren(...cards, ui.glow);
  fpObserve(FP, cards, fpLoad);
  FP.cards = cards;
  const again = (item) => (item ? list.findIndex((entry) => entry.path === item.path) : -1);
  const index = again(focused);
  FP.focus = index >= 0 && fpReachable(list[index]) ? index : fresh && focused ? -1 : fpFirst(list);
  FP.anchor = again(anchored);
  const present = new Set(list);
  FP.picked = new Set([...FP.picked].filter((item) => present.has(item)));
  fpPaintPicked();
  fpGlow(true);
  fpEmpty();
  fpStatus();
  fpHeadPaint(FP);
  fpPreview();
  if (before) fpFlip(FP, cards, before);
}

function fpEmptyPaint(ui, listing, none, text) {
  if (!listing && ui.empty.classList.contains('fp-failed')) return;
  ui.empty.classList.remove('fp-failed');
  ui.empty.hidden = !none;
  if (!none || ui.empty.dataset.text === text) return;
  ui.empty.dataset.text = text;
  const art = typeof blankArt === 'function' && !/^No matches|^Nothing of this type/.test(text);
  ui.empty.replaceChildren(art ? blankBlock('files', '') : '', h('span', { class: 'fp-empty-text', text }));
}

function fpMore(ui, listing) {
  if (!ui.more) return;
  const more = Boolean(listing && listing.more);
  ui.more.hidden = !more;
  if (more) ui.more.textContent = `Showing ${listing.items.length.toLocaleString()} of ${Number(listing.total || 0).toLocaleString()}`;
}

function fpEmpty() {
  const ui = FP.ui;
  fpMore(ui, FP.listing);
  fpEmptyPaint(ui, FP.listing, !FP.shown.length && Boolean(FP.listing) && !FP.widening, FP.term && FP.items.length ? `No matches for \u201c${ui.search.value.trim()}\u201d` : 'This folder is empty');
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
  const text = parts.join(' · ');
  if (ui.count.textContent === text) return;
  ui.count.textContent = text;
  if (ui.filter && ui.filter.fit) ui.filter.fit();
}

const FP_NOW = 36;

function fpFill(card) {
  const fill = card && card.fill;
  if (!fill) return card;
  card.fill = null;
  fill();
  return card;
}

function fpFillCards(state, cards) {
  const token = (state.filling = (state.filling || 0) + 1);
  cards.slice(0, FP_NOW).forEach(fpFill);
  const rest = cards.filter((card) => card.fill);
  if (!rest.length) return;
  const later = window.requestIdleCallback ? (run) => requestIdleCallback(run, { timeout: 500 }) : (run) => setTimeout(run, 30);
  const run = (idle) => {
    if (state.filling !== token || !state.node) return;
    const until = performance.now() + Math.max(3, Math.min(8, idle && idle.timeRemaining ? idle.timeRemaining() : 4));
    while (rest.length && performance.now() < until) fpFill(rest.shift());
    if (rest.length) later(run);
  };
  later(run);
}

function fpCard(item) {
  const card = h('div', { class: `fp-card${item.dir ? ' is-dir' : ''}${item.cloud ? ' cloud' : ''}`, role: 'option', tabindex: '-1', 'data-path': item.path, 'aria-selected': 'false' });
  card.item = item;
  card.fill = () => {
    const thumb = h('div', { class: `fp-thumb${item.dir ? ' folder' : ' loading'}`, 'data-kind': item.dir ? 'folder' : item.kind || 'file' });
    if (item.dir) thumb.innerHTML = FP_FOLDER;
    else thumb.append(fpGlyph(item));
    const name = h('div', { class: 'fp-name', title: item.name, text: item.name });
    const meta = h('div', { class: 'fp-meta', text: item.cloud ? 'Online only' : item.dir ? fpDate(item.modified) : item.w ? `${item.w} × ${item.h}` : fpSize(item.size) });
    const kind = h('div', { class: 'fp-kind', text: fpKindLabel(item) });
    const when = h('div', { class: 'fp-when', text: fpDate(item.modified) });
    card.append(thumb, h('div', { class: 'fp-text' }, name, meta, h('div', { class: 'fp-size', text: item.dir ? '' : fpSize(item.size) })), kind, when);
  };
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
  return card;
}

function fpGlowWatch(grid, redo) {
  if (typeof ResizeObserver !== 'function') return grid;
  let size = -1;
  new ResizeObserver(() => {
    const next = grid.clientWidth;
    if (next === size || !grid.isConnected) return;
    size = next;
    redo();
  }).observe(grid);
  return grid;
}

function fpRefuse(card) {
  if (fpCalm() || !card.animate) return;
  card.animate([{ transform: 'none' }, { transform: 'scale(0.97)' }, { transform: 'none' }], { duration: 240, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
}

function fpGlyph(item) {
  const ext = (item.ext || fpExt(item.name)).slice(0, 5);
  const art = !item.dir && typeof fileArtKind === 'function' && fileArtKind(item.ext || fpExt(item.name));
  if (art) return h('div', { class: 'fp-glyph fp-glyph-art', html: fileArt(art, 44) });
  const name = item.kind === 'image' ? 'pictures' : item.kind === 'data' ? 'table' : item.kind === 'essay' ? 'essays' : item.cloud ? 'cloud' : 'file';
  return h('div', { class: 'fp-glyph', html: `${fpIcon(name, 26)}<span class="fp-ext">${ext.replace(/</g, '')}</span>` });
}

function fpThumbKeep(key, made) {
  FP.thumbs.delete(key);
  FP.thumbs.set(key, made);
  while (FP.thumbs.size > FP.thumbCap) {
    const [old, gone] = FP.thumbs.entries().next().value;
    FP.thumbs.delete(old);
    gone.then((done) => done && done.type === 'img' && URL.revokeObjectURL(done.url));
  }
}

function fpThumb(item, box) {
  const key = `${item.path}|${item.modified}|${item.size}|${box}`;
  if (FP.thumbs.has(key)) {
    const kept = FP.thumbs.get(key);
    fpThumbKeep(key, kept);
    return kept;
  }
  const made = (async () => {
    if (item.cloud || item.dir || !['image', 'pdf', 'data', 'essay', 'doc'].includes(item.kind)) return null;
    const reply = await fetch(`/api/thumb_file?path=${encodeURIComponent(item.path)}&box=${box}&v=${item.modified || 0}-${item.size || 0}`);
    if (reply.status === 204) return null;
    if (!reply.ok) throw new Error('thumb');
    const type = reply.headers.get('Content-Type') || '';
    if (type.startsWith('image/')) return { type: 'img', url: URL.createObjectURL(await reply.blob()), paper: item.kind !== 'image' };
    const data = await reply.json();
    if (data.table) return { type: 'table', data };
    if (data.page) return { type: 'page', data: data.page };
    return null;
  })().catch(() => {
    if (FP.thumbs.get(key) === made) FP.thumbs.delete(key);
    return null;
  });
  fpThumbKeep(key, made);
  return made;
}

function fpLoad(card) {
  if (card.dataset.loaded) return;
  card.dataset.loaded = '1';
  if (FP.observer) FP.observer.unobserve(card);
  fpFill(card);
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
    FP.ui.name.value = fpStem(FP.shown[index].name);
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
  const fresh = !glow.classList.contains('shown');
  if (instant || fresh) glow.classList.add('jump');
  glow.style.transform = `translate(${card.offsetLeft}px, ${card.offsetTop}px)`;
  glow.style.width = `${card.offsetWidth}px`;
  glow.style.height = `${card.offsetHeight}px`;
  glow.classList.toggle('picked', FP.picked.has(card.item));
  if (glow.classList.contains('jump')) {
    void glow.offsetWidth;
    glow.classList.remove('jump');
  }
  glow.classList.add('shown');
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
  if (!item) fpPreviewText(ui, { title: FP.listing ? FP.listing.name : '', facts: fpCounts(FP.shown) });
  else if (item.dir) fpPreviewText(ui, { title: item.name, facts: ['Folder', fpDate(item.modified)] });
  else {
    big.classList.add('loading');
    big.append(fpGlyph(item));
    fpThumb(item, 900).then((made) => {
      if (ui.preview.dataset.path !== sign) return;
      fpPaint(big, made, true);
    });
    fpPreviewText(ui, { title: item.name, facts: [fpKindLabel(item), item.w ? `${item.w} × ${item.h}` : '', fpSize(item.size), fpDate(item.modified)] });
  }
  fpPreviewSwap(ui, item && !item.dir ? big : null);
}

function fpCounts(list) {
  const folders = list.filter((entry) => entry.dir).length;
  const files = list.length - folders;
  return [folders ? `${folders} ${folders === 1 ? 'folder' : 'folders'}` : '', files ? `${files} ${files === 1 ? 'file' : 'files'}` : ''];
}

function fpPreviewText(ui, { title = '', doc = false, file = '', facts = [] }) {
  ui.pname.textContent = title;
  ui.pname.classList.toggle('doc', doc);
  const lines = [];
  if (file) lines.push(h('div', { class: 'fp-pfile', text: file }));
  const shown = facts.filter(Boolean);
  if (shown.length) lines.push(h('div', { class: 'fp-pfacts', text: shown.join(' · ') }));
  ui.pmeta.replaceChildren(...lines);
}

function fpPreviewSwap(ui, big) {
  ui.preview.classList.toggle('fp-plain', !big);
  const old = ui.big.firstChild;
  if (big) ui.big.append(big);
  if (old) {
    old.classList.add('out');
    if (fpCalm() || !old.animate) old.remove();
    else old.animate([{ opacity: 1 }, { opacity: 0, transform: 'scale(0.98)' }], { duration: 160, easing: 'ease-in', fill: 'forwards' }).finished.then(() => old.remove(), () => old.remove());
  }
  if (big && !fpCalm() && big.animate) big.animate([{ opacity: 0, transform: 'scale(1.02)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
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
    ui.go.classList.toggle('danger', FP.confirm);
    ui.go.classList.toggle('cta', !FP.confirm);
    return;
  }
  const chosen = fpChosen();
  ui.go.disabled = !chosen.length;
  ui.go.textContent = chosen.length > 1 ? `${o.verb} ${chosen.length}` : o.verb;
}

function fpOpenItem(item) {
  if (!item) return;
  if (item.dir) {
    fpGo(item.path, null, false, FP.cards.find((card) => card.item === item));
    return;
  }
  if (FP.opts.mode === 'save') {
    FP.ui.name.value = item.name;
    fpChoose();
    return;
  }
  if (fpUsable(item)) fpFinish(FP.opts.multiple && FP.picked.size > 1 && fpPicked(item) ? fpChosen() : [item]);
}

function fpChoose() {
  const o = FP.opts;
  if (o.mode === 'folder') {
    if (FP.here) fpFinish([{ path: FP.here, name: FP.listing ? FP.listing.name : FP.here, dir: true }]);
    return;
  }
  if (o.mode === 'save') {
    if (fpPathLike(FP.ui.name.value)) {
      fpPathOpen(FP, FP.ui.name.value.trim());
      FP.typing.named = true;
      fpPathGo(FP, FP.ui.path.value);
      return;
    }
    let name = FP.ui.name.value.trim().replace(/[\\/:*?"<>|]+/g, '');
    if (!name || !FP.here) return;
    if (o.ext && fpExt(name) !== o.ext.toLowerCase()) name = `${name}.${o.ext}`;
    const exists = FP.items.some((item) => !item.dir && item.name.toLowerCase() === name.toLowerCase());
    if (!exists && !FP.confirm) {
      const resolve = FP.resolve;
      const path = fpJoin(FP.here, name);
      api('/api/browse', { path, taken: true })
        .catch(() => ({}))
        .then((answer) => {
          if (FP.resolve !== resolve || fpJoin(FP.here, name) !== path) return;
          if (answer && answer.taken) {
            FP.confirm = true;
            fpPaintGo();
          } else fpFinish([{ path, name }]);
        });
      return;
    }
    if (exists && !FP.confirm) {
      const index = FP.shown.findIndex((item) => !item.dir && item.name.toLowerCase() === name.toLowerCase());
      if (index >= 0) {
        fpFocus(index, { scroll: true });
        const card = FP.cards[index];
        if (card && !fpCalm() && card.animate) card.animate([{ scale: 1 }, { scale: 1.04 }, { scale: 1 }], { duration: 420, easing: 'cubic-bezier(0.34, 1.4, 0.64, 1)' });
      }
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
    if (item && item.dir) fpGo(item.path, null, false, FP.cards[FP.focus]);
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
    if (folder) entries = [{ path: folder, name: fpNameOf(folder) || folder, dir: true }];
  } else if (o.mode === 'save') {
    if (!native || !native.choose_save) return;
    const target = await native.choose_save(FP.ui.name.value.trim() || o.name, FP.here || '', o.ext || 'pdf');
    if (target) entries = [{ path: target, name: fpNameOf(target) }];
  } else if (native && native.choose_open) {
    const patterns = o.accept ? [...o.accept].map((ext) => `.${ext}`).join(' ') : '';
    const paths = (await native.choose_open(patterns, o.multiple)) || [];
    entries = paths.map((path) => ({ path, name: fpNameOf(path) }));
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
      fpNote(FP.ui, "Can't use that file here");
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

function fpDropKey(event, sheet) {
  const drop = event.target && event.target.closest && event.target.closest('.drop');
  if (!drop || !sheet.contains(drop) || !['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(event.key)) return false;
  event.preventDefault();
  drop.click();
  return true;
}

function fpKeys(event) {
  if (!FP.node) return;
  if (typeof openMenu !== 'undefined' && openMenu) return;
  const ui = FP.ui;
  const target = event.target;
  if (target === ui.path || (target && target.classList && target.classList.contains('fv-rename'))) return;
  event.stopPropagation();
  const typing = target && target.matches && target.matches('input, textarea');
  const key = event.key;
  if (fpDropKey(event, ui.sheet)) return;
  if (!FP.node.contains(target) && key !== 'Escape') ui.grid.focus({ preventScroll: true });
  if (target === ui.name && key === 'Enter') {
    event.preventDefault();
    fpChoose();
    return;
  }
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
  if (fpSearchKey(event)) {
    event.preventDefault();
    ui.search.focus();
    ui.search.select();
    return;
  }
  if (fpRefreshKey(event)) {
    event.preventDefault();
    fpRefresh(true);
    return;
  }
  if ((event.ctrlKey || event.metaKey) && !event.altKey && key.toLowerCase() === 'n') {
    event.preventDefault();
    if (event.shiftKey && !event.repeat) fpNewFolder();
    return;
  }
  if (fpPathCall(FP, event)) return;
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
      else if (FP.shown[FP.focus] && FP.shown[FP.focus].dir) fpGo(FP.shown[FP.focus].path, null, false, FP.cards[FP.focus]);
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
  if (key === ' ' && !(FP.typed && performance.now() - FP.typedAt < 700)) {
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
  if (fpPathStart(FP, event)) return;
  if (key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
    if (key === ' ') event.preventDefault();
    const now = performance.now();
    FP.typed = now - FP.typedAt < 700 ? FP.typed + key.toLowerCase() : key.toLowerCase();
    FP.typedAt = now;
    const start = FP.typed.length > 1 ? Math.max(0, FP.focus) : FP.focus + 1;
    const order = [...FP.shown.slice(start), ...FP.shown.slice(0, start)];
    const hit = order.find((item) => fpReachable(item) && item.name.toLowerCase().startsWith(FP.typed));
    if (hit) fpFocus(FP.shown.indexOf(hit), { select: true });
  }
}

window.addEventListener('mousedown', fpSideButtons, true);
window.addEventListener('mouseup', fpSideButtons, true);
window.addEventListener('focus', () => fpRefresh());

window.addEventListener('resize', () => {
  if (!FP.node) return;
  fpGlow(true);
  if (FP.listing) fpCrumbs(FP.listing);
});
