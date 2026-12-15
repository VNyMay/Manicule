const FLOW_STYLES = [
  { value: 'p', label: 'Text' },
  { value: 'h1', label: 'Heading' },
  { value: 'h2', label: 'Sub-heading' },
  { value: 'h3', label: 'Sub-sub-heading' },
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
    if (top && top.type.name === 'heading') items.push(...flowHeadingItems($from.before(1), top));
    flowMenu(style, items);
  });
  const size = numberBox({
    className: 'fpick size',
    title: 'Font size',
    choices: [{ value: '', label: 'Default' }, ...FLOW_SIZES],
    min: 4,
    max: 200,
    base: () => parseFloat(S.settings && S.settings['font-size']) || 11,
    onPick: (value) => flowSetFmt('size', value),
  });
  size.addEventListener('mousedown', () => flowPopClose());
  size.addEventListener('numbox-done', () => FLOW.editor && FLOW.editor.commands.focus());
  const font = h('button', { type: 'button', class: 'fpick font pill small', title: 'Font' });
  font.addEventListener('mousedown', (event) => {
    event.preventDefault();
    flowFontMenu(font);
  });
  const chain = (fn) => () => fn(FLOW.editor.chain().focus()).run();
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
    [btn('undo', 'Undo (Ctrl+Z)', chain((c) => c.undo())), btn('redo', 'Redo (Ctrl+Y)', chain((c) => c.redo()))],
    [style, font, size],
    [btn('bold', 'Bold (Ctrl+B)', chain((c) => c.toggleBold())), btn('italic', 'Italic (Ctrl+I)', chain((c) => c.toggleItalic())), btn('underline', 'Underline (Ctrl+U)', chain((c) => c.toggleUnderline())), fx],
    [align, btn('list', 'Bullets (Ctrl+Shift+8)', chain((c) => c.toggleBulletList())), btn('listOrdered', 'Numbers (Ctrl+Shift+7)', chain((c) => c.toggleOrderedList())), btn('link', 'Link', (b) => flowLinkPop(b))],
    [btn('image', 'Image', () => flowQuickInsert('Image'), 'quick'), btn('table', 'Table', () => flowQuickInsert('Table'), 'quick'), add],
  ];
  groups.forEach((group, index) => {
    if (index) bar.append(sep());
    bar.append(...group);
  });
  new ResizeObserver(() => flowFitBar(bar)).observe(bar);
  bar.append(h('span', { class: 'fgrow' }), btn('note', 'Add a note (Ctrl+Alt+M)', flowNoteAdd), btn('search', 'Find and replace (Ctrl+F)', () => flowFindOpen(false)));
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
      toggle('strike', 'Strike', editor.isActive('strike'), () => editor.chain().focus().toggleStrike().run()),
      toggle('superscript', 'Super', editor.isActive('superscript'), () => editor.chain().focus().unsetSubscript().toggleSuperscript().run()),
      toggle('subscript', 'Sub', editor.isActive('subscript'), () => editor.chain().focus().unsetSuperscript().toggleSubscript().run())),
    h('div', { class: 'fx-label', text: 'Colour' }),
    swatches('color', FLOW_COLORS),
    h('div', { class: 'fx-label', text: 'Highlight' }),
    swatches('bg', FLOW_MARKS),
    toggle('eraser', 'Clear formatting', false, flowClearFormat),
  );
  flowPlacePop(box, anchor);
}

