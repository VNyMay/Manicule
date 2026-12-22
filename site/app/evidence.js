const EV = {
  essay: null,
  path: null,
  items: {},
  loading: null,
  results: {},
  pending: {},
  board: null,
  boardPath: null,
  asking: null,
  form: { page: '', quote: '', error: '', busy: false, focus: null },
  open: null,
  panel: null,
  editor: null,
  timer: 0,
  frame: 0,
  down: null,
  shooting: null,
};

const EV_WORDS = { exact: 'Matches the source', changed: 'Changed from the source', none: 'Not checked with a source', wait: 'Checking' };
const EV_RESULT = { exact: 'Matches the source word for word', changed: 'Changed from the source', none: 'Not found in the source' };
const EV_QUOTE = /[“"«]([^“”"«»]{2,})[”"»]\s*[,.;:]?\s*$/;

function evSquash(text) {
  return String(text || '')
    .replace(/\s+/g, ' ')
    .trim();
}

function evPlain(text) {
  return inlinePlain(text).toLowerCase();
}

function evFileUrl(path) {
  return `/Manicule/app/file/${String(path).split('/').map(encodeURIComponent).join('/')}`;
}

function evReset() {
  Object.assign(EV, { path: null, items: {}, loading: null, results: {}, pending: {}, board: null, boardPath: null, asking: null });
  EV.form = { page: '', quote: '', error: '', busy: false, focus: null };
  evClose();
}

function evLoad(force = false) {
  const essay = S.path;
  if (!essay) return Promise.resolve({});
  if (!force && EV.path === essay) return Promise.resolve(EV.items);
  if (!force && EV.loading && EV.loading.path === essay) return EV.loading.promise;
  const promise = api('/api/evidence', { path: essay })
    .catch(() => null)
    .then((reply) => {
      if (S.path !== essay) return EV.items;
      EV.path = essay;
      EV.items = Object.fromEntries(((reply && reply.items) || []).map((item) => [item.id, item]));
      if (EV.loading && EV.loading.path === essay) EV.loading = null;
      return EV.items;
    });
  EV.loading = { path: essay, promise };
  return promise;
}

function evEnsure() {
  if (!S.path || EV.path === S.path || (EV.loading && EV.loading.path === S.path)) return;
  evLoad().then(evRepaint);
}

function evRecord(id) {
  return id && EV.path === S.path ? EV.items[id] || null : null;
}

function evResult(id, quote) {
  const record = evRecord(id);
  if (!record || !evSquash(quote)) return null;
  if (evSquash(quote) === evSquash(record.text)) return { status: 'exact', score: 1, missing: [], extra: [] };
  const key = `${id}\u0001${evSquash(quote)}`;
  if (EV.results[key]) return EV.results[key];
  if (EV.pending[key]) return null;
  const essay = S.path;
  EV.pending[key] = api('/api/evidence_match', { path: essay, id, quote })
    .catch(() => null)
    .then((reply) => {
      delete EV.pending[key];
      if (S.path !== essay) return;
      EV.results[key] = reply && reply.status ? reply : { status: 'none', score: 0, missing: [], extra: [] };
      evRepaint();
    });
  return null;
}

function evStatus(node) {
  if (!node.capture) return 'none';
  if (EV.path !== S.path) return 'wait';
  if (!evRecord(node.capture)) return 'none';
  if (node.kind !== 'quote') return 'exact';
  const result = evResult(node.capture, node.text);
  return result ? result.status : 'wait';
}

function evRepaint() {
  cancelAnimationFrame(EV.frame);
  EV.frame = requestAnimationFrame(() => {
    if (typeof thinkOn === 'function' && thinkOn() && THINK.board) thinkRender();
    evSoon();
  });
}

function evDot(status) {
  return h('i', { class: `ev-dot ev-${status}`, title: EV_WORDS[status], role: 'img', 'aria-label': EV_WORDS[status] });
}

function evPdfOf(node) {
  if (node.kind !== 'source') return '';
  if (/\.pdf$/i.test(node.ref || '') && !String(node.ref).startsWith('@')) return node.ref;
  return (node.fields && node.fields.pdf) || '';
}

function evName(author) {
  const first = String(author || '')
    .split(';')[0]
    .trim();
  if (!first) return '';
  if (first.startsWith('{') || /^org:/i.test(first)) return srcLead(first);
  const parts = first.split(',').map((part) => part.trim());
  return parts.length === 2 && parts[1] ? `${parts[1]} ${parts[0]}` : first;
}

function evByline(fields) {
  const year = (String(fields.date || fields.published || '').match(/\d{4}/) || [''])[0];
  return [evName(fields.author), fields.container || fields.site, year].filter(Boolean).join(' · ');
}

function evSourceOf(node) {
  const source = node.evidence ? thinkNode(node.evidence) : null;
  return source && source.kind === 'source' ? source : null;
}

function evMarked(context, passage, reach = 0) {
  const out = h('div', { class: 'ev-page' });
  const text = evSquash(context);
  const mark = evSquash(passage);
  let at = mark ? text.indexOf(mark) : -1;
  if (at < 0 && mark) at = text.toLowerCase().indexOf(mark.toLowerCase());
  if (at < 0) {
    out.append(h('mark', { text: mark || text }));
    return out;
  }
  let before = text.slice(0, at);
  let after = text.slice(at + mark.length);
  if (reach && before.length > reach) before = `…${before.slice(-reach).replace(/^\S*\s/, '')}`;
  if (reach && after.length > reach) after = `${after.slice(0, reach).replace(/\s\S*$/, '')}…`;
  out.append(before, h('mark', { text: text.slice(at, at + mark.length) }), after);
  return out;
}

function evPicture(record) {
  return `${evFileUrl(record.png)}?v=${encodeURIComponent(record.shot || record.captured || '')}`;
}

function evSnap(record, small) {
  const box = h('div', { class: small ? 'ev-snap' : 'ev-shot' });
  if (record.png) box.append(annotatePicture(evPicture(record), record.marks, ...(record.size || [])));
  else box.append(evMarked(record.context || record.text, record.text, small ? 90 : 0));
  return box;
}

function evWeb(record) {
  return [record.url, record.origin].some((value) => /^https?:\/\//i.test(value || ''));
}

function evShotTools(node, record) {
  const row = h('div', { class: 'ev-shot-tools' });
  if (!record.png && evWeb(record) && node.kind === 'quote') {
    const shoot = evButton('Snapshot', () => evShoot(record.id), 'soft');
    if (EV.shooting === record.id) shoot.classList.add('busy');
    row.append(shoot);
  }
  if (record.png) row.append(evButton('Mark up', () => evMarkUp(record.id)), evButton('Add to document', () => evToEssay(node.id, record.id)));
  return row.children.length ? row : null;
}

async function evShoot(capture) {
  if (EV.shooting) return;
  const essay = S.path;
  EV.shooting = capture;
  evPanel();
  let reply = null;
  try {
    reply = await api('/api/capture_web_snapshot', { path: essay, id: capture });
  } catch (error) {
    reply = null;
  }
  EV.shooting = null;
  if (S.path !== essay) return;
  if (!reply || reply.error || !reply.evidence) {
    toast((reply && reply.error) || 'Could not take the snapshot', true);
    evPanel();
    return;
  }
  EV.items[capture] = reply.evidence;
  thinkRender();
}

function evMarkUp(capture) {
  const record = evRecord(capture);
  if (!record || !record.png) return;
  const essay = S.path;
  const url = evPicture(record);
  const open = (width, height) =>
    annotateOpen({
      image: url,
      width,
      height,
      marks: record.marks || [],
      title: 'Mark up',
      onSave: async (marks) => {
        const reply = await api('/api/evidence_marks', { path: essay, id: capture, marks });
        if (!reply || reply.error || !reply.evidence) {
          toast((reply && reply.error) || 'Could not save the marks', true);
          return false;
        }
        if (S.path === essay) {
          EV.items[capture] = reply.evidence;
          thinkRender();
        }
        return true;
      },
    });
  const [width, height] = record.size || [];
  if (width && height) return open(width, height);
  const probe = new Image();
  probe.onload = () => open(probe.naturalWidth, probe.naturalHeight);
  probe.src = url;
}

function evWords(text) {
  return (inlinePlain(text).toLowerCase().match(/[\p{L}\p{N}]+/gu) || []).join(' ');
}

function evSpotFor(doc, quote) {
  const words = evWords(quote).split(' ').filter(Boolean);
  const key = words.slice(0, Math.min(words.length, 6)).join(' ');
  let at = null;
  let end = null;
  doc.forEach((node, offset) => {
    if (at === null && key && node.textContent && ` ${evWords(node.textContent)} `.includes(` ${key} `)) at = offset + node.nodeSize;
    const title = node.type.name === 'heading' ? node.textContent.trim().toLowerCase() : '';
    if (end === null && ((node.attrs && ['sources', 'bibliography', 'references'].includes(node.attrs.kind)) || (title && FLOW_END.some((word) => title.startsWith(word))))) end = offset;
  });
  return { at: at === null ? (end === null ? doc.content.size : end) : at, found: at !== null };
}

async function evToEssay(id, capture) {
  const record = evRecord(capture);
  const node = thinkNode(id);
  if (!record || !record.png || !node || typeof FLOW === 'undefined' || !FLOW.editor) return;
  const essay = S.path;
  const source = node.kind === 'source' ? node : evSourceOf(node);
  const title = inlinePlain((source && source.fields && source.fields.title) || record.title || (source && source.text) || record.site || '').trim();
  let reply = null;
  try {
    reply = await api('/api/annotate_save', { path: essay, src: record.png, marks: record.marks || [], name: `${title || record.site || 'source'} passage` });
  } catch (error) {
    reply = null;
  }
  if (S.path !== essay || !FLOW.editor) return;
  if (!reply || reply.error || !reply.src) {
    toast((reply && reply.error) || 'Could not add the snapshot', true);
    return;
  }
  const key = source && String(source.ref || '').startsWith('@') ? source.ref.slice(1) : '';
  const lines = [':::figure', `src: ${reply.src}`, title ? `caption: ${title.replace(/\s+/g, ' ')}` : null, key ? `source: [@${key}]` : null, ':::'].filter(Boolean);
  let made = [];
  try {
    flowDocFrom(flowBlocks(flowWithId(lines), 0)).content.forEach((item) => made.push(item.type.name === 'figureBlock' ? item.type.create({ ...item.attrs, uid: flowNextUid() }) : item));
  } catch (error) {
    made = [];
  }
  if (!made.length) return;
  const { state } = FLOW.editor;
  const spot = evSpotFor(state.doc, node.kind === 'quote' ? node.text : record.text);
  FLOW.editor.view.dispatch(state.tr.insert(spot.at, made));
  if (typeof thinkMarkNew === 'function') thinkMarkNew([spot.at]);
  toast(spot.found ? 'Added under its sentence' : 'Added to the document', 'ok', [{ label: 'Show', run: () => evShowIn(spot.at) }]);
}

function evShowIn(pos) {
  if (typeof thinkSetMode === 'function') thinkSetMode('write');
  if (typeof thinkScrollTo === 'function') setTimeout(() => thinkScrollTo(Math.max(1, pos)), 120);
}

function evHold(el) {
  ['pointerdown', 'mousedown', 'dblclick'].forEach((type) => el.addEventListener(type, (event) => event.stopPropagation()));
  return el;
}

function evButton(text, run, look = 'soft') {
  const button = h('button', { type: 'button', class: `ev-btn pill small ${look}`, text });
  button.addEventListener('click', (event) => {
    event.stopPropagation();
    run();
  });
  return evHold(button);
}

function evForm(node) {
  const form = evHold(h('form', { class: 'ev-form' }));
  const page = h('input', { type: 'text', class: 'ev-page-no', placeholder: 'Page', inputmode: 'numeric', spellcheck: 'false', 'data-f': 'page' });
  const quote = h('textarea', { class: 'ev-quote', rows: '3', placeholder: 'The exact words', spellcheck: 'false', 'data-f': 'quote' });
  page.value = EV.form.page;
  quote.value = EV.form.quote;
  page.addEventListener('input', () => (EV.form.page = page.value));
  quote.addEventListener('input', () => (EV.form.quote = quote.value));
  const cancel = () => {
    EV.asking = null;
    EV.form = { page: '', quote: '', error: '', busy: false, focus: null };
    thinkRender();
    THINK.canvas.focus({ preventScroll: true });
  };
  form.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      cancel();
    } else if (event.key === 'Enter' && !event.shiftKey && event.target === quote) {
      event.preventDefault();
      evPdfSubmit(node.id);
    }
  });
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    evPdfSubmit(node.id);
  });
  form.addEventListener('focusin', (event) => (EV.form.focus = event.target.dataset.f || null));
  form.addEventListener('focusout', () =>
    setTimeout(() => {
      if (form.isConnected && !form.contains(document.activeElement)) EV.form.focus = null;
    }, 0),
  );
  const go = h('button', { type: 'submit', class: `ev-btn pill small solid${EV.form.busy ? ' busy' : ''}` }, h('span', { text: 'Save quote' }));
  go.disabled = EV.form.busy;
  form.append(h('div', { class: 'ev-form-row' }, page, quote), h('div', { class: 'ev-form-foot' }, h('span', { class: 'ev-error', role: 'alert', text: EV.form.error || '' }), evButton('Cancel', cancel, 'quiet'), go));
  if (EV.form.focus) {
    const field = EV.form.focus === 'page' ? page : quote;
    requestAnimationFrame(() => {
      if (!field.isConnected) return;
      field.focus({ preventScroll: true });
      field.setSelectionRange(field.value.length, field.value.length);
    });
  }
  return form;
}

