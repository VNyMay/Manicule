const UPDATE = { info: null };
const NEWS_PAGE = 'https://github.com/VNyMay/Manicule/releases';

async function updateCheck() {
  try {
    UPDATE.info = await (await fetch('/api/update')).json();
  } catch (error) {
    return;
  }
  updateNote();
  whatsNew();
}

function updateNote() {
  const info = UPDATE.info;
  if (!info || !info.newer) return;
  let note = document.getElementById('updateNote');
  if (!note) {
    note = h('div', { id: 'updateNote' });
    document.body.append(note);
    document.getElementById('start').classList.add('has-update');
  }
  const progress = UPDATE.progress || info.progress || { stage: 'idle' };
  const button = (text, run, solid = true) => h('button', { type: 'button', class: `pill ${solid ? 'solid' : 'ghost'} small`, text, onclick: run });
  if (!info.canInstall) {
    note.replaceChildren(h('span', { class: 'update-dot' }), h('span', { text: `Version ${info.latest} is available` }), button('Download', () => api('/api/link', { url: info.url })));
  } else if (progress.stage === 'downloading') {
    const share = progress.total ? Math.min(100, Math.round((progress.done / progress.total) * 100)) : 0;
    note.replaceChildren(h('span', { class: 'update-spin' }), h('span', { text: `Downloading version ${info.latest}` }), h('span', { class: 'update-bar', style: `--p:${share}%` }, h('i')), h('span', { class: 'update-share', text: `${share}%` }));
  } else if (progress.stage === 'ready') {
    note.replaceChildren(h('span', { class: 'update-dot' }), h('span', { text: `Version ${info.latest} is ready` }), button('Restart to update', updateInstall));
  } else if (progress.stage === 'error') {
    note.replaceChildren(h('span', { class: 'update-dot bad' }), h('span', { text: plainError(progress.error) || 'Could not download the update' }), button('Try again', updateStart));
  } else {
    note.replaceChildren(h('span', { class: 'update-dot' }), h('span', { text: `Version ${info.latest} is available` }), button('Update', updateStart));
  }
}

async function updateStart() {
  if (UPDATE.starting) return;
  UPDATE.starting = true;
  UPDATE.progress = await api('/api/update_download').catch(() => ({ stage: 'error' }));
  UPDATE.starting = false;
  UPDATE.misses = 0;
  updateNote();
  clearInterval(UPDATE.timer);
  if (!UPDATE.progress || UPDATE.progress.stage !== 'downloading') return;
  UPDATE.timer = setInterval(updatePoll, 500);
}

async function updatePoll() {
  const answer = await api('/api/update_progress').catch(() => null);
  UPDATE.misses = answer ? 0 : (UPDATE.misses || 0) + 1;
  if (answer) UPDATE.progress = answer;
  else if (UPDATE.misses >= 6) UPDATE.progress = { stage: 'error' };
  updateNote();
  if (!UPDATE.progress || UPDATE.progress.stage !== 'downloading') clearInterval(UPDATE.timer);
}

async function updateInstall() {
  if (UPDATE.installing) return;
  UPDATE.installing = true;
  if (!(await savePart())) {
    UPDATE.installing = false;
    saveSay();
    return;
  }
  const answer = await api('/api/update_install').catch(() => ({ error: 'Could not install the update' }));
  if (answer.error) {
    UPDATE.installing = false;
    toast(answer.error, true);
    return;
  }
  const back = h('div', { id: 'updatingSheet' }, h('div', { class: 'updating-card' }, h('span', { class: 'update-spin big' }), h('b', { text: `Updating to version ${UPDATE.info.latest}` }), h('span', { text: 'Manicule reopens in about a minute. Your work is saved.' })));
  document.body.append(back);
}

const NEWS_GO = {
  mani: { can: () => typeof openSettings === 'function', run: () => openSettings('mani') },
  learn: { can: () => typeof learnCourse === 'function', run: () => learnCourse() },
  export: { can: () => newsDoc() && typeof openExportMenu === 'function', run: () => openExportMenu() },
  think: { can: () => newsDoc() && typeof modeSet === 'function', run: () => modeSet('think') },
};

function newsDoc() {
  return !!S.name && !document.documentElement.classList.contains('home');
}

function newsRow([title, text, more = {}], index, close) {
  const go = NEWS_GO[more.go];
  const live = go && go.can();
  const inside = [
    h('span', { class: 'news-tile' }, more.pose ? h('img', { src: `mani/${more.pose}.svg`, alt: '', draggable: 'false' }) : null),
    h('span', { class: 'news-words' }, h('b', { text: title }), h('span', { text })),
  ];
  if (!live) return h('div', { class: 'news-row', style: `--n:${index}` }, ...inside);
  return h('button', { type: 'button', class: 'news-row live', style: `--n:${index}`, onclick: () => close(go.run) }, ...inside, h('span', { class: 'news-go', html: icon('chevron', 16) }));
}

