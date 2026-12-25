const STORE = { info: null, later: new Set() };

async function storageLine() {
  const hero = document.querySelector('#start .hero');
  if (!hero) return;
  let line = document.getElementById('storageLine');
  if (!line) {
    line = h('div', { id: 'storageLine', class: 'storage-line' });
    hero.querySelector('.home-start').append(line);
  }
  const [info, back] = await Promise.all([api('/api/storage').catch(() => null), api('/api/backup_info').catch(() => null)]);
  if (!info || info.error) {
    line.hidden = true;
    return;
  }
  STORE.info = info;
  await backupSeen(back);
  if (info.folders !== false) storageCloudBack();
  else backupRemind(info, STORE.backup);
}

async function backupSeen(back) {
  STORE.backup = back && !back.error ? back : null;
  const line = document.getElementById('storageLine');
  if (line && STORE.info) {
    backupPaint(line);
    if (STORE.info.folders === false) line.append(...(await storageClouds()));
  }
  if (STORE.paintBackup) STORE.paintBackup();
  backupOffer();
  clearTimeout(STORE.watch);
  const state = STORE.backup && STORE.backup.state;
  if (state && state !== 'off') STORE.watch = setTimeout(backupTick, state === 'busy' ? 1000 : state === 'ok' ? 60000 : 10000);
}

function backupLook() {
  if (STORE.looking && performance.now() - STORE.lookedAt < 2000) return STORE.looking;
  STORE.lookedAt = performance.now();
  STORE.looking = api('/api/backup_info')
    .then((back) => {
      if (back && !back.error) STORE.backup = back;
    })
    .catch(() => {});
  return STORE.looking;
}

function backupLost(back) {
  return back && back.state === 'off' && !back.count && (back.found || [])[0];
}

function backupOffer() {
  clearTimeout(STORE.offer);
  const other = backupLost(STORE.backup);
  if (!other || STORE.offered || !document.documentElement.classList.contains('home')) return;
  const middle = document.elementFromPoint(innerWidth / 2, innerHeight / 2);
  if (!middle || !middle.closest('#start')) {
    STORE.offer = setTimeout(backupOffer, 1500);
    return;
  }
  STORE.offered = true;
  toast(`Backup from ${other.name} found`, false, [backupPills(STORE.info || {}, STORE.backup, true)[0]].map((item) => ({ label: item.text, run: item.run })), 15000);
}

async function backupAgain() {
  await backupSeen(await api('/api/backup_info').catch(() => null));
}

function backupTick() {
  if (document.hidden || !STORE.backup || !STORE.backup.paths) return;
  if (document.documentElement.classList.contains('home') || document.querySelector('#panel .backup-where')) backupAgain();
}

function backupSync(info) {
  const sync = info.cloud && info.sync;
  if (!sync) return '';
  if (sync.state === 'paused') return 'sync paused';
  return sync.state === 'syncing' && sync.waiting ? `${sync.waiting} uploading` : '';
}

function backupHere(info, back) {
  const label = info.label || 'Saved on this device';
  const when = back && back.last ? timeAgo(back.last / 1000) : '';
  if (!back || !back.folder) {
    const due = back && back.changed && (info.kept === false || info.fades || Date.now() - back.since > 7 * 86400000);
    return { tone: due ? 'nudge' : 'plain', mark: info.icon || 'laptop', words: [when ? `${label} \u00b7 backed up ${when}` : label], title: when ? 'Backup file' : 'No backup', short: when || (info.fades ? 'Lost after 7 days away' : label) };
  }
  const name = h('b', { text: back.folder });
  if (back.ready) return { tone: 'safe', mark: 'cloud', words: ['Backed up to ', name], title: back.folder, short: when ? `Backed up ${when}` : 'Backed up' };
  const last = when ? ` \u00b7 last copy ${when}` : '';
  const [words, short] = {
    access: [['Backup to ', name, ' is paused'], 'Paused'],
    gone: [['Backup paused, ', name, ' was moved or deleted'], 'Moved or deleted'],
    full: [['Backup stopped, ', name, ' is full'], 'Full'],
    busy: [['Backup to ', name, ' is waiting, a file is in use'], 'Waiting, a file is in use'],
  }[back.problem];
  return { tone: 'nudge', mark: info.icon || 'laptop', words: [...words, last], title: back.folder, short };
}

function backupRemind(info, back) {
  const KEY = 'manicule.backup-told';
  if (!back || !back.count) return;
  const paused = Boolean(back.folder && back.problem);
  const days = Math.floor((Date.now() - back.since) / 86400000);
  if (!paused && (back.folder || !back.changed || days < (info.fades ? 1 : 7))) return;
  if (Date.now() - Number(localStorage.getItem(KEY)) < (paused ? 1 : 7) * 86400000) return;
  setTimeout(() => {
    const showing = $('#toast');
    if (!document.documentElement.classList.contains('home') || document.querySelector('#welcomeSheet') || !(showing.hidden || showing.classList.contains('leaving'))) return;
    localStorage.setItem(KEY, String(Date.now()));
    const text = paused ? h('span', {}, ...backupHere(info, { ...back, last: 0 }).words).textContent : back.last ? `Last backup ${days} ${days === 1 ? 'day' : 'days'} ago` : 'Your documents have no backup';
    toast(text, false, [paused ? { label: back.problem === 'access' ? 'Resume' : 'Try again', run: () => backupNow() } : { label: 'Back up', run: () => (back.canFolder ? backupPickFolder() : backupFile()) }], 12000);
  }, 1500);
}

