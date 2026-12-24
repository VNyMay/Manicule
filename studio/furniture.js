const FURN = { layer: null, edit: null, stale: null, hooked: false, link: null };
const FURN_SIDES = ['left', 'centre', 'right'];
const FURN_TOKEN = /Page \{page\} of \{pages\}|\{page\}(?: of \{pages\})?/g;
const FURN_FORMATS = [
  { value: '', label: '1', title: 'Numbers' },
  { value: 'roman', label: 'i', title: 'Small roman' },
  { value: 'Roman', label: 'I', title: 'Roman' },
  { value: 'letter', label: 'a', title: 'Letters' },
  { value: 'Letter', label: 'A', title: 'Capital letters' },
  { value: 'of', label: '1 of N', title: 'Page 1 of N' },
];

function furnValue(key) {
  return String((typeof headerValue === 'function' ? headerValue(key) : '') || '').trim();
}

function furnOff(key, fallback = 'yes') {
  return /^(no|off|false)$/i.test(furnValue(key) || fallback);
}

function furnParts(text) {
  const parts = String(text || '').split('|').map((part) => part.trim());
  if (parts.length === 1) return ['', parts[0], ''];
  if (parts.length === 2) return [parts[0], '', parts[1]];
  return parts.slice(0, 3);
}

function furnJoin(parts) {
  const [left, centre, right] = parts.map((part) => String(part || '').trim());
  if (!left && !centre && !right) return '';
  if (!left && !right) return centre;
  return `${left} | ${centre} | ${right}`.trim();
}

function furnPattern() {
  const format = furnValue('page-number-format');
  return format.includes('{n}') ? format : '{n}';
}

function furnSpot() {
  let value = furnValue('page-number-position').toLowerCase().replace('center', 'centre');
  if (FURN_SIDES.includes(value)) value = `bottom-${value}`;
  if (value === 'top' || value === 'bottom') value = `${value}-centre`;
  const [zone, side] = value.split('-');
  if (!['top', 'bottom'].includes(zone) || !FURN_SIDES.includes(side)) return { kind: 'footer', side: 'centre' };
  return { kind: zone === 'top' ? 'header' : 'footer', side };
}

function furnState() {
  const header = furnValue('header');
  const footer = furnValue('footer');
  const numbered = !furnOff('page-numbers');
  const spot = furnSpot();
  const token = furnPattern().replace('{n}', '{page}');
  for (const kind of ['header', 'footer']) {
    const parts = furnParts(kind === 'header' ? header : footer);
    const at = parts.findIndex((part) => /\{page\}/.test(part));
    if (at >= 0 && (kind === 'header' ? header : footer)) return { header, footer, numbered: true, inText: true, spot: { kind, side: FURN_SIDES[at] }, token };
  }
  const taken = spot.kind === 'header' ? header : footer;
  return { header, footer, numbered: numbered && !taken, inText: false, spot, token };
}

function furnShown(kind) {
  const state = furnState();
  const text = kind === 'header' ? state.header : state.footer;
  if (text) return text;
  if (state.numbered && state.spot.kind === kind) {
    const parts = ['', '', ''];
    parts[FURN_SIDES.indexOf(state.spot.side)] = state.token;
    return furnJoin(parts);
  }
  return '';
}

function furnHook() {
  if (FURN.hooked || !FLOW.editor) return;
  FURN.hooked = true;
  FLOW.editor.on('transaction', ({ transaction }) => {
    if (!transaction.docChanged || !FURN.layer) return;
    FURN.stale = S.pages;
    FURN.layer.classList.add('stale');
  });
  FLOW.root.addEventListener('mouseover', (event) => {
    const chip = event.target.closest && event.target.closest('.fchip');
    furnLinkChip(chip && FLOW.root.contains(chip) ? chip : null);
  });
  document.addEventListener('pointermove', furnYield, { capture: true, passive: true });
}

