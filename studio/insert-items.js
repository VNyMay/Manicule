const INSERT_SYMBOLS = [
  ['Punctuation', [['\u2013', 'en dash', 'range'], ['\u2014', 'em dash', ''], ['\u2026', 'ellipsis', 'dots'], ['\u00a0', 'non-breaking space', 'nbsp'], ['\u201c', 'left double quote', ''], ['\u201d', 'right double quote', ''], ['\u2018', 'left single quote', ''], ['\u2019', 'right single quote', 'apostrophe'], ['\u00ab', 'left guillemet', 'angle quote'], ['\u00bb', 'right guillemet', 'angle quote'], ['\u201e', 'low double quote', ''], ['\u2039', 'left single guillemet', ''], ['\u203a', 'right single guillemet', ''], ['\u00a1', 'inverted exclamation', ''], ['\u00bf', 'inverted question', ''], ['\u00a7', 'section sign', ''], ['\u00b6', 'pilcrow', 'paragraph'], ['\u2022', 'bullet', ''], ['\u00b7', 'middle dot', 'interpunct'], ['\u2020', 'dagger', ''], ['\u2021', 'double dagger', ''], ['\u2032', 'prime', 'minutes feet'], ['\u2033', 'double prime', 'seconds inches'], ['\u00b0', 'degree', ''], ['\u2030', 'per mille', ''], ['\u2116', 'numero', 'number'], ['\u00a9', 'copyright', ''], ['\u00ae', 'registered', ''], ['\u2122', 'trade mark', '']]],
  ['Letters', [['\u00e1', 'a acute', ''], ['\u00e9', 'e acute', ''], ['\u00ed', 'i acute', ''], ['\u00f3', 'o acute', ''], ['\u00fa', 'u acute', ''], ['\u00e0', 'a grave', ''], ['\u00e8', 'e grave', ''], ['\u00ec', 'i grave', ''], ['\u00f2', 'o grave', ''], ['\u00f9', 'u grave', ''], ['\u00e2', 'a circumflex', ''], ['\u00ea', 'e circumflex', ''], ['\u00ee', 'i circumflex', ''], ['\u00f4', 'o circumflex', ''], ['\u00fb', 'u circumflex', ''], ['\u00e4', 'a diaeresis', ''], ['\u00eb', 'e diaeresis', ''], ['\u00ef', 'i diaeresis', ''], ['\u00f6', 'o diaeresis', ''], ['\u00fc', 'u diaeresis', ''], ['\u00ff', 'y diaeresis', ''], ['\u00e7', 'c cedilla', ''], ['\u00f1', 'n tilde', ''], ['\u00e3', 'a tilde', ''], ['\u00f5', 'o tilde', ''], ['\u00e5', 'a ring above', ''], ['\u00e6', 'ae', ''], ['\u0153', 'oe', ''], ['\u00f8', 'o stroke', ''], ['\u00df', 'sharp s', ''], ['\u010d', 'c caron', ''], ['\u0161', 's caron', ''], ['\u017e', 'z caron', ''], ['\u0142', 'l stroke', ''], ['\u011f', 'g breve', ''], ['\u0131', 'dotless i', ''], ['\u015f', 's cedilla', ''], ['\u00c1', 'A acute', ''], ['\u00c9', 'E acute', ''], ['\u00cd', 'I acute', ''], ['\u00d3', 'O acute', ''], ['\u00da', 'U acute', ''], ['\u00c0', 'A grave', ''], ['\u00c8', 'E grave', ''], ['\u00c7', 'C cedilla', ''], ['\u00d1', 'N tilde', ''], ['\u00d6', 'O diaeresis', ''], ['\u00dc', 'U diaeresis', ''], ['\u00c5', 'A ring above', ''], ['\u00c6', 'AE', ''], ['\u0152', 'OE', ''], ['\u00d8', 'O stroke', '']]],
  ['Arrows', [['\u2190', 'left arrow', ''], ['\u2192', 'right arrow', ''], ['\u2191', 'up arrow', ''], ['\u2193', 'down arrow', ''], ['\u2194', 'left right arrow', ''], ['\u2195', 'up down arrow', ''], ['\u21d0', 'left double arrow', 'implied by'], ['\u21d2', 'right double arrow', 'implies'], ['\u21d4', 'left right double arrow', 'if and only if iff'], ['\u2197', 'up right arrow', 'increase'], ['\u2198', 'down right arrow', 'decrease'], ['\u21ba', 'anticlockwise arrow', ''], ['\u21bb', 'clockwise arrow', ''], ['\u21cc', 'equilibrium arrows', 'reversible']]],
  ['Maths', [['\u00b1', 'plus minus', ''], ['\u00d7', 'times', 'multiply'], ['\u00f7', 'divide', ''], ['\u2248', 'approximately equal', 'approx'], ['\u2260', 'not equal', ''], ['\u2261', 'identical', ''], ['\u2264', 'less than or equal', ''], ['\u2265', 'greater than or equal', ''], ['\u221e', 'infinity', ''], ['\u221a', 'square root', ''], ['\u2211', 'sum', 'sigma'], ['\u220f', 'product', ''], ['\u222b', 'integral', ''], ['\u2202', 'partial derivative', 'd'], ['\u2206', 'increment', 'delta change'], ['\u2207', 'nabla', 'gradient'], ['\u2208', 'element of', 'in'], ['\u2209', 'not element of', ''], ['\u2282', 'subset', ''], ['\u2286', 'subset or equal', ''], ['\u222a', 'union', ''], ['\u2229', 'intersection', ''], ['\u2205', 'empty set', ''], ['\u2200', 'for all', ''], ['\u2203', 'there exists', ''], ['\u00ac', 'not', 'negation'], ['\u2227', 'and', 'conjunction'], ['\u2228', 'or', 'disjunction'], ['\u221d', 'proportional to', ''], ['\u2220', 'angle', ''], ['\u22a5', 'perpendicular', ''], ['\u2225', 'parallel', ''], ['\u00bd', 'one half', ''], ['\u2153', 'one third', ''], ['\u00bc', 'one quarter', ''], ['\u00be', 'three quarters', ''], ['\u00b2', 'squared', 'superscript two'], ['\u00b3', 'cubed', 'superscript three']]],
  ['Greek', [['\u03b1', 'alpha', ''], ['\u03b2', 'beta', ''], ['\u03b3', 'gamma', ''], ['\u03b4', 'delta', ''], ['\u03b5', 'epsilon', ''], ['\u03b6', 'zeta', ''], ['\u03b7', 'eta', ''], ['\u03b8', 'theta', ''], ['\u03b9', 'iota', ''], ['\u03ba', 'kappa', ''], ['\u03bb', 'lamda', ''], ['\u03bc', 'mu', ''], ['\u03bd', 'nu', ''], ['\u03be', 'xi', ''], ['\u03c0', 'pi', ''], ['\u03c1', 'rho', ''], ['\u03c3', 'sigma', ''], ['\u03c4', 'tau', ''], ['\u03c5', 'upsilon', ''], ['\u03c6', 'phi', ''], ['\u03c7', 'chi', ''], ['\u03c8', 'psi', ''], ['\u03c9', 'omega', ''], ['\u0393', 'Gamma capital', ''], ['\u0394', 'Delta capital', ''], ['\u0398', 'Theta capital', ''], ['\u039b', 'Lamda capital', ''], ['\u039e', 'Xi capital', ''], ['\u03a0', 'Pi capital', ''], ['\u03a3', 'Sigma capital', ''], ['\u03a6', 'Phi capital', ''], ['\u03a8', 'Psi capital', ''], ['\u03a9', 'Omega capital', '']]],
  ['Currency', [['\u20ac', 'euro', ''], ['\u00a3', 'pound', 'sterling'], ['\u00a5', 'yen', 'yuan'], ['\u00a2', 'cent', ''], ['$', 'dollar', ''], ['\u20b9', 'rupee', ''], ['\u20bd', 'rouble', ''], ['\u20a9', 'won', ''], ['\u20ba', 'lira', ''], ['\u20a6', 'naira', ''], ['\u20aa', 'shekel', ''], ['\u20ab', 'dong', ''], ['\u20b1', 'peso', ''], ['\u0e3f', 'baht', ''], ['\u20bf', 'bitcoin', '']]],
  ['Other', [['\u2713', 'check mark', 'tick'], ['\u2717', 'cross', 'ballot x'], ['\u2605', 'star', 'black'], ['\u2606', 'white star', 'outline'], ['\u2640', 'female', ''], ['\u2642', 'male', ''], ['\u2660', 'spade', ''], ['\u2663', 'club', ''], ['\u2665', 'heart', ''], ['\u2666', 'diamond', ''], ['\u2610', 'box', 'ballot empty'], ['\u2611', 'checked box', 'ballot']]],
];

const INSERT_ALIAS = {
  hr: 'divider rule line horizontal separator',
  line: 'divider rule horizontal separator',
  rule: 'divider line horizontal',
  divider: 'line rule separator',
  separator: 'divider line rule',
  toc: 'contents',
  contents: 'toc',
  pic: 'image picture photo',
  picture: 'image photo',
  photo: 'image picture',
  img: 'image picture photo',
  bullet: 'bulleted',
  bullets: 'bulleted',
  ul: 'bulleted',
  ol: 'numbered',
  numbers: 'numbered',
  todo: 'bulleted checklist',
  checklist: 'bulleted',
  ref: 'reference references figure',
  refs: 'references bibliography',
  cite: 'citation',
  eq: 'equation maths',
  math: 'maths equation',
  formula: 'maths equation',
  h1: 'section heading',
  h2: 'sub',
  h3: 'sub',
  title: 'heading',
  grid: 'table',
  br: 'break',
  today: 'date',
  time: 'date',
  sym: 'symbol',
  special: 'symbol',
  char: 'symbol',
  character: 'symbol',
  accent: 'symbol',
  url: 'link',
  href: 'link',
  web: 'link',
  graph: 'chart',
  callout: 'box',
  note: 'footnote comment',
};

const INSERT_RECENT = 'studio.insert.recent';
const INSERT_SYMBOL_RECENT = 'studio.symbols.recent';
const INSERT_TURNS = [
  ['p', 'Text', 'paragraph'],
  ['h1', 'Heading', 'heading'],
  ['h2', 'Subheading', 'heading'],
  ['h3', 'Small heading', 'heading'],
  ['bullet', 'Bulleted list', 'list'],
  ['ordered', 'Numbered list', 'listOrdered'],
  ['quote', 'Quote', 'quote'],
];

Object.assign(ICON_SET, {
  calendar: '<rect width="18" height="18" x="3" y="4" rx="2" /> <path d="M16 2v4" /> <path d="M8 2v4" /> <path d="M3 10h18" />',
  omega: '<path d="M3 20h4.5a.5.5 0 0 0 .5-.5v-.282a.52.52 0 0 0-.247-.437 8 8 0 1 1 8.494-.001.52.52 0 0 0-.247.438v.282a.5.5 0 0 0 .5.5H21" />',
  turnInto: '<path d="m16 3 4 4-4 4" /> <path d="M20 7H4" /> <path d="m8 21-4-4 4-4" /> <path d="M4 17h16" />',
});

function insertKey(item) {
  return item.id || item.label;
}

function insertGroups(items) {
  const base = ['Text', 'References', 'Media', 'Data', 'Science', 'Diagrams'];
  const extra = [...new Set(items.map((item) => item.group))].filter((name) => name && ![...base, 'Layout'].includes(name));
  return [...base, ...extra, 'Layout'];
}

