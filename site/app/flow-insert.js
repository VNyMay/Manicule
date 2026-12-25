const FLOW_ACTIONS = [
  { id: 'bullets', line: 'A list with a dot before each point.', look: '&bull; First<br>&bull; Second', label: 'Bulleted list', icon: 'list', group: 'Text', hint: 'Ctrl+Shift+8', replaces: 'list', words: 'bullets bullet points unordered list dots', action: () => insertListAction(false) },
  { id: 'numbers', line: 'A list that counts its steps.', look: '1. First<br>2. Second', label: 'Numbered list', icon: 'listOrdered', group: 'Text', hint: 'Ctrl+Shift+7', replaces: 'list', words: 'numbers numbered ordered steps list', action: () => insertListAction(true) },
  { id: 'inline-math', line: 'An equation inside your sentence.', look: 'so <i>x</i>&sup2; + 1 = 5', label: 'Equation in a sentence', icon: 'equation', group: 'Text', hint: 'Ctrl+M', words: 'math maths equation formula inline', action: () => flowNewChip('math') },
  { id: 'date', line: 'Today\'s date, in the format you pick.', look: () => new Date().toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' }), label: "Today's date", icon: 'calendar', group: 'Text', words: 'date today time day calendar now', action: () => insertDateMenu() },
  { id: 'symbol', line: 'Accents, arrows, Greek letters and other characters.', look: '&eacute; &rarr; &pi; &frac12; &copy;', label: 'Symbol', icon: 'omega', group: 'Text', words: 'symbol special character characters accent greek arrow currency punctuation omega', action: () => insertSymbolPicker() },
  { id: 'cite', line: 'A source named in the text and added to the reference list.', look: '(Smith, 2020)', label: 'Citation', icon: 'bibliography', group: 'References', hint: '@', words: 'cite source reference quote', action: () => flowCitePop(flowCaretAnchor()) },
  { id: 'ref', line: 'Points to an image or table by its number.', look: 'see Figure 1', label: 'Image or table reference', icon: 'hash', group: 'References', hint: '@', words: 'reference refer figure image table see cross', action: () => flowRefPop(flowCaretAnchor()) },
  { id: 'footnote', line: 'A numbered note at the foot of the page.', look: 'text<sup>1</sup>', label: 'Footnote', icon: 'footnote', group: 'References', hint: 'Ctrl+Alt+F', words: 'note endnote', action: () => flowNewChip('note') },
  { id: 'link', line: 'A web address the reader can click.', look: '<u>example.com</u>', label: 'Link', icon: 'link', group: 'References', hint: 'Ctrl+K', words: 'url web address hyperlink website', action: () => flowLinkPop(flowCaretAnchor()) },
  { id: 'comment', line: 'A note in the margin that never prints.', look: 'a <mark>word</mark>', label: 'Comment', icon: 'note', group: 'References', hint: 'Ctrl+Alt+M', words: 'comment remark feedback annotate margin', action: () => flowNoteAdd() },
];

function flowRunAction(item) {
  const go = () => {
    if (!sheetHere()) FLOW.editor.commands.focus();
    else if (['bullets', 'numbers', 'comment'].includes(item.id)) return toast('Not in a table cell');
    item.action();
  };
  if (FLOW.on && FLOW.editor) return go();
  flowShow(true);
  requestAnimationFrame(() => requestAnimationFrame(go));
}

function flowPaletteActions() {
  if (typeof insertPaletteFill === 'function') insertPaletteFill();
}

function flowSlashCheck(transaction) {
  if (!FLOW.editor) return undefined;
  if (transaction && transaction.getMeta('history$')) return flowSlashClose();
  const { state } = FLOW.editor;
  const sel = state.selection;
  if (!sel.empty || !sel.$from.parent.isTextblock || sel.$from.parent.type.name === 'heading') return flowSlashClose();
  const before = sel.$from.parent.textBetween(0, sel.$from.parentOffset, '￼');
  const at = before.match(/(?:^|[\s().,;:!?"\u201c\u201d\u2018\u2019\u2013\u2014\ufffc])@([\w:.-]*)$/);
  if (at) {
    const spot = sel.from - at[1].length - 1;
    if (FLOW.slashShut === spot) return flowSlashClose();
    return flowAtCheck(at[1], spot, sel.from);
  }
  const match = before.match(/(?:^|\s)\/((?:[\w'-]+ ?){0,3})$/);
  if (!match) {
    FLOW.slashShut = null;
    return flowSlashClose();
  }
  const term = match[1];
  const from = sel.from - term.length - 1;
  if (FLOW.slashShut === from) return flowSlashClose();
  if (FLOW.slash && FLOW.slash.mode === 'at') flowSlashClose();
  const parent = sel.$from.parent;
  const rest = `${before.slice(0, before.length - term.length - 1)}${parent.textBetween(sel.$from.parentOffset, parent.content.size, '\ufffc', '\ufffc')}`;
  const items = insertItems();
  const turns = insertTurnItems(rest);
  const look = term.trim();
  const lead = (name, picked) => picked.map((item) => ({ ...item, group: name, family: name, from: item }));
  const basic = (item) => (item.turn || INSERT_TURNS.some((turn) => turn[2] === item.icon)) && item.label.replace(/^Turn into /, '').toLowerCase().split(/[\s-]+/).some((word) => word.startsWith(look.toLowerCase()));
  const found = look ? insertFind([...turns, ...items], look) : [];
  const list = look ? [...found.filter(basic), ...found.filter((item) => !basic(item)), ...insertSymbolHits(look)] : [...lead('Starred', insertStarred(items)), ...lead('Recent', insertRecent(items)), ...turns, ...lead('For you', insertFirst(items)), ...items.filter(insertTyped)];
  if (!list.length && /\s/.test(term)) return flowSlashClose();
  if (!FLOW.slash) FLOW.slash = Object.assign(flowSlashOpen(''), { step: transaction && transaction.docChanged && transaction });
  Object.assign(FLOW.slash, { from, to: sel.from, list, term });
  FLOW.slash.index = Math.min(FLOW.slash.index, Math.max(0, list.length - 1));
  flowSlashDraw();
}

function flowAtItems() {
  const out = [];
  const kinds = { fig: 'Image', tbl: 'Table', eq: 'Equation', sec: 'Section', code: 'Listing', def: 'Definition', thm: 'Theorem' };
  srcPickItems().forEach((item) => out.push({ label: item.words, face: item.face, group: 'Source', chip: 'cite', src: `[@${item.key}]`, words: item.words.slice(0, -item.key.length - 1), keys: item.key }));
  Object.keys(S.labels || {}).forEach((key) => {
    const kind = key.split(':')[0];
    const about = inlinePlain((S.refTitles || {})[key]);
    const label = about && about !== S.labels[key] ? `${S.labels[key]}: ${about.length > 48 ? `${about.slice(0, 46)}…` : about}` : S.labels[key];
    out.push({ label, group: kinds[kind] || 'Reference', icon: kind === 'tbl' ? 'table' : kind === 'sec' ? 'heading' : kind === 'eq' ? 'equation' : 'image', chip: 'ref', src: `@${key}`, words: `${S.labels[key]} ${about}`, keys: key, hint: kinds[kind] || 'Reference' });
  });
  (S.unnamed || []).filter((item) => item.caption).forEach((item) => {
    const about = item.caption.length > 48 ? `${item.caption.slice(0, 46)}…` : item.caption;
    out.push({ label: `${item.label}: ${about}`, group: kinds[item.kind], icon: item.kind === 'tbl' ? 'table' : 'image', chip: 'ref', name: item, src: '', words: `${item.label} ${item.caption}`, keys: '', hint: kinds[item.kind] });
  });
  return out;
}

function flowBare(text) {
  return inlinePlain(text).toLowerCase();
}

function flowNameFloat(item) {
  const want = flowBare(item.caption);
  if (!want) return null;
  let found = null;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (found || node.type.name !== 'figureBlock') return;
    const rows = String(node.attrs.src || '').split('\n');
    const at = rows.findIndex((row) => {
      const match = row.match(/^\s*(?:caption\s*:|Table\s*:)\s*(.*)$/i);
      return match && flowBare(match[1].replace(/\s*\{[^}]*\}\s*$/, '')) === want;
    });
    if (at >= 0) found = { node, offset, rows, at };
  });
  if (!found) return null;
  const taken = new Set(Object.keys(S.labels || {}).map((key) => key.split(':')[1]));
  const words = want.replace(/[^a-z0-9 ]+/g, ' ').split(' ').filter((word) => word.length > 2 && !['the', 'and', 'for', 'with', 'from', 'this', 'that'].includes(word));
  const base = (words.slice(0, 2).join('-') || (item.kind === 'tbl' ? 'table' : 'figure')).replace(/^[^a-z]+/, '') || 'item';
  let ident = base;
  for (let n = 2; taken.has(ident); n += 1) ident = `${base}-${n}`;
  const { node, offset, rows, at } = found;
  const opening = /^\s*:::/.test(rows[0] || '');
  if (opening) rows.splice(1, 0, `id: ${ident}`);
  else {
    const row = rows[at];
    rows[at] = /\{[^}]*\}\s*$/.test(row) ? row.replace(/\{([^}]*)\}\s*$/, (all, inner) => `{#${ident} ${inner.trim()}}`.replace(/ \}$/, '}')) : `${row.replace(/\s+$/, '')} {#${ident}}`;
  }
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(offset, null, { ...node.attrs, src: rows.join('\n') }));
  S.labels = { ...(S.labels || {}), [`${item.kind}:${ident}`]: item.label };
  S.unnamed = (S.unnamed || []).filter((other) => other !== item);
  return `${item.kind}:${ident}`;
}

function flowAtCheck(term, from, to) {
  const low = term.toLowerCase();
  const rank = (item) => {
    const words = item.words.toLowerCase();
    if (!low) return 0;
    if (words.startsWith(low)) return 0;
    if (words.split(/[^a-z0-9]+/).some((word) => word.startsWith(low))) return 1;
    if (words.includes(low)) return 2;
    if (item.keys.toLowerCase().includes(low)) return 3;
    return 9;
  };
  const list = flowAtItems().map((item, order) => ({ item, order, score: rank(item) })).filter((entry) => entry.score < 9).sort((a, b) => a.score - b.score || a.order - b.order).map((entry) => entry.item).slice(0, 11);
  if (low.length >= 2) {
    insertFind(insertItems(), low, Math.max(3, 9 - list.length)).forEach((template) => list.push({ label: template.label, group: 'Insert', icon: template.icon || 'box', hint: 'Insert', insert: template, words: '' }));
  }
  if (typeof openSourceLookup === 'function') list.push({ label: 'Add a new source', group: 'Source', icon: 'plus', addSource: true, words: '' });
  if (FLOW.slash && FLOW.slash.mode !== 'at') flowSlashClose();
  if (!FLOW.slash) FLOW.slash = flowSlashOpen('at');
  Object.assign(FLOW.slash, { from, to, list, term });
  FLOW.slash.index = Math.min(FLOW.slash.index, Math.max(0, list.length - 1));
  flowSlashDraw();
}

function flowSlashOpen(mode) {
  const box = h('div', { class: 'fmenu fslash', role: 'listbox' });
  const slash = { box, index: 0, mode, placed: false };
  document.body.append(box);
  if (typeof menuMotion === 'function') menuMotion(box);
  box.addEventListener('mouseover', (event) => {
    const row = event.target.closest && event.target.closest('.frow');
    if (!row || FLOW.slash !== slash) return;
    slash.index = Number(row.dataset.i);
    flowSlashMark(slash, false);
  });
  box.addEventListener('mouseleave', () => FLOW.slash === slash && flowSlashMark(slash, false));
  const watch = () => {
    if (FLOW.slash !== slash || !FLOW.editor) return;
    if (slash.at) {
      const at = FLOW.editor.view.coordsAtPos(Math.min(slash.from, FLOW.editor.state.doc.content.size));
      if (flowSlashGone(at)) return flowSlashClose();
      if (Math.abs(at.top - slash.at.top) > 0.5 || Math.abs(at.left - slash.at.left) > 0.5) flowSlashDraw();
    }
    requestAnimationFrame(watch);
  };
  requestAnimationFrame(watch);
  return slash;
}

function flowSlashCeiling() {
  const bar = document.getElementById('fbar');
  const rect = bar && !bar.hidden && bar.getClientRects().length ? bar.getBoundingClientRect() : null;
  return rect && rect.height && rect.top < window.innerHeight / 2 ? rect.bottom + 6 : 12;
}

function flowSlashGone(at) {
  const scroll = document.getElementById('scroll');
  const view = scroll && scroll.getClientRects().length ? scroll.getBoundingClientRect() : { top: 0, bottom: window.innerHeight };
  const top = Math.max(view.top, flowSlashCeiling() - 6);
  const bottom = Math.min(view.bottom, flowFloor(0));
  return at.bottom <= top || at.top >= bottom;
}

function flowSlashMark(slash, reveal = true) {
  flowSlashFill(slash, slash.index + 1);
  const on = (slash.rows || [])[slash.index] || null;
  if (slash.marked && slash.marked !== on) {
    slash.marked.classList.remove('kb');
    slash.marked.setAttribute('aria-selected', 'false');
  }
  slash.marked = on;
  if (on) {
    on.classList.add('kb');
    on.setAttribute('aria-selected', 'true');
  }
  if (slash.box.menuMove) slash.box.menuMove(on);
  if (!on || !reveal) return;
  const box = slash.box;
  if (on.offsetTop < box.scrollTop) box.scrollTop = on.offsetTop - 6;
  else if (on.offsetTop + on.offsetHeight > box.scrollTop + box.clientHeight) box.scrollTop = on.offsetTop + on.offsetHeight - box.clientHeight + 6;
}

function flowSlashDraw() {
  const slash = FLOW.slash;
  const { box, list } = slash;
  const grouped = slash.mode !== 'at' && !slash.term;
  const sign = `${slash.mode}|${grouped}|${list.map((item) => item.label).join('|')}`;
  if (slash.sign !== sign) {
    slash.sign = sign;
    slash.rows = [];
    slash.marked = null;
    slash.made = 0;
    slash.group = null;
    slash.grouped = grouped;
    cancelAnimationFrame(slash.chunk);
    const hl = box.querySelector(':scope > .menu-hl');
    if (hl) hl.classList.remove('on');
    box.replaceChildren(...(hl ? [hl] : []));
    if (!list.length) box.append(h('div', { class: 'fempty', text: 'Nothing found' }));
    flowSlashFill(slash, 40);
    box.scrollTop = 0;
    const more = () => {
      if (FLOW.slash !== slash || slash.made >= slash.list.length) return;
      flowSlashFill(slash, slash.made + 80);
      slash.chunk = requestAnimationFrame(more);
    };
    slash.chunk = requestAnimationFrame(more);
  }
  const at = FLOW.editor.view.coordsAtPos(slash.from);
  slash.at = at;
  const zoom = parseFloat(getComputedStyle(box).zoom) || 1;
  box.style.maxHeight = '';
  const natural = box.getBoundingClientRect();
  const ceiling = flowSlashCeiling();
  const below = at.bottom + 6;
  const roomBelow = flowFloor() - below;
  const roomAbove = at.top - 6 - ceiling;
  let up = slash.up;
  if (up === undefined) up = natural.height > roomBelow && roomAbove > roomBelow;
  else if (up && natural.height > roomAbove && roomBelow > roomAbove) up = false;
  else if (!up && natural.height > roomBelow && roomAbove > roomBelow) up = true;
  const flipped = slash.up !== undefined && up !== slash.up;
  slash.up = up;
  const room = Math.max(120, up ? roomAbove : roomBelow);
  if (natural.height > room) box.style.maxHeight = `${room / zoom}px`;
  const size = box.getBoundingClientRect();
  const left = Math.max(8, Math.min(window.innerWidth - size.width - 8, at.left));
  if (!slash.placed || flipped) {
    slash.placed = true;
    box.classList.toggle('up', up);
    box.style.transformOrigin = `${(at.left - left) / zoom + 10}px ${up ? '100%' : '0'}`;
  }
  box.style.left = `${left / zoom}px`;
  box.style.top = up ? 'auto' : `${Math.max(ceiling, below) / zoom}px`;
  box.style.bottom = up ? `${(window.innerHeight - at.top + 6) / zoom}px` : '';
  flowSlashMark(slash);
}

function flowSlashFill(slash, upto) {
  const end = Math.min(slash.list.length, upto);
  if (slash.made >= end) return;
  const out = [];
  for (let i = slash.made; i < end; i += 1) {
    const template = slash.list[i];
    const family = template.family || insertFamily(insertGroup(template));
    if (slash.grouped && family !== slash.group) {
      slash.group = family;
      out.push(h('div', { class: 'fslash-group', text: family || '' }));
    }
    const hint = template.hint || '';
    const mark = template.glyph ? h('span', { class: 'frow-icon glyph', text: insertSymbolShow(template.glyph) }) : h('span', { class: 'frow-icon', html: icon(template.icon || 'box', 16) });
    const inside = template.face ? [template.face()] : [mark, h('span', { class: 'frow-main', text: template.label }), h('span', { class: 'frow-hint', text: keyLabel(hint) })];
    const row = h('button', { type: 'button', class: `frow${template.face ? ' frow-source' : ''}${template.addSource ? ' frow-add' : ''}`, tabindex: '-1', role: 'option', 'data-i': i }, ...inside);
    row.addEventListener('mousedown', (event) => {
      event.preventDefault();
      flowSlashRun(i);
    });
    slash.rows.push(row);
    out.push(row);
  }
  slash.made = end;
  slash.box.append(...out);
}

function flowSlashRun(i) {
  if (FLOW.slash) flowOneStep(() => flowSlashPick(i), FLOW.slash.step);
}

function flowSlashPick(i) {
  const slash = FLOW.slash;
  const template = slash.list[i];
  if (!template) return;
  if (slash.mode !== 'at') insertRemember(template.from || template);
  if (slash.mode === 'at' && template.insert) {
    insertRemember(template.insert);
    flowSlashClose();
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.delete(slash.from, slash.to));
    if (template.insert.action) template.insert.action();
    else flowInsertTemplate(template.insert);
    return;
  }
  if (slash.mode === 'at' && template.addSource) {
    flowSlashClose();
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.delete(slash.from, slash.to));
    const held = flowHold(slash.from, slash.from);
    openSourceLookup({
      author: citeAuthor(slash.term),
      onInsert: (key) => held.from !== null && flowCiteFlash(flowPutCite(held.from, held.from, key)),
    });
    return;
  }
  if (slash.mode === 'at' && template.name) {
    flowSlashClose();
    const key = flowNameFloat(template.name);
    if (!key) {
      toast(`Could not find ${template.name.label} to link to`, true);
      return;
    }
    const node = flowChipLike({ kind: 'ref', src: `@${key}`, label: template.name.label }, slash.from, slash.to);
    const tr = FLOW.editor.state.tr.replaceWith(slash.from, slash.to, node);
    FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, slash.from + 1)));
    return;
  }
  if (slash.mode === 'at') {
    flowSlashClose();
    const parts = template.chip === 'cite' ? citeStart('body', template.keys) : null;
    const src = parts ? flowCiteSource(parts) : template.src;
    const node = flowChipLike({ kind: template.chip, src, label: parts ? flowCiteLabel(src, parts) : template.label }, slash.from, slash.to);
    const tr = FLOW.editor.state.tr.replaceWith(slash.from, slash.to, node);
    FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, slash.from + 1)));
    if (template.chip === 'cite') flowCiteFlash(flowCiteMergeAt(slash.from));
    return;
  }
  let cut = slash.from;
  if (template.id === 'footnote') {
    const doc = FLOW.editor.state.doc;
    while (cut > 1 && doc.textBetween(cut - 1, cut, '', '￼') === ' ' && doc.textBetween(cut - 2, cut - 1, '', '￼').trim()) cut -= 1;
  }
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.delete(cut, slash.to));
  flowSlashClose();
  if (template.action) return template.action();
  flowInsertTemplate(template);
}

