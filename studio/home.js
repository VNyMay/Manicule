const HOME = { loading: false, timer: 0, paths: null, counting: false, from: null };

const HOME_MODES = {
  think: { label: 'Think', icon: 'tkThink' },
  write: { label: 'Write', icon: 'paragraph' },
  shape: { label: 'Shape', icon: 'mdShape' },
  proof: { label: 'Proof', icon: 'mdProof' },
};

const HOME_DESK = { top: 6, sheet: 348 };

const HOME_COVERS = '.cmd-back:not(.leaving), .keys-back:not(.leaving), .welcome:not(.leaving), .tour, .help-view:not(.leaving), #gallery:not([hidden]), #appearance:not([hidden]), .menu:not(.leaving)';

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
    if (paper.pos === undefined || paper.pos === where.pos) {
      (paper.marks || []).forEach(([x, y, w, hgt]) => {
        sheet.append(h('i', { class: 'home-mark', style: `left:${(x * 100).toFixed(2)}%;top:${(y * 100).toFixed(2)}%;width:${(w * 100).toFixed(2)}%;height:${(hgt * 100).toFixed(2)}%` }));
      });
      line = Math.max(0.04, Math.min(0.96, Number(paper.y) || 0.5));
    }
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
  const desk = h('div', { class: 'home-desk' }, h('div', { class: 'home-sheet back' }), sheet);
  if (line !== null) desk.append(h('img', { class: 'home-hand', src: 'hand.png', alt: '', draggable: 'false', style: `top:${Math.round(HOME_DESK.top + line * HOME_DESK.sheet)}px` }));
  desk.addEventListener('click', homeContinue);
  return desk;
}

function homeToastClear() {
  const node = document.getElementById('toast');
  if (!node || node.hidden || node.classList.contains('bad') || !matchMedia('(pointer: coarse)').matches) return;
  clearTimeout(toast.timer);
  conceal(node);
}

function homeQuote(peek) {
  const text = `${peek.cut ? '…' : ''}${String(peek.line).replace(/\s+/g, ' ').trim()}`;
  const words = text.split(' ');
  let tail = '';
  while (words.length > 1 && (tail.length < 22 || words.length > 14)) tail = `${words.pop()}${tail ? ` ${tail}` : ''}`;
  const head = words.join(' ');
  return h('q', {}, head ? `${head} ` : '', h('b', { text: tail || text }), h('i', { class: 'home-caret' }));
}

function homeContinue() {
  const hero = document.querySelector('#homeHero:not([hidden])');
  if (!hero) return;
  if (hero.dataset.first) {
    homeBlank();
    return;
  }
  const path = hero.dataset.path;
  if (!path || hero.classList.contains('home-going')) return;
  const go = hero.querySelector('.home-go');
  if (typeof FEEL !== 'undefined' && go) {
    FEEL.anchor = go;
    FEEL.anchorAt = performance.now();
  }
  HOME.pointing = path;
  hero.classList.add('home-going');
  Promise.resolve(openPath(path)).catch(() => {
    hero.classList.remove('home-going');
    HOME.pointing = null;
    toast('Could not open the document', true);
  });
}

function homeBlank() {
  const hero = document.querySelector('#homeHero.first:not([hidden])');
  if (!hero || hero.classList.contains('home-going')) {
    createFrom({ id: '', name: 'Blank' });
    return;
  }
  hero.classList.add('home-going');
  Promise.resolve(createFrom({ id: '', name: 'Blank' }, hero)).finally(() => homeAfter(() => hero.classList.remove('home-going')));
}

function homeAfter(done) {
  let idle = 0;
  const wait = () => {
    const root = document.documentElement;
    const start = document.getElementById('start');
    if (root.classList.contains('home') || !start || start.hidden) {
      done();
      return;
    }
    const busy = start.classList.contains('feel-keep') || root.classList.contains('bar-hold') || start.getAnimations({ subtree: true }).some((run) => run.playState === 'running' && run.effect && run.effect.getComputedTiming().iterations !== Infinity);
    idle = busy ? 0 : idle + 1;
    if (idle > 20) {
      done();
      return;
    }
    requestAnimationFrame(wait);
  };
  wait();
}

function homeOpenCard(card, path) {
  if (card.classList.contains('opening')) return;
  const list = card.closest('#recent');
  card.classList.add('opening');
  if (list) list.classList.add('busy');
  Promise.resolve(openPath(path))
    .catch(() => toast('Could not open the document', true))
    .finally(() =>
      homeAfter(() => {
        card.classList.remove('opening');
        if (list) list.classList.remove('busy');
      }),
    );
}

