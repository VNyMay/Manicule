const HOME = { loading: false, timer: 0, count: 0, counting: false };

const HOME_MODES = {
  think: { label: 'Think', icon: 'tkThink' },
  write: { label: 'Write', icon: 'paragraph' },
  shape: { label: 'Shape', icon: 'mdShape' },
  proof: { label: 'Proof', icon: 'mdProof' },
};

const HOME_DESK = { height: 330, sheet: 382, line: 196 };

function homeGreeting(hour = new Date().getHours()) {
  if (hour < 5 || hour >= 18) return 'Good evening.';
  if (hour < 12) return 'Good morning.';
  return 'Good afternoon.';
}

function homeHelloNext() {
  const now = new Date();
  const next = new Date(now);
  const hour = [5, 12, 18].find((mark) => mark > now.getHours());
  if (hour === undefined) next.setDate(next.getDate() + 1);
  next.setHours(hour === undefined ? 5 : hour, 0, 1, 0);
  setTimeout(
    () => {
      homeHello();
      homeHelloNext();
    },
    Math.min(next - now, 3600000),
  );
}

function homeHello() {
  const box = document.getElementById('homeHello');
  if (!box) return;
  const hello = homeGreeting();
  if (box.getAttribute('aria-label') === hello && box.firstChild) return;
  const word = hello.replace(/^Good |\.$/g, '');
  const shown = box.firstChild && document.documentElement.classList.contains('home') && !motionCalm();
  box.innerHTML = `Good <i>${word}</i>.`;
  box.setAttribute('aria-label', hello);
  if (shown) box.querySelector('i').animate([{ opacity: 0, translate: '0 0.18em' }, { opacity: 1, translate: '0 0' }], { duration: 420, easing: MOTION_EASE });
}

function homeClock(date) {
  return date.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
}

function homeDay(seconds) {
  const date = new Date(seconds * 1000);
  const start = new Date();
  start.setHours(0, 0, 0, 0);
  const days = Math.floor((start - date) / 86400000) + 1;
  if (date >= start) return { word: 'today', short: 'Today', date };
  if (days === 1) return { word: 'yesterday', short: 'Yesterday', date };
  if (days < 7) return { word: date.toLocaleDateString([], { weekday: 'long' }), short: date.toLocaleDateString([], { weekday: 'short' }), date };
  const day = date.toLocaleDateString([], { month: 'short', day: 'numeric' });
  return { word: day, short: day, date };
}

function homeEdited(seconds) {
  if (!seconds) return '';
  const when = homeDay(seconds);
  return `Edited ${when.word}, ${homeClock(when.date)}`;
}

function homeName(state, path) {
  const info = essayInfo(state, path);
  return info.title || (path.split(/[\\/]/).pop() || '').replace(/\.(txt|pdf)$/i, '');
}

function homeWhere(path) {
  const all = typeof flowWhereAll === 'function' ? flowWhereAll() : {};
  return all[path] || {};
}

function homeFacts(state, path) {
  const info = essayInfo(state, path);
  const peek = peekRead(path);
  return { info, words: Number(peek.words) || 0, limit: Number(peek.limit) || Number(info.limit) || 0, subject: info.subject || '' };
}

function homeMode(path) {
  const saved = typeof thinkModes === 'function' ? thinkModes()[path] : null;
  return HOME_MODES[saved] ? saved : 'write';
}

function homeSheet(info, where) {
  const paper = where.paper && where.paper.url ? where.paper : null;
  const sheet = h('div', { class: 'home-sheet front' });
  let line = null;
  if (paper) {
    sheet.append(h('img', { src: paper.url, alt: '', draggable: 'false' }));
    (paper.marks || []).forEach(([x, y, w, hgt]) => {
      sheet.append(h('i', { class: 'home-mark', style: `left:${(x * 100).toFixed(2)}%;top:${(y * 100).toFixed(2)}%;width:${(w * 100).toFixed(2)}%;height:${(hgt * 100).toFixed(2)}%` }));
    });
    line = Math.max(0.04, Math.min(0.96, Number(paper.y) || 0.5));
  } else if (where.peek && (where.peek.paras || []).length) {
    sheet.classList.add('text');
    if (where.peek.head) sheet.append(h('h4', { text: where.peek.head }));
    where.peek.paras.forEach((text) => sheet.append(h('p', { text })));
  } else if (info.thumb) {
    sheet.append(h('img', { src: info.thumb, alt: '', draggable: 'false' }));
  } else {
    sheet.classList.add('blank');
  }
  return { sheet, line };
}

