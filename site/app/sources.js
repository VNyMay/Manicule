const SRC = { root: null, view: null, onInsert: null, timer: 0, seq: 0, draft: null, pressed: 0, saving: false };

const SRC_LIST = { open: null, fresh: '', grow: false, text: false, rid: null, filled: null };

const SRC_TYPES = [
  ['website', 'Website'],
  ['book', 'Book'],
  ['article', 'Article'],
  ['video', 'Video'],
];

const SRC_MORE = { chapter: 'Chapter', newspaper: 'Newspaper', report: 'Report', archive: 'Archive document', thesis: 'Thesis', dataset: 'Dataset' };

const SRC_FORMS = {
  book: [['author', 'Authors'], ['date', 'Year'], ['title', 'Title'], ['publisher', 'Publisher'], ['city', 'City'], ['edition', 'Edition'], ['doi', 'DOI'], ['url', 'Link']],
  article: [['author', 'Authors'], ['date', 'Year'], ['title', 'Title'], ['container', 'Journal'], ['volume', 'Volume'], ['issue', 'Issue'], ['pages', 'Pages'], ['doi', 'DOI'], ['url', 'Link']],
  website: [['author', 'Authors'], ['date', 'Published'], ['title', 'Title'], ['container', 'Site'], ['url', 'Link'], ['accessed', 'Accessed']],
  video: [['author', 'Channel'], ['date', 'Published'], ['title', 'Title'], ['container', 'Platform'], ['url', 'Link'], ['accessed', 'Accessed']],
  chapter: [['author', 'Authors'], ['date', 'Year'], ['title', 'Chapter'], ['container', 'Book'], ['editor', 'Editors'], ['publisher', 'Publisher'], ['city', 'City'], ['pages', 'Pages'], ['doi', 'DOI']],
  newspaper: [['author', 'Authors'], ['date', 'Published'], ['title', 'Title'], ['container', 'Newspaper'], ['pages', 'Pages'], ['url', 'Link'], ['accessed', 'Accessed']],
  report: [['author', 'Authors'], ['date', 'Year'], ['title', 'Title'], ['publisher', 'Publisher'], ['doi', 'DOI'], ['url', 'Link'], ['accessed', 'Accessed']],
  archive: [['author', 'Author or office'], ['date', 'Published'], ['title', 'Title or description'], ['publisher', 'Archive'], ['url', 'Link'], ['accessed', 'Accessed']],
  thesis: [['author', 'Authors'], ['date', 'Year'], ['title', 'Title'], ['school', 'School'], ['degree', 'Degree'], ['url', 'Link']],
  dataset: [['author', 'Authors'], ['date', 'Year'], ['title', 'Title'], ['publisher', 'Publisher'], ['doi', 'DOI'], ['url', 'Link'], ['accessed', 'Accessed']],
};

const SRC_ALIAS = { journal: 'article', web: 'website', webpage: 'website', film: 'video', document: 'archive' };

const SRC_HOLDERS = { title: '', container: '', publisher: '', doi: '10.1000/xyz', url: 'https://', pages: '12-30' };

const SRC_HALF = new Set(['date', 'accessed', 'city', 'edition', 'volume', 'issue', 'pages', 'degree']);

const SRC_CONTAINER = { article: 'journal', website: 'site', video: 'site', newspaper: 'newspaper', chapter: 'book' };

const SRC_ORDER = ['author', 'editor', 'date', 'title', 'container', 'publisher', 'city', 'edition', 'volume', 'issue', 'pages', 'school', 'degree', 'url', 'doi', 'accessed'];

const SRC_SLOT = { year: 'date', journal: 'container', site: 'container', newspaper: 'container', book: 'container' };

const SRC_STOP = new Set(['the', 'a', 'an', 'of', 'and', 'in', 'on', 'for', 'to', 'how', 'what', 'why', 'with']);

const SRC_PARTICLES = new Set(['van', 'von', 'de', 'da', 'del', 'della', 'der', 'di', 'du', 'la', 'le', 'bin', 'al', 'el', 'ibn', 'ten', 'ter']);

const SRC_ORG = /\b(embassy|commission|ministry|office|department|council|committee|agency|organi[sz]ation|university|institute|bank|government|association|society|union|nations|foundation|bureau|board|parliament|court|museum|library|archives?|company|ltd|inc|corporation|party|league|assembly|congress|senate|service|authority|centre|center|trust|fund|network|programme|program|press|news|times|school|college|academy|republic|kingdom|state|administration|secretariat|delegation|conference|tribunal|group|review|journal|magazine|post|guardian|herald|tribune|wikipedia|channel|tv|radio|media|studios?)\b/i;

const SRC_EASE = 'cubic-bezier(0.16, 1, 0.3, 1)';

const SRC_SPRING = 'cubic-bezier(0.34, 1.2, 0.64, 1)';

if (typeof ICON_SET !== 'undefined') {
  Object.assign(ICON_SET, {
    srcWebsite: '<circle cx="12" cy="12" r="10" /> <path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20" /> <path d="M2 12h20" />',
    srcBook: '<path d="M12 7v14" /> <path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z" />',
    srcArticle: '<path d="M15 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7Z" /> <path d="M14 2v4a2 2 0 0 0 2 2h4" /> <path d="M10 9H8" /> <path d="M16 13H8" /> <path d="M16 17H8" />',
    srcVideo: '<circle cx="12" cy="12" r="10" /> <polygon points="10 8 16 12 10 16 10 8" />',
    srcChapter: '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z" />',
    srcNewspaper: '<path d="M4 22h16a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2H8a2 2 0 0 0-2 2v16a2 2 0 0 1-2 2Zm0 0a2 2 0 0 1-2-2v-9c0-1.1.9-2 2-2h2" /> <path d="M18 14h-8" /> <path d="M15 18h-5" /> <path d="M10 6h8v4h-8V6Z" />',
    srcReport: '<rect width="8" height="4" x="8" y="2" rx="1" ry="1" /> <path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2" /> <path d="M12 11h4" /> <path d="M12 16h4" /> <path d="M8 11h.01" /> <path d="M8 16h.01" />',
    srcArchive: '<rect width="20" height="5" x="2" y="3" rx="1" /> <path d="M4 8v11a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8" /> <path d="M10 12h4" />',
    srcThesis: '<path d="M22 10v6M2 10l10-5 10 5-10 5z" /> <path d="M6 12v5c3 3 9 3 12 0v-5" />',
    srcDataset: '<ellipse cx="12" cy="5" rx="9" ry="3" /> <path d="M3 5V19A9 3 0 0 0 21 19V5" /> <path d="M3 12A9 3 0 0 0 21 12" />',
    srcPerson: '<path d="M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2" /> <circle cx="12" cy="7" r="4" />',
    srcGroup: '<path d="M6 22V4a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v18Z" /> <path d="M6 12H4a2 2 0 0 0-2 2v6a2 2 0 0 0 2 2h2" /> <path d="M18 9h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-2" /> <path d="M10 6h4" /> <path d="M10 10h4" /> <path d="M10 14h4" /> <path d="M10 18h4" />',
    srcOpen: '<path d="M15 3h6v6" /> <path d="M10 14 21 3" /> <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6" />',
    srcRetry: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" /> <path d="M3 3v5h5" />',
    srcDetails: '<path d="M12 20h9" /> <path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z" />',
    srcPaste: '<path d="M15 2H9a1 1 0 0 0-1 1v2c0 .6.4 1 1 1h6c.6 0 1-.4 1-1V3c0-.6-.4-1-1-1Z" /> <path d="M8 4H6a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2M16 4h2a2 2 0 0 1 2 2v2M11 14h10" /> <path d="m17 10 4 4-4 4" />',
  });
}

function srcToday() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`;
}

function srcStyle() {
  return String((typeof headerValue === 'function' && headerValue('citations')) || (S.settings && S.settings.citations) || 'apa').toLowerCase();
}

function srcType(value) {
  const raw = String(value || 'book').trim().toLowerCase();
  return SRC_ALIAS[raw] || raw;
}

function srcFormFor(type) {
  return SRC_FORMS[srcType(type)] || SRC_FORMS.website;
}

function srcDated(type) {
  return srcFormFor(type).some(([name, label]) => name === 'date' && label === 'Published');
}

function srcBlocks() {
  const all = lines();
  const blocks = [];
  for (let i = 0; i < all.length; i += 1) {
    if (!/^:::\s*sources\b/.test(all[i].trim())) continue;
    let close = i + 1;
    while (close < all.length && all[close].trim() !== ':::') close += 1;
    const first = all.slice(i + 1, close).find((text) => text.trim());
    blocks.push({ open: i, close, file: Boolean(first && /^\s*(file|src)\s*:/i.test(first)) });
    i = close;
  }
  return blocks;
}

function srcEntries() {
  const all = lines();
  const entries = {};
  srcBlocks().filter((block) => !block.file).forEach((block) => {
    let key = null;
    for (let i = block.open + 1; i < block.close; i += 1) {
      const text = all[i].trim();
      const head = text.match(/^@?([A-Za-z][\w:.-]*)\s*:?\s*$/);
      if (!text) key = null;
      else if (!key && head) {
        key = head[1];
        entries[key] = {};
      } else if (key) {
        const pair = text.match(/^([A-Za-z]+)\s*:\s*(.*)$/);
        if (pair) entries[key][pair[1].toLowerCase()] = pair[2].trim();
      }
    }
  });
  return entries;
}

function srcTaken() {
  return new Set([...Object.keys(S.sources || {}), ...Object.keys(srcEntries())]);
}

function srcWord(text) {
  return String(text || '').normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]/g, '');
}

function sourceKey(fields, taken = srcTaken()) {
  const first = String(fields.author || '').split(';')[0].trim();
  let base = '';
  if (first.startsWith('{')) base = srcWord(first.slice(1).split(/[\s}]/)[0]);
  else if (first) base = srcWord(first.includes(',') ? first.split(',')[0] : first.split(/\s+/).pop());
  if (!base) base = srcWord(String(fields.title || '').split(/\s+/).find((word) => word.length > 2 && !SRC_STOP.has(word.toLowerCase())) || '');
  if (!base) base = 'source';
  if (!/^[a-z]/.test(base)) base = `s${base}`;
  const year = (String(fields.date || fields.year || '').match(/\d{4}/) || String(fields.accessed || '').match(/\d{4}/) || [''])[0];
  const stem = `${base.slice(0, 24)}${year}`;
  let key = stem;
  let n = 0;
  while (taken.has(key)) key = `${stem}${'abcdefghijklmnopqrstuvwxyz'[n++] || n}`;
  return key;
}

function srcClean(value) {
  return String(value || '').replace(/\s+/g, ' ').trim();
}

function srcEngineFields(fields) {
  const type = srcType(fields.type);
  const shown = new Set(srcFormFor(type).map(([name]) => name));
  const out = { type };
  SRC_ORDER.forEach((name) => {
    const value = srcClean(name === 'date' ? fields.date || fields.year : fields[name]);
    if (!value || !shown.has(name)) return;
    if (name === 'date') out[/^\d{4}[a-z]?$/.test(value) ? 'year' : 'date'] = value;
    else if (name === 'container') out[SRC_CONTAINER[type] || 'container'] = value;
    else out[name] = value;
  });
  return out;
}

function sourceLines(key, fields) {
  const engine = srcEngineFields(fields);
  return [`@${key}`, ...Object.entries(engine).map(([name, value]) => `${name}: ${value}`)];
}

function srcShift(at, count, extra) {
  const all = new Set([...(S.ranges || []), ...(extra ? [extra] : []), ...(S.panel && S.panel.range ? [S.panel.range] : [])]);
  all.forEach((range) => {
    if (range.start - 1 >= at) {
      range.start += count;
      range.end += count;
    } else if (range.end - 1 >= at) range.end += count;
  });
}

function srcInsert(at, block, extra) {
  const all = lines();
  all.splice(at, 0, ...block);
  S.source = all.join('\n');
  srcShift(at, block.length, extra);
}

function srcEnsureList(extra) {
  if (lines().some((text) => /^:::\s*bibliography\b/.test(text.trim()))) return;
  const all = lines();
  const head = all.findIndex((text) => /^#\s+(References|Works Cited|Bibliography|Reference List)\b/i.test(text.trim()));
  if (head >= 0) {
    let stop = all.findIndex((text, index) => index > head && /^#{1,3}\s/.test(text));
    if (stop < 0) stop = all.length;
    while (stop > head + 1 && !all[stop - 1].trim()) stop -= 1;
    srcInsert(stop, ['', ':::bibliography', ':::'], extra);
    return;
  }
  let end = all.length;
  while (end > 0 && !all[end - 1].trim()) end -= 1;
  const title = typeof citationTitle === 'function' ? citationTitle(srcStyle()) : 'References';
  srcInsert(end, ['', `# ${title} {nonumber}`, '', ':::bibliography', ':::'], extra);
}

