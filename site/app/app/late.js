(() => {
  const baseExport = window.exportAs;
  const MAKING = { docx: 'Making your Word file…' };
  const titled = () => String(S.title || S.name || 'Document').replace(/\.txt$/i, '').replace(/[\\/:*?"<>|]+/g, '').trim() || 'Document';
  window.exportAs = async function (kind, extra = undefined) {
    if (!window.MANICULE_IPAD || !['pdf', 'docx'].includes(kind)) return baseExport(kind, extra);
    if (S.busyExport) return;
    const still = docStill();
    const blocking = !S.dirty && S.issues.filter((item) => item.level === 'error').length;
    if (blocking) {
      toast(`Fix ${blocking === 1 ? 'this problem' : `these ${blocking} problems`} first`, true, [{ label: 'Show me', run: () => checkOpen() }]);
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
      const saved = await settle();
      if (!still()) {
        toast('Export stopped', true);
        return;
      }
      if (saved === false) {
        setStatus('ok');
        saveSay();
        return;
      }
      let answer;
      if (kind === 'pdf') answer = await engine.print({ path: api.state().path, store: api.store }, { pages: extra && extra.pages ? String(extra.pages) : '' }).catch((error) => ({ error: String(error) }));
      else answer = (await api.call('/api/export_docx', { comments: !(extra && extra.comments === false), path: S.path }).catch((error) => ({ error: String(error) }))) || { error: 'Could not export' };
      if (still()) setStatus(answer.problems ? 'bad' : 'ok');
      if (answer.error) {
        toast(String(answer.error).replace(/^\w+: /, ''), true, answer.problems && still() ? [{ label: 'Show me', run: () => checkOpen() }] : []);
        return;
      }
      if (answer.name) {
        const made = await api.request('GET', exportUrl(answer));
        if (made.status !== 200 || !made.body) {
          toast(`Could not save ${answer.name}`, true);
          return;
        }
        const result = await device.deliver(chosen, made.body, chosen && chosen.handle ? chosen.handle.name : answer.name, made.type);
        device.offer(result, chosen && chosen.again && still() ? () => {
          device.forget(key);
          if (still()) window.exportAs(kind, extra);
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
  if (typeof pdExport === 'function' && typeof PD !== 'undefined') {
    const basePd = pdExport;
    pdExport = async function () {
      if (!device()) return basePd.apply(this, arguments);
      if (PD.busy || !PD.node) return;
      const still = docStill();
      const parts = { ...PD.parts };
      const button = PD.node.querySelector('.pd-export');
      PD.busy = true;
      if (button) button.classList.add('busy');
      try {
        const saved = await settle();
        if (!still()) {
          toast('Export stopped', true);
          return;
        }
        if (saved === false) {
          saveSay();
          return;
        }
        const answer = await window.MANICULE_IPAD.api.call('/api/process_export', { parts }).catch((error) => ({ error: String(error) }));
        if (!answer || answer.error) {
          toast(String((answer && answer.error) || 'Could not export').replace(/^\w+: /, ''), true);
          return;
        }
        if (still()) pdClose();
      } finally {
        PD.busy = false;
        if (button) button.classList.remove('busy');
      }
    };
  }
  if (typeof thinkDeliver === 'function') {
    const baseDeliver = thinkDeliver;
    const KINDS = { png: 'image/png', svg: 'image/svg+xml', pdf: 'application/pdf' };
    thinkDeliver = async function (format, base, make) {
      const here = device();
      if (!here) return baseDeliver.apply(this, arguments);
      if (S.busyExport) return;
      const key = S.path ? `${S.path}#map-${format}` : '';
      const chosen = await here.pickSave(key, `${base}.${format}`);
      if (chosen && chosen.cancelled) return;
      const { api } = window.MANICULE_IPAD;
      S.busyExport = true;
      if (typeof exportBusy === 'function') exportBusy(true);
      toast('Making your map…');
      try {
        const payload = await make();
        const answer = (await api.call('/api/map_export', { format, name: base, ...payload }).catch(() => null)) || { error: 'Could not export the map' };
        if (answer.error) {
          toast(String(answer.error), true);
          return;
        }
        const made = await api.request('GET', exportUrl(answer));
        if (made.status !== 200 || !made.body) {
          toast(`Could not save ${answer.name}`, true);
          return;
        }
        here.offer(await here.deliver(chosen, made.body, chosen && chosen.handle ? chosen.handle.name : answer.name, KINDS[format] || made.type), chosen && chosen.again ? () => {
          here.forget(key);
          thinkDeliver(format, base, make);
        } : null);
      } catch (error) {
        toast('Could not export the map', true);
      } finally {
        S.busyExport = false;
        if (typeof exportBusy === 'function') exportBusy(false);
      }
    };
  }
  const away = new Set(['Show in folder', 'Show backup', 'Copy path', 'Copy paths']);
  const here = (items) => (device() ? items.filter((item) => !item || !away.has(item.label)) : items);
  if (typeof ctxOpen === 'function') {
    const baseMenu = ctxOpen;
    ctxOpen = (event, items) => baseMenu(event, here(items));
  }
  if (typeof toast === 'function') {
    const baseToast = toast;
    toast = (text, bad = false, actions = [], stay = 0) => baseToast(text, bad, here(actions), stay);
  }
  if (typeof cmdItems === 'function') {
    const baseItems = cmdItems;
    cmdItems = () => here(baseItems());
  }
  if (typeof blockMore === 'function') {
    const baseMore = blockMore;
    blockMore = (kind, rare) => (kind === 'xp-pdf' && device() ? '' : baseMore(kind, rare));
  }
  if (typeof evShotTools === 'function') {
    const baseTools = evShotTools;
    evShotTools = function () {
      const row = baseTools.apply(this, arguments);
      if (!row || !device()) return row;
      [...row.children].filter((button) => button.textContent === 'Snapshot').forEach((button) => button.remove());
      return row.children.length ? row : null;
    };
  }
  if (typeof HELP_QUESTIONS !== 'undefined' && typeof window.showDirectoryPicker !== 'function') {
    const told = HELP_QUESTIONS.find(([question]) => question === 'How do I make a backup?');
    if (told) told[1] = 'On Home, find the line that says where your documents are kept. Press Back up and save the backup file somewhere safe, such as Files or a cloud folder.';
  }
  if (typeof evPdfOf === 'function') {
    const basePdf = evPdfOf;
    evPdfOf = (node) => (device() ? '' : basePdf(node));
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
  if (typeof fpBuild === 'function') {
    const baseBuild = fpBuild;
    fpBuild = function () {
      baseBuild.apply(this, arguments);
      if (!device()) return;
      const { system } = FP.ui;
      const words = window.MANICULE_IPAD.api.device.replace(/^t/, 'T');
      system.className = 'pill ghost fp-system';
      system.textContent = words;
      system.title = '';
      system.setAttribute('aria-label', words);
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
  const EVENT = '/api/record_event';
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
      const items = read().filter((item) => !(route !== EVENT && item.route === route && item.body && item.body.path === body.path));
      items.push({ route, body, at: Date.now() });
      try {
        localStorage.setItem(KEY, JSON.stringify(items.slice(-120)));
      } catch (error) {
        localStorage.setItem(KEY, JSON.stringify(items.filter((item) => item.route !== EVENT)));
      }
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
        if (typeof gatherEdits === 'function') gatherEdits(true);
        else if (typeof sheetFlush === 'function') sheetFlush();
        if (typeof S !== 'undefined' && S.name && S.path && typeof S.source === 'string' && S.source !== savedSource) stash('/api/save', { source: S.source, leaving: true, stamp: saveStamp(), path: S.path });
      } catch (error) {}
      return baseLeave.apply(this, arguments);
    };
  }
  if (typeof proofPost === 'function') {
    const basePost = proofPost;
    proofPost = function (kind, delta, detail, path) {
      try {
        stash(EVENT, { kind, words: proofWords(), delta, detail, path });
      } catch (error) {}
      return basePost.apply(this, arguments);
    };
  }
  addEventListener('pagehide', remember);
  if (typeof thinkFlush === 'function') {
    const boardLeave = (event) => {
      if (event.type === 'pagehide') thinkEndEdit();
      else if (document.visibilityState !== 'hidden') return;
      const { pending } = THINK;
      if (pending) stash('/api/board_save', { path: pending.path, board: { ...pending.board, nodes: typeof thinkLive === 'function' ? thinkLive(pending.board.nodes) : pending.board.nodes } });
    };
    addEventListener('pagehide', boardLeave, true);
    document.addEventListener('visibilitychange', boardLeave, true);
  }
  if (typeof settle === 'function') {
    const baseSettle = settle;
    settle = async function () {
      const engine = window.MANICULE_IPAD && window.MANICULE_IPAD.engine;
      if (!engine || typeof engine.isReady !== 'function' || engine.isReady()) return baseSettle.apply(this, arguments);
      await Promise.race([baseSettle.apply(this, arguments), new Promise((resolve) => setTimeout(resolve, 600))]);
      return typeof saveNow === 'function' ? saveNow() : true;
    };
  }
})();
