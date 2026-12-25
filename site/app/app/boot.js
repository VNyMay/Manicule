import { boot } from './api.js';
import { createEngine } from './engine.js';
import { installDevice } from './device.js';
import { installExports } from './exports.js';
import { installReady, installWatch } from './install.js';

const HOME = new URL('../', import.meta.url);
const BASE = HOME.pathname;
const STUDIO = JSON.parse(document.getElementById('studio-scripts').textContent).map((src) => new URL(src, HOME).href);
const LOCAL = /^(file|thumb|mytemplates|export)\//;
const isLocal = (raw) => {
  let url;
  try {
    url = new URL(raw, document.baseURI);
  } catch (error) {
    return false;
  }
  if (url.origin !== location.origin) return false;
  return LOCAL.test(url.pathname.slice(1)) || (url.pathname.startsWith(BASE) && LOCAL.test(url.pathname.slice(BASE.length)));
};
const started = performance.now();
const ROOT = document.documentElement;
const progress = (value) => ROOT.style.setProperty('--boot', String(Math.max(0, Math.min(1, value))));
const marks = {};
const mark = (name) => {
  marks[name] = Math.round(performance.now() - started);
};

async function assets(rel) {
  try {
    const response = await fetch(new URL(`assets/${rel.split('/').map(encodeURIComponent).join('/')}`, HOME));
    return response.ok ? new Uint8Array(await response.arrayBuffer()) : null;
  } catch (error) {
    return null;
  }
}

function serviceWorker() {
  if (!('serviceWorker' in navigator) || !window.isSecureContext) return Promise.resolve(null);
  return navigator.serviceWorker.register(new URL('sw.js', HOME), { scope: BASE }).catch(() => null);
}

function answerWorker(api) {
  if (!('serviceWorker' in navigator)) return;
  navigator.serviceWorker.addEventListener('message', async (event) => {
    const { data, ports } = event;
    if (!data || data.type !== 'local' || !ports[0]) return;
    try {
      const reply = await api.request('GET', data.url);
      const body = reply.body ? reply.body.buffer.slice(reply.body.byteOffset, reply.body.byteOffset + reply.body.byteLength) : null;
      ports[0].postMessage({ status: reply.status, type: reply.type, body }, body ? [body] : []);
    } catch (error) {
      ports[0].postMessage({ status: 500, type: 'text/plain', body: null });
    }
  });
}

function patchImages(api) {
  const urls = new Map();
  const swap = async (img) => {
    const raw = img.getAttribute('src');
    if (!raw || !isLocal(raw) || (navigator.serviceWorker && navigator.serviceWorker.controller)) return;
    if (!urls.has(raw)) {
      urls.set(raw, api.request('GET', raw).then((reply) => (reply.status === 200 && reply.body ? URL.createObjectURL(new Blob([reply.body], { type: reply.type })) : '')));
    }
    const url = await urls.get(raw);
    if (url && img.getAttribute('src') === raw) img.src = url;
  };
  new MutationObserver((records) => {
    for (const record of records) {
      if (record.type === 'attributes') swap(record.target);
      else record.addedNodes.forEach((node) => node.nodeType === 1 && (node.tagName === 'IMG' ? swap(node) : node.querySelectorAll('img').forEach(swap)));
    }
  }).observe(document.documentElement, { subtree: true, childList: true, attributes: true, attributeFilter: ['src'] });
}

async function scriptText(src) {
  let failure = new Error(`${src} did not load`);
  for (let attempt = 0; attempt < 5; attempt += 1) {
    if (attempt) await new Promise((resolve) => setTimeout(resolve, 200 * 2 ** attempt));
    try {
      const response = await fetch(src);
      if (response.ok) return `${await response.text()}\n//# sourceURL=${src}\n`;
      failure = new Error(`${src} did not load (${response.status})`);
      if (response.status < 500 && response.status !== 408 && response.status !== 429) break;
    } catch (error) {
      failure = new Error(`${src} did not load`);
    }
  }
  throw failure;
}

async function loadScripts(list) {
  const texts = list.map(scriptText);
  texts.forEach((text) => text.catch(() => null));
  const runs = [];
  let loaded = 0;
  texts.forEach((text) => text.then(() => {
    loaded += 1;
    progress(0.2 + (0.7 * loaded) / texts.length);
  }, () => null));
  for (const [index, text] of texts.entries()) {
    const url = URL.createObjectURL(new Blob([await text], { type: 'text/javascript' }));
    runs.push(new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = url;
      script.async = false;
      script.dataset.src = list[index];
      script.onload = () => {
        URL.revokeObjectURL(url);
        resolve();
      };
      script.onerror = () => reject(new Error(`${list[index]} did not run`));
      document.body.append(script);
    }));
  }
  await Promise.all(runs);
}