function srcDropExample(key, extra) {
  const all = String(S.source).split('\n');
  const start = all.findIndex((line) => line.trim() === '@source2024');
  if (start < 0) return false;
  let end = start + 1;
  while (end < all.length && all[end].trim() && !all[end].trim().startsWith('@') && all[end].trim() !== ':::') end += 1;
  const chunk = all.slice(start, end).join('\n');
  if (!/Surname, Firstname/.test(chunk) || !/Title of the source/.test(chunk)) return false;
  if (end < all.length && !all[end].trim() && start > 0 && /^:::sources/.test(all[start - 1].trim())) end += 1;
  all.splice(start, end - start);
  srcShift(start, -(end - start), extra);
  S.source = all.join('\n').replace(/ ?\[-?@source2024(?:,[^\]]*)?\]/g, '').replace(/ ?@source2024\b(?: ?\[[^\]]*\])?/g, '');
  return key !== 'source2024';
}

function addSource(fields, extra) {
  const existing = srcEntries();
  const doi = srcClean(fields.doi).toLowerCase();
  const url = srcClean(fields.url).replace(/\/$/, '');
  const same = Object.entries(existing).find(([, entry]) => (doi && String(entry.doi || '').toLowerCase() === doi) || (url && String(entry.url || '').replace(/\/$/, '') === url));
  if (same) return { key: same[0], existed: true };
  const taken = srcTaken();
  const key = fields.key && /^[A-Za-z][\w:.-]*$/.test(fields.key) && !taken.has(fields.key) ? fields.key : sourceKey(fields, taken);
  const entry = sourceLines(key, fields);
  const replaced = srcDropExample(key, extra);
  srcEnsureList(extra);
  const blocks = srcBlocks().filter((block) => !block.file);
  if (blocks.length) {
    const block = blocks[blocks.length - 1];
    const all = lines();
    const empty = !all.slice(block.open + 1, block.close).some((text) => text.trim());
    let at = block.close;
    while (at > block.open + 1 && !all[at - 1].trim()) at -= 1;
    srcInsert(at, empty ? entry : ['', ...entry], extra);
  } else {
    const all = lines();
    let end = all.length;
    while (end > 0 && !all[end - 1].trim()) end -= 1;
    srcInsert(end, ['', ':::sources', ...entry, ':::'], extra);
  }
  if (typeof commitHistory === 'function') commitHistory();
  srcPanelSync();
  schedule(150);
  return { key, existed: false, replaced };
}

function srcPanelSync() {
  if (!S.panel || !S.panel.range || S.panel.range.kind !== 'sources' || typeof parseBlock !== 'function') return;
  const all = lines();
  const range = S.panel.range;
  const open = all[range.start - 1];
  const close = all[range.end - 1];
  if (!open || !/^:::\s*sources\b/.test(open.trim()) || !close || close.trim() !== ':::') {
    closePanel();
    return;
  }
  S.panel.model = parseBlock(range.kind, linesOf(range));
  renderPanel();
}

function sourceTarget() {
  if (typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor && typeof flowPutChip === 'function') {
    const { from, to } = FLOW.editor.state.selection;
    return {
      onInsert: (key, info) => {
        const before = FLOW.editor.state.doc.textBetween(Math.max(0, from - 1), from, '\n', '\n');
        if (!before || /[\s([{]/.test(before)) return flowPutChip(from, to, 'cite', info.cite, info.label);
        FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText(' ', from, to));
        flowPutChip(from + 1, from + 1, 'cite', info.cite, info.label);
      },
    };
  }
  return {};
}

function srcEditing() {
  return Boolean(S.edit && S.edit.rich && !S.edit.cover && typeof insertInlineChip === 'function');
}

async function srcPreview(fields) {
  try {
    return await api('/api/reference', { fields: srcEngineFields(fields), style: srcStyle() });
  } catch (error) {
    return null;
  }
}

function srcLooksOrg(text) {
  const words = text.trim().split(/\s+/);
  return SRC_ORG.test(text) || (words.length === 1 && text.length > 1 && text === text.toUpperCase());
}

function srcNamesIn(text) {
  const value = String(text || '').trim();
  if (!value) return [];
  const chunks = (value.includes(';') ? value.split(';') : value.split(/\s+and\s+/)).map((chunk) => chunk.trim()).filter(Boolean);
  return chunks.map((raw) => {
    if (/^\{.*\}$/.test(raw)) return { text: raw.slice(1, -1).trim(), org: true, raw };
    if (/^org:/i.test(raw)) return { text: raw.slice(4).trim(), org: true, raw };
    if (raw.includes(',')) {
      const [family, given] = raw.split(/,(.*)/s).map((part) => (part || '').trim());
      return { text: `${given} ${family}`.trim(), org: false, raw };
    }
    return { text: raw, org: raw.split(/\s+/).length === 1 || srcLooksOrg(raw), raw };
  });
}

function srcNameOut(person) {
  const text = srcClean(person.text);
  if (!text) return '';
  const org = person.org === null || person.org === undefined ? srcLooksOrg(text) : person.org;
  if (person.raw !== undefined) {
    const was = srcNamesIn(person.raw)[0];
    if (was && was.text === text && was.org === org) return person.raw;
  }
  if (org) return /[\s,;]/.test(text) ? `{${text}}` : text;
  if (text.includes(',')) return text;
  const words = text.split(' ');
  if (words.length === 1) return text;
  let at = words.length - 1;
  while (at > 1 && SRC_PARTICLES.has(words[at - 1].toLowerCase())) at -= 1;
  return `${words.slice(at).join(' ')}, ${words.slice(0, at).join(' ')}`;
}

function srcNamesOut(people, original = '') {
  const out = people.map(srcNameOut).filter(Boolean);
  const before = srcNamesIn(original);
  if (before.length === out.length && out.every((value, index) => value === before[index].raw)) return original;
  return out.join('; ');
}

function srcLead(author) {
  const raw = String(author || '').trim();
  if (raw.startsWith('{')) return raw.slice(1).split('}')[0].trim();
  return raw
    .replace(/^org:\s*/i, '')
    .split(/;| and /)[0]
    .split(',')[0]
    .trim();
}

function srcWho(author) {
  const names = srcNamesIn(author).map((person) => person.text);
  if (!names.length) return '';
  if (names.length === 1) return names[0];
  if (names.length === 2) return `${names[0]} and ${names[1]}`;
  return `${names[0]} and others`;
}

function srcYear(fields) {
  return (String(fields.date || fields.year || '').match(/\d{4}/) || [''])[0];
}

function srcIconOf(type) {
  const name = `src${srcType(type).charAt(0).toUpperCase()}${srcType(type).slice(1)}`;
  return ICON_SET[name] ? name : 'sources';
}

function srcParse(body) {
  const items = [];
  let i = 0;
  while (i < body.length) {
    if (!body[i].trim()) {
      i += 1;
      continue;
    }
    let end = i;
    while (end < body.length && body[end].trim()) end += 1;
    const used = [];
    for (let k = i; k < end; k += 1) if (!/^\s*(%%|\/\/)/.test(body[k])) used.push(k);
    const head = used.length ? body[used[0]].trim().match(/^@?([A-Za-z][\w:.-]*)\s*:?\s*$/) : null;
    if (head) {
      const fields = [];
      used.slice(1).forEach((at) => {
        const pair = body[at].match(/^\s*([A-Za-z]+)\s*:\s*(.*)$/);
        if (pair) fields.push({ name: pair[1].toLowerCase(), value: pair[2].trim(), at });
        else if (fields.length) fields[fields.length - 1].value += ` ${body[at].trim()}`;
      });
      items.push({ key: head[1], from: i, to: end, head: used[0], fields });
    }
    i = end;
  }
  return items;
}

function srcFieldsOf(item) {
  const out = { type: 'book' };
  const seen = new Set();
  item.fields.forEach(({ name, value }) => {
    if (name === 'type') {
      out.type = srcType(value);
      return;
    }
    const slot = SRC_SLOT[name] || name;
    if (!SRC_ORDER.includes(slot) || seen.has(slot)) return;
    seen.add(slot);
    out[slot] = value;
  });
  return out;
}

function srcEntryWrite(body, item, fields) {
  const want = srcEngineFields(fields);
  const slots = {};
  Object.entries(want).forEach(([name, value]) => {
    slots[name === 'type' ? 'type' : SRC_SLOT[name] || name] = { name, value };
  });
  const known = new Set(['type', ...SRC_ORDER]);
  const done = new Set();
  const out = [];
  let keepNext = true;
  for (let at = item.from; at < item.to; at += 1) {
    const text = body[at];
    if (at === item.head || /^\s*(%%|\/\/)/.test(text)) {
      out.push(text);
      continue;
    }
    const pair = text.match(/^\s*([A-Za-z]+)\s*:\s*(.*)$/);
    if (!pair) {
      if (keepNext) out.push(text);
      continue;
    }
    const name = pair[1].toLowerCase();
    const slot = name === 'type' ? 'type' : SRC_SLOT[name] || name;
    const field = item.fields.find((entry) => entry.at === at);
    if (!known.has(slot)) {
      out.push(text);
      keepNext = true;
      continue;
    }
    if (done.has(slot) || !slots[slot]) {
      keepNext = false;
      continue;
    }
    done.add(slot);
    const next = slots[slot];
    const was = field ? field.value : pair[2];
    if (slot === 'type' ? srcType(was) === srcType(next.value) : srcClean(was) === srcClean(next.value)) {
      out.push(text);
      keepNext = true;
      continue;
    }
    const label = slot === 'container' ? name : slot === 'date' ? next.name : name;
    out.push(`${label}: ${next.value}`);
    keepNext = false;
  }
  const headAt = out.findIndex((text, index) => index === item.head - item.from);
  if (!done.has('type') && slots.type && (slots.type.value !== 'book' || item.fields.some((entry) => entry.name === 'type'))) out.splice(headAt + 1, 0, `type: ${slots.type.value}`);
  done.add('type');
  SRC_ORDER.forEach((slot) => {
    if (!done.has(slot) && slots[slot]) out.push(`${slots[slot].name}: ${slots[slot].value}`);
  });
  return out;
}

function srcAnimate(el, frames, options) {
  if (!el || typeof el.animate !== 'function' || (typeof motionCalm === 'function' && motionCalm())) return { finished: Promise.resolve(), cancel() {} };
  return el.animate(frames, { easing: SRC_EASE, ...options });
}

function srcResize(el, change, duration = 380) {
  const before = el.getBoundingClientRect().height;
  change();
  const after = el.getBoundingClientRect().height;
  if (Math.abs(after - before) < 1) return;
  const zoom = el.offsetHeight ? after / el.offsetHeight : 1;
  el.style.overflow = 'hidden';
  const run = srcAnimate(el, [{ height: `${before / zoom}px` }, { height: `${after / zoom}px` }], { duration });
  run.finished.then(() => {
    el.style.overflow = '';
  }, () => {});
}

function srcRise(nodes, delay = 30, from = 0) {
  nodes.forEach((node, index) => srcAnimate(node, [{ opacity: from, transform: 'translateY(5px)' }, { opacity: 1, transform: 'none' }], { duration: 280, delay: 20 + index * delay, fill: 'backwards' }));
}

function srcDateInput(value, onInput, { year = false, label = '' } = {}) {
  if (year) {
    const input = h('input', { type: 'text', inputmode: 'numeric', maxlength: '5', spellcheck: 'false', autocomplete: 'off', placeholder: '2024', 'aria-label': label });
    input.value = (String(value || '').match(/^\d{4}[a-z]?/) || [String(value || '')])[0];
    input.addEventListener('input', () => onInput(input.value.trim()));
    return input;
  }
  const input = h('input', { type: 'date', 'aria-label': label, 'data-year': 'always', 'data-quick': 'past' });
  input.value = /^\d{4}-\d{2}-\d{2}$/.test(String(value || '')) ? value : '';
  input.classList.toggle('empty', !input.value);
  input.addEventListener('input', () => {
    input.classList.toggle('empty', !input.value);
    onInput(input.value);
  });
  return input;
}

function srcPeopleView(st, slot, label, changed) {
  const box = h('div', { class: 'srcf-f wide srcf-people', 'data-name': slot });
  const list = h('div', { class: 'srcf-plist' });
  if (!st.people[slot].length) st.people[slot].push({ text: '', org: null });
  const kindIcon = (person) => {
    const org = person.org === null || person.org === undefined ? srcLooksOrg(person.text || '') && Boolean(person.text.trim()) : person.org;
    return org ? 'srcGroup' : 'srcPerson';
  };
  const row = (person) => {
    const node = h('div', { class: 'srcf-person' });
    const kind = h('button', { type: 'button', class: 'round small srcf-kind', tabindex: '-1' });
    const paint = () => {
      const which = kindIcon(person);
      if (kind.dataset.kind === which) return;
      const first = !kind.dataset.kind;
      kind.dataset.kind = which;
      kind.title = which === 'srcGroup' ? 'Organisation' : 'Person';
      kind.innerHTML = icon(which, 15);
      if (!first) srcAnimate(kind.firstChild, [{ opacity: 0, transform: 'scale(0.6) rotate(-20deg)' }, { opacity: 1, transform: 'none' }], { duration: 320, easing: SRC_SPRING });
    };
    kind.addEventListener('click', () => {
      person.org = kindIcon(person) !== 'srcGroup';
      paint();
      changed();
    });
    const input = h('input', { type: 'text', spellcheck: 'false', autocomplete: 'off', placeholder: 'Full name', 'aria-label': label, 'data-name': slot });
    input.value = person.text;
    input.addEventListener('input', () => {
      person.text = input.value;
      paint();
      changed();
    });
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && input.value.trim() && !event.isComposing) {
        event.preventDefault();
        event.stopPropagation();
        add(st.people[slot].indexOf(person) + 1);
      } else if (event.key === 'Backspace' && !input.value && st.people[slot].length > 1) {
        event.preventDefault();
        drop(person, node, true);
      }
    });
    const cut = h('button', { type: 'button', class: 'round small danger srcf-cut', tabindex: '-1', title: 'Remove', html: icon('close', 13), onclick: () => drop(person, node, false) });
    node.append(kind, input, cut);
    paint();
    return node;
  };
  const drop = (person, node, focus) => {
    const people = st.people[slot];
    const index = people.indexOf(person);
    if (people.length === 1) {
      person.text = '';
      person.org = null;
      const input = node.querySelector('input');
      input.value = '';
      input.dispatchEvent(new Event('input'));
      input.focus();
      return;
    }
    people.splice(index, 1);
    changed();
    const height = node.offsetHeight;
    node.style.pointerEvents = 'none';
    srcAnimate(node, [{ height: `${height}px`, opacity: 1, transform: 'none' }, { height: '0px', opacity: 0, transform: 'translateX(-10px)', marginBottom: '-6px' }], { duration: 260 }).finished.then(() => node.remove(), () => node.remove());
    if (focus) {
      const rows = [...list.children].filter((item) => item !== node);
      const target = rows[Math.max(0, index - 1)];
      if (target) target.querySelector('input').focus();
    }
  };
  const add = (index = st.people[slot].length) => {
    const person = { text: '', org: null };
    st.people[slot].splice(index, 0, person);
    const node = row(person);
    list.insertBefore(node, list.children[index] || null);
    srcAnimate(node, [{ height: '0px', opacity: 0, transform: 'translateY(-6px)' }, { height: `${node.offsetHeight}px`, opacity: 1, transform: 'none' }], { duration: 320 });
    node.querySelector('input').focus();
  };
  st.people[slot].forEach((person) => list.append(row(person)));
  const more = h('button', { type: 'button', class: 'pill quiet small srcf-more', html: `${icon('plus', 13)}<span>${slot === 'editor' ? 'Editor' : label === 'Channel' ? 'Channel' : 'Author'}</span>`, onclick: () => add() });
  box.append(h('label', { text: label }), list, more);
  return box;
}

