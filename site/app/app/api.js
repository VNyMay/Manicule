import { zipSync, unzipSync } from './vendor/fflate.js';
import * as kit from './backup.js';
import { createAuth, provider, CloudStore, CloudGone, CloudDown, CLOUD_AT, CLOUD_NAMES } from './cloud.js';

const ROOT = '/Manicule';
const DATA = '/Data';
const RECENT = `${DATA}/recent.json`;
const HIDDEN = `${DATA}/hidden.json`;
const BACKUPS = `${DATA}/backups`;
const TRYOUT = `${DATA}/tryout`;
const PREFS = `${DATA}/prefs.json`;
const THUMBS = `${DATA}/thumbs`;
const LINKS = `${DATA}/exports.json`;
const EXPORTS_KEPT = 4;
const EXPORT_LIFE = 3600000;
const CHECKS = `${DATA}/checks.json`;
const PICKS = `${DATA}/picks.json`;
const OWN_TEMPLATES = `${DATA}/templates`;
const DELETED = `${DATA}/deleted`;
const UNSAVED = `${DATA}/unsaved`;
const ORIGINALS = `${DATA}/originals`;
const KEEP_DAYS = 30;
const TEMP = `${DATA}/temp`;
const STARTER = 'title: Untitled document\nsubject:\ncover: no\ncontents: no\nsection-breaks: no\n---\n\n';
const STARTERS = [
  ['extended-essay', 'Extended Essay', 'Core', ''],
  ['tok-essay', 'TOK Essay', 'Core', ''],
  ['tok-exhibition', 'TOK Exhibition', 'Core', ''],
  ['cas-reflection', 'CAS Reflection', 'Core', 'One experience'],
  ['cas-project', 'CAS Project', 'Core', 'Five stages'],
  ['science-ia', 'Science IA', 'Subjects', ''],
  ['maths-ia', 'Maths IA', 'Subjects', '12 to 20 pages'],
  ['cs-ia', 'Computer Science IA', 'Subjects', ''],
  ['business-ia', 'Business Management IA', 'Subjects', ''],
  ['digital-society-ia', 'Digital Society IA', 'Subjects', ''],
  ['history-ia', 'History IA', 'Subjects', ''],
  ['english-essay', 'English Essay', 'Languages', ''],
  ['english-io', 'English Individual Oral', 'Languages', '10-point outline'],
  ['french-writing', 'French Writing Task', 'Languages', ''],
  ['arabic-writing', 'Arabic Writing Task', 'Languages', ''],
  ['essay', 'Essay', 'General', ''],
  ['report', 'Report', 'General', ''],
  ['lab-report', 'Lab Report', 'General', ''],
  ['research-paper', 'Research Paper', 'General', 'Abstract and references'],
  ['letter', 'Letter', 'General', ''],
  ['worksheet', 'Worksheet', 'General', 'Questions and answer key'],
];
const SAMPLE = 'The Carbon Cycle';
const SAMPLE_FILES = ['The Carbon Cycle.txt', 'data/co2.csv', 'data/reservoirs.csv', 'images/carbon-cycle.jpg'];
const TASKS = [
  ['extended-essay', 'Extended Essay', true],
  ['tok-essay', 'TOK Essay', true],
  ['tok-exhibition', 'TOK Exhibition', true],
  ['science-ia', 'Science IA', true],
  ['maths-ia', 'Maths IA', true],
  ['cs-ia', 'Computer Science IA', true],
  ['history-ia', 'History IA', true],
  ['english-essay', 'English Essay', true],
  ['business-ia', 'Business Management IA', true],
  ['digital-society-ia', 'Digital Society IA', true],
  ['english-io', 'English Individual Oral', true],
  ['french-writing', 'French Writing Task', true],
  ['arabic-writing', 'Arabic Writing Task', true],
  ['cas-reflection', 'CAS Reflection', true],
  ['cas-project', 'CAS Project', true],
  ['essay', 'Essay', false],
  ['report', 'Report', false],
  ['lab-report', 'Lab Report', false],
  ['research-paper', 'Research Paper', false],
  ['letter', 'Letter', false],
  ['worksheet', 'Worksheet', false],
];
const REGIONS = ['africa', 'europe', 'asia', 'middle east', 'north america', 'south america', 'oceania', 'north africa', 'east africa', 'west africa', 'southeast asia', 'south asia', 'scandinavia'];
const SHORT = {
  'United States of America': 'United States',
  'Dem. Rep. Congo': 'DR Congo',
  'Bosnia and Herz.': 'Bosnia and Herzegovina',
  'Central African Rep.': 'Central African Republic',
  'Dominican Rep.': 'Dominican Republic',
  'Eq. Guinea': 'Equatorial Guinea',
  'S. Sudan': 'South Sudan',
  'W. Sahara': 'Western Sahara',
  eSwatini: 'Eswatini',
  'Solomon Is.': 'Solomon Islands',
};
const GENERIC_TITLES = new Set([
  'arabic writing task', 'business management ia', 'cas project', 'cas reflection', 'computer science ia', 'digital society ia', 'english essay',
  'english individual oral', 'essay', 'extended essay', 'french writing task', 'lab report', 'maths exploration', 'report', 'science ia',
  'title of your extended essay', 'title of your historical investigation', 'title of your report', 'tok essay', 'tok exhibition', 'untitled document', 'untitled essay',
]);
const CLIENT_EVENTS = new Set(['open', 'close', 'type', 'paste', 'cite']);
const PINNED = new Set(['/api/drawn', '/api/words', '/api/capture_clipboard', '/api/capture_pdf']);
const EVIDENCE = new Set(['/api/capture_clipboard', '/api/capture_url', '/api/capture_pdf', '/api/capture_snapshot', '/api/source_view', '/api/source_quote', '/api/evidence', '/api/evidence_match']);
const ENGINE_ROUTES = new Set(['/api/drawn', '/api/sharpen', '/api/peek_page', '/api/version_pages', '/api/export', '/api/export_docx', '/api/fonts', '/api/reference', '/api/lookup', '/api/source_paste', '/api/check', '/api/process_preview', '/api/process_export', '/api/annotate_load', '/api/annotate_save']);
const UPLOADS = new Set(['/api/upload', '/api/upload_url']);
const BACKUP_ROUTES = new Set(['/api/backup_info', '/api/backup_zip', '/api/backup_now']);
const ENGINE_EVIDENCE = new Set(['/api/capture_clipboard', '/api/capture_url', '/api/capture_pdf', '/api/capture_snapshot', '/api/source_view']);
const BOARD_KINDS = new Set(['thesis', 'claim', 'source', 'quote', 'data', 'note', 'counter', 'image']);
const BOARD_BARE = new Set(['pagebreak', 'blank', 'numbering', 'spacer', 'wc-start', 'wc-end', 'list-of-figures', 'list-of-tables', 'contents']);
const BOARD = { CLAIM_W: 288, GAP: 55, THESIS_W: 466, CLAIM_Y: 210, CLAIM_H: 123, RISE: 89, COLUMNS: 3, LAYOUT: 2 };
const KINDS = ['open', 'close', 'type', 'paste', 'cite', 'milestone'];
const GAP = 10 * 60 * 1000;
const SLIGHT = 3;
const ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
const FOREVER = 9999;
const WINDOW = 60;
const WORTH = 60;
const HOUR = 3600;
const DAY = 86400;
const FOLDERS = ['images', 'data', 'assets'];
const LINKED_DIR = 'linked';
const REQUIRED = ['manifest.json', 'essay.txt', 'board.json', 'record.jsonl', 'seal.json'];
const SPECIAL = new Set(['essay.txt', 'record.jsonl']);
const EXTENSION = '.manicule';
const EXTENSIONS = ['.manicule', '.eb'];
const WORD_FILES = new Set(['.docx', '.docm', '.dotx', '.dotm']);
const OTHER_FILES = new Set(['.doc', '.dot', '.rtf', '.odt', '.pages', '.wps', '.wpd', '.htm', '.html']);
const NOT_OURS = 'This is not a Manicule file';
const DAMAGED = 'This file is damaged';
const TOO_LARGE = 'This file would be too large to open';
const LIMIT = 2000000000;
const SIDECARS = ['.board.json', '.record.jsonl', '.maps.jsonl', '.evidence', '.linked'];
const RESERVED_NAMES = new Set(['con', 'prn', 'aux', 'nul', ...Array.from({ length: 9 }, (_, i) => `com${i + 1}`), ...Array.from({ length: 9 }, (_, i) => `lpt${i + 1}`)]);
const OUTSIDE = "This can't be changed here";
const PLACES_AT = '/Folders';
const BACKUP = '/Data/backup.json';
const BACKUP_AT = '#backup';
const COPY_CAP = 5000;
const TAKE_CAP = 200 * 1024 * 1024;
const ASSET_SCAN = 4000;
const SKIP_NAMES = new Set(['desktop.ini', 'thumbs.db', 'ntuser.dat', '$recycle.bin', 'system volume information', 'recovery', 'config.msi', 'pagefile.sys', 'hiberfil.sys', 'swapfile.sys']);
const IMAGES = new Set(['.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp', '.tif', '.tiff', '.ico', '.svg']);
const SHEETS = new Set(['.csv', '.tsv', '.xlsx', '.xlsm']);
const DATAFILES = new Set([...SHEETS, '.json', '.geojson']);
const LISTING_LIMIT = 3000;
const PICKS_MAX = 24;
const TEXT_LIMIT = 20000;
const EXTRA = ['kind', 'url', 'title', 'author', 'site', 'published', 'context', 'locator', 'shot', 'figure'];
const MIME = {
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.bmp': 'image/bmp',
  '.pdf': 'application/pdf', '.txt': 'text/plain', '.csv': 'text/csv', '.json': 'application/json', '.geojson': 'application/geo+json', '.tsv': 'text/tab-separated-values',
  '.docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', '.xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  '.manicule': 'application/zip', '.eb': 'application/zip', '.zip': 'application/zip',
};

const SP = '\\t\\n\\v\\f\\r\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000';
const WD = '\\p{L}\\p{N}_';
const SPACE = new RegExp(`[${SP}]`, 'u');
const SPACES = new RegExp(`[${SP}]+`, 'gu');
const ALNUM = /[\p{L}\p{N}]/u;

function py(source, flags = '') {
  let out = '';
  let inClass = false;
  for (let i = 0; i < source.length; i += 1) {
    const ch = source[i];
    if (ch === '\\') {
      const next = source[i + 1];
      i += 1;
      if (next === 's') out += inClass ? SP : `[${SP}]`;
      else if (next === 'w') out += inClass ? WD : `[${WD}]`;
      else if (next === 'S' && !inClass) out += `[^${SP}]`;
      else if (next === 'W' && !inClass) out += `[^${WD}]`;
      else out += `\\${next}`;
      continue;
    }
    if (ch === '[' && !inClass) inClass = true;
    else if (ch === ']' && inClass) inClass = false;
    out += ch;
  }
  return new RegExp(out, `${flags}u`);
}

class PyErr extends Error {
  constructor(type, message) {
    super(message);
    this.type = type;
  }
}

class Missing extends Error {
  constructor(problems) {
    const names = problems.map(([key]) => key.replaceAll('\\', '/').split('/').pop() || key);
    const gone = problems.every(([, reason]) => reason === 'missing');
    const more = names.length > 1 ? ` and ${names.length - 1} more` : '';
    super(`${names[0]}${more} ${gone ? `${names.length === 1 ? 'is' : 'are'} missing` : "can't be included"}`);
    this.problems = problems;
  }
}

class PyFloat {
  constructor(value) {
    this.value = value;
  }
  valueOf() {
    return this.value;
  }
  toJSON() {
    return this.value;
  }
}

const fail = (type, message) => {
  throw new PyErr(type, message);
};

const encoder = new TextEncoder();
const decoder = new TextDecoder('utf-8', { ignoreBOM: true });
const utf8 = (text) => encoder.encode(text);
const fromUtf8 = (bytes) => decoder.decode(bytes);
const universal = (text) => text.replace(/\r\n?/g, '\n');
const strict = new TextDecoder('utf-8', { ignoreBOM: true, fatal: true });
const CODE_PAGES = { ar: 1256, fa: 1256, ur: 1256, ru: 1251, uk: 1251, be: 1251, bg: 1251, sr: 1251, mk: 1251, el: 1253, tr: 1254, az: 1254, he: 1255, lt: 1257, lv: 1257, et: 1257, vi: 1258, pl: 1250, cs: 1250, sk: 1250, hu: 1250, sl: 1250, hr: 1250, ro: 1250, th: 874 };
const CODE_SETS = { ja: 'shift_jis', ko: 'euc-kr', zh: 'gb18030' };
const isBlank = (text) => !/[^\0 \t\r\n\ufeff]/.test(text);

const HIGH = new Set([0, 3, 4, 5, 6]);

function paired(data) {
  const high = [0, 0];
  for (let at = 0; at < data.length; at += 1) if (HIGH.has(data[at])) high[at % 2] += 1;
  return high[1] > data.length * 0.4 && high[0] < data.length * 0.05;
}

const marked = (data) => (data[0] === 0xff && data[1] === 0xfe) || (data[0] === 0xfe && data[1] === 0xff);

function modern(data) {
  if (paired(data)) return false;
  try {
    strict.decode(data);
    return true;
  } catch (error) {
    return false;
  }
}

function noise(data, text) {
  return !modern(data) && (text.match(/[\x01-\x08\x0e-\x1f]/g) || []).length > text.length / 50;
}

function worn(data) {
  const loose = fromUtf8(data);
  const lost = (loose.match(/\ufffd/g) || []).length;
  return (loose.match(/[\u0080-\uffff]/g) || []).length - lost > lost * 3 ? loose : null;
}

function script(data) {
  const lang = String(globalThis.navigator?.language || '').slice(0, 2).toLowerCase();
  if (CODE_SETS[lang] || CODE_PAGES[lang]) return CODE_SETS[lang] || `windows-${CODE_PAGES[lang]}`;
  const found = [];
  let high = 0;
  for (let at = 0, from = 0; at <= data.length; at += 1) {
    if (data[at] >= 0x80) {
      high += 1;
      continue;
    }
    if (at - from >= 3) for (let one = from; one < at; one += 1) found.push(data[one]);
    from = at + 1;
  }
  if (found.length * 2 <= high) return 'windows-1252';
  const share = (test) => found.filter(test).length / found.length;
  const signs = (...list) => share((sign) => list.includes(sign));
  if (signs(0xc7) > 0.05 && signs(0xe1) > 0.05) return 'windows-1256';
  if (signs(0xee, 0xe5, 0xe0, 0xe8, 0xed, 0xf2) > 0.3 && signs(0xfb, 0xfc, 0xff) > 0.02) return 'windows-1251';
  return share((sign) => sign >= 0xe0 && sign < 0xfb) === 1 && signs(0xe5, 0xe9) > 0.1 ? 'windows-1255' : '';
}

const sure = (data) => marked(data) || paired(data) || Boolean(worn(data)) || Boolean(script(data));

function letters(data) {
  if (data[0] === 0xfe && data[1] === 0xff) return new TextDecoder('utf-16be').decode(data);
  if (marked(data) || paired(data)) return new TextDecoder('utf-16le').decode(data);
  if (modern(data)) return strict.decode(data);
  return worn(data) || new TextDecoder(script(data) || 'windows-1252').decode(data);
}
const toBytes = (data) => (typeof data === 'string' ? utf8(data) : data instanceof Uint8Array ? data : new Uint8Array(data));

function cpCompare(a, b) {
  const x = Array.from(a);
  const y = Array.from(b);
  for (let i = 0; i < Math.min(x.length, y.length); i += 1) {
    const d = x[i].codePointAt(0) - y[i].codePointAt(0);
    if (d) return d;
  }
  return x.length - y.length;
}

function sortedStrings(items) {
  return [...items].sort(cpCompare);
}

function cp(text, size) {
  let count = 0;
  let at = 0;
  while (at < text.length && count < size) {
    const code = text.charCodeAt(at);
    at += code >= 0xd800 && code <= 0xdbff && at + 1 < text.length && text.charCodeAt(at + 1) >= 0xdc00 && text.charCodeAt(at + 1) <= 0xdfff ? 2 : 1;
    count += 1;
  }
  return text.slice(0, at);
}

function wellFormed(text) {
  let out = '';
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i);
    if (code >= 0xd800 && code <= 0xdbff) {
      const next = text.charCodeAt(i + 1);
      if (next >= 0xdc00 && next <= 0xdfff) {
        out += text[i] + text[i + 1];
        i += 1;
      } else out += '\ufffd';
    } else if (code >= 0xdc00 && code <= 0xdfff) out += '\ufffd';
    else out += text[i];
  }
  return out;
}

const pyStrip = (text) => text.replace(new RegExp(`^[${SP}]+|[${SP}]+$`, 'gu'), '');
const pySplit = (text) => text.split(SPACES).filter(Boolean);
const squash = (text) => pySplit(String(text ?? '')).join(' ');

function stripChars(text, chars, left = true, right = true) {
  let start = 0;
  let end = text.length;
  if (left) while (start < end && chars.includes(text[start])) start += 1;
  if (right) while (end > start && chars.includes(text[end - 1])) end -= 1;
  return text.slice(start, end);
}

function partition(text, sep) {
  const at = text.indexOf(sep);
  return at < 0 ? [text, '', ''] : [text.slice(0, at), sep, text.slice(at + sep.length)];
}

function floatRepr(x) {
  if (Number.isNaN(x)) return 'NaN';
  if (x === Infinity) return 'Infinity';
  if (x === -Infinity) return '-Infinity';
  if (x === 0) return Object.is(x, -0) ? '-0.0' : '0.0';
  const [mant, expPart] = Math.abs(x).toExponential().split('e');
  const exp = Number(expPart);
  const digits = mant.replace('.', '');
  const sign = x < 0 ? '-' : '';
  if (exp >= -4 && exp < 16) {
    if (exp >= 0) {
      const whole = digits.padEnd(exp + 1, '0');
      return `${sign}${whole.slice(0, exp + 1)}.${digits.slice(exp + 1) || '0'}`;
    }
    return `${sign}0.${'0'.repeat(-exp - 1)}${digits}`;
  }
  const lead = digits.length > 1 ? `${digits[0]}.${digits.slice(1)}` : digits;
  return `${sign}${lead}e${exp < 0 ? '-' : '+'}${String(Math.abs(exp)).padStart(2, '0')}`;
}

function pyRound(x, n = 0) {
  if (!Number.isFinite(x) || Math.abs(x) >= 1e21) return x;
  const [whole, frac] = Math.abs(x).toFixed(100).split('.');
  const keep = frac.slice(0, n);
  const rest = frac.slice(n);
  const last = Number((n ? keep : whole).slice(-1));
  const up = rest[0] > '5' || (rest[0] === '5' && (/[1-9]/.test(rest.slice(1)) || last % 2 === 1));
  const big = (BigInt(whole + keep) + (up ? 1n : 0n)).toString().padStart(n + 1, '0');
  const value = n ? Number(`${big.slice(0, -n)}.${big.slice(-n)}`) : Number(big);
  return x < 0 ? -value : value;
}

function pySum(values) {
  let total = 0;
  let c = 0;
  for (const x of values) {
    const t = total + x;
    if (Math.abs(total) >= Math.abs(x)) c += total - t + x;
    else c += x - t + total;
    total = t;
  }
  if (c && Number.isFinite(c)) total += c;
  return total;
}

function pyStr(value) {
  if (value === null || value === undefined) return 'None';
  if (value === true) return 'True';
  if (value === false) return 'False';
  if (value instanceof PyFloat) return floatRepr(value.value);
  if (typeof value === 'number') return Number.isInteger(value) && Math.abs(value) < 1e21 ? String(value) : floatRepr(value);
  if (typeof value === 'bigint') return value.toString();
  if (typeof value === 'string') return value;
  return pyDumps(value);
}

const isDict = (value) => value !== null && typeof value === 'object' && !Array.isArray(value) && !(value instanceof PyFloat) && !(value instanceof Uint8Array);
const isNumber = (value) => typeof value === 'number' || typeof value === 'bigint' || value instanceof PyFloat;
const isInt = (value) => (typeof value === 'number' && Number.isInteger(value)) || typeof value === 'bigint';

function truthy(value) {
  if (value === null || value === undefined || value === false || value === 0 || value === '' || value === 0n) return false;
  if (value instanceof PyFloat) return value.value !== 0;
  if (Array.isArray(value)) return value.length > 0;
  if (isDict(value)) return Object.keys(value).length > 0;
  return true;
}

function pyParse(text) {
  let at = 0;
  const space = () => {
    while (at < text.length && ' \t\n\r'.includes(text[at])) at += 1;
  };
  const bad = () => fail('ValueError', `Expecting value: char ${at}`);
  const value = () => {
    space();
    const ch = text[at];
    if (ch === '{') {
      at += 1;
      const out = {};
      space();
      if (text[at] === '}') {
        at += 1;
        return out;
      }
      for (;;) {
        space();
        if (text[at] !== '"') bad();
        const key = string();
        space();
        if (text[at] !== ':') bad();
        at += 1;
        const item = value();
        if (key === '__proto__') Object.defineProperty(out, key, { value: item, enumerable: true, writable: true, configurable: true });
        else out[key] = item;
        space();
        if (text[at] === ',') {
          at += 1;
          continue;
        }
        if (text[at] === '}') {
          at += 1;
          return out;
        }
        bad();
      }
    }
    if (ch === '[') {
      at += 1;
      const out = [];
      space();
      if (text[at] === ']') {
        at += 1;
        return out;
      }
      for (;;) {
        out.push(value());
        space();
        if (text[at] === ',') {
          at += 1;
          continue;
        }
        if (text[at] === ']') {
          at += 1;
          return out;
        }
        bad();
      }
    }
    if (ch === '"') return string();
    for (const [word, result] of [['true', true], ['false', false], ['null', null], ['NaN', new PyFloat(NaN)], ['Infinity', new PyFloat(Infinity)], ['-Infinity', new PyFloat(-Infinity)]]) {
      if (text.startsWith(word, at)) {
        at += word.length;
        return result;
      }
    }
    const found = /^-?(?:0|[1-9]\d*)(\.\d+)?([eE][+-]?\d+)?/.exec(text.slice(at, at + 400));
    if (!found) bad();
    at += found[0].length;
    if (found[1] || found[2]) return new PyFloat(Number(found[0]));
    const number = Number(found[0]);
    return Number.isSafeInteger(number) ? number : BigInt(found[0]);
  };
  const string = () => {
    at += 1;
    let out = '';
    for (;;) {
      const ch = text[at];
      if (ch === undefined) bad();
      if (ch === '"') {
        at += 1;
        return out;
      }
      if (ch === '\\') {
        const next = text[at + 1];
        const simple = { '"': '"', '\\': '\\', '/': '/', b: '\b', f: '\f', n: '\n', r: '\r', t: '\t' };
        if (next in simple) {
          out += simple[next];
          at += 2;
          continue;
        }
        if (next === 'u' && /^[0-9a-fA-F]{4}$/.test(text.slice(at + 2, at + 6))) {
          out += String.fromCharCode(parseInt(text.slice(at + 2, at + 6), 16));
          at += 6;
          continue;
        }
        bad();
      }
      if (ch.charCodeAt(0) < 0x20) bad();
      out += ch;
      at += 1;
    }
  };
  const result = value();
  space();
  if (at !== text.length) fail('ValueError', 'Extra data');
  return result;
}

function pyDumps(value, { sort = false, indent = null, compact = false } = {}) {
  const itemSep = indent === null ? (compact ? ',' : ', ') : ',';
  const keySep = compact ? ':' : ': ';
  const step = (item, depth) => {
    if (item === null || item === undefined) return 'null';
    if (item === true) return 'true';
    if (item === false) return 'false';
    if (item instanceof PyFloat) return floatRepr(item.value);
    if (typeof item === 'bigint') return item.toString();
    if (typeof item === 'number') return Number.isInteger(item) && Math.abs(item) < 1e21 ? String(item) : floatRepr(item);
    if (typeof item === 'string') return JSON.stringify(item);
    const open = indent === null ? '' : `\n${' '.repeat(indent * (depth + 1))}`;
    const close = indent === null ? '' : `\n${' '.repeat(indent * depth)}`;
    const joiner = indent === null ? itemSep : `${itemSep}${open}`;
    if (Array.isArray(item)) {
      if (!item.length) return '[]';
      return `[${open}${item.map((entry) => step(entry, depth + 1)).join(joiner)}${close}]`;
    }
    const keys = Object.keys(item);
    if (!keys.length) return '{}';
    const ordered = sort ? sortedStrings(keys) : keys;
    return `{${open}${ordered.map((key) => `${JSON.stringify(key)}${keySep}${step(item[key], depth + 1)}`).join(joiner)}${close}}`;
  };
  return step(value, 0);
}

const dumps = (data) => utf8(pyDumps(data, { indent: 1 }));
const canonical = (event) => pyDumps(event, { sort: true, compact: true });

const K256 = new Uint32Array([
  0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe,
  0x9bdc06a7, 0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7,
  0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85, 0xa2bfe8a1, 0xa81a664b,
  0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
  0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
]);

function padded(bytes) {
  const length = bytes.length;
  const size = Math.ceil((length + 9) / 64) * 64;
  const buffer = new Uint8Array(size);
  buffer.set(bytes);
  buffer[length] = 0x80;
  const view = new DataView(buffer.buffer);
  view.setUint32(size - 8, Math.floor(length / 0x20000000));
  view.setUint32(size - 4, (length * 8) >>> 0);
  return view;
}

const hex = (words) => Array.from(words, (word) => word.toString(16).padStart(8, '0')).join('');
const rotr = (x, n) => (x >>> n) | (x << (32 - n));
const rotl = (x, n) => (x << n) | (x >>> (32 - n));

function sha256(data) {
  const view = padded(toBytes(data));
  const h = new Uint32Array([0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19]);
  const w = new Uint32Array(64);
  for (let offset = 0; offset < view.byteLength; offset += 64) {
    for (let i = 0; i < 16; i += 1) w[i] = view.getUint32(offset + i * 4);
    for (let i = 16; i < 64; i += 1) {
      const s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >>> 3);
      const s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >>> 10);
      w[i] = (w[i - 16] + s0 + w[i - 7] + s1) | 0;
    }
    let [a, b, c, d, e, f, g, k] = h;
    for (let i = 0; i < 64; i += 1) {
      const t1 = (k + (rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25)) + ((e & f) ^ (~e & g)) + K256[i] + w[i]) | 0;
      const t2 = ((rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c))) | 0;
      k = g;
      g = f;
      f = e;
      e = (d + t1) | 0;
      d = c;
      c = b;
      b = a;
      a = (t1 + t2) | 0;
    }
    [a, b, c, d, e, f, g, k].forEach((value, i) => {
      h[i] += value;
    });
  }
  return hex(h);
}

function sha1(data) {
  const view = padded(toBytes(data));
  const h = new Uint32Array([0x67452301, 0xefcdab89, 0x98badcfe, 0x10325476, 0xc3d2e1f0]);
  const w = new Uint32Array(80);
  for (let offset = 0; offset < view.byteLength; offset += 64) {
    for (let i = 0; i < 16; i += 1) w[i] = view.getUint32(offset + i * 4);
    for (let i = 16; i < 80; i += 1) w[i] = rotl(w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16], 1);
    let [a, b, c, d, e] = h;
    for (let i = 0; i < 80; i += 1) {
      const [f, k] = i < 20 ? [(b & c) | (~b & d), 0x5a827999] : i < 40 ? [b ^ c ^ d, 0x6ed9eba1] : i < 60 ? [(b & c) | (b & d) | (c & d), 0x8f1bbcdc] : [b ^ c ^ d, 0xca62c1d6];
      const t = (rotl(a, 5) + f + e + k + w[i]) | 0;
      e = d;
      d = c;
      c = rotl(b, 30);
      b = a;
      a = t;
    }
    [a, b, c, d, e].forEach((value, i) => {
      h[i] += value;
    });
  }
  return hex(h);
}