function furnOverContent(x, y) {
  const root = FLOW.editor && FLOW.editor.view.dom;
  if (!root) return false;
  return document.elementsFromPoint(x, y).some((el) => !el.closest('.flow-furn') && root.contains(el) && el !== root && !el.closest('.pg-gap'));
}

function furnYield(event) {
  if (!FURN.layer || !FURN.layer.isConnected) return;
  const yielded = FURN.yielded || (FURN.yielded = new Map());
  yielded.forEach((box, zone) => {
    const near = zone.isConnected && event.clientX >= box.left - 16 && event.clientX <= box.right + 16 && event.clientY >= box.top - 16 && event.clientY <= box.bottom + 16;
    if (near && furnOverContent(event.clientX, event.clientY)) return;
    zone.style.pointerEvents = '';
    yielded.delete(zone);
  });
  const zone = event.target && event.target.closest ? event.target.closest('.furn-zone') : null;
  if (!zone || !FURN.layer.contains(zone) || zone.classList.contains('editing') || yielded.has(zone)) return;
  if (!furnOverContent(event.clientX, event.clientY)) return;
  zone.style.pointerEvents = 'none';
  yielded.set(zone, zone.getBoundingClientRect());
}

function furnChips() {
  const out = [];
  if (!FLOW.editor) return out;
  const notes = FLOW.root && FLOW.root.classList.contains('cite-notes');
  FLOW.editor.state.doc.descendants((node, pos) => {
    if (node.type.name !== 'chip') return true;
    if (node.attrs.kind === 'note' || (notes && node.attrs.kind === 'cite')) out.push({ pos, kind: node.attrs.kind });
    return false;
  });
  return out;
}

function furnChipDom(serial) {
  const item = furnChips()[serial - 1];
  if (!item) return null;
  const dom = FLOW.editor.view.nodeDOM(item.pos);
  return dom && dom.nodeType === 1 ? dom : null;
}

function furnLinkChip(chip) {
  if (!FURN.layer) return;
  let serial = 0;
  if (chip) {
    const pos = FLOW.editor.view.posAtDOM(chip, 0);
    serial = furnChips().findIndex((item) => item.pos === pos || item.pos === pos - 1) + 1;
  }
  FURN.layer.querySelectorAll('.furn-note.linked').forEach((zone) => zone.classList.remove('linked'));
  if (serial) FURN.layer.querySelectorAll(`.furn-note[data-serial="${serial}"]`).forEach((zone) => zone.classList.add('linked'));
}

function furnLinkNote(serial) {
  if (FURN.link && FURN.link.isConnected) FURN.link.classList.remove('furn-link');
  FURN.link = serial ? furnChipDom(serial) : null;
  if (FURN.link) FURN.link.classList.add('furn-link');
}

function furnPassClick(box, event) {
  const under = document.elementsFromPoint(event.clientX, event.clientY).find((el) => !el.closest('.flow-furn'));
  if (!under) return;
  const init = { bubbles: true, cancelable: true, clientX: event.clientX, clientY: event.clientY, button: 0, buttons: 1, detail: 1, view: window };
  under.dispatchEvent(new MouseEvent('mousedown', init));
  const finish = () => {
    under.dispatchEvent(new MouseEvent('mouseup', { ...init, buttons: 0 }));
    under.dispatchEvent(new MouseEvent('click', { ...init, buttons: 0 }));
  };
  window.addEventListener('mouseup', finish, { once: true, capture: true });
}