function backupView(info, back) {
  if (info.folders === false) return backupHere(info, back);
  const state = back ? back.state : 'off';
  const when = back && back.last ? timeAgo(back.last / 1000) : '';
  const sync = backupSync(info);
  const service = info.cloud ? h('b', { text: info.service }) : null;
  const other = backupLost(back);
  if (other) return { tone: 'nudge', mark: 'folder', words: ['Backup from ', h('b', { text: other.name }), ' found'], title: other.name, short: `Backup found, ${timeAgo(other.last / 1000)}` };
  if (state === 'off') {
    const filed = when ? ` \u00b7 backup file ${when}` : '';
    const words = service ? [info.sync && info.sync.state === 'synced' ? 'Synced with ' : 'Saved in ', service, sync ? ` \u00b7 ${sync}` : '', filed] : [filed ? 'Saved on this computer' : info.label || 'Saved only on this computer', filed];
    return { tone: service ? 'safe' : back && back.count ? 'nudge' : 'plain', mark: service ? 'cloud' : info.icon || 'laptop', words, title: 'No backup', short: when ? `Backup file ${when}` : service ? `Only in ${info.service}` : 'Only on this computer' };
  }
  const name = h('b', { text: back.folder });
  const last = when ? ` \u00b7 last copy ${when}` : '';
  const part = back.total ? `${Math.min(back.done, back.total)} of ${back.total}` : '';
  const [words, short] = {
    ok: [['Backed up to ', name, ` \u00b7 ${when}`], `Backed up ${when}`],
    busy: [['Backing up to ', name, part ? ` \u00b7 ${part}` : ''], part ? `Backing up, ${part}` : 'Backing up'],
    paused: back.why === 'gone' ? [['Backup paused, ', name, ` was moved or deleted${last}`], `Moved or deleted${last}`] : [['Backup paused until ', name, ` is connected${last}`], `Not connected${last}`],
    full: [['Backup stopped, ', name, ` is full${last}`], `Full${last}`],
    shut: [['Backup stopped, not allowed to save in ', name, last], `Not allowed to save there${last}`],
    waiting: [[`Backup waiting, ${back.why}`], `Waiting, ${back.why}`],
  }[state];
  if (service) words.unshift('In ', service, sync ? ` (${sync}), ` : ', ', words[0][0].toLowerCase() + words.shift().slice(1));
  return { tone: state === 'ok' ? 'safe' : state === 'busy' ? 'plain' : 'nudge', mark: state === 'ok' || service ? 'cloud' : info.icon || 'laptop', words, title: back.folder, short };
}

function backupPills(info, back, home) {
  const change = { text: 'Change', run: (event) => backupMenu(event, home) };
  if (info.folders === false) {
    if (!back) return [];
    if (back.folder) return back.ready ? [change] : [{ text: back.problem === 'access' ? 'Resume' : 'Try again', run: () => backupNow() }, change];
    return back.count || back.last ? [{ text: 'Back up', run: change.run }] : [{ text: home ? 'Restore a backup' : 'Restore', run: () => backupRestore() }];
  }
  if (!back) return home ? [{ text: 'Change', run: () => storageSheet() }] : [];
  if (['ok', 'busy', 'paused'].includes(back.state) || (back.state !== 'off' && !home)) return [change];
  if (back.state !== 'off') return [{ text: 'Try again', run: () => backupNow() }, change];
  if (backupLost(back)) return [{ text: 'Restore', run: () => (back.found.length === 1 ? backupBring({ path: back.found[0].path }) : backupRestore()) }, ...(home ? [{ text: 'More', run: change.run }] : [])];
  const cloud = (back.places || []).find((item) => item.kind !== 'usb');
  if (!home || !back.count || info.cloud || !cloud || document.documentElement.classList.contains('phone')) return [{ text: 'Back up', run: change.run }];
  return [{ text: `Back up to ${cloud.name}`, run: () => backupPickFolder(cloud.path) }, { text: 'More', run: change.run }];
}

function backupPaint(line) {
  const view = backupView(STORE.info, STORE.backup);
  const pills = backupPills(STORE.info, STORE.backup, true);
  const text = h('span', { class: 'storage-text' }, ...view.words);
  const sign = [view.mark, ...pills.map((item) => item.text)].join('|');
  line.hidden = false;
  line.className = `storage-line ${view.tone}`;
  const shown = line.querySelector('.storage-text');
  if (shown && line.dataset.sign === sign) {
    if (shown.textContent !== text.textContent) shown.replaceWith(text);
    return;
  }
  line.dataset.sign = sign;
  line.replaceChildren(h('span', { class: 'storage-icon', html: icon(view.mark, 16) }), text, ...pills.map((item) => h('button', { type: 'button', class: 'storage-link pill quiet small', text: item.text, onclick: item.run, onpointerenter: backupLook })));
}