function homeDesk(path, info, where) {
  const { sheet, line } = homeSheet(info, where);
  sheet.dataset.path = path;
  const lineY = line === null ? null : line * HOME_DESK.sheet;
  const top = lineY === null ? 34 : Math.round(Math.max(HOME_DESK.height - HOME_DESK.sheet - 6, Math.min(34, HOME_DESK.line - lineY)));
  const desk = h('div', { class: 'home-desk', style: `--top:${top}px` }, h('div', { class: 'home-sheet back' }), sheet);
  if (lineY !== null) desk.append(h('img', { class: 'home-hand', src: 'hand.png', alt: '', draggable: 'false', style: `top:${Math.round(top + lineY)}px` }));
  desk.addEventListener('click', homeContinue);
  return desk;
}

function homeQuote(peek) {
  const text = `${peek.cut ? '…' : ''}${peek.line}`;
  const words = text.split(' ');
  let tail = '';
  while (words.length > 1 && (tail.length < 22 || words.length > 14)) tail = `${words.pop()}${tail ? ` ${tail}` : ''}`;
  const head = words.join(' ');
  return h('q', {}, head ? `${head} ` : '', h('b', { text: tail || text }), h('i', { class: 'home-caret' }));
}

function homeContinue() {
  const hero = document.querySelector('#homeHero:not([hidden])');
  const path = hero && hero.dataset.path;
  if (!path) return;
  const go = hero.querySelector('.home-go');
  if (typeof FEEL !== 'undefined' && go) {
    FEEL.anchor = go;
    FEEL.anchorAt = performance.now();
  }
  HOME.pointing = path;
  hero.classList.add('home-going');
  openPath(path);
}

function homeHero(state, path) {
  const box = $('#homeHero');
  const { info, words, limit } = homeFacts(state, path);
  const where = homeWhere(path);
  const peek = where.peek && where.peek.line ? where.peek : null;
  const mode = HOME_MODES[homeMode(path)];
  box.dataset.path = path;
  box.classList.remove('home-going');
  const desk = homeDesk(path, info, where);
  const go = h('button', { type: 'button', class: 'home-go', html: '<span>Continue writing</span><kbd>Enter</kbd>' });
  go.addEventListener('click', homeContinue);
  const goal = limit
    ? h(
        'div',
        { class: 'home-prog', style: `--share:${Math.min(1, words / limit).toFixed(3)}` },
        h('div', { class: 'home-prog-track' }, h('i')),
        h('p', { html: `<b>${words.toLocaleString()}</b> of ${limit.toLocaleString()} words` }),
      )
    : null;
  box.replaceChildren(
    desk,
    h(
      'div',
      { class: 'home-info' },
      h('div', { class: 'home-kick' }, h('span', { class: 'home-chip', html: `${icon(mode.icon, 15)}<span>${mode.label}</span>` }), h('span', { class: 'sheet-where', title: path, text: homeEdited(info.modified) })),
      h('h2', { class: 'home-title', text: homeName(state, path) }),
      peek ? h('div', { class: 'home-last' }, h('span', { text: 'where you stopped' }), homeQuote(peek)) : null,
      h('div', { class: 'home-foot' }, go, goal),
    ),
  );
  box.hidden = false;
}

function homeCard(state, path, index) {
  const card = essayCard(state, path, index);
  card.classList.add('home-card');
  card.addEventListener('click', () => openPath(path));
  return card;
}

async function homeStarters() {
  if (typeof GALLERY !== 'undefined' && GALLERY.items) return GALLERY.items;
  if (HOME.loading) return null;
  HOME.loading = true;
  try {
    const items = (await api('/api/starters')).items || [];
    if (typeof GALLERY !== 'undefined') GALLERY.items = items;
    return items;
  } catch (error) {
    return [];
  } finally {
    HOME.loading = false;
  }
}

const HOME_ICONS = { worksheet: 'checklist', letter: 'file', 'research-paper': 'sources', 'extended-essay': 'bibliography', 'tok-essay': 'quote', 'lab-report': 'flask', 'science-ia': 'flask', 'history-ia': 'bibliography', report: 'newFile', essay: 'paragraph' };

function homeTile(label, iconName, run, extra = {}) {
  const tile = h('button', { type: 'button', class: 'home-tile', ...extra }, h('span', { class: 'home-tile-icon', html: icon(iconName, 18) }), h('span', { class: 'home-tile-name', text: label }));
  tile.addEventListener('click', run);
  return tile;
}

function homeTiles(first) {
  const box = $('#startTiles');
  const items = typeof GALLERY !== 'undefined' && GALLERY.items ? GALLERY.items : [];
  const lone = first || $('#recentBox').hidden;
  const picked = whoStarters(items).slice(0, lone && !first ? 2 : 3);
  const blank = homeTile('Blank', 'plus', () => createFrom({ id: '', name: 'Blank' }), { 'data-template': '' });
  const starters = picked.map((item) => homeTile(item.name, HOME_ICONS[item.id] || 'newFile', () => createFrom(item), { 'data-template': item.id }));
  const more = $('#newEssay');
  more.className = 'home-tile more';
  more.innerHTML = `<span class="home-tile-icon">${icon('columns', 18)}</span><span class="home-tile-name">All templates</span>`;
  const open = $('#openEssay');
  open.className = 'home-tile';
  open.innerHTML = `<span class="home-tile-icon">${icon('folder', 18)}</span><span class="home-tile-name">Open a file</span>`;
  box.replaceChildren(blank, ...starters, ...(lone ? [open] : []), more);
  if (!lone) document.getElementById('homeKeep').append(open);
  [...box.children].forEach((tile, index) => tile.style.setProperty('--i', index));
}