function insertItems() {
  const actions = typeof FLOW_ACTIONS !== 'undefined' ? FLOW_ACTIONS : [];
  const out = [];
  TEMPLATES.forEach((template) => {
    const swap = actions.filter((action) => action.replaces === template.id);
    out.push(...(swap.length ? swap : [template]));
  });
  actions.forEach((action) => {
    if (!out.includes(action)) out.push(action);
  });
  return out.map((item, order) => ({ item, order, rank: insertFamilyOrder(item) })).sort((x, y) => x.rank - y.rank || x.order - y.order).map((entry) => entry.item);
}

function insertHay(item) {
  const base = typeof templateWords === 'function' ? templateWords(item) : `${item.label} ${item.group} ${item.id || ''}`;
  return `${base} ${item.words || ''}`.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
}

function insertWordHit(word, hay) {
  return hay.some((part) => part.startsWith(word));
}

function insertRank(item, term) {
  const low = String(term || '').trim().toLowerCase();
  if (!low) return 0;
  const label = item.label.toLowerCase();
  const best = low.length > 2 && Object.keys(INSERT_BEST).find((word) => word.startsWith(low));
  if (best && INSERT_BEST[best] === insertKey(item)) return -2;
  if (label === low) return -1;
  if (label.startsWith(low)) return 0;
  const words = low.split(/\s+/).filter(Boolean);
  const labelWords = label.split(/[^a-z0-9]+/).filter(Boolean);
  if (words.every((word) => insertWordHit(word, labelWords))) return 1;
  const hay = insertHay(item);
  if (words.every((word) => insertWordHit(word, hay))) return 2;
  const alias = (word) => [word, ...String(INSERT_ALIAS[word] || '').split(' ').filter(Boolean)];
  if (words.every((word) => alias(word).some((option) => insertWordHit(option, hay)))) return 3;
  if (low.length >= 3) {
    let at = 0;
    for (const ch of label) if (ch === low[at]) at += 1;
    if (at === low.length) return 4;
  }
  return 9;
}

function insertMatches(item, term) {
  return insertRank(item, term) < 9;
}

function insertFind(items, term, limit = 14) {
  return items.map((item, order) => ({ item, order, rank: insertRank(item, term) })).filter((entry) => entry.rank < 9).sort((a, b) => a.rank - b.rank || a.order - b.order).slice(0, limit).map((entry) => entry.item);
}

function insertRead(key) {
  try {
    const list = JSON.parse(localStorage.getItem(key) || '[]');
    return Array.isArray(list) ? list.filter((item) => typeof item === 'string') : [];
  } catch (error) {
    return [];
  }
}

function insertRemember(item) {
  if (!item || item.turn || item.glyph) return;
  const key = insertKey(item);
  try {
    localStorage.setItem(INSERT_RECENT, JSON.stringify([key, ...insertRead(INSERT_RECENT).filter((other) => other !== key)].slice(0, 8)));
  } catch (error) {
    return;
  }
}

function insertRecent(items, count = 5) {
  return insertRead(INSERT_RECENT).map((key) => items.find((item) => insertKey(item) === key)).filter(Boolean).slice(0, count);
}

function insertRun(item) {
  insertRemember(item);
  if (item.action) return flowRunAction(item);
  return insertTemplate(item);
}

function insertTextAt(text, from, to) {
  if (sheetHere()) return sheetType(text);
  const editor = FLOW.editor;
  const [start, end] = flowBeside(from, to);
  const size = editor.state.doc.content.size;
  const a = Math.max(1, Math.min(start, size - 1));
  const b = Math.max(a, Math.min(end, size - 1));
  const tr = editor.state.tr.insertText(text, a, b);
  editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, a + text.length)).scrollIntoView());
  editor.commands.focus(null, { scrollIntoView: false });
}

function insertListAction(ordered) {
  const editor = FLOW.editor;
  const { $from } = editor.state.selection;
  const top = $from.depth ? $from.node(1) : null;
  const want = ordered ? 'orderedList' : 'bulletList';
  if (top && top.type.name === want) return editor.commands.focus();
  const chain = editor.chain().focus();
  if (top && top.type.name === 'paragraph' && top.textContent.trim()) {
    const end = $from.after(1);
    chain.insertContentAt(end, { type: 'paragraph' }).setTextSelection(end + 1);
  }
  return (ordered ? chain.toggleOrderedList() : chain.toggleBulletList()).run();
}

function insertTurnItems(rest) {
  if (!FLOW.editor || !String(rest || '').trim()) return [];
  const now = flowBlockType();
  return INSERT_TURNS.filter(([value]) => value !== now).map(([value, label, iconName]) => ({
    id: `turn-${value}`,
    label: `Turn into ${value === 'p' ? 'text' : label.toLowerCase()}`,
    group: 'Turn into',
    family: 'Turn into',
    icon: iconName,
    turn: value,
    words: `turn into convert change make ${label} ${value}`,
    action: () => insertTurn(value),
  }));
}

function insertTurn(value) {
  const editor = FLOW.editor;
  const now = flowBlockType();
  const lists = { bullet: 'toggleBulletList', ordered: 'toggleOrderedList' };
  if (lists[now]) {
    editor.chain().focus()[lists[now]]().run();
    if (lists[value]) editor.chain().focus()[lists[value]]().run();
    else if (value !== 'p') flowSetBlock(value);
    return;
  }
  if (lists[value]) {
    if (now !== 'p') flowSetBlock('p');
    editor.chain().focus()[lists[value]]().run();
    return;
  }
  flowSetBlock(value);
}

function insertLocale() {
  const lang = typeof flowLang === 'function' ? flowLang(S.settings && S.settings.language) : 'en';
  const own = String(navigator.language || '');
  return own.toLowerCase().split('-')[0] === lang.split('-')[0] ? own : lang;
}

function insertDates(when = new Date()) {
  const locale = insertLocale();
  const make = (options) => {
    try {
      return new Intl.DateTimeFormat(locale, options).format(when);
    } catch (error) {
      return new Intl.DateTimeFormat('en', options).format(when);
    }
  };
  const iso = `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, '0')}-${String(when.getDate()).padStart(2, '0')}`;
  return [...new Set([make({ dateStyle: 'long' }), make({ dateStyle: 'full' }), make({ dateStyle: 'short' }), iso])];
}

function insertDateMenu() {
  if (!FLOW.editor) return;
  const { from, to } = FLOW.editor.state.selection;
  flowMenu(flowCaretAnchor(), insertDates().map((text) => ({ label: text, run: () => insertTextAt(text, from, to) })));
  insertMenuReady();
}

function insertMenuReady() {
  requestAnimationFrame(() => {
    const pop = FLOW.pop;
    const rows = pop ? [...pop.querySelectorAll('.frow')] : [];
    if (!rows.length || !pop.menuMove) return;
    pop.kbIndex = 0;
    pop.menuMove(rows[0]);
  });
}

function insertSymbolList() {
  return INSERT_SYMBOLS.flatMap(([group, list]) => list.map(([ch, name, words]) => ({ ch, name, words: words || '', group })));
}

function insertSymbolFind(term, limit = 60) {
  const words = String(term || '').trim().toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) return [];
  return insertSymbolList().filter((item) => {
    const hay = `${item.name} ${item.words} ${item.group}`.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean);
    return words.every((word) => item.ch === word || insertWordHit(word, hay));
  }).slice(0, limit);
}

function insertSymbolRemember(ch) {
  try {
    localStorage.setItem(INSERT_SYMBOL_RECENT, JSON.stringify([ch, ...insertRead(INSERT_SYMBOL_RECENT).filter((other) => other !== ch)].slice(0, 16)));
  } catch (error) {
    return;
  }
}

function insertSymbolPut(ch, from, to) {
  insertSymbolRemember(ch);
  insertTextAt(ch, from, to);
}

function insertSymbolHits(term) {
  if (String(term || '').length < 2) return [];
  return insertSymbolFind(term, 4).map((item) => ({
    id: `sym-${item.ch}`,
    label: item.name.replace(/^./, (first) => first.toUpperCase()),
    group: 'Symbols',
    glyph: item.ch,
    hint: '',
    action: () => {
      const { from, to } = FLOW.editor.state.selection;
      insertSymbolPut(item.ch, from, to);
    },
  }));
}

function insertSymbolShow(ch) {
  return ch === '\u00a0' ? 'nbsp' : ch;
}

function insertSymbolPicker(anchor = null) {
  if (!FLOW.editor) return;
  const place = anchor || flowCaretAnchor();
  const { from, to } = FLOW.editor.state.selection;
  flowPopClose();
  const box = h('div', { class: 'fmenu fsym', role: 'dialog', 'aria-label': 'Symbols' });
  const input = h('input', { type: 'text', class: 'fpop-input', placeholder: 'Search symbols', spellcheck: 'false', 'aria-label': 'Search symbols' });
  const body = h('div', { class: 'fsym-body' });
  const foot = h('div', { class: 'fsym-foot' });
  box.append(input, body, foot);
  let cells = [];
  let index = 0;
  const pick = (ch) => {
    flowPopClose();
    insertSymbolPut(ch, from, to);
  };
  const mark = (reveal = true) => {
    cells.forEach((cell, i) => cell.classList.toggle('on', i === index));
    const on = cells[index];
    foot.textContent = on ? on.title : '';
    if (on && reveal) {
      const top = on.offsetTop - body.offsetTop;
      if (top < body.scrollTop) body.scrollTop = top - 4;
      else if (top + on.offsetHeight > body.scrollTop + body.clientHeight) body.scrollTop = top + on.offsetHeight - body.clientHeight + 4;
    }
  };
  const draw = () => {
    const term = input.value.trim();
    const all = insertSymbolList();
    const recent = insertRead(INSERT_SYMBOL_RECENT).map((ch) => all.find((item) => item.ch === ch)).filter(Boolean);
    const groups = term ? [['Results', insertSymbolFind(term)]] : [['Recent', recent], ...INSERT_SYMBOLS.map(([group]) => [group, all.filter((item) => item.group === group)])];
    body.replaceChildren();
    cells = [];
    groups.forEach(([name, list]) => {
      if (!list.length) return;
      const grid = h('div', { class: 'fsym-grid' });
      list.forEach((item) => {
        const cell = h('button', { type: 'button', class: `fsym-cell${item.ch === '\u00a0' ? ' fsym-word' : ''}`, text: insertSymbolShow(item.ch), title: item.name.replace(/^./, (first) => first.toUpperCase()), tabindex: '-1' });
        cell.setAttribute('aria-label', cell.title);
        cell.dataset.ch = item.ch;
        flowPress(cell, () => pick(item.ch));
        cell.addEventListener('mouseenter', () => {
          index = cells.indexOf(cell);
          mark(false);
        });
        cells.push(cell);
        grid.append(cell);
      });
      body.append(h('div', { class: 'fsym-group', text: name }), grid);
    });
    if (!cells.length) body.append(h('div', { class: 'fempty', text: 'No symbols match' }));
    index = Math.max(0, Math.min(index, cells.length - 1));
    mark();
  };
  const near = (dir) => {
    const now = cells[index];
    if (!now) return index;
    const box = now.getBoundingClientRect();
    const mid = box.left + box.width / 2;
    let best = -1;
    let score = Infinity;
    cells.forEach((cell, i) => {
      const r = cell.getBoundingClientRect();
      const dy = (r.top - box.top) * dir;
      if (dy < 2) return;
      const s = dy * 4 + Math.abs(r.left + r.width / 2 - mid);
      if (s < score) {
        score = s;
        best = i;
      }
    });
    return best < 0 ? index : best;
  };
  input.addEventListener('input', () => {
    index = 0;
    draw();
  });
  input.addEventListener('keydown', (event) => {
    event.stopPropagation();
    const moves = { ArrowRight: 1, ArrowLeft: -1 };
    if (event.key in moves) {
      if (event.key === 'ArrowLeft' && input.selectionStart > 0 && input.value) return;
      if (event.key === 'ArrowRight' && input.selectionStart < input.value.length) return;
      event.preventDefault();
      index = Math.max(0, Math.min(cells.length - 1, index + moves[event.key]));
      mark();
    } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      index = near(event.key === 'ArrowDown' ? 1 : -1);
      mark();
    } else if (event.key === 'Enter') {
      event.preventDefault();
      if (cells[index]) pick(cells[index].dataset.ch);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      flowPopClose();
      FLOW.editor.commands.focus();
    }
  });
  flowPlacePop(box, place);
  draw();
  setTimeout(() => input.focus(), 20);
}

