const CLASSIC = {
  tiles: 6,
  eager: 10,
  swap: null,
  owns: ['font', 'font-size', 'line-spacing', 'paragraph-spacing', 'paragraph-indent', 'justify', 'section-breaks', 'caption-style', 'heading-style', 'heading-numbers', 'heading-font', 'heading-size', 'heading-color', 'heading-align', 'heading-case', 'h2-size', 'h3-size'],
  design: { font: 'Calibri', 'font-size': '11', 'line-spacing': '1.25', 'paragraph-spacing': '9', margins: '25.4', 'heading-style': 'bold', 'heading-numbers': 'no', justify: 'no', 'section-breaks': 'no', cover: 'no', contents: 'no' },
};

function classicOn() {
  return UI.theme === 'classic';
}

function classicStore(name) {
  try {
    const all = JSON.parse(localStorage.getItem(name) || '{}');
    return all && typeof all === 'object' && !Array.isArray(all) ? all : {};
  } catch (error) {
    return {};
  }
}

function classicPut(name, path, value) {
  const all = classicStore(name);
  delete all[path];
  all[path] = value;
  const keys = Object.keys(all);
  keys.slice(0, Math.max(0, keys.length - 60)).forEach((key) => delete all[key]);
  try {
    localStorage.setItem(name, JSON.stringify(all));
  } catch (error) {
    localStorage.removeItem(name);
  }
}

function classicOpened() {
  return classicStore('studio.opened');
}

function classicMarkOpened(path) {
  if (path) classicPut('studio.opened', path, Date.now());
}

function classicWhen(ms) {
  const date = new Date(ms);
  const start = new Date();
  start.setHours(0, 0, 0, 0);
  if (date >= start) return date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
  if (start - date < 6 * 86400000) return date.toLocaleDateString([], { weekday: 'short', day: 'numeric', month: 'short' });
  return date.toLocaleDateString([], { day: 'numeric', month: 'short', year: 'numeric' });
}

function classicStamp(path, info) {
  const opened = classicOpened()[path] || (Number(peekRead(path).seen) || 0) * 1000;
  if (opened) return `Opened ${classicWhen(opened)}`;
  return info.modified ? `Edited ${classicWhen(info.modified * 1000)}` : '';
}

function classicTile(item) {
  const paper = h('span', { class: 'ch-paper' }, item.thumb ? h('img', { src: item.thumb, alt: '', draggable: 'false' }) : h('span', { class: 'ch-plus' }));
  const tile = h('button', { type: 'button', class: 'ch-tile', 'data-template': item.id, title: item.note || '' }, paper, h('span', { class: 'ch-tile-name', text: item.name }));
  tile.addEventListener('click', () => createFrom(item, tile));
  return tile;
}

function classicTiles() {
  const box = document.querySelector('#classicHome .ch-tiles');
  if (!box) return;
  const items = typeof GALLERY !== 'undefined' && GALLERY.items ? GALLERY.items : [];
  const picked = whoStarters(items).slice(0, CLASSIC.tiles);
  box.replaceChildren(classicTile({ id: '', name: 'Blank document' }), ...picked.map(classicTile));
}

function classicPick(card, path, state) {
  if (!S.recentPick) S.recentPick = new Set();
  if (S.recentPick.has(path)) S.recentPick.delete(path);
  else S.recentPick.add(path);
  card.classList.toggle('picked', S.recentPick.has(path));
  paintRecentBar(state);
}

