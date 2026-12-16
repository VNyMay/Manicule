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
  if (info.folders === false) {
    await backupLine(line, info);
    return;
  }
  const best = (info.options || []).find((item) => item.kind !== 'local');
  line.hidden = false;
  line.className = `storage-line ${info.cloud ? 'safe' : best ? 'nudge' : 'plain'}`;
  const text = info.cloud ? `Backed up in <b>${info.service}</b>` : 'Saved only on this computer';
  const mark = info.cloud ? 'cloud' : info.icon || 'laptop';
  const say = !info.cloud && info.label ? h('span', { class: 'storage-text', text: info.label }) : h('span', { class: 'storage-text', html: text });
  const change = !info.cloud && best
    ? h('button', {
        type: 'button',
        class: 'storage-link pill quiet small',
        text: `Back up with ${best.name}`,
        onclick: () => {
          const service = (info.services || []).find((item) => !item.used && item.root === best.root);
          if (service) cloudAsk(service);
          else storageSheet(best.path);
        },
      })
    : h('button', { type: 'button', class: 'storage-link pill quiet small', text: 'Change', onclick: () => storageSheet() });
  line.replaceChildren(h('span', { class: 'storage-icon', html: icon(mark, 16) }), say, ...(info.folders === false ? await storageClouds() : [change]));
  storageCloudBack();
}

async function backupLine(line, info) {
  const back = await api('/api/backup_info').catch(() => null);
  line.hidden = false;
  if (!back || back.error) {
    line.className = 'storage-line plain';
    line.replaceChildren(h('span', { class: 'storage-icon', html: icon(info.icon || 'laptop', 16) }), h('span', { class: 'storage-text', text: info.label || 'Saved on this device' }));
    return;
  }
  STORE.backup = back;
  const pill = (text, run) => h('button', { type: 'button', class: 'storage-link pill quiet small', text, onclick: run });
  const stale = !back.last || Date.now() - back.last > 7 * 86400000;
  let text;
  let mark = info.icon || 'laptop';
  let tone = 'plain';
  const actions = [];
  if (back.folder && back.ready) {
    text = ['Backed up to ', h('b', { text: back.folder })];
    mark = 'cloud';
    tone = 'safe';
    actions.push(pill('Change', (event) => ctxOpen(event, [{ label: 'Back up now', run: () => backupNow() }, { label: 'Choose another folder', run: () => backupPickFolder() }, { label: 'Save a backup file', run: () => backupFile() }, { label: 'Restore a backup', run: () => backupRestore() }, { label: 'Stop backing up', run: () => backupStop(), danger: true }])));
  } else if (back.folder) {
    text = ['Backup to ', h('b', { text: back.folder }), ' is paused'];
    tone = 'nudge';
    actions.push(pill('Resume', () => backupNow()));
  } else {
    text = [back.last ? `${info.label || 'Saved on this device'} \u00b7 backed up ${timeAgo(back.last / 1000)}` : info.label || 'Saved on this device'];
    tone = stale && back.count ? 'nudge' : 'plain';
    const menu = [];
    if (back.canFolder) menu.push({ label: 'Back up to a folder', run: () => backupPickFolder() });
    menu.push({ label: back.canFolder ? 'Save a backup file' : 'Back up now', run: () => backupFile() });
    menu.push({ label: 'Restore a backup', run: () => backupRestore() });
    actions.push(pill('Back up', (event) => ctxOpen(event, menu)));
  }
  line.className = `storage-line ${tone}`;
  line.replaceChildren(h('span', { class: 'storage-icon', html: icon(mark, 16) }), h('span', { class: 'storage-text' }, ...text), ...actions, ...(await storageClouds()));
}

function backupAgain() {
  if (document.getElementById('storageLine') && STORE.info) backupLine(document.getElementById('storageLine'), STORE.info);
}

async function backupPickFolder() {
  const answer = await api('/api/backup_folder', {}).catch(() => ({ error: 'Could not do that' }));
  if (answer.cancelled) return;
  if (answer.error) toast(answer.error, true);
  else toast(`Backing up to ${answer.folder}`, 'ok');
  backupAgain();
}

async function backupNow() {
  const answer = await api('/api/backup_now', {}).catch(() => ({ error: 'Could not do that' }));
  if (answer.error || answer.ok === false) toast(answer.error || 'Allow access to keep backing up', true);
  else toast(`Backed up to ${answer.folder}`, 'ok');
  backupAgain();
}

async function backupStop() {
  await api('/api/backup_stop', {}).catch(() => null);
  backupAgain();
}