const INSERT_STARS = 'studio.insert.starred';
const INSERT_FAMILIES = [
  ['Writing', ['Text', 'References', 'Documents', 'Letters and CVs', 'Papers and reports', 'Book', 'News', 'Scripts']],
  ['Images and media', ['Media']],
  ['Tables and charts', ['Data', 'Charts', 'Statistics']],
  ['Diagrams', ['Diagrams']],
  ['Maths', ['Maths']],
  ['Science', ['Science', 'Chemistry', 'Physics', 'Biology', 'Lab reports', 'Engineering']],
  ['Planning and money', ['Planning', 'Money', 'Business', 'Economics', 'People']],
  ['Forms and worksheets', ['Forms', 'Worksheets', 'Puzzles', 'Paper']],
  ['Code and computing', ['Code', 'Software', 'Computer science']],
  ['Humanities and arts', ['History', 'Geography', 'Languages', 'Literature', 'Music', 'Art and ideas']],
  ['More', []],
  ['Page and layout', ['Layout']],
];
const INSERT_SHORT = {
  'Images and media': 'Media',
  'Tables and charts': 'Tables, charts',
  'Planning and money': 'Planning',
  'Forms and worksheets': 'Worksheets',
  'Code and computing': 'Code',
  'Humanities and arts': 'Humanities',
  'Page and layout': 'Layout',
};
const INSERT_GUESS = [
  [/chart|graph|data|stat|table|survey/i, 'Tables and charts'],
  [/diagram|map|flow|tree/i, 'Diagrams'],
  [/math|algebra|geometr|calcul|number/i, 'Maths'],
  [/chem|phys|bio|lab|science|engineer|electr/i, 'Science'],
  [/code|program|software|comput|data ?base|web/i, 'Code and computing'],
  [/business|money|plan|financ|econom|market|project|people|team/i, 'Planning and money'],
  [/form|worksheet|quiz|puzzle|exam|test|paper|class/i, 'Forms and worksheets'],
  [/histor|geograph|language|litera|music|art|relig|philos|law/i, 'Humanities and arts'],
  [/image|photo|picture|media|video|audio|icon/i, 'Images and media'],
  [/text|writ|letter|report|book|news|script|document|citation|reference/i, 'Writing'],
  [/page|layout|print/i, 'Page and layout'],
];
const INSERT_WHO = {
  school: ['image', 'table', 'chart', 'timeline', 'quote', 'equation', 'bibliography', 'labelled'],
  ib: ['table', 'chart', 'image', 'equation', 'bibliography', 'labelled', 'regression', 'sourceanalysis'],
  university: ['table', 'chart', 'figures', 'equation', 'bibliography', 'abstract', 'regression', 'keypoints'],
  teaching: ['answerbox', 'cloze', 'matching', 'lines', 'rubric', 'crossword', 'truefalse', 'flashcards'],
  work: ['letterhead', 'agenda', 'minutes', 'budget', 'gantt', 'invoice', 'signature', 'actions'],
  '': ['table', 'image', 'chart', 'equation', 'box', 'timeline', 'quote', 'bibliography', 'checklist', 'pagebreak'],
};
const INSERT_MOVED = {
  tip: 'Text',
  info: 'Text',
  warning: 'Text',
  important: 'Text',
  checklist: 'Text',
  steps: 'Text',
  abstract: 'Papers and reports',
  glossary: 'Papers and reports',
  equation: 'Maths',
  music: 'Music',
  confusion: 'Computer science',
  metrics: 'Computer science',
  venn: 'Diagrams',
  fishbone: 'Diagrams',
  decisiontree: 'Diagrams',
  causechain: 'Diagrams',
  sankey: 'Diagrams',
};
const INSERT_DIAGRAMS = ['flow', 'flowchart', 'process', 'cycle', 'chain', 'swimlane', 'blockdiagram', 'ladder', 'timeline', 'storyarc', 'mindmap', 'conceptmap', 'tree', 'orgchart', 'familytree', 'decisiontree', 'fishbone', 'causechain', 'argument', 'venn', 'concentric', 'hub', 'levels', 'swot', 'quadrants', 'tchart', 'continuum', 'kanban', 'sankey'];
const INSERT_QUIET = new Set(['heading', 'subheading', 'subsubheading', 'paragraph', 'bullets', 'numbers', 'link', 'comment', 'landscape-start', 'landscape-end', 'mermaid', 'regex', 'grammar', 'sql', 'endpoint']);
const INSERT_TYPED = new Set(['heading', 'subheading', 'bullets', 'numbers']);
const INSERT_LEAD = 10;
const INSERT_SLASH_LEAD = 6;
const INSERT_BEST = { figure: 'image', picture: 'image', photo: 'image', photograph: 'image', note: 'box', callout: 'box', box: 'box', landscape: 'landscape', diagram: 'flow', pyramid: 'levels' };
const INSERT_PAL = { cards: [], active: null, results: false, spy: 0, detail: null, detailFrame: 0, peek: 0, drag: null };
const INSERT_LAYOUT = 'studio.insertLayout';
const INSERT_LAYOUTS = [
  ['gallery', 'Gallery'],
  ['side', 'Side sheet'],
  ['drop', 'Dropdown'],
];
const INSERT_LAYOUT_ICON = '<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><path d="M14 4v16"/><path d="M14 12h7"/></svg>';

function insertLayout() {
  let value = '';
  try {
    value = localStorage.getItem(INSERT_LAYOUT) || '';
  } catch (error) {
    value = '';
  }
  return INSERT_LAYOUTS.some(([name]) => name === value) ? value : 'gallery';
}

function insertZoom(node) {
  return (node && parseFloat(getComputedStyle(node).zoom)) || 1;
}

function insertFrame(layout) {
  const z = insertZoom(document.getElementById('palette'));
  const wide = window.innerWidth;
  const high = viewHigh();
  const bar = document.getElementById('fbar');
  const under = bar && !bar.hidden && bar.getClientRects().length ? bar.getBoundingClientRect().bottom : 64 * z;
  const top = Math.round(under + 10);
  const floor = Math.round(typeof flowFloor === 'function' ? Math.min(flowFloor(10), high - 12) : high - 12);
  if (layout === 'side') {
    const width = Math.round(Math.min(492 * z, Math.max(360 * z, wide * 0.42), wide - 24));
    return { left: wide - 12 - width, top, width, height: floor - top };
  }
  if (layout === 'drop') {
    const add = document.querySelector('#fbar .fpick.addmenu');
    const right = add && add.getClientRects().length ? add.getBoundingClientRect().right : wide - 12;
    const width = Math.round(Math.min(900 * z, wide - 24));
    const left = Math.round(Math.max(12, Math.min(wide - width - 12, right - width)));
    return { left, top: top - 2, width, height: Math.round(Math.min(floor - top + 2, Math.max(400 * z, high * 0.74))) };
  }
  const width = Math.round(Math.min(1180 * z, wide - 48));
  return { left: Math.round((wide - width) / 2), top, width, height: floor - top };
}

function insertPlace() {
  const palette = document.getElementById('palette');
  if (!palette || !palette.classList.contains('ins-vis')) return;
  const z = insertZoom(palette);
  const frame = insertFrame(palette.dataset.layout || insertLayout());
  palette.classList.toggle('iv-tight', frame.width / z < 900);
  palette.classList.toggle('iv-narrow', frame.width / z < 560);
  palette.style.setProperty('--iv-x', `${frame.left / z}px`);
  palette.style.setProperty('--iv-y', `${frame.top / z}px`);
  palette.style.setProperty('--iv-w', `${frame.width / z}px`);
  palette.style.setProperty('--iv-h', `${frame.height / z}px`);
}

const INSERT_LAYOUT_BLOCKS = { gallery: '<rect x="5.6" y="7.4" width="12.8" height="10" rx="0.8"/>', side: '<rect x="13.4" y="6.6" width="5.6" height="10.8" rx="0.8"/>', drop: '<rect x="7" y="6.6" width="10" height="6.6" rx="0.8"/>' };

function insertLayoutFace(button, layout) {
  if (!button) return;
  const label = (INSERT_LAYOUTS.find(([name]) => name === layout) || INSERT_LAYOUTS[0])[1];
  const glyph = `<svg viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="16" rx="2.5"/><g fill="currentColor" stroke="none">${INSERT_LAYOUT_BLOCKS[layout] || INSERT_LAYOUT_BLOCKS.gallery}</g></svg>`;
  button.innerHTML = `${glyph}<span>${label}</span>${icon('chevron', 13)}`;
  button.setAttribute('aria-label', `Layout: ${label}`);
}

function insertApplyLayout(palette, layout) {
  palette.dataset.layout = layout;
  insertLayoutFace(palette.querySelector('.iv-layout'), layout);
  INSERT_LAYOUTS.forEach(([name]) => palette.classList.toggle(`v-${name}`, name === layout));
  palette.querySelectorAll('.iv-fam').forEach((tab) => {
    tab.className = `${layout === 'gallery' ? 'list-row' : 'pill quiet small'} iv-fam${tab.classList.contains('on') ? ' on' : ''}`;
  });
  insertPlace();
  insertSizeSections();
  insertPaletteMark(true);
  insertEdges();
}

function insertAnchor(scroll) {
  if (!scroll || !scroll.clientHeight || scroll.scrollTop < 4) return null;
  const top = scroll.getBoundingClientRect().top;
  const cards = insertPaletteVisible();
  const seen = (card) => {
    const rect = card.getBoundingClientRect();
    return rect.bottom > top + 8 && rect.top < top + scroll.clientHeight;
  };
  const card = INSERT_PAL.active && cards.includes(INSERT_PAL.active) && seen(INSERT_PAL.active) ? INSERT_PAL.active : cards.find(seen);
  return card ? { card, offset: card.getBoundingClientRect().top - top } : null;
}

function insertRestore(scroll, anchor) {
  if (!scroll || !anchor || !anchor.card.isConnected) return;
  const shift = anchor.card.getBoundingClientRect().top - scroll.getBoundingClientRect().top - Math.max(0, anchor.offset);
  scroll.scrollTop += shift;
  requestAnimationFrame(() => {
    const again = anchor.card.getBoundingClientRect().top - scroll.getBoundingClientRect().top - Math.max(0, anchor.offset);
    if (Math.abs(again) > 2) scroll.scrollTop += again;
  });
}

