const PR = { path: null, open: false, started: false, run: 0, counted: null, queue: [], delta: 0, dirty: false, first: 0, idle: null, typedAt: 0, touchedAt: 0, pasteAt: 0, editor: null, chain: Promise.resolve(), text: null, ops: [] };
const PR_SWITCH = new Set(['/api/open', '/api/close', '/api/new', '/api/copy', '/api/version_copy', '/api/restore_copy', '/api/save_copy', '/api/sample', '/api/pick', '/api/import', '/api/eb_open', '/api/ai_open', '/api/process_doc', '/api/files_choose']);
const PR_IDLE = 5000;
const PR_BATCH = 30000;
const PR_RUN = 1000;
const PR_BURST = 32;
const PR_CRC = Array.from({ length: 256 }, (_, start) => {
  let value = start;
  for (let bit = 0; bit < 8; bit += 1) value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1;
  return value >>> 0;
});

function proofSum(text) {
  let sum = -1;
  for (let i = 0; i < text.length; i += 1) {
    const unit = text.charCodeAt(i);
    sum = PR_CRC[(sum ^ unit) & 255] ^ (sum >>> 8);
    sum = PR_CRC[(sum ^ (unit >>> 8)) & 255] ^ (sum >>> 8);
  }
  return (sum ^ -1) >>> 0;
}

function proofCut(old, next) {
  const most = Math.min(old.length, next.length);
  let head = 0;
  while (head < most && old.charCodeAt(head) === next.charCodeAt(head)) head += 1;
  if (head && (old.charCodeAt(head - 1) & 0xfc00) === 0xd800) head -= 1;
  let end = 0;
  while (end < most - head && old.charCodeAt(old.length - 1 - end) === next.charCodeAt(next.length - 1 - end)) end += 1;
  if (end && (old.charCodeAt(old.length - end) & 0xfc00) === 0xdc00) end -= 1;
  return { pos: head, del: old.length - head - end, ins: next.slice(head, next.length - end) };
}

function proofCuts(old, next) {
  const whole = proofCut(old, next);
  if (whole.del <= PR_BURST || whole.ins.length <= PR_BURST) return [whole];
  const lines = (text) => text.match(/[^\n]*\n|[^\n]+/g) || [];
  const cuts = [];
  let at = whole.pos;
  let gone = '';
  let made = '';
  const close = () => {
    const cut = proofCut(gone, made);
    if (cut.del || cut.ins) cuts.push({ pos: at + cut.pos, del: cut.del, ins: cut.ins });
    at += made.length;
    gone = '';
    made = '';
  };
  histMyers(lines(old.substr(whole.pos, whole.del)), lines(whole.ins), 400).forEach((op) => {
    if (op.t === '-') gone += op.v;
    else if (op.t === '+') made += op.v;
    else {
      close();
      at += op.v.length;
    }
  });
  close();
  return cuts;
}

function proofSample(how = 1) {
  if (PR.text === null || !PR.path || S.path !== PR.path || typeof S.source !== 'string' || S.source === PR.text) return;
  const now = Date.now();
  proofCuts(PR.text, S.source).forEach((cut) => {
    const last = PR.ops[PR.ops.length - 1];
    const kind = how || cut.ins.length > PR_BURST ? 1 : 0;
    const runs = last && !kind && !last.how && now - last.end < PR_RUN;
    if (runs && !cut.del && last.ins && cut.pos === last.pos + last.ins.length) {
      last.ins += cut.ins;
      last.end = now;
    } else if (runs && !cut.ins && !last.ins && (cut.pos + cut.del === last.pos || cut.pos === last.pos)) {
      last.pos = cut.pos;
      last.del += cut.del;
      last.end = now;
    } else PR.ops.push({ ...cut, start: now, end: now, how: kind });
  });
  PR.text = S.source;
}

function proofOps() {
  proofSample();
  if (PR.text === null || !PR.ops.length) return null;
  const now = Date.now();
  const ops = PR.ops.map((op) => [op.pos, op.del, op.ins, Math.max(0, now - op.start), Math.max(0, op.end - op.start), ...(op.how ? [1] : [])]);
  PR.ops = [];
  return { ops, sum: proofSum(PR.text) };
}

function proofBase() {
  PR.ops = [];
  PR.text = PR.path && S.path === PR.path && typeof S.source === 'string' ? S.source : null;
  return PR.text === null ? null : { text: PR.text };
}

