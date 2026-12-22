import nspell from 'nspell';
import affGB from './node_modules/dictionary-en-gb/index.aff';
import dicGB from './node_modules/dictionary-en-gb/index.dic';
import affUS from './node_modules/dictionary-en/index.aff';
import dicUS from './node_modules/dictionary-en/index.dic';

const SOURCES = { 'en-GB': [affGB, dicGB], 'en-US': [affUS, dicUS] };
const SPELLS = {};
const EXTRA = new Set();
const CURLY = String.fromCharCode(0x2019);

function spell(lang) {
  if (!SPELLS[lang]) {
    SPELLS[lang] = nspell(SOURCES[lang][0], SOURCES[lang][1]);
    EXTRA.forEach((word) => SPELLS[lang].add(word));
  }
  return SPELLS[lang];
}

function plain(word) {
  return String(word).split(CURLY).join("'").replace(/^['-]+|['-]+$/g, '');
}

function correct(lang, word) {
  return PACKS[lang] ? packForm(PACKS[lang], word) : spell(lang).correct(word);
}

function right(lang, word) {
  const base = plain(word);
  if (base.length < 2 || correct(lang, base)) return true;
  if (!PACKS[lang] && /'s$/i.test(base) && correct(lang, base.slice(0, -2))) return true;
  if (base.includes('-')) {
    const parts = base.split('-').filter(Boolean);
    if (parts.length > 1 && parts.every((part) => right(lang, part))) return true;
  }
  return false;
}

function swaps(lang, base) {
  const out = [];
  for (let i = 0; i < base.length - 1; i += 1) {
    if (base[i] === base[i + 1]) continue;
    const next = base.slice(0, i) + base[i + 1] + base[i] + base.slice(i + 2);
    if (correct(lang, next)) out.push(next);
  }
  return out;
}

function fixes(lang, word) {
  const base = plain(word);
  const upper = base[0] !== base[0].toLowerCase();
  const found = PACKS[lang] ? packSuggest(PACKS[lang], base) : [...swaps(lang, base), ...spell(lang).suggest(base)];
  const out = [];
  found.forEach((item) => {
    const shown = upper ? item[0].toUpperCase() + item.slice(1) : item;
    if (shown !== base && !out.includes(shown)) out.push(shown);
  });
  return out.slice(0, 5);
}

const LOADED = {};

const PACKS = {};
const LATER = [];
let LATER_TIMER = 0;

function later(lang, word) {
  if (!LATER.some((item) => item[0] === lang && item[1] === word)) LATER.push([lang, word]);
  if (!LATER_TIMER) LATER_TIMER = setTimeout(laterRun, 0);
}

function laterRun() {
  LATER_TIMER = 0;
  const started = Date.now();
  const words = {};
  let lang = null;
  while (LATER.length && Date.now() - started < 40) {
    if (lang && LATER[0][0] !== lang) break;
    const [next, word] = LATER.shift();
    lang = next;
    words[word] = PACKS[lang] ? fixes(lang, word) : [];
  }
  if (lang) self.postMessage({ kind: 'fixes', lang, words });
  if (LATER.length) LATER_TIMER = setTimeout(laterRun, 0);
}
const ENCODE = new TextEncoder();
const ELIDED = /^([^'\s]{1,8})'(.+)$/;

function packOpen(buffer) {
  const bytes = new Uint8Array(buffer);
  const head = bytes.indexOf(10);
  const meta = JSON.parse(new TextDecoder().decode(bytes.subarray(0, head)));
  let count = 0;
  for (let i = head + 1; i < bytes.length; i += 1) if (bytes[i] === 10) count += 1;
  const starts = new Uint32Array(count + 1);
  starts[0] = head + 1;
  let n = 1;
  for (let i = head + 1; i < bytes.length; i += 1) if (bytes[i] === 10) starts[n++] = i + 1;
  const letters = [...new Set([...(meta.try || '')].filter((char) => /[\p{L}'-]/u.test(char)).map((char) => char.toLowerCase()))];
  return {
    bytes,
    starts,
    count,
    forbid: new Set(meta.forbid || []),
    keep: new Set(meta.keep || []),
    elide: new Set(meta.elide || []),
    compound: (meta.compound || []).map((item) => (Array.isArray(item) ? new RegExp(item[0], item[1]) : new RegExp(`^(?:${item})$`))),
    min: meta.min || 3,
    rep: meta.rep || [],
    iconv: meta.iconv || [],
    letters,
  };
}

function packHas(pack, word) {
  const query = ENCODE.encode(word);
  const { bytes, starts } = pack;
  let low = 0;
  let high = pack.count - 1;
  while (low <= high) {
    const mid = (low + high) >> 1;
    const start = starts[mid];
    const end = starts[mid + 1] - 1;
    const size = end - start;
    let order = 0;
    const span = Math.min(size, query.length);
    for (let i = 0; i < span && !order; i += 1) order = bytes[start + i] - query[i];
    if (!order) order = size - query.length;
    if (!order) return true;
    if (order < 0) low = mid + 1;
    else high = mid - 1;
  }
  return false;
}

function packKnown(pack, word) {
  if (EXTRA.has(word) || packHas(pack, word)) return true;
  if (word.length >= pack.min) return pack.compound.some((rule) => rule.test(word));
  return false;
}

function packForm(pack, word, depth = 0) {
  let normal = word;
  pack.iconv.forEach(([from, to]) => {
    if (normal.includes(from)) normal = normal.split(from).join(to);
  });
  if (!normal || pack.forbid.has(normal)) return false;
  if (packKnown(pack, normal)) return true;
  const lower = normal.toLowerCase();
  if (normal === normal.toUpperCase() && lower !== normal) {
    const sentence = normal[0] + normal.slice(1).toLowerCase();
    if (!pack.keep.has(sentence) && !pack.forbid.has(sentence) && packKnown(pack, sentence)) return true;
  }
  if (lower !== normal && !pack.keep.has(lower) && !pack.forbid.has(lower) && packKnown(pack, lower)) return true;
  const found = depth ? null : ELIDED.exec(normal);
  if (found && pack.elide.has(found[1].toLowerCase())) return packForm(pack, found[2], 1);
  return false;
}

function packEdits(pack, word) {
  const out = new Map();
  const put = (next, cost) => {
    if (next && next !== word && (!out.has(next) || out.get(next) > cost)) out.set(next, cost);
  };
  const strip = (char) => char.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();
  for (let i = 0; i <= word.length; i += 1) {
    const before = word.slice(0, i);
    const after = word.slice(i);
    if (after) put(before + after.slice(1), after[0] === after[1] || after[0] === before.slice(-1) ? 0.5 : 1);
    if (after.length > 1 && after[0] !== after[1]) put(before + after[1] + after[0] + after.slice(2), 0.8);
    pack.letters.forEach((char) => {
      put(before + char + after, 1);
      if (after && char !== after[0].toLowerCase()) put(before + char + after.slice(1), strip(char) === strip(after[0]) ? 0.4 : 1);
    });
  }
  const lower = word.toLowerCase();
  put(lower, 0.2);
  put(lower[0].toUpperCase() + lower.slice(1), 0.2);
  pack.rep.forEach(([from, to]) => {
    let at = word.indexOf(from);
    while (at >= 0) {
      put(word.slice(0, at) + to + word.slice(at + from.length), 0.6);
      at = word.indexOf(from, at + 1);
    }
  });
  return out;
}

function packSuggest(pack, word) {
  const started = Date.now();
  const first = packEdits(pack, word);
  const found = new Map();
  first.forEach((cost, next) => {
    if (packForm(pack, next)) found.set(next, cost);
  });
  if (found.size < 5) {
    for (const [next, cost] of first) {
      if (Date.now() - started > 80) break;
      if (found.has(next) || cost >= 1) continue;
      packEdits(pack, next).forEach((more, again) => {
        if (again !== word && !found.has(again) && packForm(pack, again)) found.set(again, cost + more + 0.2);
      });
    }
  }
  if (found.size < 3 && Date.now() - started < 120) {
    for (const [next, cost] of first) {
      if (Date.now() - started > 160) break;
      if (cost !== 1 || next.length >= word.length) continue;
      packEdits(pack, next).forEach((more, again) => {
        if (again !== word && !found.has(again) && packForm(pack, again)) found.set(again, cost + more + 0.3);
      });
    }
  }
  return [...found].filter(([next]) => !/^-|-$/.test(next)).sort((a, b) => a[1] - b[1] || Math.abs(a[0].length - word.length) - Math.abs(b[0].length - word.length)).map(([next]) => next);
}

function load(lang) {
  if (!LOADED[lang]) {
    LOADED[lang] = fetch(`/api/dictionary?lang=${lang}&part=words`).then((reply) => {
      if (!reply.ok) throw new Error('missing');
      return reply.arrayBuffer();
    }).then((buffer) => {
      PACKS[lang] = packOpen(buffer);
      return true;
    }).catch(() => {
      delete LOADED[lang];
      return false;
    });
  }
  return LOADED[lang];
}

self.onmessage = async (event) => {
  const data = event.data || {};
  if (data.kind === 'check' && data.lang) {
    const ready = await load(data.lang);
    if (!ready) {
      self.postMessage({ id: data.id, failed: data.lang });
      return;
    }
    const words = {};
    (data.words || []).forEach((word) => {
      const ok = right(data.lang, word);
      words[word] = { ok: ok ? 3 : 0, gb: ok ? null : [], us: ok ? null : [] };
      if (!ok) later(data.lang, word);
    });
    self.postMessage({ id: data.id, lang: data.lang, words });
    return;
  }
  if (data.kind === 'hurry' && data.lang && data.word) {
    const at = LATER.findIndex(([lang, word]) => lang === data.lang && word === data.word);
    if (at < 0 || !PACKS[data.lang]) return;
    LATER.splice(at, 1);
    self.postMessage({ kind: 'fixes', lang: data.lang, words: { [data.word]: fixes(data.lang, data.word) } });
    return;
  }
  if (data.kind === 'add') {
    (data.words || []).forEach((word) => {
      EXTRA.add(word);
      Object.values(SPELLS).forEach((checker) => checker.add(word));
      EXTRA.add(plain(word));
    });
    self.postMessage({ id: data.id });
    return;
  }
  if (data.kind === 'check') {
    const words = {};
    (data.words || []).forEach((word) => {
      const gb = right('en-GB', word);
      const us = right('en-US', word);
      words[word] = { ok: (gb ? 1 : 0) + (us ? 2 : 0), gb: gb ? null : fixes('en-GB', word), us: us ? null : fixes('en-US', word) };
    });
    self.postMessage({ id: data.id, words });
  }
};