function flowPaintBar() {
  if (!FLOW.bar || !FLOW.editor) return;
  const editor = FLOW.editor;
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
  const size = (fmt.find((item) => item.key === 'size') || {}).value;
  const font = (fmt.find((item) => item.key === 'font') || {}).value;
  FLOW.bar.querySelector('.fpick.size').setValue(size || (S.settings && S.settings['font-size']) || '11');
  const fontBtn = FLOW.bar.querySelector('.fpick.font');
  const fontName = font || (S.settings && S.settings.font) || 'Cambria';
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
  const rect = anchor.getBoundingClientRect();
  const box = node.getBoundingClientRect();
  const width = box.width;
  const bar = document.getElementById('fbar');
  const ceiling = bar && !bar.hidden && !(anchor instanceof Node && bar.contains(anchor)) ? bar.getBoundingClientRect().bottom + 6 : 8;
  const floor = flowFloor();
  const roomBelow = floor - rect.bottom - 6;
  const roomAbove = rect.top - 6 - ceiling;
  const inDoc = Boolean(anchor.caret || (anchor instanceof Node && FLOW.root && FLOW.root.contains(anchor)));
  let height = box.height;
  let up = height > roomBelow && height <= roomAbove;
  let top = null;
  if (height > roomBelow && height > roomAbove) {
    up = roomAbove > roomBelow;
    if (inDoc && height <= floor - ceiling) {
      top = Math.min(floor - height, Math.max(ceiling, up ? rect.top - 6 - height : rect.bottom + 6));
    } else {
      height = Math.max(roomAbove, roomBelow);
      node.style.maxHeight = `${height / zoom}px`;
      node.style.overflowY = 'auto';
      const fit = typeof menuFit === 'function' ? menuFit(node, height / zoom) : null;
      if (fit) height = fit * zoom;
    }
  }
  const left = Math.max(8, Math.min(window.innerWidth - width - 8, rect.left));
  node.style.left = `${left / zoom}px`;
  node.style.top = `${(top === null ? (up ? rect.top - 6 - height : rect.bottom + 6) : top) / zoom}px`;
  node.style.animation = '';
  node.classList.toggle('up', up);
  FLOW.pop = node;
  FLOW.popAnchor = anchor;
  FLOW.popFollow = inDoc ? { node, anchor, up, height, zoom } : null;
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
  const top = Math.min(flowFloor() - follow.height, Math.max(ceiling, follow.up ? rect.top - 6 - follow.height : rect.bottom + 6));
  follow.node.style.top = `${top / follow.zoom}px`;
}

function flowPopOutside(event) {
  if (FLOW.pop && !FLOW.pop.contains(event.target)) flowPopClose();
}

function flowPopClose() {
  const save = FLOW.popSave;
  FLOW.popSave = null;
  FLOW.popFollow = null;
  if (typeof CSS !== 'undefined' && CSS.highlights) CSS.highlights.delete('flow-pick');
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

function flowInputPop(anchor, { value = '', placeholder = '', preview = null, onDone, onRemove = null, multiline = false, keep = false, math = false, cite = null, caret = null }) {
  flowPopClose();
  const box = h('div', { class: 'fmenu finput' });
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
  input.addEventListener('input', paint);
  if (cite) {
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
    if (event.key === 'Enter' && (!multiline || !event.shiftKey)) {
      event.preventDefault();
      done();
    } else if (event.key === 'Escape') {
      event.preventDefault();
      if (keep && input.value.trim() && input.value !== value) {
        done();
        return;
      }
      FLOW.popSave = null;
      flowPopClose();
      FLOW.editor.commands.focus();
    }
  };
  input.addEventListener('keydown', keys);
  const row = h('div', { class: 'fpop-row' }, input);
  const ok = h('button', { type: 'button', class: 'fpop-ok round solid', html: icon('check', 16), title: 'Done' });
  flowPress(ok, done);
  row.append(ok);
  if (onRemove) {
    const drop = h('button', { type: 'button', class: 'fpop-ok drop round danger', html: icon('trash', 15), title: 'Remove' });
    flowPress(drop, () => {
      flowPopClose();
      onRemove();
    });
    row.append(drop);
  }
  box.append(row);
  if (preview) box.append(show);
  flowPlacePop(box, anchor);
  if (keep) FLOW.popSave = () => {
    if (input.value.trim() && input.value !== value) onDone(input.value);
  };
  paint();
  if (caret !== null) {
    input.focus();
    input.setSelectionRange(caret, caret);
    setTimeout(() => box.isConnected && document.activeElement !== input && input.focus(), 20);
  } else {
    setTimeout(() => {
      input.focus();
      input.select();
    }, 20);
  }
  if (!math || typeof loadMathlive !== 'function') return;
  loadMathlive().then(() => {
    if (!box.isConnected) return;
    const field = document.createElement('math-field');
    field.className = 'mf-field mf-inline';
    field.setAttribute('math-virtual-keyboard-policy', 'manual');
    field.value = mathStartTex([input.value]);
    const plain = input;
    Object.defineProperty(field, 'text', { get: () => field.value.replace(/\\placeholder(?:\[[^\]]*\])?\{[^{}]*\}/g, '') });
    plain.replaceWith(field);
    input = { get value() { return field.text; }, focus: () => field.focus(), select: () => field.executeCommand('selectAll') };
    show.hidden = true;
    field.addEventListener('keydown', keys);
    field.addEventListener('input', () => {
      plain.value = field.text;
    });
    field.focus();
    field.executeCommand('moveToMathfieldEnd');
  }).catch(() => {});
}