function backupBytes(data) {
  const raw = atob(data);
  const bytes = new Uint8Array(raw.length);
  for (let i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i);
  return bytes;
}

async function backupFile() {
  const picker = typeof window.showSaveFilePicker === 'function' ? window.showSaveFilePicker({ suggestedName: 'Manicule backup.zip', id: 'manicule-backup', types: [{ description: 'Manicule backup', accept: { 'application/zip': ['.zip'] } }] }).catch((error) => (error && error.name === 'AbortError' ? null : undefined)) : null;
  const made = await api('/api/backup_zip', {}).catch(() => ({ error: 'Could not do that' }));
  if (made.error) {
    toast(made.error, true);
    return;
  }
  const bytes = backupBytes(made.data);
  if (picker) {
    const handle = await picker;
    if (handle === null) return;
    if (handle) {
      const writer = await handle.createWritable();
      await writer.write(bytes);
      await writer.close();
      await backupSaved(made);
      return;
    }
  }
  const file = new File([bytes], made.name, { type: 'application/zip' });
  if (navigator.canShare && navigator.canShare({ files: [file] })) {
    toast(`Backup ready \u00b7 ${made.count} ${made.count === 1 ? 'file' : 'files'}`, 'ok', [{
      label: 'Save to Files',
      run: () => navigator.share({ files: [file] }).then(() => backupSaved(made), () => null),
    }]);
    return;
  }
  const url = URL.createObjectURL(file);
  const link = h('a', { href: url, download: made.name, hidden: true });
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 60000);
  await backupSaved(made);
}

async function backupSaved(made) {
  await api('/api/backup_done', {}).catch(() => null);
  toast(`Backed up ${made.count} ${made.count === 1 ? 'file' : 'files'}`, 'ok');
  backupAgain();
}

async function backupRestore() {
  const answer = await api('/api/backup_restore', {}).catch(() => ({ error: 'Could not do that' }));
  if (answer.cancelled || answer.headless) return;
  if (answer.error) {
    toast(answer.error, true);
    return;
  }
  toast(answer.added ? `Restored ${answer.added} ${answer.added === 1 ? 'file' : 'files'}` : 'Everything in that backup is already here', 'ok');
  S.library = null;
  const state = await fetch('/api/state').then((reply) => reply.json()).catch(() => null);
  if (state && !state.open) showStart(state);
  backupAgain();
}

async function storageClouds() {
  const answer = await api('/api/clouds').catch(() => null);
  const clouds = (answer && answer.clouds) || [];
  if (!clouds.length) return [];
  const pill = (text, run) => h('button', { type: 'button', class: 'storage-link pill quiet small', text, onclick: run });
  const ready = clouds.filter((item) => item.connected && item.ready && item.path);
  const again = clouds.filter((item) => item.connected && !item.ready);
  const out = ready.map((item) => pill(item.name, () => openFiles({ start: item.path })));
  out.push(...again.map((item) => pill(`Reconnect ${item.name}`, () => storageConnect(item.kind))));
  const free = clouds.filter((item) => !item.connected);
  if (free.length) out.push(pill(ready.length ? 'Add a drive' : 'Connect a drive', (event) => ctxOpen(event, free.map((item) => ({ label: item.name, run: () => storageConnect(item.kind) })))));
  return out;
}

async function storageConnect(kind) {
  if (typeof saveNow === 'function') await saveNow();
  const answer = await api('/api/cloud_connect', { kind }).catch(() => ({ error: 'Could not connect' }));
  if (answer.error) toast(answer.error, true);
}

function storageCloudBack() {
  const back = window.MANICULE_CLOUD;
  if (!back) return;
  window.MANICULE_CLOUD = null;
  if (back.ok) toast(`${back.name} connected`, 'ok', [{ label: 'Open', run: () => openFiles({ start: `/Cloud/${back.name}` }) }]);
  else if (!back.quiet) toast(`Could not connect ${back.name}`, true);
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
  list.setAttribute('aria-label', 'Where documents are saved');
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
    h('div', { class: 'keys-head' }, h('span', { text: 'Where documents are saved' }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: storageClose })),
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

function cloudClose() {
  conceal(document.querySelector('#cloudSheet:not(.leaving)'), true);
}