function homeCount(recent) {
  const link = $('#homeAll');
  link.innerHTML = `<span>Show all ${HOME.count || recent.length}</span>${icon('arrow', 16)}`;
  if (HOME.counting) return;
  HOME.counting = true;
  api('/api/library')
    .then((answer) => {
      HOME.count = (answer.items || []).length;
      if (link.isConnected) link.innerHTML = `<span>Show all ${HOME.count}</span>${icon('arrow', 16)}`;
    })
    .catch(() => {})
    .finally(() => {
      HOME.counting = false;
    });
}

function homeRender(state) {
  const start = $('#start');
  const recent = state.recent || [];
  const first = !recent.length;
  homeHello();
  start.classList.toggle('home-first', first);
  if (first) {
    $('#homeHero').hidden = true;
    $('#homeHero').replaceChildren();
  } else homeHero(state, recent[0]);
  const rest = recent.slice(1, 6);
  $('#recentBox').hidden = first || !rest.length;
  document.querySelector('#recentBox .recent-title').textContent = 'Recent';
  $('#recent').classList.remove('as-list');
  $('#recent').replaceChildren(...rest.map((path, index) => homeCard(state, path, index)));
  bindTilt($('#recent'), 'button.sheet', [8, 7]);
  bindTilt($('#homeHero'), '.home-desk', [4, 3]);
  let opener = $('#homeOpen');
  if (!opener) {
    opener = h('button', { type: 'button', id: 'homeOpen', class: 'home-all-link home-open-link', html: `${icon('folder', 16)}<span>Open</span>` });
    $('#homeAll').before(opener);
    opener.onclick = () => $('#openEssay').click();
  }
  opener.hidden = first;
  const all = $('#homeAll');
  all.hidden = first;
  all.onclick = async () => {
    if (!S.library) S.library = (await api('/api/library')).items || [];
    S.showAll = true;
    homeSwap(() => showStart(state));
  };
  if (!first) homeCount(recent);
  $('#homeSample').hidden = !first;
  homeTiles(first);
  if (!(typeof GALLERY !== 'undefined' && GALLERY.items))
    homeStarters().then((items) => {
      if (items && document.documentElement.classList.contains('home') && !start.classList.contains('home-all')) homeTiles(start.classList.contains('home-first'));
    });
  if (S.homeFresh) {
    start.classList.remove('home-in');
    void start.offsetWidth;
    start.classList.add('home-in');
    clearTimeout(HOME.timer);
    HOME.timer = setTimeout(() => start.classList.remove('home-in'), 1800);
  }
}

async function homeCapture() {
  try {
    if (!S.path || typeof FLOW === 'undefined' || !FLOW.on || !FLOW.editor || !FLOW.marks || document.documentElement.classList.contains('home')) return;
    if (document.documentElement.classList.contains('think-mode') || document.documentElement.classList.contains('proof-open') || document.documentElement.classList.contains('shape-open')) return;
    const view = FLOW.editor.view;
    const pos = view.state.selection.from;
    const caret = view.coordsAtPos(pos);
    const middle = (caret.top + caret.bottom) / 2;
    const sheet = [...FLOW.marks.children].find((item) => {
      const rect = item.getBoundingClientRect();
      return middle >= rect.top && middle < rect.bottom;
    });
    if (!sheet || sheet.dataset.page === undefined) return;
    const box = sheet.getBoundingClientRect();
    const peek = typeof flowPeekAt === 'function' ? flowPeekAt(pos) : null;
    const $pos = view.state.doc.resolve(pos);
    const from = peek && peek.line && $pos.depth ? Math.max($pos.start(1), pos - peek.line.length) : pos;
    const marks = [];
    if (from < pos) {
      const a = view.domAtPos(from);
      const b = view.domAtPos(pos);
      const range = document.createRange();
      range.setStart(a.node, a.offset);
      range.setEnd(b.node, b.offset);
      [...range.getClientRects()]
        .filter((rect) => rect.width > 2 && rect.top >= box.top && rect.bottom <= box.bottom)
        .slice(-4)
        .forEach((rect) => marks.push([(rect.left - box.left) / box.width, (rect.top - box.top) / box.height, rect.width / box.width, rect.height / box.height].map((value) => Number(value.toFixed(4)))));
    }
    const path = S.path;
    const y = Number(((middle - box.top) / box.height).toFixed(4));
    let late = false;
    const save = (shot) => {
      if (!shot || !shot.url) return;
      const all = flowWhereAll();
      const where = all[path] || {};
      delete all[path];
      all[path] = { ...where, pos, peek: peek || where.peek, paper: { url: shot.url, marks, y } };
      localStorage.setItem('studio.where', JSON.stringify(all));
      if (late) homeRefresh(path);
    };
    const asked = api('/api/peek_page', { page: Number(sheet.dataset.page) }).catch(() => null);
    const shot = await Promise.race([asked, new Promise((done) => setTimeout(() => done(null), 160))]);
    if (shot) return save(shot);
    late = true;
    asked.then(save);
  } catch (error) {
    return;
  }
}