function insertSetLayout(layout) {
  const palette = document.getElementById('palette');
  if (!palette || !INSERT_LAYOUTS.some(([name]) => name === layout)) return;
  try {
    localStorage.setItem(INSERT_LAYOUT, layout);
  } catch (error) {
    layout = String(layout);
  }
  insertSnapClose(true);
  if (palette.dataset.layout === layout) return;
  const scroll = palette.querySelector('.iv-scroll');
  const anchor = insertAnchor(scroll);
  const run = () => {
    insertApplyLayout(palette, layout);
    insertRestore(scroll, anchor);
  };
  const calm = motionCalm() || document.documentElement.classList.contains('lite') || palette.hidden || typeof document.startViewTransition !== 'function';
  if (calm) {
    run();
    return;
  }
  palette.style.viewTransitionName = 'iv-pal';
  document.documentElement.classList.add('iv-turning');
  const turn = document.startViewTransition(run);
  turn.finished.finally(() => {
    palette.style.viewTransitionName = '';
    document.documentElement.classList.remove('iv-turning');
  });
}

function insertSnapBuild(palette) {
  const head = palette.querySelector('.palette-head');
  if (!head || head.querySelector('.iv-layout')) return;
  const button = h('button', { type: 'button', class: 'pill soft small iv-layout', title: 'Layout', 'aria-haspopup': 'true', 'aria-expanded': 'false' });
  insertLayoutFace(button, palette.dataset.layout || insertLayout());
  const snap = h('div', { class: 'fpop iv-snap', role: 'radiogroup', 'aria-label': 'Layout', hidden: true });
  INSERT_LAYOUTS.forEach(([name, label]) => {
    const mini = h('button', { type: 'button', class: 'round square iv-mini', role: 'radio', 'aria-label': label, title: label, 'data-layout': name, tabindex: '-1' }, h('span', { class: 'iv-board' }, h('i', { class: 'iv-hair iv-hair-bar' }), h('i', { class: 'iv-hair iv-hair-page' }), h('b', { class: 'iv-block' })));
    snap.append(mini);
  });
  head.append(button, snap);
  const hover = (on) => {
    clearTimeout(INSERT_PAL.snapTimer);
    if (on && snap.hidden) INSERT_PAL.snapTimer = setTimeout(() => insertSnapOpen(false, true), 260);
    if (!on && INSERT_PAL.snapHover) INSERT_PAL.snapTimer = setTimeout(() => insertSnapClose(), 340);
  };
  button.addEventListener('pointerenter', (event) => event.pointerType === 'mouse' && hover(true));
  button.addEventListener('pointerleave', (event) => event.pointerType === 'mouse' && hover(false));
  snap.addEventListener('pointerenter', () => clearTimeout(INSERT_PAL.snapTimer));
  snap.addEventListener('pointerleave', (event) => event.pointerType === 'mouse' && hover(false));
  button.addEventListener('click', (event) => {
    clearTimeout(INSERT_PAL.snapTimer);
    if (!snap.hidden && !snap.classList.contains('leaving') && !INSERT_PAL.snapHover) insertSnapClose();
    else insertSnapOpen(event.detail === 0, false);
  });
  snap.addEventListener('click', (event) => {
    const mini = event.target.closest && event.target.closest('.iv-mini');
    if (mini) insertSetLayout(mini.dataset.layout);
  });
  snap.addEventListener('keydown', (event) => {
    const minis = [...snap.querySelectorAll('.iv-mini')];
    const at = minis.indexOf(document.activeElement);
    const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
    if (step || event.key === 'Home' || event.key === 'End') {
      event.preventDefault();
      event.stopPropagation();
      const next = event.key === 'Home' ? 0 : event.key === 'End' ? minis.length - 1 : (Math.max(0, at) + step + minis.length) % minis.length;
      minis[next].focus();
    } else if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      event.stopPropagation();
      if (at >= 0) insertSetLayout(minis[at].dataset.layout);
    } else if (event.key === 'Tab') {
      event.preventDefault();
    }
  });
  palette.addEventListener('pointerdown', (event) => {
    if (snap.hidden || snap.classList.contains('leaving')) return;
    if (!event.target.closest('.iv-snap, .iv-layout')) insertSnapClose();
  });
  palette.addEventListener('click', (event) => {
    const ask = event.target.closest && event.target.closest('.palette-help');
    if (!ask || !palette.classList.contains('ins-vis')) return;
    const item = INSERT_PAL.active && INSERT_PAL.active.template;
    const help = item && typeof HELP !== 'undefined' ? HELP[item.id] || HELP[item.kind] : null;
    if (!help || typeof openHelpView !== 'function') return;
    event.preventDefault();
    event.stopImmediatePropagation();
    openHelpView(item, help[0], help[1] || '');
  }, true);
}

function insertSnapSync() {
  const palette = document.getElementById('palette');
  const snap = palette && palette.querySelector('.iv-snap');
  if (!snap) return;
  const wide = window.innerWidth;
  const high = window.innerHeight;
  const now = palette.dataset.layout || insertLayout();
  snap.style.setProperty('--board', `${wide} / ${high}`);
  const top = document.getElementById('bar');
  const sheet = typeof FLOW !== 'undefined' && FLOW.sheet && !FLOW.root.hidden && FLOW.sheet.getClientRects().length ? FLOW.sheet.getBoundingClientRect() : null;
  const pct = (value, of) => `${Math.max(0, Math.min(100, (value / of) * 100)).toFixed(2)}%`;
  snap.querySelectorAll('.iv-mini').forEach((mini) => {
    const frame = insertFrame(mini.dataset.layout);
    const block = mini.querySelector('.iv-block');
    Object.assign(block.style, { left: pct(frame.left, wide), top: pct(frame.top, high), width: pct(frame.width, wide), height: pct(frame.height, high) });
    const line = pct(top && top.getClientRects().length ? top.getBoundingClientRect().bottom : 62, high);
    mini.querySelector('.iv-hair-bar').style.top = line;
    const page = mini.querySelector('.iv-hair-page');
    page.hidden = !sheet;
    if (sheet) Object.assign(page.style, { top: line, left: pct(sheet.left, wide), width: pct(sheet.width, wide) });
    const on = mini.dataset.layout === now;
    mini.classList.toggle('on', on);
    mini.setAttribute('aria-checked', String(on));
  });
}

function insertSnapOpen(focus, byHover) {
  const palette = document.getElementById('palette');
  const snap = palette && palette.querySelector('.iv-snap');
  const button = palette && palette.querySelector('.iv-layout');
  if (!snap || palette.hidden) return;
  INSERT_PAL.snapHover = Boolean(byHover);
  insertSnapSync();
  const fresh = snap.hidden || snap.classList.contains('leaving');
  reveal(snap);
  button.classList.add('on');
  button.setAttribute('aria-expanded', 'true');
  if (fresh) menuGrow(snap, button, '.iv-mini');
  if (focus) (snap.querySelector('.iv-mini.on') || snap.querySelector('.iv-mini')).focus();
}

function insertSnapClose(now = false) {
  const palette = document.getElementById('palette');
  const snap = palette && palette.querySelector('.iv-snap');
  const button = palette && palette.querySelector('.iv-layout');
  clearTimeout(INSERT_PAL.snapTimer);
  INSERT_PAL.snapHover = false;
  if (!snap || snap.hidden) return;
  const inside = snap.contains(document.activeElement);
  button.classList.remove('on');
  button.setAttribute('aria-expanded', 'false');
  if (now) {
    snap.classList.remove('leaving', 'mg');
    snap.hidden = true;
  } else conceal(snap);
  if (inside) button.focus({ preventScroll: true });
}

function insertEdges() {
  const palette = document.getElementById('palette');
  const nav = palette && palette.querySelector('.iv-fams');
  if (!nav) return;
  const row = palette.dataset.layout !== 'gallery';
  palette.querySelector('.iv-edge-l').classList.toggle('shown', row && nav.scrollLeft > 2);
  palette.querySelector('.iv-edge-r').classList.toggle('shown', row && nav.scrollLeft + nav.clientWidth < nav.scrollWidth - 2);
}

function insertSizeSections() {
  const palette = document.getElementById('palette');
  const scroll = palette && palette.querySelector('.iv-scroll');
  if (!scroll || !scroll.clientWidth || scroll.classList.contains('searching')) return;
  const grid = [...scroll.querySelectorAll(':scope > .iv-sec:not(.ins-deep):not([hidden]) .iv-grid')].find((node) => node.getClientRects().length);
  if (!grid) return;
  const style = getComputedStyle(grid);
  const cols = style.gridTemplateColumns.split(' ').filter(Boolean).length || 3;
  const card = grid.querySelector('.iv-card');
  const tall = card ? card.offsetHeight : 150;
  const gap = parseFloat(style.rowGap) || 14;
  const pad = (parseFloat(style.paddingTop) || 0) + (parseFloat(style.paddingBottom) || 0);
  const head = scroll.querySelector('.iv-head');
  const sub = scroll.querySelector('.iv-sub');
  const headH = head ? head.offsetHeight : 36;
  const subH = sub ? sub.offsetHeight : 30;
  const perRow = Math.max(1, Math.floor(scroll.clientWidth / 130));
  scroll.querySelectorAll(':scope > .iv-sec.ins-deep').forEach((section) => {
    const plan = section.plan || { quick: 0, groups: [] };
    let total = headH + (plan.quick ? Math.ceil(plan.quick / perRow) * 36 + 14 : 0);
    plan.groups.forEach(([named, count]) => {
      const rows = Math.ceil(count / cols);
      total += (named ? subH : 0) + pad + rows * tall + Math.max(0, rows - 1) * gap;
    });
    section.style.containIntrinsicBlockSize = `${Math.round(total)}px`;
  });
}

function insertFamily(group) {
  const known = INSERT_FAMILIES.find(([, groups]) => groups.includes(group));
  if (known) return known[0];
  const guess = INSERT_GUESS.find(([pattern]) => pattern.test(String(group || '')));
  return guess ? guess[1] : 'More';
}

function insertGroup(item) {
  return INSERT_MOVED[item.id] || item.group;
}

function insertPlain(item) {
  return !INSERT_QUIET.has(insertKey(item));
}

function insertTyped(item) {
  return insertPlain(item) || INSERT_TYPED.has(insertKey(item));
}

function insertFamilyOrder(item) {
  const group = insertGroup(item);
  const family = insertFamily(group);
  const at = INSERT_FAMILIES.findIndex(([name]) => name === family);
  const sub = INSERT_FAMILIES[at][1].indexOf(group);
  const kin = group === 'Diagrams' ? INSERT_DIAGRAMS.indexOf(item.id) : 0;
  return at * 100 + (sub < 0 ? 99 : sub) + (kin < 0 ? 99 : kin) / 100;
}

function insertStarred(items) {
  return insertRead(INSERT_STARS).map((key) => items.find((item) => insertKey(item) === key)).filter(Boolean);
}

function insertStarToggle(item) {
  const key = insertKey(item);
  const list = insertRead(INSERT_STARS);
  const next = list.includes(key) ? list.filter((other) => other !== key) : [key, ...list];
  try {
    localStorage.setItem(INSERT_STARS, JSON.stringify(next.slice(0, 40)));
  } catch (error) {
    return;
  }
  insertPaletteFill(true);
}

function insertUsed() {
  const counts = new Map();
  for (const found of String(S.source || '').matchAll(/^\s*:::\s*([\w-]+)/gm)) counts.set(found[1], (counts.get(found[1]) || 0) + 1);
  return [...counts.entries()].sort((a, b) => b[1] - a[1]).map(([kind]) => kind);
}

function insertSuggest(items, shown, count = 6) {
  const blocks = items.filter((item) => !item.action);
  const byKey = (key) => blocks.find((item) => item.id === key || item.kind === key);
  const out = [];
  const add = (item) => {
    if (item && !shown.has(insertKey(item)) && !out.includes(item)) out.push(item);
  };
  const used = insertUsed().map(byKey).filter(Boolean);
  let who = '';
  try {
    who = localStorage.getItem('studio.who') || '';
  } catch (error) {
    who = '';
  }
  used.slice(0, 2).forEach(add);
  (INSERT_WHO[who] || INSERT_WHO['']).map(byKey).forEach(add);
  used.forEach(add);
  INSERT_WHO[''].map(byKey).forEach(add);
  return out.slice(0, count);
}