function cloudAsk(item) {
  const info = STORE.info;
  if (!info || !item) return;
  cloudClose();
  const go = h('button', { type: 'button', class: 'pill solid cloud-confirm', text: 'Move' });
  const fact = (label, value, title) => h('div', { class: 'cloud-fact' }, h('span', { text: label }), h('b', { text: value, title: title || value }));
  const back = h('div', { id: 'cloudSheet', class: 'keys-back' });
  go.addEventListener('click', async () => {
    if (go.classList.contains('busy')) return;
    go.classList.add('busy');
    go.textContent = 'Moving';
    back.classList.add('moving');
    await cloudSettle();
    const answer = await api('/api/storage_cloud', { root: item.root }).catch(() => ({ error: 'Could not move your documents' }));
    go.classList.remove('busy');
    go.textContent = 'Move';
    back.classList.remove('moving');
    if (!answer || answer.error) {
      toast(String((answer && answer.error) || 'Could not move your documents').replace(/^\w+: /, ''), true);
      return;
    }
    cloudClose();
    await cloudDone(answer);
    const left = answer.left ? ` ${answer.left} ${answer.left === 1 ? 'item stayed' : 'items stayed'} behind.` : '';
    toast(`Moved to ${answer.name || item.name}.${left}`, 'ok', answer.undo ? [{ label: 'Undo', run: () => cloudUndo(answer.undo) }] : []);
  });
  const count = Number(info.count) || 0;
  back.append(
    h(
      'div',
      { class: 'keys-card storage-card cloud-card', role: 'dialog', 'aria-label': `Move to ${item.name}` },
      h('div', { class: 'keys-head' }, h('span', { text: `Move to ${item.name}` }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: cloudClose })),
      h(
        'div',
        { class: 'cloud-facts' },
        fact('Documents', String(count)),
        fact('From', storageShort(info.current), info.current),
        fact('To', storageShort(item.target), item.target),
        fact('Also moves', 'Records, versions and backups'),
      ),
      h('div', { class: 'storage-foot' }, h('button', { type: 'button', class: 'pill ghost', text: 'Cancel', onclick: cloudClose }), go),
    ),
  );
  back.addEventListener('mousedown', (event) => {
    if (event.target === back && !back.classList.contains('moving')) cloudClose();
  });
  document.body.append(back);
}

async function cloudSettle() {
  try {
    if (typeof saveNow === 'function') await saveNow();
    if (typeof proofFlush === 'function') await proofFlush();
  } catch (error) {
    return;
  }
}

async function cloudDone(answer) {
  STORE.info = answer;
  if (STORE.paint) STORE.paint(answer);
  if (document.getElementById('storageLine')) storageLine();
  const reopen = typeof S !== 'undefined' && S.settingsOpen && Boolean(document.querySelector('#panel .cloud-where'));
  if (typeof fvSynced === 'function') await fvSynced(answer.paths || null).catch(() => {});
  if (reopen && !S.settingsOpen && typeof openSettings === 'function') openSettings('file');
}

async function cloudUndo(token) {
  await cloudSettle();
  const answer = await api('/api/storage_undo', { token }).catch(() => ({ error: 'Could not move your documents back' }));
  if (!answer || answer.error) {
    toast(String((answer && answer.error) || 'Could not move your documents back').replace(/^\w+: /, ''), true);
    return;
  }
  await cloudDone(answer);
  toast(answer.service ? `Back in ${answer.service}` : 'Back on this computer', 'ok');
}

document.addEventListener(
  'keydown',
  (event) => {
    if (event.key === 'Escape' && document.querySelector('#storageSheet:not(.leaving)')) {
      event.preventDefault();
      event.stopPropagation();
      storageClose();
    } else if (event.key === 'Escape' && document.querySelector('#cloudSheet:not(.leaving, .moving)')) {
      event.preventDefault();
      event.stopPropagation();
      cloudClose();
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
    toast(copy ? `Kept both. The other is “${copy}”` : 'Saved', false, copy ? [{ label: 'Open it', run: () => openPath(`${conflictFolder()}${copy}.txt`) }] : []);
  });
  theirs.addEventListener('click', async () => {
    await api('/api/resolve', { mode: 'theirs', source: S.source }).catch(() => ({}));
    done();
    savedSource = null;
    await openPath(S.path);
    toast('Switched to the other version', false, [{ label: 'Version history', run: () => openVersions() }]);
  });
  const back = h('div', { id: 'conflictSheet', class: 'keys-back' });
  back.append(
    h(
      'div',
      { class: 'keys-card storage-card' },
      h('div', { class: 'keys-head' }, h('span', { text: 'Changed somewhere else' })),
      h('div', { class: 'conflict-choices' }, h('span', { text: 'Your version is kept either way.' })),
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
      toast('Updated with changes from elsewhere');
    }
  } catch (error) {
    return;
  } finally {
    STORE.checking = false;
  }
}

window.addEventListener('focus', diskCheck);
setInterval(diskCheck, 20000);
