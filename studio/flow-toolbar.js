const FLOW_STYLES = [
  { value: 'p', label: 'Text' },
  { value: 'h1', label: 'Heading' },
  { value: 'h2', label: 'Subheading' },
  { value: 'h3', label: 'Small heading' },
  { value: 'quote', label: 'Quote' },
];

function flowPress(node, run) {
  node.addEventListener('mousedown', (event) => {
    if (event.button) return;
    event.preventDefault();
    run(event);
  });
  node.addEventListener('click', (event) => {
    if (event.detail || event.pointerType === 'mouse' || event.pointerType === 'pen' || event.pointerType === 'touch') return;
    event.preventDefault();
    run(event);
  });
  return node;
}

function flowToolbar() {
  const bar = h('div', { id: 'fbar', hidden: true });
  const btn = (name, title, run, extra = '') => {
    const b = h('button', { type: 'button', class: `fbtn round small square ${extra}`, html: icon(name, 17), title });
    b.addEventListener('mousedown', (event) => {
      event.preventDefault();
      run(b);
    });
    b.dataset.cmd = name;
    return b;
  };
  const sep = () => h('span', { class: 'fsep' });
  const style = h('button', { type: 'button', class: 'fpick style pill small', title: 'Text style' });
  style.addEventListener('mousedown', (event) => {
    event.preventDefault();
    const items = FLOW_STYLES.map((item) => ({ label: item.label, cls: `st-${item.value}`, on: flowBlockType() === item.value, run: () => flowSetBlock(item.value) }));
    const { $from } = FLOW.editor.state.selection;
    const top = $from.depth ? $from.node(1) : null;
    if (top && top.type.name === 'heading') items.push({ ...flowHeadingMore(style, flowHold($from.before(1))), icon: '' });
    flowMenu(style, items);
  });
  const size = numberBox({
    className: 'fpick size',
    title: 'Font size',
    choices: [{ value: '', label: 'Default' }, ...FLOW_SIZES],
    min: 4,
    max: 200,
    base: () => parseFloat(flowSizeNow()) || flowBaseSize(),
    onPick: (value) => flowSetFmt('size', value),
  });
  size.addEventListener('mousedown', () => flowPopClose());
  size.addEventListener('numbox-done', () => FLOW.editor && flowBack());
  const font = h('button', { type: 'button', class: 'fpick font pill small', title: 'Font' });
  font.addEventListener('mousedown', (event) => {
    event.preventDefault();
    flowFontMenu(font);
  });
  const chain = (fn) => () => fn(FLOW.editor.chain().focus()).run();
  const mark = (flag, fn) => () => (sheetHere() ? restyle({ flag }) : chain(fn)());
  const fx = h('button', { type: 'button', class: 'fbtn fx round small square', title: 'More text styles: colour, highlight, strikethrough, superscript', html: '<span class="fx-a">Aa</span><span class="fx-bar"></span>' });
  fx.dataset.cmd = 'fx';
  fx.addEventListener('mousedown', (event) => {
    event.preventDefault();
    flowFxMenu(fx);
  });
  const align = btn('alignLeft', 'Align', (b) => flowMenu(b, [
    ['left', 'alignLeft', 'Left', 'Ctrl+Shift+L'],
    ['center', 'alignCenter', 'Centre', 'Ctrl+Shift+E'],
    ['right', 'alignRight', 'Right', 'Ctrl+Shift+R'],
    ['justify', 'alignJustify', 'Justify', 'Ctrl+Shift+J'],
  ].map(([value, name, label, keys]) => ({ label, icon: name, hint: keys, on: flowCurrentAlign() === value, run: () => flowAlign(value) }))), 'align');
  const add = h('button', { type: 'button', class: 'fpick addmenu pill solid small', title: 'Insert', html: `${icon('plus', 16)}<span>Insert</span>` });
  add.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ' && event.key !== 'ArrowDown') return;
    event.preventDefault();
    flowAddMenu(add);
  });
  add.addEventListener('mousedown', (event) => {
    event.preventDefault();
    flowAddMenu(add);
  });
  const groups = [
    [btn('undo', 'Undo (Ctrl+Z)', () => flowUndo('undo')), btn('redo', 'Redo (Ctrl+Y)', () => flowUndo('redo'))],
    [style, font, size],
    [btn('bold', 'Bold (Ctrl+B)', mark('bold', (c) => c.toggleBold())), btn('italic', 'Italic (Ctrl+I)', mark('italic', (c) => c.toggleItalic())), btn('underline', 'Underline (Ctrl+U)', mark('underline', (c) => c.toggleUnderline())), fx],
    [align, btn('list', 'Bullets (Ctrl+Shift+8)', chain((c) => c.toggleBulletList())), btn('listOrdered', 'Numbers (Ctrl+Shift+7)', chain((c) => c.toggleOrderedList())), btn('link', 'Link', (b) => flowLinkPop(b))],
    [btn('image', 'Image', () => flowQuickInsert('Image'), 'quick'), btn('table', 'Table', () => flowQuickInsert('Table'), 'quick'), add],
  ];
  groups.forEach((group, index) => {
    if (index) bar.append(sep());
    bar.append(...group);
  });
  new ResizeObserver(() => flowFitBar(bar)).observe(bar);
  const scroll = $('#scroll');
  new ResizeObserver(() => {
    bar.style.setProperty('--scroll-w', `${scroll.offsetWidth - scroll.clientWidth}px`);
    flowRoom();
  }).observe(scroll);
  bar.append(h('span', { class: 'fgrow' }), btn('note', 'Comment (Ctrl+Alt+M)', flowNoteAdd), btn('search', 'Find and replace (Ctrl+F)', () => flowFindOpen(false)));
  return bar;
}