function proofWords() {
  const source = S.source || '';
  const known = Number.isFinite(S.words) && typeof S.wordsOf === 'string' ? { words: S.words, of: S.wordsOf } : PR.counted;
  if (!known) return histWordsOf(source);
  if (known.of === source) return known.words;
  return Math.max(0, known.words + histWordsOf(source) - histWordsOf(known.of));
}

function proofPost(kind, delta, detail, path) {
  const item = { kind, words: proofWords(), delta, detail, path };
  if (PR.bundle) PR.bundle.push(item);
  else proofOut([item]);
}

function proofOut(items) {
  const send = (data) => navigator.sendBeacon('/api/record_event', new Blob([JSON.stringify(data)], { type: 'application/json' }));
  if (items.length > 1 && send({ path: items[0].path, list: items })) return;
  items.forEach((item) => {
    if (!send(item)) fetch('/api/record_event', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(item) }).catch(() => null);
  });
}

function proofSend(kind, delta = 0, detail = null) {
  const path = PR.path;
  if (!path) return PR.chain;
  const extra = kind === 'open' ? proofBase() : proofOps();
  const full = extra ? { ...(detail || {}), ...extra } : detail;
  const item = { kind, delta, detail: full, path, run: PR.run };
  PR.queue.push(item);
  PR.chain = PR.chain
    .then(() => {
      const at = PR.queue.indexOf(item);
      if (at < 0) return null;
      PR.queue.splice(at, 1);
      if (kind === 'open') {
        if (PR.run !== item.run || PR.path !== path || (!PR.open && !proofBusy(item.run))) return null;
        PR.started = true;
      } else if (!PR.started) return null;
      return api('/api/record_event', { kind, words: proofWords(), delta, detail: full, path });
    })
    .catch(() => null);
  return PR.chain;
}

function proofBeacon(kind, delta = 0) {
  if (!PR.path || !PR.started) return;
  proofPost(kind, delta, proofOps(), PR.path);
}

function proofBusy(run) {
  return PR.queue.some((item) => item.run === run && item.kind !== 'open' && item.kind !== 'close');
}

function proofRush() {
  proofSample();
  const busy = PR.started || PR.dirty || PR.ops.length > 0 || proofBusy(PR.run);
  PR.queue.splice(0).forEach((item) => {
    if (!busy) return;
    if (item.run !== PR.run || item.path !== PR.path) return;
    if (item.kind === 'open') PR.started = true;
    else if (!PR.started) return;
    proofPost(item.kind, item.delta, item.detail, item.path);
  });
}

function proofTake() {
  clearTimeout(PR.idle);
  PR.idle = null;
  const had = PR.dirty;
  const delta = PR.delta;
  PR.dirty = false;
  PR.delta = 0;
  PR.first = 0;
  return had ? delta : null;
}

function proofEnsure() {
  if (PR.open || !PR.path) return;
  PR.open = true;
  proofSend('open');
}

function proofFlush() {
  const delta = proofTake();
  proofSample();
  if ((delta !== null || PR.ops.length) && PR.open) proofSend('type', delta || 0);
  return PR.chain;
}

function proofSaved() {
  if (!PR.open || !PR.started || PR.dirty || PR.text === null || !PR.path || S.path !== PR.path || S.source === PR.text) return;
  proofFlush();
}

function proofStart() {
  proofBind();
  if (PR.open && PR.started && PR.path && PR.path === S.path) proofFlush();
  else proofTake();
  PR.path = S.path || null;
  PR.open = Boolean(PR.path);
  PR.started = false;
  PR.counted = null;
  PR.run += 1;
  if (!PR.open) return;
  const path = PR.path;
  const run = PR.run;
  const source = S.source;
  if (typeof source === 'string' && S.wordsOf !== source)
    api('/api/words', { source, path })
      .then((got) => {
        if (PR.run === run && got && Number.isFinite(got.words)) PR.counted = { words: got.words, of: source };
      })
      .catch(() => null);
  PR.chain = PR.chain.then(async () => {
    for (let tries = 0; tries < 50 && (typeof S.lastSent !== 'string' || typeof S.wordsOf !== 'string') && !PR.counted && PR.open && PR.run === run; tries += 1) await sleep(200);
  });
  proofSend('open');
}

async function proofBefore(route) {
  if (!PR_SWITCH.has(route)) return;
  if (typeof closeProof === 'function') closeProof();
  if (!PR.open) return;
  proofFlush();
  PR.open = false;
  const sent = proofSend('close');
  PR.text = null;
  PR.ops = [];
  await sent;
}

