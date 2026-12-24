function flowGuessWords(node) {
  if (node.type.name === 'figureBlock') return 0;
  let text = '';
  node.descendants((child) => {
    if (child.type.name === 'chip') {
      if (child.attrs.kind === 'math') text += ' x ';
      return false;
    }
    if (child.isText) text += child.text;
    else if (child.isBlock) text += ' ';
    return true;
  });
  return (text.match(/\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d,])|[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu) || []).length;
}

function flowShown(node) {
  let out = '';
  node.forEach((child) => {
    if (child.isText) out += child.text.replace(/\$/g, '\\$');
    else if (child.type.name === 'chip' && child.attrs.kind === 'math') out += `$${String(child.attrs.src || '').replace(/^\$+|\$+$/g, '')}$`;
    else out += child.textContent || (child.type.spec.leafText ? child.type.spec.leafText(child) : '');
  });
  return out;
}

function flowSections(doc = FLOW.editor.state.doc) {
  const numbers = new Map(flowHeadingNumbers(doc).map((item) => [item.pos - 1, item.text]));
  const out = [];
  const own = [];
  let lead = null;
  let last = 0;
  doc.forEach((node, offset) => {
    if (node.type.name === 'heading') {
      out.push({ level: node.attrs.level, text: node.textContent.trim() || 'Untitled', show: flowShown(node).trim() || 'Untitled', offset, from: lead === null ? offset : lead, size: node.nodeSize, number: numbers.get(offset) || '', words: 0 });
      own.push(flowGuessWords(node));
    } else if (out.length) own[own.length - 1] += flowGuessWords(node);
    if (!flowIsBreak(node)) lead = null;
    else if (lead === null) lead = offset;
    if (!srcGuarded(node)) last = offset + node.nodeSize;
  });
  const exact = (S.sectionWords || []).slice();
  const clean = (value) => String(value).toLowerCase().replace(/\s+/g, ' ').trim();
  let cursor = 0;
  out.forEach((item, index) => {
    let end = doc.content.size;
    let to = last;
    let guess = own[index];
    let j = index + 1;
    for (; j < out.length; j += 1) {
      if (out[j].level <= item.level) {
        end = out[j].offset;
        to = out[j].from;
        break;
      }
      guess += own[j];
    }
    item.end = end;
    item.to = to;
    item.words = guess;
    item.exact = false;
    for (let k = cursor; k < exact.length; k += 1) {
      if (exact[k][0] === item.level && clean(exact[k][1]) === clean(item.text)) {
        item.words = exact[k][2];
        item.exact = true;
        item.out = exact[k][3] === false;
        cursor = k + 1;
        break;
      }
    }
  });
  return out;
}

layer(() => !shut(document.getElementById('outline')) && !document.documentElement.classList.contains('home') && !(document.activeElement && document.activeElement.closest && document.activeElement.closest('.ProseMirror')), () => toggleOutline());

