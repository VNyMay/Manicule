const CITE_PLACES = {
  body: ['brackets', 'sentence', 'full', 'title', 'titlelink', 'link', 'year'],
  note: ['full', 'brackets', 'sentence', 'title', 'titlelink', 'link'],
  caption: ['brackets', 'sentence', 'title', 'by', 'adapted', 'data', 'full'],
  source: ['full', 'by', 'photo', 'adapted', 'courtesy', 'prefix'],
  data: ['full', 'data', 'adapted', 'by', 'courtesy', 'prefix'],
  credit: ['sentence', 'full', 'title', 'by', 'brackets'],
  cover: ['by', 'photo', 'courtesy', 'full', 'prefix'],
};

const CITE_WORDS = { full: 'Full', title: 'Title', titlelink: 'Linked title', link: 'Link', by: 'By', adapted: 'Adapted', data: 'Data', courtesy: 'Courtesy', photo: 'Photo', prefix: 'Custom' };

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

function citeLocator(page) {
  const style = citeStyle();
  let text = String(page || '').trim();
  if (!text) return '';
  const bare = style === 'mla' || style === 'chicago';
  if (bare) text = text.replace(/^pp?\.\s*/i, '');
  if (/^[\d\-–]+$/.test(text)) {
    const span = text.replace(/\s*[-\u2013\u2014]+\s*/g, '\u2013');
    return bare ? span : `${span.includes('–') ? 'pp.' : 'p.'} ${span}`;
  }
  return text;
}

function citeWithPage(text, form, page) {
  const loc = citeLocator(page);
  if (!loc || !text) return text;
  if (citeStyle() === 'mla') return form === 'sentence' ? `${text} (${loc})` : text.replace(/\)$/, ` ${loc})`);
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
    if (FLOW.root) FLOW.root.querySelectorAll('.fchip.cite.cform').forEach((dom) => flowCitePaint(dom, dom.textContent));
  });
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

function citeSlot(place, key) {
  const sample = citeSample(key);
  return `${place}${sample && sample.site ? ':image' : ''}`;
}