function flowSlashClose() {
  if (!FLOW.slash) return;
  const slash = FLOW.slash;
  conceal(slash.box, true);
  FLOW.slash = null;
  flowSlashTidy(slash);
}

function flowSlashTidy(slash) {
  const editor = FLOW.editor;
  if (!slash.plus || slash.mode === 'at' || !editor || editor.isDestroyed) return;
  const { doc } = editor.state;
  if (slash.from < 1 || slash.from + 1 > doc.content.size) return;
  const $at = doc.resolve(slash.from);
  if (!$at.parent.isTextblock || $at.parent.textContent !== '/' || doc.textBetween(slash.from, slash.from + 1) !== '/') return;
  flowOneStep(() => editor.view.dispatch(editor.state.tr.delete(slash.from, slash.from + 1)), slash.step);
}

function flowSlashKey(event) {
  if (!FLOW.slash) return false;
  const slash = FLOW.slash;
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    if (!slash.list.length) return true;
    const step = event.key === 'ArrowDown' ? 1 : -1;
    slash.index = (slash.index + step + slash.list.length) % slash.list.length;
    flowSlashMark(slash);
    return true;
  }
  const jumps = { Home: -Infinity, End: Infinity, PageUp: -8, PageDown: 8 };
  if (event.key in jumps && slash.list.length) {
    slash.index = Math.max(0, Math.min(slash.list.length - 1, slash.index + jumps[event.key]));
    flowSlashMark(slash);
    return true;
  }
  if (event.key === 'Enter' || event.key === 'Tab') {
    if (!slash.list.length) return false;
    flowSlashRun(slash.index);
    return true;
  }
  if (event.key === 'Escape') {
    event.stopPropagation();
    FLOW.slashShut = slash.from;
    flowSlashClose();
    return true;
  }
  return false;
}