function homeHero(state, path) {
  const box = $('#homeHero');
  const { info, words, limit } = homeFacts(state, path);
  const where = homeWhere(path);
  const peek = where.peek && where.peek.line ? where.peek : null;
  const mode = HOME_MODES[homeMode(path)];
  box.dataset.path = path;
  delete box.dataset.first;
  box.classList.remove('home-going', 'first');
  const desk = homeDesk(path, info, where);
  const go = h('button', { type: 'button', class: 'home-go pill cta tall', html: '<span>Continue writing</span><kbd>Enter</kbd>' });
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
      { class: 'home-info on-mat' },
      h('div', { class: 'home-kick' }, h('span', { class: 'home-chip', html: `${icon(mode.icon, 15)}<span>${mode.label}</span>` }), h('span', { class: 'sheet-where', title: path, text: homeEdited(info.modified) })),
      h('h2', { class: 'home-title', text: homeName(state, path) }),
      peek ? h('div', { class: 'home-last' }, homeQuote(peek)) : null,
      h('div', { class: 'home-foot' }, go, goal),
    ),
  );
  box.hidden = false;
}

function homeFirst() {
  const box = $('#homeHero');
  delete box.dataset.path;
  box.dataset.first = '1';
  box.classList.remove('home-going');
  box.classList.add('first');
  const desk = h('div', { class: 'home-desk' }, h('div', { class: 'home-sheet front blank' }, h('i', { class: 'home-caret' })));
  desk.addEventListener('click', homeBlank);
  const go = h('button', { type: 'button', class: 'home-go pill cta tall', html: '<span>Start writing</span><kbd>Enter</kbd>' });
  go.addEventListener('click', homeBlank);
  const sample = h('button', { type: 'button', id: 'homeSample', class: 'home-sample pill quiet', text: 'Open the sample' });
  sample.addEventListener('click', () => typeof openSample === 'function' && openSample());
  box.replaceChildren(desk, h('div', { class: 'home-info on-mat' }, h('div', { class: 'home-foot' }, go, sample)));
  box.hidden = false;
}