function homeRefresh(path) {
  const hero = document.getElementById('homeHero');
  const where = homeWhere(path);
  if (!hero || hero.hidden || hero.dataset.path !== path || !document.documentElement.classList.contains('home') || !where.paper) return;
  const image = new Image();
  image.onload = () => {
    const old = hero.querySelector('.home-desk');
    if (!old || hero.dataset.path !== path) return;
    const desk = homeDesk(path, essayInfo(S.startState || {}, path), where);
    desk.classList.add('quiet');
    old.replaceWith(desk);
  };
  image.src = where.paper.url;
}

function homePoint() {
  const path = HOME.pointing;
  HOME.pointing = null;
  if (!path || typeof FLOW === 'undefined' || !FLOW.editor || S.path !== path || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const began = performance.now();
  const moving = () => {
    const scroll = $('#scroll');
    return scroll && (scroll.classList.contains('feel-flying') || scroll.getAnimations().some((anim) => anim.playState === 'running' || anim.playState === 'paused'));
  };
  const place = () => {
    if (moving() && performance.now() - began < 2400) {
      requestAnimationFrame(place);
      return;
    }
    try {
      if (S.path !== path || document.documentElement.classList.contains('home')) return;
      const at = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from);
      const scroll = $('#scroll').getBoundingClientRect();
      if (at.top < scroll.top || at.bottom > scroll.bottom) return;
      const line = FLOW.editor.view.dom.getBoundingClientRect();
      const hand = h('img', { class: 'home-point', src: 'hand.png', alt: '', 'aria-hidden': 'true' });
      hand.style.left = `${Math.max(8, line.left - 92)}px`;
      const mid = (at.top + at.bottom) / 2;
      hand.style.top = `${mid}px`;
      hand.style.animation = 'none';
      hand.style.visibility = 'hidden';
      document.body.append(hand);
      const box = hand.getBoundingClientRect();
      hand.style.top = `${mid + (mid - (box.top + box.height * 0.08))}px`;
      hand.style.animation = '';
      hand.style.visibility = '';
      hand.addEventListener('animationend', () => hand.remove());
      setTimeout(() => hand.remove(), 2600);
    } catch (error) {
      return;
    }
  };
  setTimeout(place, 420);
}

function homeKeys(event) {
  if (event.key !== 'Enter' || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
  const root = document.documentElement;
  if (!root.classList.contains('home') || $('#start').classList.contains('home-all')) return;
  const target = event.target;
  if (target && target.closest && target.closest('input, textarea, select, button, [contenteditable="true"], .menu, .fmenu')) return;
  if (document.querySelector('.cmd-back:not(.leaving), .keys-back:not(.leaving), #helpSheet:not(.leaving), #storageSheet:not(.leaving), .welcome:not(.leaving), #gallery:not([hidden]), #appearance:not([hidden]), .menu:not(.leaving)')) return;
  if (!document.querySelector('#homeHero:not([hidden])')) return;
  event.preventDefault();
  homeContinue();
}

function homeInit() {
  layer(() => document.documentElement.classList.contains('home') && $('#start').classList.contains('home-all') && !S.recentPick, () => {
    S.showAll = false;
    if (S.startState) homeSwap(() => showStart(S.startState));
  });
  layer(() => document.documentElement.classList.contains('home') && Boolean(S.recentPick), () => {
    S.recentPick = null;
    if (S.startState) showStart(S.startState);
  });
  $('#homeSample').onclick = () => typeof openSample === 'function' && openSample();
  homeHelloNext();
  window.addEventListener('focus', homeHello);
  document.addEventListener('visibilitychange', homeHello);
  window.addEventListener('keydown', homeKeys);
  const baseHome = goHome;
  goHome = async function () {
    await homeCapture();
    return baseHome.apply(this, arguments);
  };
  const baseLoad = load;
  load = function (state) {
    const result = baseLoad.apply(this, arguments);
    if (HOME.pointing && state && state.open) homePoint();
    return result;
  };
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', homeInit);
else homeInit();
