const MODE = {
  path: null,
  restoring: false,
  leaving: false,
  shown: 'write',
};

const MODE_ORDER = ['think', 'write', 'shape', 'proof'];

Object.assign(ICON_SET, {
  mdShape: '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="4" rx="1.5"/><rect x="13" y="10" width="7" height="10" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/>',
  mdProof: '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
});

function modeHasShape() {
  return typeof window.openShape === 'function';
}

function modeShapeOpen() {
  const root = document.documentElement;
  if (root.classList.contains('shape-open') || root.classList.contains('shape-mode')) return true;
  const view = document.querySelector('#shape:not(.mode-ghost)');
  return Boolean(view && !view.hidden && view.getClientRects().length);
}

function modeNow() {
  const root = document.documentElement;
  if (root.classList.contains('home') || !S.name) return 'write';
  if (root.classList.contains('proof-open')) return 'proof';
  if (modeShapeOpen()) return 'shape';
  if (root.classList.contains('think-mode')) return 'think';
  return 'write';
}

function modeRemember(mode) {
  if (!S.path) return;
  const all = thinkModes();
  delete all[S.path];
  if (mode !== 'write') all[S.path] = mode;
  const keys = Object.keys(all);
  keys.slice(0, Math.max(0, keys.length - 60)).forEach((key) => delete all[key]);
  localStorage.setItem('studio.mode', JSON.stringify(all));
}

function modeCloseOthers(mode) {
  if (mode !== 'proof' && document.documentElement.classList.contains('proof-open') && typeof closeProof === 'function') closeProof();
  if (mode !== 'shape' && modeShapeOpen() && typeof window.closeShape === 'function') window.closeShape();
  if (mode !== 'write') modeFold();
}

function modeFold() {
  if (typeof CHECK !== 'undefined' && CHECK.open) checkClose();
  if (S.settingsOpen && typeof closeSettings === 'function') closeSettings();
  else if (S.panel && typeof closePanel === 'function') closePanel();
}

function modeHome() {
  if (modeNow() !== 'write') modeSet('write');
}

function modeCalm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function modeWait(ms) {
  return new Promise((done) => setTimeout(done, ms));
}

async function modePrepare(mode) {
  if (mode === 'think' && !(THINK.board && THINK.path === S.path)) {
    const essay = S.path;
    thinkLoad();
    for (let tries = 0; tries < 60 && S.path === essay && !(THINK.board && THINK.path === essay); tries += 1) await modeWait(8);
  }
  if (mode === 'proof') {
    const early = MODE.proofEarly;
    MODE.proofEarly = null;
    if (early && early.path === S.path && performance.now() - early.at < 4000) return (await early.ready) || (MODE.pending === 'proof' && proofLoad());
    return proofLoad();
  }
  return true;
}

function modeProofEarly() {
  if (!S.path || modeNow() === 'proof' || MODE.pending === 'proof' || typeof proofLoad !== 'function') return;
  const early = MODE.proofEarly;
  if (early && early.path === S.path && performance.now() - early.at < 2500) return;
  MODE.proofEarly = { path: S.path, at: performance.now(), ready: proofLoad() };
}

function modeGhosts(from) {
  const ghost = (el) => {
    if (!el || !el.getClientRects().length) return null;
    const copy = el.cloneNode(true);
    copy.classList.add('mode-ghost');
    copy.setAttribute('aria-hidden', 'true');
    copy.inert = true;
    return { copy, top: el.scrollTop };
  };
  if (from === 'write') {
    const bar = document.getElementById('fbar');
    return [ghost(document.getElementById('scroll')), bar && bar.dataset.floating ? ghost(bar) : null].filter(Boolean);
  }
  if (from === 'think') return [ghost(THINK.root)].filter(Boolean);
  if (from === 'proof' && PROOF.root) return [{ copy: PROOF.root, keep: true }];
  if (from === 'shape' && SHAPE.root) return [{ copy: SHAPE.root, keep: true }];
  return [];
}

