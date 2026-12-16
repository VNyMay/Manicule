(() => {
  const baseExport = window.exportAs;
  const ROUTES = { docx: '/api/export_docx', slides: '/api/export_slides' };
  const MAKING = { docx: 'Making your Word file…', slides: 'Making your slides…' };
  const titled = () => String(S.title || S.name || 'Document').replace(/\.txt$/i, '').replace(/[\\/:*?"<>|]+/g, '').trim() || 'Document';
  window.exportAs = async function (kind) {
    if (!window.MANICULE_IPAD || !['pdf', 'docx', 'slides'].includes(kind)) return baseExport(kind);
    if (S.busyExport) return;
    const blocking = !S.dirty && S.issues.filter((item) => item.level === 'error').length;
    if (blocking) {
      toast(`Fix ${blocking === 1 ? 'this problem' : `these ${blocking} problems`} first, then export again.`, true, [{ label: 'Show me', run: () => checkOpen() }]);
      return;
    }
    const { api, engine, device } = window.MANICULE_IPAD;
    const key = kind === 'docx' && S.path ? `${S.path}#docx` : '';
    const target = kind === 'docx' && device ? device.pickSave(key, `${titled()}.docx`) : null;
    S.busyExport = true;
    try {
      const chosen = target ? await target : null;
      if (chosen && chosen.cancelled) return;
      exportBusy(true);
      setStatus('busy');
      if (kind !== 'pdf') toast(MAKING[kind]);
      await settle();
      let answer;
      if (kind === 'pdf') answer = await engine.print({ path: api.state().path, store: api.store }).catch((error) => ({ error: String(error) }));
      else {
        const body = kind === 'slides' && typeof SHAPE !== 'undefined' ? { path: S.path, theme: SHAPE.theme, density: SHAPE.density } : {};
        answer = (await api.call(ROUTES[kind], body).catch((error) => ({ error: String(error) }))) || { error: 'Could not export' };
      }
      setStatus(answer.problems ? 'bad' : 'ok');
      if (answer.error) {
        toast(String(answer.error).replace(/^\w+: /, ''), true, answer.problems ? [{ label: 'Show me', run: () => checkOpen() }] : []);
        return;
      }
      if (answer.name) {
        const made = await api.request('GET', `/export/${encodeURIComponent(answer.name)}`);
        if (made.status !== 200 || !made.body) {
          toast(`Could not save ${answer.name}`, true);
          return;
        }
        const result = await device.deliver(chosen, made.body, chosen && chosen.handle ? chosen.handle.name : answer.name, made.type);
        device.offer(result, chosen && chosen.again ? () => {
          device.forget(key);
          window.exportAs(kind);
        } : null);
      }
    } finally {
      S.busyExport = false;
      exportBusy(false);
    }
  };
})();

(() => {
  const device = () => window.MANICULE_IPAD && window.MANICULE_IPAD.device;
  const nameOf = (path) => String(path || '').split('/').pop();
  if (typeof proofSeal === 'function' && typeof proofShareNow === 'function') {
    const baseSeal = proofSeal;
    proofShareNow = async function () {
      if (!device() || typeof PROOF === 'undefined') return;
      if (PROOF.busy || !S.path || (PROOF.data && PROOF.data.received) || !PROOF.root) return;
      PROOF.busy = true;
      try {
        await proofSeal(S.path, '', false);
      } finally {
        PROOF.busy = false;
      }
    };
    proofSeal = async function (path, target, anyway) {
      const here = device();
      if (!here) return baseSeal.apply(this, arguments);
      const key = `${path}#manicule`;
      const chosen = await here.pickSave(key, `${typeof proofStem === 'function' ? proofStem() : nameOf(path).replace(/\.txt$/i, '')}.manicule`);
      if (chosen && chosen.cancelled) return;
      const before = PROOF.last;
      await baseSeal.call(this, path, target, anyway);
      const made = PROOF.last;
      if (!made || made === before || !made.path) return;
      const bytes = await window.MANICULE_IPAD.api.store.read(made.path);
      if (!bytes) return;
      here.offer(await here.deliver(chosen, bytes, chosen && chosen.handle ? chosen.handle.name : nameOf(made.path)), chosen && chosen.again ? () => {
        here.forget(key);
        proofSealAgain(path);
      } : null);
    };
    const proofSealAgain = (path) => {
      if (PROOF.busy || S.path !== path) return;
      PROOF.busy = true;
      proofSeal(path, '', false).finally(() => {
        PROOF.busy = false;
      });
    };
  }
  if (typeof fvSaveCopy === 'function') {
    const baseCopy = fvSaveCopy;
    fvSaveCopy = async function (item) {
      const here = device();
      if (!here || !item || item.dir) return baseCopy.apply(this, arguments);
      const name = item.name || nameOf(item.path);
      const chosen = await here.pickSave('', name);
      if (chosen && chosen.cancelled) return;
      const reply = await window.MANICULE_IPAD.api.request('GET', `/api/file_bytes?path=${encodeURIComponent(item.path)}`);
      if (reply.status !== 200 || !reply.body) {
        toast(`Could not read ${name}`, true);
        return;
      }
      here.offer(await here.deliver(chosen, reply.body, chosen && chosen.handle ? chosen.handle.name : name, reply.type));
    };
  }
  if (typeof fvImport === 'function') {
    const baseImport = fvImport;
    const pickInput = () => new Promise((resolve) => {
      const input = document.createElement('input');
      input.type = 'file';
      input.multiple = true;
      input.hidden = true;
      input.addEventListener('change', () => {
        resolve([...(input.files || [])].map((file) => ({ file, handle: null })));
        input.remove();
      });
      input.addEventListener('cancel', () => {
        resolve([]);
        input.remove();
      });
      document.body.append(input);
      input.click();
    });
    const pickHandles = () => window.showOpenFilePicker({ multiple: true, id: 'manicule-open' }).then((list) => Promise.all(list.map(async (handle) => ({ file: await handle.getFile(), handle }))), () => []);
    fvImport = function () {
      const here = device();
      if (!here || typeof FV === 'undefined') return baseImport.apply(this, arguments);
      const where = FV.loc;
      const mine = fvHereMine() && fvReal(FV.loc);
      const picked = typeof window.showOpenFilePicker === 'function' ? pickHandles() : pickInput();
      picked.then(async (items) => {
        if (!items.length) return;
        if (items.length === 1 && docFile(items[0].file)) {
          await here.open(items[0].file, items[0].handle, mine ? where : '');
          return;
        }
        if (!mine) {
          fvNote(FV_OUTSIDE);
          return;
        }
        if (FV.node) fvBring(items.map((item) => item.file), where);
      });
    };
  }
  if (typeof fpInput === 'function' && device() && device().apple()) {
    const baseInput = fpInput;
    const fits = (file, wanted) => {
      const name = String(file.name || '').toLowerCase();
      const type = String(file.type || '').toLowerCase();
      return wanted.some((item) => (item.startsWith('.') ? name.endsWith(item) : item.endsWith('/*') ? type.startsWith(item.slice(0, -1)) : type === item));
    };
    fpInput = function (accept, multiple) {
      const wanted = String(accept || '').split(',').map((item) => item.trim().toLowerCase()).filter(Boolean);
      if (!wanted.some((item) => item.startsWith('.'))) return baseInput.apply(this, arguments);
      return baseInput.call(this, '', multiple).then((files) => {
        const kept = files.filter((file) => fits(file, wanted));
        if (files.length && !kept.length) toast("Can't use that file here", true);
        return kept;
      });
    };
  }
})();

document.addEventListener('DOMContentLoaded', () => {
  if (typeof fitScale !== 'function' || typeof phoneOn !== 'function' || typeof zoomRound !== 'function') return;
  const baseFit = fitScale;
  fitScale = function () {
    const scroll = document.getElementById('scroll');
    if (!phoneOn() || !scroll) return baseFit.apply(this, arguments);
    const style = getComputedStyle(scroll);
    const inset = parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
    if (!inset) return baseFit.apply(this, arguments);
    const page = typeof S !== 'undefined' && S.pages.length ? S.pages[0] : { w: 595 };
    return Math.max(0.3, Math.min(1.6, zoomRound((scroll.clientWidth - inset - 20) / page.w)));
  };
});

(() => {
  const style = document.createElement('style');
  style.id = 'ipad-paged-notes';
  style.textContent = '.flow-sheet.paged .fb[data-kind="notedef"]{height:0!important;min-height:0!important;margin:0!important;padding:0!important;border:0!important;overflow:hidden!important;opacity:0}';
  document.head.append(style);
})();

(() => {
  const KEY = 'manicule.outbox';
  const read = () => {
    try {
      const items = JSON.parse(localStorage.getItem(KEY) || '[]');
      return Array.isArray(items) ? items : [];
    } catch (error) {
      return [];
    }
  };
  const stash = (route, body) => {
    try {
      const items = read().filter((item) => !(route === '/api/save' && item.route === route && item.body && item.body.path === body.path));
      items.push({ route, body, at: Date.now() });
      localStorage.setItem(KEY, JSON.stringify(items.slice(-120)));
    } catch (error) {}
  };
  const remember = () => {
    try {
      if (typeof S !== 'undefined' && S.name && S.path) sessionStorage.setItem('manicule.open', S.path);
      else sessionStorage.removeItem('manicule.open');
    } catch (error) {}
  };
  if (typeof saveOnLeave === 'function') {
    const baseLeave = saveOnLeave;
    saveOnLeave = function () {
      remember();
      try {
        if (typeof S !== 'undefined' && S.name && S.path && typeof S.source === 'string' && S.source !== savedSource) stash('/api/save', { source: S.source, leaving: true, stamp: saveStamp(), path: S.path });
      } catch (error) {}
      return baseLeave.apply(this, arguments);
    };
  }
  if (typeof proofPost === 'function') {
    const basePost = proofPost;
    proofPost = function (kind, delta, detail, path) {
      try {
        stash('/api/record_event', { kind, words: proofWords(), delta, detail, path });
      } catch (error) {}
      return basePost.apply(this, arguments);
    };
  }
  addEventListener('pagehide', remember);
  if (typeof settle === 'function') {
    const baseSettle = settle;
    settle = async function () {
      const engine = window.MANICULE_IPAD && window.MANICULE_IPAD.engine;
      if (!engine || typeof engine.isReady !== 'function' || engine.isReady()) return baseSettle.apply(this, arguments);
      await Promise.race([baseSettle.apply(this, arguments), new Promise((resolve) => setTimeout(resolve, 600))]);
      if (typeof saveNow === 'function') await saveNow();
    };
  }
})();