function flowOutline() {
  if (TABS.renaming) return;
  const box = $('#outline');
  const open = outlineWanted() && FLOW.on;
  if (open) reveal(box);
  else conceal(box);
  $('#outlineBtn').classList.toggle('on', open);
  if (!open) return;
  const items = flowSections();
  const list = h('div', { class: 'outline-list flow-outline' });
  items.forEach((item, index) => {
    const row = h('button', { type: 'button', class: `ol l${item.level}`, 'data-i': index });
    row.append(
      h('span', { class: 'ol-num', text: item.number }),
      mathFill(h('span', { class: 'ol-text' }), item.show || item.text),
      h('span', { class: `ol-words${item.exact ? '' : ' guess'}${item.out ? ' out' : ''}`, text: item.words.toLocaleString(), title: item.out ? 'Not in the word count' : '' }),
    );
    row.addEventListener('click', () => {
      const dom = FLOW.editor.view.nodeDOM(item.offset);
      const scroll = $('#scroll');
      FLOW.outlineGoal = item.offset;
      if (dom) glideScroll(scroll, scroll.scrollTop + scrollUnits(scroll, dom.getBoundingClientRect().top - scroll.getBoundingClientRect().top - 84), dom);
      FLOW.editor.chain().setTextSelection(item.offset + item.size - 1).focus(null, { scrollIntoView: false }).run();
    });
    row.addEventListener('keydown', (event) => {
      if (!event.altKey || !event.shiftKey || (event.key !== 'ArrowUp' && event.key !== 'ArrowDown')) return;
      event.preventDefault();
      event.stopPropagation();
      flowSectionStep(index, event.key === 'ArrowUp' ? -1 : 1, true);
    });
    liftPress(row, (event) => liftDown(event, row, {
      rows: () => [...list.querySelectorAll('.ol')],
      carry: (from) => items.filter((other, j) => j > from && other.offset < items[from].end).length,
      scroller: () => flowScrollParent(list),
      line: true,
      allow: (from, slot) => !(slot < items.length && items[slot].offset > items[from].offset && items[slot].offset < items[from].end),
      onDrop: ({ from, slot }) => {
        const now = flowSections();
        const same = now.length === items.length && now.every((other, j) => other.text === items[j].text && other.level === items[j].level);
        if (same) flowMoveSection(now[from], slot < now.length ? now[slot].from : flowDocEnd());
        flowOutline();
      },
    }));
    list.append(row);
  });
  box.replaceChildren(
    h(
      'div',
      { class: 'outline-head' },
      h('span', { text: 'Outline' }),
      h('span', { class: 'tabs-tools' }, h('button', { class: 'round', html: icon('plus', 15), title: 'Add tab', onclick: () => tabsAdd() }), h('button', { class: 'round', html: icon('close', 14), title: 'Close', onclick: toggleOutline })),
    ),
    tabsPanel(items.length ? list : null),
  );
  flowOutlineActive();
  const keep = FLOW.outlineFocus;
  if (keep && performance.now() < keep.until) {
    const at = items.findIndex((item) => item.offset === keep.at);
    const row = at < 0 ? null : list.querySelector(`.ol[data-i="${at}"]`);
    if (row) requestAnimationFrame(() => row.isConnected && row.focus({ preventScroll: true }));
  }
}

function flowScrollParent(el) {
  for (let node = el; node && node !== document.body; node = node.parentElement) {
    const style = getComputedStyle(node);
    if (/(auto|scroll)/.test(style.overflowY) && node.scrollHeight > node.clientHeight + 1) return node;
    if (node.id === 'outline') return node;
  }
  return null;
}

function flowSectionTarget(items, index, direction) {
  const item = items[index];
  if (!item) return null;
  if (direction < 0) {
    let j = index - 1;
    while (j >= 0 && items[j].level > item.level) j -= 1;
    if (j < 0) return null;
    return items[j].level === item.level || items.slice(0, j).some((other) => other.level < item.level) ? items[j].from : null;
  }
  const next = items.findIndex((other) => other.offset >= item.end);
  if (next < 0) return null;
  if (items[next].level === item.level) return items[next].to;
  const first = items.slice(next + 1).find((other) => other.level <= item.level);
  return first ? first.from : flowDocEnd();
}

function flowOutlineKey(rows) {
  const seen = new Map();
  return rows.map((row) => {
    const base = `${row.className.match(/\bl\d/) || ''}|${row.querySelector('.ol-text') ? row.querySelector('.ol-text').textContent : ''}`;
    const count = (seen.get(base) || 0) + 1;
    seen.set(base, count);
    return `${base}|${count}`;
  });
}

