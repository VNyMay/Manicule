const CITE_SITES = /wikimedia|commons\.wiki|flickr|unsplash|pexels|pixabay|openverse|getty\s?images|shutterstock|alamy|istock/i;

const CITE_PLACES = {
  body: ['brackets', 'sentence', 'year', 'title', 'link', 'full'],
  note: ['full', 'brackets', 'sentence', 'title', 'link'],
  caption: ['brackets', 'sentence', 'by', 'adapted', 'courtesy', 'titlelink', 'data', 'title', 'full'],
  source: ['full', 'by', 'adapted', 'courtesy', 'titlelink', 'photo', 'prefix'],
  data: ['full', 'data', 'adapted', 'by', 'courtesy', 'prefix'],
  credit: ['sentence', 'full', 'title', 'by', 'brackets'],
  cover: ['by', 'photo', 'courtesy', 'titlelink', 'full', 'prefix'],
};

const CITE_FIRST = { body: 2, caption: 2 };

const CITE_SHORT = new Set(['brackets', 'sentence', 'year']);

const CITE_PAGED = new Set(['brackets', 'sentence', 'year', 'adapted', 'data']);

const CITE_ONCE = { body: new Set(['full', 'title', 'titlelink', 'link']), note: new Set(['title', 'titlelink', 'link']) };

const CITE_LEADS = { by: 'By', adapted: 'Adapted from', data: 'Data from', courtesy: 'Courtesy of', photo: 'Photo:' };

function citeForm(text) {
  const words = new Set();
  let prefix = null;
  String(text || '').replace(/prefix="([^"{}\n]*)"|([a-z]+)/g, (all, lead, word) => {
    if (word) words.add(word);
    else prefix = lead.trim();
    return all;
  });
  let kind = ['full', 'title', 'by', 'adapted', 'data', 'courtesy', 'photo', 'sentence'].find((name) => words.has(name)) || '';
  if (!kind && words.has('link')) kind = 'link';
  if (!kind && prefix !== null) kind = 'prefix';
  return { kind, unlisted: words.has('unlisted'), prefix, link: words.has('link') && kind !== 'link' };
}

function flowCiteParse(src) {
  const text = String(src || '').trim();
  const formed = text.match(new RegExp(`^\\[([^\\]]+)\\]${INLINE_FORM_ATTR}$`));
  let match = formed || text.match(/^\[([^\]]+)\]$/);
  if (match) {
    const items = [];
    let hideName = false;
    for (const piece of match[1].split(';')) {
      const one = piece.trim().match(/^(-?)@([^,\s;\]]+)(?:\s*,\s*(.+))?$/);
      if (!one) return null;
      if (!items.length) hideName = one[1] === '-';
      items.push({ key: one[2].trim(), page: (one[3] || '').trim() });
    }
    if (!items.length) return null;
    const form = citeForm(formed ? formed[2] : '');
    const sentence = form.kind === 'sentence';
    return { items, sentence, hideName: hideName && !sentence, kind: sentence ? '' : form.kind, unlisted: form.unlisted, prefix: form.prefix, link: form.link };
  }
  match = text.match(/^@([^\s[]+)(?: ?\[([^\]]+)\])?$/);
  if (match) return { items: [{ key: match[1], page: (match[2] || '').trim() }], sentence: true, hideName: false, kind: '', unlisted: false, prefix: null, link: false };
  return null;
}

function flowCiteSource(parts) {
  const items = parts.items.filter((item) => item.key);
  const kind = parts.kind || '';
  const plainNamed = (key) => /^[A-Za-z][A-Za-z0-9_-]*\d[A-Za-z0-9_-]*$/.test(key);
  if (parts.sentence && !kind && !parts.unlisted && items.length === 1 && plainNamed(items[0].key)) {
    const page = items[0].page.trim();
    return `@${items[0].key}${page ? ` [${page}]` : ''}`;
  }
  const flags = [];
  if (parts.sentence && !kind) flags.push('sentence');
  if (kind && kind !== 'prefix') flags.push(kind);
  if (parts.link && kind === 'title') flags.push('link');
  if (parts.unlisted) flags.push('unlisted');
  if (kind === 'prefix') flags.push(`prefix="${String(parts.prefix || '').replace(/["{}\n]/g, '').trim()}"`);
  const hide = parts.hideName && !parts.sentence && !kind && items.length === 1 ? '-' : '';
  const paged = !kind || CITE_PAGED.has(kind);
  const body = `[${hide}${items.map((item) => `@${item.key}${paged && item.page.trim() ? `, ${item.page.trim()}` : ''}`).join('; ')}]`;
  return flags.length ? `${body}{${flags.join(' ')}}` : body;
}

function citeSample(key) {
  return (typeof S !== 'undefined' && S.citeForms && S.citeForms[key]) || null;
}

function citeStyle() {
  return String((typeof headerValue === 'function' && headerValue('citations')) || (S.settings && S.settings.citations) || 'apa').trim().toLowerCase();
}

function citeNotes() {
  return /^(chicago-notes|chicago-nb|chicago-notes-bibliography|notes|footnotes)$/.test(citeStyle());
}

function citeBare(html) {
  const box = document.createElement('div');
  box.innerHTML = String(html || '');
  return box.textContent.replace(/\s+/g, ' ').trim();
}

function citeSafe(html) {
  return String(html || '').replace(/<a\b[^>]*>/g, '<span class="curl">').replace(/<\/a>/g, '</span>').replace(/<(?!\/?(?:em|i|span|sup)\b)[^>]*>/g, '');
}