function flowFitBar(bar) {
  if (!bar || bar.hidden) return;
  bar.classList.remove('t1', 't2', 't3');
  for (const level of ['t1', 't2', 't3']) {
    if (bar.scrollWidth <= bar.clientWidth + 1) return;
    bar.classList.add(level);
  }
}

function flowAddMenu(anchor) {
  flowPopClose();
  const palette = $('#palette');
  if (!palette) return;
  if (!palette.hidden && !palette.classList.contains('leaving') && FLOW.paletteAnchor === anchor) {
    conceal(palette);
    return;
  }
  FLOW.paletteAnchor = anchor;
  flowPaletteActions();
  const search = palette.querySelector('.palette-search');
  if (search) {
    search.value = '';
    search.dispatchEvent(new Event('input'));
  }
  if (palette.hidden) reveal(palette);
  else palette.dispatchEvent(new Event('replace'));
  if (search) setTimeout(() => search.focus({ preventScroll: true }), 0);
}

function flowQuickInsert(label) {
  const found = TEMPLATES.find((item) => item.label === label);
  if (found) flowInsertTemplate(found);
}

function flowFxMenu(anchor) {
  flowPopClose();
  const editor = FLOW.editor;
  const box = h('div', { class: 'fmenu fxmenu' });
  const toggle = (name, label, active, run) => {
    const b = h('button', { type: 'button', class: `fx-toggle pill soft small${active ? ' on' : ''}`, html: `${icon(name, 16)}<span>${label}</span>` });
    flowPress(b, () => {
      run();
      flowPopClose();
      flowPaintBar();
    });
    return b;
  };
  const swatches = (key, list) => {
    const row = h('div', { class: 'fx-swatches' });
    const none = h('button', { type: 'button', class: 'swatch none', title: 'None' });
    flowPress(none, () => {
      flowPopClose();
      flowSetFmt(key, '');
      if (key === 'bg') flowSetFmt('highlight', '');
    });
    row.append(none);
    [...list, ...(typeof floatbarOwn === 'function' ? floatbarOwn(key) : [])].forEach((value) => {
      const swatch = h('button', { type: 'button', class: 'swatch', title: value });
      swatch.style.background = value;
      flowPress(swatch, () => {
        flowPopClose();
        flowSetFmt(key, value);
      });
      row.append(swatch);
    });
    return row;
  };
  box.append(
    h('div', { class: 'fx-row' },
      toggle('strike', 'Strike', editor.isActive('strike'), () => (sheetHere() ? restyle({ flag: 'strike' }) : editor.chain().focus().toggleStrike().run())),
      toggle('superscript', 'Super', editor.isActive('superscript'), () => (sheetHere() ? restyle({ flag: 'sup' }) : editor.chain().focus().unsetSubscript().toggleSuperscript().run())),
      toggle('subscript', 'Sub', editor.isActive('subscript'), () => (sheetHere() ? restyle({ flag: 'sub' }) : editor.chain().focus().unsetSuperscript().toggleSubscript().run()))),
    h('div', { class: 'fx-label', text: 'Colour' }),
    swatches('color', FLOW_COLORS),
    h('div', { class: 'fx-label', text: 'Highlight' }),
    swatches('bg', FLOW_MARKS),
    toggle('eraser', 'Clear formatting (Ctrl+\\)', false, flowClearFormat),
  );
  flowPlacePop(box, anchor);
}

function flowBaseSize() {
  return parseFloat(S.settings && S.settings['font-size']) || 11;
}

function flowBlockSize(block, pos) {
  if (!FLOW.sizes) FLOW.sizes = { whole: parseFloat(getComputedStyle(FLOW.editor.view.dom).fontSize), known: new Map() };
  const holder = FLOW.editor.state.doc.resolve(pos).parent;
  const kind = `${holder.type.name} ${block.type.name} ${block.attrs.level || ''}`;
  if (!FLOW.sizes.known.has(kind)) {
    const dom = FLOW.editor.view.nodeDOM(pos);
    const px = dom && dom.nodeType === 1 ? parseFloat(getComputedStyle(dom).fontSize) : 0;
    FLOW.sizes.known.set(kind, String(Math.round((px && FLOW.sizes.whole ? (px / FLOW.sizes.whole) * flowBaseSize() : flowBaseSize()) * 10) / 10));
  }
  return FLOW.sizes.known.get(kind);
}

function flowSizeNow() {
  if (sheetHere()) return (flowFmtAt().find((item) => item.key === 'size') || {}).value || String(Math.round((parseFloat(getComputedStyle(SHEET.active).fontSize) / FLOW_L) * 10) / 10);
  const { state } = FLOW.editor;
  const { $from, from, to, empty } = state.selection;
  const own = (marks) => {
    const mark = marks.find((item) => item.type.name === 'fmt');
    return mark ? (attrList(mark.attrs.attrs).find((item) => item.key === 'size') || {}).value : '';
  };
  if (empty) return own(state.storedMarks || $from.marks()) || ($from.parent.isTextblock ? flowBlockSize($from.parent, $from.before()) : String(flowBaseSize()));
  const sizes = new Set();
  let block = null;
  let at = 0;
  state.doc.nodesBetween(from, to, (node, pos) => {
    if (sizes.size > 1) return false;
    if (node.isTextblock) {
      block = node;
      at = pos;
    } else if (flowStyled(node) && block) sizes.add(own(node.marks) || flowBlockSize(block, at));
    return true;
  });
  return sizes.size > 1 ? '' : [...sizes][0] || String(flowBaseSize());
}

function flowPaintSoon() {
  if (FLOW.barQueued) return;
  FLOW.barQueued = true;
  requestAnimationFrame(() => {
    FLOW.barQueued = false;
    if (FLOW.editor && FLOW.bar) flowPaintBar();
  });
}