function flowSectionStep(index, direction, fromOutline) {
  const items = flowSections();
  const item = items[index];
  const target = flowSectionTarget(items, index, direction);
  const box = $('#outline');
  const row = box && box.querySelector(`.flow-outline .ol[data-i="${index}"]`);
  if (target === null) {
    flowBump(row, direction);
    if (!fromOutline) flowBump(FLOW.editor.view.nodeDOM(item.offset), direction);
    return false;
  }
  const before = new Map();
  const rows = box ? [...box.querySelectorAll('.flow-outline .ol')] : [];
  flowOutlineKey(rows).forEach((key, at) => before.set(key, rows[at].getBoundingClientRect().top));
  const at = flowMoveSection(item, target, { stay: fromOutline });
  if (at === null) return false;
  if (!box || box.hidden) return true;
  flowOutline();
  const fresh = [...box.querySelectorAll('.flow-outline .ol')];
  if (!motionCalm()) {
    flowOutlineKey(fresh).forEach((key, i) => {
      const old = before.get(key);
      const delta = old === undefined ? 0 : old - fresh[i].getBoundingClientRect().top;
      if (Math.abs(delta) > 0.5) fresh[i].animate([{ transform: `translateY(${delta}px)` }, { transform: 'translateY(0)' }], { duration: 280, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
    });
  }
  const moved = flowSections().findIndex((other) => other.offset === at);
  const landed = box.querySelector(`.flow-outline .ol[data-i="${moved}"]`);
  if (fromOutline) FLOW.outlineFocus = { at, until: performance.now() + 1500 };
  if (landed && fromOutline) {
    landed.focus({ preventScroll: true });
    if (typeof feelReveal === 'function') feelReveal(landed);
    else landed.scrollIntoView({ block: 'nearest' });
  }
  return true;
}

function flowMoveSectionAtCaret(direction) {
  const { state } = FLOW.editor;
  const { $from } = state.selection;
  if ($from.depth < 1 || $from.node(1).type.name !== 'heading') return flowMoveCurrent(direction);
  const items = flowSections();
  const index = items.findIndex((item) => item.offset === $from.before(1));
  if (index < 0) return flowMoveCurrent(direction);
  flowSectionStep(index, direction, false);
  return true;
}

function flowIsBreak(node) {
  return node.type.name === 'figureBlock' && node.attrs.kind === 'pagebreak';
}

function flowDocEnd(doc = FLOW.editor.state.doc) {
  let end = doc.content.size;
  for (let at = doc.childCount - 1; at > 0 && srcGuarded(doc.child(at)); at -= 1) end -= doc.child(at).nodeSize;
  return end;
}

function flowMendBreaks(tr, at, size) {
  if (flowIsBreak(tr.before.firstChild) || !flowIsBreak(tr.doc.firstChild)) return;
  let lead = 0;
  for (let index = 0; index < tr.doc.childCount && flowIsBreak(tr.doc.child(index)); index += 1) lead += tr.doc.child(index).nodeSize;
  const breaks = tr.doc.slice(0, lead).content;
  tr.delete(0, lead).insert(at === 0 ? size - lead : at - lead, breaks);
}

function flowMoveSection(item, target, { top = 140, home = null, stay = false } = {}) {
  const at = flowMoveBlocks(item.from, item.to, target, { main: item.offset, top, home, stay, mend: flowMendBreaks });
  if (at !== null) toast('Section moved', false, [{ label: 'Undo', run: () => FLOW.editor.chain().focus(null, { scrollIntoView: false }).undo().run() }]);
  return at;
}

function flowOutlineActive() {
  const box = $('#outline');
  if (!FLOW.on || box.hidden) return;
  const rows = [...box.querySelectorAll('.flow-outline .ol')];
  if (!rows.length) return;
  const doc = FLOW.editor.state.doc;
  if (FLOW.activeDoc !== doc) {
    FLOW.activeDoc = doc;
    FLOW.activeOffsets = [];
    doc.forEach((node, offset) => node.type.name === 'heading' && FLOW.activeOffsets.push(offset));
  }
  const top = $('#scroll').getBoundingClientRect().top + 120;
  const goal = FLOW.outlineGoal == null ? -1 : FLOW.activeOffsets.indexOf(FLOW.outlineGoal);
  let active = Math.max(0, goal);
  const caret = FLOW.editor.state.selection.from;
  const typing = FLOW.editor.view.hasFocus() && Date.now() - (FLOW.scrolledAt || 0) > 400;
  if (goal < 0) FLOW.activeOffsets.forEach((offset, index) => {
    if (typing) {
      if (offset < caret) active = index;
      return;
    }
    const dom = FLOW.editor.view.nodeDOM(offset);
    if (dom && dom.getBoundingClientRect().top <= top) active = index;
  });
  rows.forEach((row, index) => row.classList.toggle('now', index === active));
  if (rows[0]) glideMark(rows[0].parentElement, rows[active] || null, 'ol-mark');
}

function flowFocusMode(on, quiet) {
  const want = on === undefined ? !document.documentElement.classList.contains('focus-mode') : on;
  if (!quiet && typeof FOCUS_KEY !== 'undefined') localStorage.setItem(FOCUS_KEY, want ? '1' : '0');
  if (!want && typeof focusSleep === 'function') focusSleep();
  if (want && !FLOW.on) flowShow(true);
  if (!want && FLOW.focusExit && document.documentElement.classList.contains('focus-mode')) {
    const exit = FLOW.focusExit;
    exit.classList.add('leaving');
    clearTimeout(exit.leaveTimer);
    exit.leaveTimer = setTimeout(() => exit.classList.remove('leaving'), 170);
  }
  if (want && FLOW.focusExit) FLOW.focusExit.classList.remove('leaving');
  document.documentElement.classList.toggle('focus-mode', want);
  if (FLOW.editor) FLOW.editor.view.dispatch(FLOW.editor.state.tr.setMeta('focusMode', want).setMeta('addToHistory', false));
  if (want) {
    if (!FLOW.focusExit) {
      FLOW.focusExit = h('button', { type: 'button', id: 'focusExit', class: 'pill soft', html: `${icon('eye', 15)}<span>Exit focus</span>` });
      FLOW.focusExit.addEventListener('click', () => flowFocusMode(false));
      document.body.append(FLOW.focusExit);
    }
    flowFocusPaint();
    FLOW.editor.commands.focus();
  } else {
    FLOW.root && FLOW.root.querySelectorAll('.focus-now').forEach((node) => node.classList.remove('focus-now'));
  }
}

function flowFocusPaint() {
  if (!document.documentElement.classList.contains('focus-mode') || !FLOW.editor) return;
  if (typeof focusTypewriter === 'function') return focusTypewriter(true);
  const at = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from);
  const scroll = $('#scroll');
  const box = scroll.getBoundingClientRect();
  const want = box.top + box.height * 0.42;
  if (Math.abs(at.top - want) > 60) scroll.scrollBy({ top: at.top - want, behavior: motionCalm() ? 'auto' : 'smooth' });
}

const FLOW_SHORTCUTS = [
  ['Writing', [
    ['Ctrl+B', 'Bold'], ['Ctrl+I', 'Italic'], ['Ctrl+U', 'Underline'], ['Ctrl+Shift+S', 'Strikethrough'], ['Ctrl+.', 'Superscript'], ['Ctrl+,', 'Subscript'], ['Ctrl+Shift+> / <', 'Bigger / smaller text'], ['Ctrl+Enter', 'New page'],
    ['Ctrl+M', 'Equation in a sentence'], ['Ctrl+Alt+F', 'Footnote'], ['Ctrl+\\ / Ctrl+Space', 'Clear formatting'], ['Shift+Enter', 'Line break'], ['/', 'Insert anything'], ['Ctrl+Z / Ctrl+Y', 'Undo / Redo'],
  ]],
  ['Files', [
    ['Space', 'Preview'], ['F2', 'Rename'], ['Backspace', 'Folder above'], ['Alt+← / Alt+→', 'Back / Forward'], ['Ctrl+L', 'Type a path'], ['Ctrl+Shift+N', 'New folder'], ['Ctrl+Shift+C', 'Copy path'], ['F5', 'Refresh'],
  ]],
  ['Paragraphs', [
    ['Ctrl+Alt+1 / 2 / 3', 'Heading / Subheading / Small heading'], ['Ctrl+Alt+0', 'Text'], ['Ctrl+Shift+8', 'Bullets'], ['Ctrl+Shift+7', 'Numbers'],
    ['Alt+PgDn / Alt+PgUp', 'Next / previous comment'], ['Tab / Shift+Tab', 'Indent list item'], ['Ctrl+Shift+L / E / R / J', 'Align text'], ['Alt+↑ / Alt+↓', 'Move paragraph or block'], ['Alt+Shift+↑ / Alt+Shift+↓', 'Move section'],
    ['# then space', 'Heading'], ['- then space', 'Bullet list'], ['1. then space', 'Numbered list'], ['> then space', 'Quote'],
  ]],
  ['Document', [
    ['Ctrl+N', 'New document'], ['Ctrl+Shift+N', 'New from a template'], ['Ctrl+O', 'Files'], ['Ctrl+S', 'Save'], ['Ctrl+W', 'Close the document'], ['Ctrl+E / Ctrl+P', 'Export'], ['Ctrl+1 / 2 / 3', 'Think / Write / Proof'],
    ['Ctrl+F', 'Find'], ['Ctrl+H', 'Find and replace'], ['Ctrl+K', 'Add a link'], ['Ctrl+Shift+K', 'Search'], ['Ctrl+Shift+P', 'Print view'], ['Ctrl+Shift+F', 'Focus mode'], ['F11', 'Full screen'],
    ['Ctrl+= / Ctrl+−', 'Zoom in / out'], ['Ctrl+0', 'Fit the page'], ['Ctrl+Alt+M', 'Comment'], ['F1', 'Help'], ['Ctrl+/', 'Shortcuts'],
  ]],
  ['Think', [
    ['C / X / N / S / Q / D / I', 'Pick a card kind'], ['Enter', 'Edit the card, or add the picked kind'], ['Tab', 'Add the next card under this one'], ['Ctrl+Enter', 'Add a card beside this one'],
    ['Ctrl+0', 'See the whole map'], ['Space + drag', 'Move around'],
  ]],
];

function flowShortcuts() {
  const old = document.querySelector('#keysSheet:not(.leaving)');
  if (old) {
    conceal(old, true);
    return;
  }
  const back = h('div', { id: 'keysSheet', class: 'keys-back' });
  const card = h('div', { class: 'keys-card' });
  card.append(h('div', { class: 'keys-head' }, h('span', { text: 'Keyboard shortcuts' }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: () => conceal(back, true) })));
  const cols = h('div', { class: 'keys-cols' });
  FLOW_SHORTCUTS.forEach(([title, rows]) => {
    const col = h('div', { class: 'keys-col' }, h('div', { class: 'keys-title', text: title }));
    rows.forEach(([keys, what]) => {
      const keyBox = h('span', { class: 'keys-k' });
      keys.split(' / ').forEach((combo, index) => {
        if (index) keyBox.append(h('span', { class: 'keys-or', text: '/' }));
        if (KEYS_APPLE) return keyBox.append(h('kbd', { text: keyLabel(combo.trim()) }));
        combo.split('+').forEach((part, i) => {
          if (i) keyBox.append(h('span', { class: 'keys-plus', text: '+' }));
          keyBox.append(h('kbd', { text: part.trim() }));
        });
      });
      col.append(h('div', { class: 'keys-row' }, h('span', { class: 'keys-what', text: what }), keyBox));
    });
    cols.append(col);
  });
  card.append(cols);
  back.append(card);
  back.addEventListener('mousedown', (event) => {
    if (event.target === back) conceal(back, true);
  });
  document.body.append(back);
}