function newsArt(news, current) {
  const short = String(news.version || current || '').replace(/^(\d+\.\d+)\.0$/, '$1');
  return h(
    'div',
    { class: 'news-art', 'aria-hidden': 'true' },
    h('div', { class: 'news-mark' }, h('div', { class: 'news-big' }, ...[...short].map((c, i) => h('span', { text: c, style: `--n:${i}` })), h('i', { class: 'news-caret' })), h('i', { class: 'news-swipe' }), h('span', { class: 'news-hand' }, h('img', { class: 'news-hold', src: 'mani/hold.svg', alt: '', draggable: 'false' }), h('img', { class: 'news-point', src: 'mani/point.svg', alt: '', draggable: 'false' }))),
    news.name ? h('div', { class: 'news-name', text: news.name }) : null,
  );
}

function newsRest(rest) {
  const list = h('div', { class: 'news-rest' }, ...rest.map(([title, text]) => h('div', { class: 'news-small' }, h('b', { text: title }), h('span', { text }))));
  list.hidden = true;
  const more = h('button', { type: 'button', class: 'news-more', 'aria-expanded': 'false', html: `<span>${rest.length} more</span>${icon('chevron', 16)}` });
  more.addEventListener('click', () => {
    const open = list.hidden;
    more.setAttribute('aria-expanded', String(open));
    foldTo(list, open);
  });
  return [more, list];
}

function newsLater() {
  if (UPDATE.later) return;
  UPDATE.later = new MutationObserver(() => {
    clearTimeout(UPDATE.soon);
    UPDATE.soon = setTimeout(whatsNew, 900);
  });
  UPDATE.later.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
}

function whatsNew(force = false) {
  const info = UPDATE.info;
  if (!info || !info.news || !info.news.items) return;
  const seen = localStorage.getItem('studio.seen-version');
  const newcomer = !localStorage.getItem('studio.toured') || (typeof LEARN !== 'undefined' && LEARN.newcomer);
  if (!force && newcomer) {
    localStorage.setItem('studio.seen-version', info.current);
    return;
  }
  if (!force && typeof LEARN !== 'undefined' && (LEARN.run || LEARN.opening)) return;
  if (!force && (seen === info.current || info.news.version !== info.current)) return;
  if (document.querySelector('#newsSheet:not(.leaving)')) return;
  const home = document.documentElement.classList.contains('home');
  if (!force && (!home || document.querySelector(`${HOME_COVERS}, .fp-back`))) {
    newsLater();
    return;
  }
  if (UPDATE.later) UPDATE.later.disconnect();
  localStorage.setItem('studio.seen-version', info.current);
  const back = h('div', { id: 'newsSheet', class: 'keys-back' });
  const close = (then) => {
    conceal(back, true);
    if (typeof then === 'function') setTimeout(then, motionCalm() ? 0 : 160);
  };
  const main = info.news.items.filter((item) => item[2] && item[2].go);
  const rest = main.length ? info.news.items.filter((item) => !main.includes(item)) : [];
  const rows = main.length ? main : info.news.items;
  const card = h('div', { class: 'keys-card news-card', role: 'dialog', 'aria-modal': 'true', 'aria-label': `What's new in ${info.current}` });
  card.append(
    newsArt(info.news, info.current),
    h(
      'div',
      { class: 'news-side' },
      h('div', { class: 'keys-head' }, h('span', { text: "What's new" }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: () => close() })),
      h('div', { class: 'news-list' }, ...rows.map((item, index) => newsRow(item, index, close)), ...(rest.length ? newsRest(rest) : [])),
      h('div', { class: 'news-foot' }, h('button', { type: 'button', class: 'news-all', text: 'All changes', onclick: () => api('/api/link', { url: NEWS_PAGE }).catch(() => window.open(NEWS_PAGE, '_blank', 'noopener')) }), h('button', { type: 'button', class: 'pill solid', text: 'Done', onclick: () => close() })),
    ),
  );
  back.append(card);
  back.addEventListener('mousedown', (event) => {
    if (event.target === back) close();
  });
  document.body.append(back);
}

document.addEventListener('keydown', (event) => {
  const sheet = document.querySelector('#newsSheet:not(.leaving)');
  if (sheet && event.key === 'Escape') {
    event.preventDefault();
    event.stopPropagation();
    conceal(sheet, true);
  }
}, true);

window.addEventListener('load', () => setTimeout(updateCheck, 1500));
