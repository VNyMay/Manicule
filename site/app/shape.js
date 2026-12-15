const SHAPE = { root: null, format: 'slides', theme: 'midnight', density: 'balanced', index: 0, decks: new Map(), deck: null, error: '', seq: 0, watch: null };

Object.assign(ICON_SET, {
  shapeView: '<rect x="3" y="4" width="8" height="10" rx="1.5"/><rect x="13" y="4" width="8" height="6" rx="1.5"/><rect x="13" y="12" width="8" height="8" rx="1.5"/><rect x="3" y="16" width="8" height="4" rx="1.5"/>',
  shapePdf: '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M9 13h6M9 17h4"/>',
  shapeWord: '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M8.5 11l1.2 5 1.3-4 1.3 4 1.2-5"/>',
  shapeSlides: '<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M12 16v4M8 20h8"/>',
});

const SHAPE_FORMATS = [
  { id: 'pdf', label: 'PDF', icon: 'shapePdf' },
  { id: 'docx', label: 'Word', icon: 'shapeWord' },
  { id: 'slides', label: 'Slides', icon: 'shapeSlides' },
];

const SHAPE_THEMES = [
  { id: 'midnight', label: 'Midnight', bg: '#15172a', ink: '#eef0fb', soft: '#c9cdea', mute: '#8f97c0', mark: '#ffe45c' },
  { id: 'paper', label: 'Paper', bg: '#fdfcf9', ink: '#1b1d2b', soft: '#454a62', mute: '#7a7f96', mark: '#6271bb' },
  { id: 'sand', label: 'Sand', bg: '#f4efe6', ink: '#2b2118', soft: '#5a4a3c', mute: '#8a7766', mark: '#b5523b' },
  { id: 'forest', label: 'Forest', bg: '#0f2a24', ink: '#ecf6f0', soft: '#c3dccf', mute: '#8fb3a2', mark: '#7fd49b' },
];

const SHAPE_DENSITIES = [
  ['less', 'Less'],
  ['balanced', 'Balanced'],
  ['more', 'More'],
];

function shapeRestore() {
  const pick = (key, allowed, fallback) => {
    const value = localStorage.getItem(`studio.shape.${key}`);
    return allowed.includes(value) ? value : fallback;
  };
  SHAPE.format = pick('format', SHAPE_FORMATS.map((item) => item.id), 'slides');
  SHAPE.theme = pick('theme', SHAPE_THEMES.map((item) => item.id), 'midnight');
  SHAPE.density = pick('density', SHAPE_DENSITIES.map((item) => item[0]), 'balanced');
}

function shapeRemember() {
  localStorage.setItem('studio.shape.format', SHAPE.format);
  localStorage.setItem('studio.shape.theme', SHAPE.theme);
  localStorage.setItem('studio.shape.density', SHAPE.density);
}

function shapeTheme() {
  return SHAPE_THEMES.find((item) => item.id === SHAPE.theme) || SHAPE_THEMES[0];
}

function shapeDeckKey() {
  return `${S.path}|${SHAPE.theme}|${SHAPE.density}`;
}

function shapePages() {
  if (SHAPE.format === 'slides') return SHAPE.deck ? SHAPE.deck.pages : [];
  return S.pages || [];
}

function shapeName(index) {
  const slides = SHAPE.format === 'slides';
  const outline = slides && SHAPE.deck && SHAPE.deck.outline ? SHAPE.deck.outline[index] : '';
  return `${slides ? 'Slide' : 'Page'} ${index + 1}${outline ? `: ${outline}` : ''}`;
}

function shapeFormats() {
  const list = SHAPE_FORMATS.map((format) => {
    const on = format.id === SHAPE.format;
    const row = h(
      'button',
      { type: 'button', class: `sh-format list-row${on ? ' sel' : ''}`, 'data-format': format.id, 'aria-pressed': String(on) },
      h('span', { class: 'sh-icon', html: icon(format.icon, 17) }),
      h('span', { class: 'sh-name', text: format.label }),
    );
    row.addEventListener('click', () => shapePick(format.id));
    return row;
  });
  return h('div', { class: 'sh-formats', role: 'group', 'aria-label': 'Format' }, ...list);
}