function srcTypePicker(type, onPick) {
  const box = h('div', { class: 'segments seg has-thumb srcf-types' });
  const thumb = h('span', { class: 'seg-thumb' });
  box.append(thumb);
  const place = () => {
    const on = box.querySelector('button.on');
    if (!on || !on.offsetWidth) return;
    thumb.style.left = `${on.offsetLeft}px`;
    thumb.style.width = `${on.offsetWidth}px`;
  };
  const buttons = SRC_TYPES.map(([value, label]) => h('button', { type: 'button', 'data-type': value, html: `${icon(srcIconOf(value), 15)}<span>${label}</span>`, onclick: () => pick(value) }));
  const more = h('button', { type: 'button', class: 'srcf-moretype', 'data-type': 'more', html: `<span>More</span>${icon('chevron', 14)}` });
  more.addEventListener('click', () => {
    if (typeof openMenu !== 'undefined' && openMenu && openMenu.button === more) {
      closeMenu();
      return;
    }
    const choices = Object.entries(SRC_MORE).map(([value, label]) => ({ value, label }));
    showMenu(more, choices, SRC_MORE[current] ? current : '', (value) => pick(value));
  });
  box.append(...buttons, more);
  let current = srcType(type);
  const paint = () => {
    buttons.forEach((button) => button.classList.toggle('on', button.dataset.type === current));
    const extra = !SRC_TYPES.some(([value]) => value === current);
    more.classList.toggle('on', extra);
    more.querySelector('span').textContent = extra ? SRC_MORE[current] || current.charAt(0).toUpperCase() + current.slice(1) : 'More';
    requestAnimationFrame(place);
  };
  const pick = (value) => {
    if (value === current) return;
    current = value;
    paint();
    onPick(value);
  };
  paint();
  if (typeof ResizeObserver === 'function') new ResizeObserver(place).observe(box);
  requestAnimationFrame(() => {
    place();
    requestAnimationFrame(() => box.classList.add('ready'));
  });
  return box;
}

function srcFormView(start, { onChange = () => {}, onSubmit = () => {} } = {}) {
  const st = {
    type: srcType(start.type || 'website'),
    values: { ...start },
    orig: { ...start },
    people: { author: srcNamesIn(start.author), editor: srcNamesIn(start.editor) },
  };
  if (!st.values.date && start.year) st.values.date = start.year;
  if (srcDated(st.type) && !st.values.accessed) st.values.accessed = srcToday();
  const node = h('div', { class: 'srcf' });
  const fields = h('div', { class: 'srcf-fields' });
  const read = () => {
    const out = { type: st.type };
    if (start.key) out.key = start.key;
    SRC_ORDER.forEach((slot) => {
      if (slot === 'author' || slot === 'editor') out[slot] = srcNamesOut(st.people[slot], st.orig[slot] || '');
      else out[slot] = st.values[slot] || '';
    });
    return out;
  };
  const changed = () => onChange(read());
  const field = (slot, label) => {
    if (slot === 'author' || slot === 'editor') return srcPeopleView(st, slot, label, changed);
    const set = (value) => {
      st.values[slot] = value;
      changed();
    };
    let input;
    if (slot === 'date') {
      const full = !st.values.date || /^\d{4}-\d{2}-\d{2}$/.test(st.values.date);
      const year = !(srcDated(st.type) && full);
      if (year) label = 'Year';
      input = srcDateInput(st.values.date, set, { year, label });
    } else if (slot === 'accessed') input = srcDateInput(st.values.accessed, set, { label });
    else {
      input = h('input', { type: slot === 'url' ? 'url' : 'text', spellcheck: slot === 'title' ? 'true' : 'false', autocomplete: 'off', placeholder: SRC_HOLDERS[slot] || '', 'aria-label': label });
      input.value = st.values[slot] || '';
      input.addEventListener('input', () => set(input.value));
    }
    input.dataset.name = slot;
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && !event.isComposing) {
        event.preventDefault();
        onSubmit();
      }
    });
    return h('div', { class: `srcf-f${SRC_HALF.has(slot) ? '' : ' wide'}`, 'data-name': slot }, h('label', { text: label }), input);
  };
  const draw = () => fields.replaceChildren(...srcFormFor(st.type).map(([slot, label]) => field(slot, label)));
  const picker = srcTypePicker(st.type, (value) => {
    st.type = value;
    if (srcDated(value) && !st.values.accessed) st.values.accessed = srcToday();
    srcResize(fields, draw, 360);
    srcRise([...fields.children], 12, 0.35);
    changed();
  });
  draw();
  node.append(picker, fields);
  return {
    node,
    read,
    focus: () => {
      const first = [...fields.querySelectorAll('input')].find((input) => !input.value) || fields.querySelector('input');
      if (first) first.focus({ preventScroll: true });
    },
  };
}