function flowPaintBar() {
  if (!FLOW.bar || !FLOW.editor) return;
  const editor = FLOW.editor;
  const cell = sheetHere();
  FLOW.bar.classList.toggle('in-cell', cell);
  const active = {
    bold: editor.isActive('bold'),
    italic: editor.isActive('italic'),
    underline: editor.isActive('underline'),
    strike: editor.isActive('strike'),
    superscript: editor.isActive('superscript'),
    subscript: editor.isActive('subscript'),
    list: editor.isActive('bulletList'),
    listOrdered: editor.isActive('orderedList'),
    quote: editor.isActive('blockquote'),
    link: editor.isActive('rlink'),
  };
  if (cell) sheetMarks().forEach((item) => item.flag && (active[item.flag] = true));
  const align = flowCurrentAlign();
  const alignName = { left: 'alignLeft', center: 'alignCenter', centre: 'alignCenter', right: 'alignRight', justify: 'alignJustify' }[align] || 'alignLeft';
  FLOW.bar.querySelectorAll('.fbtn').forEach((b) => {
    b.classList.toggle('on', Boolean(active[b.dataset.cmd]));
  });
  const alignBtn = FLOW.bar.querySelector('.fbtn.align');
  if (alignBtn && alignBtn.dataset.shown !== alignName) {
    alignBtn.dataset.shown = alignName;
    alignBtn.innerHTML = icon(alignName, 17);
  }
  const fxBtn = FLOW.bar.querySelector('.fbtn.fx');
  if (fxBtn) fxBtn.classList.toggle('on', Boolean(active.strike || active.superscript || active.subscript));
  const type = flowBlockType();
  const style = FLOW_STYLES.find((item) => item.value === type);
  const styleBtn = FLOW.bar.querySelector('.fpick.style');
  const styleName = style ? style.label : 'Text';
  if (styleBtn.dataset.shown !== styleName) {
    styleBtn.dataset.shown = styleName;
    styleBtn.innerHTML = `<span>${styleName}</span>${icon('chevron', 14)}`;
  }
  const fmt = flowFmtAt();
  const font = (fmt.find((item) => item.key === 'font') || {}).value;
  FLOW.bar.querySelector('.fpick.size').setValue(flowSizeNow());
  const fontBtn = FLOW.bar.querySelector('.fpick.font');
  const headFont = type[0] === 'h' && String((S.settings && S.settings['heading-font']) || '').split(',')[0].trim();
  const fontName = font || headFont || (S.settings && S.settings.font) || 'Cambria';
  if (fontBtn.dataset.shown !== fontName) {
    fontBtn.dataset.shown = fontName;
    fontBtn.innerHTML = `<span>${fontName}</span>${icon('chevron', 14)}`;
    fontBtn.firstChild.style.fontFamily = `"${fontName}"`;
  }
  const color = (fmt.find((item) => item.key === 'color') || {}).value;
  if (fxBtn) fxBtn.style.setProperty('--swatch', color || 'currentColor');
}

function flowMenu(anchor, items) {
  flowPopClose();
  const menu = h('div', { class: 'fmenu' });
  const rows = {};
  const iconic = items.some((item) => item.icon || 'check' in item);
  items.forEach((item, at) => {
    if (item.title) {
      menu.append(h('div', { class: 'frow-title', role: 'presentation', text: item.title }));
      return;
    }
    const lead = item.danger && at && !items[at - 1].danger && !items[at - 1].title;
    const row = h('button', { type: 'button', class: `frow${item.on ? ' on' : ''} ${item.cls || ''}${item.danger ? ' danger' : ''}${lead ? ' sep-top' : ''}` });
    if (item.icon) row.append(h('span', { class: 'frow-icon small', html: icon(item.icon, 16) }));
    else if (iconic && !('check' in item)) row.append(h('span', { class: 'frow-icon small', 'aria-hidden': 'true' }));
    if ('check' in item) {
      row.classList.add('checkable');
      row.classList.toggle('checked', Boolean(item.check));
      row.setAttribute('role', 'menuitemcheckbox');
      row.setAttribute('aria-checked', String(Boolean(item.check)));
      row.append(h('span', { class: 'frow-check', html: icon('check', 15) }));
    }
    const text = h('span', { class: 'frow-main', text: item.label });
    if (item.style) text.style.cssText = item.style;
    row.append(text);
    if (item.hint) row.append(h('span', { class: 'frow-hint', text: keyLabel(item.hint) }));
    if (item.next) row.append(h('span', { class: 'frow-next', html: icon('chevron', 14) }));
    let current = item;
    if (item.key) rows[item.key] = { row, set: (next) => { current = next; } };
    row.addEventListener('mousedown', (event) => {
      event.preventDefault();
      if (!current.keep) {
        flowPopClose();
        current.run();
        return;
      }
      current.run();
      (current.refresh ? current.refresh() : []).forEach((next) => {
        const slot = rows[next.key];
        if (!slot) return;
        slot.set(next);
        slot.row.classList.toggle('checked', Boolean(next.check));
        slot.row.setAttribute('aria-checked', String(Boolean(next.check)));
      });
    });
    menu.append(row);
  });
  flowPlacePop(menu, anchor);
}

function flowFloor(gap = 6) {
  let floor = window.innerHeight - Math.max(8, gap);
  ['statusbar', 'statusPill', 'dock'].forEach((id) => {
    const el = document.getElementById(id);
    if (!el || el.hidden || !el.getClientRects().length) return;
    const rect = el.getBoundingClientRect();
    if (rect.height && rect.top > window.innerHeight / 2) floor = Math.min(floor, rect.top - gap);
  });
  return floor;
}