function shapeRadios(group, items, now, pick) {
  shapeChecked(group, items, now());
  group.addEventListener('keydown', (event) => {
    const step = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1 }[event.key];
    const edge = { Home: 0, End: items.length - 1 }[event.key];
    if (step === undefined && edge === undefined) return;
    event.preventDefault();
    event.stopPropagation();
    const at = Math.max(0, items.indexOf(now()));
    const next = edge !== undefined ? edge : (at + step + items.length) % items.length;
    SHAPE.focus = `${group.dataset.radio}:${items[next]}`;
    pick(items[next]);
  });
}

function shapeChecked(group, items, current) {
  [...group.querySelectorAll('[role=radio]')].forEach((button, at) => {
    const on = items[at] === current;
    button.setAttribute('aria-checked', String(on));
    button.tabIndex = on ? 0 : -1;
  });
}

function shapeSync(rows) {
  rows.querySelectorAll('.sh-swatch').forEach((swatch) => {
    const on = swatch.dataset.theme === SHAPE.theme;
    const pending = Boolean(SHAPE.waiting && on);
    swatch.classList.toggle('on', on);
    swatch.classList.toggle('pending', pending);
    if (pending) swatch.setAttribute('aria-busy', 'true');
    else swatch.removeAttribute('aria-busy');
  });
  shapeChecked(rows.querySelector('.sh-swatches'), SHAPE_THEMES.map((item) => item.id), SHAPE.theme);
  const segment = rows.querySelector('.sh-seg');
  shapeChecked(segment, SHAPE_DENSITIES.map((item) => item[0]), SHAPE.density);
  const on = segment.querySelector(`button[data-density="${SHAPE.density}"]`);
  segment.querySelectorAll('button').forEach((button) => button.classList.toggle('on', button === on));
  const thumb = segment.querySelector('.seg-thumb');
  if (on && thumb && on.offsetWidth) {
    const at = pillBox(on, segment);
    thumb.style.left = `${at.x}px`;
    thumb.style.width = `${at.w}px`;
  }
}

function shapeOptions() {
  if (SHAPE.format !== 'slides') return null;
  const swatches = h(
    'div',
    { class: 'sh-swatches', role: 'radiogroup', 'aria-label': 'Theme', 'data-radio': 'theme' },
    SHAPE_THEMES.map((item) => {
      const pending = SHAPE.waiting && item.id === SHAPE.theme;
      const swatch = h(
        'button',
        { type: 'button', class: `sh-swatch${item.id === SHAPE.theme ? ' on' : ''}${pending ? ' pending' : ''}`, 'data-theme': item.id, title: item.label, 'aria-label': item.label, role: 'radio', style: `--bg:${item.bg};--ink:${item.soft};--mark:${item.mark}` },
        h('i'),
        h('i'),
      );
      if (pending) swatch.setAttribute('aria-busy', 'true');
      swatch.addEventListener('click', () => shapeSet('theme', item.id));
      swatch.addEventListener('animationend', () => swatch.classList.remove('just'));
      return swatch;
    }),
  );
  shapeRadios(swatches, SHAPE_THEMES.map((item) => item.id), () => SHAPE.theme, (value) => shapeSet('theme', value));
  const segment = segmented(SHAPE_DENSITIES.map(([value, label]) => ({ value, label })), SHAPE.density, (value) => shapeSet('density', value));
  segment.classList.add('sh-seg');
  segment.setAttribute('role', 'radiogroup');
  segment.setAttribute('aria-label', 'Text on each slide');
  segment.dataset.radio = 'density';
  const thumb = segment.querySelector('.seg-thumb');
  if (thumb) thumb.classList.add('sh-seg-thumb');
  segment.querySelectorAll('button').forEach((button, at) => {
    button.dataset.density = SHAPE_DENSITIES[at][0];
    button.setAttribute('role', 'radio');
  });
  shapeRadios(segment, SHAPE_DENSITIES.map((item) => item[0]), () => SHAPE.density, (value) => shapeSet('density', value));
  return h(
    'div',
    { class: 'sh-rows' },
    h('div', { class: 'sh-row', 'data-row': 'theme' }, h('span', { class: 'sh-label', text: 'Theme' }), swatches),
    h('div', { class: 'sh-row', 'data-row': 'density' }, h('span', { class: 'sh-label', text: 'Text' }), segment),
  );
}

function shapePlain(value) {
  return inlinePlain(String(value || '')).trim();
}

