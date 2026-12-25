if (typeof ICON_SET !== 'undefined') {
  Object.assign(ICON_SET, {
    learn: '<path d="M22 10 12 5 2 10l10 5 10-5z"/><path d="M6 12v5c3 2 9 2 12 0v-5"/><path d="M22 10v6"/>',
  });
}

const LEARN = { run: null, card: null, ring: null, aim: null, spot: null, facts: null, looking: 0, lookAt: 0, clock: 0, chasing: 0, movedAt: 0, typedAt: 0, picked: false, saving: null, saved: false, unwatch: null, tip: null, tipTimer: 0, wired: false };
const LEARN_KEY = 'studio.learn';
const LEARN_PAGE = 'studio.learnDoc';
const LEARN_FIRST = 6000;
const LEARN_SECOND = 12000;
const LEARN_LONGEST = 30000;
const LEARN_PAUSE = 1100;
const LEARN_CORE = ['write', 'cite', 'insert', 'export'];
const LEARN_SAMPLE = {
  title: 'How bees talk',
  sentence: 'Bees dance to show each other where the flowers are.',
  plain: 'This is my first page in Manicule.',
  source: { type: 'book', title: 'The Dance Language and Orientation of Bees', author: 'Karl von Frisch', date: '1967', year: '1967', publisher: 'Harvard University Press' },
  table: [['Dance', 'What it means'], ['Round dance', 'Food is close'], ['Waggle dance', 'Food is far']],
};

function learnState() {
  try {
    const saved = JSON.parse(localStorage.getItem(LEARN_KEY) || '{}');
    return { offered: Boolean(saved.offered), hidden: Boolean(saved.hidden), done: saved.done || {}, tips: saved.tips || {}, at: saved.at || null, tipAt: saved.tipAt || 0 };
  } catch (error) {
    return { offered: false, hidden: false, done: {}, tips: {}, at: null, tipAt: 0 };
  }
}

function learnSave(change) {
  const next = { ...learnState(), ...change };
  localStorage.setItem(LEARN_KEY, JSON.stringify(next));
  learnHomePaint();
  return next;
}

function learnPageGet() {
  try {
    return Object.keys(JSON.parse(localStorage.getItem(LEARN_PAGE) || '{}'))[0] || '';
  } catch (error) {
    return '';
  }
}

function learnPageSet(path) {
  if (path) localStorage.setItem(LEARN_PAGE, JSON.stringify({ [path]: 1 }));
  else localStorage.removeItem(LEARN_PAGE);
}

function learnMani() {
  return typeof MANI !== 'undefined' && typeof Mani !== 'undefined' && Mani.enabled ? Mani : null;
}

function learnSeen(el) {
  return Boolean(el && el.isConnected && el.getClientRects().length && !el.closest('[hidden], .leaving'));
}

function learnFirst(...picks) {
  for (const pick of picks) {
    const el = [...document.querySelectorAll(pick)].find(learnSeen);
    if (el) return el;
  }
  return null;
}

function learnAtHome() {
  return document.documentElement.classList.contains('home');
}

function learnEditor() {
  return typeof FLOW !== 'undefined' && FLOW.editor && FLOW.root && FLOW.editor.view ? FLOW.editor : null;
}

function learnDocOpen() {
  return Boolean(typeof S !== 'undefined' && S.name && !learnAtHome() && learnEditor());
}

function learnMode() {
  return typeof modeNow === 'function' ? modeNow() : 'write';
}

function learnIsSentence(line) {
  const words = line.text.split(/\s+/).filter(Boolean).length;
  return words >= 3 || line.text.length >= 12 || (words === 2 && (/[.!?\u2026\u3002\u061F]$/.test(line.text) || !line.caret));
}

function learnIsProse(line) {
  return /[^.]\.$/.test(line.text) && line.text.split(/\s+/).length >= 4;
}

function learnFacts() {
  const facts = { texts: [], blank: null, title: null, heading: null, sentence: null, wrote: false, cites: 0, blocks: [], table: null, filled: false, caret: null };
  const editor = learnEditor();
  if (!editor) return facts;
  const { doc, selection } = editor.state;
  doc.descendants((node, pos, parent, index) => {
    if (node.type.name === 'figureBlock') {
      if (!['bibliography', 'sources', 'pagebreak', 'contents'].includes(node.attrs.kind)) facts.blocks.push({ pos, node, kind: node.attrs.kind });
      return false;
    }
    if (!node.isTextblock) return true;
    const after = node.type.name === 'heading' ? parent.maybeChild(index + 1) : null;
    if (after && after.type.name === 'figureBlock' && ['bibliography', 'sources'].includes(after.attrs.kind)) return false;
    node.forEach((kid) => {
      if (kid.type.name === 'chip' && kid.attrs.kind === 'cite') facts.cites += 1;
    });
    facts.texts.push({ pos, node, text: node.textContent.trim(), heading: node.type.name === 'heading', caret: selection.from > pos && selection.from < pos + node.nodeSize });
    return false;
  });
  const written = facts.texts.filter((line) => line.text);
  facts.caret = facts.texts.find((line) => line.caret) || null;
  facts.title = written.find((line) => line.heading || !learnIsProse(line)) || null;
  facts.blank = facts.texts.find((line) => !line.text) || null;
  facts.heading = written.find((line) => line.heading) || null;
  const plain = written.filter((line) => !line.heading && (facts.heading || line !== facts.title));
  const full = plain.filter(learnIsSentence);
  facts.wrote = full.length > 0;
  facts.sentence = full[full.length - 1] || plain[plain.length - 1] || null;
  facts.table = facts.blocks.find((block) => block.kind === 'table') || null;
  facts.filled = Boolean(facts.table) && learnFilled(facts.table.node.attrs.src);
  return facts;
}

function learnNamedPage() {
  const name = learnTitleNow() || (typeof headerValue === 'function' ? String(headerValue('title') || '').trim() : '');
  return name.length >= 2 && !/^untitled document( \d+)?$/i.test(name);
}

function learnRecord(chars, step) {
  const live = chars && typeof PR !== 'undefined' && PR.open && typeof proofSend === 'function';
  if (live) {
    PR.touchedAt = Date.now();
    proofFlush();
  }
  const done = () => {
    if (!live) return;
    PR.touchedAt = Date.now();
    proofTake();
    proofEnsure();
    proofSend('paste', chars, { chars });
    PR.pasteAt = 0;
  };
  return Promise.resolve(step()).finally(done);
}

function learnPlaced() {
  if (typeof PR !== 'undefined') Object.assign(PR, { touchedAt: Date.now(), pasteAt: Date.now() + 1200 });
}

function learnPutIn(build) {
  const { view, state } = learnEditor();
  learnPlaced();
  view.dispatch(build(state.tr).setMeta('paste', true));
}

function learnFilled(src) {
  return String(src || '').split('\n').some((line) => line.includes('|') && /[^\s|:-]/.test(line));
}

function learnSources() {
  return typeof srcEntries === 'function' ? Object.keys(srcEntries()).length : 0;
}

function learnSourceName() {
  if (typeof srcEntries !== 'function') return '';
  const all = Object.values(srcEntries());
  const last = all[all.length - 1];
  const name = last ? String(last.title || '').replace(/[{}*_]/g, '').trim() : '';
  return name.length > 32 ? `${name.slice(0, 30).trim()}\u2026` : name;
}

function learnBox(target) {
  if (!target) return null;
  try {
    const box = target.box ? target.box() : target.el.getBoundingClientRect();
    if (!box || (!box.width && !box.height)) return null;
    return { left: box.left, top: box.top, right: box.right, bottom: box.bottom, width: box.right - box.left, height: box.bottom - box.top };
  } catch (error) {
    return null;
  }
}

function learnLineTarget(line) {
  const el = line && learnEditor().view.nodeDOM(line.pos);
  return el && el.getBoundingClientRect ? { el } : null;
}

function learnEndTarget(line, back = 0) {
  if (!line) return null;
  const { view } = learnEditor();
  const el = view.nodeDOM(line.pos);
  const pos = line.pos + line.node.nodeSize - 1 - back;
  return {
    el,
    pos,
    box: () => {
      const at = view.coordsAtPos(Math.min(pos, view.state.doc.content.size));
      return { left: at.left + 3, right: at.left + 19, top: at.top, bottom: at.bottom, width: 16, height: at.bottom - at.top };
    },
    word: () => {
      const end = Math.min(pos + back, view.state.doc.content.size);
      const at = view.coordsAtPos(end);
      const last = /[^\s\uFFFC]*$/.exec(view.state.doc.textBetween(Math.max(line.pos + 1, end - 40), end, '', '\uFFFC'))[0].length;
      const from = view.coordsAtPos(end - last);
      const left = Math.abs(from.top - at.top) < 4 ? from.left : at.left;
      return { left, right: at.left + 8, top: at.top, bottom: at.bottom, width: at.left + 8 - left, height: at.bottom - at.top };
    },
  };
}

function learnNow() {
  if (!LEARN.facts || LEARN.factsOf !== (learnEditor() && learnEditor().state)) {
    LEARN.facts = learnFacts();
    LEARN.factsOf = learnEditor() && learnEditor().state;
  }
  return LEARN.facts;
}

function learnUnder(facts) {
  const after = facts.texts.find((line) => !line.text && line.pos > (facts.title ? facts.title.pos : -1));
  if (facts.caret && facts.caret !== facts.title && !facts.caret.heading) return facts.caret;
  return after || null;
}

function learnStopSign(line) {
  return line && line.node.lastChild && line.node.lastChild.isText && /[.!?\u2026]$/.test(line.node.lastChild.text) ? 1 : 0;
}

const LEARN_PLACES = {
  write: { find: ['#modeSwitch [data-mode="write"]', '[data-mode="write"]'], named: ['Write'], sides: ['below'] },
  think: { find: ['#modeSwitch [data-mode="think"]', '[data-mode="think"]'], named: ['Think'], sides: ['below'] },
  edit: { find: ['#dock .view-opt[data-view="write"]', '[data-view="write"]'], named: ['Edit'], sides: ['above', 'left'] },
  print: { find: ['#dock .view-opt[data-view="preview"]', '[data-view="preview"]'], named: ['Print view', 'Print'], sides: ['above', 'left'], mode: 'write' },
  line: { find: [() => learnLineTarget(learnNow().title || learnNow().blank || learnNow().texts[0])], sides: ['left', 'right'], mode: 'write', page: true },
  under: { find: [() => learnLineTarget(learnUnder(learnNow()))], sides: ['left', 'right'], mode: 'write', page: true },
  text: { find: [() => learnLineTarget(learnNow().caret || learnNow().title || learnNow().blank)], sides: ['below', 'above'], mode: 'write', page: true },
  titleEnd: { find: [() => learnEndTarget(learnNow().title)], sides: ['right', 'below'], mode: 'write', page: true },
  citeSpot: { find: [() => learnEndTarget(learnNow().sentence, learnStopSign(learnNow().sentence)), () => learnEndTarget(learnNow().caret || learnNow().title)], sides: ['right', 'below'], gap: 40, mode: 'write', page: true },
  style: { find: ['#fbar .fpick.style'], named: ['Text', 'Heading'], inside: '#fbar', sides: ['below'], bar: true, mode: 'write', page: true },
  heading: { find: [], named: ['Heading'], inside: '.fmenu, .menu', sides: ['right', 'left'], from: 'style', mode: 'write', page: true },
  more: { find: ['#phoneMore'], sides: ['below'] },
  sources: { find: ['#sourcesBtn'], named: ['Sources'], sides: ['below'], mode: 'write', page: true },
  newSource: { find: [], named: ['Add a new source'], inside: '.fmenu.fslash', sides: ['above', 'left', 'right'], mode: 'write', page: true },
  sourceNew: { find: ['#panel .srcs-add', '#panel [data-new-source]'], named: ['Add source'], inside: '#panel', sides: ['left'], from: 'sources' },
  sourceTitle: { find: ['.src-box input[data-name="title"]', '#panel input[data-name="title"]'], sides: ['left', 'right'], from: 'sourceNew' },
  sourceAuthor: { find: ['.src-box input[data-name="author"]', '#panel input[data-name="author"]'], sides: ['left', 'right'], from: 'sourceNew' },
  sourceSave: { find: ['.src-box .solid[data-save]', '.src-box [data-save]', '#panel [data-save]'], sides: ['left', 'below', 'above'], from: 'sourceNew' },
  citeRow: { find: [() => learnCiteRow()], sides: ['right', 'left'], mode: 'write', page: true },
  insert: { find: ['#fbar .fpick.addmenu', '#insertBtn'], named: ['Insert'], sides: ['below'], bar: true, mode: 'write', page: true },
  insertTable: { find: [() => learnTile()], named: ['Table'], inside: '#palette', sides: ['right', 'below', 'left'], from: 'insert' },
  cell: { find: ['.sheet-table td[data-r="0"][data-c="0"]', () => learnTableTarget()], sides: ['left', 'right', 'above'], mode: 'write', page: true },
  export: { find: ['#export'], named: ['Export'], sides: ['below'] },
  exportKinds: { find: ['.xp-sheet .xp-kinds'], sides: ['left', 'right'], from: 'export' },
  exportGo: { find: ['.xp-sheet .xp-go'], sides: ['left', 'below', 'right'], from: 'export' },
  check: { find: ['#checkBtn'], named: ['Check'], sides: ['below'], from: 'more' },
  thesis: { find: ['.tk-card.tk-thesis'], sides: ['left', 'right', 'below'], mode: 'think' },
  aiKind: { find: ['#aiHub .ai-step[data-step="1"]'], sides: ['left', 'right'], open: () => learnOpenAi() },
  aiCopy: { find: ['#aiHub .ai-copy-text'], sides: ['left', 'right', 'above'], open: () => learnOpenAi() },
  aiPaste: { find: ['#aiHub .ai-paste'], sides: ['left', 'right', 'above'], open: () => learnOpenAi() },
};

function learnOpenAi() {
  if (typeof aiOpen === 'function' && !aiShown()) aiOpen(null);
}

const LEARN_WORDS = {
  write: 'Go back to Write',
  edit: 'Press Edit to go back',
  think: 'Open Think',
  style: 'Press this for text styles',
  more: 'Open this menu',
  sources: 'Open Sources',
  sourceNew: 'Press Add source',
  insert: 'Open Insert',
  export: 'Open Export',
};

