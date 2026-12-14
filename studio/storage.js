const STORE = { info: null };

async function storageLine() {
  const hero = document.querySelector('#start .hero');
  if (!hero) return;
  let line = document.getElementById('storageLine');
  if (!line) {
    line = h('div', { id: 'storageLine', class: 'storage-line' });
    hero.querySelector('.home-start').append(line);
  }
  const info = await api('/api/storage').catch(() => null);
  if (!info || info.error) {
    line.hidden = true;
    return;
  }
  STORE.info = info;
  const best = (info.options || []).find((item) => item.kind !== 'local');
  line.hidden = false;
  line.className = `storage-line ${info.cloud ? 'safe' : best ? 'nudge' : 'plain'}`;
  const text = info.cloud ? `Backed up in <b>${info.service}</b>` : 'Saved only on this computer';
  const mark = info.cloud ? 'cloud' : info.icon || 'laptop';
  const say = !info.cloud && info.label ? h('span', { class: 'storage-text', text: info.label }) : h('span', { class: 'storage-text', html: text });
  const change = !info.cloud && best
    ? h('button', { type: 'button', class: 'storage-link pill quiet small', text: `Back up with ${best.name}`, onclick: () => storageSheet(best.path) })
    : h('button', { type: 'button', class: 'storage-link pill quiet small', text: 'Change', onclick: () => storageSheet() });
  line.replaceChildren(h('span', { class: 'storage-icon', html: icon(mark, 16) }), say, ...(info.folders === false ? [] : [change]));
}

function storageShort(path) {
  const parts = String(path).split(/[\\/]/).filter(Boolean);
  if (parts.length <= 4) return path;
  const slash = String(path).includes('\\') ? '\\' : '/';
  return [parts[0], '\u2026', ...parts.slice(-2)].join(slash);
}

function storageClose() {
  conceal(document.querySelector('#storageSheet:not(.leaving)'), true);
}

function storageSheet(preferred) {
  const info = STORE.info;
  if (!info) return;
  storageClose();
  let picked = preferred || info.current;
  const options = [...(info.options || [])];
  if (!options.some((item) => item.path === info.current)) options.unshift({ kind: info.cloud || 'other', name: info.service || 'Current folder', path: info.current, exists: true });
  const list = h('div', { class: 'storage-list' });
  const move = h('input', { type: 'checkbox', checked: true });
  const moveRow = h('label', { class: 'storage-move' }, move, h('span', { text: `Move my ${info.count} ${info.count === 1 ? 'document' : 'documents'} there too` }));
  const go = h('button', { type: 'button', class: 'pill solid', text: 'Use this folder' });
  const mark = () => {
    list.querySelectorAll('.storage-option[data-path]').forEach((row) => {
      const on = row.dataset.path === picked;
      row.classList.toggle('on', on);
      row.setAttribute('aria-checked', String(on));
    });
    const same = picked === info.current;
    moveRow.hidden = same || !info.count;
    go.disabled = same;
  };
  const paint = () => {
    list.replaceChildren(
      ...options.map((item) => {
        const row = h(
          'button',
          { type: 'button', class: 'storage-option list-row', role: 'radio', 'aria-checked': 'false', 'data-kind': item.kind, 'data-path': item.path },
          h('span', { class: 'storage-dot' }),
          h('span', { class: 'storage-option-main' }, h('b', { text: item.name }), h('span', { text: storageShort(item.path), title: item.path })),
          h('span', { class: 'storage-option-tag', text: item.path === info.current ? 'Current' : item.kind === 'local' ? 'No backup' : 'Backed up' }),
        );
        row.addEventListener('click', () => {
          picked = item.path;
          mark();
        });
        return row;
      }),
    );
    if (typeof chooseFiles === 'function') {
      const other = h('button', { type: 'button', class: 'storage-option list-row other' }, h('span', { class: 'storage-dot' }), h('span', { class: 'storage-option-main' }, h('b', { text: 'Choose another folder…' })), h('span', { class: 'storage-option-tag', html: icon('folder', 16) }));
      other.addEventListener('click', async () => {
        const [chosen] = (await chooseFiles({ folder: true, title: 'Where your documents live', purpose: 'storage' })) || [];
        const folder = chosen && chosen.path;
        if (!folder) return;
        if (!options.some((item) => item.path === folder)) options.push({ kind: 'other', name: folder.split(/[\\/]/).pop() || folder, path: folder, exists: true });
        picked = folder;
        paint();
      });
      list.append(other);
    }
    mark();
  };
  go.addEventListener('click', async () => {
    if (go.classList.contains('busy')) return;
    go.classList.add('busy');
    const answer = await api('/api/storage_set', { path: picked, move: !moveRow.hidden && move.checked }).catch(() => ({ error: 'Could not change where documents are kept' }));
    go.classList.remove('busy');
    if (answer.error) {
      toast(answer.error.replace(/^\w+: /, ''), true);
      return;
    }
    storageClose();
    STORE.info = answer;
    toast(answer.cloud ? `Backed up in ${answer.service}` : 'Saved in the new folder');
    storageLine();
    const state = await fetch('/api/state').then((reply) => reply.json()).catch(() => null);
    if (state && !state.open) showStart(state);
  });
  paint();
  const back = h('div', { id: 'storageSheet', class: 'keys-back' });
  list.setAttribute('role', 'radiogroup');
  list.setAttribute('aria-label', 'Where your documents are saved');
  list.addEventListener('keydown', (event) => {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    const rows = [...list.querySelectorAll('.storage-option')];
    const at = rows.indexOf(document.activeElement);
    if (at < 0) return;
    event.preventDefault();
    rows[(at + (event.key === 'ArrowDown' ? 1 : -1) + rows.length) % rows.length].focus();
  });
  const card = h(
    'div',
    { class: 'keys-card storage-card' },
    h('div', { class: 'keys-head' }, h('span', { text: 'Where your documents are saved' }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: storageClose })),
    list,
    moveRow,
    h('div', { class: 'storage-foot' }, h('button', { type: 'button', class: 'pill ghost', text: 'Cancel', onclick: storageClose }), go),
  );
  back.append(card);
  back.addEventListener('mousedown', (event) => {
    if (event.target === back) storageClose();
  });
  document.body.append(back);
}