function flowPlacePop(node, anchor) {
  if (typeof shellToggled === 'function' && shellToggled(anchor)) {
    FLOW.closedFrom = null;
    return;
  }
  document.body.append(node);
  node.style.animation = 'none';
  if (typeof menuFit === 'function') menuFit(node);
  const zoom = parseFloat(getComputedStyle(node).zoom) || 1;
  let rect = anchor.getBoundingClientRect();
  if (node.popFit) node.style.width = `${Math.max(250, rect.width) / zoom}px`;
  const box = node.getBoundingClientRect();
  const width = box.width;
  const bar = document.getElementById('fbar');
  const edge = bar && !bar.hidden && !(anchor instanceof Node && bar.contains(anchor)) ? bar.getBoundingClientRect() : null;
  const ceiling = edge && edge.top < window.innerHeight / 2 ? edge.bottom + 6 : 8;
  const floor = document.documentElement.classList.contains('phone') ? Math.min(flowFloor(), box.top - 12) : flowFloor();
  if (anchor.caret && (rect.top < ceiling || rect.bottom > floor)) {
    const scroll = document.getElementById('scroll');
    const ratio = scroll.getBoundingClientRect().height / scroll.offsetHeight || 1;
    scroll.scrollTop += (rect.top - ceiling - (floor - ceiling) * 0.3) / ratio;
    rect = anchor.getBoundingClientRect();
  }
  const roomBelow = floor - rect.bottom - 6;
  const roomAbove = rect.top - 6 - ceiling;
  const inDoc = Boolean(anchor.caret || (anchor instanceof Node && FLOW.root && FLOW.root.contains(anchor)));
  let height = box.height;
  let up = height > roomBelow && height <= roomAbove;
  let top = null;
  if (height > roomBelow && height > roomAbove) {
    up = roomAbove > roomBelow;
    if (inDoc && (height <= floor - ceiling || node.popTall)) {
      if (height > floor - ceiling) {
        height = floor - ceiling;
        node.style.maxHeight = `${height / zoom}px`;
        node.style.overflowY = 'auto';
      }
      top = Math.min(floor - height, Math.max(ceiling, up ? rect.top - 6 - height : rect.bottom + 6));
    } else {
      height = Math.max(roomAbove, roomBelow);
      node.style.maxHeight = `${height / zoom}px`;
      node.style.overflowY = 'auto';
      const fit = typeof menuFit === 'function' ? menuFit(node, height / zoom) : null;
      if (fit) height = fit * zoom;
    }
  }
  const covers = top !== null && top < rect.bottom && top + height > rect.top;
  const aside = covers ? [rect.right + 8, rect.left - width - 8].find((x) => x >= 8 && x + width <= window.innerWidth - 8) : undefined;
  if (aside !== undefined) top = Math.min(floor - height, Math.max(ceiling, rect.top - 24));
  const left = aside === undefined ? Math.max(8, Math.min(window.innerWidth - width - 8, rect.left)) : aside;
  node.style.left = `${left / zoom}px`;
  node.style.top = `${(top === null ? (up ? rect.top - 6 - height : rect.bottom + 6) : top) / zoom}px`;
  node.style.animation = '';
  node.classList.toggle('up', up);
  FLOW.pop = node;
  FLOW.popAnchor = anchor;
  FLOW.popFrom = typeof shellPressed === 'function' ? shellPressed() : null;
  FLOW.popFollow = inDoc ? { node, anchor, up, height, zoom, aside: aside !== undefined } : null;
  anchor.classList && anchor.classList.add('popped');
  popState(anchor, true);
  reveal(node);
  if (typeof menuMotion === 'function') menuMotion(node);
  menuGrow(node, anchor, MENU_ROWS, !node.classList.contains('fpalette'));
  setTimeout(() => document.addEventListener('mousedown', flowPopOutside, true), 0);
}

function flowPopFollow() {
  const follow = FLOW.popFollow;
  if (!follow || FLOW.pop !== follow.node) return;
  const rect = follow.anchor.getBoundingClientRect();
  const bar = document.getElementById('fbar');
  const ceiling = bar && !bar.hidden && bar.getClientRects().length ? bar.getBoundingClientRect().bottom + 6 : 8;
  const want = follow.aside ? rect.top - 24 : follow.up ? rect.top - 6 - follow.height : rect.bottom + 6;
  const top = Math.min(flowFloor() - follow.height, Math.max(ceiling, want));
  follow.node.style.top = `${top / follow.zoom}px`;
}

function flowPopRise(node, anchor) {
  const zoom = parseFloat(getComputedStyle(node).zoom) || 1;
  const follow = FLOW.popFollow;
  if (follow && follow.node === node) {
    follow.height = node.offsetHeight * zoom;
    flowPopFollow();
  } else node.style.top = `${Math.max(8, anchor.getBoundingClientRect().top - 6 - node.offsetHeight * zoom) / zoom}px`;
}

function flowPopOutside(event) {
  if (!FLOW.pop || FLOW.pop.contains(event.target)) return;
  if (openMenu && FLOW.pop.contains(openMenu.button) && openMenu.node.contains(event.target)) return;
  if (flowPopStays(event.target)) {
    event.preventDefault();
    event.stopPropagation();
    FLOW.closedFrom = null;
    return;
  }
  flowPopClose();
}

function flowPopStays(target) {
  const { pop, popAnchor } = FLOW;
  return pop.classList.contains('finput') && popAnchor instanceof Element && Boolean(FLOW.root) && FLOW.root.contains(popAnchor) && popAnchor.contains(target);
}

function flowPopClose() {
  const save = FLOW.popSave;
  FLOW.popSave = null;
  FLOW.popFollow = null;
  document.removeEventListener('mousedown', flowPopOutside, true);
  if (FLOW.popAnchor && FLOW.popAnchor.classList) FLOW.popAnchor.classList.remove('popped');
  popState(FLOW.popAnchor, false);
  FLOW.popAnchor = null;
  if (FLOW.pop) {
    const node = FLOW.pop;
    FLOW.pop = null;
    conceal(node, true);
  }
  if (save) save();
}