function backupRow() {
  const where = h('div', { class: 'cloud-where backup-where' });
  const row = settingRow('Backup', where, true);
  row.hidden = true;
  const paint = () => {
    const { info, backup } = STORE;
    if (!info || !backup) return;
    const view = backupView(info, backup);
    const pills = backupPills(info, backup, false);
    const sign = JSON.stringify([view.tone, view.title, view.short, backup.folder, backup.ready, backup.state, pills.map((item) => item.text)]);
    row.hidden = false;
    if (where.dataset.sign === sign) return;
    where.dataset.sign = sign;
    where.replaceChildren(
      h('span', { class: `cloud-mark${view.tone === 'safe' && (backup.ready || backup.state === 'ok') ? ' on' : ''}`, html: icon(backup.folder ? 'cloud' : 'folder', 18) }),
      h('span', { class: 'cloud-main' }, h('b', { text: view.title }), h('span', { text: view.short, title: view.short })),
      ...pills.map((item) => h('button', { type: 'button', class: 'pill ghost small cloud-change', text: item.text, onclick: item.run, onpointerenter: backupLook })),
    );
  };
  STORE.paintBackup = () => row.isConnected && paint();
  paint();
  Promise.all([STORE.info || api('/api/storage'), api('/api/backup_info')])
    .then(([info, back]) => {
      STORE.info = STORE.info || info;
      return backupSeen(back).then(paint);
    })
    .catch(() => {});
  return row;
}

async function backupMenu(event, home) {
  if (STORE.info.folders === false) {
    const { folder, canFolder } = STORE.backup;
    ctxOpen(event, [
      folder && { label: 'Back up now', run: () => backupNow() },
      canFolder && { label: folder ? 'Choose another folder' : 'Back up to a folder', run: () => backupPickFolder() },
      { label: 'Save a backup file', run: () => backupFile() },
      { label: 'Restore a backup', run: () => backupRestore() },
      folder && { label: 'Stop backing up', run: () => backupStop(), danger: true },
    ]);
    return;
  }
  await soonest(backupLook());
  const back = STORE.backup;
  const plain = (text) => String(text).replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const file = { label: 'Save a backup file', run: () => backupFile() };
  const restore = { label: 'Restore a backup', run: () => backupRestore() };
  const where = home && { label: 'Where documents are saved', rule: true, run: () => storageSheet() };
  if (back.state === 'off') {
    const places = (back.places || []).map((item) => ({ label: `Back up to ${plain(item.name)}`, run: () => backupPickFolder(item.path) }));
    ctxOpen(event, [...places, { label: 'Back up to a folder', run: () => backupPickFolder() }, file, restore, where]);
    return;
  }
  const near = back.state !== 'paused';
  ctxOpen(event, [
    { label: 'Back up now', run: () => backupNow() },
    near && { label: 'Show backup', run: () => api('/api/reveal', { path: back.path }) },
    { label: 'Choose another folder', run: () => backupPickFolder() },
    file,
    restore,
    where,
    { label: 'Stop backing up', run: () => backupStop(), danger: true },
  ]);
}

async function backupCommand() {
  if (!STORE.backup) await backupAgain();
  const back = STORE.backup;
  if (back && back.folder) backupNow();
  else if (back && !back.paths) backupFile();
  else if (back) openAppSettings('file');
}

async function backupPickFolder(path = '') {
  const own = Boolean(STORE.backup && STORE.backup.paths);
  if (own && !path) {
    const [chosen] = (await chooseFiles({ folder: true, title: 'Back up to', purpose: 'backup', action: 'Back up here' })) || [];
    if (!chosen || !chosen.path) return;
    path = chosen.path;
  }
  const answer = await api('/api/backup_folder', own ? { path } : {}).catch(() => ({ error: 'Could not do that' }));
  if (answer.cancelled) return;
  const [other] = own ? [] : answer.found || [];
  if (answer.error || answer.problem) toast(answer.error || backupWhy(answer), true);
  else if (other) toast(`Backup from ${other.name} found`, 'ok', [{ label: 'Restore', run: () => backupBring({ path: other.path }) }], 12000);
  else toast(`Backing up to ${answer.folder}${answer.same ? ', on the same disk as your documents' : ''}`, 'ok');
  backupAgain();
}

function backupWhy(back) {
  return { access: 'Allow access to keep backing up', gone: `${back.folder} was moved or deleted`, full: `${back.folder} is full`, busy: 'A file is in use. Its copy comes later' }[back.problem];
}

