const HOME = { loading: false, timer: 0, paths: null, counting: false, from: null };

const HOME_STACK = { most: 10, guess: 2 };

const HOME_DRAW = { want: { peek: [], picture: [] }, busy: { peek: 0, picture: 0 }, most: { peek: 3, picture: 1 }, tried: new Set(), timer: 0 };

const HOME_KEPT = 400;

const HOME_MONTH = '(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)';

const HOME_DATED = new RegExp(
  [
    '\\d{4}[-_./]\\d{1,2}[-_./]\\d{1,2}',
    '\\d{1,2}[-_./]\\d{1,2}[-_./]\\d{2,4}',
    '(?<!\\d)(?:19|20)\\d{6}(?!\\d)',
    `\\b\\d{1,2}(?:st|nd|rd|th)?[-_ ]*${HOME_MONTH}\\b\\.?(?:[-_, ]*\\d{4})?`,
    `\\b${HOME_MONTH}\\b\\.?[-_ ]*\\d{1,2}(?:st|nd|rd|th)?\\b(?:[-_, ]*\\d{4})?`,
    `\\b${HOME_MONTH}\\b\\.?[-_ ]*\\d{4}`,
    '(?<!\\d)(?:19|20)\\d{2}(?!\\d)',
  ].join('|'),
  'gi',
);

const HOME_DEFAULT = /^(?:untitled(?: (?:essay|document|doc|file|page|report))?|new (?:document|essay|file|doc)|document|essay|doc|file)(?: \d+)?$/;


const HOME_COVERS = '.cmd-back:not(.leaving), .keys-back:not(.leaving), .welcome:not(.leaving), .tour, .help-view:not(.leaving), #gallery:not([hidden]), #panel:not([hidden], .leaving), .menu:not(.leaving)';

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
  box.innerHTML = `Good <i data-word="${word}">${word}</i>.`;
  box.setAttribute('aria-label', hello);
  if (shown) box.querySelector('i').animate([{ opacity: 0, translate: '0 0.18em' }, { opacity: 1, translate: '0 0' }], { duration: 420, easing: MOTION_EASE });
}

function homeDay(seconds) {
  const date = new Date(seconds * 1000);
  const start = new Date();
  start.setHours(0, 0, 0, 0);
  const days = Math.floor((start - date) / 86400000) + 1;
  if (date >= start) return { word: 'today', short: 'Today', date };
  if (days === 1) return { word: 'yesterday', short: 'Yesterday', date };
  if (days < 7) return { word: date.toLocaleDateString([], { weekday: 'long' }), short: date.toLocaleDateString([], { weekday: 'short' }), date };
  const day = date.toLocaleDateString([], { month: 'short', day: 'numeric', ...(date.getFullYear() !== start.getFullYear() ? { year: 'numeric' } : {}) });
  return { word: day, short: day, date };
}

function homeAgo(seconds) {
  const gap = Math.max(0, Date.now() / 1000 - seconds);
  if (gap < 60) return 'just now';
  if (gap < 3600) return `${Math.floor(gap / 60)} min ago`;
  const when = homeDay(seconds);
  if (when.word !== 'today') return when.word;
  const hours = Math.floor(gap / 3600);
  return `${hours} ${hours === 1 ? 'hour' : 'hours'} ago`;
}

function homeWhenCap(seconds) {
  const said = seconds ? homeAgo(seconds) : '';
  return said.charAt(0).toUpperCase() + said.slice(1);
}

function homeWhen(path, info) {
  const seen = Number(peekRead(path).seen) || 0;
  const edited = Number(info.modified) || 0;
  const byEdit = localStorage.getItem('studio.recentSort') === 'edited';
  if (document.getElementById('start').classList.contains('home-all')) return homeWhenCap(byEdit ? edited || seen : seen || edited);
  if (seen && !byEdit) return `Opened ${homeAgo(seen)}`;
  return edited ? `Edited ${homeAgo(edited)}` : '';
}

function homeSeen(path, info) {
  const seen = Number(peekRead(path).seen) || 0;
  if (seen) return `Last opened · ${homeAgo(seen)}`;
  return info.modified ? `Edited · ${homeAgo(info.modified)}` : '';
}