function citeEsc(text) {
  return String(text || '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

function citeFormOf(parts) {
  if (parts.kind === 'title' && parts.link) return 'titlelink';
  if (parts.kind) return parts.kind;
  if (parts.sentence) return 'sentence';
  return parts.hideName ? 'year' : 'brackets';
}

function citeFormSet(parts, form) {
  parts.kind = CITE_SHORT.has(form) ? '' : form === 'titlelink' ? 'title' : form;
  parts.sentence = form === 'sentence';
  parts.hideName = form === 'year';
  parts.link = form === 'titlelink';
}

const CITE_LOC = [
  { kind: 'page', label: 'Page', hint: '12' },
  { kind: 'sec', label: 'Section', hint: '2' },
  { kind: 'para', label: 'Paragraph', hint: '4' },
  { kind: 'time', label: 'Time', hint: '12:34' },
];

const CITE_CLOCK = '\\d{1,2}(?::\\d{2}){1,2}';

const CITE_LOC_TIME = new RegExp(`^(?:at\\s+)?(${CITE_CLOCK})(?:\\s*[-\u2013\u2014]\\s*(${CITE_CLOCK}))?$`, 'i');

const CITE_LOC_PARA = /^(?:para(?:graph)?s?|pars?|¶+)\.?\s*(.*)$/i;

const CITE_LOC_SEC = /^(?:sec(?:tion)?s?|§+)\.?\s*(.*)$/i;

function citeSpan(text) {
  return String(text).replace(/\s*[-\u2013\u2014]+\s*/g, '\u2013');
}

function citeLocKind(text) {
  const value = String(text || '').trim();
  if (CITE_LOC_TIME.test(value)) return 'time';
  if (CITE_LOC_PARA.test(value)) return 'para';
  if (CITE_LOC_SEC.test(value)) return 'sec';
  return 'page';
}

function citeLocValue(text) {
  const value = String(text || '').trim();
  const kind = citeLocKind(value);
  if (kind === 'para') return value.match(CITE_LOC_PARA)[1].trim();
  if (kind === 'sec') return value.match(CITE_LOC_SEC)[1].trim();
  if (kind === 'time') return value.replace(/^at\s+/i, '');
  return value.replace(/^(?:pp?\.|pages?)\s*/i, '');
}

function citeLocJoin(kind, value) {
  const text = String(value || '').trim();
  if (!text) return '';
  if (kind === 'para') return `para. ${text}`;
  if (kind === 'sec') return `sec. ${text}`;
  return text;
}

function citeClock(value, style) {
  const parts = value.split(':').map(Number);
  if (style === 'mla') {
    while (parts.length < 3) parts.unshift(0);
    return parts.map((part) => String(part).padStart(2, '0')).join(':');
  }
  return [String(parts[0]), ...parts.slice(1).map((part) => String(part).padStart(2, '0'))].join(':');
}

function citeLocOne(text, style) {
  let value = String(text || '').trim();
  const time = value.match(CITE_LOC_TIME);
  if (time) return [time[1], time[2]].filter(Boolean).map((part) => citeClock(part, style)).join('\u2013');
  const para = value.match(CITE_LOC_PARA);
  if (para && para[1]) {
    const span = citeSpan(para[1]);
    const many = /[\u2013,]/.test(span);
    return `${style === 'mla' ? (many ? 'pars.' : 'par.') : many ? 'paras.' : 'para.'} ${span}`;
  }
  const sec = value.match(CITE_LOC_SEC);
  if (sec && sec[1]) {
    const span = citeSpan(sec[1]);
    const many = /[\u2013,]/.test(span);
    if (style === 'apa') return /^[\dA-Z.\u2013, ]+$/.test(span) ? `Section ${span}` : `${span} section`;
    if (style === 'harvard') return `section${many ? 's' : ''} ${span}`;
    if (style === 'ieee' || style === 'numeric') return `Sec${many ? 's' : ''}. ${span}`;
    return `sec${many ? 's' : ''}. ${span}`;
  }
  const bare = style === 'mla' || style === 'chicago';
  value = bare ? value.replace(/^(?:pp?\.|pages?)\s*/i, '') : value.replace(/^pages?\s+/i, '');
  if (/^[\d\-–]+$/.test(value)) {
    const span = citeSpan(value);
    return bare ? span : `${span.includes('–') ? 'pp.' : 'p.'} ${span}`;
  }
  return value;
}

function citeLocator(page) {
  const style = citeStyle();
  const text = String(page || '').trim();
  if (!text) return '';
  const split = new RegExp(`,\\s*(?=(?:para|par|¶|sec|§|pp?\\.|page|at\\s|${CITE_CLOCK}))`, 'i');
  return text.split(split).filter((part) => part.trim()).map((part) => citeLocOne(part, style)).join(', ');
}

function citeLocField(item, onChange) {
  const kindOf = () => {
    if (String(item.page || '').trim()) return citeLocKind(item.page);
    const entry = typeof srcEntries === 'function' ? srcEntries()[item.key] : null;
    return entry && /^(video|film)$/i.test(entry.type || '') ? 'time' : 'page';
  };
  let kind = kindOf();
  const look = () => CITE_LOC.find((one) => one.kind === kind);
  const input = h('input', { type: 'text', class: 'fpop-input fcite-page', placeholder: look().hint, spellcheck: 'false', autocomplete: 'off', value: citeLocValue(item.page) });
  const paint = () => {
    wrap.dataset.kind = kind;
    input.placeholder = look().hint;
    input.setAttribute('aria-label', look().label);
    picker.setLabel(look().label);
  };
  const store = () => {
    item.page = citeLocJoin(kind, input.value);
    onChange();
  };
  const picker = dropdown({
    choices: CITE_LOC.map((one) => ({ value: one.kind, label: one.label })),
    value: kind,
    label: look().label,
    keep: true,
    className: 'fcite-kind',
    now: () => kind,
    onPick: (value) => {
      kind = value;
      paint();
      store();
      input.focus();
    },
  });
  const wrap = h('div', { class: 'fcite-loc' }, picker, input);
  paint();
  input.addEventListener('input', () => {
    const typed = input.value.trim();
    const next = kind !== 'time' && /^\d{1,2}:\d/.test(typed) ? 'time' : kind !== 'time' && kind !== 'para' && /^(?:para|par|¶)/i.test(typed) && CITE_LOC_PARA.test(typed) ? 'para' : kind !== 'sec' && /^(?:sec|§)/i.test(typed) && CITE_LOC_SEC.test(typed) ? 'sec' : '';
    if (next) {
      kind = next;
      if (next !== 'time') input.value = typed.match(next === 'para' ? CITE_LOC_PARA : CITE_LOC_SEC)[1];
      paint();
    }
    store();
  });
  return { wrap, input };
}

function citeWithPage(text, form, page) {
  const loc = citeLocator(page);
  if (!loc || !text) return text;
  if (citeStyle() === 'mla') return form === 'sentence' ? `${text} (${loc})` : form === 'year' ? `(${loc})` : text.replace(/\)$/, ` ${loc})`);
  if (/\)$/.test(text)) return text.replace(/\)$/, `, ${loc})`);
  if (/\]$/.test(text)) return text.replace(/\]$/, `, ${loc}]`);
  return text;
}

function citeShort(form, key, page) {
  const sample = citeSample(key);
  if (citeNotes()) {
    const name = sample ? citeBare(sample.sentence).replace(/\s*\([^()]*\)$/, '') : inlineCiteName(key).replace(/\s*\([^()]*\)$/, '');
    return form === 'sentence' ? `${name}¹` : 'Note¹';
  }
  if (sample) return citeWithPage(citeBare(sample[form]), form, page);
  const name = inlineCiteName(key);
  if (form === 'sentence') return citeWithPage(name, form, page);
  if (form === 'year') return citeWithPage(`(${(name.match(/\((\d{4}\w?)\)$/) || ['', 'n.d.'])[1]})`, form, page);
  return citeWithPage(`(${name.replace(/ \((\d{4}\w?)\)$/, ', $1')})`, form, page);
}

function citeSampleHtml(sample, form, parts) {
  if (form === 'titlelink') return sample.url ? sample.titleLink || sample.title : sample.title;
  if ((form === 'adapted' || form === 'data') && parts.unlisted && !sample.listed) return sample[`${form}Alone`] || sample[form];
  return sample[form] || sample.title;
}

function citeHtmlOf(parts) {
  const form = citeFormOf(parts);
  if (CITE_SHORT.has(form)) {
    if (parts.items.length === 1) return citeEsc(citeShort(form, parts.items[0].key, parts.items[0].page));
    return citeEsc(flowCiteLabel(flowCiteSource(parts), parts));
  }
  const lead = form === 'prefix' ? citeEsc(parts.prefix || '') : CITE_LEADS[form] || '';
  const bodies = parts.items.map((item) => {
    const sample = citeSample(item.key);
    if (!sample) return citeEsc(flowCiteTitle(item.key));
    if (form === 'prefix') return sample.who;
    const html = citeSampleHtml(sample, form, parts);
    return lead && html.startsWith(`${lead} `) ? html.slice(lead.length + 1) : html;
  }).join('; ');
  return lead && parts.items.some((item) => citeSample(item.key)) ? `${lead} ${bodies}` : bodies;
}

function flowCiteGuess(src) {
  const parts = flowCiteParse(src);
  return parts ? citeBare(citeHtmlOf(parts)) : src;
}

function flowCiteHtml(src) {
  if (S.citeHtml && S.citeHtml[src]) return citeSafe(S.citeHtml[src]);
  const parts = flowCiteParse(src);
  return parts && !CITE_SHORT.has(citeFormOf(parts)) ? citeSafe(citeHtmlOf(parts)) : '';
}

function flowCitePaint(dom, label) {
  const src = dom.dataset.src || '';
  const parts = flowCiteParse(src);
  const long = !!parts && !CITE_SHORT.has(citeFormOf(parts));
  dom.classList.toggle('cform', long);
  dom.classList.toggle('narr', !src.startsWith('[') || (!!parts && parts.sentence));
  let html = long ? flowCiteHtml(src) : '';
  const next = dom.nextSibling;
  if (html.endsWith('.') && next && String(next.textContent || '').startsWith('.')) html = html.slice(0, -1);
  if (html) {
    if (dom.innerHTML !== html) dom.innerHTML = html;
  } else if (label && dom.textContent !== label) dom.textContent = label;
  dom.title = citeBare(html) || label || '';
}