function classicCard(state, path, index = 0) {
  const info = essayInfo(state, path);
  const name = info.title || (path.split(/[\\/]/).pop() || '').replace(/\.(txt|pdf)$/i, '');
  const thumb = h('span', { class: `ch-thumb${info.thumb ? '' : ' empty'}` }, info.thumb ? h('img', { src: info.thumb, alt: '', draggable: 'false', loading: index < CLASSIC.eager ? 'eager' : 'lazy' }) : null);
  const open = h('button', { type: 'button', class: 'ch-open', title: name, 'aria-label': name }, thumb);
  const when = h('span', { class: 'ch-when sheet-where', title: path, html: `${icon('file', 15)}<span></span>` });
  when.querySelector('span').textContent = classicStamp(path, info);
  const more = h('button', { type: 'button', class: 'ch-more round small', title: 'More', 'aria-label': 'More', html: icon('more', 18) });
  const card = h('div', { class: `ch-card${S.recentPick && S.recentPick.has(path) ? ' picked' : ''}`, 'data-path': path }, open, h('div', { class: 'ch-foot' }, h('span', { class: 'ch-name', text: name }), when, more));
  card.addEventListener('click', (event) => {
    if (event.target.closest('.ch-more, input')) return;
    if (S.recentPick || event.ctrlKey || event.shiftKey || event.metaKey) {
      classicPick(card, path, state);
      return;
    }
    if (typeof FEEL !== 'undefined') {
      FEEL.anchor = card;
      FEEL.anchorAt = performance.now();
    }
    homeOpenCard(card, path);
  });
  card.addEventListener('keydown', (event) => {
    if (event.key !== 'Delete' || S.recentPick || event.target.closest('input')) return;
    event.preventDefault();
    essayCardActions(card, path, state, true).find((item) => item.danger).run();
  });
  more.addEventListener('click', (event) => {
    event.stopPropagation();
    const items = essayCardActions(card, path, state, true);
    showMenu(more, items.map((item, at) => ({ value: String(at), label: item.label, rule: item.rule, danger: item.danger })), '', (value) => items[Number(value)].run());
  });
  return card;
}

function classicTools(state) {
  const order = localStorage.getItem('studio.recentSort') || 'opened';
  const names = { opened: 'Last opened', edited: 'Last edited', name: 'Name' };
  const list = localStorage.getItem('studio.recentView') === 'list';
  const sort = h('button', { type: 'button', class: 'pill quiet small ch-sort', html: `<span>${names[order]}</span>${icon('chevron', 14)}` });
  sort.addEventListener('click', () =>
    showMenu(sort, Object.entries(names).map(([value, label]) => ({ value, label })), order, (value) => {
      localStorage.setItem('studio.recentSort', value);
      flipKeyed('#classicHome .ch-card', 'data-path', () => showStart(state));
    }),
  );
  const view = h('button', { type: 'button', class: 'round', title: list ? 'Grid view' : 'List view', 'aria-label': list ? 'Grid view' : 'List view', html: icon(list ? 'columns' : 'list', 17) });
  view.addEventListener('click', () => {
    localStorage.setItem('studio.recentView', list ? 'grid' : 'list');
    flipKeyed('#classicHome .ch-card', 'data-path', () => showStart(state));
  });
  const files = h('button', { type: 'button', class: 'round', title: 'Files (Ctrl+O)', 'aria-label': 'Files', html: icon('folder', 17) });
  files.addEventListener('click', () => typeof openFiles === 'function' && openFiles({ from: files }));
  return h('div', { class: 'ch-tools' }, sort, view, files);
}

function classicGrid(state, paths, empty) {
  return paths.length ? h('div', { class: 'ch-grid' }, ...paths.map((path, index) => classicCard(state, path, index))) : h('div', { class: 'ch-empty', text: empty });
}