function shapeStandIn(theme) {
  const read = (key) => (typeof headerValue === 'function' ? shapePlain(headerValue(key)) : '');
  const title = read('title') || shapePlain(S.title) || shapePlain(S.name).replace(/\.txt$/i, '');
  const sub = read('subtitle') || read('question');
  const by = [read('author'), read('date')].filter(Boolean).join(' · ');
  const font = typeof docFont === 'function' ? docFont() : 'Cambria, Georgia, serif';
  return h(
    'div',
    { class: 'sh-standin', 'aria-hidden': 'true', style: `--s-ink:${theme.ink};--s-soft:${theme.soft};--s-mute:${theme.mute};font-family:${font}` },
    h('div', { class: 'sh-standin-col' }, read('subject') ? h('i', { text: read('subject') }) : null, h('b', { text: title }), sub ? h('span', { text: sub }) : null),
    by ? h('small', { text: by }) : null,
  );
}

function shapeCentre() {
  const pages = shapePages();
  const slides = SHAPE.format === 'slides';
  const frame = h('div', { class: `sh-frame${slides ? ' slide' : ' page'}` });
  const theme = shapeTheme();
  const shown = (SHAPE.deck && SHAPE_THEMES.find((item) => item.id === SHAPE.deck.theme)) || theme;
  if (slides && !SHAPE.error) frame.style.background = shown.bg;
  const at = Math.min(SHAPE.index, pages.length - 1);
  const page = pages[at];
  if (page) frame.append(h('img', { src: page.url, alt: shapeName(at), draggable: 'false' }));
  else if (SHAPE.error) frame.append(shapeError());
  else if (slides) frame.append(shapeStandIn(theme));
  else shapeWaitPages();
  SHAPE.shown = SHAPE.index;
  const stage = h('div', { class: `sh-stage${SHAPE.waiting ? ' waiting' : ''}`, 'aria-busy': String(Boolean(SHAPE.waiting || (slides && !page && !SHAPE.error))) }, frame);
  if (pages.length) {
    const arrows = pagerArrows(stage, () => stage.querySelector('.sh-frame:not(.sh-ghost)'), (dir) => shapeGo(SHAPE.index + dir), slides ? ['Previous slide', 'Next slide'] : ['Previous page', 'Next page']);
    stage.append(...arrows, pagerCount(at, pages.length));
    pagerEnds(stage, SHAPE.index, pages.length);
    pagerSwipe(stage, (dir) => shapeGo(SHAPE.index + dir), shapeLean);
  }
  const strip = h(
    'div',
    { class: `sh-strip${slides ? ' slides' : ' pages'}`, onwheel: shapeWheel, onscroll: (event) => shapeEdges(event.currentTarget) },
    pages.map((item, index) => {
      const thumb = h('button', { type: 'button', class: `sh-thumb${index === SHAPE.index ? ' on' : ''}`, 'data-index': index, 'aria-label': shapeName(index), 'aria-current': String(index === SHAPE.index), style: `aspect-ratio:${item.w} / ${item.h}` }, h('img', { src: item.url, alt: '', draggable: 'false' }));
      thumb.addEventListener('click', () => shapeGo(index));
      thumb.addEventListener('mousedown', (event) => event.preventDefault());
      return thumb;
    }),
    pages.length ? h('span', { class: 'sh-strip-mark', 'aria-hidden': 'true' }) : null,
  );
  return h('main', { class: 'sh-centre' }, stage, strip);
}

function shapeError() {
  const problems = /^Fix (this problem|these \d+ problems) first/.test(SHAPE.error);
  const action = problems
    ? h('button', { type: 'button', class: 'pill solid small sh-retry', text: 'Show me', onclick: () => (typeof checkOpen === 'function' ? checkOpen() : null) })
    : h('button', { type: 'button', class: 'pill solid small sh-retry', text: 'Try again', onclick: () => shapeLoadDeck(true) });
  return h('div', { class: 'sh-empty bad', role: 'alert' }, h('p', { text: SHAPE.error }), action);
}

function shapeWaitPages() {
  if (SHAPE.pageWatch) return;
  const pages = document.getElementById('pages');
  if (!pages) return;
  SHAPE.pageWatch = new MutationObserver(() => {
    if (!(S.pages || []).length) return;
    shapeStopWaiting();
    if (SHAPE.root && SHAPE.format !== 'slides') shapePaint();
  });
  SHAPE.pageWatch.observe(pages, { childList: true });
}

function shapeStopWaiting() {
  if (SHAPE.pageWatch) SHAPE.pageWatch.disconnect();
  SHAPE.pageWatch = null;
}