function homeOnce(key, read) {
  if (!HOME.once) {
    HOME.once = {};
    queueMicrotask(() => (HOME.once = null));
  }
  if (!(key in HOME.once)) HOME.once[key] = read();
  return HOME.once[key];
}

function homeStore() {
  return homeOnce('stacks', () => {
    try {
      const all = JSON.parse(localStorage.getItem('studio.stacks') || '{}');
      return all && typeof all === 'object' && !Array.isArray(all) ? all : {};
    } catch (error) {
      return {};
    }
  });
}

function homeKeep(path, pages) {
  const count = Math.floor(Number(pages) || 0);
  if (!path || count < 1 || homeStore()[path] === count) return;
  const all = { ...homeStore() };
  delete all[path];
  all[path] = count;
  const keys = Object.keys(all);
  keys.slice(0, Math.max(0, keys.length - HOME_KEPT)).forEach((key) => delete all[key]);
  try {
    localStorage.setItem('studio.stacks', JSON.stringify(all));
  } catch (error) {
    return;
  }
  if (HOME.once) HOME.once.stacks = all;
}

function homePages(path) {
  return Math.max(0, Math.floor(Number(peekRead(path).pages) || Number(homeStore()[path]) || 0));
}

function homePageCount(pages) {
  return pages ? `${pages.toLocaleString()} ${pages === 1 ? 'page' : 'pages'}` : '';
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
  const known = Number.isFinite(Number(peek.words)) && peek.words !== undefined && peek.words !== null;
  const read = homeLearned(path, info);
  const words = known ? Number(peek.words) : read && Number.isFinite(read.words) ? read.words : null;
  return { info, words, limit: Number(peek.limit) || Number(info.limit) || 0, subject: info.subject || '' };
}

function homeGoal(words, limit) {
  if (!limit || words === null) return null;
  return h(
    'div',
    { class: 'home-prog', style: `--share:${Math.min(1, words / limit).toFixed(3)}` },
    h('div', { class: 'home-prog-track' }, h('i')),
    h('p', { html: `<b>${words.toLocaleString()}</b> of ${limit.toLocaleString()} words` }),
  );
}

function homeLearned(path, info) {
  const got = HOME.peeks && HOME.peeks[path];
  return got && got.modified === info.modified ? got : null;
}

function homeLearn(state, path) {
  if (!HOME.peeks) HOME.peeks = {};
  const modified = essayInfo(state, path).modified;
  if (homeLearned(path, { modified }) || HOME.peeking === path) return;
  HOME.peeking = path;
  api('/api/peek', { path })
    .then((got) => {
      if (!got || (!Number.isFinite(got.words) && !(got.paras || []).length)) return;
      HOME.peeks[path] = { ...got, modified };
      const box = $('#homeHero');
      if (box.hidden || box.dataset.path !== path || !document.documentElement.classList.contains('home')) return;
      const { words, limit } = homeFacts(state, path);
      const foot = box.querySelector('.home-foot');
      if (foot && !foot.querySelector('.home-prog')) {
        const goal = homeGoal(words, limit);
        if (goal) {
          goal.classList.add('late');
          foot.append(goal);
        }
      }
      const blank = box.querySelector('.home-sheet.front.blank');
      if (blank && (got.paras || []).length) {
        const { sheet } = homeSheet(essayInfo(state, path), { peek: got });
        sheet.dataset.path = path;
        sheet.classList.add('home-inked');
        blank.replaceWith(sheet);
      }
    })
    .catch(() => null)
    .finally(() => {
      if (HOME.peeking === path) HOME.peeking = null;
    });
}

function homeSheet(info, where) {
  const url = info.thumb || (where.paper && where.paper.url) || '';
  const sheet = h('div', { class: 'home-sheet front' });
  if (url) {
    sheet.append(h('img', { src: url, alt: '', draggable: 'false' }));
  } else if (where.peek && (where.peek.paras || []).length) {
    sheet.classList.add('text');
    if (where.peek.head) sheet.append(mathFill(h('h4'), where.peek.head));
    where.peek.paras.forEach((text) => sheet.append(mathFill(h('p'), text)));
  } else {
    sheet.classList.add('blank');
  }
  return { sheet };
}

