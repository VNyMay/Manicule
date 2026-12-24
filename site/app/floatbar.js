const FLOATBAR = {
  frame: 0,
  later: 0,
  level: 0,
  touch: { 2: 6, 3: 5, 4: 2, 5: 4, 6: 3 },
  keys: { bg: 'studio.highlight', color: 'studio.ink' },
  own: { bg: 'studio.highlights', color: 'studio.inks' },
  first: { bg: '#fff3a3', color: '#b3261e' },
  names: {
    '#fff3a3': 'Yellow',
    '#d9f99d': 'Green',
    '#bae6fd': 'Blue',
    '#fbcfe8': 'Pink',
    '#fed7aa': 'Orange',
    '#141414': 'Black',
    '#5d5d58': 'Grey',
    '#b3261e': 'Red',
    '#c2410c': 'Orange',
    '#a16207': 'Amber',
    '#15803d': 'Green',
    '#0f766e': 'Teal',
    '#1d4ed8': 'Blue',
    '#1f4e79': 'Navy',
    '#7e22ce': 'Purple',
    '#be185d': 'Pink',
  },
};

const FLOATBAR_FOLDS = [
  { fold: 7, text: true, label: 'Text style', icon: 'heading', run: (anchor) => floatbarStyleMenu(anchor) },
  { fold: 2, label: 'Font', icon: 'textIcon', run: (anchor) => flowFontMenu(anchor) },
  { fold: 3, label: 'Size', icon: 'hash', run: (anchor) => floatbarSizeMenu(anchor) },
  { fold: 1, label: 'Text colour', icon: 'textColor', run: (anchor) => floatbarPalette(anchor, 'color') },
  { fold: 5, text: true, label: 'Bulleted list', icon: 'list', hint: 'Ctrl+Shift+8', on: () => FLOW.editor.isActive('bulletList'), now: () => FLOW.editor.chain().focus().toggleBulletList().run() },
  { fold: 5, text: true, label: 'Numbered list', icon: 'listOrdered', hint: 'Ctrl+Shift+7', on: () => FLOW.editor.isActive('orderedList'), now: () => FLOW.editor.chain().focus().toggleOrderedList().run() },
  { fold: 6, label: 'Link', icon: 'link', hint: 'Ctrl+K', run: (anchor) => flowLinkPop(anchor) },
  { fold: 6, label: 'Equation', icon: 'equation', hint: 'Ctrl+M', run: () => flowNewChip('math') },
  { fold: 4, text: true, label: 'Comment', icon: 'note', hint: 'Ctrl+Alt+M', now: () => flowNoteAdd() },
];

Object.assign(ICON_SET, {
  fbMark: '<path d="m9 11-6 6v3h9l3-3" /> <path d="m22 12-4.6 4.6a2 2 0 0 1-2.8 0l-5.2-5.2a2 2 0 0 1 0-2.8L14 4" />',
  fbInk: '<path d="m6 18 6-14 6 14" /> <path d="M8.3 13h7.4" />',
});

function floatbarRank(fold) {
  return TOUCH.coarse.matches ? FLOATBAR.touch[fold] || fold : fold;
}

function floatbarStored(key) {
  try {
    return localStorage.getItem(FLOATBAR.keys[key]) || FLOATBAR.first[key];
  } catch (error) {
    return FLOATBAR.first[key];
  }
}

function floatbarRemember(key, value) {
  try {
    localStorage.setItem(FLOATBAR.keys[key], value);
  } catch (error) {}
}