const CRC_TABLE = Array.from({ length: 256 }, (_, n) => {
  let c = n;
  for (let k = 0; k < 8; k += 1) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

function crcUnits(text) {
  let c = 0xffffffff;
  for (let i = 0; i < text.length; i += 1) {
    const unit = text.charCodeAt(i);
    c = CRC_TABLE[(c ^ (unit & 0xff)) & 0xff] ^ (c >>> 8);
    c = CRC_TABLE[(c ^ (unit >>> 8)) & 0xff] ^ (c >>> 8);
  }
  return (c ^ 0xffffffff) >>> 0;
}

function fromBase64(data, strict = false) {
  const text = String(data ?? '');
  const clean = text.replace(/[^A-Za-z0-9+/=]/g, '');
  if (strict && clean !== text) fail('ValueError', 'Invalid base64');
  const body = clean.replace(/=+$/, '');
  if (body.length % 4 === 1) fail('ValueError', 'Incorrect padding');
  const binary = atob(body + '='.repeat((4 - (body.length % 4)) % 4));
  return Uint8Array.from(binary, (ch) => ch.charCodeAt(0));
}

function toBase64(bytes) {
  let out = '';
  for (let i = 0; i < bytes.length; i += 0x8000) out += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(out);
}

function norm(path) {
  const out = [];
  for (const part of String(path).replaceAll('\\', '/').split('/')) {
    if (!part || part === '.') continue;
    if (part === '..') out.pop();
    else out.push(part);
  }
  return `/${out.join('/')}`;
}

const parts = (path) => norm(path).split('/').filter(Boolean);
const dirname = (path) => {
  const clean = norm(path);
  const at = clean.lastIndexOf('/');
  return at <= 0 ? '/' : clean.slice(0, at);
};
const basename = (path) => {
  const clean = norm(path);
  return clean.slice(clean.lastIndexOf('/') + 1);
};
const join = (...items) => norm(items.join('/'));
const suffixOf = (path) => {
  const name = basename(path);
  const at = name.lastIndexOf('.');
  return at > 0 && at < name.length - 1 ? name.slice(at) : '';
};
const stemOf = (path) => {
  const name = basename(path);
  const suffix = suffixOf(name);
  return suffix ? name.slice(0, -suffix.length) : name;
};
const withName = (path, name) => join(dirname(path), name);
const withSuffix = (path, suffix) => join(dirname(path), `${stemOf(path)}${suffix}`);
const under = (base, path) => norm(path).startsWith(`${norm(base) === '/' ? '' : norm(base)}/`) && norm(path) !== norm(base);
const sameFile = (a, b) => norm(a) === norm(b);
const isEssayPath = (path) => suffixOf(path).toLowerCase() === '.txt';
const isBundle = (path) => EXTENSIONS.includes(suffixOf(path).toLowerCase());
const mimeOf = (path) => MIME[suffixOf(path).toLowerCase()] || 'application/octet-stream';
const ancestors = (path) => {
  const out = [];
  let here = norm(path);
  while (here !== '/') {
    here = dirname(here);
    out.push(here);
  }
  return out;
};

function pyQuote(text) {
  return encodeURIComponent(text).replace(/[!'()*]/g, (ch) => `%${ch.charCodeAt(0).toString(16).toUpperCase()}`).replace(/%2F/g, '/');
}

const pad = (value, size = 2) => String(value).padStart(size, '0');
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

class KeyedStore {
  constructor(table, clock = () => Date.now()) {
    this.table = table;
    this.clock = clock;
    this.last = 0;
    this.kind = table.kind;
    this.index = null;
    this.loading = null;
    this.turn = 0;
    this.blobs = new Map();
    this.channel = typeof BroadcastChannel !== 'undefined' && table.kind !== 'memory' ? new BroadcastChannel(`manicule-${table.kind}`) : null;
    if (this.channel) {
      this.channel.onmessage = () => this.again();
    }
  }
  again() {
    this.turn += 1;
    this.index = null;
    this.loading = null;
    this.blobs.clear();
  }
  keepBlob(path, bytes) {
    this.blobs.delete(path);
    if (bytes.length > 4000000) return;
    this.blobs.set(path, bytes);
    while (this.blobs.size > 24) this.blobs.delete(this.blobs.keys().next().value);
  }
  async blob(node) {
    if (this.blobs.has(node.path)) return this.blobs.get(node.path);
    const turn = this.turn;
    const data = (await this.table.data(node.path)) || (node.size ? null : new Uint8Array());
    if (data && data.length === node.size && this.turn === turn) this.keepBlob(node.path, data);
    return data;
  }
  now() {
    this.last = Math.max(this.clock(), this.last + 0.001);
    return this.last;
  }
  async ready() {
    if (this.index) return this.index;
    if (!this.loading) {
      const turn = this.turn;
      const loading = this.table.load().then((nodes) => {
        const meta = new Map([['/', { path: '/', dir: true, size: 0, mtime: 0 }]]);
        const kids = new Map([['/', new Set()]]);
        for (const node of nodes) meta.set(node.path, node);
        for (const node of nodes) {
          if (node.dir && !kids.has(node.path)) kids.set(node.path, new Set());
          const parent = dirname(node.path);
          if (!kids.has(parent)) kids.set(parent, new Set());
          kids.get(parent).add(node.path);
        }
        const index = { meta, kids };
        if (this.turn === turn) this.index = index;
        return index;
      });
      this.loading = loading;
      const over = () => {
        if (this.loading === loading) this.loading = null;
      };
      loading.then(over, over);
    }
    return this.loading;
  }
  remember(index, node) {
    index.meta.set(node.path, node);
    if (node.dir && !index.kids.has(node.path)) index.kids.set(node.path, new Set());
    const parent = dirname(node.path);
    if (!index.kids.has(parent)) index.kids.set(parent, new Set());
    index.kids.get(parent).add(node.path);
  }
  forget(index, path) {
    index.meta.delete(path);
    index.kids.delete(path);
    const parent = index.kids.get(dirname(path));
    if (parent) parent.delete(path);
  }
  tree(index, path) {
    const out = [];
    const visit = (at) => {
      const node = index.meta.get(at);
      if (!node) return;
      out.push(node);
      if (node.dir) for (const kid of [...(index.kids.get(at) || [])].sort()) visit(kid);
    };
    visit(path);
    return out;
  }
  landed(index, nodes, gone = []) {
    if (this.index !== index) this.again();
    else {
      gone.forEach((path) => this.forget(index, path));
      nodes.forEach((node) => this.remember(index, node));
    }
    if (this.channel) this.channel.postMessage(1);
  }
  async node(path) {
    return (await this.ready()).meta.get(norm(path)) || null;
  }
  async stat(path) {
    const node = await this.node(path);
    return node ? { dir: Boolean(node.dir), size: node.dir ? 0 : node.size, mtime: node.mtime } : null;
  }
  async read(path) {
    for (let attempt = 0; ; attempt += 1) {
      const node = await this.node(path);
      if (!node || node.dir) return null;
      const data = await this.blob(node);
      if (attempt > 1 || (data && data.length === node.size)) return data && data.slice();
      this.again();
    }
  }
  async slice(path, start, end) {
    const data = await this.read(path);
    return data ? data.slice(start, end) : null;
  }
  async folders(index, path) {
    const made = [];
    let at = '';
    for (const part of parts(path)) {
      at += `/${part}`;
      const node = index.meta.get(at);
      if (node && !node.dir) fail('FileExistsError', `File exists: ${at}`);
      if (!node) made.push({ path: at, dir: true, size: 0, mtime: this.now() });
    }
    return made;
  }
  async mkdir(path) {
    const index = await this.ready();
    const made = await this.folders(index, norm(path));
    if (!made.length) return;
    await this.table.commit(made, [], []);
    this.landed(index, made);
  }
  async write(path, data, when = 0) {
    const clean = norm(path);
    const index = await this.ready();
    const existing = index.meta.get(clean);
    if (existing && existing.dir) fail('IsADirectoryError', `Is a directory: ${clean}`);
    const bytes = toBytes(data).slice();
    const node = { path: clean, dir: false, size: bytes.length, mtime: when || this.now() };
    const made = await this.folders(index, dirname(clean));
    await this.table.commit([...made, node], [[clean, bytes]], []);
    this.landed(index, [...made, node]);
    this.keepBlob(clean, bytes);
  }
  async append(path, data) {
    const old = (await this.read(path)) || new Uint8Array();
    const add = toBytes(data);
    const out = new Uint8Array(old.length + add.length);
    out.set(old);
    out.set(add, old.length);
    await this.write(path, out);
  }
  async truncate(path, size) {
    const old = (await this.read(path)) || new Uint8Array();
    await this.write(path, old.slice(0, size));
  }
  async list(path) {
    const index = await this.ready();
    const clean = norm(path);
    const node = index.meta.get(clean);
    if (!node || !node.dir) return null;
    return [...(index.kids.get(clean) || [])].map((kid) => index.meta.get(kid)).filter(Boolean).map((item) => ({ name: basename(item.path), dir: Boolean(item.dir), size: item.dir ? 0 : item.size, mtime: item.mtime }));
  }
  async remove(path) {
    const clean = norm(path);
    if (clean === '/') return;
    const index = await this.ready();
    const nodes = this.tree(index, clean);
    if (!nodes.length) return;
    await this.table.commit([], [], nodes.map((node) => node.path));
    nodes.forEach((node) => this.blobs.delete(node.path));
    this.landed(index, [], nodes.map((node) => node.path).reverse());
  }
  async transfer(from, to, keep, keepTime) {
    const source = norm(from);
    const target = norm(to);
    const index = await this.ready();
    if (!index.meta.get(source)) fail('FileNotFoundError', `No such file or directory: ${source}`);
    if (index.meta.get(target)) fail('FileExistsError', `File exists: ${target}`);
    if (under(source, target)) fail('OSError', 'Cannot move a folder into itself');
    const nodes = this.tree(index, source);
    const made = await this.folders(index, dirname(target));
    const fresh = nodes.map((node) => ({ ...node, path: target + node.path.slice(source.length), mtime: keepTime ? node.mtime : this.now() }));
    const blobs = [];
    for (const node of nodes) if (!node.dir) blobs.push([target + node.path.slice(source.length), await this.read(node.path)]);
    if (blobs.some(([, bytes]) => !bytes)) fail('FileNotFoundError', `No such file or directory: ${source}`);
    await this.table.commit([...made, ...fresh], blobs, keep ? [] : nodes.map((node) => node.path));
    if (!keep) nodes.forEach((node) => this.blobs.delete(node.path));
    this.landed(index, [...made, ...fresh], keep ? [] : nodes.map((node) => node.path).reverse());
  }
  move(from, to) {
    return this.transfer(from, to, false, true);
  }
  copy(from, to, keepTime = false) {
    return this.transfer(from, to, true, keepTime);
  }
}

function memoryTable() {
  const meta = new Map();
  const blobs = new Map();
  return {
    kind: 'memory',
    load: async () => [...meta.values()].map((node) => ({ ...node })),
    data: async (path) => blobs.get(path) || null,
    commit: async (nodes, data, gone) => {
      for (const path of gone) {
        meta.delete(path);
        blobs.delete(path);
      }
      for (const node of nodes) meta.set(node.path, { ...node });
      for (const [path, bytes] of data) blobs.set(path, bytes);
    },
  };
}

const LOST_LINK = /connection|closing|closed|lost|not open/i;

function dataLink(name, build) {
  let opened = null;
  const open = () => {
    if (opened) return opened;
    const trying = new Promise((resolve, reject) => {
      const request = indexedDB.open(name, 1);
      request.onupgradeneeded = () => build(request.result);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
    const over = () => {
      if (opened === trying) opened = null;
    };
    trying.then((db) => {
      db.onclose = over;
      db.onversionchange = () => {
        db.close();
        over();
      };
    }, over);
    opened = trying;
    return trying;
  };
  const once = (db, stores, mode, action, options) => new Promise((resolve, reject) => {
    const tx = db.transaction(stores, mode, options);
    const request = action(...[].concat(stores).map((store) => tx.objectStore(store)));
    tx.oncomplete = () => resolve(request ? request.result ?? null : null);
    tx.onerror = () => reject(tx.error);
    tx.onabort = () => reject(tx.error);
  });
  return async (stores, mode, action, options) => {
    for (let attempt = 0; ; attempt += 1) {
      const trying = open();
      try {
        return await once(await trying, stores, mode, action, options);
      } catch (error) {
        if (attempt > 1 || !(['InvalidStateError', 'UnknownError'].includes(error?.name) || LOST_LINK.test(error?.message || ''))) throw error;
        if (opened === trying) opened = null;
        trying.then((db) => db.close()).catch(() => null);
      }
    }
  };
}

function idbTable(name = 'manicule-files') {
  const link = dataLink(name, (db) => {
    db.createObjectStore('meta', { keyPath: 'path' });
    db.createObjectStore('data');
  });
  const run = (mode, action) => link(['meta', 'data'], mode, action, { durability: 'strict' });
  return {
    kind: 'indexeddb',
    load: () => run('readonly', (meta) => meta.getAll()),
    data: (path) => run('readonly', (meta, data) => data.get(path)),
    commit: (nodes, blobs, gone) =>
      run('readwrite', (meta, data) => {
        for (const path of gone) {
          meta.delete(path);
          data.delete(path);
        }
        for (const node of nodes) meta.put(node);
        for (const [path, bytes] of blobs) data.put(bytes, path);
        return null;
      }),
  };
}

const shut = (error) => ['NotAllowedError', 'SecurityError'].includes(error?.name);

async function bytesOf(handle, ...cut) {
  for (let attempt = 0; ; attempt += 1) {
    try {
      const file = await handle.getFile();
      return new Uint8Array(await (cut.length ? file.slice(...cut) : file).arrayBuffer());
    } catch (error) {
      if (error?.name !== 'NotReadableError' || attempt > 3) throw error;
      await new Promise((resolve) => setTimeout(resolve, 40 * 2 ** attempt));
    }
  }
}

class OpfsStore {
  constructor(root, alone = false) {
    this.root = root;
    this.kind = 'opfs';
    this.cache = new Map();
    this.channel = !alone && typeof BroadcastChannel !== 'undefined' ? new BroadcastChannel('manicule-opfs') : null;
    if (this.channel) {
      this.channel.onmessage = () => this.cache.clear();
    }
  }
  drop(path) {
    const clean = norm(path);
    for (const key of [...this.cache.keys()]) if (key === clean || under(clean, key)) this.cache.delete(key);
    if (this.channel) this.channel.postMessage(clean);
  }
  async folder(path, create = false) {
    let here = this.root;
    let at = '';
    for (const part of parts(path)) {
      at += `/${part}`;
      if (this.cache.has(at)) {
        here = this.cache.get(at);
        continue;
      }
      try {
        here = await here.getDirectoryHandle(part, { create });
      } catch (error) {
        if (error.name === 'TypeMismatchError') fail('FileExistsError', `File exists: ${path}`);
        if (create || shut(error)) throw error;
        return null;
      }
      this.cache.set(at, here);
    }
    return here;
  }
  async entry(path) {
    const clean = norm(path);
    if (clean === '/') return { kind: 'directory', handle: this.root };
    const parent = await this.folder(dirname(clean));
    if (!parent) return null;
    const name = basename(clean);
    try {
      return { kind: 'file', handle: await parent.getFileHandle(name) };
    } catch (error) {
      if (shut(error)) throw error;
      try {
        return { kind: 'directory', handle: await parent.getDirectoryHandle(name) };
      } catch (inner) {
        if (shut(inner)) throw inner;
        return null;
      }
    }
  }
  async stat(path) {
    const found = await this.entry(path);
    if (!found) return null;
    if (found.kind === 'directory') return { dir: true, size: 0, mtime: 0 };
    const file = await found.handle.getFile();
    return { dir: false, size: file.size, mtime: file.lastModified };
  }
  async read(path) {
    const found = await this.entry(path);
    if (!found || found.kind !== 'file') return null;
    return bytesOf(found.handle);
  }
  async slice(path, start, end) {
    const found = await this.entry(path);
    if (!found || found.kind !== 'file') return null;
    return bytesOf(found.handle, start, end);
  }
  async mkdir(path) {
    await this.folder(path, true);
  }
  async change(path, options, act) {
    const clean = norm(path);
    const name = basename(clean);
    const parent = await this.folder(dirname(clean), true);
    let fresh = false;
    let handle = null;
    try {
      handle = await parent.getFileHandle(name).catch((error) => {
        if (error?.name !== 'NotFoundError') throw error;
        fresh = true;
        return parent.getFileHandle(name, { create: true });
      });
    } catch (error) {
      if (error.name === 'TypeMismatchError') fail('IsADirectoryError', `Is a directory: ${clean}`);
      throw error;
    }
    let writer = null;
    try {
      writer = await handle.createWritable(options);
      await act(writer, handle);
      await writer.close();
    } catch (error) {
      if (writer) await writer.abort().catch(() => null);
      if (fresh) await parent.removeEntry(name).catch(() => null);
      throw error;
    }
  }
  write(path, data) {
    return this.change(path, undefined, (writer) => writer.write(toBytes(data)));
  }
  append(path, data) {
    return this.change(path, { keepExistingData: true }, async (writer, handle) => writer.write({ type: 'write', position: (await handle.getFile()).size, data: toBytes(data) }));
  }
  truncate(path, size) {
    return this.change(path, { keepExistingData: true }, (writer) => writer.truncate(size));
  }
  async list(path) {
    const found = await this.entry(path);
    if (!found || found.kind !== 'directory') return null;
    const out = [];
    for await (const [name, handle] of found.handle.entries()) {
      if (handle.kind !== 'file') {
        out.push({ name, dir: true, size: 0, mtime: 0 });
        continue;
      }
      try {
        const file = await handle.getFile();
        out.push({ name, dir: false, size: file.size, mtime: file.lastModified });
      } catch (error) {
        if (error?.name !== 'NotFoundError') throw error;
      }
    }
    return out;
  }
  async remove(path) {
    const clean = norm(path);
    if (clean === '/') return;
    const parent = await this.folder(dirname(clean));
    if (!parent) return;
    this.drop(clean);
    try {
      await parent.removeEntry(basename(clean), { recursive: true });
    } catch (error) {
      if (error.name !== 'NotFoundError') throw error;
    }
  }
  async copy(from, to) {
    const source = norm(from);
    const target = norm(to);
    const found = await this.entry(source);
    if (!found) fail('FileNotFoundError', `No such file or directory: ${source}`);
    if (await this.entry(target)) fail('FileExistsError', `File exists: ${target}`);
    if (found.kind === 'file') return this.write(target, await this.read(source));
    await this.mkdir(target);
    for (const item of await this.list(source)) await this.copy(join(source, item.name), join(target, item.name));
  }
  async move(from, to) {
    const source = norm(from);
    const target = norm(to);
    const found = await this.entry(source);
    if (!found) fail('FileNotFoundError', `No such file or directory: ${source}`);
    if (await this.entry(target)) fail('FileExistsError', `File exists: ${target}`);
    if (under(source, target)) fail('OSError', 'Cannot move a folder into itself');
    if (found.kind === 'file' && typeof found.handle.move === 'function') {
      try {
        await found.handle.move(await this.folder(dirname(target), true), basename(target));
        return;
      } catch (error) {}
    }
    await this.copy(source, target);
    await this.remove(source);
  }
}

class LinkedStore {
  constructor(base) {
    this.base = base;
    this.kind = base.kind;
    this.links = new Map();
  }
  link(at, handle, name) {
    this.links.set(norm(at), { store: new OpfsStore(handle), handle, name, ok: false });
  }
  mount(at, cloud, name, ready) {
    this.links.set(norm(at), { store: cloudGuard(cloud), handle: null, name, ok: false, cloud, ready });
  }
  unlink(at) {
    this.links.delete(norm(at));
  }
  top(path) {
    const clean = norm(path);
    for (const at of this.links.keys()) if (clean === at || under(at, clean)) return at;
    return '';
  }
  async allow(link) {
    if (link.cloud) return link.ready();
    if (link.ok) return true;
    const handle = link.handle;
    if (typeof handle.queryPermission !== 'function') {
      link.ok = true;
      return true;
    }
    let state = 'prompt';
    try {
      state = await handle.queryPermission({ mode: 'readwrite' });
    } catch (error) {}
    const active = globalThis.navigator?.userActivation ? globalThis.navigator.userActivation.isActive : true;
    if (state === 'prompt' && active && typeof handle.requestPermission === 'function') {
      try {
        state = await handle.requestPermission({ mode: 'readwrite' });
      } catch (error) {}
    }
    link.ok = state === 'granted';
    return link.ok;
  }
  async route(path, quiet = false) {
    const clean = norm(path);
    const at = this.top(clean);
    if (!at) return [this.base, clean];
    const link = this.links.get(at);
    if (!(await this.allow(link))) {
      if (quiet) return [null, clean];
      if (link.cloud) fail('OSError', `Reconnect ${link.name}`);
      fail('PermissionError', `No access to ${link.name}`);
    }
    return [link.store, clean === at ? '/' : clean.slice(at.length)];
  }
  async use(path, quiet, run) {
    const [store, rel] = await this.route(path, quiet);
    if (!store) return null;
    try {
      return await run(store, rel);
    } catch (error) {
      const link = this.links.get(this.top(path));
      if (!link || link.cloud || !shut(error)) throw error;
      link.ok = false;
      const [again, same] = await this.route(path, quiet);
      return again ? run(again, same) : null;
    }
  }
  stat(path) {
    return this.use(path, true, (store, rel) => store.stat(rel));
  }
  read(path) {
    return this.use(path, true, (store, rel) => store.read(rel));
  }
  slice(path, start, end) {
    return this.use(path, true, (store, rel) => store.slice(rel, start, end));
  }
  list(path) {
    return this.use(path, true, (store, rel) => store.list(rel));
  }
  mkdir(path) {
    return this.use(path, false, (store, rel) => store.mkdir(rel));
  }
  write(path, data, when) {
    return this.use(path, false, (store, rel) => store.write(rel, data, when));
  }
  append(path, data) {
    return this.use(path, false, (store, rel) => store.append(rel, data));
  }
  truncate(path, size) {
    return this.use(path, false, (store, rel) => store.truncate(rel, size));
  }
  remove(path) {
    return this.use(path, false, (store, rel) => (store !== this.base && rel === '/' ? undefined : store.remove(rel)));
  }
  async cross(source, from, target, to) {
    const found = await source.stat(from);
    if (!found) fail('FileNotFoundError', `No such file or directory: ${from}`);
    if (await target.stat(to)) fail('FileExistsError', `File exists: ${to}`);
    if (!found.dir) return target.write(to, await source.read(from));
    await target.mkdir(to);
    for (const item of (await source.list(from)) || []) await this.cross(source, join(from, item.name), target, join(to, item.name));
  }
  async copy(from, to, keepTime = false) {
    const [source, a] = await this.route(from);
    const [target, b] = await this.route(to);
    if (source === target) return source.copy(a, b, keepTime);
    await this.cross(source, a, target, b);
  }
  async move(from, to) {
    const [source, a] = await this.route(from);
    const [target, b] = await this.route(to);
    if (source === target) return source.move(a, b);
    if (under(norm(from), norm(to))) fail('OSError', 'Cannot move a folder into itself');
    try {
      await this.cross(source, a, target, b);
    } catch (error) {
      await target.remove(b);
      throw error;
    }
    await source.remove(a);
  }
}

function cloudGuard(cloud) {
  const wrap = (name) => async (...args) => {
    try {
      return await cloud[name](...args);
    } catch (error) {
      if (error instanceof CloudGone) fail('OSError', `Reconnect ${CLOUD_NAMES[error.kind]}`);
      if (error instanceof CloudDown) fail('OSError', `Could not reach ${CLOUD_NAMES[cloud.cloud]}`);
      if (error instanceof PyErr) throw error;
      if (['FileNotFoundError', 'FileExistsError', 'IsADirectoryError', 'OSError'].includes(error?.name)) fail(error.name, error.message);
      if (error?.name === 'CloudClash') fail('FileExistsError', error.message);
      throw error;
    }
  };
  const guarded = { kind: 'cloud', cloud };
  for (const name of ['stat', 'read', 'slice', 'list', 'mkdir', 'write', 'append', 'truncate', 'remove', 'copy', 'move']) guarded[name] = wrap(name);
  return guarded;
}

function linksTable() {
  if (typeof indexedDB === 'undefined') return null;
  const link = dataLink('manicule-links', (db) => db.createObjectStore('links', { keyPath: 'at' }));
  const run = (mode, action) => link('links', mode, action);
  return {
    all: () => run('readonly', (links) => links.getAll()),
    put: (row) => run('readwrite', (links) => links.put(row)),
    drop: (at) => run('readwrite', (links) => links.delete(at)),
  };
}

const KEPT_IN = 'manicule.store';

function keptIn(kind) {
  try {
    if (kind) localStorage.setItem(KEPT_IN, kind);
    return localStorage.getItem(KEPT_IN) || '';
  } catch (error) {
    return '';
  }
}

async function ownFolder() {
  for (let attempt = 0; ; attempt += 1) {
    try {
      return await (await navigator.storage.getDirectory()).getDirectoryHandle('manicule', { create: true });
    } catch (error) {
      if (attempt > 1 || shut(error)) throw error;
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
  }
}

async function takesWriting(root) {
  const probe = await root.getFileHandle('.probe', { create: true });
  if (typeof probe.createWritable !== 'function') return false;
  const writer = await probe.createWritable();
  await writer.write(new Uint8Array([1]));
  await writer.close();
  return true;
}

async function holdsWork(root) {
  try {
    for await (const name of (await root.getDirectoryHandle(ROOT.slice(1))).keys()) if (name) return true;
  } catch (error) {}
  return false;
}

async function olderTable() {
  if (typeof indexedDB === 'undefined') return null;
  try {
    if (typeof indexedDB.databases === 'function' && !(await indexedDB.databases()).some((item) => item.name === 'manicule-files')) return null;
    const table = idbTable();
    return (await table.load()).some((node) => !node.dir && under(ROOT, node.path)) ? table : null;
  } catch (error) {
    return null;
  }
}

export async function openStore(prefer) {
  const nav = globalThis.navigator;
  if (prefer === 'memory' || (!nav?.storage?.getDirectory && typeof indexedDB === 'undefined')) return new KeyedStore(memoryTable());
  let closed = false;
  if (prefer !== 'indexeddb' && nav?.storage?.getDirectory) {
    let root = null;
    try {
      root = await ownFolder();
    } catch (error) {
      if (keptIn() === 'opfs') throw new Error('Your documents could not be opened. Close other Manicule tabs and try again.');
      closed = true;
    }
    if (root) {
      const works = await takesWriting(root).catch(() => null);
      root.removeEntry('.probe').catch(() => null);
      const used = works !== false && (await holdsWork(root));
      const older = await olderTable();
      if (used || (works && !older)) {
        const store = new OpfsStore(root);
        if (older) store.older = older;
        keptIn('opfs');
        return store;
      }
    }
  }
  if (typeof indexedDB !== 'undefined') {
    const store = new KeyedStore(idbTable());
    store.closed = closed;
    keptIn('indexeddb');
    return store;
  }
  return new KeyedStore(memoryTable());
}

class Matcher {
  constructor(a, b) {
    this.a = a;
    this.b = b;
    this.b2j = new Map();
    b.forEach((item, j) => {
      if (!this.b2j.has(item)) this.b2j.set(item, []);
      this.b2j.get(item).push(j);
    });
  }
  longest(alo, ahi, blo, bhi) {
    const { a, b } = this;
    let besti = alo;
    let bestj = blo;
    let bestsize = 0;
    let j2len = new Map();
    for (let i = alo; i < ahi; i += 1) {
      const next = new Map();
      for (const j of this.b2j.get(a[i]) || []) {
        if (j < blo) continue;
        if (j >= bhi) break;
        const k = (j2len.get(j - 1) || 0) + 1;
        next.set(j, k);
        if (k > bestsize) {
          besti = i - k + 1;
          bestj = j - k + 1;
          bestsize = k;
        }
      }
      j2len = next;
    }
    while (besti > alo && bestj > blo && a[besti - 1] === b[bestj - 1]) {
      besti -= 1;
      bestj -= 1;
      bestsize += 1;
    }
    while (besti + bestsize < ahi && bestj + bestsize < bhi && a[besti + bestsize] === b[bestj + bestsize]) bestsize += 1;
    return [besti, bestj, bestsize];
  }
  blocks() {
    const queue = [[0, this.a.length, 0, this.b.length]];
    const found = [];
    while (queue.length) {
      const [alo, ahi, blo, bhi] = queue.pop();
      const [i, j, k] = this.longest(alo, ahi, blo, bhi);
      if (!k) continue;
      found.push([i, j, k]);
      if (alo < i && blo < j) queue.push([alo, i, blo, j]);
      if (i + k < ahi && j + k < bhi) queue.push([i + k, ahi, j + k, bhi]);
    }
    found.sort((x, y) => x[0] - y[0] || x[1] - y[1] || x[2] - y[2]);
    const out = [];
    let [i1, j1, k1] = [0, 0, 0];
    for (const [i2, j2, k2] of found) {
      if (i1 + k1 === i2 && j1 + k1 === j2) k1 += k2;
      else {
        if (k1) out.push([i1, j1, k1]);
        [i1, j1, k1] = [i2, j2, k2];
      }
    }
    if (k1) out.push([i1, j1, k1]);
    out.push([this.a.length, this.b.length, 0]);
    return out;
  }
  opcodes() {
    let i = 0;
    let j = 0;
    const out = [];
    for (const [ai, bj, size] of this.blocks()) {
      const tag = i < ai && j < bj ? 'replace' : i < ai ? 'delete' : j < bj ? 'insert' : '';
      if (tag) out.push([tag, i, ai, j, bj]);
      i = ai + size;
      j = bj + size;
      if (size) out.push(['equal', ai, i, bj, j]);
    }
    return out;
  }
}

const ESCAPED = py(String.raw`\\([\\` + '`' + String.raw`*_$#\[\]{}()|~@<>!+.\p{Nd}\-])`, 'g');
const CODE = /(`+)([\s\S]+?)(?<!`)\1(?!`)/gu;
const DISPLAY_MATH = /\$\$([\s\S]+?)\$\$/gu;
const INLINE_MATH = py(String.raw`\$(?=[^\s$])((?:\\.|[^$\\])+?)(?<=[^\s\\])\$(?!\d)`, 'g');
const LINKED = py(String.raw`\[([^\[\]]*)\]\(\s*((?:\([^()\s]*\)|[^)\s])+)(?:\s+(?:"[^"]*"|'[^']*'))?\s*\)`, 'g');
const AUTOLINK = py(String.raw`(?<!\]\()<(https?://[^\s<>\x00]+)>`, 'g');
const STYLED = /\[([^\[\]]*)\]\{[^{}]*\}/gu;
const TRAILING_ATTRS = py(String.raw`\s+\{[^{}]*\}\s*$`);
const EMPHASIS = [
  py(String.raw`\*\*\*(?=\S)(.+?)(?<=\S)\*\*\*`, 'g'),
  py(String.raw`\*\*(?=\S)(.+?)(?<=\S)\*\*`, 'g'),
  py(String.raw`(?<![\w*])\*(?=[^\s*])(.+?)(?<=[^\s*])\*(?![\w*])`, 'g'),
  py(String.raw`(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)`, 'g'),
  py(String.raw`(?<!\w)_(?=[^\s_])(.+?)(?<=[^\s_])_(?!\w)`, 'g'),
];
const HELD = /\x00(\d+)\x00/g;
const NOTE_REF = py(String.raw`(?<!\\)\[\^([\w-]+)\]`, 'g');
const NOT_KIND = '(?!(?:fig|tbl|eq|code|sec|def|thm|lem|prop|cor|ex|rem):)';
const CITE_SOURCE = String.raw`\[((?:-?@` + NOT_KIND + String.raw`[A-Za-z][\w:.-]*)(?:\s*,\s*[^\];@]+?)?(?:\s*;\s*-?@[A-Za-z][\w:.-]*(?:\s*,\s*[^\];@]+?)?)*)\]`;
const CITE_GAP = py(String.raw`\s*` + CITE_SOURCE, 'g');
const FORM_CITE = py(String.raw`(\s*)` + CITE_SOURCE + String.raw`\{((?:\s*(?:sentence|full|title|link|by|adapted|data|courtesy|photo|unlisted|prefix="[^"{}\n\x00]*"))+\s*)\}`, 'g');
const REF = py(String.raw`@(code|cor|def|eq|ex|fig|lem|prop|rem|sec|tbl|thm)[:]([A-Za-z][\w-]*)`, 'g');
const NARRATIVE = py(String.raw`(?<![\w@/.])(@` + NOT_KIND + String.raw`[A-Za-z][A-Za-z0-9_-]*\d[A-Za-z0-9_-]*)(?: ?\[([^\]@;\x00]+)\](?![({]))?`, 'g');
const PLACEHOLDER_TITLE = /\b(copy your|your|here|titre de votre)\b|^title of the\b/i;
const UNTITLED = /^untitled document(?: \d+)?$/i;
const RESERVED_TITLE = /^(?:con|prn|aux|nul|com\d|lpt\d)$/i;

function noteEnd(text, start) {
  let depth = 0;
  for (let k = start; k < text.length; k += 1) {
    if (text[k] === '[') depth += 1;
    else if (text[k] === ']') {
      depth -= 1;
      if (depth === 0) return k;
    }
  }
  return -1;
}

function withoutNotes(text) {
  const out = [];
  let at = 0;
  for (;;) {
    const start = text.indexOf('^[', at);
    if (start < 0) break;
    const end = noteEnd(text, start + 1);
    if (end < 0 || (start && text[start - 1] === '\\')) {
      out.push(text.slice(at, start + 2));
      at = start + 2;
      continue;
    }
    out.push(text.slice(at, start).replace(new RegExp(`[${SP}]+$`, 'u'), ''));
    at = end + 1;
  }
  out.push(text.slice(at));
  return out.join('').replace(NOTE_REF, '');
}

function citeName(key, names) {
  if (key in names) return names[key];
  const found = /^([A-Za-z]+?)[-_]?(\d{4}[a-z]?)$/.exec(key);
  return found ? `${found[1][0].toUpperCase()}${found[1].slice(1).toLowerCase()} (${found[2]})` : key;
}

function proseCite(gap, inside, form, names) {
  const words = new Set(form.replace(/"[^"]*"/g, '').match(/[a-z]+/g) || []);
  const kind = ['full', 'title', 'by', 'adapted', 'data', 'courtesy', 'photo', 'sentence'].find((name) => words.has(name));
  const keys = [...inside.matchAll(py(String.raw`-?@([A-Za-z][\w:.-]*)`, 'g'))].map((found) => found[1]);
  if (kind === 'sentence') return gap + keys.map((key) => citeName(key, names)).join(' and ');
  if (kind === 'title' && keys.every((key) => `title:${key}` in names)) return gap + keys.map((key) => names[`title:${key}`]).join('; ');
  return '';
}

function unref(text, names) {
  return text
    .replace(FORM_CITE, (match, gap, inside, form) => proseCite(gap, inside, form, names))
    .replace(CITE_GAP, '')
    .replace(REF, (match, kind, name) => names[`${kind}:${name}`] ?? '')
    .replace(NARRATIVE, (match, key, note) => citeName(key.slice(1), names) + (note ? `, ${pyStrip(note)}` : ''));
}

const texText = (tex) => (typeof globalThis.mathTex === 'function' ? globalThis.mathTex(tex) : tex);

export function plain(text, names = {}, math = '') {
  const held = [];
  const hold = (value) => {
    held.push(value);
    return `\x00${held.length - 1}\x00`;
  };
  let out = withoutNotes(truthy(text) ? String(text) : '');
  if (math) {
    const shown = (tex) => (math === 'keep' ? `$${tex}$` : texText(tex));
    if (out.includes('\\$')) out = out.split('\\$').join(hold(math === 'keep' ? '\\$' : '$'));
    out = out.replace(CODE, (match, tick, body) => hold(pyStrip(body)));
    out = out.replace(DISPLAY_MATH, (match, body) => hold(shown(pyStrip(body))));
    out = out.replace(INLINE_MATH, (match, body) => hold(shown(body)));
  }
  out = out.replace(ESCAPED, (match, ch) => hold(ch));
  out = out.replace(CODE, (match, tick, body) => hold(pyStrip(body)));
  out = out.replace(DISPLAY_MATH, (match, body) => hold(pyStrip(body)));
  out = out.replace(INLINE_MATH, (match, body) => hold(body));
  out = unref(out, names).replace(AUTOLINK, '$1');
  for (let i = 0; i < 6; i += 1) {
    const before = out;
    out = out.replace(LINKED, '$1').replace(STYLED, '$1');
    if (out === before) break;
  }
  out = out.replace(TRAILING_ATTRS, '');
  EMPHASIS.forEach((pattern) => {
    out = out.replace(pattern, '$1');
  });
  out = out.replace(/<[^>]+>/g, '');
  for (let i = 0; i < 4; i += 1) {
    if (!out.includes('\x00')) break;
    out = out.replace(HELD, (match, n) => held[Number(n)]);
  }
  return pySplit(out.replaceAll('\x02', ' ')).join(' ');
}

function displayTitle(text, title = null) {
  const [head, , body] = partition(text, '\n---');
  const found = py(String.raw`^title[ \t]*:[ \t]*(\S.*?)[ \t]*$`, 'm').exec(head);
  const kept = found ? plain(found[1], {}, 'keep') : '';
  if (title === null) {
    title = kept;
  } else if (found && plain(found[1]) === title) title = kept;
  if (GENERIC_TITLES.has(title.toLowerCase())) {
    const lead = body.split('\n# ')[0];
    const block = py(String.raw`^:::text\s*\n(?:[\w-]+\s*:.*\n)*---\s*\n(.+?)\s*\n:::`, 'm').exec(lead);
    if (block) {
      const line = plain(block[1], {}, 'keep');
      if (line && !PLACEHOLDER_TITLE.test(line)) return cp(line, 120);
    }
  }
  return cp(title, 120);
}

function titleStem(text) {
  const head = partition(text.replaceAll('\r\n', '\n'), '\n---')[0];
  const found = py(String.raw`^title[ \t]*:[ \t]*(\S.*?)[ \t]*$`, 'm').exec(head);
  const title = found ? plain(found[1], {}, 'text') : '';
  const clean = pyStrip(cp(stripChars(pyStrip(title.replace(/[\\/:*?"<>|\x00-\x1f]+/g, '').replace(SPACES, ' ')), '. ', false, true), 80));
  if (!clean || UNTITLED.test(clean) || RESERVED_TITLE.test(clean) || PLACEHOLDER_TITLE.test(clean)) return '';
  return clean;
}

function essayFacts(text) {
  const head = partition(text, '\n---')[0];
  const facts = {};
  let found = py(String.raw`^subject[ \t]*:[ \t]*(\S.*?)[ \t]*$`, 'mi').exec(head);
  if (found && !/^(subject|course)\b/i.test(found[1])) facts.subject = cp(plain(found[1]), 40);
  found = py(String.raw`^word-limit[ \t]*:[ \t]*(\d[\d,]*)`, 'mi').exec(head);
  if (found) facts.limit = Number(found[1].replaceAll(',', ''));
  return facts;
}

const tidy = (text) => wellFormed(String(text).replaceAll('\r\n', '\n').replaceAll('\r', '\n'));

function mend(value) {
  if (typeof value === 'string') return wellFormed(value);
  if (Array.isArray(value)) return value.map(mend);
  if (isDict(value)) {
    const out = {};
    for (const [key, item] of Object.entries(value)) {
      if (key === '__proto__') Object.defineProperty(out, key, { value: mend(item), enumerable: true, writable: true, configurable: true });
      else out[key] = mend(item);
    }
    return out;
  }
  return value;
}

function whole(value) {
  if (typeof value === 'boolean' || !isNumber(value)) return 0;
  if (typeof value === 'bigint') return value;
  const number = Number(value);
  return Number.isFinite(number) ? Math.trunc(number) || 0 : 0;
}

const num = (value) => Number(whole(value));

const LATEST = 32503680000000;

function momentOf(event) {
  const moment = num(event.t);
  return moment > 0 && moment < LATEST ? moment : 0;
}

function digest(event) {
  const body = {};
  for (const [key, value] of Object.entries(event)) if (key !== 'hash') body[key] = value;
  return sha256(('prev' in body ? pyStr(body.prev) : '') + canonical(body));
}

function shared(a, b, most) {
  let n = 0;
  while (n < most && a.charCodeAt(n) === b.charCodeAt(n)) n += 1;
  return n;
}

function tailing(a, b, most) {
  let n = 0;
  while (n < most && a.charCodeAt(a.length - 1 - n) === b.charCodeAt(b.length - 1 - n)) n += 1;
  return n;
}

function cut(old, fresh) {
  let head = shared(old, fresh, Math.min(old.length, fresh.length));
  if (head && old.charCodeAt(head - 1) >= 0xd800 && old.charCodeAt(head - 1) <= 0xdbff) head -= 1;
  let end = tailing(old, fresh, Math.min(old.length, fresh.length) - head);
  if (end && old.charCodeAt(old.length - end) >= 0xdc00 && old.charCodeAt(old.length - end) <= 0xdfff) end -= 1;
  return [head, old.length - head - end, wellFormed(fresh.slice(head, fresh.length - end)), 0, 0];
}

const LINE_PART = /[^\n]*\n|[^\n]+/g;
const HUNKS_MOST = 200;

function longest(a, spots, i1, i2, j1, j2) {
  let best = [i1, j1, 0];
  let runs = new Map();
  for (let i = i1; i < i2; i += 1) {
    const next = new Map();
    for (const j of spots.get(a[i]) || []) {
      if (j < j1) continue;
      if (j >= j2) break;
      const run = (runs.get(j - 1) || 0) + 1;
      next.set(j, run);
      if (run > best[2]) best = [i - run + 1, j - run + 1, run];
    }
    runs = next;
  }
  return best;
}

function lineChanges(a, b) {
  const spots = new Map();
  b.forEach((line, index) => (spots.has(line) ? spots.get(line).push(index) : spots.set(line, [index])));
  const queue = [[0, a.length, 0, b.length]];
  const kept = [];
  while (queue.length) {
    const [i1, i2, j1, j2] = queue.pop();
    const [i, j, size] = longest(a, spots, i1, i2, j1, j2);
    if (!size) continue;
    kept.push([i, j, size]);
    if (i1 < i && j1 < j) queue.push([i1, i, j1, j]);
    if (i + size < i2 && j + size < j2) queue.push([i + size, i2, j + size, j2]);
  }
  kept.sort((one, two) => one[0] - two[0] || one[1] - two[1]);
  kept.push([a.length, b.length, 0]);
  const out = [];
  let at = 0;
  let to = 0;
  for (const [i, j, size] of kept) {
    if (at < i || to < j) out.push([at, i, to, j]);
    at = i + size;
    to = j + size;
  }
  return out;
}

function hunks(old, fresh, most = HUNKS_MOST) {
  const all = cut(old, fresh);
  if (!all[1] || !all[2]) return [all];
  const end = old.length - all[0] - all[1];
  const gone = old.slice(all[0], old.length - end).match(LINE_PART) || [];
  const made = fresh.slice(all[0], fresh.length - end).match(LINE_PART) || [];
  const starts = [0];
  gone.forEach((line) => starts.push(starts[starts.length - 1] + line.length));
  const ops = [];
  for (const [i1, i2, j1, j2] of lineChanges(gone, made)) {
    const part = cut(gone.slice(i1, i2).join(''), made.slice(j1, j2).join(''));
    if (part[1] || part[2]) ops.push([all[0] + starts[i1] + part[0], part[1], part[2], 0, 0]);
  }
  if (!ops.length || ops.length > most) return [all];
  ops.sort((one, two) => two[0] - one[0]);
  return ops.reduce(put, old) === fresh ? ops : [all];
}

function fits(state, op) {
  if (!Array.isArray(op) || op.length < 3 || typeof op[2] !== 'string') return false;
  if (op.slice(0, 2).some((item) => !isInt(item) || item < 0)) return false;
  return Number(op[0]) + Number(op[1]) <= state.length;
}

const put = (state, op) => state.slice(0, op[0]) + op[2] + state.slice(op[0] + op[1]);

function facts(event) {
  const detail = isDict(event.detail) ? event.detail : {};
  return [detail, Array.isArray(detail.ops) ? detail.ops : []];
}

function advance(state, event) {
  const [detail, ops] = facts(event);
  if (typeof detail.base === 'string') state = detail.base;
  if (state === null) return null;
  for (const op of ops) {
    if (!fits(state, op)) return null;
    state = put(state, op);
  }
  const total = detail.sum;
  if (total !== undefined && total !== null && crcUnits(state) !== Number(total)) return null;
  if (total !== undefined && total !== null && !isNumber(total)) return null;
  return state;
}

function replayed(items) {
  let state = null;
  return items.map((event) => {
    const [detail, ops] = facts(event);
    const before = truthy(detail.outside) ? state : null;
    state = advance(state, event);
    return { event, detail, ops: before !== null && state !== null ? hunks(before, state) : ops, text: state };
  });
}

function finalState(items) {
  let state = null;
  for (const event of items) state = advance(state, event);
  return state;
}

function settle(items, kind, detail) {
  const rest = {};
  for (const [key, value] of Object.entries(detail)) if (key !== 'text') rest[key] = value;
  if (typeof detail.text !== 'string') return rest;
  const text = tidy(detail.text);
  const state = finalState(items);
  if (state === null) return kind === 'open' ? { ...rest, base: text, sum: crcUnits(text) } : rest;
  if (state === text) return { ...rest, sum: crcUnits(text) };
  return { ...rest, ops: hunks(state, text), sum: crcUnits(text), outside: true };
}

function linesOf(text) {
  const lines = text.split('\n');
  return lines.length && lines[lines.length - 1] === '' ? lines.slice(0, -1) : lines;
}

function parsed(line) {
  try {
    return pyParse(line);
  } catch (error) {
    return undefined;
  }
}

export function checkRecord(text) {
  let prev = '';
  let count = 0;
  const lines = linesOf(text);
  for (let index = 0; index < lines.length; index += 1) {
    const event = parsed(lines[index]);
    if (!isDict(event) || !KINDS.includes(event.kind) || event.prev !== prev || event.hash !== digest(event)) return { ok: false, count, head: prev, bad: index + 1 };
    prev = event.hash;
    count += 1;
  }
  return { ok: true, count, head: prev, bad: null };
}

export function recordEvents(text) {
  return linesOf(text).map(parsed).filter(isDict);
}

function slight(event) {
  if (event.kind !== 'paste') return false;
  const detail = isDict(event.detail) ? event.detail : {};
  const chars = detail.chars;
  const size = isNumber(chars) && typeof chars !== 'boolean' ? num(chars) : num(event.delta);
  if (Math.max(0, size) <= SLIGHT) return true;
  const ops = Array.isArray(detail.ops) ? detail.ops : [];
  const added = ops.filter((op) => Array.isArray(op) && op.length > 2 && typeof op[2] === 'string').map((op) => op[2]).join('');
  return Boolean(pyStrip(added)) && !Array.from(added).some((ch) => ALNUM.test(ch));
}

function cited(items, index) {
  const detail = items[index].detail;
  if (isDict(detail) && truthy(detail.ref)) return true;
  for (const event of items.slice(index + 1)) {
    if ((event.kind === 'paste' && !slight(event)) || num(event.t) - num(items[index].t) > GAP) return false;
    if (event.kind === 'cite') return true;
  }
  return false;
}

const stamped = (event) => event.kind === 'milestone' && isDict(event.detail) && isDict(event.detail.stamp);
const sealedEvent = (event) => event.kind === 'milestone' && isDict(event.detail) && truthy(event.detail.sealed);

function aiOutline(detail) {
  const ops = Array.isArray(detail.ops) ? detail.ops : [];
  const text = ops.filter((op) => Array.isArray(op) && op.length > 2 && typeof op[2] === 'string').map((op) => op[2]).join('');
  let lines = text.split('\n').map(pyStrip);
  if (lines.slice(0, 60).includes('---')) lines = lines.slice(lines.indexOf('---') + 1);
  let heads = 0;
  let body = 0;
  let words = 0;
  let inside = false;
  for (const bare of lines) {
    if (!bare || bare.startsWith('%%')) continue;
    if (bare.startsWith(':::')) {
      inside = bare !== ':::' && !inside;
      continue;
    }
    if (bare.startsWith('#')) {
      heads += 1;
      continue;
    }
    if (inside && /^[A-Za-z][\p{L}\p{N}_-]*\s*:/u.test(bare)) continue;
    body += 1;
    words += bare.split(/\s+/).filter(Boolean).length;
  }
  return words < 60 || (heads > body && words < 150);
}

function inserted(detail, ops) {
  if (!truthy(detail.outside)) return 0;
  return ops.filter((op) => Array.isArray(op) && op.length > 2 && typeof op[2] === 'string').reduce((total, op) => total + Array.from(op[2]).length, 0);
}

function fromHex(text) {
  const out = [];
  let at = 0;
  const value = String(text);
  while (at < value.length) {
    if (/\s/.test(value[at]) && value.charCodeAt(at) < 128) {
      at += 1;
      continue;
    }
    const pair = value.slice(at, at + 2);
    if (!/^[0-9a-fA-F]{2}$/.test(pair)) return null;
    out.push(parseInt(pair, 16));
    at += 2;
  }
  return out;
}

export function recordCode(head, prefix = 'RC') {
  const raw = fromHex(truthy(head) ? pyStr(head) : '') || [];
  const bytes = [...raw.slice(0, 5), 0, 0, 0, 0, 0].slice(0, 5);
  const number = bytes.reduce((total, byte) => total * 256 + byte, 0);
  let chars = '';
  for (let shift = 35; shift >= 0; shift -= 5) chars += ALPHABET[Math.floor(number / 2 ** shift) % 32];
  return `${prefix}-${chars.slice(0, 4)}-${chars.slice(4)}`;
}

const codes = (head) => new Set([recordCode(head), recordCode(head, 'EB')]);

function thin(points, most = 600) {
  if (points.length <= most) return points;
  const step = points.length / (most - 1);
  return [...Array.from({ length: most - 1 }, (_, index) => points[Math.trunc(index * step)]), points[points.length - 1]];
}

export function recordSummary(text) {
  const state = checkRecord(text);
  const items = recordEvents(text);
  const sessions = [];
  const milestones = [];
  const points = [];
  const marks = [];
  const outs = [];
  let replies = 0;
  let drafted = 0;
  let shape = null;
  let typed = 0;
  let pasted = 0;
  let pastes = 0;
  let linked = 0;
  let outside = 0;
  let changed = 0;
  let earlier = null;
  let before = null;
  replayed(items).forEach(({ event, detail, ops, text: written }, index) => {
    const moment = momentOf(event);
    if (stamped(event) || !moment) return;
    const words = num(event.words);
    const delta = num(event.delta);
    const kind = event.kind;
    const added = inserted(detail, ops);
    let moved = added;
    if (earlier === null) earlier = words;
    else if (kind === 'open' && before !== null && words !== before) {
      changed += Math.max(0, words - before);
      moved = moved || 1;
    }
    before = words;
    outside += added;
    if (added) outs.push({ t: moment, words, chars: added });
    points.push([moment, words]);
    if (kind === 'milestone') {
      milestones.push({ t: moment, words, detail: event.detail ?? null, code: recordCode(event.hash) });
      if (sealedEvent(event)) return;
    }
    if (!sessions.length || moment - sessions[sessions.length - 1].end > GAP) {
      sessions.push({ start: moment, end: moment, base: sessions.length && kind !== 'open' ? sessions[sessions.length - 1].words : words, words, busy: false, moved: false, known: false });
    }
    const last = sessions[sessions.length - 1];
    last.end = moment;
    if (written !== null) last.known = true;
    last.words = words;
    if (['type', 'paste', 'cite'].includes(kind)) last.busy = true;
    if (moved) last.moved = true;
    if (kind === 'type' || slight(event)) typed += Math.max(0, delta);
    else if (kind === 'paste' && detail.from === 'ai') {
      drafted += Math.max(0, delta);
      replies += 1;
      shape = shape || (aiOutline(detail) ? 'outline' : 'draft');
      marks.push({ t: moment, words, chars: Math.max(0, delta), cited: false, ai: true, outline: aiOutline(detail) });
    } else if (kind === 'paste') {
      pasted += Math.max(0, delta);
      pastes += 1;
      const hit = cited(items, index);
      linked += hit ? 1 : 0;
      marks.push({ t: moment, words, chars: Math.max(0, delta), cited: hit });
    }
  });
  const busy = sessions.filter((item) => item.busy);
  return {
    ok: state.ok,
    bad: state.bad,
    events: state.count,
    head: state.head,
    code: recordCode(state.head),
    minutes: pyRound(pySum(busy.map((item) => (item.end - item.start) / 60000)), 1),
    sessions: busy.map((item) => ({ start: item.start, minutes: pyRound((item.end - item.start) / 60000, 1), words: item.words - item.base, known: item.known })),
    spans: sessions.filter((item) => item.busy || item.moved).map((item) => item.start),
    started: items.map(momentOf).find(Boolean) ?? null,
    words: items.length ? num(items[items.length - 1].words) : 0,
    earlier: earlier || 0,
    changed,
    typed,
    pasted,
    outside,
    pastes,
    ai: replies,
    ai_chars: drafted,
    ai_kind: shape,
    cited: linked,
    milestones,
    points: thin(points),
    marks,
    outs,
  };
}

export function recordStory(text) {
  const items = recordEvents(text);
  let steps = [];
  let known = false;
  let began = null;
  replayed(items).forEach(({ event, detail, ops, text: state }, index) => {
    const moment = momentOf(event) || began || 0;
    const made = [];
    if (typeof detail.base === 'string') made.push([moment, 0, 0, 0, detail.base, 'b']);
    if (state === null) {
      if (known) steps.push([moment, 0, 0, 0, '', 'l']);
      known = false;
      return;
    }
    const how = truthy(detail.outside) ? 'x' : event.kind === 'paste' && truthy(detail.restore) ? 'r' : event.kind === 'paste' && detail.from === 'ai' ? (aiOutline(detail) ? 'u' : 'a') : event.kind === 'paste' && !slight(event) ? (cited(items, index) ? 'c' : 'p') : '';
    for (const op of ops) {
      const at = op.length > 3 ? num(op[3]) : 0;
      const span = op.length > 4 ? num(op[4]) : 0;
      made.push([moment - Math.max(0, at), Math.max(0, span), op[0], op[1], op[2], how || (op.length > 5 && truthy(op[5]) ? 'o' : 't')]);
    }
    began = began === null ? moment : began;
    known = true;
    steps = steps.concat(made);
  });
  return { steps, from: began };
}

function blank(status) {
  return { status, stamps: 0, bad: 0, words: null, time: null, flags: [], jumps: [], grown: 0, early: 0, offset: 0, first: null, last: null, by: [] };
}

const SKEW = 10 * 60 * 1000;
const TIGHT = 20 * 60 * 1000;
const RATE = 120;
const ALLOW = 60;
const LATE = 0.5;
const FULL = 0.9;

function unpackStamp(item) {
  try {
    const token = fromBase64(pyStr(item.token ?? ''), true);
    const certs = (Array.isArray(item.certs) ? item.certs : []).filter((cert) => typeof cert === 'string').map((cert) => fromBase64(cert, true));
    return [token, certs];
  } catch (error) {
    return [new Uint8Array(), []];
  }
}

function assess(items, ok = true, outside = [], tsa = null) {
  if (!ok) return blank('failed');
  if (!items.length) return blank('none');
  const count = items.length;
  const where = new Map(items.map((event, index) => [event.hash, index]));
  const found = [...items.map((event, index) => [index, event]).filter(([, event]) => stamped(event)).map(([index, event]) => [index, event.detail.stamp]), ...outside.filter(isDict).map((item) => [count, item])];
  const pool = found.flatMap(([, item]) => unpackStamp(item)[1]);
  const good = [];
  let bad = 0;
  let unchecked = 0;
  for (const [at, item] of found) {
    const token = unpackStamp(item)[0];
    const spot = where.get(item.head);
    const result = token.length && spot !== undefined && spot < at ? (tsa ? tsa(token, item.head, pool) : { ok: false, unchecked: true }) : { ok: false };
    if (result.ok) good.push({ at, head: spot, time: result.time, by: result.by });
    else if (result.unchecked) unchecked += 1;
    else bad += 1;
  }
  if (!good.length && !bad) return unchecked ? { ...blank('unchecked'), unchecked } : blank('none');
  const upper = new Array(count).fill(null);
  const lower = new Array(count).fill(null);
  for (const item of good) upper[item.head] = upper[item.head] === null ? item.time : Math.min(upper[item.head], item.time);
  let running = null;
  for (let index = count - 1; index >= 0; index -= 1) {
    running = running === null ? upper[index] : upper[index] === null ? running : Math.min(running, upper[index]);
    upper[index] = running;
  }
  const marks = new Map();
  for (const item of good) if (item.at < count) marks.set(item.at, item.time);
  running = null;
  for (let index = 0; index < count; index += 1) {
    lower[index] = running;
    if (marks.has(index)) running = running === null ? marks.get(index) : Math.max(running, marks.get(index));
  }
  const flags = new Set();
  const chain = good.filter((item) => item.at < count).sort((x, y) => x.at - y.at);
  for (let i = 0; i + 1 < chain.length; i += 1) if (chain[i + 1].time + SKEW < chain[i].time) flags.add('clock');
  const offsets = chain.map((item) => item.time - num(items[item.at].t)).sort((x, y) => x - y);
  const offset = offsets.length ? offsets[Math.floor(offsets.length / 2)] : 0;
  if (offsets.some((value) => Math.abs(value - offset) > SKEW)) flags.add('clock');
  const rows = [];
  let previous = 0;
  let lastT = null;
  items.forEach((event, index) => {
    if (stamped(event)) return;
    const words = num(event.words);
    const moment = num(event.t);
    if (lastT === null || event.kind === 'open') previous = words;
    const shifted = moment + offset;
    if ((upper[index] !== null && shifted > upper[index] + SKEW) || (lower[index] !== null && shifted < lower[index] - SKEW)) flags.add('clock');
    const spent = lastT !== null && moment - lastT > 0 && moment - lastT <= GAP ? moment - lastT : 0;
    const pasted = event.kind === 'paste' && !slight(event);
    rows.push({ index, grow: words - previous, spent, pasted, low: lower[index], high: upper[index] });
    previous = words;
    lastT = moment;
  });
  const total = rows.reduce((sum, row) => sum + Math.max(0, row.grow), 0);
  const active = rows.reduce((sum, row) => sum + row.spent, 0);
  const pinned = rows.filter((row) => row.low !== null && row.high !== null && row.high - row.low <= TIGHT);
  const covered = pinned.reduce((sum, row) => sum + Math.max(0, row.grow), 0);
  const timed = pinned.reduce((sum, row) => sum + row.spent, 0);
  const groups = new Map();
  for (const row of rows) {
    if (row.low !== null && row.high !== null && !row.pasted) {
      const key = `${row.low}|${row.high}`;
      groups.set(key, { low: row.low, high: row.high, grown: (groups.get(key)?.grown || 0) + row.grow });
    }
  }
  const jumps = [...groups.values()].filter(({ low, high, grown }) => grown > ALLOW + (RATE * Math.max(0, high - low)) / 60000).map(({ low, high, grown }) => ({ words: grown, minutes: pyRound(Math.max(0, high - low) / 60000, 1) }));
  if (jumps.length) flags.add('jump');
  const first = good.length ? Math.min(...good.map((item) => item.head)) : null;
  const early = rows.filter((row) => first !== null && row.index <= first).reduce((sum, row) => sum + Math.max(0, row.grow), 0);
  if (total >= ALLOW && early >= LATE * total) flags.add('late');
  if (total >= ALLOW && chain.length < Math.max(2, active / (30 * 60000))) flags.add('few');
  const share = total ? pyRound(covered / total, 3) : null;
  const spread = active ? pyRound(timed / active, 3) : null;
  let status;
  if (bad) status = 'failed';
  else if (!good.length) status = 'none';
  else if (!flags.size && (share === null || share >= FULL) && (spread === null || spread >= FULL)) status = 'verified';
  else status = (share === null || share >= LATE) && (spread === null || spread >= LATE) ? 'partial' : 'unverified';
  const times = good.map((item) => item.time);
  const out = {
    status,
    stamps: good.length,
    bad,
    words: share,
    time: spread,
    flags: sortedStrings(flags),
    jumps: jumps.sort((x, y) => y.words - x.words).slice(0, 5),
    grown: total,
    early,
    offset,
    first: times.length ? Math.min(...times) : null,
    last: times.length ? Math.max(...times) : null,
    by: sortedStrings(new Set(good.map((item) => item.by))),
  };
  if (unchecked) out.unchecked = unchecked;
  return out;
}

function safeName(name) {
  if (!name || name.includes('\\') || name.includes(':') || name.includes('\0') || name.startsWith('/')) return false;
  return name.replace(/\/+$/, '').split('/').filter((part) => part && part !== '.').every((part) => part !== '..');
}

const leaf = (name) => name.replace(/[<>:"/\\|?*\x00-\x1f]/g, '_').replace(/[ .]+$/, '') || 'file';
const cleanStem = (stem) => stripChars(pyStrip(stem.replace(/[<>:"/\\|?*\x00-\x1f]+/g, '')), ' .') || 'Document';

function destination(name, stem) {
  if (name === 'essay.txt') return `${stem}.txt`;
  if (name === 'board.json') return `${stem}.board.json`;
  if (name === 'record.jsonl') return `${stem}.record.jsonl`;
  if (name === 'maps.jsonl') return `${stem}.maps.jsonl`;
  const [top, , rest] = partition(name, '/');
  if (top === 'evidence' && rest) return `${stem}.evidence/${rest}`;
  if (top === LINKED_DIR && /^\d+\/[^/]+$/.test(rest)) return `${stem}.linked/${rest}`;
  if (FOLDERS.includes(top) && rest) return name;
  return null;
}

function carried(links, names, stem) {
  if (!isDict(links)) return new Map();
  return new Map(Object.entries(links).filter(([, value]) => typeof value === 'string' && names.has(value) && [LINKED_DIR, ...FOLDERS].includes(partition(value, '/')[0]) && destination(value, stem) !== null));
}

function linkKey(text) {
  const clean = stripChars(pyStrip(String(text)), '"\'');
  return clean.toLowerCase().startsWith('file:///') ? clean.slice(8) : clean;
}

function readZip(bytes) {
  const infos = [];
  try {
    unzipSync(bytes, {
      filter(file) {
        infos.push({ name: file.name, size: file.originalSize, dir: file.name.endsWith('/') });
        return false;
      },
    });
    return { infos, take: kit.openZip(bytes).take };
  } catch (error) {
    fail('ValueError', NOT_OURS);
  }
}

function loadJson(data) {
  if (data === null || data === undefined) return null;
  try {
    let text = typeof data === 'string' ? data : fromUtf8(data);
    if (typeof data !== 'string' && text.startsWith('\ufeff')) text = text.slice(1);
    const found = JSON.parse(text);
    return isDict(found) ? found : null;
  } catch (error) {
    return null;
  }
}

export function verifyBundle(bytes, tsa = null) {
  let zip;
  try {
    zip = readZip(bytes);
  } catch (error) {
    return { ok: false, code: '', reasons: [NOT_OURS] };
  }
  const reasons = [];
  const names = new Set(zip.infos.filter((info) => !info.dir).map((info) => info.name));
  if (zip.infos.some((info) => !safeName(info.name))) reasons.push('The file contains unsafe paths');
  REQUIRED.filter((name) => !names.has(name)).forEach((name) => reasons.push(`${name} is missing`));
  const read = (name) => {
    const data = names.has(name) ? zip.take(name) : null;
    if (names.has(name) && data === null && !reasons.includes(`${name} is damaged`)) reasons.push(`${name} is damaged`);
    return data;
  };
  const manifest = loadJson(read('manifest.json'));
  if (manifest !== null && manifest.format !== 'eb') reasons.push(NOT_OURS);
  const seal = loadJson(read('seal.json')) || {};
  const hasSeal = Object.keys(seal).length > 0;
  const essay = read('essay.txt');
  const log = read('record.jsonl');
  const text = log !== null ? fromUtf8(log) : null;
  const state = text !== null ? checkRecord(text) : null;
  if (state && !state.ok) reasons.push(`The writing record is broken at line ${state.bad}`);
  if (state && hasSeal && (state.head !== seal.head || state.count !== seal.events)) reasons.push('The writing record does not match this copy');
  if (!hasSeal && names.has('seal.json')) reasons.push('The verification code is missing');
  if (hasSeal && !codes(seal.head).has(seal.code)) reasons.push('The verification code does not match this copy');
  if (essay !== null && hasSeal) {
    const essaySha = sha256(essay);
    const last = text ? recordEvents(text).slice(-1) : [];
    const detail = last.length ? last[0].detail : null;
    if (essaySha !== seal.essay_sha256) reasons.push('The document was edited after it was shared');
    else if (!isDict(detail) || detail.sealed !== essaySha) reasons.push('The writing record goes on after it was shared');
  }
  const sealedFiles = isDict(seal.files) ? seal.files : null;
  if (sealedFiles !== null) {
    for (const [name, value] of Object.entries(sealedFiles)) {
      if (SPECIAL.has(name)) continue;
      if (!names.has(name)) {
        if (!REQUIRED.includes(name)) reasons.push(`${name} is missing`);
        continue;
      }
      const data = read(name);
      if (data !== null && sha256(data) !== value) reasons.push(`${name} was changed after it was shared`);
    }
    sortedStrings([...names].filter((name) => !(name in sealedFiles) && name !== 'seal.json')).forEach((name) => reasons.push(`${name} was added after it was shared`));
  } else if (hasSeal) reasons.push('The list of files is missing');
  const outside = Array.isArray(seal.stamps) ? seal.stamps.filter(isDict) : [];
  const timed = assess(text ? recordEvents(text) : [], Boolean(state && state.ok), outside, tsa);
  if (timed.bad || outside.some((item) => item.head !== seal.head)) reasons.push('A date confirmed online does not match');
  const head = state ? state.head : seal.head ?? '';
  const code = codes(head).has(seal.code) ? seal.code : recordCode(head);
  return { ok: !reasons.length, code, reasons, stamps: timed };
}

function bundleTitle(bytes) {
  try {
    const files = unzipSync(bytes, { filter: (file) => file.name === 'manifest.json' });
    const manifest = loadJson(files['manifest.json']);
    const found = manifest ? manifest.title : '';
    return typeof found === 'string' ? pyStrip(found) : '';
  } catch (error) {
    return '';
  }
}

function normalizeQuote(text) {
  const SAME = { '\u2018': "'", '\u2019': "'", '\u201a': "'", '\u201b': "'", '\u2032': "'", '\u00b4': "'", '`': "'", '\u201c': '"', '\u201d': '"', '\u201e': '"', '\u201f': '"', '\u2033': '"', '\u00ab': '"', '\u00bb': '"', '\u2010': '-', '\u2011': '-', '\u2012': '-', '\u2013': '-', '\u2014': '-', '\u2015': '-', '\u2212': '-', '\u00ad': '', '\u200b': '', '\ufeff': '' };
  const value = Array.from(String(truthy(text) ? text : '').normalize('NFKC'), (ch) => (ch in SAME ? SAME[ch] : ch)).join('');
  return pyStrip(value.replace(SPACES, ' '));
}

const WORDISH = py(String.raw`\w+(?:'\w+)*`, 'g');
const GAPS = py(String.raw`\[[^\]]*\]|\.(?:\s?\.){2,}`, 'g');
const findAll = (pattern, text) => text.match(pattern) || [];

function segments(quote) {
  const text = normalizeQuote(quote).replace(py(String.raw`\[(\w)\](?=\w)`, 'g'), '$1');
  return text.split(GAPS).map((part) => findAll(WORDISH, part)).filter((found) => found.length);
}

function tokenize(chunks) {
  const tokens = [];
  const owners = [];
  chunks.forEach((chunk, number) => {
    for (const token of findAll(WORDISH, normalizeQuote(chunk))) {
      tokens.push(token);
      owners.push(number);
    }
  });
  return [tokens, owners];
}

const sameWord = (a, b, first) => (first ? a.slice(0, 1).toLowerCase() + a.slice(1) === b.slice(0, 1).toLowerCase() + b.slice(1) : a === b);

function place(key, low, start) {
  const begins = start === 0 ? [0] : [start, 0];
  for (const begin of begins) {
    for (let at = begin; at < low.length - key.length + 1; at += 1) if (key.every((item, i) => low[at + i] === item)) return at;
  }
  for (const begin of begins) {
    const longest = new Matcher(key, low.slice(begin)).longest(0, key.length, 0, low.length - begin);
    if (longest[2]) return begin + longest[1] - longest[0];
  }
  return null;
}

function locate(quote, chunks) {
  const partsFound = segments(quote);
  const [tokens, owners] = tokenize(chunks);
  const total = partsFound.reduce((sum, part) => sum + part.length, 0);
  const empty = { status: 'none', score: 0.0, missing: [], extra: [] };
  if (!total || !tokens.length) return empty;
  const low = tokens.map((token) => token.toLowerCase());
  let start = 0;
  let matched = 0;
  let span = 0;
  const missing = [];
  const extra = [];
  const used = new Set();
  let placed = true;
  for (const part of partsFound) {
    const key = part.map((token) => token.toLowerCase());
    const hit = place(key, low, start);
    if (hit === null) {
      extra.push(part.join(' '));
      placed = false;
      continue;
    }
    const lo = Math.max(0, hit - 3);
    const hi = Math.min(low.length, hit + key.length + 3);
    const codesFound = new Matcher(key, low.slice(lo, hi)).opcodes();
    const equal = codesFound.map((code, index) => [code, index]).filter(([code]) => code[0] === 'equal').map(([, index]) => index);
    const first = equal[0];
    const last = equal[equal.length - 1];
    codesFound.forEach(([kind, i1, i2, j1, j2], index) => {
      const inside = first <= index && index <= last;
      if (kind === 'equal') {
        for (let offset = 0; offset < i2 - i1; offset += 1) {
          const a = part[i1 + offset];
          const b = tokens[lo + j1 + offset];
          used.add(lo + j1 + offset);
          if (sameWord(a, b, i1 + offset === 0)) matched += 1;
          else {
            extra.push(a);
            missing.push(b);
          }
        }
        return;
      }
      if (i2 > i1) extra.push(part.slice(i1, i2).join(' '));
      if (j2 > j1 && (inside || kind === 'replace')) {
        const [from, to] = inside ? [j1, j2] : index > last ? [j1, Math.min(j2, j1 + i2 - i1)] : [Math.max(j1, j2 - (i2 - i1)), j2];
        if (to > from) {
          const take = Array.from({ length: to - from }, (_, k) => from + k);
          missing.push(take.map((j) => tokens[lo + j]).join(' '));
          span += take.length;
          take.forEach((j) => used.add(lo + j));
        }
      }
    });
    const a = lo + codesFound[first][3];
    const b = lo + codesFound[last][4];
    span += b - a;
    start = b;
  }
  const score = total + span ? pyRound((2 * matched) / (total + span), 3) : 0.0;
  const exact = placed && !missing.length && !extra.length;
  return { status: exact ? 'exact' : score >= 0.5 ? 'changed' : 'none', score: exact ? 1.0 : score, missing, extra };
}

const matchQuote = (quote, text) => locate(quote, pySplit(String(truthy(text) ? text : '')));

const PROSE_WORD = py(String.raw`[\p{L}\p{N}]+(?:['\u2019-][\p{L}\p{N}]+)*`, 'g');

function prose(text) {
  const at = text.search(/^---[ \t]*$/m);
  const body = at < 0 ? text : text.slice(at).replace(/^---[ \t]*/, '');
  const out = [];
  let inside = false;
  for (const line of body.split('\n')) {
    const bare = pyStrip(line);
    if (bare.startsWith(':::')) {
      inside = bare !== ':::';
      continue;
    }
    if (['%%', '//', '$$'].some((lead) => bare.startsWith(lead)) || (inside && py(String.raw`^[a-z][\w-]*:\s`).test(bare))) continue;
    out.push(line);
  }
  return out.join('\n');
}

function changes(old, fresh) {
  const before = prose(old).split('\n');
  const after = prose(fresh).split('\n');
  let added = 0;
  let removed = 0;
  for (const [tag, a1, a2, b1, b2] of new Matcher(before, after).opcodes()) {
    if (tag === 'equal') continue;
    const left = findAll(PROSE_WORD, before.slice(a1, a2).join(' '));
    const right = findAll(PROSE_WORD, after.slice(b1, b2).join(' '));
    if (!left.length || !right.length || left.length * right.length > 4000000) {
      removed += left.length;
      added += right.length;
      continue;
    }
    for (const [kind, c1, c2, d1, d2] of new Matcher(left, right).opcodes()) {
      if (kind !== 'equal') {
        removed += c2 - c1;
        added += d2 - d1;
      }
    }
  }
  return [added, removed];
}

function outline(text) {
  const lines = text.replaceAll('\r\n', '\n').replaceAll('\r', '\n').replace(/^\ufeff+/, '').split('\n');
  let question = '';
  const headings = [];
  const refs = [];
  const first = lines.find((line) => pyStrip(line) && !line.replace(new RegExp(`^[${SP}]+`, 'u'), '').startsWith('%%')) ?? '';
  let cutAt = lines.findIndex((line) => pyStrip(line) === '---');
  if (cutAt >= 0 && py(String.raw`^[A-Za-z][\w-]*\s*:`).test(first)) {
    for (const line of lines.slice(0, cutAt)) {
      const found = py(String.raw`^question[ \t]*:[ \t]*(.*?)[ \t]*$`, 'i').exec(line);
      if (found) question = plain(found[1], {}, 'keep');
    }
  } else cutAt = -1;
  let block = null;
  let printed = true;
  let ref = null;
  for (const line of lines.slice(cutAt + 1)) {
    const stripped = pyStrip(line);
    const tab = py(String.raw`^%%\s*tab\s*:(.*)$`, 'i').exec(stripped);
    if (tab) {
      printed = !/\bprint=(no|off|false|0)\b/i.test(tab[1]);
      block = null;
      continue;
    }
    if (block === null) {
      const opened = py(String.raw`^:::\s*([A-Za-z][\w-]*)`).exec(stripped);
      if (opened) {
        const name = opened[1].toLowerCase();
        block = BOARD_BARE.has(name) ? null : name;
        continue;
      }
      const heading = py(String.raw`^#\s+(.+?)\s*$`).exec(line);
      if (heading && printed) {
        const title = plain(heading[1], {}, 'keep');
        if (title && !/^(introduction|conclusion|references|bibliography|works cited)\b/i.test(title)) headings.push(title);
      }
      continue;
    }
    if (stripped === ':::') {
      block = null;
      ref = null;
      continue;
    }
    if (['sources', 'bibliography', 'references'].includes(block)) {
      const key = py(String.raw`^@([\w:.-]+)\s*$`).exec(stripped);
      if (key) {
        ref = { key: key[1], title: '', author: '' };
        refs.push(ref);
        continue;
      }
      const field = py(String.raw`^(title|author)\s*:\s*(.*?)\s*$`, 'i').exec(stripped);
      if (field && ref !== null) ref[field[1].toLowerCase()] = field[1].toLowerCase() === 'title' ? plain(field[2], {}, 'keep') : field[2];
    }
  }
  return [question, headings, refs];
}

const BOARD_MARKUP = py(String.raw`\]\{[^{}]*\}|\]\([^()\s]+\)|\s\{[#.\w][^{}]*\}\s*$|\^\[`);

function boardSeed(text) {
  const [question, headings, refs] = outline(text);
  const pitch = BOARD.CLAIM_W + BOARD.GAP;
  const columns = Math.max(1, Math.min(BOARD.COLUMNS, headings.length));
  const width = Math.max(BOARD.THESIS_W, columns * pitch - BOARD.GAP);
  const nodes = [{ id: 'thesis', kind: 'thesis', text: question, ref: '', x: pyRound((width - BOARD.THESIS_W) / 2), y: 0, parent: null }];
  headings.forEach((title, index) => {
    const row = Math.floor(index / columns);
    const column = index % columns;
    const count = Math.min(columns, headings.length - row * columns);
    const left = (width - (count * pitch - BOARD.GAP)) / 2;
    nodes.push({ id: `claim${index + 1}`, kind: 'claim', text: title, ref: '', x: pyRound(left + column * pitch), y: BOARD.CLAIM_Y + row * (BOARD.CLAIM_H + BOARD.RISE), parent: 'thesis' });
  });
  const inbox = [];
  refs.forEach((ref, index) => {
    const ident = `ref${index + 1}`;
    nodes.push({ id: ident, kind: 'source', text: ref.title || ref.author || ref.key, ref: `@${ref.key}`, x: 0, y: 0, parent: null });
    inbox.push(ident);
  });
  return { version: 1, layout: 0, nodes, inbox };
}

function pyFloat(value) {
  if (value instanceof PyFloat) return value.value;
  if (typeof value === 'boolean') return value ? 1 : 0;
  if (typeof value === 'number' || typeof value === 'bigint') return Number(value);
  if (typeof value === 'string') {
    const clean = pyStrip(value).replaceAll('_', '');
    if (/^[+-]?(inf|infinity)$/i.test(clean)) return clean.startsWith('-') ? -Infinity : Infinity;
    if (/^[+-]?nan$/i.test(clean)) return NaN;
    if (/^[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?$/.test(clean)) return Number(clean);
    fail('ValueError', `could not convert string to float: '${value}'`);
  }
  fail('TypeError', 'float() argument must be a string or a real number');
}

function pyInt(value) {
  if (typeof value === 'boolean') return value ? 1 : 0;
  if (value instanceof PyFloat || typeof value === 'number') {
    if (!Number.isFinite(Number(value))) fail('ValueError', 'cannot convert float to integer');
    return Math.trunc(Number(value));
  }
  if (typeof value === 'bigint') return Number(value);
  if (typeof value === 'string' && /^[+-]?\d+$/.test(pyStrip(value).replaceAll('_', ''))) return Number(pyStrip(value).replaceAll('_', ''));
  fail(typeof value === 'string' ? 'ValueError' : 'TypeError', 'invalid literal for int()');
}

const IDENT = /^[A-Za-z0-9_-]{1,40}$/;

function boardSpot(value) {
  let spot = 0;
  try {
    spot = pyFloat(truthy(value) ? value : 0);
  } catch (error) {}
  return new PyFloat(Number.isFinite(spot) ? pyRound(spot, 1) : 0);
}

function boardClean(board) {
  if (!isDict(board) || !Array.isArray(board.nodes)) fail('ValueError', 'Not a board');
  const nodes = [];
  const seen = new Set();
  for (const item of board.nodes) {
    if (!isDict(item) || !BOARD_KINDS.has(item.kind) || !truthy(item.id) || seen.has(pyStr(item.id))) continue;
    seen.add(pyStr(item.id));
    const node = {
      id: pyStr(item.id),
      kind: item.kind,
      text: pyStr(truthy(item.text) ? item.text : ''),
      ref: pyStr(truthy(item.ref) ? item.ref : ''),
      x: boardSpot(item.x),
      y: boardSpot(item.y),
      parent: truthy(item.parent) ? pyStr(item.parent) : null,
    };
    if (item.kind === 'quote' && truthy(item.evidence)) node.evidence = pyStr(item.evidence);
    if (item.kind === 'data' && Array.isArray(item.rows)) {
      const rows = item.rows
        .filter((row) => Array.isArray(row) && row.length >= 2 && (pyStrip(pyStr(row[0])) || pyStrip(pyStr(row[1]))))
        .map((row) => [pyStr(row[0]), pyStr(row[1])]);
      if (rows.length) node.rows = rows;
    }
    if (item.kind === 'data' && pyStrip(pyStr(truthy(item.unit) ? item.unit : ''))) node.unit = pyStrip(pyStr(item.unit));
    if (['quote', 'image', 'source'].includes(item.kind) && IDENT.test(pyStr(truthy(item.capture) ? item.capture : ''))) node.capture = pyStr(item.capture);
    if (item.kind === 'source' && isDict(item.fields)) {
      const fields = {};
      for (const [key, value] of Object.entries(item.fields).slice(0, 24)) if (truthy(value)) fields[cp(key, 40)] = cp(pyStr(value), 2000);
      if (Object.keys(fields).length) node.fields = fields;
    }
    nodes.push(node);
  }
  for (const node of nodes) if (!seen.has(node.parent)) node.parent = null;
  const inbox = [...new Set((truthy(board.inbox) ? board.inbox : []).map(pyStr).filter((ident) => seen.has(ident)))];
  let layout;
  try {
    layout = Math.min(BOARD.LAYOUT, Math.max(0, pyInt('layout' in board ? board.layout : 1)));
  } catch (error) {
    layout = 1;
  }
  return { version: 1, layout, nodes, inbox };
}

const MARK_KINDS = new Set(['arrow', 'box', 'highlight', 'text']);
const MARK_COLOUR = /^#[0-9a-fA-F]{6}$/;
const MARK_LIMIT = 200;
const MARK_TEXT = 160;

function marksClean(marks, width, height) {
  const out = [];
  const span = Math.max(width, height);
  const fit = (value, top) => new PyFloat(Math.min(Math.max(pyFloat(value), -span), top + span));
  const lineFor = () => Math.max(2, pyRound(width / 320));
  const sizeFor = () => Math.max(14, pyRound(width / 42));
  const need = (mark, key) => {
    if (!(key in mark)) fail('KeyError', key);
    return mark[key];
  };
  for (const mark of Array.isArray(marks) ? marks : []) {
    if (!isDict(mark) || !MARK_KINDS.has(mark.kind)) continue;
    try {
      const kind = mark.kind;
      const raw = pyStr(truthy(mark.color) ? mark.color : '');
      const item = { kind, color: MARK_COLOUR.test(raw) ? raw.toLowerCase() : kind === 'highlight' ? '#ffd23f' : '#e5484d' };
      if (kind === 'arrow') {
        for (const key of ['x1', 'y1', 'x2', 'y2']) item[key] = fit(need(mark, key), key[0] === 'x' ? width : height);
        item.line = new PyFloat(Math.min(Math.max(pyFloat(truthy(mark.line) ? mark.line : lineFor()), 1), 60));
        if (Math.hypot(item.x2 - item.x1, item.y2 - item.y1) < 2) continue;
      } else if (kind === 'text') {
        const text = pyStr(truthy(mark.text) ? mark.text : '').split(/\s+/).filter(Boolean).join(' ').slice(0, MARK_TEXT);
        if (!text) continue;
        Object.assign(item, { x: fit(need(mark, 'x'), width), y: fit(need(mark, 'y'), height), text });
        item.size = new PyFloat(Math.min(Math.max(pyFloat(truthy(mark.size) ? mark.size : sizeFor()), 6), 400));
      } else {
        let [x, y, w, h] = ['x', 'y', 'w', 'h'].map((key) => pyFloat(need(mark, key)));
        if (w < 0) [x, w] = [x + w, -w];
        if (h < 0) [y, h] = [y + h, -h];
        if (w < 2 || h < 2) continue;
        Object.assign(item, { x: fit(x, width), y: fit(y, height), w: new PyFloat(Math.min(w, 3 * span)), h: new PyFloat(Math.min(h, 3 * span)) });
        if (kind === 'box') item.line = new PyFloat(Math.min(Math.max(pyFloat(truthy(mark.line) ? mark.line : lineFor()), 1), 60));
      }
      out.push(item);
    } catch (error) {
      if (!(error instanceof PyErr)) throw error;
      continue;
    }
    if (out.length >= MARK_LIMIT) break;
  }
  return out;
}

function jpegPdf(pages) {
  const parts = [];
  const offsets = [];
  let size = 0;
  const put = (data) => {
    const bytes = typeof data === 'string' ? utf8(data) : data;
    parts.push(bytes);
    size += bytes.length;
  };
  const num = (value) => String(Math.round(value * 100) / 100);
  const object = (id, head, stream) => {
    offsets[id] = size;
    put(`${id} 0 obj\n${head}\n`);
    if (stream) {
      put('stream\n');
      put(stream);
      put('\nendstream\n');
    }
    put('endobj\n');
  };
  put(new Uint8Array([37, 80, 68, 70, 45, 49, 46, 52, 10, 37, 226, 227, 207, 211, 10]));
  const kids = pages.map((_, index) => `${3 + index * 3} 0 R`).join(' ');
  object(1, '<< /Type /Catalog /Pages 2 0 R >>');
  object(2, `<< /Type /Pages /Kids [${kids}] /Count ${pages.length} >>`);
  pages.forEach((page, index) => {
    const id = 3 + index * 3;
    const draw = utf8(`q ${num(page.w)} 0 0 ${num(page.h)} 0 0 cm /Im0 Do Q`);
    object(id, `<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${num(page.w)} ${num(page.h)}] /Resources << /XObject << /Im0 ${id + 2} 0 R >> >> /Contents ${id + 1} 0 R >>`);
    object(id + 1, `<< /Length ${draw.length} >>`, draw);
    object(id + 2, `<< /Type /XObject /Subtype /Image /Width ${page.pw} /Height ${page.ph} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${page.jpeg.length} >>`, page.jpeg);
  });
  const xref = size;
  const count = 3 + pages.length * 3;
  put(`xref\n0 ${count}\n0000000000 65535 f \n${offsets.slice(1).map((at) => `${String(at).padStart(10, '0')} 00000 n \n`).join('')}`);
  put(`trailer\n<< /Size ${count} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
  const out = new Uint8Array(size);
  let at = 0;
  for (const part of parts) {
    out.set(part, at);
    at += part.length;
  }
  return out;
}

function plainError(error) {
  const type = error instanceof PyErr ? error.type : '';
  if (type === 'FileNotFoundError') return 'That is not there any more';
  if (type === 'FileExistsError') return 'There is already something with that name here';
  if (type === 'PermissionError') return 'No access to that';
  if (type === 'OSError' && /^(Reconnect|Could not reach) [A-Z]/.test(String(error.message))) return error.message;
  return 'Could not do that';
}

function apiError(error) {
  if (error?.name === 'QuotaExceededError') return 'There is no room left on this device';
  if (!(error instanceof PyErr) && shut(error)) return 'No access to that';
  const type = error instanceof PyErr ? error.type : '';
  const text = String((error && error.message) || '');
  if ((type === 'ValueError' || isOSError(error)) && error.errno == null && /^[A-Z][^\\/:\n]*$/.test(text)) return text;
  if (isOSError(error)) return plainError(error);
  return 'Could not do that';
}

const saveError = (error) => (error instanceof PyErr || error?.name === 'QuotaExceededError' || shut(error) ? apiError(error) : 'This device did not answer');

const isOSError = (error) => error instanceof PyErr && ['OSError', 'FileNotFoundError', 'FileExistsError', 'PermissionError', 'IsADirectoryError', 'NotADirectoryError'].includes(error.type);

function kindOf(path) {
  const ext = suffixOf(path).toLowerCase();
  if (IMAGES.has(ext)) return 'image';
  if (DATAFILES.has(ext)) return 'data';
  if (['.txt', '.manicule', '.eb'].includes(ext)) return 'essay';
  if (ext === '.pdf') return 'pdf';
  if (ext === '.docx') return 'doc';
  return 'file';
}

function unseenName(name) {
  const lower = name.toLowerCase();
  return ['.', '~$', '$'].some((lead) => lower.startsWith(lead)) || SKIP_NAMES.has(lower) || ['.tmp', '.lnk', '.url', '.sys'].some((end) => lower.endsWith(end));
}

function deviceName() {
  const nav = globalThis.navigator;
  const agent = String(nav?.userAgent || '');
  if (/iPhone|iPod/.test(agent)) return 'this iPhone';
  if (/iPad/.test(agent) || (/Macintosh/.test(agent) && (nav?.maxTouchPoints || 0) > 1)) return 'this iPad';
  if (/Android|Mobile/.test(agent)) return 'this device';
  return 'this computer';
}

function deviceTitle() {
  const agent = String(globalThis.navigator?.userAgent || '');
  const kind = deviceName().slice(5);
  if (kind !== 'computer') return kind === 'device' ? 'Android' : kind;
  return ([['Edg', 'Edge'], ['OPR', 'Opera'], ['Firefox', 'Firefox'], ['Chrome', 'Chrome'], ['Safari', 'Safari']].find(([mark]) => agent.includes(`${mark}/`)) || [])[1] || 'Browser';
}

const travelling = (path) => under(ROOT, path) || under(BACKUPS, path) || under(OWN_TEMPLATES, path) || path === PREFS || path === CHECKS;

const ORDERS = { modified: (item) => -item.modified, size: (item) => -(item.size || 0), kind: (item) => item.ext || '' };

function naturally(a, b) {
  for (let at = 0; at < Math.min(a.length, b.length); at += 1) {
    if (a[at] === b[at]) continue;
    if (at % 2) {
      const one = a[at].replace(/^0+/, '');
      const two = b[at].replace(/^0+/, '');
      if (one === two) continue;
      return one.length - two.length || (one < two ? -1 : 1);
    }
    return a[at] < b[at] ? -1 : 1;
  }
  return a.length - b.length;
}

function ordered(items, by = '', rev = false) {
  const keys = new Map(items.map((item) => [item, item.name.toLowerCase().split(/([0-9]+)/)]));
  const out = [...items].sort((a, b) => naturally(keys.get(a), keys.get(b)));
  const order = Object.hasOwn(ORDERS, by) ? ORDERS[by] : null;
  if (order) out.sort((a, b) => (order(a) < order(b) ? -1 : order(a) > order(b) ? 1 : 0));
  if (rev) out.reverse();
  return [...out.filter((item) => item.dir), ...out.filter((item) => !item.dir)];
}

const nameKey = (a, b) => (a.toLowerCase() < b.toLowerCase() ? -1 : a.toLowerCase() > b.toLowerCase() ? 1 : a < b ? -1 : a > b ? 1 : 0);

export async function createApi(options = {}) {
  const space = Boolean(options.space);
  const plainStore = options.store || (await openStore(options.backend));
  const store = space ? new LinkedStore(plainStore) : plainStore;
  const links = space ? options.links || linksTable() : null;
  let backupHandle = null;
  let backupHome = null;
  let backupTimer = null;
  let backupRunning = null;
  const unsent = { all: true, paths: new Set() };
  if (links) {
    for (const [name, spots] of [['write', 1], ['append', 1], ['truncate', 1], ['remove', 1], ['copy', 2], ['move', 2]]) {
      const run = plainStore[name];
      plainStore[name] = async (...args) => {
        const out = await run.apply(plainStore, args);
        args.slice(0, spots).map(norm).filter(travelling).forEach((path) => unsent.paths.add(path));
        return out;
      };
    }
  }
  if (links) {
    try {
      for (const row of (await links.all()) || []) {
        if (!row || !row.handle || typeof row.at !== 'string') continue;
        if (row.at === BACKUP_AT) backupHandle = row.handle;
        else store.link(row.at, row.handle, row.name || basename(row.at));
      }
    } catch (error) {}
  }
  const cloudAuth = space ? options.cloudAuth || createAuth({ kv: options.cloudKv, keys: options.cloudKeys, fetch: options.cloudFetch }) : null;
  const cloudNotes = [];
  const cloudAt = (kind) => join(CLOUD_AT, CLOUD_NAMES[kind]);
  const cloudMount = (kind) => {
    const cloud = new CloudStore(provider(kind, cloudAuth), plainStore, { kv: cloudAuth.kv, device: options.device || 'web', wait: options.cloudWait, notice: (note) => cloudNotes.push(note) });
    store.mount(cloudAt(kind), cloud, CLOUD_NAMES[kind], async () => cloudAuth.usable(kind));
    return cloud;
  };
  if (cloudAuth) for (const kind of cloudAuth.connected()) cloudMount(kind);
  const baseClock = options.clock || (() => Date.now());
  let pinnedAt = null;
  const clock = () => (pinnedAt === null ? baseClock() : pinnedAt);
  const random = options.random || ((bytes) => Array.from(globalThis.crypto.getRandomValues(new Uint8Array(bytes)), (b) => b.toString(16).padStart(2, '0')).join(''));
  const device = options.device || deviceName();
  const assets = options.assets || (async () => null);
  const engine = options.engine || null;
  const tsa = options.tsa || null;
  const base = options.base || '/';
  const LOCAL = /^\/(api|file|thumb|mytemplates|export)\//;
  const routeOf = (path) => (base !== '/' && path.startsWith(base) && LOCAL.test(path.slice(base.length - 1)) ? path.slice(base.length - 1) : path);
  const exports = new Map();

  function setExport(name, bytes, type = mimeOf(name)) {
    const job = random(16);
    const jobs = [...exports].filter(([, made]) => made.at);
    jobs.forEach(([key, made], index) => (index < jobs.length + 1 - EXPORTS_KEPT || Date.now() - made.at > EXPORT_LIFE) && exports.delete(key));
    exports.set(`${job}/${basename(name)}`, { bytes, type, at: Date.now() });
    return job;
  }
  const S = { path: null, mine: [], stamp: 0, known: undefined, failed: false, books: new Map(), moves: new Map(), keep: FOREVER, notice: null, retitled: [], version: 0, saves: 0, wrote: null, starterCache: new Map() };
  let queue = Promise.resolve();
  let version = options.version || '';

  const shared = (task) => {
    const locks = globalThis.navigator?.locks;
    if (!locks?.request || typeof AbortController === 'undefined') return locks?.request ? locks.request('manicule-api', task) : task();
    const stop = new AbortController();
    const timer = setTimeout(() => stop.abort(), options.lockWait || 4000);
    return locks.request('manicule-api', { signal: stop.signal }, (lock) => {
      clearTimeout(timer);
      return task(lock);
    }).catch((error) => {
      clearTimeout(timer);
      if (error && error.name === 'AbortError' && stop.signal.aborted) return task(null);
      throw error;
    });
  };

  const exclusive = (task) => {
    const run = queue.then(() => shared(task));
    queue = run.catch(() => null);
    run.then(backupSoon, () => null);
    return run;
  };

  const seconds = () => clock() / 1000;
  const localParts = (when) => {
    const date = new Date(when * 1000);
    return [date.getFullYear(), date.getMonth() + 1, date.getDate(), date.getHours(), date.getMinutes(), date.getSeconds()];
  };
  const stampUtc = () => new Date(Math.floor(clock() / 1000) * 1000).toISOString().replace(/\.\d{3}Z$/, 'Z');

  const stat = (path) => store.stat(norm(path));
  const isFile = async (path) => {
    const found = await stat(path);
    return Boolean(found && !found.dir);
  };
  const isDir = async (path) => {
    const found = await stat(path);
    return Boolean(found && found.dir);
  };
  const exists = async (path) => Boolean(await stat(path));
  const readBytes = (path) => store.read(norm(path));
  const readText = async (path, sig = false) => {
    const raw = await readBytes(path);
    if (raw === null) return null;
    let text = isEssayPath(path) ? letters(raw) : fromUtf8(raw);
    if (sig && text.startsWith('\ufeff')) text = text.slice(1);
    return universal(text);
  };
  const mustText = async (path, sig = false) => {
    const text = await readText(path, sig);
    if (text === null) fail('FileNotFoundError', `No such file or directory: '${norm(path)}'`);
    return text;
  };
  const writeText = (path, text) => store.write(norm(path), utf8(text));
  const readJson = async (path, sig = false) => {
    const text = await readText(path, sig);
    if (text === null) fail('FileNotFoundError', `No such file or directory: '${norm(path)}'`);
    try {
      return JSON.parse(text);
    } catch (error) {
      fail('ValueError', 'Expecting value');
    }
  };
  const readJsonOr = async (path, fallback, sig = false) => {
    try {
      return await readJson(path, sig);
    } catch (error) {
      return fallback;
    }
  };
  const writeJson = (path, data, indent = null) => writeText(path, pyDumps(data, { indent }));

  async function walk(folder) {
    const out = [];
    const visit = async (dir) => {
      const items = (await store.list(dir)) || [];
      items.sort((a, b) => nameKey(a.name, b.name));
      for (const item of items) {
        const path = join(dir, item.name);
        out.push({ ...item, path });
        if (item.dir) await visit(path);
      }
    };
    await visit(norm(folder));
    return out;
  }

  const sortPaths = (items) => [...items].sort((a, b) => {
    const x = parts(a).map((part) => part.toLowerCase());
    const y = parts(b).map((part) => part.toLowerCase());
    for (let i = 0; i < Math.min(x.length, y.length); i += 1) if (x[i] !== y[i]) return x[i] < y[i] ? -1 : 1;
    return x.length - y.length;
  });

  const sidecars = (essay) => ({
    'board.json': withName(essay, `${stemOf(essay)}.board.json`),
    evidence: withName(essay, `${stemOf(essay)}.evidence`),
    linked: withName(essay, `${stemOf(essay)}.linked`),
    'record.jsonl': withName(essay, `${stemOf(essay)}.record.jsonl`),
    'maps.jsonl': withName(essay, `${stemOf(essay)}.maps.jsonl`),
    'received.json': withName(essay, `${stemOf(essay)}.received.json`),
  });
  const recordPath = (essay) => sidecars(essay)['record.jsonl'];
  const boardFile = (essay) => sidecars(essay)['board.json'];
  const evidenceFolder = (essay) => sidecars(essay).evidence;

  const versionsFolder = (path) => join(BACKUPS, `${cp(stemOf(path).replace(/[^A-Za-z0-9 _-]+/g, ''), 40)}-${sha1(norm(path).toLowerCase()).slice(0, 8)}`);
  const thumbName = (path) => `${sha1(norm(path).toLowerCase()).slice(0, 16)}.png`;
  async function thumbUrl(path) {
    const found = await stat(join(THUMBS, thumbName(path)));
    if (!found || found.dir) return '';
    return `${base}thumb/${thumbName(path)}?t=${Math.trunc(found.mtime)}`;
  }

  async function freshVersions(path) {
    await store.remove(versionsFolder(norm(path)));
  }

  async function carry(source, target, move = false) {
    const made = sidecars(target);
    for (const [name, item] of Object.entries(sidecars(source))) {
      if (!(await exists(item)) || (await exists(made[name]))) continue;
      try {
        if (move) await store.move(item, made[name]);
        else await store.copy(item, made[name]);
      } catch (error) {}
    }
  }

  async function follow(moved) {
    for (const [old, fresh] of Object.entries(moved)) {
      S.moves.delete(fresh);
      S.moves.set(old, fresh);
      for (const [path, book] of [...S.books]) {
        if (path !== old && !path.startsWith(`${old}/`)) continue;
        S.books.delete(path);
        S.books.set(fresh + path.slice(old.length), { ...book, path: fresh + path.slice(old.length) });
      }
      handle.forgotten?.(old);
    }
    for (const item of await shelf.all()) {
      const target = await settled(item.path);
      if (target !== item.path) await shelf.move(item.path, target).catch(() => null);
    }
  }

  function unfollow(path) {
    for (const [old, fresh] of [...S.moves]) if (fresh === path || under(path, fresh)) S.moves.delete(old);
    handle.forgotten?.(path);
  }

  async function shiftPaths(moved) {
    if (!Object.keys(moved).length) return;
    await follow(moved);
    const shift = (item) => {
      for (const [old, fresh] of Object.entries(moved)) {
        if (item === old || item.startsWith(`${old}/`) || item.startsWith(`${old}#`)) return fresh + item.slice(old.length);
      }
      return item;
    };
    const deep = (value, nested = true) => {
      if (Array.isArray(value)) return value.map((item) => deep(item));
      if (isDict(value)) {
        const out = {};
        for (const [key, item] of Object.entries(value)) out[shift(key)] = deep(item);
        return out;
      }
      if (typeof value === 'string') {
        if (nested && '[{'.includes(value.slice(0, 1))) {
          try {
            return pyDumps(deep(JSON.parse(value)), { compact: true });
          } catch (error) {
            return shift(value);
          }
        }
        return shift(value);
      }
      return value;
    };
    const files = ((await store.list(DATA)) || []).filter((item) => !item.dir && item.name.toLowerCase().endsWith('.json') && item.name !== 'running.json').map((item) => item.name).sort(cpCompare);
    for (const name of files) {
      const file = join(DATA, name);
      let before;
      try {
        before = await readJson(file, true);
      } catch (error) {
        continue;
      }
      const after = deep(before, file === PREFS);
      if (pyDumps(after) !== pyDumps(before)) {
        if (file === PREFS && isDict(after)) after['studio.prefs-changed'] = String(Math.trunc(clock()));
        await writeJson(file, after);
      }
    }
  }

  async function stored() {
    let items;
    try {
      items = (await exists(RECENT)) ? await readJson(RECENT, true) : [];
    } catch (error) {
      items = [];
    }
    if (typeof items === 'string') items = [items];
    return Array.isArray(items) ? items.filter((item) => typeof item === 'string') : [];
  }

  async function hiddenSet() {
    let items;
    try {
      items = (await exists(HIDDEN)) ? await readJson(HIDDEN, true) : [];
    } catch (error) {
      items = [];
    }
    return new Set((Array.isArray(items) ? items : []).filter((item) => typeof item === 'string'));
  }

  async function waiting(bundle, essays) {
    const stem = cleanStem(stemOf(bundle));
    return !(await exists(withSuffix(bundle, '.txt'))) && !(await exists(join(essays, stem, `${stem}.txt`)));
  }

  async function essayFiles(folder) {
    const found = (await walk(folder)).filter((item) => !item.dir);
    const copies = found.filter((item) => item.name === kit.NOTE).map((item) => dirname(item.path));
    const all = copies.length ? found.filter((item) => !copies.some((at) => under(at, item.path))) : found;
    const out = all.filter((item) => item.name.toLowerCase().endsWith('.txt'));
    for (const extension of EXTENSIONS) {
      for (const item of all) if (suffixOf(item.name).toLowerCase() === extension && (await waiting(item.path, folder))) out.push(item);
    }
    return out;
  }

  async function everything(keepHidden = false) {
    const hidden = keepHidden ? new Set() : await hiddenSet();
    const found = [];
    for (const item of await stored()) if ((await isFile(item)) && !hidden.has(item)) found.push(item);
    const own = (await isDir(ROOT)) ? (await essayFiles(ROOT)).filter((file) => ![BACKUPS, DATA].some((skip) => under(skip, file.path))) : [];
    for (const at of await linkedOpen()) {
      try {
        own.push(...(await essayFiles(at)).filter((file) => !/\/(backups?|\.trash|node_modules)\//i.test(file.path)));
      } catch (error) {}
    }
    own.sort((a, b) => b.mtime - a.mtime);
    const before = new Set(found);
    for (const file of own) {
      if (before.has(file.path) || hidden.has(file.path)) continue;
      before.add(file.path);
      found.push(file.path);
    }
    return found;
  }

  async function linkedOpen() {
    if (!space || !store.links) return [];
    const open = [];
    for (const [at, link] of store.links) {
      if (link.cloud) {
        if (!(await link.ready())) continue;
        try {
          const found = await store.stat(join(at, 'Manicule'));
          if (found && found.dir) open.push(join(at, 'Manicule'));
        } catch (error) {}
        continue;
      }
      let granted = link.ok;
      if (!granted && typeof link.handle.queryPermission === 'function') {
        try {
          granted = (await link.handle.queryPermission({ mode: 'readwrite' })) === 'granted';
        } catch (error) {
          granted = false;
        }
        if (granted) link.ok = true;
      }
      if (granted) open.push(at);
    }
    return open;
  }

  async function essayTitle(path) {
    if (isBundle(path)) {
      const raw = await readBytes(path);
      return raw ? bundleTitle(raw) : '';
    }
    if (!isEssayPath(path)) return '';
    const text = await readText(path, true);
    if (text === null) return '';
    const title = displayTitle(cp(text, 8192));
    return !title || GENERIC_TITLES.has(title.toLowerCase()) || PLACEHOLDER_TITLE.test(title) ? stemOf(path) : title;
  }

  async function details(paths) {
    const out = {};
    for (const item of paths) {
      const found = await stat(item);
      const text = isEssayPath(item) ? await readText(item, true) : null;
      out[item] = { thumb: await thumbUrl(item), modified: found ? found.mtime / 1000 : 0, title: await essayTitle(item), ...(text !== null ? essayFacts(cp(text, 8192)) : {}) };
    }
    return out;
  }

  async function library() {
    const out = [];
    for (const item of (await everything(true)).slice(0, 500)) {
      const found = await stat(item);
      if (!found) continue;
      const title = await essayTitle(item);
      out.push({ path: item, name: title || stemOf(item), file: stemOf(item), folder: basename(dirname(item)), modified: found.mtime / 1000, thumb: await thumbUrl(item), title });
    }
    return out;
  }

  async function forget(path) {
    const hidden = await hiddenSet();
    hidden.add(String(path));
    await writeJson(HIDDEN, sortedStrings(hidden));
    await writeJson(RECENT, (await stored()).filter((item) => item !== String(path)));
  }

  async function remember(path) {
    const hidden = await hiddenSet();
    if (hidden.has(String(path))) {
      hidden.delete(String(path));
      await writeJson(HIDDEN, sortedStrings(hidden));
    }
    const items = [String(path)];
    for (const item of await stored()) if (item !== String(path) && (await isFile(item))) items.push(item);
    await writeJson(RECENT, items.slice(0, 8));
  }

  const sameText = (text) => universal(text).replace(/^\ufeff+/, '').replace(new RegExp(`[${SP}]+$`, 'u'), '');

  const rev = (text) => sha1(sameText(text)).slice(0, 16);

  async function disk() {
    if (!S.path) return null;
    return readText(S.path, true);
  }

  function wrote(text, book = S) {
    book.known = text;
    book.mine = [...book.mine, sameText(text)].slice(-30);
  }

  function bookOf(path) {
    if (S.path && sameFile(path, S.path)) return S;
    const at = norm(path);
    if (!S.books.has(at)) S.books.set(at, { path: at, known: '', mine: [], stamp: 0, failed: false });
    while (S.books.size > 40) S.books.delete(S.books.keys().next().value);
    return S.books.get(at);
  }

  function changedElsewhere(found, { known, mine } = S, base = null) {
    if (found === null || known === undefined || known === null || (base && rev(found) === base)) return false;
    const clean = sameText(found);
    return clean !== sameText(known) && (Boolean(base) || !mine.includes(clean));
  }

  async function settled(raw) {
    let path = norm(raw);
    if (await exists(path)) {
      S.moves.delete(path);
      return path;
    }
    for (let turns = 0; turns < 20; turns += 1) {
      const from = [...S.moves.keys()].find((old) => path === old || path.startsWith(`${old}/`));
      if (!from) break;
      path = S.moves.get(from) + path.slice(from.length);
    }
    return path;
  }

  async function writeEssay(path, text) {
    await store.write(norm(path), utf8(text));
  }

  async function keepCopy(text, label, path = S.path) {
    for (let number = 1; ; number += 1) {
      const target = withName(path, `${stemOf(path)} (${label}${number > 1 ? ` ${number}` : ''}).txt`);
      if (!(await exists(target))) await writeText(target, text);
      else if (sameText((await readText(target)) || '') !== sameText(text)) continue;
      return target;
    }
  }

  function lost(before, after) {
    const short = Math.min(before.length, after.length);
    let head = 0;
    while (head < short && before[head] === after[head]) head += 1;
    let tail = 0;
    while (tail < short - head && before[before.length - 1 - tail] === after[after.length - 1 - tail]) tail += 1;
    return before.length - head - tail;
  }

  const shelf = {
    file: (path) => join(UNSAVED, `${sha1(norm(path)).slice(0, 16)}.json`),
    async load(file) {
      const item = await readJsonOr(file, null);
      return isDict(item) && typeof item.path === 'string' ? item : null;
    },
    async get(path) {
      const item = await shelf.load(shelf.file(path));
      return item && typeof item.text === 'string' ? item : null;
    },
    put: (path, text, at = 0) => store.write(shelf.file(path), utf8(JSON.stringify({ path: norm(path), text, at: Math.trunc(Number(at) || clock()) }))),
    async suggest(path, text, at) {
      const held = await shelf.load(shelf.file(path));
      if (held && (held.answered === rev(text) || (typeof held.text === 'string' && held.at >= at))) return;
      await shelf.put(path, text, at);
    },
    async drop(path, answered = null) {
      try {
        if (answered === null) await store.remove(shelf.file(path));
        else await store.write(shelf.file(path), utf8(JSON.stringify({ path: norm(path), answered: rev(answered) })));
      } catch (error) {}
    },
    async move(old, fresh) {
      const item = await shelf.get(old);
      if (!item) return;
      await shelf.put(fresh, item.text, item.at);
      await shelf.drop(old);
    },
    async all() {
      const out = [];
      for (const file of (await store.list(UNSAVED)) || []) {
        const item = file.name.endsWith('.json') ? await shelf.load(join(UNSAVED, file.name)) : null;
        if (item && typeof item.text === 'string') out.push(item);
      }
      return out.sort((a, b) => b.at - a.at);
    },
  };

  const openings = new Map();

  const history = {
    moment: (name, mtime) => {
      const found = /^(\d{4})-(\d{2})-(\d{2}) (\d{2})-(\d{2})-(\d{2})$/.exec(stemOf(name).slice(0, 19));
      if (!found) return mtime / 1000;
      const [, y, mo, d, h, mi, s] = found.map(Number);
      return new Date(y, mo - 1, d, h, mi, s).getTime() / 1000;
    },
    shown: (file) => (Math.abs(file.mtime / 1000 - file.when) < 2 * WINDOW ? file.mtime / 1000 : file.when),
    async snapshots(folder) {
      const items = ((await store.list(folder)) || []).filter((item) => !item.dir && item.name.toLowerCase().endsWith('.txt')).map((item) => ({ ...item, path: join(folder, item.name), when: history.moment(item.name, item.mtime) }));
      return items.sort((a, b) => a.when - b.when || cpCompare(stemOf(a.name), stemOf(b.name)));
    },
    async time(folder, name) {
      const file = basename(String(name));
      const { mtime } = await stat(join(folder, file));
      return history.shown({ mtime, when: history.moment(file, mtime) });
    },
    async latest(folder) {
      for (const file of (await history.snapshots(folder)).reverse()) {
        const text = (await readText(file.path)) || '';
        if (!isBlank(text)) return [text, file.mtime];
      }
      return null;
    },
    async load(folder) {
      let data;
      try {
        data = await readJson(join(folder, 'history.json'));
      } catch (error) {
        data = {};
      }
      if (!isDict(data)) data = {};
      for (const key of ['names', 'notes', 'stats']) if (!isDict(data[key])) data[key] = {};
      if (!Array.isArray(data.sealed)) data.sealed = [];
      return data;
    },
    async store(folder, data) {
      const names = new Set((await history.snapshots(folder)).map((item) => item.name));
      for (const key of ['names', 'notes', 'stats']) data[key] = Object.fromEntries(Object.entries(data[key]).filter(([name]) => names.has(name)));
      data.sealed = data.sealed.filter((name) => names.has(name));
      await writeText(join(folder, 'history.json'), pyDumps(data, { indent: 1 }));
    },
    freshName: async (folder, when) => {
      const [y, mo, d, h, mi, s] = localParts(when);
      const stem = `${y}-${pad(mo)}-${pad(d)} ${pad(h)}-${pad(mi)}-${pad(s)}`;
      let target = join(folder, `${stem}.txt`);
      let number = 2;
      while (await exists(target)) {
        target = join(folder, `${stem}~${number}.txt`);
        number += 1;
      }
      return target;
    },
    async snapshot(folder, source, keep = FOREVER, { force = false, seal = false, note = null } = {}) {
      await store.mkdir(folder);
      const data = await history.load(folder);
      const files = await history.snapshots(folder);
      const now = seconds();
      const began = openings.get(folder);
      const last = files.find((item) => item.name === began?.name) || files[files.length - 1] || null;
      const before = last ? (await readText(last.path)) || '' : '';
      if (last && before === source) {
        if (seal && !data.sealed.includes(last.name)) {
          data.sealed.push(last.name);
          await history.store(folder, data);
        }
        return last.name;
      }
      const open = last !== null && !force && !seal && note === null && last.name === began?.name && Math.abs(now - began.at) < WINDOW && lost(before, source) < WORTH && !(last.name in data.names) && !(last.name in data.notes) && !data.sealed.includes(last.name);
      const target = open ? last.path : await history.freshName(folder, now);
      await writeText(target, source);
      if (!open) openings.set(folder, { name: basename(target), at: now });
      if (seal || force) data.sealed.push(basename(target));
      if (note !== null) data.notes[basename(target)] = note;
      if ((await history.prune(folder, data, keep, now)) || !open) await history.store(folder, data);
      return basename(target);
    },
    async prune(folder, data, keep, now = null) {
      now = now || seconds();
      const files = await history.snapshots(folder);
      if (files.length < 3) return false;
      const chosen = new Set([files[0].name, files[files.length - 1].name, ...Object.keys(data.names)]);
      const buckets = new Map();
      for (const file of files) {
        const age = now - file.when;
        if (age < HOUR) chosen.add(file.name);
        else if (age < DAY) buckets.set(`hour:${Math.floor(file.when / HOUR)}`, file.name);
        else if (keep >= FOREVER || age < keep * DAY) buckets.set(`day:${localParts(file.when).slice(0, 3).join('-')}`, file.name);
      }
      buckets.forEach((name) => chosen.add(name));
      const dropped = files.filter((file) => !chosen.has(file.name));
      for (const file of dropped) await store.remove(file.path);
      return dropped.length > 0;
    },
    async listing(folder) {
      if (!(await isDir(folder))) return [];
      const data = await history.load(folder);
      const files = await history.snapshots(folder);
      const out = [];
      const texts = new Map();
      let previous = null;
      let dirty = false;
      for (const file of files) {
        const key = `w3:${file.mtime}:${file.size}:${previous ? previous[0] : ''}:${previous ? previous[1] : ''}`;
        let cached = data.stats[file.name];
        if (!isDict(cached) || cached.key !== key) {
          const text = texts.get(file.name) ?? (await mustText(file.path));
          let added = 0;
          let removed = 0;
          if (previous) [added, removed] = changes(texts.get(previous[0]) ?? (await mustText(join(folder, previous[0]))), text);
          cached = { key, words: await countWords(text), added, removed };
          data.stats[file.name] = cached;
          texts.set(file.name, text);
          dirty = true;
        }
        out.push({ name: file.name, time: history.shown(file), words: cached.words, added: cached.added, removed: cached.removed, label: data.names[file.name] ?? '', note: data.notes[file.name] ?? null, first: previous === null });
        previous = [file.name, file.mtime];
      }
      if (dirty) {
        try {
          await history.store(folder, data);
        } catch (error) {}
      }
      return out.reverse();
    },
    async merge(source, target) {
      const mine = await history.load(source);
      const data = await history.load(target);
      for (const file of await history.snapshots(source)) {
        let name = file.name;
        for (let number = 2; await exists(join(target, name)); number += 1) name = `${stemOf(file.name)}~${number}.txt`;
        await store.move(file.path, join(target, name));
        for (const key of ['names', 'notes']) if (file.name in mine[key]) data[key][name] = mine[key][file.name];
        if (mine.sealed.includes(file.name)) data.sealed.push(name);
      }
      await history.store(target, data);
      await store.remove(source);
    },
    async read(folder, name) {
      const file = join(folder, basename(String(name)));
      if (suffixOf(file) !== '.txt' || !(await isFile(file))) fail('FileNotFoundError', 'This version is no longer kept');
      return mustText(file);
    },
    async rename(folder, name, label) {
      await history.read(folder, name);
      const data = await history.load(folder);
      const clean = cp(pyStrip(pyStr(truthy(label) ? label : '').replace(SPACES, ' ')), 80);
      if (clean) data.names[basename(String(name))] = clean;
      else delete data.names[basename(String(name))];
      await history.store(folder, data);
    },
    async restore(folder, name, current, keep = FOREVER) {
      const text = await history.read(folder, name);
      const when = await history.time(folder, name);
      if (pyStrip(current)) await history.snapshot(folder, current, keep, { note: { kind: 'before' } });
      await history.snapshot(folder, text, keep, { note: { kind: 'restored', from: new PyFloat(when) } });
      return text;
    },
  };

  async function countWords(text) {
    if (engine && engine.words) {
      try {
        return await engine.words(text);
      } catch (error) {}
    }
    return findAll(PROSE_WORD, prose(text)).length;
  }

  async function historyFolder(path = S.path) {
    const folder = versionsFolder(path);
    await store.mkdir(folder);
    return folder;
  }

  async function backup(source, force = false, path = S.path) {
    if (!path || !pyStrip(source) || S.keep <= 0) return false;
    try {
      await history.snapshot(await historyFolder(path), source, S.keep, { force });
      return true;
    } catch (error) {
      return false;
    }
  }

  async function keepAside(path, text) {
    const book = bookOf(path);
    try {
      const held = await shelf.get(path);
      if (held && !book.failed) await backup(held.text, true, path);
      if (!held || held.text !== text) await shelf.put(path, text);
      book.failed = true;
    } catch (error) {}
  }

  async function put(path, source) {
    try {
      await writeEssay(path, source);
    } catch (error) {
      await keepAside(path, source);
      throw error;
    }
  }

  async function landed(path, source) {
    const book = bookOf(path);
    wrote(source, book);
    if (book.failed) await shelf.drop(path);
    book.failed = false;
  }

  async function save(source, leaving = false, stamp = 0, owner = null, base = null) {
    const path = truthy(owner) ? await settled(owner) : S.path;
    if (!path) return { ok: false, stale: true };
    if (!(S.path && sameFile(path, S.path)) && (!isEssayPath(path) || !(await isFile(path)))) return { ok: false, stale: true };
    const book = bookOf(path);
    stamp = pyFloat(truthy(stamp) ? stamp : 0);
    if (stamp && book.stamp - 60000 < stamp && stamp < book.stamp) return { ok: true, late: true };
    const found = await readText(path, true);
    if (changedElsewhere(found, book, base) && sameText(found) !== sameText(source)) return leaving ? { ok: true, copy: stemOf(await keepCopy(source, device, path)) } : { ok: false, conflict: true };
    if (found === null || sameText(found) !== sameText(source)) await put(path, source);
    if (stamp) book.stamp = stamp;
    if (S.path && sameFile(path, S.path)) Object.assign(S, { wrote: source, saves: S.saves + 1 });
    await landed(path, source);
    await backup(source, false, path);
    return { ok: true, rev: rev(source) };
  }

  async function resolve(mode, source, owner = null) {
    const path = truthy(owner) ? await settled(owner) : S.path;
    if (!path) fail('ValueError', 'The document is not there any more');
    const found = await readText(path, true);
    if (found !== null && mode === 'theirs') {
      if (!(await backup(source, true, path))) await keepCopy(source, device, path);
      wrote(found, bookOf(path));
      return { ok: true, source: found, rev: rev(found) };
    }
    const copy = found === null ? '' : stemOf(await keepCopy(found, 'other version', path));
    await put(path, source);
    await landed(path, source);
    await backup(source, false, path);
    return { ok: true, rev: rev(source), ...(copy ? { copy } : {}) };
  }

  async function freshFile(stem, text, came = '') {
    const gone = Boolean(came) && !(await exists(came));
    let target = join(ROOT, `${stem}.txt`);
    for (let number = 2; await exists(target); number += 1) target = join(ROOT, `${stem} ${number}.txt`);
    await writeText(target, text);
    if (!gone || came !== target) await freshVersions(target);
    if (gone) await moveVersions(came, target);
    return target;
  }

  async function saveAside(source, owner) {
    const path = truthy(owner) ? await settled(owner) : S.path || '/Document.txt';
    const made = await freshFile(`${stemOf(path)} copy`, source);
    await shelf.drop(path);
    await open(made);
  }

  async function unsaved(body) {
    const path = await settled(body.path ?? '');
    if (!isEssayPath(path)) return { ok: false };
    if (typeof body.source === 'string') {
      if (isBlank(body.source)) return { ok: true };
      if (!(await reachable(path))) return { ok: false };
      const text = sameText(body.source);
      const beside = withName(path, `${stemOf(path)} (${device}).txt`);
      const known = sameText((await readText(path, true)) || '') === text || (await wasHere(path, text, utf8(body.source).length)) || sameText((await readText(beside)) || '') === text || (await wasDeleted(path, text));
      if (known) return { ok: true };
      const before = await shelf.get(path);
      if (before && sameText(before.text) !== text) await backup(before.text, true, path);
      await shelf.suggest(path, body.source, Number(body.at) || clock());
      return { ok: true };
    }
    const held = await shelf.get(path);
    if (truthy(body.restore)) {
      if (!held) return { error: 'Nothing to restore' };
      await open(await freshFile(stemOf(path), held.text, path));
      await shelf.drop(path);
      return snapshot();
    }
    if (held && (await isFile(path)) && !(await wasHere(path, sameText(held.text), utf8(held.text).length))) {
      await backup(held.text, true, path);
      await backup((await readText(path, true)) || '', true, path);
    }
    await shelf.drop(path, held ? held.text : null);
    return { ok: true };
  }

  async function offer(path, text) {
    const held = await shelf.get(path);
    if (!held) return null;
    if (sameText(held.text) === sameText(text)) {
      await shelf.drop(path);
      return null;
    }
    const found = await stat(path);
    return { source: held.text, at: held.at, newer: !isBlank(text) && Boolean(found) && found.mtime > held.at + 1000 };
  }

  async function offers() {
    const out = [];
    for (const held of await shelf.all()) {
      const text = await readText(held.path, true).catch(() => '');
      if (text !== null && !(await offer(held.path, text))) continue;
      out.push({ path: held.path, name: (await essayTitle(held.path).catch(() => null)) || stemOf(held.path), at: held.at, gone: text === null && (await reachable(held.path)) });
    }
    return out;
  }

  async function keepOriginal(path, data) {
    for (const item of (await store.list(ORIGINALS)) || []) {
      if (item.size !== data.length) continue;
      const kept = await store.read(join(ORIGINALS, item.name));
      if (kept && kept.every((sign, at) => sign === data[at])) return;
    }
    const [y, mo, d, h, mi, s] = localParts(seconds());
    await store.write(join(ORIGINALS, `${stemOf(path).slice(0, 80)} ${y}-${pad(mo)}-${pad(d)} ${pad(h)}.${pad(mi)}.${pad(s)}.txt`), data);
  }

  async function arrive(path) {
    const data = await readBytes(path);
    if (data === null) fail('FileNotFoundError', `File not found: ${path}`);
    const text = universal(letters(data)).replace(/^\ufeff/, '');
    if (noise(data, text)) fail('ValueError', 'This file is not a document Manicule can open');
    try {
      if (isBlank(text)) {
        const last = await history.latest(versionsFolder(path));
        if (last) await shelf.suggest(path, ...last);
      } else if (!modern(data)) {
        await keepOriginal(path, data);
        if (sure(data)) await writeEssay(path, text);
        else S.notice = 'This file uses an old text format. The original is kept';
      }
    } catch (error) {}
  }

  async function wasDeleted(path, text) {
    for (const token of await heldTokens()) {
      if ((await readJsonOr(join(DELETED, token, 'origin.json'), {})).path === path && sameText((await readText(join(DELETED, token, basename(path)))) || '') === text) return true;
    }
    return false;
  }

  async function claim(raw) {
    const path = await settled(raw);
    if ((S.path && sameFile(path, S.path)) || !isEssayPath(path) || !(await isFile(path))) return;
    const book = bookOf(path);
    if (S.path) leave();
    Object.assign(S, book);
  }

  async function freeStem(source, name) {
    for (let number = 1; number < 1000; number += 1) {
      const target = withName(source, number === 1 ? `${name}.txt` : `${name} ${number}.txt`);
      if (sameFile(target, source)) return null;
      const taken = [target, ...Object.values(sidecars(target)), ...EXTENSIONS.map((extension) => withSuffix(target, extension))];
      let free = true;
      for (const item of taken) if (await exists(item)) free = false;
      if (free && !(await exists(versionsFolder(target)))) return target;
    }
    return null;
  }

  async function retitle(path) {
    const source = path ? norm(path) : null;
    if (!source || suffixOf(source).toLowerCase() !== '.txt' || !UNTITLED.test(stemOf(source)) || !(await isFile(source))) return null;
    if (!under(ROOT, source)) return null;
    const text = await readText(source, true);
    if (text === null) return null;
    const name = titleStem(cp(text, 8192));
    const target = name ? await freeStem(source, name) : null;
    if (!target) return null;
    const versions = versionsFolder(source);
    const made = sidecars(target);
    const moves = [[source, target]];
    for (const [key, item] of Object.entries(sidecars(source))) if (await exists(item)) moves.push([item, made[key]]);
    for (const extension of EXTENSIONS) if (await isFile(withSuffix(source, extension))) moves.push([withSuffix(source, extension), withSuffix(target, extension)]);
    const done = [];
    try {
      for (const [old, fresh] of moves) {
        if (await exists(fresh)) fail('FileExistsError', fresh);
        await store.move(old, fresh);
        done.push([old, fresh]);
      }
    } catch (error) {
      for (const [old, fresh] of done.reverse()) {
        try {
          await store.move(fresh, old);
        } catch (inner) {}
      }
      return null;
    }
    if (S.path && sameFile(S.path, source)) S.path = target;
    if ((await isDir(versions)) && !(await exists(versionsFolder(target)))) {
      try {
        await store.move(versions, versionsFolder(target));
      } catch (error) {}
    }
    await moveThumb(source, target);
    await shiftPaths({ [source]: target });
    S.retitled.push([source, target]);
    return target;
  }

  async function received(essay) {
    if (!essay) return null;
    const marker = sidecars(essay)['received.json'];
    if (!(await isFile(marker))) return null;
    const note = loadJson(await readText(marker)) || {};
    const source = truthy(note.from) ? norm(pyStr(note.from)) : '';
    let checked = truthy(note.from) && (await isFile(source)) ? verifyBundle(await readBytes(source), tsa) : note.verify;
    if (!isDict(checked)) checked = { ok: false, code: '', reasons: ['This copy could not be checked'] };
    return { name: pyStr(truthy(note.name) ? note.name : ''), verify: checked };
  }

  async function unpack(source, parent) {
    const stem = cleanStem(stemOf(source));
    const zip = readZip(await readBytes(source));
    if (zip.infos.some((info) => !safeName(info.name))) fail('ValueError', 'This file is not safe to open');
    const names = new Set(zip.infos.map((info) => info.name));
    if (!names.has('essay.txt') || !names.has('manifest.json')) fail('ValueError', NOT_OURS);
    const whole = (name) => zip.take(name) ?? fail('ValueError', DAMAGED);
    const manifest = loadJson(whole('manifest.json')) || {};
    if (manifest.format !== 'eb') fail('ValueError', NOT_OURS);
    if (zip.infos.reduce((sum, info) => sum + info.size, 0) > LIMIT) fail('ValueError', 'This file is too large to open');
    await store.mkdir(parent);
    const temp = join(parent, `.opening-${random(4)}`);
    try {
      for (const info of zip.infos) {
        const relative = info.dir ? null : destination(info.name, stem);
        if (relative === null) continue;
        const target = join(temp, relative);
        if (!under(temp, target)) fail('ValueError', 'This file is not safe to open');
        const data = info.name === 'essay.txt' ? whole(info.name) : zip.take(info.name);
        if (data !== null) await store.write(target, data);
      }
      const links = carried(manifest.links, names, stem);
      if (links.size) await store.write(join(temp, `${stem}.linked`, 'map.json'), dumps(Object.fromEntries(links)));
      await store.mkdir(temp);
      let folder = join(parent, stem);
      let number = 2;
      while (await exists(folder)) {
        folder = join(parent, `${stem} (${number})`);
        number += 1;
      }
      await store.move(temp, folder);
      return join(folder, `${stem}.txt`);
    } catch (error) {
      await store.remove(temp);
      throw error;
    }
  }

  async function openBundle(path) {
    const checked = verifyBundle(await readBytes(path), tsa);
    const essay = await unpack(path, ROOT);
    await writeText(sidecars(essay)['received.json'], pyDumps({ from: norm(path), name: basename(path), verify: checked }));
    await freshVersions(essay);
    return [essay, checked];
  }

  async function bundleAssets(essay, text) {
    const folder = dirname(essay);
    const siblings = ((await store.list(folder)) || []).filter((item) => !item.dir && item.name.toLowerCase().endsWith('.txt') && join(folder, item.name) !== essay && !item.name.startsWith('.'));
    const alone = !siblings.length;
    const out = [];
    for (const name of FOLDERS) {
      const base = join(folder, name);
      if (!(await isDir(base))) continue;
      const files = (await walk(base)).filter((item) => !item.dir);
      for (const file of sortPaths(files.map((item) => item.path))) {
        const relative = file.slice(folder.length + 1);
        if (alone || text.includes(relative)) out.push([relative, file]);
      }
    }
    return out;
  }

  async function append(essay, event) {
    const kind = pyStr(truthy(event.kind) ? event.kind : '');
    if (!KINDS.includes(kind)) fail('ValueError', `Unknown record event: ${kind}`);
    const target = recordPath(essay);
    const raw = (await readBytes(target)) || new Uint8Array();
    const end = raw.length;
    const lastNl = raw.lastIndexOf(10);
    const keep = lastNl + 1;
    if (keep < end) await store.truncate(target, keep);
    const prevStart = lastNl < 0 ? 0 : raw.lastIndexOf(10, lastNl - 1) + 1;
    const line = lastNl < 0 ? '' : fromUtf8(raw.slice(prevStart, lastNl));
    let prev = '';
    if (pyStrip(line)) {
      const found = parsed(line);
      prev = isDict(found) ? ('hash' in found ? pyStr(found.hash) : '') : '';
    }
    let detail = event.detail ?? null;
    if (isDict(detail) && 'text' in detail) detail = settle(recordEvents(universal(fromUtf8(raw.slice(0, keep)))), kind, detail);
    const entry = { t: Math.trunc(clock()), kind, words: whole(event.words), delta: whole(event.delta), detail: mend(detail), prev };
    entry.hash = digest(entry);
    await store.append(target, utf8(`${canonical(entry)}\n`));
    return entry;
  }

  async function gather(essay, text, packed) {
    const seen = await callEngine('/api/links', { path: essay, source: text }, null);
    const links = new Map();
    const linked = new Map();
    const problems = new Map();
    const numbers = new Map();
    const folder = dirname(essay);
    for (const [key, found] of Array.isArray(seen) ? seen : []) {
      if (!key || links.has(key) || problems.has(key)) continue;
      if (found === null) {
        problems.set(key, 'missing');
        continue;
      }
      const place = norm(found);
      const relative = under(folder, place) ? place.slice(folder.length + 1) : null;
      if (relative !== null && packed.has(relative)) {
        if (key !== relative) links.set(key, relative);
        continue;
      }
      if (!numbers.has(place)) {
        const bytes = under(ROOT, place) ? await readBytes(place) : null;
        if (bytes === null) {
          problems.set(key, 'blocked');
          continue;
        }
        numbers.set(place, `${LINKED_DIR}/${numbers.size + 1}/${leaf(basename(place))}`);
        linked.set(numbers.get(place), bytes);
      }
      links.set(key, numbers.get(place));
    }
    return { links, linked, problems: [...problems] };
  }

  async function linkedMap(essay) {
    const folder = sidecars(essay).linked;
    const found = loadJson(await readText(join(folder, 'map.json')));
    const mapped = new Map();
    for (const [key, value] of isDict(found) ? Object.entries(found) : []) {
      const steps = typeof value === 'string' ? value.split('/') : [];
      if (steps.length < 2 || steps.some((step) => !step || step === '.' || step === '..' || step.includes('\\') || step.includes(':'))) continue;
      if (steps[0] === LINKED_DIR) mapped.set(key, join(folder, ...steps.slice(1)));
      else if (FOLDERS.includes(steps[0])) mapped.set(key, join(dirname(essay), value));
    }
    return mapped;
  }

  async function pack(essay, out, anyway = false) {
    const raw = await readBytes(essay);
    if (raw === null) fail('FileNotFoundError', `No such file or directory: '${essay}'`);
    let text = fromUtf8(raw);
    if (text.startsWith('\ufeff')) text = text.slice(1);
    const essaySha = sha256(raw);
    const paths = sidecars(essay);
    if (await isFile(paths['received.json'])) fail('ValueError', 'A file you received cannot be shared again');
    const extra = new Map();
    for (const [relative, file] of await bundleAssets(essay, text)) extra.set(relative, await readBytes(file));
    const { links, linked, problems } = await gather(essay, text, new Set(extra.keys()));
    if (problems.length && !anyway) throw new Missing(problems);
    for (const [name, bytes] of linked) extra.set(name, bytes);
    if (await isDir(paths.evidence)) {
      for (const file of sortPaths((await walk(paths.evidence)).filter((item) => !item.dir).map((item) => item.path))) extra.set(`evidence/${file.slice(paths.evidence.length + 1)}`, await readBytes(file));
    }
    if ([...extra.values()].reduce((sum, bytes) => sum + bytes.length, raw.length) > LIMIT) fail('ValueError', TOO_LARGE);
    const known = recordEvents((await readText(paths['record.jsonl'])) || '');
    await append(essay, { kind: 'milestone', words: known.length ? known[known.length - 1].words ?? 0 : 0, delta: 0, detail: { sealed: essaySha, text } });
    const log = await readBytes(paths['record.jsonl']);
    const state = checkRecord(fromUtf8(log));
    const stamps = [];
    const board = (await isFile(paths['board.json'])) ? await readBytes(paths['board.json']) : dumps({ version: 1, nodes: [], inbox: [] });
    const files = new Map([['essay.txt', raw], ['board.json', board], ['record.jsonl', log], ...extra]);
    await mapSettle(essay);
    if (await isFile(paths['maps.jsonl'])) files.set('maps.jsonl', await readBytes(paths['maps.jsonl']));
    const manifest = { format: 'eb', version: 1, title: displayTitleOr(text, stemOf(essay)), created: stampUtc(), app: version };
    if (links.size) manifest.links = Object.fromEntries(sortedStrings(links.keys()).map((key) => [key, links.get(key)]));
    files.set('manifest.json', dumps(manifest));
    const hashes = {};
    const entries = {};
    for (const [name, content] of files) {
      entries[name] = content;
      hashes[name] = sha256(content);
    }
    const seal = {
      head: state.head,
      events: state.count,
      sealed: stampUtc(),
      essay_sha256: essaySha,
      code: recordCode(state.head),
      files: Object.fromEntries(sortedStrings(Object.keys(hashes)).map((name) => [name, hashes[name]])),
      stamps,
    };
    entries['seal.json'] = dumps(seal);
    const bytes = zipSync(entries, { level: 6 });
    await store.write(out, bytes);
    return seal;
  }

  function displayTitleOr(text, fallback) {
    const head = text.replaceAll('\r\n', '\n').split(/^---[ \t]*$/m)[0];
    const match = /^title:(.*)$/m.exec(head);
    const title = match ? plain(match[1]) : '';
    return title || fallback;
  }

  async function retire(old, fresh) {
    if (!(await isFile(old)) || !verifyBundle(await readBytes(fresh), tsa).ok) return null;
    let target = withName(old, `${basename(old)}.old`);
    let number = 2;
    while (await exists(target)) {
      target = withName(old, `${stemOf(old)} ${number}${suffixOf(old)}.old`);
      number += 1;
    }
    try {
      await store.move(old, target);
    } catch (error) {
      return null;
    }
    return target;
  }

  function leave() {
    S.books.delete(S.path);
    S.books.set(S.path, { path: S.path, known: S.known, mine: S.mine, stamp: S.stamp, failed: S.failed });
  }

  async function deliver(path = '') {
    const box = options.outbox;
    const items = box ? box.read().filter((item) => !path || norm(pyStr(item?.body?.path ?? '')) === path) : [];
    if (!items.length) return [];
    const { done, left } = await replay(items);
    box.drop(items.filter((item) => !left.includes(item)));
    return done;
  }

  async function open(path, keep = true) {
    let target = await settled(path);
    if (await isFile(target)) await deliver(target);
    await handle.arriving?.(target);
    if (!(await isFile(target))) fail('FileNotFoundError', `File not found: ${target}`);
    const suffix = suffixOf(target).toLowerCase();
    if (suffix === '.pdf' || WORD_FILES.has(suffix)) target = await engineImport(target, suffix);
    else if (isBundle(target)) target = (await openBundle(target))[0];
    else if (OTHER_FILES.has(suffix)) fail('ValueError', 'Save this as a Word document (.docx) first, then open it');
    await arrive(target);
    if (S.path && !sameFile(S.path, target)) await retitle(S.path);
    target = (await retitle(target)) || target;
    if (S.path && !sameFile(S.path, target)) leave();
    S.path = target;
    S.mine = [];
    S.stamp = 0;
    S.failed = false;
    S.known = await disk();
    if (keep) await remember(target);
    const text = await readText(target, true);
    if (text !== null) await backup(text, true);
  }

  async function engineImport(path, suffix) {
    if (engine && engine.importFile) {
      const made = await engine.importFile({ path, kind: suffix.slice(1), bytes: await readBytes(path), root: ROOT, api: handle });
      if (made && made.error) fail('ValueError', made.error);
      if (made && made.path) {
        if (made.notice) S.notice = made.notice;
        await freshVersions(made.path);
        return norm(made.path);
      }
    }
    fail('ValueError', 'engine');
  }

  async function importBytes(name, data) {
    await store.mkdir(ROOT);
    const clean = pyStrip(basename(String(name)).replace(py(String.raw`[^\w. -]+`, 'g'), '')) || 'Document.txt';
    const suffix = suffixOf(clean).toLowerCase();
    const away = WORD_FILES.has(suffix) || OTHER_FILES.has(suffix) || EXTENSIONS.includes(suffix);
    if (!away && !['.txt', '.pdf'].includes(suffix)) fail('ValueError', 'Choose a .txt, .manicule, .docx or Manicule PDF');
    if (away) {
      const folder = join(TEMP, random(6));
      try {
        await store.write(join(folder, clean), data);
        await open(join(folder, clean));
      } finally {
        await store.remove(folder);
      }
      return;
    }
    let target = join(ROOT, clean);
    let number = 2;
    while (await exists(target)) {
      target = join(ROOT, `${stemOf(clean)} ${number}${suffixOf(clean)}`);
      number += 1;
    }
    try {
      await store.write(target, data);
      await open(target);
    } catch (error) {
      await store.remove(target).catch(() => null);
      throw error;
    }
  }

  async function loadLinks() {
    let saved;
    try {
      saved = await readJson(LINKS);
    } catch (error) {
      saved = {};
    }
    if (!isDict(saved)) saved = {};
    if (!('links' in saved)) saved.links = {};
    if (!('folder' in saved)) saved.folder = '';
    return saved;
  }

  async function snapshot() {
    const moved = S.retitled;
    S.retitled = [];
    const extra = moved.length ? { retitled: moved } : {};
    if (!S.path) {
      const recent = (await everything()).slice(0, 8);
      const kept = await offers();
      return { open: false, recent, details: await details(recent), ...extra, ...(kept.length ? { unsaved: kept } : {}) };
    }
    const notice = S.notice;
    S.notice = null;
    const source = await mustText(S.path, true);
    const kept = await offer(S.path, source);
    return {
      ...extra,
      ...(kept ? { unsaved: kept } : {}),
      rev: rev(source),
      open: true,
      sample: under(TRYOUT, S.path),
      notice,
      path: S.path,
      name: basename(S.path),
      source,
      recent: (await everything()).slice(0, 8),
      pdf: (await loadLinks()).links[S.path] ?? '',
    };
  }

  async function starterText(ident) {
    if (!S.starterCache.has(ident)) {
      const raw = await assets(`starters/${ident}.txt`);
      S.starterCache.set(ident, raw ? fromUtf8(raw) : null);
    }
    return S.starterCache.get(ident);
  }

  const thousands = (value) => String(value).replace(/\B(?=(\d{3})+(?!\d))/g, ',');

  async function ownTemplates() {
    const items = ((await store.list(OWN_TEMPLATES)) || []).filter((item) => !item.dir && item.name.toLowerCase().endsWith('.txt'));
    items.sort((a, b) => b.mtime - a.mtime);
    const out = [];
    for (const item of items) {
      const head = partition(await mustText(join(OWN_TEMPLATES, item.name)), '\n---')[0];
      const limit = /^word-limit:[ \t]*(\d+)[ \t]*$/m.exec(head);
      const thumb = await stat(join(OWN_TEMPLATES, `${stemOf(item.name)}.png`));
      out.push({
        id: `mine:${stemOf(item.name)}`,
        name: stemOf(item.name),
        group: 'Mine',
        note: limit ? `${thousands(Number(limit[1]))} words` : '',
        thumb: thumb && !thumb.dir ? `${base}mytemplates/${pyQuote(`${stemOf(item.name)}.png`)}?t=${Math.trunc(thumb.mtime)}` : '',
        mine: true,
      });
    }
    return out;
  }

  async function starters() {
    const out = await ownTemplates();
    for (const [ident, name, group, note] of STARTERS) {
      const text = await starterText(ident);
      if (text === null) continue;
      const head = partition(text, '\n---')[0];
      const limit = /^word-limit:[ \t]*(\d+)[ \t]*$/m.exec(head);
      out.push({ id: ident, name, group, note: [note, limit ? `${thousands(Number(limit[1]))} words` : ''].filter(Boolean).join(' \u00b7 '), thumb: `${base}starters/${ident}.webp?t=${version}` });
    }
    return out;
  }

  async function create(template = null) {
    const names = Object.fromEntries(STARTERS.map(([ident, name]) => [ident, name]));
    const own = template && template.startsWith('mine:') ? join(OWN_TEMPLATES, `${template.slice(5)}.txt`) : null;
    if (template && !(template in names) && !(own && (await isFile(own)))) fail('ValueError', `Unknown template: ${template}`);
    await store.mkdir(ROOT);
    const stem = own ? stemOf(own) : names[template] || 'Untitled document';
    let text;
    if (own) text = await mustText(own);
    else if (template) {
      text = await starterText(template);
      if (text === null) fail('FileNotFoundError', `No such file or directory: 'starters/${template}.txt'`);
    } else text = STARTER;
    let path = join(ROOT, `${stem}.txt`);
    let number = 2;
    while (await exists(path)) {
      path = join(ROOT, `${stem} ${number}.txt`);
      number += 1;
    }
    await writeText(path, text);
    await freshVersions(path);
    await open(path);
  }

  async function heldTokens() {
    return ((await store.list(DELETED)) || []).map((item) => item.name).sort();
  }

  async function trash(path) {
    const target = norm(path);
    if (!(await everything(true)).includes(target) || suffixOf(target).toLowerCase() !== '.txt' || !(await isFile(target))) fail('ValueError', 'Only your own documents can be deleted');
    if (S.path && sameFile(S.path, target)) fail('ValueError', 'Close this document before deleting it');
    const token = `${Math.trunc(clock())}-${(await heldTokens()).length}`;
    const hold = join(DELETED, token);
    await store.mkdir(hold);
    await writeJson(join(hold, 'origin.json'), { path: target });
    try {
      await store.move(target, join(hold, basename(target)));
    } catch (error) {
      if (!(await exists(join(hold, basename(target))))) await store.remove(hold);
      throw error;
    }
    unfollow(target);
    const versions = versionsFolder(target);
    if (await isDir(versions)) await store.move(versions, join(hold, 'versions'));
    await carry(target, join(hold, 'sidecars', basename(target)), true);
    await forget(target);
    return token;
  }

  async function restoredPath(target, folderLike) {
    const taken = async (path) => {
      if (await exists(path)) return true;
      if (folderLike || !isEssayPath(path)) return false;
      for (const item of Object.values(sidecars(path))) if (await exists(item)) return true;
      return false;
    };
    if (!(await taken(target))) return target;
    const stem = folderLike ? basename(target) : stemOf(target);
    const suffix = folderLike ? '' : suffixOf(target);
    for (let number = 1; ; number += 1) {
      const candidate = withName(target, `${stem} (restored${number === 1 ? '' : ` ${number}`})${suffix}`);
      if (!(await taken(candidate))) return candidate;
    }
  }

  async function untrash(token, into = null) {
    const hold = join(DELETED, String(token).replace(py(String.raw`[^\w-]`, 'g'), ''));
    const origin = await readJson(join(hold, 'origin.json'));
    if (!isDict(origin) || !('path' in origin)) fail('KeyError', "'path'");
    let target = norm(origin.path);
    const source = join(hold, basename(target));
    const found = await stat(source);
    if (!found) fail('FileNotFoundError', `No such file or directory: '${source}'`);
    if (into) target = join(into, basename(target));
    target = await restoredPath(target, found.dir);
    await store.move(source, target);
    if ((await isDir(join(hold, 'versions'))) && !(await exists(versionsFolder(target)))) await store.move(join(hold, 'versions'), versionsFolder(target));
    await carry(join(hold, 'sidecars', basename(norm(origin.path))), target, true);
    await store.remove(hold);
    if ((await isFile(target)) && suffixOf(target).toLowerCase() === '.txt') await remember(target);
    return target;
  }

  async function purgeHeld(now = seconds(), days = KEEP_DAYS) {
    let gone = 0;
    for (const name of await heldTokens()) {
      const when = Number(name.split('-')[0]) / 1000 || 0;
      if (now - when < days * 86400) continue;
      await store.remove(join(DELETED, name));
      gone += 1;
    }
    return gone;
  }

  async function bytesIn(path) {
    const found = await stat(path);
    if (!found) return 0;
    if (!found.dir) return found.size || 0;
    return (await walk(path)).reduce((sum, item) => sum + (item.dir ? 0 : item.size || 0), 0);
  }

  async function heldOrigin(hold) {
    const origin = await readJsonOr(join(hold, 'origin.json'), null);
    return isDict(origin) && typeof origin.path === 'string' ? norm(origin.path) : null;
  }

  function heldHold(token) {
    const clean = String(token ?? '').replace(py(String.raw`[^\w-]`, 'g'), '');
    if (!clean) fail('Refused', 'That is not there any more');
    return join(DELETED, clean);
  }

  async function filesDeleted() {
    const items = [];
    for (const name of await heldTokens()) {
      const hold = join(DELETED, name);
      const origin = await heldOrigin(hold);
      if (!origin) continue;
      const path = join(hold, basename(origin));
      const found = await stat(path);
      if (!found) continue;
      const entry = { name: basename(origin), path, dir: found.dir, modified: Math.trunc((Number(name.split('-')[0]) || 0) / 1000), size: await bytesIn(path), token: name, origin, from: dirname(origin), deleted: true, mine: false };
      if (!found.dir) {
        entry.kind = kindOf(path);
        entry.ext = suffixOf(path).toLowerCase().replace(/^\./, '');
        if (isEssayPath(path)) entry.title = await essayTitle(path);
      }
      items.push(entry);
    }
    items.sort((a, b) => b.modified - a.modified);
    return { path: '', name: 'Recently deleted', parent: '', crumbs: [], items, more: false, mine: false, root: ROOT, virtual: 'deleted', used: await bytesIn(DELETED), days: KEEP_DAYS };
  }

  async function filesRestore(tokens, dest) {
    const into = truthy(dest) ? await guarded(dest, 'dir', true) : null;
    const done = [];
    const missing = [];
    let failed = 0;
    for (const token of tokens || []) {
      const hold = heldHold(token);
      const origin = await heldOrigin(hold);
      if (!origin) {
        failed += 1;
        continue;
      }
      if (!into && !(await isDir(dirname(origin)))) {
        missing.push(basename(hold));
        continue;
      }
      try {
        done.push(await untrash(basename(hold), into));
      } catch (error) {
        failed += 1;
      }
    }
    return { restored: done, missing, failed };
  }

  async function filesForget(tokens) {
    let gone = 0;
    for (const token of tokens || []) {
      const hold = heldHold(token);
      if (!(await isDir(hold))) continue;
      await store.remove(hold);
      gone += 1;
    }
    return { gone };
  }

  async function renameFile(path, name) {
    const source = norm(path);
    if (!(await everything(true)).includes(source) || suffixOf(source).toLowerCase() !== '.txt' || !(await isFile(source))) fail('ValueError', 'Only your own documents can be renamed');
    const clean = cp(stripChars(pyStrip(pyStr(truthy(name) ? name : '').replace(/[\\/:*?"<>|]+/g, '')), '.', false, true), 80);
    if (!clean) fail('ValueError', 'Type a name first');
    const target = withName(source, `${clean}.txt`);
    if (target === source) return source;
    if (await exists(target)) fail('ValueError', `There is already a document called ${clean}`);
    await store.move(source, target);
    const versions = versionsFolder(source);
    if ((await isDir(versions)) && !(await exists(versionsFolder(target)))) await store.move(versions, versionsFolder(target));
    await carry(source, target, true);
    await moveThumb(source, target);
    await writeJson(RECENT, (await stored()).map((item) => (item === source ? target : item)));
    const hidden = await hiddenSet();
    if (hidden.has(source)) {
      hidden.delete(source);
      hidden.add(target);
      await writeJson(HIDDEN, sortedStrings(hidden));
    }
    if (S.path && sameFile(S.path, source)) S.path = target;
    await follow({ [source]: target });
    return target;
  }

  async function copyFile(path) {
    const source = norm(path);
    if (!(await everything(true)).includes(source) || suffixOf(source).toLowerCase() !== '.txt' || !(await isFile(source))) fail('ValueError', 'Only your own documents can be copied');
    const target = await copyTarget(source);
    await store.copy(source, target);
    await carry(source, target);
    await freshVersions(target);
    await remember(target);
    return target;
  }

  async function copyTarget(source) {
    const stem = stemOf(source).replace(/ copy( \d+)?$/, '');
    let target = withName(source, `${stem} copy.txt`);
    let number = 1;
    while (await exists(target)) {
      number += 1;
      target = withName(source, `${stem} copy ${number}.txt`);
    }
    return target;
  }

  async function copyOpen() {
    if (!S.path) return;
    const target = await copyTarget(S.path);
    await store.copy(S.path, target);
    await carry(S.path, target);
    await freshVersions(target);
    await open(target);
  }

  async function copyVersion(name) {
    const folder = await historyFolder();
    const text = await history.read(folder, name);
    const when = new Date((await history.time(folder, name)) * 1000);
    const stem = stemOf(S.path).replace(/ \(\d+ [\p{L}\p{N}_]+ \d{4} \d+\.\d+\)$/u, '');
    const label = `${stem} (${`${pad(when.getDate())} ${MONTHS[when.getMonth()]} ${when.getFullYear()} ${pad(when.getHours())}.${pad(when.getMinutes())}`.replace(/^0+/, '')})`;
    let target = withName(S.path, `${label}.txt`);
    let number = 2;
    while (await exists(target)) {
      target = withName(S.path, `${label} ${number}.txt`);
      number += 1;
    }
    await writeText(target, text);
    await freshVersions(target);
    await open(target);
  }

  async function upload(name, data, essay = S.path) {
    if (!essay) fail('AttributeError', "'NoneType' object has no attribute 'parent'");
    const bytes = data instanceof Uint8Array ? data : fromBase64(data);
    const folder = join(dirname(essay), 'assets');
    await store.mkdir(folder);
    const stem = stripChars(stemOf(basename(String(name))).replace(py(String.raw`[^\w.-]+`, 'g'), '-'), '-') || 'file';
    const suffix = suffixOf(basename(String(name))).toLowerCase();
    let target = join(folder, `${stem}${suffix}`);
    let number = 2;
    while (await exists(target)) {
      target = join(folder, `${stem}-${number}${suffix}`);
      number += 1;
    }
    await store.write(target, bytes);
    return target.slice(dirname(essay).length + 1);
  }

  async function saveTemplate(name, page) {
    if (!S.path) return { error: 'Open a document first' };
    const clean = cp(pyStrip(pyStr(truthy(name) ? name : '').replace(/[\\/:*?"<>|]+/g, '')), 60);
    if (!clean) return { error: 'Give the template a name' };
    await store.mkdir(OWN_TEMPLATES);
    const base = dirname(S.path);
    const lines = [];
    for (let line of (await mustText(S.path)).split('\n')) {
      const found = py(String.raw`^(\s*(?:src|cover-image|cover-logo|logo)\s*:\s*)(.+?)\s*$`).exec(line);
      if (found && !/^([a-zA-Z]:[\\/]|\/|https?:)/.test(found[2])) {
        const target = join(base, found[2]);
        if (await exists(target)) line = `${found[1]}${target}`;
      }
      lines.push(line);
    }
    await writeText(join(OWN_TEMPLATES, `${clean}.txt`), lines.join('\n'));
    if (page && engine && engine.pagePng) {
      try {
        const png = await engine.pagePng(page);
        if (png) await store.write(join(OWN_TEMPLATES, `${clean}.png`), png);
      } catch (error) {}
    }
    return { ok: true, id: `mine:${clean}` };
  }

  async function removeTemplate(ident) {
    const name = pyStr(truthy(ident) ? ident : '');
    if (!name.startsWith('mine:')) return { error: 'Only your own templates can be removed' };
    for (const suffix of ['.txt', '.png']) {
      const file = join(OWN_TEMPLATES, `${basename(name.slice(5))}${suffix}`);
      if (await isFile(file)) await store.remove(file);
    }
    return { ok: true };
  }

  const boardText = (board) => `${pyDumps(board, { indent: 1 })}\n`;

  async function saveBoard(essay, board) {
    await mapObserve(essay, board);
    await writeText(boardFile(essay), boardText(board));
  }

  async function loadBoard(essay) {
    const target = boardFile(essay);
    const data = (await isFile(target)) ? await readBytes(target) : null;
    if (data !== null) {
      let board = null;
      try {
        board = boardClean(JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(data)));
      } catch (error) {
        board = await boardLast(essay, target, data);
      }
      if (board) {
        for (const node of board.nodes) {
          if (['thesis', 'claim', 'source'].includes(node.kind) && BOARD_MARKUP.test(node.text)) node.text = plain(node.text, {}, 'keep');
        }
        return boardMath(board, essay);
      }
    }
    return boardSeed(await mustText(essay, true));
  }

  async function boardLast(essay, target, data) {
    if (data.some((byte) => ![0, 9, 10, 13, 32].includes(byte))) await store.write(`${target}.old`, data);
    await mapSettle(essay);
    for (const item of (await mapVersions(essay)).versions.reverse()) {
      try {
        return boardClean(item.board);
      } catch (error) {}
    }
    return null;
  }

  async function boardMath(board, essay) {
    const lost = board.nodes.filter((node) => ['thesis', 'claim'].includes(node.kind) && !node.text.includes('$') && /\\[A-Za-z]{2,}|[_^]\{/.test(node.text));
    if (!lost.length) return board;
    const [question, headings] = outline((await readText(essay, true)) || '');
    const kept = new Map([question, ...headings].filter((line) => line.includes('$')).map((line) => [plain(line), line]));
    for (const node of lost) node.text = kept.get(node.text) ?? node.text;
    return board;
  }

  const MAP_IDLE = 45000;
  const MAP_MOVED = 40;
  const MAP_GENESIS = '0'.repeat(64);
  const mapPending = new Map();
  const mapKnown = new Set();
  const mapsFile = (essay) => sidecars(essay)['maps.jsonl'];
  const mapShape = (board) => {
    if (!isDict(board)) return { nodes: [], inbox: [] };
    const nodes = (Array.isArray(board.nodes) ? board.nodes : []).filter((node) => isDict(node) && truthy(node.id));
    const inbox = (Array.isArray(board.inbox) ? board.inbox : []).map(pyStr);
    return { nodes, inbox };
  };
  const mapSeal = (entry) => {
    const body = { ...entry };
    delete body.hash;
    return sha256(canonical(body));
  };

  async function mapRead(essay) {
    const text = await readText(mapsFile(essay));
    if (text === null) return [];
    const entries = [];
    for (const line of text.split(/\r\n|\r|\n/)) {
      if (!pyStrip(line)) continue;
      try {
        const entry = pyParse(line);
        entries.push(isDict(entry) ? entry : null);
      } catch (error) {
        entries.push(null);
      }
    }
    return entries;
  }

  async function mapVerify(essay, entries = null) {
    const all = entries || (await mapRead(essay));
    let previous = MAP_GENESIS;
    for (let index = 0; index < all.length; index += 1) {
      const entry = all[index];
      if (entry === null || entry.prev !== previous || Number(entry.n) !== index + 1 || !isInt(entry.n) || entry.digest !== sha256(canonical(mapShape(entry.board))) || entry.hash !== mapSeal(entry)) return { ok: false, count: all.length, broken: index + 1 };
      previous = entry.hash;
    }
    return { ok: true, count: all.length, broken: null };
  }

  async function mapVersions(essay) {
    const entries = await mapRead(essay);
    const checked = await mapVerify(essay, entries);
    const broken = checked.broken ?? Infinity;
    const out = [];
    entries.forEach((entry, index) => {
      if (entry === null) return;
      out.push({ n: entry.n ?? null, at: entry.at ?? null, time: entry.time ?? null, board: mapShape(entry.board), hash: entry.hash ?? null, ok: index + 1 < broken });
    });
    return { versions: out, verify: checked };
  }

  const mapPlaced = (board) => {
    const shaped = mapShape(board);
    const inbox = new Set(shaped.inbox);
    return new Map(shaped.nodes.filter((node) => !inbox.has(pyStr(node.id))).map((node) => [pyStr(node.id), node]));
  };
  const mapBrief = (node) => ({ id: pyStr(node.id), kind: node.kind ?? '', text: pyStr(truthy(node.text) ? node.text : '') });
  const mapSpot = (node) => ({ x: node.x ?? 0, y: node.y ?? 0, parent: node.parent ?? null });

  function mapDiff(oldBoard, newBoard) {
    const old = mapPlaced(oldBoard);
    const fresh = mapPlaced(newBoard);
    const added = [...fresh].filter(([ident]) => !old.has(ident)).map(([, node]) => mapBrief(node));
    const dropped = [...old].filter(([ident]) => !fresh.has(ident)).map(([, node]) => mapBrief(node));
    const moved = [];
    const reworded = [];
    for (const [ident, node] of fresh) {
      const before = old.get(ident);
      if (!before) continue;
      const far = Math.hypot(pyFloat(node.x ?? 0) - pyFloat(before.x ?? 0), pyFloat(node.y ?? 0) - pyFloat(before.y ?? 0));
      const parentNow = truthy(node.parent) ? node.parent : null;
      const parentThen = truthy(before.parent) ? before.parent : null;
      if (far > MAP_MOVED || parentNow !== parentThen) moved.push({ ...mapBrief(node), from: mapSpot(before), to: mapSpot(node) });
      if (pyStrip(pyStr(truthy(node.text) ? node.text : '')) !== pyStrip(pyStr(truthy(before.text) ? before.text : ''))) reworded.push({ id: ident, kind: node.kind ?? '', old: pyStr(truthy(before.text) ? before.text : ''), new: pyStr(truthy(node.text) ? node.text : '') });
    }
    return { added, dropped, moved, reworded };
  }

  const mapLocal = (seconds) => {
    const [year, month, day, hour, minute, second] = localParts(Math.floor(seconds));
    const offset = -new Date(Math.floor(seconds) * 1000).getTimezoneOffset();
    const two = (value) => String(value).padStart(2, '0');
    return `${String(year).padStart(4, '0')}-${two(month)}-${two(day)}T${two(hour)}:${two(minute)}:${two(second)}${offset < 0 ? '-' : '+'}${two(Math.floor(Math.abs(offset) / 60))}:${two(Math.abs(offset) % 60)}`;
  };

  async function mapSave(essay, board, force = false) {
    const shaped = mapShape(board);
    if (!(await isFile(essay))) return null;
    const entries = await mapRead(essay);
    const head = [...entries].reverse().find((entry) => entry !== null) || null;
    const digest = sha256(canonical(shaped));
    if (head) {
      if (head.digest === digest) return null;
      const found = mapDiff(head.board, shaped);
      if (!force && !Object.values(found).some((list) => list.length)) return null;
    } else if (!mapPlaced(shaped).size) return null;
    const now = seconds();
    const entry = { n: entries.length + 1, at: mapLocal(now), time: new PyFloat(pyRound(now, 3)), prev: head && truthy(head.hash) ? head.hash : MAP_GENESIS, digest, board: shaped };
    entry.hash = mapSeal(entry);
    await store.append(mapsFile(essay), utf8(`${canonical(entry)}\n`));
    return entry;
  }

  async function mapObserve(essay, board) {
    const key = norm(essay);
    if (!mapKnown.has(key)) {
      const entries = await mapRead(key);
      if (!entries.some((entry) => entry !== null)) await mapSave(key, await loadBoard(key), true);
      mapKnown.add(key);
    }
    const held = mapPending.get(key);
    if (held) clearTimeout(held.timer);
    const timer = setTimeout(() => exclusive(() => mapSettle(key)).catch(() => null), MAP_IDLE);
    mapPending.set(key, { board, timer });
  }

  async function mapSettle(essay = null) {
    const keys = essay ? [norm(essay)] : [...mapPending.keys()];
    const saved = [];
    for (const key of keys) {
      const held = mapPending.get(key);
      if (!held) continue;
      mapPending.delete(key);
      clearTimeout(held.timer);
      const made = await mapSave(key, held.board);
      if (made) saved.push(made);
    }
    return saved;
  }

  async function mapExport(body) {
    const kind = pyStr(body.format ?? '');
    if (!['png', 'svg', 'pdf'].includes(kind)) return { error: 'Choose PNG, SVG or PDF' };
    const name = cp(pyStr(truthy(body.name) ? body.name : 'Map').replace(/[\\/:*?"<>|\x00-\x1f]+/g, '').replace(/^[ .]+|[ .]+$/g, ''), 120) || 'Map';
    const file = `${name}.${kind}`;
    let job;
    try {
      if (kind === 'svg') job = setExport(file, utf8(pyStr(body.svg ?? '')), 'image/svg+xml');
      else if (kind === 'png') job = setExport(file, fromBase64(pyStr(body.png ?? '').split(',').pop()), 'image/png');
      else {
        const pages = (Array.isArray(body.pages) ? body.pages : []).filter((page) => isDict(page) && truthy(page.svg));
        if (!pages.length) return { error: 'Nothing to export' };
        const made = [];
        for (const page of pages) made.push(await mapJpeg(page));
        job = setExport(file, jpegPdf(made), 'application/pdf');
      }
    } catch (error) {
      return { error: `Could not export the map: ${error && error.message ? error.message : error}` };
    }
    return { name: file, job };
  }

  async function mapJpeg(page) {
    const w = Math.max(1, pyFloat(page.w || 1));
    const h = Math.max(1, pyFloat(page.h || 1));
    const scale = Math.min(3, 6000 / Math.max(w, h));
    const img = new Image();
    img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(pyStr(page.svg))}`;
    await img.decode();
    const canvas = Object.assign(document.createElement('canvas'), { width: Math.max(1, Math.round(w * scale)), height: Math.max(1, Math.round(h * scale)) });
    const pen = canvas.getContext('2d');
    pen.fillStyle = '#ffffff';
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.imageSmoothingQuality = 'high';
    pen.drawImage(img, 0, 0, canvas.width, canvas.height);
    const blob = await new Promise((resolve, reject) => canvas.toBlob((made) => (made ? resolve(made) : reject(new Error('the picture could not be drawn'))), 'image/jpeg', 0.92));
    return { jpeg: new Uint8Array(await blob.arrayBuffer()), pw: canvas.width, ph: canvas.height, w: w * 0.75, h: h * 0.75 };
  }

  async function restoreCopy(source, at) {
    if (!S.path || typeof source !== 'string' || !pyStrip(source)) return null;
    const [year, month, day, hour, minute] = localParts(Math.max(0, at) / 1000);
    const two = (value) => String(value).padStart(2, '0');
    const moment = `${year}-${two(month)}-${two(day)} ${two(hour)}.${two(minute)}`;
    const stem = stemOf(S.path).replace(/ restored \d{4}-\d\d-\d\d \d\d\.\d\d( \d+)?$/, '');
    let target = withName(S.path, `${stem} restored ${moment}.txt`);
    let number = 2;
    while (await exists(target)) {
      target = withName(S.path, `${stem} restored ${moment} ${number}.txt`);
      number += 1;
    }
    await writeText(target, source);
    await freshVersions(target);
    await open(target);
    return target;
  }

  async function pictureFrom(url) {
    const kinds = { 'image/png': '.png', 'image/jpeg': '.jpg', 'image/gif': '.gif', 'image/webp': '.webp', 'image/svg+xml': '.svg', 'image/bmp': '.bmp', 'image/tiff': '.tif' };
    let parsed;
    try {
      parsed = new URL(pyStr(url ?? ''));
    } catch (error) {
      fail('ValueError', 'Not an image link');
    }
    if (!['http:', 'https:'].includes(parsed.protocol)) fail('ValueError', 'Not an image link');
    let response;
    try {
      response = await fetch(parsed.href, { headers: { Accept: 'image/*' }, signal: AbortSignal.timeout(12000) });
    } catch (error) {
      fail('ValueError', 'That site does not share its pictures. Save it, then insert it from your files.');
    }
    const kind = (response.headers.get('content-type') || '').split(';')[0].trim().toLowerCase();
    const data = new Uint8Array(await response.arrayBuffer());
    if (!response.ok || !(kind in kinds) || data.length > 30000000) fail('ValueError', 'Not an image');
    let name = '';
    try {
      name = decodeURIComponent(parsed.pathname).split('/').pop();
    } catch (error) {
      name = parsed.pathname.split('/').pop();
    }
    return { name: `${stemOf(name || 'image') || 'image'}${kinds[kind]}`, data };
  }

  async function shownPicture({ name, data }) {
    if (!/\.tiff?$/i.test(pyStr(name))) return { name, data };
    if (!engine || !engine.asPng) return { name, data };
    const made = await engine.asPng(data instanceof Uint8Array ? data : fromBase64(data)).catch(() => null);
    if (!made) fail('ValueError', 'This picture could not be read');
    return { name: pyStr(name).replace(/\.tiff?$/i, '.png'), data: made };
  }

  async function peek(item) {
    const text = await readText(item, true);
    if (text === null) return {};
    const flat = text.replace(/\r\n/g, '\n');
    const at = flat.indexOf('\n---\n');
    const body = at < 0 ? text : flat.slice(at + 5);
    let heading = '';
    const paras = [];
    let fence = false;
    for (const line of body.split('\n')) {
      const bare = pyStrip(line);
      if (bare.startsWith('```')) {
        fence = !fence;
        continue;
      }
      if (bare.startsWith(':::')) {
        fence = bare !== ':::';
        continue;
      }
      if (fence || !bare || ['%%', '|', '!', '<', '[^', '---'].some((lead) => bare.startsWith(lead))) continue;
      if (bare.startsWith('#')) {
        if (!heading && !paras.length) heading = cp(pyStrip(plain(pyStrip(bare.replace(/^#+/, '')), {}, 'keep')), 120);
        continue;
      }
      const words = pyStrip(plain(bare.replace(/^(?:[-*+]|\d+[.)])\s+/, ''), {}, 'keep').replace(/\s*\(\s*\)/g, '').replace(/\(,\s*/g, '(').replace(/\s+([.,;:])/g, '$1'));
      if (words) paras.push(cp(words, 400));
      if (paras.length >= 4) break;
    }
    return { head: heading, paras };
  }

  async function evidenceSave(essay, data) {
    const folder = evidenceFolder(essay);
    await store.mkdir(folder);
    let ident = pyStr(truthy(data.id) ? data.id : '');
    let old = {};
    if (IDENT.test(ident) && (await isFile(join(folder, `${ident}.json`)))) old = (await evidenceLoad(join(folder, `${ident}.json`))) || {};
    else {
      ident = `e${random(3)}`;
      while (await exists(join(folder, `${ident}.json`))) ident = `e${random(3)}`;
    }
    const page = data.page;
    const pageText = pyStrip(pyStr(truthy(page) ? page : ''));
    const entry = {
      id: ident,
      ref: cp(pyStr(truthy(data.ref) ? data.ref : ''), 200),
      text: cp(pyStrip(pyStr(truthy(data.text) ? data.text : '')), TEXT_LIMIT),
      page: /^\d+$/.test(pageText) ? Number(pageText) : null,
      origin: cp(pyStr(truthy(data.origin) ? data.origin : ''), 2000),
      captured: (truthy(old.captured) && old.captured) || (truthy(data.captured) && data.captured) || stampUtc(),
    };
    for (const key of EXTRA) if (truthy(data[key])) entry[key] = cp(pyStrip(pyStr(data[key])), key === 'context' ? TEXT_LIMIT : 2000);
    const size = data.size;
    if (Array.isArray(size) && size.length === 2 && size.every((value) => isInt(value) && value > 0 && value < 100000)) {
      entry.size = size.map(Number);
      entry.marks = marksClean(data.marks, ...entry.size);
    }
    await store.write(join(folder, `${ident}.json`), dumps(entry));
    return entry;
  }

  async function evidenceMarks(body) {
    const essay = norm(pyStr(truthy(body.path) ? body.path : S.path || ''));
    if (suffixOf(essay).toLowerCase() !== '.txt' || !(await isFile(essay))) fail('ValueError', 'Open a document first');
    const ident = pyStr(truthy(body.id) ? body.id : '');
    const folder = evidenceFolder(essay);
    const entry = IDENT.test(ident) ? await evidenceLoad(join(folder, `${ident}.json`)) : null;
    const picture = join(folder, `${ident}.png`);
    if (entry === null || !(await isFile(picture))) fail('ValueError', 'That evidence was not found');
    let size = entry.size;
    if (!(Array.isArray(size) && size.length === 2)) {
      const png = await readBytes(picture);
      const view = new DataView(png.buffer, png.byteOffset, png.byteLength);
      size = [view.getUint32(16), view.getUint32(20)];
    }
    const saved = await evidenceSave(essay, { ...entry, marks: marksClean(body.marks, ...size.map(Number)), size });
    return { evidence: { ...saved, png: `${basename(folder)}/${ident}.png` } };
  }

  async function evidenceLoad(file) {
    try {
      const found = JSON.parse(await mustText(file));
      return isDict(found) && found.id === stemOf(file) ? found : null;
    } catch (error) {
      return null;
    }
  }

  async function evidenceList(essay) {
    const folder = evidenceFolder(essay);
    if (!(await isDir(folder))) return [];
    const items = [];
    for (const item of (await store.list(folder)) || []) {
      if (item.dir || !item.name.toLowerCase().endsWith('.json')) continue;
      const entry = await evidenceLoad(join(folder, item.name));
      if (entry !== null) {
        const picture = join(folder, `${stemOf(item.name)}.png`);
        items.push({ ...entry, png: (await isFile(picture)) ? `${basename(folder)}/${basename(picture)}` : '' });
      }
    }
    return items.sort((a, b) => cpCompare(pyStr(truthy(a.captured) ? a.captured : ''), pyStr(truthy(b.captured) ? b.captured : '')) || cpCompare(pyStr(a.id), pyStr(b.id)));
  }

  async function evidence(route, body) {
    const essay = norm(pyStr(truthy(body.path) ? body.path : S.path || ''));
    if (suffixOf(essay).toLowerCase() !== '.txt' || !(await isFile(essay))) fail('ValueError', 'Open a document first');
    if (route === '/api/source_quote') {
      const text = squash(body.text);
      if (!text) fail('ValueError', 'Select a passage first');
      const entry = Object.fromEntries(['ref', 'url', 'title', 'author', 'site', 'published', 'locator'].map((key) => [key, body[key] ?? null]));
      return evidenceSave(essay, { ...entry, kind: 'quote', text, context: squash(body.context), origin: truthy(body.url) ? body.url : 'reader' });
    }
    if (route === '/api/evidence') return { items: await evidenceList(essay) };
    const ident = pyStr(truthy(body.id) ? body.id : '');
    const entry = IDENT.test(ident) ? await evidenceLoad(join(evidenceFolder(essay), `${ident}.json`)) : null;
    if (entry === null) fail('ValueError', 'That evidence was not found');
    const quote = pyStr(truthy(body.quote) ? body.quote : '');
    let result = matchQuote(quote, entry.text);
    if (result.status !== 'exact' && truthy(entry.context)) {
      const wider = matchQuote(quote, entry.context);
      result = wider.score > result.score ? wider : result;
    }
    return result;
  }

  async function checksSave(essay, task, ticks, own) {
    let saved;
    try {
      saved = await readJson(CHECKS);
    } catch (error) {
      saved = {};
    }
    if (!isDict(saved)) saved = {};
    let entry = saved[essay] ?? {};
    entry = isDict(entry) ? entry : {};
    if (task !== undefined && task !== null) entry.task = TASKS.some(([ident]) => ident === task) || task === 'none' ? task : '';
    if (ticks !== null) {
      const current = entry.task || '';
      const marks = isDict(entry.ticks) ? entry.ticks : {};
      marks[truthy(ticks.task) ? ticks.task : current] = sortedStrings(new Set((ticks.items ?? []).map(pyStr)));
      entry.ticks = marks;
    }
    if (own !== null) {
      entry.own = own
        .filter((item) => isDict(item) && pyStrip(pyStr(item.text ?? '')))
        .map((item) => ({ id: cp(pyStr(item.id ?? null), 40), text: cp(pyStrip(pyStr(item.text ?? '')), 300) }))
        .slice(0, 100);
    }
    saved[essay] = entry;
    await writeJson(CHECKS, saved, 1);
  }

  async function places() {
    const raw = await assets('data/countries.json');
    const data = raw ? JSON.parse(fromUtf8(raw)) : [];
    const named = new Map(data.filter((item) => truthy(item.a2) && item.a2 !== 'IL').map((item) => [item.a2, SHORT[item.name] ?? item.name]));
    const list = await assets('data/cities.json');
    const cities = [];
    for (const [name, , home, lat, lon, people] of list ? JSON.parse(fromUtf8(list)) : []) {
      if (people < 60000 && home !== 'PS' && home !== 'IL') continue;
      const code = home !== 'IL' ? home : lat > 32.65 && lon > 35.62 ? 'SY' : 'PS';
      cities.push(named.has(code) ? `${name}, ${named.get(code)}` : name);
    }
    return { countries: sortedStrings(new Set(named.values())), regions: REGIONS, cities };
  }

  async function loadPrefs() {
    let saved;
    try {
      saved = await readJson(PREFS);
    } catch (error) {
      return {};
    }
    if (!isDict(saved)) return {};
    return Object.fromEntries(Object.entries(saved).filter(([key, value]) => key.startsWith('studio.') && typeof value === 'string'));
  }

  const prefsStamp = (prefs) => {
    const value = Number(prefs['studio.prefs-changed'] || 0);
    return Number.isFinite(value) ? value : 0;
  };

  function guardError(error) {
    if (error instanceof PyErr && error.type === 'ValueError') return new PyErr('Refused', error.message);
    return error;
  }

  function odd(text) {
    return !text || text.includes('\x00') || text.startsWith('\\\\') || text.startsWith('//') || /^[\\/]{2}[.?][\\/]/.test(text);
  }

  async function cleanPath(raw, want = 'any') {
    const text = pyStrip(pyStr(truthy(raw) ? raw : ''));
    if (odd(text)) fail('ValueError', 'Not a local path');
    if (!text.startsWith('/') && !text.startsWith('\\')) fail('ValueError', 'Not a local path');
    const path = norm(text);
    const found = await stat(path);
    if (!found) fail('ValueError', 'That place is not there any more');
    if (want === 'dir' && !found.dir) fail('ValueError', 'Not a folder');
    if (want === 'file' && found.dir) fail('ValueError', 'Not a file');
    return path;
  }

  const keptOut = new Set([DATA, BACKUPS]);

  const topOf = (path) => {
    const clean = norm(path);
    if (clean === ROOT || under(ROOT, clean)) return ROOT;
    return space ? store.top(clean) : '';
  };

  const computer = () => {
    const nav = globalThis.navigator;
    const agent = String(nav?.userAgent || '');
    return !/Android|iPhone|iPad|iPod|Mobile/.test(agent) && !(/Macintosh/.test(agent) && (nav?.maxTouchPoints || 0) > 1);
  };

  const canLink = () => space && typeof globalThis.showDirectoryPicker === 'function' && Boolean(links);

  async function linkedPlaces() {
    if (!space) return [];
    const out = [];
    for (const [at, link] of store.links) {
      if (link.cloud) continue;
      let ready = link.ok || typeof link.handle.queryPermission !== 'function';
      if (!ready) {
        try {
          ready = (await link.handle.queryPermission({ mode: 'readwrite' })) === 'granted';
        } catch (error) {
          ready = false;
        }
        if (ready) link.ok = true;
      }
      out.push({ id: 'folder', name: link.name, path: at, icon: 'folder', mine: true, ready });
    }
    return out;
  }

  function cloudPlaces() {
    if (!cloudAuth) return [];
    const out = [];
    for (const kind of Object.keys(CLOUD_NAMES)) {
      const link = store.links.get(cloudAt(kind));
      if (!link && !cloudAuth.kinds().includes(kind)) continue;
      const token = cloudAuth.saved(kind);
      const status = link ? link.cloud.status() : null;
      out.push({ id: 'cloud', kind, name: CLOUD_NAMES[kind], path: link ? cloudAt(kind) : '', icon: 'cloud', mine: true, connected: Boolean(link), ready: Boolean(link) && cloudAuth.usable(kind), account: token?.name || '', state: status ? (cloudAuth.usable(kind) ? status.state : 'reconnect') : 'off', waiting: status ? status.waiting : 0, last: status ? status.last : 0 });
    }
    return out;
  }

  async function spaceInfo() {
    return { drives: await linkedPlaces(), clouds: cloudPlaces(), side: computer() ? 'This PC' : 'This device', link: canLink(), take: true, save: true, reveal: false };
  }

  async function cloudConnect(raw) {
    const kind = pyStr(raw ?? '');
    if (!cloudAuth || !cloudAuth.kinds().includes(kind)) fail('ValueError', 'Not available here');
    const from = globalThis.location ? globalThis.location.href : '';
    const url = await cloudAuth.start(kind, { from });
    if (typeof options.go === 'function') options.go(url);
    else if (globalThis.location && typeof globalThis.location.assign === 'function') globalThis.location.assign(url);
    return { going: true, url };
  }

  async function cloudDisconnect(raw) {
    const kind = pyStr(raw ?? '');
    const at = cloudAt(kind);
    const link = store.links.get(at);
    if (link) {
      try {
        await link.cloud.flush();
      } catch (error) {}
      link.cloud.forgetAll();
      store.unlink(at);
      await plainStore.remove(link.cloud.home);
    }
    if (cloudAuth) cloudAuth.forget(kind);
    if (S.path && (S.path === at || under(at, S.path))) S.path = null;
    return { ok: true, clouds: cloudPlaces() };
  }

  async function cloudSync() {
    const failed = [];
    for (const [, link] of store.links) {
      if (!link.cloud) continue;
      try {
        await link.cloud.flush();
      } catch (error) {
        failed.push(link.name);
      }
    }
    const notes = cloudNotes.splice(0).map((note) => ({ name: CLOUD_NAMES[note.kind], file: basename(note.clash), copy: basename(note.copy) }));
    return { clouds: cloudPlaces(), failed, notes };
  }

  async function spaceStart(raw) {
    const text = typeof raw === 'string' ? raw : '';
    const top = text.startsWith('/') ? topOf(text) : '';
    if (!top) return ROOT;
    const link = top === ROOT ? null : store.links.get(top);
    if (link && link.cloud && !(await store.allow(link))) fail('OSError', `Reconnect ${link.name}`);
    if (link && !(await store.allow(link))) fail('PermissionError', `No access to ${link.name}`);
    return text;
  }

  function spaceView(answer) {
    if (!space || !answer || typeof answer.path !== 'string') return answer;
    const top = topOf(answer.path);
    if (!top) return answer;
    const label = top === ROOT ? basename(ROOT) : store.links.get(top).name;
    answer.crumbs = (answer.crumbs || []).filter((crumb) => crumb.path === top || under(top, crumb.path)).map((crumb) => (crumb.path === top ? { ...crumb, name: label } : crumb));
    if (answer.path === top) {
      answer.name = label;
      answer.parent = '';
    }
    return answer;
  }

  async function linkFolder(handle) {
    for (const [at, link] of store.links) {
      try {
        if (await link.handle.isSameEntry(handle)) {
          link.ok = false;
          await store.allow(link);
          return { made: at, name: link.name };
        }
      } catch (error) {}
    }
    const name = pyStrip(String(handle.name || '').replace(/[\\/:*?"<>|\x00-\x1f]+/g, '')) || 'Folder';
    let at = join(PLACES_AT, name);
    let number = 2;
    while (store.links.has(at) || at === ROOT) {
      at = join(PLACES_AT, `${name} ${number}`);
      number += 1;
    }
    await links.put({ at, name: basename(at), handle });
    store.link(at, handle, basename(at));
    await store.allow(store.links.get(at));
    return { made: at, name: basename(at) };
  }

  async function unlinkFolder(raw) {
    const at = norm(pyStr(raw ?? ''));
    if (!space || !store.links.has(at)) fail('Refused', 'That folder is not in the list');
    store.unlink(at);
    await links.drop(at);
    if (S.path && (S.path === at || under(at, S.path))) S.path = null;
    return { ok: true };
  }

  async function saveCopy(raw) {
    const path = await readable(raw, 'file');
    if (!topOf(path)) fail('Refused', OUTSIDE);
    const bytes = await readBytes(path);
    if (bytes === null) fail('FileNotFoundError', 'That is not there any more');
    if (typeof document === 'undefined' || typeof URL === 'undefined') return { ok: false, headless: true, name: basename(path), size: bytes.length };
    if (!computer()) return { ...(await shareBytes(bytes, basename(path))), name: basename(path) };
    const url = URL.createObjectURL(new Blob([bytes], { type: mimeOf(path) }));
    const link = document.createElement('a');
    link.href = url;
    link.download = basename(path);
    link.hidden = true;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
    return { ok: true, downloaded: true, name: basename(path) };
  }

  async function filesTake(parent, name, data) {
    const folder = await guarded(parent, 'dir', true);
    const clean = cleanName(name);
    let raw;
    try {
      raw = fromBase64(pyStr(data ?? ''), true);
    } catch (error) {
      fail('Refused', 'Could not read that file');
    }
    if (raw.length > TAKE_CAP) fail('Refused', 'That file is too big to bring in');
    const target = await free(folder, stemOf(clean), suffixOf(clean));
    await store.write(target, raw);
    return { made: target };
  }

  async function guarded(raw, want = 'any', allowRoot = false) {
    let path;
    try {
      path = await cleanPath(raw, want);
    } catch (error) {
      throw guardError(error);
    }
    await store.mkdir(ROOT);
    const top = topOf(path);
    if (path === top) {
      if (allowRoot) return path;
      fail('Refused', OUTSIDE);
    }
    if (!top) fail('Refused', OUTSIDE);
    for (const step of [path, ...ancestors(path)]) {
      if (step === top) break;
      if (keptOut.has(step) || unseenName(basename(step))) fail('Refused', OUTSIDE);
    }
    return path;
  }

  async function readable(raw, want = 'any') {
    let path;
    try {
      path = await cleanPath(raw, want);
    } catch (error) {
      throw guardError(error);
    }
    if (unseenName(basename(path))) fail('Refused', 'That file is hidden');
    return path;
  }

  function cleanName(raw) {
    const name = pyStrip(cp(stripChars(pyStrip(pyStr(truthy(raw) ? raw : '').replace(/[\\/:*?"<>|\x00-\x1f]+/g, '')), '. ', false, true), 120));
    if (!name || name.startsWith('.') || RESERVED_NAMES.has(pyStrip(name.split('.')[0]).toLowerCase())) fail('Refused', 'Choose another name');
    return name;
  }

  async function free(folder, stem, suffix = '') {
    let target = join(folder, `${stem}${suffix}`);
    let number = 2;
    while (await exists(target)) {
      target = join(folder, `${stem} ${number}${suffix}`);
      number += 1;
    }
    return target;
  }

  async function split(path) {
    if (await isDir(path)) return [basename(path), ''];
    return [stemOf(path), suffixOf(path)];
  }

  async function essaysIn(path) {
    if (await isDir(path)) return sortPaths((await walk(path)).filter((item) => !item.dir && item.name.toLowerCase().endsWith('.txt')).map((item) => item.path));
    return isEssayPath(path) ? [path] : [];
  }

  async function describe(item, mine) {
    item.mine = mine;
    if (!item.dir && isEssayPath(item.path)) {
      item.title = await essayTitle(item.path);
      item.thumb = await thumbUrl(item.path);
    }
    return item;
  }

  async function browseListing(raw, asked = {}) {
    const folder = await cleanPath(raw, 'dir');
    const term = pyStr(asked.term ?? '').trim().toLowerCase();
    const only = Array.isArray(asked.only) ? new Set(asked.only.map(pyStr)) : null;
    const listed = ((await store.list(folder)) || [])
      .filter((item) => !unseenName(item.name))
      .map((item) => {
        const out = { name: item.name, path: join(folder, item.name), dir: item.dir, modified: Math.trunc(item.mtime / 1000) };
        if (!item.dir) Object.assign(out, { size: item.size, kind: kindOf(item.name), ext: suffixOf(item.name).toLowerCase().replace(/^\./, '') });
        return out;
      })
      .filter((item) => (!term || item.name.toLowerCase().includes(term)) && (!only || item.dir || only.has(item.ext)));
    const found = ordered(listed, pyStr(asked.by ?? ''), truthy(asked.rev));
    const crumbs = [folder, ...ancestors(folder)].reverse().map((step) => ({ name: basename(step) || step, path: step }));
    return { path: folder, name: basename(folder) || folder, parent: folder === '/' ? '' : dirname(folder), crumbs, items: found.slice(0, LISTING_LIMIT), more: found.length > LISTING_LIMIT, total: found.length };
  }

  async function filesListing(raw, asked = {}) {
    const answer = await browseListing(raw, asked);
    await store.mkdir(ROOT);
    const here = answer.path;
    const mine = Boolean(topOf(here));
    const names = new Set(((await store.list(here)) || []).map((item) => item.name.toLowerCase()));
    const items = [];
    for (const item of answer.items) {
      const lower = item.name.toLowerCase();
      const side = SIDECARS.some((ending) => lower.endsWith(ending) && names.has(`${lower.slice(0, -ending.length)}.txt`));
      if (keptOut.has(item.path) || side) continue;
      items.push(await describe(item, mine));
    }
    answer.items = items;
    answer.mine = mine;
    answer.root = ROOT;
    answer.crumbs = answer.crumbs.map((crumb) => ({ ...crumb, mine: Boolean(topOf(crumb.path)) && !keptOut.has(crumb.path) }));
    return spaceView(answer);
  }

  async function filesRecent() {
    await store.mkdir(ROOT);
    const items = [];
    const seen = new Set();
    for (const raw of (await everything()).slice(0, 60)) {
      let path;
      let info;
      try {
        path = await cleanPath(raw, 'file');
        info = await stat(path);
      } catch (error) {
        continue;
      }
      if (seen.has(path)) continue;
      seen.add(path);
      items.push(await describe({ name: basename(path), path, dir: false, modified: Math.trunc(info.mtime / 1000), size: info.size, kind: kindOf(path), ext: suffixOf(path).toLowerCase().replace(/^\./, '') }, Boolean(topOf(path))));
      if (items.length >= 30) break;
    }
    return { path: '', name: 'Recent', parent: '', crumbs: [], items, more: false, mine: false, root: ROOT, virtual: 'recent' };
  }

  async function moveThumb(old, fresh) {
    const before = thumbName(old);
    const after = thumbName(fresh);
    for (const [name, made] of [[before, after], [before.replace('.png', '-at.png'), after.replace('.png', '-at.png')]]) {
      const source = join(THUMBS, name);
      if (!(await isFile(source))) continue;
      try {
        await store.remove(join(THUMBS, made));
        await store.move(source, join(THUMBS, made));
      } catch (error) {}
    }
  }

  async function moveVersions(old, fresh) {
    const source = versionsFolder(old);
    const target = versionsFolder(fresh);
    if (source === target || !(await isDir(source))) return;
    try {
      if (await exists(target)) await history.merge(source, target);
      else await store.move(source, target);
    } catch (error) {}
  }

  async function carryAssets(source, target) {
    if (dirname(source) === dirname(target)) return;
    const text = await readText(target, true);
    if (text === null) return;
    let count = 0;
    const base = dirname(source);
    for (const file of await walk(base)) {
      if (file.dir) continue;
      count += 1;
      if (count > ASSET_SCAN) break;
      if (isEssayPath(file.path) || file.name.startsWith('.')) continue;
      const rel = file.path.slice(base.length + 1);
      if (rel.split('/').some((part) => SIDECARS.some((ending) => part.toLowerCase().endsWith(ending)) || part.startsWith('.'))) continue;
      if (!text.includes(rel) && !text.includes(rel.replaceAll('/', '\\'))) continue;
      const dest = join(dirname(target), rel);
      if (await exists(dest)) continue;
      await store.copy(file.path, dest, true);
    }
  }

  async function relocate(source, target) {
    const lone = await isFile(source);
    const found = !lone ? (await essaysIn(source)).map((old) => [old, target + old.slice(source.length)]) : isEssayPath(source) ? [[source, target]] : [];
    await store.move(source, target);
    for (const [old, fresh] of found) {
      await moveVersions(old, fresh);
      await moveThumb(old, fresh);
    }
    if (lone && isEssayPath(source)) {
      await carry(source, target, true);
      await carryAssets(source, target);
    }
    if (S.path && (S.path === source || under(source, S.path))) S.path = S.path === source ? target : target + S.path.slice(source.length);
    const moved = { [source]: target };
    await shiftPaths(moved);
    return moved;
  }

  async function filesRename(raw, name) {
    const source = await guarded(raw);
    let clean = cleanName(name);
    const essay = isEssayPath(source);
    if (essay && clean.toLowerCase().endsWith('.txt')) clean = cleanName(pyStrip(clean.slice(0, -4)));
    let target;
    if (essay) target = withName(source, `${clean}.txt`);
    else if ((await isFile(source)) && !suffixOf(clean) && suffixOf(source)) target = withName(source, `${clean}${suffixOf(source)}`);
    else target = withName(source, clean);
    if (target === source) return { moved: {}, path: source };
    if (await exists(target)) fail('Refused', `There is already something called ${!isEssayPath(target) ? basename(target) : stemOf(target)} here`);
    return { moved: await relocate(source, target), path: target };
  }

  async function filesMove(paths, dest) {
    const folder = await guarded(dest, 'dir', true);
    const picked = [];
    for (const raw of paths || []) picked.push(await guarded(raw));
    const tops = picked.filter((path) => !picked.some((other) => under(other, path)));
    if (tops.some((source) => source === folder || under(source, folder))) fail('Refused', "A folder can't go inside itself");
    const moved = {};
    for (const source of tops) {
      if (dirname(source) === folder) continue;
      const [stem, suffix] = await split(source);
      try {
        Object.assign(moved, await relocate(source, await free(folder, stem, suffix)));
      } catch (error) {
        if (!Object.keys(moved).length || !isOSError(error)) throw error;
        return { moved, failed: plainError(error) };
      }
    }
    return { moved };
  }

  async function countFiles(path) {
    let total = 0;
    const visit = async (dir) => {
      const items = ((await store.list(dir)) || []).filter((item) => !unseenName(item.name));
      total += items.length;
      if (total > COPY_CAP) fail('Refused', 'That folder is too big to copy here');
      for (const item of items) if (item.dir) await visit(join(dir, item.name));
    };
    await visit(path);
    return total;
  }

  async function copyTree(source, target) {
    await store.mkdir(target);
    for (const item of (await store.list(source)) || []) {
      if (unseenName(item.name)) continue;
      if (item.dir) await copyTree(join(source, item.name), join(target, item.name));
      else await store.copy(join(source, item.name), join(target, item.name), true);
    }
  }

  async function copyOne(source, folder) {
    const [stem, suffix] = await split(source);
    const target = dirname(source) === folder ? await free(folder, `${stem.replace(/ copy( \d+)?$/, '')} copy`, suffix) : await free(folder, stem, suffix);
    if (await isDir(source)) {
      await countFiles(source);
      try {
        await copyTree(source, target);
      } catch (error) {
        await store.remove(target);
        throw error;
      }
      for (const item of await essaysIn(target)) await freshVersions(item);
    } else {
      await store.copy(source, target, true);
      if (isEssayPath(source)) {
        await carry(source, target);
        await freshVersions(target);
        await carryAssets(source, target);
      }
    }
    return target;
  }

  async function filesCopy(paths, dest) {
    const folder = await guarded(dest, 'dir', true);
    const sources = [];
    for (const raw of paths || []) sources.push(await readable(raw));
    if (sources.some((source) => source === folder || under(source, folder))) fail('Refused', "A folder can't go inside itself");
    const made = [];
    for (const source of sources) {
      try {
        made.push(await copyOne(source, folder));
      } catch (error) {
        if (!made.length || !isOSError(error)) throw error;
        return { made, failed: plainError(error) };
      }
    }
    return { made };
  }

  async function hold(path) {
    const token = `${Math.trunc(clock())}-${random(3)}`;
    const place = join(DELETED, token);
    await store.mkdir(place);
    await writeJson(join(place, 'origin.json'), { path });
    const found = await essaysIn(path);
    const lone = await isFile(path);
    try {
      await store.move(path, join(place, basename(path)));
    } catch (error) {
      if (!(await exists(join(place, basename(path))))) await store.remove(place);
      throw error;
    }
    unfollow(path);
    if (lone && isEssayPath(path)) {
      const versions = versionsFolder(path);
      if (await isDir(versions)) await store.move(versions, join(place, 'versions'));
      await carry(path, join(place, 'sidecars', basename(path)), true);
    }
    const gone = new Set(found);
    if (lone && isEssayPath(path)) await forget(path);
    else if (gone.size) await writeJson(RECENT, (await stored()).filter((item) => !gone.has(item)));
    return token;
  }

  async function filesTrash(paths) {
    let picked = [];
    for (const raw of paths || []) picked.push(await guarded(raw));
    if (S.path && picked.some((path) => S.path === path || under(path, S.path))) fail('Refused', 'Close this document before deleting it');
    picked = picked.filter((path) => !picked.some((other) => under(other, path)));
    const tokens = [];
    for (const path of picked) {
      try {
        tokens.push(await hold(path));
      } catch (error) {
        if (!tokens.length || !isOSError(error)) throw error;
        return { undo: tokens, failed: plainError(error) };
      }
    }
    return { undo: tokens };
  }

  async function filesAnswer(route, body) {
    try {
      if (route === '/api/files_places') {
        await store.mkdir(ROOT);
        const answer = { places: [{ id: 'essays', name: 'Manicule', path: ROOT, icon: 'essays' }, { id: 'recent', name: 'Recent', path: '', icon: 'clock' }], root: ROOT, open: S.path || '' };
        return [space ? { ...answer, ...(await spaceInfo()) } : answer, 200];
      }
      if (route === '/api/files_list') {
        if (body.virtual === 'recent') return [await filesRecent(), 200];
        if (body.virtual === 'deleted') return [await filesDeleted(), 200];
        if (truthy(body.peek) && !(await reachable(body.path))) return [{ error: 'No access to that' }, 200];
        return [await filesListing(space ? await spaceStart(body.path) : truthy(body.path) ? body.path : ROOT, body), 200];
      }
      if (route === '/api/files_copies') return [{}, 200];
      if (route === '/api/files_choose') return [{ error: 'This works in the app for computers' }, 200];
      if (route === '/api/files_take') return [await filesTake(body.parent, body.name, body.data), 200];
      if (route === '/api/files_unlink') return [await unlinkFolder(body.path), 200];
      if (route === '/api/files_save_copy') return [await saveCopy(body.path), 200];
      if (route === '/api/files_folder') {
        const folder = await guarded(body.parent, 'dir', true);
        const target = await free(folder, truthy(body.name) ? cleanName(body.name) : 'New folder');
        await store.mkdir(target);
        return [{ made: target }, 200];
      }
      if (route === '/api/files_rename') return [await filesRename(body.path, body.name), 200];
      if (route === '/api/files_move') return [await filesMove(body.paths, body.to), 200];
      if (route === '/api/files_copy') return [await filesCopy(body.paths, body.to), 200];
      if (route === '/api/files_trash') return [await filesTrash(body.paths), 200];
      if (route === '/api/files_restore') return [await filesRestore(body.tokens, body.to), 200];
      if (route === '/api/files_forget') return [await filesForget(body.tokens), 200];
      if (route === '/api/files_empty') return [await filesForget(await heldTokens()), 200];
    } catch (error) {
      if (error instanceof PyErr && error.type === 'Refused') return [{ error: error.message, refused: true }, 403];
      if (isOSError(error)) return [{ error: plainError(error) }, 200];
      if (error instanceof PyErr && error.type === 'ValueError') return [{ error: error.message || 'Could not do that' }, 200];
      throw error;
    }
    return [{ error: 'Unknown' }, 404];
  }

  async function readPicks() {
    const saved = await readJsonOr(PICKS, []);
    return Array.isArray(saved) ? saved.filter((item) => isDict(item) && typeof item.path === 'string') : [];
  }

  async function picksRecent() {
    const out = [];
    for (const item of await readPicks()) {
      const found = await stat(item.path);
      if (!found) continue;
      const entry = { name: basename(item.path) || item.path, path: norm(item.path), dir: found.dir, modified: Math.trunc(found.mtime / 1000) };
      if (!found.dir) Object.assign(entry, { size: found.size, kind: kindOf(item.path), ext: suffixOf(item.path).toLowerCase().replace(/^\./, '') });
      out.push(entry);
    }
    return out;
  }

  async function picksRemember(paths) {
    const fresh = [];
    for (const raw of paths || []) {
      try {
        fresh.push(await cleanPath(raw));
      } catch (error) {}
    }
    if (!fresh.length) return picksRecent();
    const kept = (await readPicks()).filter((item) => !fresh.includes(norm(item.path)));
    await writeJson(PICKS, [...fresh.map((path) => ({ path, at: Math.trunc(seconds()) })), ...kept].slice(0, PICKS_MAX), 1);
    return picksRecent();
  }

  const backupState = () => readJsonOr(BACKUP, {});
  const relOf = (path) => norm(path).slice(ROOT.length + 1);
  const stampOf = (item) => `${item.size}:${Math.trunc(item.mtime)}`;
  const historyOf = new Map();

  async function backupFiles() {
    if (!(await isDir(ROOT))) return [];
    return (await walk(ROOT)).filter((item) => !item.dir && !relOf(item.path).split('/').some(unseenName));
  }

  async function backupSettings() {
    const prefs = Object.fromEntries(Object.entries(await loadPrefs()).filter(([key]) => kit.travels(key)));
    const checks = Object.fromEntries(Object.entries(await readJsonOr(CHECKS, {})).filter(([key]) => under(ROOT, key)));
    return [[kit.PREFS_AT, prefs], [kit.CHECKS_AT, checks]].filter(([, data]) => Object.keys(data).length).map(([name, data]) => {
      const bytes = utf8(pyDumps(data, { indent: 1 }));
      return { name, bytes, size: bytes.length, mtime: 0, mark: sha1(bytes) };
    });
  }

  function backupName(path) {
    if (under(ROOT, path)) return relOf(path).split('/').some(unseenName) ? '' : kit.DOCUMENTS + relOf(path);
    if (under(OWN_TEMPLATES, path)) return kit.TEMPLATES + path.slice(OWN_TEMPLATES.length + 1);
    if (!under(BACKUPS, path)) return '';
    const [folder, file] = path.slice(BACKUPS.length + 1).split('/');
    return historyOf.has(folder) ? kit.past(historyOf.get(folder)) + (file || '') : '';
  }

  async function backupAll() {
    const own = await backupFiles();
    historyOf.clear();
    for (const item of own) if (isEssayPath(item.path)) historyOf.set(basename(versionsFolder(item.path)), relOf(item.path));
    const rest = [...(await walk(BACKUPS)), ...(await walk(OWN_TEMPLATES))].filter((item) => !item.dir);
    return [...[...own, ...rest].map((item) => ({ ...item, name: backupName(item.path) })).filter((item) => item.name), ...(await backupSettings())];
  }

  async function backupSome(paths, seen) {
    const out = [];
    const gone = [];
    const inside = async (path) => (await walk(path)).filter((item) => !item.dir).map((item) => ({ ...item, name: backupName(item.path) })).filter((item) => item.name);
    for (const path of paths) if (under(ROOT, path) && isEssayPath(path)) historyOf.set(basename(versionsFolder(path)), relOf(path));
    for (const path of paths) {
      const name = backupName(path);
      if (!name) continue;
      const found = await stat(path);
      const past = under(ROOT, path) && isEssayPath(path) ? kit.past(relOf(path)) : '';
      if (!found) gone.push(name, ...(past ? [past.slice(0, -1)] : []));
      else if (!found.dir) out.push({ path, name, size: found.size, mtime: found.mtime });
      else out.push(...(await inside(path)));
      if (found && past && !Object.keys(seen).some((item) => item.startsWith(past))) out.push(...(await inside(versionsFolder(path))));
    }
    if (paths.includes(PREFS) || paths.includes(CHECKS)) out.push(...(await backupSettings()));
    return { out, gone };
  }

  const backupNote = (state, count) => utf8(pyDumps({ app: 'Manicule', kind: 'backup', format: 1, from: 'web', version, computer: deviceTitle(), id: state.device, documents: ROOT, places: {}, updated: Math.trunc(clock()), count }, { indent: 1 }));

  async function backupOwn() {
    const state = await backupState();
    if (!state.device) {
      state.device = random(8);
      await writeJson(BACKUP, state);
    }
    return state;
  }

  async function backupZip(body = {}) {
    const state = await backupOwn();
    state.made = clock();
    await writeJson(BACKUP, state);
    const here = await disk();
    if (here && pyStrip(here) && S.keep > 0) await history.snapshot(await historyFolder(), here, S.keep, { seal: true });
    const items = await backupAll();
    const documents = items.filter((item) => item.name.startsWith(kit.DOCUMENTS) && isEssayPath(item.name)).length;
    const packed = items.map((item) => (item.name.startsWith(kit.DOCUMENTS) ? { ...item, name: kit.ZIPPED + item.name.slice(kit.DOCUMENTS.length) } : item));
    const { bytes } = await kit.packZip([{ name: kit.NOTE, bytes: backupNote(state, documents) }, ...packed], async (item) => item.bytes || readBytes(item.path));
    const day = new Date(clock());
    const name = `Manicule backup ${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}.zip`;
    const answer = { name, count: documents, size: bytes.length };
    if (truthy(body.hold)) exports.set(name, { bytes, type: 'application/zip', once: true });
    else answer.data = toBase64(bytes);
    return answer;
  }

  async function backupDone() {
    const state = await backupState();
    state.last = state.made || clock();
    state.kind = 'file';
    await writeJson(BACKUP, state);
    return backupInfo();
  }

  async function backupAllowed(ask = false) {
    if (!backupHandle) return false;
    if (typeof backupHandle.queryPermission !== 'function') return true;
    try {
      let state = await backupHandle.queryPermission({ mode: 'readwrite' });
      const active = globalThis.navigator?.userActivation ? globalThis.navigator.userActivation.isActive : false;
      if (state === 'prompt' && ask && active) state = await backupHandle.requestPermission({ mode: 'readwrite' });
      return state === 'granted';
    } catch (error) {
      return false;
    }
  }

  async function backupInfo() {
    const state = await backupState();
    const allowed = await backupAllowed();
    const documents = (await backupFiles()).filter((item) => isEssayPath(item.path));
    if (documents.length && !state.since) {
      state.since = clock();
      await writeJson(BACKUP, { ...(await backupState()), since: state.since });
    }
    const last = state.last || 0;
    const problem = !backupHandle ? '' : allowed ? state.problem || '' : 'access';
    return { last, folder: backupHandle ? backupHandle.name : '', ready: allowed && !problem, problem, canFolder: canLink(), count: documents.length, changed: documents.filter((item) => item.mtime > last).length, since: last || state.since || 0 };
  }

  async function backupFolder(handle) {
    const state = await backupOwn();
    await links.put({ at: BACKUP_AT, name: handle.name, handle });
    backupHandle = handle;
    backupHome = null;
    state.seen = {};
    state.layout = 2;
    state.folder = handle.name;
    delete state.problem;
    await writeJson(BACKUP, state);
    const others = (await backupsIn(handle)).filter((item) => item.id !== state.device && item.count);
    const done = await backupMirror(true);
    return { ...done, ...(await backupInfo()), found: others.map((item) => ({ name: String(item.computer || ''), path: item.id, last: item.updated, count: item.count })) };
  }

  async function backupStop() {
    if (links) await links.drop(BACKUP_AT);
    backupHandle = null;
    backupHome = null;
    const state = await backupState();
    for (const key of ['seen', 'folder', 'problem', 'layout', 'removed']) delete state[key];
    await writeJson(BACKUP, state);
    return backupInfo();
  }

  function backupSoon() {
    if (!backupHandle || backupTimer || backupRunning || !(unsent.all || unsent.paths.size)) return;
    backupTimer = setTimeout(() => {
      backupTimer = null;
      backupMirror().catch(() => null);
    }, options.backupWait ?? 8000);
  }

  async function noteIn(folder) {
    try {
      const found = loadJson(await bytesOf(await folder.getFileHandle(kit.NOTE)));
      return found && found.app === 'Manicule' ? found : null;
    } catch (error) {
      if (error?.name === 'NotFoundError' || error?.name === 'TypeMismatchError') return null;
      throw error;
    }
  }

  async function backupsIn(handle, deep = true) {
    const own = await noteIn(handle);
    if (own) return [{ ...own, handle }];
    const out = [];
    let plain = false;
    for await (const [name, item] of handle.entries()) {
      if ((item.kind === 'directory' && name === ROOT.slice(1)) || /\.record\.jsonl$/i.test(name)) plain = true;
      if (item.kind !== 'directory') continue;
      const note = await noteIn(item);
      if (note) out.push({ ...note, handle: item });
      else if (deep && name === kit.HOME) out.push(...(await backupsIn(item, false)));
    }
    if (!out.length && plain && deep) out.push({ handle, updated: 0, count: 0, plain });
    return out.sort((a, b) => (Number(b.updated) || 0) - (Number(a.updated) || 0));
  }

  async function backupPlace(state) {
    if (backupHome) return backupHome;
    const own = (await backupsIn(backupHandle)).find((item) => item.id === state.device);
    if (own) {
      backupHome = new OpfsStore(own.handle, true);
      return backupHome;
    }
    const shelf = backupHandle.name === kit.HOME ? backupHandle : await backupHandle.getDirectoryHandle(kit.HOME, { create: true });
    const title = deviceTitle();
    for (let number = 1; ; number += 1) {
      const name = number === 1 ? title : `${title} ${number}`;
      try {
        await shelf.getDirectoryHandle(name);
        continue;
      } catch (error) {
        if (error?.name === 'TypeMismatchError') continue;
        if (error?.name !== 'NotFoundError') throw error;
      }
      const home = new OpfsStore(await shelf.getDirectoryHandle(name, { create: true }), true);
      state.seen = {};
      await home.write(`/${kit.NOTE}`, backupNote(state, 0));
      backupHome = home;
      return home;
    }
  }

  const sameBytes = (a, b) => Boolean(a && b && a.length === b.length && a.every((value, index) => value === b[index]));

  async function backupTidy(root, rel) {
    const parts = rel.split('/').slice(0, -1);
    while (parts.length) {
      try {
        let folder = root;
        for (const part of parts.slice(0, -1)) folder = await folder.getDirectoryHandle(part);
        await folder.removeEntry(parts[parts.length - 1]);
      } catch (error) {
        return;
      }
      parts.pop();
    }
  }

  async function backupElsewhere(name, bytes) {
    if (name.startsWith(kit.VERSIONS)) {
      for (const item of await walk(BACKUPS)) {
        const rel = item.name === basename(name) && item.size === bytes.length && historyOf.get(basename(dirname(item.path)));
        if (rel && (await isFile(join(ROOT, rel)))) return true;
      }
      return false;
    }
    for (const item of await backupFiles()) if (item.size === bytes.length && sameBytes(await readBytes(item.path), bytes)) return true;
    return false;
  }

  async function backupRetire(target, state, name) {
    delete state.seen[name];
    const bytes = await target.read(`/${name}`);
    if (!bytes) return;
    const kept = name.startsWith(kit.DOCUMENTS) || (name.startsWith(kit.VERSIONS) && !(await isFile(`${dirname(join(ROOT, name.slice(kit.VERSIONS.length)))}.txt`)));
    if (kept && !(await backupElsewhere(name, bytes))) {
      const day = new Date(clock());
      const rel = `${kit.REMOVED}${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}/${name.startsWith(kit.DOCUMENTS) ? name.slice(kit.DOCUMENTS.length) : name}`;
      let spot = rel;
      for (let number = 2; await target.stat(`/${spot}`); number += 1) spot = withName(`/${rel}`, `${stemOf(rel)} ${number}${suffixOf(rel)}`).slice(1);
      await target.write(`/${spot}`, bytes);
      state.removed = { ...(isDict(state.removed) ? state.removed : {}), [spot]: clock() };
    }
    await target.remove(`/${name}`);
    await backupTidy(target.root, name);
  }

  async function backupMove(target, old) {
    const before = new OpfsStore(backupHandle, true);
    for (const rel of Object.keys(old)) {
      const spare = await before.read(`/${rel}`);
      if (!spare || !sameBytes(spare, await target.read(`/${kit.DOCUMENTS}${rel}`))) continue;
      await before.remove(`/${rel}`);
      await backupTidy(backupHandle, rel);
    }
  }

  const backupTrouble = (error) => (shut(error) ? 'access' : error?.name === 'NotFoundError' ? 'gone' : error?.name === 'QuotaExceededError' ? 'full' : 'busy');

  async function backupCopy(state, all, paths, old) {
    const target = await backupPlace(state);
    if (all && !(await target.stat(`/${kit.NOTE}`))) state.seen = {};
    const { out, gone } = all ? { out: await backupAll(), gone: null } : await backupSome(paths, state.seen);
    const names = new Set(out.map((item) => item.name));
    const left = Object.keys(state.seen).filter((name) => (gone ? gone.some((item) => name === item || name.startsWith(`${item}/`)) : !names.has(name)));
    let wrote = 0;
    let missed = '';
    for (const item of out) {
      const stamp = item.mark || stampOf(item);
      if (state.seen[item.name] === stamp) continue;
      try {
        const bytes = item.bytes || (await readBytes(item.path));
        if (!bytes) continue;
        await target.write(`/${item.name}`, bytes);
        state.seen[item.name] = stamp;
        wrote += 1;
      } catch (error) {
        missed = backupTrouble(error);
        if (missed !== 'busy') throw error;
      }
    }
    for (const name of left) await backupRetire(target, state, name);
    for (const [name, when] of Object.entries(isDict(state.removed) ? state.removed : {})) {
      if (clock() - when < KEEP_DAYS * DAY * 1000) continue;
      await target.remove(`/${name}`);
      await backupTidy(target.root, name);
      delete state.removed[name];
    }
    if (old && !missed) await backupMove(target, old);
    if (wrote || left.length) {
      const documents = Object.keys(state.seen).filter((name) => name.startsWith(kit.DOCUMENTS) && isEssayPath(name)).length;
      await target.write(`/${kit.NOTE}`, backupNote(state, documents));
    }
    return { wrote, problem: missed };
  }

  async function backupMirror(ask = false) {
    while (backupRunning) await backupRunning;
    backupRunning = (async () => {
      if (!(await backupAllowed(ask))) return { ok: false, reconnect: Boolean(backupHandle) };
      const began = clock();
      const all = unsent.all || ask;
      const paths = [...unsent.paths];
      unsent.all = false;
      unsent.paths.clear();
      const state = await backupOwn();
      const old = state.layout !== 2 && isDict(state.seen) ? state.seen : null;
      if (state.layout !== 2) state.seen = {};
      let done = null;
      while (!done) {
        const known = Boolean(backupHome);
        try {
          done = await backupCopy(state, all, paths, old);
        } catch (error) {
          const problem = backupTrouble(error);
          backupHome = null;
          if (problem !== 'gone' || !known) done = { wrote: 0, problem };
        }
      }
      if (done.problem) unsent.all = true;
      const fresh = await backupState();
      Object.assign(fresh, { device: state.device, seen: state.seen, removed: state.removed || {}, layout: 2, kind: 'folder' });
      if (done.problem) fresh.problem = done.problem;
      else {
        delete fresh.problem;
        fresh.last = began;
      }
      if (backupHandle) await writeJson(BACKUP, fresh);
      return { ok: !done.problem, ...done };
    })().finally(() => {
      backupRunning = null;
      if (unsent.paths.size) backupSoon();
    });
    return backupRunning;
  }

  async function restoreHistory(source, lead, versions, target) {
    if (!versions.length) return;
    const folder = versionsFolder(target);
    const own = await history.load(folder);
    let told = null;
    for (const file of versions) {
      const bytes = await source.read(lead + file);
      if (!bytes) continue;
      if (file === 'history.json') told = loadJson(bytes);
      else if (/\.txt$/i.test(file) && !(await exists(join(folder, file)))) await store.write(join(folder, file), bytes, source.when(lead + file));
    }
    if (!told) return;
    for (const key of ['names', 'notes', 'stats']) own[key] = { ...(isDict(told[key]) ? told[key] : {}), ...own[key] };
    own.sealed = [...new Set([...own.sealed, ...(Array.isArray(told.sealed) ? told.sealed : [])])];
    await history.store(folder, own);
  }

  async function wasHere(target, text, size) {
    for (const item of await history.snapshots(versionsFolder(target))) {
      if (Math.abs(item.size - size) < 5 && sameText((await readText(item.path)) || '') === text) return true;
    }
    return false;
  }

  async function restoreFrom(source) {
    const found = kit.plan(source.names, unseenName);
    if (!found || (!found.noted && !found.documents.length)) fail('ValueError', 'That is not a Manicule backup');
    const at = (name) => found.start + name;
    const told = found.noted ? loadJson(await source.read(at(kit.NOTE))) || {} : {};
    const places = [[told.documents, ROOT], ...Object.entries(isDict(told.places) ? told.places : {}).map(([label, folder]) => [folder, `${ROOT}/${label}`])].filter(([old, now]) => typeof old === 'string' && old && old !== now);
    const answer = { added: 0, kept: 0, copies: 0, documents: 0, failed: 0, deleted: 0, settings: false, name: String(told.computer || '') };
    const empty = !(await backupFiles()).some((item) => isEssayPath(item.path));
    const settle = async (target, same) => {
      let spot = target;
      for (let number = 1; await exists(spot); number += 1) {
        if (await same(spot)) return { target: spot, fresh: false, number };
        spot = withName(target, `${stemOf(target)} (backup${number === 1 ? '' : ` ${number}`})${suffixOf(target)}`);
      }
      return { target: spot, fresh: true };
    };
    const documents = [...found.documents].sort((a, b) => source.when(at(a.name)) - source.when(at(b.name)));
    for (const { rel, name, history: lead, family, versions } of documents) {
      const clean = kit.safePath(rel);
      const bytes = clean ? await source.read(at(name)) : null;
      if (!bytes) {
        answer.failed += 1;
        continue;
      }
      const home = join(ROOT, clean);
      const text = sameText(fromUtf8(bytes));
      if ((await isFile(home)) && sameText((await readText(home)) || '') !== text && (await wasHere(home, text, bytes.length))) {
        answer.kept += 1;
        continue;
      }
      const { target, fresh } = await settle(home, async (spot) => (await isFile(spot)) && sameText((await readText(spot)) || '') === text);
      for (const item of family) {
        const side = kit.safePath(item.rel);
        const spot = side ? withName(target, stemOf(target)) + side.slice(clean.length - suffixOf(clean).length) : '';
        if (!spot || (await exists(spot))) continue;
        const data = await source.read(at(item.name));
        if (data) await store.write(spot, data, source.when(at(item.name)));
        else answer.failed += 1;
      }
      await restoreHistory(source, at(lead), versions, target);
      if (fresh) await store.write(target, bytes, source.when(at(name)));
      answer[fresh ? 'added' : 'kept'] += 1;
      answer.documents += Number(fresh);
      answer.copies += Number(fresh && target !== home);
    }
    for (const [items, folder] of [[found.loose, ROOT], [found.templates, OWN_TEMPLATES]]) {
      for (const { rel, name } of items) {
        const clean = kit.safePath(rel);
        let bytes = clean ? await source.read(at(name)) : null;
        if (!bytes) {
          answer.failed += 1;
          continue;
        }
        if (folder === OWN_TEMPLATES && places.length && /\.txt$/i.test(rel)) bytes = utf8(kit.rehome(fromUtf8(bytes), places));
        const { target, fresh } = await settle(join(folder, clean), async (spot) => sameBytes(await readBytes(spot), bytes));
        if (fresh) await store.write(target, bytes, source.when(at(name)));
        answer[fresh ? 'added' : 'kept'] += 1;
      }
    }
    if (found.checks) {
      const own = await readJsonOr(CHECKS, {});
      const theirs = kit.shifted(loadJson(await source.read(at(kit.CHECKS_AT))) || {}, places);
      const fresh = Object.entries(theirs).filter(([key]) => under(ROOT, key) && !(key in own));
      if (fresh.length) await writeJson(CHECKS, { ...own, ...Object.fromEntries(fresh) }, 1);
    }
    if (found.settings) answer.settings = await restoreSettings(kit.shifted(loadJson(await source.read(at(kit.PREFS_AT))) || {}, places), empty);
    return answer;
  }

  async function restoreSettings(theirs, empty) {
    const own = await loadPrefs();
    const fresh = Object.entries(theirs).filter(([key, value]) => kit.travels(key) && typeof value === 'string' && value !== own[key] && (empty || !(key in own)));
    if (!fresh.length) return false;
    await writeJson(PREFS, { ...own, ...Object.fromEntries(fresh), 'studio.prefs-changed': String(Math.max(Math.trunc(clock()), prefsStamp(own) + 1)) }, 1);
    try {
      fresh.forEach(([key, value]) => globalThis.localStorage?.setItem(key, value));
    } catch (error) {}
    return true;
  }

  async function backupRestore(bytes) {
    let source;
    try {
      source = kit.openZip(bytes);
    } catch (error) {
      fail('ValueError', 'That is not a Manicule backup');
    }
    return restoreFrom(source);
  }

  async function folderSource(handle, lead = '') {
    const from = new OpfsStore(handle, true);
    const times = new Map();
    const visit = async (dir) => {
      for (const item of (await from.list(dir)) || []) {
        const path = join(dir, item.name);
        if (item.dir) await visit(path);
        else times.set(lead + path.slice(1), item.mtime);
      }
    };
    await visit('/');
    return { names: [...times.keys()], when: (name) => times.get(name) || 0, read: (name) => from.read(`/${name.slice(lead.length)}`).catch(() => null) };
  }

  async function backupRestoreFolder(handle, wanted = '') {
    const [newest] = (await backupsIn(handle)).filter((item) => !wanted || item.id === wanted);
    if (!newest) fail('ValueError', 'There is no Manicule backup in that folder');
    let plainRoot = false;
    if (newest.plain) {
      try {
        await handle.getDirectoryHandle(ROOT.slice(1));
      } catch (error) {
        plainRoot = true;
      }
    }
    return restoreFrom(await folderSource(newest.handle, plainRoot ? kit.ZIPPED : ''));
  }

  async function bringOlder() {
    const table = plainStore.older;
    if (!table) return 0;
    delete plainStore.older;
    const nodes = (await table.load()).filter((node) => !node.dir);
    const times = new Map();
    const spots = new Map();
    const homes = new Map(nodes.filter((node) => under(ROOT, node.path) && isEssayPath(node.path)).map((node) => [basename(versionsFolder(node.path)), relOf(node.path)]));
    for (const node of nodes) {
      let name = '';
      if (under(ROOT, node.path)) name = kit.ZIPPED + relOf(node.path);
      else if (under(OWN_TEMPLATES, node.path)) name = kit.TEMPLATES + node.path.slice(OWN_TEMPLATES.length + 1);
      else if (under(BACKUPS, node.path)) {
        const [folder, file] = node.path.slice(BACKUPS.length + 1).split('/');
        if (homes.has(folder) && file) name = kit.past(homes.get(folder)) + file;
      }
      if (!name) continue;
      times.set(name, node.mtime);
      spots.set(name, node.path);
    }
    const answer = await restoreFrom({ names: [...times.keys()], when: (name) => times.get(name) || 0, read: async (name) => (await table.data(spots.get(name))) || null });
    if (!answer.failed) await table.commit([], [], nodes.map((node) => node.path));
    return answer.added;
  }

  async function storageInfo() {
    const nav = globalThis.navigator;
    let persisted = null;
    let usage = null;
    let quota = null;
    try {
      persisted = nav?.storage?.persisted ? await nav.storage.persisted() : null;
      const estimate = nav?.storage?.estimate ? await nav.storage.estimate() : null;
      usage = estimate ? estimate.usage : null;
      quota = estimate ? estimate.quota : null;
    } catch (error) {}
    const count = (await isDir(ROOT)) ? (await walk(ROOT)).filter((item) => !item.dir && item.name.toLowerCase().endsWith('.txt')).length : 0;
    const screen = globalThis.screen;
    const small = screen ? Math.min(screen.width, screen.height) < 600 : false;
    const app = typeof matchMedia === 'function' && (matchMedia('(display-mode: standalone)').matches || nav?.standalone === true);
    const kept = !plainStore.closed && store.kind !== 'memory';
    const agent = String(nav?.userAgent || '');
    const fades = kept && !app && !persisted && /AppleWebKit/.test(agent) && !/Chrom|Edg\/|Android/.test(agent);
    return { current: ROOT, cloud: null, service: null, chosen: false, count, options: [], backend: store.kind, persisted, usage, quota, kept, fades, label: !kept ? 'Not kept after this window closes' : app ? 'Saved on this device' : fades ? 'Saved in this browser, cleared after 7 days away' : 'Saved in this browser', icon: computer() ? 'laptop' : small ? 'phone' : 'tablet', folders: false };
  }

  const aiText = (bytes) => decoder.decode(bytes).replace(/\r\n?/g, '\n');

  async function aiKinds() {
    const raw = await assets('ai/prompts/index.json');
    let listed;
    try {
      listed = JSON.parse(aiText(raw));
    } catch (error) {
      return [];
    }
    if (!Array.isArray(listed)) return [];
    const out = [];
    for (const item of listed) if (isDict(item) && (await assets(`ai/prompts/${item.id}.txt`))) out.push(item);
    return out;
  }

  function aiFileName(item) {
    if (item.id === 'general') return 'Manicule guide.txt';
    if (item.id === 'everything') return 'Manicule full guide.txt';
    return `Manicule ${item.name} guide.txt`;
  }

  async function aiPrompt(ident) {
    const item = (await aiKinds()).find((entry) => entry.id === ident);
    if (!item) fail('ValueError', 'Unknown guide');
    const text = aiText(await assets(`ai/prompts/${ident}.txt`));
    const folder = join(DATA, 'ai');
    await store.mkdir(folder);
    const target = join(folder, aiFileName(item));
    const old = await store.read(target);
    if (!old || aiText(old) !== text) await store.write(target, utf8(text));
    return { ...item, file: basename(target), path: target, text };
  }

  async function aiShare(name, text) {
    const nav = globalThis.navigator;
    const file = typeof File === 'function' ? new File([text], name, { type: 'text/plain' }) : null;
    if (file && nav && nav.canShare && nav.canShare({ files: [file] })) {
      try {
        await nav.share({ files: [file], title: name });
        return;
      } catch (error) {
        if (error && error.name === 'AbortError') fail('OSError', 'Not shared');
      }
    }
    const doc = globalThis.document;
    if (!doc || typeof URL.createObjectURL !== 'function') fail('OSError', 'Not available on this device');
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
    const link = doc.createElement('a');
    link.href = url;
    link.download = name;
    link.hidden = true;
    doc.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  }

  async function engineWords(path, text) {
    let answer = null;
    try {
      answer = await callEngine('/api/words', { path, source: text }, null);
    } catch (error) {
      answer = null;
    }
    return Number.isInteger(answer) ? answer : findAll(PROSE_WORD, prose(text)).length;
  }

  async function aiCheck(reply) {
    const checked = await callEngine('/api/ai_check', { text: reply }, null);
    if (!isDict(checked) || typeof checked.text !== 'string') fail('OSError', 'Could not check the file');
    return checked;
  }

  async function aiOpen(reply) {
    const checked = await aiCheck(reply);
    const text = checked.text;
    await store.mkdir(ROOT);
    const stem = titleStem(text) || 'Untitled document';
    let path = join(ROOT, `${stem}.txt`);
    let number = 2;
    while ((await exists(path)) || (await exists(recordPath(path)))) {
      path = join(ROOT, `${stem} ${number}.txt`);
      number += 1;
    }
    await store.write(path, utf8(text));
    await freshVersions(path);
    const plainText = tidy(text);
    await append(path, { kind: 'open', words: 0, delta: 0, detail: { text: '' } });
    const chars = plainText.length;
    const detail = { chars, ops: [[0, 0, plainText, 0, 0]], sum: crcUnits(plainText), from: 'ai' };
    await append(path, { kind: 'paste', words: await engineWords(path, plainText), delta: chars, detail });
    await open(path);
    return { ...(await snapshot()), slots: checked.slots };
  }

  async function aiAnswer(route, body) {
    try {
      if (route === '/api/ai_kinds') return { items: await aiKinds(), files: true };
      if (route === '/api/ai_prompt') return await aiPrompt(String(body.id || 'general'));
      if (route === '/api/ai_copy_file') {
        const made = await aiPrompt(String(body.id || 'general'));
        await aiShare(made.file, made.text);
        return { ok: true, file: made.file };
      }
      if (route === '/api/ai_check') return await aiCheck(String(body.text || '').slice(0, 2_000_000));
      if (route === '/api/ai_open') return await aiOpen(String(body.text || '').slice(0, 2_000_000));
    } catch (error) {
      if (isOSError(error)) return { error: plainError(error) };
      if (error instanceof PyErr && error.type === 'ValueError') return { error: error.message || 'Could not do that' };
      throw error;
    }
    return { error: 'Unknown' };
  }

  async function callEngine(route, body, fallback, more = {}) {
    if (engine && engine.route) {
      const answer = await engine.route(route, body, { path: S.path, store, api: handle, exports, ...more });
      if (answer !== undefined) return answer;
    }
    return fallback;
  }

  const engineStub = () => ({ error: 'This works in the app for computers', engine: true });

  async function render(body) {
    const prepared = await exclusive(async () => {
      if (truthy(body.path) && !(S.path && sameFile(await settled(body.path), S.path))) return { done: { ok: true, stale: true } };
      if (!('source' in body)) fail('KeyError', "'source'");
      const saved = await save(body.source, false, body.stamp || 0, body.path, body.rev).catch((error) => ({ unsaved: saveError(error) }));
      S.version += 1;
      return { ...saved, version: S.version, path: S.path, saves: S.saves };
    });
    if (prepared.done) return prepared.done;
    const newer = () => S.path !== prepared.path || (S.saves !== prepared.saves && S.wrote !== body.source);
    const result = await callEngine('/api/render', { ...body, version: prepared.version, essay: prepared.path }, { fatal: 'engine', engine: true }, { newer });
    const out = { ...result, version: prepared.version };
    if (prepared.conflict) out.conflict = true;
    if (prepared.unsaved) out.unsaved = prepared.unsaved;
    if (prepared.rev) out.rev = prepared.rev;
    return out;
  }

  async function shareBytes(bytes, name, type = mimeOf(name)) {
    const nav = globalThis.navigator;
    const file = typeof File !== 'undefined' ? new File([bytes], name, { type }) : null;
    if (file && nav?.canShare?.({ files: [file] })) {
      try {
        await nav.share({ files: [file] });
        return { ok: true, shared: true };
      } catch (error) {
        if (error.name === 'AbortError') return { ok: false, cancelled: true };
      }
    }
    if (typeof document !== 'undefined' && typeof URL !== 'undefined') {
      const url = URL.createObjectURL(new Blob([bytes], { type }));
      const link = document.createElement('a');
      link.href = url;
      link.download = name;
      document.body.append(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
      return { ok: true, downloaded: true };
    }
    return { ok: false, headless: true };
  }

  async function pickFile(accept = '.txt,.manicule,.eb,.docx,.docm,.dotx,.dotm,.pdf') {
    if (typeof document === 'undefined') return undefined;
    return new Promise((resolve) => {
      const input = document.createElement('input');
      input.type = 'file';
      if (computer()) input.accept = accept;
      input.style.display = 'none';
      input.addEventListener('change', () => {
        resolve(input.files && input.files[0] ? input.files[0] : null);
        input.remove();
      });
      input.addEventListener('cancel', () => {
        resolve(null);
        input.remove();
      });
      document.body.append(input);
      input.click();
    });
  }

  async function post(route, body) {
    if (route === '/api/prefs') {
      const clean = {};
      for (const [key, value] of Object.entries(body)) if (key.startsWith('studio.') && pyStr(value).length <= 500000) clean[key] = pyStr(value);
      if (prefsStamp(clean) < prefsStamp(await loadPrefs())) return { ok: true, stale: true };
      await writeJson(PREFS, clean, 1);
      return { ok: true };
    }
    if (route === '/api/link') {
      const url = pyStr(body.url ?? '');
      if (/^https?:\/\/[^\s]+$/.test(url) && typeof window !== 'undefined' && window.open) window.open(url, '_blank', 'noopener');
      return { ok: true };
    }
    if (PINNED.has(route) && truthy(body.path) && S.path && !sameFile(body.path, S.path)) return { ok: true, stale: true };
    if (route === '/api/open') {
      if (!('path' in body)) fail('KeyError', "'path'");
      await open(body.path);
      return snapshot();
    }
    if (route === '/api/record_event') {
      const essay = truthy(body.path) ? await settled(body.path) : S.path;
      if (!essay || !isEssayPath(essay) || !(await isFile(essay))) return { ok: false };
      const items = Array.isArray(body.list) ? body.list : [body];
      if (!items.every((item) => isDict(item) && CLIENT_EVENTS.has(item.kind))) return { ok: false, error: 'Not a writing event' };
      if (await isFile(sidecars(essay)['received.json'])) return { ok: true, received: true };
      for (const item of items) await append(essay, { kind: item.kind, words: item.words ?? null, delta: item.delta ?? null, detail: item.detail ?? null });
      return { ok: true };
    }
    if (route === '/api/record') {
      if (!S.path) return { ok: false };
      const got = await received(S.path);
      const text = (await readText(recordPath(S.path))) || '';
      const stamps = got
        ? { ...(got.verify.stamps ?? blank('none')), pending: false, offline: false, off: false }
        : { ...assess(recordEvents(text), checkRecord(text).ok, [], tsa), pending: false, offline: false, off: true };
      return { ...recordSummary(text), stamps, received: got, thumb: await thumbUrl(S.path) };
    }
    if (route === '/api/record_story') return S.path ? recordStory((await readText(recordPath(S.path))) || '') : { steps: [], from: null };
    if (route === '/api/eb_export') {
      const essay = norm(pyStr(truthy(body.path) ? body.path : S.path || ''));
      if (suffixOf(essay).toLowerCase() !== '.txt' || !(await isFile(essay))) fail('ValueError', 'Open a document first');
      if (await isFile(sidecars(essay)['received.json'])) fail('ValueError', 'A file you received cannot be shared again');
      const chosen = pyStrip(pyStr(truthy(body.target) ? body.target : ''));
      let target = chosen ? norm(chosen) : withSuffix(essay, EXTENSION);
      if (chosen && (!chosen.startsWith('/') || !(await isDir(dirname(target))))) fail('ValueError', 'Choose a folder that exists');
      if (suffixOf(target).toLowerCase() !== EXTENSION) target = `${target}${EXTENSION}`;
      let seal;
      try {
        seal = await pack(essay, target, body.anyway === true);
      } catch (error) {
        if (error instanceof Missing) return { missing: error.message, files: error.problems.map(([key]) => key) };
        throw error;
      }
      await retire(withSuffix(essay, '.eb'), target);
      if (chosen) {
        const saved = await loadLinks();
        saved.links[`${essay}#manicule`] = target;
        await writeJson(LINKS, saved, 1);
      }
      if (body.share === true || (body.share !== false && options.autoShare)) shareBytes(await readBytes(target), basename(target)).catch(() => null);
      return { path: target, seal };
    }
    if (route === '/api/eb_open') {
      if (!('path' in body)) fail('KeyError', "'path'");
      const [essay, checked] = await openBundle(norm(body.path));
      await open(essay);
      return { ...(await snapshot()), verify: checked };
    }
    if (EVIDENCE.has(route)) {
      try {
        if (ENGINE_EVIDENCE.has(route)) return await callEngine(route, body, engineStub());
        return await evidence(route, body);
      } catch (error) {
        if (error instanceof PyErr && error.type === 'ValueError') return { error: error.message };
        throw error;
      }
    }
    if (route === '/api/copy_file') {
      const made = await copyFile(pyStr(body.path ?? ''));
      return { ...(await snapshot()), made };
    }
    if (route === '/api/copy') {
      await copyOpen();
      return snapshot();
    }
    if (route === '/api/save') {
      if ('keep' in body) S.keep = Math.max(0, Math.min(FOREVER, pyInt(body.keep)));
      if (!('source' in body)) fail('KeyError', "'source'");
      try {
        const answer = await save(body.source, truthy(body.leaving), body.stamp || 0, body.path ?? null, body.rev);
        if (answer.ok && !truthy(body.leaving)) handle.saved?.();
        return { conflict: false, ...answer };
      } catch (error) {
        return { ok: false, error: saveError(error) };
      }
    }
    if (route === '/api/save_copy') {
      await saveAside(pyStr(body.source ?? ''), body.path);
      return snapshot();
    }
    if (route === '/api/unsaved') return unsaved(body);
    if (route === '/api/disk') {
      if (truthy(body.claim)) await claim(body.path);
      const path = truthy(body.path) ? await settled(body.path) : S.path;
      const found = path && isEssayPath(path) ? await readText(path, true) : null;
      if (found === null) return { changed: false };
      return { changed: (truthy(body.path) && !sameFile(body.path, path)) || changedElsewhere(found, bookOf(path), body.rev) };
    }
    if (route === '/api/resolve') {
      try {
        return await resolve(pyStr(body.mode ?? 'both'), pyStr(body.source ?? ''), body.path ?? null);
      } catch (error) {
        return { ok: false, error: saveError(error) };
      }
    }
    if (route === '/api/versions') return { versions: S.path ? await history.listing(await historyFolder()) : [] };
    if (route === '/api/version') {
      if (!('name' in body)) fail('KeyError', "'name'");
      return { source: await history.read(await historyFolder(), body.name) };
    }
    if (route === '/api/version_name') {
      const folder = await historyFolder();
      if (truthy(body.name)) await history.rename(folder, body.name, body.label ?? '');
      else {
        const target = await history.snapshot(folder, body.current ?? '', S.keep, { seal: true });
        await history.rename(folder, target, body.label ?? '');
      }
      return { versions: await history.listing(folder) };
    }
    if (route === '/api/version_restore') {
      if (!('name' in body)) fail('KeyError', "'name'");
      const text = await history.restore(await historyFolder(), body.name, body.current ?? '', S.keep);
      await put(S.path, text);
      await landed(S.path, text);
      return { source: text, rev: rev(text), versions: await history.listing(await historyFolder()) };
    }
    if (route === '/api/version_copy') {
      if (!('name' in body)) fail('KeyError', "'name'");
      await copyVersion(body.name);
      return snapshot();
    }
    if (route === '/api/close') {
      await retitle(S.path);
      if (S.path) leave();
      S.path = null;
      return snapshot();
    }
    if (route === '/api/sample') {
      await store.remove(TRYOUT);
      const target = join(TRYOUT, SAMPLE);
      for (const file of SAMPLE_FILES) {
        const raw = await assets(`sample/${SAMPLE}/${file}`);
        if (raw === null) fail('FileNotFoundError', `No such file or directory: 'sample/${SAMPLE}/${file}'`);
        await store.write(join(target, file), raw);
      }
      await open(join(target, `${SAMPLE}.txt`), false);
      return snapshot();
    }
    if (route === '/api/sample_keep') {
      if (!S.path || !under(TRYOUT, S.path)) return [{ error: 'Open the sample first' }, 400];
      const source = dirname(S.path);
      let target = join(ROOT, basename(source));
      let number = 2;
      while (await exists(target)) {
        target = join(ROOT, `${basename(source)} ${number}`);
        number += 1;
      }
      await store.mkdir(ROOT);
      await store.copy(source, target, true);
      await open(join(target, basename(S.path)));
      return snapshot();
    }
    if (route === '/api/new') {
      await create(truthy(body.template) ? body.template : null);
      return snapshot();
    }
    if (route === '/api/starters') return { items: await starters() };
    if (route === '/api/save_template') return saveTemplate(body.name, truthy(body.page) ? body.page : '');
    if (route === '/api/remove_template') return removeTemplate(body.id);
    if (route.startsWith('/api/files_')) return filesAnswer(route, body);
    if (route === '/api/browse') {
      if (truthy(body.taken)) return { taken: await isFile(pyStr(body.path ?? '')) };
      try {
        return space ? spaceView(await browseListing(await spaceStart(body.path), body)) : await browseListing(body.path, body);
      } catch (error) {
        if (error instanceof PyErr && error.type === 'ValueError') return { error: error.message };
        if (isOSError(error)) return { error: plainError(error) };
        throw error;
      }
    }
    if (route === '/api/browse_places') {
      const answer = { places: [{ id: 'essays', name: 'Manicule', path: ROOT, icon: 'essays' }], drives: [], recent: await picksRecent() };
      return space ? { ...answer, drives: await linkedPlaces(), clouds: cloudPlaces(), side: computer() ? 'This PC' : 'This device' } : answer;
    }
    if (route === '/api/pick_recent') return { recent: await picksRemember(body.paths) };
    if (route === '/api/report') return { version, system: globalThis.navigator?.userAgent || 'unknown', python: '', installed: true, log: [] };
    if (route === '/api/update_download' || route === '/api/update_install') return { stage: 'error', error: 'Updates arrive with the app.' };
    if (route === '/api/update_progress') return { stage: 'idle', done: 0, total: 0 };
    if (route === '/api/storage') return storageInfo();
    if (route === '/api/backup_info') return backupInfo();
    if (route === '/api/backup_zip') return backupZip(body);
    if (route === '/api/backup_done') return backupDone();
    if (route === '/api/backup_stop') return backupStop();
    if (route === '/api/backup_now') return { ...(await backupMirror(true)), ...(await backupInfo()) };
    if (route === '/api/cloud_connect') return cloudConnect(body.kind);
    if (route === '/api/cloud_disconnect') return cloudDisconnect(body.kind);
    if (route === '/api/cloud_sync') return cloudSync();
    if (route === '/api/clouds') return { clouds: cloudPlaces() };
    if (route.startsWith('/api/ai_')) return aiAnswer(route, body);
    if (route === '/api/words') {
      if (!S.path || typeof body.source !== 'string') return { words: null };
      try {
        return { words: await engineWords(S.path, body.source) };
      } catch (error) {
        return { words: null };
      }
    }
    if (route === '/api/storage_set') return { error: 'Storage stays on this device.' };
    if (route === '/api/library') return { items: await library() };
    if (route === '/api/forget' || route === '/api/trash') {
      const failed = [];
      const tokens = [];
      const list = truthy(body.paths) ? body.paths : [('path' in body ? body.path : fail('KeyError', "'path'"))];
      for (const path of list) {
        try {
          const token = route === '/api/forget' ? await forget(path) : await trash(path);
          if (token) tokens.push(token);
        } catch (error) {
          failed.push(isOSError(error) ? plainError(error) : error.message);
        }
      }
      if (failed.length && !truthy(body.paths)) fail('ValueError', failed[0]);
      return { ...(await snapshot()), failed: failed.length, undo: tokens };
    }
    if (route === '/api/untrash') {
      const restored = [];
      let lost = 0;
      for (const token of body.tokens || []) {
        try {
          restored.push(await untrash(token));
        } catch (error) {
          lost += 1;
        }
      }
      if (lost && !restored.length) return { error: 'That can no longer be brought back' };
      return { ...(await snapshot()), restored, failed: lost };
    }
    if (route === '/api/rename_file') {
      const renamed = await renameFile(pyStr(body.path ?? ''), pyStr(body.name ?? ''));
      return { ...(await snapshot()), renamed };
    }
    if (route === '/api/import') {
      if (!('name' in body)) fail('KeyError', "'name'");
      if (!('data' in body)) fail('KeyError', "'data'");
      await importBytes(body.name, fromBase64(body.data));
      return snapshot();
    }
    if (route === '/api/copy_export') {
      if (!('name' in body)) fail('KeyError', "'name'");
      if (!('path' in body)) fail('KeyError', "'path'");
      const name = basename(pyStr(body.name));
      const made = exports.get(`${pyStr(body.job ?? '')}/${name}`);
      const target = basename(pyStr(body.path));
      if (!made) return { error: `Could not save ${target}. Is it open in another app?` };
      shareBytes(made.bytes, target, made.type).catch(() => null);
      const saved = await loadLinks();
      const key = `${truthy(body.essay) ? pyStr(body.essay) : S.path}${body.kind === 'map' ? '#map' : suffixOf(name).toLowerCase() === '.docx' ? '#docx' : ''}`;
      saved.links[key] = target;
      await writeJson(LINKS, saved, 1);
      return { ok: true };
    }
    if (route === '/api/export_target') {
      const saved = await loadLinks();
      const key = `${S.path}${['docx', 'manicule', 'map'].includes(body.kind) ? `#${body.kind}` : ''}`;
      const last = saved.links[key] ?? '';
      return { path: last, folder: saved.folder ?? '', exists: Boolean(last) && (await isFile(last)) };
    }
    if (route === '/api/pdf_folder') {
      const saved = await loadLinks();
      saved.folder = pyStr(truthy(body.folder) ? body.folder : '');
      await writeJson(LINKS, saved, 1);
      return { folder: saved.folder };
    }
    if (route === '/api/board') {
      if (!S.path || !sameFile(await settled(pyStr(truthy(body.path) ? body.path : '')), S.path)) return { stale: true };
      return { board: await loadBoard(S.path) };
    }
    if (route === '/api/board_save') {
      const essay = await settled(pyStr(truthy(body.path) ? body.path : ''));
      if (suffixOf(essay).toLowerCase() !== '.txt' || !(await isFile(essay))) return { stale: true };
      if (body.board === null || body.board === undefined) {
        if (truthy(body.settle)) await mapSettle(essay);
        return { ok: true };
      }
      await saveBoard(essay, boardClean(body.board));
      if (truthy(body.settle)) await mapSettle(essay);
      return { ok: true };
    }
    if (route === '/api/map_versions') {
      const essay = norm(pyStr(truthy(body.path) ? body.path : ''));
      if (suffixOf(essay).toLowerCase() !== '.txt' || !(await isFile(essay))) return { stale: true };
      await mapSettle(essay);
      return mapVersions(essay);
    }
    if (route === '/api/map_export') return mapExport(body);
    if (route === '/api/upload_url') {
      try {
        const essay = S.path;
        const picture = await shownPicture(await pictureFrom(body.url));
        return { path: await exclusive(() => upload(picture.name, picture.data, essay)) };
      } catch (error) {
        return { error: (error instanceof PyErr && error.message) || 'Not an image' };
      }
    }
    if (route === '/api/restore_copy') {
      const made = await restoreCopy(body.source, Number.isFinite(Number(body.at)) ? Number(body.at) : 0);
      if (made === null) return { error: 'Nothing to restore at this point' };
      return { ...(await snapshot()), made: basename(made) };
    }
    if (route === '/api/process_doc') {
      if (!S.path) return { error: 'Open a document first' };
      const made = await callEngine('/api/process_source', { parts: isDict(body.parts) ? body.parts : {} }, null);
      if (!made || made.error || !made.path) return { error: (made && made.error) || 'Could not make the pages' };
      await writeText(made.path, made.source);
      await open(made.path);
      return snapshot();
    }
    if (route === '/api/evidence_marks') {
      try {
        return await evidenceMarks(body);
      } catch (error) {
        if (error instanceof PyErr && error.type === 'ValueError') return { error: error.message };
        throw error;
      }
    }
    if (route === '/api/capture_web_snapshot') return { error: 'Snapshots work in the desktop app' };
    if (route === '/api/peek') {
      const item = pyStr(truthy(body.path) ? body.path : '');
      if (!item.toLowerCase().endsWith('.txt') || !(await isFile(item))) return {};
      return peek(item);
    }
    if (route === '/api/first_page') return {};
    if (route === '/api/bye' || route === '/api/client_error') return { ok: true };
    if (route === '/api/storage_cloud' || route === '/api/storage_undo') return { error: 'Your documents stay in this browser' };
    if (route === '/api/upload') {
      if (!('name' in body)) fail('KeyError', "'name'");
      if (!('data' in body)) fail('KeyError', "'data'");
      const essay = S.path;
      const picture = await shownPicture(body);
      return { path: await exclusive(() => upload(picture.name, picture.data, essay)) };
    }
    if (/^\/api\/kit\/[a-z]+\/[a-z]+$/.test(route)) return callEngine(route, body, engineStub());
    if (route === '/api/check' && !S.path) return { findings: [], tasks: TASKS.map(([id, name, ib]) => ({ id, name, ib })), criteria: [], ticks: [] };
    if (route === '/api/check_save') {
      if (!S.path) return { ok: false };
      await checksSave(S.path, body.task ?? null, isDict(body.ticks) ? body.ticks : null, Array.isArray(body.own) ? body.own : null);
      return { ok: true };
    }
    if (route === '/api/version_pages') {
      if (!S.path) return { error: 'No document is open' };
      if (!('name' in body)) fail('KeyError', "'name'");
      const source = await exclusive(async () => history.read(await historyFolder(), body.name));
      return callEngine(route, { ...body, source }, engineStub());
    }
    if (route === '/api/export' || route === '/api/export_docx') {
      const essay = truthy(body.path) ? await settled(body.path) : S.path;
      if (!essay || !(S.path && sameFile(essay, S.path)) && !(isEssayPath(essay) && (await isFile(essay)))) return { error: 'The document is not there any more' };
      return callEngine(route, body, engineStub(), { path: essay });
    }
    if (ENGINE_ROUTES.has(route)) return callEngine(route, body, engineStub());
    if (route === '/api/cloud_getting') return { name: '' };
    if (route === '/api/cloud_start') return { error: 'This works in the app for computers' };
    if (route === '/api/open_path') return { error: 'File not found' };
    if (route === '/api/reveal') return { ok: true };
    return undefined;
  }

  async function news() {
    try {
      const raw = await assets('whatsnew.json');
      return raw ? JSON.parse(fromUtf8(raw)) : {};
    } catch (error) {
      return {};
    }
  }

  async function get(route, query) {
    if (route === '/api/state') return json(await snapshot());
    if (route === '/api/places') return json(await places());
    if (route === '/api/ping') return json({ ok: true });
    if (route === '/api/update') return json({ current: version, latest: '', url: '', newer: false, news: await news(), installer: null, canInstall: false, progress: { stage: 'idle', done: 0, total: 0 } });
    if (route === '/api/file_bytes' || route === '/api/thumb_file') {
      try {
        const path = await cleanPath(query.get('path'), 'file');
        if (route === '/api/thumb_file' && !IMAGES.has(suffixOf(path).toLowerCase())) return { status: 204, type: 'text/plain', body: null };
        return { status: 200, type: mimeOf(path), body: await readBytes(path) };
      } catch (error) {
        return { status: 204, type: 'text/plain', body: null };
      }
    }
    if (route.startsWith('/file/') && S.path) {
      const base = dirname(S.path);
      const file = (await linkedMap(S.path)).get(linkKey(route.slice(6))) || join(base, route.slice(6));
      if (under(base, file) && (await isFile(file))) return { status: 200, type: mimeOf(file), body: await readBytes(file) };
    }
    if (route.startsWith('/thumb/')) {
      const file = join(THUMBS, basename(route));
      if (suffixOf(file) === '.png' && (await isFile(file))) {
        const body = await readBytes(file);
        return { status: 200, type: body && body[0] === 0x3c ? 'image/svg+xml' : 'image/png', body };
      }
    }
    if (route.startsWith('/mytemplates/')) {
      const file = join(OWN_TEMPLATES, basename(route));
      if (suffixOf(file) === '.png' && (await isFile(file))) return { status: 200, type: 'image/png', body: await readBytes(file) };
    }
    if (route.startsWith('/export/')) {
      const key = route.slice('/export/'.length);
      const made = exports.get(key);
      if (made?.once) exports.delete(key);
      if (made) return { status: 200, type: made.type, body: made.bytes };
    }
    return { status: 404, type: 'text/plain', body: utf8('not found') };
  }

  const json = (payload, status = 200) => ({ status, type: 'application/json', body: utf8(JSON.stringify(payload, (key, value) => (typeof value === 'bigint' ? Number(value) : value))), payload });

  async function request(method, url, text = '') {
    const parsedUrl = new URL(url, 'http://local');
    const route = routeOf(decodeURIComponent(parsedUrl.pathname));
    if (method.toUpperCase() === 'GET') return exclusive(() => get(route, parsedUrl.searchParams)).catch((error) => json({ error: apiError(error) }, 500));
    let body;
    try {
      body = route === '/api/record_event' ? pyParse(text || '{}') : JSON.parse(text || '{}');
    } catch (error) {
      return json({ error: `JSONDecodeError: ${error.message}` }, 500);
    }
    if (!isDict(body)) return json({ error: "AttributeError: 'list' object has no attribute 'get'" }, 500);
    try {
      if (route === '/api/render') return json(await render(body));
      if (route === '/api/files_link') {
        if (!canLink()) return json({ error: 'Not available here' });
        let picked;
        try {
          picked = await globalThis.showDirectoryPicker({ id: 'manicule-folder', mode: 'readwrite' });
        } catch (error) {
          return json({ cancelled: true });
        }
        return json(await exclusive(() => linkFolder(picked)));
      }
      if (route === '/api/backup_folder') {
        if (!canLink()) return json({ error: 'Not available here' });
        let picked;
        try {
          picked = await globalThis.showDirectoryPicker({ id: 'manicule-backup', mode: 'readwrite' });
        } catch (error) {
          return json({ cancelled: true });
        }
        return json(await backupFolder(picked));
      }
      if (route === '/api/backup_restore' && body.path && backupHandle) return json(await exclusive(async () => ({ ...(await backupRestoreFolder(backupHandle, pyStr(body.path))), ...(await snapshot()) })));
      if (route === '/api/backup_restore' && body.folder === true) {
        if (!canLink()) return json({ error: 'Not available here' });
        let picked;
        try {
          picked = await globalThis.showDirectoryPicker({ id: 'manicule-backup', mode: 'read' });
        } catch (error) {
          return json({ cancelled: true });
        }
        handle.restoring?.();
        return json(await exclusive(async () => ({ ...(await backupRestoreFolder(picked)), ...(await snapshot()) })));
      }
      if (route === '/api/backup_restore') {
        const file = body.data ? null : await pickFile('.zip,application/zip');
        if (file === undefined) return json({ headless: true });
        if (file === null && !body.data) return json({ cancelled: true });
        handle.restoring?.();
        const bytes = body.data ? fromBase64(body.data) : new Uint8Array(await file.arrayBuffer());
        return json(await exclusive(async () => ({ ...(await backupRestore(bytes)), ...(await snapshot()) })));
      }
      if (route === '/api/pick') {
        const file = await pickFile();
        if (file === undefined) return json({ headless: true });
        return json(await exclusive(async () => {
          if (file) await importBytes(file.name, new Uint8Array(await file.arrayBuffer()));
          return snapshot();
        }));
      }
      if (route === '/api/starters') await Promise.all(STARTERS.map(([ident]) => starterText(ident).catch(() => null)));
      const outside = UPLOADS.has(route) || ENGINE_ROUTES.has(route) || ENGINE_EVIDENCE.has(route) || route.startsWith('/api/kit/') || route === '/api/words' || route === '/api/ai_check' || route.startsWith('/api/cloud') || BACKUP_ROUTES.has(route);
      const answer = await (outside ? post(route, body) : exclusive(() => post(route, body)));
      if (answer === undefined) return { status: 404, type: 'text/plain', body: utf8('not found') };
      if (Array.isArray(answer)) return json(answer[0], answer[1]);
      return json(answer);
    } catch (error) {
      return json({ error: apiError(error) }, 500);
    }
  }

  async function call(route, body = {}, method = 'POST') {
    const reply = await request(method, route, method === 'GET' ? '' : JSON.stringify(body));
    if (reply.payload !== undefined) return reply.payload;
    return reply;
  }

  function install(target = globalThis) {
    const original = target.fetch.bind(target);
    const origin = target.location ? target.location.origin : 'http://local';
    const local = (url) => url.origin === origin && LOCAL.test(routeOf(url.pathname));
    target.fetch = async (input, init = {}) => {
      const requestInput = typeof Request !== 'undefined' && input instanceof Request ? input : null;
      const url = new URL(requestInput ? requestInput.url : String(input), target.location ? target.location.href : 'http://local/');
      if (!local(url)) return original(input, init);
      const method = (init.method || requestInput?.method || 'GET').toUpperCase();
      let text = '';
      if (init.body !== undefined && init.body !== null) text = typeof init.body === 'string' ? init.body : await new Response(init.body).text();
      else if (requestInput && method !== 'GET') text = await requestInput.clone().text();
      const reply = await request(method, `${url.pathname}${url.search}`, text);
      return new Response(reply.status === 204 ? null : reply.body, { status: reply.status, headers: { 'Content-Type': reply.type, 'Cache-Control': 'no-store' } });
    };
    const nav = target.navigator;
    if (nav && nav.sendBeacon) {
      const beacon = nav.sendBeacon.bind(nav);
      nav.sendBeacon = (input, data) => {
        const url = new URL(String(input), target.location ? target.location.href : 'http://local/');
        if (!local(url)) return beacon(input, data);
        const text = data === undefined || data === null ? Promise.resolve('') : typeof data === 'string' ? Promise.resolve(data) : new Response(data).text();
        text.then((body) => request('POST', `${url.pathname}${url.search}`, body)).catch(() => null);
        return true;
      };
    }
    return handle;
  }

  async function persist(ask = true) {
    const storage = globalThis.navigator?.storage;
    try {
      if (!storage?.persisted) return false;
      if ((await storage.persisted()) || !ask || !storage.persist) return await storage.persisted();
      return await storage.persist();
    } catch (error) {
      return false;
    }
  }

  async function fileUrl(path) {
    const raw = await readBytes(path);
    if (raw === null || typeof URL === 'undefined') return '';
    return URL.createObjectURL(new Blob([raw], { type: mimeOf(path) }));
  }

  async function exportBundle(path = S.path) {
    const reply = await call('/api/eb_export', { path, share: false });
    if (reply.error || reply.missing) return reply;
    return { ...reply, bytes: await readBytes(reply.path) };
  }

  async function reachable(path) {
    if (!space || typeof path !== 'string') return true;
    const at = store.top(path);
    const link = at ? store.links.get(at) : null;
    if (link && link.cloud) return link.ready();
    if (!link || link.ok || typeof link.handle.queryPermission !== 'function') return true;
    try {
      return (await link.handle.queryPermission({ mode: 'readwrite' })) === 'granted';
    } catch (error) {
      return false;
    }
  }

  const handle = {
    ROOT,
    DATA,
    store,
    request,
    call,
    install,
    persist,
    device,
    savedPrefs: () => exclusive(loadPrefs),
    share: shareBytes,
    shareFile: async (path) => shareBytes(await readBytes(path), basename(path)),
    pickFile,
    importFile: (file) => exclusive(async () => {
      await importBytes(file.name, new Uint8Array(await file.arrayBuffer()));
      return snapshot();
    }),
    importBytes: (name, bytes) => exclusive(async () => {
      await importBytes(name, bytes);
      return snapshot();
    }),
    exportBundle,
    fileUrl,
    setThumb: (path, png) => store.write(join(THUMBS, thumbName(path)), png),
    reachable,
    setPeek: async (path, png) => {
      const name = thumbName(path).replace('.png', '-at.png');
      await store.write(join(THUMBS, name), png);
      const found = await stat(join(THUMBS, name));
      return `${base}thumb/${name}?t=${found ? Math.trunc(found.mtime) : Math.trunc(clock())}`;
    },
    setExport,
    state: () => ({ path: S.path, keep: S.keep }),
    appendRecord: (path, event) => exclusive(() => append(norm(path), event)),
    setVersion: (value) => {
      version = value;
    },
    deliver: () => exclusive(() => deliver()),
    backupNow: () => (backupHandle && (unsent.all || unsent.paths.size) ? backupMirror() : null),
  };

  async function alreadyIn(path, item) {
    const text = (await readText(recordPath(path))) || '';
    const recent = recordEvents(text).slice(-40);
    const kind = item.body.kind;
    const ops = isDict(item.body.detail) && Array.isArray(item.body.detail.ops) ? JSON.stringify(item.body.detail.ops) : null;
    if (ops) return recent.some((event) => event.kind === kind && isDict(event.detail) && JSON.stringify(event.detail.ops) === ops);
    const last = recent[recent.length - 1];
    if (kind === 'close' || kind === 'open') return Boolean(last && last.kind === kind);
    return false;
  }

  async function replay(items) {
    const keep = S.path;
    const done = [];
    const left = [];
    for (const item of Array.isArray(items) ? items : []) {
      if (!isDict(item) || !isDict(item.body)) continue;
      const at = Number(item.at) || 0;
      try {
        const path = norm(pyStr(item.body.path || ''));
        if (!(await reachable(path))) {
          left.push(item);
          continue;
        }
        if (item.route === '/api/save' && isEssayPath(path) && typeof item.body.source === 'string' && !(await isFile(path))) {
          await unsaved({ path, source: item.body.source, at });
          continue;
        }
        if (!path || !(await isFile(path)) || (await isFile(sidecars(path)['received.json']))) continue;
        const book = keep && sameFile(path, keep) ? S : bookOf(path);
        S.path = path;
        if (item.route === '/api/save' && typeof item.body.source === 'string') {
          const found = await stat(path);
          const text = await readText(path, true);
          const beside = await readText(withName(path, `${stemOf(path)} (${device}).txt`));
          if (text !== null && sameText(text) !== sameText(item.body.source) && sameText(beside || '') !== sameText(item.body.source) && !(found && at && found.mtime > at)) {
            if (S.keep > 0 && pyStrip(text)) await history.snapshot(await historyFolder(path), text, S.keep, { seal: true });
            await writeEssay(path, item.body.source);
            wrote(item.body.source, book);
            await backup(item.body.source, false, path);
            done.push({ route: item.route, path });
          }
        } else if (item.route === '/api/board_save' && isDict(item.body.board)) {
          const board = boardClean(item.body.board);
          const found = await stat(boardFile(path));
          if ((found && at && found.mtime > at) || (await readText(boardFile(path), true)) === boardText(board)) continue;
          await saveBoard(path, board);
          await mapSettle(path);
          done.push({ route: item.route, path });
        } else if (item.route === '/api/record_event' && CLIENT_EVENTS.has(item.body.kind) && !(await alreadyIn(path, item))) {
          const last = recordEvents((await readText(recordPath(path))) || '').slice(-1)[0];
          pinnedAt = at && !(last && Number(last.t) > at) ? at : null;
          try {
            await append(path, { kind: item.body.kind, words: item.body.words ?? null, delta: item.body.delta ?? null, detail: item.body.detail ?? null });
          } finally {
            pinnedAt = null;
          }
          done.push({ route: item.route, path, kind: item.body.kind });
        }
      } catch (error) {
        left.push(item);
      }
    }
    S.path = keep;
    return { done, left };
  }

  if (!version) {
    const raw = await assets('version.txt');
    version = raw ? pyStrip(fromUtf8(raw)) : '';
  }
  try {
    await purgeHeld();
  } catch (error) {}
  try {
    await exclusive(bringOlder);
  } catch (error) {}
  return handle;
}

export async function cloudReturn(auth = createAuth()) {
  if (typeof location === 'undefined') return null;
  const back = await auth.finish(location.href);
  if (back) {
    let target = back.from || '';
    try {
      const url = new URL(target || location.href);
      if (url.origin !== location.origin) target = '';
      else target = `${url.pathname}${url.search}`;
    } catch (error) {
      target = '';
    }
    history.replaceState(null, '', target || location.pathname);
    if (back.ok) {
      provider(back.kind, auth).account().then((who) => auth.label(back.kind, who.name, who.hint)).catch(() => {});
    }
    return back;
  }
  for (const kind of auth.connected()) {
    if (auth.needsRenew(kind)) {
      auth.kv.set(`renew:${kind}`, Date.now());
      location.replace(await auth.start(kind, { quiet: true, from: location.href }));
      return { away: true };
    }
  }
  return null;
}

export async function boot(options = {}) {
  const cloudAuth = options.cloudAuth || createAuth();
  const back = await cloudReturn(cloudAuth);
  if (back && back.away) await new Promise(() => {});
  const api = await createApi({ autoShare: true, space: true, cloudAuth, ...options });
  if (typeof window !== 'undefined') window.MANICULE_CLOUD = back && !back.away ? { kind: back.kind, ok: back.ok, quiet: back.quiet, name: CLOUD_NAMES[back.kind] } : null;
  api.install();
  const persisted = await api.persist(false);
  if (typeof window !== 'undefined') {
    window.SAVED_PREFS = await api.savedPrefs();
    window.MANICULE_STORAGE = { backend: api.store.kind, persisted };
  }
  return api;
}

export const internals = { KeyedStore, OpfsStore, idbTable, sha256, sha1, crcUnits, canonical, pyParse, pyDumps, floatRepr, pyRound, pySum, plain, displayTitle, titleStem, recordCode, cut, settle, PyFloat, Matcher, matchQuote, boardSeed, boardClean, verifyBundle, norm, changes, fallbackWords: (text) => findAll(PROSE_WORD, prose(text)).length };