function flowCaretAnchor() {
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

function flowNewChip(kind) {
  const anchor = flowCaretAnchor();
  const { from, to } = FLOW.editor.state.selection;
  const picked = FLOW.editor.state.doc.textBetween(from, to, ' ');
  if (kind === 'math') {
    flowInputPop(anchor, {
      value: picked,
      placeholder: 'x^2 + sqrt(y)/2',
      keep: true,
      preview: (text) => (text.trim() ? mathHtml(text) : ''),
      math: true,
      onDone: (text) => {
        if (!text.trim()) return FLOW.editor.commands.focus();
        flowPutChip(from, to, 'math', `$${text.trim()}$`, text.trim());
      },
    });
  } else if (kind === 'note') {
    flowInputPop(anchor, {
      value: picked,
      placeholder: 'Footnote',
      multiline: true,
      keep: true,
      cite: (text, at) => {
        const rest = `${text.slice(0, at - 1)}${text.slice(at)}`.trim();
        FLOW.editor.view.dispatch(FLOW.editor.state.tr.replaceWith(from, to, FLOW.editor.schema.nodes.chip.create({ kind: 'note', src: `^[${flowNoteText(rest)}]`, label: '†' })));
        flowNoteCite(from, text, at);
      },
      onDone: (text) => {
        if (!text.trim()) return FLOW.editor.commands.focus();
        flowPutChip(from, to, 'note', `^[${flowNoteText(text.trim())}]`, '†');
      },
    });
  }
}

function flowPutChip(from, to, kind, src, label) {
  const node = FLOW.editor.schema.nodes.chip.create({ kind, src, label });
  const tr = FLOW.editor.state.tr.replaceWith(from, to, node);
  FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, from + 1)));
  FLOW.editor.commands.focus();
}

function flowPutCite(from, to, key, label) {
  const size = FLOW.editor.state.doc.content.size;
  const a = Math.max(1, Math.min(from, size - 1));
  const b = Math.max(a, Math.min(to, size - 1));
  const before = FLOW.editor.state.doc.textBetween(Math.max(0, a - 1), a, '\n', '￼');
  let at = a;
  if (before && !/[\s(\[\n]/.test(before)) {
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText(' ', a, b));
    at = a + 1;
  } else if (b > a) FLOW.editor.view.dispatch(FLOW.editor.state.tr.delete(a, b));
  const parts = citeStart('body', key);
  const src = flowCiteSource(parts);
  flowPutChip(at, at, 'cite', src, flowCiteLabel(src, parts, citeFormOf(parts) === 'brackets' ? label : ''));
  return flowCiteMergeAt(at);
}

function flowChipPop(dom, pos) {
  const node = FLOW.editor.state.doc.nodeAt(pos);
  if (!node) return;
  const { kind, src } = node.attrs;
  const replace = (nextSrc, label) => {
    const fresh = FLOW.editor.schema.nodes.chip.create({ kind, src: nextSrc, label });
    const tr = FLOW.editor.state.tr.replaceWith(pos, pos + 1, fresh);
    FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, pos + 1)));
    FLOW.editor.commands.focus();
  };
  const remove = () => {
    const tr = FLOW.editor.state.tr.delete(pos, pos + 1);
    FLOW.editor.view.dispatch(tr);
    FLOW.editor.commands.focus();
  };
  if (kind === 'math') {
    const body = src.replace(/^\$+|\$+$/g, '');
    flowInputPop(dom, { value: body, math: true, preview: (text) => (text.trim() ? mathHtml(text) : ''), onDone: (text) => (text.trim() ? replace(`$${text.trim()}$`, text.trim()) : remove()), onRemove: remove });
  } else if (kind === 'note' && src.startsWith('[^')) {
    FLOW.editor.commands.focus();
  } else if (kind === 'note') {
    flowInputPop(dom, { value: src.slice(2, -1).replace(/\\\]/g, ']'), multiline: true, cite: (text, at) => flowNoteCite(pos, text, at), onDone: (text) => (text.trim() ? replace(`^[${flowNoteText(text.trim())}]`, '†') : remove()), onRemove: remove });
  } else if (kind === 'cite') flowCiteCard(dom, pos);
  else if (kind === 'ref') flowRefPop(dom, { pos, remove });
}