function floatbarOwn(key) {
  const known = key === 'bg' ? FLOW_MARKS : FLOW_COLORS;
  try {
    const list = JSON.parse(localStorage.getItem(FLOATBAR.own[key]) || '[]');
    return Array.isArray(list) ? list.filter((item) => /^#[0-9a-f]{6}$/.test(item) && !known.includes(item)).slice(0, 5) : [];
  } catch (error) {
    return [];
  }
}

function floatbarOwnSave(key, list) {
  try {
    localStorage.setItem(FLOATBAR.own[key], JSON.stringify(list.slice(0, 5)));
  } catch (error) {}
}

function floatbarCustom(anchor, key, now) {
  flowPopClose();
  const known = key === 'bg' ? FLOW_MARKS : FLOW_COLORS;
  const had = floatbarOwn(key);
  let live = '';
  openColourPop(anchor, now || floatbarStored(key), (value) => {
    const hex = String(value || '').toLowerCase();
    if (!/^#[0-9a-f]{6}$/.test(hex) || hex === live) return;
    live = hex;
    if (!known.includes(hex)) floatbarOwnSave(key, [hex, ...had.filter((item) => item !== hex)]);
    floatbarRemember(key, hex);
    floatbarSet(key, hex, true);
  });
}

function floatbarSplit(key) {
  const mark = key === 'bg';
  const wrap = h('span', { class: `fsplit ${mark ? 'fmark' : 'fink'}` });
  const main = h('button', {
    type: 'button',
    class: 'fbtn fpaint round small square',
    title: mark ? 'Highlight (Ctrl+Shift+H)' : 'Text colour',
    html: `${icon(mark ? 'fbMark' : 'fbInk', mark ? 16 : 17)}<span class="fpaint-bar"></span>`,
  });
  main.dataset.cmd = mark ? 'highlight' : 'textColor';
  const caret = h('button', { type: 'button', class: 'fbtn fcaret round small square', title: mark ? 'Highlight colours' : 'Text colours', html: icon('chevron', 12) });
  main.addEventListener('mousedown', (event) => {
    event.preventDefault();
    if (TOUCH.coarse.matches) return floatbarPalette(wrap, key);
    flowPopClose();
    floatbarApply(key);
  });
  caret.addEventListener('mousedown', (event) => {
    event.preventDefault();
    floatbarPalette(wrap, key);
  });
  wrap.append(main, caret);
  return wrap;
}

function floatbarBuild(bar) {
  if (!bar || bar.dataset.floating) return;
  bar.dataset.floating = '1';
  const cmd = (name) => bar.querySelector(`.fbtn[data-cmd="${name}"]`);
  const make = (name, title, run) => {
    const button = h('button', { type: 'button', class: 'fbtn round small square', html: icon(name, 17), title });
    button.dataset.cmd = name;
    button.addEventListener('mousedown', (event) => {
      event.preventDefault();
      run(button);
    });
    return button;
  };
  const more = make('more', 'More', (button) => floatbarMore(button));
  more.classList.add('more');
  const add = bar.querySelector('.fpick.addmenu');
  add.innerHTML = `${icon('plus', 16)}<span>Insert</span>`;
  add.title = 'Insert (/)';
  const titles = { link: 'Link (Ctrl+K)', note: 'Comment (Ctrl+Alt+M)', list: 'Bulleted list (Ctrl+Shift+8)', listOrdered: 'Numbered list (Ctrl+Shift+7)' };
  Object.entries(titles).forEach(([name, title]) => cmd(name) && (cmd(name).title = title));
  const lists = h('span', { class: 'fseg' }, h('span', { class: 'fglide' }), cmd('list'), cmd('listOrdered'));
  const sep = (fold) => {
    const node = h('span', { class: 'fsep' });
    if (fold) node.dataset.fold = fold;
    return node;
  };
  const fold = (node, level) => {
    if (node) node.dataset.fold = level;
    return node;
  };
  const maths = make('equation', 'Equation (Ctrl+M)', () => flowNewChip('math'));
  const kept = ['undo', 'redo', 'fx', 'image', 'table', 'search'].map(cmd).filter(Boolean);
  const shown = [
    fold(bar.querySelector('.fpick.style'), 7),
    fold(bar.querySelector('.fpick.font'), 2),
    fold(bar.querySelector('.fpick.size'), 3),
    sep(3),
    cmd('bold'),
    cmd('italic'),
    cmd('underline'),
    floatbarSplit('bg'),
    fold(floatbarSplit('color'), 1),
    sep(0),
    fold(lists, 5),
    sep(5),
    fold(cmd('link'), 6),
    fold(maths, 6),
    fold(cmd('note'), 4),
    sep(6),
    add,
    more,
  ].filter(Boolean);
  bar.replaceChildren(...shown, h('span', { class: 'fkept', hidden: true }, ...kept, bar.querySelector('.fbtn.align')));
  shown.forEach((node) => node.dataset.fold && node.classList.add('ffold'));
  bar.addEventListener('transitionend', (event) => event.target === bar && typeof flowFindPlace === 'function' && flowFindPlace());
  floatbarShow();
}

function floatbarText(key) {
  if (sheetHere()) return targets().map((at) => ((sheetMarks(at).find((item) => item.key === key) || {}).value || '').toLowerCase());
  const { state } = FLOW.editor;
  const type = state.schema.marks.fmt;
  const read = (marks) => {
    const mark = marks.find((item) => item.type === type);
    let value = '';
    (mark ? attrList(mark.attrs.attrs) : []).forEach((item) => {
      if (key === 'bg' && item.flag === 'highlight') value = FLOATBAR.first.bg;
      else if (item.key === key || (key === 'bg' && item.key === 'highlight')) value = item.value;
    });
    return value.toLowerCase();
  };
  if (state.selection.empty) return [read(state.storedMarks || state.selection.$from.marks())];
  const out = [];
  state.doc.nodesBetween(state.selection.from, state.selection.to, (node) => {
    if (!node.isText) return;
    const value = read(node.marks);
    if (out[out.length - 1] !== value) out.push(value);
  });
  return out;
}

function floatbarSet(key, value, quiet = false) {
  const editor = FLOW.editor;
  if (!editor || !editor.isEditable) return;
  if (sheetHere()) return restyle({ key, value });
  const { state } = editor;
  const type = state.schema.marks.fmt;
  const drop = (item) => item.key === key || item.flag === key || (key === 'bg' && (item.key === 'highlight' || item.flag === 'highlight'));
  const merge = (list) => {
    const kept = list.filter((item) => !drop(item));
    if (value) kept.push({ key, value });
    return attrString(kept);
  };
  let tr = state.tr;
  if (state.selection.empty) {
    const marks = state.storedMarks || state.selection.$from.marks();
    const old = marks.find((mark) => mark.type === type);
    const attrs = merge(old ? attrList(old.attrs.attrs) : []);
    if (old) tr = tr.removeStoredMark(old);
    if (attrs) tr = tr.addStoredMark(type.create({ attrs }));
  } else {
    const { from, to } = state.selection;
    state.doc.nodesBetween(from, to, (node, pos) => {
      if (!node.isText) return true;
      const a = Math.max(from, pos);
      const b = Math.min(to, pos + node.nodeSize);
      const old = node.marks.filter((mark) => mark.type === type);
      const attrs = merge(old.length ? attrList(old.map((mark) => mark.attrs.attrs).join(' ')) : []);
      old.forEach((mark) => {
        tr = tr.removeMark(a, b, mark);
      });
      if (attrs) tr = tr.addMark(a, b, type.create({ attrs }));
      return false;
    });
  }
  editor.view.dispatch(tr);
  if (!quiet) editor.commands.focus();
  floatbarShow();
}

function floatbarApply(key) {
  if (!FLOW.editor || !FLOW.editor.isEditable) return;
  const value = floatbarStored(key).toLowerCase();
  const runs = floatbarText(key);
  const same = runs.length && runs.every((item) => item === value);
  floatbarSet(key, same ? '' : value);
  const main = FLOW.bar && FLOW.bar.querySelector(`.fbtn[data-cmd="${key === 'bg' ? 'highlight' : 'textColor'}"]`);
  if (main) {
    main.classList.remove('flash');
    void main.offsetWidth;
    main.classList.add('flash');
  }
}

function floatbarPalette(anchor, key) {
  if (!FLOW.editor) return;
  flowPopClose();
  const list = key === 'bg' ? FLOW_MARKS : FLOW_COLORS;
  const runs = floatbarText(key);
  const now = runs.length && runs.every((item) => item === runs[0]) ? runs[0] : '';
  const remembered = floatbarStored(key).toLowerCase();
  const box = h('div', { class: `fmenu fpalette ${key === 'bg' ? 'is-mark' : 'is-ink'}` });
  const dot = (value, index) => {
    const button = h('button', { type: 'button', class: `fdot${value ? '' : ' none'}`, title: value ? FLOATBAR.names[value] || value : key === 'bg' ? 'No highlight' : 'Automatic' });
    if (value) button.style.setProperty('--dot', value);
    button.classList.toggle('on', value ? value === now : !now);
    button.classList.toggle('last', Boolean(value) && value === remembered);
    button.style.setProperty('--i', index);
    flowPress(button, () => {
      flowPopClose();
      if (value) floatbarRemember(key, value);
      floatbarSet(key, value);
    });
    return button;
  };
  const own = floatbarOwn(key);
  if (now && !list.includes(now) && !own.includes(now) && /^#[0-9a-f]{6}$/.test(now)) own.unshift(now);
  const add = h('button', { type: 'button', class: 'fdot add', title: 'Custom colour', html: icon('plus', 13) });
  add.style.setProperty('--i', list.length + Math.min(5, own.length) + 1);
  flowPress(add, () => floatbarCustom(anchor, key, now));
  box.append(dot('', 0), ...[...list, ...own.slice(0, 5)].map((value, index) => dot(value, index + 1)), add);
  flowPlacePop(box, anchor);
}

function floatbarStyleMenu(anchor) {
  flowMenu(anchor, FLOW_STYLES.map((item) => ({ label: item.label, cls: `st-${item.value}`, on: flowBlockType() === item.value, run: () => flowSetBlock(item.value) })));
}

function floatbarSizeMenu(anchor) {
  const now = flowSizeNow();
  flowMenu(anchor, [{ label: 'Default', on: !flowFmtAt().some((item) => item.key === 'size'), run: () => flowSetFmt('size', '') }, ...FLOW_SIZES.map((value) => ({ label: value, on: now === value, run: () => flowSetFmt('size', value) }))]);
}

function floatbarAlignMenu(anchor) {
  const now = flowCurrentAlign();
  flowMenu(anchor, [
    ['left', 'alignLeft', 'Left', 'Ctrl+Shift+L'],
    ['center', 'alignCenter', 'Centre', 'Ctrl+Shift+E'],
    ['right', 'alignRight', 'Right', 'Ctrl+Shift+R'],
    ['justify', 'alignJustify', 'Justify', 'Ctrl+Shift+J'],
  ].map(([value, name, label, hint]) => ({ label, icon: name, hint, on: now === value || (value === 'center' && now === 'centre'), run: () => flowAlign(value) })));
}

function floatbarMore(anchor) {
  if (!FLOW.editor) return;
  const editor = FLOW.editor;
  const cell = sheetHere();
  const later = (run) => () => setTimeout(run, 0);
  const folded = FLOATBAR_FOLDS.filter((item) => floatbarRank(item.fold) <= FLOATBAR.level && !(cell && item.text)).map((item, index) => ({
    label: item.label,
    icon: item.icon,
    hint: item.hint,
    on: item.on ? item.on() : false,
    cls: index ? '' : 'sep-top',
    run: item.now || later(() => item.run(anchor)),
  }));
  const align = { left: 'alignLeft', center: 'alignCenter', centre: 'alignCenter', right: 'alignRight', justify: 'alignJustify' }[flowCurrentAlign()] || 'alignLeft';
  flowMenu(anchor, [
    { label: 'Undo', icon: 'undo', hint: 'Ctrl+Z', run: () => (cell ? sheetUndo(true) : flowUndo('undo')) },
    { label: 'Redo', icon: 'redo', hint: 'Ctrl+Y', run: () => (cell ? sheetUndo(false) : flowUndo('redo')) },
    ...folded,
    { label: 'Align', icon: align, cls: 'sep-top', run: later(() => (cell ? sheetAlignMenu(anchor) : floatbarAlignMenu(anchor))) },
    { label: 'Text effects', icon: 'strike', run: later(() => flowFxMenu(anchor)) },
    { label: 'Find in document', icon: 'search', hint: 'Ctrl+F', cls: 'sep-top', run: () => flowFindOpen(false) },
    ...(floatbarDesignShown()
      ? []
      : [
          { label: 'Design', icon: 'palette', cls: 'sep-top', run: later(() => openDesign()) },
        ]),
  ]);
}

function floatbarDesignShown() {
  const design = document.getElementById('designBtn');
  if (!design || !design.getClientRects().length) return false;
  const style = getComputedStyle(design);
  return style.visibility !== 'hidden' && Number(style.opacity) > 0.5;
}

function floatbarShow() {
  const bar = FLOW.bar;
  if (!bar || !bar.dataset.floating || !FLOW.editor) return;
  ['bg', 'color'].forEach((key) => {
    const main = bar.querySelector(`.fbtn[data-cmd="${key === 'bg' ? 'highlight' : 'textColor'}"]`);
    if (!main) return;
    const value = floatbarStored(key);
    main.style.setProperty('--swatch', value);
    const runs = floatbarText(key);
    main.classList.toggle('on', runs.length > 0 && runs.every((item) => item === value.toLowerCase()));
  });
  const seg = bar.querySelector('.fseg');
  if (seg) {
    const on = seg.querySelector('.fbtn.on');
    seg.classList.toggle('has-on', Boolean(on));
    if (on) seg.style.setProperty('--glide', `${on.offsetLeft}px`);
  }
}

function floatbarWidth(node) {
  const style = getComputedStyle(node);
  const margins = (parseFloat(style.marginLeft) || 0) + (parseFloat(style.marginRight) || 0);
  const moving = node.dataset.w && node.getAnimations().some((anim) => anim.playState === 'running' && anim.transitionProperty === 'max-width');
  if (node.classList.contains('folded') || moving) return parseFloat(node.dataset.w) || 0;
  const edges = (parseFloat(style.borderLeftWidth) || 0) + (parseFloat(style.borderRightWidth) || 0);
  const width = Math.max(node.offsetWidth, node.scrollWidth + edges);
  if (node.dataset.fold) {
    node.dataset.w = width + margins;
    node.style.setProperty('--w', `${width}px`);
  }
  return width + margins;
}

function floatbarFit(bar) {
  if (!bar || bar.hidden) return;
  bar.classList.remove('t1', 't2', 't3');
  const items = [...bar.children].filter((node) => !node.hidden);
  const style = getComputedStyle(bar);
  const room = (typeof ROOM !== 'undefined' && ROOM.wide && !document.documentElement.classList.contains('phone') ? ROOM.wide / (UI.size || 1) : parseFloat(style.maxWidth)) || Infinity;
  const gap = parseFloat(style.columnGap) || 0;
  const frame = (parseFloat(style.paddingLeft) || 0) + (parseFloat(style.paddingRight) || 0) + (parseFloat(style.borderLeftWidth) || 0) + (parseFloat(style.borderRightWidth) || 0);
  const sized = items.map((node) => ({ node, fold: floatbarRank(Number(node.dataset.fold) || 0), width: floatbarWidth(node) }));
  const top = Math.max(0, ...sized.map((item) => item.fold));
  const need = (level) => {
    const left = sized.filter((item) => !item.fold || item.fold > level);
    return frame + left.reduce((sum, item) => sum + item.width, 0) + gap * Math.max(0, left.length - 1);
  };
  let level = 0;
  while (level < top && need(level) > room - 1) level += 1;
  FLOATBAR.level = level;
  sized.forEach((item) => {
    if (!item.fold) return;
    const folded = item.fold <= level;
    item.node.classList.toggle('folded', folded);
    item.node.inert = folded;
  });
  floatbarShow();
  if (typeof flowFindPlace === 'function') flowFindPlace();
}

function floatbarKeys(event) {
  if (!(event.ctrlKey || event.metaKey) || !event.shiftKey || event.altKey || (event.code !== 'KeyH' && String(event.key).toLowerCase() !== 'h')) return;
  if (typeof FLOW === 'undefined' || !FLOW.editor || !FLOW.on || !FLOW.editor.isEditable) return;
  if (!FLOW.editor.view.dom.contains(event.target) && event.target !== document.body) return;
  event.preventDefault();
  event.stopPropagation();
  floatbarApply('bg');
}

function floatbarInit() {
  const baseToolbar = flowToolbar;
  flowToolbar = function () {
    const bar = baseToolbar.apply(this, arguments);
    floatbarBuild(bar);
    return bar;
  };
  if (typeof FLOW !== 'undefined' && FLOW.bar) floatbarBuild(FLOW.bar);
  const baseFitBar = flowFitBar;
  flowFitBar = function (bar) {
    if (!bar || !bar.dataset.floating) return baseFitBar.apply(this, arguments);
    cancelAnimationFrame(FLOATBAR.frame);
    clearTimeout(FLOATBAR.later);
    const wait = ROOM.growing - performance.now();
    if (wait > 0) FLOATBAR.later = setTimeout(() => flowFitBar(bar), wait);
    else FLOATBAR.frame = requestAnimationFrame(() => floatbarFit(bar));
  };
  const basePaint = flowPaintBar;
  flowPaintBar = function () {
    const out = basePaint.apply(this, arguments);
    floatbarShow();
    return out;
  };
  const baseFind = flowFindOpen;
  flowFindOpen = function () {
    const out = baseFind.apply(this, arguments);
    const input = document.querySelector('#ffind .ffind-in');
    if (input) input.placeholder = 'Find in document';
    return out;
  };
  window.addEventListener('resize', () => typeof FLOW !== 'undefined' && FLOW.bar && flowFitBar(FLOW.bar));
  document.addEventListener('keydown', floatbarKeys, true);
  if (typeof FLOW_SHORTCUTS !== 'undefined') {
    const writing = FLOW_SHORTCUTS.find(([title]) => title === 'Writing');
    if (writing && !writing[1].some(([keys]) => keys === 'Ctrl+Shift+H')) writing[1].splice(3, 0, ['Ctrl+Shift+H', 'Highlight']);
  }
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', floatbarInit);
else floatbarInit();