function flowFindHere(replace) {
  if (FLOW.on && modeNow() === 'write') flowFindOpen(replace);
  else cmdJump(() => requestAnimationFrame(() => flowFindOpen(replace)));
}

function flowFindShown() {
  const box = FLOW.find && FLOW.find.box;
  return Boolean(box && !box.hidden && !box.classList.contains('leaving'));
}

function flowFindSend(extra) {
  if (!FLOW.find || !FLOW.editor) return;
  const { input, cs, word, rx } = FLOW.find;
  const { state, view } = FLOW.editor;
  const shown = flowFindShown();
  if (shown || FLOW_FIND_KEY.getState(state).term) view.dispatch(state.tr.setMeta(FLOW_FIND_KEY, { term: shown ? input.value : '', cs, word, rx, ...extra }).setMeta('addToHistory', false));
  flowFindCount();
}

function flowFindHide() {
  if (!FLOW.find) return;
  conceal(FLOW.find.box);
  flowFindSend();
}

function flowFindOpen(replace) {
  if (!FLOW.find) {
    const input = h('input', { type: 'text', class: 'ffind-in', placeholder: 'Find', spellcheck: 'false' });
    const swap = h('input', { type: 'text', class: 'ffind-in', placeholder: 'Replace with', spellcheck: 'false' });
    const count = h('span', { class: 'ffind-count', 'aria-live': 'polite' });
    const caseBtn = h('button', { type: 'button', class: 'fbtn small round square', text: 'Aa', title: 'Match case', 'aria-pressed': 'false' });
    const wordBtn = h('button', { type: 'button', class: 'fbtn small round square ffind-word', text: 'ab', title: 'Whole word', 'aria-pressed': 'false' });
    const rxBtn = h('button', { type: 'button', class: 'fbtn small round square ffind-rx', text: '.*', title: 'Pattern', 'aria-pressed': 'false' });
    const up = h('button', { type: 'button', class: 'fbtn small round square', html: icon('up', 15), title: 'Previous (Shift+Enter)' });
    const down = h('button', { type: 'button', class: 'fbtn small round square', html: icon('down', 15), title: 'Next (Enter)' });
    const more = h('button', { type: 'button', class: 'fbtn small round square', html: icon('chevron', 15), title: 'Replace', 'aria-expanded': 'false' });
    const close = h('button', { type: 'button', class: 'fbtn small round square', html: icon('close', 15), title: 'Close (Esc)' });
    const one = h('button', { type: 'button', class: 'pill ghost small', text: 'Replace' });
    const all = h('button', { type: 'button', class: 'pill ghost small', text: 'All' });
    const swapRow = h('div', { class: 'ffind-row swap' }, swap, one, all);
    const box = h('div', { id: 'ffind', class: 'from-bar', role: 'search' }, h('div', { class: 'ffind-row' }, more, input, count, caseBtn, wordBtn, rxBtn, up, down, close), swapRow);
    input.setAttribute('aria-label', 'Find');
    swap.setAttribute('aria-label', 'Replace with');
    document.body.append(box);
    FLOW.find = { box, input, swap, count, caseBtn, swapRow, cs: false, word: false, rx: false };
    window.addEventListener('resize', flowFindPlace);
    const jump = (event) => {
      if (!count.dataset.tab) return;
      event.preventDefault();
      tabsOpen(Number(count.dataset.tab));
      push({ from: 0 });
      input.focus();
    };
    count.addEventListener('mousedown', jump);
    count.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === ' ') jump(event);
    });
    const push = (meta) => {
      flowFindSend(meta);
      flowFindReveal();
    };
    input.addEventListener('input', () => push({ from: FLOW.find.origin || 0 }));
    const step = (dir) => {
      const state = FLOW_FIND_KEY.getState(FLOW.editor.state);
      if (!state.matches.length) return;
      push({ index: (state.index + dir + state.matches.length) % state.matches.length });
    };
    input.addEventListener('keydown', (event) => {
      event.stopPropagation();
      if (event.key === 'Enter') {
        event.preventDefault();
        step(event.shiftKey ? -1 : 1);
      } else if (event.key === 'Escape') flowFindClose();
    });
    document.addEventListener('keydown', (event) => {
      if (box.hidden || box.classList.contains('leaving') || !FLOW.on) return;
      const again = event.key === 'F3' || ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 'g');
      if (!again) return;
      event.preventDefault();
      event.stopPropagation();
      step(event.shiftKey ? -1 : 1);
    }, true);
    swap.addEventListener('keydown', (event) => {
      event.stopPropagation();
      if (event.key === 'Enter') {
        event.preventDefault();
        one.dispatchEvent(new MouseEvent('mousedown'));
      } else if (event.key === 'Escape') flowFindClose();
    });
    const press = (node, run) => flowPress(node, () => run());
    press(up, () => step(-1));
    press(down, () => step(1));
    press(close, flowFindClose);
    press(more, () => {
      box.classList.toggle('with-swap');
      more.setAttribute('aria-expanded', String(box.classList.contains('with-swap')));
      if (box.classList.contains('with-swap')) setTimeout(() => swap.focus(), 10);
    });
    [[caseBtn, 'cs'], [wordBtn, 'word'], [rxBtn, 'rx']].forEach(([button, name]) => press(button, () => {
      FLOW.find[name] = !FLOW.find[name];
      button.classList.toggle('on', FLOW.find[name]);
      button.setAttribute('aria-pressed', String(FLOW.find[name]));
      push({ index: 0 });
    }));
    press(one, () => {
      flowFindSend();
      const state = FLOW_FIND_KEY.getState(FLOW.editor.state);
      const match = state.matches[state.index];
      if (!match) return;
      if (match.chip) {
        const tr = flowFindChipSwap(FLOW.editor.state.tr, [match], swap.value);
        if (tr.docChanged) FLOW.editor.view.dispatch(tr.setMeta(FLOW_FIND_KEY, { from: match.to }));
        else push({ index: (state.index + 1) % state.matches.length });
        flowFindCount();
        flowFindReveal();
        return;
      }
      const word = flowFindWith(FLOW.editor.state.doc.textBetween(match.from, match.to, ' '), swap.value);
      FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText(word, match.from, match.to).setMeta(FLOW_FIND_KEY, { from: match.from + word.length }));
      flowFindCount();
      flowFindReveal();
    });
    press(all, () => {
      flowFindSend();
      const state = FLOW_FIND_KEY.getState(FLOW.editor.state);
      let tr = FLOW.editor.state.tr;
      const plain = state.matches.filter((match) => !match.chip);
      [...plain].reverse().forEach((match) => {
        tr = tr.insertText(flowFindWith(tr.doc.textBetween(match.from, match.to, ' '), swap.value), match.from, match.to);
      });
      const chipped = state.matches.filter((match) => match.chip && match.chip.kind === 'note').map((match) => ({ ...match, from: tr.mapping.map(match.from), to: tr.mapping.map(match.from) + 1 }));
      tr = flowFindChipSwap(tr, chipped, swap.value);
      const captions = flowReplaceInCaptions(tr, input.value, swap.value);
      const done = plain.length + chipped.length + captions.count;
      if (!done) return;
      FLOW.editor.view.dispatch(captions.tr);
      flowFindCount();
      const elsewhere = tabsFindElsewhere(input.value);
      if (elsewhere) toast(`Replaced ${done} in this tab. "${elsewhere.name}" has more`, false, [{ label: 'Open', run: () => count.dispatchEvent(new MouseEvent('mousedown')) }]);
      else toast(`Replaced ${done}`);
    });
  }
  const { box, input } = FLOW.find;
  box.classList.toggle('with-swap', replace || box.classList.contains('with-swap'));
  flowFindPlace();
  reveal(box);
  const { from, to } = FLOW.editor.state.selection;
  FLOW.find.origin = from;
  const picked = FLOW.editor.state.doc.textBetween(from, to, ' ');
  if (picked && picked.length < 80 && !picked.includes('\n')) input.value = picked;
  input.focus();
  input.setSelectionRange(0, input.value.length, 'backward');
  input.scrollLeft = 0;
  flowFindSend({ from });
  flowFindReveal();
}