function furnPaint() {
  if (typeof FLOW === 'undefined' || !FLOW.sheet || !FLOW.pageInfo) return;
  if (!FURN.layer || !FURN.layer.isConnected) {
    FURN.layer = h('div', { class: 'flow-furn' });
    FLOW.sheet.append(FURN.layer);
  }
  furnHook();
  const info = FLOW.pageInfo;
  const margin = marginPt();
  const state = furnState();
  const editing = FURN.edit && FURN.edit.box.isConnected ? FURN.edit : null;
  const items = [];
  for (let p = info.first; p <= info.last; p += 1) {
    const page = flowSheetPage(p);
    if (!page) continue;
    const scale = FLOW_L * flowPageK(p);
    const top = flowPageTop(p);
    const left = Math.max(4, margin - 10) * scale;
    const width = (page.w - 2 * Math.max(4, margin - 10)) * scale;
    const zone = (kind, y0, y1) => {
      const box = h('div', { class: `furn-zone ${kind}`, 'data-page': String(p) }, h('span', { class: 'furn-tag', text: kind === 'header' ? 'Header' : 'Footer' }));
      Object.assign(box.style, { top: `${top + y0 * scale}px`, left: `${left}px`, width: `${width}px`, height: `${Math.max(14, y1 - y0) * scale}px` });
      box.addEventListener('pointerdown', (event) => {
        box.dataset.touch = event.pointerType === 'mouse' ? '' : '1';
      });
      box.addEventListener('mousedown', (event) => {
        if (event.button !== 0) return;
        event.preventDefault();
        if (box.dataset.touch || event.detail >= 2 || box.classList.contains('editing') || (event.target.closest && event.target.closest('.furn-tag'))) {
          furnEdit(kind, p);
          return;
        }
        furnPassClick(box, event);
      });
      if (state.numbered && state.spot.kind === kind) {
        const number = h('button', { type: 'button', class: `furn-pn ${state.spot.side}`, title: 'Page numbers', 'aria-label': 'Page numbers' });
        number.addEventListener('mousedown', (event) => {
          event.preventDefault();
          event.stopPropagation();
          furnNumbers(number);
        });
        box.append(number);
      }
      if (editing && editing.kind === kind && editing.page === p) box.classList.add('editing');
      return box;
    };
    items.push(zone('header', 6, Math.max(20, margin - 8)));
    items.push(zone('footer', page.h - margin + 8, page.h - 6));
    (S.pages[p] && S.pages[p].footnotes ? S.pages[p].footnotes : []).forEach(([serial, y0, y1]) => {
      const note = h('div', { class: 'furn-note', 'data-serial': String(serial), 'data-page': String(p) });
      Object.assign(note.style, { top: `${top + (y0 - 1) * scale}px`, left: `${(margin - 6) * scale}px`, width: `${(page.w - 2 * margin + 12) * scale}px`, height: `${(y1 - y0 + 2) * scale}px` });
      note.addEventListener('mouseenter', () => furnLinkNote(serial));
      note.addEventListener('mouseleave', () => furnLinkNote(0));
      note.addEventListener('mousedown', (event) => {
        if (event.button !== 0) return;
        event.preventDefault();
        furnOpenNote(serial, note);
      });
      items.push(note);
    });
  }
  FURN.layer.replaceChildren(...items, ...(editing ? [editing.box] : []));
  FURN.layer.classList.toggle('stale', FURN.stale === S.pages);
  if (editing) furnPlaceEdit();
}

function furnOpenNote(serial, anchor) {
  const item = furnChips()[serial - 1];
  if (!item) return;
  FLOW.editor.chain().setNodeSelection(item.pos).run();
  const dom = furnChipDom(serial);
  if (dom) dom.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  if (item.kind === 'cite' && typeof flowCiteCard === 'function') flowCiteCard(anchor, item.pos);
  else flowChipPop(anchor, item.pos);
}

function furnPlaceEdit() {
  const edit = FURN.edit;
  const zone = FURN.layer && FURN.layer.querySelector(`.furn-zone.${edit.kind}[data-page="${edit.page}"]`);
  if (!zone) return;
  zone.classList.add('editing');
  Object.assign(edit.box.style, { top: zone.style.top, left: zone.style.left, width: zone.style.width, height: zone.style.height });
  const scale = FLOW_L * flowPageK(edit.page);
  edit.box.style.setProperty('--furn-size', `${9.5 * scale}px`);
  edit.box.classList.toggle('roomy', zone.offsetHeight >= Math.max(64, 9.5 * scale * 2 + 44));
}

