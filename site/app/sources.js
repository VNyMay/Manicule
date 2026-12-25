const SRC = { level: 'list', key: '', draft: null, next: null, timer: 0, pending: null, paste: false, back: null, keep: false, kept: null, note: '', seen: '', entered: null, spot: null, spotPath: '', scroll: 0, find: '', many: null, memo: null, form: null, soon: 0 };

const SRC_HOME = { home: true, range: { id: 'sources', kind: 'sources', start: 0, end: 0 }, model: { kind: 'sources', name: 'sources', args: '', rows: [], body: [], closed: true } };

const SRC_FIND_FROM = 8;
const SRC_MANY = 40;
const SRC_LAND = 30;

const SRC_TYPES = [
  ['website', 'Website'],
  ['book', 'Book'],
  ['article', 'Article'],
  ['video', 'Video'],
];

const SRC_MORE = { chapter: 'Chapter', newspaper: 'Newspaper', report: 'Report', archive: 'Archive document', thesis: 'Thesis', interview: 'Interview', dataset: 'Dataset', image: 'Image' };

const SRC_FORMS = {
  book: [['author', 'Authors'], ['title', 'Title'], ['date', 'Year', 4], ['publisher', 'Publisher', 8], ['edition', 'Edition', 4, 1], ['city', 'City', 8, 1], ['editor', 'Editors', 12, 1], ['translator', 'Translators', 12, 1], ['doi', 'DOI', 12, 1], ['url', 'Link', 12, 1]],
  article: [['author', 'Authors'], ['title', 'Title'], ['container', 'Journal', 8], ['date', 'Year', 4], ['volume', 'Volume', 4], ['issue', 'Issue', 4], ['pages', 'Pages', 4], ['doi', 'DOI', 12, 1], ['url', 'Link', 12, 1]],
  website: [['author', 'Authors'], ['title', 'Title'], ['container', 'Site', 6], ['date', 'Published', 6], ['url', 'Link'], ['accessed', 'Accessed', 6, 1], ['licence', 'Licence', 6, 1]],
  video: [['author', 'Channel'], ['title', 'Title'], ['container', 'Platform', 6], ['date', 'Published', 6], ['url', 'Link'], ['accessed', 'Watched', 6, 1]],
  chapter: [['author', 'Authors'], ['title', 'Chapter'], ['container', 'Book'], ['editor', 'Editors'], ['date', 'Year', 4], ['publisher', 'Publisher', 8], ['pages', 'Pages', 4], ['city', 'City', 8, 1], ['doi', 'DOI', 12, 1]],
  newspaper: [['author', 'Authors'], ['title', 'Title'], ['container', 'Newspaper', 6], ['date', 'Published', 6], ['url', 'Link'], ['pages', 'Pages', 6, 1], ['accessed', 'Accessed', 6, 1]],
  report: [['author', 'Authors'], ['title', 'Title'], ['date', 'Year', 4], ['publisher', 'Publisher', 8], ['url', 'Link'], ['doi', 'DOI', 6, 1], ['accessed', 'Accessed', 6, 1]],
  archive: [['author', 'Author or office'], ['title', 'Title or description'], ['publisher', 'Archive', 6], ['date', 'Published', 6], ['url', 'Link'], ['accessed', 'Accessed', 6, 1], ['licence', 'Licence', 6, 1]],
  thesis: [['author', 'Authors'], ['title', 'Title'], ['school', 'University', 8], ['date', 'Year', 4], ['degree', 'Degree', 4], ['url', 'Link', 12, 1]],
  interview: [['author', 'Interviewee'], ['interviewer', 'Interviewer'], ['title', 'Title'], ['container', 'Published in', 6], ['date', 'Published', 6], ['url', 'Link'], ['accessed', 'Accessed', 6, 1]],
  dataset: [['author', 'Authors'], ['title', 'Title'], ['date', 'Year', 4], ['publisher', 'Publisher', 8], ['url', 'Link'], ['doi', 'DOI', 12, 1], ['accessed', 'Accessed', 6, 1], ['licence', 'Licence', 6, 1]],
  image: [['author', 'Creator'], ['title', 'Title'], ['container', 'Site', 8], ['date', 'Year', 4], ['url', 'Link'], ['accessed', 'Accessed', 6, 1], ['licence', 'Licence', 6, 1]],
};

const SRC_ALIAS = { journal: 'article', web: 'website', webpage: 'website', film: 'video', document: 'archive', picture: 'image', photo: 'image' };

const SRC_CONTAINER = { article: 'journal', website: 'site', video: 'site', newspaper: 'newspaper', chapter: 'book', image: 'site' };

const SRC_ORDER = ['author', 'interviewer', 'editor', 'translator', 'date', 'title', 'container', 'publisher', 'city', 'edition', 'volume', 'issue', 'pages', 'school', 'degree', 'url', 'doi', 'licence', 'accessed'];

const SRC_SLOT = { year: 'date', journal: 'container', site: 'container', newspaper: 'container', book: 'container', license: 'licence' };

const SRC_STOP = new Set(['the', 'a', 'an', 'of', 'and', 'in', 'on', 'for', 'to', 'how', 'what', 'why', 'with']);

const SRC_PARTICLES = new Set(['van', 'von', 'de', 'da', 'del', 'della', 'den', 'der', 'di', 'dos', 'du', 'la', 'le', 'bin', 'al', 'el', 'ibn', 'ten', 'ter', 'zu']);

const SRC_JUNIOR = /^(?:jr|sr|ii|iii|iv)\.?$/i;

const SRC_ORG = /\b(embassy|commission|ministry|office|department|council|committee|agency|organi[sz]ation|university|institutes?|bank|government|association|society|union|nations|foundation|bureau|board|parliament|court|museum|library|archives?|company|ltd|inc|corporation|party|league|assembly|congress|senate|services?|authority|centres?|centers?|trust|fund|network|programme|program|press|news|times|school|college|academy|academies|republic|kingdom|states?|administration|secretariat|delegation|conference|tribunal|group|review|journal|magazine|post|guardian|herald|tribune|wikipedia|channel|tv|radio|media|studios?)\b/i;

const SRC_EASE = 'cubic-bezier(0.16, 1, 0.3, 1)';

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
    srcInterview: '<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z" /> <path d="M19 10v2a7 7 0 0 1-14 0v-2" /> <path d="M12 19v3" />',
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
  return srcKnown().entries;
}

function srcSigns(fields) {
  const doi = srcDoi(fields.doi);
  const url = srcClean(fields.url).replace(/\/$/, '');
  return [doi && `doi ${doi}`, url && `url ${url}`].filter(Boolean);
}

function srcTitleSign(fields) {
  const title = srcWord(fields.title);
  return title ? [`title ${title} ${srcYear(fields)}`] : [];
}

function srcMeet(index, signs) {
  const hits = signs.filter((sign) => index.has(sign)).map((sign) => index.get(sign));
  return hits.length ? hits.reduce((first, hit) => (hit.at < first.at ? hit : first)).key : '';
}

function srcKnown() {
  if (SRC.known && SRC.known.source === S.source) return SRC.known;
  const entries = srcEntriesRead();
  const index = new Map();
  Object.entries(entries).forEach(([key, entry], at) => {
    [...srcSigns(entry), ...srcTitleSign(entry)].forEach((sign) => index.has(sign) || index.set(sign, { key, at }));
  });
  SRC.known = { source: S.source, entries, index };
  return SRC.known;
}