function homeEdges(pages) {
  return pages ? Math.min(pages - 1, HOME_STACK.most) : HOME_STACK.guess;
}

function homeStack(path, sheet) {
  const pages = homePages(path);
  const edges = homeEdges(pages);
  const seed = [...String(path)].reduce((sum, char) => (sum * 31 + char.charCodeAt(0)) % 997, 7);
  const stack = h('div', { class: 'home-stack', 'data-pages': pages || '', 'data-edges': edges, style: `--edges:${edges};--at:${70 + (seed % 15)}%` });
  stack.append(h('span', { class: 'home-ribbon', 'aria-hidden': 'true' }));
  for (let k = edges; k > 0; k -= 1) stack.append(h('i', { class: 'home-stack-sheet', style: `--k:${k}` }));
  stack.append(sheet);
  return stack;
}

function homeDeepen(card, path) {
  const stack = card.querySelector('.home-stack');
  const top = stack && stack.querySelector(':scope > .home-sheet');
  const pages = homePages(path);
  if (!top || !pages || Number(stack.dataset.pages) === pages) return;
  const edges = homeEdges(pages);
  stack.dataset.pages = pages;
  if (Number(stack.dataset.edges) !== edges) {
    stack.dataset.edges = edges;
    stack.style.setProperty('--edges', edges);
    stack.querySelectorAll('.home-stack-sheet').forEach((leaf) => leaf.remove());
    for (let k = edges; k > 0; k -= 1) top.before(h('i', { class: 'home-stack-sheet home-spread', style: `--k:${k}` }));
  }
}

function homeBare(text) {
  return String(text || '')
    .toLowerCase()
    .replace(HOME_DATED, ' ')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
}

function homeStem(path) {
  return (String(path).split(/[\\/]/).pop() || '').replace(/\.(txt|pdf|docx|manicule|eb)$/i, '');
}

function homeTwins(state) {
  const shown = S.shownRecent || [];
  if (HOME.twins && HOME.twins.library === S.library && HOME.twins.shown === shown && HOME.twins.state === state) return HOME.twins.count;
  const count = {};
  new Set([...(S.library || []).map((item) => item.path), ...shown]).forEach((path) => {
    const name = homeBare(essayInfo(state, path).title || homeStem(path));
    if (name) count[name] = (count[name] || 0) + 1;
  });
  HOME.twins = { library: S.library, shown, state, count };
  return count;
}

function homeFileLine(state, path, title) {
  const stem = homeStem(path);
  const bare = homeBare(stem);
  const named = homeBare(title);
  if (!bare || HOME_DEFAULT.test(bare) || bare === named) return '';
  return (homeTwins(state)[named] || 0) > 1 ? stem : '';
}

function homeMetaLine(card, path, info) {
  const where = card.querySelector('.sheet-where');
  if (!where) return;
  const line = [homePageCount(homePages(path)), homeWhen(path, info)].filter(Boolean).join(' · ');
  where.replaceChildren(...(card.homeFile ? [h('span', { class: 'sheet-file', text: card.homeFile })] : []), line);
}

function homeFace(path, info) {
  const where = homeOnce('where', () => (typeof flowWhereAll === 'function' ? flowWhereAll() : {}))[path] || {};
  const learned = homeLearned(path, info);
  return { paper: where.paper, peek: learned && (learned.paras || []).length ? learned : where.peek };
}

function homeCards(path) {
  return [...document.querySelectorAll('#start #recent button.sheet.stacked')].filter((card) => card.dataset.path === path);
}

function homeShown() {
  const shown = new Map();
  document.querySelectorAll('#start #recent button.sheet.stacked').forEach((card) => {
    if (!card.getClientRects().length) return;
    const box = card.getBoundingClientRect();
    const near = box.bottom > -200 && box.top < innerHeight + 400;
    shown.set(card.dataset.path, shown.get(card.dataset.path) || near);
  });
  return shown;
}