async function backupNow() {
  const own = STORE.backup && STORE.backup.paths;
  if (own) {
    toast(`Backing up to ${STORE.backup.folder}`, false, [], 12000);
    await saveNow();
  }
  const answer = await api('/api/backup_now', {}).catch(() => ({ error: 'Could not do that' }));
  if (own && !answer.error && answer.state !== 'ok') toast(h('span', {}, ...backupView({}, answer).words).textContent, answer.ok === false);
  else if (answer.error || answer.ok === false) toast(answer.error || backupWhy(answer) || 'Could not back up', true);
  else toast(`Backed up to ${answer.folder}`, 'ok');
  backupAgain();
}

async function backupStop() {
  const was = STORE.backup;
  await api('/api/backup_stop', {}).catch(() => null);
  if (was && was.paths) toast(`Stopped. The copies stay in ${was.folder}`);
  backupAgain();
}

async function backupFileTo() {
  const [chosen] = (await chooseFiles({ save: true, title: 'Save a backup file', purpose: 'backup-file', ext: 'zip', name: `Manicule backup ${new Date().toLocaleDateString('en-CA')}.zip` })) || [];
  if (!chosen || !chosen.path) return;
  toast('Saving the backup file', false, [], 600000);
  await saveNow();
  const made = await api('/api/backup_zip', { path: chosen.path }).catch(() => ({ error: 'Could not save the backup file' }));
  if (made.error) toast(made.error, true);
  else toast(`Saved ${made.name}`, 'ok', [{ label: 'Show in folder', run: () => api('/api/reveal', { path: made.path }) }]);
  backupAgain();
}

async function backupFile() {
  if (STORE.backup && STORE.backup.paths) {
    await backupFileTo();
    return;
  }
  const chosen = typeof window.showSaveFilePicker === 'function' ? await window.showSaveFilePicker({ suggestedName: `Manicule backup ${new Date().toLocaleDateString('en-CA')}.zip`, id: 'manicule-backup', types: [{ description: 'Manicule backup', accept: { 'application/zip': ['.zip'] } }] }).catch((error) => (error && error.name === 'AbortError' ? null : undefined)) : undefined;
  if (chosen === null) return;
  toast('Making the backup', false, [], 600000);
  await saveNow();
  const made = await api('/api/backup_zip', { hold: true }).catch(() => ({ error: 'Could not make the backup' }));
  const bytes = made.error ? null : await fetch(exportUrl(made)).then((reply) => reply.blob());
  if (!bytes) {
    toast(made.error, true);
    return;
  }
  if (chosen) {
    try {
      const writer = await chosen.createWritable();
      await writer.write(bytes);
      await writer.close();
    } catch (error) {
      toast(error.name === 'QuotaExceededError' ? 'There is no room left there' : 'Could not save the backup there', true, [{ label: 'Try again', run: () => backupFile() }]);
      return;
    }
    await backupSaved(made);
    return;
  }
  const file = new File([bytes], made.name, { type: 'application/zip' });
  if (STORE.info && STORE.info.icon !== 'laptop' && navigator.canShare && navigator.canShare({ files: [file] })) {
    const give = () => toast('Your backup is ready', 'ok', [{
      label: 'Save to Files',
      run: () => navigator.share({ files: [file] }).then(() => backupSaved(made), give),
    }], 60000);
    give();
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
  toast(`Backed up ${made.count} ${made.count === 1 ? 'document' : 'documents'}`, 'ok');
  backupAgain();
}

function backupSheetClose() {
  conceal(document.querySelector('#backupSheet:not(.leaving)'), true);
}

function backupSheet() {
  backupSheetClose();
  const own = STORE.backup.paths;
  const from = (label, about, mark, run) => h('button', { type: 'button', class: 'list-row cloud-option', onclick: run }, h('span', { class: 'cloud-mark', html: icon(mark, 18) }), h('span', { class: 'cloud-main' }, h('b', { text: label }), h('span', { text: about })), h('span', { class: 'cloud-go', text: mark === 'cloud' ? 'Restore' : 'Choose' }));
  const pick = async (options) => {
    const [chosen] = (await chooseFiles({ title: 'Restore a backup', purpose: 'backup', action: 'Restore', ...options })) || [];
    if (!chosen || !chosen.path) return;
    backupBring({ path: chosen.path });
  };
  const found = ((STORE.backup && STORE.backup.found) || []).map((item) => from(item.own ? 'This computer' : item.name, `${item.place} \u00b7 ${timeAgo(item.last / 1000)}`, 'cloud', () => backupBring({ path: item.path })));
  const back = h('div', { id: 'backupSheet', class: 'keys-back' });
  back.append(
    h(
      'div',
      { class: 'keys-card storage-card cloud-card', role: 'dialog', 'aria-label': 'Restore a backup' },
      h('div', { class: 'keys-head' }, h('span', { text: 'Restore a backup' }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: backupSheetClose })),
      h('div', { class: 'cloud-list' }, ...found, from('A backup folder', 'Manicule backup', 'folder', () => (own ? pick({ folder: true }) : backupBring({ folder: true }))), from('A backup file', '.zip', 'file', () => (own ? pick({ accept: '.zip', purpose: 'backup-file' }) : backupBring({})))),
    ),
  );
  back.addEventListener('mousedown', (event) => {
    if (event.target === back) backupSheetClose();
  });
  document.body.append(back);
}