function flowPickList(anchor, items, { empty, onPick, onRemove = null, extra = null, onCancel = null, focus = true }) {
  flowPopClose();
  const box = h('div', { class: 'fmenu fpick-list' });
  const input = h('input', { type: 'text', class: 'fpop-input', placeholder: 'Search', spellcheck: 'false' });
  const list = h('div', { class: 'fpick-rows' });
  let shown = [];
  let index = 0;
  const draw = () => {
    const term = input.value.trim().toLowerCase();
    shown = items.filter((item) => !term || `${item.label} ${item.hint || ''}`.toLowerCase().includes(term)).slice(0, 60);
    index = Math.min(index, Math.max(0, shown.length - 1));
    list.replaceChildren(...shown.map((item, i) => {
      const row = h('button', { type: 'button', class: `frow${i === index ? ' on' : ''}` }, h('span', { class: 'frow-main', text: item.label }), h('span', { class: 'frow-hint', text: keyLabel(item.hint || '') }));
      row.addEventListener('mousedown', (event) => {
        event.preventDefault();
        flowPopClose();
        onPick(item);
      });
      return row;
    }));
    FLOW.pickTerm = input.value.trim();
    if (!shown.length) list.append(h('div', { class: 'fempty', text: items.length && term ? 'Nothing matches' : empty }));
    const on = list.children[index];
    if (on && on.classList.contains('frow') && list.scrollHeight > list.clientHeight) {
      const top = on.offsetTop - list.offsetTop;
      if (top < list.scrollTop) list.scrollTop = top;
      else if (top + on.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTop = top + on.offsetHeight - list.clientHeight;
    }
  };
  input.addEventListener('input', () => {
    index = 0;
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
      index = Math.max(0, index - 1);
      draw();
    } else if (event.key === 'Enter') {
      event.preventDefault();
      const item = shown[index];
      flowPopClose();
      if (item) onPick(item);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      flowPopClose();
      if (onCancel) onCancel();
      else FLOW.editor.commands.focus();
    }
  });
  box.append(input, list);
  if (extra || onRemove) {
    const foot = h('div', { class: 'fpop-foot' });
    if (extra) foot.append(extra);
    if (onRemove) {
      const drop = h('button', { type: 'button', class: 'pill ghost small danger', text: 'Remove' });
      flowPress(drop, () => {
        flowPopClose();
        onRemove();
      });
      foot.append(drop);
    }
    box.append(foot);
  }
  box.pickInput = input;
  flowPlacePop(box, anchor);
  draw();
  if (focus === 'now') input.focus();
  if (focus) setTimeout(() => box.isConnected && document.activeElement !== input && input.focus(), 20);
}