function homeWant(path, info, sheet) {
  if (!/\.txt$/i.test(path) || sheet.querySelector('img')) return;
  const tried = `${path}|${info.modified || 0}`;
  if (sheet.classList.contains('blank') && !HOME_DRAW.want.peek.includes(path) && !HOME_DRAW.tried.has(`peek|${tried}`)) HOME_DRAW.want.peek.push(path);
  if (!HOME_DRAW.want.picture.includes(path) && !HOME_DRAW.tried.has(`picture|${tried}`)) HOME_DRAW.want.picture.push(path);
  homePump();
}

function homePump() {
  if (HOME_DRAW.timer) return;
  const run = () => {
    HOME_DRAW.timer = 0;
    homeDrawNext();
  };
  HOME_DRAW.timer = window.requestIdleCallback ? requestIdleCallback(run, { timeout: 1200 }) : setTimeout(run, 80);
}

function homePick(kind, shown) {
  const list = HOME_DRAW.want[kind].filter((path) => shown.has(path));
  const path = list.find((item) => shown.get(item)) || list[0] || null;
  HOME_DRAW.want[kind] = list.filter((item) => item !== path);
  return path;
}

function homeDrawNext() {
  if (!document.documentElement.classList.contains('home') || document.hidden) return;
  const shown = homeShown();
  ['peek', 'picture'].forEach((kind) => {
    while (HOME_DRAW.busy[kind] < HOME_DRAW.most[kind]) {
      const path = homePick(kind, shown);
      if (!path) break;
      homeFetch(kind, path);
    }
  });
}

function homeKnow(path, patch) {
  const details = S.startState && S.startState.details && S.startState.details[path];
  const item = (S.library || []).find((entry) => entry.path === path);
  [details, item].forEach((info) => info && Object.assign(info, patch));
}

function homeInk(path, got) {
  homeCards(path).forEach((card) => {
    const sheet = card.querySelector('.home-stack > .home-sheet.blank');
    if (!sheet) return;
    const { sheet: made } = homeSheet({}, { peek: got });
    sheet.classList.remove('blank');
    sheet.classList.add('text', 'home-inked');
    sheet.replaceChildren(...made.childNodes);
  });
}

async function homePaint(path, url) {
  const cards = homeCards(path);
  if (!cards.length) return;
  const images = cards.map(() => h('img', { src: url, alt: '', draggable: 'false' }));
  await Promise.all(images.map((image) => image.decode()));
  cards.forEach((card, at) => {
    const sheet = card.isConnected && card.querySelector('.home-stack > .home-sheet');
    if (!sheet || sheet.querySelector('img')) return;
    sheet.classList.remove('blank', 'text', 'home-inked');
    sheet.replaceChildren(images[at]);
  });
}

async function homeFetch(kind, path) {
  const info = essayInfo(S.startState || {}, path);
  const modified = info.modified || 0;
  HOME_DRAW.busy[kind] += 1;
  HOME_DRAW.tried.add(`${kind}|${path}|${modified}`);
  try {
    if (kind === 'peek') {
      if (!HOME.peeks) HOME.peeks = {};
      const got = homeLearned(path, info) || (await api('/api/peek', { path }));
      if (got && (got.paras || []).length) {
        HOME.peeks[path] = { ...got, modified };
        homeInk(path, got);
      }
      return;
    }
    const got = await api('/api/first_page', { path });
    if (!got) return;
    if (got.pages) {
      homeKeep(path, got.pages);
      homeCards(path).forEach((card) => {
        homeDeepen(card, path);
        homeMetaLine(card, path, info);
      });
    }
    if (got.thumb) {
      homeKnow(path, { thumb: got.thumb });
      await homePaint(path, got.thumb);
    }
  } catch (error) {
    return;
  } finally {
    HOME_DRAW.busy[kind] -= 1;
    homePump();
  }
}

function homeDesk(path, info, where) {
  const { sheet } = homeSheet(info, where);
  sheet.dataset.path = path;
  const desk = h('div', { class: 'home-desk' }, homeStack(path, sheet));
  desk.addEventListener('click', homeContinue);
  return desk;
}

function homeStacked(card, state, path, file = '') {
  const info = essayInfo(state, path);
  const { sheet } = homeSheet(info, homeFace(path, info));
  sheet.classList.replace('front', 'top');
  card.classList.add('stacked');
  card.homeFile = file;
  const lines = card.querySelector('.sheet-lines');
  if (lines) lines.remove();
  card.prepend(homeStack(path, sheet));
  homeMetaLine(card, path, info);
  homeWant(path, info, sheet);
  return card;
}