function evSourceTools(node, host) {
  if (node.fields && !String(node.ref || '').startsWith('@')) host.append(evButton('Add to sources', () => evAddSource(node.id)));
  if (evPdfOf(node) && EV.asking !== node.id)
    host.append(
      evButton('Add quote', () => {
        EV.asking = node.id;
        EV.form = { page: '', quote: '', error: '', busy: false, focus: 'quote' };
        thinkRender();
      }),
    );
}

function evidenceCard(node, card) {
  evEnsure();
  const sub = card.querySelector('.tk-sub');
  if (node.kind === 'quote') {
    card.querySelector('.tk-tag').append(evDot(evStatus(node)));
    const record = evRecord(node.capture);
    if (record) card.querySelector('.tk-text').after(evSnap(record, true));
    const source = evSourceOf(node);
    if (source && sub && !String(source.ref || '').startsWith('@')) sub.textContent = source.text;
  }
  if (node.kind === 'source' && node.fields && sub) {
    const line = evByline(node.fields);
    if (line && !String(node.ref || '').startsWith('@')) sub.textContent = line;
  }
  if (node.kind === 'source') {
    const tools = h('div', { class: 'ev-tools' });
    evSourceTools(node, tools);
    if (tools.children.length) card.append(tools);
    if (EV.asking === node.id) card.append(evForm(node));
  }
}

