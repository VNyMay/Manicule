const SCRIPTS = {
  katex: 'engine/node_modules/katex/dist/katex.min.js',
  mhchem: 'engine/node_modules/katex/dist/contrib/mhchem.min.js',
  asciimath: 'engine/node_modules/asciimath2tex/dist/asciimath2tex.umd.js',
};
const SITE = { openpyxl: 'site/openpyxl.zip.gz', segno: 'site/segno.zip.gz', docx: 'site/docx.zip.gz', railroad: 'site/railroad.zip.gz' };
const EMPTY_ZIP = 'data:application/zip;base64,UEsFBgAAAAAAAAAAAAAAAAAAAAAAAA==';
const STDLIB = '/lib/python314.zip';
const NATIVE = { lxml: 'lxml', pillow: 'pillow' };
const SNAPSHOTS = 'manicule-snapshot';
const SNAPSHOT_DELAY = 3000;
const FONT_CDN = 'https://cdn.jsdelivr.net/npm/@fontsource/';
const FONT_HOME = '/engine/fonts/node_modules/@fontsource/';
const TYPES = {
  png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', gif: 'image/gif', webp: 'image/webp', svg: 'image/svg+xml',
  avif: 'image/avif', bmp: 'image/bmp', ico: 'image/x-icon', woff2: 'font/woff2', woff: 'font/woff', ttf: 'font/ttf',
  otf: 'font/otf', pdf: 'application/pdf', mp3: 'audio/mpeg', mp4: 'video/mp4', webm: 'video/webm', json: 'application/json',
};

const started = performance.now();
const marks = {};
const errors = [];
const mark = (name) => { marks[name] = Math.round(performance.now() - started); };
const decoder = new TextDecoder();

let base;
let pyodide;
let bridge;
const BRIDGE = ['install', 'warm', 'configure', 'loaded', 'compile_json', 'answer', 'html'];
let sitePackages;
let nextJob = 1;
let queue = Promise.resolve();
const waiting = new Map();
const latest = new Map();
const blobs = new Map();
const cdnFonts = new Set();
const assets = new Map();
const sources = new Map();
const scripts = {};

const reply = (message, transfer = []) => postMessage(message, transfer);
const describe = (error) => (error && error.message) || (error && error.errno !== undefined ? `file system error ${error.errno}` : String(error));

async function bytesOf(name) {
  const response = await fetch(new URL(name, base));
  if (!response.ok) throw new Error(`could not load ${name} (${response.status})`);
  return new Uint8Array(await response.arrayBuffer());
}

async function archiveOf(name) {
  const bytes = await bytesOf(name);
  if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return bytes;
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

async function textOf(name) {
  const response = await fetch(new URL(name, base));
  if (!response.ok) throw new Error(`could not load ${name} (${response.status})`);
  return response.text();
}

function unzip(bytes, dir, FS = pyodide.FS) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  let end = bytes.length - 22;
  while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end -= 1;
  if (end < 0) throw new Error('not a zip archive');
  const count = view.getUint16(end + 10, true);
  let at = view.getUint32(end + 16, true);
  const made = new Set();
  const folder = (path) => {
    const parent = path.slice(0, path.lastIndexOf('/'));
    if (parent && !made.has(parent)) {
      FS.mkdirTree(parent);
      made.add(parent);
    }
  };
  for (let i = 0; i < count; i += 1) {
    if (view.getUint32(at, true) !== 0x02014b50) throw new Error('broken zip directory');
    const method = view.getUint16(at + 10, true);
    const size = view.getUint32(at + 20, true);
    const nameLength = view.getUint16(at + 28, true);
    const extraLength = view.getUint16(at + 30, true);
    const commentLength = view.getUint16(at + 32, true);
    const local = view.getUint32(at + 42, true);
    const name = decoder.decode(bytes.subarray(at + 46, at + 46 + nameLength));
    at += 46 + nameLength + extraLength + commentLength;
    const path = `${dir.replace(/\/$/, '')}/${name}`;
    if (name.endsWith('/')) {
      FS.mkdirTree(path.slice(0, -1));
      made.add(path.slice(0, -1));
      continue;
    }
    if (method !== 0) throw new Error(`zip entry ${name} is compressed; bundles are stored`);
    const data = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
    folder(path);
    FS.writeFile(path, bytes.subarray(data, data + size), { canOwn: true });
  }
  return count;
}