function flowSyllables(word) {
  const clean = word.toLowerCase().replace(/[^a-z]/g, '');
  if (clean.length <= 3) return 1;
  const trimmed = clean.replace(/(?:[^laeiouy]es|ed|[^laeiouy]e)$/, '').replace(/^y/, '');
  return Math.max(1, (trimmed.match(/[aeiouy]{1,2}/g) || []).length);
}

function flowStatsData() {
  const doc = FLOW.editor.state.doc;
  const texts = [];
  doc.descendants((node) => {
    if (node.type.name === 'figureBlock') return false;
    if (node.isTextblock) {
      texts.push(node.textContent);
      return false;
    }
    return true;
  });
  const all = texts.join('\n');
  const words = all.match(/[\p{L}\p{N}][\p{L}\p{N}'’-]*/gu) || [];
  const sentences = all.split(/[.!?]+(?=\s|$)/).filter((part) => /[\p{L}\p{N}]/u.test(part));
  const syllables = words.reduce((sum, word) => sum + flowSyllables(word), 0);
  const ease = words.length && sentences.length ? 206.835 - 1.015 * (words.length / sentences.length) - 84.6 * (syllables / words.length) : 0;
  const stop = new Set('the a an and or of to in on for with as by at from that this is are was were be been it its their there which who whom what when where how not but also than then into over more most such these those can could would should may might will has have had do does did i we you he she they them his her our your my me us'.split(' '));
  const counts = new Map();
  words.forEach((word) => {
    const low = word.toLowerCase();
    if (low.length > 3 && !stop.has(low)) counts.set(low, (counts.get(low) || 0) + 1);
  });
  const top = [...counts.entries()].sort((a, b) => b[1] - a[1]).slice(0, 8);
  return {
    words: words.length,
    counted: Number(S.words) || 0,
    characters: all.replace(/\n/g, '').length,
    paragraphs: texts.filter((text) => text.trim()).length,
    sentences: sentences.length,
    minutes: Math.max(1, Math.round(words.length / 230)),
    average: sentences.length ? words.length / sentences.length : 0,
    ease,
    top,
  };
}

function flowGoalMove() {
  const key = `studio.goal.${S.name || 'essay'}`;
  const kept = localStorage.getItem(key);
  if (!kept) return;
  localStorage.removeItem(key);
  let old = {};
  try {
    old = JSON.parse(kept) || {};
  } catch (error) {
    return;
  }
  if (Number(old.target) > 0 && !headerValue('word-limit')) setHeader('word-limit', String(Math.round(Number(old.target))));
  if (/^\d{4}-\d\d-\d\d$/.test(old.due || '') && !headerValue('deadline')) setHeader('deadline', old.due);
}

function flowStats() {
  const old = document.querySelector('#statsSheet:not(.leaving)');
  if (old) {
    conceal(old, true);
    return;
  }
  flowMount();
  if (FLOW.lastSource === null) flowLoad();
  else flowPull();
  flowGoalMove();
  const data = flowStatsData();
  const was = document.activeElement;
  const fromPage = FLOW.on && FLOW.editor && (!was || was === document.body || FLOW.editor.view.dom.contains(was) || Boolean(was.closest && was.closest('#statusPill')));
  const back = h('div', { id: 'statsSheet', class: 'keys-back' });
  const card = h('div', { class: 'keys-card stats-card', tabindex: '-1', style: 'outline: none' });
  const head = h('div', { class: 'keys-head' }, h('span', { text: 'Statistics' }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: () => conceal(back, true) }));
  const tile = (value, label) => h('div', { class: 'stat-tile' }, h('b', { text: value }), h('span', { text: label }));
  const english = flowLang((S.settings && S.settings.language) || headerValue('language')).startsWith('en');
  const tiles = h(
    'div',
    { class: 'stat-tiles' },
    tile(data.counted.toLocaleString(), data.counted === 1 ? 'word' : 'words'),
    tile(`${data.minutes} min`, 'reading time'),
    english && data.sentences ? tile(data.ease >= 55 ? 'Easy' : data.ease >= 35 ? 'Fine' : 'Hard', 'to read') : null,
  );
  const target = h('input', { type: 'number', min: '0', step: '50', placeholder: 'None', value: String(headerValue('word-limit') || '').replace(/[^\d]/g, '') });
  const due = h('input', { type: 'date', value: headerValue('deadline') || '' });
  const field = (label, input) => h('label', { class: 'stat-field' }, h('span', { text: label }), input);
  const dueRow = field('Deadline', due);
  const bar = h('div', { class: 'stat-bar' }, h('i'));
  const line = h('div', { class: 'stat-line' });
  const plan = h('div', { class: 'stat-plan' }, dueRow, bar, line);
  plan.hidden = true;
  const shown = { left: null, daily: null };
  const num = (value, before) => {
    const node = h('span', { class: 'stat-num', text: value.toLocaleString() });
    if (before !== null) countText(node, before, value);
    return node;
  };
  const paintPlan = () => {
    const want = parseInt(target.value, 10) || 0;
    const date = due.value ? new Date(`${due.value}T23:59:00`) : null;
    if (!want) {
      if (!plan.hidden && !plan.closing) {
        plan.closing = true;
        growOut(plan, () => {
          if (plan.closing) plan.hidden = true;
          plan.closing = false;
        });
      }
      shown.left = null;
      shown.daily = null;
      return;
    }
    const left = want - data.counted;
    if (plan.hidden || plan.closing) {
      plan.closing = false;
      plan.hidden = false;
      plan.getAnimations().forEach((anim) => anim.cancel());
      bar.firstChild.style.width = '0%';
      growIn(plan);
      void bar.offsetWidth;
    }
    bar.firstChild.style.width = `${Math.min(1, data.counted / want) * 100}%`;
    bar.classList.toggle('over', left < 0);
    line.classList.toggle('late', left < 0);
    const days = date ? Math.ceil((date - new Date()) / 86400000) : 0;
    const daily = days > 0 && left > 0 ? Math.ceil(left / days) : null;
    const away = Math.abs(left);
    if (!left) line.replaceChildren('Exactly at the limit');
    else if (left < 0) line.replaceChildren(num(away, shown.left), ' over the limit');
    else if (daily) line.replaceChildren(num(away, shown.left), ' left, ', h('b', {}, num(daily, shown.daily), daily === 1 ? ' word a day' : ' words a day'));
    else line.replaceChildren(num(away, shown.left), ' left');
    shown.left = away;
    shown.daily = daily;
  };
  let saving = 0;
  const save = () => {
    clearTimeout(saving);
    saving = 0;
    const want = parseInt(target.value, 10) || 0;
    [['word-limit', want ? String(want) : ''], ['deadline', want ? due.value : '']].forEach(([key, value]) => {
      if (String(headerValue(key) || '').replace(key === 'word-limit' ? /[^\d]/g : /\s/g, '') !== value) setHeader(key, value);
    });
    updatePill();
  };
  [target, due].forEach((input) => {
    input.addEventListener('input', () => {
      paintPlan();
      clearTimeout(saving);
      saving = setTimeout(save, 400);
    });
    input.addEventListener('change', save);
  });
  const row = (label, value) => h('div', { class: 'stat-row' }, h('span', { text: label }), h('b', { text: value }));
  const more = blockMore('stats', [
    row('Words with headings', data.words.toLocaleString()),
    row('Characters', data.characters.toLocaleString()),
    row('Paragraphs', data.paragraphs.toLocaleString()),
    row('Sentences', data.sentences.toLocaleString()),
    row('Words in a sentence', data.average.toFixed(1)),
    ...(data.top.length ? [h('div', { class: 'stat-chips', title: 'Words you use most' }, ...data.top.map(([word, count]) => h('span', { class: 'stat-chip' }, h('span', { text: word }), h('i', { text: String(count) }))))] : []),
  ]);
  card.append(head, tiles, field('Word limit', target), plan, more);
  back.append(card);
  back.addEventListener('mousedown', (event) => {
    if (event.target === back) conceal(back, true);
  });
  back.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Escape') conceal(back, true);
  });
  document.body.append(back);
  back.focusBack = fromPage ? FLOW.editor.view.dom : was && was !== document.body ? was : null;
  card.focus({ preventScroll: true });
  paintPlan();
}

