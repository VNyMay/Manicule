const PR = { path: null, open: false, started: false, delta: 0, dirty: false, first: 0, idle: null, typedAt: 0, touchedAt: 0, pasteAt: 0, editor: null, chain: Promise.resolve() };
const PR_SWITCH = new Set(['/api/open', '/api/close', '/api/new', '/api/copy', '/api/version_copy', '/api/sample', '/api/pick', '/api/import', '/api/eb_open']);
const PR_IDLE = 5000;
const PR_BATCH = 30000;

function proofWords() {
  const source = S.source || '';
  if (!Number.isFinite(S.words)) return histWordsOf(source);
  if (typeof S.lastSent !== 'string' || S.lastSent === source) return S.words;
  return Math.max(0, S.words + histWordsOf(source) - histWordsOf(S.lastSent));
}

function proofSend(kind, delta = 0, detail = null) {
  const path = PR.path;
  if (!path) return PR.chain;
  PR.chain = PR.chain
    .then(() => {
      if (kind === 'open') {
        if (!PR.open || PR.path !== path) return null;
        PR.started = true;
      } else if (!PR.started) return null;
      return api('/api/record_event', { kind, words: proofWords(), delta, detail, path });
    })
    .catch(() => null);
  return PR.chain;
}

function proofBeacon(kind, delta = 0) {
  if (!PR.path || !PR.started) return;
  const body = JSON.stringify({ kind, words: proofWords(), delta, detail: null, path: PR.path });
  if (!navigator.sendBeacon('/api/record_event', new Blob([body], { type: 'application/json' }))) fetch('/api/record_event', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body }).catch(() => null);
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
  if (delta !== null && PR.open) proofSend('type', delta);
  return PR.chain;
}

function proofStart() {
  proofBind();
  proofTake();
  PR.path = S.path || null;
  PR.open = Boolean(PR.path);
  PR.started = false;
  if (!PR.open) return;
  const path = PR.path;
  PR.chain = PR.chain.then(async () => {
    for (let tries = 0; tries < 50 && typeof S.lastSent !== 'string' && PR.open && PR.path === path; tries += 1) await sleep(200);
  });
  proofSend('open');
}

async function proofBefore(route) {
  if (!PR_SWITCH.has(route)) return;
  if (typeof closeProof === 'function') closeProof();
  if (!PR.open) return;
  proofFlush();
  PR.open = false;
  await proofSend('close');
}

function proofLeave() {
  if (!PR.open) return;
  const delta = proofTake();
  if (delta !== null) proofBeacon('type', delta);
  proofBeacon('close');
  PR.open = false;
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

function proofBind() {
  if (typeof FLOW === 'undefined' || !FLOW.editor || PR.editor === FLOW.editor) return;
  PR.editor = FLOW.editor;
  FLOW.editor.on('transaction', proofTransaction);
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

document.addEventListener(
  'paste',
  (event) => {
    PR.touchedAt = Date.now();
    if (!proofInEditor(event) || !proofMine()) return;
    const text = event.clipboardData ? event.clipboardData.getData('text/plain') : '';
    if (!text) return;
    PR.pasteAt = PR.touchedAt;
    proofBind();
    proofFlush();
    setTimeout(() => {
      proofTake();
      proofEnsure();
      proofSend('paste', text.length, { chars: text.length });
    }, 60);
  },
  true,
);

window.addEventListener('pagehide', proofLeave);