function normalize(path) {
  const out = [];
  for (const part of String(path).replace(/\\/g, '/').split('/')) {
    if (!part || part === '.') continue;
    if (part === '..') out.pop(); else out.push(part);
  }
  return `/${out.join('/')}`;
}

function base64(bytes) {
  let text = '';
  for (let i = 0; i < bytes.length; i += 0x8000) text += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(text);
}

function umd(source, modules = {}) {
  const module = { exports: {} };
  const require = (name) => {
    if (name in modules) return modules[name];
    throw new Error(`module '${name}' is not available in the engine worker`);
  };
  new Function('module', 'exports', 'require', 'define', 'self', source).call(globalThis, module, module.exports, require, undefined, globalThis);
  return module.exports;
}

const HYPHEN = '../../vendor/hyphen/';
const hyphens = new Map();
const unhyphened = new Set();

async function loadHyphens() {
  const names = [...unhyphened];
  unhyphened.clear();
  const [tool, ...patterns] = await Promise.all(['hyphen.js', ...names.map((name) => `patterns/${name}.js`)].map((file) => textOf(HYPHEN + file).catch(() => '')));
  names.forEach((name, index) => {
    const known = tool && patterns[index];
    if (known) hyphens.set(name, { hyphenateSync: umd(tool)(umd(patterns[index]), {}) });
  });
  renderer = undefined;
}

const library = {};
function katex() {
  if (!library.katex) {
    library.katex = umd(scripts.katex);
    umd(scripts.mhchem, { katex: library.katex });
  }
  return library.katex;
}
function asciimath() {
  library.asciimath ??= umd(scripts.asciimath);
  return library.asciimath;
}
function ascii() {
  library.ascii ??= umd(decoder.decode(pyodide.FS.readFile('/engine/ascii.js')), { asciimath2tex: asciimath() });
  return library.ascii;
}

function readCached(path) {
  if (!path.startsWith('/engine/node_modules/')) return null;
  if (!assets.has(path)) assets.set(path, { bytes: pyodide.FS.readFile(path) });
  return assets.get(path);
}

function fsModule(stdin) {
  return {
    readFileSync(p, encoding) {
      if (p === 0) return stdin;
      const path = normalize(p);
      const cached = readCached(path);
      const bytes = cached ? cached.bytes : pyodide.FS.readFile(path);
      if (encoding) {
        if (!cached) return decoder.decode(bytes);
        cached.text ??= decoder.decode(bytes);
        return cached.text;
      }
      return {
        toString(kind) {
          if (kind !== 'base64') return decoder.decode(bytes);
          if (!cached) return base64(bytes);
          cached.base64 ??= base64(bytes);
          return cached.base64;
        },
      };
    },
    existsSync: (p) => pyodide.FS.analyzePath(normalize(p)).exists,
    writeFileSync: (p, text) => pyodide.FS.writeFile(normalize(p), text),
  };
}

const pathModule = {
  join: (...parts) => normalize(parts.join('/')),
  dirname: (p) => normalize(`${p}/..`),
};
const urlModule = { pathToFileURL: (p) => ({ href: `file://${encodeURI(normalize(p))}` }) };

function commonjs(file, stdin, argv, out) {
  if (!sources.has(file)) {
    const code = pyodide.FS.readFile(file, { encoding: 'utf8' });
    sources.set(file, new Function('require', 'module', 'exports', 'process', 'console', '__dirname', '__filename', code));
  }
  const modules = {
    fs: fsModule(stdin),
    path: pathModule,
    url: urlModule,
    get katex() { return katex(); },
    'katex/dist/contrib/mhchem.js': {},
    get asciimath2tex() { return asciimath(); },
    get './ascii.js'() { return ascii(); },
  };
  const module = { exports: {} };
  const require = (name) => {
    if (name in modules) return modules[name];
    const language = name.startsWith('hyphen/') ? name.slice(7) : '';
    if (hyphens.has(language)) return hyphens.get(language);
    if (language) unhyphened.add(language);
    throw new Error(`module '${name}' is not available in the engine worker`);
  };
  require.main = null;
  const proc = { argv: ['node', file, ...argv], stdout: { write: (s) => { out.text += s; } } };
  const quiet = { log: (...a) => { out.text += `${a.join(' ')}\n`; }, error() {}, warn() {} };
  sources.get(file)(require, module, module.exports, proc, quiet, file.slice(0, file.lastIndexOf('/')), file);
  return module.exports;
}

