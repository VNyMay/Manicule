import { Zip, ZipDeflate, ZipPassThrough, inflateSync } from './vendor/fflate.js';

export const NOTE = 'manicule-backup.json';
export const HOME = 'Manicule backup';
export const ZIPPED = 'Manicule/';
export const DOCUMENTS = 'Documents/';
export const VERSIONS = 'Version history/';
export const OTHER = 'Other places/';
export const TEMPLATES = 'Templates/';
export const PREFS_AT = 'Settings/prefs.json';
export const CHECKS_AT = 'Settings/checks.json';
export const REMOVED = 'Deleted/';

const STAYS = new Set(['studio.size', 'studio.tier', 'studio.where', 'studio.files.here', 'studio.prefs-changed', 'studio.seen-version', 'studio.export']);
const PACKED = /\.(?:png|jpe?g|gif|webp|pdf|docx|xlsx|pptx|manicule|eb|zip|mp3|mp4|m4a|mov)$/i;
const SIDE = /^(.+)\.(?:(?:board\.json|record\.jsonl|maps\.jsonl|received\.json)$|(?:evidence|linked)\/)/i;
const RESERVED = /^(?:con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\.|$)/i;
const LOCAL_SIGN = 0x04034b50;
const CENTRAL_SIGN = 0x02014b50;
const END_SIGN = 0x06054b50;
const DESCRIPTOR_SIGN = 0x08074b50;
const BREATH = 60;

const CRC = new Uint32Array(256).map((_, n) => {
  let c = n;
  for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

function crc32(bytes) {
  let c = 0xffffffff;
  for (let i = 0; i < bytes.length; i += 1) c = CRC[(c ^ bytes[i]) & 0xff] ^ (c >>> 8);
  return (c ^ 0xffffffff) >>> 0;
}

export const travels = (key) => key.startsWith('studio.') && !STAYS.has(key) && !key.startsWith('studio.pick.');

export async function packZip(items, read) {
  const chunks = [];
  let failure = null;
  const zip = new Zip((error, chunk) => {
    if (error) failure = error;
    else chunks.push(chunk);
  });
  let count = 0;
  let rested = performance.now();
  for (const item of items) {
    const bytes = await read(item);
    if (!bytes) continue;
    const entry = PACKED.test(item.name) || bytes.length < 64 ? new ZipPassThrough(item.name) : new ZipDeflate(item.name, { level: 6 });
    entry.mtime = new Date(Math.max(item.mtime || Date.now(), 315619200000));
    zip.add(entry);
    entry.push(bytes, true);
    if (failure) throw failure;
    count += 1;
    if (performance.now() - rested > BREATH) {
      await new Promise((resolve) => setTimeout(resolve, 0));
      rested = performance.now();
    }
  }
  zip.end();
  if (failure) throw failure;
  const size = chunks.reduce((sum, chunk) => sum + chunk.length, 0);
  const bytes = new Uint8Array(size);
  let at = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, at);
    at += chunk.length;
  }
  return { bytes, count };
}

function nameOf(raw) {
  let text;
  try {
    text = new TextDecoder('utf-8', { fatal: true }).decode(raw);
  } catch (error) {
    text = new TextDecoder('windows-1252').decode(raw);
  }
  return text.replaceAll('\\', '/').normalize('NFC');
}

const moment = (time, date) => new Date((date >> 9) + 1980, ((date >> 5) & 15) - 1, date & 31, time >> 11, (time >> 5) & 63, (time & 31) * 2).getTime();

function central(bytes, view) {
  let end = -1;
  for (let at = bytes.length - 22; at >= 0 && at > bytes.length - 65600; at -= 1) {
    if (view.getUint32(at, true) === END_SIGN) {
      end = at;
      break;
    }
  }
  if (end < 0) return null;
  const count = view.getUint16(end + 10, true);
  let at = view.getUint32(end + 16, true);
  const found = [];
  for (let index = 0; index < count; index += 1) {
    if (at + 46 > bytes.length || view.getUint32(at, true) !== CENTRAL_SIGN) return null;
    const named = view.getUint16(at + 28, true);
    const start = view.getUint32(at + 42, true);
    if (start + 30 > bytes.length || view.getUint32(start, true) !== LOCAL_SIGN) return null;
    const from = start + 30 + view.getUint16(start + 26, true) + view.getUint16(start + 28, true);
    found.push({
      name: nameOf(bytes.subarray(at + 46, at + 46 + named)),
      locked: Boolean(view.getUint16(at + 8, true) & 1),
      method: view.getUint16(at + 10, true),
      when: moment(view.getUint16(at + 12, true), view.getUint16(at + 14, true)),
      crc: view.getUint32(at + 16, true),
      from,
      to: from + view.getUint32(at + 20, true),
    });
    at += 46 + named + view.getUint16(at + 30, true) + view.getUint16(at + 32, true);
  }
  return found;
}

function seek(view, sign, from) {
  for (let at = from; at + 4 <= view.byteLength; at += 1) if (view.getUint8(at) === (sign & 0xff) && view.getUint32(at, true) === sign) return at;
  return -1;
}