function flowCiteDots() {
  if (FLOW.citeDots || !FLOW.root) return;
  FLOW.citeDots = true;
  requestAnimationFrame(() => {
    FLOW.citeDots = false;
    if (!FLOW.root || !FLOW.editor) return;
    const { view, state } = FLOW.editor;
    const at = FLOW.citeDoc ? flowOnlyChanged(FLOW.citeDoc, state.doc) : null;
    FLOW.citeDoc = state.doc;
    const dom = at === null ? FLOW.root : at >= 0 && view.nodeDOM(flowOffsetOf(state.doc, at));
    if (dom && dom.querySelectorAll) dom.querySelectorAll('.fchip.cite.cform').forEach((chip) => flowCitePaint(chip, chip.textContent));
  });
}

function flowOffsetOf(doc, index) {
  let offset = 0;
  for (let at = 0; at < index; at += 1) offset += doc.child(at).nodeSize;
  return offset;
}

function flowCiteLabel(src, parts, fallback) {
  const inner = src.replace(/^\[|\]$/g, '');
  const known = S.cites && (src.startsWith('[') ? S.cites[src] : S.cites[src] || S.cites[inner]);
  const name = (key) => String((S.sources && S.sources[key]) || key).replace(/ (\d{4}\w?)$/, ', $1');
  if (known || fallback) return known || fallback;
  if (parts.kind || parts.unlisted || (parts.items.length === 1 && citeSample(parts.items[0].key))) {
    if (parts.items.length === 1 || parts.kind) return citeBare(citeHtmlOf(parts));
  }
  if (parts.sentence) return name(parts.items[0].key).replace(/, (\d{4}\w?)$/, ' ($1)');
  return `(${parts.items.map((item) => name(item.key)).join('; ')})`;
}

function flowCiteTitle(key) {
  const info = S.sources && S.sources[key];
  return String((info && (info.label || info.title)) || info || key);
}

function citeMemory() {
  try {
    return JSON.parse(localStorage.getItem('studio.citeForms') || '{}') || {};
  } catch (error) {
    return {};
  }
}

function citeFromSite(key) {
  const sample = citeSample(key);
  if (sample) return Boolean(sample.site);
  const found = typeof srcFind === 'function' ? srcFind(key) : null;
  if (!found) return false;
  const fields = srcFieldsOf(found.item);
  return [fields.container, fields.publisher, fields.url].some((value) => CITE_SITES.test(value || ''));
}

function citeSlot(place, key) {
  return `${place}${citeFromSite(key) ? ':image' : ''}`;
}

function citeDefault(place, key) {
  const list = CITE_PLACES[place] || CITE_PLACES.body;
  if (place === 'body') return list[0];
  const kept = citeMemory()[citeSlot(place, key)];
  if (kept && list.includes(kept)) return kept;
  if (citeFromSite(key) && list.includes('by') && (place === 'source' || place === 'cover')) return 'by';
  return list[0];
}

function citeRemember(place, key, form) {
  if (CITE_ONCE[place] && CITE_ONCE[place].has(form)) return;
  const memory = citeMemory();
  memory[citeSlot(place, key)] = form;
  localStorage.setItem('studio.citeForms', JSON.stringify(memory));
}

function citePrefixKept() {
  return localStorage.getItem('studio.citePrefix') || '';
}

function citeStart(place, key) {
  const parts = { items: [{ key, page: '' }], sentence: false, hideName: false, kind: '', unlisted: false, prefix: null, link: false };
  const form = citeDefault(place, key);
  citeFormSet(parts, form);
  if (form === 'prefix') parts.prefix = citePrefixKept() || 'Image:';
  return parts;
}

function citeChoices(parts, place) {
  const list = CITE_PLACES[place] || CITE_PLACES.body;
  const key = parts.items[0] && parts.items[0].key;
  const sample = citeSample(key);
  const seen = new Set();
  const out = [];
  list.forEach((form) => {
    if ((form === 'link' || form === 'titlelink') && sample && !sample.url) return;
    if (CITE_SHORT.has(form)) {
      const text = citeShort(form, key, parts.items[0].page);
      if (seen.has(text)) return;
      seen.add(text);
    }
    out.push(form);
  });
  const now = citeFormOf(parts);
  if (!out.includes(now)) out.push(now);
  return out;
}

function citeLook(form, parts) {
  const item = parts.items[0];
  if (CITE_SHORT.has(form)) return citeEsc(citeShort(form, item.key, item.page));
  const shown = { ...parts, items: [item] };
  citeFormSet(shown, form);
  if (form === 'prefix') shown.prefix = parts.prefix || citePrefixKept() || 'Image:';
  return citeSafe(citeHtmlOf(shown));
}

function citeAround(form, parts, place) {
  if (place !== 'body' && place !== 'note' && place !== 'caption') return ['', ''];
  if (form === 'brackets') return ['Your words ', '.'];
  if (form === 'sentence') return ['', ' says that'];
  const face = form === 'year' && typeof srcRow === 'function' ? srcRow(parts.items[0].key) : null;
  return face ? [`${face.who} says `, ''] : ['', ''];
}

function citeExample(form, parts, place) {
  const [before, after] = citeAround(form, parts, place);
  let html = citeLook(form, parts);
  let lead = before;
  if (citeNotes() && form !== 'sentence' && CITE_SHORT.has(form)) {
    html = html.replace(/^Note/, '');
    lead = before.trimEnd();
  }
  const quiet = (text) => (text ? `<span class="fcite-around">${citeEsc(text)}</span>` : '');
  return `${quiet(lead)}${html}${quiet(after)}`;
}