let renderer;
globalThis.maniculeRender = (line) => {
  try {
    renderer ??= commonjs('/engine/render.js', '', [], { text: '' });
    const [input, output, mode, pages] = JSON.parse(line);
    return JSON.stringify({ ok: true, text: renderer.renderFile(input, output, mode, pages) });
  } catch (error) {
    return JSON.stringify({ ok: false, error: String((error && error.stack) || error) });
  }
};

globalThis.maniculeNode = (script, argsJson, stdin) => {
  const file = normalize(script);
  const out = { text: '' };
  try {
    if (file === '/engine/render.js') {
      const [input, output, mode, pages] = JSON.parse(argsJson);
      renderer ??= commonjs(file, '', [], { text: '' });
      out.text = `${renderer.renderFile(input, output, mode, pages)}\n`;
    } else {
      commonjs(file, stdin, JSON.parse(argsJson), out);
    }
    return JSON.stringify({ ok: true, out: out.text });
  } catch (error) {
    return JSON.stringify({ ok: false, error: String((error && error.stack) || error) });
  }
};

function typeOf(path) {
  return TYPES[path.slice(path.lastIndexOf('.') + 1).toLowerCase()] || 'application/octet-stream';
}

function blobFor(path) {
  let stat;
  try {
    stat = pyodide.FS.stat(path);
  } catch {
    return null;
  }
  const key = `${stat.size}:${+stat.mtime}`;
  const known = blobs.get(path);
  if (known && known.key === key) return known.url;
  if (known) URL.revokeObjectURL(known.url);
  const url = URL.createObjectURL(new Blob([pyodide.FS.readFile(path)], { type: typeOf(path) }));
  blobs.set(path, { key, url });
  return url;
}