async function backupBring(from) {
  if (STORE.bringing) return;
  STORE.bringing = true;
  backupSheetClose();
  const saved = saveNow();
  if (STORE.backup && STORE.backup.paths) {
    toast('Restoring', false, [], 600000);
    await saved;
  }
  const answer = await api('/api/backup_restore', from).catch(() => ({ error: 'Could not restore that backup' }));
  STORE.bringing = false;
  if (answer.cancelled || answer.headless) return;
  if (answer.error) {
    toast(answer.error, true);
    return;
  }
  if (answer.settings) {
    sessionStorage.setItem('manicule.came', JSON.stringify({ answer, from }));
    location.reload();
    return;
  }
  backupCame(answer, from);
  libraryLost();
  const state = await fetch('/api/state').then((reply) => reply.json()).catch(() => null);
  if (state && !state.open) showStart(state);
  backupAgain();
}

function backupCame(answer, from) {
  const many = (count, name) => `${count} ${name}${count === 1 ? '' : 's'}`;
  const back = answer.documents ? many(answer.documents, 'document') : answer.added ? many(answer.added, 'file') : '';
  const copies = !answer.copies ? '' : answer.copies === answer.documents ? (answer.copies === 1 ? ' as a copy' : ' as copies') : `, ${answer.copies} as ${answer.copies === 1 ? 'a copy' : 'copies'}`;
  let text = back ? `${back} came back${copies}` : answer.settings ? 'Your settings came back' : 'Everything in that backup is already here';
  if (answer.failed) text = `${back ? `${text}, ` : ''}${many(answer.failed, 'file')} could not come back`;
  toast(text, answer.failed ? true : 'ok', answer.deleted && from.path ? [{ label: `Restore ${answer.deleted} deleted`, run: () => backupBring({ path: from.path, deleted: true }) }] : [], answer.deleted ? 12000 : 6000);
}

window.addEventListener('load', () => {
  const kept = sessionStorage.getItem('manicule.came');
  if (!kept) return;
  sessionStorage.removeItem('manicule.came');
  const { answer, from } = JSON.parse(kept);
  backupCame(answer, from);
});

async function backupRestore() {
  if (!STORE.backup || STORE.backup.paths) await backupAgain();
  if (STORE.backup && (STORE.backup.paths || STORE.backup.canFolder)) backupSheet();
  else backupBring({});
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

async function cloudWait(opening) {
  let over = false;
  let said = false;
  const timer = setTimeout(async () => {
    const got = await api('/api/cloud_getting').catch(() => null);
    if (over || !got || !got.name) return;
    said = true;
    toast(`Getting it from ${got.name}`, false, [], 600000);
  }, 400);
  try {
    return await opening;
  } finally {
    over = true;
    clearTimeout(timer);
    if (said && S.kept) keptPaint();
    else if (said) conceal($('#toast'));
  }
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
  const services = info.services || [];
  const later = [...services.filter((item) => !item.used && item.signed === false), ...cloudOffers(info)];
  const options = (info.options || []).filter((item) => !later.some((entry) => entry.root && entry.root === item.root));
  let picked = options.some((item) => item.path === preferred) ? preferred : info.current;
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
          h('span', { class: 'storage-option-tag', text: item.path === info.current ? 'Current' : { local: 'Only here', other: '' }[item.kind] ?? 'Synced' }),
        );
        row.addEventListener('click', () => {
          picked = item.path;
          mark();
        });
        return row;
      }),
    );
    later.forEach((item) =>
      list.append(
        h(
          'button',
          { type: 'button', class: 'storage-option list-row', 'data-kind': item.kind, onclick: () => {
            storageClose();
            cloudAsk(item);
          } },
          h('span', { class: 'storage-dot' }),
          h('span', { class: 'storage-option-main' }, h('b', { text: item.name })),
          h('span', { class: 'storage-option-tag', text: cloudWord(item) }),
        ),
      ),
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
    const chosen = options.find((item) => item.path === picked);
    if (!moveRow.hidden && move.checked) {
      const service = services.find((item) => chosen && item.root === chosen.root && item.kind === chosen.kind);
      const done = await cloudGo(service ? '/api/storage_cloud' : '/api/storage_set', service ? { root: service.root } : { path: picked, move: true }, chosen && chosen.name);
      go.classList.remove('busy');
      if (done) storageClose();
      return;
    }
    const answer = await api('/api/storage_set', { path: picked, move: false }).catch(() => ({ error: 'Could not change where documents are kept' }));
    go.classList.remove('busy');
    if (answer.error) {
      toast(answer.error.replace(/^\w+: /, ''), true);
      return;
    }
    storageClose();
    await cloudDone(answer);
    toast(answer.cloud ? `Saved in ${answer.service}` : 'Saved in the new folder');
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

function cloudOffers(info) {
  const services = info.services || [];
  if (services.some((item) => item.signed !== false)) return [];
  return (info.offers || []).filter((offer) => !services.some((item) => item.kind === offer.kind));
}

function cloudWord(item) {
  return item.root ? (item.signed === false ? 'Sign in' : 'Move') : item.url ? 'Get' : 'Sign in';
}

async function cloudConnect() {
  const asked = api('/api/storage').catch(() => null);
  const info = await (STORE.info ? soonest(asked, STORE.info) : asked);
  if (!info || info.error) return;
  STORE.info = info;
  const open = (info.services || []).filter((item) => !item.used);
  if (open.length === 1) cloudAsk(open[0]);
  else storageSheet();
}

function cloudFact(label, value, title) {
  return h('div', { class: 'cloud-fact' }, h('span', { text: label }), h('b', { text: value, title: title || value }));
}

function cloudFace(card, title, body, ...actions) {
  card.setAttribute('aria-label', title);
  card.replaceChildren(
    h('div', { class: 'keys-head' }, h('span', { text: title }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: cloudClose })),
    body,
    h('div', { class: 'storage-foot' }, h('button', { type: 'button', class: 'pill ghost', text: 'Cancel', onclick: cloudClose }), ...actions),
  );
}