function citeForms(parts, place, pick) {
  const group = (label) => {
    const node = h('div', { class: 'fcite-forms', role: 'radiogroup', 'aria-label': label });
    if (typeof docFont === 'function') node.style.fontFamily = docFont();
    return node;
  };
  const first = group('How it reads');
  const rest = group('More ways to read');
  let rows = [];
  let split = '';
  const now = () => citeFormOf(parts);
  const mark = (moving = false) => {
    rows.forEach(({ form, node }) => {
      const on = form === now();
      if (moving && on && !node.classList.contains('on')) srcAnimate(node.querySelector('.fcite-tick'), [{ opacity: 0, transform: 'scale(0.4)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: motionEase('spring') });
      node.classList.toggle('on', on);
      node.setAttribute('aria-checked', String(on));
      node.tabIndex = on ? 0 : -1;
    });
  };
  const choose = (form) => {
    pick(form);
    refresh(true);
  };
  const row = (form) => {
    const node = h('button', { type: 'button', class: 'fcite-form', role: 'radio', 'data-form': form }, h('span', { class: 'fcite-text' }), h('span', { class: 'fcite-tick', html: icon('check', 15) }));
    flowPress(node, () => choose(form));
    return { form, node };
  };
  const refresh = (moving = false) => {
    const all = citeChoices(parts, place);
    const shown = rows.length ? [...first.children].map((node) => node.dataset.form).filter((form) => all.includes(form)) : all.slice(0, CITE_FIRST[place] || 3);
    if (!shown.includes(now()) && !rows.some((one) => one.form === now())) shown.push(now());
    const others = all.filter((form) => !shown.includes(form));
    const sign = `${shown.join()}|${others.join()}`;
    if (sign !== split) {
      split = sign;
      const made = shown.map(row);
      const more = others.map(row);
      rows = [...made, ...more];
      first.replaceChildren(...made.map((one) => one.node));
      rest.replaceChildren(...more.map((one) => one.node));
    }
    rows.forEach(({ form, node }) => {
      const html = citeExample(form, parts, place);
      const text = node.querySelector('.fcite-text');
      if (text.innerHTML !== html) text.innerHTML = html;
    });
    mark(moving);
  };
  refresh();
  return {
    first,
    rest,
    refresh,
    current: now,
    move: (step) => {
      const seen = rows.filter(({ node }) => node.getClientRects().length);
      const at = seen.findIndex((one) => one.form === now());
      const next = seen[step === Infinity ? seen.length - 1 : step === -Infinity ? 0 : (at + step + seen.length) % seen.length];
      if (!next) return;
      choose(next.form);
      next.node.focus({ preventScroll: true });
    },
  };
}

function citeSwitch(parts, onChange) {
  const box = h('input', { type: 'checkbox', class: 'fcite-list' });
  box.checked = !parts.unlisted;
  box.addEventListener('change', () => onChange(box.checked));
  if (typeof switchMotion === 'function') switchMotion(box);
  return h('label', { class: 'fcite-switch field' }, h('span', { text: 'Show in the reference list' }), box);
}

function citeHush() {
  document.querySelectorAll('.fmenu.leaving, .fslash.leaving').forEach((node) => node.remove());
}

function citeTyped(event) {
  if (event.isComposing || event.metaKey || (event.ctrlKey && !event.altKey)) return null;
  if (event.key === 'Backspace' || event.key === 'Delete') return event.key;
  return event.key.length === 1 ? event.key : null;
}

function citeKeys(box, ui, { confirm, cancel, carry = null }) {
  box.addEventListener('keydown', (event) => {
    const typing = event.target.matches && event.target.matches('input[type=text], textarea');
    const pressing = event.target !== box && event.target.matches && event.target.matches('button, input');
    event.stopPropagation();
    const typed = !typing && carry ? citeTyped(event) : null;
    if (typeof openMenu !== 'undefined' && openMenu) {
      if (event.key === 'Escape') {
        event.preventDefault();
        closeMenu();
      }
      return;
    }
    if (event.key === 'Enter' && event.target.matches && event.target.matches('button:not(.fcite-form)')) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      cancel();
    } else if (event.key === 'Enter') {
      event.preventDefault();
      confirm();
    } else if (ui && (typing ? ['ArrowUp', 'ArrowDown'] : ['ArrowLeft', 'ArrowUp', 'ArrowRight', 'ArrowDown', 'Home', 'End']).includes(event.key)) {
      event.preventDefault();
      ui.move({ ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1, Home: -Infinity, End: Infinity }[event.key]);
    } else if (typed && !(typed === ' ' && pressing)) {
      event.preventDefault();
      carry(typed);
    } else if (event.key === 'Tab') {
      const stops = [...box.querySelectorAll('button, input')].filter((node) => node.tabIndex >= 0 && !node.disabled && node.getClientRects().length);
      const at = stops.indexOf(event.target);
      if (event.shiftKey ? at <= 0 : at === stops.length - 1) {
        event.preventDefault();
        cancel();
      }
    }
  });
  box.addEventListener('focusout', (event) => {
    if (event.relatedTarget && box.contains(event.relatedTarget)) return;
    setTimeout(() => {
      if (FLOW.pop !== box || box.classList.contains('leaving') || !document.hasFocus() || box.contains(document.activeElement) || (typeof openMenu !== 'undefined' && openMenu && box.contains(openMenu.button))) return;
      cancel();
    }, 0);
  });
}

function citeCarry(typed) {
  const { state, view } = FLOW.editor;
  const { from, to, empty } = state.selection;
  if (typed === 'Backspace' || typed === 'Delete') {
    const start = empty ? (typed === 'Backspace' ? from - 1 : from) : from;
    const end = empty ? (typed === 'Backspace' ? from : from + 1) : to;
    const block = state.selection.$from;
    if (start < block.start() || end > block.end()) return;
    view.dispatch(state.tr.delete(start, end).scrollIntoView());
    return;
  }
  view.dispatch(state.tr.insertText(typed, from, to).scrollIntoView());
}

function flowCiteMergeAt(pos) {
  const { state } = FLOW.editor;
  const node = state.doc.nodeAt(pos);
  if (!node || node.type.name !== 'chip' || node.attrs.kind !== 'cite') return pos;
  const mine = flowCiteParse(node.attrs.src);
  if (!mine || mine.sentence || mine.kind || mine.hideName) return pos;
  const beside = (step) => {
    const side = (at) => (step < 0 ? state.doc.resolve(at).nodeBefore : state.doc.resolve(at).nodeAfter);
    const edge = step < 0 ? pos : pos + 1;
    let gap = 0;
    let kid = side(edge);
    if (kid && kid.isText && kid.text === ' ') {
      gap = 1;
      kid = side(edge + step);
    }
    if (!kid || kid.type.name !== 'chip' || kid.attrs.kind !== 'cite') return null;
    const theirs = flowCiteParse(kid.attrs.src);
    if (!theirs || theirs.sentence || theirs.kind || theirs.unlisted !== mine.unlisted) return null;
    const keys = new Set(theirs.items.map((item) => item.key));
    return { kid, gap, step, theirs, fresh: mine.items.filter((item) => !keys.has(item.key)) };
  };
  const near = [beside(-1), beside(1)].filter(Boolean);
  const pick = near.find((one) => !one.fresh.length) || near[0];
  if (!pick) return pos;
  const { kid, gap, step, theirs, fresh } = pick;
  const at = step < 0 ? pos - gap - 1 : pos;
  const parts = { items: step < 0 ? [...theirs.items, ...fresh] : [...fresh, ...theirs.items], sentence: false, hideName: false, kind: '', unlisted: theirs.unlisted, prefix: null, link: false };
  const src = flowCiteSource(parts);
  const next = state.doc.resolve(pos + 1).nodeAfter;
  const keep = step < 0 && gap && next && !(next.isText && /^[\s.,;:!?)\]]/.test(next.text)) ? 1 : 0;
  const cut = step < 0 ? state.tr.delete(at + 1 + keep, pos + 1) : state.tr.delete(pos, pos + gap + 1);
  const tr = cut.setNodeMarkup(at, null, { ...kid.attrs, src, label: flowCiteLabel(src, parts) });
  FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, at + 1)));
  return at;
}

function flowCiteFlash(at) {
  if (at < 0) return;
  citeHush();
  requestAnimationFrame(() => {
    if (!FLOW.editor || !FLOW.editor.view) return;
    const dom = FLOW.editor.view.nodeDOM(at);
    if (!dom || dom.nodeType !== 1) return;
    const box = dom.getBoundingClientRect();
    const view = $('#scroll').getBoundingClientRect();
    if (box.top < view.top + 60 || box.bottom > Math.min(view.bottom, innerHeight) - 40) dom.scrollIntoView({ block: 'center', behavior: typeof motionCalm === 'function' && motionCalm() ? 'auto' : 'smooth' });
    dom.classList.remove('speek-flash');
    void dom.offsetWidth;
    dom.classList.add('speek-flash');
    setTimeout(() => dom.classList.remove('speek-flash'), 1600);
  });
}