function modeLetGo(ghosts) {
  ghosts.forEach(({ copy, top }) => {
    copy.classList.add('mode-ghost');
    copy.inert = true;
    document.body.append(copy);
    if (top) copy.scrollTop = top;
    const done = () => copy.remove();
    copy.addEventListener('animationend', (event) => event.target === copy && done());
    setTimeout(done, 600);
  });
}

function modeSwap(mode) {
  modeCloseOthers(mode);
  thinkSetMode(mode === 'think' ? 'think' : 'write', false);
  if (mode === 'think') {
    THINK.root.classList.add('tk-enter');
    thinkRender();
    thinkStagger();
  }
  if (mode === 'proof' && !document.documentElement.classList.contains('proof-open')) openProof(true);
  if (mode === 'shape' && !modeShapeOpen()) window.openShape();
}

async function modeSet(mode, remember = true) {
  const root = document.documentElement;
  if (!MODE_ORDER.includes(mode) || !S.name || root.classList.contains('home')) return;
  if (mode === 'shape' && !modeHasShape()) return;
  if (typeof HIST !== 'undefined' && HIST.root && typeof closeHistory === 'function') closeHistory();
  const token = (MODE.token = (MODE.token || 0) + 1);
  const from = modeNow();
  if (remember) modeRemember(mode);
  MODE.pending = mode;
  modePaint();
  if (from === mode) {
    MODE.pending = null;
    modePaint();
    return;
  }
  const ready = await modePrepare(mode);
  if (token !== MODE.token) return;
  MODE.pending = null;
  if (mode === 'proof' && !ready) {
    modePaint();
    return;
  }
  const calm = modeCalm();
  clearTimeout(MODE.timer);
  root.style.setProperty('--mode-dir', MODE_ORDER.indexOf(mode) > MODE_ORDER.indexOf(modeNow()) ? 1 : -1);
  root.classList.remove('mode-in');
  if (THINK.root) THINK.root.classList.remove('tk-enter');
  const ghosts = calm ? [] : modeGhosts(modeNow());
  modeSwap(mode);
  modePaint();
  if (calm) return;
  void root.offsetWidth;
  root.classList.add('mode-in');
  modeLetGo(ghosts);
  if (ghosts.length) motionAfter([...document.querySelectorAll('#scroll, #fbar, #think, #proof, #shape')].filter((el) => !el.classList.contains('mode-ghost')), 70);
  MODE.timer = setTimeout(() => {
    root.classList.remove('mode-in');
    if (THINK.root) THINK.root.classList.remove('tk-enter');
  }, 700);
}

function modePaint() {
  const now = MODE.pending || modeNow();
  document.querySelectorAll('#modeSwitch .tk-mode').forEach((button) => button.classList.toggle('on', button.dataset.mode === now));
  const shape = document.querySelector('#modeSwitch [data-mode=shape]');
  if (shape) shape.hidden = !modeHasShape();
  modeThumb();
  return now;
}

function modeThumb() {
  const box = document.getElementById('modeSwitch');
  const thumb = box && box.querySelector('.mode-thumb');
  const on = box && box.querySelector('.tk-mode.on');
  if (!thumb || !on || !box.offsetWidth) return;
  const tight = document.getElementById('bar').classList.contains('tk-tight');
  const shown = [...box.querySelectorAll('.tk-mode')].filter((button) => !button.hidden);
  const unit = Math.max(38, parseFloat(getComputedStyle(on).minWidth) || 0);
  pillGlide(thumb, 3 + shown.indexOf(on) * unit, undefined, tight ? unit : 88);
}

function modeWatch() {
  const now = modePaint();
  const root = document.documentElement;
  if (now === MODE.shown) return;
  MODE.shown = now;
  if (MODE.restoring || MODE.leaving || root.classList.contains('home') || !S.path || S.path !== MODE.path) return;
  modeRemember(now);
}

