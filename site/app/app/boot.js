import { boot } from './api.js';
import { createEngine } from './engine.js';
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

async function straightIn(first) {
  const root = document.documentElement;
  if (new URLSearchParams(location.search).has('home')) return;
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
    if (!hero || !root.classList.contains('home') || touched) return;
    if (first) {
      await until(() => document.getElementById('welcomeSheet'), 2500);
      const done = await until(() => !document.getElementById('welcomeSheet'), 600000);
      if (!done) return;
      await new Promise((resolve) => setTimeout(resolve, 260));
      if (!root.classList.contains('home') || touched || typeof S === 'undefined' || S.name) return;
      if (document.querySelector('#homeHero.first:not([hidden])') && typeof homeBlank === 'function') homeBlank();
      else if (typeof homeContinue === 'function') homeContinue();
      return;
    }
    if (hero.dataset.first || typeof homeContinue !== 'function' || typeof S === 'undefined' || S.name) return;
    const api = window.MANICULE_IPAD && window.MANICULE_IPAD.api;
    if (api && api.reachable && !(await api.reachable(hero.dataset.path))) return;
    if (!root.classList.contains('home') || touched || S.name) return;
    homeContinue();
  } finally {
    removeEventListener('pointerdown', mark, true);
    removeEventListener('keydown', mark, true);
  }
}

async function main() {
  installWatch();
  const registered = serviceWorker();
  const engine = createEngine();
  const exported = installExports(engine);
  engine.start().then(() => mark('engine'), (error) => {
    marks.engineError = String((error && error.message) || error);
  });
  const api = await boot({ assets, base: BASE, engine: { route: engine.route } });
  engine.attach(api);
  mark('backend');
  answerWorker(api);
  patchImages(api);
  window.MANICULE_IPAD = { api, engine, marks, worker: registered, exports: exported };
  forgetDeadPages();
  const first = firstVisit();
  await startStudio();
  mark('studio');
  installReady();
  straightIn(first);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden' && typeof window.saveOnLeave === 'function') window.saveOnLeave();
  });
  registered.then((registration) => {
    const warm = () => navigator.serviceWorker.controller && navigator.serviceWorker.controller.postMessage({ type: 'warm' });
    if (!registration) return;
    if (navigator.serviceWorker.controller) setTimeout(warm, 4000);
    else navigator.serviceWorker.addEventListener('controllerchange', () => setTimeout(warm, 4000), { once: true });
  });
}

main().catch((error) => {
  document.documentElement.classList.remove('booting');
  document.body.textContent = String((error && error.message) || error);
});