function furnEdit(kind, page) {
  if (FURN.edit && FURN.edit.kind === kind && FURN.edit.page === page) return;
  furnClose();
  if (typeof flowPopClose === 'function') flowPopClose();
  const initial = furnShown(kind);
  const parts = furnParts(initial);
  const inputs = FURN_SIDES.map((side, index) => {
    const input = furnField(side, kind, page);
    input.value = parts[index] || '';
    input.addEventListener('input', () => furnSoon());
    input.addEventListener('focus', () => (FURN.edit.last = input));
    input.addEventListener('keydown', (event) => {
      event.stopPropagation();
      if (event.key === 'Escape' || event.key === 'Enter') {
        event.preventDefault();
        furnClose(true);
      }
    });
    return input;
  });
  const token = (label, value) => {
    const button = h('button', { type: 'button', class: 'furn-token', text: label });
    button.addEventListener('mousedown', (event) => {
      event.preventDefault();
      (FURN.edit.last || inputs[1]).put(value);
      furnSoon();
    });
    return button;
  };
  const numbers = h('button', { type: 'button', class: 'furn-token icon', title: 'Page numbers', 'aria-label': 'Page numbers', html: icon('hash', 15) });
  numbers.addEventListener('mousedown', (event) => {
    event.preventDefault();
    furnNumbers(numbers);
  });
  const done = h('button', { type: 'button', class: 'furn-token icon done', title: 'Done', 'aria-label': 'Done', html: icon('check', 15) });
  done.addEventListener('mousedown', (event) => {
    event.preventDefault();
    furnClose(true);
  });
  const bar = h('div', { class: 'furn-bar' }, token('Page', '{page}'), token('Pages', '{pages}'), token('Section', '{section}'), token('Title', '{title}'), token('Date', '{date}'), h('span', { class: 'furn-gap' }), numbers, done);
  const fields = h('div', { class: 'furn-row' }, ...inputs);
  const box = h('div', { class: `furn-edit ${kind}`, 'data-label': kind === 'header' ? 'Header' : 'Footer' }, ...(kind === 'header' ? [bar, fields] : [fields, bar]));
  FURN.edit = { kind, page, box, inputs, initial, hosted: /\{page\}/.test(initial) && !(kind === 'header' ? furnValue('header') : furnValue('footer')), timer: 0, last: null };
  FURN.layer.append(box);
  furnPlaceEdit();
  reveal(box);
  const take = () => {
    if (FURN.edit && FURN.edit.box === box && !box.contains(document.activeElement)) (inputs.find((input) => input.value) || inputs[1]).end();
  };
  take();
  setTimeout(take, 0);
  setTimeout(() => document.addEventListener('mousedown', furnOutside, true), 0);
}

function furnPageLabel(page) {
  const own = S.pages[page] && S.pages[page].label;
  return own || String(page - (FLOW.frontCount || 0) + Number(furnValue('page-number-start') || 1));
}

function furnTotal() {
  const labels = S.pages.map((page) => page.label).filter(Boolean);
  return labels.length ? labels[labels.length - 1] : String(Math.max(1, S.pages.length - (FLOW.frontCount || 0)));
}

function furnSection(page) {
  let name = '';
  if (!FLOW.editor || !FLOW.sheet) return name;
  const top = FLOW.sheet.getBoundingClientRect().top;
  const zoom = flowSeenZoom() || 1;
  const end = flowPageTop(page) + flowSheetPage(page).h * FLOW_L * flowPageK(page);
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (node.type.name !== 'heading' || node.attrs.level !== 1) return;
    const dom = FLOW.editor.view.nodeDOM(offset);
    if (dom && dom.getBoundingClientRect && (dom.getBoundingClientRect().top - top) / zoom < end) name = node.textContent.replace(/^\d+(\.\d+)*\s+/, '');
  });
  return name;
}