function modeOpened(state) {
  const path = state && state.open ? S.path : null;
  if (path === MODE.path) return;
  MODE.path = path;
  if (!path) return;
  const wanted = thinkModes()[path];
  if (wanted !== 'shape' && wanted !== 'proof') {
    MODE.shown = modePaint();
    return;
  }
  MODE.restoring = true;
  setTimeout(async () => {
    try {
      if (MODE.path === path) await modeSet(wanted, false);
    } finally {
      MODE.restoring = false;
      MODE.shown = modePaint();
    }
  }, 0);
}

function modeKeys(event) {
  if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey) return;
  const index = ['1', '2', '3', '4'].indexOf(event.key);
  if (index < 0 || !S.name || document.documentElement.classList.contains('home')) return;
  if (document.querySelector('.cmd-back:not(.leaving), #helpSheet:not(.leaving), .keys-back:not(.leaving)')) return;
  const mode = MODE_ORDER[index];
  event.preventDefault();
  event.stopPropagation();
  if (mode === 'shape' && !modeHasShape()) return;
  modeSet(mode);
}

function modeBuild() {
  const box = document.getElementById('modeSwitch');
  if (!box) return;
  const make = (mode, label, name) => h('button', { type: 'button', class: 'tk-mode', 'data-mode': mode, title: label, html: `${icon(name, 16)}<span>${label}</span>` });
  if (!box.querySelector('[data-mode=shape]')) box.append(make('shape', 'Shape', 'mdShape'));
  if (!box.querySelector('[data-mode=proof]')) box.append(make('proof', 'Proof', 'mdProof'));
  if (!box.querySelector('.mode-thumb')) box.prepend(h('span', { class: 'mode-thumb', 'aria-hidden': 'true' }));
  new ResizeObserver(() => modeThumb()).observe(box);
  MODE_ORDER.forEach((mode, index) => {
    const button = box.querySelector(`[data-mode=${mode}]`);
    button.title = `${button.textContent} (Ctrl+${index + 1})`;
  });
  box.addEventListener('pointerover', (event) => {
    const button = event.target.closest('.tk-mode');
    if (button && button.dataset.mode === 'proof') modeProofEarly();
    if (button && button.dataset.mode === 'think' && S.path && !document.documentElement.classList.contains('home')) thinkLoad();
  });
  box.addEventListener(
    'pointerdown',
    (event) => {
      const button = event.target.closest('.tk-mode');
      if (!button || event.button !== 0 || event.pointerType === 'touch') return;
      MODE.downAt = performance.now();
      modeSet(button.dataset.mode);
    },
    true,
  );
  box.addEventListener(
    'click',
    (event) => {
      const button = event.target.closest('.tk-mode');
      if (!button || !box.contains(button)) return;
      event.stopPropagation();
      if (event.detail && performance.now() - (MODE.downAt || 0) < 1500) return;
      modeSet(button.dataset.mode);
    },
    true,
  );
}

function modeInit() {
  modeBuild();
  const paintThink = thinkPaintModes;
  thinkPaintModes = function () {
    paintThink();
    modePaint();
  };
  const baseLoad = load;
  load = function (state) {
    baseLoad(state);
    modeOpened(state);
  };
  const baseHome = goHome;
  goHome = async function () {
    MODE.leaving = true;
    try {
      modeCloseOthers('write');
      return await baseHome.apply(this, arguments);
    } finally {
      MODE.path = null;
      MODE.leaving = false;
      MODE.shown = modePaint();
    }
  };
  new MutationObserver(modeWatch).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  new MutationObserver(modeWatch).observe(document.body, { childList: true });
  window.addEventListener('keydown', modeKeys, true);
  window.addEventListener('load', () => modePaint());
  modePaint();
  if (S.path && !document.documentElement.classList.contains('home')) modeOpened({ open: true });
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', modeInit);
else modeInit();