const FLOW_TOUR_VISUAL = ['chart', 'table', 'pipetable', 'figure', 'figures', 'image', 'timeline', 'flow', 'map'].map((kind) => `.fb[data-kind="${kind}"]`).join(', ');

function flowTourVisual() {
  for (const kind of ['chart', 'table', 'pipetable']) {
    const dom = FLOW.root && FLOW.root.querySelector(`.fb[data-kind="${kind}"]`);
    if (dom) return dom;
  }
  return FLOW.root ? FLOW.root.querySelector(FLOW_TOUR_VISUAL) : null;
}

function flowTourLine() {
  if (!FLOW.editor || !FLOW.root) return null;
  let at = null;
  try {
    at = FLOW.editor.view.domAtPos(FLOW.editor.state.selection.from).node;
  } catch (error) {
    at = null;
  }
  const item = at && (at.nodeType === 1 ? at : at.parentElement);
  const line = item && item.closest('p, h1, h2, h3, li');
  return line && FLOW.root.contains(line) ? line : FLOW.root.querySelector('p, h1, h2, h3, li');
}

const FLOW_TOUR = [
  {
    title: 'This is Manicule',
    text: 'You write on the pages as they will print.',
    centre: true,
  },
  {
    title: 'Just type',
    text: 'Click anywhere and write.',
    show: () => flowFocusStart(),
    points: [() => $('#fbar .fpick.style'), () => $('#fbar [data-cmd="bold"]')],
    avoid: [() => flowTourLine()],
  },
  {
    title: 'Insert anything',
    text: 'Press Insert, or type / on an empty line.',
    show: () => reveal($('#palette')),
    hide: () => conceal($('#palette')),
    points: [() => $('#fbar .fpick.addmenu'), () => $('#palette')],
  },
  {
    title: 'Cite and refer',
    text: 'Type @ to cite a source or point to a figure.',
    points: [() => flowTourLine()],
  },
  {
    title: 'Change a chart, table or picture',
    text: 'Click it to edit.',
    needs: () => Boolean(flowTourVisual()),
    show: () => {
      const dom = flowTourVisual();
      if (!dom) return;
      dom.classList.add('tour-hover');
      TOUR.flowFig = dom;
    },
    hide: () => TOUR.flowFig && TOUR.flowFig.classList.remove('tour-hover'),
    points: [() => TOUR.flowFig && TOUR.flowFig.querySelector('.fb-bar')],
  },
  {
    title: 'Your outline',
    text: 'Jump to a section or drag it to reorder.',
    show: () => {
      TOUR.outlineWas = localStorage.getItem('studio.outline');
      localStorage.setItem('studio.outline', '1');
      renderOutline();
    },
    hide: () => {
      localStorage.setItem('studio.outline', TOUR.outlineWas === '1' ? '1' : '0');
      renderOutline();
    },
    points: [() => $('#outline')],
  },
  {
    title: 'Word count',
    text: 'Main text only. Select text to count just that.',
    points: [() => $('#statusPill .words') || $('#statusPill span:nth-child(2)')],
  },
  { title: 'Edit or Print view', text: 'Print view shows the exact PDF.', points: [() => $('.view-switch')] },
  { title: 'Export', text: 'It saves as you go. Export when ready.', points: [() => $('#export')] },
];

function flowDuckSoon() {
  clearTimeout(FLOW.duckTimer);
  FLOW.duckTimer = setTimeout(flowDuckPills, 140);
}

function flowDuckPills() {
  if (!FLOW.on || !FLOW.editor) return;
  let caret = null;
  try {
    caret = FLOW.editor.view.hasFocus() ? FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.head) : null;
  } catch (error) {
    caret = null;
  }
  ['statusPill', 'dock'].forEach((id) => {
    const pill = document.getElementById(id);
    if (!pill) return;
    const box = pill.getBoundingClientRect();
    const hit = caret && caret.bottom + 18 > box.top && caret.top - 18 < box.bottom && caret.right + 40 > box.left && caret.left - 40 < box.right;
    pill.classList.toggle('ducked', Boolean(hit));
  });
}
