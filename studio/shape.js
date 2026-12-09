const SHAPE = { root: null, format: 'slides', theme: 'midnight', density: 'balanced', index: 0, decks: new Map(), deck: null, error: '', seq: 0, busy: false, watch: null };

Object.assign(ICON_SET, {
  shapeView: '<rect x="3" y="4" width="8" height="10" rx="1.5"/><rect x="13" y="4" width="8" height="6" rx="1.5"/><rect x="13" y="12" width="8" height="8" rx="1.5"/><rect x="3" y="16" width="8" height="4" rx="1.5"/>',
  shapePdf: '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M9 13h6M9 17h4"/>',
  shapeWord: '<path d="M14 3H6v18h12V7z"/><path d="M14 3v4h4M8.5 11l1.2 5 1.3-4 1.3 4 1.2-5"/>',
  shapeSlides: '<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M12 16v4M8 20h8"/>',
  shapePoster: '<rect x="5" y="3" width="14" height="18" rx="1.5"/><path d="M8 7h8M8 11h8M8 15h5"/>',
  shapeWeb: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  shapeExport: '<path d="M12 15V3"/><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/>',
});

const SHAPE_FORMATS = [
  { id: 'pdf', label: 'Document', icon: 'shapePdf' },
  { id: 'docx', label: 'Word', icon: 'shapeWord' },
  { id: 'slides', label: 'Slides', icon: 'shapeSlides' },
  { id: 'poster', label: 'Poster', icon: 'shapePoster', note: 'A3 · one page', soon: true },
  { id: 'web', label: 'Web page', icon: 'shapeWeb', note: 'Share a link', soon: true },
];