function citeDefault(place, key) {
  const list = CITE_PLACES[place] || CITE_PLACES.body;
  const kept = citeMemory()[citeSlot(place, key)];
  if (kept && list.includes(kept)) return kept;
  const sample = citeSample(key);
  if (sample && sample.site && list.includes('by') && (place === 'source' || place === 'cover')) return 'by';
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

function citeSegments(box, parts, place, { pick, moved, reset = null }) {
  const seg = h('div', { class: 'fcite-forms segments has-thumb', role: 'radiogroup', 'aria-label': 'Form' });
  const thumb = h('span', { class: 'seg-thumb' });
  const look = h('div', { class: 'fcite-look' });
  const font = typeof docFont === 'function' ? docFont() : '';
  if (font) look.style.fontFamily = font;
  const key = () => parts.items[0] && parts.items[0].key;
  const state = { list: citeChoices(parts, place), at: 0, buttons: [], drawn: '', touched: false };
  state.at = Math.max(0, state.list.indexOf(citeFormOf(parts)));
  const glide = () => {
    const on = state.buttons[state.at];
    if (!on || !on.offsetWidth) return;
    thumb.style.left = `${on.offsetLeft}px`;
    thumb.style.top = `${on.offsetTop}px`;
    thumb.style.width = `${on.offsetWidth}px`;
    thumb.style.height = `${on.offsetHeight}px`;
  };
  const paintLook = () => {
    const form = state.list[state.at];
    const html = CITE_SHORT.has(form) ? '' : citeLook(form, parts);
    if (look.innerHTML === html && look.hidden === !html) return;
    const before = box.isConnected ? box.getBoundingClientRect().height : 0;
    const shown = !look.hidden;
    look.innerHTML = html;
    look.hidden = !html;
    if (box.isConnected && before && typeof tierRich === 'function' && TIER.level !== 'lite') {
      const after = box.getBoundingClientRect().height;
      const zoom = parseFloat(getComputedStyle(box).zoom) || 1;
      if (Math.abs(after - before) > 1) box.animate([{ height: `${before / zoom}px` }, { height: `${after / zoom}px` }], { duration: tierPace(320, 200), easing: motionEase('spring') });
      if (html) look.animate(shown ? [{ opacity: 0.35, transform: 'translateY(3px)' }, { opacity: 1, transform: 'none' }] : [{ opacity: 0 }, { opacity: 1 }], { duration: tierPace(240, 160), easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
    }
  };
  const words = (form) => (CITE_SHORT.has(form) ? citeShort(form, key(), parts.items[0].page) : form === 'prefix' ? parts.prefix || citePrefixKept() || CITE_WORDS.prefix : CITE_WORDS[form]);
  const draw = () => {
    const drawn = JSON.stringify(state.list.map((form) => [form, words(form)]));
    if (drawn === state.drawn && state.buttons.length) {
      state.buttons.forEach((button, index) => {
        button.title = citeBare(citeLook(state.list[index], parts));
      });
      return;
    }
    const focused = state.buttons.indexOf(document.activeElement);
    state.drawn = drawn;
    state.buttons = state.list.map((form, index) => {
      const button = h('button', { type: 'button', class: `fcite-form${index === state.at ? ' on' : ''}${String(words(form) || '').length > 15 ? ' wide' : ''}`, role: 'radio', 'aria-checked': String(index === state.at), 'data-form': form, tabindex: index === state.at ? '0' : '-1', title: citeBare(citeLook(form, parts)) }, h('span', { text: words(form) }));
      flowPress(button, () => {
        state.at = state.buttons.indexOf(button);
        state.touched = true;
        mark();
        pick(form);
      });
      return button;
    });
    seg.replaceChildren(thumb, ...state.buttons);
    if (focused >= 0 && state.buttons[state.at]) state.buttons[state.at].focus({ preventScroll: true });
  };
  const mark = () => {
    const focused = state.buttons.includes(document.activeElement);
    state.buttons.forEach((button, index) => {
      button.classList.toggle('on', index === state.at);
      button.setAttribute('aria-checked', String(index === state.at));
      button.tabIndex = index === state.at ? 0 : -1;
    });
    if (focused && state.buttons[state.at]) state.buttons[state.at].focus({ preventScroll: true });
    glide();
    paintLook();
    if (moved) moved(state.list[state.at]);
  };
  draw();
  paintLook();
  if (typeof ResizeObserver === 'function') new ResizeObserver(glide).observe(seg);
  requestAnimationFrame(() => {
    glide();
    requestAnimationFrame(() => seg.classList.add('ready'));
  });
  const ui = {
    seg,
    look,
    current: () => state.list[state.at],
    move: (step) => {
      const count = state.list.length;
      state.at = step === Infinity ? count - 1 : step === -Infinity ? 0 : (state.at + step + count) % count;
      state.touched = true;
      mark();
    },
    refresh: () => {
      const now = state.list[state.at];
      state.list = citeChoices(parts, place);
      state.at = Math.max(0, state.list.indexOf(now));
      draw();
      mark();
    },
  };
  FLOW.citeWaiting = () => {
    if (!box.isConnected || box.classList.contains('leaving')) return true;
    const ready = !!citeSample(key());
    if (ready && reset && !state.touched) {
      const form = citeDefault(place, key());
      if (form !== citeFormOf(parts)) {
        reset(form);
        state.list = citeChoices(parts, place);
        state.at = Math.max(0, state.list.indexOf(form));
      }
    }
    ui.refresh();
    return false;
  };
  return ui;
}

function citeSwitch(parts, onChange) {
  const box = h('input', { type: 'checkbox', class: 'fcite-list' });
  box.checked = !parts.unlisted;
  box.setAttribute('aria-label', 'List in Sources');
  box.addEventListener('change', () => onChange(box.checked));
  if (typeof switchMotion === 'function') switchMotion(box);
  return h('label', { class: 'fcite-switch field' }, h('span', { text: 'List in Sources' }), box);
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
    if (event.key === 'Enter' && event.target.matches && event.target.matches('button:not(.fcite-form)')) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      cancel();
    } else if (event.key === 'Enter') {
      event.preventDefault();
      confirm(ui ? ui.current() : null);
    } else if (ui && !typing && ['ArrowLeft', 'ArrowUp', 'ArrowRight', 'ArrowDown', 'Home', 'End'].includes(event.key)) {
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
      if (FLOW.pop !== box || box.classList.contains('leaving') || !document.hasFocus() || box.contains(document.activeElement)) return;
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

function citeAreaCarry(area, typed) {
  const from = area.selectionStart;
  const to = area.selectionEnd;
  if (typed === 'Backspace' || typed === 'Delete') {
    const start = from === to && typed === 'Backspace' ? Math.max(0, from - 1) : from;
    const end = from === to && typed === 'Delete' ? Math.min(area.value.length, to + 1) : to;
    area.setRangeText('', start, end, 'end');
  } else area.setRangeText(typed, from, to, 'end');
  area.dispatchEvent(new InputEvent('input', { bubbles: true, data: typed.length === 1 ? typed : null, inputType: typed.length === 1 ? 'insertText' : 'deleteContentBackward' }));
}

function flowCiteMergeAt(pos) {
  const { state } = FLOW.editor;
  const node = state.doc.nodeAt(pos);
  if (!node || node.type.name !== 'chip' || node.attrs.kind !== 'cite') return pos;
  const mine = flowCiteParse(node.attrs.src);
  if (!mine || mine.sentence || mine.kind || mine.hideName) return pos;
  let gap = 0;
  let before = state.doc.resolve(pos).nodeBefore;
  if (before && before.isText && before.text === ' ') {
    gap = 1;
    before = state.doc.resolve(pos - 1).nodeBefore;
  }
  if (!before || before.type.name !== 'chip' || before.attrs.kind !== 'cite') return pos;
  const theirs = flowCiteParse(before.attrs.src);
  if (!theirs || theirs.sentence || theirs.kind || theirs.unlisted !== mine.unlisted) return pos;
  const at = pos - gap - 1;
  const keys = new Set(theirs.items.map((item) => item.key));
  const parts = { items: [...theirs.items, ...mine.items.filter((item) => !keys.has(item.key))], sentence: false, hideName: false, kind: '', unlisted: theirs.unlisted, prefix: null, link: false };
  const src = flowCiteSource(parts);
  const tr = state.tr.delete(at + 1, pos + 1).setNodeMarkup(at, null, { ...before.attrs, src, label: flowCiteLabel(src, parts) });
  FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, at + 1)));
  return at;
}

function flowCiteFresh(at) {
  citeHush();
  requestAnimationFrame(() => {
    const dom = FLOW.editor.view.nodeDOM(at);
    if (dom && dom.nodeType === 1) flowCiteCard(dom, at, false, true);
  });
}

function flowCiteCard(anchor, pos, focusPage = false, fresh = false) {
  const node = FLOW.editor.state.doc.nodeAt(pos);
  const parts = node && flowCiteParse(node.attrs.src);
  if (!parts) return flowCitePop(anchor, { pos, remove: () => flowCiteRemove(pos) });
  flowPopClose();
  citeHush();
  const place = 'body';
  const box = h('div', { class: `fmenu fcite${fresh ? ' fresh' : ''}`, tabindex: '-1', role: 'dialog', 'aria-label': 'Citation' });
  const write = () => {
    const live = FLOW.editor.state.doc.nodeAt(pos);
    if (!live || live.type.name !== 'chip') return;
    if (!parts.items.length) {
      flowCiteRemove(pos);
      return;
    }
    const src = flowCiteSource(parts);
    if (src === live.attrs.src) return;
    const { selection } = FLOW.editor.state;
    const after = selection.from === pos + 1 || selection.to === pos + 1 || (selection.from <= pos && selection.to >= pos + 1);
    const tr = FLOW.editor.state.tr.setNodeMarkup(pos, null, { ...live.attrs, src, label: flowCiteLabel(src, parts) });
    if (after) tr.setSelection(TT.TextSelection.create(tr.doc, pos + 1));
    FLOW.editor.view.dispatch(tr);
  };
  const back = () => {
    if (FLOW.editor.state.doc.nodeAt(pos)) FLOW.editor.chain().setTextSelection(pos + 1).focus().run();
    else FLOW.editor.commands.focus();
  };
  const finish = () => {
    clearTimeout(FLOW.citeTimer);
    write();
    flowPopClose();
    back();
  };
  const carry = (typed) => {
    finish();
    citeCarry(typed);
  };
  const reopen = (focus) => setTimeout(() => {
    const dom = FLOW.editor.view.nodeDOM(pos);
    flowCiteCard(dom && dom.nodeType === 1 ? dom : anchor, pos, focus);
  }, 0);
  const pick = (keep) => {
    flowPopClose();
    flowCitePop(anchor, { pos, remove: () => flowCiteRemove(pos), keep });
  };
  let ui = null;
  const inputs = [];
  const rows = parts.items.map((item, index) => {
    const source = h('button', { type: 'button', class: 'fcite-source list-row', title: 'Change the source' }, h('span', { class: 'fcite-icon', html: icon('bibliography', 15) }), h('span', { class: 'fcite-name', text: flowCiteTitle(item.key) }), h('span', { class: 'fcite-change', html: icon('chevron', 13) }));
    flowPress(source, () => {
      pick((key) => {
        item.key = key;
        write();
        reopen(false);
      });
    });
    const page = h('input', { type: 'text', class: 'fpop-input fcite-page', placeholder: 'Page', spellcheck: 'false', value: item.page });
    page.setAttribute('aria-label', 'Page');
    page.hidden = parts.items.length === 1 && !CITE_PAGED.has(citeFormOf(parts));
    inputs.push(page);
    page.addEventListener('input', () => {
      item.page = page.value;
      if (ui) ui.refresh();
      clearTimeout(FLOW.citeTimer);
      FLOW.citeTimer = setTimeout(write, 300);
    });
    page.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter' && event.key !== 'Escape') return;
      event.stopPropagation();
      event.preventDefault();
      if (event.key === 'Enter' && ui && ui.current() !== citeFormOf(parts)) ui.confirm();
      else finish();
    });
    const row = h('div', { class: 'fcite-item' }, source, page);
    if (typeof openSourcePeek === 'function' && item.key) {
      const peek = h('button', { type: 'button', class: 'fcite-peek round small', title: 'Open the source', html: icon('eye', 14) });
      flowPress(peek, () => {
        const from = row.getBoundingClientRect();
        flowPopClose();
        openSourcePeek(item.key, from);
      });
      row.append(peek);
    }
    if (parts.items.length > 1) {
      const drop = h('button', { type: 'button', class: 'fcite-drop round small danger', title: 'Take this source out', html: icon('close', 14) });
      flowPress(drop, () => {
        parts.items.splice(index, 1);
        write();
        reopen(false);
      });
      row.append(drop);
    }
    return row;
  });
  box.append(...rows);
  if (parts.items.length > 1 || (!fresh && citeFormOf(parts) === 'brackets')) {
    const more = h('button', { type: 'button', class: 'fcite-more pill quiet small', html: `${icon('plus', 14)}<span>Add another source</span>` });
    flowPress(more, () => {
      pick((key) => {
        if (!parts.items.some((item) => item.key === key)) parts.items.push({ key, page: '' });
        citeFormSet(parts, 'brackets');
        write();
        reopen('last');
      });
    });
    box.append(more);
  }
  let prefix = null;
  if (parts.items.length === 1) {
    const apply = (form, close) => {
      citeFormSet(parts, form);
      if (form === 'prefix') {
        parts.prefix = (prefix && prefix.value.trim()) || parts.prefix || citePrefixKept() || 'Image:';
        localStorage.setItem('studio.citePrefix', parts.prefix);
      }
      if (fresh) citeRemember(place, parts.items[0].key, form);
      if (close) finish();
      else write();
    };
    ui = citeSegments(box, parts, place, {
      pick: (form) => (form === 'prefix' ? apply(form, false) : apply(form, true)),
      moved: (form) => {
        if (prefix) prefix.hidden = form !== 'prefix';
        inputs[0].hidden = !CITE_PAGED.has(form);
      },
      reset: fresh
        ? (form) => {
            citeFormSet(parts, form);
            if (form === 'prefix') parts.prefix = citePrefixKept() || 'Image:';
            write();
          }
        : null,
    });
    prefix = h('input', { type: 'text', class: 'fpop-input fcite-prefix', placeholder: 'Image:', spellcheck: 'false', value: parts.prefix || citePrefixKept() });
    prefix.setAttribute('aria-label', 'Custom');
    prefix.hidden = ui.current() !== 'prefix';
    prefix.addEventListener('input', () => {
      parts.prefix = prefix.value;
      ui.refresh();
    });
    box.append(ui.seg, ui.look, prefix);
    ui.confirm = () => {
      const form = ui.current();
      if (form !== citeFormOf(parts) || form === 'prefix') apply(form, true);
      else finish();
    };
    citeKeys(box, ui, { confirm: () => ui.confirm(), cancel: () => finish(), carry });
  } else citeKeys(box, null, { confirm: () => finish(), cancel: () => finish(), carry });
  const remove = h('button', { type: 'button', class: 'fcite-remove round small danger', title: 'Remove citation', html: icon('trash', 15) });
  flowPress(remove, () => {
    flowPopClose();
    flowCiteRemove(pos);
  });
  const listed = citeSwitch(parts, (on) => {
    parts.unlisted = !on;
    write();
    if (ui) ui.refresh();
  });
  box.append(h('div', { class: 'fcite-foot' }, listed, remove));
  flowPlacePop(box, anchor);
  if (focusPage && inputs.length) setTimeout(() => (focusPage === 'last' ? inputs[inputs.length - 1] : inputs[0]).focus(), 30);
  else setTimeout(() => box.isConnected && box.focus({ preventScroll: true }), 30);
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
  const live = state.doc.nodeAt(pos);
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
    FLOW.popSave = () => {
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

function citeOpenFor(anchor, src, place, { write, done, fresh = true, remove = null, carry = null }) {
  const parts = flowCiteParse(src);
  if (!parts) return;
  flowPopClose();
  citeHush();
  const box = h('div', { class: `fmenu fpop fcite${fresh ? ' fresh' : ''} field-cite`, tabindex: '-1', role: 'dialog', 'aria-label': 'Citation' });
  const put = () => write(flowCiteSource(parts), parts);
  const finish = () => {
    put();
    flowPopClose();
    done();
  };
  let prefix = null;
  const apply = (form, close) => {
    citeFormSet(parts, form);
    if (form === 'prefix') {
      parts.prefix = (prefix && prefix.value.trim()) || parts.prefix || citePrefixKept() || 'Image:';
      localStorage.setItem('studio.citePrefix', parts.prefix);
    }
    if (fresh) citeRemember(place, parts.items[0].key, form);
    if (close) finish();
    else put();
  };
  const ui = citeSegments(box, parts, place, {
    pick: (form) => apply(form, form !== 'prefix'),
    moved: (form) => {
      if (prefix) prefix.hidden = form !== 'prefix';
    },
    reset: fresh
      ? (form) => {
          citeFormSet(parts, form);
          if (form === 'prefix') parts.prefix = citePrefixKept() || 'Image:';
          put();
        }
      : null,
  });
  prefix = h('input', { type: 'text', class: 'fpop-input fcite-prefix', placeholder: 'Image:', spellcheck: 'false', value: parts.prefix || citePrefixKept() });
  prefix.setAttribute('aria-label', 'Custom');
  prefix.hidden = ui.current() !== 'prefix';
  prefix.addEventListener('input', () => {
    parts.prefix = prefix.value;
    ui.refresh();
  });
  const listed = citeSwitch(parts, (on) => {
    parts.unlisted = !on;
    put();
    ui.refresh();
  });
  const foot = h('div', { class: 'fcite-foot' }, listed);
  if (remove) {
    const drop = h('button', { type: 'button', class: 'fcite-remove round small danger', title: 'Remove citation', html: icon('trash', 15) });
    flowPress(drop, () => {
      flowPopClose();
      remove();
    });
    foot.append(drop);
  }
  box.append(ui.seg, ui.look, prefix, foot);
  citeKeys(box, ui, {
    confirm: (form) => (form ? apply(form, true) : finish()),
    cancel: () => finish(),
    carry: (typed) => {
      put();
      flowPopClose();
      if (carry) carry(typed);
      else done();
    },
  });
  flowPlacePop(box, anchor);
  citeLift(box, anchor);
  setTimeout(() => box.isConnected && box.focus({ preventScroll: true }), 30);
}

function citeFieldChooser(area, start, place) {
  const found = area.value.slice(start).match(/^\[[^\]]+\](?:\{[^{}]*\})?/);
  if (!found) return;
  let src = found[0];
  const done = () => {
    if (!area.isConnected) return;
    area.focus({ preventScroll: true });
    area.setSelectionRange(start + src.length, start + src.length);
  };
  citeOpenFor(area, src, place, {
    write: (next) => {
      if (!area.isConnected || area.value.slice(start, start + src.length) !== src) return;
      area.value = `${area.value.slice(0, start)}${next}${area.value.slice(start + src.length)}`;
      src = next;
      area.setSelectionRange(start + next.length, start + next.length);
      area.dispatchEvent(new Event('input'));
    },
    done,
    carry: (typed) => {
      done();
      if (area.isConnected) citeAreaCarry(area, typed);
    },
  });
}