function citeBubble(anchor, parts, place, { write, done, remove = null, swap = null, carry = null, back = false }) {
  flowPopClose();
  citeHush();
  const box = h('div', { class: 'fmenu fcite', tabindex: '-1', role: 'dialog', 'aria-label': 'Citation' });
  const many = parts.items.length > 1;
  const inputs = [];
  let ui = null;
  let typed = false;
  const save = () => {
    clearTimeout(FLOW.citeTimer);
    write();
  };
  const leave = (run) => {
    save();
    flowPopClose();
    run();
  };
  const paged = () => many || CITE_PAGED.has(citeFormOf(parts));
  parts.items.forEach((item, index) => {
    const loc = citeLocField(item, () => {
      typed = true;
      if (ui) ui.refresh();
      clearTimeout(FLOW.citeTimer);
      FLOW.citeTimer = setTimeout(write, 250);
    });
    inputs.push(loc.input);
    loc.wrap.hidden = !paged();
    const name = h(many ? 'button' : 'div', { class: 'fcite-name', ...(many ? { type: 'button', title: 'Edit source' } : {}) }, srcPickFace(item.key));
    if (many) flowPress(name, () => leave(() => openSource(item.key, { back })));
    const row = h('div', { class: 'fcite-item', 'data-key': item.key }, name, loc.wrap);
    if (many) {
      const drop = h('button', { type: 'button', class: 'fcite-drop round small quiet', title: 'Take this source out', 'aria-label': 'Take this source out', html: icon('close', 14) });
      flowPress(drop, () => {
        parts.items.splice(index, 1);
        leave(() => swap && swap.again());
      });
      name.after(drop);
    }
    box.append(row);
  });
  const prefix = h('input', { type: 'text', class: 'fpop-input fcite-prefix', placeholder: 'Image:', spellcheck: 'false', value: parts.prefix || citePrefixKept(), 'aria-label': 'First words' });
  const pick = (form) => {
    citeFormSet(parts, form);
    if (form === 'prefix') {
      parts.prefix = prefix.value.trim() || parts.prefix || citePrefixKept() || 'Image:';
      localStorage.setItem('studio.citePrefix', parts.prefix);
    }
    if (place !== 'body') citeRemember(place, parts.items[0].key, form);
    const wrap = inputs[0].closest('.fcite-loc');
    if (wrap.hidden === paged() || prefix.hidden !== (form !== 'prefix')) {
      citeGrow(box, () => {
        wrap.hidden = !paged();
        prefix.hidden = form !== 'prefix';
      });
    }
    save();
  };
  const fold = h('div', { class: 'fcite-rest', hidden: 'hidden' });
  if (!many) {
    ui = citeForms(parts, place, pick);
    prefix.hidden = ui.current() !== 'prefix';
    prefix.addEventListener('input', () => {
      parts.prefix = prefix.value;
      localStorage.setItem('studio.citePrefix', prefix.value.trim());
      ui.refresh();
      clearTimeout(FLOW.citeTimer);
      FLOW.citeTimer = setTimeout(write, 250);
    });
    box.append(ui.first, prefix);
    if (ui.rest.childElementCount) fold.append(ui.rest);
  }
  if (swap) {
    const act = (words, name, run) => {
      const button = h('button', { type: 'button', class: 'fcite-act list-row', html: `${icon(name, 15)}<span>${words}</span>` });
      flowPress(button, () => leave(run));
      return button;
    };
    if (many || citeFormOf(parts) === 'brackets') fold.append(act('Add another source', 'plus', swap.add));
    if (!many) fold.append(act('Use a different source', 'srcBook', swap.change));
  }
  fold.append(citeSwitch(parts, (on) => {
    parts.unlisted = !on;
    save();
    if (ui) ui.refresh();
  }));
  const more = h('button', { type: 'button', class: 'fcite-more', 'aria-expanded': 'false', html: `<span>More</span>${icon('chevron', 14)}` });
  flowPress(more, () => {
    const open = fold.hidden;
    more.setAttribute('aria-expanded', String(open));
    citeGrow(box, () => (fold.hidden = !open));
    if (open) srcRise([...fold.children], 24);
  });
  const foot = h('div', { class: 'fcite-foot' });
  if (!many) {
    const edit = h('button', { type: 'button', class: 'pill soft small fcite-edit', html: `${icon('srcDetails', 14)}<span>Edit source</span>` });
    flowPress(edit, () => leave(() => openSource(parts.items[0].key, { back })));
    foot.append(edit);
  }
  const cut = () => {
    clearTimeout(FLOW.citeTimer);
    flowPopClose();
    remove();
  };
  if (remove) {
    const drop = h('button', { type: 'button', class: 'pill quiet small fcite-remove', html: `${icon('trash', 14)}<span>Remove</span>` });
    flowPress(drop, cut);
    foot.append(drop);
  }
  box.append(more, fold, foot);
  inputs.forEach((input) => input.addEventListener('keydown', (event) => {
    if (typed || input.value || !remove || !['Backspace', 'Delete'].includes(event.key)) return;
    event.preventDefault();
    event.stopPropagation();
    cut();
  }));
  FLOW.citeWaiting = () => {
    if (!box.isConnected || box.classList.contains('leaving')) return true;
    if (ui) ui.refresh();
    box.querySelectorAll('.fcite-item').forEach((row) => {
      const face = srcPickFace(row.dataset.key);
      const old = row.querySelector('.srcs-face-lines');
      if (old.textContent !== face.textContent) old.replaceWith(face);
    });
    return false;
  };
  citeKeys(box, ui, { confirm: () => leave(done), cancel: () => leave(done), carry: carry && ((letter) => leave(() => carry(letter))) });
  box.popTall = true;
  flowPlacePop(box, anchor);
  if (FLOW.pop !== box) return;
  FLOW.popSave = save;
  box.popBack = done;
  citeLift(box, anchor);
  const touch = matchMedia('(pointer: coarse)').matches;
  setTimeout(() => {
    if (!box.isConnected || box.contains(document.activeElement)) return;
    if (paged() && !touch) inputs[0].focus({ preventScroll: true });
    else box.focus({ preventScroll: true });
  }, 30);
}

function citeGrow(box, change) {
  if (!box.isConnected) {
    change();
    return;
  }
  box.getAnimations().forEach((motion) => motion.finish());
  const zoom = parseFloat(getComputedStyle(box).zoom) || 1;
  const was = box.getBoundingClientRect();
  box.style.maxHeight = '';
  change();
  const below = flowFloor() - was.top;
  const room = !box.classList.contains('up') && below >= 480 ? below : flowFloor() - 8;
  let tall = box.getBoundingClientRect().height;
  if (tall > room) {
    tall = room;
    box.style.maxHeight = `${room / zoom}px`;
    box.style.overflowY = 'auto';
  }
  const rect = FLOW.popFollow ? FLOW.popFollow.anchor.getBoundingClientRect() : null;
  const top = Math.max(8, Math.min(flowFloor() - tall, box.classList.contains('up') && rect ? rect.top - 6 - tall : was.top));
  if (FLOW.popFollow) FLOW.popFollow.height = tall;
  box.style.top = `${top / zoom}px`;
  if (!box.style.maxHeight) box.style.overflow = 'hidden';
  const clear = () => {
    if (box.style.overflow === 'hidden') box.style.overflow = '';
  };
  srcAnimate(box, [{ height: `${was.height / zoom}px`, translate: `0 ${(was.top - top) / zoom}px` }, { height: `${tall / zoom}px`, translate: '0 0' }], { duration: 260 }).finished.then(clear, clear);
}

function flowCiteCard(anchor, pos) {
  const node = FLOW.editor.state.doc.nodeAt(pos);
  const parts = node && flowCiteParse(node.attrs.src);
  const held = flowHold(pos);
  const remove = () => flowCiteRemove(held.from);
  if (!parts) return flowCitePop(anchor, { held, remove });
  const live = () => {
    const now = held.from === null ? null : FLOW.editor.state.doc.nodeAt(held.from);
    return now && now.type.name === 'chip' && now.attrs.kind === 'cite' ? now : null;
  };
  const spot = () => {
    const dom = live() && FLOW.editor.view.nodeDOM(held.from);
    return dom && dom.nodeType === 1 ? dom : anchor;
  };
  const write = () => {
    const now = live();
    if (!now) return;
    if (!parts.items.length) {
      remove();
      return;
    }
    const src = flowCiteSource(parts);
    if (src === now.attrs.src) return;
    const { selection } = FLOW.editor.state;
    const { from } = held;
    const after = selection.from === from + 1 || selection.to === from + 1 || (selection.from <= from && selection.to >= from + 1);
    const tr = FLOW.editor.state.tr.setNodeMarkup(from, null, { ...now.attrs, src, label: flowCiteLabel(src, parts) });
    if (after) tr.setSelection(TT.TextSelection.create(tr.doc, from + 1));
    FLOW.editor.view.dispatch(tr);
    if (FLOW.popFollow && FLOW.popFollow.anchor === anchor) FLOW.popFollow.anchor = spot();
  };
  const done = () => {
    if (live()) FLOW.editor.chain().setTextSelection(held.from + 1).focus().run();
    else FLOW.editor.commands.focus();
  };
  const again = () => setTimeout(() => live() && flowCiteCard(spot(), held.from), 0);
  const choose = (keep) => setTimeout(() => live() && flowCitePop(spot(), { held, keep: (key) => {
    keep(key);
    write();
    again();
  } }), 0);
  citeBubble(anchor, parts, 'body', {
    write,
    done,
    remove,
    carry: (letter) => {
      done();
      citeCarry(letter);
    },
    swap: {
      again,
      change: () => choose((key) => (parts.items[0] = { key, page: '' })),
      add: () => choose((key) => {
        if (!parts.items.some((item) => item.key === key)) parts.items.push({ key, page: '' });
        citeFormSet(parts, 'brackets');
      }),
    },
  });
}