function flowCitePop(anchor, existing = null) {
  const { from, to } = FLOW.editor.state.selection;
  const entries = typeof srcEntries === 'function' ? srcEntries() : {};
  const items = Object.keys(S.sources || {}).map((key) => ({ key, label: String((S.sources[key] && (S.sources[key].label || S.sources[key].title)) || S.sources[key] || key).slice(0, 90), hint: inlinePlain(entries[key] && entries[key].title).slice(0, 48) }));
  let extra = null;
  if (typeof openSourceLookup === 'function') {
    extra = h('button', { type: 'button', class: 'pill ghost small', html: `${icon('plus', 14)}<span>Add source</span>` });
    flowPress(extra, () => {
      flowPopClose();
      FLOW.keep = existing ? { from: existing.pos, to: existing.pos + 1 } : { from, to };
      const typed = String(FLOW.pickTerm || '').trim();
      openSourceLookup({
        author: typed && !/\d/.test(typed) ? typed.replace(/^./, (first) => first.toUpperCase()) : '',
        onInsert: (key, info) => {
          flowPull();
          const spot = FLOW.keep || { from, to };
          FLOW.keep = null;
          const at = existing ? flowPutCite(spot.to, spot.to, key, (info && info.label) || `(${key})`) : flowPutCite(spot.from, spot.to, key, (info && info.label) || `(${key})`);
          flowCiteFresh(at);
        },
      });
    });
  }
  flowPickList(anchor, items, {
    empty: 'No sources yet',
    extra,
    onRemove: existing ? existing.remove : null,
    onPick: (item) => {
      if (existing && existing.keep) return existing.keep(item.key);
      const src = `[@${item.key}]`;
      if (existing) {
        const tr = FLOW.editor.state.tr.replaceWith(existing.pos, existing.pos + 1, FLOW.editor.schema.nodes.chip.create({ kind: 'cite', src, label: `(${item.key})` }));
        FLOW.editor.view.dispatch(tr);
        FLOW.editor.commands.focus();
      } else {
        const at = flowPutCite(from, to, item.key, `(${item.key})`);
        flowCiteFresh(at);
      }
    },
  });
}

function flowRefPop(anchor, existing = null) {
  const { from, to } = FLOW.editor.state.selection;
  const about = (text) => inlinePlain(text).slice(0, 48);
  const items = Object.keys(S.labels || {}).map((key) => ({ key, label: S.labels[key], hint: about((S.refTitles || {})[key]) }));
  (S.unnamed || []).filter((item) => item.caption).forEach((item) => items.push({ key: '', float: item, label: item.label, hint: about(item.caption) }));
  flowPickList(anchor, items, {
    empty: 'No figures or tables yet',
    onRemove: existing ? existing.remove : null,
    onPick: (item) => {
      if (item.float) {
        item.key = typeof flowNameFloat === 'function' ? flowNameFloat(item.float) || '' : '';
        if (!item.key) return;
      }
      const src = `@${item.key}`;
      if (existing) {
        const tr = FLOW.editor.state.tr.replaceWith(existing.pos, existing.pos + 1, FLOW.editor.schema.nodes.chip.create({ kind: 'ref', src, label: item.label }));
        FLOW.editor.view.dispatch(tr);
        FLOW.editor.commands.focus();
      } else flowPutChip(from, to, 'ref', src, item.label);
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

function flowLinkMenu(dom) {
  const editor = FLOW.editor;
  const url = dom.dataset.url || '';
  const pos = editor.view.posAtDOM(dom, 0);
  editor.chain().setTextSelection(pos).extendMarkRange('rlink').run();
  const shown = url.replace(/^https?:\/\//, '').replace(/^mailto:/, '');
  flowMenu(dom, [
    { label: `Open ${shown.length > 38 ? `${shown.slice(0, 36)}…` : shown}`, icon: 'link', run: () => api('/api/link', { url }).catch(() => window.open(url, '_blank', 'noopener')) },
    { label: 'Edit link', icon: 'textIcon', run: () => flowLinkPop(dom) },
    { label: 'Remove link', icon: 'trash', danger: true, run: () => editor.chain().focus().extendMarkRange('rlink').unsetMark('rlink').run() },
  ]);
}

function flowKeepPick(from, to) {
  if (typeof Highlight === 'undefined' || !CSS.highlights || from === to) return;
  try {
    const view = FLOW.editor.view;
    const start = view.domAtPos(from);
    const end = view.domAtPos(to);
    const range = document.createRange();
    range.setStart(start.node, start.offset);
    range.setEnd(end.node, end.offset);
    CSS.highlights.set('flow-pick', new Highlight(range));
  } catch (error) {
    CSS.highlights.delete('flow-pick');
  }
}

function flowLinkPop(anchor) {
  const editor = FLOW.editor;
  const now = editor.getAttributes('rlink').url || '';
  const { from, to, empty } = editor.state.selection;
  flowInputPop(anchor, {
    value: now,
    placeholder: 'Paste or type a link',
    onRemove: now ? () => editor.chain().focus().extendMarkRange('rlink').unsetMark('rlink').run() : null,
    onDone: (url) => {
      const clean = flowCleanUrl(url);
      if (!clean) return editor.commands.focus();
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
  flowKeepPick(from, to);
}