function srcPreviewBox() {
  const box = h('div', { class: 'srcf-preview', hidden: 'hidden' });
  let seq = 0;
  let timer = 0;
  const update = (fields) => {
    clearTimeout(timer);
    const mine = ++seq;
    timer = setTimeout(async () => {
      if (!srcClean(fields.title)) {
        if (!box.hidden) srcResize(box.parentElement || box, () => (box.hidden = true), 260);
        return;
      }
      const shown = await srcPreview(fields);
      if (mine !== seq || !shown || !shown.reference) return;
      const fresh = box.hidden;
      const ref = h('div', { class: 'src-ref', html: shown.reference });
      const cite = h('div', { class: 'src-cite', text: shown.cite });
      if (fresh) {
        const host = box.parentElement || box;
        srcResize(host, () => {
          box.hidden = false;
          box.replaceChildren(ref, cite);
        }, 300);
        srcAnimate(box, [{ opacity: 0, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], { duration: 300 });
      } else if (box.querySelector('.src-ref').innerHTML !== ref.innerHTML || box.querySelector('.src-cite').textContent !== cite.textContent) {
        box.replaceChildren(ref, cite);
        srcAnimate(ref, [{ opacity: 0.35 }, { opacity: 1 }], { duration: 240 });
      }
    }, 160);
  };
  return { box, update };
}

async function srcFromPaste(text) {
  const query = String(text || '').trim();
  if (!query) return { error: 'Nothing to paste' };
  if (navigator.onLine === false) return { error: 'You are offline' };
  try {
    return await api('/api/source_paste', { text: query.slice(0, 4000) });
  } catch (error) {
    return { error: navigator.onLine === false ? 'You are offline' : 'No connection' };
  }
}

function srcByHand(text) {
  const query = String(text || '').replace(/\s+/g, ' ').trim();
  const doi = query.match(/\b10\.\d{4,9}\/\S+/);
  if (doi) return { type: 'article', doi: doi[0].replace(/[.,;]$/, '') };
  if (/^(https?:\/\/|www\.)\S+$/i.test(query)) return { type: 'website', url: /^www\./i.test(query) ? `https://${query}` : query };
  if (/^(isbn[:\s]*)?[\d\s-]{10,17}[\dx]?$/i.test(query)) return { type: 'book' };
  return { type: 'website', title: query.slice(0, 200) };
}

function srcPasteBar({ onFound, onStatus, placeholder = 'Paste a link, DOI or ISBN' }) {
  const input = h('input', { type: 'text', class: 'srcs-query', spellcheck: 'false', autocomplete: 'off', placeholder, 'aria-label': placeholder });
  const bar = h('div', { class: 'srcs-paste' }, h('span', { class: 'srcs-glass', html: icon('srcPaste', 16) }), input);
  let busy = false;
  const run = async (text) => {
    if (busy || !String(text || '').trim()) return;
    busy = true;
    bar.classList.add('busy');
    bar.setAttribute('aria-busy', 'true');
    onStatus('Looking up', { tone: 'busy' });
    const answer = await srcFromPaste(text);
    busy = false;
    bar.classList.remove('busy');
    bar.removeAttribute('aria-busy');
    if (!bar.isConnected) return;
    if (!answer || answer.error || !answer.source) {
      onStatus((answer && answer.error) || 'Nothing found', {
        action: {
          label: 'Fill in by hand',
          run: () => {
            input.value = '';
            onStatus('');
            onFound(srcByHand(text));
          },
        },
      });
      srcAnimate(bar, [{ transform: 'translateX(0)' }, { transform: 'translateX(-5px)' }, { transform: 'translateX(4px)' }, { transform: 'translateX(-2px)' }, { transform: 'translateX(0)' }], { duration: 360, easing: 'ease-out' });
      return;
    }
    input.value = '';
    onStatus('');
    onFound(answer.source);
  };
  input.addEventListener('paste', (event) => {
    const text = event.clipboardData ? event.clipboardData.getData('text/plain') : '';
    if (!text.trim()) return;
    event.preventDefault();
    input.value = text.replace(/\s+/g, ' ').trim();
    run(text);
  });
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      run(input.value);
    }
  });
  return { bar, input, run };
}

function srcStatusLine() {
  const node = h('div', { class: 'srcs-status', hidden: 'hidden', role: 'status' });
  let seq = 0;
  const set = (text, { tone = 'error', action = null } = {}) => {
    const mine = ++seq;
    if (!text) {
      if (!node.hidden) srcAnimate(node, [{ opacity: 1 }, { opacity: 0 }], { duration: 160 }).finished.then(() => mine === seq && (node.hidden = true), () => {});
      return;
    }
    const was = node.hidden ? '' : node.dataset.tone;
    node.dataset.tone = tone;
    node.replaceChildren(h('span', { class: 'srcs-status-text', text }));
    if (action) node.append(h('button', { type: 'button', class: 'pill quiet small srcs-hand', text: action.label, onclick: action.run }));
    node.hidden = false;
    if (was !== tone) srcAnimate(node, [{ opacity: 0, transform: 'translateY(-3px)' }, { opacity: 1, transform: 'none' }], { duration: 220 });
  };
  return { node, set };
}

function srcFound(found) {
  const fields = { ...found, type: srcType(found.type || 'website') };
  if (!SRC_FORMS[fields.type]) fields.type = fields.url ? 'website' : 'book';
  if (!srcDated(fields.type)) fields.date = String(fields.date || '').slice(0, 4);
  return fields;
}

function srcPanelFor(model) {
  const items = srcParse(model.body);
  const holder = h('div', { class: 'sec srcs' });
  const count = h('span', { class: 'srcs-count', text: srcCountText(items.length) });
  const toggle = h('button', {
    type: 'button',
    class: `pill ghost small rw-mode${SRC_LIST.text ? ' on' : ''}`,
    title: SRC_LIST.text ? 'Edit as a list' : 'Edit as text',
    html: `${icon(SRC_LIST.text ? 'list' : 'code', 14)}<span>${SRC_LIST.text ? 'List' : 'Text'}</span>`,
    onclick: () => {
      if (!S.panel) return;
      SRC_LIST.text = !SRC_LIST.text;
      SRC_LIST.open = null;
      const body = $('#panel .panel-body');
      renderPanel();
      const fresh = $('#panel .srcs');
      if (fresh && body) srcAnimate(fresh, [{ opacity: 0.4, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], { duration: 260 });
    },
  });
  holder.append(h('div', { class: 'rw-head' }, h('div', { class: 'group-title' }, count), toggle));
  if (SRC_LIST.text) {
    holder.append(bodyArea(model, { label: '', placeholder: '', mono: true, rows: 14 }));
    return holder;
  }
  const status = srcStatusLine();
  const slot = h('div', { class: 'srcs-slot' });
  const list = h('div', { class: 'srcs-list' });
  const openForm = (fields, origin) => {
    SRC_LIST.open = { mode: 'add', fields };
    slot.replaceChildren(srcAddForm(model, fields));
    const form = slot.firstChild;
    const from = origin ? origin.getBoundingClientRect() : null;
    const to = form.getBoundingClientRect();
    const zoom = form.offsetHeight ? to.height / form.offsetHeight : 1;
    form.style.transformOrigin = from ? `${Math.max(0, (from.left + from.width / 2 - to.left) / zoom)}px 0` : 'center top';
    srcAnimate(form, [{ height: '0px', opacity: 0, transform: 'scale(0.94)', marginTop: '-6px' }, { height: `${to.height / zoom}px`, opacity: 1, transform: 'none', marginTop: '0px' }], { duration: 420 });
    srcRise([...form.querySelectorAll('.srcf-types, .srcf-f, .srcs-form-foot')], 22);
    form.view.focus();
  };
  const paste = srcPasteBar({ onStatus: status.set, onFound: (found) => openForm(srcFound(found), paste.bar) });
  const add = h('button', { type: 'button', class: 'pill solid small srcs-add', html: `${icon('plus', 15)}<span>Add</span>` });
  add.addEventListener('click', () => {
    if (SRC_LIST.open && SRC_LIST.open.mode === 'add') {
      const form = slot.firstChild;
      if (form && form.view) form.view.focus();
      return;
    }
    openForm({ type: 'website' }, add);
  });
  holder.append(h('div', { class: 'srcs-top' }, paste.bar, add), status.node, slot, list);
  items.forEach((item) => list.append(srcCard(model, item, list)));
  if (!items.length) list.append(h('div', { class: 'srcs-empty', text: 'No sources yet' }));
  if (SRC_LIST.open && SRC_LIST.open.mode === 'add') slot.append(srcAddForm(model, SRC_LIST.open.fields));
  if (SRC_LIST.fresh) {
    const card = list.querySelector(`.srcs-card[data-key="${CSS.escape(SRC_LIST.fresh)}"]`);
    const grow = SRC_LIST.grow;
    SRC_LIST.fresh = '';
    SRC_LIST.grow = false;
    requestAnimationFrame(() => {
      if (card && grow) {
        const height = card.offsetHeight;
        card.style.overflow = 'hidden';
        srcAnimate(card, [{ height: '0px', opacity: 0 }, { height: `${height}px`, opacity: 1 }], { duration: 380 }).finished.then(() => (card.style.overflow = ''), () => {});
      }
      srcFlash(card, grow ? 120 : 0);
    });
  }
  if (SRC_LIST.filled) {
    const { key, height } = SRC_LIST.filled;
    SRC_LIST.filled = null;
    requestAnimationFrame(() => srcGapLanded(list.querySelector(`.srcs-card[data-key="${CSS.escape(key)}"]`), height));
  }
  return holder;
}

function srcCountText(count) {
  if (!count) return '';
  return count === 1 ? '1 source' : `${count} sources`;
}

function srcFlash(card, delay = 0) {
  if (!card) return;
  card.classList.remove('srcs-new');
  card.classList.add('srcs-wait');
  clearTimeout(card.flashTimer);
  card.flashTimer = setTimeout(() => {
    const body = card.closest('.panel-body');
    const box = card.getBoundingClientRect();
    const view = body ? body.getBoundingClientRect() : { top: 0, bottom: innerHeight };
    const away = box.bottom > view.bottom || box.top < view.top;
    if (away) card.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
    card.flashTimer = setTimeout(() => {
      card.classList.remove('srcs-wait');
      void card.offsetWidth;
      card.classList.add('srcs-new');
      card.flashTimer = setTimeout(() => card.classList.remove('srcs-new'), 1500);
    }, away ? 420 : 0);
  }, delay);
}

function srcAddForm(model, fields) {
  const wrap = h('div', { class: 'srcs-form' });
  const preview = srcPreviewBox();
  const save = h('button', { type: 'button', class: 'pill solid small', 'data-save': '1', html: `${icon('plus', 15)}<span>Add source</span>` });
  const view = srcFormView(fields, {
    onChange: (next) => {
      SRC_LIST.open = { mode: 'add', fields: next };
      save.disabled = !srcClean(next.title);
      preview.update(next);
    },
    onSubmit: () => save.click(),
  });
  const close = () => {
    SRC_LIST.open = null;
    wrap.close = null;
    const height = wrap.offsetHeight;
    wrap.style.pointerEvents = 'none';
    srcAnimate(wrap, [{ height: `${height}px`, opacity: 1, transform: 'none' }, { height: '0px', opacity: 0, transform: 'scale(0.96)', marginTop: '-10px' }], { duration: 300 }).finished.then(() => wrap.remove(), () => wrap.remove());
  };
  const cancel = h('button', { type: 'button', class: 'pill ghost small', text: 'Cancel', onclick: close });
  save.addEventListener('click', () => {
    const next = view.read();
    if (!srcClean(next.title)) return;
    SRC_LIST.open = { mode: 'add', fields: next };
    const { key, existed } = addSource(next);
    toast(existed ? 'Already in your sources' : 'Source added');
    const form = document.querySelector('#panel .srcs-form');
    if (form && form.close) form.close();
    else SRC_LIST.open = null;
    srcFlash(document.querySelector(`#panel .srcs-card[data-key="${CSS.escape(key)}"]`), 300);
  });
  wrap.close = close;
  save.disabled = !srcClean(fields.title);
  wrap.append(view.node, preview.box, h('div', { class: 'srcs-form-foot' }, cancel, save));
  wrap.view = view;
  preview.update(view.read());
  return wrap;
}

function srcCardFace(fields) {
  const who = srcWho(fields.author || '');
  const where = inlinePlain(fields.container || fields.publisher || fields.school || '');
  return [
    h(
      'span',
      { class: 'srcs-main' },
      who ? h('span', { class: 'srcs-who', text: who }) : null,
      h('span', { class: 'srcs-title', text: inlinePlain(fields.title) || 'Untitled' }),
      where ? h('span', { class: 'srcs-site', text: where }) : null,
    ),
    h('span', { class: 'srcs-year', text: srcYear(fields) }),
  ];
}

function srcCard(model, item, list) {
  const fields = srcFieldsOf(item);
  const card = h('div', { class: 'srcs-card', 'data-key': item.key });
  const face = h('div', { class: 'srcs-face', role: 'button', tabindex: '0', 'aria-label': `Open ${inlinePlain(fields.title) || 'source'}` }, ...srcCardFace(fields));
  const cut = h('button', { type: 'button', class: 'round small danger srcs-cut', title: 'Delete', 'aria-label': 'Delete source', html: icon('trash', 15) });
  card.srcItem = item;
  card.append(face, srcGapView(item, card) || '', cut);
  const open = () => openSourcePeek(item.key, card);
  face.addEventListener('click', open);
  face.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      open();
    }
  });
  cut.addEventListener('click', () => srcDelete(model, item.key, card, list));
  return card;
}