function rewrite(html, files = true) {
  const urls = {};
  const text = html.replace(/file:\/\/\/[^"'()\s<>]+/g, (found) => {
    const cut = found.search(/[?#]/);
    let path;
    try {
      path = decodeURIComponent((cut < 0 ? found : found.slice(0, cut)).slice(7));
    } catch {
      return found;
    }
    const url = files ? blobFor(path) : null;
    if (url) {
      urls[url] = found;
      return url;
    }
    if (path.startsWith(FONT_HOME)) {
      const ident = path.slice(FONT_HOME.length).split('/')[0];
      if (cdnFonts.has(ident)) return `${FONT_CDN}${path.slice(FONT_HOME.length)}`;
    }
    return path.startsWith('/engine/') ? new URL((cut < 0 ? found : found.slice(0, cut)).slice(8), base).href : found;
  });
  return { text, urls };
}

function ask(kind, input) {
  const job = nextJob;
  nextJob += 1;
  return new Promise((resolve) => {
    waiting.set(job, resolve);
    reply({ type: 'job', job, kind, input });
  });
}

async function loadFont(ident, files) {
  try {
    const texts = await Promise.all(files.map(async (file) => {
      const response = await fetch(`${FONT_CDN}${ident}/${file}`);
      if (!response.ok) throw new Error(`${file}: ${response.status}`);
      return [file, await response.text()];
    }));
    pyodide.FS.mkdirTree(`${FONT_HOME}${ident}`);
    for (const [file, text] of texts) pyodide.FS.writeFile(`${FONT_HOME}${ident}/${file}`, text);
    cdnFonts.add(ident);
  } catch {
    cdnFonts.delete(ident);
  }
}

async function loadPackages(names) {
  await Promise.all(names.map(async (name) => {
    if (name.startsWith('font:')) {
      const [, ident, files] = name.split(':');
      await loadFont(ident, files.split(','));
    } else if (NATIVE[name]) {
      await pyodide.loadPackage(NATIVE[name], { messageCallback() {}, errorCallback() {} });
    } else {
      unzip(await archiveOf(SITE[name]), sitePackages);
    }
  }));
  bridge.loaded(JSON.stringify(names));
}

async function compile({ path, source, studio }) {
  const begin = performance.now();
  const loaded = [];
  let passes = 0;
  let jobs = 0;
  let hyphened = false;
  unhyphened.clear();
  for (;;) {
    passes += 1;
    if (passes > 8) throw new Error('the engine kept asking for more passes');
    const meta = JSON.parse(bridge.compile_json(path, source ?? undefined, Boolean(studio)));
    if (meta.packages) {
      await loadPackages(meta.packages);
      loaded.push(...meta.packages.map((name) => name.split(':').slice(0, 2).join(':')));
      continue;
    }
    if (meta.pending) {
      jobs += meta.pending.length;
      const answers = await Promise.all(meta.pending.map(([key, kind, input]) => {
        const sent = kind === 'dom' ? { ...input, html: rewrite(input.html, false).text } : input;
        return ask(kind, sent).then((answer) => [key, answer]);
      }));
      for (const [key, answer] of answers) {
        bridge.answer(key, answer.ok, answer.ok ? JSON.stringify(answer.output) : String(answer.error));
      }
      continue;
    }
    if (unhyphened.size && !hyphened) {
      hyphened = true;
      await loadHyphens();
      continue;
    }
    const { text, urls } = rewrite(bridge.html());
    return { ...meta, html: text, urls, passes, jobs, loaded, ms: Math.round(performance.now() - begin), heap: pyodide._module.HEAP8.length };
  }
}

function connect() {
  const module = pyodide.pyimport('bridge');
  const methods = Object.fromEntries(BRIDGE.map((name) => [name, module[name].copy()]));
  module.destroy();
  return methods;
}

async function loadSnapshot(version) {
  try {
    const cache = await caches.open(SNAPSHOTS);
    const found = await cache.match(new URL(`snapshot-${version}.bin`, base).href);
    return found ? new Uint8Array(await found.arrayBuffer()) : null;
  } catch {
    return null;
  }
}

function roomFor(create, size) {
  return async (settings) => {
    const module = await create(settings);
    const blocks = [];
    while (module.HEAP8.length < size) {
      const block = module._malloc(1 << 22);
      if (!block) throw new Error('not enough memory for the snapshot');
      blocks.push(block);
    }
    for (const block of blocks) module._free(block);
    return module;
  };
}

async function saveSnapshot(version, bytes) {
  const cache = await caches.open(SNAPSHOTS);
  for (const request of await cache.keys()) await cache.delete(request);
  await cache.put(new URL(`snapshot-${version}.bin`, base).href, new Response(bytes, { headers: { 'content-type': 'application/octet-stream' } }));
}

async function boot({ base: root, runners = [], snapshot = true }) {
  base = root;
  const manifest = fetch(new URL('manifest.json', base), { cache: 'no-cache' }).then((r) => r.json());
  const stdlib = archiveOf('pyodide/stdlib.zip.gz');
  const engine = archiveOf('engine.zip.gz');
  const pygments = archiveOf('site/pygments.zip.gz');
  const vendor = Promise.all(Object.entries(SCRIPTS).map(async ([name, file]) => { scripts[name] = await textOf(file); }));
  const stored = snapshot ? manifest.then(({ version }) => loadSnapshot(version)) : Promise.resolve(null);
  const [{ loadPyodide }, { default: create }] = await Promise.all([
    import(new URL('pyodide/pyodide.mjs', base).href),
    import(new URL('pyodide/pyodide.asm.mjs', base).href),
  ]);
  const { version, lazy = [] } = await manifest;
  let saved = await stored;
  let state = snapshot ? 'used' : 'off';
  let rejected = '';
  mark('manifest');
  const options = {
    indexURL: new URL('pyodide/', base).href,
    stdLibURL: EMPTY_ZIP,
    fsInit: async (FS) => {
      const bytes = await stdlib;
      while (!FS.analyzePath(STDLIB).exists) await new Promise((resolve) => setTimeout(resolve, 1));
      FS.writeFile(STDLIB, bytes, { canOwn: true });
    },
    stdout() {},
    stderr(text) { errors.push(text); },
  };
  try {
    pyodide = await loadPyodide(saved
      ? { ...options, _loadSnapshot: saved, createPyodideModule: roomFor(create, saved.length) }
      : { ...options, _makeSnapshot: snapshot, createPyodideModule: create });
  } catch (error) {
    if (!saved) throw error;
    await caches.delete(SNAPSHOTS);
    saved = null;
    rejected = `rejected (${describe(error).split('\n')[0]}), `;
    pyodide = await loadPyodide({ ...options, _makeSnapshot: snapshot, createPyodideModule: create });
  }
  mark('pyodide');
  sitePackages = pyodide._api.sitePackages || '/lib/python3.14/site-packages';
  unzip(await pygments, sitePackages);
  unzip(await engine, '/');
  for (const name of lazy) {
    const path = `/${name}`;
    pyodide.FS.mkdirTree(path.slice(0, path.lastIndexOf('/')));
    pyodide.FS.createLazyFile(path.slice(0, path.lastIndexOf('/')), path.slice(path.lastIndexOf('/') + 1), new URL(name, base).href, true, false);
  }
  await vendor;
  mark('bundles');
  if (!saved) pyodide.runPython("import sys\nsys.path.insert(0, '/bridge')");
  bridge = connect();
  if (!saved) bridge.install();
  const modules = saved ? pyodide.runPython('import sys\nlen(sys.modules)') : bridge.warm();
  bridge.configure(JSON.stringify(runners));
  mark('ready');
  if (!saved && snapshot) {
    try {
      const bytes = pyodide.makeMemorySnapshot();
      mark('snapshot');
      state = `${rejected}made ${Math.round(bytes.length / 1048576)} MB`;
      setTimeout(() => saveSnapshot(version, bytes).catch(() => {}), SNAPSHOT_DELAY);
    } catch (error) {
      state = `${rejected}not made: ${describe(error).split('\n')[0]}`;
    }
  }
  return { marks, snapshot: state, modules, version };
}

async function handle(message) {
  const { type, id } = message;
  try {
    if (type === 'init') {
      reply({ type: 'ready', id, ...(await boot(message)) });
    } else if (type === 'compile') {
      if (message.seq !== undefined && (latest.get(message.path) ?? 0) > message.seq) {
        reply({ type: 'result', id, skipped: true });
        return;
      }
      const result = await compile(message);
      reply({ type: 'result', id, ...result });
    } else if (type === 'files') {
      for (const { path, data } of message.files || []) {
        pyodide.FS.mkdirTree(path.slice(0, path.lastIndexOf('/')) || '/');
        pyodide.FS.writeFile(path, typeof data === 'string' ? data : new Uint8Array(data));
      }
      for (const path of message.remove || []) {
        if (pyodide.FS.analyzePath(path).exists) pyodide.FS.unlink(path);
      }
      reply({ type: 'done', id });
    } else if (type === 'archive') {
      const count = unzip(await archiveOf(message.url), message.dir);
      reply({ type: 'done', id, data: count });
    } else if (type === 'read') {
      if (message.binary) {
        const bytes = pyodide.FS.readFile(message.path);
        reply({ type: 'done', id, data: bytes.buffer }, [bytes.buffer]);
      } else if (message.rewrite) {
        const { text, urls } = rewrite(pyodide.FS.readFile(message.path, { encoding: 'utf8' }));
        reply({ type: 'done', id, data: text, urls });
      } else {
        reply({ type: 'done', id, data: pyodide.FS.readFile(message.path, { encoding: 'utf8' }) });
      }
    } else if (type === 'packages') {
      await loadPackages(message.names || []);
      reply({ type: 'done', id });
    } else if (type === 'python') {
      reply({ type: 'done', id, data: String(pyodide.runPython(message.code)) });
    } else {
      throw new Error(`unknown message '${type}'`);
    }
  } catch (error) {
    reply({ type: 'failed', id, error: [describe(error), ...errors.splice(0)].join('\n') });
  }
}

onmessage = ({ data }) => {
  if (data.type === 'answer') {
    const resolve = waiting.get(data.job);
    waiting.delete(data.job);
    if (resolve) resolve(data);
    return;
  }
  if (data.type === 'compile' && data.seq !== undefined) {
    latest.set(data.path, Math.max(latest.get(data.path) || 0, data.seq));
  }
  queue = queue.then(() => handle(data));
};