function shapeFit() {
  if (!SHAPE.root) return;
  SHAPE.root.querySelectorAll('.sh-format').forEach((row) => {
    const name = row.querySelector('.sh-name');
    if (name && name.offsetWidth <= 1) row.title = name.textContent;
    else row.removeAttribute('title');
  });
  const centre = SHAPE.root.querySelector('.sh-centre');
  const frame = SHAPE.root.querySelector('.sh-frame:not(.sh-ghost)');
  const strip = SHAPE.root.querySelector('.sh-strip');
  if (!centre || !frame || !strip) return;
  const pages = shapePages();
  const page = pages[Math.min(SHAPE.index, pages.length - 1)] || (SHAPE.format === 'slides' ? { w: 16, h: 9 } : { w: 595, h: 842 });
  const ratio = page.w / page.h;
  const style = getComputedStyle(centre);
  const across = centre.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
  const down = centre.clientHeight - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom) - strip.offsetHeight - parseFloat(style.rowGap || style.gap || 0);
  const width = Math.max(1, Math.min(across, down * ratio, SHAPE.format === 'slides' ? 1180 : 720));
  frame.style.width = `${Math.floor(width)}px`;
  frame.style.height = `${Math.floor(width / ratio)}px`;
  frame.parentElement.style.setProperty('--fw', `${Math.floor(width)}px`);
  strip.classList.toggle('over', strip.scrollWidth > strip.clientWidth + 1);
  shapeEdges(strip);
  shapeStripMark(true);
}

function shapeEdges(strip) {
  strip.classList.toggle('more-l', strip.scrollLeft > 1);
  strip.classList.toggle('more-r', strip.scrollLeft + strip.clientWidth < strip.scrollWidth - 1);
}

function shapeWheel(event) {
  const strip = event.currentTarget;
  if (strip.scrollWidth <= strip.clientWidth || Math.abs(event.deltaX) > Math.abs(event.deltaY)) return;
  event.preventDefault();
  strip.scrollLeft += event.deltaY;
}

function shapeMarkAt(mark) {
  return mark ? { transform: mark.style.transform, width: mark.style.width, height: mark.style.height } : null;
}

function shapeFocusKey(node) {
  if (!node || !SHAPE.root || !SHAPE.root.contains(node)) return '';
  if (node.dataset.theme) return `theme:${node.dataset.theme}`;
  if (node.dataset.density) return `density:${node.dataset.density}`;
  if (node.dataset.format) return `format:${node.dataset.format}`;
  if (node.dataset.index) return `thumb:${node.dataset.index}`;
  if (node.classList.contains('pg-arrow')) return node.classList.contains('prev') ? 'arrow:prev' : 'arrow:next';
  if (node.classList.contains('sh-retry')) return 'retry';
  return '';
}

function shapeFocusFind(key) {
  const [kind, value] = key.split(':');
  const selector = {
    theme: `.sh-swatch[data-theme="${value}"]`,
    density: `.sh-seg button[data-density="${value}"]`,
    format: `.sh-format[data-format="${value}"]`,
    thumb: `.sh-thumb[data-index="${value}"]`,
    arrow: `.pg-arrow.${value}`,
    retry: '.sh-retry',
  }[kind];
  return selector ? SHAPE.root.querySelector(selector) : null;
}

function shapeFade(holder, old) {
  if (!holder || !old || motionCalm()) return;
  const ghost = old.cloneNode(true);
  ghost.classList.add('sh-fade');
  ghost.removeAttribute('id');
  ghost.setAttribute('aria-hidden', 'true');
  if (ghost.tagName === 'IMG') ghost.alt = '';
  holder.append(ghost);
  const fresh = [...holder.querySelectorAll('img, .sh-standin')].find((node) => node !== ghost && !ghost.contains(node));
  const go = () => {
    if (!ghost.isConnected) return;
    const run = ghost.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 100, easing: 'ease-out', fill: 'forwards' });
    run.finished.catch(() => null).then(() => ghost.remove());
    if (fresh && fresh.isConnected) fresh.animate([{ opacity: 0 }, { opacity: 1 }], { duration: tierPace(320, 240), delay: 70, easing: 'cubic-bezier(0.22, 1, 0.36, 1)', fill: 'backwards' });
  };
  const waiting = fresh && fresh.tagName === 'IMG' && !(fresh.complete && fresh.naturalWidth);
  if (!waiting) return go();
  Promise.race([fresh.decode().catch(() => null), new Promise((done) => setTimeout(done, 1200))]).then(go);
}