function homeShelf(card, state, path) {
  return homeStacked(card, state, path, homeFileLine(state, path, card.querySelector('.sheet-title').dataset.flat || card.querySelector('.sheet-title').textContent));
}

function homeToastClear() {
  const node = document.getElementById('toast');
  if (!node || node.hidden || node.classList.contains('bad') || !matchMedia('(pointer: coarse)').matches) return;
  clearTimeout(toast.timer);
  conceal(node);
}

function homeSame(one, two) {
  const plain = (text) => String(text || '').replace(/\s+/g, ' ').trim().toLowerCase();
  return plain(one) === plain(two);
}

function homeMeta(path, info, words, limit, title = '') {
  const subject = info.subject && !homeSame(info.subject, title) ? info.subject : '';
  const parts = [subject, homePageCount(homePages(path)), words && !limit ? `${words.toLocaleString()} ${words === 1 ? 'word' : 'words'}` : ''].filter(Boolean);
  return parts.length ? h('p', { class: 'home-meta' }, ...parts.map((text) => h('span', { text }))) : null;
}

function homeQuote(peek) {
  const paras = (peek.paras || []).map((text) => String(text)).filter((text) => text.trim());
  const given = String(peek.line || '').replace(/\s+/g, ' ').trim();
  const found = given ? { line: given, cut: Boolean(peek.cut) } : flowPhrase(paras[paras.length - 1] || '');
  if (!found.line) return null;
  return h('p', { class: 'home-quote' }, h('span', { class: 'home-quote-line' }, found.cut ? '…' : '', mathFill(h('mark'), found.line), h('i', { class: 'home-caret' })));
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
  openPath(path).catch((error) => {
    hero.classList.remove('home-going');
    HOME.pointing = null;
    openFailed(error);
  });
}

function homeBlank() {
  HOME.pointing = '\u0000new';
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
  openPath(path)
    .catch(openFailed)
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
  const quote = where.peek ? homeQuote(where.peek) : null;
  box.dataset.path = path;
  delete box.dataset.first;
  box.classList.remove('home-going', 'first', 'gone');
  const learned = homeLearned(path, info);
  const bare = !(where.paper && where.paper.url) && !(where.peek && (where.peek.paras || []).length) && !info.thumb;
  const desk = homeDesk(path, info, bare && learned && (learned.paras || []).length ? { ...where, peek: learned } : where);
  const go = h('button', { type: 'button', class: 'home-go pill cta tall', html: '<span>Continue writing</span><kbd>Enter</kbd>' });
  go.addEventListener('click', homeContinue);
  const goal = homeGoal(words, limit);
  box.replaceChildren(
    desk,
    h(
      'div',
      { class: 'home-info on-mat' },
      h('div', { class: 'home-kick' }, h('span', { class: 'sheet-where', title: path, text: homeSeen(path, info) })),
      mathFill(h('h2', { class: 'home-title' }), homeName(state, path)),
      homeMeta(path, info, words, limit, homeName(state, path)),
      quote ? h('div', { class: 'home-last' }, quote) : null,
      h('div', { class: 'home-foot' }, go, goal),
    ),
  );
  box.hidden = false;
  if (words === null || box.querySelector('.home-sheet.front.blank')) homeLearn(state, path);
}

function homeHelp() {
  const learn = h('button', { type: 'button', class: 'home-learn pill quiet', text: 'Show me how' });
  learn.addEventListener('click', () => (typeof learnCourse === 'function' ? learnCourse() : startTour(true)));
  const sample = h('button', { type: 'button', class: 'home-sample pill quiet', text: 'Open the sample' });
  sample.addEventListener('click', () => typeof openSample === 'function' && openSample());
  return [learn, sample];
}