function srcEntriesRead() {
  const all = lines();
  const entries = {};
  srcBlocks().filter((block) => !block.file).forEach((block) => {
    let key = null;
    for (let i = block.open + 1; i < block.close; i += 1) {
      const text = all[i].trim();
      const head = text.match(/^@?([A-Za-z][\w:.-]*)\s*:?\s*$/);
      if (!text) key = null;
      else if (head && (!key || text.startsWith('@'))) {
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
  const first = srcChunks(srcLeads(fields))[0] || '';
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

function srcDoi(value) {
  return srcClean(value).replace(/^(?:https?:\/\/(?:dx\.)?doi\.org\/|doi:\s*)/i, '').toLowerCase();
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
    let stop = all.findIndex((text, index) => index > head && /^#{1,6}\s/.test(text));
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

function srcKeyFor(fields, taken) {
  return fields.key && /^[A-Za-z][\w:.-]*$/.test(fields.key) && !taken.has(fields.key) ? fields.key : sourceKey(fields, taken);
}

function srcPut(fields, extra) {
  const { entries: existing, index } = srcKnown();
  const same = srcMeet(index, srcSigns(fields));
  if (same) return { key: same, existed: true };
  const key = srcKeyFor(fields, srcTaken());
  const entry = sourceLines(key, fields);
  const replaced = srcDropExample(key, extra);
  if (!Object.keys(existing).length && !srcBlocks().some((block) => block.file)) srcEnsureList(extra);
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
  srcLabelNow(key, fields);
  return { key, existed: false, replaced };
}

function srcPutMany(list) {
  const made = [];
  let next = 0;
  while (next < list.length && !made.some((one) => !one.existed)) made.push(srcPut(list[next++]));
  if (next >= list.length) return made;
  const index = new Map(srcKnown().index);
  const taken = srcTaken();
  const added = [];
  list.slice(next).forEach((fields) => {
    const signs = srcSigns(fields);
    const same = srcMeet(index, signs);
    if (same) return made.push({ key: same, existed: true });
    const key = srcKeyFor(fields, taken);
    taken.add(key);
    signs.forEach((sign) => index.set(sign, { key, at: index.size }));
    added.push('', ...sourceLines(key, fields));
    srcLabelNow(key, fields);
    return made.push({ key, existed: false });
  });
  const block = srcWritten().pop();
  const all = lines();
  let at = block.close;
  while (at > block.open + 1 && !all[at - 1].trim()) at -= 1;
  if (added.length) srcInsert(at, added);
  return made;
}

function addSource(fields, extra) {
  const made = srcPut(fields, extra);
  if (made.existed) return made;
  if (typeof commitHistory === 'function') commitHistory();
  srcApply();
  if (srcHome()) srcSoon();
  return made;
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
  return SRC_ORG.test(text) || words[0] === 'The' || (words.length === 1 && text.length > 1 && text === text.toUpperCase() && text !== text.toLowerCase());
}

function srcOffice(text) {
  return /\b(?:of|for)\b/.test(text) && srcLooksOrg(text);
}

function srcChunks(text) {
  const held = [];
  const hidden = String(text || '').replace(/\{[^{}]*\}/g, (all) => `\u0000${held.push(all) - 1}\u0000`);
  let chunks = hidden.split(';');
  if (chunks.length < 2) {
    chunks = hidden.split(/,?\s+and\s+/).filter((chunk) => chunk.trim());
    const lone = (chunk) => !/[\s\u0000]/.test(chunk.trim()) && chunk !== chunk.toUpperCase();
    if (chunks.length > 1 && srcLooksOrg(hidden) && ((srcOffice(chunks[0]) && !srcLooksOrg(chunks[chunks.length - 1])) || (!hidden.includes(',') && chunks.some(lone)))) chunks = [hidden];
  }
  return chunks.map((chunk) => chunk.replace(/\u0000(\d+)\u0000/g, (all, at) => held[at]).trim()).filter(Boolean);
}

function srcSplitName(text) {
  const words = srcClean(text).split(' ').filter(Boolean);
  if (words.length < 2) return { first: '', last: words.join('') };
  const junior = words.length > 2 && SRC_JUNIOR.test(words[words.length - 1]) ? words.pop() : '';
  let at = words.length - 1;
  while (at > 1 && SRC_PARTICLES.has(words[at - 1].toLowerCase())) at -= 1;
  return { first: [words.slice(0, at).join(' '), junior].filter(Boolean).join(', '), last: words.slice(at).join(' ') };
}

function srcNaturalName(first, last) {
  const [given, ...junior] = first.split(/,\s*/);
  return [given, last, ...junior].filter(Boolean).join(' ');
}

function srcNamesIn(text) {
  const value = String(text || '').trim();
  if (!value) return [];
  return srcChunks(value).map((raw) => {
    if (/^\{.*\}$/.test(raw)) return { text: raw.slice(1, -1).trim(), org: true, first: '', last: raw.slice(1, -1).trim(), raw };
    if (/^org:/i.test(raw)) return { text: raw.slice(4).trim(), org: true, first: '', last: raw.slice(4).trim(), raw };
    if (raw.includes(',')) {
      const [family, given] = raw.split(/,(.*)/s).map((part) => (part || '').trim());
      if (srcOffice(family)) return { text: raw, org: true, first: '', last: raw, raw };
      return { text: srcNaturalName(given, family), org: false, first: given, last: family, raw };
    }
    const org = srcLooksOrg(raw);
    return { text: raw, org, ...(org ? { first: '', last: raw } : srcSplitName(raw)), raw };
  });
}

function srcNameOut(person) {
  const first = srcClean(person.first);
  const last = srcClean(person.last);
  if (!first && !last) return '';
  if (person.raw !== undefined) {
    const was = srcNamesIn(person.raw)[0];
    if (was && was.first === first && was.last === last && Boolean(was.org) === Boolean(person.org)) return person.raw;
  }
  if (person.org) return /[\s,;]/.test(last) ? `{${last}}` : last;
  if (first && last) return `${last}, ${first}`;
  const lone = first || last;
  if (!lone.includes(' ') || lone.includes(',')) return lone;
  if (srcLooksOrg(lone)) return `{${lone}}`;
  const split = srcSplitName(lone);
  return `${split.last}, ${split.first}`;
}

function srcNamesOut(people, original = '') {
  const out = people.map(srcNameOut).filter(Boolean);
  const before = srcNamesIn(original);
  if (before.length === out.length && out.every((value, index) => value === before[index].raw)) return original;
  return out.join('; ');
}

function srcNamesSplit(text) {
  const value = srcClean(text).replace(/\s*&\s*/g, ' and ').replace(/,\s+and\s+/g, ' and ');
  if (!value) return [];
  const pairs = [...value.matchAll(SRC_INITIALS)];
  if (pairs.length > 1) return pairs.map((pair) => ({ first: pair[2].trim(), last: pair[1].trim(), org: false }));
  const names = srcChunks(value).flatMap((chunk) => {
    const parts = chunk.split(',').map((part) => part.trim()).filter(Boolean);
    const particle = parts.length === 2 && SRC_PARTICLES.has(parts[0].split(' ')[0].toLowerCase());
    return parts.length > 1 && !particle && !srcOffice(chunk) && parts.every((part) => part.split(' ').length > 1) ? parts : [chunk.trim()];
  }).filter(Boolean);
  return names.flatMap((name) => srcNamesIn(name)).map(({ first, last, org }) => ({ first, last, org }));
}

function srcLeads(fields) {
  return srcClean(fields.author) || (srcType(fields.type) === 'chapter' ? '' : srcClean(fields.editor));
}

function srcLead(author) {
  const [first] = srcNamesIn(author);
  return first ? first.last || first.text : '';
}

function srcWho(author) {
  const names = srcNamesIn(author).map((person) => person.text);
  if (!names.length) return '';
  if (names.length === 1) return names[0];
  if (names.length === 2) return `${names[0]} and ${names[1]}`;
  return `${names[0]} and others`;
}

function srcShort(author) {
  const names = srcNamesIn(author).map((person) => person.last || person.text);
  if (names.length < 2) return names[0] || '';
  return names.length === 2 ? `${names[0]} and ${names[1]}` : `${names[0]} et al.`;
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
    while (end < body.length && body[end].trim() && (end === i || !/^\s*@[A-Za-z][\w:.-]*\s*:?\s*$/.test(body[end]))) end += 1;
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
  const was = srcFieldsOf(item);
  const shown = new Set(srcFormFor(want.type).map(([name]) => name));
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
    if (!slots[slot] && slot !== 'type' && srcType(was.type) === srcType(want.type) && !shown.has(slot)) {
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
    const old = field ? field.value : pair[2];
    if (slot === 'type' ? srcType(old) === srcType(next.value) : srcClean(old) === srcClean(next.value)) {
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

function srcInto(body, lines, slot) {
  const items = srcParse(body);
  let at = slot < items.length ? items[Math.max(0, slot)].from : body.length;
  while (slot >= items.length && at > 0 && !body[at - 1].trim()) at -= 1;
  const out = [...(at > 0 && body[at - 1].trim() ? [''] : []), ...lines, ...(at < body.length && body[at].trim() ? [''] : [])];
  body.splice(at, 0, ...out);
  return { at, count: out.length };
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

function srcGapsOf(key) {
  return (S.sourceGaps && S.sourceGaps[key]) || [];
}

function srcGapText(gaps) {
  const words = gaps.map((gap) => gap.label);
  const listed = words.length === 1 || / or /.test(words[words.length - 1]) ? words.join(', ') : `${words.slice(0, -1).join(', ')} or ${words[words.length - 1]}`;
  return `No ${listed}`;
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

function srcHome() {
  return Boolean(S.panel && S.panel.home);
}

function srcWritten() {
  return srcBlocks().filter((block) => !block.file);
}

function srcBook() {
  if (SRC.memo && SRC.memo.source === S.source && SRC.memo.known === S.sources && SRC.memo.gaps === S.sourceGaps) return SRC.memo;
  const all = lines();
  const rows = [];
  const seen = new Set();
  const uses = srcUses(all);
  srcWritten().forEach((block) => {
    srcParse(all.slice(block.open + 1, block.close)).forEach((item) => {
      if (seen.has(item.key)) return;
      seen.add(item.key);
      const fields = srcFieldsOf(item);
      rows.push({ key: item.key, linked: false, type: fields.type, uses: uses.get(item.key) || 0, gaps: srcGapsOf(item.key), link: srcViewLink(srcViewRaw(item)), ...srcFace(fields) });
    });
  });
  if (srcBlocks().some((block) => block.file)) {
    Object.keys(S.sources || {}).filter((key) => !seen.has(key)).forEach((key) => {
      const parts = String(S.sources[key] || key).match(/^(.*?)(?:\s+(\d{4}\w?))?$/);
      const sample = (S.citeForms || {})[key] || {};
      rows.push({ key, linked: true, type: 'book', uses: uses.get(key) || 0, gaps: [], link: sample.url || '', who: parts[1] || key, year: parts[2] || '', title: citeBare(sample.title || '') });
    });
  }
  const text = (row) => `${row.who}\n${row.year}\n${row.title}`.toLowerCase();
  rows.sort((a, b) => text(a).localeCompare(text(b)));
  SRC.memo = { source: S.source, known: S.sources, gaps: S.sourceGaps, rows, byKey: new Map(rows.map((row) => [row.key, row])) };
  return SRC.memo;
}

function srcRow(key) {
  return srcBook().byKey.get(key) || null;
}

function srcFace(fields) {
  const title = inlinePlain(fields.title) || '';
  const who = srcShort(srcLeads(fields));
  const where = inlinePlain(fields.container || fields.publisher || fields.school || '');
  return { who: who || title || 'Untitled', year: srcYear(fields), title: who ? title : where };
}

function srcName(key) {
  const row = srcRow(key);
  if (row) return `${row.who} ${row.year}`.trim();
  return String((S.sources && S.sources[key]) || key);
}

function srcPickFace(key) {
  const row = srcRow(key) || { who: String((S.sources && S.sources[key]) || key), year: '', title: '' };
  return h('span', { class: 'srcs-face-lines' }, h('span', { class: 'srcs-who' }, h('b', { text: row.who }), row.year ? ` ${row.year}` : ''), row.title ? h('span', { class: 'srcs-title', text: row.title }) : null);
}

function srcPickItems() {
  return srcBook().rows.map((row) => ({ key: row.key, label: `${row.who} ${row.year}`.trim(), words: `${row.who} ${row.year} ${row.title} ${row.key}`, face: () => srcPickFace(row.key) }));
}

function srcMatches(row, term) {
  const words = srcClean(term).toLowerCase().split(' ').filter(Boolean);
  const text = `${row.who} ${row.year} ${row.title}`.normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  return words.every((word) => text.includes(word.normalize('NFKD').replace(/[\u0300-\u036f]/g, '')));
}

function srcEsc(text) {
  return String(text).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function srcTextLines(all = lines()) {
  const skip = new Set();
  let fence = '';
  srcBlocks().forEach((block) => {
    for (let i = block.open; i <= block.close; i += 1) skip.add(i);
  });
  all.forEach((text, index) => {
    const mark = text.trim();
    if (!fence && /^(```|:::\s*(?:code|run)\b)/.test(mark)) fence = mark.startsWith('```') ? '```' : ':::';
    else if (fence && mark === fence) {
      skip.add(index);
      fence = '';
    }
    if (fence) skip.add(index);
  });
  return all.map((text, index) => ({ text, index })).filter((one) => !skip.has(one.index));
}

function srcUses(all = lines()) {
  const found = new Map();
  srcTextLines(all).forEach(({ text }) => {
    if (!text.includes('@')) return;
    for (const hit of text.matchAll(/(?:^|[\s[;(-])@([A-Za-z][\w:.-]*[\w])/g)) found.set(hit[1], (found.get(hit[1]) || 0) + 1);
  });
  return found;
}

function srcCount(uses) {
  return uses ? `Cited ${uses}\u00d7` : 'Not cited';
}

function srcPlaces(key) {
  const want = new RegExp(`(?:^|[\\s[;(-])@${srcEsc(key)}(?![\\w:.-]*\\w)`, 'g');
  const names = [];
  let count = 0;
  let section = '';
  srcTextLines().forEach(({ text, index }) => {
    const head = text.match(/^#{1,6}\s+(.+?)(?:\s*\{[^{}]*\})?\s*$/);
    if (head) section = inlinePlain(head[1]);
    if (!text.includes('@')) return;
    const hits = [...text.matchAll(want)].length;
    if (!hits) return;
    count += hits;
    const name = S.front && index < S.front[1] ? 'Cover page' : section || 'Beginning';
    if (!names.includes(name)) names.push(name);
  });
  return { count, names };
}

function srcApply(delay = 150) {
  if (typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor) srcPull();
  schedule(delay);
}

function srcPull() {
  if (S.source === FLOW.lastSource) return;
  const { header, before, after, blocks } = flowSplit(S.source);
  Object.assign(FLOW, { header, before, after });
  const { state } = FLOW.editor;
  const old = [];
  const words = (node) => flowNodeLines(node).join('\n').replace(/[ \t]+$/gm, '');
  state.doc.forEach((node, offset) => {
    const text = words(node);
    if (text) old.push({ node, offset, text });
  });
  const fresh = [];
  flowDocFrom(blocks).forEach((node) => {
    const text = words(node);
    if (text) fresh.push({ node, text });
  });
  let tr = state.tr;
  srcDiff(old, fresh).reverse().forEach(({ from, to, put }) => {
    const pairs = Math.min(to - from, put.length);
    const gone = old.slice(from + pairs, to);
    const more = put.slice(pairs).map((one) => one.node);
    if (gone.length) tr = tr.delete(gone[0].offset, gone[gone.length - 1].offset + gone[gone.length - 1].node.nodeSize);
    if (more.length) {
      const next = old[from + pairs];
      tr = tr.insert(next ? next.offset : state.doc.content.size, more);
    }
    for (let i = pairs - 1; i >= 0; i -= 1) {
      const { node, offset } = old[from + i];
      const next = put[i].node;
      if (node.type.name === 'figureBlock' && next.type.name === 'figureBlock') tr = tr.setNodeMarkup(offset, null, { ...node.attrs, src: next.attrs.src, kind: next.attrs.kind });
      else tr = srcSwap(tr, offset, node, next);
    }
  });
  if (tr.docChanged) flowAside(() => FLOW.editor.view.dispatch(tr));
  FLOW.moves = [];
  flowWriteOver(fresh.map((one) => one.node), flowChildren(FLOW.editor.state.doc, true));
  if (typeof flowPrintAll === 'function') flowPrintAll();
  FLOW.doc = FLOW.editor.state.doc;
  FLOW.map = flowAlignedMap(S.source);
  FLOW.lastSource = S.source;
  flowRenumber();
}

function srcSwap(tr, offset, node, next) {
  if (node.type !== next.type || !node.isTextblock) return tr.replaceWith(offset, offset + node.nodeSize, next);
  const start = node.content.findDiffStart(next.content);
  if (start === null) return tr.setNodeMarkup(offset, null, next.attrs);
  const end = node.content.findDiffEnd(next.content);
  const slip = Math.max(0, start - Math.min(end.a, end.b));
  tr = tr.replace(offset + 1 + start, offset + 1 + end.a + slip, next.slice(start, end.b + slip));
  return JSON.stringify(node.attrs) === JSON.stringify(next.attrs) ? tr : tr.setNodeMarkup(offset, null, next.attrs);
}

function srcDiff(old, fresh) {
  let head = 0;
  while (head < old.length && head < fresh.length && old[head].text === fresh[head].text) head += 1;
  let tail = 0;
  while (tail < old.length - head && tail < fresh.length - head && old[old.length - 1 - tail].text === fresh[fresh.length - 1 - tail].text) tail += 1;
  const a = old.slice(head, old.length - tail);
  const b = fresh.slice(head, fresh.length - tail);
  if (!a.length && !b.length) return [];
  if (!a.length || !b.length || a.length === b.length || a.length * b.length > 400000) return [{ from: head, to: head + a.length, put: b }];
  const best = Array.from({ length: a.length + 1 }, () => new Uint16Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i -= 1) for (let j = b.length - 1; j >= 0; j -= 1) best[i][j] = a[i].text === b[j].text ? best[i + 1][j + 1] + 1 : Math.max(best[i + 1][j], best[i][j + 1]);
  const out = [];
  let i = 0;
  let j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i].text === b[j].text) {
      i += 1;
      j += 1;
      continue;
    }
    const spot = { from: head + i, to: head + i, put: [] };
    while ((i < a.length || j < b.length) && !(i < a.length && j < b.length && a[i].text === b[j].text)) {
      if (j < b.length && (i >= a.length || best[i][j + 1] >= best[i + 1][j])) {
        spot.put.push(b[j]);
        j += 1;
      } else {
        spot.to += 1;
        i += 1;
      }
    }
    out.push(spot);
  }
  return out;
}

function srcUndoable(before, fallback = null) {
  const after = S.source;
  const path = S.path;
  return {
    label: 'Undo',
    run: () => {
      if (S.path !== path) return;
      if (S.source === after) {
        S.source = before;
        if (typeof commitHistory === 'function') commitHistory();
        srcApply();
      } else if (fallback) fallback();
      srcHomeSync();
    },
  };
}

function srcPeopleView(st, slot, label, changed, extra) {
  const people = st.people[slot];
  const lone = label === 'Channel';
  if (!people.length && !extra) people.push({ first: '', last: '', org: lone });
  const list = h('div', { class: 'srcf-plist' });
  const filled = (person) => Boolean(srcClean(person.first) || srcClean(person.last));
  const shift = (change) => {
    if (list.isConnected) srcResize(list, change, 260);
    else change();
  };
  const focusOn = (person, part = 'last') => {
    const node = [...list.children].find((one) => one.srcPerson === person);
    const input = node && (node.querySelector(`input[data-part="${part}"]`) || node.querySelector('input'));
    if (input) input.focus({ preventScroll: true });
  };
  const drop = (person, node) => {
    const at = people.indexOf(person);
    people.splice(at, 1);
    if (!people.length && !extra) people.push({ first: '', last: '', org: lone });
    shift(() => {
      node.remove();
      if (people.length && !list.children.length) list.append(row(people[0]));
      mark();
    });
    changed();
    focusOn(people[Math.max(0, at - 1)]);
  };
  const add = (org, at = people.length) => {
    const spare = people.findIndex((person) => !filled(person));
    if (spare >= 0) {
      const node = list.children[spare];
      people.splice(spare, 1);
      node.remove();
      at = Math.min(at, people.length);
    }
    const person = { first: '', last: '', org };
    people.splice(at, 0, person);
    const node = row(person);
    shift(() => {
      list.insertBefore(node, list.children[at] || null);
      mark();
    });
    srcAnimate(node, [{ opacity: 0, transform: 'translateY(-6px)' }, { opacity: 1, transform: 'none' }], { duration: 260 });
    focusOn(person, org ? 'last' : 'first');
    setTimeout(() => {
      const body = node.closest('.panel-body');
      const over = body ? node.getBoundingClientRect().bottom + 56 - body.getBoundingClientRect().bottom : 0;
      if (over > 0) glideScroll(body, body.scrollTop + scrollUnits(body, over));
    }, 280);
  };
  const mark = () => list.classList.toggle('lone', people.length === 1 && !extra);
  const row = (person) => {
    const node = h('div', { class: `srcf-person${person.org ? ' org' : ''}` });
    node.srcPerson = person;
    const input = (part, words) => {
      const box = h('input', { type: 'text', spellcheck: 'false', autocomplete: 'off', placeholder: words, 'aria-label': `${label}: ${words}`, 'data-name': slot, 'data-part': part });
      box.value = person[part] || '';
      box.addEventListener('input', () => {
        person[part] = box.value;
        changed();
      });
      box.addEventListener('paste', (event) => {
        const found = srcNamesSplit(event.clipboardData ? event.clipboardData.getData('text/plain') : '');
        if (filled(person) || !found.length || (found.length === 1 && (person.org || !found[0].first))) return;
        event.preventDefault();
        people.splice(people.indexOf(person), 1, ...found);
        shift(() => {
          list.replaceChildren(...people.map(row));
          mark();
        });
        changed();
        focusOn(found[found.length - 1]);
      });
      box.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && filled(person) && !event.isComposing) {
          event.preventDefault();
          event.stopPropagation();
          add(person.org, people.indexOf(person) + 1);
        } else if (event.key === 'Backspace' && !filled(person) && people.length > 1) {
          event.preventDefault();
          drop(person, node);
        }
      });
      return box;
    };
    if (person.org) node.append(input('last', lone ? 'Channel' : 'Organisation'));
    else node.append(input('first', 'First name'), input('last', 'Last name'));
    node.append(h('button', { type: 'button', class: 'round small quiet srcf-cut', tabindex: '-1', title: 'Remove', 'aria-label': 'Remove', html: icon('close', 13), onclick: () => drop(person, node) }));
    node.addEventListener('focusout', (event) => {
      if (person.org || srcClean(person.last) || !/\s/.test(srcClean(person.first)) || node.contains(event.relatedTarget)) return;
      Object.assign(person, srcSplitName(person.first));
      node.querySelector('[data-part="first"]').value = person.first;
      node.querySelector('[data-part="last"]').value = person.last;
      changed();
    });
    return node;
  };
  list.append(...people.map(row));
  mark();
  const plus = (words, org) => h('button', { type: 'button', class: 'pill quiet small srcf-more', 'data-org': org ? '1' : '0', html: `${icon('plus', 12)}<span>${words}</span>`, onclick: () => add(org) });
  return h('div', { class: 'srcf-f srcf-people', 'data-name': slot, style: '--span: 12' }, h('div', { class: 'srcf-top' }, h('label', { text: label }), h('span', { class: 'srcf-adds' }, plus('Person', false), plus('Organisation', true))), list);
}

function srcTypeRow(st, turn) {
  const usual = SRC_TYPES.some(([type]) => type === st.type);
  const seg = segmented(SRC_TYPES.map(([value, label]) => ({ value, label })), usual ? st.type : '', (value) => {
    other.classList.remove('on');
    other.setLabel('Other');
    turn(value);
  });
  const other = dropdown({
    choices: Object.entries(SRC_MORE).map(([value, label]) => ({ value, label, icon: srcIconOf(value) })),
    value: st.type,
    label: SRC_MORE[st.type] || 'Other',
    keep: true,
    className: `srcf-kind${usual ? '' : ' on'}`,
    now: () => st.type,
    onPick: (value) => {
      seg.querySelectorAll('button.on').forEach((button) => button.classList.remove('on'));
      seg.querySelector('.seg-thumb').style.width = '0px';
      other.classList.add('on');
      other.setLabel(SRC_MORE[value]);
      turn(value);
    },
  });
  seg.setAttribute('aria-label', 'Type');
  return h('div', { class: 'srcf-types' }, seg, other);
}

function srcFormView(start, { gaps = [], fresh = false, onChange = () => {}, onSubmit = () => {} } = {}) {
  const st = {
    type: srcType(start.type || 'website'),
    values: { ...start },
    orig: { ...start },
    people: { author: srcNamesIn(start.author), editor: srcNamesIn(start.editor), translator: srcNamesIn(start.translator) },
    gaps,
    more: false,
  };
  if (!st.values.date && start.year) st.values.date = start.year;
  if (srcDated(st.type) && !st.values.accessed) st.values.accessed = srcToday();
  const main = h('div', { class: 'srcf-fields' });
  const rest = h('div', { class: 'srcf-fields srcf-rest', hidden: 'hidden' });
  const more = h('button', { type: 'button', class: 'srcf-open', 'aria-expanded': 'false', html: `<span>More fields</span>${icon('chevron', 15)}` });
  const node = h('div', { class: 'srcf' });
  const read = () => {
    const out = { type: st.type };
    if (start.key) out.key = start.key;
    SRC_ORDER.forEach((slot) => {
      if (st.people[slot]) out[slot] = srcNamesOut(st.people[slot], st.orig[slot] || '');
      else out[slot] = st.values[slot] || '';
    });
    return out;
  };
  const lacks = () => {
    const now = read();
    const slots = new Set(st.gaps.filter((gap) => !gap.slots.some((slot) => srcClean(now[slot]))).map((gap) => gap.slots.find((slot) => node.querySelector(`.srcf-f[data-name="${slot}"]`))));
    node.querySelectorAll('.srcf-f').forEach((box) => box.classList.toggle('lack', slots.has(box.dataset.name)));
  };
  const changed = () => {
    lacks();
    onChange(read());
  };
  const field = ([slot, label, span = 12, extra = 0]) => {
    if (st.people[slot]) return srcPeopleView(st, slot, label, changed, extra);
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
      input = h('input', { type: slot === 'url' ? 'url' : 'text', spellcheck: slot === 'title' ? 'true' : 'false', autocomplete: 'off', 'aria-label': label });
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
    return h('div', { class: 'srcf-f', 'data-name': slot, style: `--span: ${span}` }, h('label', { text: label }), input);
  };
  const draw = () => {
    const wanted = new Set(st.gaps.flatMap((gap) => gap.slots));
    const all = srcFormFor(st.type);
    const hidden = all.filter((one) => one[3] && !(srcClean(st.orig[one[0]]) ? st.people[one[0]] : wanted.has(one[0])));
    main.replaceChildren(...all.filter((one) => !hidden.includes(one)).map(field));
    rest.replaceChildren(...hidden.map(field));
    more.hidden = !hidden.length;
    lacks();
  };
  more.addEventListener('click', () => {
    st.more = !st.more;
    more.setAttribute('aria-expanded', String(st.more));
    srcResize(node, () => (rest.hidden = !st.more), 260);
    if (st.more) srcRise([...rest.children], 24);
  });
  const focus = () => {
    const all = [...main.querySelectorAll('input')];
    const first = all.find((input) => !input.value) || all[0];
    if (first) first.focus({ preventScroll: true });
  };
  const turn = (value) => {
    if (value === st.type) return;
    st.type = value;
    if (srcDated(value) && !st.values.accessed) st.values.accessed = srcToday();
    srcResize(node, draw, 260);
    srcRise([...main.children], 14, 0.3);
    changed();
    if (fresh) {
      localStorage.setItem('studio.sourceType', value);
      focus();
    }
  };
  draw();
  node.append(fresh ? srcTypeRow(st, turn) : h('div', { class: 'srcf-type' }, h('label', { text: 'Type' }), dropdown({ choices: [...SRC_TYPES, ...Object.entries(SRC_MORE)].map(([value, label]) => ({ value, label, icon: srcIconOf(value) })), value: st.type, className: 'srcf-kind', onPick: turn })), main, more, rest);
  lacks();
  return {
    node,
    read,
    lack: (next) => {
      const shown = JSON.stringify(st.gaps) !== JSON.stringify(next);
      st.gaps = next;
      if (shown) lacks();
    },
    focus,
  };
}

function srcPrint(html = '') {
  const box = h('div', { class: 'srcs-print', hidden: 'hidden' });
  const font = typeof docFont === 'function' ? docFont() : '';
  if (font) box.style.fontFamily = font;
  let seq = 0;
  let timer = 0;
  const show = (next) => {
    if (box.innerHTML === next && box.hidden === !next) return;
    const was = !box.hidden;
    const host = box.closest('.srcs-page');
    const change = () => {
      box.innerHTML = next;
      box.hidden = !next;
    };
    if (host && host.isConnected) srcResize(host, change, 240);
    else change();
    if (next && box.isConnected) srcAnimate(box, was ? [{ opacity: 0.4 }, { opacity: 1 }] : [{ opacity: 0, transform: 'translateY(-4px)' }, { opacity: 1, transform: 'none' }], { duration: 240 });
  };
  const update = (fields) => {
    clearTimeout(timer);
    const mine = ++seq;
    if (!srcClean(fields.title)) {
      show('');
      return;
    }
    timer = setTimeout(async () => {
      const shown = await srcPreview(fields);
      if (mine === seq && shown && shown.reference) show(citeSafe(shown.reference));
    }, 140);
  };
  if (html) show(citeSafe(html));
  return { box, update };
}

function srcHomeShow(level, given = {}) {
  const root = $('#panel');
  const open = srcHome() && !root.hidden && !root.classList.contains('leaving');
  srcFlush();
  if (open && level === 'source' && SRC.level === level && SRC.key === given.key && SRC.form) {
    srcAgain();
    return;
  }
  SRC.keep = open;
  if (!open) {
    const busy = !root.hidden && !root.classList.contains('leaving') && root.childElementCount;
    SRC.back = (given.pending || given.back) && busy ? { nodes: [...root.childNodes], panel: S.panel, settings: S.settingsOpen, cover: S.coverOpen, wide: root.classList.contains('wide'), scroll: (root.querySelector('.panel-body') || {}).scrollTop || 0 } : null;
    if (!SRC.back && typeof closeSheet === 'function') closeSheet();
    S.settingsOpen = false;
    S.coverOpen = false;
    S.panel = SRC_HOME;
    SRC.find = '';
    SRC.scroll = 0;
    root.replaceChildren(h('div', { class: 'panel-head srcs-head' }), h('div', { class: 'panel-body srcs-view', 'data-rid': 'sources' }));
    root.classList.add('wide');
    reveal(root);
  }
  Object.assign(SRC, { level, key: given.key || '', draft: given.draft || null, pending: given.pending || null, paste: Boolean(given.paste), entered: null });
  srcSpotWatch();
  srcDraw(open ? 1 : 0);
}

function srcAgain() {
  const body = $('#panel .srcs-view');
  const print = body && body.querySelector('.srcs-page:not(.leaving) .srcs-print');
  if (!print) return;
  body.scrollTo({ top: 0, behavior: typeof motionCalm === 'function' && motionCalm() ? 'auto' : 'smooth' });
  if (SRC.nod) SRC.nod.cancel();
  SRC.nod = srcAnimate(print, [{ transform: 'none' }, { transform: 'scale(1.014)' }, { transform: 'none' }], { duration: 260 });
}

function srcGo(level, { key = '', draft = null, way = 1, fresh = '' } = {}) {
  srcFlush();
  srcLeft();
  if (level !== 'new') SRC.pending = null;
  Object.assign(SRC, { level, key, draft, paste: false, entered: null });
  srcDraw(way, fresh);
}

function srcLeft() {
  if (SRC.level !== 'source' || SRC.entered === null) return;
  const { key, entered } = SRC;
  const found = srcFind(key);
  if (!found || found.body.slice(found.item.from, found.item.to).join('\n') === entered.text) return;
  toast('Source saved', false, [srcUndoable(entered.source, () => srcEntryBack(key, entered.text.split('\n')))]);
}

function srcEntryBack(key, kept) {
  const found = srcFind(key);
  if (!found) return;
  const all = lines();
  all.splice(found.block.open + 1 + found.item.from, found.item.to - found.item.from, ...kept);
  S.source = all.join('\n');
  if (typeof commitHistory === 'function') commitHistory();
  srcApply();
}

function srcKeepDraft() {
  if (SRC.level !== 'new' || !SRC.form) return;
  const typed = SRC.form.read();
  SRC.kept = srcClean(typed.title) || srcClean(typed.author) ? typed : null;
}

function srcBack() {
  srcKeepDraft();
  if (SRC.back) {
    srcGiveBack();
    return;
  }
  const from = SRC.level === 'source' ? SRC.key : '';
  srcGo('list', { way: -1 });
  const card = from && document.querySelector(`#panel .srcs-card[data-key="${CSS.escape(from)}"] .srcs-face`);
  if (card && document.documentElement.classList.contains('kbd')) card.focus({ preventScroll: true });
}

function srcGiveBack() {
  srcFlush();
  srcLeft();
  SRC.entered = null;
  const { nodes, panel, settings, cover, wide, scroll } = SRC.back;
  const root = $('#panel');
  SRC.back = null;
  SRC.pending = null;
  SRC.form = null;
  S.panel = panel;
  S.settingsOpen = settings;
  S.coverOpen = cover;
  if (panel && panel.range && panel.range.uid && FLOW.map) {
    const entry = FLOW.map.find((item) => item && item.uid === panel.range.uid);
    if (!entry) {
      closePanel();
      return;
    }
    Object.assign(panel.range, { start: entry.start, end: entry.end });
  }
  root.replaceChildren(...nodes);
  root.classList.toggle('wide', wide);
  const body = root.querySelector('.panel-body');
  if (body) {
    body.scrollTop = scroll;
    srcAnimate(body, [{ opacity: 0, transform: 'translateX(-24px)' }, { opacity: 1, transform: 'none' }], { duration: 260 });
  }
}

function srcLeave() {
  if (!srcHome()) return;
  srcFlush();
  srcLeft();
  Object.assign(SRC, { pending: null, back: null, entered: null, form: null, level: 'list', key: '' });
}

function srcHead(page) {
  const list = SRC.level === 'list';
  const title = list ? 'Sources' : SRC.level === 'new' ? 'New source' : 'Source';
  const kids = [];
  if (!list) kids.push(h('button', { type: 'button', class: 'round srcs-back', title: 'Back', 'aria-label': 'Back', html: icon('arrowLeft', 17), onclick: srcBack }));
  kids.push(h('span', { class: 'srcs-name', text: title }));
  if (list && !page.empty) kids.push(h('button', { type: 'button', class: 'pill solid small srcs-add', html: `${icon('plus', 15)}<span>Add source</span>`, onclick: () => page.submit() }));
  if (SRC.level === 'new') kids.push(h('button', { type: 'button', class: 'pill solid small', 'data-save': '1', disabled: srcClean(page.read().title) ? null : 'disabled', html: `${icon('plus', 15)}<span>${SRC.pending ? 'Add and cite' : 'Add source'}</span>`, onclick: () => page.submit() }));
  if (SRC.level === 'source') kids.push(srcPressed(h('button', { type: 'button', class: 'pill solid small srcs-cite', html: `${icon('quote', 14)}<span>Cite</span>` }), () => srcCite(SRC.key)));
  if (SRC.level !== 'new') {
    const more = h('button', { type: 'button', class: 'round srcs-more', title: 'More', 'aria-label': 'More', html: icon('more', 17) });
    more.addEventListener('click', () => {
      if (openMenu && openMenu.button === more) return closeMenu();
      const items = list ? srcHomeMenu() : srcRowMenu(SRC.key);
      showMenu(more, items.map((item, at) => ({ ...item, value: String(at) })), '', (at) => items[Number(at)].run());
    });
    kids.push(more);
  }
  kids.push(h('button', { type: 'button', class: 'round', title: 'Close', 'aria-label': 'Close', html: icon('close', 16), onclick: () => deselect() }));
  return kids;
}

function srcPressed(button, run) {
  button.addEventListener('pointerdown', (event) => event.preventDefault());
  button.addEventListener('mousedown', (event) => event.preventDefault());
  button.addEventListener('click', (event) => {
    event.stopPropagation();
    run();
  });
  return button;
}

function srcHomeMenu() {
  const file = srcBlocks().find((block) => block.file);
  return [
    { label: 'Paste a list', icon: 'srcPaste', run: () => srcManyOpen() },
    file && { label: 'Change the linked file', icon: 'file', run: () => srcFilePick(file) },
    { label: 'Help', icon: 'info', run: () => helpOpen('How do I cite a source?') },
  ].filter(Boolean);
}

async function srcFilePick(block) {
  const [file] = (await chooseFiles({ accept: '.bib,.json,.txt', title: 'Choose a list of sources', action: 'Use', bytes: true })) || [];
  if (!file) return;
  const path = await upload(file);
  if (!path) return;
  const all = lines();
  const at = all.findIndex((text, index) => index > block.open && index < block.close && /^\s*(file|src)\s*:/i.test(text));
  if (at < 0) return;
  all[at] = `${all[at].split(':')[0]}: ${path}`;
  S.source = all.join('\n');
  if (typeof commitHistory === 'function') commitHistory();
  srcApply();
}

function srcRowMenu(key) {
  const row = srcRow(key);
  if (!row) return [];
  return [
    row.link && { label: 'Open link', icon: 'srcOpen', run: () => srcViewOpen(row.link) },
    { label: 'Copy reference', icon: 'copy', run: () => srcCopy(key) },
    !row.linked && { label: 'Remove', icon: 'trash', danger: true, run: () => srcRemove(key) },
  ].filter(Boolean);
}

async function srcCopy(key) {
  const found = srcFind(key);
  const shown = found ? await srcPreview(srcFieldsOf(found.item)) : null;
  const html = citeSafe((shown && shown.reference) || ((S.citeForms || {})[key] || {}).full || '');
  const text = citeBare(html);
  if (!text) return;
  try {
    if (typeof ClipboardItem === 'function' && navigator.clipboard.write) await navigator.clipboard.write([new ClipboardItem({ 'text/html': new Blob([html], { type: 'text/html' }), 'text/plain': new Blob([text], { type: 'text/plain' }) })]);
    else await navigator.clipboard.writeText(text);
    toast('Reference copied');
  } catch (error) {
    toast('Could not copy', true);
  }
}

function srcSteady() {
  const view = document.querySelector('#panel > .srcs-view');
  if (!view || document.documentElement.classList.contains('phone')) return;
  if (!view.querySelector(':scope > .srcs-page:not(.leaving) > .srcs-list.many') || view.scrollHeight <= view.clientHeight + 1) return;
  view.style.height = `${view.offsetHeight}px`;
  view.classList.add('steady');
}

function srcSteadySoon() {
  const view = document.querySelector('#panel > .srcs-view');
  clearTimeout(SRC.steady);
  if (!view) return;
  if (view.classList.contains('steady')) {
    view.classList.remove('steady');
    view.style.height = '';
  }
  SRC.steady = setTimeout(srcSteady, 460);
}

window.addEventListener('resize', srcSteadySoon);

function srcDraw(way = 0, fresh = '', quiet = false) {
  const root = $('#panel');
  const head = root.querySelector(':scope > .panel-head');
  const body = root.querySelector(':scope > .panel-body');
  if (!srcHome() || !head || !body) return;
  srcSteadySoon();
  if (typeof closeMenu === 'function') closeMenu();
  const old = body.querySelector(':scope > .srcs-page:not(.leaving)');
  const top = body.scrollTop;
  if (old && old.dataset.level === 'list') SRC.scroll = top;
  const page = SRC.level === 'list' ? srcListPage() : srcSourcePage();
  page.node.dataset.level = SRC.level;
  SRC.form = SRC.level === 'list' ? null : page;
  head.replaceChildren(...srcHead(page));
  if (!way || !old) body.replaceChildren(page.node);
  else {
    srcResize(body, () => {
      old.classList.add('leaving');
      old.inert = true;
      old.style.top = `${-top}px`;
      body.append(page.node);
    }, 280);
    body.scrollTop = 0;
    const gone = () => old.remove();
    srcAnimate(old, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: `translateX(${way * -36}px)` }], { duration: 90, easing: 'ease-in', fill: 'forwards' }).finished.then(gone, gone);
    srcAnimate(page.node, [{ opacity: 0, transform: `translateX(${way * 44}px)` }, { opacity: 1, transform: 'none' }], { duration: 290, delay: 90, fill: 'backwards' });
    srcAnimate(head.querySelector('.srcs-name'), [{ opacity: 0, transform: `translateX(${way * 12}px)` }, { opacity: 1, transform: 'none' }], { duration: 260 });
  }
  if (SRC.level === 'list') body.scrollTop = SRC.scroll;
  if (page.ready && !quiet) page.ready();
  if (fresh) srcLand(fresh, true);
}

function srcListPage() {
  const rows = srcBook().rows;
  const empty = !rows.length;
  const node = h('div', { class: `srcs-page srcs${empty ? ' srcs-none' : ''}` });
  const status = srcStatusLine();
  const paste = srcPasteBar({ onStatus: status.set, onFound: srcFoundOne });
  const submit = () => (srcClean(paste.input.value) ? paste.run(paste.input.value) : srcGo('new', { draft: SRC.kept }));
  if (empty) {
    const add = h('button', { type: 'button', class: 'pill solid srcs-start', html: `${icon('plus', 17)}<span>Add source</span>`, onclick: submit });
    node.append(typeof blankArt === 'function' ? blankArt('sources') : '', paste.bar, status.node, add);
    return { node, empty, submit, ready: () => paste.input.focus({ preventScroll: true }) };
  }
  const list = h('div', { class: 'srcs-list' });
  const none = h('div', { class: 'srcs-nothing', text: 'Nothing found', hidden: 'hidden' });
  node.append(paste.bar, status.node, line('Citation style', h('div', { class: 'field' }, dropdown({ choices: CITE_STYLES, value: srcStyle(), onPick: (value) => setCitationStyle(value), now: srcStyle }))));
  if (rows.length >= SRC_FIND_FROM) {
    const find = h('input', { type: 'text', role: 'searchbox', class: 'srcs-find', placeholder: 'Search', spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Search sources' });
    find.value = SRC.find;
    find.addEventListener('input', () => {
      SRC.find = find.value;
      srcListSync();
    });
    node.append(h('div', { class: 'srcs-findbox' }, h('span', { html: icon('search', 15) }), find));
  }
  list.append(...srcShown(rows).map(srcCard));
  list.classList.toggle('many', rows.length > SRC_MANY);
  node.append(list, none, h('div', { class: 'srcs-foot' }));
  srcFootPaint(node, rows);
  return { node, empty, submit };
}

function srcShown(rows) {
  return SRC.find && rows.length >= SRC_FIND_FROM ? rows.filter((row) => srcMatches(row, SRC.find)) : rows;
}

function srcFootPaint(page, rows) {
  const foot = page.querySelector('.srcs-foot');
  const list = srcListAt();
  const loose = rows.some((row) => !row.uses);
  const want = !list ? 'add' : loose || list.all ? `all${list.all ? 1 : 0}` : '';
  if (foot.dataset.want === want) return;
  foot.dataset.want = want;
  const kids = [];
  if (!list) kids.push(h('button', { type: 'button', class: 'pill soft srcs-listadd', html: `${icon('plus', 15)}<span>Add reference list to the page</span>`, onclick: srcListAdd }));
  else if (want) {
    const box = h('input', { type: 'checkbox', class: 'srcs-all' });
    box.checked = list.all;
    box.addEventListener('change', () => srcListAll(box.checked));
    kids.push(h('div', { class: 'line' }, h('label', { text: 'List uncited sources too' }), h('div', { class: 'field' }, box)));
  }
  const change = () => foot.replaceChildren(...kids);
  if (page.isConnected) srcResize(page, change, 240);
  else change();
}

function srcListAt() {
  const all = lines();
  const open = all.findIndex((text) => /^:::\s*bibliography\b/.test(text.trim()));
  if (open < 0) return null;
  let close = open + 1;
  while (close < all.length && all[close].trim() !== ':::') close += 1;
  const at = all.findIndex((text, index) => index > open && index < close && /^\s*all\s*:/i.test(text));
  return { open, close, at, all: at > 0 && /:\s*(yes|true|on|1)\s*$/i.test(all[at]) };
}

function srcListAll(on) {
  const list = srcListAt();
  if (!list || list.all === on) return;
  const all = lines();
  if (list.at > 0) all.splice(list.at, 1, ...(on ? ['all: yes'] : []));
  else if (on) all.splice(list.open + 1, 0, 'all: yes');
  S.source = all.join('\n');
  if (typeof commitHistory === 'function') commitHistory();
  srcApply();
}

function srcListAdd() {
  const before = S.source;
  srcEnsureList();
  if (typeof commitHistory === 'function') commitHistory();
  srcApply();
  srcHomeSync();
  toast('Reference list added', false, [srcUndoable(before)]);
}

function srcCard(row) {
  const face = h('div', { class: 'srcs-face', role: 'button', tabindex: '0' });
  const use = h('span', { class: 'srcs-use' });
  const cite = srcPressed(h('button', { type: 'button', class: 'pill solid small srcs-cite', html: '<span>Cite</span>' }), () => srcCite(row.key));
  const card = h('div', { class: 'srcs-card', 'data-key': row.key }, face, use, cite);
  if (row.linked) card.classList.add('linked');
  srcCardPaint(card, row, false);
  const open = () => (row.linked ? srcLinkedOpen(row.key) : srcGo('source', { key: row.key }));
  face.addEventListener('click', open);
  face.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      open();
    } else if (event.key === 'Delete' && !row.linked) {
      event.preventDefault();
      srcRemove(row.key);
    }
  });
  card.addEventListener('contextmenu', (event) => ctxOpen(event, srcRowMenu(row.key)));
  return card;
}

function srcCardPaint(card, row, moving = true) {
  const face = JSON.stringify([row.who, row.year, row.title, row.gaps.map((gap) => gap.label)]);
  if (card.dataset.face !== face) {
    card.dataset.face = face;
    const box = card.querySelector('.srcs-face');
    box.setAttribute('aria-label', `Open ${row.who} ${row.year}`.trim());
    const lack = row.gaps.length ? h('span', { class: 'srcs-lack', text: srcGapText(row.gaps) }) : null;
    box.replaceChildren(h('span', { class: 'srcs-who' }, h('b', { text: row.who }), row.year ? ` ${row.year}` : ''), h('span', { class: 'srcs-title', text: row.title || '\u00a0' }));
    if (lack) box.append(lack);
    if (moving) srcAnimate(box, [{ opacity: 0.35 }, { opacity: 1 }], { duration: 240 });
  }
  const use = card.querySelector('.srcs-use');
  const words = srcCount(row.uses);
  if (use.textContent === words) return;
  use.textContent = words;
  if (moving) srcAnimate(use, [{ opacity: 0, transform: 'translateY(5px)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: motionEase('spring') });
}

function srcLinkedOpen(key) {
  const row = srcRow(key);
  if (row && row.link) srcViewOpen(row.link);
}

function srcHomeSync() {
  if (!srcHome()) return;
  if (SRC.level === 'list') srcListSync();
  else if (SRC.level === 'source') srcSourceSync();
}

function srcSoon() {
  clearTimeout(SRC.soon);
  SRC.soon = setTimeout(srcHomeSync, 160);
}

function srcListSync(fresh = '') {
  const page = document.querySelector('#panel .srcs-page.srcs:not(.leaving)');
  if (!page) return;
  const rows = srcBook().rows;
  const finds = Boolean(page.querySelector('.srcs-find'));
  if (!rows.length !== page.classList.contains('srcs-none') || (rows.length && finds !== rows.length >= SRC_FIND_FROM)) {
    srcResize(page.parentElement, () => srcDraw(0, fresh, !$('#panel').contains(document.activeElement)), 300);
    return;
  }
  if (!rows.length) return;
  const list = page.querySelector('.srcs-list');
  const shown = srcShown(rows);
  const cards = [...list.querySelectorAll(':scope > .srcs-card:not(.leaving)')];
  const have = new Map(cards.map((card) => [card.dataset.key, card]));
  const want = shown.map((row) => row.key);
  const same = cards.length === want.length && cards.every((card, index) => card.dataset.key === want[index]);
  shown.forEach((row) => have.has(row.key) && srcCardPaint(have.get(row.key), row));
  page.querySelector('.srcs-nothing').hidden = shown.length > 0;
  srcFootPaint(page, rows);
  if (same) {
    if (fresh) srcLand(fresh, false);
    return;
  }
  srcSteadySoon();
  const view = page.parentElement;
  const [from, to] = [view.scrollTop - 400, view.scrollTop + view.clientHeight + 400];
  const near = (top) => top > from && top < to;
  const tops = new Map(cards.map((card) => [card, card.offsetTop]));
  const added = [];
  list.classList.toggle('many', rows.length > SRC_MANY);
  srcResize(list, () => {
    const wanted = new Set(want);
    cards.filter((card) => !wanted.has(card.dataset.key)).forEach((card) => {
      if (!near(tops.get(card))) return card.remove();
      card.style.top = `${tops.get(card)}px`;
      card.classList.add('leaving');
      const gone = () => card.remove();
      srcAnimate(card, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateX(24px)' }], { duration: 200, easing: 'ease-in', fill: 'forwards' }).finished.then(gone, gone);
    });
    const after = (node) => (node && !node.matches('.srcs-card:not(.leaving)') ? after(node.nextElementSibling) : node);
    let next = after(list.firstElementChild);
    shown.forEach((row) => {
      const card = have.get(row.key) || srcCard(row);
      if (!have.has(row.key)) added.push(card);
      if (card === next) next = after(card.nextElementSibling);
      else list.insertBefore(card, next);
    });
  }, 300);
  const slips = [...have.values()].filter((card) => card.isConnected && !card.classList.contains('leaving')).map((card) => [card, tops.get(card), card.offsetTop]);
  slips.forEach(([card, was, now]) => {
    if (was !== now && (near(was) || near(now))) srcAnimate(card, [{ transform: `translateY(${was - now}px)` }, { transform: 'none' }], { duration: 300 });
  });
  added.filter((card, index) => index < SRC_MANY).forEach((card) => srcAnimate(card, [{ opacity: 0, transform: fresh ? 'translateY(-26px) scale(0.96)' : 'none' }, { opacity: 1, transform: 'none' }], { duration: 320, easing: motionEase('spring') }));
  if (fresh) srcLand(fresh, false);
}

function srcLand(key, drop) {
  const card = document.querySelector(`#panel .srcs-page:not(.leaving) .srcs-card[data-key="${CSS.escape(key)}"]`);
  if (!card) return;
  if (drop) srcAnimate(card, [{ opacity: 0, transform: 'translateY(-26px) scale(0.96)' }, { opacity: 1, transform: 'none' }], { duration: 320, delay: 120, fill: 'backwards', easing: motionEase('spring') });
  srcFlash(card, 180);
}

function srcSourcePage() {
  const fresh = SRC.level === 'new';
  const found = fresh ? null : srcFind(SRC.key);
  const start = fresh ? SRC.draft || { type: localStorage.getItem('studio.sourceType') || 'website' } : found ? srcFieldsOf(found.item) : { type: 'book' };
  const node = h('div', { class: 'srcs-page srcs-one' });
  const sample = fresh ? null : citeSample(SRC.key);
  const print = srcPrint(sample ? sample.full : '');
  const { key } = SRC;
  const form = srcFormView(start, {
    fresh,
    gaps: fresh ? [] : srcGapsOf(SRC.key),
    onChange: (next) => {
      print.update(next);
      if (fresh) {
        const save = $('#panel [data-save]');
        if (save) save.disabled = !srcClean(next.title);
        return;
      }
      if (SRC.next && SRC.next.key !== key) srcFlush();
      SRC.next = { key, fields: next };
      clearTimeout(SRC.timer);
      SRC.timer = setTimeout(() => {
        srcFlush();
        saveShown();
      }, 600);
      saveShown();
    },
    onSubmit: () => fresh && page.submit(),
  });
  const page = {
    node,
    form,
    read: form.read,
    repaint: () => print.update(form.read()),
    submit: () => {
      const fields = form.read();
      if (!srcClean(fields.title)) {
        const title = node.querySelector('input[data-name="title"]');
        if (title) title.focus();
        return;
      }
      SRC.kept = null;
      srcAddOne(fields);
    },
  };
  if (fresh) {
    if (SRC.paste) {
      const status = srcStatusLine();
      const paste = srcPasteBar({ onStatus: status.set, onFound: srcFoundOne });
      node.append(paste.bar, status.node);
      page.paste = paste;
    }
    if (SRC.note) {
      node.append(h('div', { class: 'srcs-note', text: SRC.note }));
      SRC.note = '';
    }
    node.append(print.box, form.node);
    page.ready = () => (page.paste ? page.paste.input.focus({ preventScroll: true }) : form.focus());
    print.update(form.read());
    return page;
  }
  const used = h('div', { class: 'srcs-used' });
  node.append(print.box, used, form.node);
  if (!sample) print.update(form.read());
  if (found) {
    const text = found.body.slice(found.item.from, found.item.to).join('\n');
    SRC.seen = text;
    SRC.entered = { text, source: S.source };
    const info = () => {
      const now = form.read();
      return { url: srcViewLink(now), title: now.title || '', author: now.author || '', site: now.container || '', published: now.date || '' };
    };
    node.append(srcViewQuotes(SRC.key, info), h('div', { class: 'srcs-last' }, h('button', { type: 'button', class: 'pill soft small srcs-read', html: `${icon('srcBook', 15)}<span>Read</span>`, onclick: (event) => openSourcePeek(SRC.key, event.currentTarget) })));
  }
  srcUsedPaint(used, SRC.key);
  return page;
}

function srcUsedPaint(box, key) {
  const uses = srcPeekUses(key).filter((use) => use.kind !== 'think');
  const groups = new Map();
  uses.forEach((use) => groups.set(use.label, [...(groups.get(use.label) || []), use]));
  const sign = JSON.stringify([...groups].map(([label, all]) => [label, all.length]));
  if (box.dataset.sign === sign) return;
  box.dataset.sign = sign;
  box.replaceChildren(h('span', { class: 'srcs-used-word', text: uses.length ? 'Cited in' : 'Not cited' }));
  [...groups].forEach(([label, all]) => {
    let turn = 0;
    box.append(h('button', { type: 'button', class: 'pill soft small srcs-place', onclick: () => {
      const live = srcPeekUses(key).filter((use) => use.kind !== 'think' && use.label === label);
      if (live.length) srcShowUse(live[turn++ % live.length]);
    } }, h('span', { text: all.length > 1 ? `${label} ${all.length}\u00d7` : label })));
  });
}

function srcSourceSync() {
  const page = SRC.form;
  const found = srcFind(SRC.key);
  if (!found) {
    SRC.entered = null;
    srcGo('list', { way: -1 });
    return;
  }
  const text = found.body.slice(found.item.from, found.item.to).join('\n');
  if (text !== SRC.seen && !SRC.next) {
    const { entered } = SRC;
    const spots = () => [...document.querySelectorAll('#panel .srcs-page:not(.leaving) :is(input, textarea)')];
    const seat = (el) => `${(el.closest('[data-name]') || el).dataset.name || el.getAttribute('aria-label') || ''}|${el.dataset.part || ''}`;
    const held = spots().find((el) => el === document.activeElement);
    const mark = held && seat(held);
    const same = () => spots().filter((el) => seat(el) === mark);
    const nth = held ? same().indexOf(held) : -1;
    srcDraw(0, '', true);
    SRC.entered = entered;
    if (SRC.form) SRC.form.repaint();
    if (nth >= 0 && same()[nth]) same()[nth].focus({ preventScroll: true });
    return;
  }
  if (!page || !page.node.isConnected) return;
  if (!SRC.next) page.form.lack(srcGapsOf(SRC.key));
  srcUsedPaint(page.node.querySelector('.srcs-used'), SRC.key);
}

function srcFlush() {
  clearTimeout(SRC.timer);
  const next = SRC.next;
  SRC.next = null;
  if (!next || !srcClean(next.fields.title)) return;
  srcUpdateEntry(next.key, next.fields);
}

const SRC_PASTE_HINT = 'Paste a link, DOI, ISBN or title';

function srcPasteBar({ onFound, onStatus }) {
  const input = h('input', { type: 'text', class: 'srcs-query', spellcheck: 'false', autocomplete: 'off', placeholder: SRC_PASTE_HINT, 'aria-label': SRC_PASTE_HINT });
  const bar = h('div', { class: 'srcs-paste' }, h('span', { class: 'srcs-glass', html: icon('srcPaste', 16) }), input);
  let busy = false;
  const run = async (text) => {
    if (busy || !srcClean(text)) return;
    if (srcManyLike(text)) {
      input.value = '';
      srcManyOpen(text);
      return;
    }
    busy = true;
    bar.classList.add('busy');
    bar.setAttribute('aria-busy', 'true');
    onStatus('Looking up', { tone: 'busy' });
    const still = docStill();
    const answer = await srcFromPaste(text);
    busy = false;
    bar.classList.remove('busy');
    bar.removeAttribute('aria-busy');
    if (!still() || !bar.isConnected || !srcHome() || $('#panel').hidden) return;
    input.value = '';
    onStatus('');
    if (answer && answer.source) onFound(answer.source);
    else onFound(srcByHand(text), (answer && answer.error) || 'Nothing found');
  };
  input.addEventListener('paste', (event) => {
    const text = event.clipboardData ? event.clipboardData.getData('text/plain') : '';
    if (!text.trim()) return;
    event.preventDefault();
    input.value = srcClean(text);
    run(text);
  });
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.isComposing) {
      event.preventDefault();
      run(input.value);
    }
  });
  return { bar, input, run };
}

function srcFoundOne(found, trouble = '') {
  const fields = srcFound(found);
  const enough = !trouble && srcClean(fields.title) && (srcClean(fields.author) || srcClean(fields.url) || srcClean(fields.doi) || srcClean(fields.date));
  if (enough) {
    srcAddOne(fields);
    return;
  }
  const { pending, paste } = SRC;
  SRC.note = trouble ? `${trouble}. Fill in the rest here.` : '';
  srcFlush();
  Object.assign(SRC, { level: 'new', key: '', draft: fields, pending, paste: paste && Boolean(pending), entered: null });
  srcDraw(1);
}

function srcAddOne(fields) {
  const { pending } = SRC;
  const before = S.source;
  const { key, existed, replaced } = addSource(fields);
  SRC.entered = null;
  SRC.pending = null;
  if (pending) {
    const spare = SRC.back;
    if (spare) srcGiveBack();
    else if (SRC.keep) srcGo('list', { way: -1, fresh: key });
    else closePanel();
    const label = flowCiteLabel(`[@${key}]`, flowCiteParse(`[@${key}]`));
    pending(key, { cite: `[@${key}]`, label, fields: srcEngineFields(fields) });
    toast(existed ? 'Already in your sources' : `Source added and cited`);
    return key;
  }
  if (SRC.level === 'list') srcListSync(key);
  else srcGo('list', { way: -1, fresh: key });
  toast(existed ? 'Already in your sources' : replaced ? 'Source added. The example source is gone.' : 'Source added', false, existed ? [] : [srcUndoable(before, () => srcDrop([key]))]);
  return key;
}

function srcDrop(keys) {
  keys.forEach((key) => {
    const found = srcFind(key);
    if (!found) return;
    const { block, body, item } = found;
    let { from, to } = item;
    if (to < body.length && !body[to].trim()) to += 1;
    else if (from > 0 && !body[from - 1].trim()) from -= 1;
    const all = lines();
    all.splice(block.open + 1 + from, to - from);
    S.source = all.join('\n');
    srcShift(block.open + 1 + from, -(to - from));
    if (S.sources && S.sources[key]) {
      S.sources = { ...S.sources };
      delete S.sources[key];
    }
  });
  if (typeof commitHistory === 'function') commitHistory();
  srcApply();
}

function srcSpotWatch() {
  const editor = typeof FLOW !== 'undefined' ? FLOW.editor : null;
  if (!editor || editor.srcWatched) return;
  editor.srcWatched = true;
  const note = () => {
    const { selection } = editor.state;
    if (!(selection instanceof TT.TextSelection) || !selection.$to.parent.inlineContent || !editor.view.hasFocus()) return;
    SRC.spot = selection.to;
    SRC.spotPath = S.path;
  };
  editor.on('transaction', ({ transaction }) => {
    if (SRC.spot !== null && transaction.docChanged) SRC.spot = transaction.mapping.map(SRC.spot);
    if (transaction.selectionSet) note();
  });
  editor.on('update', () => srcHome() && srcSoon());
  editor.on('focus', note);
  note();
}

function srcSpot() {
  if (SRC.spot === null || SRC.spotPath !== S.path) return null;
  const { doc } = FLOW.editor.state;
  if (SRC.spot < 1 || SRC.spot > doc.content.size || !doc.resolve(SRC.spot).parent.inlineContent) return null;
  return SRC.spot;
}

function srcBeside(key) {
  const picked = window.getSelection();
  if (!picked.rangeCount) return null;
  const { startContainer: node, startOffset: at } = picked.getRangeAt(0);
  const text = node.nodeType === 3;
  const before = text ? (node.data.slice(0, at).trim() ? null : node.previousSibling) : node.childNodes[at - 1];
  const after = text ? (node.data.slice(at).trim() ? null : node.nextSibling) : node.childNodes[at];
  return [before, after].find((el) => el && el.matches && el.matches('.chip.cite') && (flowCiteParse(el.dataset.src) || { items: [] }).items.some((item) => item.key === key)) || null;
}

function srcCite(key) {
  srcFlush();
  if (srcEditing() && S.edit) {
    const parts = citeStart('body', key);
    const src = flowCiteSource(parts);
    if (typeof restoreSelection === 'function') restoreSelection();
    const twin = srcBeside(key);
    if (twin) {
      twin.classList.add('speek-flash');
      setTimeout(() => twin.classList.remove('speek-flash'), 1600);
      return;
    }
    insertInlineChip('cite', src, flowCiteLabel(src, parts));
    return;
  }
  if (typeof FLOW === 'undefined' || !FLOW.editor) return;
  if (!FLOW.on) flowShow(true);
  const spot = srcSpot();
  if (spot === null) {
    toast('Click in your text where the citation goes');
    return;
  }
  const phone = document.documentElement.classList.contains('phone');
  if (phone) closePanel();
  flowCiteFlash(flowPutCite(spot, spot, key));
  if (!phone) srcHomeSync();
}

function srcUncite(all, key, name) {
  const mine = new RegExp(`^-?@${srcEsc(key)}(?![\\w:.-]*\\w)`);
  const bare = new RegExp(`(^|[\\s[;(-])@${srcEsc(key)}(?![\\w:.-]*\\w)(?: ?\\[[^\\]]*\\])?`, 'g');
  const wanted = new Set(srcTextLines(all).map((one) => one.index));
  const changes = [];
  const out = [];
  all.forEach((text, index) => {
    if (!wanted.has(index) || !text.includes(`@${key}`)) {
      out.push(text);
      return;
    }
    let next = text.replace(/( ?)\[([^[\]]*@[^[\]]*)\](\{[^{}]*\})?/g, (whole, lead, inner, tail = '') => {
      const items = inner.split(';').map((item) => item.trim());
      const kept = items.filter((item) => !mine.test(item));
      if (kept.length === items.length) return whole;
      if (kept.length) return `${lead}[${kept.join('; ')}]${tail}`;
      return /\bsentence\b/.test(tail) ? `${lead}${name}` : '';
    });
    next = next.replace(bare, (whole, lead) => `${lead}${name}`);
    if (next === text) {
      out.push(text);
      return;
    }
    if (!/^\s/.test(text)) next = next.trimStart();
    if (/^\s*[\w-]+\s*:\s*$/.test(next)) {
      changes.push([text, null]);
      return;
    }
    changes.push([text, next]);
    out.push(next);
  });
  return { all: out, changes };
}

function srcRemove(key) {
  srcFlush();
  const { count, names: places } = srcPlaces(key);
  if (!count) {
    srcTakeOut(key);
    return;
  }
  const names = places.map((name) => ({ Beginning: 'the beginning', 'Cover page': 'the cover page' })[name] || name);
  const shown = names.length > 3 ? `${names.slice(0, 2).join(', ')} and ${names.length - 2} more sections` : names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}` : names[0];
  srcAsk({
    title: `Remove ${srcName(key)}?`,
    text: `It is cited ${count === 1 ? 'once' : `${count} times`}, in ${shown}. ${count === 1 ? 'That citation goes' : 'Those citations go'} too.`,
    yes: 'Remove',
    run: () => srcTakeOut(key),
  });
}

function srcTakeOut(key) {
  const found = srcFind(key);
  if (!found) return;
  const before = S.source;
  const kept = found.body.slice(found.item.from, found.item.to);
  const slot = srcParse(found.body).findIndex((one) => one.key === key);
  const who = srcShort(srcLeads(srcFieldsOf(found.item))) || inlinePlain(srcFieldsOf(found.item).title);
  const { all, changes } = srcUncite(lines(), key, who);
  S.source = all.join('\n');
  srcDrop([key]);
  if (srcHome() && SRC.level === 'source') {
    SRC.entered = null;
    srcGo('list', { way: -1 });
  } else srcHomeSync();
  toast('Source removed', false, [srcUndoable(before, () => srcPutBack(key, kept, slot, changes))]);
}

function srcPutBack(key, kept, slot, changes) {
  if (srcFind(key)) return;
  const all = lines();
  changes.forEach(([was, now]) => {
    const at = now === null ? -1 : all.indexOf(now);
    if (at >= 0) all[at] = was;
  });
  S.source = all.join('\n');
  const block = srcWritten().pop();
  if (!block) {
    addSource({ ...srcFieldsOf(srcParse(kept)[0]), key });
    return;
  }
  const body = all.slice(block.open + 1, block.close);
  srcInto(body, kept, slot);
  all.splice(block.open + 1, block.close - block.open - 1, ...body);
  S.source = all.join('\n');
  if (typeof commitHistory === 'function') commitHistory();
  srcApply();
}

function srcSheet(name, label, ...kids) {
  if (typeof closeMenu === 'function') closeMenu();
  const box = h('div', { class: `src-box ${name}`, role: 'dialog', 'aria-modal': 'true', 'aria-label': label }, ...kids);
  const root = h('div', { class: 'src-back' }, box);
  const close = () => {
    if (root.classList.contains('leaving')) return;
    focusReturn(root);
    root.classList.add('leaving');
    srcAnimate(root, [{ opacity: 1 }, { opacity: 0 }], { duration: 180, easing: 'ease-in', fill: 'forwards' });
    const gone = () => root.remove();
    srcAnimate(box, [{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateY(8px) scale(0.97)' }], { duration: 180, easing: 'ease-in', fill: 'forwards' }).finished.then(gone, gone);
  };
  root.addEventListener('mousedown', (event) => event.target === root && close());
  root.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key !== 'Escape' || (typeof openMenu !== 'undefined' && openMenu)) return;
    event.preventDefault();
    close();
  });
  focusKeep(root);
  document.body.append(root);
  return { root, box, close };
}

function srcAsk({ title, text, yes, run }) {
  const no = h('button', { type: 'button', class: 'pill ghost', text: 'Cancel', onclick: () => sheet.close() });
  const go = h('button', { type: 'button', class: 'pill solid danger src-yes', text: yes, onclick: () => {
    sheet.close();
    run();
  } });
  const sheet = srcSheet('src-ask', title, h('div', { class: 'src-title', text: title }), h('p', { class: 'src-words', text }), h('div', { class: 'src-foot' }, no, go));
  go.focus({ preventScroll: true });
  return sheet;
}

function openSourceLookup(options = {}) {
  if (!S.name) return;
  let pending = typeof options.onInsert === 'function' ? options.onInsert : null;
  if (!pending && srcEditing()) {
    pending = (key, info) => {
      if (typeof restoreSelection === 'function') restoreSelection();
      insertInlineChip('cite', info.cite, info.label);
    };
  }
  const draft = options.author ? { type: localStorage.getItem('studio.sourceType') || 'website', author: srcClean(options.author) } : SRC.kept || null;
  srcHomeShow('new', { draft, pending, paste: true });
}

function openSource(key, { back = false } = {}) {
  if (typeof modeSet === 'function' && document.documentElement.classList.contains('think-mode')) modeSet('write');
  if (srcFind(key)) srcHomeShow('source', { key, back });
  else srcHomeShow('list');
}

function openSourcesPanel() {
  if (srcHome() && !$('#panel').hidden) {
    closePanel();
    return;
  }
  srcHomeShow('list');
}

function srcFind(key) {
  const all = lines();
  for (const block of srcWritten()) {
    const body = all.slice(block.open + 1, block.close);
    const item = srcParse(body).find((entry) => entry.key === key);
    if (item) return { block, body, item };
  }
  return null;
}

function srcLabelNow(key, fields) {
  const who = srcShort(srcLeads(fields)) || inlinePlain(fields.title).split(/\s+/).slice(0, 3).join(' ') || key;
  S.sources = { ...(S.sources || {}), [key]: `${who} ${srcYear(fields)}`.trim() };
}

function srcUpdateEntry(key, fields) {
  const found = srcFind(key);
  if (!found) return false;
  const { block, body, item } = found;
  const written = srcEntryWrite(body, item, fields);
  const old = body.slice(item.from, item.to);
  SRC.seen = written.join('\n');
  if (written.length === old.length && written.every((text, index) => text === old[index])) return false;
  const all = lines();
  const at = block.open + 1 + item.from;
  all.splice(at, item.to - item.from, ...written);
  S.source = all.join('\n');
  srcShift(at + 1, written.length - old.length);
  if (typeof commitHistory === 'function') commitHistory();
  srcLabelNow(key, fields);
  srcApply();
  return true;
}

const SRC_INITIALS = /([^\s,&;][^,&;]*?),\s*((?:[A-Z]\.\s?-?)+)/g;

const SRC_CITED = /^(.+?),?\s*\((\d{4})[a-z]?(?:,[^)]*)?\)[.,:]?\s+(.+)$/;

const SRC_QUOTED = /^(?:(.+?)[.,]\s+)?["\u201c](.+?)[.,?!]?["\u201d][.,]?\s*(.*)$/;

const SRC_PLAIN = /^([^.,]+,[^.]+?(?:\s[A-Z])?)\.\s+([^.]+?)\.\s+(.*?)(\d{4})\.?$/;

const SRC_JOURNAL = /^(.+?),?\s*(?:vol\.?\s*)?(\d+)\s*(?:\((\d[^)]*)\)|,\s*no\.?\s*(\d+))?\s*(?:,\s*(?:[A-Z][a-z.]*\s*)?\d{4})?\s*[,:]\s*(?:pp?\.\s*)?(\d+\s*[-\u2013]\s*\d+|\d+)\.?$/i;

const SRC_LEADS = /^((?:[A-Z]\.[\s-]?)+[A-Z][\w'\u2019-]+(?:(?:,? and |, )(?:[A-Z]\.[\s-]?)+[A-Z][\w'\u2019-]+)*),\s+([^.]+?)\.\s+(.*?)(\d{4})\.?$/;

const SRC_LINKED = /https?:\/\/[^\s<>"']+/;

const SRC_DOI = /\b10\.\d{4,9}\/[^\s"<>]+/;

const SRC_BIB_TYPES = { book: 'book', booklet: 'book', manual: 'report', article: 'article', inbook: 'chapter', incollection: 'chapter', inproceedings: 'chapter', conference: 'chapter', phdthesis: 'thesis', mastersthesis: 'thesis', thesis: 'thesis', techreport: 'report', report: 'report', online: 'website', electronic: 'website', www: 'website', webpage: 'website', misc: 'website', video: 'video', movie: 'video', image: 'image', artwork: 'image', dataset: 'dataset', newspaper: 'newspaper' };

const SRC_RIS_TYPES = { BOOK: 'book', EBOOK: 'book', JOUR: 'article', JFULL: 'article', MGZN: 'article', CHAP: 'chapter', ECHAP: 'chapter', CPAPER: 'chapter', CONF: 'chapter', NEWS: 'newspaper', RPRT: 'report', GOVDOC: 'report', THES: 'thesis', ELEC: 'website', WEB: 'website', BLOG: 'website', VIDEO: 'video', MPCT: 'video', DATA: 'dataset', FIGURE: 'image', ART: 'image' };

const SRC_ACCENTS = { '`': '\u0300', "'": '\u0301', '^': '\u0302', '~': '\u0303', '"': '\u0308', '=': '\u0304', '.': '\u0307', u: '\u0306', v: '\u030c', H: '\u030b', c: '\u0327', k: '\u0328', r: '\u030a' };

const SRC_LETTERS = { ss: '\u00df', o: '\u00f8', O: '\u00d8', l: '\u0142', L: '\u0141', ae: '\u00e6', AE: '\u00c6', oe: '\u0153', OE: '\u0152', aa: '\u00e5', AA: '\u00c5', i: 'i', j: 'j' };

function srcTexPlain(text) {
  return String(text || '')
    .replace(/\\([`'^~"=.])\s*\{?\\?([A-Za-z])\}?/g, (all, mark, letter) => `${letter}${SRC_ACCENTS[mark]}`)
    .replace(/\\([uvHckr])(?:\s+|\s*\{)([A-Za-z])\}?/g, (all, mark, letter) => `${letter}${SRC_ACCENTS[mark]}`)
    .replace(/\\(ss|ae|AE|oe|OE|aa|AA|o|O|l|L|i|j)\b\s*(?:\{\})?/g, (all, name) => SRC_LETTERS[name])
    .replace(/\\(?:emph|textit|textbf|textsc|url|href)\s*/g, '')
    .replace(/\\([&%$#_{}])/g, '$1')
    .replace(/---?/g, '\u2013')
    .replace(/~/g, ' ')
    .replace(/[{}]/g, '')
    .normalize('NFC')
    .replace(/\s+/g, ' ')
    .trim();
}

function srcBibFields(body) {
  const out = {};
  let at = 0;
  while (at < body.length) {
    const name = /([A-Za-z][\w-]*)\s*=\s*/g;
    name.lastIndex = at;
    const hit = name.exec(body);
    if (!hit) break;
    at = name.lastIndex;
    let value = '';
    if (body[at] === '{' || body[at] === '"') {
      const quoted = body[at] === '"';
      let depth = quoted ? 0 : 1;
      let end = at + 1;
      while (end < body.length) {
        const ch = body[end];
        if (ch === '\\') end += 1;
        else if (ch === '{') depth += 1;
        else if (ch === '}') {
          depth -= 1;
          if (!quoted && !depth) break;
        } else if (quoted && ch === '"' && !depth) break;
        end += 1;
      }
      value = body.slice(at + 1, end);
      at = end + 1;
    } else {
      const bare = body.slice(at).match(/^[^,\n]*/)[0];
      value = bare.trim();
      at += bare.length;
    }
    out[hit[1].toLowerCase()] = value.trim();
  }
  return out;
}

function srcBibNames(value) {
  const chunks = [];
  let depth = 0;
  let piece = '';
  String(value || '').split(/(\s+and\s+|[{}])/i).forEach((part) => {
    if (part === '{') depth += 1;
    if (part === '}') depth -= 1;
    if (!depth && /^\s+and\s+$/i.test(part)) {
      chunks.push(piece);
      piece = '';
    } else piece += part;
  });
  chunks.push(piece);
  return chunks.map((chunk) => chunk.trim()).filter((chunk) => chunk && !/^others$/i.test(chunk)).map((chunk) => {
    if (/^\{.*\}$/.test(chunk)) return srcNameOut({ last: srcTexPlain(chunk), org: true });
    const [one] = srcNamesIn(srcTexPlain(chunk));
    return one ? srcNameOut({ first: one.first, last: one.last, org: one.org }) : '';
  }).filter(Boolean).join('; ');
}

function srcReadBib(text, rest = []) {
  const out = [];
  let past = 0;
  const head = /@([A-Za-z]+)\s*[{(]\s*([^,\s{}()]*)\s*,/g;
  let hit;
  while ((hit = head.exec(text))) {
    const from = head.lastIndex;
    let depth = 1;
    let end = from;
    while (end < text.length && depth) {
      if (text[end] === '\\') end += 1;
      else if (text[end] === '{') depth += 1;
      else if (text[end] === '}') depth -= 1;
      end += 1;
    }
    head.lastIndex = end;
    rest.push(text.slice(past, hit.index));
    past = end;
    if (/^(comment|string|preamble)$/i.test(hit[1])) continue;
    const raw = srcBibFields(text.slice(from, end - 1));
    const plain = (...names) => srcTexPlain(raw[names.find((name) => raw[name])] || '');
    const link = (plain('url') || (plain('howpublished').match(SRC_LINKED) || [''])[0]).replace(/\s/g, '');
    let type = SRC_BIB_TYPES[hit[1].toLowerCase()] || 'book';
    if (type === 'website' && !link && raw.publisher) type = 'book';
    const fields = {
      type,
      key: hit[2],
      author: srcBibNames(raw.author || raw.organization || raw.organisation),
      editor: srcBibNames(raw.editor),
      translator: srcBibNames(raw.translator),
      date: srcReadDate(plain('date') || plain('year')),
      title: [plain('title'), plain('subtitle')].filter(Boolean).join(': '),
      container: plain('journal', 'journaltitle', 'booktitle', 'website', 'maintitle'),
      publisher: plain('publisher', 'institution'),
      school: plain('school', 'institution'),
      degree: /master/i.test(hit[1]) ? 'Master' : type === 'thesis' ? 'PhD' : '',
      city: plain('address', 'location'),
      edition: plain('edition'),
      volume: plain('volume'),
      issue: plain('number', 'issue'),
      pages: plain('pages').replace(/\s*\u2013\s*/g, '-'),
      doi: plain('doi').replace(/^https?:\/\/(dx\.)?doi\.org\//i, ''),
      url: link,
      accessed: srcReadDate(plain('urldate')),
    };
    out.push(srcReadDone(fields, text.slice(hit.index, end)));
  }
  rest.push(text.slice(past));
  return out;
}

function srcReadDate(text) {
  const value = String(text || '').replace(/\//g, '-').replace(/-+$/, '');
  const full = value.match(/^(\d{4})-(\d{1,2})-(\d{1,2})/);
  if (full) return `${full[1]}-${full[2].padStart(2, '0')}-${full[3].padStart(2, '0')}`;
  return (value.match(/\d{4}/) || [''])[0];
}

function srcReadRis(text) {
  return text.split(/^ER\s{1,2}-.*$/m).map((chunk) => {
    const rows = [...chunk.matchAll(/^([A-Z][A-Z0-9])\s{1,2}-[ \t]*(.*)$/gm)].map((row) => [row[1], srcClean(row[2])]);
    if (!rows.length) return null;
    const all = (...names) => rows.filter(([name, value]) => names.includes(name) && value).map(([, value]) => value);
    const one = (...names) => names.map((name) => all(name)[0]).find(Boolean) || '';
    const type = SRC_RIS_TYPES[one('TY')] || 'book';
    const people = (...names) => all(...names).map((name) => srcNameOut(srcNamesIn(name)[0] || {})).filter(Boolean).join('; ');
    return srcReadDone({
      type,
      author: people('AU', 'A1'),
      editor: people('ED', 'A2'),
      translator: people('A4'),
      date: srcReadDate(one('DA') || one('PY', 'Y1')) || srcReadDate(one('PY', 'Y1')),
      title: one('TI', 'T1'),
      container: one('T2', 'JO', 'JF', 'BT', 'JA'),
      publisher: one('PB'),
      school: one('PB'),
      degree: type === 'thesis' ? one('M3') || 'PhD' : '',
      city: one('CY', 'PP'),
      edition: one('ET'),
      volume: one('VL'),
      issue: one('IS'),
      pages: [one('SP'), one('EP')].filter(Boolean).join('-'),
      doi: one('DO').replace(/^https?:\/\/(dx\.)?doi\.org\//i, ''),
      url: one('UR', 'L1', 'LK'),
      accessed: srcReadDate(one('Y2')),
    }, chunk);
  }).filter(Boolean);
}

function srcReadDone(given, raw) {
  const fields = {};
  Object.entries(given).forEach(([name, value]) => {
    if (srcClean(value)) fields[name] = srcClean(value);
  });
  if (!srcDated(fields.type) && fields.date) fields.date = fields.date.slice(0, 4);
  const known = srcClean(fields.title) && (fields.author || fields.editor || fields.date || fields.url || fields.doi);
  return known ? { fields, raw } : { raw: srcClean(raw).slice(0, 160) };
}

function srcReadPeople(text) {
  const names = srcNamesSplit(String(text || '').replace(/,?\s*\bet al\.?/i, '').replace(/\s*\(eds?\.\)/i, '').replace(/[.,\s]+$/, (end) => (/^\./.test(end) && /\b[A-Z]\.$/.test(text.trim()) ? '.' : '')));
  return names.map(srcNameOut).filter(Boolean).join('; ').replace(/(\s[A-Z])(?=;|$)/g, '$1.');
}

function srcReadLine(raw) {
  const text = srcClean(raw).replace(/^(?:\[\d+\]|\(?\d{1,3}[.)]|[\u2022\u00b7*\u2013-])\s+/, '');
  const link = (text.match(SRC_LINKED) || [''])[0].replace(/[.,;)]+$/, '');
  const doi = ((text.match(SRC_DOI) || [''])[0]).replace(/[.,;)]+$/, '');
  if (text && !text.replace(link || doi || '\n', '').replace(/^doi:?\s*/i, '').trim()) return { find: text, raw: text };
  const url = doi && link.includes(doi) ? '' : link;
  const bare = text
    .replace(SRC_LINKED, '')
    .replace(/\bdoi:?\s*10\.\S+/i, '')
    .replace(/\b(?:Available (?:at|from)|Retrieved (?:\w+ \d+, \d{4}, )?from|Accessed)\b.*$/i, '')
    .replace(/[\s.,:]+$/, '');
  const base = { doi, url, accessed: url ? srcToday() : '' };
  const place = (rest, date) => {
    const words = srcClean(rest).replace(/^(?:in:?\s+)?/i, '').replace(/^[\s.,]+|[\s.,]+$/g, '');
    const run = words.replace(new RegExp(`,\\s*(?:[A-Z][a-z.]*\\s*)?${date || '\n'}$`), '').match(SRC_JOURNAL);
    if (run) return { type: 'article', container: run[1].replace(/[\s,]+$/, ''), volume: run[2], issue: run[3] || run[4] || '', pages: run[5].replace(/\s/g, '') };
    const where = words.replace(new RegExp(`[,\\s(]*${date || '\n'}\\)?[.,]?$`), '').trim();
    if (url) return { type: 'website', container: where };
    const city = where.match(/^([A-Z][\w .-]+?):\s+(.+)$/);
    return city ? { type: 'book', city: city[1], publisher: city[2] } : { type: 'book', publisher: where };
  };
  const dated = bare.match(SRC_CITED);
  if (dated) {
    const cut = dated[3].match(/^((?:["\u201c].+?["\u201d])|.+?(?:[?!]|(?<![A-Z])\.))(?:\s+(.*))?$/);
    const title = (cut ? cut[1] : dated[3]).replace(/^["\u201c]|["\u201d]$/g, '').replace(/[.\s]+$/, '');
    return srcReadDone({ ...base, author: srcReadPeople(dated[1]), date: dated[2], title, ...place(cut ? cut[2] || '' : '', dated[2]) }, raw);
  }
  const quoted = bare.match(SRC_QUOTED);
  if (quoted) {
    const year = (quoted[3].match(/\b(?:1[5-9]|20)\d{2}\b(?!.*\b(?:1[5-9]|20)\d{2}\b)/) || [''])[0];
    return srcReadDone({ ...base, author: srcReadPeople(quoted[1]), date: year, title: quoted[2], ...place(quoted[3], year) }, raw);
  }
  const plain = bare.match(SRC_LEADS) || bare.match(SRC_PLAIN);
  if (plain) return srcReadDone({ ...base, author: srcReadPeople(plain[1]), date: plain[4], title: plain[2], ...place(plain[3], plain[4]) }, raw);
  return srcReadDone({ ...base, type: url ? 'website' : 'book', title: url || doi ? bare : '' }, raw);
}

function srcReadMany(text) {
  const value = String(text || '').replace(/\r\n?/g, '\n').trim();
  if (!value) return [];
  const out = [];
  const left = value.replace(/^TY\s{1,2}-[\s\S]*?(?:^ER\s{1,2}-.*$|$(?![\s\S]))/gm, (chunk) => {
    out.push(...srcReadRis(chunk));
    return '\n';
  });
  const rest = [];
  const books = srcReadBib(left, rest);
  out.push(...books);
  const words = rest.join('\n\n').replace(books.length ? /^\s*(?:%.*|[})]\s*)$/gm : /^\n+/, '');
  return [...out, ...words.split(/\n\s*\n/).flatMap(srcReadRows).map((part) => part.trim()).filter(Boolean).map(srcReadLine)];
}

function srcReadRows(part) {
  const rows = part.split('\n').filter((row) => row.trim());
  const tells = (row) => /\b\d{4}\b|https?:|\b10\.\d{4,}/.test(row);
  if (rows.filter(tells).length < 2) return rows.length > 1 && rows.some(tells) ? [rows.join(' ')] : rows;
  const out = [];
  rows.forEach((row, index) => {
    const before = rows[index - 1] || '';
    const open = !/[.)/\]]\s*$|(?:https?:\/|\b10\.\d{4,})\S*\s*$/.test(before);
    const goes = index && (/^\s|^[a-z]/.test(row) || (open && !(tells(row) && tells(before))));
    if (goes && out.length) out[out.length - 1] += ` ${row.trim()}`;
    else out.push(row);
  });
  return out;
}

function srcManyLike(text) {
  const value = String(text || '').trim();
  if (/@[A-Za-z]+\s*[{(]\s*[^,\s{}()]*\s*,/.test(value) || /^TY\s{1,2}-/m.test(value)) return true;
  const rows = value.split(/\n/).filter((row) => row.trim());
  return rows.length > 1 && rows.filter((row) => row.trim().length > 12 && /\b\d{4}\b|https?:|\b10\.\d{4,}/.test(row)).length > 1;
}

function srcTwin(fields) {
  return srcMeet(srcKnown().index, [...srcSigns(fields), ...srcTitleSign(fields)]);
}

function srcManyOpen(text = '') {
  const area = h('textarea', { class: 'src-many-text', rows: '6', spellcheck: 'false', placeholder: 'Paste your references here', 'aria-label': 'References' });
  const list = h('div', { class: 'src-many-list', hidden: 'hidden' });
  const add = h('button', { type: 'button', class: 'pill solid small', disabled: 'disabled', 'data-add': '1', text: 'Add' });
  const state = { items: [], turn: 0, timer: 0 };
  const sheet = srcSheet('src-many', 'Paste a list', h('div', { class: 'src-head' }, h('div', { class: 'src-title', text: 'Paste a list' }), add, h('button', { type: 'button', class: 'round src-close', title: 'Close', 'aria-label': 'Close', html: icon('close', 16), onclick: () => sheet.close() })), h('div', { class: 'src-many-body' }, area, list));
  const good = () => state.items.filter((item) => item.fields && !item.twin);
  const row = (item) => {
    if (item.find) return h('div', { class: 'src-many-row wait' }, h('span', { class: 'srcs-face-lines' }, h('span', { class: 'srcs-who', text: 'Looking up' }), h('span', { class: 'srcs-title', text: item.raw })));
    if (!item.fields) return h('div', { class: 'src-many-row bad' }, h('span', { class: 'srcs-face-lines' }, h('span', { class: 'srcs-title', text: item.raw })), h('span', { class: 'srcs-use', text: 'Not understood' }));
    const face = srcFace(item.fields);
    return h('div', { class: `src-many-row${item.twin ? ' twin' : ''}` }, h('span', { class: 'srcs-face-lines' }, h('span', { class: 'srcs-who' }, h('b', { text: face.who }), face.year ? ` ${face.year}` : ''), h('span', { class: 'srcs-title', text: face.title || ' ' })), h('span', { class: 'srcs-use', text: item.twin ? 'Already added' : SRC_MORE[item.fields.type] || (SRC_TYPES.find(([type]) => type === item.fields.type) || ['', 'Book'])[1] }));
  };
  const paint = () => {
    const count = good().length;
    add.disabled = !count || state.items.some((item) => item.find);
    add.textContent = count ? `Add ${count} ${count === 1 ? 'source' : 'sources'}` : 'Add';
    const had = list.children.length;
    srcResize(sheet.box, () => {
      list.hidden = !state.items.length;
      list.replaceChildren(...state.items.map(row));
    }, 260);
    srcRise([...list.children].slice(had, had + 12), 24);
  };
  const read = () => {
    const turn = ++state.turn;
    const seen = new Set();
    state.items = srcReadMany(area.value).slice(0, 300);
    state.items.forEach((item) => {
      if (!item.fields) return;
      const sign = `${srcWord(item.fields.title)}${srcYear(item.fields)}`;
      item.twin = seen.has(sign) || Boolean(srcTwin(item.fields));
      seen.add(sign);
    });
    paint();
    srcManyFind(state, () => turn === state.turn && sheet.root.isConnected, paint);
  };
  area.addEventListener('input', () => {
    clearTimeout(state.timer);
    state.timer = setTimeout(read, 220);
  });
  add.addEventListener('click', () => {
    const picked = good().map((item) => item.fields);
    if (!picked.length) return;
    sheet.close();
    srcAddMany(picked);
  });
  area.value = text;
  if (text) read();
  area.focus({ preventScroll: true });
}

async function srcManyFind(state, live, paint) {
  for (const item of state.items.filter((one) => one.find)) {
    const answer = await srcFromPaste(item.find);
    if (!live()) return;
    delete item.find;
    if (answer && answer.source && srcClean(answer.source.title)) {
      item.fields = srcFound(answer.source);
      item.twin = Boolean(srcTwin(item.fields));
    }
    paint();
  }
}

function srcAddMany(list) {
  const before = S.source;
  const keys = srcPutMany(list).filter((one) => !one.existed).map((one) => one.key);
  if (typeof commitHistory === 'function') commitHistory();
  srcApply();
  if (srcHome() && SRC.level !== 'list') srcGo('list', { way: -1 });
  else srcListSync();
  keys.slice(0, SRC_LAND).forEach((key, index) => setTimeout(() => srcLand(key, false), index * 40));
  toast(`${keys.length} ${keys.length === 1 ? 'source' : 'sources'} added`, false, [srcUndoable(before, () => srcDrop(keys))]);
}

const PEEK = { root: null, back: null, key: '', seq: 0, from: null, url: '', uses: null, board: null };

const SRC_VIEW_EASE = 'cubic-bezier(0.22, 1, 0.36, 1)';

function srcPeekUses(key) {
  const out = [];
  if (typeof FLOW !== 'undefined' && FLOW.editor) {
    const want = new RegExp(`(?:^|[\\s[;(-])@${srcEsc(key)}(?![\\w:.-]*\\w)`, 'g');
    let section = '';
    FLOW.editor.state.doc.descendants((node, pos) => {
      if (node.type.name === 'heading') section = node.textContent.trim();
      const text = node.type.name === 'chip' || (node.type.name === 'figureBlock' && !['sources', 'code', 'run'].includes(node.attrs.kind)) ? String(node.attrs.src || '') : '';
      if (text.includes('@')) [...text.matchAll(want)].forEach(() => out.push({ kind: 'text', pos, label: section || 'Beginning' }));
      return true;
    });
    if (S.front) srcTextLines().filter(({ text, index }) => index < S.front[1] && text.includes('@')).forEach(({ text }) => [...text.matchAll(want)].forEach(() => out.push({ kind: 'cover', label: 'Cover page' })));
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

function srcShowUse(use) {
  const calm = typeof motionCalm === 'function' && motionCalm();
  const scroll = $('#scroll');
  if (use.kind === 'cover') {
    scroll.scrollTo({ top: 0, behavior: calm ? 'auto' : 'smooth' });
    return;
  }
  const { view } = FLOW.editor;
  const top = view.coordsAtPos(use.pos).top;
  scroll.scrollTo({ top: scroll.scrollTop + top - scroll.getBoundingClientRect().top - 220, behavior: calm ? 'auto' : 'smooth' });
  const dom = view.nodeDOM(use.pos);
  if (!dom || !dom.classList) return;
  dom.classList.remove('speek-flash');
  void dom.offsetWidth;
  dom.classList.add('speek-flash');
  setTimeout(() => dom.classList.remove('speek-flash'), 1600);
}

function srcPeekGo(use) {
  closeSourcePeek();
  if (use.kind !== 'think') {
    if (typeof modeSet === 'function' && document.documentElement.classList.contains('think-mode')) modeSet('write');
    setTimeout(() => srcShowUse(use), 320);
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
  const still = docStill();
  const { path } = S;
  const saved = path ? await api('/api/source_quote', { path, ref: `@${key}`, text: quote, ...extra }).catch(() => null) : null;
  const node = { id: thinkMakeId(), kind: 'quote', text: quote, ref: `@${key}`, x: 0, y: 0, parent: null };
  if (!still()) return false;
  if (saved && saved.id) node.capture = saved.id;
  if (THINK.board && THINK.path === S.path) {
    thinkPush();
    THINK.board.nodes.push(node);
    THINK.board.inbox.unshift(node.id);
    thinkChanged();
  } else {
    const reply = await api('/api/board', { path }).catch(() => null);
    if (!reply || !reply.board) return false;
    reply.board.nodes.push(node);
    reply.board.inbox.unshift(node.id);
    if (still()) PEEK.board = reply.board;
    await fetch('/api/board_save', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ path, board: reply.board }) }).catch(() => null);
  }
  if (!still()) return false;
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

function srcViewText(tag, cls, text, n = 0, runs = null, tex = false) {
  const el = h(tag, cls ? { class: cls } : {});
  if (runs && runs.length) srcViewInline(el, runs, tex);
  else if (tex) el.append(srcViewTex(text));
  else el.textContent = text;
  if (n) el.dataset.n = String(n);
  return el;
}

const SRC_MATH_TAGS = new Set('math mi mn mo ms mtext mrow msup msub msubsup mfrac msqrt mroot mover munder munderover mtable mtr mtd mspace mstyle semantics mpadded mphantom menclose mfenced mmultiscripts mprescripts none'.split(' '));
const SRC_MATH_ATTRS = new Set('display mathvariant stretchy fence separator lspace rspace accent accentunder linethickness columnalign displaystyle scriptlevel notation open close separators largeop movablelimits symmetric width height depth form'.split(' '));

function srcViewMath(node) {
  if (typeof node === 'string') return document.createTextNode(node);
  if (!Array.isArray(node) || !SRC_MATH_TAGS.has(node[0])) return document.createTextNode('');
  const [tag, attrs, ...kids] = node;
  const el = document.createElementNS('http://www.w3.org/1998/Math/MathML', tag);
  Object.entries(attrs && typeof attrs === 'object' ? attrs : {}).forEach(([key, value]) => {
    if (SRC_MATH_ATTRS.has(key)) el.setAttribute(key, String(value));
  });
  kids.forEach((kid) => el.append(srcViewMath(kid)));
  return el;
}

function srcViewTex(text) {
  const out = document.createDocumentFragment();
  const found = /\\\(([\s\S]+?)\\\)|\\\[([\s\S]+?)\\\]|\$\$([\s\S]+?)\$\$/g;
  let at = 0;
  let hit;
  while ((hit = found.exec(text))) {
    if (hit.index > at) out.append(text.slice(at, hit.index));
    const span = h('span', { class: 'sview-tex' });
    try {
      katex.render(hit[1] || hit[2] || hit[3], span, { displayMode: !hit[1], throwOnError: false, output: 'htmlAndMathml' });
    } catch (error) {
      span.textContent = hit[0];
    }
    out.append(span);
    at = found.lastIndex;
  }
  if (at < text.length) out.append(text.slice(at));
  return out;
}

function srcViewInline(el, runs, tex = false) {
  runs.forEach((run) => {
    if (run.m) {
      el.append(srcViewMath(run.m));
      return;
    }
    let node = tex && typeof katex !== 'undefined' ? srcViewTex(String(run.x || '')) : document.createTextNode(String(run.x || ''));
    if (run.c) node = h('code', {}, node);
    if (run.s) node = h(run.s === 'sub' ? 'sub' : 'sup', {}, node);
    if (run.i) node = h('em', {}, node);
    if (run.b) node = h('strong', {}, node);
    if (typeof run.a === 'string' && /^https?:\/\//i.test(run.a)) {
      const link = h('a', { class: 'sview-a', href: run.a, title: run.a, rel: 'noopener noreferrer' }, node);
      link.addEventListener('click', (event) => {
        event.preventDefault();
        const chosen = window.getSelection();
        if (chosen && !chosen.isCollapsed && link.contains(chosen.anchorNode)) return;
        srcViewOpen(run.a);
      });
      node = link;
    }
    el.append(node);
  });
}

function srcViewFigure(src, caption = '', alt = '', cls = 'sview-fig', width = 0) {
  const img = h('img', { alt, decoding: 'async', referrerpolicy: 'no-referrer' });
  if (width > 0) img.style.maxWidth = `min(100%, ${width}px)`;
  const fig = h('figure', { class: `${cls} loading` }, img, caption ? srcViewText('figcaption', '', caption) : null);
  img.addEventListener('load', () => {
    if (img.naturalWidth < 40) fig.remove();
    else fig.classList.remove('loading');
  });
  img.addEventListener('error', () => fig.remove());
  img.src = src;
  return fig;
}

function srcViewTable(block, tex) {
  const rows = (block.rows || []).map((row) =>
    h(
      'tr',
      {},
      ...row.map((cell) => {
        const el = srcViewText(cell.h ? 'th' : 'td', 'sview-p sview-cell', String(cell.x || ''), 0, cell.r, tex);
        if (cell.cs > 1) el.colSpan = Math.min(cell.cs, 40);
        if (cell.rs > 1) el.rowSpan = Math.min(cell.rs, 40);
        return el;
      }),
    ),
  );
  const table = h('table', {}, block.caption ? h('caption', { text: block.caption }) : null, h('tbody', {}, ...rows));
  return h('div', { class: 'sview-table' }, table);
}

function srcViewBlocks(blocks, tex = false) {
  const out = [];
  let lists = [];
  let n = 0;
  (blocks || []).forEach((block) => {
    if (block.t !== 'li') lists = [];
    if (block.t === 'h') out.push(srcViewText(block.level <= 2 ? 'h2' : 'h3', 'sview-h', block.text, 0, null, tex));
    else if (block.t === 'p' || block.t === 'q') {
      n += 1;
      out.push(srcViewText(block.t === 'q' ? 'blockquote' : 'p', 'sview-p', block.text, n, block.r, tex));
    } else if (block.t === 'pre') out.push(srcViewText('pre', 'sview-pre', block.text));
    else if (block.t === 'li') {
      const level = Math.max(0, Math.min(4, block.lv | 0));
      const kind = block.o ? 'ol' : 'ul';
      lists = lists.slice(0, level + 1);
      for (let depth = 0; depth <= level; depth += 1) {
        const want = depth === level ? kind : null;
        if (lists[depth] && (!want || lists[depth].tagName.toLowerCase() === want)) continue;
        const list = h(want || 'ul', { class: 'sview-list' });
        if (depth === 0) out.push(list);
        else {
          const parent = lists[depth - 1];
          let holder = parent.lastElementChild;
          if (!holder) {
            holder = h('li', { class: 'sview-li-empty' });
            parent.append(holder);
          }
          holder.append(list);
        }
        lists[depth] = list;
        lists = lists.slice(0, depth + 1);
      }
      n += 1;
      lists[level].append(srcViewText('li', 'sview-p', block.text, n, block.r, tex));
    } else if (block.t === 'table' && Array.isArray(block.rows)) out.push(srcViewTable(block, tex));
    else if (block.t === 'img' && block.src) out.push(srcViewFigure(block.src, block.caption || '', block.alt || '', 'sview-fig', block.w | 0));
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
      srcAnimate(pill, [{ opacity: 0, transform: 'translateY(8px) scale(0.9)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: motionEase('spring') });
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
      const row = h('button', { type: 'button', class: 'list-row sview-use', html: `${icon(use.kind === 'think' ? 'tkThink' : 'page', 15)}<span></span>`, onclick: () => srcPeekGo(use) });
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
  srcAnimate(list, [{ opacity: 0, transform: 'translateY(-8px) scale(0.96)' }, { opacity: 1, transform: 'none' }], { duration: 280, easing: motionEase('spring') });
  srcRise([...list.children], 40);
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
  const quotes = document.querySelector(`#panel .sview-quotes[data-key="${CSS.escape(PEEK.key)}"]`);
  if (quotes) quotes.refill();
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

function srcQuoteCite(key, text, locator = '') {
  if (typeof FLOW === 'undefined' || !FLOW.editor || typeof flowCiteSource !== 'function') return false;
  const body = srcViewNorm(text).replace(/^["“”‘’']+|["“”‘’']+$/g, '');
  if (!body) return false;
  closeSourcePeek();
  const run = () => {
    const editor = FLOW.editor;
    const { state } = editor;
    const { schema } = state;
    const parts = citeStart('body', key);
    citeFormSet(parts, 'brackets');
    parts.items[0].page = String(locator || '').trim();
    const src = flowCiteSource(parts);
    const chip = schema.nodes.chip.create({ kind: 'cite', src, label: flowCiteLabel(src, parts) });
    let tr;
    let spot;
    if (body.split(' ').length >= 40) {
      const { $from } = state.selection;
      const after = $from.depth ? $from.after(1) : state.selection.from;
      const node = schema.nodes.blockquote.create(null, schema.nodes.paragraph.create(null, [schema.text(`${body} `), chip]));
      tr = state.tr.insert(after, node);
      spot = after;
      tr.setSelection(TT.TextSelection.near(tr.doc.resolve(Math.min(after + node.nodeSize, tr.doc.content.size))));
    } else {
      const { from, to } = state.selection;
      const before = state.doc.textBetween(Math.max(0, from - 1), from, '\n', '\ufffc');
      const lead = before && !/[\s(\[\n]/.test(before) ? ' ' : '';
      const words = `${lead}“${body}” `;
      tr = state.tr.replaceWith(from, to, [schema.text(words), chip]);
      spot = from + lead.length;
      tr.setSelection(TT.TextSelection.create(tr.doc, from + words.length + 1));
    }
    editor.view.dispatch(tr.scrollIntoView());
    editor.view.focus();
    const dom = editor.view.domAtPos(spot + 1);
    const el = dom && dom.node && (dom.node.nodeType === 1 ? dom.node : dom.node.parentElement);
    if (el && el.closest) {
      const host = el.closest('blockquote, p') || el;
      host.classList.add('speek-flash');
      setTimeout(() => host.classList.remove('speek-flash'), 1600);
    }
  };
  if (document.documentElement.classList.contains('think-mode') && typeof modeSet === 'function') Promise.resolve(modeSet('write')).then(() => setTimeout(run, 80));
  else setTimeout(run, 60);
  return true;
}

function srcViewQuotes(key, info) {
  const ref = `@${key}`;
  const box = h('section', { class: 'sview-quotes', 'data-key': key });
  const list = h('div', { class: 'sview-qlist' });
  const add = h('button', { type: 'button', class: 'pill soft small sview-qadd', html: `${icon('plus', 14)}<span>Add quote</span>` });
  box.append(h('div', { class: 'sview-qhead' }, h('h2', { class: 'sview-qtitle', text: 'Quotes' }), add), list);
  const locText = (locator) => {
    const text = String(locator || '').trim();
    if (/^\d[\d\s\-–]*$/.test(text)) return `${/[-–]/.test(text) ? 'pp.' : 'p.'} ${text.replace(/\s*[-–]+\s*/g, '–')}`;
    return typeof citeLocator === 'function' ? citeLocator(text) : text;
  };
  const card = (item) => {
    const cite = h('button', { type: 'button', class: 'pill solid small sview-qcite', html: `${icon('quote', 13)}<span>Cite</span>` });
    cite.addEventListener('click', () => srcQuoteCite(key, item.text, item.locator || (item.page ? String(item.page) : '')));
    const loc = locText(item.locator || (item.page ? String(item.page) : ''));
    return h('figure', { class: 'sview-q', 'data-id': item.id || '' }, h('blockquote', { text: item.text }), h('figcaption', {}, h('span', { class: 'sview-qloc', text: loc }), cite));
  };
  let shown = new Set();
  const fill = async (fresh = '') => {
    const kept = ((await api('/api/evidence', { path: S.path }).catch(() => null)) || {}).items || [];
    if (!box.isConnected && fresh) return;
    const mine = kept.filter((item) => item.kind === 'quote' && item.ref === ref && srcViewNorm(item.text));
    const cards = mine.map(card);
    list.replaceChildren(...cards);
    box.classList.toggle('empty', !mine.length);
    const born = cards.filter((el, index) => !shown.has(mine[index].id) && (fresh ? mine[index].id === fresh : false));
    born.forEach((el) => {
      const height = el.offsetHeight;
      el.style.overflow = 'hidden';
      srcAnimate(el, [{ height: '0px', opacity: 0, transform: 'translateY(-6px)' }, { height: `${height}px`, opacity: 1, transform: 'none' }], { duration: 380 }).finished.then(() => (el.style.overflow = ''), () => {});
    });
    shown = new Set(mine.map((item) => item.id));
  };
  let form = null;
  const close = () => {
    if (!form) return;
    const old = form;
    form = null;
    add.hidden = false;
    srcResize(box, () => old.remove(), 260);
  };
  const open = () => {
    if (form) {
      form.querySelector('textarea').focus();
      return;
    }
    const area = h('textarea', { class: 'sview-qtext', rows: '3', placeholder: 'Passage', spellcheck: 'true', 'aria-label': 'Passage' });
    const page = h('input', { type: 'text', class: 'sview-qpage', placeholder: '12', spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Page' });
    const save = h('button', { type: 'button', class: 'pill solid small', html: `<span>Add</span>` });
    const cancel = h('button', { type: 'button', class: 'pill quiet small', html: `<span>Cancel</span>` });
    const submit = async () => {
      const text = srcViewNorm(area.value);
      if (!text) {
        area.focus();
        return;
      }
      save.classList.add('busy');
      const before = new Set(shown);
      const done = await srcPeekQuote(key, text, { ...info(), locator: page.value.trim() });
      save.classList.remove('busy');
      if (!done) return;
      close();
      const kept = ((await api('/api/evidence', { path: S.path }).catch(() => null)) || {}).items || [];
      const made = kept.filter((item) => item.kind === 'quote' && item.ref === ref && !before.has(item.id)).pop();
      fill(made ? made.id : '');
    };
    save.addEventListener('click', submit);
    cancel.addEventListener('click', close);
    [area, page].forEach((input) =>
      input.addEventListener('keydown', (event) => {
        if (event.key === 'Escape') {
          event.preventDefault();
          event.stopPropagation();
          close();
        } else if (event.key === 'Enter' && (input === page || event.ctrlKey || event.metaKey) && !event.isComposing) {
          event.preventDefault();
          submit();
        }
      }),
    );
    form = h('div', { class: 'sview-qform' }, area, h('div', { class: 'sview-qfoot' }, h('label', { class: 'sview-qpagebox' }, h('span', { text: 'Page' }), page), cancel, save));
    add.hidden = true;
    srcResize(box, () => list.before(form), 300);
    srcAnimate(form, [{ opacity: 0, transform: 'translateY(-4px)' }, { opacity: 1, transform: 'none' }], { duration: 300 });
    area.focus({ preventScroll: true });
    setTimeout(() => form && form.scrollIntoView({ block: 'nearest', behavior: typeof motionCalm === 'function' && motionCalm() ? 'auto' : 'smooth' }), 120);
  };
  add.addEventListener('click', open);
  box.classList.add('empty');
  box.refill = () => fill();
  if (S.path) fill();
  return box;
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
  const sheet = h('section', { class: 'sview', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'Source', tabindex: '-1', 'data-key': key });
  const change = h('button', { type: 'button', class: 'pill quiet sview-tool', 'data-tool': 'edit', html: `${icon('srcDetails', 15)}<span>Edit source</span>`, onclick: () => {
    closeSourcePeek();
    setTimeout(() => openSource(key), 120);
  } });
  const used = h('button', { type: 'button', class: 'pill quiet sview-tool', 'data-tool': 'uses', html: `${icon('pin', 15)}<span>Used in</span><b class="sview-count"></b>` });
  used.addEventListener('click', () => srcViewUsesToggle(used));
  const browser = url ? h('button', { type: 'button', class: 'pill quiet sview-tool', 'data-tool': 'browser', title: url, html: `${icon('srcOpen', 15)}<span>Open in browser</span>`, onclick: () => srcViewOpen(url) }) : null;
  const close = h('button', { type: 'button', class: 'round sview-close', title: 'Close', 'aria-label': 'Close', html: icon('close', 17), onclick: () => closeSourcePeek() });
  const bar = h('header', { class: 'sview-bar' }, h('span', { class: 'sview-kind', html: icon(srcIconOf(fields.type), 17) }), name, h('div', { class: 'sview-tools' }, used, change, browser, close));
  sheet.append(bar, h('div', { class: 'sview-main' }, scroll));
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
      const quotes = srcViewQuotes(key, () => info());
      await srcViewSwap(paper, [book, quotes], [...book.children, ...book.lastChild.children, quotes]);
    } else {
      info = () => ({ url: reply.url || url, title: reply.title || fields.title || '', author: reply.byline || fields.author || '', site: reply.site || fields.container || '', published: reply.date || fields.date || '' });
      const lead = reply.image ? srcViewFigure(reply.image, '', '', 'sview-lead') : null;
      const body = h('div', { class: 'sview-read' }, ...srcViewBlocks(reply.blocks, Boolean(reply.tex) && typeof katex !== 'undefined'));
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

function srcGuarded(node) {
  return node.type.name === 'figureBlock' && node.attrs.kind === 'sources';
}

function srcGuard() {
  const kept = (doc) => {
    const found = [];
    for (let at = doc.childCount - 1; at >= 0; at -= 1) if (srcGuarded(doc.child(at))) found.unshift(doc.child(at));
    return found;
  };
  return new TT.Plugin({
    props: {
      transformPasted(slice) {
        const known = srcTaken();
        const nodes = [];
        let cut = false;
        slice.content.forEach((node) => {
          if (srcGuarded(node) && srcParse(node.attrs.src.split('\n').slice(1, -1)).every((item) => known.has(item.key))) cut = true;
          else nodes.push(node);
        });
        return cut ? new TT.Slice(TT.Fragment.fromArray(nodes), Math.min(slice.openStart, nodes.length ? 1 : 0), Math.min(slice.openEnd, nodes.length ? 1 : 0)) : slice;
      },
    },
    appendTransaction(changes, before, after) {
      if (FLOW.pulling) return null;
      const { selection } = after;
      let tr = null;
      if (after.doc.childCount < before.doc.childCount && !changes.some((change) => change.getMeta('history$'))) {
        const left = new Set(kept(after.doc).map((node) => node.attrs.uid));
        const lost = kept(before.doc).filter((node) => !left.has(node.attrs.uid));
        if (lost.length) tr = after.tr.insert(after.doc.content.size, lost);
      }
      if (selection instanceof TT.NodeSelection && srcGuarded(selection.node)) {
        const doc = tr ? tr.doc : after.doc;
        const back = selection.from < before.selection.from;
        const near = TT.Selection.findFrom(doc.resolve(back ? selection.from : selection.to), back ? -1 : 1) || TT.Selection.findFrom(doc.resolve(back ? selection.to : selection.from), back ? 1 : -1);
        if (near && !near.eq(selection)) tr = (tr || after.tr).setSelection(near);
      }
      return tr;
    },
  });
}

function FlowSources() {
  return TT.Extension.create({
    name: 'flowSources',
    onCreate() {
      setTimeout(srcSpotWatch, 0);
    },
    addProseMirrorPlugins() {
      return [srcGuard()];
    },
  });
}

function srcWire() {
  const open = openPanel;
  openPanel = function (range) {
    if (range && (range.kind === 'sources' || range.kind === 'bibliography')) {
      const key = range.kind === 'bibliography' ? srcListHit() : '';
      if (key) openSource(key);
      else if (!srcHome() || $('#panel').hidden || $('#panel').classList.contains('leaving')) srcHomeShow('list');
      return undefined;
    }
    srcLeave();
    return open.apply(this, arguments);
  };
  const close = closePanel;
  closePanel = function () {
    const inside = srcHome() && $('#panel').contains(document.activeElement);
    srcLeave();
    const out = close.apply(this, arguments);
    if (inside && FLOW.on && FLOW.editor && !matchMedia('(pointer: coarse)').matches) FLOW.editor.view.dom.focus({ preventScroll: true });
    return out;
  };
  $('#panel').addEventListener('keydown', srcOwnUndo);
  document.addEventListener('pointerdown', srcTapWatch, true);
  const insert = flowInsertTemplate;
  flowInsertTemplate = function (template) {
    if (template.kind !== 'sources' && template.kind !== 'bibliography') return insert.apply(this, arguments);
    conceal($('#palette'));
    flowSlashClose();
    if (template.kind === 'bibliography' && !srcListAt()) {
      insert.apply(this, arguments);
      setTimeout(() => srcHomeShow('list'), 0);
    } else srcHomeShow('list');
    return undefined;
  };
}

function srcTapWatch(event) {
  const view = event.target.closest && event.target.closest(".fb[data-kind='bibliography']");
  SRC.tap = view ? { view, x: event.clientX, y: event.clientY } : null;
}

function srcListHit() {
  const { tap } = SRC;
  SRC.tap = null;
  if (!tap || !tap.view.isConnected) return '';
  const pieces = [...tap.view.querySelectorAll('.fb-crop')].map((piece) => piece.getBoundingClientRect());
  const at = pieces.findIndex((box) => tap.y >= box.top && tap.y <= box.bottom);
  if (at < 0) return '';
  const { all } = srcListAt() || {};
  const numbered = srcStyle() === 'ieee';
  const shown = srcBook().rows.filter((row) => row.uses || all).map((row) => ({ key: row.key, html: (citeSample(row.key) || {}).full || '' })).filter((row) => row.html);
  if (!shown.length || numbered) return shown.length === 1 ? shown[0].key : '';
  shown.sort((a, b) => (citeSample(a.key) || {}).place - (citeSample(b.key) || {}).place);
  const wide = pieces[at].width / (tap.view.getBoundingClientRect().width / tap.view.offsetWidth || 1);
  const sheet = h('div', { class: 'srcs-measure', style: `width:${wide}px;font-family:${docFont()};font-size:${(Number(S.settings['font-size']) || 11) * FLOW_L}px` }, ...shown.map((row) => h('p', { html: citeSafe(row.html) })));
  document.body.append(sheet);
  const ends = [...sheet.children].map((row) => row.offsetTop + row.offsetHeight + parseFloat(getComputedStyle(row).marginBottom));
  sheet.remove();
  const total = pieces.reduce((sum, box) => sum + box.height, 0);
  const down = pieces.slice(0, at).reduce((sum, box) => sum + box.height, 0) + tap.y - pieces[at].top;
  const index = ends.findIndex((end) => (down / total) * ends[ends.length - 1] <= end);
  return index < 0 ? '' : shown[index].key;
}

function srcOwnUndo(event) {
  if (!srcHome() || !(event.ctrlKey || event.metaKey) || !['z', 'y'].includes(event.key.toLowerCase())) return;
  if (!event.target.matches('input, textarea')) return;
  if (SRC.level === 'new' || (SRC.level === 'list' && event.target.value)) event.stopPropagation();
  else srcFlush();
}

document.addEventListener('DOMContentLoaded', srcWire);

['sources', 'bibliography'].forEach((kind) => {
  PANELS[kind] = (model, body) => {
    body.classList.add('srcs-view');
    srcDraw(0);
  };
});

window.openSourceLookup = openSourceLookup;
window.openSourcesPanel = openSourcesPanel;
window.openSource = openSource;