function homeCard(state, path, index) {
  const card = essayCard(state, path, index);
  card.classList.add('home-card');
  card.addEventListener('click', () => homeOpenCard(card, path));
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

async function homeLibrary() {
  if (S.library) return S.library;
  try {
    S.library = (await api('/api/library')).items || [];
  } catch (error) {
    toast('Could not list your documents', true);
  }
  return S.library;
}

function homeTile(item) {
  const page = h('span', { class: `home-tile-page${item.id ? '' : ' blank'}` }, item.thumb ? h('img', { src: item.thumb, alt: '', draggable: 'false' }) : null);
  const tile = h('button', { type: 'button', class: 'home-tile', 'data-template': item.id, title: item.note || '' }, page, h('span', { class: 'home-tile-name', text: item.name }));
  tile.addEventListener('click', () => createFrom(item));
  return tile;
}

function homeTiles() {
  const box = $('#startTiles');
  const items = typeof GALLERY !== 'undefined' && GALLERY.items ? GALLERY.items : [];
  const picked = whoStarters(items).slice(0, 4);
  const more = $('#newEssay');
  more.className = 'home-tile more pill quiet';
  more.innerHTML = `${icon('columns', 16)}<span>All templates</span>`;
  const open = $('#openEssay');
  open.className = 'home-tile more pill quiet';
  open.innerHTML = `${icon('folder', 16)}<span>Open a file</span>`;
  const ai = h('button', { type: 'button', id: 'aiStart', class: 'home-tile more pill quiet', html: `${icon('sparkle', 16)}<span>AI help</span>` });
  ai.addEventListener('click', () => typeof aiOpen === 'function' && aiOpen(ai));
  box.replaceChildren(homeTile({ id: '', name: 'Blank' }), ...picked.map(homeTile), h('div', { class: 'home-links' }, more, open, ai));
  [...box.children].forEach((tile, index) => tile.style.setProperty('--i', index));
}

function homePathKey(path) {
  return String(path || '').replace(/\//g, '\\').toLowerCase();
}

function homeCountDraw(recent) {
  const link = $('#homeAll');
  const shown = new Set(recent.slice(0, 6).map(homePathKey));
  const paths = recent.length ? [...new Set([...(HOME.paths || []), ...recent].map(homePathKey))] : [];
  const more = paths.some((path) => !shown.has(path));
  link.hidden = !more;
  link.innerHTML = more ? `<span>Show all ${paths.length}</span>${icon('arrow', 16)}` : '';
  $('#recentBox').hidden = recent.length < 2 && !more;
}

function homeCount(recent) {
  homeCountDraw(recent);
  if (HOME.counting) return;
  HOME.counting = true;
  api('/api/library')
    .then((answer) => {
      HOME.paths = (answer.items || []).map((item) => item.path);
      if ($('#homeAll').isConnected && document.documentElement.classList.contains('home') && !$('#start').classList.contains('home-all') && !S.recentQuery) homeCountDraw((S.startState && S.startState.recent) || recent);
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
  if (first) homeFirst();
  else homeHero(state, recent[0]);
  const rest = recent.slice(1, 6);
  document.querySelector('#recentBox .recent-title').textContent = rest.length ? 'Recent' : 'Your documents';
  $('#recent').classList.remove('as-list', 'busy');
  $('#recent').replaceChildren(...rest.map((path, index) => homeCard(state, path, index)));
  bindTilt($('#recent'), 'button.sheet', TILT.sheet);
  bindTilt($('#homeHero'), '.home-desk', TILT.desk);
  const all = $('#homeAll');
  all.hidden = true;
  all.onclick = async () => {
    if (!(await homeLibrary())) return;
    S.showAll = true;
    homeSwap(() => showStart(state));
  };
  homeCount(recent);
  homeTiles();
  if (!(typeof GALLERY !== 'undefined' && GALLERY.items))
    homeStarters().then((items) => {
      if (items && document.documentElement.classList.contains('home') && !start.classList.contains('home-all')) homeTiles();
    });
  if (S.homeFresh) {
    const from = HOME.from;
    HOME.from = null;
    start.classList.remove('home-in');
    void start.offsetWidth;
    start.classList.add('home-in');
    clearTimeout(HOME.timer);
    const timer = setTimeout(() => motionSettle(() => start.getAnimations({ subtree: true }), () => HOME.timer === timer && start.classList.remove('home-in')), 1800);
    HOME.timer = timer;
    if (from && !first && from.path === recent[0]) homeFly(from);
  }
}

function homeFly(from) {
  const sheet = document.querySelector('#homeHero:not([hidden]) .home-sheet.front');
  const image = sheet && sheet.querySelector('img');
  if (!image || motionCalm() || (typeof tierLite === 'function' && tierLite())) return;
  sheet.classList.add('flying');
  const to = sheet.getBoundingClientRect();
  if (!to.width || !from.width) {
    sheet.classList.remove('flying');
    return;
  }
  const ghost = h('img', { class: 'home-ghost', src: image.src, alt: '', 'aria-hidden': 'true', draggable: 'false' });
  ghost.style.cssText = `left:${to.left}px;top:${to.top}px;width:${to.width}px;height:${to.height}px`;
  document.documentElement.append(ghost);
  const scale = from.width / to.width;
  const land = () => {
    ghost.remove();
    sheet.classList.remove('flying');
  };
  const run = ghost.animate(
    [
      { transform: `translate(${from.left - to.left}px, ${from.top - to.top}px) scale(${scale})`, boxShadow: '0 0 0 1px rgb(0 0 0 / 0.04)' },
      { transform: 'none', boxShadow: '0 1px 2px rgb(0 0 0 / 0.18), 0 26px 50px -18px rgb(10 14 50 / 0.55)' },
    ],
    { duration: 640, easing: 'cubic-bezier(0.2, 0.85, 0.25, 1)' },
  );
  run.onfinish = land;
  run.oncancel = land;
  setTimeout(land, 1200);
}

async function homeCapture() {
  try {
    if (!S.path || typeof FLOW === 'undefined' || !FLOW.on || !FLOW.editor || !FLOW.marks || FLOW.placing || document.documentElement.classList.contains('home')) return;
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
    HOME.from = { path: S.path, left: box.left, top: box.top, width: box.width, height: box.height };
    const peek = typeof flowPeekAt === 'function' ? flowPeekAt(pos) : null;
    const $pos = view.state.doc.resolve(pos);
    const to = peek && $pos.depth ? Math.min($pos.end(1), pos + (peek.extra || 0)) : pos;
    const from = peek && peek.line && $pos.depth ? Math.max($pos.start(1), to - peek.line.length) : pos;
    const marks = [];
    if (from < to) {
      const a = view.domAtPos(from);
      const b = view.domAtPos(to);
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
      all[path] = { ...where, pos, peek: peek || where.peek, paper: { url: shot.url, marks, y, pos } };
      try {
        localStorage.setItem('studio.where', JSON.stringify(all));
      } catch (error) {
        return;
      }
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
  if (!path || typeof FLOW === 'undefined' || !FLOW.editor || S.path !== path || motionCalm()) return;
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

function homeArrow(event) {
  const items = [...document.querySelectorAll('#start .home-go, #start #recent button.sheet, #start #startTiles button')].filter((item) => item.getClientRects().length && !item.closest('[hidden]'));
  if (!items.length) return;
  const at = items.indexOf(document.activeElement);
  let next = items[0];
  if (at >= 0 && (event.key === 'ArrowUp' || event.key === 'ArrowDown')) next = galleryBelow(items, items[at], event.key === 'ArrowDown');
  else if (at >= 0) next = items[Math.max(0, Math.min(items.length - 1, at + (event.key === 'ArrowRight' ? 1 : -1)))];
  event.preventDefault();
  next.focus({ preventScroll: true });
  next.scrollIntoView({ block: 'nearest' });
}

async function homeFind(key) {
  const search = $('#recentSearch');
  const shown = $('#start').classList.contains('home-all');
  S.recentQuery = `${shown ? search.value : ''}${key}`;
  search.value = S.recentQuery;
  if (!(await homeLibrary())) return;
  homeSwap(() => showStart(S.startState));
  search.focus({ preventScroll: true });
  search.setSelectionRange(search.value.length, search.value.length);
}

function homeKeys(event) {
  const root = document.documentElement;
  if (!root.classList.contains('home') || event.ctrlKey || event.metaKey || event.altKey || event.defaultPrevented) return;
  if (document.querySelector(HOME_COVERS)) return;
  const target = event.target && event.target.closest ? event.target : null;
  if (target && target.closest('input, textarea, select, [contenteditable="true"], .menu, .fmenu')) return;
  const start = $('#start');
  if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(event.key)) {
    homeArrow(event);
    return;
  }
  if (event.key.length === 1 && event.key.trim() && !start.classList.contains('home-first') && S.startState) {
    event.preventDefault();
    homeFind(event.key);
    return;
  }
  if (event.key !== 'Enter' || event.shiftKey || start.classList.contains('home-all')) return;
  if (target && target.closest('button')) return;
  if (!document.querySelector('#homeHero:not([hidden])')) return;
  event.preventDefault();
  homeContinue();
}

function homeColours() {
  const bar = document.querySelector('#bar .right');
  if (!bar || document.getElementById('coloursBtn') || typeof openColours !== 'function') return;
  const button = h('button', { id: 'coloursBtn', type: 'button', class: 'round', title: 'App colours', 'aria-label': 'App colours', html: icon('palette', 18) });
  button.addEventListener('click', () => openColours(button));
  bar.prepend(button);
}

function homeInit() {
  homeColours();
  layer(() => document.documentElement.classList.contains('home') && $('#start').classList.contains('home-all') && !S.recentPick, () => {
    S.showAll = false;
    S.recentQuery = '';
    $('#recentSearch').value = '';
    if (S.startState) homeSwap(() => showStart(S.startState));
  });
  layer(() => document.documentElement.classList.contains('home') && Boolean(S.recentPick), () => {
    S.recentPick = null;
    if (S.startState) showStart(S.startState);
  });
  homeHelloNext();
  window.addEventListener('focus', homeHello);
  document.addEventListener('visibilitychange', homeHello);
  window.addEventListener('keydown', homeKeys);
  const baseHome = goHome;
  goHome = async function () {
    homeToastClear();
    await homeCapture();
    return baseHome.apply(this, arguments);
  };
  const baseLoad = load;
  load = function (state) {
    if (state && state.open) homeToastClear();
    const path = state && state.open ? state.path || state.name : '';
    if (path && S.library && !S.library.some((item) => item.path === path)) S.library = null;
    const result = baseLoad.apply(this, arguments);
    if (HOME.pointing && state && state.open) homePoint();
    return result;
  };
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', homeInit);
else homeInit();
