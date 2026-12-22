function flowFigureSelected() {
  const sel = FLOW.editor.state.selection;
  return sel instanceof TT.NodeSelection && sel.node.type.name === 'figureBlock';
}

function flowHandleMount() {
  if (FLOW.handle) return;
  const plus = h('button', { type: 'button', tabindex: '-1', class: 'fh-btn round small square', html: icon('plus', 16), title: 'Add below' });
  const grip = h('button', { type: 'button', tabindex: '-1', class: 'fh-btn fh-grip round small square', html: icon('grip', 16), title: 'Drag to move, click for options (Shift+F10)' });
  FLOW.handle = h('div', { class: 'flow-handle', contenteditable: 'false' }, plus, grip);
  FLOW.sheet.append(FLOW.handle);
  plus.addEventListener('mousedown', (event) => {
    event.preventDefault();
    if (FLOW.slash && FLOW.slash.plus) flowSlashClose();
    const pos = flowHandleAt();
    const node = pos == null ? null : FLOW.editor.state.doc.nodeAt(pos);
    if (!node) return;
    const after = pos + node.nodeSize;
    const empty = node.type.name === 'paragraph' && !node.content.size;
    let tr = FLOW.editor.state.tr;
    let at = pos + 1;
    if (!empty) {
      tr = tr.insert(after, FLOW.editor.schema.nodes.paragraph.create());
      at = after + 1;
    }
    tr = tr.insertText('/', at);
    tr = tr.setSelection(TT.TextSelection.create(tr.doc, at + 1));
    FLOW.editor.view.dispatch(tr);
    FLOW.editor.commands.focus();
    flowSlashCheck();
    if (FLOW.slash) FLOW.slash.plus = true;
  });
  grip.addEventListener('pointerdown', flowGripDown);
  grip.addEventListener('click', (event) => {
    event.preventDefault();
    if (performance.now() - (FLOW.blockDropped || 0) < 400) return;
    const pos = flowHandleAt();
    if (pos == null) return;
    flowBlockMenu(pos, grip);
  });
  FLOW.sheet.addEventListener('mousemove', (event) => {
    if (event.target.closest('.flow-handle, .note-rail')) return;
    FLOW.handle.classList.remove('typing');
    flowHandleTrack(event);
  });
  FLOW.sheet.addEventListener('mouseleave', () => FLOW.handle.classList.remove('on'));
  FLOW.root.addEventListener('keydown', (event) => {
    if ((event.key === 'F10' && event.shiftKey) || event.key === 'ContextMenu') {
      if (!FLOW.editor.view.dom.contains(event.target)) return;
      event.preventDefault();
      const { selection } = FLOW.editor.state;
      const pos = selection instanceof TT.NodeSelection && selection.$from.depth === 0 ? selection.from : selection.$from.depth ? selection.$from.before(1) : null;
      if (pos == null) return;
      const dom = FLOW.editor.view.nodeDOM(pos);
      flowBlockMenu(pos, dom && dom.getBoundingClientRect ? dom : flowCaretAnchor());
      return;
    }
    if (event.key.length === 1 || event.key === 'Backspace' || event.key === 'Enter' || event.key === 'Delete') FLOW.handle.classList.add('typing');
  }, true);
}

function flowHandleAt() {
  const pos = FLOW.handlePos;
  if (pos == null || !FLOW.editor) return null;
  const { doc } = FLOW.editor.state;
  if (pos < 0 || pos >= doc.content.size) return null;
  const $pos = doc.resolve(pos);
  return $pos.depth === 0 && doc.nodeAt(pos) ? pos : null;
}

function flowBlockMenu(pos, anchor) {
  const node = FLOW.editor.state.doc.nodeAt(pos);
  if (!node) return;
  const textLike = ['paragraph', 'heading', 'blockquote', 'bulletList', 'orderedList'].includes(node.type.name);
  const into = (value) => () => {
    FLOW.editor.chain().setTextSelection(pos + 1).run();
    if (value === 'bullet') FLOW.editor.chain().focus().toggleBulletList().run();
    else if (value === 'ordered') FLOW.editor.chain().focus().toggleOrderedList().run();
    else flowSetBlock(value);
  };
  const heading = node.type.name === 'heading';
  const items = [];
  const rare = [];
  if (textLike) {
    items.push(
      { label: 'Text', icon: 'paragraph', on: node.type.name === 'paragraph', run: into('p') },
      { label: 'Heading', icon: 'heading', cls: 'st-h1', on: node.type.name === 'heading' && node.attrs.level === 1, run: into('h1') },
      { label: 'Subheading', icon: 'heading', cls: 'st-h2', on: node.type.name === 'heading' && node.attrs.level === 2, run: into('h2') },
      { label: 'Small heading', icon: 'heading', cls: 'st-h3', on: node.type.name === 'heading' && node.attrs.level === 3, run: into('h3') },
    );
    (heading ? rare : items).push(
      { label: 'Bulleted list', icon: 'list', on: node.type.name === 'bulletList', run: into('bullet') },
      { label: 'Numbered list', icon: 'listOrdered', on: node.type.name === 'orderedList', run: into('ordered') },
      { label: 'Quote', icon: 'quote', cls: 'st-quote', on: node.type.name === 'blockquote', run: into('quote') },
    );
  }
  items.push(
    { label: 'Move up', icon: 'up', cls: textLike ? 'sep-top' : '', run: () => flowMoveNode(pos, -1) },
    { label: 'Move down', icon: 'down', run: () => flowMoveNode(pos, 1) },
    { label: 'Make a copy', icon: 'copy', run: () => flowDuplicate(pos) },
  );
  if (heading) items.push(flowHeadingMore(anchor, pos, rare));
  items.push({ label: 'Delete', icon: 'trash', danger: true, run: () => flowDelete(pos) });
  flowMenu(anchor, items);
}

function flowHeadingMore(anchor, pos, rest = []) {
  const run = () => setTimeout(() => {
    const node = FLOW.editor.state.doc.nodeAt(pos);
    if (!node || node.type.name !== 'heading') return;
    flowMenu(anchor, [...flowHeadingItems(pos, node), ...rest.map((item, index) => ({ ...item, cls: `${item.cls || ''}${index ? '' : ' sep-top'}` }))]);
  }, 0);
  return { label: 'More', icon: 'more', cls: 'sep-top', next: true, run };
}

function flowHandleTrack(event) {
  const doc = FLOW.editor.view.dom;
  const rect = doc.getBoundingClientRect();
  const spot = FLOW.editor.view.posAtCoords({ left: Math.max(rect.left + 4, Math.min(event.clientX, rect.right - 4)), top: event.clientY });
  if (!spot) return;
  const $pos = FLOW.editor.state.doc.resolve(spot.inside >= 0 ? spot.inside : spot.pos);
  const pos = $pos.depth ? $pos.before(1) : spot.inside >= 0 ? spot.inside : null;
  if (pos == null) return;
  const node = FLOW.editor.state.doc.nodeAt(pos);
  const dom = FLOW.editor.view.nodeDOM(pos);
  if (!node || !dom || !dom.getBoundingClientRect) return;
  FLOW.handlePos = pos;
  const box = dom.getBoundingClientRect();
  const sheet = FLOW.sheet.getBoundingClientRect();
  const zoom = flowZoom();
  const line = node.type.name === 'figureBlock' ? 18 : Math.min(box.height / zoom, parseFloat(getComputedStyle(dom).lineHeight) || 24);
  FLOW.handle.style.top = `${(box.top - sheet.top) / zoom + line / 2 - 13}px`;
  FLOW.handle.style.left = `${(box.left - sheet.left) / zoom - 58}px`;
  FLOW.handle.classList.add('on');
}

function flowSelectionChanged(force = false) {
  const sel = FLOW.editor.state.selection;
  flowPaintBar();
  const picked = flowSelectedWords();
  if (picked || FLOW.pickedWords) {
    FLOW.pickedWords = picked;
    updatePill();
  }
  if (sel instanceof TT.NodeSelection && sel.node.type.name === 'figureBlock') {
    let entry = FLOW.map.find((item) => item && item.uid === sel.node.attrs.uid);
    if (!entry) {
      flowCommit();
      entry = FLOW.map.find((item) => item && item.uid === sel.node.attrs.uid);
    }
    const wanted = force === true || FLOW.openNext;
    FLOW.openNext = false;
    if (!wanted && !(S.panel && S.panel.range && S.panel.range.uid)) return;
    if (entry && (!S.panel || S.panel.range.uid !== entry.uid)) {
      S.sel = null;
      openPanel(flowRangeFor(entry));
    }
    return;
  }
  if (S.panel && S.panel.range && S.panel.range.uid) closePanel();
}