function shapePaint() {
  if (!SHAPE.root) return;
  const strip = SHAPE.root.querySelector('.sh-strip');
  const scroll = strip ? strip.scrollLeft : 0;
  const pick = shapeMarkAt(SHAPE.root.querySelector('.sh-format-mark'));
  const swatch = SHAPE.root.querySelector('.sh-swatch.on');
  const had = swatch ? swatch.dataset.theme : null;
  const oldFrame = SHAPE.root.querySelector('.sh-frame:not(.sh-ghost) > :is(img, .sh-standin)');
  const oldKind = SHAPE.root.querySelector('.sh-frame:not(.sh-ghost)');
  const wasSlides = oldKind ? oldKind.classList.contains('slide') : null;
  const oldThumbs = new Map([...SHAPE.root.querySelectorAll('.sh-thumb')].map((thumb) => [thumb.dataset.index, thumb.querySelector('img')]));
  const runs = shapeRuns();
  const focus = SHAPE.focus || shapeFocusKey(document.activeElement);
  SHAPE.focus = '';
  const keep = [...SHAPE.root.children].find((child) => child.classList.contains('sh-side'));
  if (keep) {
    keep.querySelectorAll('.sh-format').forEach((row) => {
      const on = row.dataset.format === SHAPE.format;
      row.classList.toggle('sel', on);
      row.setAttribute('aria-pressed', String(on));
    });
    [...SHAPE.root.children].forEach((child) => child !== keep && child.remove());
    const tall = keep.offsetHeight;
    const was = keep.querySelector('.sh-rows');
    if (was && SHAPE.format === 'slides') shapeSync(was);
    else {
      const rows = shapeOptions();
      if (was) was.remove();
      if (rows) keep.append(rows);
      if (rows) rows.classList.add('sh-rows-in');
    }
    SHAPE.root.prepend(shapeCentre());
    shapeGrow(keep, tall);
  } else SHAPE.root.replaceChildren(shapeCentre(), h('aside', { class: 'sh-side' }, shapeFormats(), shapeOptions()));
  const frame = SHAPE.root.querySelector('.sh-frame:not(.sh-ghost)');
  const now = frame && frame.querySelector(':scope > :is(img, .sh-standin)');
  const same = oldFrame && now && oldFrame.tagName === now.tagName && oldFrame.getAttribute('src') === now.getAttribute('src');
  if (oldFrame && now && !same && wasSlides === frame.classList.contains('slide')) shapeFade(frame, oldFrame);
  SHAPE.root.querySelectorAll('.sh-thumb').forEach((thumb) => {
    const old = oldThumbs.get(thumb.dataset.index);
    const img = thumb.querySelector('img');
    if (old && img && old.getAttribute('src') !== img.getAttribute('src')) shapeFade(thumb, old);
  });
  const next = SHAPE.root.querySelector('.sh-strip');
  if (next) next.scrollLeft = scroll;
  const dealing = [...runs.keys()].some((key) => key.startsWith('sh-thumb-in'));
  if (next && (!oldThumbs.size || dealing) && next.querySelector('.sh-thumb')) next.classList.add('sh-deal');
  shapeRuns().forEach(({ run }, key) => {
    const old = runs.get(key);
    if (old && old.run !== run && old.at !== null) run.currentTime = old.at;
  });
  glideMark(SHAPE.root.querySelector('.sh-formats'), SHAPE.root.querySelector('.sh-format.sel'), 'sh-format-mark', pick);
  const chosen = SHAPE.root.querySelector('.sh-swatch.on');
  if (chosen && had && chosen.dataset.theme !== had) chosen.classList.add('just');
  shapeFit();
  shapeReveal(false);
  const target = focus && shapeFocusFind(focus);
  if (target && document.activeElement !== target) target.focus({ preventScroll: true });
}

function shapeRuns() {
  const runs = new Map();
  SHAPE.root.getAnimations({ subtree: true }).forEach((run) => {
    const target = run.effect && run.effect.target;
    const name = run.animationName || '';
    if (target && /^sh-(side|frame|thumb|mark|row|count)-in$/.test(name)) runs.set(`${name}:${target.dataset.index || target.dataset.row || ''}`, { run, at: run.currentTime });
  });
  return runs;
}