function flowFindPlace() {
  if (!FLOW.find) return;
  const bar = FLOW.bar;
  const box = FLOW.find.box;
  if (!bar || bar.hidden || !bar.dataset.floating) {
    box.style.removeProperty('--find-right');
    return;
  }
  const zoom = parseFloat(getComputedStyle(box).zoom) || 1;
  const rect = bar.getBoundingClientRect();
  box.style.setProperty('--find-right', `${Math.max(8, window.innerWidth - rect.right) / zoom}px`);
}

function flowFindWith(found, word) {
  if (FLOW.find && FLOW.find.rx) {
    const rx = flowFindRx(FLOW.find.input.value, FLOW.find.cs, FLOW.find.word, true);
    return rx ? found.replace(new RegExp(rx.source, rx.flags.replace('g', '')), word) : word;
  }
  return flowCaseLike(found, word);
}

function flowFindChipSwap(tr, matches, word) {
  const groups = new Map();
  matches.forEach((match) => {
    if (!match.chip || match.chip.kind !== 'note') return;
    if (!groups.has(match.from)) groups.set(match.from, []);
    groups.get(match.from).push(match.chip);
  });
  groups.forEach((hits, pos) => {
    const node = tr.doc.nodeAt(pos);
    if (!node || node.type.name !== 'chip' || node.attrs.kind !== 'note' || !node.attrs.src.startsWith('^[')) return;
    let body = node.attrs.src.slice(2, -1).replace(/\\\]/g, ']');
    [...hits].sort((x, y) => y.a - x.a).forEach(({ a, b }) => {
      body = body.slice(0, a) + flowFindWith(body.slice(a, b), word) + body.slice(b);
    });
    tr = tr.setNodeMarkup(pos, null, { ...node.attrs, src: `^[${flowNoteText(body)}]` });
  });
  return tr;
}