async function startStudio() {
  Object.defineProperty(document, 'readyState', { configurable: true, get: () => 'loading' });
  try {
    await loadScripts(STUDIO);
  } finally {
    delete document.readyState;
  }
  document.dispatchEvent(new Event('DOMContentLoaded', { bubbles: true }));
  window.dispatchEvent(new Event('load'));
}

function forgetDeadPages() {
  const clean = (raw) => {
    let all;
    try {
      all = JSON.parse(raw || '{}');
    } catch (error) {
      return null;
    }
    if (!all || typeof all !== 'object') return null;
    let changed = false;
    for (const where of Object.values(all)) {
      if (where && where.paper && /^blob:/.test(String(where.paper.url || ''))) {
        delete where.paper;
        changed = true;
      }
    }
    return changed ? JSON.stringify(all) : null;
  };
  try {
    const local = clean(localStorage.getItem('studio.where'));
    if (local) localStorage.setItem('studio.where', local);
    const saved = window.SAVED_PREFS && typeof window.SAVED_PREFS === 'object' ? clean(window.SAVED_PREFS['studio.where']) : null;
    if (saved) window.SAVED_PREFS['studio.where'] = saved;
  } catch (error) {}
}

function firstVisit() {
  const saved = window.SAVED_PREFS && typeof window.SAVED_PREFS === 'object' ? window.SAVED_PREFS : {};
  return !localStorage.getItem('studio.welcomed') && !saved['studio.welcomed'];
}

async function until(test, ms) {
  const end = performance.now() + ms;
  while (performance.now() < end) {
    const found = test();
    if (found) return found;
    await new Promise((resolve) => setTimeout(resolve, 120));
  }
  return null;
}

function pendingOpen() {
  try {
    return sessionStorage.getItem('manicule.open') || '';
  } catch (error) {
    return '';
  }
}

async function reopen(path) {
  const root = document.documentElement;
  try {
    const home = await until(() => typeof S !== 'undefined' && typeof openPath === 'function' && (root.classList.contains('home') || S.name), 15000);
    if (!home || S.name) return true;
    const api = window.MANICULE_IPAD && window.MANICULE_IPAD.api;
    const found = api ? await api.store.stat(path).catch(() => null) : null;
    if (!found || found.dir || (api.reachable && !(await api.reachable(path)))) return false;
    await openPath(path);
    await until(() => !root.classList.contains('home') && S.name, 6000);
    return Boolean(S.name);
  } catch (error) {
    return false;
  } finally {
    root.classList.remove('reopening');
  }
}

const busy = () => Boolean(window.MANICULE_IPAD && window.MANICULE_IPAD.device && window.MANICULE_IPAD.device.busy());

async function straightIn(first) {
  const root = document.documentElement;
  const homeOnly = new URLSearchParams(location.search).has('home');
  const again = first || homeOnly ? '' : pendingOpen();
  if (!again) root.classList.remove('reopening');
  if (homeOnly || busy()) {
    root.classList.remove('reopening');
    return;
  }
  if (again && (await reopen(again))) return;
  if (!first) return;
  let touched = false;
  const mark = (event) => {
    if (!(event.target instanceof Element) || !event.target.closest('#welcomeSheet')) touched = true;
  };
  addEventListener('pointerdown', mark, true);
  addEventListener('keydown', mark, true);
  try {
    const hero = await until(() => {
      const found = document.querySelector('#homeHero:not([hidden])');
      return found && (found.dataset.path || found.dataset.first) ? found : null;
    }, 15000);
    if (!hero || !root.classList.contains('home') || touched || busy()) return;
    await until(() => document.getElementById('welcomeSheet'), 2500);
    const done = await until(() => !document.getElementById('welcomeSheet'), 600000);
    if (!done) return;
    await new Promise((resolve) => setTimeout(resolve, 260));
    if (!root.classList.contains('home') || touched || typeof S === 'undefined' || S.name) return;
    if (document.querySelector('#homeHero.first:not([hidden])') && typeof homeBlank === 'function') homeBlank();
  } finally {
    removeEventListener('pointerdown', mark, true);
    removeEventListener('keydown', mark, true);
  }
}

function outbox() {
  try {
    const items = JSON.parse(localStorage.getItem('manicule.outbox') || '[]');
    return Array.isArray(items) ? items : [];
  } catch (error) {
    return [];
  }
}

function outboxDrop(gone) {
  const left = outbox().filter((item) => !gone.some((done) => done.at === item.at && done.route === item.route));
  if (left.length) localStorage.setItem('manicule.outbox', JSON.stringify(left));
  else localStorage.removeItem('manicule.outbox');
}