function flowDomFor(uid) {
  if (!uid || !FLOW.editor) return null;
  let found = null;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (!found && node.attrs && node.attrs.uid === uid) found = FLOW.editor.view.nodeDOM(offset);
  });
  return found;
}

function flowMoveNode(pos, direction) {
  const { state } = FLOW.editor;
  const node = state.doc.nodeAt(pos);
  if (!node) return false;
  const $pos = state.doc.resolve(pos);
  const index = $pos.index(0);
  const target = index + direction;
  if (target < 0 || target >= state.doc.childCount) return false;
  const other = state.doc.child(target);
  let tr = state.tr.delete(pos, pos + node.nodeSize);
  const insertAt = direction < 0 ? pos - other.nodeSize : pos + other.nodeSize;
  tr = tr.insert(insertAt, node);
  if (node.type.name === 'figureBlock') tr = tr.setSelection(TT.NodeSelection.create(tr.doc, insertAt));
  else tr = tr.setSelection(TT.TextSelection.near(tr.doc.resolve(insertAt + 1)));
  FLOW.editor.view.dispatch(tr.scrollIntoView());
  return true;
}

function flowMoveCurrent(direction) {
  const { state } = FLOW.editor;
  const $from = state.selection.$from;
  const pos = state.selection instanceof TT.NodeSelection && $from.depth === 0 ? state.selection.from : $from.before(1);
  return flowMoveNode(pos, direction);
}

function flowDuplicate(pos) {
  const node = FLOW.editor.state.doc.nodeAt(pos);
  if (!node) return;
  const attrs = { ...node.attrs, uid: flowNextUid() };
  if (node.type.name === 'figureBlock') {
    const lines = String(node.attrs.src).split('\n');
    const end = lines.findIndex((line, index) => index > 0 && (line.trim() === '---' || line.trim() === ':::'));
    const at = lines.findIndex((line, index) => index > 0 && (end < 0 || index < end) && /^\s*id\s*:/i.test(line));
    if (at > 0) {
      const old = lines[at].replace(/^\s*id\s*:\s*/i, '').trim();
      const base = old.replace(/-\d+$/, '');
      const used = new Set(Object.keys(S.labels || {}).map((key) => key.split(':')[1]));
      FLOW.editor.state.doc.descendants((other) => {
        if (other.type.name !== 'figureBlock') return;
        const found = String(other.attrs.src).match(/^\s*id\s*:\s*(\S+)/im);
        if (found) used.add(found[1]);
      });
      let n = 2;
      while (used.has(`${base}-${n}`)) n += 1;
      lines[at] = `id: ${base}-${n}`;
      attrs.src = lines.join('\n');
    }
  }
  const copy = node.type.create(attrs, node.content, node.marks);
  const at = pos + node.nodeSize;
  const tr = FLOW.editor.state.tr.insert(at, copy);
  FLOW.editor.view.dispatch(tr.setSelection(TT.NodeSelection.create(tr.doc, at)).scrollIntoView());
}