function flowCiteKey(event) {
  if (event.key !== 'Enter' || event.shiftKey || event.ctrlKey || event.metaKey || event.altKey || !FLOW.editor) return false;
  const { selection } = FLOW.editor.state;
  if (!(selection instanceof TT.NodeSelection) || selection.node.type.name !== 'chip' || selection.node.attrs.kind !== 'cite') return false;
  const dom = FLOW.editor.view.nodeDOM(selection.from);
  if (!dom || dom.nodeType !== 1) return false;
  flowCiteCard(dom, selection.from);
  return true;
}

function flowCiteRemove(pos) {
  const { state } = FLOW.editor;
  const live = pos === null ? null : state.doc.nodeAt(pos);
  if (!live) return;
  const before = pos > 0 ? state.doc.textBetween(pos - 1, pos, '', '￼') : '';
  const after = state.doc.textBetween(pos + 1, Math.min(state.doc.content.size, pos + 2), '', '￼');
  const from = before === ' ' && (!after || /[\s.,;:!?)\]]/.test(after)) ? pos - 1 : pos;
  FLOW.editor.view.dispatch(state.tr.delete(from, pos + 1));
  FLOW.editor.commands.focus();
}

function citeFieldPlace(area) {
  if (area.closest('.cap-text')) return 'caption';
  const owner = area.closest('.line');
  const label = owner ? ((owner.querySelector(':scope > label') || {}).textContent || '').trim().toLowerCase() : '';
  if (label === 'source') {
    const kind = String((S.panel && S.panel.range && S.panel.range.kind) || '');
    return /table|chart|graph|plot|data|stat/.test(kind) ? 'data' : 'source';
  }
  if (label === 'credit' && S.coverOpen) return 'cover';
  if (['by', 'credit', 'attribution', 'author'].includes(label)) return 'credit';
  if (label === 'caption') return 'caption';
  return 'body';
}

function citeLift(box, anchor) {
  if (!document.documentElement.classList.contains('phone') || !(anchor instanceof Element) || (FLOW.root && FLOW.root.contains(anchor))) return;
  const settle = () => {
    if (!box.isConnected || box.classList.contains('leaving')) return;
    let gap = anchor.getBoundingClientRect().bottom - (box.getBoundingClientRect().top - 12);
    const calm = typeof TIER === 'undefined' || TIER.level === 'lite';
    for (let node = anchor.parentElement; node && gap > 0; node = node.parentElement) {
      if (!/(auto|scroll)/.test(getComputedStyle(node).overflowY) || node.scrollHeight <= node.clientHeight) continue;
      const room = Math.min(gap, node.scrollHeight - node.clientHeight - node.scrollTop);
      if (room <= 0) continue;
      node.scrollBy({ top: room, behavior: calm ? 'auto' : 'smooth' });
      gap -= room;
    }
    const sheet = gap > 0 ? anchor.closest('#panel, #appearance, #phoneSheet, #palette, .fp-sheet') : null;
    if (!sheet) return;
    const shift = Math.min(gap, Math.max(0, sheet.getBoundingClientRect().top - 8)) / (parseFloat(getComputedStyle(sheet).zoom) || 1);
    sheet.style.transition = calm ? '' : `translate ${tierPace(380, 260)}ms ${motionEase('spring')}`;
    sheet.style.translate = `0 ${-shift}px`;
    const keep = FLOW.popSave;
    FLOW.popSave = () => {
      if (keep) keep();
      sheet.style.translate = '';
      setTimeout(() => {
        if (!sheet.style.translate) sheet.style.transition = '';
      }, 420);
    };
  };
  const moving = box.getAnimations ? box.getAnimations() : [];
  if (moving.length) Promise.all(moving.map((motion) => motion.finished.catch(() => null))).then(settle);
  else requestAnimationFrame(settle);
}

function citeOpenFor(anchor, src, place, { write, done, remove = null, carry = null }) {
  const parts = flowCiteParse(src);
  if (!parts) return;
  citeBubble(anchor, parts, place, {
    write: () => write(flowCiteSource(parts), parts),
    done,
    remove,
    carry,
    back: anchor instanceof Element && Boolean(anchor.closest('#panel')),
  });
}

function citeNodeChooser(node, place) {
  const done = () => {
    if (typeof restoreSelection !== 'function' || !node.isConnected) return;
    restoreSelection();
    const range = document.createRange();
    range.setStartAfter(node);
    range.collapse(true);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
  };
  citeOpenFor(node, node.dataset.src, place, {
    remove: () => {
      node.remove();
      if (typeof commitRich === 'function') commitRich();
    },
    write: (next, parts) => {
      if (!node.isConnected || node.dataset.src === next) return;
      node.dataset.src = next;
      node.textContent = flowCiteLabel(next, parts);
      if (typeof commitRich === 'function') commitRich();
    },
    done,
    carry: (typed) => {
      done();
      if (!node.isConnected) return;
      if (typed.length === 1) document.execCommand('insertText', false, typed);
      else document.execCommand(typed === 'Delete' ? 'forwardDelete' : 'delete');
    },
  });
}

function flowNoteText(text) {
  let depth = 0;
  return String(text || '').replace(/\\?[[\]]/g, (mark) => {
    if (mark.length > 1) return mark;
    if (mark === '[') {
      depth += 1;
      return mark;
    }
    if (depth) {
      depth -= 1;
      return mark;
    }
    return '\\]';
  });
}

function flowNoteAnchor(held) {
  const dom = held.from === null ? null : FLOW.editor.view.nodeDOM(held.from);
  return dom && dom.nodeType === 1 ? dom : flowCaretAnchor();
}

function flowNoteLive(held) {
  const live = held.from === null ? null : FLOW.editor.state.doc.nodeAt(held.from);
  return live && live.attrs.kind === 'note' ? live : null;
}

function flowNoteSaid(held) {
  const live = flowNoteLive(held);
  return live ? live.attrs.src.slice(2, -1).replace(/\\\]/g, ']') : null;
}

function flowNoteSet(held, body) {
  const live = flowNoteLive(held);
  if (!live) return;
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(held.from, null, { ...live.attrs, src: `^[${flowNoteText(body.trim())}]` }));
}

function flowNoteHost(held) {
  return { place: 'note', anchor: () => flowNoteAnchor(held), get: () => flowNoteSaid(held), set: (body) => flowNoteSet(held, body), open: (body, caret) => flowNoteOpen(held, body, caret) };
}

function flowNoteOpen(held, body, caret = null) {
  if (!flowNoteLive(held)) return;
  flowInputPop(flowNoteAnchor(held), {
    value: body,
    multiline: true,
    marks: true,
    caret,
    preview: flowNotePreview,
    cite: (text, at) => flowFieldCite(flowNoteHost(held), text, at),
    citeEdit: (text, at, src) => flowFieldForm(flowNoteHost(held), text, at, src),
    onDone: (text) => {
      if (!flowNoteLive(held)) return;
      if (!text.trim()) {
        flowCiteRemove(held.from);
        return;
      }
      flowNoteSet(held, text);
      FLOW.editor.chain().setTextSelection(held.from + 1).focus().run();
    },
    onRemove: () => flowNoteLive(held) && flowCiteRemove(held.from),
  });
}