function insertThumb(item) {
  return item.id ? `previews/thumbs/${item.id}.webp` : '';
}

function insertCard(item, index) {
  const starred = insertRead(INSERT_STARS).includes(insertKey(item));
  const card = h('button', { type: 'button', class: `iv-card${starred ? ' starred' : ''}`, title: item.label, tabindex: '-1', 'data-key': insertKey(item), style: `--i:${Math.min(index, 12)}` });
  const sheet = h('span', { class: 'iv-sheet' });
  const img = h('img', { alt: '', draggable: 'false', loading: 'lazy', decoding: 'async' });
  img.addEventListener('load', () => sheet.classList.add('in'), { once: true });
  img.addEventListener('error', () => {
    img.remove();
    sheet.classList.add('in', 'bare');
    sheet.insertAdjacentHTML('beforeend', icon(item.icon || 'box', 30));
  }, { once: true });
  img.src = insertThumb(item);
  sheet.append(img);
  card.append(sheet, h('span', { class: 'iv-name' }, h('span', { class: 'iv-label', text: item.label }), h('span', { class: 'iv-star', text: '\u2605' })));
  card.template = item;
  return card;
}

function insertQuick(items) {
  const row = h('div', { class: 'palette-grid iv-quick' });
  items.forEach((item) => {
    const button = h('button', { type: 'button', class: 'pill soft small palette-action iv-chip', title: item.label, tabindex: '-1', 'data-key': insertKey(item), html: `${icon(item.icon || 'box', 15)}<span>${item.label}</span>` });
    button.template = item;
    row.append(button);
  });
  return row;
}

function insertLeads() {
  return typeof learnLeads === 'function' ? learnLeads() : [];
}

function insertPaletteSign(items) {
  return `${items.map(insertKey).join('|')}#${insertRead(INSERT_RECENT).slice(0, 5).join('|')}#${insertRead(INSERT_STARS).join('|')}#${insertUsed().slice(0, 6).join('|')}#${insertLeads().join('|')}`;
}

function insertFirst(items) {
  const shown = new Set([...insertStarred(items), ...insertRecent(items)].map(insertKey));
  return insertSuggest(items, shown, Math.max(0, INSERT_SLASH_LEAD - shown.size));
}

function insertSections(items) {
  const blocks = items.filter((item) => !item.action);
  const leads = insertLeads().map((key) => blocks.find((item) => insertKey(item) === key)).filter(Boolean);
  const shown = new Set(leads.map(insertKey));
  const starred = insertStarred(blocks).filter((item) => !shown.has(insertKey(item)));
  starred.forEach((item) => shown.add(insertKey(item)));
  const recent = insertRecent(blocks, 5).filter((item) => !shown.has(insertKey(item)));
  recent.forEach((item) => shown.add(insertKey(item)));
  const suggest = insertSuggest(items, shown, Math.max(0, INSERT_LEAD - shown.size));
  const families = [['For you', [['For you', [...leads, ...starred, ...recent, ...suggest].slice(0, Math.max(INSERT_LEAD, leads.length + starred.length))]], []]];
  const plain = items.filter(insertPlain);
  INSERT_FAMILIES.forEach(([family]) => {
    const inFamily = plain.filter((item) => insertFamily(insertGroup(item)) === family);
    if (!inFamily.length) return;
    const groups = [...new Set(inFamily.filter((item) => !item.action).map(insertGroup))];
    families.push([family, groups.map((group) => [group, inFamily.filter((item) => !item.action && insertGroup(item) === group)]), inFamily.filter((item) => item.action)]);
  });
  return families;
}

function insertPaletteFill(force = false) {
  const palette = document.getElementById('palette');
  const head = palette && palette.querySelector('.palette-head');
  if (!head) return;
  const items = insertItems();
  const sign = insertPaletteSign(items);
  const layout = palette.dataset.layout || insertLayout();
  if (!force && palette.dataset.sign === sign && palette.querySelector('.iv-main')) {
    insertApplyLayout(palette, insertLayout());
    return;
  }
  palette.dataset.sign = sign;
  palette.classList.add('ins-vis');
  insertSnapBuild(palette);
  let main = palette.querySelector(':scope > .iv-main');
  const keep = main ? main.querySelector('.iv-scroll').scrollTop : 0;
  const was = INSERT_PAL.active && INSERT_PAL.active.template ? insertKey(INSERT_PAL.active.template) : '';
  if (!main) {
    const edge = (side) => h('button', { type: 'button', class: `round small iv-edge iv-edge-${side}`, tabindex: '-1', 'aria-hidden': 'true', html: icon('chevron', 15) });
    main = h('div', { class: 'iv-main' }, h('div', { class: 'iv-famwrap' }, edge('l'), h('nav', { class: 'iv-fams', 'aria-label': 'Families' }, h('span', { class: 'iv-mark' })), edge('r')), h('div', { class: 'iv-scroll', role: 'listbox' }), h('div', { class: 'iv-peek' }));
    insertPaletteBind(palette, main);
  }
  [...palette.children].forEach((node) => {
    if (node !== head && node !== main) node.remove();
  });
  palette.append(main);
  const search = palette.querySelector('.palette-search');
  if (search) search.placeholder = 'Search';
  if (search && !head.querySelector('.iv-clear')) {
    const clear = h('button', { type: 'button', class: 'round small iv-clear', title: 'Clear', 'aria-label': 'Clear search', tabindex: '-1', hidden: true, html: icon('close', 14) });
    clear.addEventListener('click', () => {
      search.value = '';
      search.dispatchEvent(new Event('input'));
      search.focus();
    });
    search.addEventListener('input', () => (clear.hidden = !search.value));
    search.after(clear);
  }
  if (search) head.querySelector('.iv-clear').hidden = !search.value;
  const nav = main.querySelector('.iv-fams');
  const scroll = main.querySelector('.iv-scroll');
  const parts = [];
  const tabs = [nav.querySelector('.iv-mark')];
  INSERT_PAL.cards = [];
  insertSections(items).forEach(([family, groups, quick], index) => {
    const id = `iv-f${index}`;
    const section = h('section', { class: `iv-sec${index > 1 ? ' ins-deep' : ''}`, id, 'data-family': family });
    section.append(h('h3', { class: 'iv-head', text: family }));
    if (quick.length) section.append(insertQuick(quick));
    const plan = { quick: quick.length, groups: [] };
    groups.forEach(([group, list]) => {
      if (!list.length) return;
      const named = groups.length > 1 || group !== family;
      if (named) section.append(h('div', { class: 'iv-sub', text: group }));
      const grid = h('div', { class: `palette-grid iv-grid${index > 1 ? ' ins-deep' : ''}`, 'data-group': group });
      list.forEach((item, at) => {
        const card = insertCard(item, at);
        grid.append(card);
        INSERT_PAL.cards.push(card);
      });
      plan.groups.push([named, list.length]);
      section.append(grid);
    });
    section.plan = plan;
    section.style.containIntrinsicBlockSize = `${120 + plan.groups.reduce((sum, [, count]) => sum + Math.ceil(count / 3) * 160, 0)}px`;
    parts.push(section);
    tabs.push(h('button', { type: 'button', class: 'pill quiet small iv-fam', 'data-to': id, title: family, text: INSERT_SHORT[family] || family }));
  });
  parts.push(h('section', { class: 'iv-sec iv-results', hidden: true }));
  scroll.replaceChildren(...parts);
  nav.replaceChildren(...tabs);
  insertApplyLayout(palette, force ? layout : insertLayout());
  scroll.scrollTop = keep;
  INSERT_PAL.results = false;
  const again = was && INSERT_PAL.cards.find((card) => insertKey(card.template) === was);
  insertPaletteActive(again || null, false);
  insertPaletteSpy();
}

const INSERT_AIM_REST = 220;
const INSERT_AIM_SPAN = 140;

function insertAiming(event, palette) {
  const now = performance.now();
  const trail = (INSERT_PAL.trail || []).filter((spot, index, all) => now - spot[2] < INSERT_AIM_SPAN || index === all.length - 1);
  const from = trail[0];
  trail.push([event.clientX, event.clientY, now]);
  INSERT_PAL.trail = trail;
  const peek = palette.querySelector('.iv-peek');
  if (!from || !peek || !INSERT_PAL.active || !peek.firstChild) return false;
  const box = peek.getBoundingClientRect();
  if (!box.width || !box.height) return false;
  const beside = box.left > from[0];
  const slack = 48;
  const a = beside ? [box.left, box.top - slack] : [box.left - slack, box.top];
  const b = beside ? [box.left, box.bottom + slack] : [box.right + slack, box.top];
  const ahead = beside ? event.clientX - from[0] : event.clientY - from[1];
  if (ahead < 3) return false;
  const side = (p, q, r) => (p[0] - r[0]) * (q[1] - r[1]) - (q[0] - r[0]) * (p[1] - r[1]);
  const at = [event.clientX, event.clientY];
  const one = side(at, from, a);
  const two = side(at, a, b);
  const three = side(at, b, from);
  return !((one < 0 || two < 0 || three < 0) && (one > 0 || two > 0 || three > 0));
}

function insertBigger(card) {
  const sheet = card && card.classList.contains('iv-card') && card.template && !card.template.action ? card.querySelector('.iv-sheet') : null;
  if (!sheet) return;
  INSERT_PAL.bigger = INSERT_PAL.bigger || h('span', { class: 'iv-zoom', title: 'Bigger', html: icon('expand', 13) });
  if (INSERT_PAL.bigger.parentNode !== sheet) sheet.append(INSERT_PAL.bigger);
}