function homeFirst() {
  const box = $('#homeHero');
  delete box.dataset.path;
  box.dataset.first = '1';
  box.classList.remove('home-going', 'gone');
  box.classList.add('first');
  const desk = h('div', { class: 'home-desk' }, h('div', { class: 'home-stack', 'data-edges': 0, style: '--edges:0' }, h('div', { class: 'home-sheet front blank' }, h('i', { class: 'home-caret' }))));
  desk.addEventListener('click', homeBlank);
  const go = h('button', { type: 'button', class: 'home-go pill cta tall', html: '<span>Start writing</span><kbd>Enter</kbd>' });
  go.addEventListener('click', homeBlank);
  const words = homePhone() ? [] : [h('h2', { class: 'home-title', text: 'Your first page' }), h('p', { class: 'home-lead', text: 'Just type. Titles, page numbers and sources are set for you.' })];
  box.replaceChildren(desk, h('div', { class: 'home-info on-mat' }, ...words, h('div', { class: 'home-foot' }, go, ...homeHelp())));
  box.querySelector('.home-sample').id = 'homeSample';
  box.hidden = false;
}

function homeCard(state, path, index) {
  const card = essayCard(state, path, index);
  card.classList.add('home-card');
  card.addEventListener('click', () => {
    if (!card.classList.contains('renaming')) homeOpenCard(card, path);
  });
  card.addEventListener('keydown', (event) => essayCardKeys(event, card, path, state));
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

function homePhone() {
  return document.documentElement.classList.contains('phone');
}

function homeNew() {
  const card = h(
    'button',
    { type: 'button', class: 'stacked home-new', 'data-template': '', style: '--i:0' },
    h('div', { class: 'home-stack', 'data-edges': 0, style: '--edges:0' }, h('div', { class: 'home-sheet', html: icon('plus', 28) })),
    h('span', { class: 'sheet-title', text: 'New document' }),
    h('span', { class: 'sheet-where', text: matchMedia('(pointer: coarse)').matches ? 'Blank page' : keySaid('Ctrl+N') }),
  );
  card.addEventListener('click', () => createFrom({ id: '', name: 'Blank' }, card));
  return card;
}

function homeTile(item) {
  const page = h('span', { class: `home-tile-page${item.id ? '' : ' blank'}` }, item.thumb ? h('img', { src: item.thumb, alt: '', draggable: 'false' }) : item.plus ? h('span', { class: 'home-tile-plus', html: icon('plus', 24) }) : null);
  const tile = h('button', { type: 'button', class: 'home-tile', 'data-template': item.id, title: item.note || '' }, page, h('span', { class: 'home-tile-name', text: item.name }));
  tile.addEventListener('click', () => createFrom(item));
  return tile;
}

function homeTiles() {
  const box = $('#startTiles');
  const items = typeof GALLERY !== 'undefined' && GALLERY.items ? GALLERY.items : [];
  const phone = homePhone();
  const first = $('#start').classList.contains('home-first');
  const lone = !phone && !first && $('#recentBox').hidden;
  const picked = whoStarters(items).slice(0, phone ? 4 : lone ? 5 : 6);
  box.dataset.lone = lone ? '1' : '';
  const link = phone ? 'home-tile more pill quiet' : 'home-link pill quiet small';
  const more = $('#newEssay');
  const open = $('#openEssay');
  const ai = $('#aiStart') || h('button', { type: 'button', id: 'aiStart' });
  ai.onclick = () => typeof aiOpen === 'function' && aiOpen(ai);
  [more, open, ai].forEach((button) => (button.className = link));
  more.innerHTML = phone ? `${icon('columns', 16)}<span>More templates</span>` : `<span>Show all</span>${icon('arrow', 16)}`;
  open.innerHTML = `${icon('folder', 16)}<span>Files</span>`;
  ai.innerHTML = `${icon('sparkle', 16)}<span>Draft with AI</span>`;
  more.setAttribute('aria-label', 'More templates');
  document.querySelector('.home-start .recent-title').textContent = phone ? 'New document' : 'Templates';
  if (phone) box.replaceChildren(homeTile({ id: '', name: 'Blank' }), ...picked.map(homeTile), h('div', { class: 'home-links' }, more, open, ai));
  else {
    box.replaceChildren(...(lone ? [homeTile({ id: '', name: 'New document', plus: true })] : []), ...picked.map(homeTile));
    const head = document.querySelector('.home-start .recent-head');
    head.append(ai, more);
    if (first || lone) head.insertBefore(open, ai);
    else $('#homeAll').before(open);
  }
  [...box.children].forEach((tile, index) => tile.style.setProperty('--i', index));
}

function homePathKey(path) {
  return String(path || '').replace(/\//g, '\\').toLowerCase();
}

function homeCountDraw(recent) {
  const link = $('#homeAll');
  const shown = new Set(recent.slice(0, 1 + homeRoom()).map(homePathKey));
  const paths = recent.length ? [...new Set([...(HOME.paths || []), ...recent].map(homePathKey))] : [];
  const more = paths.some((path) => !shown.has(path));
  link.hidden = !more;
  link.innerHTML = more ? `<span>Show all ${paths.length}</span>${icon('arrow', 16)}` : '';
  $('#recentBox').hidden = !recent.length || (recent.length < 2 && !more);
  if (!homePhone() && recent.length && Boolean($('#startTiles').dataset.lone) !== $('#recentBox').hidden && $('#startTiles').childElementCount) homeTiles();
}

function homeRoom() {
  return [...document.querySelectorAll('#recent > [data-path]')].filter((card) => card.getClientRects().length).length || 5;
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
  const landing = document.querySelector('.feel-page') && document.querySelector('#homeHero .home-desk');
  if (landing) landing.classList.add('quiet');
  const rest = recent.slice(1, 6);
  const heading = document.querySelector('#recentBox .recent-title');
  heading.textContent = rest.length ? 'Recent' : 'Documents';
  delete heading.dataset.count;
  $('#recent').classList.remove('as-list', 'busy');
  const made = homePhone() || first ? 0 : 1;
  $('#recent').replaceChildren(...(made ? [homeNew()] : []), ...rest.map((path, index) => homeStacked(homeCard(state, path, index + made), state, path)));
  bindTilt($('#recent'), 'button.stacked', TILT.sheet);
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
    homeEnter(start);
    if (from && !first && from.path === recent[0]) homeFly(from);
  }
}

function homeEnter(start) {
  start.classList.remove('home-in');
  void start.offsetWidth;
  start.classList.add('home-in');
  clearTimeout(HOME.timer);
  const timer = setTimeout(() => motionSettle(() => start.getAnimations({ subtree: true }), () => HOME.timer === timer && start.classList.remove('home-in')), 1800);
  HOME.timer = timer;
}

function homeFly(from) {
  const sheet = document.querySelector('#homeHero:not([hidden]) .home-sheet.front');
  const image = sheet && sheet.querySelector('img');
  if (!image || motionCalm() || (typeof tierLite === 'function' && tierLite()) || document.querySelector('.feel-page')) return;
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
    if (document.documentElement.classList.contains('think-mode') || document.documentElement.classList.contains('proof-open')) return;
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
  if (!hero || hero.hidden || hero.dataset.path !== path || !document.documentElement.classList.contains('home') || !where.paper || essayInfo(S.startState || {}, path).thumb) return;
  const image = new Image();
  image.src = where.paper.url;
  image
    .decode()
    .then(() => {
      const old = hero.querySelector('.home-desk');
      if (!old || hero.dataset.path !== path) return;
      const desk = homeDesk(path, essayInfo(S.startState || {}, path), where);
      desk.classList.add('quiet');
      desk.classList.toggle('swap', Boolean(old.querySelector('.home-sheet.front img')));
      old.replaceWith(desk);
    })
    .catch(() => null);
}

function homePoint() {
  const path = HOME.pointing === '\u0000new' ? S.path : HOME.pointing;
  HOME.pointing = null;
  if (!path || typeof FLOW === 'undefined' || !FLOW.editor || S.path !== path) return;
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
      if (typeof Mani !== 'object' || typeof Mani.mark !== 'function') return;
      Mani.mark({ line: { left: at.left, top: at.top, right: at.right, bottom: at.bottom }, column: FLOW.editor.view.dom.getBoundingClientRect(), ms: FLOW.editor.isEmpty ? 0 : 6000 });
    } catch (error) {
      return;
    }
  };
  setTimeout(place, 420);
}