function flowFieldForm(host, text, at, src) {
  let body = text;
  let cite = src;
  host.set(body);
  const open = src.startsWith('$') ? citeMath : citeOpenFor;
  setTimeout(() => open(host.anchor(), src, host.place, {
    write: (next) => {
      if (next === cite) return;
      body = `${body.slice(0, at)}${next}${body.slice(at + cite.length)}`;
      cite = next;
      host.set(body);
    },
    remove: () => {
      body = `${body.slice(0, at)}${body.slice(at + cite.length)}`;
      if (body.trim()) host.set(body);
      host.open(body, at);
    },
    done: () => host.open(body, at + cite.length),
  }), 0);
}

function flowFieldCite(host, text, caret) {
  const plainText = `${text.slice(0, caret - 1)}${text.slice(caret)}`;
  if (plainText.trim()) host.set(plainText);
  const kept = host.get();
  const put = (key) => {
    const said = host.get();
    if (said === null) return;
    const lead = said === kept ? text.slice(0, caret - 1) : said && `${said.trimEnd()} `;
    const cite = flowCiteSource(citeStart(host.place, key));
    const body = `${lead}${cite}${said === kept ? text.slice(caret) : ''}`;
    host.set(body);
    host.open(body, lead.length + cite.length);
  };
  flowPickList(host.anchor(), srcPickItems(), {
    focus: 'now',
    add: { label: 'Add a new source', run: (term) => openSourceLookup({ author: citeAuthor(term), onInsert: put }) },
    onCancel: () => host.open(plainText, caret - 1),
    onPick: (item) => put(item.key),
  });
}

const CITE_BLOCK = /(\$\$[^$]+\$\$(?:[ \t]*\{[^{}\n]*\})?)/;

function citeMathParts(src) {
  const [, sign, tex, tail] = src.match(/^(\$\$?)\s*([\s\S]*?)\s*\1(\s*\{[^{}]*\})?$/) || ['', '$', src, ''];
  return { tex, block: sign === '$$', with: (next) => (sign === '$$' ? `$$ ${next} $$${tail || ''}` : `$${next}$`) };
}

function citeMath(anchor, src, place, { write, remove, done }) {
  const math = citeMathParts(src);
  flowInputPop(anchor, {
    value: math.tex,
    math: true,
    preview: (text) => (text.trim() ? mathHtml(text) : ''),
    onRemove: remove,
    onCancel: done,
    onDone: (text) => {
      if (!text.trim()) return remove();
      write(math.with(text.trim()));
      done();
    },
  });
}

function citeAuthor(term) {
  const typed = String(term || '').replace(/[_-]+/g, ' ').trim();
  return typed && !/\d/.test(typed) ? typed.replace(/^./, (first) => first.toUpperCase()) : '';
}

function citeFieldPick(area, at, place) {
  const seat = () => area.citeView || area;
  let term = '';
  const live = () => area.value[at - 1] === '@' && area.selectionStart >= at && !/\s/.test(area.value.slice(at, area.selectionStart));
  const put = (key) => {
    stop();
    if (!area.isConnected || area.value[at - 1] !== '@') return;
    const cite = flowCiteSource(citeStart(place, key));
    area.value = `${area.value.slice(0, at - 1)}${cite}${area.value.slice(at + term.length)}`;
    area.focus();
    area.setSelectionRange(at - 1 + cite.length, at - 1 + cite.length);
    area.dispatchEvent(new Event('input'));
  };
  const stop = citeFollow(area, {
    live,
    word: () => (term = area.value.slice(at, area.selectionStart)),
    open: () => flowPickList(seat(), srcPickItems(), {
      typed: true,
      add: { label: 'Add a new source', run: (text) => openSourceLookup({ author: citeAuthor(text), onInsert: put }) },
      onPick: (item) => put(item.key),
      onCancel: () => area.isConnected && area.focus({ preventScroll: true }),
    }),
  });
}

function citeFollow(area, { live, word, open }) {
  open();
  const box = FLOW.pop;
  const gone = () => !box || !box.isConnected || box.classList.contains('leaving') || FLOW.pop !== box;
  const keys = (event) => {
    if (event.target !== area && event.target !== area.citeView) return;
    if (gone()) {
      stop();
      return;
    }
    if (!['ArrowDown', 'ArrowUp', 'Enter', 'Escape', 'Tab'].includes(event.key)) return;
    if ((event.key === 'Enter' || event.key === 'Tab') && box.pickAt() < 0) {
      stop();
      flowPopClose();
      return;
    }
    event.preventDefault();
    event.stopPropagation();
    if (event.key === 'Escape') stop();
    box.pickInput.dispatchEvent(new KeyboardEvent('keydown', { key: event.key === 'Tab' ? 'Enter' : event.key, bubbles: true }));
  };
  const sync = () => {
    if (gone() || !live()) {
      stop();
      if (box && FLOW.pop === box) flowPopClose();
      return;
    }
    box.pickInput.value = word();
    box.pickInput.dispatchEvent(new Event('input'));
    if (box.pickNone && box.pickNone()) {
      stop();
      flowPopClose();
    }
  };
  const stop = () => {
    area.removeEventListener('input', sync);
    document.removeEventListener('keydown', keys, true);
  };
  area.addEventListener('input', sync);
  document.addEventListener('keydown', keys, true);
  return stop;
}

function citePieces(text) {
  const words = (part) => part.split(/(\\\\(?=[ \t]*\n))/).flatMap((bit, index) => (index % 2 ? [{ kind: 'line', src: bit }] : citeRuns(bit)));
  const inline = (part) => mathRuns(part).flatMap((run) => (run.tex === undefined ? words(run.text) : [{ kind: 'math', src: `$${run.tex}$` }]));
  return String(text || '').split(CITE_BLOCK).flatMap((part, index) => (index % 2 ? [{ kind: 'math', src: part }] : inline(part)));
}