function insertBig(item, from = 0) {
  if (!item || item.action || typeof openHelpView !== 'function') return;
  const help = typeof HELP !== 'undefined' ? HELP[item.id] || HELP[item.kind] : null;
  const old = document.querySelector('.help-view:not(.leaving)');
  if (old) {
    const shut = [...old.querySelectorAll('.help-actions button')].pop();
    if (shut) shut.click();
    old.remove();
  }
  openHelpView(item, help ? help[0] : '', help ? help[1] || '' : '');
  const view = [...document.querySelectorAll('.help-view:not(.leaving)')].pop();
  if (!view) return;
  const cards = insertPaletteVisible().filter((card) => card.template && !card.template.action);
  const at = cards.findIndex((card) => card.template === item);
  INSERT_PAL.ahead = (at < 0 ? [] : [cards[at - 1], cards[at + 1]]).filter(Boolean).map((card) => h('img', { src: `previews/${card.template.id}.webp`, alt: '' }));
  const step = (dir) => {
    const next = cards[at + dir];
    if (!next) return;
    insertPaletteActive(next, true);
    insertBig(next.template, dir);
  };
  if (at >= 0 && cards.length > 1) {
    [[-1, 'arrowLeft', 'Previous'], [1, 'arrow', 'Next']].forEach(([dir, glyph, label]) => {
      const button = h('button', { type: 'button', class: `round large solid iv-step ${dir < 0 ? 'iv-step-l' : 'iv-step-r'}`, title: label, 'aria-label': label, html: icon(glyph, 20) });
      button.disabled = !cards[at + dir];
      button.addEventListener('click', () => step(dir));
      view.append(button);
    });
  }
  if (from) {
    view.classList.add('iv-swap');
    const card = view.querySelector('.help-view-card');
    const calm = motionCalm() || document.documentElement.classList.contains('lite');
    if (card && !calm) card.animate([{ opacity: 0.35, translate: `${from * 30}px 0` }, { opacity: 1, translate: '0 0' }], { duration: 240, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
  }
  INSERT_PAL.bigStep = step;
  if (INSERT_PAL.bigKeys) return;
  INSERT_PAL.bigKeys = (event) => {
    const open = document.querySelector('.help-view:not(.leaving)');
    if (!open) {
      window.removeEventListener('keydown', INSERT_PAL.bigKeys, true);
      INSERT_PAL.bigKeys = null;
      return;
    }
    if (event.key === 'Escape' || event.key === 'Tab') return;
    event.preventDefault();
    event.stopPropagation();
    if (event.key === 'Enter') open.querySelector('.help-actions .pill.solid').click();
    else if (event.key === 'ArrowRight' || event.key === 'ArrowDown') INSERT_PAL.bigStep(1);
    else if (event.key === 'ArrowLeft' || event.key === 'ArrowUp') INSERT_PAL.bigStep(-1);
  };
  window.addEventListener('keydown', INSERT_PAL.bigKeys, true);
}

function insertPaletteBind(palette, main) {
  const scroll = main.querySelector('.iv-scroll');
  const nav = main.querySelector('.iv-fams');
  scroll.addEventListener('pointermove', (event) => {
    const moved = !INSERT_PAL.at || Math.abs(event.clientX - INSERT_PAL.at[0]) + Math.abs(event.clientY - INSERT_PAL.at[1]) > 2;
    INSERT_PAL.at = [event.clientX, event.clientY];
    if (!moved) return;
    const aiming = insertAiming(event, palette);
    const card = event.target.closest && event.target.closest('.iv-card, .iv-chip');
    clearTimeout(INSERT_PAL.aim);
    if (card && card === INSERT_PAL.active) insertBigger(card);
    if (!card || card === INSERT_PAL.active || INSERT_PAL.drag) return;
    if (!aiming) {
      insertPaletteActive(card, false);
      insertBigger(card);
      return;
    }
    INSERT_PAL.aim = setTimeout(() => {
      if (INSERT_PAL.drag || !card.isConnected || !card.matches(':hover')) return;
      insertPaletteActive(card, false);
      insertBigger(card);
    }, INSERT_AIM_REST);
  });
  scroll.addEventListener('pointerleave', () => {
    clearTimeout(INSERT_PAL.aim);
    INSERT_PAL.trail = [];
  });
  scroll.addEventListener('click', (event) => {
    const item = event.target.closest && event.target.closest('.iv-card, .iv-chip');
    if (!item || performance.now() - (INSERT_PAL.dropped || 0) < 300) return;
    if (event.target.closest('.iv-zoom')) return insertBig(item.template);
    insertPalettePick(item);
  });
  scroll.addEventListener('contextmenu', (event) => {
    const item = event.target.closest && event.target.closest('.iv-card');
    if (!item) return;
    event.preventDefault();
    event.stopPropagation();
    insertPaletteActive(item, false);
    insertBig(item.template);
  });
  liftPress(scroll, insertDragDown);
  scroll.addEventListener('scroll', () => {
    cancelAnimationFrame(INSERT_PAL.spy);
    INSERT_PAL.spy = requestAnimationFrame(insertPaletteSpy);
  }, { passive: true });
  scroll.addEventListener('scrollend', () => INSERT_PAL.target && insertPaletteLand());
  scroll.addEventListener('wheel', () => {
    if (INSERT_PAL.target) {
      INSERT_PAL.target = null;
      clearTimeout(INSERT_PAL.settle);
    }
  }, { passive: true });
  nav.addEventListener('click', (event) => {
    const tab = event.target.closest && event.target.closest('.iv-fam');
    if (tab) insertPaletteJump(tab.dataset.to);
  });
  nav.addEventListener('scroll', insertEdges, { passive: true });
  main.querySelectorAll('.iv-edge').forEach((edge) => {
    edge.addEventListener('mousedown', (event) => event.preventDefault());
    edge.addEventListener('click', () => {
      const step = Math.max(120, nav.clientWidth * 0.6) * (edge.classList.contains('iv-edge-l') ? -1 : 1);
      nav.scrollBy({ left: step, behavior: motionCalm() || document.documentElement.classList.contains('lite') ? 'auto' : 'smooth' });
    });
  });
  palette.addEventListener('keydown', insertPaletteKeys);
  new MutationObserver(() => {
    if (INSERT_PAL.active) insertPaletteDetail(INSERT_PAL.active.template);
    if (palette.hidden) insertSnapClose(true);
    else
      requestAnimationFrame(() => {
        insertSizeSections();
        insertPaletteSpy();
        insertEdges();
      });
  }).observe(palette, { attributes: true, attributeFilter: ['hidden'] });
  window.addEventListener('resize', () => {
    if (palette.hidden) return;
    insertPlace();
    insertSnapSync();
    requestAnimationFrame(() => {
      insertSizeSections();
      insertPaletteMark(true);
      insertEdges();
    });
  });
}

function insertPaletteJump(id) {
  const palette = document.getElementById('palette');
  const scroll = palette.querySelector('.iv-scroll');
  const section = document.getElementById(id);
  if (!scroll || !section) return;
  const search = palette.querySelector('.palette-search');
  if (search && search.value) {
    search.value = '';
    search.dispatchEvent(new Event('input'));
  }
  INSERT_PAL.target = id;
  clearTimeout(INSERT_PAL.settle);
  INSERT_PAL.settle = setTimeout(() => insertPaletteLand(), 900);
  scroll.scrollTo({ top: section.offsetTop, behavior: motionCalm() || document.documentElement.classList.contains('lite') ? 'auto' : 'smooth' });
  const first = section.querySelector('.iv-card, .iv-chip');
  if (first) insertPaletteActive(first, false);
  palette.querySelectorAll('.iv-fam').forEach((tab) => tab.classList.toggle('on', tab.dataset.to === id));
  insertPaletteMark();
}

function insertPaletteLand() {
  const id = INSERT_PAL.target;
  INSERT_PAL.target = null;
  clearTimeout(INSERT_PAL.settle);
  const palette = document.getElementById('palette');
  const scroll = palette && palette.querySelector('.iv-scroll');
  const section = id && document.getElementById(id);
  if (!scroll || !section) return;
  let tries = 0;
  const fix = () => {
    const top = Math.min(section.offsetTop, scroll.scrollHeight - scroll.clientHeight);
    if (Math.abs(scroll.scrollTop - top) > 2) scroll.scrollTop = top;
    tries += 1;
    if (tries < 4) requestAnimationFrame(fix);
  };
  fix();
  palette.querySelectorAll('.iv-fam').forEach((tab) => tab.classList.toggle('on', tab.dataset.to === id));
  insertPaletteMark();
}

function insertTrim(scroll) {
  const grid = scroll.querySelector('.iv-sec[data-family="For you"] .iv-grid[data-group="Suggested"]');
  if (!grid) return;
  const mark = `${scroll.clientWidth}|${grid.children.length}`;
  if (INSERT_PAL.trimmed === mark && grid.isConnected && grid.dataset.trim === mark) return;
  INSERT_PAL.trimmed = mark;
  grid.dataset.trim = mark;
  const cards = [...grid.children];
  const cols = getComputedStyle(grid).gridTemplateColumns.split(' ').filter(Boolean).length || 1;
  const keep = cards.length <= cols ? cards.length : Math.floor(cards.length / cols) * cols;
  cards.forEach((card, index) => (card.hidden = index >= keep));
}

function insertPaletteSpy() {
  const palette = document.getElementById('palette');
  const scroll = palette && palette.querySelector('.iv-scroll');
  if (!scroll || !scroll.clientHeight) return;
  insertTrim(scroll);
  if (INSERT_PAL.target) return;
  if (INSERT_PAL.results) {
    palette.querySelectorAll('.iv-fam.on').forEach((tab) => tab.classList.remove('on'));
    insertPaletteMark();
    return;
  }
  const sections = [...scroll.querySelectorAll(':scope > .iv-sec:not(.iv-results)')];
  let now = sections[0];
  sections.forEach((section) => {
    if (section.offsetTop <= scroll.scrollTop + 24) now = section;
  });
  palette.querySelectorAll('.iv-fam').forEach((tab) => tab.classList.toggle('on', Boolean(now) && tab.dataset.to === now.id));
  insertPaletteMark();
}

function insertPaletteMark(jump = false) {
  const palette = document.getElementById('palette');
  const nav = palette && palette.querySelector('.iv-fams');
  const mark = nav && nav.querySelector('.iv-mark');
  const on = nav && nav.querySelector('.iv-fam.on');
  if (!mark) return;
  mark.classList.toggle('shown', Boolean(on));
  if (!on || !on.offsetWidth) return;
  const column = palette.dataset.layout === 'gallery';
  if (jump) mark.style.transition = 'none';
  mark.style.width = `${on.offsetWidth}px`;
  mark.style.height = column ? `${on.offsetHeight}px` : '';
  mark.style.transform = `translate(${on.offsetLeft}px, ${column ? on.offsetTop : on.offsetTop + on.offsetHeight - 2}px)`;
  if (jump) {
    void mark.offsetWidth;
    mark.style.transition = '';
  }
  const calm = jump || motionCalm() ? 'auto' : 'smooth';
  if (column) {
    if (on.offsetTop < nav.scrollTop || on.offsetTop + on.offsetHeight > nav.scrollTop + nav.clientHeight) nav.scrollTo({ top: on.offsetTop - 8, behavior: calm });
  } else if (on.offsetLeft < nav.scrollLeft + 28 || on.offsetLeft + on.offsetWidth > nav.scrollLeft + nav.clientWidth - 28) nav.scrollTo({ left: on.offsetLeft - 36, behavior: calm });
}

function insertPaletteVisible() {
  const palette = document.getElementById('palette');
  if (!palette) return [];
  const scope = INSERT_PAL.results ? palette.querySelector('.iv-results') : palette.querySelector('.iv-scroll');
  return scope ? [...scope.querySelectorAll('.iv-card, .iv-chip')].filter((card) => !card.hidden) : [];
}

function insertPaletteActive(card, reveal = true) {
  if (INSERT_PAL.active && INSERT_PAL.active !== card) INSERT_PAL.active.classList.remove('on');
  INSERT_PAL.active = card;
  if (!card) {
    insertPaletteDetail(null);
    return;
  }
  card.classList.add('on');
  if (reveal) {
    const scroll = card.closest('.iv-scroll');
    if (scroll) {
      const top = card.getBoundingClientRect().top - scroll.getBoundingClientRect().top + scroll.scrollTop;
      const head = 36;
      if (top - head < scroll.scrollTop) scroll.scrollTop = Math.max(0, top - head);
      else if (top + card.offsetHeight > scroll.scrollTop + scroll.clientHeight) scroll.scrollTop = top + card.offsetHeight - scroll.clientHeight + 8;
    }
  }
  insertPaletteDetail(card.template);
}

function insertPaletteDetail(item) {
  INSERT_PAL.detail = item;
  if (INSERT_PAL.detailFrame) return;
  INSERT_PAL.detailFrame = requestAnimationFrame(() => {
    INSERT_PAL.detailFrame = 0;
    insertPaletteDetailNow(INSERT_PAL.detail);
  });
}

function insertLine(item) {
  if (item.line) return item.line;
  const help = typeof HELP !== 'undefined' ? HELP[item.id] || HELP[item.kind] : null;
  const text = help && help[0] ? String(help[0]) : '';
  const first = text.split(/(?<=[.!?])\s/)[0] || '';
  return first.length > 110 ? `${first.slice(0, 108).replace(/\s+\S*$/, '')}...` : first;
}

function insertPaletteDetailNow(item) {
  const palette = document.getElementById('palette');
  const box = palette && palette.querySelector('.iv-peek');
  if (!box) return;
  clearTimeout(INSERT_PAL.peek);
  if (!item) {
    box.replaceChildren();
    box.dataset.key = '';
    return;
  }
  const starred = insertRead(INSERT_STARS).includes(insertKey(item));
  const key = `${insertKey(item)}|${starred}`;
  if (box.dataset.key === key) return;
  const flipped = box.dataset.key === `${insertKey(item)}|${!starred}`;
  box.dataset.key = key;
  const sheet = h('div', { class: 'iv-look' });
  if (item.look) {
    sheet.classList.add('in');
    sheet.append(h('span', { class: 'iv-look-text', html: typeof item.look === 'function' ? item.look() : item.look }));
  } else if (item.action) sheet.append(h('span', { class: 'iv-look-icon', html: icon(item.icon || 'box', 30) }));
  else {
    const img = h('img', { alt: '', draggable: 'false', decoding: 'async' });
    img.addEventListener('load', () => sheet.classList.add('in'), { once: true });
    img.addEventListener('error', () => {
      img.remove();
      sheet.classList.add('in');
      sheet.append(h('span', { class: 'iv-look-icon', html: icon(item.icon || 'box', 30) }));
    }, { once: true });
    img.src = insertThumb(item);
    if (img.complete && img.naturalWidth) sheet.classList.add('in', 'now');
    sheet.append(img, h('span', { class: 'iv-zoom', html: icon('expand', 14) }));
    sheet.classList.add('zoomable');
    sheet.title = 'Bigger';
    sheet.addEventListener('click', () => insertBig(item));
  }
  const star = h('button', { type: 'button', class: `pill ghost small iv-starbtn${starred ? ' on' : ''}${flipped ? ' flipped' : ''}`, 'aria-pressed': String(starred), title: starred ? 'Starred' : 'Star', html: `<span class="iv-star-glyph">${starred ? '\u2605' : '\u2606'}</span><span>${starred ? 'Starred' : 'Star'}</span>` });
  flowPress(star, () => insertStarToggle(item));
  const go = h('button', { type: 'button', class: 'pill solid small iv-go', html: `${icon('plus', 15)}<span>Insert</span>` });
  flowPress(go, () => {
    const card = INSERT_PAL.active && INSERT_PAL.active.template === item ? INSERT_PAL.active : null;
    insertPalettePick(card || { template: item }, sheet.querySelector('img') ? sheet : null);
  });
  const help = typeof HELP !== 'undefined' ? HELP[item.id] || HELP[item.kind] : null;
  const acts = [go, star];
  if (help && typeof openHelpView === 'function') {
    const more = h('button', { type: 'button', class: 'pill quiet small iv-help', text: 'Help' });
    flowPress(more, () => openHelpView(item, help[0], help[1] || ''));
    acts.push(more);
  }
  const line = insertLine(item);
  box.replaceChildren(sheet, h('div', { class: 'iv-about' }, h('div', { class: 'iv-title', text: item.label }), h('div', { class: 'iv-line', text: line || insertFamily(insertGroup(item)) }), h('div', { class: 'iv-acts' }, ...acts)));
}

function insertPalettePick(card, source = null) {
  const palette = document.getElementById('palette');
  const item = card.template;
  if (!item) return;
  const from = source || (card.querySelector ? card.querySelector('.iv-sheet') : null);
  const rect = from ? from.getBoundingClientRect() : null;
  conceal(palette);
  afterPress(() => insertDrop(item, from, rect));
}

function insertDrop(item, sheet, rect, tilt = 0) {
  const editor = FLOW.on ? FLOW.editor : null;
  const before = editor ? editor.state.doc : null;
  const done = insertRun(item);
  if (item.action || !before) return;
  if (item.upload) {
    Promise.resolve(done).then(() => {
      if (FLOW.editor === editor) insertLand(insertAdded(before));
    });
    return;
  }
  const nodes = insertAdded(before);
  if (nodes.length && sheet && rect) insertTravel(sheet, rect, nodes, tilt);
}

function insertAdded(before) {
  const doc = FLOW.editor ? FLOW.editor.state.doc : null;
  if (!before || !doc || doc === before) return [];
  const start = before.content.findDiffStart(doc.content);
  const end = before.content.findDiffEnd(doc.content);
  if (start == null || !end) return [];
  const stop = end.b + Math.max(0, start - Math.min(end.a, end.b));
  const nodes = [];
  doc.forEach((node, offset) => {
    if (offset >= start && offset + node.nodeSize <= stop) nodes.push(node);
  });
  return nodes;
}

function insertDomsFor(nodes) {
  if (!FLOW.editor || !nodes.length) return [];
  const want = new Set(nodes);
  const uids = new Set(nodes.map((node) => node.attrs && node.attrs.uid).filter(Boolean));
  const out = [];
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (!want.has(node) && !(node.attrs && node.attrs.uid && uids.has(node.attrs.uid))) return;
    const dom = FLOW.editor.view.nodeDOM(offset);
    if (dom && dom.getBoundingClientRect) out.push(dom);
  });
  return out;
}

