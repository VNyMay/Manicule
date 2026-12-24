const DB = 'manicule-handles';
const TABLE = 'handles';
const SHARED = 'manicule-shared';
const WAIT = 400;
const TYPES = {
  docx: ['Word document', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'],
  manicule: ['Manicule document', 'application/x-manicule'],
  pdf: ['PDF', 'application/pdf'],
  txt: ['Text', 'text/plain'],
};
const MIME = { docx: TYPES.docx[1], pdf: TYPES.pdf[1], txt: TYPES.txt[1] };

const extOf = (name) => (String(name).includes('.') ? String(name).split('.').pop().toLowerCase() : '');

export function computer() {
  const agent = String(navigator.userAgent || '');
  return !/Android|iPhone|iPad|iPod|Mobile/.test(agent) && !(/Macintosh/.test(agent) && (navigator.maxTouchPoints || 0) > 1);
}

export function apple() {
  const agent = String(navigator.userAgent || '');
  return /iPhone|iPad|iPod/.test(agent) || (/Macintosh/.test(agent) && (navigator.maxTouchPoints || 0) > 1);
}

function database() {
  if (typeof indexedDB === 'undefined') return Promise.resolve(null);
  return new Promise((resolve) => {
    const asked = indexedDB.open(DB, 1);
    asked.onupgradeneeded = () => asked.result.createObjectStore(TABLE);
    asked.onsuccess = () => resolve(asked.result);
    asked.onerror = () => resolve(null);
  });
}

function done(request) {
  return new Promise((resolve) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => resolve(null);
  });
}