function citeNodeChooser(node, place, fresh = false) {
  const done = () => {
    if (typeof restoreSelection === 'function' && node.isConnected) restoreSelection();
  };
  citeOpenFor(node, node.dataset.src, place, {
    fresh,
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

function flowNoteCite(pos, text, caret) {
  const anchor = () => {
    const dom = FLOW.editor.view.nodeDOM(pos);
    return dom && dom.nodeType === 1 ? dom : flowCaretAnchor();
  };
  const setNote = (body) => {
    const live = FLOW.editor.state.doc.nodeAt(pos);
    if (!live || live.attrs.kind !== 'note') return;
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(pos, null, { ...live.attrs, src: `^[${flowNoteText(body.trim())}]` }));
  };
  const back = (body, at) => {
    const dom = anchor();
    flowInputPop(dom, { value: body, multiline: true, caret: at, cite: (next, spot) => flowNoteCite(pos, next, spot), onDone: (value) => (value.trim() ? setNote(value) : flowCiteRemove(pos)), onRemove: () => flowCiteRemove(pos) });
  };
  const plainText = `${text.slice(0, caret - 1)}${text.slice(caret)}`;
  if (plainText.trim()) setNote(plainText);
  const sources = S.sources || {};
  const items = Object.keys(sources).map((key) => ({ key, label: String((sources[key] && (sources[key].label || sources[key].title)) || sources[key] || key).slice(0, 90), hint: '' }));
  flowPickList(anchor(), items, {
    empty: 'No sources yet',
    focus: 'now',
    onCancel: () => back(plainText, caret - 1),
    onPick: (item) => {
      let cite = flowCiteSource(citeStart('note', item.key));
      let body = `${text.slice(0, caret - 1)}${cite}${text.slice(caret)}`;
      setNote(body);
      citeOpenFor(anchor(), cite, 'note', {
        write: (next) => {
          body = `${body.slice(0, caret - 1)}${next}${body.slice(caret - 1 + cite.length)}`;
          cite = next;
          setNote(body);
        },
        done: () => back(body, caret - 1 + cite.length),
        carry: (typed) => {
          const at = caret - 1 + cite.length;
          const text = typed.length === 1 ? typed : '';
          body = typed === 'Backspace' ? `${body.slice(0, caret - 1)}${body.slice(at)}` : `${body.slice(0, at)}${text}${body.slice(typed === 'Delete' ? at + 1 : at)}`;
          if (body.trim()) setNote(body);
          back(body, typed === 'Backspace' ? caret - 1 : at + text.length);
        },
      });
    },
  });
}

function citeFieldPick(area, at, place) {
  const sources = S.sources || {};
  const entries = typeof srcEntries === 'function' ? srcEntries() : {};
  const items = Object.keys(sources).map((key) => ({ key, label: String((sources[key] && (sources[key].label || sources[key].title)) || sources[key] || key).slice(0, 90), hint: inlinePlain(entries[key] && entries[key].title).slice(0, 48) }));
  let term = '';
  let box = null;
  const keys = (event) => {
    if (event.target !== area) return;
    if (!box || !box.isConnected || box.classList.contains('leaving')) return stop();
    if (!['ArrowDown', 'ArrowUp', 'Enter', 'Escape', 'Tab'].includes(event.key)) return;
    event.preventDefault();
    event.stopPropagation();
    box.pickInput.dispatchEvent(new KeyboardEvent('keydown', { key: event.key === 'Tab' ? 'Enter' : event.key, bubbles: true }));
  };
  const sync = () => {
    const caret = area.selectionStart;
    if (!box || !box.isConnected || box.classList.contains('leaving') || area.value[at - 1] !== '@' || caret < at || /\s/.test(area.value.slice(at, caret))) {
      stop();
      if (box && FLOW.pop === box) flowPopClose();
      return;
    }
    term = area.value.slice(at, caret);
    box.pickInput.value = term;
    box.pickInput.dispatchEvent(new Event('input'));
  };
  const stop = () => {
    area.removeEventListener('input', sync);
    document.removeEventListener('keydown', keys, true);
  };
  const put = (key) => {
    stop();
    if (!area.isConnected || area.value[at - 1] !== '@') return;
    const cite = flowCiteSource(citeStart(place, key));
    area.value = `${area.value.slice(0, at - 1)}${cite}${area.value.slice(at + term.length)}`;
    area.focus();
    area.setSelectionRange(at - 1 + cite.length, at - 1 + cite.length);
    area.dispatchEvent(new Event('input'));
    citeFieldChooser(area, at - 1, place);
  };
  let extra = null;
  if (typeof openSourceLookup === 'function') {
    extra = h('button', { type: 'button', class: 'pill ghost small', html: `${icon('plus', 14)}<span>Add source</span>` });
    extra.addEventListener('mousedown', (event) => {
      event.preventDefault();
      stop();
      flowPopClose();
      openSourceLookup({ author: term && !/\d/.test(term) ? term.replace(/^./, (first) => first.toUpperCase()) : '', onInsert: (key) => put(key) });
    });
  }
  flowPickList(area, items, {
    empty: 'No sources yet',
    extra,
    focus: false,
    onPick: (item) => put(item.key),
    onCancel: () => {
      stop();
      if (area.isConnected) area.focus({ preventScroll: true });
    },
  });
  box = FLOW.pop;
  if (!box || !box.pickInput) return;
  box.pickInput.hidden = true;
  area.addEventListener('input', sync);
  document.addEventListener('keydown', keys, true);
}