function insertLand(nodes) {
  if (!nodes.length || motionCalm() || document.documentElement.classList.contains('lite')) return;
  const root = getComputedStyle(document.documentElement);
  const span = parseFloat(root.getPropertyValue('--slow')) || 280;
  const rise = parseFloat(root.getPropertyValue('--rise')) || 8;
  const easing = root.getPropertyValue('--ease').trim() || 'ease-out';
  insertDomsFor(nodes).forEach((dom) => {
    if (dom.animate) dom.animate([{ opacity: 0, translate: `0 ${rise}px` }, { opacity: 1, translate: '0 0' }], { duration: span, easing });
  });
}

function insertTravel(sheet, rect, nodes, tilt = 0) {
  if (motionCalm() || document.documentElement.classList.contains('lite') || !rect.width) return;
  const img = sheet.querySelector('img');
  if (!img) return;
  const ghost = h('div', { class: 'iv-ghost' }, img.cloneNode());
  const flight = h('div', { class: 'iv-flight' }, ghost);
  Object.assign(ghost.style, { left: `${rect.left}px`, top: `${rect.top}px`, width: `${rect.width}px`, height: `${rect.height}px` });
  document.body.append(flight);
  const size = ghost.getBoundingClientRect();
  if (tilt) ghost.style.transform = `rotate(${tilt}deg)`;
  const span = 440;
  const arrive = 0.72;
  let doms = [];
  let from = null;
  let aim = null;
  let k0 = 1;
  let last = 0;
  let tries = 0;
  let run = null;
  const find = () => {
    if (!doms.length || doms.some((dom) => !dom.isConnected)) doms = insertDomsFor(nodes);
    let box = null;
    doms.forEach((dom) => {
      const r = dom.getBoundingClientRect();
      if (!r.width || !r.height) return;
      box = box ? { left: Math.min(box.left, r.left), top: Math.min(box.top, r.top), right: Math.max(box.right, r.right), bottom: Math.max(box.bottom, r.bottom) } : { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
    });
    if (!box) return null;
    const top = Math.max(box.top, 0);
    const bottom = Math.min(box.bottom, window.innerHeight);
    return bottom - top > 1 ? { x: (box.left + box.right) / 2, y: (top + bottom) / 2, width: box.right - box.left, height: bottom - top } : null;
  };
  const follow = (now) => {
    if (!run || run.playState === 'finished' || !flight.isConnected) return;
    const box = find();
    if (box) {
      const blend = 1 - Math.exp(-Math.max(0, now - last) / 70);
      const fit = Math.min(box.width / size.width, box.height / size.height, 3);
      aim = { x: aim.x + (box.x - aim.x) * blend, y: aim.y + (box.y - aim.y) * blend, k: aim.k + (fit - aim.k) * blend };
      const t = Math.min(1, (Number(run.currentTime) || 0) / (span * arrive));
      const e = 1 - (1 - t) ** 4;
      const cx = size.left + size.width / 2;
      const cy = size.top + size.height / 2;
      flight.style.transformOrigin = `${cx + (from.x - cx) * e}px ${cy + (from.y - cy) * e}px`;
      flight.style.scale = String(1 + (aim.k / k0 - 1) * e);
      flight.style.translate = `${(aim.x - from.x) * e}px ${(aim.y - from.y) * e}px`;
    }
    last = now;
    requestAnimationFrame(follow);
  };
  const go = (now) => {
    const box = find();
    if (!box) {
      tries += 1;
      if (tries < 8) requestAnimationFrame(go);
      else flight.remove();
      return;
    }
    const k = Math.min(box.width / size.width, box.height / size.height, 3);
    from = box;
    aim = { x: box.x, y: box.y, k };
    k0 = k;
    last = now;
    const end = `translate(${box.x - size.width * k / 2 - size.left}px, ${box.y - size.height * k / 2 - size.top}px) scale(${k})`;
    run = ghost.animate([
      { transform: `translate(0px, 0px) scale(1) rotate(${tilt}deg)`, opacity: 1, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
      { transform: `${end} rotate(0deg)`, opacity: 1, offset: arrive, easing: 'ease-in' },
      { transform: `${end} rotate(0deg)`, opacity: 0 },
    ], { duration: span, fill: 'forwards' });
    run.onfinish = () => flight.remove();
    run.oncancel = () => flight.remove();
    const fade = [{ opacity: 0 }, { opacity: 0, offset: 0.6 }, { opacity: 1 }];
    doms.forEach((dom) => dom.animate && dom.animate(fade, { duration: span }));
    requestAnimationFrame(follow);
  };
  requestAnimationFrame(go);
}

const INSERT_TILT = -1.5;

function insertDragDown(event) {
  const card = event.target.closest && event.target.closest('.iv-card');
  if (!card || event.button !== 0 || card.template.action) return;
  INSERT_PAL.drag = { card, x: event.clientX, y: event.clientY, live: false, spot: null, off: grabFollow(insertDragMove) };
  window.addEventListener('pointermove', insertDragMove);
  window.addEventListener('pointerup', insertDragUp);
  window.addEventListener('pointercancel', insertDragEnd);
  return true;
}

function insertDragMove(event) {
  const drag = INSERT_PAL.drag;
  if (!drag) return;
  if (!drag.live) {
    if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 6) return;
    drag.live = true;
    const sheet = drag.card.querySelector('.iv-sheet');
    const rect = sheet.getBoundingClientRect();
    drag.ghost = h('div', { class: 'iv-ghost iv-drag' }, sheet.querySelector('img') ? sheet.querySelector('img').cloneNode() : h('span'));
    Object.assign(drag.ghost.style, { width: `${rect.width}px`, height: `${rect.height}px`, left: `${rect.left}px`, top: `${rect.top}px` });
    drag.gx = drag.x - rect.left;
    drag.gy = drag.y - rect.top;
    document.body.append(drag.ghost);
    document.body.classList.add('iv-dragging');
    grabCover(true);
    const palette = document.getElementById('palette');
    if (palette && palette.dataset.layout !== 'side') palette.classList.add('iv-lifting');
    drag.line = h('div', { class: 'iv-drop' });
    FLOW.sheet.append(drag.line);
  }
  drag.dx = event.clientX - drag.x;
  drag.dy = event.clientY - drag.y;
  drag.ghost.style.transform = `translate(${drag.dx}px, ${drag.dy}px) rotate(${INSERT_TILT}deg)`;
  drag.spot = grabUnder(() => insertDropSpot(event.clientX, event.clientY));
  const line = drag.line;
  if (!drag.spot) {
    line.classList.remove('on');
    return;
  }
  const sheet = FLOW.sheet.getBoundingClientRect();
  const zoom = flowZoom();
  line.style.top = `${(drag.spot.y - sheet.top) / zoom}px`;
  line.style.left = `${(drag.spot.left - sheet.left) / zoom}px`;
  line.style.width = `${drag.spot.width / zoom}px`;
  line.classList.add('on');
}

function insertDropSpot(x, y) {
  if (!FLOW.on || !FLOW.editor) return null;
  const palette = document.getElementById('palette');
  const over = document.elementFromPoint(x, y);
  if (!over || (palette && palette.contains(over)) || !over.closest('.flow-sheet')) return null;
  const view = FLOW.editor.view;
  const box = view.dom.getBoundingClientRect();
  const hit = view.posAtCoords({ left: Math.max(box.left + 4, Math.min(x, box.right - 4)), top: y });
  if (!hit) return null;
  const $pos = view.state.doc.resolve(hit.inside >= 0 ? hit.inside : hit.pos);
  const at = $pos.depth ? $pos.before(1) : hit.inside >= 0 || !$pos.nodeBefore ? $pos.pos : $pos.pos - $pos.nodeBefore.nodeSize;
  const node = view.state.doc.nodeAt(at);
  const dom = view.nodeDOM(at);
  if (!node || !dom || !dom.getBoundingClientRect) return null;
  const rect = dom.getBoundingClientRect();
  const after = y > rect.top + rect.height / 2;
  return { at, node, after, y: after ? rect.bottom + 2 : rect.top - 2, left: box.left, width: box.width };
}

function insertDragUp(event) {
  const drag = INSERT_PAL.drag;
  if (drag && drag.live) insertDragMove(event);
  const spot = drag && drag.live ? drag.spot : null;
  insertDragEnd();
  if (!drag || !drag.live) return;
  INSERT_PAL.dropped = performance.now();
  if (!spot) return;
  const { state } = FLOW.editor;
  const { at, node, after } = spot;
  let sel;
  if (node.type.name === 'figureBlock') sel = after ? TT.NodeSelection.create(state.doc, at) : null;
  if (!sel && after) sel = TT.TextSelection.near(state.doc.resolve(at + node.nodeSize - 1), -1);
  if (!sel) sel = TT.TextSelection.near(state.doc.resolve(at + 1), 1);
  if (!after && node.type.name !== 'paragraph') {
    const tr = state.tr.insert(at, state.schema.nodes.paragraph.create());
    FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, at + 1)));
  } else FLOW.editor.view.dispatch(state.tr.setSelection(sel));
  FLOW.editor.commands.focus(null, { scrollIntoView: false });
  const base = drag.ghost.style;
  const rect = { left: parseFloat(base.left) + (drag.dx || 0), top: parseFloat(base.top) + (drag.dy || 0), width: parseFloat(base.width), height: parseFloat(base.height) };
  conceal(document.getElementById('palette'));
  insertDrop(drag.card.template, drag.card.querySelector('.iv-sheet'), rect, INSERT_TILT);
}