function flowFontMenu(anchor) {
  const fonts = ['Cambria', 'Calibri', 'Times New Roman', 'Arial', 'Georgia', 'Garamond', 'EB Garamond', 'Lora', 'Merriweather', 'Source Serif 4', 'Inter', 'Roboto', 'Open Sans', 'Lato', 'Montserrat', 'JetBrains Mono'];
  const now = (flowFmtAt().find((item) => item.key === 'font') || {}).value;
  flowMenu(anchor, [{ label: 'Document font', on: !now, run: () => flowSetFmt('font', '') }, ...fonts.map((name) => ({ label: name, on: now === name, style: `font-family:"${name}"`, run: () => flowSetFmt('font', name) }))]);
}

function flowColorMenu(anchor, key) {
  flowPopClose();
  const list = key === 'color' ? FLOW_COLORS : FLOW_MARKS;
  const box = h('div', { class: 'fmenu swatches' });
  const none = h('button', { type: 'button', class: 'swatch none', title: key === 'color' ? 'Default' : 'None' });
  flowPress(none, () => {
    flowPopClose();
    flowSetFmt(key, '');
    if (key === 'bg') flowSetFmt('highlight', '');
  });
  box.append(none);
  list.forEach((value) => {
    const swatch = h('button', { type: 'button', class: 'swatch', title: value });
    swatch.style.background = value;
    flowPress(swatch, () => {
      flowPopClose();
      flowSetFmt(key, value);
    });
    box.append(swatch);
  });
  flowPlacePop(box, anchor);
}