function srcGapsOf(key) {
  return (S.sourceGaps && S.sourceGaps[key]) || [];
}

function srcGapText(gaps) {
  const words = gaps.map((gap) => gap.label);
  const listed = words.length === 1 || / or /.test(words[words.length - 1]) ? words.join(', ') : `${words.slice(0, -1).join(', ')} or ${words[words.length - 1]}`;
  return `No ${listed}`;
}

function srcGapView(item, card) {
  const gaps = srcGapsOf(item.key);
  if (!gaps.length) return null;
  const box = h('div', { class: 'srcs-gap', 'data-gap': gaps.map((gap) => gap.label).join('|') });
  const mark = h('button', { type: 'button', class: 'pill soft warn small srcs-gap-mark', 'aria-expanded': 'false', html: '<span></span>' });
  mark.querySelector('span').textContent = srcGapText(gaps);
  mark.addEventListener('click', () => srcGapToggle(item, card, box, mark));
  box.append(mark);
  return box;
}

function srcGapToggle(item, card, box, mark) {
  const open = box.querySelector('.srcs-fill');
  if (open) {
    srcGapClose(card, box, mark);
    return;
  }
  const fill = srcGapFill(item, srcGapsOf(item.key), () => srcGapClose(card, box, mark));
  card.classList.add('editing');
  box.classList.add('open');
  mark.setAttribute('aria-expanded', 'true');
  srcResize(card, () => box.append(fill), 340);
  srcRise([...fill.querySelectorAll('.srcf-f, .srcs-fill-foot')], 26);
  const first = fill.querySelector('input');
  if (first) first.focus({ preventScroll: true });
}

function srcGapClose(card, box, mark) {
  const fill = box.querySelector('.srcs-fill');
  if (!fill) return;
  card.classList.remove('editing');
  box.classList.remove('open');
  mark.setAttribute('aria-expanded', 'false');
  srcResize(card, () => fill.remove(), 280);
  mark.focus({ preventScroll: true });
}

function srcGapFill(item, gaps, onClose) {
  const fields = srcFieldsOf(item);
  const labels = Object.fromEntries(srcFormFor(fields.type));
  const slots = [...new Set(gaps.flatMap((gap) => gap.slots))];
  const values = {};
  const save = h('button', { type: 'button', class: 'pill solid small', 'data-save': '1', text: 'Save', disabled: 'disabled' });
  const ready = () => {
    save.disabled = !slots.some((slot) => srcClean(values[slot]));
  };
  const field = (slot) => {
    let label = labels[slot] || slot.charAt(0).toUpperCase() + slot.slice(1);
    const set = (value) => {
      values[slot] = value;
      ready();
    };
    let input;
    if (slot === 'date') {
      const year = !srcDated(fields.type);
      if (year) label = 'Year';
      input = srcDateInput('', set, { year, label });
    } else if (slot === 'accessed') input = srcDateInput('', set, { label });
    else {
      input = h('input', { type: slot === 'url' ? 'url' : 'text', spellcheck: slot === 'title' ? 'true' : 'false', autocomplete: 'off', placeholder: slot === 'author' ? 'Full name' : SRC_HOLDERS[slot] || '', 'aria-label': label });
      input.addEventListener('input', () => set(input.value));
    }
    input.dataset.name = slot;
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && !event.isComposing) {
        event.preventDefault();
        save.click();
      } else if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        onClose();
      }
    });
    return h('div', { class: `srcf-f${SRC_HALF.has(slot) ? '' : ' wide'}`, 'data-name': slot }, h('label', { text: label }), input);
  };
  save.addEventListener('click', () => {
    const filled = slots.filter((slot) => srcClean(values[slot]));
    if (!filled.length) return;
    const next = { ...fields };
    filled.forEach((slot) => {
      next[slot] = slot === 'author' ? srcNamesOut([{ text: values[slot], org: null }]) : srcClean(values[slot]);
    });
    const left = gaps.filter((gap) => !gap.slots.some((slot) => filled.includes(slot)));
    const card = document.querySelector(`#panel .srcs-card[data-key="${CSS.escape(item.key)}"]`);
    SRC_LIST.filled = { key: item.key, height: card ? card.getBoundingClientRect().height : 0 };
    S.sourceGaps = { ...(S.sourceGaps || {}), [item.key]: left };
    if (!srcUpdateEntry(item.key, next)) SRC_LIST.filled = null;
  });
  const cancel = h('button', { type: 'button', class: 'pill ghost small', text: 'Cancel', onclick: onClose });
  return h('div', { class: 'srcf srcs-fill' }, h('div', { class: 'srcf-fields' }, ...slots.map(field)), h('div', { class: 'srcs-fill-foot' }, cancel, save));
}

function srcGapLanded(card, height) {
  if (!card) return;
  const zoom = card.offsetHeight ? card.getBoundingClientRect().height / card.offsetHeight : 1;
  if (height && Math.abs(height - card.getBoundingClientRect().height) > 1) {
    card.style.overflow = 'hidden';
    srcAnimate(card, [{ height: `${height / zoom}px` }, { height: `${card.offsetHeight}px` }], { duration: 360 }).finished.then(() => (card.style.overflow = ''), () => (card.style.overflow = ''));
  }
  card.classList.remove('srcs-saved');
  void card.offsetWidth;
  card.classList.add('srcs-saved');
}

function srcGapsSync() {
  document.querySelectorAll('#panel .srcs-card').forEach((card) => {
    if (!card.srcItem || card.classList.contains('leaving') || card.querySelector('.srcs-gap.open')) return;
    const want = srcGapsOf(card.dataset.key).map((gap) => gap.label).join('|');
    const old = card.querySelector('.srcs-gap');
    if ((old ? old.dataset.gap : '') === want) return;
    const swap = () =>
      srcResize(card, () => {
        if (old) old.remove();
        const next = srcGapView(card.srcItem, card);
        if (next) {
          card.insertBefore(next, card.querySelector('.srcs-cut'));
          srcAnimate(next, [{ opacity: 0, transform: 'translateY(-3px)' }, { opacity: 1, transform: 'none' }], { duration: 280 });
        }
      }, 320);
    if (old) srcAnimate(old, [{ opacity: 1 }, { opacity: 0 }], { duration: 140 }).finished.then(swap, swap);
    else swap();
  });
}

function srcDelete(model, key, card, list) {
  const parsed = srcParse(model.body);
  const slot = parsed.findIndex((one) => one.key === key);
  const entry = parsed[slot];
  if (!entry) return;
  const kept = model.body.slice(entry.from, entry.to);
  let from = entry.from;
  let to = entry.to;
  if (to < model.body.length && !model.body[to].trim()) to += 1;
  else if (from > 0 && !model.body[from - 1].trim()) from -= 1;
  model.body.splice(from, to - from);
  commitPanel(150);
  if (typeof commitHistory === 'function') commitHistory();
  const height = card.offsetHeight;
  card.style.pointerEvents = 'none';
  card.classList.add('leaving');
  srcAnimate(card, [
    { height: `${height}px`, opacity: 1, transform: 'none' },
    { height: `${height}px`, opacity: 0, transform: 'translateX(18px)', offset: 0.45 },
    { height: '0px', opacity: 0, transform: 'translateX(18px)', paddingTop: '0px', paddingBottom: '0px' },
  ], { duration: 420 }).finished.then(() => {
    card.remove();
    const count = document.querySelector('#panel .srcs-count');
    const left = list.querySelectorAll('.srcs-card').length;
    if (count) count.textContent = srcCountText(left);
    if (!left && !list.querySelector('.srcs-empty')) {
      const empty = h('div', { class: 'srcs-empty', text: 'No sources yet' });
      list.append(empty);
      srcAnimate(empty, [{ opacity: 0 }, { opacity: 1 }], { duration: 300 });
    }
  }, () => card.remove());
  const cited = new RegExp(`@${key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`).test(String(S.source));
  toast(cited ? 'Source deleted. It is still cited in your document.' : 'Source deleted', false, [
    {
      label: 'Undo',
      run: () => srcRestore(key, kept, slot),
    },
  ]);
}

function srcInto(body, lines, slot) {
  const items = srcParse(body);
  let at = slot < items.length ? items[Math.max(0, slot)].from : body.length;
  while (slot >= items.length && at > 0 && !body[at - 1].trim()) at -= 1;
  const out = [...(at > 0 && body[at - 1].trim() ? [''] : []), ...lines, ...(at < body.length && body[at].trim() ? [''] : [])];
  body.splice(at, 0, ...out);
  return { at, count: out.length };
}

function srcRestore(key, kept, slot) {
  if (srcFind(key)) return;
  const panel = S.panel && S.panel.range && S.panel.range.kind === 'sources' && !S.panel.model.rows.some((row) => ['file', 'src', 'path'].includes(row.key)) ? S.panel : null;
  if (panel) {
    srcInto(panel.model.body, kept, slot);
    commitPanel(0);
    if (typeof commitHistory === 'function') commitHistory();
    SRC_LIST.fresh = key;
    SRC_LIST.grow = true;
    renderPanel();
    return;
  }
  const block = srcBlocks().filter((one) => !one.file).pop();
  if (!block) {
    addSource({ ...srcFieldsOf(srcParse(kept)[0]), key });
    return;
  }
  const all = lines();
  const body = all.slice(block.open + 1, block.close);
  const { at, count } = srcInto(body, kept, slot);
  all.splice(block.open + 1, block.close - block.open - 1, ...body);
  S.source = all.join('\n');
  srcShift(block.open + 1 + at, count);
  if (typeof commitHistory === 'function') commitHistory();
  schedule(150);
}

function srcPress(cite) {
  return {
    onpointerdown: (event) => {
      if (event.button !== 0 || event.currentTarget.disabled) return;
      event.preventDefault();
      SRC.pressed = Date.now();
      srcSave(cite);
    },
    onclick: () => {
      if (SRC.pressed && Date.now() - SRC.pressed < 1500) {
        SRC.pressed = 0;
        return;
      }
      srcSave(cite);
    },
  };
}

function srcButtons(fields) {
  const ready = Boolean(srcClean(fields.title));
  if (!SRC.root) return;
  SRC.root.querySelectorAll('.src-foot button[data-save]').forEach((button) => {
    button.disabled = !ready;
  });
}

