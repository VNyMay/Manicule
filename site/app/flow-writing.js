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

function flowSections(doc = FLOW.editor.state.doc) {
  const numbers = new Map(flowHeadingNumbers(doc).map((item) => [item.pos - 1, item.text]));
  const out = [];
  const own = [];
  doc.forEach((node, offset) => {
    if (node.type.name === 'heading') {
      out.push({ level: node.attrs.level, text: node.textContent.trim() || 'Untitled', offset, size: node.nodeSize, number: numbers.get(offset) || '', words: 0 });
      own.push(flowGuessWords(node));
    } else if (out.length) own[own.length - 1] += flowGuessWords(node);
  });
  const exact = (S.sectionWords || []).slice();
  const clean = (value) => String(value).toLowerCase().replace(/\s+/g, ' ').trim();
  let cursor = 0;
  out.forEach((item, index) => {
    let end = doc.content.size;
    let guess = own[index];
    let j = index + 1;
    for (; j < out.length; j += 1) {
      if (out[j].level <= item.level) {
        end = out[j].offset;
        break;
      }
      guess += own[j];
    }
    item.end = end;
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
  const open = localStorage.getItem('studio.outline') === '1' && FLOW.on;
  if (open) reveal(box);
  else conceal(box);
  $('#outlineBtn').classList.toggle('on', open);
  if (!open) return;
  const items = flowSections();
  const list = h('div', { class: 'outline-list flow-outline' });
  list.addEventListener('dragover', (event) => {
    const step = edgeStep(list, event.clientY, 40, 50);
    if (step) list.scrollBy({ top: step, behavior: motionCalm() ? 'auto' : 'smooth' });
  });
  items.forEach((item, index) => {
    const row = h('button', { type: 'button', class: `ol l${item.level}`, 'data-i': index });
    row.append(
      h('span', { class: 'ol-num', text: item.number }),
      h('span', { class: 'ol-text', text: item.text }),
      h('span', { class: `ol-words${item.exact ? '' : ' guess'}${item.out ? ' out' : ''}`, text: item.words.toLocaleString(), title: item.out ? 'Not in the word count' : '' }),
    );
    row.title = `${item.text}: ${item.words.toLocaleString()} ${item.words === 1 ? 'word' : 'words'}${item.level === 1 && items.some((other, j) => j > index && other.level > 1 && other.offset < item.end) ? ', including its sub-headings' : ''}${item.out ? '. Not in the word count' : ''}`;
    row.addEventListener('click', () => {
      const dom = FLOW.editor.view.nodeDOM(item.offset);
      const scroll = $('#scroll');
      if (dom) glideScroll(scroll, scroll.scrollTop + scrollUnits(scroll, dom.getBoundingClientRect().top - scroll.getBoundingClientRect().top - 40), dom);
      FLOW.editor.chain().setTextSelection(item.offset + item.size - 1).focus(null, { scrollIntoView: false }).run();
    });
    liftPress(row, (event) => liftDown(event, row, {
      rows: () => [...list.querySelectorAll('.ol')],
      allow: (from, slot) => !(slot < items.length && items[slot].offset > items[from].offset && items[slot].offset < items[from].end),
      onDrop: ({ from, slot }) => {
        flowMoveSection(items[from], slot < items.length ? items[slot].offset : FLOW.editor.state.doc.content.size);
        flowOutline();
      },
    }));
    list.append(row);
  });
  const total = items.reduce((sum, item) => sum + item.words, 0);
  const counted = Number(S.words) || 0;
  box.replaceChildren(
    h(
      'div',
      { class: 'outline-head' },
      h('span', { text: 'Document tabs' }),
      h('span', { class: 'tabs-tools' }, h('button', { class: 'round', html: icon('plus', 15), title: 'Add tab', onclick: () => tabsAdd() }), h('button', { class: 'round', html: icon('close', 14), title: 'Close', onclick: toggleOutline })),
    ),
    tabsPanel(items.length ? list : null),
    counted ? h('div', { class: 'ol-total', title: 'Words counted for the word limit: main text only' }, h('span', { text: 'Counted words' }), h('span', { text: counted.toLocaleString() })) : '',
  );
  if (total) list.title = '';
  flowOutlineActive();
}

function flowMoveSection(item, target) {
  if (target > item.offset && target < item.end) return;
  const { state } = FLOW.editor;
  const slice = state.doc.slice(item.offset, item.end);
  let tr = state.tr.delete(item.offset, item.end);
  const at = tr.mapping.map(target, -1);
  tr = tr.insert(at, slice.content);
  tr = tr.setSelection(TT.TextSelection.create(tr.doc, at + 1));
  FLOW.editor.view.dispatch(tr);
  FLOW.editor.commands.focus(null, { scrollIntoView: false });
  const scroll = $('#scroll');
  let moved = false;
  const stop = () => {
    moved = true;
  };
  scroll.addEventListener('wheel', stop, { once: true, passive: true });
  const place = () => {
    const dom = FLOW.editor.view.nodeDOM(at);
    if (moved || !dom || !dom.getBoundingClientRect) return;
    scroll.scrollTop += dom.getBoundingClientRect().top - scroll.getBoundingClientRect().top - 140;
  };
  requestAnimationFrame(place);
  [400, 1500, 3500].forEach((wait) => setTimeout(place, wait));
  toast('Section moved', false, [{ label: 'Undo', run: () => FLOW.editor.chain().focus().undo().run() }]);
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
  let active = 0;
  const caret = FLOW.editor.state.selection.from;
  const typing = FLOW.editor.view.hasFocus() && Date.now() - (FLOW.scrolledAt || 0) > 400;
  FLOW.activeOffsets.forEach((offset, index) => {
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

function flowFocusMode(on) {
  const want = on === undefined ? !document.documentElement.classList.contains('focus-mode') : on;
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
  const at = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from);
  const scroll = $('#scroll');
  const box = scroll.getBoundingClientRect();
  const want = box.top + box.height * 0.42;
  if (Math.abs(at.top - want) > 60) scroll.scrollBy({ top: at.top - want, behavior: motionCalm() ? 'auto' : 'smooth' });
}

const FLOW_SHORTCUTS = [
  ['Writing', [
    ['Ctrl+B', 'Bold'], ['Ctrl+I', 'Italic'], ['Ctrl+U', 'Underline'], ['Ctrl+Shift+S', 'Strikethrough'], ['Ctrl+.', 'Superscript'], ['Ctrl+,', 'Subscript'], ['Ctrl+Shift+> / <', 'Bigger / smaller text'], ['Ctrl+Enter', 'New page'],
    ['Ctrl+M', 'Maths'], ['Shift+Enter', 'Line break'], ['/', 'Insert anything'], ['Ctrl+Z / Ctrl+Y', 'Undo / Redo'],
  ]],
  ['Paragraphs', [
    ['Ctrl+Alt+1 / 2 / 3', 'Heading / Sub-heading / Sub-sub-heading'], ['Ctrl+Alt+0', 'Text'], ['Ctrl+Shift+8', 'Bullets'], ['Ctrl+Shift+7', 'Numbers'],
    ['Alt+PgDn / Alt+PgUp', 'Next / previous comment'], ['Tab / Shift+Tab', 'Indent list item'], ['Ctrl+Shift+L / E / R / J', 'Left / Centre / Right / Justify'], ['Alt+↑ / Alt+↓', 'Move paragraph or block'],
    ['# then space', 'Heading'], ['- then space', 'Bullet list'], ['1. then space', 'Numbered list'], ['> then space', 'Quote'],
  ]],
  ['Document', [
    ['Ctrl+F', 'Find'], ['Ctrl+H', 'Find and replace'], ['Ctrl+K', 'Add a link'], ['Ctrl+Shift+K', 'Search actions'], ['Ctrl+Shift+P', 'Print preview'], ['Ctrl+Shift+F', 'Focus mode'],
    ['Ctrl+= / Ctrl+−', 'Zoom in / out'], ['Ctrl+Enter', 'New page'], ['Ctrl+Alt+M', 'Comment'], ['Ctrl+O', 'Files'], ['F1', 'Help'], ['Ctrl+/', 'Shortcuts'],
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

function flowGoalKey() {
  return `studio.goal.${S.name || 'essay'}`;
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
  const data = flowStatsData();
  const limit = parseInt(String(headerValue('word-limit') || '').replace(/[^\d]/g, ''), 10) || 0;
  let goal = {};
  try {
    goal = JSON.parse(localStorage.getItem(flowGoalKey()) || '{}');
  } catch (error) {
    goal = {};
  }
  const was = document.activeElement;
  const fromPage = FLOW.on && FLOW.editor && (!was || was === document.body || FLOW.editor.view.dom.contains(was) || Boolean(was.closest && was.closest('#statusPill')));
  const back = h('div', { id: 'statsSheet', class: 'keys-back' });
  const card = h('div', { class: 'keys-card stats-card', tabindex: '-1', style: 'outline: none' });
  const head = h('div', { class: 'keys-head' }, h('span', { text: 'Statistics' }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: () => conceal(back, true) }));
  const tile = (value, label) => h('div', { class: 'stat-tile' }, h('b', { text: value }), h('span', { text: label }));
  const grade = data.ease >= 60 ? 'Easy' : data.ease >= 45 ? 'Standard' : data.ease >= 30 ? 'Academic' : 'Very dense';
  const tiles = h(
    'div',
    { class: 'stat-tiles' },
    tile(data.counted.toLocaleString(), limit ? `of ${limit.toLocaleString()} counted` : 'words counted'),
    tile(data.words.toLocaleString(), 'all words'),
    tile(data.characters.toLocaleString(), 'characters'),
    tile(String(data.paragraphs), 'paragraphs'),
    tile(String(data.sentences), 'sentences'),
    tile(`${data.minutes} min`, 'reading time'),
    tile(data.average.toFixed(1), 'words per sentence'),
    tile(grade, `readability ${Math.round(data.ease)}`),
  );
  const words = h('div', { class: 'stat-words' }, h('span', { class: 'stat-label', text: 'Top words' }), h('div', { class: 'stat-chips' }, ...data.top.map(([word, count]) => h('span', { class: 'stat-chip' }, h('span', { text: word }), h('i', { text: String(count) })))));
  const target = h('input', { type: 'number', min: '0', step: '50', class: 'fpop-input', value: String(goal.target || limit || '') });
  const due = h('input', { type: 'date', class: 'fpop-input', value: goal.due || '' });
  const plan = h('div', { class: 'stat-plan' });
  const bar = h('div', { class: 'stat-bar' }, h('i'));
  const line = h('div', { class: 'stat-line' });
  const shown = { open: false, left: null, daily: null };
  const num = (value, before) => {
    const node = h('span', { class: 'stat-num', text: value.toLocaleString() });
    if (before !== null) countText(node, before, value);
    return node;
  };
  const paintPlan = () => {
    const want = parseInt(target.value, 10) || 0;
    const date = due.value ? new Date(`${due.value}T23:59:00`) : null;
    localStorage.setItem(flowGoalKey(), JSON.stringify({ target: want, due: due.value }));
    if (!want) {
      if (shown.open) {
        shown.open = false;
        growOut(plan, () => !shown.open && plan.replaceChildren());
      }
      shown.left = null;
      shown.daily = null;
      return;
    }
    const left = Math.max(0, want - data.counted);
    const share = Math.min(1, data.counted / want);
    if (!shown.open) {
      shown.open = true;
      plan.getAnimations().forEach((anim) => anim.cancel());
      bar.firstChild.style.width = '0%';
      plan.replaceChildren(bar, line);
      growIn(plan);
      void bar.offsetWidth;
    }
    bar.firstChild.style.width = `${share * 100}%`;
    line.className = 'stat-line';
    const days = date ? Math.ceil((date - new Date()) / 86400000) : 0;
    const daily = date && days > 0 && left ? Math.ceil(left / days) : null;
    if (!left) line.replaceChildren('Target reached');
    else if (!date) line.replaceChildren(num(left, shown.left), ' words to go');
    else if (days <= 0) {
      line.classList.add('late');
      line.replaceChildren(num(left, shown.left), ' words to go, deadline passed');
    } else line.replaceChildren(h('b', {}, num(daily, shown.daily), ' words a day'), h('span', {}, ` for ${days} ${days === 1 ? 'day' : 'days'} · `, num(left, shown.left), ' to go'));
    shown.left = left;
    shown.daily = daily;
  };
  target.addEventListener('input', paintPlan);
  due.addEventListener('input', paintPlan);
  const goalBox = h(
    'div',
    { class: 'stat-goal' },
    h('div', { class: 'stat-goal-row' }, h('label', {}, h('span', { text: 'Goal' }), target), h('label', {}, h('span', { text: 'Deadline' }), due)),
    plan,
  );
  card.append(head, tiles, h('div', { class: 'stat-cols' }, goalBox, words));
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
  { title: 'Write or preview', text: 'Preview shows the exact PDF.', points: [() => $('.view-switch')] },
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
