import { EngineClient } from '../worker/engine-client.js';
import { pageRunners } from '../runners/runners.js';
import { internals } from './api.js';
import { layoutPages, keptFrame } from './pages.js';

const HERE = new URL('./', import.meta.url);
const PAGINATOR = new URL('paginator.js', HERE).href;
const HELPER = new URL('ipad.py', HERE).href;
const HUB = new URL('aihub.py', HERE).href;
const SKIP = /(^|\/)\.|(^|\/)(backups|__pycache__)(\/|$)/;
const LIMIT = 24 * 1024 * 1024;
const THUMB_AFTER = 2500;
const ROOT = '/Manicule';
const SHARED = new Set(['images', 'data', 'assets', 'code', 'media']);

const parent = (path) => path.slice(0, path.lastIndexOf('/')) || '/';
const stampOf = (text) => {
  let value = 0;
  for (let i = 0; i < text.length; i += 1) value = (Math.imul(value, 31) + text.charCodeAt(i)) | 0;
  return String(value >>> 0);
};

export function createEngine({ base = new URL('../worker/dist/', import.meta.url).href } = {}) {
  let client = null;
  let api = null;
  const synced = new Map();
  const last = { path: null, pages: [], frame: null, version: 0, thumbPath: null, thumbTimer: 0 };
  const routes = new Map();
  const timings = { boot: null, renders: [] };
  const began = performance.now();

  let ready = false;
  const WAIT = 6000;

  function start() {
    if (client) return client.ready;
    const runners = pageRunners((input) => client.dom(input));
    client = new EngineClient({ base, runners });
    client.ready = client.ready.then(async (ready) => {
      const [helper, hub] = await Promise.all([HELPER, HUB].map(async (url) => (await fetch(url)).text()));
      await client.files([{ path: '/bridge/ipad.py', data: helper }, { path: '/bridge/aihub.py', data: hub }]);
      await client.python('import sys\nsys.modules.pop("ipad", None)\nimport ipad\nipad.install()');
      timings.boot = { ms: Math.round(performance.now() - began), marks: ready.marks, snapshot: ready.snapshot };
      return ready;
    });
    client.ready.then(() => {
      ready = true;
    }, () => {
      client.terminate();
      client = null;
    });
    return client.ready;
  }

  function restart() {
    if (client && !ready) return client.ready;
    return start();
  }

  async function startSoon(ms = WAIT) {
    if (ready) return true;
    const waiting = start().then(() => true, () => false);
    return Promise.race([waiting, new Promise((resolve) => setTimeout(() => resolve(false), ms))]);
  }

  async function walk(store, dir, out = []) {
    const items = (await store.list(dir)) || [];
    for (const item of items) {
      const path = `${dir === '/' ? '' : dir}/${item.name}`;
      if (SKIP.test(path)) continue;
      if (item.dir) await walk(store, path, out);
      else out.push({ path, size: item.size, mtime: item.mtime });
    }
    return out;
  }

  async function sync(store, essay, source) {
    const folder = parent(essay);
    const rest = (file) => file.path.slice(folder.length + 1).split('/');
    const other = (file) => file.path !== essay && rest(file).length === 1 && /\.txt$/i.test(file.path);
    const own = `${essay.slice(folder.length + 1).replace(/\.[^.]*$/, '')}.linked`;
    const shared = (file) => folder !== ROOT || rest(file).length === 1 || SHARED.has(rest(file)[0]) || rest(file)[0] === own;
    const files = (await walk(store, folder)).filter((file) => file.size <= LIMIT && !other(file) && shared(file));
    const send = [];
    for (const file of files) {
      if (file.path === essay) continue;
      const key = `${file.size}:${file.mtime}`;
      if (synced.get(file.path) === key) continue;
      const bytes = await store.read(file.path);
      if (!bytes) continue;
      synced.set(file.path, key);
      send.push({ path: file.path, data: bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) });
    }
    send.push({ path: essay, data: source });
    await client.files(send);
  }

  function fixFonts(css) {
    return String(css || '').replace(/file:\/\/\/engine\//g, `${base}engine/`);
  }

  async function compile(essay, source, studio) {
    await start();
    return client.compile(essay, source, studio);
  }

  async function render(body, ctx) {
    const essay = ctx.path;
    if (!essay) return { fatal: 'No document is open', internal: true };
    const t0 = performance.now();
    if (!(await startSoon())) return { fatal: 'The page engine is still starting', internal: true };
    const t1 = performance.now();
    await sync(ctx.store, essay, body.source);
    const made = await client.preview(essay, body.source, true);
    if (made.skipped) return { stale: true };
    const t2 = performance.now();
    const fontCss = fixFonts(made.fontCss);
    const fontStamp = stampOf(fontCss);
    const result = {
      errors: made.errors || [],
      warnings: made.warnings || [],
      ranges: made.ranges || [],
      front: made.front,
      title: made.title == null ? made.title : internals.displayTitle(body.source, String(made.title)),
      labels: made.labels || {},
      refTitles: made.refTitles || {},
      unnamed: made.unnamed || [],
      sectionWords: made.sectionWords || [],
      cites: made.cites || {},
      sources: made.sources || {},
      sourceGaps: made.sourceGaps || {},
      settings: made.settings || {},
      words: made.words || 0,
      fontStamp,
      dpi: 144,
      overlays: {},
    };
    if (fontStamp !== body.have) result.fontCss = fontCss;
    if (!made.html) return result;
    let laid;
    try {
      laid = await layoutPages(made.html, { paginator: PAGINATOR });
    } catch (error) {
      if (result.errors.length) return result;
      return { ...result, fatal: `Page layout failed: ${error.message}`, internal: true };
    }
    const held = keptFrame();
    if (last.frame && last.frame !== laid.frame && !(held && held.frame === last.frame)) last.frame.remove();
    last.frame = laid.frame;
    last.path = essay;
    last.pages = laid.pages;
    last.source = body.source;
    result.pages = laid.pages;
    result.regions = laid.regions;
    const t3 = performance.now();
    const timing = { wait: Math.round(t1 - t0), engine: Math.round(t2 - t1), engineMs: made.ms, passes: made.passes, jobs: made.jobs, paginate: laid.ms.paginate, images: laid.ms.images, layout: laid.ms, total: Math.round(t3 - t0), pages: laid.pages.length };
    timings.renders.push(timing);
    if (timings.renders.length > 50) timings.renders.shift();
    if (laid.pages.length) thumbLater(essay, laid.pages[0]);
    return result;
  }

  async function thumbOf(page) {
    return new Uint8Array(await (await fetch(page.url)).arrayBuffer());
  }

  function thumbLater(essay, page) {
    clearTimeout(last.thumbTimer);
    const write = () => thumbOf(page).then((png) => png && png.length && api && api.setThumb(essay, png)).catch(() => null);
    if (last.thumbPath === essay) {
      last.thumbTimer = setTimeout(write, THUMB_AFTER);
      return;
    }
    last.thumbPath = essay;
    write();
  }

  async function print(ctx) {
    const essay = ctx.path;
    if (!essay) return { error: 'No document is open' };
    const source = new TextDecoder().decode((await ctx.store.read(essay)) || new Uint8Array());
    await start();
    await sync(ctx.store, essay, source);
    const made = await client.compile(essay, source, false);
    if (made.errors && made.errors.length) return { error: made.errors[0], problems: true };
    const laid = await layoutPages(made.html, { paginator: PAGINATOR, images: false });
    const title = internals.displayTitle(source, String(made.title || 'Document'));
    laid.frame.contentDocument.title = title;
    laid.frame.contentWindow.focus();
    laid.frame.contentWindow.print();
    setTimeout(() => laid.frame.remove(), 60000);
    return { ok: true, printed: true, pages: laid.book.pages, labels: laid.book.pageLabels, outline: laid.book.outline };
  }

  async function check(body, ctx) {
    if (!ctx.path) return undefined;
    try {
      await start();
      const checks = await ctx.store.read('/Data/checks.json');
      await client.files([{ path: '/Data/checks.json', data: checks ? new TextDecoder().decode(checks) : '{}' }]);
      const source = typeof body.source === 'string' ? body.source : null;
      const pages = typeof body.pages === 'number' && body.pages > 0 ? Math.trunc(body.pages) : null;
      const extra = (body.issues || []).filter((item) => item && typeof item === 'object');
      const code = `import ipad, json\nipad.check('/Data/checks.json', ${JSON.stringify(ctx.path)}, json.loads(${JSON.stringify(JSON.stringify(source))}), ${JSON.stringify(pages ?? 0)} or None, json.loads(${JSON.stringify(JSON.stringify(extra))}), ${body.who === 'ib' ? 'True' : 'False'})`;
      await sync(ctx.store, ctx.path, source ?? new TextDecoder().decode((await ctx.store.read(ctx.path)) || new Uint8Array()));
      return JSON.parse(await client.python(code));
    } catch (error) {
      return undefined;
    }
  }

  async function importFile({ path, kind, bytes, root = ROOT, api: handle }) {
    if (!['docx', 'pdf'].includes(kind) || !bytes || !handle) return { error: 'Choose a .txt, .manicule, .docx or Manicule PDF' };
    await start();
    const work = `/import/${Math.random().toString(36).slice(2, 10)}`;
    const source = `${work}/source/${path.split('/').pop()}`;
    const taken = ((await handle.store.list(root).catch(() => null)) || []).map((item) => item.name);
    await client.files([{ path: source, data: bytes.slice().buffer }]);
    try {
      const made = JSON.parse(await client.python(`import ipad, json\nipad.import_file(${JSON.stringify(kind)}, ${JSON.stringify(source)}, ${JSON.stringify(`${work}/out`)}, json.loads(${JSON.stringify(JSON.stringify(taken))}))`));
      if (made.error) return { error: made.error };
      const folder = `${root}/${made.folder}`;
      for (const file of made.files) await handle.store.write(`${folder}/${file}`, await client.bytes(`${work}/out/${made.folder}/${file}`));
      return { path: `${folder}/${made.text}`, notice: made.notice || null };
    } finally {
      await client.python(`import shutil\nshutil.rmtree(${JSON.stringify(work)}, ignore_errors=True)\n1`).catch(() => null);
    }
  }

  async function route(name, body, ctx) {
    if (name === '/api/render') return render(body, ctx);
    if (routes.has(name)) return routes.get(name)(body, ctx);
    if (name === '/api/sharpen') return { pages: [] };
    if (name === '/api/peek_page') {
      const page = last.path === ctx.path ? last.pages[Number(body.page) || 0] : null;
      if (!page) return { url: '' };
      if (!api || typeof api.setPeek !== 'function') return { url: '' };
      const shot = await thumbOf(page).catch(() => null);
      try {
        return { url: shot && shot.length ? await api.setPeek(ctx.path, shot) : '' };
      } catch (error) {
        return { url: '' };
      }
    }
    if (name === '/api/fonts') {
      await start();
      return JSON.parse(await client.python('import ipad\nipad.font_lists()'));
    }
    if (name === '/api/check') return check(body, ctx);
    if (name === '/api/links') {
      await start();
      await sync(ctx.store, body.path, body.source);
      return JSON.parse(await client.python(`import ipad, json\nipad.links(${JSON.stringify(body.path)}, json.loads(${JSON.stringify(JSON.stringify(String(body.source)))}))`));
    }
    if (name === '/api/words') {
      if (!(await startSoon(1500))) return undefined;
      return JSON.parse(await client.python(`import ipad, json\nipad.words(${JSON.stringify(body.path || ctx.path || `${ROOT}/Essay.txt`)}, json.loads(${JSON.stringify(JSON.stringify(String(body.source)))}))`));
    }
    if (name === '/api/ai_check') {
      await start();
      return JSON.parse(await client.python(`import ipad, json\nipad.ai_check(json.loads(${JSON.stringify(JSON.stringify(String(body.text)))}), ${JSON.stringify(ROOT)})`));
    }
    return undefined;
  }

  return {
    start,
    restart,
    isReady: () => ready,
    sync,
    register: (name, handler) => routes.set(name, handler),
    route,
    importFile,
    print: (ctx) => print(ctx),
    compile,
    attach(handle) {
      api = handle;
    },
    timings,
    get client() {
      return client;
    },
  };
}