function cloudAsk(item) {
  if (!STORE.info || !item) return;
  cloudClose();
  const card = h('div', { class: 'keys-card storage-card cloud-card', role: 'dialog' });
  const back = h('div', { id: 'cloudSheet', class: 'keys-back' }, card);
  back.addEventListener('mousedown', (event) => {
    if (event.target === back && !back.classList.contains('moving')) cloudClose();
  });
  document.body.append(back);
  if (item.root && item.signed !== false) cloudMove(back, card, item);
  else cloudJoin(back, card, item);
}

function cloudMove(back, card, item) {
  const info = STORE.info;
  const go = h('button', { type: 'button', class: 'pill solid cloud-confirm', text: 'Move' });
  go.addEventListener('click', async () => {
    if (go.classList.contains('busy')) return;
    go.classList.add('busy');
    go.textContent = 'Moving';
    back.classList.add('moving');
    const done = await cloudGo('/api/storage_cloud', { root: item.root }, item.name);
    go.classList.remove('busy');
    go.textContent = 'Move';
    back.classList.remove('moving');
    if (done) cloudClose();
  });
  cloudFace(
    card,
    `Move to ${item.name}`,
    h(
      'div',
      { class: 'cloud-facts' },
      cloudFact('Documents', String(Number(info.count) || 0)),
      cloudFact('From', storageShort(info.current), info.current),
      cloudFact('To', storageShort(item.target), item.target),
      item.there ? cloudFact('Already there', `${item.there} ${item.there === 1 ? 'document' : 'documents'}`) : '',
      cloudFact('Also moves', 'Records, versions and backups'),
    ),
    go,
  );
}

function cloudJoin(back, card, item) {
  const offer = (STORE.info.offers || []).find((entry) => entry.kind === item.kind) || item;
  const sign = !offer.url;
  const go = h('button', { type: 'button', class: 'pill solid cloud-confirm', text: sign ? `Open ${item.name}` : `Get ${item.name}` });
  go.addEventListener('click', () => api(sign ? '/api/cloud_start' : '/api/link', sign ? { kind: item.kind } : { url: offer.url }).catch(() => null));
  cloudFace(card, `Connect ${item.name}`, h('p', { class: 'storage-lead', text: `${sign ? 'Sign in' : 'Install it and sign in'}, then come back here.` }), go);
  const look = async () => {
    if (!back.isConnected || back.classList.contains('leaving')) {
      clearInterval(timer);
      window.removeEventListener('focus', look);
      return;
    }
    const info = await api('/api/storage').catch(() => null);
    const ready = info && (info.services || []).find((entry) => entry.kind === item.kind && entry.signed !== false);
    if (!ready || !back.isConnected || back.classList.contains('leaving')) return;
    clearInterval(timer);
    window.removeEventListener('focus', look);
    STORE.info = info;
    if (STORE.paint) STORE.paint(info);
    if (ready.used) cloudClose();
    else cloudMove(back, card, ready);
    if (document.getElementById('storageLine')) storageLine();
  };
  const timer = setInterval(look, 4000);
  window.addEventListener('focus', look);
}

async function cloudGo(route, body, name) {
  await cloudSettle();
  const answer = await api(route, body).catch(() => null);
  if (!answer || answer.error) {
    toast(String((answer && answer.error) || 'Could not move your documents').replace(/^\w+: /, ''), true);
    return false;
  }
  await cloudDone(answer);
  const left = answer.left ? ` ${answer.left} ${answer.left === 1 ? 'item stayed' : 'items stayed'} behind.` : '';
  toast(`Moved to ${answer.name || answer.service || name}.${left}`, 'ok', answer.undo ? [{ label: 'Undo', run: () => cloudUndo(answer.undo) }] : []);
  return true;
}