function insertDragEnd() {
  const drag = INSERT_PAL.drag;
  INSERT_PAL.drag = null;
  window.removeEventListener('pointermove', insertDragMove);
  window.removeEventListener('pointerup', insertDragUp);
  window.removeEventListener('pointercancel', insertDragEnd);
  if (!drag) return;
  drag.off();
  if (drag.ghost) drag.ghost.remove();
  if (drag.line) drag.line.remove();
  document.body.classList.remove('iv-dragging');
  grabCover(false);
  const palette = document.getElementById('palette');
  if (palette) palette.classList.remove('iv-lifting');
}

const INSERT_FIRST = 18;
const INSERT_POOL = new Map();

function insertPooled(item, index) {
  const key = insertKey(item);
  let card = INSERT_POOL.get(key);
  if (!card || card.template !== item) {
    card = insertCard(item, index);
    INSERT_POOL.set(key, card);
    return card;
  }
  card.classList.remove('on');
  card.classList.toggle('starred', insertRead(INSERT_STARS).includes(key));
  card.hidden = false;
  card.style.setProperty('--i', String(Math.min(index, 12)));
  return card;
}

function insertSettle(scroll) {
  if (motionCalm() || document.documentElement.classList.contains('lite')) return;
  scroll.animate([{ opacity: 0.4 }, { opacity: 1 }], { duration: 160, easing: 'ease-out' });
}

function insertPaletteSearch(value) {
  const palette = document.getElementById('palette');
  const scroll = palette && palette.querySelector('.iv-scroll');
  if (!scroll) return false;
  const term = String(value || '').trim();
  const box = scroll.querySelector('.iv-results');
  cancelAnimationFrame(INSERT_PAL.more);
  if (!term) {
    if (INSERT_PAL.results) insertSettle(scroll);
    INSERT_PAL.results = false;
    scroll.classList.remove('searching');
    box.hidden = true;
    box.replaceChildren();
    scroll.scrollTop = 0;
    insertPaletteActive(scroll.querySelector('.iv-card') || null, false);
    insertPaletteSpy();
    return true;
  }
  if (!INSERT_PAL.results) insertSettle(scroll);
  INSERT_PAL.results = true;
  scroll.classList.add('searching');
  const items = insertItems();
  let found = insertFind(items, term, 60);
  let head = 'Results';
  if (!found.length) {
    head = 'No matches';
    for (let cut = term.length - 1; cut >= 2 && !found.length; cut -= 1) found = insertFind(items, term.slice(0, cut), 12);
    if (!found.length) found = insertSuggest(items, new Set());
  }
  const quick = found.filter((item) => item.action);
  const cards = found.filter((item) => !item.action);
  const parts = [h('h3', { class: 'iv-head', text: head })];
  if (head !== 'Results') parts.push(h('div', { class: 'iv-sub', text: 'Closest' }));
  if (quick.length) parts.push(insertQuick(quick));
  if (cards.length) {
    const grid = h('div', { class: 'palette-grid iv-grid' });
    cards.slice(0, INSERT_FIRST).forEach((item, index) => grid.append(insertPooled(item, index)));
    parts.push(grid);
    if (cards.length > INSERT_FIRST) {
      INSERT_PAL.more = requestAnimationFrame(() => {
        if (grid.isConnected) cards.slice(INSERT_FIRST).forEach((item, index) => grid.append(insertPooled(item, INSERT_FIRST + index)));
      });
    }
  }
  box.replaceChildren(...parts);
  box.hidden = false;
  scroll.scrollTop = 0;
  insertPaletteActive(box.querySelector('.iv-card, .iv-chip'), false);
  insertPaletteSpy();
  return true;
}

function insertGridStep(cards, at, dir) {
  const now = cards[at];
  const box = now.getBoundingClientRect();
  const mid = box.left + box.width / 2;
  let best = null;
  let row = null;
  for (let i = at + dir; i >= 0 && i < cards.length; i += dir) {
    const r = cards[i].getBoundingClientRect();
    if ((r.top - box.top) * dir < 4) continue;
    if (row === null) row = r.top;
    else if (Math.abs(r.top - row) > 4) break;
    if (!best || Math.abs(r.left + r.width / 2 - mid) < Math.abs(best.r.left + best.r.width / 2 - mid)) best = { i, r };
  }
  return best ? best.i : at;
}

function insertPaletteKeys(event) {
  const palette = document.getElementById('palette');
  if (!palette || !palette.classList.contains('ins-vis')) return false;
  const inSearch = event.target.classList && event.target.classList.contains('palette-search');
  const inList = event.target.closest && event.target.closest('.iv-scroll');
  if (!inSearch && !inList) return false;
  const cards = insertPaletteVisible();
  const at = cards.indexOf(INSERT_PAL.active);
  const move = (index) => {
    event.preventDefault();
    event.stopPropagation();
    insertPaletteActive(cards[index]);
    if (inList) cards[index].focus({ preventScroll: true });
    return true;
  };
  if (event.altKey && (event.key === 'ArrowDown' || event.key === 'ArrowUp') || event.key === 'PageDown' || event.key === 'PageUp') {
    if (INSERT_PAL.results) return false;
    const tabs = [...palette.querySelectorAll('.iv-fam')];
    const now = tabs.findIndex((tab) => tab.classList.contains('on'));
    const step = event.key === 'ArrowDown' || event.key === 'PageDown' ? 1 : -1;
    const next = tabs[Math.max(0, Math.min(tabs.length - 1, now + step))];
    event.preventDefault();
    event.stopPropagation();
    if (next) insertPaletteJump(next.dataset.to);
    return true;
  }
  if (!cards.length) return false;
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    if (at < 0) return move(0);
    return move(insertGridStep(cards, at, event.key === 'ArrowDown' ? 1 : -1));
  }
  if ((event.key === 'ArrowRight' || event.key === 'ArrowLeft') && (inList || !palette.querySelector('.palette-search').value)) {
    const step = event.key === 'ArrowRight' ? 1 : -1;
    return move(Math.max(0, Math.min(cards.length - 1, (at < 0 ? -1 : at) + step)));
  }
  if (event.key === 'Enter') {
    const card = at >= 0 ? cards[at] : cards[0];
    event.preventDefault();
    event.stopPropagation();
    insertPalettePick(card);
    return true;
  }
  if ((event.key === 'Home' || event.key === 'End') && inList) return move(event.key === 'Home' ? 0 : cards.length - 1);
  if (inList && (event.key === 's' || event.key === 'S') && INSERT_PAL.active) {
    event.preventDefault();
    insertStarToggle(INSERT_PAL.active.template);
    return true;
  }
  return false;
}

window.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape' || document.querySelector('.help-view:not(.leaving)')) return;
  const palette = document.getElementById('palette');
  if (!palette || palette.hidden || palette.classList.contains('leaving') || !palette.classList.contains('ins-vis')) return;
  const search = palette.querySelector('.palette-search');
  const snap = palette.querySelector('.iv-snap');
  if (snap && !snap.hidden && !snap.classList.contains('leaving')) {
    event.preventDefault();
    event.stopImmediatePropagation();
    insertSnapClose();
    return;
  }
  if (INSERT_PAL.drag) {
    event.preventDefault();
    event.stopImmediatePropagation();
    insertDragEnd();
    return;
  }
  if (search && search.value) {
    event.preventDefault();
    event.stopImmediatePropagation();
    search.value = '';
    search.dispatchEvent(new Event('input'));
    search.focus();
  }
}, true);

holdOn('#palette .iv-scroll .iv-card');

function insertWarm() {
  const palette = document.getElementById('palette');
  const where = typeof S !== 'undefined' ? S.path || S.name || '' : '';
  if (!palette || !document.documentElement.classList.contains('flow-mode') || (INSERT_PAL.warmed === where && palette.querySelector('.iv-main'))) return;
  clearTimeout(INSERT_PAL.warmTimer);
  INSERT_PAL.warmTimer = setTimeout(() => {
    const go = (deadline) => {
      if (!palette.hidden || !document.documentElement.classList.contains('flow-mode') || (typeof FLOW !== 'undefined' && (!FLOW.editor || FLOW.holding))) return;
      if (deadline && !deadline.didTimeout && deadline.timeRemaining() < 30) {
        requestIdleCallback(go, { timeout: 5000 });
        return;
      }
      INSERT_PAL.warmed = where;
      insertPaletteFill();
    };
    if (typeof requestIdleCallback === 'function') requestIdleCallback(go, { timeout: 5000 });
    else go();
  }, 1500);
}

new MutationObserver(insertWarm).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