function classicHome(state) {
  const start = document.getElementById('start');
  if (!start || !state) return;
  let box = document.getElementById('classicHome');
  if (!box) {
    box = h('div', { id: 'classicHome' });
    start.prepend(box);
  }
  if (!classicOn()) {
    box.replaceChildren();
    return;
  }
  const paths = S.shownRecent || state.recent || [];
  const list = localStorage.getItem('studio.recentView') === 'list';
  if (start.classList.contains('home-all')) {
    box.replaceChildren(h('section', { class: `ch-recent ch-found${list ? ' ch-list' : ''}`, 'aria-label': 'Documents' }, h('div', { class: 'ch-wrap' }, classicGrid(state, paths, S.recentQuery ? 'No documents match' : 'No documents yet'))));
    return;
  }
  const all = h('button', { type: 'button', class: 'pill quiet small ch-all', html: `<span>All templates</span>${icon('chevron', 14)}` });
  all.addEventListener('click', () => openGallery());
  const band = h(
    'section',
    { class: 'ch-band', 'aria-label': 'Start a new document' },
    h('div', { class: 'ch-wrap' }, h('div', { class: 'ch-head' }, h('h2', { text: 'Start a new document' }), all), h('div', { class: 'ch-tiles' })),
  );
  const every = h('button', { type: 'button', class: 'pill quiet small ch-every', html: `<span>All documents</span>${icon('arrow', 15)}` });
  every.addEventListener('click', async () => {
    if (!(await homeLibrary())) return;
    S.showAll = true;
    homeSwap(() => showStart(state));
  });
  const recent = h(
    'section',
    { class: `ch-recent${list ? ' ch-list' : ''}`, 'aria-label': 'Recent documents' },
    h('div', { class: 'ch-wrap' }, h('div', { class: 'ch-head' }, h('h2', { text: 'Recent documents' }), classicTools(state)), classicGrid(state, paths, 'No documents yet'), paths.length ? h('div', { class: 'ch-every-row' }, every) : null),
  );
  box.replaceChildren(band, recent);
  classicTiles();
  if (!(typeof GALLERY !== 'undefined' && GALLERY.items))
    homeStarters().then((items) => {
      if (items && classicOn() && box.isConnected && !start.classList.contains('home-all')) classicTiles();
    });
}