async function cloudSettle() {
  try {
    if (typeof savePart === 'function') await savePart();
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
  if (typeof fvMoved === 'function') await fvMoved().catch(() => {});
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
    } else if (event.key === 'Escape' && document.querySelector('#copiesSheet:not(.leaving, .moving)')) {
      event.preventDefault();
      event.stopPropagation();
      copiesClose();
    } else if (event.key === 'Escape' && document.querySelector('#backupSheet:not(.leaving)') && !document.querySelector('.fp-back')) {
      event.preventDefault();
      event.stopPropagation();
      backupSheetClose();
    }
  },
  true,
);

async function copiesCheck() {
  const path = S.path;
  if (!S.name || !path || S.sample || STORE.asking || document.documentElement.classList.contains('home')) return;
  const found = await api('/api/files_copies', { path }).catch(() => null);
  if (!found || !found.copy || STORE.later.has(found.copy) || S.path !== path || STORE.asking) return;
  if (document.documentElement.classList.contains('home') || document.querySelector('.keys-back:not(.leaving)')) return;
  copiesAsk(found);
}

function copiesClose() {
  const back = document.querySelector('#copiesSheet:not(.leaving)');
  if (!back) return;
  STORE.later.add(back.dataset.copy);
  STORE.asking = false;
  conceal(back, true);
}

function copiesAsk(found) {
  STORE.asking = true;
  const newest = found.versions.reduce((best, item) => (item.modified > best.modified ? item : best));
  let picked = newest.id;
  const list = h('div', { class: 'storage-list', role: 'radiogroup', 'aria-label': 'Two versions of this document' });
  const row = (id, name, text, tag) =>
    h(
      'button',
      { type: 'button', class: 'storage-option list-row', role: 'radio', 'data-id': id, onclick: () => {
        picked = id;
        mark();
      } },
      h('span', { class: 'storage-dot' }),
      h('span', { class: 'storage-option-main' }, h('b', { text: name }), h('span', { text })),
      h('span', { class: 'storage-option-tag', text: tag }),
    );
  const mark = () =>
    list.querySelectorAll('.storage-option').forEach((item) => {
      item.classList.toggle('on', item.dataset.id === picked);
      item.setAttribute('aria-checked', String(item.dataset.id === picked));
    });
  found.versions
    .sort((one, two) => two.open - one.open)
    .forEach((item) => {
      const name = item.open ? 'This version' : item.id === 'other' && found.who ? `From ${found.who}` : 'The other version';
      const words = Number(item.words) || 0;
      list.append(row(item.id, name, `${timeAgo(item.modified)} \u00b7 ${words.toLocaleString()} ${words === 1 ? 'word' : 'words'}`, item === newest ? 'Newest' : ''));
    });
  list.append(row('both', 'Both', 'As two documents', ''));
  mark();
  const go = h('button', { type: 'button', class: 'pill solid', text: 'Keep' });
  const back = h('div', { id: 'copiesSheet', class: 'keys-back', 'data-copy': found.copy });
  go.addEventListener('click', async () => {
    if (back.classList.contains('moving')) return;
    back.classList.add('moving');
    go.classList.add('busy');
    const done = await copiesKeep(found, picked);
    back.classList.remove('moving');
    go.classList.remove('busy');
    if (!done) return;
    STORE.asking = false;
    conceal(back, true);
    await done();
  });
  list.addEventListener('keydown', (event) => {
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    const all = [...list.querySelectorAll('.storage-option')];
    const at = all.indexOf(document.activeElement);
    if (at < 0) return;
    event.preventDefault();
    all[(at + (event.key === 'ArrowDown' ? 1 : -1) + all.length) % all.length].focus();
  });
  back.append(
    h(
      'div',
      { class: 'keys-card storage-card', role: 'dialog', 'aria-label': 'Two versions of this document' },
      h('div', { class: 'keys-head' }, h('span', { text: 'Two versions of this document' }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: copiesClose })),
      h('p', { class: 'storage-lead', text: 'The one you leave stays in Version history.' }),
      list,
      h('div', { class: 'storage-foot' }, h('button', { type: 'button', class: 'pill ghost', text: 'Later', onclick: copiesClose }), go),
    ),
  );
  back.addEventListener('mousedown', (event) => {
    if (event.target === back && !back.classList.contains('moving')) copiesClose();
  });
  document.body.append(back);
  list.querySelector('.on').focus({ preventScroll: true });
}

async function copiesKeep(found, mode) {
  const here = found.versions.find((item) => item.open).id;
  await cloudSettle();
  const answer = await api('/api/files_choose', { path: found.path, copy: found.copy, mode }).catch(() => null);
  if (!answer || answer.error) {
    toast(String((answer && answer.error) || 'Could not do that').replace(/^\w+: /, ''), true);
    return null;
  }
  libraryLost();
  return async () => {
    if (mode === 'both') {
      const other = here === 'this' ? answer.copy : answer.path;
      if (here === 'other') await openPath(answer.copy, true).catch(openFailed);
      else copiesCheck();
      toast('Kept both', 'ok', [{ label: 'Open the other', run: () => openPath(other).catch(openFailed) }]);
      return;
    }
    if (mode !== here || here === 'other') await openPath(answer.path, true).catch(openFailed);
    else copiesCheck();
    toast('The other version is kept', 'ok', [{ label: 'Version history', run: () => openVersions() }]);
  };
}