document.addEventListener(
  'keydown',
  (event) => {
    if (event.key === 'Escape' && document.querySelector('#storageSheet:not(.leaving)')) {
      event.preventDefault();
      event.stopPropagation();
      storageClose();
    }
  },
  true,
);

function conflictFolder() {
  const path = String(S.path || '');
  return path.slice(0, Math.max(path.lastIndexOf('\\'), path.lastIndexOf('/')) + 1);
}

function conflictAsk() {
  if (STORE.asking || !S.name) return;
  STORE.asking = true;
  const done = () => {
    STORE.asking = false;
    conceal(back, true);
  };
  const both = h('button', { type: 'button', class: 'pill solid', text: 'Keep both' });
  const theirs = h('button', { type: 'button', class: 'pill ghost', text: 'Use the other version' });
  both.addEventListener('click', async () => {
    const answer = await api('/api/resolve', { mode: 'both', source: S.source }).catch(() => ({}));
    savedSource = S.source;
    done();
    const copy = answer.copy;
    toast(copy ? `Saved both. The other version is the document “${copy}”.` : 'Saved.', false, copy ? [{ label: 'Open it', run: () => openPath(`${conflictFolder()}${copy}.txt`) }] : []);
  });
  theirs.addEventListener('click', async () => {
    await api('/api/resolve', { mode: 'theirs', source: S.source }).catch(() => ({}));
    done();
    savedSource = null;
    await openPath(S.path);
    toast('Switched to the other version. Yours is kept in Saved versions.', false, [{ label: 'Versions', run: () => openVersions() }]);
  });
  const back = h('div', { id: 'conflictSheet', class: 'keys-back' });
  back.append(
    h(
      'div',
      { class: 'keys-card storage-card' },
      h('div', { class: 'keys-head' }, h('span', { text: 'This document was changed somewhere else' })),
      h('div', { class: 'conflict-choices' },
        h('div', {}, h('b', { text: 'Keep both' }), h('span', { text: 'The other version is saved beside yours.' })),
        h('div', {}, h('b', { text: 'Use the other version' }), h('span', { text: 'Yours stays in Saved versions.' })),
      ),
      h('div', { class: 'storage-foot' }, theirs, both),
    ),
  );
  document.body.append(back);
}

async function diskCheck() {
  if (!S.name || document.documentElement.classList.contains('home') || STORE.asking || STORE.checking) return;
  if (S.dirty || S.source !== savedSource || (typeof FLOW !== 'undefined' && FLOW.pop)) return;
  STORE.checking = true;
  try {
    const answer = await api('/api/disk');
    if (answer && answer.changed && S.source === savedSource && !S.dirty) {
      await openPath(S.path);
      toast('Updated with changes made somewhere else.');
    }
  } catch (error) {
    return;
  } finally {
    STORE.checking = false;
  }
}

window.addEventListener('focus', diskCheck);
setInterval(diskCheck, 20000);