async function srcSave(cite) {
  if (SRC.saving || !SRC.view) return;
  const fields = SRC.view.read();
  if (!srcClean(fields.title)) return;
  const onInsert = SRC.onInsert;
  const root = SRC.root;
  const button = root && (root.querySelector(`.src-foot .pill.${cite ? 'solid' : 'ghost'}[data-save]`) || root.querySelector('.src-foot .pill.solid[data-save]'));
  SRC.saving = true;
  if (button) button.classList.add('busy');
  const shown = await srcPreview(fields).catch(() => null);
  SRC.saving = false;
  if (button) button.classList.remove('busy');
  if (!root || SRC.root !== root) return;
  const editing = srcEditing();
  closeSourceLookup(true);
  SRC.draft = null;
  const { key, existed, replaced } = addSource(fields);
  if (!S.sources || !S.sources[key]) {
    const who = srcWho(fields.author).split(' ').pop() || String(fields.title || key).split(/\s+/).slice(0, 3).join(' ');
    S.sources = { ...(S.sources || {}), [key]: `${who} ${srcYear(fields)}`.trim() };
  }
  const source = `[@${key}]`;
  const label = (shown && shown.cite) || `(${key})`;
  let cited = false;
  if (cite) {
    if (onInsert) {
      onInsert(key, { cite: source, label, fields: srcEngineFields(fields) });
      cited = true;
    } else if (editing && S.edit) {
      insertInlineChip('cite', source, label);
      cited = true;
    }
  }
  if (!cite && editing && S.edit && typeof restoreSelection === 'function') restoreSelection();
  toast(existed ? 'Already in your sources' : replaced ? 'Source added. The example source from the template is gone.' : cited ? `Cited ${label}` : 'Source added');
}

function closeSourceLookup(keep = false) {
  if (!SRC.root) return;
  const fields = SRC.view ? SRC.view.read() : {};
  if (srcClean(fields.title) || srcClean(fields.author)) SRC.draft = { ...fields };
  clearTimeout(SRC.timer);
  const root = SRC.root;
  SRC.root = null;
  SRC.view = null;
  if (!keep) focusReturn(root);
  root.classList.add('leaving');
  const box = root.querySelector('.src-box');
  srcAnimate(root, [{ opacity: 1 }, { opacity: 0 }], { duration: 200, easing: 'ease-in', fill: 'forwards' });
  srcAnimate(box, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateY(8px) scale(0.97)' }], { duration: 200, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' }).finished.then(() => root.remove(), () => root.remove());
  if (!keep && srcEditing() && typeof restoreSelection === 'function') restoreSelection();
}

function openSourceLookup(options = {}) {
  if (!S.name) return;
  if (SRC.root) {
    SRC.root.remove();
    SRC.root = null;
  }
  if (typeof closeMenu === 'function') closeMenu();
  SRC.onInsert = typeof options.onInsert === 'function' ? options.onInsert : null;
  let start = { type: options.type && SRC_FORMS[options.type] ? options.type : 'website' };
  if (SRC.draft && !options.author && !options.type) start = { ...SRC.draft };
  if (options.author) start.author = String(options.author).trim();
  const canCite = Boolean(SRC.onInsert || srcEditing());
  const foot = h('div', { class: 'src-foot' });
  if (canCite) {
    foot.append(
      h('button', { type: 'button', class: 'pill ghost', 'data-save': '1', text: 'Add only', ...srcPress(false) }),
      h('button', { type: 'button', class: 'pill solid', 'data-save': '1', html: `${icon('plus', 16)}<span>Add and cite</span>`, ...srcPress(true) }),
    );
  } else {
    foot.append(h('button', { type: 'button', class: 'pill solid', 'data-save': '1', html: `${icon('plus', 16)}<span>Add source</span>`, ...srcPress(false) }));
  }
  const preview = srcPreviewBox();
  const status = srcStatusLine();
  const formSlot = h('div', { class: 'src-form' });
  const mount = (fields, animate) => {
    const view = srcFormView(fields, {
      onChange: (next) => {
        srcButtons(next);
        preview.update(next);
      },
      onSubmit: () => srcSave(canCite),
    });
    SRC.view = view;
    if (animate) {
      const body = formSlot.closest('.src-body');
      srcResize(body || formSlot, () => formSlot.replaceChildren(view.node), 360);
      srcRise([...view.node.querySelectorAll('.srcf-types, .srcf-f')], 20);
    } else formSlot.replaceChildren(view.node);
    srcButtons(view.read());
    preview.update(view.read());
    return view;
  };
  const paste = srcPasteBar({
    onStatus: status.set,
    onFound: (found) => {
      if (!SRC.root) return;
      mount(srcFound(found), true);
      const save = SRC.root.querySelector('.src-foot .pill.solid');
      if (save) save.focus({ preventScroll: true });
    },
  });
  const box = h(
    'div',
    { class: 'src-box', role: 'dialog', 'aria-label': 'Add source' },
    h('div', { class: 'src-head' }, h('div', { class: 'src-title', text: 'Add source' }), h('button', { type: 'button', class: 'round src-close', title: 'Close', html: icon('close', 16), onclick: () => closeSourceLookup() })),
    h('div', { class: 'src-search' }, paste.bar),
    status.node,
    h('div', { class: 'src-body' }, formSlot, preview.box),
    foot,
  );
  SRC.root = h('div', { class: 'src-back' }, box);
  SRC.root.addEventListener('mousedown', (event) => {
    if (event.target === SRC.root) closeSourceLookup();
  });
  SRC.root.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Escape' && !(typeof openMenu !== 'undefined' && openMenu)) {
      event.preventDefault();
      closeSourceLookup();
    }
  });
  focusKeep(SRC.root);
  document.body.append(SRC.root);
  mount(start, false);
  if (options.query) paste.run(options.query);
  paste.input.focus({ preventScroll: true });
}

function srcFind(key) {
  const all = lines();
  for (const block of srcBlocks().filter((one) => !one.file)) {
    const body = all.slice(block.open + 1, block.close);
    const item = srcParse(body).find((entry) => entry.key === key);
    if (item) return { block, body, item };
  }
  return null;
}

function srcUpdateEntry(key, fields) {
  const found = srcFind(key);
  if (!found) return false;
  const { block, body, item } = found;
  const written = srcEntryWrite(body, item, fields);
  const old = body.slice(item.from, item.to);
  if (written.length === old.length && written.every((text, index) => text === old[index])) return false;
  const all = lines();
  const at = block.open + 1 + item.from;
  all.splice(at, item.to - item.from, ...written);
  S.source = all.join('\n');
  srcShift(at + 1, written.length - old.length);
  if (typeof commitHistory === 'function') commitHistory();
  const label = srcWho(fields.author).split(' ').pop();
  if (S.sources && label) S.sources = { ...S.sources, [key]: `${label} ${srcYear(fields)}`.trim() };
  srcPanelSync();
  schedule(150);
  return true;
}

const PEEK = { root: null, back: null, key: '', seq: 0, from: null, url: '', uses: null, board: null };

const SRC_VIEW_EASE = 'cubic-bezier(0.22, 1, 0.36, 1)';

function srcPeekUses(key) {
  const out = [];
  if (typeof FLOW !== 'undefined' && FLOW.editor) {
    let section = '';
    FLOW.editor.state.doc.descendants((node, pos) => {
      if (node.type.name === 'heading') section = node.textContent.trim();
      if (node.type.name === 'chip' && node.attrs.kind === 'cite' && new RegExp(`@${key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`).test(node.attrs.src)) out.push({ kind: 'essay', pos, label: section || 'Your document' });
      return true;
    });
  }
  const board = typeof THINK !== 'undefined' && THINK.board && THINK.path === S.path ? THINK.board : PEEK.board;
  if (board) {
    board.nodes.filter((node) => node.ref === `@${key}` && node.kind !== 'source').forEach((node) => {
      let claim = node;
      while (claim && claim.kind !== 'claim' && claim.parent) claim = board.nodes.find((item) => item.id === claim.parent);
      out.push({ kind: 'think', id: node.id, label: `${node.kind === 'quote' ? 'Quote' : node.kind === 'data' ? 'Data' : 'Card'}${claim && claim.kind === 'claim' ? ` · ${inlinePlain(claim.text).slice(0, 40)}` : ''}` });
    });
  }
  return out;
}

function srcPeekGo(use) {
  closeSourcePeek();
  if (use.kind === 'essay') {
    if (typeof modeSet === 'function' && document.documentElement.classList.contains('think-mode')) modeSet('write');
    setTimeout(() => {
      const view = FLOW.editor.view;
      const scroll = $('#scroll');
      const top = view.coordsAtPos(use.pos).top;
      scroll.scrollTo({ top: scroll.scrollTop + top - scroll.getBoundingClientRect().top - 220, behavior: 'smooth' });
      FLOW.editor.chain().setNodeSelection(use.pos).run();
      const dom = view.nodeDOM(use.pos);
      if (dom && dom.classList) {
        dom.classList.add('speek-flash');
        setTimeout(() => dom.classList.remove('speek-flash'), 1600);
      }
    }, 320);
    return;
  }
  if (typeof modeSet === 'function') modeSet('think');
  setTimeout(() => typeof thinkReveal === 'function' && thinkReveal(use.id), 520);
}

function srcViewNorm(text) {
  return String(text || '').replace(/\s+/g, ' ').trim();
}