function furnShow(token, page) {
  const today = () => {
    const now = new Date();
    return `${now.getDate()} ${now.toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })}`;
  };
  const date = furnValue('date');
  const plain = (text) => (typeof inlinePlain === 'function' ? inlinePlain(String(text || '')) : String(text || ''));
  return {
    page: furnPageLabel(page),
    n: furnPageLabel(page),
    pages: furnTotal(),
    section: furnSection(page) || 'Section',
    title: plain(furnValue('title') || S.title || 'Title'),
    author: plain(furnValue('author')) || 'Author',
    date: !date || /^today$/i.test(date) ? today() : plain(date),
  }[token];
}

function furnChip(token, page) {
  const names = { page: 'Page number', n: 'Page number', pages: 'Number of pages', section: 'Section', title: 'Title', author: 'Author', date: 'Date' };
  return h('span', { class: `furn-chip ${token}`, contenteditable: 'false', 'data-token': token, title: names[token] || token, text: furnShow(token, page) || token });
}

function furnField(side, kind, page) {
  const field = h('div', { class: `furn-in ${side}`, contenteditable: 'true', role: 'textbox', spellcheck: 'false', 'aria-label': `${kind === 'header' ? 'Header' : 'Footer'} ${side}` });
  let saved = null;
  const read = () => {
    let out = '';
    field.childNodes.forEach((node) => {
      if (node.nodeType === 3) out += node.nodeValue;
      else if (node.dataset && node.dataset.token) out += `{${node.dataset.token}}`;
      else out += node.textContent;
    });
    return out.replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim();
  };
  const write = (text) => {
    const nodes = [];
    String(text || '').split(/(\{\w+\})/).forEach((bit) => {
      const match = bit.match(/^\{(\w+)\}$/);
      if (match && furnShow(match[1], page) !== undefined) nodes.push(furnChip(match[1], page));
      else if (bit) nodes.push(document.createTextNode(bit));
    });
    field.replaceChildren(...nodes);
  };
  const mark = () => {
    const text = read();
    field.classList.toggle('mixed', /\S/.test(text.replace(/\{\w+\}/g, '')) || (text.match(/\{\w+\}/g) || []).length > 1);
  };
  Object.defineProperty(field, 'value', { get: read, set: (text) => {
    write(text);
    mark();
  } });
  field.addEventListener('input', mark);
  const keep = () => {
    if (!field.isConnected) {
      document.removeEventListener('selectionchange', keep);
      return;
    }
    const sel = window.getSelection();
    if (sel.rangeCount && field.contains(sel.anchorNode)) saved = sel.getRangeAt(0).cloneRange();
  };
  document.addEventListener('selectionchange', keep);
  field.end = () => {
    field.focus();
    const range = document.createRange();
    range.selectNodeContents(field);
    range.collapse(false);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  };
  field.put = (value) => {
    const match = value.match(/^\{(\w+)\}$/);
    const chip = match ? furnChip(match[1], page) : document.createTextNode(value);
    field.focus();
    let range = saved && field.contains(saved.startContainer) ? saved : null;
    if (!range) {
      range = document.createRange();
      range.selectNodeContents(field);
      range.collapse(false);
    }
    range.deleteContents();
    const before = range.startContainer.nodeType === 3 ? range.startContainer.nodeValue.slice(0, range.startOffset) : '';
    const gap = (before && !/\s$/.test(before)) || (!before && range.startOffset > 0) ? document.createTextNode(' ') : null;
    const after = document.createTextNode('\u00a0');
    range.insertNode(after);
    range.insertNode(chip);
    if (gap) range.insertNode(gap);
    const next = document.createRange();
    next.setStart(after, 1);
    next.collapse(true);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(next);
    saved = next.cloneRange();
    field.dispatchEvent(new Event('input', { bubbles: true }));
  };
  field.addEventListener('paste', (event) => {
    event.preventDefault();
    const text = (event.clipboardData.getData('text/plain') || '').replace(/\s+/g, ' ');
    document.execCommand('insertText', false, text);
  });
  field.addEventListener('drop', (event) => event.preventDefault());
  return field;
}