const LEARN_SHEETS = '.src-back, .xp-sheet, .cmd-back, .sview-back, .fv-back, .keys-back, .an-back, .help-view, #palette, #gallery, #appearance, #phoneSheet, .pf-sheet, .whatsnew, .fmenu, .menu, .fpop, .fpanel, #panel, [role="dialog"]';
const LEARN_BARS = '#bar, #fbar, #dock, #statusPill, #panel, .sheet-bar';
const LEARN_OURS = '#mani-layer, .learn-card, .learn-ring, #toast';

function learnTableTarget() {
  const { table } = learnNow();
  const el = table && learnEditor().view.nodeDOM(table.pos);
  if (!el || !el.querySelector) return null;
  return { el: el.querySelector('td, th') || el };
}

function learnTile() {
  const tiles = [...document.querySelectorAll('#palette .iv-card[data-key="table"]')].filter((el) => !el.hidden && learnSeen(el));
  const now = LEARN.aim && LEARN.aim.target ? LEARN.aim.target.el : null;
  const el = (tiles.includes(now) && learnInView(now) && now) || tiles.find((one) => learnInView(one)) || (tiles.includes(now) && now) || tiles[0];
  if (!el) return null;
  const next = el.nextElementSibling;
  const pair = next && next.dataset.key === 'image' && !next.hidden ? next : null;
  return {
    el,
    shape: true,
    box: () => {
      const a = el.getBoundingClientRect();
      const b = pair && pair.isConnected ? pair.getBoundingClientRect() : a;
      if (Math.abs(a.top - b.top) > 2) return a;
      return { left: a.left, top: a.top, right: b.right, bottom: Math.max(a.bottom, b.bottom), width: b.right - a.left, height: Math.max(a.bottom, b.bottom) - a.top };
    },
  };
}

function learnLeads() {
  const { run } = LEARN;
  return run && run.lesson.id === 'insert' && !run.reached.has('insert.block') ? ['table', 'image'] : [];
}

function learnFrame(el) {
  const frame = { left: 0, top: 0, right: innerWidth, bottom: innerHeight };
  for (let up = el.parentElement; up && up !== document.body; up = up.parentElement) {
    if (!/auto|scroll/.test(getComputedStyle(up).overflowY)) continue;
    const box = up.getBoundingClientRect();
    frame.left = Math.max(frame.left, box.left);
    frame.top = Math.max(frame.top, box.top);
    frame.right = Math.min(frame.right, box.right);
    frame.bottom = Math.min(frame.bottom, box.bottom);
  }
  return frame;
}

function learnInView(el, box = el.getBoundingClientRect()) {
  const frame = learnFrame(el);
  const x = (box.left + box.right) / 2;
  const y = (box.top + Math.min(box.bottom, box.top + 120)) / 2;
  return x > frame.left && x < frame.right && y > frame.top && y < frame.bottom;
}

function learnCiteRow() {
  const list = learnFirst('.fmenu.fslash');
  if (!list || typeof FLOW === 'undefined' || !FLOW.slash || FLOW.slash.mode !== 'at') return null;
  const rows = [...list.querySelectorAll('.frow')].filter(learnSeen);
  const at = (FLOW.slash.list || []).findIndex((item) => /source/i.test(item.group || '') || /^\[@/.test(String(item.insert || item.cite || '')));
  const el = rows[Math.max(0, at)] || rows[0];
  return el ? { el } : null;
}

function learnNamed(names, inside) {
  const roots = inside ? [...document.querySelectorAll(inside)].filter(learnSeen) : [document.body];
  const clean = (text) => String(text || '').replace(/\s*\([^)]*\)\s*$/, '').trim();
  for (const root of roots) {
    const all = [...root.querySelectorAll('button, [role="button"], [role="menuitem"], [role="option"], [role="tab"], a[href]')].filter((el) => !el.closest(LEARN_OURS));
    for (const name of names) {
      const el = all.find((one) => learnSeen(one) && [one.querySelector('.frow-main') ? one.querySelector('.frow-main').textContent : one.textContent, one.title, one.dataset.tip, one.getAttribute('aria-label')].some((text) => clean(text) === name));
      if (el) return el;
    }
  }
  return null;
}

function learnFind(name) {
  const place = LEARN_PLACES[name];
  if (!place) return null;
  for (const pick of place.find) {
    const found = typeof pick === 'function' ? pick() : { el: learnFirst(pick) };
    if (found && found.el && learnSeen(found.el)) return found;
  }
  const el = place.named ? learnNamed(place.named, place.inside) : null;
  return el ? { el } : null;
}

function learnOver(target) {
  const box = learnBox(target);
  if (!box) return null;
  const x = Math.min(box.right - 2, box.left + box.width / 2);
  const y = Math.min(box.bottom - 2, box.top + Math.min(box.height / 2, 30));
  if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) return null;
  const top = document.elementsFromPoint(x, y).find((el) => !el.closest(LEARN_OURS));
  if (!top || target.el.contains(top) || top.contains(target.el)) return null;
  const root = learnEditor() && learnEditor().view.dom;
  if (root && root.contains(target.el) && (root.contains(top) || (top.closest('#pages, .flow-doc, #scroll') && !top.closest(LEARN_SHEETS)))) return null;
  return top;
}

function learnCloser(node) {
  const sheet = node.closest(LEARN_SHEETS);
  if (!sheet) return null;
  const el = [...sheet.querySelectorAll('[title="Close"], [aria-label="Close"], [data-tip="Close"], [title^="Close ("], [data-tip^="Close ("]')].find(learnSeen);
  return el ? { el } : { el: sheet, escape: true };
}

function learnBarDown() {
  return document.documentElement.classList.contains('phone') && !learnSeen(document.getElementById('fbar'));
}

function learnResolve(want, deep = 0) {
  const place = LEARN_PLACES[want.at];
  if (!place) return { ...want, name: want.at, target: null };
  if (place.mode && learnMode() !== place.mode) return learnResolve({ at: place.mode, text: LEARN_WORDS[place.mode] }, deep + 1);
  if (place.page && typeof FLOW !== 'undefined' && !FLOW.on) return learnResolve({ at: 'edit', text: LEARN_WORDS.edit }, deep + 1);
  const target = learnFind(want.at);
  if (!target && place.bar && learnBarDown()) return learnResolve({ at: 'text', text: 'Tap your text' }, deep + 1);
  if (!target && place.from && deep < 4) {
    const first = learnResolve({ at: place.from, text: LEARN_WORDS[place.from] || want.text }, deep + 1);
    if (first.target) return first;
  }
  if (!target) return { ...want, name: want.at, target: null, sides: [] };
  const over = learnOver(target);
  const closer = over ? learnCloser(over) : null;
  if (closer) return { name: closer.escape ? 'escape' : 'close', text: closer.escape ? 'Press Esc to close this' : 'Close this first', target: closer, sides: closer.escape ? ['above', 'left', 'right', 'below'] : ['left', 'below'] };
  return { ...want, name: want.at, target, sides: place.sides || [], gap: place.gap || 0 };
}

function learnBold(line) {
  const kid = line && line.node.firstChild;
  return Boolean(kid && !line.heading && kid.marks.some((mark) => ['bold', 'fmt', 'underline'].includes(mark.type.name)));
}

function learnSourceGuide(facts, run) {
  const title = learnFind('sourceTitle');
  if (title) {
    const author = learnFind('sourceAuthor');
    if (!title.el.value.trim()) return { at: 'sourceTitle', text: 'Type the title of a book or page', typed: true, offer: true };
    if (author && !author.el.value.trim() && !run.flags.author) return { at: 'sourceAuthor', text: 'Type who wrote it', typed: true };
    const save = learnFind('sourceSave');
    return { at: 'sourceSave', text: `Press ${learnLabel(save, 'Add source')}` };
  }
  if (learnFind('sourceNew')) return { at: 'sourceNew', text: 'Press Add source' };
  if (!learnFind('sources') && learnMode() === 'write' && FLOW.on) {
    if (learnFind('newSource')) return { at: 'newSource', text: 'Pick Add a new source' };
    return facts.sentence ? learnCiteGuide(facts) : learnSentenceGuide(facts);
  }
  return { at: 'sources', text: 'Open Sources' };
}

function learnLabel(target, otherwise) {
  const text = target ? target.el.textContent.trim() : '';
  return text || otherwise;
}

function learnSentenceGuide(facts) {
  const line = facts.caret;
  const under = learnUnder(facts);
  const here = learnEditor().view.hasFocus();
  if (here && line && line.text && (line.heading || line === facts.title)) return { at: 'titleEnd', text: 'Press Enter, then write a sentence', typed: true };
  if (here && line && !line.heading) return { at: 'under', text: 'Write a sentence', typed: true };
  if (under) return { at: 'under', text: 'Click here and write a sentence', typed: true };
  return { at: 'titleEnd', text: 'Click here, press Enter and write a sentence', typed: true };
}