function classicArrow(event) {
  if (!classicOn() || !['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(event.key)) return;
  const root = document.documentElement;
  if (!root.classList.contains('home') || document.getElementById('start').classList.contains('home-all') || document.querySelector(HOME_COVERS)) return;
  if (event.target && event.target.closest && event.target.closest('input, textarea, select, [contenteditable="true"], .menu, .fmenu')) return;
  const items = [...document.querySelectorAll('#classicHome .ch-tile, #classicHome .ch-open')].filter((item) => item.getClientRects().length);
  if (!items.length) return;
  const at = items.indexOf(document.activeElement);
  let next = items[0];
  if (at >= 0 && (event.key === 'ArrowUp' || event.key === 'ArrowDown')) next = galleryBelow(items, items[at], event.key === 'ArrowDown');
  else if (at >= 0) next = items[Math.max(0, Math.min(items.length - 1, at + (event.key === 'ArrowRight' ? 1 : -1)))];
  event.preventDefault();
  next.focus({ preventScroll: true });
  next.scrollIntoView({ block: 'nearest', inline: 'nearest' });
}

async function classicNew(state) {
  if (!classicOn() || !state || !state.open || typeof state.source !== 'string') return state;
  const lines = state.source.split('\n');
  const end = lines.findIndex((line) => line.trim() === '---');
  if (end < 0 || lines.slice(0, end).some((line) => /^look\s*:/i.test(line))) return state;
  lines.splice(end, 0, 'look: classic');
  const source = lines.join('\n');
  try {
    const answer = await api('/api/save', { source, keep: keepVersions(), stamp: saveStamp(), path: state.path });
    if (!answer || answer.error || answer.conflict) return state;
  } catch (error) {
    return state;
  }
  return { ...state, source };
}

function classicLook() {
  return String(headerValue('look') || '').trim().toLowerCase();
}

function classicOwn(key) {
  if (!S.front) return '';
  const all = lines();
  const pattern = new RegExp(`^${key}\\s*:\\s*(.*)$`, 'i');
  for (let i = S.front[0] - 1; i <= S.front[1] - 1; i += 1) {
    const match = (all[i] || '').match(pattern);
    if (match) return match[1].trim();
  }
  return '';
}

function classicBack() {
  const back = classicStore('studio.designBack')[S.path || S.name];
  const keys = back && back.keys && typeof back.keys === 'object' ? back.keys : {};
  return { look: back && typeof back.look === 'string' && back.look.toLowerCase() !== 'classic' ? back.look : '', keys };
}

function classicDesignLabel() {
  if (classicLook() !== 'classic') return 'Classic design';
  return `${{ document: 'Document', compact: 'Compact' }[classicBack().look.trim().toLowerCase()] || 'Standard'} design`;
}

function classicDesign() {
  if (!S.name) return;
  commitHistory();
  if (classicLook() === 'classic') {
    const back = classicBack();
    setHeader('look', back.look);
    CLASSIC.owns.forEach((key) => {
      if (typeof back.keys[key] === 'string' && back.keys[key] && !classicOwn(key)) setHeader(key, back.keys[key]);
    });
  } else {
    const keys = {};
    CLASSIC.owns.forEach((key) => {
      const value = classicOwn(key);
      if (!value) return;
      keys[key] = value;
      setHeader(key, '');
    });
    classicPut('studio.designBack', S.path || S.name, { look: classicOwn('look'), keys });
    setHeader('look', 'classic');
  }
  commitHistory();
}

function classicReady(root) {
  const shown = root ? [...root.querySelectorAll('img')].filter((img) => img.loading !== 'lazy' && !(img.complete && img.naturalWidth)) : [];
  return Promise.all(shown.map((img) => img.decode().catch(() => null)));
}

function classicSwap(start, apply) {
  const lite = typeof tierLite === 'function' && tierLite();
  const fades = [...start.children].filter((part) => part.getClientRects().length).map((part) => part.animate([{ opacity: 1 }, { opacity: 0 }], { duration: lite ? 110 : 150, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' }));
  if (classicOn()) classicHome(S.startState);
  const ready = classicReady(classicOn() ? document.getElementById('classicHome') : start.querySelector('.hero'));
  let done = false;
  const finish = () => {
    if (done) return;
    done = true;
    CLASSIC.swap = null;
    start.classList.add('theme-swap');
    apply();
    if (!classicOn()) classicHome(S.startState);
    fades.forEach((fade) => fade.cancel());
    setTimeout(() => {
      start.classList.remove('theme-swap');
      if (typeof homeEnter === 'function') homeEnter(start);
    }, lite ? 90 : 170);
  };
  CLASSIC.swap = finish;
  Promise.all([Promise.all(fades.map((fade) => fade.finished.catch(() => null))), Promise.race([ready, sleep(500)])]).then(finish);
}

function classicInit() {
  const baseStart = showStart;
  showStart = function (state) {
    const result = baseStart.apply(this, arguments);
    classicHome(state);
    return result;
  };
  if (typeof homeTiles === 'function') {
    const baseTiles = homeTiles;
    homeTiles = function () {
      const result = baseTiles.apply(this, arguments);
      if (classicOn()) classicTiles();
      return result;
    };
  }
  const baseLoad = load;
  load = function (state) {
    if (state && state.open) classicMarkOpened(state.path || state.name);
    const result = baseLoad.apply(this, arguments);
    if (state && state.open && String(S.settings.look || '').trim().toLowerCase() === 'classic') {
      S.settings = { ...CLASSIC.design, ...S.settings };
      if (typeof FLOW !== 'undefined' && FLOW.root && typeof flowStyle === 'function') flowStyle();
    }
    return result;
  };
  const baseAppearance = applyAppearance;
  applyAppearance = function () {
    if (CLASSIC.swap) CLASSIC.swap();
    const before = document.documentElement.dataset.theme;
    const start = document.getElementById('start');
    const home = document.documentElement.classList.contains('home') && start && !start.hidden && S.startState;
    const args = arguments;
    if (home && before && before !== UI.theme && (before === 'classic') !== classicOn() && !motionCalm()) {
      classicSwap(start, () => baseAppearance.apply(this, args));
      return;
    }
    const result = baseAppearance.apply(this, args);
    if (before !== UI.theme && home) classicHome(S.startState);
    return result;
  };
  document.addEventListener('keydown', classicArrow);
  const start = document.getElementById('start');
  if (document.documentElement.classList.contains('home') && start && !start.hidden && S.startState) classicHome(S.startState);
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', classicInit);
else classicInit();