function citeRuns(text) {
  const out = [];
  let from = 0;
  const known = (key) => Boolean((S.sources && S.sources[key]) || (S.labels && S.labels[key]));
  for (const hit of String(text || '').matchAll(/\[-?@[^[\]]+\](?:\{[^{}\n]*\})?|(?<![\w@[;-])@([A-Za-z][\w:.-]*\w)(?: ?\[[^[\]]+\])?/g)) {
    let src = hit[0];
    let kind = 'cite';
    if (hit[1]) {
      if (!known(hit[1])) continue;
      if (!(S.sources && S.sources[hit[1]])) {
        kind = 'ref';
        src = `@${hit[1]}`;
      }
    } else if (!flowCiteParse(src)) continue;
    if (hit.index > from) out.push({ text: text.slice(from, hit.index) });
    out.push({ kind, src });
    from = hit.index + src.length;
  }
  if (from < text.length) out.push({ text: text.slice(from) });
  return out;
}

const CITE_GAP = '\u200b';

function citeDress(area) {
  if (area.citeDressed) return;
  area.citeDressed = true;
  const proto = area instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const store = Object.getOwnPropertyDescriptor(proto, 'value');
  const bare = (text) => text.replaceAll(CITE_GAP, '');
  let view = null;
  let place = '';
  const read = () => [...view.childNodes].map((node) => (node.nodeType === 3 ? bare(node.data) : node.dataset && node.dataset.src ? node.dataset.src : node.nodeName === 'BR' ? '' : bare(node.textContent))).join('');
  const sizeOf = (node) => (node.nodeType === 3 ? bare(node.data).length : node.dataset && node.dataset.src ? node.dataset.src.length : 0);
  const caretAt = (container, offset) => {
    let total = 0;
    const kids = [...view.childNodes];
    if (container === view) return kids.slice(0, offset).reduce((sum, node) => sum + sizeOf(node), 0);
    for (const node of kids) {
      if (node === container) return total + bare(node.data.slice(0, offset)).length;
      if (node.contains(container)) return total + sizeOf(node);
      total += sizeOf(node);
    }
    return total;
  };
  const selected = () => {
    const pick = getSelection();
    if (!pick.rangeCount || !view.contains(pick.anchorNode)) return null;
    const range = pick.getRangeAt(0);
    return [caretAt(range.startContainer, range.startOffset), caretAt(range.endContainer, range.endOffset)];
  };
  const spotOf = (index) => {
    let left = index;
    const kids = [...view.childNodes];
    for (const node of kids) {
      const size = sizeOf(node);
      if (node.nodeType === 3 && left <= size) {
        const lead = node.data.startsWith(CITE_GAP) ? 1 : 0;
        return [node, Math.min(node.data.length, left + lead)];
      }
      left -= size;
      if (left < 0) break;
    }
    return [view, kids.length];
  };
  const aim = (from, to) => {
    const range = document.createRange();
    range.setStart(...spotOf(from));
    range.setEnd(...spotOf(to));
    getSelection().removeAllRanges();
    getSelection().addRange(range);
  };
  const face = (node) => {
    const { src } = node.dataset;
    if (node.dataset.kind === 'line') {
      node.textContent = '\u21b5';
      node.title = 'New line';
      return;
    }
    if (node.dataset.kind === 'math') {
      const math = citeMathParts(src);
      node.innerHTML = mathHtml(math.tex, math.block) || citeEsc(src);
      node.classList.toggle('block', math.block);
      return;
    }
    const parts = node.dataset.kind === 'cite' ? flowCiteParse(src) : null;
    node.innerHTML = parts ? citeSafe(citeHtmlOf(parts)) : citeEsc((S.labels && S.labels[src.slice(1)]) || src);
  };
  const chipOf = (piece) => {
    const node = h('span', { class: `cite-chip ${piece.kind}`, contenteditable: 'false', 'data-kind': piece.kind, 'data-src': piece.src });
    face(node);
    if (['ref', 'line'].includes(piece.kind)) return node;
    node.addEventListener('mousedown', (event) => event.preventDefault());
    node.addEventListener('click', () => {
      if (area.citeEdit) {
        const kids = [...view.childNodes];
        area.citeEdit(store.get.call(area), kids.slice(0, kids.indexOf(node)).reduce((sum, one) => sum + sizeOf(one), 0), node.dataset.src);
        return;
      }
      (piece.kind === 'math' ? citeMath : citeOpenFor)(node, node.dataset.src, place, {
        write: (next) => {
          if (!node.isConnected || node.dataset.src === next) return;
          node.dataset.src = next;
          face(node);
          push();
        },
        remove: () => {
          node.remove();
          push();
          area.focus({ preventScroll: true });
        },
        done: () => {
          if (area.isConnected && !matchMedia('(pointer: coarse)').matches) area.focus({ preventScroll: true });
        },
      });
    });
    return node;
  };
  const fill = () => {
    const nodes = [];
    citePieces(store.get.call(area)).forEach((piece) => {
      if (piece.text !== undefined) {
        nodes.push(document.createTextNode(piece.text));
        return;
      }
      if (!nodes.length || nodes[nodes.length - 1].nodeType !== 3) nodes.push(document.createTextNode(CITE_GAP));
      nodes.push(chipOf(piece));
    });
    if (nodes.length && nodes[nodes.length - 1].nodeType !== 3) nodes.push(document.createTextNode(CITE_GAP));
    view.replaceChildren(...nodes);
  };
  const push = (data = null) => {
    const text = read();
    store.set.call(area, text);
    const at = selected();
    if (at) proto.setSelectionRange.call(area, at[0], at[1]);
    area.dispatchEvent(new InputEvent('input', { bubbles: true, data }));
  };
  const make = () => {
    view = h('div', { class: `cite-view ${area.className}`, contenteditable: 'plaintext-only', role: 'textbox', spellcheck: area.getAttribute('spellcheck') || 'false', 'aria-label': area.getAttribute('aria-label') || area.placeholder || '' });
    if (area.style.textIndent) view.style.textIndent = area.style.textIndent;
    place = area.dataset.place || citeFieldPlace(area);
    area.citeView = view;
    view.addEventListener('input', (event) => push(event.data));
    view.addEventListener('keydown', (event) => {
      const at = selected();
      if (at) proto.setSelectionRange.call(area, at[0], at[1]);
      const twin = new KeyboardEvent('keydown', { key: event.key, code: event.code, ctrlKey: event.ctrlKey, metaKey: event.metaKey, shiftKey: event.shiftKey, altKey: event.altKey, bubbles: true, cancelable: true });
      event.stopPropagation();
      const before = store.get.call(area);
      if (area.dispatchEvent(twin)) return;
      event.preventDefault();
      if (view && store.get.call(area) !== before) {
        fill();
        aim(area.selectionStart, area.selectionEnd);
      }
    });
    fill();
    area.after(view);
    area.hidden = true;
  };
  const sync = () => {
    if (!area.parentElement) return;
    const wants = citePieces(store.get.call(area)).filter((piece) => piece.kind).length;
    if (wants && !view) {
      const focused = document.activeElement === area;
      const at = [area.selectionStart, area.selectionEnd];
      make();
      if (focused) {
        view.focus({ preventScroll: true });
        aim(at[0], at[1]);
      }
    } else if (!wants && view) {
      const at = document.activeElement === view ? selected() : null;
      view.remove();
      view = null;
      area.citeView = null;
      area.hidden = false;
      if (at) {
        proto.focus.call(area, { preventScroll: true });
        proto.setSelectionRange.call(area, at[0], at[1]);
      }
    } else if (view && (read() !== store.get.call(area) || view.querySelectorAll('.cite-chip').length !== wants)) {
      const at = document.activeElement === view ? selected() : null;
      fill();
      if (at) aim(at[0], at[1]);
    }
  };
  Object.defineProperty(area, 'value', {
    configurable: true,
    get: () => store.get.call(area),
    set: (text) => {
      store.set.call(area, text);
      sync();
    },
  });
  area.focus = (options) => (view ? view.focus(options) : proto.focus.call(area, options));
  area.blur = () => (view ? view.blur() : proto.blur.call(area));
  area.setSelectionRange = (from, to, way) => {
    proto.setSelectionRange.call(area, from, to, way);
    if (view && document.activeElement === view) aim(from, to);
  };
  area.select = () => area.setSelectionRange(0, store.get.call(area).length);
  area.addEventListener('input', sync);
  queueMicrotask(sync);
}

function citeSourceField(row) {
  const area = row.querySelector('textarea, input[type=text]');
  const field = area && area.closest('.field');
  if (!field) return;
  const put = (key) => {
    if (!area.isConnected) return;
    const cite = flowCiteSource(citeStart(citeFieldPlace(area), key));
    area.value = cite;
    area.dispatchEvent(new Event('input'));
    area.focus({ preventScroll: true });
    area.setSelectionRange(cite.length, cite.length);
  };
  const add = { label: 'Add a new source', run: (term) => openSourceLookup({ author: citeAuthor(term), onInsert: put }) };
  const open = h('button', { type: 'button', class: 'cite-open', title: 'Choose a source', 'aria-label': 'Choose a source', html: icon('chevron', 15) });
  flowPress(open, () => flowPickList(field, srcPickItems(), { focus: 'now', add, onPick: (item) => put(item.key), onCancel: () => area.focus({ preventScroll: true }) }));
  field.classList.add('cite-field');
  field.append(open);
  let following = false;
  area.addEventListener('input', (event) => {
    const words = area.value.trim();
    if (!event.isTrusted || area.citeView || words.length < 2 || words.includes('@') || (following && FLOW.pop && FLOW.pop.isConnected)) return;
    if (!srcBook().rows.some((one) => srcMatches(one, words))) return;
    following = true;
    citeFollow(area, {
      live: () => !area.citeView && area.value.trim().length > 1 && !area.value.includes('@'),
      word: () => area.value.trim(),
      open: () => flowPickList(field, srcPickItems(), { typed: true, start: -1, term: words, onPick: (item) => put(item.key), onCancel: () => {} }),
    });
  });
}

const citePlainLine = textLine;

textLine = function (label, model, key) {
  const row = citePlainLine.apply(this, arguments);
  if (key === 'source') citeSourceField(row);
  return row;
};