function furnOutside(event) {
  if (!FURN.edit) return;
  if (FURN.edit.box.contains(event.target)) return;
  if (FLOW.pop && FLOW.pop.contains(event.target)) return;
  if (event.target.closest && event.target.closest(`.furn-zone.${FURN.edit.kind}[data-page="${FURN.edit.page}"]`)) return;
  furnClose(true);
}

function furnSoon() {
  if (!FURN.edit) return;
  clearTimeout(FURN.edit.timer);
  FURN.edit.timer = setTimeout(furnCommit, 450);
}

function furnCommit() {
  const edit = FURN.edit;
  if (!edit) return;
  clearTimeout(edit.timer);
  const value = furnJoin(edit.inputs.map((input) => input.value));
  if (value === edit.initial) return;
  if (edit.hosted && !value) {
    setHeader('page-numbers', 'no');
    setHeader(edit.kind, '');
  } else {
    if (/\{page\}/.test(value) && furnOff('page-numbers')) setHeader('page-numbers', '');
    setHeader(edit.kind, value);
  }
  edit.initial = value;
  edit.hosted = false;
}

function furnClose(commit = false) {
  const edit = FURN.edit;
  if (!edit) return;
  if (commit) furnCommit();
  clearTimeout(edit.timer);
  FURN.edit = null;
  document.removeEventListener('mousedown', furnOutside, true);
  FURN.layer && FURN.layer.querySelectorAll('.furn-zone.editing').forEach((zone) => zone.classList.remove('editing'));
  conceal(edit.box, true);
  if (commit && FLOW.editor && document.activeElement && edit.box.contains(document.activeElement)) FLOW.editor.commands.focus();
}

function furnRefresh() {
  const edit = FURN.edit;
  if (!edit) return;
  const shown = furnShown(edit.kind);
  furnParts(shown).forEach((part, index) => {
    if (document.activeElement !== edit.inputs[index] || !edit.inputs[index].value) edit.inputs[index].value = part;
  });
  edit.initial = shown;
}

function furnStrip(text) {
  if (!text) return '';
  return furnJoin(furnParts(text).map((part) => part.replace(FURN_TOKEN, '').replace(/\s{2,}/g, ' ').trim()));
}

function furnMove(kind, side) {
  const state = furnState();
  const header = furnStrip(state.header);
  const footer = furnStrip(state.footer);
  const target = kind === 'header' ? header : footer;
  const token = state.inText ? (/of \{pages\}/.test(`${state.header} ${state.footer}`) ? 'Page {page} of {pages}' : '{page}') : state.token;
  let nextHeader = header;
  let nextFooter = footer;
  if (target) {
    const parts = furnParts(target);
    const at = FURN_SIDES.indexOf(side);
    parts[at] = parts[at] ? `${parts[at]} ${token}` : token;
    if (kind === 'header') nextHeader = furnJoin(parts);
    else nextFooter = furnJoin(parts);
    setHeader('page-number-position', '');
  } else {
    const spot = `${kind === 'header' ? 'top' : 'bottom'}-${side}`;
    setHeader('page-number-position', spot === 'bottom-centre' ? '' : spot);
    if (state.inText && /of \{pages\}/.test(token)) setHeader('page-number-format', 'Page {n} of {pages}');
  }
  if (nextHeader !== state.header) setHeader('header', nextHeader);
  if (nextFooter !== state.footer) setHeader('footer', nextFooter);
  setHeader('page-numbers', '');
}