const SHAPE_THEMES = [
  { id: 'midnight', label: 'Midnight', bg: '#15172a', ink: '#c9cdea', mark: '#ffe45c' },
  { id: 'paper', label: 'Paper', bg: '#fdfcf9', ink: '#454a62', mark: '#5866c4' },
  { id: 'sand', label: 'Sand', bg: '#f4efe6', ink: '#5a4a3c', mark: '#b5523b' },
  { id: 'forest', label: 'Forest', bg: '#0f2a24', ink: '#c3dccf', mark: '#7fd49b' },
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
  SHAPE.format = pick('format', SHAPE_FORMATS.filter((item) => !item.soon).map((item) => item.id), 'slides');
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

function shapeNote(format) {
  if (format.note) return format.note;
  const pages = (S.pages || []).length;
  if (format.id === 'pdf') return pages ? `PDF · ${pages} ${pages === 1 ? 'page' : 'pages'}` : 'PDF';
  if (format.id === 'docx') return '.docx · editable';
  const deck = SHAPE.decks.get(shapeDeckKey());
  return deck && deck.source === S.source ? `${deck.slides} ${deck.slides === 1 ? 'slide' : 'slides'} · notes` : '16:9 · notes';
}

function shapeFormats() {
  const list = SHAPE_FORMATS.map((format) => {
    const row = h(
      'button',
      { type: 'button', class: `sh-format${format.id === SHAPE.format ? ' on' : ''}${format.soon ? ' soon' : ''}`, 'data-format': format.id, disabled: format.soon ? 'disabled' : null },
      h('span', { class: 'sh-sq', html: icon(format.icon, 18) }),
      h('span', { class: 'sh-name' }, h('b', { text: format.label }), h('small', { text: shapeNote(format) })),
      format.soon ? h('em', { class: 'sh-soon', text: 'Soon' }) : null,
    );
    if (!format.soon) row.addEventListener('click', () => shapePick(format.id));
    return row;
  });
  return h('aside', { class: 'sh-formats' }, h('div', { class: 'sh-label', text: 'One piece of work' }), ...list);
}

function shapeFacts(rows) {
  return h(
    'div',
    { class: 'sh-facts' },
    rows.filter((row) => row[1]).map(([label, value]) => h('div', { class: 'sh-fact' }, h('span', { text: label }), h('b', { text: value }))),
  );
}

function shapeGroup(label, ...kids) {
  return h('div', { class: 'sh-group' }, h('div', { class: 'sh-label', text: label }), ...kids);
}

function shapeOptions() {
  const words = Number(S.words) || 0;
  const pages = (S.pages || []).length;
  const paper = (typeof headerValue === 'function' && headerValue('paper')) || (S.settings && S.settings.paper) || 'A4';
  let groups = [];
  let action = null;
  if (SHAPE.format === 'slides') {
    const swatches = h(
      'div',
      { class: 'sh-swatches', role: 'radiogroup', 'aria-label': 'Theme' },
      SHAPE_THEMES.map((theme) => {
        const swatch = h(
          'button',
          { type: 'button', class: `sh-swatch${theme.id === SHAPE.theme ? ' on' : ''}`, 'data-theme': theme.id, title: theme.label, role: 'radio', 'aria-checked': String(theme.id === SHAPE.theme), style: `--bg:${theme.bg};--ink:${theme.ink};--mark:${theme.mark}` },
          h('i'),
          h('i'),
        );
        swatch.addEventListener('click', () => shapeSet('theme', theme.id));
        return swatch;
      }),
    );
    const segment = h(
      'div',
      { class: 'sh-seg', role: 'radiogroup', 'aria-label': 'Text per slide' },
      SHAPE_DENSITIES.map(([value, label]) => {
        const button = h('button', { type: 'button', class: value === SHAPE.density ? 'on' : '', 'data-density': value, role: 'radio', 'aria-checked': String(value === SHAPE.density), text: label });
        button.addEventListener('click', () => shapeSet('density', value));
        return button;
      }),
    );
    const deck = SHAPE.deck;
    groups = [shapeGroup('Theme', swatches), shapeGroup('Text per slide', segment), shapeGroup('Deck', shapeFacts([...(deck ? [['Slides', String(deck.slides)]] : []), ['Size', '16:9'], ['Speaker notes', '.txt']]))];
    action = ['Export slides', shapeExportSlides];
  } else if (SHAPE.format === 'docx') {
    groups = [shapeGroup('Document', shapeFacts([['Words', words ? words.toLocaleString() : ''], ['Paper', paper], ['Opens in', 'Word, Docs']]))];
    action = ['Export Word', () => exportAs('docx')];
  } else {
    groups = [shapeGroup('Document', shapeFacts([['Pages', pages ? String(pages) : ''], ['Words', words ? words.toLocaleString() : ''], ['Paper', paper]]))];
    action = ['Export PDF', () => exportAs('pdf')];
  }
  const go = h('button', { type: 'button', class: `sh-go${SHAPE.busy ? ' busy' : ''}`, html: `${icon('shapeExport', 18)}<span>${action[0]}</span>` });
  go.addEventListener('click', action[1]);
  return h('aside', { class: 'sh-options' }, h('div', { class: 'sh-groups' }, groups), go);
}

function shapeCentre() {
  const pages = shapePages();
  const slides = SHAPE.format === 'slides';
  const frame = h('div', { class: `sh-frame${slides ? ' slide' : ' page'}` });
  const theme = shapeTheme();
  if (slides) frame.style.background = theme.bg;
  const page = pages[Math.min(SHAPE.index, pages.length - 1)];
  if (page) frame.append(h('img', { src: page.url, alt: '', draggable: 'false' }));
  else if (SHAPE.error) frame.append(h('div', { class: 'sh-empty bad', text: SHAPE.error }));
  else frame.append(h('div', { class: `sh-empty${slides && /^(midnight|forest)$/.test(theme.id) ? ' dark' : ''}`, text: slides ? 'Making slides…' : 'Making pages…' }));
  SHAPE.shown = SHAPE.index;
  const stage = h('div', { class: `sh-stage${SHAPE.waiting ? ' waiting' : ''}` }, frame);
  if (pages.length) {
    const arrows = pagerArrows(stage, () => stage.querySelector('.sh-frame:not(.sh-ghost)'), (dir) => shapeGo(SHAPE.index + dir), slides ? ['Previous slide', 'Next slide'] : ['Previous page', 'Next page']);
    stage.append(...arrows, pagerCount(Math.min(SHAPE.index, pages.length - 1), pages.length));
    pagerEnds(stage, SHAPE.index, pages.length);
    pagerSwipe(stage, (dir) => shapeGo(SHAPE.index + dir), shapeLean);
  }
  const strip = h(
    'div',
    { class: `sh-strip${slides ? ' slides' : ' pages'}`, onwheel: shapeWheel, onscroll: (event) => shapeEdges(event.currentTarget) },
    pages.map((item, index) => {
      const thumb = h('button', { type: 'button', class: `sh-thumb${index === SHAPE.index ? ' on' : ''}`, title: `${slides ? 'Slide' : 'Page'} ${index + 1}`, style: `aspect-ratio:${item.w} / ${item.h}` }, h('img', { src: item.url, alt: '', draggable: 'false' }));
      thumb.addEventListener('click', () => shapeGo(index));
      thumb.addEventListener('mousedown', (event) => event.preventDefault());
      return thumb;
    }),
    pages.length ? h('span', { class: 'sh-strip-mark', 'aria-hidden': 'true' }) : null,
  );
  return h('main', { class: 'sh-centre' }, stage, strip);
}

function shapeFit() {
  if (!SHAPE.root) return;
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

function shapeMark(box, target, kind, before) {
  if (!box || !target) return;
  glideMark(box, target, kind, before);
}

function shapePaint() {
  if (!SHAPE.root) return;
  const strip = SHAPE.root.querySelector('.sh-strip');
  const scroll = strip ? strip.scrollLeft : 0;
  const seg = shapeMarkAt(SHAPE.root.querySelector('.sh-seg-thumb'));
  const pick = shapeMarkAt(SHAPE.root.querySelector('.sh-format-mark'));
  const swatch = SHAPE.root.querySelector('.sh-swatch.on');
  const had = swatch ? swatch.dataset.theme : null;
  const before = SHAPE.root.querySelector('.sh-frame img');
  const was = before ? before.getAttribute('src') : null;
  const keep = [...SHAPE.root.children].find((child) => child.classList.contains('sh-formats'));
  if (keep) {
    keep.querySelectorAll('.sh-format').forEach((row) => {
      row.classList.toggle('on', row.dataset.format === SHAPE.format);
      const format = SHAPE_FORMATS.find((item) => item.id === row.dataset.format);
      const note = row.querySelector('.sh-name small');
      if (format && note) note.textContent = shapeNote(format);
    });
    [...SHAPE.root.children].forEach((child) => child !== keep && child.remove());
    SHAPE.root.append(shapeCentre(), shapeOptions());
  } else SHAPE.root.replaceChildren(shapeFormats(), shapeCentre(), shapeOptions());
  const after = SHAPE.root.querySelector('.sh-frame img');
  if (was && after && after.getAttribute('src') !== was && !motionCalm()) after.animate([{ opacity: 0.35 }, { opacity: 1 }], { duration: 320, easing: MOTION_EASE });
  const next = SHAPE.root.querySelector('.sh-strip');
  if (next) next.scrollLeft = scroll;
  shapeMark(SHAPE.root.querySelector('.sh-seg'), SHAPE.root.querySelector('.sh-seg button.on'), 'sh-seg-thumb', seg);
  shapeMark(SHAPE.root.querySelector('.sh-formats'), SHAPE.root.querySelector('.sh-format.on'), 'sh-format-mark', pick);
  const now = SHAPE.root.querySelector('.sh-swatch.on');
  if (now && had && now.dataset.theme !== had) now.classList.add('just');
  shapeFit();
  shapeReveal(false);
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
  SHAPE.root.querySelectorAll('.sh-thumb').forEach((thumb, at) => thumb.classList.toggle('on', at === SHAPE.index));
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
  const img = h('img', { src: page.url, alt: '', draggable: 'false' });
  frame.querySelectorAll('img, .sh-empty').forEach((node) => node.remove());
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
      if (ghost.isConnected) await pagerMove(ghost, null, dir, 'fade', 0, rush);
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
  shapeRemember();
  shapePaint();
  if (format === 'slides') shapeLoadDeck();
}

function shapeSet(key, value) {
  if (SHAPE[key] === value) return;
  SHAPE[key] = value;
  shapeRemember();
  shapeLoadDeck();
}

async function shapeLoadDeck() {
  const seq = ++SHAPE.seq;
  const key = shapeDeckKey();
  const known = SHAPE.decks.get(key);
  if (known && known.source === S.source) {
    SHAPE.deck = known;
    SHAPE.error = '';
    SHAPE.waiting = false;
    SHAPE.index = Math.min(SHAPE.index, known.pages.length - 1);
    shapePaint();
    return;
  }
  SHAPE.waiting = Boolean(SHAPE.deck);
  SHAPE.error = '';
  shapePaint();
  if (typeof settle === 'function') await settle();
  if (seq !== SHAPE.seq) return;
  const source = S.source;
  const answer = await api('/api/slides_preview', { path: S.path, theme: SHAPE.theme, density: SHAPE.density }).catch((error) => ({ error: String(error) }));
  if (seq !== SHAPE.seq || !SHAPE.root) return;
  if (!answer || answer.error || !answer.pages) {
    SHAPE.waiting = false;
    SHAPE.deck = null;
    SHAPE.error = String((answer && answer.error) || 'Could not make slides').replace(/^\w+: /, '');
    shapePaint();
    return;
  }
  const deck = { ...answer, source };
  SHAPE.decks.set(key, deck);
  const index = Math.min(SHAPE.index, deck.pages.length - 1);
  await new Promise((resolve) => Object.assign(new Image(), { onload: resolve, onerror: resolve, src: deck.pages[index].url }));
  if (seq !== SHAPE.seq || !SHAPE.root) return;
  SHAPE.deck = deck;
  SHAPE.index = index;
  SHAPE.waiting = false;
  shapePaint();
}

async function shapeExportSlides() {
  if (SHAPE.busy || !S.path) return;
  SHAPE.busy = true;
  shapePaint();
  try {
    if (typeof settle === 'function') await settle();
    toast('Making your slides…');
    const answer = await api('/api/export_slides', { path: S.path, theme: SHAPE.theme, density: SHAPE.density }).catch((error) => ({ error: String(error) }));
    if (!answer || answer.error || !answer.path) {
      toast(String((answer && answer.error) || 'Could not export slides').replace(/^\w+: /, ''), true);
      return;
    }
    SHAPE.last = answer.path;
    toast(`Saved ${String(answer.path).split(/[\\/]/).pop()}`, false, [
      { label: 'Open', run: () => api('/api/open_path', { path: answer.path }) },
      { label: 'Show in folder', run: () => api('/api/reveal', { path: answer.path }) },
    ]);
  } finally {
    SHAPE.busy = false;
    shapePaint();
  }
}

function shapeKeys(event) {
  if (!SHAPE.root) return;
  if (document.documentElement.classList.contains('home')) {
    closeShape();
    return;
  }
  if (typeof CMD !== 'undefined' && CMD.open) return;
  if (event.target && event.target.closest && event.target.closest('input, textarea, [contenteditable="true"]')) return;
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
  if (SHAPE_FORMATS.some((item) => item.id === format && !item.soon)) SHAPE.format = format;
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
  SHAPE.enterTimer = setTimeout(() => SHAPE.root && SHAPE.root.classList.remove('sh-enter'), 900);
  shapePaint();
  if (SHAPE.format === 'slides') shapeLoadDeck();
}

function closeShape() {
  SHAPE.seq += 1;
  if (!SHAPE.root) return;
  if (SHAPE.watch) SHAPE.watch.disconnect();
  SHAPE.watch = null;
  SHAPE.root.remove();
  SHAPE.root = null;
  document.documentElement.classList.remove('shape-open');
  document.removeEventListener('keydown', shapeKeys, true);
}

window.openShape = openShape;
window.closeShape = closeShape;
