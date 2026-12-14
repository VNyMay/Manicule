const UPDATE = { info: null };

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
    note.replaceChildren(h('span', { class: 'update-dot bad' }), h('span', { text: plainError(progress.error) || 'The update could not be downloaded.' }), button('Try again', updateStart));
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
  if (typeof saveNow === 'function') await saveNow();
  const answer = await api('/api/update_install').catch(() => ({ error: 'Could not install the update' }));
  if (answer.error) {
    UPDATE.installing = false;
    toast(answer.error, true);
    return;
  }
  const back = h('div', { id: 'updatingSheet' }, h('div', { class: 'updating-card' }, h('span', { class: 'update-spin big' }), h('b', { text: `Updating to version ${UPDATE.info.latest}` }), h('span', { text: 'Manicule will close and open again by itself in about a minute. Your work is saved.' })));
  document.body.append(back);
}

function whatsNew(force = false) {
  const info = UPDATE.info;
  if (!info || !info.news || !info.news.items) return;
  const seen = localStorage.getItem('studio.seen-version');
  if (!force && !localStorage.getItem('studio.toured')) {
    localStorage.setItem('studio.seen-version', info.current);
    return;
  }
  if (!force && (seen === info.current || info.news.version !== info.current)) return;
  if (document.querySelector('#newsSheet:not(.leaving)')) return;
  if (!force && document.querySelector('.keys-back:not(.leaving), .tour, #gallery:not([hidden])')) return;
  localStorage.setItem('studio.seen-version', info.current);
  const back = h('div', { id: 'newsSheet', class: 'keys-back' });
  const card = h('div', { class: 'keys-card news-card' });
  card.append(
    h('div', { class: 'keys-head' }, h('span', { text: info.news.name ? `What's new in ${info.current} ${info.news.name}` : `What's new in ${info.current}` }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: () => conceal(back, true) })),
    h('div', { class: 'news-list' }, ...info.news.items.map(([title, text]) => h('div', { class: 'news-item' }, h('b', { text: title }), h('span', { text })))),
    h('div', { class: 'news-foot' }, h('button', { type: 'button', class: 'pill solid', text: 'Done', onclick: () => conceal(back, true) })),
  );
  back.append(card);
  back.addEventListener('mousedown', (event) => {
    if (event.target === back) conceal(back, true);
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