function scattered(bytes, view) {
  const found = [];
  let at = seek(view, LOCAL_SIGN, 0);
  while (at >= 0 && at + 30 <= bytes.length) {
    const named = view.getUint16(at + 26, true);
    const from = at + 30 + named + view.getUint16(at + 28, true);
    if (from > bytes.length) break;
    const entry = {
      name: nameOf(bytes.subarray(at + 30, at + 30 + named)),
      locked: Boolean(view.getUint16(at + 6, true) & 1),
      method: view.getUint16(at + 8, true),
      when: moment(view.getUint16(at + 10, true), view.getUint16(at + 12, true)),
      crc: view.getUint32(at + 14, true),
      from,
      to: from + view.getUint32(at + 18, true),
    };
    if (view.getUint16(at + 6, true) & 8) {
      const tail = seek(view, DESCRIPTOR_SIGN, from);
      entry.to = tail < 0 ? Infinity : tail;
      if (tail >= 0 && tail + 8 <= bytes.length) entry.crc = view.getUint32(tail + 4, true);
    }
    found.push(entry);
    at = entry.to < bytes.length ? seek(view, LOCAL_SIGN, entry.to) : -1;
  }
  return found;
}

export function openZip(bytes) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const entries = new Map();
  for (const entry of central(bytes, view) || scattered(bytes, view)) if (!entry.name.endsWith('/')) entries.set(entry.name, entry);
  const take = (name) => {
    const entry = entries.get(name);
    if (!entry || entry.locked || entry.to > bytes.length) return null;
    try {
      const raw = bytes.subarray(entry.from, entry.to);
      const out = entry.method === 0 ? raw.slice() : entry.method === 8 ? inflateSync(raw) : null;
      return out && crc32(out) === entry.crc ? out : null;
    } catch (error) {
      return null;
    }
  };
  return { names: [...entries.keys()], when: (name) => entries.get(name)?.when || 0, take, read: async (name) => take(name) };
}

function base(names) {
  const depth = (name) => name.split('/').length;
  const [noted] = names.filter((name) => name === NOTE || name.endsWith(`/${NOTE}`)).sort((a, b) => depth(a) - depth(b));
  if (noted) return noted.slice(0, -NOTE.length);
  if (names.some((name) => name.startsWith(ZIPPED))) return '';
  const inside = names.map((name) => /^((?:[^/]+\/)+?)Manicule\//.exec(name)).find((found) => found && !found[1].startsWith('__MACOSX/'));
  return inside ? inside[1] : null;
}

export const past = (rel) => `${VERSIONS}${rel.replace(/\.txt$/i, '')}/`;

export function shifted(data, places) {
  const move = (text) => {
    for (const [old, now] of places) {
      if (text === old) return now;
      if (text.startsWith(old) && '\\/#'.includes(text[old.length])) return now + text.slice(old.length).replaceAll('\\', '/');
    }
    return text;
  };
  const deep = (value) => {
    if (Array.isArray(value)) return value.map(deep);
    if (value && typeof value === 'object') return Object.fromEntries(Object.entries(value).map(([key, item]) => [move(key), deep(item)]));
    if (typeof value !== 'string') return value;
    if (value[0] !== '[' && value[0] !== '{') return move(value);
    try {
      return JSON.stringify(deep(JSON.parse(value)));
    } catch (error) {
      return move(value);
    }
  };
  return places.length ? deep(data) : data;
}

export function rehome(text, places) {
  return places.reduce((out, [old, now]) => out.split(old).map((part, index) => (index && /^[\\/]/.test(part) ? now + part.replace(/^[^)\]"'\n]*/, (path) => path.replaceAll('\\', '/')) : index ? old + part : part)).join(''), text);
}

export function safePath(rel) {
  const parts = rel.split('/');
  if (parts.some((part) => !part || part === '.' || part === '..')) return '';
  const clean = parts.map((part) => part.replace(/[<>:"|?*\x00-\x1f]/g, '_').replace(/[ .]+$/, '')).map((part) => (RESERVED.test(part) ? `_${part}` : part));
  return clean.every(Boolean) ? clean.join('/') : '';
}

export function plan(names, hidden) {
  const start = base(names);
  if (start === null) return null;
  const inside = names.filter((name) => name.startsWith(start)).map((name) => name.slice(start.length));
  const files = new Map();
  for (const lead of [ZIPPED, DOCUMENTS]) for (const name of inside) if (name.startsWith(lead)) files.set(name.slice(lead.length), { rel: name.slice(lead.length), name, history: past(name.slice(lead.length)) });
  const tops = new Set([...files.keys()].map((rel) => rel.split('/')[0]));
  for (const name of inside) {
    if (!name.startsWith(OTHER)) continue;
    const rel = name.slice(OTHER.length);
    files.set(tops.has(rel.split('/')[0]) ? name : rel, { rel: tops.has(rel.split('/')[0]) ? name : rel, name, history: past(name) });
  }
  for (const rel of [...files.keys()]) if (!rel || rel.split('/').some(hidden)) files.delete(rel);
  const documents = new Map([...files.values()].filter(({ rel }) => /\.txt$/i.test(rel) && !/\.(?:evidence|linked)\//i.test(rel)).map((file) => [file.rel, { ...file, family: [], versions: [] }]));
  const histories = new Map([...documents.values()].map((item) => [item.history, item]));
  const loose = [];
  for (const file of files.values()) {
    if (documents.has(file.rel)) continue;
    const found = SIDE.exec(file.rel);
    const mine = found && documents.get(`${found[1]}.txt`);
    if (mine) mine.family.push(file);
    else loose.push(file);
  }
  for (const name of inside) {
    if (!name.startsWith(VERSIONS)) continue;
    const at = name.lastIndexOf('/') + 1;
    const mine = histories.get(name.slice(0, at));
    if (mine) mine.versions.push(name.slice(at));
  }
  const templates = inside.filter((name) => name.startsWith(TEMPLATES) && !name.slice(TEMPLATES.length).includes('/')).map((name) => ({ rel: name.slice(TEMPLATES.length), name }));
  return { start, documents: [...documents.values()], loose, templates, settings: inside.includes(PREFS_AT), checks: inside.includes(CHECKS_AT), noted: inside.includes(NOTE) };
}