function homeArrow(event) {
  const items = [...document.querySelectorAll('#start .home-go, #start #recent button.stacked, #start #startTiles button')].filter((item) => item.getClientRects().length && !item.closest('[hidden]'));
  if (!items.length) return;
  const at = items.indexOf(document.activeElement);
  let next = items[0];
  if (at >= 0 && (event.key === 'ArrowUp' || event.key === 'ArrowDown')) next = galleryBelow(items, items[at], event.key === 'ArrowDown');
  else if (at >= 0) next = items[Math.max(0, Math.min(items.length - 1, at + (event.key === 'ArrowRight' ? 1 : -1)))];
  event.preventDefault();
  next.focus({ preventScroll: true });
  next.scrollIntoView({ block: 'nearest' });
}

function homeFacing(state, library) {
  const facts = ({ path, modified, title }) => [path, modified, title];
  return JSON.stringify([(state.recent || []).map((path) => facts({ ...(state.details || {})[path], path })), (library || []).map(facts)]);
}

async function homeAgain() {
  const shown = () => document.documentElement.classList.contains('home') && document.visibilityState !== 'hidden' && S.startState && !S.recentPick && !document.querySelector('#start .renaming, #start .gone, .menu:not(.leaving)');
  if (HOME.asking || !shown()) return;
  HOME.asking = true;
  const ask = (path) => fetch(path).then((reply) => reply.json()).catch(() => null);
  const listed = S.library;
  const [state, library] = await Promise.all([ask('/api/state'), listed ? api('/api/library').catch(() => null) : null]);
  HOME.asking = false;
  if (!state || state.open || (listed && !(library && library.items)) || !shown()) return;
  followRenames(state);
  const items = listed && library.items;
  if (homeFacing(state, items) === homeFacing(S.startState, listed)) return;
  const held = document.activeElement && document.activeElement.closest('#start [data-path]');
  S.library = items || null;
  HOME.paths = null;
  flipKeyed('#recent [data-path]:not(.stacked)', 'data-path', () => showStart(state));
  if (!held || held.isConnected) return;
  focusCard(startCards().find((item) => item.dataset.path === held.dataset.path));
}