function evidenceItem(node, item) {
  evEnsure();
  const small = item.querySelector('.tk-by');
  const text = item.querySelector('.tk-item-text');
  if (node.kind === 'quote') {
    const source = evSourceOf(node);
    if (source && small) small.textContent = source.text;
    item.append(evDot(evStatus(node)));
  }
  if (node.kind === 'source') {
    if (node.fields && small && !String(node.ref || '').startsWith('@')) small.textContent = evByline(node.fields) || small.textContent;
    const tools = h('div', { class: 'ev-tools' });
    evSourceTools(node, tools);
    if (tools.children.length) text.append(tools);
    if (EV.asking === node.id) text.append(evForm(node));
  }
}

function evidenceMade(node) {
  if (!evPdfOf(node)) return;
  EV.asking = node.id;
  EV.form = { page: '', quote: '', error: '', busy: false, focus: 'quote' };
}

function evidencePaste(data) {
  if (!THINK.board || !S.path || !data) return false;
  const text = (data.getData('text/plain') || '').trim();
  const uri = (data.getData('text/uri-list') || '').split(/\r?\n/).find((line) => line.trim() && !line.startsWith('#')) || '';
  if (/^https?:\/\/\S+$/i.test((uri || text).trim())) return false;
  const files = [...(data.files || [])];
  if (files.length && !files.some((file) => /^image\//.test(file.type))) return false;
  evCapture({ files, text });
  return true;
}

async function evCapture(copy) {
  const essay = S.path;
  THINK.add.classList.add('busy');
  let reply = null;
  try {
    reply = await api('/api/capture_clipboard', { path: essay });
  } catch (error) {
    reply = null;
  }
  THINK.add.classList.remove('busy');
  if (S.path !== essay || THINK.path !== essay || !THINK.board) return;
  if (!reply || reply.stale || reply.error || !reply.evidence) {
    if (copy.text || copy.files.length) thinkTake({ files: copy.files, getData: (type) => (type === 'text/plain' ? copy.text : '') });
    else if (reply && reply.error) toast(reply.error, true);
    return;
  }
  await evLoad(true);
  if (S.path !== essay || THINK.path !== essay) return;
  evPlace(reply.evidence, reply.fields || {});
}

function evFindSource(fields) {
  const url = String(fields.url || '').replace(/\/$/, '');
  const title = evPlain(fields.title);
  const refs = typeof srcEntries === 'function' ? srcEntries() : {};
  return (
    THINK.board.nodes.find((node) => {
      if (node.kind !== 'source') return false;
      const entry = String(node.ref || '').startsWith('@') ? refs[node.ref.slice(1)] || {} : {};
      const urls = [node.ref, node.fields && node.fields.url, entry.url].map((value) => String(value || '').replace(/\/$/, ''));
      const titles = [node.fields && node.fields.title, entry.title].map(evPlain);
      return (url && urls.includes(url)) || (title && titles.includes(title));
    }) || null
  );
}

function evPlace(entry, fields) {
  const record = EV.items[entry.id] || entry;
  const blank = { x: 0, y: 0, parent: null };
  const made = [];
  if (entry.kind === 'image') {
    const line = String(entry.text || '').split('\n')[0].trim().slice(0, 120);
    made.push({ id: thinkMakeId(), kind: 'image', text: line, ref: record.png || '', capture: entry.id, ...blank });
  } else if (entry.kind === 'web') {
    let source = evFindSource(fields);
    if (!source) {
      const title = fields.title || entry.title || (typeof thinkUrlTitle === 'function' ? thinkUrlTitle(entry.url) : entry.url);
      source = { id: thinkMakeId(), kind: 'source', text: title, ref: entry.url, fields: { ...fields, title }, capture: entry.id, ...blank };
    }
    made.push({ id: thinkMakeId(), kind: 'quote', text: entry.text, ref: '', evidence: source.id, capture: entry.id, ...blank });
    if (!thinkNode(source.id)) made.push(source);
  } else made.push({ id: thinkMakeId(), kind: 'quote', text: entry.text, ref: '', ...blank });
  thinkPush();
  THINK.board.nodes.push(...made);
  THINK.board.inbox.unshift(...made.map((node) => node.id));
  THINK.sel = made[0].id;
  thinkChanged();
}

async function evPdfSubmit(id) {
  const node = thinkNode(id);
  const quote = evSquash(EV.form.quote);
  if (!node || !quote || EV.form.busy) return;
  const essay = S.path;
  EV.form.busy = true;
  EV.form.error = '';
  thinkRender();
  let reply = null;
  try {
    reply = await api('/api/capture_pdf', { path: essay, pdf: evPdfOf(node), page: EV.form.page.trim(), quote });
  } catch (error) {
    reply = null;
  }
  EV.form.busy = false;
  if (S.path !== essay || THINK.path !== essay) return;
  const live = thinkNode(id);
  if (!live || !reply || reply.error || reply.stale || !reply.evidence) {
    EV.form.error = (reply && reply.error) || 'The PDF could not be read';
    thinkRender();
    return;
  }
  await evLoad(true);
  if (S.path !== essay || !thinkNode(id)) return;
  const entry = reply.evidence;
  EV.results[`${entry.id}\u0001${quote}`] = reply.match;
  thinkPush();
  const fields = reply.fields || {};
  if (!live.fields) live.fields = { ...fields, type: fields.type || 'book', title: fields.title || live.text, pdf: evPdfOf(live) };
  if (!live.capture) live.capture = entry.id;
  if (!String(live.ref || '').startsWith('@') && fields.title) live.text = fields.title;
  const made = { id: thinkMakeId(), kind: 'quote', text: quote, ref: '', x: 0, y: 0, parent: null, evidence: live.id, capture: entry.id };
  THINK.board.nodes.push(made);
  const at = THINK.board.inbox.indexOf(live.id);
  if (at >= 0) THINK.board.inbox.splice(at + 1, 0, made.id);
  else {
    made.parent = thinkLowest(live.id);
    Object.assign(made, thinkBelow(live.id, THINK_KINDS.quote.width));
  }
  EV.asking = null;
  EV.form = { page: '', quote: '', error: '', busy: false, focus: null };
  THINK.sel = made.id;
  thinkChanged();
  THINK.canvas.focus({ preventScroll: true });
  evOpen(made.id);
}

function evAddSource(id) {
  const node = thinkNode(id);
  if (!node || !node.fields || typeof addSource !== 'function') return;
  const fields = { ...node.fields };
  if (!SRC_FORMS[fields.type]) fields.type = fields.url ? 'website' : 'book';
  if (!srcClean(fields.title)) fields.title = node.text;
  const url = srcClean(fields.url).replace(/\/$/, '');
  const title = evPlain(fields.title);
  const same = Object.entries(srcEntries()).find(([, entry]) => (url && srcClean(entry.url).replace(/\/$/, '') === url) || (title && evPlain(entry.title) === title));
  const { key, existed } = same ? { key: same[0], existed: true } : addSource(fields);
  if (!S.sources || !S.sources[key]) {
    const who = srcLead(fields.author) || String(fields.title || key).split(/\s+/).slice(0, 3).join(' ');
    const year = (String(fields.date || '').match(/\d{4}/) || [''])[0];
    S.sources = { ...(S.sources || {}), [key]: `${who} ${year}`.trim() };
  }
  thinkPush();
  node.ref = `@${key}`;
  thinkChanged();
  toast(existed ? 'Already in your sources' : 'Source added');
}

function evOpen(id) {
  EV.open = id;
  evPanel();
}

function evClose() {
  EV.open = null;
  if (EV.panel) conceal(EV.panel, true);
  EV.panel = null;
}

function evWhen(stamp) {
  const at = new Date(stamp);
  if (Number.isNaN(at.getTime())) return '';
  return at.toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
}

function evPanel() {
  const node = EV.open && THINK.board ? thinkNode(EV.open) : null;
  if (!node || !THINK.root) return evClose();
  const record = evRecord(node.capture);
  const source = evSourceOf(node);
  const status = evStatus(node);
  const result = record && node.kind === 'quote' ? evResult(node.capture, node.text) : null;
  const title = (source && source.text) || (record && (record.title || record.origin)) || THINK_KINDS[node.kind].label;
  const year = record && (String(record.published || '').match(/\d{4}/) || [''])[0];
  const sub = record ? [record.author, record.site, year, record.page ? `p. ${record.page}` : ''].filter(Boolean).join(' · ') : '';
  const close = h('button', { type: 'button', class: 'ev-close round small', title: 'Close', 'aria-label': 'Close', html: icon('close', 16) });
  close.addEventListener('click', evClose);
  const panel = evHold(h('aside', { class: 'ev-panel', 'aria-label': 'Evidence' }));
  panel.append(h('div', { class: 'ev-head' }, h('div', { class: 'ev-head-text' }, h('b', { text: title }), h('small', { text: sub })), close));
  const body = h('div', { class: 'ev-body' });
  if (record) body.append(evSnap(record, false));
  const shots = record ? evShotTools(node, record) : null;
  if (shots) body.append(shots);
  const label = record ? (node.kind === 'quote' ? EV_RESULT[status] || EV_WORDS.wait : 'Saved') : EV_WORDS.none;
  const where = record ? [record.page ? `Page ${record.page}` : '', record.kind === 'pdf' ? record.origin : ''].filter(Boolean).join(' · ') : '';
  body.append(h('div', { class: `ev-result ev-${record ? status : 'none'}` }, evDot(record ? status : 'none'), h('div', {}, h('b', { text: label }), where ? h('small', { text: where }) : null)));
  if (result && (result.missing.length || result.extra.length)) {
    const row = (name, words, cls) => (words.length ? h('div', { class: 'ev-diff-row' }, h('span', { class: 'ev-diff-name', text: name }), ...words.map((word) => h('span', { class: cls, text: word }))) : null);
    body.append(h('div', { class: 'ev-diff' }, row('Source', result.missing, 'ev-missing'), row('Yours', result.extra, 'ev-extra')));
  }
  if (record) {
    const origin = /^https?:\/\//i.test(record.origin || '') ? h('button', { type: 'button', class: 'ev-link', text: record.origin.replace(/^https?:\/\/(www\.)?/i, '') }) : h('span', { text: record.origin || '' });
    if (origin.tagName === 'BUTTON') origin.addEventListener('click', () => api('/api/link', { url: record.origin }));
    body.append(h('dl', { class: 'ev-meta' }, h('dt', { text: 'From' }), h('dd', {}, origin), h('dt', { text: 'Saved' }), h('dd', { text: evWhen(record.captured) })));
  }
  panel.append(body);
  panel.dataset.id = String(node.id);
  if (EV.panel && EV.panel.dataset.id === panel.dataset.id) panel.classList.add('ev-kept');
  if (EV.panel) EV.panel.replaceWith(panel);
  else THINK.root.append(panel);
  EV.panel = panel;
}

function evKeys() {
  const keys = new Map();
  const entries = typeof srcEntries === 'function' ? srcEntries() : {};
  const records = Object.values(EV.items);
  const board = THINK.board && THINK.path === S.path ? THINK.board : EV.boardPath === S.path ? EV.board : null;
  Object.entries(entries).forEach(([key, entry]) => {
    const url = srcClean(entry.url).replace(/\/$/, '');
    const title = evPlain(entry.title);
    const ids = new Set(records.filter((item) => item.ref === key || (url && String(item.url || '').replace(/\/$/, '') === url) || (title && evPlain(item.title) === title)).map((item) => item.id));
    if (board) {
      board.nodes
        .filter((node) => node.kind === 'source' && node.ref === `@${key}`)
        .forEach((source) => {
          if (source.capture) ids.add(source.capture);
          board.nodes.filter((node) => node.capture && node.evidence === source.id).forEach((node) => ids.add(node.capture));
        });
    }
    const known = [...ids].filter((id) => EV.items[id]);
    if (known.length) keys.set(key, known);
  });
  return keys;
}

function evSoon() {
  clearTimeout(EV.timer);
  EV.timer = setTimeout(evScan, 350);
}

function evBind() {
  if (typeof FLOW === 'undefined' || !FLOW.editor || EV.editor === FLOW.editor) return;
  EV.editor = FLOW.editor;
  FLOW.editor.on('update', evSoon);
}

function evChipStatus(ids, quote) {
  const found = ids.map((id) => evResult(id, quote));
  if (found.some((item) => item && item.status === 'exact')) return 'exact';
  if (found.some((item) => !item)) return 'wait';
  return found.some((item) => item.status === 'changed') ? 'changed' : 'none';
}

function evScan() {
  if (typeof FLOW === 'undefined' || !FLOW.on || !FLOW.editor || !S.path) return;
  if (typeof thinkOn === 'function' && thinkOn()) return;
  evBind();
  if (EV.path !== S.path) {
    evLoad().then(evSoon);
    return;
  }
  if (!(THINK.board && THINK.path === S.path) && EV.boardPath !== S.path) {
    const essay = S.path;
    EV.boardPath = essay;
    api('/api/board', { path: essay })
      .catch(() => null)
      .then((reply) => {
        if (S.path !== essay) return;
        EV.board = reply && reply.board ? reply.board : null;
        evSoon();
      });
    return;
  }
  const view = FLOW.editor.view;
  view.dom.querySelectorAll('.ev-dot').forEach((dot) => dot.remove());
  view.dom.querySelectorAll('[data-ev]').forEach((el) => {
    el.removeAttribute('data-ev');
    el.removeAttribute('aria-description');
    if (el.dataset.evTip) el.removeAttribute('title');
    delete el.dataset.evTip;
  });
  if (!Object.keys(EV.items).length) return;
  const keys = evKeys();
  if (!keys.size) return;
  const doc = FLOW.editor.state.doc;
  doc.descendants((node, pos) => {
    if (node.type.name !== 'chip' || node.attrs.kind !== 'cite') return;
    const parts = typeof flowCiteParse === 'function' ? flowCiteParse(node.attrs.src) : null;
    if (!parts) return;
    const ids = [...new Set(parts.items.flatMap((item) => keys.get(item.key) || []))];
    if (!ids.length) return;
    const at = doc.resolve(pos);
    const found = at.parent.textBetween(0, at.parentOffset, '\n', '￼').match(EV_QUOTE);
    if (!found) return;
    const status = evChipStatus(ids, found[1]);
    const dom = view.nodeDOM(pos);
    if (!dom || dom.nodeType !== 1 || status === 'wait') return;
    dom.setAttribute('data-ev', status);
    dom.setAttribute('aria-description', EV_WORDS[status]);
    if (!dom.title) {
      dom.title = EV_WORDS[status];
      dom.dataset.evTip = '1';
    }
    dom.append(evDot(status));
  });
}

window.addEventListener(
  'keydown',
  (event) => {
    if (event.key !== 'Escape' || !EV.panel || !thinkOn()) return;
    if (event.target && event.target.closest && event.target.closest('input, textarea, [contenteditable="plaintext-only"]')) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    evClose();
  },
  true,
);

function evInit() {
  if (!THINK.root) return;
  THINK.root.addEventListener('pointerdown', (event) => (EV.down = { x: event.clientX, y: event.clientY }), true);
  THINK.root.addEventListener('click', (event) => {
    const hit = event.target.closest && event.target.closest('.ev-snap, .ev-dot');
    const host = hit && hit.closest('[data-id]');
    if (!host || hit.closest('.ev-panel')) return;
    if (EV.down && Math.hypot(event.clientX - EV.down.x, event.clientY - EV.down.y) > 4) return;
    evOpen(host.dataset.id);
  });
  const baseLoad = load;
  load = function (state) {
    baseLoad(state);
    const path = state && state.open ? S.path : null;
    if (path !== EV.essay) {
      evReset();
      EV.essay = path;
    }
    evBind();
    evSoon();
  };
  const baseFlowLoad = flowLoad;
  flowLoad = function () {
    baseFlowLoad.apply(this, arguments);
    evBind();
    evSoon();
  };
  const baseRender = thinkRender;
  thinkRender = function () {
    baseRender();
    if (EV.open) evPanel();
  };
  const baseMode = thinkSetMode;
  thinkSetMode = function (mode, remember) {
    baseMode(mode, remember);
    if (!thinkOn()) {
      evClose();
      evSoon();
    }
  };
  if (S.path && !document.documentElement.classList.contains('home')) {
    EV.essay = S.path;
    evBind();
    evSoon();
  }
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', evInit);
else evInit();