function shapeGrow(box, from) {
  const to = box.offsetHeight;
  if (!from || Math.abs(to - from) < 1 || motionCalm()) return;
  box.getAnimations().forEach((run) => run.id === 'sh-grow' && run.cancel());
  const run = box.animate([{ height: `${from}px` }, { height: `${to}px` }], { duration: tierPace(460, 340), easing: 'cubic-bezier(0.16, 1, 0.3, 1)' });
  run.id = 'sh-grow';
}

function shapeReveal(smooth) {
  const thumb = SHAPE.root && SHAPE.root.querySelector('.sh-thumb.on');
  if (!thumb) return;
  const strip = thumb.parentElement;
  const edge = strip.classList.contains('over') ? 55 : 13;
  const left = thumb.offsetLeft;
  let to = strip.scrollLeft;
  if (left - edge < strip.scrollLeft) to = left - edge;
  else if (left + thumb.offsetWidth + edge > strip.scrollLeft + strip.clientWidth) to = left + thumb.offsetWidth + edge - strip.clientWidth;
  if (to !== strip.scrollLeft) strip.scrollTo({ left: to, behavior: smooth && !pagerCalm() ? 'smooth' : 'instant' });
  shapeEdges(strip);
}

function shapeStripMark(glide) {
  const strip = SHAPE.root && SHAPE.root.querySelector('.sh-strip');
  const mark = strip && strip.querySelector('.sh-strip-mark');
  const thumb = strip && strip.querySelector('.sh-thumb.on');
  if (!mark || !thumb) return;
  const calm = !glide || pagerCalm() || !mark.style.width;
  if (calm) mark.classList.add('snap');
  mark.style.setProperty('--i', Math.min(Number(thumb.dataset.index) || 0, 8));
  mark.style.width = `${thumb.offsetWidth}px`;
  mark.style.height = `${thumb.offsetHeight}px`;
  mark.style.transform = `translate(${thumb.offsetLeft}px, ${thumb.offsetTop - 6}px)`;
  if (calm) {
    mark.getBoundingClientRect();
    mark.classList.remove('snap');
  }
}

function shapeMarks() {
  const count = shapePages().length;
  SHAPE.root.querySelectorAll('.sh-thumb').forEach((thumb, at) => {
    thumb.classList.toggle('on', at === SHAPE.index);
    thumb.setAttribute('aria-current', String(at === SHAPE.index));
  });
  shapeStripMark(true);
  const stage = SHAPE.root.querySelector('.sh-stage');
  pagerEnds(stage, SHAPE.index, count);
  pagerRoll(stage && stage.querySelector('.pg-count'), SHAPE.index, count);
}

function shapeLean(px) {
  const frame = SHAPE.root && SHAPE.root.querySelector('.sh-frame:not(.sh-ghost)');
  if (!frame || SHAPE.turning) return;
  const count = shapePages().length;
  const end = (px > 0 && SHAPE.index >= count - 1) || (px < 0 && SHAPE.index <= 0);
  const shift = pagerCalm() ? 0 : Math.max(-60, Math.min(60, -px * (end ? 0.14 : 0.32)));
  frame.classList.toggle('leaning', shift !== 0);
  frame.style.transform = shift ? `translateX(${shift}px)` : '';
  frame.dataset.lean = String(shift);
}

function shapeBump(dir) {
  const frame = SHAPE.root && SHAPE.root.querySelector('.sh-frame:not(.sh-ghost)');
  if (!frame || SHAPE.turning) return;
  const from = parseFloat(frame.dataset.lean || '0');
  frame.classList.remove('leaning');
  frame.style.transform = '';
  frame.dataset.lean = '0';
  if (pagerCalm()) return;
  frame.animate([{ transform: `translateX(${from}px)` }, { transform: `translateX(${-dir * 16}px)`, offset: 0.35 }, { transform: 'translateX(0)' }], { duration: 420, easing: 'ease-out' });
}

function shapeGo(index) {
  const pages = shapePages();
  if (!pages.length || !SHAPE.root) return false;
  const next = Math.max(0, Math.min(pages.length - 1, index));
  if (next === SHAPE.index) {
    if (index !== next) shapeBump(Math.sign(index - next));
    else shapeLean(0);
    return false;
  }
  SHAPE.index = next;
  if (SHAPE.turning) SHAPE.rush = true;
  shapeMarks();
  shapeReveal(true);
  shapeTurn();
  return true;
}