function homeSearchKeys(event) {
  if (event.isComposing || !['Enter', 'ArrowDown'].includes(event.key)) return;
  const card = document.querySelector('#start.home-all #recent button[data-path]');
  if (!card) return;
  event.preventDefault();
  if (event.key === 'ArrowDown') card.focus();
  else if (event.target.value.trim()) card.click();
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
  const button = h('button', { id: 'coloursBtn', type: 'button', class: 'round', title: 'App settings', 'aria-label': 'App settings', html: icon('palette', 18) });
  button.addEventListener('click', () => openColours());
  bar.prepend(button);
  if (typeof helpButton === 'function') button.before(helpButton('homeHelpBtn'));
}

function homeTurned() {
  if (S.startState && document.documentElement.classList.contains('home')) showStart(S.startState);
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
  setTimeout(() => {
    if (typeof PHONE !== 'undefined') PHONE.query.addEventListener('change', () => requestAnimationFrame(homeTurned));
  });
  homeHelloNext();
  ['focus', 'visibilitychange'].forEach((name) =>
    (name === 'focus' ? window : document).addEventListener(name, () => {
      homeHello();
      homeAgain();
    }),
  );
  $('#recentSearch').addEventListener('keydown', homeSearchKeys);
  window.addEventListener('keydown', homeKeys);
  const baseHome = goHome;
  goHome = async function () {
    homeToastClear();
    await homeCapture();
    return baseHome.apply(this, arguments);
  };
  const basePeek = peekSave;
  peekSave = function (path, data) {
    const pages = path && path === S.path && S.pages ? S.pages.length : 0;
    homeKeep(path, (data && data.pages) || pages);
    return basePeek.call(this, path, { ...(pages ? { pages } : {}), ...data, seen: Math.round(Date.now() / 1000) });
  };
  const baseCard = essayCard;
  essayCard = function (state, path) {
    const card = baseCard.apply(this, arguments);
    return $('#start').classList.contains('home-all') ? homeShelf(card, state, path) : card;
  };
  document.addEventListener('visibilitychange', homePump);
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