function flowCaseLike(found, word) {
  if (FLOW.find && FLOW.find.cs) return word;
  if (!word || !/[a-z]/i.test(found)) return word;
  const titled = found[0] !== found[0].toLowerCase() && found.slice(1) === found.slice(1).toLowerCase();
  if (titled && word[0] === word[0].toLowerCase()) return word[0].toUpperCase() + word.slice(1);
  return word;
}

const FLOW_CAPTION_HITS = { doc: null, key: '', count: 0 };

function flowCaptionHits(term) {
  const { doc } = FLOW.editor.state;
  const key = JSON.stringify([term, FLOW.find.cs, FLOW.find.word, FLOW.find.rx]);
  if (FLOW_CAPTION_HITS.doc !== doc || FLOW_CAPTION_HITS.key !== key) Object.assign(FLOW_CAPTION_HITS, { doc, key, count: flowReplaceInCaptions(FLOW.editor.state.tr, term, '', true).count });
  return FLOW_CAPTION_HITS.count;
}

function flowReplaceInCaptions(tr, term, word, only = false) {
  if (!term) return { tr, count: 0 };
  const cs = FLOW.find && FLOW.find.cs;
  const pattern = flowFindRx(term, cs, FLOW.find && FLOW.find.word, FLOW.find && FLOW.find.rx);
  if (!pattern) return { tr, count: 0 };
  const technical = /^\s*(id|src|file|image|images|width|height|align|wrap|size|scale|type|kind|style|x|y|columns?|data|colou?rs?|page|layout|font|bins|from|to|ref|format|shape|direction|mode|yerr|xerr|errors?|fit|range|min|max|step|ticks|grid|legend|stack|stacked|sort|unit|units|decimals|lang|language|theme|pages?|crop|zoom|border|background|bg|position)\s*:/i;
  let count = 0;
  let changed = false;
  const prose = (text) => text.split(/(\{[^{}]*\}|@[\w:-]+|\]\([^)]*\)|https?:\/\/\S+)/).map((part, index) => (index % 2 ? part : part.replace(pattern, (hit) => {
    count += 1;
    changed = true;
    return flowFindWith(hit, word);
  }))).join('');
  let next = tr;
  next.doc.forEach((node, offset) => {
    if (node.type.name !== 'figureBlock') return;
    const lines = String(node.attrs.src).split('\n');
    changed = false;
    const fixed = lines.map((line) => {
      const bare = line.trim();
      if (!bare || bare.startsWith(':::') || bare === '---' || bare.startsWith('```') || technical.test(line) || FLOW_IMAGE.test(bare)) return line;
      const key = line.match(/^(\s*[^\s:|][^:|]*:\s)(.*)$/);
      return key ? key[1] + prose(key[2]) : prose(line);
    });
    if (changed && !only) next = next.setNodeMarkup(offset, null, { ...node.attrs, src: fixed.join('\n') });
  });
  return { tr: next, count };
}