function conflictAsk() {
  if (STORE.asking || !S.name || S.source === savedSource) return;
  STORE.asking = true;
  S.clash = true;
  S.failStamp = saveStamp();
  setStatus(S.dirty ? 'busy' : S.shown);
  const done = () => {
    STORE.asking = false;
    conceal(back, true);
  };
  const both = h('button', { type: 'button', class: 'pill solid', text: 'Keep both' });
  const theirs = h('button', { type: 'button', class: 'pill ghost', text: 'Use the other version' });
  const choose = async (mode) => {
    const waiting = Boolean(S.timer);
    clearTimeout(S.timer);
    S.timer = null;
    const text = S.source;
    const stamp = saveStamp();
    const answer = await api('/api/resolve', { mode, source: text, path: S.path, page: PING_ID }).catch(() => ({ error: LOST }));
    done();
    S.clash = false;
    if (waiting && (mode === 'both' || !answer.ok)) schedule(200);
    if (!answer.ok) {
      saveTrouble(S.path, answer.error || 'The file may be read-only or in use');
      return null;
    }
    sentSource = text;
    saveLanded(S.path, text, answer.rev, stamp);
    return answer;
  };
  both.addEventListener('click', async () => {
    const answer = await choose('both');
    if (!answer) return;
    const { copy } = answer;
    toast(copy ? `Kept both. The other is “${copy}”` : 'Saved', false, copy ? [{ label: 'Open it', run: () => openPath(`${folderOf(S.path)}${copy}.txt`).catch(openFailed) }] : []);
  });
  theirs.addEventListener('click', async () => {
    if (!(await choose('theirs'))) return;
    await openPath(S.path, true).catch(openFailed);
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

async function diskTake() {
  const writing = typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor;
  const focused = writing && FLOW.editor.view.hasFocus();
  const frame = (source) => JSON.stringify([headerSettings(source), tabsList(source).tabs.map(({ name, level, icon: mark, print, fresh }) => [name, level, mark, print, fresh])]);
  const home = S.path;
  const was = S.source;
  const here = () => Boolean(S.name) && S.path === home && !document.documentElement.classList.contains('home');
  if (typeof flowQuiet === 'function') flowQuiet(true);
  let state;
  try {
    state = await api('/api/open', { path: home });
    if (state.error) throw new Error(state.error);
  } catch (error) {
    if (here() && typeof flowQuiet === 'function') flowQuiet(false);
    throw error;
  }
  if (!here() || S.source !== was) {
    if (here() && typeof flowQuiet === 'function') flowQuiet(false);
    else if (S.name) await api('/api/disk', { path: S.path, page: PING_ID, claim: true }).catch(() => null);
    return false;
  }
  if (!writing || state.path !== S.path || frame(state.source) !== frame(S.source) || (typeof thinkOn === 'function' && thinkOn())) {
    load(state);
    return true;
  }
  closeEditor(true);
  closePanel();
  savedSource = state.source;
  sentSource = state.source;
  S.rev = state.rev;
  S.revSource = state.source;
  S.leftSource = null;
  S.source = state.source;
  S.openedSource = state.source;
  S.front = frontRange(state.source);
  S.history = [state.source];
  S.index = 0;
  const reading = flowReading();
  const follow = flowPull(true);
  flowQuiet(false);
  if (focused) FLOW.editor.commands.focus(null, { scrollIntoView: false });
  if (reading && follow) flowResume({ ...reading, pos: follow(reading.pos) });
  schedule(0);
  if (typeof proofStart === 'function') proofStart();
  return true;
}

async function diskCheck() {
  if (!S.name || S.closing || document.documentElement.classList.contains('home') || STORE.asking || STORE.checking) return;
  const still = () => !S.dirty && S.source === savedSource && !editsWaiting() && !(typeof FLOW !== 'undefined' && FLOW.pop);
  clearTimeout(STORE.checkAgain);
  if (!still()) {
    STORE.checkAgain = setTimeout(diskCheck, 3000);
    return;
  }
  STORE.checking = true;
  const path = S.path;
  try {
    const answer = await api('/api/disk', { path, page: PING_ID, rev: S.rev, claim: document.hasFocus() });
    if (answer && answer.changed && S.path === path && still()) {
      if (await diskTake()) toast('Updated with changes from elsewhere');
    }
  } catch (error) {
    return;
  } finally {
    STORE.checking = false;
  }
}

window.addEventListener('focus', () => diskCheck().then(copiesCheck));
window.addEventListener('focus', backupTick);
setInterval(diskCheck, 20000);