async function shapeTurn() {
  if (SHAPE.turning) return;
  SHAPE.turning = true;
  SHAPE.turns = (SHAPE.turns || 0) + 1;
  try {
    while (SHAPE.root && SHAPE.shown !== SHAPE.index) {
      const from = SHAPE.shown;
      const to = SHAPE.index;
      const rush = Boolean(SHAPE.rush);
      SHAPE.shown = to;
      SHAPE.rush = false;
      await shapeSwap(from, to, rush);
    }
  } finally {
    SHAPE.turning = false;
  }
}

async function shapeSwap(from, to, rush) {
  const page = shapePages()[to];
  const stage = SHAPE.root && SHAPE.root.querySelector('.sh-stage');
  const frame = stage && stage.querySelector('.sh-frame:not(.sh-ghost)');
  if (!page || !frame) return;
  stage.querySelectorAll('.sh-ghost').forEach((node) => node.remove());
  const ghost = frame.cloneNode(true);
  ghost.classList.add('sh-ghost');
  ghost.classList.remove('leaning');
  ghost.setAttribute('aria-hidden', 'true');
  ghost.style.left = `${frame.offsetLeft}px`;
  ghost.style.top = `${frame.offsetTop}px`;
  frame.after(ghost);
  const img = h('img', { src: page.url, alt: shapeName(to), draggable: 'false' });
  frame.querySelectorAll('img, .sh-empty, .sh-standin').forEach((node) => node.remove());
  frame.append(img);
  frame.classList.remove('leaning');
  frame.style.transform = '';
  stage.classList.add('turning');
  shapeFit();
  const dir = Math.sign(to - from) || 1;
  const kind = Math.abs(to - from) > 1 ? 'far' : 'slide';
  try {
    if (!(img.complete && img.naturalWidth)) {
      ghost.style.zIndex = '2';
      frame.dataset.lean = '0';
      await Promise.race([img.decode().catch(() => null), new Promise((resolve) => setTimeout(resolve, 1500))]);
      if (ghost.isConnected) await pagerMove(ghost, frame, dir, 'fade', 0, rush);
    } else {
      const box = SHAPE.root.querySelector('.sh-centre').getBoundingClientRect();
      const rect = frame.getBoundingClientRect();
      const distance = Math.max(rect.right - box.left, box.right - rect.left) + 16;
      await pagerMove(ghost, frame, dir, kind, distance, rush);
    }
  } finally {
    ghost.remove();
    frame.dataset.lean = '0';
    if (stage.isConnected && !stage.querySelector('.sh-ghost')) stage.classList.remove('turning');
  }
}

function shapePick(format) {
  if (format === SHAPE.format) return;
  SHAPE.format = format;
  SHAPE.index = 0;
  SHAPE.error = '';
  SHAPE.waiting = false;
  SHAPE.seq += 1;
  shapeStopWaiting();
  shapeRemember();
  shapePaint();
  if (typeof exportMain === 'function') exportMain();
  if (format === 'slides') shapeLoadDeck();
}

function shapeSet(key, value) {
  if (SHAPE[key] === value) {
    SHAPE.focus = '';
    return;
  }
  SHAPE[key] = value;
  shapeRemember();
  shapeLoadDeck();
}

function shapeImage(url) {
  return new Promise((resolve) => Object.assign(new Image(), { onload: resolve, onerror: resolve, src: url }));
}

async function shapeLoadDeck(retry = false) {
  const seq = ++SHAPE.seq;
  const key = shapeDeckKey();
  const known = SHAPE.decks.get(key);
  const fresh = known && known.source === S.source;
  if (fresh) {
    SHAPE.deck = known;
    SHAPE.error = '';
    SHAPE.waiting = false;
    SHAPE.index = Math.min(SHAPE.index, known.pages.length - 1);
  } else {
    SHAPE.waiting = Boolean(SHAPE.deck);
    SHAPE.error = '';
  }
  shapePaint();
  if (typeof settle === 'function') await settle();
  if (seq !== SHAPE.seq) return;
  const source = S.source;
  const answer = await api('/api/slides_preview', { path: S.path, theme: SHAPE.theme, density: SHAPE.density }).catch(() => ({ error: 'Could not draw the slides' }));
  if (seq !== SHAPE.seq || !SHAPE.root) return;
  if (!answer || answer.error || !answer.pages || !answer.pages.length) {
    if (fresh && !retry) return;
    SHAPE.waiting = false;
    SHAPE.deck = null;
    SHAPE.error = String((answer && answer.error) || 'Could not make slides').replace(/^\w+: /, '');
    shapePaint();
    return;
  }
  const deck = { ...answer, source };
  SHAPE.decks.set(key, deck);
  if (fresh && known.key === deck.key) return;
  const index = Math.min(SHAPE.index, deck.pages.length - 1);
  await shapeImage(deck.pages[index].url);
  if (seq !== SHAPE.seq || !SHAPE.root) return;
  SHAPE.deck = deck;
  SHAPE.index = index;
  SHAPE.waiting = false;
  shapePaint();
}