async function srcPeekQuote(key, text, extra = {}) {
  const quote = srcViewNorm(text);
  if (!quote || typeof thinkMakeId !== 'function') return false;
  const saved = S.path ? await api('/api/source_quote', { path: S.path, ref: `@${key}`, text: quote, ...extra }).catch(() => null) : null;
  const node = { id: thinkMakeId(), kind: 'quote', text: quote, ref: `@${key}`, x: 0, y: 0, parent: null };
  if (saved && saved.id) node.capture = saved.id;
  if (THINK.board && THINK.path === S.path) {
    thinkPush();
    THINK.board.nodes.push(node);
    THINK.board.inbox.unshift(node.id);
    thinkChanged();
  } else {
    const reply = await api('/api/board', { path: S.path }).catch(() => null);
    if (!reply || !reply.board) return false;
    reply.board.nodes.push(node);
    reply.board.inbox.unshift(node.id);
    PEEK.board = reply.board;
    await fetch('/api/board_save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path: S.path, board: reply.board }) }).catch(() => null);
  }
  toast('Quote added to Think', false, [{ label: 'Show', run: () => typeof modeSet === 'function' && modeSet('think') }]);
  return true;
}

function srcViewRaw(item) {
  const out = {};
  item.fields.forEach(({ name, value }) => {
    if (!(name in out)) out[name] = value;
  });
  out.type = srcType(out.type || 'book');
  return out;
}

function srcViewLink(raw) {
  if (/^https?:\/\//i.test(raw.url || '')) return raw.url.trim();
  const doi = String(raw.doi || '').trim().replace(/^(https?:\/\/(dx\.)?doi\.org\/|doi:\s*)/i, '');
  return doi ? `https://doi.org/${doi}` : '';
}

function srcViewOpen(url) {
  if (url) api('/api/link', { url }).catch(() => window.open(url, '_blank', 'noopener'));
}

function srcViewDate(value) {
  const text = String(value || '');
  const parts = text.match(/^(\d{4})-(\d{2})(?:-(\d{2}))?/);
  if (!parts) return text;
  const when = new Date(Date.UTC(+parts[1], +parts[2] - 1, +(parts[3] || 1)));
  return when.toLocaleDateString(undefined, parts[3] ? { day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC' } : { month: 'long', year: 'numeric', timeZone: 'UTC' });
}

function srcViewText(tag, cls, text, n = 0) {
  const el = h(tag, cls ? { class: cls } : {});
  el.textContent = text;
  if (n) el.dataset.n = String(n);
  return el;
}

function srcViewFigure(src, caption = '', alt = '', cls = 'sview-fig') {
  const img = h('img', { alt, decoding: 'async', referrerpolicy: 'no-referrer' });
  const fig = h('figure', { class: `${cls} loading` }, img, caption ? srcViewText('figcaption', '', caption) : null);
  img.addEventListener('load', () => {
    if (img.naturalWidth < 40) fig.remove();
    else fig.classList.remove('loading');
  });
  img.addEventListener('error', () => fig.remove());
  img.src = src;
  return fig;
}

function srcViewBlocks(blocks) {
  const out = [];
  let list = null;
  let n = 0;
  (blocks || []).forEach((block) => {
    if (block.t !== 'li') list = null;
    if (block.t === 'h') out.push(srcViewText(block.level <= 2 ? 'h2' : 'h3', 'sview-h', block.text));
    else if (block.t === 'p' || block.t === 'q') {
      n += 1;
      out.push(srcViewText(block.t === 'q' ? 'blockquote' : 'p', 'sview-p', block.text, n));
    } else if (block.t === 'pre') out.push(srcViewText('pre', 'sview-pre', block.text));
    else if (block.t === 'li') {
      if (!list) {
        list = h('ul', { class: 'sview-list' });
        out.push(list);
      }
      n += 1;
      list.append(srcViewText('li', 'sview-p', block.text, n));
    } else if (block.t === 'img' && block.src) out.push(srcViewFigure(block.src, block.caption || '', block.alt || ''));
  });
  return out;
}

function srcViewMast(view, fields) {
  const who = view.byline ? view.byline.split(/;\s*/).join(', ') : srcNamesIn(fields.author).map((person) => person.text).join(', ');
  const site = view.site || fields.container || '';
  return h(
    'header',
    { class: 'sview-mast' },
    h('div', { class: 'sview-kicker', text: [site, srcViewDate(view.date || fields.date)].filter(Boolean).join(' · ') }),
    srcViewText('h1', 'sview-title', inlinePlain(view.title || fields.title) || 'Untitled'),
    who ? h('div', { class: 'sview-by', text: who }) : null,
  );
}

function srcViewCover(fields, url) {
  const title = inlinePlain(fields.title) || 'Untitled';
  const hue = [...title].reduce((sum, ch) => (sum * 31 + ch.charCodeAt(0)) % 360, 7);
  const made = h('div', { class: 'sview-cover-made', style: `--cover-h: ${hue}` }, h('span', { class: 'sview-cover-t', text: title }), h('span', { class: 'sview-cover-a', text: srcWho(fields.author || '') }));
  const box = h('div', { class: 'sview-cover' }, made);
  if (url) {
    const img = h('img', { alt: '', referrerpolicy: 'no-referrer' });
    img.addEventListener('load', () => {
      if (img.naturalWidth < 20) return;
      box.append(img);
      box.classList.add('real');
    });
    img.src = url;
  }
  return box;
}

function srcViewBook(view, fields, raw) {
  const facts = [
    ['Publisher', [fields.publisher, fields.city].filter(Boolean).join(', ')],
    ['Year', srcYear(fields)],
    ['Edition', fields.edition],
    ['Pages', view.pages],
    ['In', fields.container],
    ['ISBN', raw.isbn],
  ].filter(([, value]) => value);
  const about = srcViewNorm(view.description);
  return h(
    'div',
    { class: 'sview-book' },
    srcViewCover(fields, view.cover),
    h(
      'div',
      { class: 'sview-book-main' },
      h('div', { class: 'sview-kicker', text: (SRC_TYPES.find(([value]) => value === fields.type) || [])[1] || SRC_MORE[fields.type] || 'Book' }),
      srcViewText('h1', 'sview-title', inlinePlain(fields.title) || 'Untitled'),
      fields.author ? h('div', { class: 'sview-by', text: srcNamesIn(fields.author).map((person) => person.text).join(', ') }) : null,
      facts.length ? h('dl', { class: 'sview-facts' }, ...facts.flatMap(([label, value]) => [h('dt', { text: label }), h('dd', { text: value })])) : null,
      about ? srcViewText('p', 'sview-p sview-about', about, 1) : null,
    ),
  );
}

function srcViewSkeleton() {
  return h('div', { class: 'sview-skel', 'aria-hidden': 'true' }, ...['k', 't', 't s', 'b', 'img', 'l', 'l', 'l s', 'gap', 'l', 'l', 'l', 'l s'].map((kind) => h('i', { class: `sk-${kind.split(' ').join(' sk-')}` })));
}

function srcViewFail(message, url, retry) {
  return h(
    'div',
    { class: 'sview-fail' },
    h('div', { class: 'sview-fail-mark', html: icon('srcWebsite', 28) }),
    h('div', { class: 'sview-fail-t', text: message || "Couldn't load this page" }),
    h(
      'div',
      { class: 'sview-fail-do' },
      h('button', { type: 'button', class: 'pill solid', 'data-do': 'retry', html: `${icon('srcRetry', 15)}<span>Retry</span>`, onclick: retry }),
      url ? h('button', { type: 'button', class: 'pill ghost', 'data-do': 'browser', html: `${icon('srcOpen', 15)}<span>Open in browser</span>`, onclick: () => srcViewOpen(url) }) : null,
    ),
  );
}

function srcViewSwap(paper, nodes, rise = nodes) {
  const old = [...paper.children];
  const show = () => {
    paper.replaceChildren(...nodes);
    srcRise(rise.slice(0, 16), 34);
  };
  if (!old.length) {
    show();
    return Promise.resolve();
  }
  return Promise.all(old.map((node) => srcAnimate(node, [{ opacity: 1 }, { opacity: 0 }], { duration: 140, fill: 'forwards' }).finished.catch(() => {}))).then(show);
}

function srcViewMark(paper, quote, fresh = false) {
  const want = srcViewNorm(quote);
  if (want.length < 3) return false;
  const blocks = [...paper.querySelectorAll('.sview-p')];
  for (const block of blocks) {
    const nodes = [];
    const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
    let node;
    let text = '';
    while ((node = walker.nextNode())) {
      nodes.push({ node, at: text.length });
      text += node.textContent;
    }
    let at = text.indexOf(want);
    let size = want.length;
    if (at < 0) {
      const head = want.slice(0, Math.min(want.length, 80));
      at = text.indexOf(head);
      size = head.length;
    }
    if (at < 0) continue;
    const point = (offset, end) => {
      const hit = nodes.find((item, index) => offset >= item.at && (offset < item.at + item.node.textContent.length || (end && offset === item.at + item.node.textContent.length) || index === nodes.length - 1));
      return [hit.node, offset - hit.at];
    };
    const range = document.createRange();
    range.setStart(...point(at, false));
    range.setEnd(...point(at + size, true));
    const mark = h('mark', { class: `sview-mark${fresh ? ' fresh' : ''}` });
    try {
      mark.append(range.extractContents());
      range.insertNode(mark);
    } catch (error) {
      return false;
    }
    return true;
  }
  return false;
}

async function srcViewMarks(paper, key, seq) {
  const ref = `@${key}`;
  const board = typeof THINK !== 'undefined' && THINK.board && THINK.path === S.path ? THINK.board : ((await api('/api/board', { path: S.path }).catch(() => null)) || {}).board;
  const kept = ((await api('/api/evidence', { path: S.path }).catch(() => null)) || {}).items || [];
  if (seq !== PEEK.seq) return;
  if (board && !(typeof THINK !== 'undefined' && THINK.board === board)) PEEK.board = board;
  srcViewUsesSync();
  const quotes = [...((board && board.nodes) || []).filter((node) => node.kind === 'quote' && node.ref === ref).map((node) => node.text), ...kept.filter((item) => item.kind === 'quote' && item.ref === ref).map((item) => item.text)];
  [...new Set(quotes.map(srcViewNorm))].forEach((quote) => srcViewMark(paper, quote));
}

function srcViewChip(paper, scroll, key, info) {
  const pill = h('button', { type: 'button', class: 'pill solid small sview-take', hidden: 'hidden', html: `${icon('quote', 14)}<span>Add as quote</span>` });
  pill.addEventListener('pointerdown', (event) => event.preventDefault());
  const chosen = () => {
    const selection = window.getSelection();
    if (!selection || selection.isCollapsed || !selection.rangeCount || !paper.contains(selection.anchorNode) || !String(selection).trim()) return null;
    return selection;
  };
  pill.addEventListener('click', async () => {
    const selection = chosen();
    if (!selection) return;
    const text = srcViewNorm(String(selection));
    const host = selection.anchorNode.parentElement && selection.anchorNode.parentElement.closest('[data-n]');
    const extra = { ...info(), locator: host && !host.classList.contains('sview-about') ? `para. ${host.dataset.n}` : '', context: host ? srcViewNorm(host.textContent) : '' };
    pill.hidden = true;
    if (!(await srcPeekQuote(key, text, extra))) return;
    selection.removeAllRanges();
    srcViewMark(paper, text, true);
    srcViewUsesSync();
  });
  const place = () => {
    const selection = chosen();
    if (!selection) {
      if (!pill.hidden) {
        pill.hidden = true;
      }
      return;
    }
    const range = selection.getRangeAt(0).getBoundingClientRect();
    const frame = paper.getBoundingClientRect();
    const zoom = paper.offsetWidth ? frame.width / paper.offsetWidth : 1;
    const width = pill.offsetWidth || 130;
    pill.style.left = `${Math.max(0, Math.min(paper.offsetWidth - width, (range.left + range.width / 2 - frame.left) / zoom - width / 2))}px`;
    pill.style.top = `${Math.max(0, (range.top - frame.top) / zoom - 46)}px`;
    if (pill.hidden) {
      pill.hidden = false;
      srcAnimate(pill, [{ opacity: 0, transform: 'translateY(8px) scale(0.9)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: SRC_SPRING });
    }
  };
  let joined = false;
  const watch = () => {
    if (paper.isConnected) joined = true;
    else if (joined) {
      document.removeEventListener('selectionchange', watch);
      document.removeEventListener('mouseup', watch, true);
      document.removeEventListener('keyup', watch, true);
      return;
    } else return;
    clearTimeout(watch.timer);
    watch.timer = setTimeout(place, 60);
  };
  document.addEventListener('selectionchange', watch);
  document.addEventListener('mouseup', watch, true);
  document.addEventListener('keyup', watch, true);
  if (typeof ResizeObserver === 'function') {
    const sized = new ResizeObserver(() => {
      if (paper.isConnected) place();
      else sized.disconnect();
    });
    sized.observe(paper);
  }
  scroll.addEventListener('scroll', () => place(), { passive: true });
  paper.append(pill);
  return pill;
}

function srcViewRect(from) {
  if (!from) return null;
  if (from instanceof Element) return from.isConnected ? from.getBoundingClientRect() : null;
  return from.width ? from : null;
}

function srcViewOrigin(key, from) {
  const rect = srcViewRect(from);
  if (rect && rect.width && rect.bottom > 0 && rect.top < innerHeight) return rect;
  const card = document.querySelector(`#panel .srcs-card[data-key="${CSS.escape(key)}"]`);
  const box = card ? card.getBoundingClientRect() : null;
  return box && box.width && box.bottom > 0 && box.top < innerHeight ? box : null;
}

function srcViewFlip(sheet, rect, closing = false) {
  const end = sheet.getBoundingClientRect();
  const zoom = sheet.offsetWidth ? end.width / sheet.offsetWidth : 1;
  if (!rect) {
    const frames = [{ opacity: 0, transform: 'translateY(22px) scale(0.965)' }, { opacity: 1, transform: 'none' }];
    return srcAnimate(sheet, closing ? frames.reverse() : frames, { duration: closing ? 260 : 460, easing: closing ? 'cubic-bezier(0.4, 0, 1, 1)' : SRC_VIEW_EASE, fill: 'forwards' });
  }
  const small = { transform: `translate(${(rect.left - end.left) / zoom}px, ${(rect.top - end.top) / zoom}px) scale(${rect.width / end.width}, ${rect.height / end.height})`, opacity: 0.35, borderRadius: '40px' };
  const big = { transform: 'none', opacity: 1, borderRadius: '' };
  return srcAnimate(sheet, closing ? [big, small] : [small, big], { duration: closing ? 380 : 560, easing: closing ? 'cubic-bezier(0.5, 0, 0.2, 1)' : SRC_VIEW_EASE, fill: closing ? 'forwards' : 'none' });
}

function srcViewUsesSync() {
  if (!PEEK.root) return;
  const count = srcPeekUses(PEEK.key).length;
  const badge = PEEK.root.querySelector('.sview-count');
  if (badge) {
    badge.textContent = count ? String(count) : '';
    badge.hidden = !count;
  }
}

function srcViewUsesToggle(button) {
  if (PEEK.uses) {
    const old = PEEK.uses;
    PEEK.uses = null;
    button.classList.remove('open');
    srcAnimate(old, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateY(-6px) scale(0.97)' }], { duration: 150, fill: 'forwards' }).finished.then(() => old.remove(), () => old.remove());
    return;
  }
  const uses = srcPeekUses(PEEK.key);
  const list = h('div', { class: 'sview-uses', role: 'menu' });
  if (uses.length)
    uses.forEach((use) => {
      const row = h('button', { type: 'button', class: 'list-row sview-use', html: `${icon(use.kind === 'essay' ? 'page' : 'tkThink', 15)}<span></span>`, onclick: () => srcPeekGo(use) });
      row.querySelector('span').textContent = use.label;
      list.append(row);
    });
  else list.append(h('div', { class: 'sview-none', text: 'Not cited yet' }));
  const bar = button.closest('.sview');
  const at = button.getBoundingClientRect();
  const frame = bar.getBoundingClientRect();
  const zoom = bar.offsetWidth ? frame.width / bar.offsetWidth : 1;
  list.style.top = `${(at.bottom - frame.top) / zoom + 8}px`;
  list.style.right = `${(frame.right - at.right) / zoom}px`;
  bar.append(list);
  PEEK.uses = list;
  button.classList.add('open');
  srcAnimate(list, [{ opacity: 0, transform: 'translateY(-8px) scale(0.96)' }, { opacity: 1, transform: 'none' }], { duration: 280, easing: SRC_SPRING });
  srcRise([...list.children], 40);
}

function srcViewDetails(key, fields, onSaved) {
  const save = h('button', { type: 'button', class: 'pill solid small', 'data-save': '1', text: 'Save', disabled: 'disabled' });
  let draft = null;
  const view = srcFormView(fields, {
    onChange: (next) => {
      draft = next;
      save.disabled = !srcClean(next.title);
    },
    onSubmit: () => save.click(),
  });
  save.addEventListener('click', () => {
    if (!draft || !srcClean(draft.title)) return;
    srcUpdateEntry(key, draft);
    save.disabled = true;
    const card = document.querySelector(`#panel .srcs-card[data-key="${CSS.escape(key)}"]`);
    if (card) {
      card.classList.remove('srcs-saved');
      void card.offsetWidth;
      card.classList.add('srcs-saved');
    }
    onSaved();
    toast('Source saved');
  });
  return h('aside', { class: 'sview-side', inert: '' }, h('div', { class: 'sview-side-in' }, h('div', { class: 'group-title', text: 'Details' }), view.node, h('div', { class: 'srcs-form-foot' }, save)));
}

function srcViewName(fields) {
  return inlinePlain(fields.title) || 'Untitled';
}

function closeSourcePeek(instant = false) {
  const { root, back } = PEEK;
  if (!root) return;
  PEEK.root = null;
  PEEK.back = null;
  PEEK.uses = null;
  PEEK.seq += 1;
  document.documentElement.classList.remove('sview-on');
  if (instant) {
    root.remove();
    back.remove();
    return;
  }
  const rect = srcViewOrigin(PEEK.key, PEEK.from);
  [...root.children].forEach((child) => srcAnimate(child, [{ opacity: 1 }, { opacity: 0 }], { duration: 130, fill: 'forwards' }));
  const gone = () => back.remove();
  srcAnimate(back, [{ opacity: 1 }, { opacity: 0 }], { duration: 360, easing: 'ease', fill: 'forwards' }).finished.then(gone, gone);
  root.classList.add('leaving');
  const done = () => root.remove();
  srcViewFlip(root, rect, true).finished.then(done, done);
  const card = document.querySelector(`#panel .srcs-card[data-key="${CSS.escape(PEEK.key)}"]`);
  if (card && rect)
    setTimeout(() => {
      card.classList.remove('srcs-landed');
      void card.offsetWidth;
      card.classList.add('srcs-landed');
    }, 330);
}

function openSourcePeek(key, from = null) {
  const found = srcFind(key);
  if (!found) return;
  if (PEEK.root) closeSourcePeek(true);
  if (typeof closeMenu === 'function') closeMenu();
  PEEK.seq += 1;
  PEEK.key = key;
  PEEK.board = null;
  PEEK.from = from instanceof Element ? from : srcViewRect(from);
  const fields = srcFieldsOf(found.item);
  const raw = srcViewRaw(found.item);
  const url = srcViewLink(raw);
  PEEK.url = url;
  const paper = h('article', { class: 'sview-paper' });
  const scroll = h('div', { class: 'sview-scroll' }, paper);
  const name = h('span', { class: 'sview-name', text: srcViewName(fields) });
  const side = srcViewDetails(key, fields, () => {
    name.textContent = srcViewName(srcFieldsOf((srcFind(key) || found).item));
    srcViewUsesSync();
  });
  const sheet = h('section', { class: 'sview', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Source', tabindex: '-1', 'data-key': key });
  const details = h('button', { type: 'button', class: 'pill quiet sview-tool', 'data-tool': 'details', html: `${icon('srcDetails', 15)}<span>Details</span>` });
  details.addEventListener('click', () => {
    const open = !sheet.classList.contains('details');
    sheet.classList.toggle('details', open);
    details.classList.toggle('on', open);
    side.inert = !open;
    if (open) srcRise([...side.querySelector('.sview-side-in').children], 40);
  });
  const used = h('button', { type: 'button', class: 'pill quiet sview-tool', 'data-tool': 'uses', html: `${icon('pin', 15)}<span>Used in</span><b class="sview-count"></b>` });
  used.addEventListener('click', () => srcViewUsesToggle(used));
  const browser = url ? h('button', { type: 'button', class: 'pill quiet sview-tool', 'data-tool': 'browser', title: url, html: `${icon('srcOpen', 15)}<span>Open in browser</span>`, onclick: () => srcViewOpen(url) }) : null;
  const close = h('button', { type: 'button', class: 'round sview-close', title: 'Close', 'aria-label': 'Close', html: icon('close', 17), onclick: () => closeSourcePeek() });
  const bar = h('header', { class: 'sview-bar' }, h('span', { class: 'sview-kind', html: icon(srcIconOf(fields.type), 17) }), name, h('div', { class: 'sview-tools' }, used, details, browser, close));
  sheet.append(bar, h('div', { class: 'sview-main' }, scroll, side));
  const back = h('div', { class: 'sview-back' });
  back.addEventListener('pointerdown', () => closeSourcePeek());
  sheet.addEventListener('pointerdown', (event) => {
    if (PEEK.uses && !event.target.closest('.sview-uses, [data-tool=uses]')) srcViewUsesToggle(used);
  });
  PEEK.root = sheet;
  PEEK.back = back;
  PEEK.uses = null;
  document.body.append(back, sheet);
  document.documentElement.classList.add('sview-on');
  srcViewUsesSync();
  srcViewFlip(sheet, srcViewOrigin(key, PEEK.from));
  [bar, scroll].forEach((part, index) => srcAnimate(part, [{ opacity: 0 }, { opacity: 1 }], { duration: 260, delay: 170 + index * 50, fill: 'backwards' }));
  sheet.focus({ preventScroll: true });
  let info = () => ({ url, title: fields.title || '', author: fields.author || '', site: fields.container || '', published: fields.date || '' });
  const load = async (refresh = false) => {
    const seq = PEEK.seq;
    let waiting = setTimeout(() => {
      waiting = null;
      if (seq === PEEK.seq) srcViewSwap(paper, [srcViewSkeleton()]);
    }, 90);
    const reply = S.path ? await api('/api/source_view', { path: S.path, fields: raw, refresh }).catch(() => ({ error: navigator.onLine === false ? 'You are offline' : 'No connection' })) : { error: 'Open a document first' };
    if (seq !== PEEK.seq) return;
    if (waiting) clearTimeout(waiting);
    paper.dataset.cached = reply && reply.cached ? '1' : '0';
    if (!reply || reply.error) {
      paper.dataset.state = 'fail';
      const fail = srcViewFail(reply && reply.error, url, () => load(true));
      srcViewSwap(paper, [fail], [...fail.children]);
      return;
    }
    paper.dataset.state = reply.kind;
    if (reply.kind === 'book') {
      const book = srcViewBook(reply, fields, raw);
      await srcViewSwap(paper, [book], [...book.children, ...book.lastChild.children]);
    } else {
      info = () => ({ url: reply.url || url, title: reply.title || fields.title || '', author: reply.byline || fields.author || '', site: reply.site || fields.container || '', published: reply.date || fields.date || '' });
      const lead = reply.image ? srcViewFigure(reply.image, '', '', 'sview-lead') : null;
      const body = h('div', { class: 'sview-read' }, ...srcViewBlocks(reply.blocks));
      const mast = srcViewMast(reply, fields);
      await srcViewSwap(paper, [mast, lead, body].filter(Boolean), [mast, lead, ...body.children].filter(Boolean));
    }
    if (seq !== PEEK.seq) return;
    srcViewChip(paper, scroll, key, () => info());
    srcViewMarks(paper, key, seq);
  };
  load();
}

document.addEventListener(
  'keydown',
  (event) => {
    if (!PEEK.root || event.key !== 'Escape' || (typeof openMenu !== 'undefined' && openMenu)) return;
    event.preventDefault();
    event.stopPropagation();
    if (PEEK.uses) srcViewUsesToggle(PEEK.root.querySelector('[data-tool=uses]'));
    else closeSourcePeek();
  },
  true,
);

['sources', 'bibliography'].forEach((kind) => {
  const base = typeof PANELS !== 'undefined' && PANELS[kind];
  if (!base) return;
  if (kind === 'bibliography') {
    PANELS[kind] = (model, body, range) => {
      body.append(section(null, h('button', { type: 'button', class: 'pill solid src-panel-add', html: `${icon('plus', 16)}<span>Add source</span>`, onclick: () => openSourceLookup() })));
      base(model, body, range);
    };
    return;
  }
  PANELS[kind] = (model, body, range) => {
    if (SRC_LIST.rid !== range.id) {
      SRC_LIST.rid = range.id;
      SRC_LIST.open = null;
    }
    const file = model.rows.some((row) => ['file', 'src', 'path'].includes(row.key));
    if (file) {
      base(model, body, range);
      return;
    }
    body.append(srcPanelFor(model));
    body.append(section('Options', stackLine('Citation style', segmented(
      [['apa', 'APA'], ['mla', 'MLA'], ['harvard', 'Harvard'], ['chicago', 'Chicago'], ['chicago-notes', 'Chicago notes'], ['ieee', 'IEEE']].map(([value, label]) => ({ value, label })),
      srcStyle(),
      (value) => setCitationStyle(value),
    ))));
  };
});

window.openSourceLookup = openSourceLookup;