function flowUsedIds() {
  const used = new Set();
  const source = String(S.source || '');
  for (const found of source.matchAll(/^\s*id\s*:\s*(\S+)/gim)) used.add(found[1]);
  for (const found of source.matchAll(/\{#([\w:-]+)/g)) used.add(found[1]);
  return used;
}

function flowFreshIds(src, used) {
  const fresh = (old) => {
    if (!used.has(old)) return old;
    const base = old.replace(/-\d+$/, '');
    let n = 2;
    while (used.has(`${base}-${n}`)) n += 1;
    used.add(`${base}-${n}`);
    return `${base}-${n}`;
  };
  return String(src)
    .replace(/^(\s*id\s*:\s*)(\S+)/gim, (whole, lead, old) => `${lead}${fresh(old)}`)
    .replace(/\{#([\w:-]+)/g, (whole, old) => `{#${fresh(old)}`);
}

function flowPastedIds(slice) {
  const used = flowUsedIds();
  let changed = false;
  const fix = (fragment) => {
    const nodes = [];
    fragment.forEach((node) => {
      if (node.type.name === 'figureBlock') {
        const src = String(node.attrs.src);
        const next = flowFreshIds(src, used);
        if (next !== src) {
          changed = true;
          nodes.push(node.type.create({ ...node.attrs, src: next, uid: flowNextUid() }, node.content, node.marks));
          return;
        }
      }
      nodes.push(node.content.size ? node.copy(fix(node.content)) : node);
    });
    return fragment.constructor.from(nodes);
  };
  const content = fix(slice.content);
  return changed ? new slice.constructor(content, slice.openStart, slice.openEnd) : slice;
}

function flowDelete(pos) {
  const node = FLOW.editor.state.doc.nodeAt(pos);
  if (!node) return;
  closePanel();
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.delete(pos, pos + node.nodeSize));
  FLOW.editor.commands.focus();
  toast('Deleted', false, [{ label: 'Undo', run: () => FLOW.editor.chain().focus().undo().run() }]);
}

function flowWithId(lines) {
  const head = (lines[0] || '').trim().match(FLOW_DIRECTIVE);
  if (!head) return lines;
  const name = head[1].toLowerCase();
  const schema = typeof schemaOf === 'function' ? schemaOf(name) : null;
  if (!schema || !schema.keys || !('id' in schema.keys)) return lines;
  const end = lines.findIndex((line, index) => index > 0 && (line.trim() === '---' || line.trim() === ':::'));
  if (schema.optional && !(end > 0 && lines[end].trim() === '---')) return lines;
  const options = lines.slice(1, end > 0 ? end : lines.length);
  if (options.some((line) => /^\s*id\s*:/i.test(line))) return lines;
  const caption = options.find((line) => /^\s*caption\s*:/i.test(line));
  if (!caption || /^\s*caption\s*:\s*(none|off|no)\s*$/i.test(caption)) return lines;
  const used = new Set(Object.keys(S.labels || {}).map((key) => key.split(':')[1]));
  const words = caption.replace(/^\s*caption\s*:\s*/i, '').toLowerCase().match(/[a-z0-9]+/g) || [];
  const stop = new Set(['figure', 'caption', 'table', 'chart', 'the', 'a', 'of', 'and', 'in', 'to']);
  let base = words.filter((word) => !stop.has(word)).slice(0, 2).join('-') || name;
  if (!/^[a-z]/.test(base)) base = `${name}-${base}`;
  let ident = base;
  let n = 2;
  while (used.has(ident) || new RegExp(`^\\s*id\\s*:\\s*${ident}\\s*$`, 'm').test(S.source)) {
    ident = `${base}-${n}`;
    n += 1;
  }
  return [lines[0], `id: ${ident}`, ...lines.slice(1)];
}

function flowHeadingItems(pos, node) {
  const tail = node.attrs.tail || '';
  const has = (flag) => new RegExp(`(^|[\\s{])${flag}(?=[\\s}])`).test(tail);
  const toggle = (flags, on) => () => {
    const drop = [flags].flat();
    const inner = tail.replace(/^\{|\}$/g, '').split(/\s+/).filter((part) => part && !drop.includes(part) && !(drop.includes('nonumber') && part === 'unnumbered'));
    if (on) inner.push(drop[0]);
    const next = inner.length ? `{${inner.join(' ')}}` : '';
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(pos, null, { ...node.attrs, tail: next }));
  };
  const numbered = !has('nonumber') && !has('unnumbered');
  const mode = String((S.settings || {})['contents-words'] || '').toLowerCase();
  const byDefault = mode === 'all' || (['sections', 'yes', 'on', 'true'].includes(mode) && node.attrs.level === 1);
  const counted = has('words') || (byDefault && !has('nowords'));
  const listed = !has('notoc');
  const after = String((S.settings || {})['heading-words'] || '').toLowerCase();
  const afterByDefault = after === 'all' || (['sections', 'yes', 'on', 'true'].includes(after) && node.attrs.level === 1);
  const shownAfter = has('showwords') || (afterByDefault && !has('hidewords'));
  const shortName = ((tail.match(/\btoc="([^"]*)"/) || [])[1] || '').trim();
  const breaks = node.attrs.level === 1 && !/^(no|off|false)$/i.test(String((S.settings || {})['section-breaks'] || 'yes'));
  const ownPage = breaks ? !has('samepage') && !has('nobreak') : has('newpage') || has('pagebreak');
  const refresh = () => {
    const now = FLOW.editor.state.doc.nodeAt(pos);
    return now && now.type.name === 'heading' ? flowHeadingItems(pos, now) : [];
  };
  return [
    { key: 'newpage', label: 'Start on a new page', check: ownPage, keep: true, refresh, run: breaks ? toggle(['samepage', 'nobreak'], ownPage) : toggle(['newpage', 'pagebreak'], !ownPage) },
    { key: 'number', label: 'Numbered', check: numbered, keep: true, refresh, run: toggle('nonumber', numbered) },
    { key: 'toc', label: 'Show in contents', check: listed, keep: true, refresh, run: toggle('notoc', listed) },
    ...(node.attrs.level === 1 ? [{ key: 'count', label: 'Count its words', check: !has('nocount'), keep: true, refresh, run: toggle('nocount', !has('nocount')) }] : []),
    ...(node.attrs.level <= 2 && listed ? [{
      key: 'words',
      label: 'Word count in contents',
      check: counted,
      keep: true,
      refresh,
      run: () => {
        const inner = tail.replace(/^\{|\}$/g, '').split(/\s+/).filter((part) => part && part !== 'words' && part !== 'nowords');
        if (counted && byDefault) inner.push('nowords');
        if (!counted && !byDefault) inner.push('words');
        FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(pos, null, { ...node.attrs, tail: inner.length ? `{${inner.join(' ')}}` : '' }));
      },
    }] : []),
    ...(node.attrs.level <= 2 ? [{
      key: 'hwords',
      label: 'Word count after heading',
      check: shownAfter,
      keep: true,
      refresh,
      run: () => {
        const inner = tail.replace(/^\{|\}$/g, '').split(/\s+/).filter((part) => part && part !== 'showwords' && part !== 'hidewords');
        if (shownAfter && afterByDefault) inner.push('hidewords');
        if (!shownAfter && !afterByDefault) inner.push('showwords');
        FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(pos, null, { ...node.attrs, tail: inner.length ? `{${inner.join(' ')}}` : '' }));
      },
    }] : []),
    ...(node.attrs.level <= 2 && listed ? [{
      key: 'tocname',
      label: shortName ? `Name in contents: ${shortName.length > 24 ? `${shortName.slice(0, 24)}…` : shortName}` : 'Name in contents…',
      run: () => {
        const dom = FLOW.editor.view.nodeDOM(pos);
        flowInputPop(dom || flowCaretAnchor(), {
          value: shortName || (typeof flowPrintSourceBetween === 'function' ? flowPrintSourceBetween(FLOW.editor.state.doc, pos + 1, pos + node.nodeSize - 1) : node.textContent).trim(),
          placeholder: 'Text shown in the contents',
          onDone: (text) => {
            const now = FLOW.editor.state.doc.nodeAt(pos);
            if (!now || now.type.name !== 'heading') return;
            const clean = text.trim().replace(/"/g, '”');
            const rest = (now.attrs.tail || '').replace(/^\{|\}$/g, '').replace(/\s*\btoc="[^"]*"/g, '').trim();
            const keepIt = clean && clean !== now.textContent.trim();
            const inner = [rest, keepIt ? `toc="${clean}"` : ''].filter(Boolean).join(' ');
            FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(pos, null, { ...now.attrs, tail: inner ? `{${inner}}` : '' }));
            FLOW.editor.commands.focus();
          },
        });
      },
    }] : []),
  ];
}

function flowInsertBlocks(lines, kind) {
  const blocks = flowBlocks(flowWithId(lines), 0);
  if (!blocks.length) return;
  const doc = flowDocFrom(blocks);
  const nodes = [];
  doc.forEach((node) => nodes.push(node.type.name === 'figureBlock' ? node.type.create({ ...node.attrs, uid: flowNextUid() }) : node));
  const { state } = FLOW.editor;
  const $from = state.selection.$from;
  let at;
  let replace = null;
  let split = null;
  if (state.selection instanceof TT.NodeSelection && $from.depth === 0) at = state.selection.to;
  else {
    const top = $from.node(1);
    const start = $from.before(1);
    at = start + (top ? top.nodeSize : 0);
    if (top && top.type.name === 'paragraph' && !top.textContent.trim() && !top.childCount) replace = { from: start, to: start + top.nodeSize };
    else if (top && top.type.name === 'paragraph' && $from.depth === 1 && state.selection.empty) {
      if ($from.parentOffset === 0) at = start;
      else if ($from.parentOffset < top.content.size) split = $from.pos;
    }
  }
  let tr = state.tr;
  const listed = state.selection.empty && $from.depth > 1 ? flowListSplit(tr, new TT.Slice(TT.Fragment.from(nodes), 0, 0)) : null;
  if (listed) at = listed.from;
  else if (replace) {
    tr = tr.replaceWith(replace.from, replace.to, nodes);
    at = replace.from;
  } else if (split !== null) {
    tr = tr.split(split);
    at = split + 1;
    tr = tr.insert(at, nodes);
  } else tr = tr.insert(at, nodes);
  const first = nodes[0];
  const last = nodes[nodes.length - 1];
  const after = at + nodes.reduce((sum, node) => sum + node.nodeSize, 0);
  if (last.type.name === 'figureBlock' && after >= tr.doc.content.size) tr = tr.insert(after, state.schema.nodes.paragraph.create());
  if (first.type.name === 'figureBlock') {
    tr = tr.setSelection(TT.NodeSelection.create(tr.doc, at));
    FLOW.reveal = { uid: first.attrs.uid, until: Date.now() + 8000 };
    FLOW.fresh = Date.now() + 3000;
    FLOW.openNext = !['pagebreak', 'blank', 'spacer', 'contents', 'list-of-figures', 'list-of-tables', 'wc-start', 'wc-end'].includes(first.attrs.kind);
  } else {
    const textEnd = at + first.nodeSize - 1;
    tr = tr.setSelection(TT.TextSelection.create(tr.doc, at + 1, Math.max(at + 1, textEnd)));
  }
  FLOW.editor.view.dispatch(tr.scrollIntoView());
  FLOW.editor.commands.focus();
  flowGlow(at);
}

function flowGlow(pos) {
  requestAnimationFrame(() => {
    const dom = FLOW.editor.view.nodeDOM(pos);
    if (!dom || !dom.classList) return;
    dom.classList.add('flow-new');
    setTimeout(() => dom.classList.remove('flow-new'), 1200);
  });
}

function flowChartTable(rows) {
  const cells = (row) => row.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((cell) => cell.trim());
  const grid = rows.filter((row, index) => index !== 1).map(cells);
  const width = Math.max(...grid.map((row) => row.length));
  grid.forEach((row) => { while (row.length < width) row.push(''); });
  const marks = new Set(['<<', '>>', '^^']);
  const twoRows = grid.length > 2 && grid[1].some((cell) => cell === '^^') && grid[0].some((cell) => cell === '<<');
  const top = grid[0].map((cell, c) => {
    let k = c;
    while (k > 0 && grid[0][k] === '<<') k -= 1;
    return grid[0][k];
  });
  let header = top.map((name, c) => {
    if (!twoRows) return marks.has(name) ? '' : name;
    const sub = grid[1][c];
    if (!sub || marks.has(sub)) return name;
    return grid[0][c] === '<<' || (grid[0][c + 1] === '<<') ? `${name} ${sub}` : sub;
  });
  let body = grid.slice(twoRows ? 2 : 1).map((row) => row.map((cell) => (marks.has(cell) ? '' : cell)));
  const keep = header.map((_, c) => c === 0 || body.some((row) => row[c]));
  header = header.filter((_, c) => keep[c]);
  body = body.map((row) => row.filter((_, c) => keep[c]));
  const line = (row) => `| ${row.join(' | ')} |`;
  const clean = [line(header), `|${header.map(() => '--:').join('|')}|`, ...body.map(line)];
  return { clean, header, first: body.map((row) => row[0] || '') };
}

async function flowInsertTemplate(template) {
  conceal($('#palette'));
  flowSlashClose();
  if (template.action) return insertRun(template);
  if (template.upload) {
    const [file] = (await chooseFiles({ accept: 'image/*', title: 'Insert an image', action: 'Insert', bytes: true })) || [];
    if (!file) return;
    const path = await upload(file);
    if (path) flowInsertBlocks([':::figure', `src: ${path}`, 'width: 70%', ':::'], 'figure');
    return;
  }
  if (template.kind === 'bibliography') {
    const title = citationTitle(headerValue('citations') || S.settings.citations);
    flowInsertBlocks([`# ${title} {nonumber}`, '', ...template.lines], 'heading');
    return;
  }
  let lines = templateStarter(template);
  if (template.kind === 'chart') {
    const rows = flowTableAbove();
    if (rows) {
      const { clean, header, first } = flowChartTable(rows);
      const numeric = first.length && first.every((cell) => /^-?[\d.,]+$/.test(cell));
      const mean = header.slice(1).find((name) => /\b(mean|average)\b/i.test(name));
      const spread = header.slice(1).find((name) => /uncertaint|±|\bsd\b|standard deviation|error/i.test(name));
      const named = header.length === 2 && header[1] ? [`ylabel: ${header[1]}`] : mean ? [`y: ${mean}`, `ylabel: ${mean}`, ...(spread ? [`yerr: ${spread}`] : [])] : [];
      lines = [':::chart', `type: ${numeric ? 'line' : 'bar'}`, `x: ${header[0] || 'x'}`, `xlabel: ${header[0] || 'x'}`, ...named, '---', ...clean, ':::'];
      toast('Chart made from your table');
    }
  }
  if (template.kind === 'heading' || template.kind === 'para' || template.kind === 'list' || template.kind === 'quote') {
    flowInsertText(template.kind, lines);
    return;
  }
  flowInsertBlocks(lines, template.kind);
}

function flowTableAbove() {
  const { state } = FLOW.editor;
  const limit = state.selection.from;
  let found = null;
  let since = 0;
  state.doc.forEach((node, offset) => {
    if (offset >= limit) return;
    since += 1;
    if (node.type.name === 'heading') found = null;
    if (found && since > 3) found = null;
    if (node.type.name !== 'figureBlock' || !['table', 'pipetable'].includes(node.attrs.kind)) return;
    since = 0;
    const body = flowLines(node.attrs.src);
    const cut = body.indexOf('---');
    const rows = (cut >= 0 ? body.slice(cut + 1) : body).filter((line) => /^\s*\|.*\|\s*$/.test(line));
    if (rows.length >= 3 && /^\s*\|[\s:|-]+\|\s*$/.test(rows[1])) found = rows;
  });
  return found;
}

function flowInsertText(kind, lines) {
  const chain = FLOW.editor.chain().focus();
  const level = (lines[0] || '').match(/^(#{1,3})\s/);
  const { state } = FLOW.editor;
  const $from = state.selection.$from;
  const { nodes } = state.schema;
  const made = kind === 'heading' && level ? nodes.heading.create({ level: level[1].length }) : kind === 'quote' ? nodes.blockquote.create(null, nodes.paragraph.create()) : kind === 'para' ? nodes.paragraph.create() : null;
  const tr = state.tr;
  const listed = made && state.selection.empty && $from.depth > 1 ? flowListSplit(tr, new TT.Slice(TT.Fragment.from(made), 0, 0), true) : null;
  if (listed) {
    FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.near(tr.doc.resolve(listed.from + 1))).scrollIntoView());
    FLOW.editor.commands.focus();
    return;
  }
  const top = $from.depth ? $from.node(1) : null;
  const empty = top && top.type.name === 'paragraph' && !top.textContent.trim();
  if (!empty) {
    const end = $from.depth ? $from.after(1) : state.selection.to;
    chain.insertContentAt(end, { type: 'paragraph' }).setTextSelection(end + 1);
  }
  if (kind === 'heading' && level) chain.setNode('heading', { level: level[1].length });
  else if (kind === 'list') chain.toggleBulletList();
  else if (kind === 'quote') chain.toggleBlockquote();
  chain.run();
}

function flowWordLists(html) {
  if (!/mso-list|MsoListParagraph/i.test(html)) return html;
  const doc = new DOMParser().parseFromString(html.replace(/<!\[if !supportLists\]>|<!\[endif\]>/gi, ''), 'text/html');
  let stack = [];
  [...doc.body.querySelectorAll('p')].forEach((p) => {
    const style = p.getAttribute('style') || '';
    const item = /MsoListParagraph/i.test(p.className || '') || /mso-list:\s*l\d+\s+level\d+/i.test(style);
    if (!item) {
      stack = [];
      return;
    }
    const level = Math.max(1, Number((style.match(/level(\d+)/i) || [0, 1])[1]));
    const marker = [...p.querySelectorAll('span')].find((span) => /mso-list:\s*ignore/i.test(span.getAttribute('style') || ''));
    const mark = marker ? marker.textContent.replace(/\s+/g, ' ').trim() : '';
    if (marker) marker.remove();
    const ordered = /^[(\[]?([0-9]+|[ivxlcdm]+|[a-z])[.)\]]$/i.test(mark);
    const li = doc.createElement('li');
    const inner = doc.createElement('p');
    inner.append(...p.childNodes);
    li.append(inner);
    while (stack.length > level) stack.pop();
    let top = stack[stack.length - 1];
    if (stack.length === level && top && top.tagName !== (ordered ? 'OL' : 'UL')) {
      stack.pop();
      top = stack[stack.length - 1];
    }
    if (stack.length < level) {
      const list = doc.createElement(ordered ? 'ol' : 'ul');
      if (top && top.lastElementChild) top.lastElementChild.append(list);
      else p.before(list);
      stack.push(list);
      while (stack.length < level) {
        const deeper = doc.createElement(ordered ? 'ol' : 'ul');
        list.append(deeper);
        stack.push(deeper);
      }
      top = stack[stack.length - 1];
    }
    top.append(li);
    p.remove();
  });
  return doc.body.innerHTML;
}

function flowCellText(cell) {
  const copy = cell.cloneNode(true);
  copy.querySelectorAll('p, div, br, li, h1, h2, h3, h4, h5, h6, tr, blockquote, pre').forEach((el) => el.after(' '));
  return escapeText(copy.textContent.replace(/\s+/g, ' ').trim()).replace(/\|/g, '\\|');
}

function flowLayoutTable(table, width, height) {
  if (/^(presentation|none)$/i.test(table.getAttribute('role') || '')) return true;
  if (table.querySelector('h1, h2, h3, h4, h5, h6, blockquote, pre, hr, form, button, input')) return true;
  const data = table.querySelector('th, thead, caption, col, colgroup') || table.hasAttribute('summary') || table.hasAttribute('data-sheets-root') || table.closest('google-sheets-html-origin') || /\b(?:MsoTableGrid|GridTable|ListTable|PlainTable)/.test(table.className) || Number(table.getAttribute('border')) > 0;
  if (data) return false;
  if (width < 2 || height < 2 || (table.parentElement && table.parentElement.closest('table'))) return true;
  return [...table.querySelectorAll('td')].some((cell) => cell.querySelector('img, ul, ol') || cell.querySelectorAll('p, div').length > 1 || cell.textContent.trim().length > 240);
}

function flowPasteTables(html) {
  if (!/<table/i.test(html)) return html;
  const doc = new DOMParser().parseFromString(html, 'text/html');
  const tables = [...doc.body.querySelectorAll('table')].filter((table) => !table.querySelector('table'));
  let changed = false;
  tables.forEach((table) => {
    const grid = [];
    const rows = [...table.rows];
    rows.forEach((row, r) => {
      grid[r] = grid[r] || [];
      let c = 0;
      [...row.cells].forEach((cell) => {
        while (grid[r][c] !== undefined) c += 1;
        const text = flowCellText(cell);
        const tall = Math.min(Math.max(1, cell.rowSpan), rows.length - r);
        const wide = Math.max(1, cell.colSpan);
        for (let down = 0; down < tall; down += 1) {
          grid[r + down] = grid[r + down] || [];
          for (let across = 0; across < wide; across += 1) grid[r + down][c + across] = down ? '^^' : across ? '<<' : text;
        }
        c += wide;
      });
    });
    const width = Math.max(0, ...grid.map((line) => line.length));
    if (!grid.length || width * grid.length < 2 || flowLayoutTable(table, width, grid.length)) return;
    const lines = grid.map((line) => `| ${Array.from({ length: width }, (_, c) => line[c] || '').join(' | ')} |`);
    lines.splice(1, 0, `| ${Array(width).fill('---').join(' | ')} |`);
    const caption = table.caption ? escapeText(table.caption.textContent.replace(/\s+/g, ' ').trim()) : '';
    if (caption) lines.unshift(`Table: ${caption}`, '');
    const block = doc.createElement('div');
    block.setAttribute('data-fb', '');
    block.dataset.kind = 'pipetable';
    block.dataset.src = lines.join('\n');
    table.replaceWith(block);
    changed = true;
  });
  return changed ? doc.body.innerHTML : html;
}

function flowPasteCode(html) {
  if (!/<pre\b/i.test(html)) return html;
  const doc = new DOMParser().parseFromString(html, 'text/html');
  let changed = false;
  [...doc.body.querySelectorAll('pre')].filter((pre) => !pre.parentElement.closest('pre')).forEach((pre) => {
    pre.querySelectorAll('br').forEach((br) => br.replaceWith('\n'));
    const body = pre.textContent.replace(/\r\n?/g, '\n').replace(/^\n+|\s+$/g, '');
    if (!body.trim() || body.split('\n').some((line) => line.trim().startsWith('```'))) return;
    const named = [pre, ...pre.querySelectorAll('code')].map((el) => (el.className.match(/(?:^|\s)(?:language|lang)-([\w+#-]+)/) || [])[1]).find(Boolean) || '';
    const block = doc.createElement('div');
    block.setAttribute('data-fb', '');
    block.dataset.kind = 'fence';
    block.dataset.src = `\`\`\`${named}\n${body}\n\`\`\``;
    pre.replaceWith(block);
    changed = true;
  });
  return changed ? doc.body.innerHTML : html;
}

const FLOW_PASTE_DROP = 'script, style, noscript, template, button, nav, form, aside, input, select, textarea, iframe, svg, canvas, video, audio, object, embed, [role="navigation"], [role="button"], [role="banner"], [role="search"], [role="toolbar"], [role="menu"], [aria-hidden="true"], .mw-editsection, .noprint, sup.reference';
const FLOW_PASTE = { images: [] };

function flowPasteMd(node) {
  if (node.nodeType === 3) return node.textContent.replace(/\s+/g, ' ').replace(/([*_\\])/g, '\\$1');
  if (node.nodeType !== 1) return '';
  const inner = [...node.childNodes].map(flowPasteMd).join('');
  if (!inner.trim()) return node.tagName === 'BR' ? ' ' : inner;
  const style = (node.getAttribute('style') || '').toLowerCase();
  const tag = node.tagName;
  const bold = (tag === 'B' || tag === 'STRONG' || /font-weight:\s*(bold|[6-9]00)/.test(style)) && !/font-weight:\s*(normal|[1-4]00)/.test(style);
  const italic = tag === 'I' || tag === 'EM' || /font-style:\s*italic/.test(style);
  const lead = inner.match(/^\s*/)[0];
  const tail = inner.match(/\s*$/)[0];
  let body = inner.trim();
  if (italic) body = `*${body}*`;
  if (bold) body = `**${body}**`;
  return `${lead}${body}${tail}`;
}

function flowPasteDropEmpty(node, stop) {
  let at = node;
  while (at && at !== stop && at.parentElement && !at.textContent.trim() && !at.querySelector('img, [data-fb], .chip')) {
    const up = at.parentElement;
    at.remove();
    at = up;
  }
}

function flowPasteNotes(doc) {
  [...doc.querySelectorAll('a[href^="#cite_note"], a[href^="#cite-note"]')].forEach((link) => (link.closest('sup') || link).remove());
  const moved = [];
  [...doc.querySelectorAll('a[href^="#"]')].forEach((link) => {
    if (!link.isConnected) return;
    const id = decodeURIComponent(link.getAttribute('href').slice(1));
    const own = [link.id, link.getAttribute('name')].filter(Boolean);
    const style = link.getAttribute('style') || '';
    const word = /mso-(?:foot|end)note-id/i.test(style) || /^_(?:ftn|edn)\d+$/i.test(id);
    const marker = /^\s*\[?\s*(?:\d{1,3}|[ivx]{1,5}|[*†‡])\s*\]?\s*$/i.test(link.textContent) || (word && !link.textContent.trim());
    const named = /^(?:ftnt|fn|footnote|note|endnote|edn|ftn)[-_:]?\d+$/i.test(id);
    if (!word && !(marker && (named || link.closest('sup')))) return;
    const target = id ? doc.getElementById(id) || doc.querySelector(`[name="${CSS.escape(id)}"]`) : null;
    let body = '';
    if (target && target !== link && !link.contains(target)) {
      const box = target.closest('[style*="mso-element:footnote"], [style*="mso-element:endnote"]') || target.closest('li, p') || target.closest('div') || target;
      const copy = box.cloneNode(true);
      copy.querySelectorAll('a').forEach((back) => {
        const href = (back.getAttribute('href') || '').slice(1);
        if ((href && own.includes(decodeURIComponent(href))) || back.getAttribute('name') === id || back.id === id) back.remove();
      });
      body = flowPasteMd(copy).replace(/^\s*(?:\[\s*\d{1,3}\s*\]|\d{1,3}[.)]?)\s+/, '').replace(/\s+/g, ' ').trim();
      if (body) moved.push(box);
    }
    const host = link.closest('sup') && link.closest('sup').textContent.trim() === link.textContent.trim() ? link.closest('sup') : link;
    if (!body) {
      host.remove();
      return;
    }
    const chip = doc.createElement('span');
    chip.className = 'chip note';
    chip.dataset.src = `^[${typeof flowNoteText === 'function' ? flowNoteText(body) : body}]`;
    chip.textContent = '\u2020';
    const before = host.previousSibling;
    if (before && before.nodeType === 3) before.textContent = before.textContent.replace(/\s+$/, '');
    host.replaceWith(chip);
  });
  moved.forEach((box) => {
    if (!box.isConnected) return;
    const parent = box.parentElement;
    const rule = box.previousElementSibling;
    box.remove();
    if (rule && rule.tagName === 'HR') rule.remove();
    if (parent) flowPasteDropEmpty(parent, doc.body);
  });
  doc.querySelectorAll('[style*="mso-element:footnote-list"], [style*="mso-element:endnote-list"]').forEach((list) => {
    if (!list.textContent.trim()) list.remove();
  });
  [...doc.querySelectorAll('sup')].forEach((sup) => {
    if (/^\s*\[\s*(?:\d{1,3}|[a-z]|citation needed|note \d+)\s*\]\s*$/i.test(sup.textContent)) sup.remove();
  });
}

function flowPasteImageSrc(img) {
  const set = (img.getAttribute('srcset') || img.getAttribute('data-srcset') || '').split(',').map((part) => part.trim().split(/\s+/)).filter(([url]) => url);
  const widest = set.sort((a, b) => (parseFloat(b[1]) || 0) - (parseFloat(a[1]) || 0))[0];
  const src = img.getAttribute('src') || '';
  const lazy = img.getAttribute('data-src') || img.getAttribute('data-original') || '';
  const pick = [lazy, widest && widest[0], src].find((url) => url && !/^data:image\/gif/i.test(url) && /^(https?:|file:|data:image\/)/i.test(url)) || (/^\/\//.test(src) ? `https:${src}` : '');
  return pick;
}

function flowPasteImages(doc) {
  [...doc.querySelectorAll('img')].forEach((img) => {
    if (!img.isConnected) return;
    const url = flowPasteImageSrc(img);
    const wide = Number(img.getAttribute('width')) || 0;
    const high = Number(img.getAttribute('height')) || 0;
    const figure = img.closest('figure');
    const tiny = (wide && wide < 48) || (high && high < 48) || /(?:spacer|pixel|blank|1x1|tracking)\.(?:gif|png)/i.test(url) || img.closest('a[href]') && !figure && !img.closest('p, li, td');
    if (!url || tiny) {
      const parent = img.parentElement;
      img.remove();
      if (figure && !figure.querySelector('img')) figure.remove();
      else if (parent) flowPasteDropEmpty(parent, doc.body);
      return;
    }
    const caption = figure && figure.querySelector('figcaption') ? flowPasteMd(figure.querySelector('figcaption')).replace(/\s+/g, ' ').trim() : '';
    const token = `manicule-paste-${Date.now().toString(36)}-${FLOW_PASTE.images.length}`;
    FLOW_PASTE.images.push({ token, url });
    const block = doc.createElement('div');
    block.setAttribute('data-fb', '');
    block.dataset.kind = 'figure';
    block.dataset.src = [':::figure', `src: ${token}`, 'width: 70%', caption && `caption: ${caption}`, ':::'].filter(Boolean).join('\n');
    if (figure) {
      figure.replaceWith(block);
      return;
    }
    const home = img.closest('p, li, h1, h2, h3, h4, h5, h6, blockquote, td') || img;
    if (home === img || home.tagName === 'TD') img.replaceWith(block);
    else {
      home.after(block);
      img.remove();
      if (!home.textContent.trim() && !home.querySelector('img')) home.remove();
    }
  });
  doc.querySelectorAll('figcaption').forEach((caption) => {
    if (!caption.closest('figure') || !caption.closest('figure').querySelector('img, [data-fb]')) caption.remove();
  });
}

function flowPasteQuotes(doc) {
  if (typeof flowSmartText !== 'function') return;
  const walker = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT);
  let last = null;
  let prev = '';
  let node = walker.nextNode();
  while (node) {
    const block = node.parentElement && node.parentElement.closest('p, li, h1, h2, h3, h4, h5, h6, blockquote, td, th, div');
    if (block !== last) prev = '';
    last = block;
    if (!node.parentElement.closest('pre, code, kbd, samp, .chip, [data-fb]') && /['"]/.test(node.textContent)) node.textContent = flowSmartText(node.textContent, prev);
    prev = (prev + node.textContent).slice(-40);
    node = walker.nextNode();
  }
}

function flowPasteClean(html) {
  if (!html || /data-pm-slice/.test(html)) return html;
  const doc = new DOMParser().parseFromString(html.replace(/<!\[if !supportLists\]>|<!\[endif\]>/gi, ''), 'text/html');
  doc.querySelectorAll(FLOW_PASTE_DROP).forEach((node) => node.remove());
  doc.querySelectorAll('a > div, a > p').forEach((node) => node.closest('a').replaceWith(...node.closest('a').childNodes));
  flowPasteNotes(doc);
  flowPasteImages(doc);
  flowPasteQuotes(doc);
  return doc.body.innerHTML;
}

function flowPasteRich(view, event) {
  const data = event.clipboardData;
  if (!data || !data.types.includes('text/html') || data.types.includes('application/x-essay-block') || data.types.includes('application/x-essay-inline')) return false;
  const html = data.getData('text/html');
  if (!/<img\b/i.test(html) || /data-pm-slice/.test(html)) return false;
  FLOW_PASTE.images = [];
  let clean = flowPasteClean(html);
  const wanted = FLOW_PASTE.images;
  FLOW_PASTE.images = [];
  if (!wanted.length) return false;
  event.preventDefault();
  flowPasteRichFinish(clean, wanted);
  return true;
}

async function flowPasteRichFinish(html, wanted) {
  let clean = html;
  const saved = await Promise.all(wanted.map(async ({ token, url }) => {
    try {
      let reply;
      if (/^data:image\//i.test(url)) {
        const [head, body] = url.split(',');
        const ext = ((head.match(/image\/(\w+)/) || [])[1] || 'png').replace('jpeg', 'jpg').replace('svg+xml', 'svg');
        reply = await api('/api/upload', { name: `pasted.${ext}`, data: /;base64/i.test(head) ? body : btoa(unescape(encodeURIComponent(decodeURIComponent(body)))) });
      } else reply = await Promise.race([api('/api/upload_url', { url }), new Promise((resolve) => setTimeout(() => resolve({}), 15000))]);
      return { token, path: reply && !reply.error ? reply.path : '' };
    } catch (error) {
      return { token, path: '' };
    }
  }));
  const doc = new DOMParser().parseFromString(clean, 'text/html');
  doc.querySelectorAll('div[data-fb]').forEach((block) => {
    const hit = saved.find(({ token }) => block.dataset.src.includes(`src: ${token}`));
    if (!hit) return;
    if (hit.path) block.dataset.src = block.dataset.src.replace(`src: ${hit.token}`, `src: ${hit.path}`);
    else block.remove();
  });
  clean = doc.body.innerHTML;
  if (!FLOW.editor || FLOW.editor.isDestroyed) return true;
  FLOW.editor.view.pasteHTML(clean);
  return true;
}

function flowPlainHtml(text) {
  const esc = (value) => value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const bullet = /^\s*(?:[-*\u2022\u25aa\u2013])\s+/;
  const number = /^\s*\d+[.)]\s+/;
  return text.replace(/\r\n?/g, '\n').split(/\n\s*\n/).map((chunk) => {
    const lines = chunk.split('\n').filter((line) => line.trim());
    if (!lines.length) return '';
    if (lines.every((line) => bullet.test(line))) return `<ul>${lines.map((line) => `<li><p>${esc(line.replace(bullet, ''))}</p></li>`).join('')}</ul>`;
    if (lines.every((line) => number.test(line))) return `<ol>${lines.map((line) => `<li><p>${esc(line.replace(number, ''))}</p></li>`).join('')}</ol>`;
    const short = lines.length > 2 && lines.every((line) => line.trim().length < 40);
    if (short) return lines.map((line) => `<p>${esc(line.trim())}</p>`).join('');
    const paras = [];
    let current = '';
    lines.forEach((line) => {
      current = current ? `${current} ${line.trim()}` : line.trim();
      if (/[.!?:;"”)]$/.test(line.trim())) {
        paras.push(current);
        current = '';
      }
    });
    if (current) paras.push(current);
    return paras.map((text) => `<p>${esc(text)}</p>`).join('');
  }).join('');
}

function flowPastePlain(view, event) {
  const data = event.clipboardData;
  if (!data || data.types.includes('text/html') || data.types.includes('application/x-essay-block') || data.types.includes('application/x-essay-inline')) return false;
  const text = data.getData('text/plain');
  if (!text || !/\n/.test(text.trim())) return false;
  const { $from } = view.state.selection;
  if ($from.parent.type.spec.code || $from.parent.type.name === 'codeBlock') return false;
  event.preventDefault();
  view.pasteHTML(flowPlainHtml(flowSmartText(text)));
  return true;
}

function flowPasteFiles(event) {
  const files = [...((event.clipboardData && event.clipboardData.files) || [])].filter((file) => file.type.startsWith('image/'));
  if (!files.length) return false;
  const html = event.clipboardData.getData('text/html');
  if (html && (/<table/i.test(html) || new DOMParser().parseFromString(html, 'text/html').body.textContent.trim())) return false;
  event.preventDefault();
  flowInsertImages(files);
  return true;
}

function flowIsList(node) {
  return node.type.name === 'bulletList' || node.type.name === 'orderedList';
}

function flowListEdge(node, path, depth) {
  if (node.isTextblock) return node.content.size ? [node] : [];
  const kids = [];
  node.forEach((child, offset, index) => kids.push(...(index === path[depth] ? flowListEdge(child, path, depth + 1) : [child])));
  if (!kids.length) return [];
  if (node.type.name === 'listItem') {
    const lead = kids.findIndex((kid) => kid.type.name === 'paragraph');
    if (lead === 0) return [node.copy(TT.Fragment.from(kids))];
    return lead < 0 ? kids : [...kids.slice(0, lead), node.copy(TT.Fragment.from(kids.slice(lead)))];
  }
  if (!flowIsList(node)) return [node.copy(TT.Fragment.from(kids))];
  const out = [];
  let items = [];
  const flush = () => {
    if (items.length) out.push(node.copy(TT.Fragment.from(items)));
    items = [];
  };
  kids.forEach((kid) => {
    if (kid.type.name === 'listItem') items.push(kid);
    else if (kid.type === node.type) kid.forEach((item) => items.push(item));
    else {
      flush();
      out.push(kid);
    }
  });
  flush();
  return out;
}

function flowSliceInline(slice) {
  let node = slice.content.childCount === 1 ? slice.content.firstChild : null;
  for (let d = 1; node && d < slice.openStart && node.childCount === 1; d += 1) node = node.firstChild;
  return slice.openStart > 0 && !!node && node.isTextblock;
}

function flowListSplit(tr, slice, any = false) {
  const blocks = [];
  if (slice && !flowSliceInline(slice)) slice.content.forEach((node) => {
    if (node.type.name !== 'paragraph' && node.type.name !== 'listItem' && !flowIsList(node)) blocks.push(node);
  });
  if (!slice || !slice.content.size || (!blocks.length && !any)) return null;
  const $pos = tr.selection.$from;
  if (!$pos.parent.isTextblock) return null;
  let depth = 0;
  for (let d = $pos.depth - 1; d > 0; d -= 1) if (flowIsList($pos.node(d))) depth = d;
  if (!depth || !blocks.every((node) => $pos.node(depth - 1).type.contentMatch.matchType(node.type))) return null;
  const list = $pos.node(depth);
  const at = $pos.before(depth);
  const end = at + list.nodeSize;
  const cut = $pos.pos - at - 1;
  const path = [];
  for (let d = depth; d < $pos.depth; d += 1) path.push($pos.index(d));
  const head = flowListEdge(list.cut(0, cut), path, 0);
  const tail = flowListEdge(list.cut(cut), path.map(() => 0), 0);
  const last = [...head].reverse().find((node) => node.type === list.type);
  const next = tail.findIndex((node) => node.type === list.type);
  if (last && next >= 0 && list.type.name === 'orderedList') tail[next] = tail[next].type.create({ ...tail[next].attrs, start: (last.attrs.start || 1) + last.childCount }, tail[next].content, tail[next].marks);
  const mark = tr.steps.length;
  tr.replace(end, end, slice);
  if (tr.steps.length === mark) return null;
  const stop = tr.mapping.slice(mark).map(end, 1);
  const rest = tr.steps.length;
  if (tail.length) tr.insert(stop, TT.Fragment.from(tail));
  tr.replaceWith(at, end, TT.Fragment.from(head));
  const map = tr.mapping.slice(rest);
  return { from: map.map(end, 1), to: map.map(stop, -1) };
}

function flowPasteIntoList(view, slice) {
  const tr = view.state.tr;
  if (!tr.selection.empty) tr.deleteSelection();
  const spot = flowListSplit(tr, slice);
  if (!spot) return false;
  tr.setSelection(TT.Selection.near(tr.doc.resolve(spot.to), 1));
  view.dispatch(tr.scrollIntoView().setMeta('paste', true).setMeta('uiEvent', 'paste'));
  return true;
}

async function flowInsertImages(files) {
  const paths = await Promise.all(files.map((file) => upload(file).catch(() => null)));
  paths.filter(Boolean).forEach((path) => setTimeout(() => flowInsertBlocks([':::figure', `src: ${path}`, 'width: 70%', ':::'], 'figure'), 0));
}

function flowDropFiles(view, event) {
  const files = [...((event.dataTransfer && event.dataTransfer.files) || [])].filter((file) => file.type.startsWith('image/'));
  if (!files.length) return false;
  event.preventDefault();
  const spot = view.posAtCoords({ left: event.clientX, top: event.clientY });
  if (spot) FLOW.editor.commands.setTextSelection(spot.pos);
  flowInsertImages(files);
  return true;
}

function flowAlign(value) {
  const editor = FLOW.editor;
  const { state } = editor;
  const justified = !/^(no|off|false)$/i.test(String((S.settings || {}).justify || 'yes'));
  const base = justified ? 'justify' : 'left';
  let tr = state.tr;
  state.doc.nodesBetween(state.selection.from, state.selection.to, (node, pos) => {
    if (node.type.name !== 'paragraph') return true;
    const $pos = state.doc.resolve(pos);
    if ($pos.depth !== 0) return false;
    const opts = (node.attrs.opts || []).filter((line) => !line.toLowerCase().startsWith('align:'));
    if (value !== base) opts.unshift(`align: ${value}`);
    tr = tr.setNodeMarkup(pos, null, { ...node.attrs, opts: opts.length ? opts : null });
    return false;
  });
  if (tr.docChanged) editor.view.dispatch(tr);
  flowPaintBar();
  return true;
}

function flowCurrentAlign() {
  const { $from } = FLOW.editor.state.selection;
  const top = $from.depth ? $from.node(1) : null;
  const justified = !/^(no|off|false)$/i.test(String((S.settings || {}).justify || 'yes'));
  if (!top || top.type.name !== 'paragraph') return justified ? 'justify' : 'left';
  return flowOptValue(top.attrs.opts, 'align') || (justified ? 'justify' : 'left');
}

function flowFmtAt() {
  const { state } = FLOW.editor;
  const marks = state.selection.empty ? state.storedMarks || state.selection.$from.marks() : [];
  if (!state.selection.empty) {
    state.doc.nodesBetween(state.selection.from, state.selection.to, (node) => {
      if (node.isText) node.marks.forEach((mark) => marks.push(mark));
    });
  }
  const fmt = marks.find((mark) => mark.type.name === 'fmt');
  return fmt ? attrList(fmt.attrs.attrs) : [];
}

function flowSetFmt(key, value) {
  const editor = FLOW.editor;
  const { state } = editor;
  const type = state.schema.marks.fmt;
  const merge = (list) => {
    const kept = list.filter((item) => item.key !== key && item.flag !== key);
    if (value) kept.push(value === true ? { flag: key } : { key, value });
    return attrString(kept);
  };
  if (state.selection.empty) {
    const marks = state.storedMarks || state.selection.$from.marks();
    const old = marks.find((mark) => mark.type === type);
    const attrs = merge(old ? attrList(old.attrs.attrs) : []);
    let tr = state.tr;
    if (old) tr = tr.removeStoredMark(old);
    if (attrs) tr = tr.addStoredMark(type.create({ attrs }));
    editor.view.dispatch(tr);
    editor.commands.focus();
    return;
  }
  let tr = state.tr;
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
  editor.view.dispatch(tr);
  editor.commands.focus();
}

function flowClearFormat() {
  FLOW.editor.chain().focus().unsetAllMarks().run();
}

function flowBlockType() {
  const { $from } = FLOW.editor.state.selection;
  for (let depth = $from.depth; depth > 0; depth -= 1) {
    const node = $from.node(depth);
    if (node.type.name === 'heading') return `h${node.attrs.level}`;
    if (node.type.name === 'blockquote') return 'quote';
    if (node.type.name === 'bulletList') return 'bullet';
    if (node.type.name === 'orderedList') return 'ordered';
  }
  return 'p';
}

function flowSetBlock(value) {
  const chain = FLOW.editor.chain().focus();
  const now = flowBlockType();
  if (now === 'quote' && value !== 'quote') chain.toggleBlockquote();
  if (value === 'p') chain.setParagraph();
  else if (value === 'quote') {
    if (now !== 'quote') chain.setParagraph().toggleBlockquote();
  } else chain.setNode('heading', { level: Number(value.slice(1)) });
  chain.run();
}

function flowGripCalm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function flowGripDown(event) {
  if (event.button !== 0 || FLOW.blockDrag) return;
  const pos = flowHandleAt();
  const view = FLOW.editor && FLOW.editor.view;
  const node = pos == null || !view ? null : view.state.doc.nodeAt(pos);
  const dom = node && view.nodeDOM(pos);
  if (!node || !dom || !dom.getBoundingClientRect) return;
  event.preventDefault();
  const tip = document.getElementById('tip');
  if (tip && !tip.hidden) conceal(tip);
  liftCapture(event);
  FLOW.blockDrag = { pos, node, dom, x: event.clientX, y: event.clientY, live: false };
  window.addEventListener('pointermove', flowGripMove);
  window.addEventListener('pointerup', flowGripUp);
  window.addEventListener('pointercancel', flowGripCancel);
  window.addEventListener('keydown', flowGripKey, true);
}

function flowGripBlocks() {
  const view = FLOW.editor.view;
  const scroll = document.getElementById('scroll');
  const top = scroll ? scroll.scrollTop : 0;
  const blocks = [];
  view.state.doc.forEach((node, offset) => {
    const dom = view.nodeDOM(offset);
    if (!dom || !dom.getBoundingClientRect) return;
    const rect = dom.getBoundingClientRect();
    blocks.push({ node, offset, dom, top: rect.top + top, bottom: rect.bottom + top, shift: 0, anim: null });
  });
  return blocks;
}

function flowGripStart(drag) {
  const view = FLOW.editor.view;
  drag.live = true;
  drag.blocks = flowGripBlocks();
  drag.index = drag.blocks.findIndex((block) => block.offset === drag.pos);
  if (drag.index < 0) return false;
  const source = drag.blocks[drag.index];
  const next = drag.blocks[drag.index + 1];
  const rect = drag.dom.getBoundingClientRect();
  const sheet = FLOW.sheet.getBoundingClientRect();
  drag.zoom = rect.height / Math.max(1, drag.dom.offsetHeight) || 1;
  drag.gap = next && next.top > source.top ? next.top - source.top : rect.height;
  drag.grabY = drag.y - rect.top;
  drag.grabX = drag.x - rect.left;
  drag.left = (rect.left - sheet.left) / drag.zoom;
  drag.home = (rect.top - sheet.top) / drag.zoom;
  drag.at = { x: 0, y: drag.home, vx: 0, vy: 0 };
  drag.goal = { x: 0, y: drag.home };
  const ghost = h('div', { class: 'flow-doc flow-ghost', contenteditable: 'false', 'aria-hidden': 'true' });
  const copy = drag.dom.cloneNode(true);
  copy.removeAttribute('contenteditable');
  ghost.append(copy);
  ghost.style.width = `${rect.width / drag.zoom}px`;
  ghost.style.left = `${drag.left}px`;
  ghost.style.top = `${drag.home}px`;
  FLOW.sheet.append(ghost);
  drag.ghost = ghost;
  drag.dim = drag.dom.animate([{ opacity: 1 }, { opacity: 0.18 }], { duration: 160, easing: 'ease-out', fill: 'forwards' });
  view.dom.classList.add('flow-moving');
  document.body.classList.add('feel-dragging');
  FLOW.handle.classList.remove('on');
  drag.slot = drag.index;
  requestAnimationFrame(() => ghost.classList.add('up'));
  flowGripSpin(drag);
  return true;
}

function flowGripSlot(drag, docY) {
  const blocks = drag.blocks;
  let slot = blocks.length;
  for (let index = 0; index < blocks.length; index += 1) {
    if (index === drag.index) continue;
    const block = blocks[index];
    if (docY < (block.top + block.bottom) / 2) {
      slot = index;
      break;
    }
  }
  return slot;
}

function flowGripRoom(drag) {
  const calm = flowGripCalm();
  drag.blocks.forEach((block, index) => {
    if (index === drag.index) return;
    let shift = 0;
    if (index > drag.index && index < drag.slot) shift = -drag.gap;
    if (index < drag.index && index >= drag.slot) shift = drag.gap;
    if (shift === block.shift) return;
    const from = block.anim ? getComputedStyle(block.dom).transform : 'none';
    if (block.anim) block.anim.cancel();
    block.shift = shift;
    const to = `translateY(${shift / drag.zoom}px)`;
    block.anim = block.dom.animate([{ transform: from === 'none' ? 'translateY(0px)' : from }, { transform: to }], { duration: calm ? 1 : 260, easing: 'cubic-bezier(0.22, 1, 0.36, 1)', fill: 'forwards' });
  });
}

function flowGripSpin(drag) {
  let last = performance.now();
  const step = (now) => {
    if (FLOW.blockDrag !== drag && !drag.settling) return;
    const dt = Math.min(1 / 30, Math.max(0.001, (now - last) / 1000));
    last = now;
    const scroll = document.getElementById('scroll');
    if (scroll && drag.edge && !drag.settling) {
      scrollNudge(scroll, drag.edge * dt * 60);
      flowGripAim(drag);
    }
    const calm = flowGripCalm();
    const [k, z] = drag.settling ? [520, 0.8] : [1100, 0.9];
    const at = drag.at;
    if (calm) {
      at.x = drag.goal.x;
      at.y = drag.goal.y;
    } else springStep(at, drag.goal, k, z, dt);
    drag.ghost.style.transform = `translate(${at.x.toFixed(2)}px, ${(at.y - drag.home).toFixed(2)}px)`;
    const still = Math.abs(at.x - drag.goal.x) < 0.3 && Math.abs(at.y - drag.goal.y) < 0.3 && Math.abs(at.vx) + Math.abs(at.vy) < 6;
    if (drag.settling && still) return drag.done();
    requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function flowGripMove(event) {
  const drag = FLOW.blockDrag;
  if (!drag) return;
  if (!event.buttons) return flowGripCancel();
  if (!drag.live) {
    if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;
    if (!flowGripStart(drag)) return flowGripEnd();
  }
  drag.cx = event.clientX;
  drag.cy = event.clientY;
  flowGripAim(drag);
  const scroll = document.getElementById('scroll');
  if (scroll) {
    const box = scroll.getBoundingClientRect();
    const near = Math.min(event.clientY - box.top, box.bottom - event.clientY);
    drag.edge = near < 70 ? (event.clientY - box.top < 70 ? -1 : 1) * Math.round((70 - near) / 4) : 0;
  }
}

function flowGripAim(drag) {
  const scroll = document.getElementById('scroll');
  const sheet = FLOW.sheet.getBoundingClientRect();
  drag.goal.x = ((drag.cx - drag.x) / drag.zoom) * 0.18;
  drag.goal.y = (drag.cy - drag.grabY - sheet.top) / drag.zoom;
  const slot = flowGripSlot(drag, drag.cy + (scroll ? scroll.scrollTop : 0));
  if (slot === drag.slot) return;
  drag.slot = slot;
  flowGripRoom(drag);
}

function flowGripKey(event) {
  if (event.key !== 'Escape' || !FLOW.blockDrag) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  flowGripCancel();
}

function flowGripListeners() {
  window.removeEventListener('pointermove', flowGripMove);
  window.removeEventListener('pointerup', flowGripUp);
  window.removeEventListener('pointercancel', flowGripCancel);
  window.removeEventListener('keydown', flowGripKey, true);
}

function flowGripEnd() {
  flowGripListeners();
  FLOW.blockDrag = null;
}

function flowGripRelease(drag) {
  drag.blocks.forEach((block) => block.anim && block.anim.cancel());
  if (drag.dim) drag.dim.cancel();
  FLOW.editor.view.dom.classList.remove('flow-moving');
  document.body.classList.remove('feel-dragging');
}

function flowGripCancel() {
  const drag = FLOW.blockDrag;
  flowGripEnd();
  flowGripBack(drag);
}

function flowGripBack(drag) {
  if (!drag || !drag.live) return;
  FLOW.blockDropped = performance.now();
  drag.slot = drag.index;
  flowGripRoom(drag);
  drag.goal = { x: 0, y: drag.home };
  drag.ghost.classList.remove('up');
  drag.settling = true;
  drag.done = () => {
    drag.settling = false;
    drag.ghost.remove();
    flowGripRelease(drag);
  };
}

function flowGripUp() {
  const drag = FLOW.blockDrag;
  flowGripEnd();
  if (!drag || !drag.live) return;
  FLOW.blockDropped = performance.now();
  const { blocks, index, slot } = drag;
  if (slot === index || slot === index + 1) return flowGripBack(drag);
  const view = FLOW.editor.view;
  const scroll = document.getElementById('scroll');
  const top = scroll ? scroll.scrollTop : 0;
  const seen = new Map(blocks.map((block) => [block.dom, block.dom.getBoundingClientRect().top + top]));
  const ghostTop = drag.ghost.getBoundingClientRect().top;
  const ghostLeft = drag.ghost.getBoundingClientRect().left;
  flowGripRelease(drag);
  const source = blocks[index];
  const target = slot < blocks.length ? blocks[slot].offset : view.state.doc.content.size;
  let tr = view.state.tr.delete(source.offset, source.offset + source.node.nodeSize);
  const at = tr.mapping.map(target);
  tr = tr.insert(at, source.node);
  if (source.node.type.name === 'figureBlock') tr = tr.setSelection(TT.NodeSelection.create(tr.doc, at));
  else tr = tr.setSelection(TT.TextSelection.near(tr.doc.resolve(at + 1)));
  view.dispatch(tr);
  drag.ghost.remove();
  if (flowGripCalm()) return;
  const now = scroll ? scroll.scrollTop : 0;
  view.state.doc.forEach((node, offset) => {
    const dom = view.nodeDOM(offset);
    if (!dom || !dom.getBoundingClientRect) return;
    const rect = dom.getBoundingClientRect();
    if (offset === at) {
      const dx = (ghostLeft - rect.left) / drag.zoom;
      const dy = (ghostTop - rect.top) / drag.zoom;
      dom.animate(
        [
          { transform: `translate(${dx}px, ${dy}px) scale(1.02) rotate(-0.4deg)`, boxShadow: '0 18px 40px -14px rgb(0 0 0 / 0.35)', background: 'var(--sheet, #fff)' },
          { transform: 'translate(0px, 0px) scale(0.995)', boxShadow: '0 2px 6px -2px rgb(0 0 0 / 0.12)', background: 'var(--sheet, #fff)', offset: 0.7 },
          { transform: 'none', boxShadow: '0 0 0 rgb(0 0 0 / 0)', background: 'transparent' },
        ],
        { duration: 460, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' },
      );
      return;
    }
    const was = seen.get(dom);
    if (was == null) return;
    const dy = (was - (rect.top + now)) / drag.zoom;
    if (Math.abs(dy) < 0.5) return;
    dom.animate([{ transform: `translateY(${dy}px)` }, { transform: 'none' }], { duration: 340, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
  });
}