function learnCiteGuide(facts) {
  if (learnCiteRow()) return { at: 'citeRow', text: 'Pick your source' };
  const before = learnBefore();
  return { at: 'citeSpot', text: learnEditor().view.hasFocus() && /[\s([]$/.test(before) ? 'Type @' : 'Type a space, then @' };
}

function learnBefore() {
  const { $from } = learnEditor().state.selection;
  return $from.parent.isTextblock ? $from.parent.textBetween(0, $from.parentOffset, '', '\uFFFC') : '';
}

function learnCiteWrong(facts) {
  if (learnCiteRow()) return null;
  const line = facts.caret;
  const text = line ? line.text : '';
  if (/[^\s([]@\w*$/.test(learnBefore())) return { at: 'citeSpot', text: 'Put a space before @' };
  if (/(^|[\s([])@$/.test(learnBefore())) return line.heading ? { at: 'citeSpot', text: 'Cite in the text, not in the heading' } : { at: 'citeSpot', text: 'The list closed. Type a space, then @' };
  if (/\([^()]*\b(\d{4}|n\.d\.)\)/.test(text)) return { at: 'citeSpot', text: 'Manicule writes that for you. Type a space, then @' };
  return null;
}

const LEARN_LESSONS = [
  {
    id: 'write',
    title: 'Write with a heading',
    go: 'write a page',
    time: '20 s',
    page: true,
    end: (facts) => (facts.heading && facts.wrote ? 'You have a heading and some text' : facts.heading ? 'You have a heading' : 'You have some text'),
    steps: [
      {
        id: 'title',
        typed: true,
        guide: (facts) => (facts.texts.length && !facts.title && !facts.blank ? { at: 'line', text: 'Press Enter, then type a title', typed: true } : { at: 'line', text: 'Type a title', more: 'Click this line and type a title', typed: true }),
        done: (facts) => (Boolean(facts.title) && facts.title.text.length >= 2) || learnNamedPage(),
        said: 'Title added',
        show: async (hand) => {
          await hand.topLine();
          await hand.type(LEARN_SAMPLE.title);
        },
      },
      {
        id: 'heading',
        when: (facts, run) => Boolean(facts.title) || run.reached.has('write.title'),
        guide: (facts) => {
          if (!facts.title) return { at: 'line', text: facts.blank ? 'Type a heading on the page' : 'Press Enter, then type a heading', typed: true };
          if (learnFind('heading')) return { at: 'heading', text: 'Pick Heading' };
          if (facts.caret && facts.caret !== facts.title) return { at: 'titleEnd', text: 'Click your title' };
          return { at: 'style', text: 'Make it a heading', more: 'Press this button, then pick Heading' };
        },
        done: (facts) => Boolean(facts.heading),
        wrong: (facts) => {
          if (learnFind('heading') || !facts.title) return null;
          if (learnBold(facts.title)) return { at: 'style', text: 'For a heading, press this and pick Heading' };
          if (/^#{1,6}\S/.test(facts.title.text)) return { at: 'style', text: 'Put a space after #, or pick Heading here' };
          return null;
        },
        said: 'Heading added',
        show: async (hand) => {
          if (!learnNow().title) {
            await hand.topLine();
            await hand.type(LEARN_SAMPLE.title);
          }
          await hand.caret(() => learnNow().title, 'titleEnd');
          await hand.press('heading');
        },
      },
      {
        id: 'sentence',
        typed: true,
        guide: learnSentenceGuide,
        done: (facts) => facts.wrote,
        wrong: (facts, run) => (facts.heading && facts.caret === facts.heading && facts.heading.text.length > (run.base.heading || '').length + 12 && run.base.heading ? { at: 'titleEnd', text: 'That went into the heading. Press Enter first', typed: true } : null),
        said: 'Sentence added',
        show: async (hand) => {
          const own = learnNow().title && learnNow().title.text !== LEARN_SAMPLE.title;
          await hand.nextLine();
          await hand.type(own ? LEARN_SAMPLE.plain : LEARN_SAMPLE.sentence);
        },
      },
    ],
  },
  {
    id: 'cite',
    title: 'Add a source and cite it',
    go: 'add a source',
    time: '30 s',
    page: true,
    words: true,
    begun: () => Boolean(learnFind('sourceTitle') || learnFind('sourceNew')),
    end: (facts) => (facts.cites ? 'The reference list writes itself' : 'To cite it later, type @'),
    steps: [
      {
        id: 'source',
        guide: learnSourceGuide,
        done: (facts) => learnSources() > 0 || facts.cites > 0,
        wrong: (facts) => (!learnFind('sourceTitle') && !learnFind('sourceNew') && facts.caret && /https?:\/\/\S+$/.test(facts.caret.text) ? { at: 'sources', text: 'A link goes in Sources. Open it here' } : null),
        said: () => (learnSourceName() ? `Saved: ${learnSourceName()}` : 'Source saved'),
        after: () => learnCaretTo(learnNow().sentence || learnNow().title, true),
        show: async (hand) => {
          const small = !learnFind('sources') && !learnFind('sourceTitle') && !learnFind('sourceNew');
          if (small) {
            await hand.at();
            await hand.press('newSource');
          }
          await hand.point('sourceTitle', 'Type the title');
          await hand.fill('sourceTitle', LEARN_SAMPLE.source.title);
          if (learnFind('sourceAuthor')) {
            await hand.point('sourceAuthor', 'Type who wrote it');
            await hand.fill('sourceAuthor', LEARN_SAMPLE.source.author);
          }
          if (small) return hand.press('sourceSave');
          await hand.point('sourceSave', `Press ${learnLabel(learnFind('sourceSave'), 'Add source')}`);
          Mani.tap();
          await hand.rest(320);
          addSource(LEARN_SAMPLE.source);
          srcHomeShow('list');
          await hand.rest(700);
        },
      },
      {
        id: 'cite',
        when: (facts, run) => learnSources() > 0 || !run.skipped.has('cite.source'),
        needs: (facts) => (learnSources() > 0 || facts.cites > 0 ? '' : 'source'),
        guide: (facts) => (facts.sentence ? learnCiteGuide(facts) : learnSentenceGuide(facts)),
        done: (facts) => facts.cites > 0,
        wrong: learnCiteWrong,
        said: 'That is your first citation',
        after: () => learnCaretTo(learnNow().sentence),
        show: async (hand) => {
          await hand.at();
          await hand.press('citeRow');
        },
      },
    ],
  },
  {
    id: 'insert',
    title: 'Add a table or image',
    go: 'add a table',
    time: '20 s',
    page: true,
    words: true,
    begun: () => learnSeen(document.getElementById('palette')),
    end: 'Everything else in Insert works the same way',
    steps: [
      {
        id: 'block',
        guide: () => (learnSeen(document.getElementById('palette')) ? { at: 'insertTable', text: 'Pick Table or Image' } : { at: 'insert', text: 'Open Insert' }),
        done: (facts) => facts.blocks.length > 0,
        wrong: () => (/\S\/$/.test(learnBefore()) && !learnFirst('.fmenu.fslash') ? { at: 'insert', text: '/ works on an empty line. Or open Insert here' } : null),
        said: (facts) => `${{ table: 'Table', figure: 'Image', image: 'Image', chart: 'Chart' }[facts.blocks[0] && facts.blocks[0].kind] || 'Block'} added`,
        show: async (hand) => {
          learnCaretTo(learnNow().sentence || learnNow().title);
          await hand.press('insertTable');
        },
      },
      {
        id: 'cell',
        typed: true,
        when: (facts) => Boolean(facts.table),
        guide: () => ({ at: 'cell', text: 'Type in the table', more: 'Click a box and type' }),
        done: (facts) => facts.filled,
        said: 'The table grows as you type',
        show: async (hand) => {
          await hand.point('cell', 'Type in the table');
          await hand.table(LEARN_SAMPLE.table);
        },
      },
    ],
  },
  {
    id: 'export',
    title: 'Export your page',
    go: 'export it',
    time: '15 s',
    begun: () => learnSeen(document.querySelector('.xp-sheet')),
    end: 'Export is always here',
    steps: [
      {
        id: 'open',
        guide: () => ({ at: 'export', text: 'Open Export' }),
        done: () => learnSeen(document.querySelector('.xp-sheet')) || LEARN.saved,
        said: '',
        show: async (hand) => {
          await hand.press('export');
        },
      },
      {
        id: 'save',
        follows: 'open',
        guide: () => (LEARN.picked ? { at: 'exportGo', text: `Press ${learnLabel(learnFind('exportGo'), 'Export')}` } : { at: 'exportKinds', text: 'Pick PDF or Word' }),
        done: () => LEARN.saved || !learnSeen(document.querySelector('.xp-sheet')),
        said: 'Export is always here',
        show: async (hand) => {
          await hand.point('exportKinds', 'Pick PDF or Word');
          await hand.press('exportGo');
        },
      },
    ],
  },
  {
    id: 'print',
    title: 'See it as it prints',
    time: '15 s',
    end: 'Your PDF looks exactly like this',
    steps: [
      {
        id: 'look',
        guide: () => ({ at: 'print', text: 'Open Print view' }),
        done: () => typeof FLOW !== 'undefined' && !FLOW.on,
        said: 'These are your pages',
        show: async (hand) => {
          await hand.press('print');
        },
      },
      {
        id: 'back',
        follows: 'look',
        guide: () => ({ at: 'edit', text: 'Press Edit to go back' }),
        done: () => typeof FLOW !== 'undefined' && FLOW.on,
        said: '',
        show: async (hand) => {
          await hand.press('edit');
        },
      },
    ],
  },
  {
    id: 'think',
    title: 'Plan in Think',
    time: '30 s',
    page: true,
    end: 'Your plan stays with the document',
    steps: [
      {
        id: 'open',
        guide: () => ({ at: 'think', text: 'Open Think' }),
        done: () => learnMode() === 'think',
        said: '',
        show: async (hand) => {
          await hand.press('think');
        },
      },
      {
        id: 'claim',
        guide: () => (learnFirst('.tk-card.tk-thesis.tk-sel') ? { at: 'thesis', text: 'Press Tab to add a claim' } : { at: 'thesis', text: 'Click the big card' }),
        done: () => learnClaims() > 0,
        said: 'Claim added',
        show: async (hand) => {
          await hand.press('thesis');
          await hand.rest(300);
          document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Tab', code: 'Tab', bubbles: true, cancelable: true }));
        },
      },
      {
        id: 'back',
        follows: 'open',
        guide: () => ({ at: 'write', text: 'Go back to Write' }),
        done: () => learnMode() === 'write',
        said: '',
        show: async (hand) => {
          await hand.press('write');
        },
      },
    ],
  },
  {
    id: 'check',
    title: 'Check your document',
    time: '10 s',
    end: 'Everything to fix is in this list',
    steps: [
      {
        id: 'open',
        guide: () => ({ at: 'check', text: 'Press Check' }),
        done: () => typeof CHECK !== 'undefined' && Boolean(CHECK.open),
        said: '',
        show: async (hand) => {
          await hand.press('check');
        },
      },
    ],
  },
];

function learnClaims() {
  return typeof THINK !== 'undefined' && THINK.board ? THINK.board.nodes.filter((node) => node.kind === 'claim').length : 0;
}

function learnTitleNow() {
  const input = document.getElementById('title');
  return input ? input.value.trim() : '';
}

function learnLesson(id) {
  return LEARN_LESSONS.find((lesson) => lesson.id === id) || null;
}

function learnKey(lesson, step) {
  return `${lesson.id}.${step.id}`;
}

function learnStep() {
  const run = LEARN.run;
  return run ? run.lesson.steps[run.index] || null : null;
}

function learnTyping(wait = LEARN_PAUSE) {
  return Math.max(0, LEARN.typedAt + wait - performance.now());
}

function learnHere(run) {
  if (!learnDocOpen()) return false;
  if (run.page && S.path !== run.path && S.path === learnPageGet()) run.path = S.path;
  return S.path === run.path;
}

function learnHeld() {
  return Boolean(LEARN.saving || learnFirst('.fp-back'));
}

function learnCard() {
  if (LEARN.card && LEARN.card.isConnected) return LEARN.card;
  document.querySelectorAll('.learn-card, .learn-ring').forEach((node) => node.remove());
  LEARN.ring = h('div', { class: 'learn-ring', 'aria-hidden': 'true' });
  const pill = (name, text, run) => h('button', { type: 'button', class: `pill small ${name}`, text, onclick: run });
  LEARN.card = h(
    'div',
    { class: 'learn-card', role: 'region', 'aria-label': 'Lesson' },
    h('div', { class: 'learn-dots', 'aria-hidden': 'true' }),
    h('div', { class: 'learn-say' }, h('span', { class: 'learn-ok', html: icon('check', 13), 'aria-hidden': 'true' }), h('div', { class: 'learn-text', role: 'status', 'aria-live': 'polite' })),
    h('div', { class: 'learn-foot' }, pill('quiet learn-skip', '', () => learnLeave()), pill('quiet learn-next', 'Next', () => learnPass()), pill('solid learn-go', 'Show me', () => learnGo())),
  );
  ['mousedown', 'pointerdown'].forEach((name) => LEARN.card.addEventListener(name, (event) => {
    event.stopPropagation();
    if (name === 'mousedown') event.preventDefault();
  }));
  document.body.append(LEARN.ring, LEARN.card);
  return LEARN.card;
}

function learnDots(run) {
  const lessons = run.course ? run.course.map(learnLesson) : [run.lesson];
  return lessons.map((lesson) => h('span', { class: 'learn-group' }, ...lesson.steps.map((step) => {
    const key = learnKey(lesson, step);
    const now = lesson === run.lesson && step === learnStep() && run.phase !== 'end';
    return h('i', { class: run.reached.has(key) ? 'done' : now ? 'now' : '' });
  })));
}

function learnWords(run) {
  if (run.phase === 'end') return typeof run.lesson.end === 'function' ? run.lesson.end(run.facts || learnNow()) : run.lesson.end;
  if (run.phase === 'cheer') return run.said;
  if (run.flash && run.flash.until > performance.now()) return run.flash.text;
  const aim = LEARN.aim;
  if (!aim) return '';
  return (run.level && aim.more) || aim.text;
}

function learnPaint() {
  const run = LEARN.run;
  if (!run) return;
  const card = learnCard();
  const text = card.querySelector('.learn-text');
  const words = learnWords(run);
  const flash = Boolean(run.flash && run.flash.until > performance.now());
  const ended = run.phase === 'end';
  const lost = Boolean(run.phase === 'step' && LEARN.aim && !LEARN.aim.target);
  const next = ended ? learnNextId(run) : '';
  const sign = [words, run.phase, flash, lost, run.help, Boolean(run.show), Boolean(LEARN.aim && LEARN.aim.offer), run.lesson.id, run.index, [...run.reached].join()].join('|');
  if (card.dataset.sign === sign) return;
  card.dataset.sign = sign;
  card.classList.toggle('ok', run.phase === 'cheer' || flash || ended);
  card.classList.toggle('end', ended);
  if (text.textContent !== words) {
    text.textContent = words;
    if (!motionCalm()) card.querySelector('.learn-say').animate([{ opacity: 0, transform: 'translateY(5px)' }, { opacity: 1, transform: 'none' }], { duration: 240, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' });
  }
  card.querySelector('.learn-dots').replaceChildren(...learnDots(run));
  const skip = card.querySelector('.learn-skip');
  const pass = card.querySelector('.learn-next');
  const go = card.querySelector('.learn-go');
  skip.textContent = ended && run.course ? 'Start writing' : run.course ? 'Skip all' : 'Close';
  skip.hidden = ended && !run.course;
  pass.hidden = ended || Boolean(run.show);
  pass.classList.toggle('solid', lost);
  pass.classList.toggle('quiet', !lost);
  const label = ended ? (next ? `Next: ${learnLesson(next).go}` : run.from ? 'Back to my document' : 'Done') : run.show ? 'Stop' : LEARN.aim && LEARN.aim.offer && !run.help ? 'Use an example' : 'Show me';
  const able = Boolean(learnStep() && learnStep().show);
  const wanted = ended || Boolean(run.show) || (!lost && able && (run.help || Boolean(LEARN.aim && LEARN.aim.offer)));
  const fresh = wanted && (go.hidden || go.textContent !== label);
  go.textContent = label;
  go.hidden = !wanted;
  if (fresh && !motionCalm()) go.animate([{ opacity: 0, transform: 'scale(0.8)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: motionEase('spring') });
}

function learnZoom(node) {
  return (node && parseFloat(getComputedStyle(node).zoom)) || 1;
}

function learnHits(a, b, pad = 0) {
  return a.left < b.right + pad && a.right > b.left - pad && a.top < b.bottom + pad && a.bottom > b.top - pad;
}

function learnBusyAt(box) {
  let busy = 0;
  for (let i = 0; i < 4; i += 1) {
    for (let j = 0; j < 3; j += 1) {
      const x = box.left + 3 + ((box.right - box.left - 6) * i) / 3;
      const y = box.top + 3 + ((box.bottom - box.top - 6) * j) / 2;
      const node = document.elementsFromPoint(x, y).find((el) => !el.closest(LEARN_OURS));
      if (!node || node === document.documentElement || node === document.body) continue;
      if (node.closest('button, a[href], input, select, textarea, label, [role="button"], [role="menuitem"], [role="option"], td, th, .xp-sheet, #bar, #fbar') || maniOnText(node, x, y)) busy += 1;
    }
  }
  return busy;
}

function learnTexts(aim) {
  const editor = learnEditor();
  const el = aim && aim.target ? aim.target.el : null;
  if (!editor || !FLOW.on || learnMode() !== 'write' || (el && el.closest('.src-box, #palette, #aiHub'))) return [];
  const out = learnBoxes('.sheet-bar');
  const words = document.createRange();
  for (const el of editor.view.dom.children) {
    const box = el.getBoundingClientRect();
    if (box.bottom < 60 || !box.height) continue;
    if (box.top > innerHeight) break;
    if (!el.matches('p, h1, h2, h3, h4, h5, h6, blockquote, ul, ol')) {
      if (!el.matches('.fb, figure, table')) continue;
      if (aim && aim.target && el.contains(aim.target.el)) out.push(...[...el.querySelectorAll('td, th')].filter((cell) => cell !== aim.target.el && cell.textContent.trim()).map((cell) => cell.getBoundingClientRect()));
      else out.push(box);
      continue;
    }
    if (!el.textContent.trim()) continue;
    words.selectNodeContents(el);
    out.push(words.getBoundingClientRect());
  }
  return out;
}

function learnClear(aim) {
  const out = [];
  const inside = aim && aim.target ? aim.target.el : document.body;
  const picking = inside.closest('.fslash');
  document.querySelectorAll('.fmenu, .menu:not(.leaving), .fpop').forEach((node) => {
    if (learnSeen(node) && !node.closest('.learn-card')) out.push(node.getBoundingClientRect());
  });
  const editor = learnEditor();
  if (editor && editor.view.hasFocus() && !(inside.closest('.fmenu, .menu') && !picking)) {
    const { $from } = editor.state.selection;
    const el = $from.depth ? editor.view.nodeDOM($from.before($from.depth)) : null;
    if (el && el.getBoundingClientRect) {
      const box = el.getBoundingClientRect();
      const words = document.createRange();
      words.selectNodeContents(el);
      const text = words.getBoundingClientRect();
      if (box.height < 260) out.push({ left: box.left, right: Math.min(box.right, Math.max(text.right, box.left) + 90), top: box.top - 4, bottom: box.bottom + (picking ? 0 : 30), soft: el === inside || el.contains(inside) });
    }
  }
  const field = document.activeElement && document.activeElement.matches('input, textarea') ? document.activeElement : null;
  if (field && field !== inside) out.push(field.getBoundingClientRect());
  return out;
}

function learnBeside(where, by, width, height) {
  const gap = 8;
  const across = (by.left + by.right) / 2 - width / 2;
  const middle = (by.top + by.bottom) / 2 - height / 2;
  if (where === 'left') return [[by.left - width - gap, middle], [by.right - width, by.bottom + gap], [by.right - width, by.top - height - gap]];
  if (where === 'right') return [[by.right + gap, middle], [by.left, by.bottom + gap], [by.left, by.top - height - gap]];
  if (where === 'below') return [[across, by.bottom + gap], [by.right + gap, by.top + 12], [by.left - width - gap, by.top + 12]];
  return [[across, by.top - height - gap], [by.left - width - gap, by.bottom - height], [by.right + gap, by.bottom - height]];
}

function learnLayout(aim) {
  const card = learnCard();
  const zoom = learnZoom(card);
  const width = card.offsetWidth * zoom;
  const height = card.offsetHeight * zoom;
  const edge = 10;
  const real = aim.target ? learnBox(aim.target) : null;
  if (!real) return learnFar([...learnClear(null), ...learnTexts(null)], width, height);
  const wide = (real.width > innerWidth * 0.7 && real.height > 90) || real.height > innerHeight * 0.7;
  const area = {
    left: Math.max(edge, Math.min(real.left, innerWidth - edge - 20)),
    right: Math.min(innerWidth - edge, Math.max(real.right, edge + 20)),
    top: Math.max(edge, Math.min(real.top, innerHeight - 90)),
    bottom: Math.min(innerHeight - edge, Math.max(real.bottom, edge + 20)),
  };
  const menu = aim.target.el.closest('.fmenu, .menu');
  if (menu) {
    const box = menu.getBoundingClientRect();
    if (area.left - box.left < 60) area.left = Math.min(area.left, box.left);
    if (box.right - area.right < 60) area.right = Math.max(area.right, box.right);
  }
  area.width = area.right - area.left;
  area.height = area.bottom - area.top;
  const taken = learnClear(aim);
  const keep = taken.filter((box) => !box.soft);
  const lines = taken.filter((box) => box.soft);
  const texts = learnTexts(aim);
  const sheet = aim.target.el.closest('.src-box, .xp-sheet, #palette, #panel, #aiHub, .tk-card');
  const cover = sheet ? sheet.getBoundingClientRect() : null;
  const mani = learnMani() && MANI.art && MANI.layers.point ? Mani : null;
  const inView = (box) => box.left >= edge - 4 && box.top >= edge - 4 && box.right <= innerWidth - edge + 4 && box.bottom <= innerHeight - edge + 4;
  const sides = [...new Set([...(aim.sides || []), 'left', 'right', 'below', 'above'])];
  const old = LEARN.spot && LEARN.spot.name === aim.name && LEARN.spot.el === aim.target.el ? LEARN.spot : null;
  const tries = [];
  sides.forEach((where, i) => [10, 26, 54].forEach((step, g) => {
    const gap = step + (where === 'right' ? aim.gap || 0 : 0);
    const hand = mani ? maniStand(area, where, gap) : null;
    if (hand && (!inView(hand.box) || learnHits(hand.box, area, 1) || keep.some((box) => learnHits(hand.box, box, 1)))) return;
    learnBeside(where, hand ? hand.box : area, width, height).forEach(([x, y], n) => {
      const left = Math.max(edge, Math.min(x, innerWidth - width - edge));
      const top = Math.max(edge, Math.min(y, innerHeight - height - edge));
      const box = { left, top, right: left + width, bottom: top + height };
      if (learnHits(box, area, 8) || (hand && learnHits(box, hand.box, 1)) || keep.some((one) => learnHits(box, one, 4)) || lines.some((one) => learnHits(box, one, 2))) return;
      if (hand && (Math.max(box.left - hand.box.right, hand.box.left - box.right, 0) > 40 || Math.max(box.top - hand.box.bottom, hand.box.top - box.bottom, 0) > 40)) return;
      const same = old && old.where === where && old.n === n && old.gap === gap;
      tries.push({ where, gap, n, hand, card: box, cost: i * 3 + g * 3 + n * 1.5 + (cover && learnHits(box, cover) ? 5 : 0) + (cover && hand && learnHits(hand.box, cover) ? 1 : 0) - (same ? 12 : 0) + texts.reduce((sum, one) => sum + (learnHits(box, one, 2) ? 40 : 0) + (hand && learnHits(hand.box, one) ? 40 : 0), 0) });
    });
  }));
  if (cover && sheet.matches('#panel, #aiHub, .src-box')) {
    const bar = document.getElementById('fbar');
    const under = learnSeen(bar) ? bar.getBoundingClientRect().bottom + 8 : edge;
    const top = Math.max(edge, Math.min(Math.max((area.top + area.bottom - height) / 2, cover.top, under), innerHeight - height - edge));
    [cover.left - width - 14, cover.right + 14].forEach((left, n) => {
      const box = { left, top, right: left + width, bottom: top + height };
      if (!inView(box) || keep.some((one) => learnHits(box, one, 4)) || lines.some((one) => learnHits(box, one, 2)) || texts.some((one) => learnHits(box, one, 2))) return;
      sides.forEach((where, i) => {
        const hand = mani ? maniStand(area, where, 10) : null;
        if (hand && (!inView(hand.box) || learnHits(hand.box, area, 1) || learnHits(hand.box, box, 1) || keep.some((one) => learnHits(hand.box, one, 1)))) return;
        tries.push({ where, gap: 10, n: 6 + n, hand, card: box, cost: i * 3 + n * 2 - (old && old.where === where && old.n === 6 + n ? 12 : 0) });
      });
    });
  }
  const peek = sheet && sheet.id === 'palette' ? sheet.querySelector('.iv-peek') : null;
  const side = peek && learnSeen(peek) ? peek.getBoundingClientRect() : null;
  if (side && side.width > width * 0.8 && side.height > height + 120) {
    const left = Math.max(edge, Math.min((side.left + side.right - width) / 2, innerWidth - width - edge));
    const box = { left, top: side.top + 14, right: left + width, bottom: side.top + 14 + height };
    sides.forEach((where, i) => {
      const hand = mani ? maniStand(area, where, 10) : null;
      if (learnHits(box, area, 8) || (hand && (!inView(hand.box) || learnHits(hand.box, area, 1) || learnHits(hand.box, box, 1)))) return;
      tries.push({ where, gap: 10, n: 8, hand, card: box, cost: i * 7 - 8 });
    });
  }
  const ring = wide ? null : real;
  if (!tries.length) {
    const [x, y] = learnSpot(area, width, height, [area, ...keep, ...texts]);
    const hand = mani ? ['left', 'below', 'right', 'above'].map((where) => maniStand(area, where, 10)).find((one) => inView(one.box) && !learnHits(one.box, { left: x, top: y, right: x + width, bottom: y + height })) || null : null;
    return { hand, ring, card: { left: x, top: y }, where: 'far', n: 0, gap: 0 };
  }
  tries.sort((p, q) => p.cost - q.cost);
  let best = null;
  for (const one of tries.slice(0, 10)) {
    const total = one.cost + learnBusyAt(one.card) * 1.6 + (one.hand ? learnBusyAt(one.hand.box) * 1.2 : 0);
    if (!best || total < best.total) best = { ...one, total };
    if (total === one.cost) break;
  }
  const covers = (box) => texts.some((one) => learnHits(box, one, 2));
  if (!covers(best.card) && !(best.hand && covers(best.hand.box))) return { ...best, ring };
  const base = tries.find((one) => one.hand && !covers(one.hand.box)) || { ...best, hand: null };
  const { hand } = base;
  const [x, y] = learnSpot(area, width, height, [area, ...keep, ...texts, ...(hand ? [{ ...hand.box, width: 1, height: 1 }] : [])]);
  const free = { left: x, top: y, right: x + width, bottom: y + height };
  return covers(free) ? { ...best, ring } : { ...base, card: free, n: 9, ring };
}

function learnPassing() {
  const { card } = LEARN;
  if (!card || (card.matches(':hover') && !card.classList.contains('going'))) return;
  card.classList.add('going');
  clearTimeout(LEARN.going);
  LEARN.going = setTimeout(() => card.classList.remove('going'), 240);
}

function learnPut(plan, follow = false) {
  const { card, ring } = LEARN;
  if (!card) return;
  const zoom = learnZoom(card);
  const first = !card.classList.contains('on');
  card.classList.toggle('still', follow || first);
  const was = [card.dataset.left, card.dataset.top].map(Number);
  if (!follow && !first && Math.hypot(plan.card.left - was[0], plan.card.top - was[1]) > 3) learnPassing();
  Object.assign(card.dataset, { left: plan.card.left, top: plan.card.top });
  card.style.transform = `translate(${(plan.card.left / zoom).toFixed(1)}px, ${(plan.card.top / zoom).toFixed(1)}px)`;
  if (first) {
    void card.offsetWidth;
    card.classList.add('on');
  }
  const draw = () => {
    if (!plan.ring || LEARN.ring !== ring || !LEARN.aim || !LEARN.aim.target) return ring.classList.remove('on');
    const { target } = LEARN.aim;
    const box = target.word ? target.word() : learnBox(target);
    if (!box || !learnInView(target.el, box)) return ring.classList.remove('on');
    const el = target.box && !target.shape ? null : target.el;
    const round = el && !el.closest('.ProseMirror') ? Math.min(parseFloat(getComputedStyle(el).borderTopLeftRadius) || 8, 40) * learnZoom(el) : 7;
    const pad = target.word ? 2 : 4;
    ring.classList.toggle('thin', Boolean(target.word));
    const view = learnZoom(ring);
    ring.style.width = `${(box.width + pad * 2) / view}px`;
    ring.style.height = `${(box.height + pad * 2) / view}px`;
    ring.style.borderRadius = `${(round + pad) / view}px`;
    ring.style.transform = `translate(${((box.left - pad) / view).toFixed(1)}px, ${((box.top - pad) / view).toFixed(1)}px)`;
    ring.classList.add('on');
    return null;
  };
  if (follow) {
    if (ring.classList.contains('on')) draw();
  } else {
    clearTimeout(LEARN.ringing);
    ring.classList.remove('on');
    if (plan.ring) LEARN.ringing = setTimeout(draw, motionCalm() ? 20 : first ? 160 : 260);
  }
  const mani = learnMani();
  if (!mani) return;
  if (plan.hand) {
    MANI.layer && MANI.layer.classList.remove('away');
    LEARN.led = mani.lead(plan.hand, follow);
  } else if (MANI.shown && MANI.layer) MANI.layer.classList.add('away');
}

function learnArrange() {
  const run = LEARN.run;
  if (!run || !LEARN.aim || run.held) return;
  const plan = learnLayout(LEARN.aim);
  const box = learnBox(LEARN.aim.target);
  const was = LEARN.spot;
  LEARN.spot = { ...plan, name: LEARN.aim.name, el: LEARN.aim.target ? LEARN.aim.target.el : null, box };
  const near = !run.cheered && was && !was.lost && was.hand && plan.hand && was.name === LEARN.spot.name && was.where === plan.where && Math.hypot(was.hand.x - plan.hand.x, was.hand.y - plan.hand.y) < 1.5 && Math.hypot(was.card.left - plan.card.left, was.card.top - plan.card.top) < 1.5;
  run.cheered = false;
  if (!near || !LEARN.card.classList.contains('on')) learnPut(plan);
  learnChase(20000);
}

function learnGone() {
  const { ring, spot } = LEARN;
  clearTimeout(LEARN.ringing);
  if (ring) ring.classList.remove('on');
  if (spot) spot.lost = true;
  if (typeof MANI !== 'undefined' && MANI.shown && MANI.layer) MANI.layer.classList.add('away');
}

function learnWhenStill(then) {
  cancelAnimationFrame(LEARN.stilling);
  const began = performance.now();
  let last = null;
  let calm = 0;
  LEARN.waiting = true;
  const step = () => {
    const { run, aim } = LEARN;
    if (!run || run.phase !== 'step' || !aim) {
      LEARN.waiting = false;
      return;
    }
    const box = learnBox(aim.target);
    const same = !box || (last && ['left', 'top', 'right', 'bottom'].every((side) => Math.abs(box[side] - last[side]) < 0.5));
    calm = same ? calm + 1 : 0;
    last = box;
    if (calm < 3 && performance.now() - began < 1800) {
      LEARN.stilling = requestAnimationFrame(step);
      return;
    }
    LEARN.waiting = false;
    then();
  };
  LEARN.stilling = requestAnimationFrame(step);
}

function learnShift() {
  const spot = LEARN.spot;
  if (!spot || !spot.box || !LEARN.aim || !LEARN.aim.target) return false;
  const box = learnBox(LEARN.aim.target);
  if (!box) {
    if (!spot.lost) learnGone();
    return false;
  }
  if (!learnInView(LEARN.aim.target.el, box)) {
    if (!spot.lost) learnGone();
    return false;
  }
  if (spot.lost) {
    LEARN.spot = null;
    learnWhenStill(learnArrange);
    return false;
  }
  const dx = spot.where === 'right' ? box.right - spot.box.right : spot.where === 'left' || box.width > 180 ? box.left - spot.box.left : (box.left + box.right - spot.box.left - spot.box.right) / 2;
  const dy = spot.where === 'below' ? box.bottom - spot.box.bottom : spot.where === 'above' ? box.top - spot.box.top : box.top + Math.min(box.height / 2, 60) - spot.box.top - Math.min(spot.box.height / 2, 60);
  const grew = Math.abs(box.width - spot.box.width) > 1 || Math.abs(box.height - spot.box.height) > 1;
  if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5 && !grew) return false;
  spot.box = box;
  if (spot.hand) spot.hand = { ...spot.hand, x: spot.hand.x + dx, y: spot.hand.y + dy };
  const zoom = learnZoom(LEARN.card);
  const within = (at, size, room) => Math.max(10, Math.min(at, room - size * zoom - 10));
  if (spot.n !== 8) spot.card = { ...spot.card, left: within(spot.card.left + dx, LEARN.card.offsetWidth, innerWidth), top: within(spot.card.top + dy, LEARN.card.offsetHeight, innerHeight) };
  learnPut({ ...spot, ring: spot.ring ? box : null }, true);
  return true;
}

function learnChase(ms) {
  LEARN.chaseEnd = Math.max(LEARN.chaseEnd || 0, performance.now() + ms);
  if (LEARN.chasing) return;
  let moved = 0;
  const step = () => {
    LEARN.chasing = 0;
    if (!LEARN.run || LEARN.run.held) return;
    const now = performance.now();
    if (!LEARN.waiting && learnShift()) moved = now;
    else if (moved && now - moved > 120) {
      moved = 0;
      learnSettle();
    }
    if (moved || now < LEARN.chaseEnd) LEARN.chasing = requestAnimationFrame(step);
  };
  LEARN.chasing = requestAnimationFrame(step);
}

function learnSettle() {
  const run = LEARN.run;
  if (!run || !LEARN.aim || LEARN.waiting || run.phase === 'cheer' || run.phase === 'end') return;
  const spot = LEARN.spot;
  if (spot && spot.lost) return;
  const plan = learnLayout(LEARN.aim);
  if (spot && plan.where === spot.where && Math.hypot(plan.card.left - spot.card.left, plan.card.top - spot.card.top) < 2) return;
  LEARN.spot = { ...plan, name: LEARN.aim.name, el: LEARN.aim.target ? LEARN.aim.target.el : null, box: learnBox(LEARN.aim.target) };
  learnPut(plan);
}

function learnReveal(target) {
  const box = learnBox(target);
  if (!box) return false;
  const floor = document.documentElement.classList.contains('phone') ? 150 : 110;
  if (box.right > innerWidth - 4 && target.el.closest('#fbar')) {
    target.el.scrollIntoView({ block: 'nearest', inline: 'center', behavior: motionCalm() ? 'auto' : 'smooth' });
    return true;
  }
  if (box.top >= 96 && box.bottom <= innerHeight - floor) return false;
  if (target.el.closest('#bar, #dock, #fbar, #statusPill, .xp-sheet, .fmenu, .menu')) return false;
  const calm = motionCalm();
  if (target.box && target.el.closest('.ProseMirror')) {
    const scroll = document.getElementById('scroll');
    if (scroll) scroll.scrollBy({ top: box.top - innerHeight * 0.4, behavior: calm ? 'auto' : 'smooth' });
  } else target.el.scrollIntoView({ block: 'center', inline: 'nearest', behavior: calm ? 'auto' : 'smooth' });
  return true;
}

function learnPin(dock) {
  document.querySelectorAll('.learn-pin').forEach((node) => node !== dock && node.classList.remove('learn-pin'));
  if (dock) dock.classList.add('learn-pin');
}

function learnFocus(aim) {
  const el = aim.typed && aim.target ? aim.target.el : null;
  const now = document.activeElement;
  if (!el || !el.matches('input') || now === el || !now || !now.matches('input') || now.value.trim()) return;
  el.focus({ preventScroll: true });
}

function learnPoint(aim) {
  const was = LEARN.aim && LEARN.aim.target ? LEARN.aim.target.el : null;
  LEARN.aim = aim;
  if (LEARN.ring && (!aim.target || aim.target.el !== was)) {
    clearTimeout(LEARN.ringing);
    LEARN.ring.classList.remove('on');
  }
  LEARN.movedAt = performance.now();
  if (LEARN.run) LEARN.run.level = 0;
  learnPin(aim.target ? aim.target.el.closest('#dock, #statusPill') : null);
  learnPaint();
  clearTimeout(LEARN.arranging);
  learnFocus(aim);
  if (aim.target) {
    if (learnReveal(aim.target) && LEARN.spot) learnGone();
    learnWhenStill(learnArrange);
  } else {
    cancelAnimationFrame(LEARN.stilling);
    LEARN.waiting = false;
    learnArrange();
  }
  learnClock();
}

function learnCovered(spot, width, height, rects) {
  const [x, y] = spot;
  return rects.reduce((sum, r) => {
    const w = Math.min(x + width, r.right + 10) - Math.max(x, r.left - 10);
    const hgt = Math.min(y + height, r.bottom + 10) - Math.max(y, r.top - 10);
    return sum + (w > 0 && hgt > 0 ? w * hgt : 0);
  }, 0);
}

function learnSpot(box, cardWidth, cardHeight, rects = [box]) {
  const width = window.innerWidth;
  const height = window.innerHeight;
  const gap = 16;
  const edge = 12;
  const clamp = (value, low, high) => Math.min(Math.max(low, value), high);
  const centre = clamp(box.left + box.width / 2 - cardWidth / 2, edge, width - cardWidth - edge);
  const middle = clamp(box.top + box.height / 2 - cardHeight / 2, edge, height - cardHeight - edge);
  const spots = [
    [centre, box.bottom + gap],
    [centre, box.top - cardHeight - gap],
    [box.right + gap, middle],
    [box.left - cardWidth - gap, middle],
    [width - cardWidth - edge, height - cardHeight - edge - 70],
    [edge, height - cardHeight - edge - 70],
    [width - cardWidth - edge, edge + 70],
    [edge, edge + 70],
  ];
  const all = rects.filter((rect) => rect.width > 0 && rect.height > 0);
  if (all.length) {
    const top = Math.min(...all.map((rect) => rect.top));
    const bottom = Math.max(...all.map((rect) => rect.bottom));
    const left = Math.min(...all.map((rect) => rect.left));
    const right = Math.max(...all.map((rect) => rect.right));
    const across = clamp((left + right) / 2 - cardWidth / 2, edge, width - cardWidth - edge);
    const down = clamp((top + bottom) / 2 - cardHeight / 2, edge, height - cardHeight - edge);
    spots.push([right + gap, down], [left - cardWidth - gap, down], [across, top - cardHeight - gap], [across, bottom + gap], [right + gap, bottom - cardHeight], [left - cardWidth - gap, bottom - cardHeight]);
  }
  all.filter((rect) => rect.width > cardWidth).forEach((rect) => spots.push([Math.min(rect.right, width - edge) - cardWidth, rect.bottom + gap], [Math.max(rect.left, edge), rect.bottom + gap]));
  const fits = ([x, y]) => x >= edge && y >= edge && x + cardWidth <= width - edge && y + cardHeight <= height - edge;
  const usable = spots.filter(fits);
  const away = ([x, y]) => Math.hypot(x + cardWidth / 2 - box.left - box.width / 2, y + cardHeight / 2 - box.top - box.height / 2);
  const clear = usable.filter((spot) => learnCovered(spot, cardWidth, cardHeight, rects) === 0).sort((p, q) => away(p) - away(q));
  if (clear.length) return clear[0];
  return usable.sort((p, q) => learnCovered(p, cardWidth, cardHeight, rects) - learnCovered(q, cardWidth, cardHeight, rects))[0] || [edge, edge + 70];
}

function learnClock() {
  clearTimeout(LEARN.clock);
  const run = LEARN.run;
  if (!run || run.phase !== 'step' || run.show || run.held || !LEARN.aim || run.level >= 2) return;
  const now = performance.now();
  const still = now - Math.max(LEARN.movedAt, Math.min(LEARN.typedAt, LEARN.movedAt + LEARN_SECOND));
  const left = Math.min((run.level ? LEARN_SECOND : LEARN_FIRST) - still, run.since + LEARN_LONGEST - now);
  if (left > 20) LEARN.clock = setTimeout(learnClock, left);
  else learnNudge(now - run.since >= LEARN_LONGEST - 40 || still >= LEARN_SECOND - 40);
}

function learnNudge(most) {
  const run = LEARN.run;
  run.level = most ? 2 : 1;
  if (run.level === 2) run.help = true;
  const { aim } = LEARN;
  if (aim.name === 'sourceAuthor') {
    run.flags.author = true;
    learnSoon(0);
  }
  learnPaint();
  if (aim.target && !aim.target.el.closest('#palette') && learnReveal(aim.target)) learnWhenStill(learnArrange);
  else learnSettle();
  if (learnMani()) Mani.tap(2);
  if (LEARN.ring && !motionCalm()) {
    LEARN.ring.classList.remove('pulse');
    void LEARN.ring.offsetWidth;
    LEARN.ring.classList.add('pulse');
  }
  learnClock();
}

function learnSoon(wait = 90) {
  const at = performance.now() + wait;
  if (LEARN.looking && LEARN.lookAt <= at + 4) return;
  clearTimeout(LEARN.looking);
  LEARN.lookAt = at;
  LEARN.looking = setTimeout(learnLook, wait);
}

function learnTally(run) {
  const fresh = [];
  (run.course ? run.course.map(learnLesson) : [run.lesson]).forEach((lesson) => lesson.steps.forEach((step) => {
    const key = learnKey(lesson, step);
    if (run.reached.has(key) || (step.follows && !run.reached.has(`${lesson.id}.${step.follows}`))) return;
    if (!run.facts && lesson.page) return;
    if (lesson.id === 'think' && run.lesson !== lesson) return;
    if (!step.done(run.facts, run)) return;
    run.reached.add(key);
    run.skipped.delete(key);
    fresh.push({ lesson, step });
  }));
  if (fresh.length) learnKeep(run);
  return fresh;
}

function learnKeep(run) {
  if (!run.page) return;
  learnSave({ at: { lesson: run.lesson.id, course: run.course, reached: [...run.reached], skipped: [...run.skipped], page: run.page, path: run.path, from: run.from, when: Date.now() } });
}

function learnSaid(run, step) {
  const said = typeof step.said === 'function' ? step.said(run.facts || {}, run) : step.said;
  return said || '';
}

function learnLook() {
  clearTimeout(LEARN.looking);
  LEARN.looking = 0;
  const run = LEARN.run;
  if (!run) return;
  if (!learnHere(run)) return learnPause();
  learnBind();
  const held = learnHeld();
  if (held !== run.held) learnHold(held);
  if (held) return;
  run.facts = learnNow();
  learnRoom(run);
  learnIntoTable(run);
  const fresh = learnTally(run);
  if (run.early) {
    const left = Math.min(learnTyping(700), run.since + 2500 - performance.now());
    if (left > 0) return learnSoon(left);
    run.early = false;
  }
  if (run.show) return learnPaint();
  if (run.phase === 'end') return learnBegun(run) ? learnOn() : learnRest();
  if (run.phase === 'cheer') {
    if (performance.now() < run.until) return learnSoon(run.until - performance.now());
    run.phase = 'step';
    learnAhead();
    return;
  }
  const step = learnStep();
  if (!step) return learnAhead();
  const key = learnKey(run.lesson, step);
  if (run.reached.has(key)) {
    const wait = step.typed && run.asked ? learnTyping() : 0;
    if (wait) {
      learnPaint();
      return learnSoon(wait);
    }
    return learnCheer();
  }
  if (step.needs && step.needs(run.facts)) {
    const need = step.needs(run.facts);
    run.reached.delete(`${run.lesson.id}.${need}`);
    run.index = run.lesson.steps.findIndex((one) => one.id === need);
    run.since = performance.now();
    return learnSoon(0);
  }
  if (step.when && !step.when(run.facts, run)) return learnAhead();
  const early = fresh.filter((one) => one.step !== step && learnSaid(run, one.step)).pop();
  if (early) {
    run.flash = { text: learnSaid(run, early.step), until: performance.now() + 1500 };
    if (document.activeElement === document.body && learnMode() === 'write' && FLOW.on) learnCaretTo(run.facts.blank || run.facts.sentence || run.facts.title);
    setTimeout(() => LEARN.run === run && learnPaint(), 1540);
  }
  const wrong = step.wrong && !learnTyping(700) ? step.wrong(run.facts, run) : null;
  if (step.wrong && learnTyping(700)) learnSoon(learnTyping(700) + 20);
  const aim = learnResolve(wrong || step.guide(run.facts, run));
  const now = LEARN.aim;
  const same = now && now.name === aim.name && now.text === aim.text && (now.target && now.target.el) === (aim.target && aim.target.el);
  run.asked = true;
  if (same) {
    LEARN.aim = aim;
    learnPaint();
    learnChase(160);
    if (run.level < 2) learnClock();
    return;
  }
  if (now && now.typed && now.target && now.name !== aim.name && learnTyping() && learnFind(now.name) && !['escape', 'close'].includes(aim.name)) {
    learnPaint();
    learnChase(160);
    return learnSoon(learnTyping() + 20);
  }
  if (!aim.target && aim.name !== 'none') return learnMissing(aim);
  LEARN.missed = 0;
  run.shown = true;
  learnPoint(aim);
}

function learnMissing(aim) {
  LEARN.missed = (LEARN.missed || 0) + 1;
  const place = LEARN_PLACES[aim.name];
  if (place && place.open && !LEARN.run.flags.opened) {
    LEARN.run.flags.opened = true;
    place.open();
  }
  if (LEARN.missed < 8) return learnSoon(160);
  learnPoint(aim);
}

function learnHold(held) {
  const { run, card, ring } = LEARN;
  run.held = held;
  if (card) card.classList.toggle('away', held);
  if (ring) ring.classList.toggle('away', held);
  if (typeof MANI !== 'undefined' && MANI.layer) MANI.layer.classList.toggle('away', held);
  if (held) clearTimeout(LEARN.clock);
  else {
    LEARN.movedAt = performance.now();
    learnSoon(0);
  }
}

function learnCheer() {
  const run = LEARN.run;
  const { steps } = run.lesson;
  let last = run.index;
  while (steps[last + 1] && run.reached.has(learnKey(run.lesson, steps[last + 1]))) last += 1;
  const step = steps[last];
  const said = run.asked ? learnSaid(run, step) : '';
  run.index = last;
  if (!said) return learnAhead();
  run.phase = 'cheer';
  run.cheered = true;
  run.said = said;
  run.until = performance.now() + (run.shownIt ? 1700 : motionCalm() ? 700 : 950);
  run.shownIt = false;
  clearTimeout(LEARN.clock);
  if (LEARN.ring) LEARN.ring.classList.remove('on');
  clearTimeout(LEARN.ringing);
  learnPaint();
  if (learnMani()) Mani.cheer({ title: 'ok', heading: 'thumbs', sentence: 'snap', source: 'ok', cite: 'thumbs', block: 'thumbs', cell: 'ok' }[step.id] || 'thumbs');
  learnSoon(run.until - performance.now());
}

function learnAhead() {
  const run = LEARN.run;
  const { steps } = run.lesson;
  const past = steps[run.index];
  if (past && past.after && run.reached.has(learnKey(run.lesson, past)) && run.asked && !learnTyping(300)) past.after();
  let at = run.index + 1;
  while (steps[at] && (run.reached.has(learnKey(run.lesson, steps[at])) || run.skipped.has(learnKey(run.lesson, steps[at])) || (steps[at].when && !steps[at].when(run.facts || learnNow(), run)))) at += 1;
  if (!steps[at]) return learnEnd();
  learnStepTo(at);
}

function learnStepTo(index) {
  const run = LEARN.run;
  Object.assign(run, { index, phase: 'step', level: 0, help: false, asked: false, since: run.early ? run.since : performance.now(), flags: {} });
  run.facts = learnNow();
  run.base = { name: learnTitleNow(), heading: run.facts.heading ? run.facts.heading.text : '' };
  LEARN.movedAt = performance.now();
  learnKeep(run);
  learnSoon(0);
}

function learnPass() {
  const run = LEARN.run;
  if (!run || run.phase === 'end') return;
  if (run.phase === 'cheer') {
    run.until = 0;
    learnSoon(0);
    return;
  }
  run.skipped.add(learnKey(run.lesson, learnStep()));
  LEARN.aim = null;
  learnAhead();
}

function learnNextId(run) {
  if (!run.course) return '';
  return run.course.slice(run.course.indexOf(run.lesson.id) + 1).find((id) => learnLesson(id).steps.some((step) => !run.reached.has(`${id}.${step.id}`) && (!step.when || step.when(run.facts || learnNow(), run)))) || '';
}

function learnBegun(run) {
  const next = learnNextId(run);
  if (!next) return false;
  const lesson = learnLesson(next);
  return Boolean((lesson.begun && lesson.begun()) || lesson.steps.some((step) => run.reached.has(`${next}.${step.id}`)));
}

function learnEnd() {
  const run = LEARN.run;
  const got = run.lesson.steps.some((step) => run.reached.has(learnKey(run.lesson, step)));
  if (got) learnSave({ done: { ...learnState().done, [run.lesson.id]: true } });
  if (run.course && !learnNextId(run)) return learnFinal();
  if (run.course && !(run.shown && got)) return learnOn();
  if (!got) return learnLeave();
  run.phase = 'end';
  clearTimeout(LEARN.clock);
  clearTimeout(LEARN.ringing);
  if (LEARN.ring) LEARN.ring.classList.remove('on');
  if (!LEARN.aim) LEARN.aim = { name: 'none', text: '', target: null, sides: [] };
  if (!LEARN.spot) learnArrange();
  learnPaint();
  learnRest();
  learnSoon(700);
  if (!run.course && !run.page) LEARN.clock = setTimeout(() => LEARN.run === run && learnGo(), 9000);
}

function learnRest() {
  const { spot, card, aim } = LEARN;
  if (!spot || !card) return;
  const zoom = learnZoom(card);
  const width = card.offsetWidth * zoom;
  const height = card.offsetHeight * zoom;
  const box = { left: spot.card.left, top: spot.card.top, right: spot.card.left + width, bottom: spot.card.top + height };
  const seen = aim && aim.target && learnSeen(aim.target.el) ? aim : null;
  const lines = [...learnClear(seen), ...(seen && seen.target.el.closest('.src-box, #palette, #aiHub') ? [] : learnTexts(null))];
  const hand = learnMani() && MANI.shown ? maniHandBox() : null;
  const taken = box.right > innerWidth - 8 || box.bottom > innerHeight - 8 || lines.some((line) => learnHits(box, line, 2) || (hand && learnHits(hand, line)));
  if (!taken) return;
  const plan = learnFar(lines, width, height);
  LEARN.spot = { ...plan, name: '', el: null, box: spot.box };
  learnPut(plan);
  if (plan.hand) Promise.resolve(LEARN.led).then(() => LEARN.run && LEARN.run.phase === 'end' && Mani.cheer('thumbs'));
}

function learnFar(lines, width, height) {
  const near = (LEARN.spot && LEARN.spot.box) || lines[0] || { left: innerWidth / 2 - 1, right: innerWidth / 2 + 1, top: innerHeight - 120, bottom: innerHeight - 118, width: 2, height: 2 };
  const [left, top] = learnSpot(near, width, height, [...lines, ...learnBoxes(LEARN_BARS)]);
  const card = { left, top, right: left + width, bottom: top + height, width, height };
  const free = (one) => one.box.left > 6 && one.box.right < innerWidth - 6 && ![...lines, ...learnBoxes(LEARN_BARS)].some((line) => learnHits(one.box, line, 1));
  const hand = learnMani() && MANI.art && MANI.layers.point ? ['left', 'right'].map((where) => maniStand(card, where, 8)).find(free) || null : null;
  return { hand, ring: null, card: { left, top }, where: 'far', n: 0, gap: 0 };
}

function learnOn() {
  const run = LEARN.run;
  const id = learnNextId(run);
  if (!id) return learnFinal();
  run.lesson = learnLesson(id);
  run.index = -1;
  run.phase = 'step';
  run.asked = false;
  run.shown = false;
  LEARN.picked = false;
  LEARN.aim = null;
  learnReady(run);
  learnAhead();
}

function learnIntoTable(run) {
  const { table, filled } = run.facts;
  if (run.lesson.id !== 'insert' || !table || filled || run.show || typeof SHEET === 'undefined' || !SHEET.root) return;
  const { selection } = learnEditor().state;
  if (document.activeElement === learnEditor().view.dom && selection.node && selection.from === table.pos) sheetFocus(0, 0);
}

function learnRoom(run) {
  if (!run.page || !FLOW.on || learnMode() !== 'write' || run.facts.texts.length) return;
  learnPutIn((tr) => tr.insert(0, learnEditor().state.schema.nodes.paragraph.create()));
  if (!document.activeElement || !document.activeElement.matches('input, textarea')) learnEditor().commands.focus('start', { scrollIntoView: false });
  run.facts = learnNow();
}

function learnReady(run) {
  if (!run.lesson.page || !learnEditor()) return;
  const { schema, doc } = learnEditor().state;
  if (run.lesson.words && doc.childCount === 1 && !doc.firstChild.content.size && doc.firstChild.isTextblock) {
    const lines = [schema.nodes.heading.create({ level: 1 }, schema.text(LEARN_SAMPLE.title)), schema.nodes.paragraph.create(null, schema.text(LEARN_SAMPLE.sentence))];
    learnRecord(LEARN_SAMPLE.title.length + LEARN_SAMPLE.sentence.length, () => learnPutIn((tr) => tr.replaceWith(0, doc.content.size, lines)));
  }
  if (run.lesson.id !== 'insert') return;
  if (!learnFind('insertTable')) learnCaretTo(learnFacts().sentence);
  if (typeof insertWarm === 'function') {
    INSERT_PAL.warmed = '';
    insertWarm();
  }
}

function learnCaretTo(line, before = false) {
  const editor = learnEditor();
  if (!line || !editor) return;
  const pos = line.pos + line.node.nodeSize - 1 - (before ? learnStopSign(line) : 0);
  editor.chain().setTextSelection(Math.min(pos, editor.state.doc.content.size)).focus(undefined, { scrollIntoView: false }).run();
}

function learnGo() {
  const run = LEARN.run;
  if (!run) return;
  if (run.phase === 'end') {
    if (learnNextId(run)) return learnOn();
    return learnClose();
  }
  if (run.show) {
    run.show.off = true;
    return;
  }
  learnShow();
}

async function learnShow() {
  const run = LEARN.run;
  const step = learnStep();
  if (!run || !step || !step.show) return learnPass();
  if (step.done(learnFacts(), run)) {
    LEARN.typedAt = 0;
    return learnSoon(0);
  }
  const show = { off: false };
  run.show = show;
  clearTimeout(LEARN.clock);
  learnPaint();
  let failed = false;
  try {
    await step.show(learnHands(show), run.facts);
    for (let tries = 0; tries < 12 && LEARN.run === run && !show.off && !step.done(learnFacts(), run); tries += 1) await sleep(150);
    failed = LEARN.run === run && !show.off && !step.done(learnFacts(), run);
  } catch (error) {
    failed = !show.off;
  }
  run.show = null;
  run.shownIt = !show.off && !failed;
  if (LEARN.run !== run) return;
  LEARN.typedAt = 0;
  LEARN.movedAt = performance.now();
  run.since = performance.now();
  if (failed) return learnPass();
  if (LEARN.aim) LEARN.aim = { ...LEARN.aim, name: '' };
  learnSoon(0);
}

function learnPress(el) {
  const box = el.getBoundingClientRect();
  const at = { bubbles: true, cancelable: true, composed: true, button: 0, clientX: box.left + box.width / 2, clientY: box.top + Math.min(box.height / 2, 60), view: window };
  el.dispatchEvent(new PointerEvent('pointerdown', { ...at, buttons: 1, pointerId: 1, pointerType: 'mouse', isPrimary: true }));
  const free = el.dispatchEvent(new MouseEvent('mousedown', { ...at, buttons: 1, detail: 1 }));
  if (free && el.isConnected && typeof el.focus === 'function' && el.matches('input, textarea, button, [tabindex]')) el.focus({ preventScroll: true });
  if (!el.isConnected) return;
  el.dispatchEvent(new PointerEvent('pointerup', { ...at, pointerId: 1, pointerType: 'mouse', isPrimary: true }));
  el.dispatchEvent(new MouseEvent('mouseup', { ...at, detail: 1 }));
  el.dispatchEvent(new MouseEvent('click', { ...at, detail: 1 }));
}

function learnHands(show) {
  const rest = async (ms) => {
    await sleep(ms);
    if (show.off) throw new Error('Stopped');
  };
  const to = async (aim) => {
    learnPoint(aim);
    while (LEARN.waiting) await rest(40);
    await rest(motionCalm() ? 600 : 950);
  };
  const press = async (aim) => {
    await to(aim);
    if (learnMani()) Mani.tap();
    await rest(220);
    if (aim.target.escape) (document.activeElement || document.body).dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', code: 'Escape', bubbles: true, cancelable: true }));
    else learnPress(aim.target.el);
    await rest(450);
  };
  const reach = async (name, text = '') => {
    for (let tries = 0; tries < 14; tries += 1) {
      const aim = learnResolve({ at: name, text });
      if (aim.name === name && aim.target) return aim;
      if (aim.target) await press(aim);
      else await rest(200);
    }
    throw new Error(`Could not reach ${name}`);
  };
  const editor = () => learnEditor();
  const hands = {
    rest,
    reach,
    point: async (name, text) => to(await reach(name, text)),
    press: async (name) => press(await reach(name, LEARN_WORDS[name] || (LEARN.aim ? LEARN.aim.text : ''))),
    caret: async (line, name, back = 0) => {
      const found = line();
      if (found) editor().chain().setTextSelection(found.pos + found.node.nodeSize - 1 - back).focus(undefined, { scrollIntoView: false }).run();
      await to(await reach(name, LEARN.aim ? LEARN.aim.text : ''));
    },
    topLine: async () => {
      if (!learnFacts().blank) learnPutIn((tr) => tr.insert(0, editor().state.schema.nodes.paragraph.create()));
      editor().chain().setTextSelection(learnFacts().blank.pos + 1).focus(undefined, { scrollIntoView: false }).run();
      await to(await reach('line', LEARN.aim ? LEARN.aim.text : ''));
    },
    type: async (text) => {
      await learnRecord(text.trim().length > 1 ? text.length : 0, async () => {
        for (const word of text.match(/\s*\S+/g) || []) {
          learnPutIn((tr) => tr.insertText(word));
          await rest(200);
        }
      });
    },
    fill: async (name, text) => {
      const { el } = (await reach(name)).target;
      el.focus({ preventScroll: true });
      const words = text.match(/\s*\S+/g) || [text];
      for (let at = 1; at <= words.length; at += 1) {
        el.value = words.slice(0, at).join('');
        el.dispatchEvent(new Event('input', { bubbles: true }));
        await rest(230);
      }
      await rest(500);
    },
    nextLine: async () => {
      const facts = learnFacts();
      const blank = facts.texts.find((line) => !line.text && line.pos > (facts.title ? facts.title.pos : -1));
      const line = blank || facts.title;
      if (line) editor().chain().setTextSelection(line.pos + line.node.nodeSize - 1).focus(undefined, { scrollIntoView: false }).run();
      if (!blank && line) editor().chain().splitBlock().setParagraph().run();
      await to(await reach('under', 'Write a sentence'));
    },
    at: async () => {
      if (!learnNow().sentence) {
        await hands.nextLine();
        await hands.type(learnNow().title && learnNow().title.text !== LEARN_SAMPLE.title ? LEARN_SAMPLE.plain : LEARN_SAMPLE.sentence);
      }
      await hands.caret(() => learnNow().sentence, 'citeSpot', learnStopSign(learnNow().sentence));
      await hands.type(/(^|[\s([])$/.test(learnBefore()) ? '@' : ' @');
    },
    table: async (rows) => {
      const open = () => typeof SHEET !== 'undefined' && SHEET.root && SHEET.root.isConnected;
      if (!open()) learnPress(learnFind('cell').el);
      for (let tries = 0; tries < 14 && !open(); tries += 1) await rest(150);
      if (!open()) throw new Error('The table did not open');
      await learnRecord(rows.flat().join('').length, async () => {
        for (let r = 0; r < rows.length; r += 1) {
          for (let c = 0; c < rows[r].length; c += 1) {
            const more = r >= SHEET.grid.rows.length;
            moveTo(r, c);
            await rest(more ? 420 : 160);
            learnPlaced();
            document.execCommand('insertText', false, rows[r][c]);
            await rest(330);
          }
        }
        sheetFlush();
        learnPlaced();
        await rest(900);
      });
    },
  };
  return hands;
}

function learnBind() {
  const editor = learnEditor();
  if (LEARN.editor === editor || !editor) return;
  LEARN.editor = editor;
  const soon = () => LEARN.run && LEARN.editor === editor && learnSoon(90);
  editor.on('transaction', soon);
}

function learnWatch() {
  if (LEARN.unwatch) return;
  const soon = () => learnSoon(90);
  const typed = (event) => {
    if (event.isTrusted && !event.target.closest('.learn-card')) LEARN.typedAt = performance.now();
    soon();
  };
  const stop = (event) => {
    const { run } = LEARN;
    if (!run || !event.isTrusted) return;
    if (run.show && !(event.target.closest && event.target.closest('.learn-card')) && !['Shift', 'Control', 'Alt', 'Meta'].includes(event.key)) run.show.off = true;
    if (event.type !== 'keydown') return;
    const inside = LEARN.card && LEARN.card.contains(document.activeElement);
    if (event.key === 'F6' || (inside && event.key === 'Escape')) {
      event.preventDefault();
      event.stopPropagation();
      if (inside) learnEditor() && learnEditor().commands.focus(undefined, { scrollIntoView: false });
      else [...LEARN.card.querySelectorAll('button')].reverse().find(learnSeen).focus();
    } else if (inside && (event.key === 'Enter' || event.key === ' ')) event.stopPropagation();
  };
  const press = (event) => {
    if (event.target.closest && event.target.closest('.xp-kinds')) LEARN.picked = true;
    soon();
  };
  let moving = 0;
  const move = (event) => {
    if (moving || (event.target && event.target.closest && event.target.closest('.learn-card'))) return;
    moving = requestAnimationFrame(() => {
      moving = 0;
      if (!LEARN.run || LEARN.run.held) return;
      if (LEARN.run.phase === 'end') learnSoon(120);
      else learnChase(160);
    });
  };
  const resize = () => {
    LEARN.spot = null;
    learnSoon(120);
    clearTimeout(LEARN.arranging);
    LEARN.arranging = setTimeout(learnArrange, 160);
  };
  const seen = new MutationObserver((list) => {
    if (list.some(({ target }) => !(target.closest && target.closest(LEARN_OURS)))) soon();
  });
  document.addEventListener('input', typed, true);
  document.addEventListener('keydown', stop, true);
  document.addEventListener('pointerdown', stop, true);
  document.addEventListener('click', press, true);
  document.addEventListener('focusin', soon, true);
  document.addEventListener('scroll', move, { capture: true, passive: true });
  addEventListener('resize', resize);
  seen.observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ['class', 'hidden', 'disabled', 'data-mode', 'aria-expanded'] });
  seen.observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-mode'] });
  document.documentElement.classList.add('learning');
  LEARN.unwatch = () => {
    document.documentElement.classList.remove('learning');
    document.removeEventListener('input', typed, true);
    document.removeEventListener('keydown', stop, true);
    document.removeEventListener('pointerdown', stop, true);
    document.removeEventListener('click', press, true);
    document.removeEventListener('focusin', soon, true);
    document.removeEventListener('scroll', move, { capture: true });
    removeEventListener('resize', resize);
    seen.disconnect();
    LEARN.unwatch = null;
  };
}

function learnStop() {
  const { run, card, ring } = LEARN;
  ['looking', 'clock', 'arranging', 'ringing'].forEach((name) => {
    clearTimeout(LEARN[name]);
    LEARN[name] = 0;
  });
  cancelAnimationFrame(LEARN.chasing);
  cancelAnimationFrame(LEARN.stilling);
  LEARN.waiting = false;
  if (run && run.show) run.show.off = true;
  learnPin(null);
  if (LEARN.unwatch) LEARN.unwatch();
  Object.assign(LEARN, { run: null, card: null, ring: null, aim: null, spot: null, facts: null, factsOf: null, chasing: 0, chaseEnd: 0, missed: 0 });
  [card, ring].filter(Boolean).forEach((node) => {
    node.classList.remove('on');
    node.inert = true;
    setTimeout(() => node.remove(), motionCalm() ? 0 : 220);
  });
  if (typeof MANI === 'undefined') return;
  MANI.leading = null;
  if (MANI.layer) MANI.layer.classList.remove('away');
  if (MANI.shown) Mani.hide(true);
}

function learnPause() {
  const { run } = LEARN;
  if (!run) return;
  learnKeep(run);
  learnStop();
}

function learnReturn(tries = 0) {
  clearTimeout(LEARN.returning);
  if (LEARN.run || LEARN.opening) return;
  const { at } = learnState();
  if (!at || !at.path || Date.now() - (at.when || 0) > 86400000 || learnAtHome()) return;
  if (!learnDocOpen()) {
    if (tries < 40) LEARN.returning = setTimeout(() => learnReturn(tries + 1), 250);
    return;
  }
  const path = learnPageGet();
  if (path && S.path === path) learnBegin(at, path);
}

function learnBegin(at, path) {
  const lesson = learnLesson(at.lesson);
  if (!lesson) return;
  learnTipClose();
  if (typeof helpClose === 'function') helpClose();
  LEARN.picked = false;
  LEARN.saved = false;
  LEARN.typedAt = learnEditor().view.hasFocus() && learnFacts().title ? performance.now() : 0;
  LEARN.run = { lesson, course: at.course || null, index: -1, phase: 'step', reached: new Set(at.reached || []), skipped: new Set(at.skipped || []), page: Boolean(at.page), path, from: at.from || '', level: 0, help: false, asked: false, held: false, show: null, flash: null, flags: {}, base: {}, shown: false, early: LEARN.typedAt > 0, since: performance.now() };
  learnWatch();
  learnBind();
  LEARN.run.facts = learnFacts();
  learnReady(LEARN.run);
  learnTally(LEARN.run);
  if (lesson.id === 'write' && !LEARN.run.facts.title) learnEditor().commands.focus('start', { scrollIntoView: false });
  learnAhead();
  if (learnMani() && !MANI.layer) maniReady().then(() => LEARN.run && LEARN.run.phase === 'step' && learnArrange(), () => null);
}

async function learnWaitDoc(test) {
  const end = performance.now() + 15000;
  while (performance.now() < end) {
    await sleep(120);
    if (learnDocOpen() && test() && learnFirst('.ProseMirror')) {
      await sleep(350);
      return true;
    }
  }
  return false;
}

async function learnPageOpen(fresh) {
  const saved = learnPageGet();
  if (saved && learnDocOpen() && S.path === saved && (!fresh || !learnFacts().title)) return true;
  if (saved && !fresh) {
    try {
      await openPath(saved);
      if (await learnWaitDoc(() => S.path === saved)) return true;
    } catch (error) {
      learnPageSet('');
    }
  }
  if (S.name && typeof settle === 'function') await settle();
  let state = await api('/api/new', {}).catch(() => ({ error: true }));
  if (state.error) return false;
  if (typeof classicNew === 'function') state = await classicNew(state);
  load(state);
  if (!(await learnWaitDoc(() => S.path === (state.path || state.name)))) return false;
  learnPageSet(S.path);
  return true;
}

async function learnRun(id, course = null, at = null, fresh = false) {
  const lesson = learnLesson(id);
  if (!lesson || LEARN.opening) return;
  const from = learnDocOpen() && S.path !== learnPageGet() ? S.path : '';
  learnStop();
  learnSave({ offered: true });
  localStorage.setItem('studio.toured', '1');
  learnTipClose();
  if (typeof TOUR !== 'undefined' && TOUR.root && typeof endTour === 'function') endTour();
  if (typeof helpClose === 'function') helpClose();
  const page = Boolean(course || lesson.page || !learnDocOpen());
  LEARN.opening = true;
  const ready = page ? await learnPageOpen(fresh).catch(() => false) : true;
  LEARN.opening = false;
  if (!ready) {
    toast('Could not open the lesson', true);
    return;
  }
  learnBegin({ lesson: id, course, reached: at ? at.reached : [], skipped: at ? at.skipped : [], page, from: at ? at.from : page ? from : '' }, S.path);
}

function learnCourse() {
  learnSave({ hidden: false, at: null });
  return learnRun(LEARN_CORE[0], LEARN_CORE.slice(), null, true);
}

function learnResume() {
  const { at, done } = learnState();
  if (at && learnLesson(at.lesson) && learnPageGet()) return learnRun(at.lesson, at.course, at);
  const left = LEARN_CORE.filter((id) => !done[id]);
  if (!left.length || left.length === LEARN_CORE.length) return learnCourse();
  return learnRun(left[0], left, null, !learnPageGet());
}

function learnLeave() {
  const { run } = LEARN;
  if (!run) return;
  const { page, course } = run;
  const ended = run.phase === 'end';
  learnStop();
  learnSave({ at: null });
  if (page) learnSettlePage();
  if (learnEditor() && learnMode() === 'write' && FLOW.on) learnEditor().commands.focus(undefined, { scrollIntoView: false });
  if (course && !ended) toast('Lessons are in Help', false);
}

function learnClose() {
  const { run } = LEARN;
  if (!run) return;
  const { page, from } = run;
  learnStop();
  learnSave({ at: null });
  if (!page) return;
  if (from) learnDropPage(from);
  else learnSettlePage();
}

function learnTidy() {
  const editor = learnEditor();
  if (!editor) return;
  const facts = learnFacts();
  const { tr, doc } = editor.state;
  const cuts = [];
  facts.texts.forEach((line) => {
    if (!line.node.content.size && doc.resolve(line.pos).depth === 0 && facts.title && line.pos + line.node.nodeSize < doc.content.size) cuts.push([line.pos, line.pos + line.node.nodeSize]);
  });
  if (facts.table && !facts.filled) cuts.push([facts.table.pos, facts.table.pos + facts.table.node.nodeSize]);
  if (!cuts.length) return;
  cuts.sort((a, b) => b[0] - a[0]).forEach(([start, end]) => tr.delete(start, end));
  editor.view.dispatch(tr);
}

function learnSettlePage() {
  learnPageSet('');
  if (!learnDocOpen()) return;
  const { title } = learnFacts();
  if (title) learnTidy();
  if (title && /^(untitled document( \d+)?)?$/i.test(headerValue('title') || '')) {
    setHeader('title', title.text.slice(0, 80));
    syncTitle();
  }
}

async function learnDropPage(from = '') {
  const path = S.path;
  learnPageSet('');
  if (S.name && typeof settle === 'function') await settle();
  if (from) await openPath(from).catch(() => null);
  if (S.path === path) {
    let state = await api('/api/new', {}).catch(() => null);
    if (!state || state.error) return;
    if (typeof classicNew === 'function') state = await classicNew(state);
    load(state);
  }
  await learnWaitDoc(() => S.path !== path);
  const gone = await api('/api/trash', { path }).catch(() => null);
  if (gone && !gone.error && gone.undo && typeof deletedToast === 'function') deletedToast('Practice page thrown away', gone.undo);
  if (learnEditor() && !from) learnEditor().commands.focus('start');
}

function learnFinal() {
  const { run } = LEARN;
  const facts = learnFacts();
  const got = LEARN_CORE.map((id) => [learnLesson(id), learnLesson(id).steps.some((step) => run.reached.has(`${id}.${step.id}`))]);
  learnTidy();
  learnStop();
  learnSave({ at: null });
  if (!facts.title) {
    learnPageSet('');
    toast('Lessons are in Help', false);
    return;
  }
  const page = (S.pages || [])[0];
  const close = (then) => {
    conceal(back, true);
    setTimeout(then, motionCalm() ? 0 : 160);
  };
  const keep = h('button', { type: 'button', class: 'pill solid learn-keep', text: 'Keep it' });
  const drop = h('button', { type: 'button', class: 'pill quiet learn-drop', text: 'Throw it away' });
  keep.addEventListener('click', () => close(() => {
    learnSettlePage();
    learnCaretTo(learnFacts().sentence || learnFacts().title);
  }));
  drop.addEventListener('click', () => close(() => learnDropPage()));
  const back = h(
    'div',
    { class: 'learn-offer learn-final' },
    h(
      'div',
      { class: 'learn-offer-card', role: 'dialog', 'aria-modal': 'true', 'aria-label': 'You are ready to write' },
      page && page.url ? h('div', { class: 'learn-paper' }, h('img', { alt: '', src: page.url, draggable: 'false' })) : null,
      h(
        'div',
        { class: 'learn-done' },
        h('div', { class: 'learn-offer-title', text: 'You are ready to write' }),
        h('ul', { class: 'learn-got' }, ...got.map(([lesson, yes]) => h('li', { class: yes ? 'done' : '' }, h('span', { class: 'learn-tick', html: yes ? icon('check', 13) : '' }), h('span', { text: lesson.title }), yes ? null : h('em', { text: 'In Help' })))),
        h('div', { class: 'learn-offer-text', text: 'Keep this practice page?' }),
        h('div', { class: 'learn-offer-foot' }, drop, keep),
      ),
    ),
  );
  back.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    event.stopPropagation();
    keep.click();
  });
  document.body.append(back);
  if (typeof focusKeep === 'function') focusKeep(back);
  reveal(back);
  setTimeout(() => keep.focus({ preventScroll: true }), 60);
}

function learnWantsOffer() {
  return !learnState().offered && !localStorage.getItem('studio.toured');
}

function learnPose(name) {
  return `mani/${name || 'point'}.svg`;
}

function learnOffer() {
  if (document.querySelector('.learn-offer') || LEARN.run) return;
  LEARN.newcomer = true;
  learnSave({ offered: true });
  localStorage.setItem('studio.toured', '1');
  const close = (then) => {
    conceal(back, true);
    if (then) setTimeout(then, motionCalm() ? 0 : 160);
  };
  const start = h('button', { type: 'button', class: 'pill solid learn-go', text: 'Show me how' });
  const later = h('button', { type: 'button', class: 'pill quiet learn-not', text: 'Later' });
  start.addEventListener('click', () => close(learnCourse));
  later.addEventListener('click', () => close(() => toast('Lessons are in Help', false)));
  const back = h(
    'div',
    { class: 'learn-offer' },
    h(
      'div',
      { class: 'learn-offer-card', role: 'dialog', 'aria-label': 'Learn Manicule' },
      h('img', { class: 'learn-offer-face', alt: '', src: learnPose('hello'), draggable: 'false' }),
      h('div', { class: 'learn-offer-title', text: 'Hi, I am Mani' }),
      h('div', { class: 'learn-offer-text', text: 'Write, cite and export one small page with me. About 90 seconds.' }),
      h('div', { class: 'learn-offer-foot' }, later, start),
    ),
  );
  back.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      close();
    }
  });
  document.body.append(back);
  reveal(back);
  setTimeout(() => start.focus({ preventScroll: true }), 60);
}

function learnHome(open = false) {
  LEARN.asked = true;
  learnSave({ offered: true, hidden: false });
  if (!document.documentElement.classList.contains('home') && typeof goHome === 'function') goHome();
  const until = performance.now() + 6000;
  const show = () => {
    const card = document.documentElement.classList.contains('home') ? document.getElementById('learnCard') : null;
    if (!card) {
      if (performance.now() < until) setTimeout(show, 120);
      return;
    }
    card.classList.add('open');
    LEARN.asked = false;
    if (open && typeof feelReveal === 'function') feelReveal(card);
  };
  setTimeout(show, 400);
}

function learnHomePaint() {
  const hello = document.getElementById('homeHello');
  if (!hello) return;
  let card = document.getElementById('learnCard');
  const state = learnState();
  const count = LEARN_CORE.filter((id) => state.done[id]).length;
  const wanted = (state.offered || !localStorage.getItem('studio.toured')) && !state.hidden;
  if (!wanted || (count >= LEARN_CORE.length && !LEARN.asked && !(card && card.classList.contains('open')))) {
    if (card) card.remove();
    return;
  }
  if (!card) {
    card = h('section', { id: 'learnCard', class: 'learn-home', 'aria-label': 'Learn Manicule' });
    hello.after(card);
  }
  const lessons = [...LEARN_CORE.map(learnLesson), ...LEARN_LESSONS.filter((lesson) => !LEARN_CORE.includes(lesson.id))];
  const rows = lessons.map((lesson) => {
    const done = Boolean(state.done[lesson.id]);
    const row = h(
      'button',
      { type: 'button', class: `learn-row list-row${done ? ' done' : ''}`, 'data-lesson': lesson.id },
      h('span', { class: 'learn-tick', html: done ? icon('check', 13) : '' }),
      h('span', { class: 'learn-row-name', text: lesson.title }),
      h('span', { class: 'learn-row-time', text: lesson.time }),
    );
    row.addEventListener('click', () => learnRun(lesson.id, null, null, Boolean(lesson.page)));
    return row;
  });
  const go = h('button', { type: 'button', class: 'pill solid small learn-home-go', text: count || state.at ? 'Continue' : 'Start' });
  go.addEventListener('click', () => learnResume());
  const ring = h('span', { class: 'learn-progress', style: `--p:${count / LEARN_CORE.length}`, text: `${count}/${LEARN_CORE.length}` });
  const hide = h('button', { type: 'button', class: 'round learn-home-hide', title: 'Hide', 'aria-label': 'Hide', html: icon('close', 15) });
  hide.addEventListener('click', () => {
    learnSave({ hidden: true });
    toast('Lessons are in Help', false);
  });
  const more = h('button', { type: 'button', class: 'pill quiet small learn-home-more', 'aria-expanded': String(card.classList.contains('open')), html: `<span>Lessons</span>${icon('chevron', 14)}` });
  more.addEventListener('click', () => {
    const open = !card.classList.contains('open');
    card.classList.toggle('open', open);
    more.setAttribute('aria-expanded', String(open));
  });
  card.replaceChildren(
    h(
      'div',
      { class: 'learn-home-head' },
      h('img', { class: 'learn-home-face', alt: '', src: learnPose(count ? 'thumbs' : 'wave'), draggable: 'false' }),
      h('div', { class: 'learn-home-words' }, h('div', { class: 'learn-home-title', text: 'Learn Manicule' }), h('div', { class: 'learn-home-sub', text: count ? `${LEARN_CORE.length - count} ${LEARN_CORE.length - count === 1 ? 'lesson' : 'lessons'} left` : 'About 90 seconds' })),
      ring,
      more,
      go,
      hide,
    ),
    h('div', { class: 'learn-rows' }, ...rows),
  );
}

const LEARN_TIPS = {
  insert: 'Next time, type / on an empty line.',
  sources: 'Paste a link, DOI or ISBN and the details fill in.',
  think: 'Plan here. Tab adds the next card.',
  proof: 'This shows how your writing grew.',
  export: 'PDF, Word and your idea board all export from here.',
  furniture: 'Page, Pages and Date stay up to date by themselves.',
};

const LEARN_BUSY = '.learn-offer, .learn-card.on, .fp-back, .fv-back, .keys-back, .src-back, .sview-back, .cmd-back, .an-back, .xp-sheet:not([hidden]):not(.leaving), #helpSheet:not([hidden]), .whatsnew:not([hidden]), #updatingSheet:not([hidden])';

function learnBusy() {
  if (typeof TOUR !== 'undefined' && TOUR.root) return true;
  if (typeof MANI !== 'undefined' && (MANI.shown || MANI.busyCount)) return true;
  return [...document.querySelectorAll(LEARN_BUSY)].some((node) => node.getClientRects().length);
}

const LEARN_PANELS = '#bar, #fbar, #dock, #statusPill, #outline, #panel, #palette, #checkSheet, #appearance, #ffind, #gallery, .fmenu, .menu, .fpop, .cpop, .chip-pop, .src-box, .xp-sheet, .set-wrap, .keys-card, .cmd-box, .ev-panel, .fn-card, .tk-inbox, .tk-dock, .tk-rail, .tk-health, .tk-zoom, .pf-head, .pf-share, #toast';
const LEARN_PAGES = '.flow-sheet, .page, .tk-card, .pf-sheet';
const LEARN_TIP_REST = 60000;

function learnShown(node) {
  if (!node.getClientRects().length) return false;
  return typeof node.checkVisibility !== 'function' || node.checkVisibility({ opacityProperty: true, visibilityProperty: true });
}

function learnBoxes(query) {
  return [...document.querySelectorAll(query)]
    .filter((node) => !node.closest('.learn-tip') && learnShown(node))
    .map((node) => node.getBoundingClientRect())
    .filter((rect) => rect.width > 4 && rect.height > 4 && rect.bottom > 0 && rect.top < window.innerHeight);
}

function learnControls() {
  return learnBoxes(':is(button, [role=button], a[href], input:not([type=hidden]), select, .pill, .round):not(.ProseMirror *)');
}

function learnTipSpot(box, width, height) {
  const edge = 12;
  const gap = 14;
  const panels = learnBoxes(LEARN_PANELS);
  const hard = [...panels, ...learnControls()];
  const bar = document.getElementById('bar');
  const top = bar && learnShown(bar) ? bar.getBoundingClientRect().bottom + edge : edge;
  const right = window.innerWidth - width - edge;
  const bottom = window.innerHeight - height - edge;
  const spots = [];
  const around = (rect, near) => {
    const across = near.left + near.width / 2 - width / 2;
    const down = near.top + near.height / 2 - height / 2;
    spots.push([rect.right + gap, down], [rect.left - width - gap, down], [across, rect.bottom + gap], [across, rect.top - height - gap]);
  };
  if (box) {
    const host = panels.find((rect) => rect.left <= box.left && rect.right >= box.right && rect.top <= box.top && rect.bottom >= box.bottom);
    if (host) around(host, box);
    around(box, box);
  }
  const middle = window.innerWidth / 2 - width / 2;
  spots.push([right, top], [edge, top], [right, bottom - 70], [edge, bottom - 70], [middle, bottom - 70], [middle, top]);
  const open = spots
    .map(([x, y]) => [Math.min(Math.max(edge, x), right), Math.min(Math.max(top, y), bottom)])
    .filter((spot) => learnCovered(spot, width, height, hard) === 0);
  const pages = learnBoxes(LEARN_PAGES);
  return open.find((spot) => learnCovered(spot, width, height, pages) === 0) || open[0] || null;
}

function learnTipFits(id) {
  if (id !== 'think' && id !== 'proof') return true;
  return !document.documentElement.classList.contains('home') && typeof modeNow === 'function' && modeNow() === id;
}

function learnTip(id, anchor, tries = 0) {
  const state = learnState();
  if (state.tips[id] || LEARN.run || LEARN.tip || !LEARN_TIPS[id] || !learnTipFits(id)) return;
  if (Date.now() - (state.tipAt || 0) < LEARN_TIP_REST || (anchor && !learnSeen(anchor))) return;
  if (learnBusy()) {
    if (tries < 40) setTimeout(() => learnTip(id, typeof anchor === 'function' ? anchor() : anchor, tries + 1), 1500);
    return;
  }
  clearTimeout(LEARN.tipTimer);
  const tip = h('div', { class: 'learn-tip', role: 'status', 'data-tip': id }, h('img', { class: 'learn-tip-face', alt: '', src: learnPose(id === 'think' ? 'think' : 'point'), draggable: 'false' }), h('span', { text: LEARN_TIPS[id] }));
  tip.addEventListener('click', () => learnTipClose());
  document.body.append(tip);
  const z = learnZoom(tip);
  const width = tip.offsetWidth * z;
  const height = tip.offsetHeight * z;
  const spot = learnTipSpot(anchor ? anchor.getBoundingClientRect() : null, width, height);
  if (!spot) {
    tip.remove();
    return;
  }
  LEARN.tip = tip;
  learnSave({ tips: { ...state.tips, [id]: true }, tipAt: Date.now() });
  tip.style.transform = `translate(${Math.round(spot[0] / z)}px, ${Math.round(spot[1] / z)}px)`;
  requestAnimationFrame(() => tip.classList.add('on'));
  const born = performance.now();
  const watch = () => {
    if (LEARN.tip !== tip) return;
    if (performance.now() - born > 7000 || !learnTipFits(id) || (anchor && !learnSeen(anchor)) || learnCovered(spot, width, height, learnBoxes(LEARN_PANELS))) return learnTipClose();
    LEARN.tipTimer = setTimeout(watch, 250);
  };
  LEARN.tipTimer = setTimeout(watch, 250);
}

function learnTipClose() {
  clearTimeout(LEARN.tipTimer);
  const tip = LEARN.tip;
  LEARN.tip = null;
  if (!tip) return;
  tip.classList.remove('on');
  setTimeout(() => tip.remove(), motionCalm() ? 0 : 200);
}

function learnTipSoon(id, anchor) {
  setTimeout(() => learnTip(id, typeof anchor === 'function' ? anchor() : anchor), 650);
}

function learnWire() {
  if (LEARN.wired) return;
  LEARN.wired = true;
  new MutationObserver(() => {
    if (!LEARN.run && learnState().at) learnReturn();
  }).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  learnReturn();
  if (typeof exportAs === 'function') {
    const baseSave = exportAs;
    exportAs = function () {
      const work = baseSave.apply(this, arguments);
      if (!LEARN.run) return work;
      LEARN.saved = true;
      const after = () => {
        LEARN.saving = null;
        learnSoon(60);
      };
      LEARN.saving = Promise.resolve(work).then(after, after);
      learnSoon(0);
      return work;
    };
  }
  if (typeof startTour === 'function') {
    const baseTour = startTour;
    startTour = function (again = false) {
      if (!again && LEARN.run) return;
      if (!again && learnWantsOffer()) {
        if (typeof S !== 'undefined' && S.name && !document.documentElement.classList.contains('home')) return learnOffer();
        return;
      }
      return baseTour.apply(this, arguments);
    };
  }
  if (typeof homeTiles === 'function') {
    const baseTiles = homeTiles;
    homeTiles = function () {
      const result = baseTiles.apply(this, arguments);
      learnHomePaint();
      return result;
    };
  }
  if (typeof openSourceLookup === 'function') {
    const baseLookup = openSourceLookup;
    openSourceLookup = function () {
      const result = baseLookup.apply(this, arguments);
      learnTipSoon('sources', () => learnFirst('#panel'));
      return result;
    };
  }
  if (typeof modeSet === 'function') {
    const baseMode = modeSet;
    modeSet = function (mode) {
      const result = baseMode.apply(this, arguments);
      if (mode === 'think') learnTipSoon('think', () => document.querySelector('#modeSwitch [data-mode="think"]'));
      if (mode === 'proof') learnTipSoon('proof', () => document.querySelector('#modeSwitch [data-mode="proof"]'));
      return result;
    };
  }
  if (typeof xpOpen === 'function') {
    const baseExport = xpOpen;
    xpOpen = function () {
      const result = baseExport.apply(this, arguments);
      learnTipSoon('export', () => document.querySelector('.xp-sheet'));
      return result;
    };
  }
  if (typeof furnEdit === 'function') {
    const baseFurn = furnEdit;
    furnEdit = function () {
      const result = baseFurn.apply(this, arguments);
      learnTipSoon('furniture', () => document.querySelector('.furn-edit'));
      return result;
    };
  }
  const palette = document.getElementById('palette');
  if (palette) {
    let open = false;
    new MutationObserver(() => {
      const now = learnSeen(palette) && !palette.classList.contains('leaving');
      if (open && !now) learnTipSoon('insert', () => document.querySelector('#fbar .addmenu'));
      open = now;
    }).observe(palette, { attributes: true, attributeFilter: ['hidden', 'class'] });
  }
  if (typeof cmdItems === 'function') {
    const baseItems = cmdItems;
    cmdItems = function () {
      const items = baseItems.apply(this, arguments);
      items.push({ label: 'Learn Manicule', group: 'Help', run: () => learnCourse(), words: 'learn lessons tutorial teach how start basics show me', icon: 'learn' });
      return items;
    };
  }
  learnHomePaint();
}

function learnOfferHome() {
  if (!learnWantsOffer()) return;
  setTimeout(() => {
    if (document.documentElement.classList.contains('home')) learnOffer();
  }, motionCalm() ? 60 : 260);
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => setTimeout(learnWire, 0));
else setTimeout(learnWire, 0);