function flowInputPop(anchor, { value = '', placeholder = '', preview = null, onDone, onRemove = null, multiline = false, keep = false, away = (text) => Boolean(text.trim()), math = false, cite = null, citeEdit = null, caret = null, marks = false, onCancel = null, low = false }) {
  flowPopClose();
  const home = { path: S.path, editor: FLOW.editor };
  let start = value;
  let touched = false;
  let dropped = false;
  const changed = () => touched || input.value !== start;
  const box = h('div', { class: `fmenu finput${low ? ' low' : ''}` });
  box.popEscape = () => {
    dropped = !keep;
    flowPopClose();
  };
  box.popBack = onCancel;
  let input = h(multiline ? 'textarea' : 'input', { type: 'text', class: 'fpop-input', spellcheck: multiline ? 'true' : 'false', placeholder });
  input.value = value;
  const show = h('div', { class: 'fpop-preview' });
  const paint = () => {
    if (!preview) return;
    const html = preview(input.value);
    show.hidden = !html;
    show.innerHTML = html || '';
  };
  const done = () => {
    const text = input.value;
    FLOW.popSave = null;
    flowPopClose();
    onDone(text);
  };
  input.addEventListener('input', () => {
    touched = true;
    paint();
  });
  if (cite) {
    if (citeEdit) {
      input.citeEdit = citeEdit;
      input.dataset.place = 'note';
      citeDress(input);
    }
    input.addEventListener('input', (event) => {
      const at = input.selectionStart;
      if (event.data !== '@' || input.value[at - 1] !== '@' || (at > 1 && !/[\s([]/.test(input.value[at - 2]))) return;
      const text = input.value;
      FLOW.popSave = null;
      flowPopClose();
      cite(text, at);
    });
  }
  const keys = (event) => {
    event.stopPropagation();
    const mark = marks && (event.ctrlKey || event.metaKey) && !event.altKey && { i: '*', b: '**' }[event.key.toLowerCase()];
    if (mark) {
      event.preventDefault();
      flowNoteMark(input, mark);
      paint();
      return;
    }
    if (event.key === 'Enter' && (!multiline || !event.shiftKey)) {
      event.preventDefault();
      done();
    } else if (event.key === 'Escape') {
      event.preventDefault();
      box.popEscape();
      if (onCancel) onCancel();
      else flowBack();
    }
  };
  input.addEventListener('keydown', keys);
  const row = h('div', { class: 'fpop-row' }, input);
  const ok = h('button', { type: 'button', class: 'fpop-ok round solid', html: icon('check', 16), title: 'Done' });
  flowPress(ok, done);
  row.append(ok);
  if (onRemove) {
    const drop = h('button', { type: 'button', class: 'fpop-ok fpop-bin round danger', html: icon('trash', 15), title: 'Remove' });
    flowPress(drop, () => {
      FLOW.popSave = null;
      flowPopClose();
      onRemove();
    });
    row.append(drop);
  }
  box.append(row);
  if (preview) box.append(show);
  const shapes = math ? mathShapes() : null;
  if (shapes) box.prepend(shapes);
  flowPlacePop(box, anchor);
  if (FLOW.pop !== box) return;
  FLOW.popSave = () => {
    if (!dropped && FLOW.editor === home.editor && S.path === home.path && changed() && away(input.value)) onDone(input.value);
  };
  paint();
  const take = () => {
    input.focus();
    if (caret === null) input.select();
    else input.setSelectionRange(caret, caret);
  };
  take();
  setTimeout(() => box.isConnected && !box.contains(document.activeElement) && take(), 20);
  if (!math || typeof loadMathlive !== 'function') return;
  loadMathlive().then(() => {
    if (!box.isConnected) return;
    const field = document.createElement('math-field');
    field.className = 'mf-field mf-inline';
    field.setAttribute('aria-label', 'Equation');
    field.setAttribute('math-virtual-keyboard-policy', 'manual');
    field.value = mathStartTex([input.value]);
    const plain = input;
    Object.defineProperty(field, 'text', { get: () => mathKeep(field.value) });
    plain.replaceWith(field);
    input = { get value() { return field.text; }, focus: () => field.focus(), select: () => field.executeCommand('selectAll') };
    show.hidden = true;
    if (!touched) start = field.text;
    shapes.attach(field);
    field.addEventListener('keydown', keys);
    field.addEventListener('input', () => {
      touched = true;
      plain.value = field.text;
    });
    field.focus();
    field.executeCommand('moveToMathfieldEnd');
  }).catch(() => {});
}

function flowBack() {
  if (sheetHere()) sheetBack();
  else FLOW.editor.commands.focus();
}

function flowCaretAnchor() {
  if (sheetHere()) return sheetAnchor(sheetSpot());
  const pos = FLOW.editor.state.selection.from;
  const ghost = {
    caret: true,
    getBoundingClientRect: () => {
      const at = FLOW.editor.view.coordsAtPos(Math.min(pos, FLOW.editor.state.doc.content.size));
      return { left: at.left, right: at.right, top: at.top, bottom: at.bottom };
    },
  };
  return ghost;
}

function flowNoteMark(input, mark) {
  const { value } = input;
  let a = input.selectionStart;
  let b = input.selectionEnd;
  if (a === b) {
    while (a > 0 && /[^\s*]/.test(value[a - 1])) a -= 1;
    while (b < value.length && /[^\s*.,;:!?]/.test(value[b])) b += 1;
  }
  const size = mark.length;
  const inside = value.slice(a, b);
  const wrapped = value.slice(a - size, a) === mark && value.slice(b, b + size) === mark && (size === 2 || value[a - size - 1] !== '*');
  if (wrapped) {
    input.setRangeText(inside, a - size, b + size, 'select');
  } else if (inside.startsWith(mark) && inside.endsWith(mark) && inside.length > size * 2) {
    input.setRangeText(inside.slice(size, -size), a, b, 'select');
  } else if (a !== b) {
    input.setRangeText(`${mark}${inside}${mark}`, a, b, 'end');
    input.setSelectionRange(a + size, b + size);
  } else {
    input.setRangeText(`${mark}${mark}`, a, b, 'end');
    input.setSelectionRange(a + size, a + size);
  }
}

function flowNotePreview(text) {
  if (typeof inlineNodes !== 'function' || !mathRuns(text).some((run) => run.tex === undefined && /[*_]/.test(run.text))) return '';
  const box = document.createElement('div');
  box.append(inlineNodes(text));
  return box.innerHTML;
}

function flowNoteStart(from, to) {
  if (from !== to || from < 2) return from;
  const { doc } = FLOW.editor.state;
  const before = doc.textBetween(Math.max(0, from - 2), from, '\n', '\ufffc');
  return /^[^\s\ufffc] $/.test(before) && doc.resolve(from - 1).parent === doc.resolve(from).parent ? from - 1 : from;
}

function flowNewChip(kind) {
  if (sheetHere()) return kind === 'math' ? sheetMath() : toast('Not in a table cell');
  const anchor = flowCaretAnchor();
  const note = kind === 'note';
  const to = note ? flowPickedEnd() : FLOW.editor.state.selection.to;
  const from = note ? flowNoteStart(to, to) : FLOW.editor.state.selection.from;
  const picked = typeof flowPrintSourceBetween === 'function' ? flowPrintSourceBetween(FLOW.editor.state.doc, from, to) : FLOW.editor.state.doc.textBetween(from, to, ' ');
  const held = flowHold(from, to);
  const put = (src, label) => held.from !== null && flowPutChip(held.from, held.to, kind, src, label);
  if (kind === 'math') {
    flowInputPop(anchor, {
      value: picked,
      placeholder: 'x^2 + sqrt(y)/2',
      keep: true,
      preview: (text) => (text.trim() ? mathHtml(text) : ''),
      math: true,
      onDone: (text) => {
        if (!text.trim()) return FLOW.editor.commands.focus();
        put(`$${text.trim()}$`, text.trim());
      },
    });
  } else if (kind === 'note') {
    flowInputPop(anchor, {
      value: picked.trim(),
      placeholder: 'Footnote',
      multiline: true,
      keep: true,
      marks: true,
      preview: flowNotePreview,
      cite: (text, at) => {
        const rest = `${text.slice(0, at - 1)}${text.slice(at)}`.trim();
        const { from: a, to: b } = held;
        if (a === null) return;
        FLOW.editor.view.dispatch(FLOW.editor.state.tr.replaceWith(a, b, flowChipLike({ kind: 'note', src: `^[${flowNoteText(rest)}]`, label: '†' }, a, b)));
        flowFieldCite(flowNoteHost(flowHold(a)), text, at);
      },
      citeEdit: (text, at, src) => {
        FLOW.popSave = null;
        const { from: a } = held;
        if (a === null) return;
        put(`^[${flowNoteText(text.trim())}]`, '†');
        flowFieldForm(flowNoteHost(flowHold(a)), text, at, src);
      },
      onDone: (text) => {
        if (!text.trim()) return FLOW.editor.commands.focus();
        put(`^[${flowNoteText(text.trim())}]`, '†');
      },
    });
  }
}

function flowBeside(from, to) {
  const { doc, schema, tr } = FLOW.editor.state;
  const block = doc.nodeAt(from);
  if (!block || !block.isBlock || from + block.nodeSize !== to) return [from, to];
  FLOW.editor.view.dispatch(tr.insert(to, schema.nodes.paragraph.create()));
  return [to + 1, to + 1];
}

function flowChipKeeps(marks) {
  return marks.filter((mark) => !['rlink', 'printed', 'code'].includes(mark.type.name));
}

function flowChipLike(attrs, from, to = from) {
  const { doc, schema, selection, storedMarks } = FLOW.editor.state;
  const marks = storedMarks && selection.empty && from === to ? storedMarks : doc.resolve(to > from ? from + 1 : from).marks();
  return schema.nodes.chip.create(attrs, null, flowChipKeeps(marks));
}

function flowPutChip(from, to, kind, src, label) {
  if (sheetHere()) return sheetPut(sheetSpot(), [sheetChip(kind, src, label)]);
  const [start, end] = flowBeside(from, to);
  const node = flowChipLike({ kind, src, label }, start, end);
  const tr = FLOW.editor.state.tr.replaceWith(start, end, node);
  FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, start + 1)));
  FLOW.editor.commands.focus();
}