function furnFormatNow() {
  const state = furnState();
  const format = furnValue('page-number-format');
  if (state.inText ? /of \{pages\}/.test(`${state.header} ${state.footer}`) : /\{pages\}/.test(format)) return 'of';
  return ['roman', 'letter'].includes(format.toLowerCase()) ? format : '';
}

function furnFormat(value) {
  const state = furnState();
  if (state.inText) {
    const swap = (text) => furnJoin(furnParts(text).map((part) => (value === 'of' ? part.replace(/(?:Page )?\{page\}(?: of \{pages\})?/g, 'Page {page} of {pages}') : part.replace(/Page \{page\} of \{pages\}|\{page\} of \{pages\}/g, '{page}'))));
    const header = state.header ? swap(state.header) : '';
    const footer = state.footer ? swap(state.footer) : '';
    if (header !== state.header) setHeader('header', header);
    if (footer !== state.footer) setHeader('footer', footer);
    setHeader('page-number-format', value === 'of' ? '' : value);
    return;
  }
  setHeader('page-number-format', value === 'of' ? 'Page {n} of {pages}' : value);
}

function furnNumbers(anchor) {
  if (typeof flowPopClose === 'function') flowPopClose();
  const box = h('div', { class: 'fmenu furn-pop' });
  const row = (label, control) => h('div', { class: 'furn-line' }, h('span', { class: 'furn-label', text: label }), control);
  const after = () => {
    furnRefresh();
    paint();
  };
  const grid = h('div', { class: 'furn-grid' });
  const paint = () => {
    const state = furnState();
    grid.replaceChildren(...['header', 'footer'].flatMap((kind) => FURN_SIDES.map((side) => {
      const on = state.numbered && state.spot.kind === kind && state.spot.side === side;
      const cell = h('button', { type: 'button', class: `furn-cell ${kind} ${side}${on ? ' on' : ''}`, title: `${kind === 'header' ? 'Top' : 'Bottom'} ${side}`, 'aria-pressed': on ? 'true' : 'false' }, h('span', { class: 'furn-dot' }));
      cell.addEventListener('click', () => {
        furnMove(kind, side);
        after();
      });
      return cell;
    })));
    box.classList.toggle('off', furnOff('page-numbers'));
  };
  const shown = switchField(!furnOff('page-numbers'), (on) => {
    setHeader('page-numbers', on ? '' : 'no');
    after();
  }, 'Page numbers');
  const format = segmented(FURN_FORMATS, furnFormatNow(), (value) => {
    furnFormat(value);
    after();
  });
  format.classList.add('furn-format');
  const start = stepper({ value: Number(furnValue('page-number-start') || 1), min: 0, max: 9999, onChange: (value) => {
    setHeader('page-number-start', value === 1 ? '' : String(value));
    after();
  } });
  const first = switchField(furnOff('header-on-first') && furnOff('footer-on-first'), (on) => {
    setHeader('header-on-first', on ? 'no' : '');
    setHeader('footer-on-first', on ? 'no' : '');
    after();
  }, 'Different first page');
  box.append(row('Page numbers', shown), h('div', { class: 'furn-more' }, row('Position', grid), row('Format', format), row('Start at', start)));
  if (!furnOff('cover')) {
    const cover = switchField(furnValue('page-numbering').toLowerCase() === 'continuous', (on) => {
      setHeader('page-numbering', on ? 'continuous' : '');
      after();
    }, 'Count the cover');
    box.querySelector('.furn-more').append(row('Count the cover', cover));
  }
  box.querySelector('.furn-more').append(row('Different first page', first));
  box.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Escape') {
      event.preventDefault();
      flowPopClose();
    }
  });
  paint();
  flowPlacePop(box, anchor);
}

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && FURN.edit && !(FLOW.pop && FLOW.pop.isConnected)) {
    event.preventDefault();
    furnClose(true);
  }
});
