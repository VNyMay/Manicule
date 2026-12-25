const TABLE_FILES = new Set(['csv', 'tsv', 'xlsx', 'xlsm']);
const TABLE_OTHERS = new Set(['xls', 'xlsb', 'ods', 'numbers']);
const TABLE_MOST = { rows: 1000, cells: 8000, columns: 40, text: 8000000, xml: 60000000 };
const TABLE_MERGED = '\u0001';
const TABLE_PICKS = ['cols', 'rows', 'sort', 'group'];
const TABLE_CODES = {
  0: 'General', 1: '0', 2: '0.00', 3: '#,##0', 4: '#,##0.00', 9: '0%', 10: '0.00%', 11: '0.00E+00', 14: 'short', 15: 'd-mmm-yy', 16: 'd-mmm', 17: 'mmm-yy',
  18: 'h:mm AM/PM', 19: 'h:mm:ss AM/PM', 20: 'h:mm', 21: 'h:mm:ss', 22: 'short h:mm', 37: '#,##0;(#,##0)', 38: '#,##0;(#,##0)', 39: '#,##0.00;(#,##0.00)', 40: '#,##0.00;(#,##0.00)',
  45: 'mm:ss', 46: '[h]:mm:ss', 47: 'mm:ss.0', 48: '0.0E+0',
};
const TABLE_GREEK = new Set('alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi pi rho sigma tau upsilon phi chi psi omega'.split(' '));
const TABLE_GREEK_BIG = new Set('Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega'.split(' '));
const TABLE_SMALL = new Set('max min avg mean med eff net tot total sum ref obs exp crit rms std init final'.split(' '));
const TABLE_LANGS = { 1: 'ar', 7: 'de', 9: 'en', 10: 'es', 12: 'fr' };

function tableFile(file) {
  const ext = fpExt(String((file && file.name) || ''));
  return TABLE_FILES.has(ext) || TABLE_OTHERS.has(ext);
}

function tableRefuse(text) {
  return Object.assign(new Error(text), { said: true });
}

function tableDecode(bytes) {
  const read = (label, fatal = false) => new TextDecoder(label, { fatal }).decode(bytes, { stream: true });
  if (bytes[0] === 0xff && bytes[1] === 0xfe) return read('utf-16le');
  if (bytes[0] === 0xfe && bytes[1] === 0xff) return read('utf-16be');
  if (bytes.subarray(0, 65536).includes(0)) throw tableRefuse('Choose a .csv or Excel file');
  try {
    return read('utf-8', true);
  } catch (error) {
    let high = 0;
    let run = 0;
    let words = 0;
    for (let i = 0; i < Math.min(bytes.length, 200000); i += 1) {
      if (bytes[i] >= 0x80) {
        high += 1;
        run += 1;
      } else {
        if (run > 2) words += run;
        run = 0;
      }
    }
    return read(words + (run > 2 ? run : 0) > high / 2 ? 'windows-1256' : 'windows-1252');
  }
}

function tableDelim(text, name) {
  if (/\.tsv$/i.test(name) && text.includes('\t')) return '\t';
  const sample = text.slice(0, 20000);
  let best = ',';
  let most = 0;
  ['\t', ';', '|', ','].forEach((delim) => {
    const rows = sheetCsv(sample, delim).slice(0, 200);
    if (rows.length > 1 && sample.length < text.length) rows.pop();
    const widths = rows.filter((row) => row.some((cell) => cell.trim())).map((row) => row.length);
    const wide = widths.filter((width) => width > 1);
    if (!wide.length) return;
    const even = Math.max(...wide.map((width) => wide.filter((other) => other === width).length));
    const score = (wide.length + even) / widths.length;
    if (score > most) [best, most] = [delim, score];
  });
  return best;
}

function tableRecords(text) {
  let list = JSON.parse(text);
  if (!Array.isArray(list)) list = [list];
  const keys = [...new Set(list.flatMap((item) => Object.keys(Object(item))))];
  return [keys, ...list.map((item) => keys.map((key) => (item[key] === null || item[key] === undefined ? '' : String(item[key]))))];
}

function tableTextRows(text, name) {
  if (/\.json$/i.test(name)) return tableRecords(text);
  const told = text.match(/^sep=(.)\r?\n/i);
  const body = told ? text.slice(told[0].length) : text;
  return sheetCsv(body, told ? told[1] : tableDelim(body, name)).filter((row) => row.length > 1 || row[0].trim());
}