function flowPutCite(from, to, key) {
  const parts = citeStart('body', key);
  const src = flowCiteSource(parts);
  if (sheetHere()) {
    sheetCite(src, flowCiteLabel(src, parts));
    return -1;
  }
  const [start, end] = flowBeside(from, to);
  const size = FLOW.editor.state.doc.content.size;
  const a = Math.max(1, Math.min(start, size - 1));
  const b = Math.max(a, Math.min(end, size - 1));
  const before = FLOW.editor.state.doc.textBetween(Math.max(0, a - 1), a, '\n', '\ufffc');
  let at = a;
  if (before && !/[\s(\[\n]/.test(before)) {
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText(' ', a, b));
    at = a + 1;
  } else if (b > a) FLOW.editor.view.dispatch(FLOW.editor.state.tr.delete(a, b));
  flowPutChip(at, at, 'cite', src, flowCiteLabel(src, parts));
  return flowCiteMergeAt(at);
}

function flowChipPop(dom, pos) {
  const node = FLOW.editor.state.doc.nodeAt(pos);
  if (!node) return;
  const { kind, src } = node.attrs;
  const held = flowHold(pos);
  const replace = (nextSrc, label) => {
    const { from } = held;
    if (from === null) return;
    const fresh = FLOW.editor.schema.nodes.chip.create({ kind, src: nextSrc, label }, null, node.marks);
    const tr = FLOW.editor.state.tr.replaceWith(from, from + 1, fresh);
    FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, from + 1)));
    FLOW.editor.commands.focus();
  };
  const remove = () => {
    if (held.from === null) return;
    const tr = FLOW.editor.state.tr.delete(held.from, held.from + 1);
    FLOW.editor.view.dispatch(tr);
    FLOW.editor.commands.focus();
  };
  if (kind === 'math') {
    const body = src.replace(/^\$+|\$+$/g, '');
    flowInputPop(dom, { value: body, math: true, preview: (text) => (text.trim() ? mathHtml(text) : ''), onDone: (text) => (text.trim() ? replace(`$${text.trim()}$`, text.trim()) : remove()), onRemove: remove });
  } else if (kind === 'note' && src.startsWith('[^')) {
    FLOW.editor.commands.focus();
  } else if (kind === 'note') {
    flowNoteOpen(held, flowNoteSaid(held));
  } else if (kind === 'cite') flowCiteCard(dom, pos);
  else if (kind === 'ref') flowRefPop(dom, { held, remove });
}

function flowPickList(anchor, items, { empty = '', onPick, onRemove = null, add = null, onCancel = null, focus = true, typed = false, start = 0, now = null, term: first = '' }) {
  flowPopClose();
  const box = h('div', { class: 'fmenu fpick-list' });
  const input = h('input', { type: 'text', class: 'fpop-input', placeholder: 'Search', spellcheck: 'false', autocomplete: 'off', 'aria-label': 'Search' });
  const list = h('div', { class: 'fpick-rows' });
  const plain = (text) => String(text || '').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  let shown = [];
  let index = Math.max(start, items.findIndex((item) => item === now));
  input.value = first;
  input.hidden = typed;
  const choose = (item) => {
    const text = input.value.trim();
    flowPopClose();
    if (!item) return;
    if (item === add) add.run(text);
    else onPick(item);
  };
  const draw = () => {
    const words = plain(input.value).split(/\s+/).filter(Boolean);
    shown = items.filter((item) => {
      const text = plain(item.words || `${item.label} ${item.hint || ''}`);
      return words.every((word) => text.includes(word));
    }).slice(0, 60);
    const none = !shown.length;
    if (add) shown.push(add);
    index = Math.min(index, Math.max(start, shown.length - 1));
    list.replaceChildren(...shown.map((item, i) => {
      const inside = item === add ? [h('span', { class: 'frow-icon', html: icon('plus', 16) }), h('span', { class: 'frow-main', text: item.label })] : item.face ? [item.face()] : [h('span', { class: 'frow-main', text: item.label }), h('span', { class: 'frow-hint', text: keyLabel(item.hint || '') })];
      const row = h('button', { type: 'button', tabindex: '-1', class: `frow${i === index ? ' kb' : ''}${item === add ? ' frow-add' : ''}${item.face ? ' frow-source' : ''}` }, ...inside);
      row.addEventListener('mousedown', (event) => {
        event.preventDefault();
        choose(item);
      });
      return row;
    }));
    if (none && (words.length || empty)) list.prepend(h('div', { class: 'fempty', text: items.length && words.length ? 'Nothing matches' : empty || 'Nothing matches' }));
    const on = list.querySelectorAll(':scope > .frow')[index] || null;
    if (FLOW.pop === box && box.classList.contains('up')) flowPopRise(box, anchor);
    if (on && list.scrollHeight > list.clientHeight) {
      const top = on.offsetTop - list.offsetTop;
      const room = Math.min(on.offsetHeight, 40);
      if (top - room < list.scrollTop) list.scrollTop = top - room;
      else if (top + on.offsetHeight + room > list.scrollTop + list.clientHeight) list.scrollTop = top + on.offsetHeight + room - list.clientHeight;
    }
    if (box.menuMove) box.menuMove(on);
  };
  input.addEventListener('input', () => {
    index = start;
    draw();
  });
  input.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'ArrowDown') {
      event.preventDefault();
      index = Math.min(shown.length - 1, index + 1);
      draw();
    } else if (event.key === 'ArrowUp') {
      event.preventDefault();
      index = Math.max(start, index - 1);
      draw();
    } else if (event.key === 'Enter') {
      event.preventDefault();
      choose(shown[index]);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      flowPopClose();
      if (onCancel) onCancel();
      else flowBack();
    }
  });
  box.append(input, list);
  if (onRemove) {
    const drop = h('button', { type: 'button', class: 'pill ghost small danger', text: 'Remove' });
    flowPress(drop, () => {
      flowPopClose();
      onRemove();
    });
    box.append(h('div', { class: 'fpop-foot' }, drop));
  }
  box.pickInput = input;
  box.pickAt = () => index;
  box.pickNone = () => !shown.length;
  box.popBack = onCancel;
  box.popFit = Boolean(anchor.closest && anchor.closest('#panel'));
  draw();
  flowPlacePop(box, anchor);
  if (index > start && FLOW.pop === box) draw();
  if (box.menuMove) box.menuMove(list.querySelectorAll(':scope > .frow')[index] || null);
  if (focus === 'now' && !typed) input.focus();
  if (focus && !typed) setTimeout(() => box.isConnected && document.activeElement !== input && input.focus(), 20);
}