function keepAsk(api) {
  const KEY = 'manicule.asked-keep';
  const month = 30 * 86400000;
  let asked = false;
  return () => {
    if (asked) return;
    asked = true;
    if (/Firefox\//.test(navigator.userAgent)) {
      if (Date.now() - Number(localStorage.getItem(KEY)) < month) return;
      localStorage.setItem(KEY, String(Date.now()));
    }
    api.persist();
  };
}

function failed(error) {
  const text = String((error && error.message) || error);
  const box = document.createElement('div');
  const again = document.createElement('button');
  box.style.cssText = 'position:fixed;inset:0;display:grid;place-content:center;justify-items:center;gap:16px;padding:24px;text-align:center';
  again.type = 'button';
  again.className = 'pill solid';
  again.textContent = 'Try again';
  again.addEventListener('click', () => location.reload());
  box.append(/ did not (?:load|run)/.test(text) ? 'Manicule could not open. Check your connection.' : text, again);
  document.documentElement.classList.remove('booting', 'reopening');
  document.body.replaceChildren(box);
}

const IN_USE = '.learn-offer, .learn-card.on, .fp-back, .fv-back, .keys-back, .src-back, .sview-back, .cmd-back, .an-back, .menu, .fmenu, .fpop, #welcomeSheet, :is(.xp-sheet, #helpSheet, #gallery, #palette, #appearance, #updatingSheet):not([hidden], .leaving)';

function renew() {
  const worker = navigator.serviceWorker;
  if (!worker) return;
  let had = Boolean(worker.controller);
  let asked = performance.now();
  let touched = asked;
  let waiting = 0;
  const touch = () => {
    touched = performance.now();
  };
  const free = () => typeof S !== 'undefined' && !S.name && ROOT.classList.contains('home') && !busy() && ![...document.querySelectorAll(IN_USE)].some((node) => node.getClientRects().length);
  const turn = () => {
    if (!free() || (!document.hidden && performance.now() - touched < 2500)) return;
    clearInterval(waiting);
    location.reload();
  };
  worker.addEventListener('controllerchange', () => {
    if (had && !waiting) {
      ['pointerdown', 'pointermove', 'keydown', 'wheel', 'touchmove'].forEach((name) => addEventListener(name, touch, { capture: true, passive: true }));
      touch();
      waiting = setInterval(turn, 500);
    }
    had = true;
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden || performance.now() - asked < 60000) return;
    asked = performance.now();
    worker.ready.then((registration) => registration.update()).catch(() => null);
  });
}

async function main() {
  installWatch();
  progress(0.06);
  if (pendingOpen()) ROOT.classList.add('reopening');
  const engine = createEngine();
  const exported = installExports(engine);
  engine.start().then(() => mark('engine'), (error) => {
    marks.engineError = String((error && error.message) || error);
  });
  const api = await boot({ assets, base: BASE, autoShare: false, engine: { route: engine.route, importFile: engine.importFile, asPng: engine.asPng }, outbox: { read: outbox, drop: outboxDrop } });
  const device = installDevice(api);
  engine.attach(api);
  mark('backend');
  progress(0.18);
  marks.replayed = (await api.deliver().catch(() => [])).length;
  answerWorker(api);
  patchImages(api);
  let ready = Promise.resolve(null);
  window.MANICULE_IPAD = { api, engine, marks, worker: null, exports: exported, device };
  api.saved = keepAsk(api);
  api.arriving = device.arriving;
  api.forgotten = engine.forget;
  api.restoring = () => window.toast('Restoring', false, [], 600000);
  forgetDeadPages();
  const first = firstVisit();
  await startStudio();
  mark('studio');
  progress(1);
  renew();
  ready = serviceWorker();
  window.MANICULE_IPAD.worker = ready;
  installReady();
  if ('launchQueue' in window) window.launchQueue.setConsumer((params) => device.launched(params));
  if (new URLSearchParams(location.search).has('shared')) {
    history.replaceState(null, '', location.pathname);
    await device.shared();
  }
  straightIn(first);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'hidden') return;
    if (typeof window.saveOnLeave === 'function') window.saveOnLeave();
    api.backupNow();
  });
  ready.then((registration) => {
    const warm = () => navigator.serviceWorker.controller && navigator.serviceWorker.controller.postMessage({ type: 'warm' });
    if (!registration) return;
    if (navigator.serviceWorker.controller) setTimeout(warm, 4000);
    navigator.serviceWorker.addEventListener('controllerchange', () => setTimeout(warm, 4000));
  });
}

main().catch(failed);