function proofLeave() {
  if (!PR.open) return;
  PR.bundle = [];
  proofRush();
  const delta = proofTake();
  if (delta !== null) proofBeacon('type', delta);
  proofBeacon('close');
  const items = PR.bundle;
  PR.bundle = null;
  proofOut(items);
  PR.open = false;
  PR.text = null;
  PR.ops = [];
}

function proofMine() {
  return Boolean(PR.path) && S.path === PR.path && typeof FLOW !== 'undefined' && !FLOW.pulling && (FLOW.loadedPath === undefined || FLOW.loadedPath === S.path);
}

function proofCites(fragment) {
  const keys = [];
  fragment.descendants((node) => {
    if (node.type.name === 'chip' && node.attrs.kind === 'cite') keys.push(...(String(node.attrs.src || '').match(/@[\w:.\-/]+/g) || []).map((key) => key.slice(1)));
  });
  return keys;
}

function proofInserted(tr) {
  let chars = 0;
  const keys = new Set();
  tr.steps.forEach((step, index) => {
    const slice = step.slice;
    if (!slice || !slice.content || !slice.content.size) return;
    slice.content.descendants((node) => {
      if (node.isText) chars += node.text.length;
    });
    const added = proofCites(slice.content);
    if (!added.length) return;
    const before = typeof step.from === 'number' && step.to > step.from ? proofCites(tr.docs[index].slice(step.from, step.to).content) : [];
    added.filter((key) => !before.includes(key)).forEach((key) => keys.add(key));
  });
  return { chars, keys: [...keys] };
}

function proofTransaction({ transaction: tr }) {
  if (!tr.docChanged || !proofMine()) return;
  const now = Date.now();
  if (now - PR.touchedAt > 3000) return;
  const undoing = Boolean(tr.getMeta('history$'));
  const pasting = tr.getMeta('paste') || tr.getMeta('uiEvent') === 'paste' || now - PR.pasteAt < 400;
  const { chars, keys } = undoing ? { chars: 0, keys: [] } : proofInserted(tr);
  proofEnsure();
  PR.dirty = true;
  if (!pasting && now - PR.typedAt < 1500) PR.delta += chars;
  keys.forEach((key) => proofSend('cite', 0, { ref: key }));
  if (!PR.first) PR.first = now;
  clearTimeout(PR.idle);
  PR.idle = setTimeout(proofFlush, now - PR.first >= PR_BATCH ? 0 : PR_IDLE);
}

function proofUpdate({ transaction: tr }) {
  if (!proofMine()) return;
  const now = Date.now();
  const pasting = tr.getMeta('paste') || tr.getMeta('uiEvent') === 'paste' || now - PR.pasteAt < 400;
  proofSample(tr.getMeta('history$') || pasting || now - PR.typedAt >= 1500 ? 1 : 0);
}

function proofBind() {
  if (typeof FLOW === 'undefined' || !FLOW.editor || PR.editor === FLOW.editor) return;
  PR.editor = FLOW.editor;
  FLOW.editor.on('transaction', proofTransaction);
  FLOW.editor.on('update', proofUpdate);
}

function proofInEditor(event) {
  return typeof FLOW !== 'undefined' && FLOW.root && event.target instanceof Node && FLOW.root.contains(event.target);
}

['keydown', 'beforeinput', 'compositionend'].forEach((name) =>
  document.addEventListener(
    name,
    (event) => {
      PR.touchedAt = Date.now();
      if (proofInEditor(event)) {
        PR.typedAt = PR.touchedAt;
        proofBind();
      }
    },
    true,
  ),
);

document.addEventListener('pointerdown', () => (PR.touchedAt = Date.now()), true);

function proofPasting(text) {
  PR.touchedAt = Date.now();
  if (!text || !proofMine()) return;
  PR.pasteAt = PR.touchedAt;
  proofBind();
  proofFlush();
  setTimeout(() => {
    proofTake();
    proofEnsure();
    proofSend('paste', text.length, { chars: text.length });
  }, 60);
}

document.addEventListener(
  'paste',
  (event) => {
    PR.touchedAt = Date.now();
    if (!proofInEditor(event)) return;
    proofPasting(event.clipboardData ? event.clipboardData.getData('text/plain') : '');
  },
  true,
);

window.addEventListener('pagehide', proofLeave);