function tableTidy(rows) {
  const full = (row) => Boolean(row) && row.some((cell) => String(cell || '').trim());
  const kept = rows.filter((row, at) => full(row) || (at > 0 && full(rows[at - 1])));
  while (kept.length && !full(kept[kept.length - 1])) kept.pop();
  let first = Infinity;
  let last = 0;
  kept.forEach((row) => {
    for (let c = 0; c < row.length; c += 1) {
      if (!String(row[c] || '').trim()) continue;
      first = Math.min(first, c);
      last = Math.max(last, c);
    }
  });
  if (!kept.length) return { rows: [], total: 0, columns: 0 };
  const columns = last - first + 1;
  const width = Math.min(columns, TABLE_MOST.columns);
  const most = Math.min(TABLE_MOST.rows, Math.floor(TABLE_MOST.cells / width));
  return { rows: kept.slice(0, most).map((row) => Array.from({ length: width }, (_, c) => row[first + c] ?? '')), total: kept.length, columns };
}

function tableHeading(text, numeric, coded) {
  if (!/^\p{L}[\p{L}\d]*(?:_[\p{L}\d]+)*$/u.test(text)) return null;
  const [first, ...rest] = text.split('_');
  const greek = (part) => TABLE_GREEK.has(part) || TABLE_GREEK_BIG.has(part);
  const sign = (part) => (greek(part) ? `\\${part}` : part);
  const symbol = numeric && coded && (greek(first) || /^[A-Za-z]$/.test(first));
  if (!rest.length) return symbol ? `$${sign(first)}$` : null;
  if (symbol && rest.length === 1) {
    const [low] = rest;
    if (/^[A-Za-z]$/.test(low)) return `$${sign(first)}_${low}$`;
    if (greek(low) || /^\d+$/.test(low)) return `$${sign(first)}_{${sign(low)}}$`;
    if (TABLE_SMALL.has(low)) return `$${sign(first)}_{\\text{${low}}}$`;
  }
  const words = [symbol ? `$${sign(first)}$` : first, ...rest].join(' ');
  return symbol || first !== first.toLowerCase() ? words : words[0].toUpperCase() + words.slice(1);
}

function tableHeadings(rows) {
  const [head, ...body] = rows;
  const number = (cell) => SHEET_NUMBER.test(String(cell).trim());
  const names = head.map((cell) => String(cell).trim());
  if (!body.length || names.some(number)) return [];
  const coded = names.some((name) => /^[\p{L}\d]+(?:_[\p{L}\d]+)+$/u.test(name) || TABLE_GREEK.has(name));
  return names.map((name, c) => {
    const cells = body.map((row) => row[c]).filter((cell) => String(cell || '').trim());
    return tableHeading(name, cells.length > 0 && cells.filter(number).length >= 0.8 * cells.length, coded);
  });
}

function tableLines(rows, { flat, names }) {
  const heads = names && rows.length ? tableHeadings(rows) : [];
  return serializeGrid({ rows: rows.map((row, r) => row.map((cell, c) => (r === 0 && heads[c]) || tableCell(cell, flat))), sep: null });
}

