import { shotsBack, shotsOf } from './pages.js';

const NAME = 'manicule-drawn';
const SHAPE = 2;
const MOST = 16;
const ROOM = 120 * 1024 * 1024;
const QUIET = 4000;
const HOME = new URL('../', import.meta.url);
const BUILD = document.querySelector('meta[name=build]')?.content || '';

function markOf(text) {
  let a = 0x811c9dc5;
  let b = 0;
  for (let i = 0; i < text.length; i += 1) {
    const c = text.charCodeAt(i);
    a = Math.imul(a ^ c, 0x01000193);
    b = (Math.imul(b, 31) + c) | 0;
  }
  return `${(a >>> 0).toString(36)}-${(b >>> 0).toString(36)}-${text.length.toString(36)}`;
}

const today = () => new Date().toDateString();
const at = (path, name = '') => new URL(`drawn/${markOf(path)}/${name}`, HOME).href;
const homeOf = (url) => url.slice(0, url.lastIndexOf('/') + 1);

export function createDrawn() {
  let next = null;
  let timer = 0;
  let busy = Promise.resolve();

  async function write({ path, source, result, uses, store }) {
    const shots = shotsOf(result.pages.map((page) => page.url));
    const size = shots.reduce((sum, shot) => sum + (shot ? shot.blob.size : ROOM), 0);
    if (size > ROOM / 2) return;
    const cache = await caches.open(NAME);
    const held = new Set((await cache.keys()).map((request) => request.url));
    const keys = shots.map((shot) => shot.key);
    for (const { key, blob } of shots) if (!held.has(at(path, key))) await cache.put(at(path, key), new Response(blob));
    await cache.put(at(path), new Response(JSON.stringify({ shape: SHAPE, build: BUILD, path, mark: markOf(source), at: Date.now(), day: today(), size, keys, uses, result })));
    const wanted = new Set([at(path), ...keys.map((key) => at(path, key))]);
    for (const url of held) if (homeOf(url) === at(path) && !wanted.has(url)) await cache.delete(url);
    await sweep(cache, store, path);
  }

  async function sweep(cache, store, newest) {
    const urls = (await cache.keys()).map((request) => request.url);
    const homes = [];
    for (const url of urls.filter((item) => item.endsWith('/'))) {
      const kept = await cache.match(url).then((reply) => reply.json()).catch(() => null);
      const there = kept && kept.build === BUILD && (kept.path === newest || (await store.stat(kept.path).catch(() => null)));
      homes.push({ url, at: there ? kept.at : 0, size: there ? kept.size : 0, there: Boolean(there) });
    }
    homes.sort((a, b) => b.at - a.at);
    let size = 0;
    const alive = new Set();
    homes.forEach((home, index) => {
      size += home.size;
      if (home.there && index < MOST && (!index || size < ROOM)) alive.add(home.url);
    });
    for (const url of urls) if (!alive.has(homeOf(url))) await cache.delete(url);
  }

  function keep() {
    clearTimeout(timer);
    const job = next;
    next = null;
    if (job) busy = busy.then(() => write(job)).catch(() => null);
    return busy;
  }

  function later(job) {
    if (!('caches' in globalThis)) return;
    next = job;
    clearTimeout(timer);
    timer = setTimeout(keep, QUIET);
  }

  async function same(kept, store) {
    if (!kept.uses || kept.day !== today()) return false;
    const now = await Promise.all(kept.uses.map(([path]) => store.stat(path).catch(() => null)));
    return kept.uses.every(([, stamp], index) => (now[index] && !now[index].dir ? `${now[index].size}:${now[index].mtime}` : null) === stamp);
  }

  async function find(path, source, store) {
    if (!('caches' in globalThis) || !path) return null;
    if (next && next.path === path) await keep();
    try {
      const cache = await caches.open(NAME);
      const kept = await (await cache.match(at(path))).json();
      if (kept.shape !== SHAPE || kept.build !== BUILD || kept.mark !== markOf(source)) return null;
      const blobs = await Promise.all(kept.keys.map(async (key) => (await cache.match(at(path, key))).blob()));
      const urls = shotsBack(kept.keys.map((key, index) => ({ key, blob: blobs[index].slice(0, blobs[index].size, 'image/svg+xml') })));
      return { result: { ...kept.result, pages: kept.result.pages.map((page, index) => ({ ...page, url: urls[index] })) }, same: await same(kept, store) };
    } catch (error) {
      return null;
    }
  }

  function forget(path) {
    const gone = (item) => item === path || item.startsWith(`${path}/`);
    if (next && gone(next.path)) next = null;
    if (!('caches' in globalThis)) return;
    busy = busy.then(async () => {
      const cache = await caches.open(NAME);
      const urls = (await cache.keys()).map((request) => request.url);
      for (const home of urls.filter((url) => url.endsWith('/'))) {
        const kept = await cache.match(home).then((reply) => reply.json()).catch(() => null);
        if (kept && gone(kept.path)) for (const url of urls) if (homeOf(url) === home) await cache.delete(url);
      }
    }).catch(() => null);
  }

  document.addEventListener('visibilitychange', () => document.visibilityState === 'hidden' && keep());

  return { later, find, forget };
}