export function installDevice(api) {
  const handles = new Map();
  const mirrors = new Map();
  const queued = new Map();
  const marks = new Map();
  const told = new Set();
  let opening = 0;
  const db = database();
  const loaded = db.then(async (base) => {
    if (!base) return;
    const table = base.transaction(TABLE, 'readonly').objectStore(TABLE);
    const [keys, values] = await Promise.all([done(table.getAllKeys()), done(table.getAll())]);
    (keys || []).forEach((key, index) => {
      const value = values && values[index];
      if (!value) return;
      if (String(key).startsWith('open:')) mirrors.set(String(key).slice(5), value);
      else if (String(key).startsWith('mark:')) marks.set(String(key).slice(5), value);
      else handles.set(String(key), value);
    });
  }).catch(() => null);

  async function keep(key, value) {
    const base = await db;
    if (!base) return;
    try {
      const store = base.transaction(TABLE, 'readwrite').objectStore(TABLE);
      await done(value ? store.put(value, key) : store.delete(key));
    } catch (error) {}
  }

  async function writable(handle, ask) {
    try {
      if ((await handle.queryPermission({ mode: 'readwrite' })) === 'granted') return true;
      return ask && (await handle.requestPermission({ mode: 'readwrite' })) === 'granted';
    } catch (error) {
      return false;
    }
  }

  async function put(handle, data) {
    const writer = await handle.createWritable();
    await writer.write(data instanceof Blob ? data : new Blob([data]));
    await writer.close();
  }

  function pickSave(key, name) {
    if (typeof window.showSaveFilePicker !== 'function') return Promise.resolve(null);
    const known = key ? handles.get(key) : null;
    const ext = extOf(name);
    const choose = () => {
      const options = { suggestedName: name, id: 'manicule-save' };
      if (TYPES[ext]) options.types = [{ description: TYPES[ext][0], accept: { [TYPES[ext][1]]: [`.${ext}`] } }];
      if (known) options.startIn = known;
      return window.showSaveFilePicker(options).then((handle) => {
        if (key) {
          handles.set(key, handle);
          keep(key, handle);
        }
        return { handle };
      }, (error) => (error && error.name === 'AbortError' ? { cancelled: true } : null));
    };
    if (!known) return choose();
    return writable(known, true).then((ok) => (ok ? { handle: known, again: true } : choose()));
  }

  function fileOf(bytes, name, type) {
    return new File([bytes], name, { type: type || MIME[extOf(name)] || 'application/octet-stream' });
  }

  function download(file) {
    const url = URL.createObjectURL(file);
    const link = document.createElement('a');
    link.href = url;
    link.download = file.name;
    link.hidden = true;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }

  function shareNow(file) {
    if (!computer() && navigator.canShare && navigator.share) {
      let ok = false;
      try {
        ok = navigator.canShare({ files: [file] });
      } catch (error) {}
      if (ok) {
        navigator.share({ files: [file] }).catch(() => null);
        return 'shared';
      }
    }
    download(file);
    return 'downloaded';
  }

  async function deliver(target, bytes, name, type) {
    const file = fileOf(bytes, name, type);
    if (target && target.handle) {
      try {
        await put(target.handle, file);
        return { saved: target.handle.name, handle: target.handle };
      } catch (error) {
        return { failed: target.handle.name, file };
      }
    }
    if (computer()) {
      download(file);
      return { downloaded: name, file };
    }
    return { ready: name, file };
  }

  function forget(key) {
    if (!key) return;
    handles.delete(key);
    keep(key, null);
  }

  function offer(result, again = null) {
    if (typeof toast !== 'function') return;
    const label = 'Save';
    const waits = 120000;
    if (result.saved) {
      toast(`Saved ${result.saved}`, 'ok', again ? [{ label: 'Save as', run: again }] : []);
      return;
    }
    if (result.downloaded) {
      toast(`Saved ${result.downloaded}`, 'ok');
      return;
    }
    if (result.failed) {
      toast(`Could not save ${result.failed}`, true, [{ label, run: () => shareNow(result.file) }], waits);
      return;
    }
    if (result.ready) toast(result.ready, 'ok', [{ label, run: () => shareNow(result.file) }], waits);
  }

  const textOf = (bytes) => new TextDecoder().decode(bytes).replace(/^\ufeff/, '').replace(/\r\n?/g, '\n').trimEnd();

  async function mark(path, handle) {
    const [file, here] = await Promise.all([handle.getFile(), store.stat(path)]);
    const value = { file: file.lastModified, here: here ? here.mtime : 0 };
    marks.set(path, value);
    keep(`mark:${path}`, value);
  }

  async function meet(path, handle, file) {
    const known = marks.get(path);
    if (known && known.file === file.lastModified) return;
    const here = await store.stat(path);
    const mine = await store.read(path);
    const theirs = new Uint8Array(await file.arrayBuffer());
    if (here && mine && textOf(mine) !== textOf(theirs)) {
      if (known ? known.here === here.mtime : file.lastModified >= here.mtime) await write.call(store, path, theirs);
      else {
        const stem = path.replace(/\.txt$/i, '');
        let copy = `${stem} (other version).txt`;
        for (let number = 2; (await store.stat(copy)) && textOf(await store.read(copy)) !== textOf(theirs); number += 1) copy = `${stem} (other version ${number}).txt`;
        await write.call(store, copy, theirs);
        toast(`Kept both. The other is \u201c${copy.split('/').pop().slice(0, -4)}\u201d`, false, [{ label: 'Open it', run: () => openPath(copy) }]);
      }
    }
    await mark(path, handle);
  }

  async function arriving(path) {
    await loaded;
    const handle = mirrors.get(path);
    if (!handle || queued.has(path) || !(await writable(handle, true))) return;
    try {
      await meet(path, handle, await handle.getFile());
    } catch (error) {}
  }

  function tell(path, handle) {
    if (told.has(path)) return;
    told.add(path);
    toast(`Kept in Manicule. ${handle.name} is not updated`, true, [{
      label: 'Try again',
      run: () => {
        told.delete(path);
        nudge();
      },
    }]);
  }

  async function flush(path) {
    const job = queued.get(path);
    const handle = mirrors.get(path);
    if (!job || !handle || job.running) return;
    if (!(await writable(handle, false))) {
      job.waiting = true;
      return;
    }
    job.running = true;
    const data = job.data;
    try {
      await meet(path, handle, await handle.getFile());
      await put(handle, data);
      await mark(path, handle);
      if (job.data === data) queued.delete(path);
    } catch (error) {
      job.waiting = true;
      tell(path, handle);
    } finally {
      job.running = false;
    }
    if (queued.has(path) && !queued.get(path).waiting) setTimeout(() => flush(path), WAIT);
  }

  function nudge() {
    for (const [path, job] of queued) {
      const handle = mirrors.get(path);
      if (!job.waiting || !handle) continue;
      job.waiting = false;
      writable(handle, true).then((ok) => {
        if (ok) flush(path);
        else {
          job.waiting = true;
          tell(path, handle);
        }
      });
    }
  }

  addEventListener('pointerdown', nudge, true);
  addEventListener('keydown', nudge, true);

  function mirror(path, handle) {
    mirrors.set(path, handle);
    keep(`open:${path}`, handle);
    return mark(path, handle).catch(() => null);
  }

  const store = api.store;
  const write = store.write;
  store.write = async function (path, data, ...rest) {
    const out = await write.call(this, path, data, ...rest);
    if (mirrors.has(path)) {
      const job = queued.get(path) || {};
      job.data = data instanceof Uint8Array ? data.slice() : data;
      job.waiting = false;
      queued.set(path, job);
      clearTimeout(job.timer);
      job.timer = setTimeout(() => flush(path), WAIT);
    }
    return out;
  };
  if (typeof store.move === 'function') {
    const move = store.move;
    store.move = async function (from, to, ...rest) {
      const out = await move.call(this, from, to, ...rest);
      if (mirrors.has(from)) {
        const handle = mirrors.get(from);
        mirrors.delete(from);
        keep(`open:${from}`, null);
        const known = marks.get(from);
        marks.delete(from);
        keep(`mark:${from}`, null);
        mirrors.set(to, handle);
        keep(`open:${to}`, handle);
        if (known) {
          marks.set(to, known);
          keep(`mark:${to}`, known);
        }
        if (queued.has(from)) {
          queued.set(to, queued.get(from));
          queued.delete(from);
          setTimeout(() => flush(to), WAIT);
        }
      }
      return out;
    };
  }

  async function sameAs(handle) {
    if (!handle || typeof handle.isSameEntry !== 'function') return null;
    for (const [path, known] of mirrors) {
      try {
        if (await known.isSameEntry(handle)) return path;
      } catch (error) {}
    }
    return null;
  }

  async function open(file, handle = null, into = '') {
    opening += 1;
    try {
      await loaded;
      const text = extOf(file.name) === 'txt';
      if (text && into && typeof openPath === 'function' && typeof toBase64 === 'function') {
        const made = await api.call('/api/files_take', { parent: into, name: file.name, data: await toBase64(file) }).catch(() => null);
        if (made && made.made) {
          if (handle && handle.kind === 'file') await mirror(made.made, handle);
          S.library = null;
          if (typeof FV !== 'undefined' && FV.node && typeof filesClose === 'function') filesClose(true);
          await openPath(made.made);
          return { path: made.made };
        }
      }
      const again = text && handle ? await sameAs(handle) : null;
      if (again && (await store.stat(again).catch(() => null)) && typeof openPath === 'function') {
        await meet(again, handle, file);
        await openPath(again);
        return { path: again };
      }
      if (typeof openDeviceFile !== 'function') return null;
      const state = await openDeviceFile(file);
      if (state && state.path && text && handle && handle.kind === 'file') await mirror(state.path, handle);
      return state;
    } finally {
      opening -= 1;
    }
  }

  async function launched(params) {
    const [handle] = (params && params.files) || [];
    if (!handle || handle.kind !== 'file') return;
    opening += 1;
    try {
      const file = await handle.getFile();
      await open(file, handle);
    } catch (error) {
    } finally {
      opening -= 1;
    }
  }

  async function shared() {
    if (typeof caches === 'undefined') return;
    opening += 1;
    try {
      const cache = await caches.open(SHARED);
      const files = [];
      for (const request of await cache.keys()) {
        const response = await cache.match(request);
        await cache.delete(request);
        if (!response) continue;
        const name = decodeURIComponent(response.headers.get('X-Name') || 'Document.txt');
        files.push(new File([await response.blob()], name, { type: response.headers.get('Content-Type') || '' }));
      }
      const file = files.find((item) => ['txt', 'manicule', 'eb', 'docx', 'pdf'].includes(extOf(item.name)));
      if (file) await open(file);
      else if (files.length && typeof toast === 'function') toast('Choose a .txt, .manicule, .docx or Manicule PDF', true);
    } catch (error) {
    } finally {
      opening -= 1;
    }
  }

  return {
    pickSave,
    forget,
    apple,
    deliver,
    offer,
    shareNow,
    open,
    mirror,
    arriving,
    launched,
    shared,
    busy: () => opening > 0,
    loaded,
    mirrors,
    handles,
  };
}