function shapeExportSlides() {
  return exportAs('slides');
}

function shapeBlocked(event) {
  const target = event.target;
  if (target && target.closest && target.closest('input, textarea, select, [contenteditable="true"], .menu, .fmenu')) return true;
  if (target && target.closest && target.closest('[role=radiogroup]') && event.key !== 'Escape') return true;
  if (typeof openMenu !== 'undefined' && openMenu) return true;
  if (typeof CMD !== 'undefined' && CMD.open) return true;
  if (typeof HIST !== 'undefined' && HIST.root) return true;
  return Boolean(document.querySelector('.menu:not([hidden]):not(.leaving), .fmenu:not(.leaving), .cmd-back:not(.leaving), .keys-back:not(.leaving), #helpSheet:not(.leaving)'));
}

function shapeKeys(event) {
  if (!SHAPE.root) return;
  if (document.documentElement.classList.contains('home')) {
    closeShape();
    return;
  }
  if (shapeBlocked(event)) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    event.stopPropagation();
    closeShape();
    return;
  }
  const move = pagerKey(event);
  if (!move) return;
  event.preventDefault();
  event.stopPropagation();
  shapeGo(move.step ? SHAPE.index + move.step : Math.min(move.to, shapePages().length - 1));
}

function openShape(format) {
  if (!S.name || document.documentElement.classList.contains('home')) return;
  if (typeof closeProof === 'function') closeProof();
  if (typeof closeHistory === 'function') closeHistory();
  if (S.settingsOpen && typeof closeSettings === 'function') closeSettings();
  if (typeof closeEditor === 'function' && S.edit) closeEditor(true);
  if (typeof closeMenu === 'function') closeMenu();
  if (typeof FLOW !== 'undefined' && FLOW.editor) FLOW.editor.commands.blur();
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  shapeRestore();
  if (SHAPE_FORMATS.some((item) => item.id === format)) SHAPE.format = format;
  SHAPE.index = 0;
  SHAPE.error = '';
  SHAPE.waiting = false;
  SHAPE.deck = SHAPE.decks.get(shapeDeckKey()) || null;
  if (!SHAPE.root) {
    SHAPE.root = h('section', { id: 'shape', 'aria-label': 'Shape' });
    document.body.append(SHAPE.root);
    document.addEventListener('keydown', shapeKeys, true);
    SHAPE.watch = new ResizeObserver(() => requestAnimationFrame(shapeFit));
    SHAPE.watch.observe(SHAPE.root);
  }
  document.documentElement.classList.add('shape-open');
  SHAPE.root.classList.add('sh-enter');
  clearTimeout(SHAPE.enterTimer);
  SHAPE.enterTimer = setTimeout(shapeEntered, 900);
  shapePaint();
  if (typeof exportMain === 'function') exportMain();
  if (SHAPE.format === 'slides') shapeLoadDeck();
}

function shapeEntered() {
  const root = SHAPE.root;
  SHAPE.enterTimer = 0;
  if (!root || !root.classList.contains('sh-enter')) return;
  const running = root.getAnimations({ subtree: true }).filter((item) => /^sh-(side|frame)-in$/.test(item.animationName || ''));
  if (!running.length) {
    root.classList.remove('sh-enter');
    return;
  }
  Promise.all(running.map((item) => item.finished.catch(() => null))).then(() => {
    if (SHAPE.root === root && !SHAPE.enterTimer) shapeEntered();
  });
}

function closeShape() {
  SHAPE.seq += 1;
  shapeStopWaiting();
  clearTimeout(SHAPE.enterTimer);
  if (!SHAPE.root) return;
  if (SHAPE.watch) SHAPE.watch.disconnect();
  SHAPE.watch = null;
  SHAPE.root.remove();
  SHAPE.root = null;
  SHAPE.waiting = false;
  document.documentElement.classList.remove('shape-open');
  document.removeEventListener('keydown', shapeKeys, true);
  if (typeof exportMain === 'function') exportMain();
}

window.openShape = openShape;
window.closeShape = closeShape;