function flowCitePop(anchor, existing = null) {
  const to = flowPickedEnd();
  const held = existing ? existing.held : flowHold(to, to);
  const put = (key) => {
    if (existing && existing.keep) {
      existing.keep(key);
      return;
    }
    const { from } = held;
    if (from === null) return;
    if (existing) FLOW.editor.view.dispatch(FLOW.editor.state.tr.delete(from, from + 1));
    flowCiteFlash(flowPutCite(from, from, key));
  };
  flowPickList(anchor, srcPickItems(), {
    add: {
      label: 'Add a new source',
      run: (term) => openSourceLookup({ author: citeAuthor(term), onInsert: put }),
    },
    onRemove: existing && !existing.keep ? existing.remove : null,
    onPick: (item) => put(item.key),
  });
}

function flowRefPop(anchor, existing = null) {
  const to = flowPickedEnd();
  const held = existing ? existing.held : flowHold(to, to);
  const about = (text) => inlinePlain(text).slice(0, 48);
  const items = Object.keys(S.labels || {}).map((key) => ({ key, label: S.labels[key], hint: about((S.refTitles || {})[key]) }));
  (S.unnamed || []).filter((item) => item.caption).forEach((item) => items.push({ key: '', float: item, label: item.label, hint: about(item.caption) }));
  const old = existing && FLOW.editor.state.doc.nodeAt(held.from);
  flowPickList(anchor, items, {
    empty: 'No figures or tables yet',
    now: old && items.find((item) => item.key && `@${item.key}` === old.attrs.src),
    onRemove: existing ? existing.remove : null,
    onPick: (item) => {
      if (item.float) {
        item.key = typeof flowNameFloat === 'function' ? flowNameFloat(item.float) || '' : '';
        if (!item.key) return;
      }
      const src = `@${item.key}`;
      const { from } = held;
      if (from === null) return;
      if (existing) {
        const tr = FLOW.editor.state.tr.replaceWith(from, from + 1, FLOW.editor.schema.nodes.chip.create({ kind: 'ref', src, label: item.label }, null, old.marks));
        if (src !== old.attrs.src) FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, from + 1)));
        FLOW.editor.commands.focus();
      } else flowPutChip(from, from, 'ref', src, item.label);
    },
  });
}

function flowCleanUrl(url) {
  const text = String(url || '').trim();
  if (!text) return '';
  if (/^[a-z][a-z0-9+.-]*:/i.test(text) || text.startsWith('#') || text.startsWith('/')) return text;
  if (/^[^\s@]+@[^\s@]+\.[a-z]{2,}$/i.test(text)) return `mailto:${text}`;
  return `https://${text.replace(/^\/+/, '')}`;
}

function flowLinkOpen(url) {
  api('/api/link', { url }).catch(() => window.open(url, '_blank', 'noopener'));
}

function flowLinkMenu(dom) {
  const editor = FLOW.editor;
  const url = dom.dataset.url || '';
  const cell = sheetHere();
  if (!cell) editor.chain().setTextSelection(editor.view.posAtDOM(dom, 0)).extendMarkRange('rlink').run();
  const shown = url.replace(/^https?:\/\//, '').replace(/^mailto:/, '');
  flowMenu(dom, [
    { label: `Open ${shown.length > 38 ? `${shown.slice(0, 36)}…` : shown}`, icon: 'link', run: () => flowLinkOpen(url) },
    { label: 'Edit link', icon: 'textIcon', run: () => flowLinkPop(dom) },
    { label: 'Remove link', icon: 'trash', danger: true, run: () => (cell ? sheetLink(dom).drop() : editor.chain().focus().extendMarkRange('rlink').unsetMark('rlink').run()) },
  ]);
}

function flowLinkPop(anchor) {
  const editor = FLOW.editor;
  const cell = sheetHere() ? sheetLink(anchor instanceof Element ? anchor.closest('.rlink') : null) : null;
  const now = cell ? cell.now : editor.getAttributes('rlink').url || '';
  const { from: first, to: last, empty } = editor.state.selection;
  const held = cell ? null : flowHold(first, last);
  flowInputPop(anchor, {
    value: now,
    placeholder: 'Paste or type a link',
    away: (url) => /[^\s.]\.[^\s.]{2}|^(mailto|tel|https?):\S/i.test(url.trim()),
    onRemove: now ? () => (cell ? cell.drop() : editor.chain().focus().extendMarkRange('rlink').unsetMark('rlink').run()) : null,
    onDone: (url) => {
      const clean = flowCleanUrl(url);
      if (!clean) return flowBack();
      if (cell) return cell.put(clean);
      const { from, to } = held;
      if (from === null) return;
      if (empty && !now) {
        const tr = editor.state.tr.insertText(clean, from, to);
        tr.addMark(from, from + clean.length, editor.schema.marks.rlink.create({ url: clean }));
        editor.view.dispatch(tr);
        editor.commands.focus();
        return;
      }
      editor.chain().focus().setTextSelection({ from, to }).extendMarkRange('rlink').setMark('rlink', { url: clean }).run();
    },
  });
}