function tableNamed(model) {
  return ['cols', 'sort', 'group', 'decimals', 'sci'].some((key) => /[^\d\s,]/.test(rowGet(model, key).replace(/#\d+(?:=\d+)?/g, '')));
}

function tableHeadless(model) {
  return /^(no|off|false)$/i.test(rowGet(model, 'header').trim());
}

function tableCell(value, flat = false) {
  const text = String(value);
  if (text[0] === TABLE_MERGED) return flat ? '' : text.slice(1);
  const power = text.trim().replace(/−/g, '-').match(/^([-+]?\d+(?:\.\d+)?)e([-+]?)0*(\d+)$/i);
  if (power && (power[1].includes('.') || power[2])) return Number(power[1]) ? `$${power[1]}\\times 10^{${power[2] === '-' ? '-' : ''}${power[3]}}$` : '0';
  const line = text.replace(/[\u0000-\u0008\u000e-\u001f\u007f\u200b\ufeff]/g, '').replace(/\s*[\r\n\u000b\u000c\u0085\u2028\u2029]\s*/g, ' ').replace(/\t/g, ' ').trim();
  return pipeWord(escapeText(line)
    .replace(/\|/g, '\\|')
    .replace(/(?<![\w@/.])@(?=[A-Za-z])/g, '\\@'));
}

async function tableZip(file) {
  const tail = new DataView(await file.slice(Math.max(0, file.size - 65557)).arrayBuffer());
  let at = tail.byteLength - 22;
  while (at >= 0 && tail.getUint32(at, true) !== 0x06054b50) at -= 1;
  if (at < 0) throw new Error('No list of parts');
  const from = tail.getUint32(at + 16, true);
  const list = new DataView(await file.slice(from, from + tail.getUint32(at + 12, true)).arrayBuffer());
  const parts = new Map();
  for (let p = 0; p + 46 <= list.byteLength && list.getUint32(p, true) === 0x02014b50;) {
    const size = list.getUint16(p + 28, true);
    const name = new TextDecoder().decode(new Uint8Array(list.buffer, p + 46, size));
    parts.set(name.toLowerCase(), { method: list.getUint16(p + 10, true), packed: list.getUint32(p + 20, true), at: list.getUint32(p + 42, true) });
    p += 46 + size + list.getUint16(p + 30, true) + list.getUint16(p + 32, true);
  }
  return parts;
}

async function tablePart(file, part, enough = null) {
  if (!part) return '';
  const head = new DataView(await file.slice(part.at, part.at + 30).arrayBuffer());
  const from = part.at + 30 + head.getUint16(26, true) + head.getUint16(28, true);
  let stream = file.slice(from, from + part.packed).stream();
  if (part.method === 8) stream = stream.pipeThrough(new DecompressionStream('deflate-raw'));
  const reader = stream.pipeThrough(new TextDecoderStream()).getReader();
  let text = '';
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    text += value;
    if (text.length > TABLE_MOST.xml || (enough && enough.test(text))) {
      reader.cancel().catch(() => null);
      break;
    }
  }
  return /<\w+:(?:worksheet|workbook|sst|styleSheet)\b/.test(text.slice(0, 2000)) ? text.replace(/<(\/?)\w+:/g, '<$1') : text;
}

function tableXml(text) {
  const names = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" };
  return String(text || '')
    .replace(/&(?:#x([\da-f]+)|#(\d+)|(\w+));/gi, (whole, hex, digits, name) => (name ? names[name] ?? whole : String.fromCodePoint(hex ? parseInt(hex, 16) : Number(digits))))
    .replace(/_x([\da-f]{4})_/gi, (_, hex) => String.fromCharCode(parseInt(hex, 16)));
}

function tableAttr(tag, name) {
  const found = tag.match(new RegExp(`(?:^|[\\s:])${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)')`));
  return found ? tableXml(found[1] ?? found[2]) : '';
}

function tableWords(xml) {
  return [...String(xml || '').replace(/<rPh\b[\s\S]*?<\/rPh>/g, '').matchAll(/<t\b[^>]*?(?:\/>|>([\s\S]*?)<\/t>)/g)].map((item) => tableXml(item[1])).join('');
}

function tablePlain(value) {
  return String(Number.isInteger(value) ? value : Number(value.toPrecision(10)));
}

function tableDate(value, code, shift) {
  const days = value + shift;
  const when = new Date(Math.round((days + (days < 60 ? 1 : 0) - 25569) * 86400) * 1000);
  if (Number.isNaN(when.getTime())) return tablePlain(value);
  const lang = TABLE_LANGS[parseInt((code.match(/\[\$[^\]-]*-([\da-f]+)\]/i) || [])[1] || '0', 16) & 0xff] || navigator.language || 'en';
  const named = (options) => new Intl.DateTimeFormat(lang, { ...options, timeZone: 'UTC', numberingSystem: 'latn' }).format(when).replace(/[\u200e\u200f]/g, '');
  const tokens = code.match(/"[^"]*"|\\.|_.|\*.|\[[^\]]*\]|short|AM\/PM|A\/P|y+|m+|d+|h+|s+(?:\.0+)?|[\s\S]/gi) || [];
  const half = tokens.some((token) => /^(?:AM\/PM|A\/P)$/i.test(token));
  const kinds = tokens.map((token) => ((token.match(/^\[?([ymdhs])\1*(?:\.0+)?\]?$/i) || [])[1] || '').toLowerCase());
  const near = (at, step) => {
    let k = at + step;
    while (k >= 0 && k < kinds.length && !kinds[k]) k += step;
    return kinds[k];
  };
  const pad = (number, size) => String(number).padStart(size, '0');
  const total = Math.round(value * 86400);
  return tokens.map((token, at) => {
    const size = token.length;
    const kind = kinds[at];
    if (token === 'short') return named({ day: 'numeric', month: 'numeric', year: 'numeric' });
    if (token[0] === '[') return kind === 'h' ? pad(Math.floor(total / 3600), size - 2) : kind === 'm' ? pad(Math.floor(total / 60), size - 2) : kind === 's' ? pad(total, size - 2) : '';
    if (kind === 'y') return size > 2 ? String(when.getUTCFullYear()) : pad(when.getUTCFullYear() % 100, 2);
    if (kind === 'd') return size > 2 ? named({ weekday: size > 3 ? 'long' : 'short' }) : pad(when.getUTCDate(), size);
    if (kind === 'h') return pad(half ? when.getUTCHours() % 12 || 12 : when.getUTCHours(), Math.min(size, 2));
    if (kind === 's') return pad(when.getUTCSeconds(), Math.min(token.replace(/\..*/, '').length, 2)) + (token.includes('.') ? `.${'0'.repeat(size - token.indexOf('.') - 1)}` : '');
    if (kind === 'm') {
      if (near(at, -1) === 'h' || near(at, 1) === 's') return pad(when.getUTCMinutes(), Math.min(size, 2));
      return size > 2 ? named({ month: size === 4 ? 'long' : 'short' }) : pad(when.getUTCMonth() + 1, size);
    }
    if (/^(?:AM\/PM|A\/P)$/i.test(token)) return when.getUTCHours() < 12 ? token.split('/')[0] : token.split('/')[1];
    if (token[0] === '"' && size > 1) return token.slice(1, -1);
    if (token[0] === '\\') return token.slice(1);
    return /^[_*]./.test(token) ? '' : token;
  }).join('').trim();
}

function tableNumber(value, code, shift) {
  if (!Number.isFinite(value)) return '';
  const parts = code.split(/;(?=(?:[^"]*"[^"]*")*[^"]*$)/);
  const own = parts.length > 1 && value < 0 && parts[1].trim();
  const part = value === 0 && parts.length > 2 && parts[2].trim() ? parts[2] : own ? parts[1] : parts[0];
  const bare = part.replace(/"[^"]*"|\\.|_.|\*.|General/gi, '');
  if (/[ymdhs]/i.test(bare.replace(/\[(?!h+\]|m+\]|s+\])[^\]]*\]/gi, '')) || part.startsWith('short')) return tableDate(value, part, shift);
  if (/\[[<>=]/.test(code) || /General|@|\?\/|#\/|\/\d/i.test(part)) return tablePlain(value);
  const tokens = part.match(/"[^"]*"|\\.|_.|\*.|\[[^\]]*\]|[0#?][0#?.,]*|\.[0#?]+|E[+-]0+|[\s\S]/gi) || [];
  const digits = tokens.filter((token) => /^[.]?[0#?]/.test(token));
  if (digits.length > 1) return tablePlain(value);
  const power = tokens.find((token) => /^E[+-]0/i.test(token));
  const shown = (pattern) => {
    const [whole, rest = ''] = pattern.split('.');
    let number = Math.abs(value) * (part.replace(/"[^"]*"|\\./g, '').includes('%') ? 100 : 1);
    number /= 1000 ** (pattern.match(/,*$/)[0].length);
    if (power) {
      const [base, tail] = number.toExponential(rest.length).split('e');
      return `${base}E${tail[0] === '-' ? '-' : power[1] === '+' ? '+' : ''}${tail.slice(1).padStart(power.length - 2, '0')}`;
    }
    const places = rest.replace(/,/g, '');
    let [left, right = ''] = Number(number.toPrecision(15)).toFixed(Math.min(places.length, 20)).split('.');
    const least = places.replace(/[^0]/g, '').length;
    while (right.length > least && right.endsWith('0')) right = right.slice(0, -1);
    const zeros = whole.replace(/[^0]/g, '').length;
    left = left === '0' && !zeros ? '' : left.padStart(zeros, '0');
    if (/[0#?],[0#?]/.test(whole)) left = left.replace(/\B(?=(\d{3})+$)/g, ',');
    return right ? `${left}.${right}` : left;
  };
  const text = tokens.map((token) => {
    if (token === digits[0]) return shown(token);
    if (token === power || /^\*./.test(token)) return '';
    if (token[0] === '"' && token.length > 1) return token.slice(1, -1);
    if (token[0] === '\\') return token.slice(1);
    if (/^_./.test(token)) return ' ';
    if (token[0] === '[') return (token.match(/^\[\$([^\]-]*)/) || ['', ''])[1];
    return token;
  }).join('').trim();
  return value < 0 && !own && /[1-9]/.test(text) ? `-${text}` : text;
}

function tableColumn(ref) {
  const letters = (String(ref).match(/^[A-Z]+/i) || [''])[0].toUpperCase();
  return [...letters].reduce((sum, letter) => sum * 26 + letter.charCodeAt(0) - 64, 0) - 1;
}

function tableSheetRows(xml, book) {
  const grid = new Map();
  let at = 0;
  let extra = 0;
  for (const found of xml.matchAll(/<row\b([^>]*?)(?:\/>|>([\s\S]*?)<\/row>)/g)) {
    at = Number(tableAttr(found[1], 'r')) || at + 1;
    if (!/<(?:v|is|f)\b/.test(found[2] || '')) continue;
    if (grid.size > TABLE_MOST.rows) {
      extra += 1;
      continue;
    }
    const row = [];
    let c = -1;
    for (const cell of found[2].matchAll(/<c\b([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g)) {
      const ref = tableColumn(tableAttr(cell[1], 'r'));
      c = ref >= 0 ? ref : c + 1;
      row[c] = tableValue(cell[1], cell[2] || '', book);
    }
    grid.set(at, row);
  }
  const merges = [...xml.slice(xml.lastIndexOf('</sheetData>')).matchAll(/<mergeCell\b[^>]*\bref="([A-Z]+)(\d+):([A-Z]+)(\d+)"/g)].slice(0, 2000);
  merges.forEach(([, a, from, b, to]) => {
    const [left, right, top, bottom] = [tableColumn(a), tableColumn(b), Number(from), Number(to)];
    if (!grid.has(top) || !String(grid.get(top)[left] || '').trim() || right - left > 200 || bottom - top > TABLE_MOST.rows) return;
    for (let r = top; r <= bottom; r += 1) {
      if (!grid.has(r)) grid.set(r, []);
      for (let c = left; c <= right; c += 1) if (r > top || c > left) grid.get(r)[c] = `${TABLE_MERGED}${r > top ? '^^' : '<<'}`;
    }
  });
  const rows = [];
  let last = 0;
  [...grid.keys()].sort((a, b) => a - b).forEach((number) => {
    if (last && number > last + 1) rows.push([]);
    rows.push(Array.from(grid.get(number), (cell) => cell ?? ''));
    last = number;
  });
  return { rows, extra };
}

function tableValue(attrs, inner, book) {
  const type = tableAttr(attrs, 't');
  const found = inner.match(/<v\b[^>]*>([\s\S]*?)<\/v>/);
  const raw = found ? tableXml(found[1]) : '';
  if (type === 'inlineStr') return tableWords(inner);
  if (!raw) {
    const formula = inner.match(/<f\b[^>]*>([\s\S]+?)<\/f>/);
    return formula && !type ? `=${tableXml(formula[1])}` : '';
  }
  if (type === 's') return book.strings[Number(raw)] || '';
  if (type === 'b') return raw === '1' ? 'TRUE' : 'FALSE';
  if (type === 'd') return raw.replace(/T00:00(?::00(?:\.0+)?)?Z?$/, '').replace('T', ' ');
  if (type === 'str' || type === 'e') return raw;
  return tableNumber(Number(raw), book.codes[Number(tableAttr(attrs, 's')) || 0] || 'General', book.shift);
}

async function tableBook(file) {
  const parts = await tableZip(file);
  const main = [...parts.keys()].find((name) => /^xl\/workbook\d*\.(?:xml|bin)$/.test(name));
  if (!main) throw tableRefuse('Choose a .csv or Excel file');
  if (main.endsWith('.bin')) throw tableRefuse('Save it in Excel as .xlsx first');
  const [workbook, links, styles] = await Promise.all([main, main.replace('xl/', 'xl/_rels/').concat('.rels'), 'xl/styles.xml'].map((name) => tablePart(file, parts.get(name))));
  const targets = new Map([...links.matchAll(/<Relationship\b[^>]*>/g)].map(([tag]) => [tableAttr(tag, 'Id'), tableAttr(tag, 'Target')]));
  const own = new Map([...styles.matchAll(/<numFmt\b[^>]*>/g)].map(([tag]) => [Number(tableAttr(tag, 'numFmtId')), tableAttr(tag, 'formatCode')]));
  const looks = (styles.match(/<cellXfs\b[\s\S]*?<\/cellXfs>/) || [''])[0];
  const codes = [...looks.matchAll(/<xf\b[^>]*>/g)].map(([tag]) => {
    const id = Number(tableAttr(tag, 'numFmtId'));
    return own.get(id) || TABLE_CODES[id] || ((id >= 27 && id <= 36) || (id >= 50 && id <= 58) ? 'short' : 'General');
  });
  let strings = null;
  const book = { codes, shift: /<workbookPr\b[^>]*\bdate1904="(?:1|true)"/.test(workbook) ? 1462 : 0, strings: [] };
  const sheets = await Promise.all([...workbook.matchAll(/<sheet\b[^>]*>/g)].map(async ([tag]) => {
    const target = targets.get(tableAttr(tag, 'id')) || '';
    const part = parts.get((target.startsWith('/') ? target.slice(1) : `xl/${target}`).toLowerCase());
    const used = /worksheets?\//i.test(target) && /<(?:v|is|f)\b/.test(await tablePart(file, part, /<(?:v|is|f)\b/));
    return {
      name: tableAttr(tag, 'name'),
      hidden: /^(?:very)?hidden$/i.test(tableAttr(tag, 'state')),
      used,
      read: async () => {
        strings = strings || tablePart(file, parts.get('xl/sharedstrings.xml'));
        book.strings = [...(await strings).matchAll(/<si\b[^>]*?(?:\/>|>([\s\S]*?)<\/si>)/g)].map((item) => tableWords(item[1]));
        const xml = await tablePart(file, part);
        const { rows, extra } = tableSheetRows(xml, book);
        const made = tableTidy(rows);
        return { ...made, total: xml.length > TABLE_MOST.xml ? 0 : made.total + extra };
      },
    };
  }));
  const used = sheets.filter((sheet) => sheet.used);
  return used.some((sheet) => !sheet.hidden) ? used.filter((sheet) => !sheet.hidden) : used;
}

async function tableSheets(file) {
  const head = new Uint8Array(await file.slice(0, 4).arrayBuffer());
  const starts = (...bytes) => bytes.every((byte, at) => head[at] === byte);
  if (starts(0xd0, 0xcf, 0x11, 0xe0)) throw tableRefuse(/\.xls[xm]$/i.test(file.name) ? 'That file has a password' : 'Save it in Excel as .xlsx first');
  if (starts(0x50, 0x4b)) return tableBook(file);
  const cut = file.size > TABLE_MOST.text;
  const made = tableTidy(tableTextRows(tableDecode(new Uint8Array(await file.slice(0, TABLE_MOST.text).arrayBuffer())), file.name));
  return made.rows.length ? [{ name: file.name, read: async () => ({ ...made, total: cut ? 0 : made.total }) }] : [];
}

async function tableTake(file, anchor, done, { ready = null, sheet = null, flat = false, names = true } = {}) {
  const fail = (error) => toast(error && error.said ? error.message : `Could not read ${file.name}`, true);
  const use = async (one) => {
    try {
      const made = await one.read();
      done({ ...made, body: tableLines(made.rows, { flat, names }) });
    } catch (error) {
      fail(error);
    }
  };
  let sheets;
  try {
    sheets = await tableSheets(file);
    if (!sheets.length) throw tableRefuse(`${file.name} is empty`);
  } catch (error) {
    fail(error);
    return;
  }
  if (ready) ready();
  const named = sheet === null ? null : sheets.find((one) => one.name.toLowerCase() === sheet.toLowerCase()) || sheets[0];
  if (named || sheets.length === 1) {
    await use(named || sheets[0]);
    return;
  }
  await new Promise((next) => {
    showMenu(anchor(), sheets.map((one, at) => ({ value: at, label: h('i', { text: one.name }).innerHTML })), null, (at) => next(use(sheets[at])));
    const menu = openMenu;
    const wait = () => (menu && openMenu === menu ? setTimeout(wait, 200) : next());
    setTimeout(wait, 200);
  });
}

function tableCount(made) {
  const count = (number) => number.toLocaleString('en');
  if (made.total !== made.rows.length) return `First ${count(made.rows.length)}${made.total ? ` of ${count(made.total)}` : ''} rows added`;
  return made.columns > TABLE_MOST.columns ? `First ${TABLE_MOST.columns} of ${count(made.columns)} columns added` : '';
}

function tableSpot(x, y) {
  const spot = h('i', { class: 'sheet-spot', 'aria-hidden': 'true' });
  spot.style.cssText = `position:fixed;left:${x}px;top:${y}px;width:1px;height:1px`;
  document.body.append(spot);
  setTimeout(() => spot.remove(), 60000);
  return spot;
}

async function tableInsert(files, point = null, ready = null) {
  const anchor = () => {
    if (point) return tableSpot(point.x, point.y);
    const at = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from);
    return tableSpot(at.left, at.bottom);
  };
  const home = S.path;
  const made = [];
  for (const file of files) await tableTake(file, anchor, (one) => made.push(one), { ready });
  if (!made.length || S.path !== home) return;
  const lines = made.flatMap((one) => ['', ':::table', '---', ...one.body, ':::']).slice(1);
  (FLOW.on ? flowInsertBlocks : insertLines)(lines, 'table');
  const said = made.map(tableCount).filter(Boolean).join('. ');
  if (said) toast(said);
}

function tablePut(range, made, drop, said = '') {
  const { model } = S.panel;
  const before = linesOf(range).join('\n');
  const words = model.body.some((text) => /[^\s|:-]/.test(text));
  if (SHEET.root) sheetMark();
  drop.forEach((key) => rowSet(model, key, '', range));
  model.body = made.body;
  commitPanel(150);
  if (SHEET.root) refreshSheet();
  else openSheet(range);
  afterPress(() => S.panel && S.panel.model === model && renderPanel());
  sheetSeal();
  if (SHEET.root && !SHEET.touch) sheetFocus(0, 0);
  const text = tableCount(made) || (words ? said : '');
  if (text) toast(text, false, words ? [{ label: 'Undo', run: () => tableBack(range.uid, before) }] : []);
}

function tableBack(uid, before) {
  if (!FLOW.on || !uid) {
    undo(-1);
    return;
  }
  let at = null;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (node.attrs.uid === uid) at = offset;
  });
  if (at === null) return;
  const { tr, doc } = FLOW.editor.state;
  FLOW.editor.view.dispatch(tr.setNodeMarkup(at, null, { ...doc.nodeAt(at).attrs, src: before }));
  if (S.panel && S.panel.range && S.panel.range.uid === uid) openPanel(flowRangeFor(FLOW.map.find((item) => item && item.uid === uid)));
}

function tableOpenHere(range) {
  return Boolean(S.panel && S.panel.range && (S.panel.range === range || (range.uid && S.panel.range.uid === range.uid)));
}

async function tableFill(range) {
  const named = (key) => /[=\s,]/.test(rowGet(S.panel.model, key).trim());
  const [file] = (await chooseFiles({ accept: '.csv,.tsv,.xlsx,.xlsm', title: 'Table from a file', bytes: true })) || [];
  if (!file || !tableOpenHere(range)) return;
  await tableTake(file, () => $('#panel .table-from-file') || tableSpot(innerWidth / 2, innerHeight / 2), (made) => {
    if (tableOpenHere(range)) tablePut(S.panel.range, made, ['sheet', 'widths', 'header-rows', ...TABLE_PICKS.filter((key) => !/^#1$/.test(rowGet(S.panel.model, key).trim())), ...['align', 'decimals', 'sci'].filter(named)], 'Table replaced');
  }, { flat: Boolean(rowGet(S.panel.model, 'transpose')), names: !tableHeadless(S.panel.model) });
}

async function tableEditData(model, range) {
  const src = rowGet(model, 'src');
  let file = null;
  try {
    const answer = await fetch(fileUrl(src));
    if (!answer.ok) throw new Error(String(answer.status));
    file = new File([await answer.blob()], src.split(/[\\/]/).pop());
  } catch (error) {
    toast('Could not open the data', true);
    return;
  }
  await tableTake(file, null, (made) => {
    if (tableOpenHere(range)) tablePut(S.panel.range, made, ['src', 'sheet']);
  }, { sheet: rowGet(model, 'sheet'), flat: ['transpose', 'cols', 'rows', 'sort'].some((key) => rowGet(model, key)), names: !tableNamed(model) && !tableHeadless(model) });
}