function flowFindCount() {
  if (!FLOW.find || FLOW.find.box.hidden) return;
  const state = FLOW_FIND_KEY.getState(FLOW.editor.state);
  const captions = state.term ? flowCaptionHits(state.term) : 0;
  const elsewhere = state.term && !state.matches.length && !captions ? tabsFindElsewhere(state.term) : null;
  const inCaps = captions ? `${captions} in ${captions === 1 ? 'a caption' : 'captions'}` : '';
  let text = '';
  if (state.term && state.matches.length) text = `${state.index + 1} of ${state.matches.length}${inCaps ? `, ${inCaps}` : ''}`;
  else if (inCaps) text = inCaps;
  else if (elsewhere) text = `In ${elsewhere.name}`;
  else if (state.term) text = 'No results';
  const count = FLOW.find.count;
  count.textContent = text;
  count.classList.toggle('jump', Boolean(elsewhere));
  count.dataset.tab = elsewhere ? String(elsewhere.index) : '';
  count.title = elsewhere ? 'Open that tab' : text;
  if (elsewhere) {
    count.setAttribute('role', 'button');
    count.tabIndex = 0;
  } else {
    count.removeAttribute('role');
    count.removeAttribute('tabindex');
  }
}

function flowFindReveal() {
  const state = FLOW_FIND_KEY.getState(FLOW.editor.state);
  const match = state.matches[state.index];
  if (!match) return;
  const at = FLOW.editor.view.coordsAtPos(match.from);
  const end = FLOW.editor.view.coordsAtPos(match.to);
  const scroll = $('#scroll');
  const box = scroll.getBoundingClientRect();
  const bar = FLOW.find && !FLOW.find.box.hidden ? FLOW.find.box.getBoundingClientRect() : null;
  const under = bar && bar.height && at.top < bar.bottom + 12 && at.bottom > bar.top - 4 && Math.min(at.left, end.left) <= bar.right + 8 && Math.max(at.right, end.right) >= bar.left - 8;
  const top = Math.max(box.top + 120, under ? bar.bottom + 48 : 0);
  if (at.top < top || at.bottom > box.bottom - 120) glideScroll(scroll, scroll.scrollTop + at.top - box.top - Math.max(box.height / 3, top - box.top));
}

function flowFindClose() {
  if (!FLOW.find) return;
  conceal(FLOW.find.box);
  const state = FLOW_FIND_KEY.getState(FLOW.editor.state);
  const match = state.term && FLOW.find.box.contains(document.activeElement) ? state.matches[state.index] : null;
  let tr = FLOW.editor.state.tr.setMeta(FLOW_FIND_KEY, { term: '' }).setMeta('addToHistory', false);
  if (match) tr = tr.setSelection(TT.TextSelection.create(tr.doc, match.from, match.to));
  FLOW.editor.view.dispatch(tr);
  FLOW.editor.commands.focus(null, { scrollIntoView: !match });
}
