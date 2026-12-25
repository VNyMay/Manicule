import { EngineClient } from '../worker/engine-client.js';
import { pageRunners } from '../runners/runners.js';
import { internals } from './api.js';
import { layoutPages, keptFrame, pinShots } from './pages.js';
import { createDrawn } from './drawn.js';
import { fixFirst } from './exports.js';

const HERE = new URL('./', import.meta.url);
const PAGINATOR = new URL('paginator.js', HERE).href;
const HELPER = new URL('ipad.py', HERE).href;
const HUB = new URL('aihub.py', HERE).href;
const STUDIO_PY = ['saving.py', 'record.py', 'maphistory.py', 'process.py', 'annotate.py'].map((name) => [name, new URL(name, HERE).href]);
const LOOKUP_PY = ['lookups.py', 'capture.py', 'ebfile.py', 'anchor.py', 'tsa.py', 'kit_media.py'];
const LOOKUPS = /^\/api\/(?:reference|source_paste|source_view|kit\/media\/[a-z]+)$/;
const KEEPS_PICTURE = /^\/api\/kit\/media\/(?:picture|page|video|book)$/;
const COMMONS = 'https://commons.wikimedia.org/w/api.php?';
const WEB_WAIT = 15000;
const VERSIONS_KEPT = 12;
const PROCESS = ' - How I wrote this';
const PROCESS_OLD = ' - How this developed';
const FONT_CDN = 'https://cdn.jsdelivr.net/npm/@fontsource/';
const BUNDLED_FONTS = new Set(['arimo', 'caladea', 'carlito', 'cousine', 'gelasio', 'noto-naskh-arabic', 'tinos']);
const SKIP = /(^|\/)\.|(^|\/)(backups|__pycache__)(\/|$)/;
const LIMIT = 24 * 1024 * 1024;
const THUMB_AFTER = 2500;
const WARM_AFTER = 1200;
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
  const drawn = new Map();
  const drawings = createDrawn();
  const book = new Map();
  let numbers = 0;
  let warming = null;
  let lookups = null;
  let turns = 0;
  const timings = { boot: null, renders: [] };
  const began = performance.now();

  let ready = false;
  const WAIT = 6000;

  function start() {
    if (client) return client.ready;
    const runners = pageRunners((input) => client.dom(input));
    client = new EngineClient({ base, runners });
    client.ready = client.ready.then(async (ready) => {
      const [helper, hub, ...studio] = await Promise.all([HELPER, HUB, ...STUDIO_PY.map(([, url]) => url)].map(async (url) => (await fetch(url)).text()));
      await client.files([{ path: '/bridge/ipad.py', data: helper }, { path: '/bridge/aihub.py', data: hub }, ...STUDIO_PY.map(([name], index) => ({ path: `/bridge/${name}`, data: studio[index] }))]);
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
    const all = await walk(store, folder);
    const there = new Set(all.map(({ path }) => path));
    const gone = [...synced.keys()].filter((path) => path.startsWith(`${folder}/`) && !there.has(path));
    const files = all.filter((file) => file.size <= LIMIT && !other(file) && shared(file));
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
    await client.files(send, gone);
    gone.forEach((path) => synced.delete(path));
  }

  function numbered(path, pages, shown = 0) {
    const held = book.get(Number(shown));
    book.clear();
    if (held) book.set(Number(shown), held);
    numbers += 1;
    book.set(numbers, { path, pages });
    pinShots([...book.values()].flatMap((drawing) => drawing.pages.map(({ url }) => url)));
    return numbers;
  }

  function fixFonts(css) {
    return String(css || '')
      .replace(/file:\/\/\/engine\/fonts\/node_modules\/(?:@|%40)fontsource\/([^/]+)\//g, (found, ident) => (BUNDLED_FONTS.has(ident) ? found : `${FONT_CDN}${ident}/`))
      .replace(/file:\/\/\/engine\//g, `${base}engine/`);
  }

  async function compile(essay, source, studio) {
    await start();
    return client.compile(essay, source, studio);
  }

  function settleOf(made) {
    if (!made.settle) return null;
    return async (book) => {
      if (!made.lifted && !book.holes.some((hole) => hole[3])) return null;
      const page = await client.python(`import ipad, json\nipad.settle_page(${JSON.stringify(made.settle)}, json.loads(${JSON.stringify(JSON.stringify(book.holes))}), ${book.pages})`);
      return page ? (await client.page(page)).html : null;
    };
  }

  async function render(body, ctx) {
    await warming;
    clearTimeout(last.warmTimer);
    return draw(body, ctx);
  }

  async function draw(body, ctx) {
    const essay = ctx.path;
    if (!essay) return { fatal: 'No document is open', internal: true };
    const t0 = performance.now();
    if (!(await startSoon())) return { fatal: 'The page engine is still starting', internal: true };
    const t1 = performance.now();
    await sync(ctx.store, essay, body.source);
    const made = await client.preview(essay, body.source, true);
    if (made.skipped || ctx.newer?.()) return { dropped: true };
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
      citeForms: made.citeForms || {},
      citeHtml: made.citeHtml || {},
      sourceGaps: made.sourceGaps || {},
      settings: made.settings || {},
      words: made.words || 0,
      fontStamp,
      dpi: 144,
      overlays: {},
    };
    if (fontStamp !== body.have) result.fontCss = fontCss;
    if (!made.html) return result;
    const uses = (made.tried || []).map((path) => [path, synced.get(path) || null]);
    let laid;
    try {
      laid = await layoutPages(made.html, { paginator: PAGINATOR, settle: settleOf(made), newer: ctx.newer });
    } catch (error) {
      if (result.errors.length) return result;
      return { ...result, fatal: `Page layout failed: ${error.message}`, internal: true };
    }
    if (!laid) return { dropped: true };
    const labels = (laid.book && laid.book.labels) || [];
    laid.pages.forEach((page, index) => {
      if (labels[index]) page.label = labels[index];
    });
    const held = keptFrame();
    if (last.frame && last.frame !== laid.frame && !(held && held.frame === last.frame)) last.frame.remove();
    last.frame = laid.frame;
    last.path = essay;
    last.pages = laid.pages;
    last.source = body.source;
    last.laid = body.source;
    result.pages = laid.pages;
    result.regions = laid.regions;
    result.overlays = laid.overlays;
    result.drawing = numbered(essay, laid.pages, body.shown);
    const t3 = performance.now();
    const timing = { wait: Math.round(t1 - t0), engine: Math.round(t2 - t1), engineMs: made.ms, steps: made.timing, passes: made.passes, jobs: made.jobs, paginate: laid.ms.paginate, images: laid.ms.images, layout: laid.ms, total: Math.round(t3 - t0), pages: laid.pages.length };
    timings.renders.push(timing);
    if (timings.renders.length > 50) timings.renders.shift();
    if (laid.pages.length) {
      thumbLater(essay, laid.pages[0]);
      const sound = !result.errors.length && !result.warnings.length && ![...laid.frame.contentDocument.fonts].some((face) => face.status === 'error');
      drawings.later({ path: essay, source: body.source, result: { ...result, fontCss }, uses: sound ? uses : null, store: ctx.store });
    }
    return result;
  }

  async function redrawn(body, ctx) {
    const essay = ctx.path;
    const source = String(body.source || '');
    const found = !essay || (body.path && body.path !== essay) ? null : await drawings.find(essay, source, ctx.store);
    if (!found) return {};
    const { result, same } = found;
    if (last.path !== essay) Object.assign(last, { path: essay, pages: result.pages, source, laid: null });
    if (same && last.laid !== source) warm(source, ctx);
    return { ...result, drawing: numbered(essay, result.pages), same };
  }

  function warm(source, ctx) {
    clearTimeout(last.warmTimer);
    last.warmTimer = setTimeout(() => {
      if (last.path !== ctx.path) return;
      warming = draw({ source, shown: Math.max(...book.keys()) }, ctx).catch(() => null).finally(() => {
        warming = null;
      });
    }, WARM_AFTER);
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

  function pickPages(text, limit) {
    const picked = new Set();
    for (const part of String(text || '').trim().split(/[,;\s]+/)) {
      if (!part) continue;
      const found = part.match(/^(\d+)(?:\s*[-\u2013]\s*(\d+)?)?$|^[-\u2013]\s*(\d+)$/);
      if (!found) return null;
      const low = found[3] ? 1 : Number(found[1]);
      const high = found[3] ? Number(found[3]) : found[2] ? Number(found[2]) : /[-\u2013]/.test(part) ? limit : low;
      for (let page = low; page <= Math.min(high, limit); page += 1) picked.add(page);
    }
    return picked;
  }

  async function printMade(made, title, range = '') {
    const laid = await layoutPages(made.html, { paginator: PAGINATOR, images: false, settle: settleOf(made) });
    const doc = laid.frame.contentDocument;
    const sheets = [...doc.querySelectorAll('.mp-page')];
    const picked = range ? pickPages(range, sheets.length) : null;
    if (range && (!picked || !picked.size)) {
      laid.frame.remove();
      return { error: 'Choose pages that are in the document' };
    }
    if (picked) sheets.forEach((sheet, index) => {
      if (!picked.has(index + 1)) sheet.remove();
    });
    doc.title = title;
    laid.frame.contentWindow.focus();
    laid.frame.contentWindow.print();
    setTimeout(() => laid.frame.remove(), 60000);
    return { ok: true, printed: true, pages: picked ? picked.size : laid.book.pages, labels: laid.book.pageLabels, outline: laid.book.outline };
  }

  async function print(ctx, options = {}) {
    const essay = ctx.path;
    if (!essay) return { error: 'No document is open' };
    const source = new TextDecoder().decode((await ctx.store.read(essay)) || new Uint8Array());
    await start();
    await sync(ctx.store, essay, source);
    const made = await client.compile(essay, source, false);
    if (made.errors && made.errors.length) return { error: fixFirst(made.errors.length), problems: made.errors.length };
    return printMade(made, internals.displayTitle(source, String(made.title || 'Document')), options.pages || '');
  }

  const textOf = async (store, path) => new TextDecoder().decode((await store.read(path)) || new Uint8Array());
  const processTarget = async (ctx) => {
    const stem = ctx.path.replace(/\.[^./]*$/, '');
    const there = (end) => ctx.store.stat(`${stem}${end}.txt`).then((found) => Boolean(found) && !found.dir, () => false);
    return `${stem}${!(await there(PROCESS)) && (await there(PROCESS_OLD)) ? PROCESS_OLD : PROCESS}.txt`;
  };

  async function processInfo(ctx) {
    const target = await processTarget(ctx);
    const name = target.split('/').pop();
    const found = await ctx.store.stat(target).catch(() => null);
    if (!found || found.dir) return { exists: false, name };
    return { exists: true, name, path: target, changed: Math.round(found.mtime || Date.now()) };
  }

  async function processSource(body, ctx, reflect = false) {
    if (!ctx.path) return { error: 'Open a document first' };
    await start();
    await sync(ctx.store, ctx.path, await textOf(ctx.store, ctx.path));
    const old = await textOf(ctx.store, await processTarget(ctx));
    const parts = body.parts && typeof body.parts === 'object' ? body.parts : {};
    return JSON.parse(await client.python(`import ipad, json\nipad.process_source(${JSON.stringify(ctx.path)}, json.loads(${JSON.stringify(JSON.stringify(old.replace(/^\ufeff/, '')))}), json.loads(${JSON.stringify(JSON.stringify(parts))}), ${reflect ? 'True' : 'False'})`));
  }

  async function processPreview(body, ctx) {
    const made = await processSource(body, ctx);
    const info = ctx.path ? await processInfo(ctx) : {};
    if (made.error) return { error: made.error, ...info };
    const built = await client.compile(made.path, made.source, false);
    if (!built.html) return { error: (built.errors && built.errors[0]) || 'The pages could not be drawn', ...info };
    const laid = await layoutPages(built.html, { paginator: PAGINATOR, reuse: false });
    laid.frame.remove();
    return { pages: laid.pages.map(({ url, w, h }) => ({ url, w, h })), ...info };
  }

  async function processExport(body, ctx) {
    const made = await processSource(body, ctx);
    if (made.error) return { error: made.error };
    const built = await client.compile(made.path, made.source, false);
    if (!built.html) return { error: (built.errors && built.errors[0]) || 'No PDF was produced' };
    return printMade(built, made.name.replace(/\.txt$/i, ''));
  }

  async function annotate(name, body, ctx) {
    if (!ctx.path) return { error: 'Open a document first' };
    await start();
    await sync(ctx.store, ctx.path, await textOf(ctx.store, ctx.path));
    const folder = parent(ctx.path);
    const src = String(body.src || '').trim().replace(/^["']+|["']+$/g, '').replace(/\\/g, '/');
    if (src && !src.startsWith('/') && !src.split('/').includes('..')) {
      const file = `${folder}/${src}`;
      const bytes = await ctx.store.read(file).catch(() => null);
      if (bytes) await client.files([{ path: file, data: bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength) }]);
    }
    const call = name === '/api/annotate_load'
      ? `import ipad, json\nipad.annotate_load(${JSON.stringify(ctx.path)}, json.loads(${JSON.stringify(JSON.stringify(src))}))`
      : `import ipad, json\nipad.annotate_save(${JSON.stringify(ctx.path)}, json.loads(${JSON.stringify(JSON.stringify(src))}), json.loads(${JSON.stringify(JSON.stringify(Array.isArray(body.marks) ? body.marks : []))}), json.loads(${JSON.stringify(JSON.stringify(String(body.name || '')))}))`;
    for (let pass = 0; pass < 3; pass += 1) {
      const reply = JSON.parse(await client.python(call));
      if (reply.packages) {
        await client.packages(reply.packages);
        continue;
      }
      if (reply.error || name === '/api/annotate_load') return reply;
      const target = `${folder}/${reply.src}`;
      await ctx.store.mkdir(parent(target)).catch(() => null);
      await ctx.store.write(target, await client.bytes(target));
      return reply;
    }
    return { error: 'That picture can\'t be marked up' };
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
    if (!['docx', 'docm', 'dotx', 'dotm', 'pdf'].includes(kind) || !bytes || !handle) return { error: 'Choose a .txt, .manicule, .docx or Manicule PDF' };
    await start();
    const work = `/import/${Math.random().toString(36).slice(2, 10)}`;
    const source = `${work}/source/${path.split('/').pop()}`;
    const taken = ((await handle.store.list(root).catch(() => null)) || []).map((item) => item.name);
    await client.files([{ path: source, data: bytes.slice().buffer }]);
    try {
      const call = `import ipad, json\nipad.import_file(${JSON.stringify(kind === 'pdf' ? kind : 'docx')}, ${JSON.stringify(source)}, ${JSON.stringify(`${work}/out`)}, json.loads(${JSON.stringify(JSON.stringify(taken))}))`;
      let made = JSON.parse(await client.python(call));
      for (let pass = 0; made.packages && pass < 3; pass += 1) {
        await client.packages(made.packages);
        made = JSON.parse(await client.python(call));
      }
      if (made.error || !made.files) return { error: made.error || 'Could not open that file' };
      const folder = `${root}/${made.folder}`;
      for (const file of made.files) await handle.store.write(`${folder}/${file}`, await client.bytes(`${work}/out/${made.folder}/${file}`));
      return { path: `${folder}/${made.text}`, notice: made.notice || null };
    } finally {
      await client.python(`import shutil\nshutil.rmtree(${JSON.stringify(work)}, ignore_errors=True)\n1`).catch(() => null);
    }
  }

  const quoted = (value) => `json.loads(${JSON.stringify(JSON.stringify(value))})`;

  async function asPng(bytes) {
    await start();
    const folder = `/picture/${(turns += 1)}`;
    await client.files([{ path: `${folder}/in`, data: bytes.slice().buffer }]);
    try {
      for (let pass = 0; pass < 3; pass += 1) {
        const made = JSON.parse(await client.python(`import ipad\nipad.as_png(${JSON.stringify(folder)})`));
        if (made.packages) await client.packages(made.packages);
        else return made.error ? null : await client.bytes(`${folder}/out.png`);
      }
      return null;
    } finally {
      await client.python(`import shutil\nshutil.rmtree(${JSON.stringify(folder)}, ignore_errors=True)\n1`).catch(() => null);
    }
  }

  async function lookupsReady() {
    await start();
    if (!lookups || lookups.client !== client) {
      const made = {
        client,
        ready: Promise.all(LOOKUP_PY.map(async (name) => {
          const reply = await fetch(new URL(name, HERE));
          if (!reply.ok) throw new Error('No connection');
          return { path: `/bridge/${name}`, data: await reply.text() };
        })).then((files) => client.files(files)),
      };
      made.ready.catch(() => {
        if (lookups === made) lookups = null;
      });
      lookups = made;
    }
    return lookups.ready;
  }

  async function webAsk([url, accept]) {
    try {
      const reply = await fetch(url.startsWith(COMMONS) ? `${url}&origin=*` : url, { headers: { Accept: accept }, credentials: 'omit', referrerPolicy: 'no-referrer', signal: AbortSignal.timeout(WEB_WAIT) });
      const kind = reply.headers.get('content-type') || '';
      return { status: reply.status, final: reply.url || url, type: kind.split(';')[0].trim().toLowerCase(), charset: (kind.match(/charset=["']?([\w-]+)/i) || ['', ''])[1], data: await reply.arrayBuffer() };
    } catch (error) {
      return { status: 0, late: ['TimeoutError', 'AbortError'].includes(error?.name), offline: navigator.onLine === false };
    }
  }

  async function keepPicture(store, folder, rel) {
    const bytes = await client.bytes(`${folder}/${rel}`);
    const [, stem, suffix] = rel.match(/^(.*?)(\.[^./]*)?$/);
    let name = rel;
    for (let number = 2; await store.stat(`${folder}/${name}`); number += 1) name = `${stem}-${number}${suffix || ''}`;
    await store.mkdir(parent(`${folder}/${name}`));
    await store.write(`${folder}/${name}`, bytes);
    return name;
  }

  async function lookUp(name, body, ctx) {
    if (KEEPS_PICTURE.test(name) && !ctx.path) return { error: 'Open a document first' };
    try {
      await lookupsReady();
    } catch (error) {
      return { error: 'No connection' };
    }
    const essay = ctx.path || '';
    const folder = parent(essay || '/');
    if (KEEPS_PICTURE.test(name)) await sync(ctx.store, essay, await textOf(ctx.store, essay));
    if (name === '/api/source_view') {
      const views = `${essay.replace(/\.[^./]*$/, '')}.evidence/views`;
      const files = (await ctx.store.list(views).catch(() => null)) || [];
      if (files.length) await client.files(await Promise.all(files.filter((item) => !item.dir).map(async (item) => ({ path: `${views}/${item.name}`, data: (await ctx.store.read(`${views}/${item.name}`)).slice().buffer }))));
    }
    const turn = (turns += 1);
    let got = {};
    try {
      for (let pass = 0; pass < 24; pass += 1) {
        const reply = JSON.parse(await client.python(`import lookups, json\nlookups.answer(${turn}, ${JSON.stringify(name.slice(5))}, ${quoted(body)}, ${JSON.stringify(essay)}, ${quoted(got)})`));
        got = {};
        if (reply.packages) {
          await client.packages(reply.packages);
          continue;
        }
        if (reply.web) {
          const answers = await Promise.all(reply.web.map(webAsk));
          const files = [];
          answers.forEach(({ data, ...meta }, index) => {
            const file = data ? `/web/${turn}/${pass}-${index}` : '';
            if (file) files.push({ path: file, data });
            got[reply.web[index][0]] = { ...meta, file };
          });
          if (files.length) await client.files(files);
          continue;
        }
        const { made } = reply;
        for (const key of ['path', 'image', 'cover']) if (made && typeof made[key] === 'string' && made[key].startsWith('assets/')) made[key] = await keepPicture(ctx.store, folder, made[key]);
        if (reply.file && made && !made.error && !made.cached) {
          await ctx.store.mkdir(parent(reply.file));
          await ctx.store.write(reply.file, await client.bytes(reply.file));
        }
        return made;
      }
      return { error: 'Timed out' };
    } finally {
      await client.python(`import shutil\nshutil.rmtree('/web/${turn}', ignore_errors=True)\n1`).catch(() => null);
    }
  }

  async function versionPages(body, ctx) {
    if (!ctx.path) return { error: 'No document is open' };
    const key = `${ctx.path}\n${stampOf(body.source)}\n${body.source.length}`;
    const known = drawn.get(key);
    if (known) {
      drawn.delete(key);
      drawn.set(key, known);
      return known;
    }
    await start();
    await sync(ctx.store, ctx.path, await textOf(ctx.store, ctx.path));
    const built = await client.compile(ctx.path, body.source, true);
    if (!built.html) return { error: 'This version could not be drawn' };
    const laid = await layoutPages(built.html, { paginator: PAGINATOR, reuse: false, settle: settleOf(built) });
    laid.frame.remove();
    const pages = await Promise.all(laid.pages.map(async ({ url, w, h }) => ({ url: URL.createObjectURL(await (await fetch(url)).blob()), w, h })));
    const made = { pages, regions: laid.regions, ranges: built.ranges || [], source: body.source };
    drawn.set(key, made);
    while (drawn.size > VERSIONS_KEPT) {
      const [first, old] = drawn.entries().next().value;
      drawn.delete(first);
      old.pages.forEach((page) => URL.revokeObjectURL(page.url));
      if (typeof HIST !== 'undefined' && HIST.pages) for (const name of Object.keys(HIST.pages)) if (HIST.pages[name].source === old.source) delete HIST.pages[name];
    }
    return made;
  }

  async function route(name, body, ctx) {
    if (name === '/api/render') return render(body, ctx);
    if (name === '/api/drawn') return redrawn(body, ctx);
    if (LOOKUPS.test(name)) return lookUp(name, body, ctx);
    if (name === '/api/version_pages') return versionPages(body, ctx);
    if (routes.has(name)) return routes.get(name)(body, ctx);
    if (name === '/api/sharpen') return { pages: [], drawing: body.drawing };
    if (name === '/api/peek_page') {
      const drawing = book.get(Number(body.drawing)) || last;
      const page = drawing.path === ctx.path ? drawing.pages[Number(body.page) || 0] : null;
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
    if (name === '/api/process_preview') return processPreview(body, ctx);
    if (name === '/api/process_export') return processExport(body, ctx);
    if (name === '/api/process_source') return processSource(body, ctx, true);
    if (name === '/api/annotate_load' || name === '/api/annotate_save') return annotate(name, body, ctx);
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
    asPng,
    print: (ctx, options) => print(ctx, options),
    compile,
    settleOf,
    forget: drawings.forget,
    attach(handle) {
      api = handle;
    },
    timings,
    get client() {
      return client;
    },
  };
}
