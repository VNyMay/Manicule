function flowFigureSelected() {
  const sel = FLOW.editor.state.selection;
  return sel instanceof TT.NodeSelection && sel.node.type.name === 'figureBlock';
}

const FLOW_GRIP_BLOCK = 'Drag to move, click for options (Shift+F10)';
const FLOW_GRIP_SECTION = `Drag to move the section, click for options (${KEYS_APPLE ? 'Option' : 'Alt'}: heading only)`;

function flowGripTip(text) {
  if (FLOW.grip.getAttribute('aria-label') === text) return;
  FLOW.grip.removeAttribute('title');
  FLOW.grip.dataset.tip = text;
  FLOW.grip.setAttribute('aria-label', text);
}

function flowSeenTop() {
  const top = $('#scroll').getBoundingClientRect().top;
  return FLOW.bar && !FLOW.bar.hidden ? Math.max(top, FLOW.bar.getBoundingClientRect().bottom) : top;
}

function flowHandleMount() {
  if (FLOW.handle) return;
  const plus = h('button', { type: 'button', tabindex: '-1', class: 'fh-btn round small square', html: icon('plus', 16), title: 'Add below' });
  const grip = h('button', { type: 'button', tabindex: '-1', class: 'fh-btn fh-grip round small square', html: icon('grip', 16), title: FLOW_GRIP_BLOCK });
  FLOW.handle = h('div', { class: 'flow-handle', contenteditable: 'false' }, plus, grip);
  FLOW.grip = grip;
  FLOW.handle.addEventListener('mousedown', (event) => event.preventDefault());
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
    flowOneStep(() => FLOW.editor.view.dispatch(tr));
    FLOW.editor.commands.focus();
    flowSlashCheck();
    if (FLOW.slash) Object.assign(FLOW.slash, { plus: true, step: tr });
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
    if (FLOW.handle.classList.contains('typing')) FLOW.handle.classList.remove('typing');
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
  const held = flowHold(pos);
  const act = (run) => () => held.from !== null && run(held.from);
  const textLike = ['paragraph', 'heading', 'blockquote', 'bulletList', 'orderedList'].includes(node.type.name);
  const into = (value) => act((at) => {
    FLOW.editor.chain().setTextSelection(at + 1).run();
    if (value === 'bullet') FLOW.editor.chain().focus().toggleBulletList().run();
    else if (value === 'ordered') FLOW.editor.chain().focus().toggleOrderedList().run();
    else flowSetBlock(value);
  });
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
    { label: 'Move up', icon: 'up', cls: textLike ? 'sep-top' : '', run: act((at) => flowMoveHeld(at, -1)) },
    { label: 'Move down', icon: 'down', run: act((at) => flowMoveHeld(at, 1)) },
    { label: 'Make a copy', icon: 'copy', run: act(flowDuplicate) },
  );
  if (heading) items.push(flowHeadingMore(anchor, held, rare));
  items.push({ label: 'Delete', icon: 'trash', danger: true, run: act(flowDelete) });
  flowMenu(anchor, items);
}

function flowHeadingMore(anchor, held, rest = []) {
  const run = () => setTimeout(() => {
    const node = held.from === null ? null : FLOW.editor.state.doc.nodeAt(held.from);
    if (!node || node.type.name !== 'heading') return;
    flowMenu(anchor, [...flowHeadingItems(held.from, node), ...rest.map((item, index) => ({ ...item, cls: `${item.cls || ''}${index ? '' : ' sep-top'}` }))]);
  }, 0);
  return { label: 'More', icon: 'more', cls: 'sep-top', next: true, run };
}

function flowTopBlock(target) {
  const doc = FLOW.editor.view.dom;
  let node = target instanceof Node && target !== doc && doc.contains(target) ? target : null;
  while (node && node.parentNode !== doc) node = node.parentNode;
  return node && !node.classList.contains('pg-gap') ? node : null;
}

function flowBlockUnder(event) {
  const { view, state } = FLOW.editor;
  const seen = FLOW.handleSeen;
  const dom = flowTopBlock(event.target);
  if (seen && seen.doc === state.doc && seen.dom.isConnected) {
    if (dom === seen.dom) return seen.pos;
    const box = !dom && !view.dom.getElementsByClassName('wraps').length ? seen.dom.getBoundingClientRect() : null;
    if (box && event.clientY > box.top + 1 && event.clientY < box.bottom - 1) return seen.pos;
  }
  let at = dom ? view.posAtDOM(dom, 0) : null;
  if (at === null) {
    const rect = view.dom.getBoundingClientRect();
    const spot = view.posAtCoords({ left: Math.max(rect.left + 4, Math.min(event.clientX, rect.right - 4)), top: event.clientY });
    if (!spot) return null;
    at = spot.inside >= 0 ? spot.inside : spot.pos;
    if (spot.inside < 0 && !state.doc.resolve(at).depth) return null;
  }
  const $pos = state.doc.resolve(at);
  const pos = $pos.depth ? $pos.before(1) : at;
  const found = view.nodeDOM(pos);
  FLOW.handleSeen = found && found.nodeType === 1 ? { doc: state.doc, dom: found, pos } : null;
  return pos;
}

function flowHandleTrack(event) {
  const pos = flowBlockUnder(event);
  if (pos == null) return;
  const node = FLOW.editor.state.doc.nodeAt(pos);
  const dom = FLOW.editor.view.nodeDOM(pos);
  if (!node || !dom || !dom.getBoundingClientRect) return;
  FLOW.handlePos = pos;
  const box = dom.getBoundingClientRect();
  const sheet = FLOW.sheet.getBoundingClientRect();
  const zoom = flowZoom();
  const line = node.type.name === 'figureBlock' ? 18 : Math.min(box.height / zoom, parseFloat(getComputedStyle(dom).lineHeight) || 24);
  const seen = flowSeenTop();
  const top = box.top < seen && box.bottom > seen + 40 ? seen + 8 : box.top;
  FLOW.handle.style.top = `${(top - sheet.top) / zoom + line / 2 - 13}px`;
  FLOW.handle.style.left = `${(box.left - sheet.left) / zoom - 64}px`;
  if (!FLOW.handle.classList.contains('on')) FLOW.handle.classList.add('on');
  flowGripTip(flowHeadingHolds(pos) ? FLOW_GRIP_SECTION : FLOW_GRIP_BLOCK);
}

const FLOW_NO_PANEL = new Set(['pagebreak', 'blank']);

function flowPanelLater() {
  if (FLOW.panelLater) return;
  FLOW.panelLater = true;
  afterPress((key) => {
    FLOW.panelLater = false;
    if (FLOW.on && FLOW.editor) flowSelectionChanged(true);
    if (key && SHEET.take) SHEET.take();
  });
}

function flowSelectionChanged(force = false) {
  const sel = FLOW.editor.state.selection;
  flowPaintBar();
  const picked = flowSelectedWords();
  if (picked || FLOW.pickedWords) {
    FLOW.pickedWords = picked;
    updatePill();
  }
  if (FLOW.blockPress) return;
  if (sel instanceof TT.NodeSelection && sel.node.type.name === 'figureBlock' && !FLOW_NO_PANEL.has(sel.node.attrs.kind)) {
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
  const at = FLOW.editor ? flowSpotOf(uid) : null;
  return at === null ? null : FLOW.editor.view.nodeDOM(at);
}

function flowBump(dom, direction) {
  if (!dom || !dom.animate || motionCalm()) return;
  dom.animate([{ translate: '0 0' }, { translate: `0 ${direction * 4}px` }, { translate: '0 0' }], { duration: 220, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' });
}

function flowFindNode(doc, node) {
  let found = null;
  doc.forEach((other, offset) => {
    if (other === node && found === null) found = offset;
  });
  return found;
}

function flowNodeMoved(tr, pos) {
  const $pos = tr.before.resolve(pos);
  for (let depth = 1; depth <= $pos.depth; depth += 1) {
    let found = null;
    tr.doc.descendants((other, at) => {
      if (found === null && other === $pos.node(depth)) found = at;
      return found === null;
    });
    if (found !== null) return found - $pos.before(depth);
  }
  return null;
}

function flowFollowNode(tr, pos) {
  const { doc } = FLOW.editor.state;
  const node = tr.before.nodeAt(pos);
  if (!node) return null;
  const { pos: after, deleted } = tr.mapping.mapResult(pos, 1);
  if (doc.nodeAt(after) === node) return after;
  const found = flowFindNode(doc, node);
  if (found !== null) return found;
  const at = deleted ? tr.mapping.map(pos, -1) : after;
  const near = doc.nodeAt(at);
  return near && near.type === node.type && !doc.resolve(at).depth ? at : null;
}

const FLOW_HOLDS = 100;

const FLOW_FOLLOW = 'flowFollow$';

function flowHold(from, to = null) {
  const held = { from, to: to === null ? from : to, node: to === null };
  const all = [held, ...(FLOW.holds || [])];
  flowHoldsDrop(all.splice(FLOW_HOLDS));
  FLOW.holds = all;
  return held;
}

function flowHoldsDrop(list = (FLOW.holds || []).splice(0)) {
  list.forEach((held) => Object.assign(held, { from: null, to: null, away: true }));
}

function flowReturn() {
  const { from, to } = FLOW.editor.state.selection;
  const held = flowHold(from, to);
  const { path } = S;
  return () => {
    if (held.away || S.path !== path || !FLOW.editor || FLOW.editor.isDestroyed) return false;
    const { selection, doc, tr } = FLOW.editor.state;
    if (held.from === null || (selection.from === held.from && selection.to === held.to)) return true;
    const block = doc.nodeAt(held.from);
    const whole = block && block.isBlock && held.from + block.nodeSize === held.to;
    FLOW.editor.view.dispatch(tr.setSelection(whole ? TT.NodeSelection.create(doc, held.from) : TT.TextSelection.between(doc.resolve(held.from), doc.resolve(held.to))));
    return true;
  };
}

function flowTwins(doc, node) {
  const { uid, kind, src } = node.attrs;
  const out = [];
  doc.descendants((other, at) => {
    if (other.type === node.type && (uid ? other.attrs.uid === uid : src ? other.attrs.kind === kind && other.attrs.src === src : other.eq(node))) out.push(at);
  });
  return out;
}

function flowHeldNode(tr, pos) {
  const node = tr.before.nodeAt(pos);
  if (!node) return null;
  const at = tr.mapping.map(pos, 1);
  const here = tr.doc.nodeAt(at);
  if (here === node) return at;
  if (here && here.type === node.type && here.attrs.uid === node.attrs.uid && at + here.nodeSize === tr.mapping.map(pos + node.nodeSize, -1)) return at;
  const was = flowTwins(tr.before, node);
  const now = flowTwins(tr.doc, node);
  return was.length === now.length ? now[was.indexOf(pos)] : null;
}

function flowHeldSpan(tr, { from, to }) {
  const follow = tr.getMeta(FLOW_FOLLOW) || ((pos, side) => tr.mapping.map(pos, side));
  const start = follow(from, 1);
  const end = from === to ? start : Math.max(start, follow(to, -1));
  const between = tr.before.resolve(from).depth === 0;
  return between || tr.doc.resolve(start).parent.inlineContent ? [start, end] : [null, null];
}

function flowHoldsFollow(tr) {
  if (!tr.docChanged || !FLOW.holds) return;
  FLOW.holds = FLOW.holds.filter((held) => {
    if (held.node) held.from = flowHeldNode(tr, held.from);
    else [held.from, held.to] = flowHeldSpan(tr, held);
    return held.from !== null;
  });
}

function flowSpotOf(uid) {
  let found = null;
  if (uid) FLOW.editor.state.doc.forEach((node, offset) => {
    if (found === null && node.attrs.uid === uid) found = offset;
  });
  return found;
}

function flowMoveFollow(tr) {
  if (!FLOW.editor) return;
  const drag = FLOW.blockDrag;
  if (drag) {
    if (tr.docChanged && drag.pos !== null) drag.pos = flowFollowNode(tr, drag.pos);
    drag.known = FLOW.editor.state.doc;
    drag.stale = true;
  }
  if (FLOW.pin && FLOW.pin.pos !== null && tr.docChanged) FLOW.pin.pos = flowFollowNode(tr, FLOW.pin.pos);
  const past = tr.getMeta('history$');
  if (!past || !FLOW.moved) return;
  const { doc } = FLOW.editor.state;
  const [was, now] = past.redo ? ['from', 'at'] : ['at', 'from'];
  const held = (where, pos) => (pos >= 0 && pos < where.content.size ? where.nodeAt(pos) : null);
  const move = FLOW.moved.find((item) => held(doc, item[now]) === item.node && held(tr.before, item[was]) === item.node);
  if (move && move.tops[now] !== null) queueMicrotask(() => flowPin(move[now], move.tops[now]));
}

function flowSheetTop(dom) {
  let top = dom.offsetTop;
  for (let host = dom.offsetParent; host && host !== FLOW.sheet && FLOW.sheet.contains(host); host = host.offsetParent) top += host.offsetTop;
  return top;
}

function flowTopOf(pos) {
  const dom = pos === null ? null : FLOW.editor.view.nodeDOM(pos);
  if (!dom || !dom.getBoundingClientRect) return null;
  return FLOW.sheet.getBoundingClientRect().top + flowSheetTop(dom) * flowSeenZoom() - $('#scroll').getBoundingClientRect().top;
}

function flowPin(pos, top) {
  if (document.documentElement.classList.contains('focus-mode')) return;
  const scroll = $('#scroll');
  const kinds = ['wheel', 'keydown', 'pointerdown', 'touchstart'];
  const pin = { pos, top, still: 0, until: performance.now() + 20000 };
  const stop = () => {
    if (FLOW.pin === pin) FLOW.pin = null;
    kinds.forEach((kind) => window.removeEventListener(kind, stop, { capture: true }));
  };
  const hold = () => {
    const now = flowTopOf(pin.pos);
    const was = scroll.scrollTop;
    if (now !== null && Math.abs(now - top) > 1) {
      cancelAnimationFrame(scroll.glideFrame);
      scroll.scrollTop += (now - top) / scrollZoom(scroll);
    }
    pin.still = Math.abs(scroll.scrollTop - was) > 0.5 ? 0 : pin.still + 1;
  };
  const tick = () => {
    if (FLOW.pin !== pin || !FLOW.on || !FLOW.editor) return stop();
    hold();
    if (performance.now() > pin.until || (pin.still > 30 && !S.dirty && S.lastSent === S.source)) return stop();
    requestAnimationFrame(tick);
  };
  FLOW.pin = pin;
  kinds.forEach((kind) => window.addEventListener(kind, stop, { capture: true, passive: true }));
  hold();
  requestAnimationFrame(tick);
}

function flowMoveBlocks(from, to, target, { main = from, top = null, home = null, stay = false, mend = null } = {}) {
  if (target >= from && target <= to) return null;
  const { view } = FLOW.editor;
  const { doc, selection } = view.state;
  const node = doc.nodeAt(main);
  const tops = { from: home === null ? flowTopOf(main) : home, at: top };
  const tr = view.state.tr.delete(from, to);
  const put = tr.mapping.map(target);
  tr.insert(put, doc.slice(from, to).content);
  if (mend) mend(tr, put, to - from);
  const at = doc.resolve(main).depth ? put + main - from : flowFindNode(tr.doc, node);
  const shift = at - main;
  if (selection.from >= from && selection.to <= to) {
    tr.setSelection(selection instanceof TT.NodeSelection ? TT.NodeSelection.create(tr.doc, selection.from + shift) : TT.TextSelection.create(tr.doc, selection.anchor + shift, selection.head + shift));
  } else tr.setSelection(node.type.name === 'figureBlock' ? TT.NodeSelection.create(tr.doc, at) : TT.TextSelection.near(tr.doc.resolve(at + 1)));
  if (top === null) tr.scrollIntoView();
  view.dispatch(tr.setMeta(FLOW_CLOSE_HISTORY, true));
  view.dispatch(view.state.tr.setMeta(FLOW_CLOSE_HISTORY, true));
  if (!stay) FLOW.editor.commands.focus(null, { scrollIntoView: false });
  FLOW.moved = [{ node, from: main, at, tops }, ...(FLOW.moved || []).slice(0, 40)];
  if (top !== null) flowPin(at, top);
  return at;
}

function flowRows() {
  const { view } = FLOW.editor;
  const rows = [];
  view.state.doc.forEach((node, offset) => {
    const dom = view.nodeDOM(offset);
    if (dom && dom.offsetHeight) rows.push({ node, offset, end: offset + node.nodeSize, dom });
  });
  return rows;
}

function flowPickedSpan() {
  const { selection, doc } = FLOW.editor.state;
  const { from, to } = selection;
  const picked = [];
  doc.forEach((node, offset) => {
    const end = offset + node.nodeSize;
    if (offset < to && end > from) picked.push({ offset, end });
  });
  if (picked.length > 1 && to <= picked[picked.length - 1].offset + 1) picked.pop();
  if (picked.length > 1 && from >= picked[0].end - 1) picked.shift();
  return picked.length ? { from: picked[0].offset, to: picked[picked.length - 1].end, many: picked.length > 1 } : null;
}

function flowMoveSpan({ from, to }, direction) {
  const rows = flowRows();
  const own = rows.filter((row) => row.offset >= from && row.end <= to);
  const near = direction < 0 ? rows.filter((row) => row.end <= from).pop() : rows.find((row) => row.offset >= to);
  if (!own.length || !near) {
    own.forEach((row) => flowBump(row.dom, direction));
    return true;
  }
  return flowMoveBlocks(from, to, direction < 0 ? near.offset : near.end) !== null;
}

function flowMoveNode(pos, direction) {
  const node = FLOW.editor.state.doc.nodeAt(pos);
  return Boolean(node) && flowMoveSpan({ from: pos, to: pos + node.nodeSize }, direction);
}

function flowMoveHeld(pos, direction) {
  const index = flowSections().findIndex((item) => item.offset === pos);
  return index < 0 ? flowMoveNode(pos, direction) : flowSectionStep(index, direction, false);
}

function flowMoveItem(direction) {
  const { $from, $to } = FLOW.editor.state.selection;
  for (let depth = $from.depth; depth > 0; depth -= 1) {
    const list = $from.node(depth);
    if (!['bulletList', 'orderedList'].includes(list.type.name) || $to.pos > $from.end(depth)) continue;
    const near = direction < 0 ? $from.index(depth) - 1 : $to.index(depth) + 1;
    if (near < 0 || near >= list.childCount) continue;
    const from = $from.posAtIndex($from.index(depth), depth);
    const to = $from.posAtIndex($to.index(depth) + 1, depth);
    return flowMoveBlocks(from, to, direction < 0 ? from - list.child(near).nodeSize : to + list.child(near).nodeSize) !== null;
  }
  return false;
}

function flowMoveCurrent(direction) {
  if (flowMoveItem(direction)) return true;
  const span = flowPickedSpan();
  return Boolean(span) && flowMoveSpan(span, direction);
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

function flowPastedLists(slice) {
  const order = (fragment) => {
    const nodes = [];
    fragment.forEach((node) => nodes.push(node.content.size ? node.copy(order(node.content)) : node));
    return TT.Fragment.from(nodes.some((node) => node.type.name === 'listItem') ? flowInOrder(TT.Fragment.from(nodes)) : nodes);
  };
  const content = order(slice.content);
  return content.eq(slice.content) ? slice : new slice.constructor(content, slice.openStart, slice.openEnd);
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

function flowHeadingHas(node, flag) {
  return new RegExp(`(^|[\\s{])${flag}(?=[\\s}])`).test(node.attrs.tail || '');
}

function flowHeadingBreaks(node) {
  return node.attrs.level === 1 && !/^(no|off|false)$/i.test(String((S.settings || {})['section-breaks'] || 'yes'));
}

function flowOwnPage(node) {
  if (node.type.name !== 'heading') return flowIsBreak(node);
  return flowHeadingBreaks(node) ? !flowHeadingHas(node, 'samepage') && !flowHeadingHas(node, 'nobreak') : flowHeadingHas(node, 'newpage') || flowHeadingHas(node, 'pagebreak');
}

function flowHeadingItems(pos, node) {
  const tail = node.attrs.tail || '';
  const held = flowHold(pos);
  const live = () => {
    const now = held.from === null ? null : FLOW.editor.state.doc.nodeAt(held.from);
    return now && now.type.name === 'heading' ? now : null;
  };
  const write = (parts) => {
    const now = live();
    if (now) FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(held.from, null, { ...now.attrs, tail: parts.length ? `{${parts.join(' ')}}` : '' }));
  };
  const has = (flag) => flowHeadingHas(node, flag);
  const toggle = (flags, on) => () => {
    const drop = [flags].flat();
    const inner = tail.replace(/^\{|\}$/g, '').split(/\s+/).filter((part) => part && !drop.includes(part) && !(drop.includes('nonumber') && part === 'unnumbered'));
    if (on) inner.push(drop[0]);
    write(inner);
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
  const breaks = flowHeadingBreaks(node);
  const ownPage = flowOwnPage(node);
  const refresh = () => {
    const now = live();
    return now ? flowHeadingItems(held.from, now) : [];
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
        write(inner);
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
        write(inner);
      },
    }] : []),
    ...(node.attrs.level <= 2 && listed ? [{
      key: 'tocname',
      label: shortName ? `Name in contents: ${shortName.length > 24 ? `${shortName.slice(0, 24)}…` : shortName}` : 'Name in contents…',
      run: () => {
        if (!live()) return;
        const dom = FLOW.editor.view.nodeDOM(held.from);
        flowInputPop(dom || flowCaretAnchor(), {
          value: shortName || (typeof flowPrintSourceBetween === 'function' ? flowPrintSourceBetween(FLOW.editor.state.doc, pos + 1, pos + node.nodeSize - 1) : node.textContent).trim(),
          placeholder: 'Text shown in the contents',
          onDone: (text) => {
            const now = live();
            if (!now) return;
            const clean = text.trim().replace(/"/g, '”');
            const rest = (now.attrs.tail || '').replace(/^\{|\}$/g, '').replace(/\s*\btoc="[^"]*"/g, '').trim();
            const keepIt = clean && clean !== now.textContent.trim();
            write([rest, keepIt ? `toc="${clean}"` : ''].filter(Boolean));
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
  let opens = false;
  const after = at + nodes.reduce((sum, node) => sum + node.nodeSize, 0);
  if (last.type.name === 'figureBlock' && after >= tr.doc.content.size) tr = tr.insert(after, state.schema.nodes.paragraph.create());
  if (first.type.name === 'figureBlock') {
    tr = tr.setSelection(TT.NodeSelection.create(tr.doc, at));
    FLOW.reveal = { uid: first.attrs.uid, until: Date.now() + 8000 };
    FLOW.fresh = Date.now() + 3000;
    opens = !['pagebreak', 'blank', 'spacer', 'contents', 'list-of-figures', 'list-of-tables', 'wc-start', 'wc-end'].includes(first.attrs.kind);
  } else {
    const textEnd = at + first.nodeSize - 1;
    tr = tr.setSelection(TT.TextSelection.create(tr.doc, at + 1, Math.max(at + 1, textEnd)));
  }
  FLOW.blockPress = opens;
  try {
    FLOW.editor.view.dispatch(tr.scrollIntoView());
  } finally {
    FLOW.blockPress = false;
  }
  if (opens) flowPanelLater();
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
  const grid = rows.map(splitPipeLine).filter((row) => !pipeRule(row));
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
  let body = grid.slice(twoRows ? 2 : 1).map((row) => row.map((cell) => (marks.has(cell) ? '' : sheetPower(cell) || cell)));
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
    const back = flowReturn();
    const [file] = (await chooseFiles({ accept: 'image/*', title: 'Insert an image', action: 'Insert', bytes: true })) || [];
    if (!file) return;
    const path = await upload(file);
    if (path && back()) flowInsertBlocks([':::figure', `src: ${path}`, 'width: 70%', ':::'], 'figure');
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
  const level = (lines[0] || '').match(/^(#{1,6})\s/);
  const { state } = FLOW.editor;
  const $from = state.selection.$from;
  const { nodes } = state.schema;
  const made = kind === 'heading' && level ? nodes.heading.create({ level: Math.min(3, level[1].length) }) : kind === 'quote' ? nodes.blockquote.create(null, nodes.paragraph.create()) : kind === 'para' ? nodes.paragraph.create() : null;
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
  if (cell.dataset.md !== undefined && !/[\r\n]|(?<!\\)\|/.test(cell.dataset.md)) return cell.dataset.md;
  const copy = cell.cloneNode(true);
  copy.querySelectorAll('p, div, br, li, h1, h2, h3, h4, h5, h6, tr, blockquote, pre').forEach((el) => el.after(' '));
  return pipeWord(escapeText(copy.textContent.replace(/\s+/g, ' ').trim()).replace(/\|/g, '\\|'));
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
  const tables = [...doc.body.querySelectorAll('table')].filter((table) => !table.querySelector('table') && !table.closest('[data-fb]'));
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
  doc.querySelectorAll('h1 br, h2 br, h3 br, h4 br, h5 br, h6 br').forEach((br) => br.replaceWith(' '));
  const beside = (node, step) => {
    let at = node[step];
    while (at && ((at.nodeType === 3 && !at.textContent.trim()) || at.nodeType === 8 || at.tagName === 'BR')) at = at[step];
    return !at || (at.nodeType === 1 && /^(?:P|UL|OL|H[1-6]|TABLE|DIV|BLOCKQUOTE|PRE|HR)$/.test(at.tagName));
  };
  [...doc.querySelectorAll('br')].filter((br) => !br.closest('p, li, td, th') && beside(br, 'previousSibling') && beside(br, 'nextSibling') && (br.previousElementSibling || br.nextElementSibling)).forEach((br) => br.remove());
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
  const back = flowReturn();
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
  if (back()) FLOW.editor.view.pasteHTML(clean);
  return true;
}

const FLOW_PLAIN_MARKS = [
  [/(^|\s)\*\*(?![\s*])([^*]*[^\s*])\*\*(?![\w*])/g, '$1<strong>$2</strong>'],
  [/(^|\s)\*(?![\s*])([^*]*[^\s*])\*(?![\w*])/g, '$1<em>$2</em>'],
  [/(^|\s)~~(?![\s~])([^~]*[^\s~])~~(?![\w~])/g, '$1<s>$2</s>'],
  [/(^|\s)`([^`]+)`(?![\w`])/g, '$1<code>$2</code>'],
];

function flowPlainRuns(lines) {
  const texts = lines.map((line) => line.trim());
  const widest = Math.max(...texts.map((text) => text.length));
  const verse = texts.length > 2 && texts.every((text) => /^[^\p{L}]*\p{Lu}/u.test(text));
  const out = [];
  let current = '';
  texts.forEach((text, i) => {
    current += current && !/[^\s-]-$/.test(current) ? ` ${text}` : text;
    const next = texts[i + 1];
    const full = widest >= 45 && text.length >= widest * 0.7 && !verse;
    if (next && !/[.!?:;"”)]$/.test(text) && (full || /^\p{Ll}/u.test(next))) return;
    out.push(current);
    current = '';
  });
  return out;
}

function flowPlainHtml(text) {
  const plain = (value) => value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const esc = (value) => FLOW_PLAIN_MARKS.reduce((out, [find, put]) => out.replace(find, put), plain(value));
  const bullet = /^\s*(?:[-*\u2022\u25aa\u2013])\s+/;
  const number = /^\s*\d+[.)]\s+/;
  return text.replace(/\r\n?/g, '\n').split(/\n\s*\n/).map((chunk) => {
    const lines = chunk.split('\n').filter((line) => line.trim());
    if (!lines.length) return '';
    if (lines.every((line) => bullet.test(line))) return `<ul>${lines.map((line) => `<li><p>${esc(line.replace(bullet, ''))}</p></li>`).join('')}</ul>`;
    if (lines.every((line) => number.test(line))) return `<ol>${lines.map((line) => `<li><p>${esc(line.replace(number, ''))}</p></li>`).join('')}</ol>`;
    const short = lines.length > 2 && lines.every((line) => line.trim().length < 40);
    if (short) return lines.map((line) => `<p>${esc(line.trim())}</p>`).join('');
    return flowPlainRuns(lines).map((run) => `<p>${esc(run)}</p>`).join('');
  }).join('');
}

function flowCopyRows(node) {
  if (!['table', 'pipetable'].includes(node.attrs.kind)) return null;
  const rows = flowLines(node.attrs.src).filter((line) => /^\s*\|.*\|\s*$/.test(line)).map(splitPipeLine).filter((cells) => !pipeRule(cells));
  return rows.map((cells) => cells.map((cell) => (/^\s*(?:\^\^|<<)\s*$/.test(cell) ? '' : inlinePlain(cell.replace(/\\\|/g, '|')))));
}

function flowCopyBlock(node) {
  const rows = flowCopyRows(node);
  if (rows) return rows.map((cells) => cells.join('\t')).join('\n');
  const { kind, src } = node.attrs;
  if (kind === 'math') return src.replace(/^\s*\$\$\s*|\s*\$\$\s*(\{[^{}]*\})?\s*$/g, '');
  return kind === 'fence' ? flowLines(src).slice(1, -1).join('\n') : '';
}

function flowCopyLines(node, depth = 0) {
  if (node.isInline) return [node.isText ? node.text : node.textContent];
  if (node.isTextblock) return [node.textBetween(0, node.content.size, '\n', (leaf) => (leaf.type.name === 'hardBreak' ? '\n' : leaf.type.spec.leafText ? leaf.type.spec.leafText(leaf) : ''))];
  if (node.type.name === 'figureBlock') return [flowCopyBlock(node)];
  const out = [];
  if (!flowIsList(node)) {
    node.forEach((child) => out.push(...flowCopyLines(child, depth)));
    return node.type.name === 'listItem' ? [out.join('\n')] : [out.filter(Boolean).join('\n\n')];
  }
  node.forEach((item, offset, index) => {
    const mark = node.type.name === 'orderedList' ? `${(node.attrs.start || 1) + index}. ` : '- ';
    item.forEach((child) => {
      if (flowIsList(child)) out.push(...flowCopyLines(child, depth + 1));
      else out.push(`${'   '.repeat(depth)}${child === item.firstChild ? mark : '  '}${flowCopyLines(child).join('')}`);
    });
  });
  return [out.join('\n')];
}

function flowCopyText(slice) {
  const whole = slice.openStart > 1 && slice.content.childCount === 1 && slice.content.firstChild.textContent && flowSliceInline(slice);
  let content = slice.content;
  if (whole) while (content.childCount === 1 && !content.firstChild.isTextblock) content = content.firstChild.content;
  const out = [];
  content.forEach((node) => out.push(...flowCopyLines(node)));
  return content.firstChild && content.firstChild.isInline ? out.join('') : out.filter(Boolean).join('\n\n');
}

function flowCopyDom(node) {
  const rows = flowCopyRows(node);
  const attrs = { 'data-fb': '', 'data-kind': node.attrs.kind, 'data-src': node.attrs.src };
  const [head, ...body] = rows || [];
  if (rows && rows.length) return ['div', attrs, ['table', { border: '1', style: 'border-collapse:collapse' }, ['tbody', ['tr', ...head.map((cell) => ['th', cell])], ...body.map((cells) => ['tr', ...cells.map((cell) => ['td', cell])])]]];
  const text = flowCopyBlock(node);
  return text ? ['div', attrs, node.attrs.kind === 'fence' ? ['pre', text] : ['p', text]] : ['div', attrs];
}

function flowPasteExact(view, text) {
  const { schema, tr } = view.state;
  const lines = text.replace(/\r\n?/g, '\n').split('\n').filter((line) => line.trim());
  const nodes = lines.map((line) => schema.nodes.paragraph.create(null, schema.text(line)));
  view.dispatch(tr.replaceSelection(new TT.Slice(TT.Fragment.from(nodes), 1, 1)).setMeta('paste', true).setMeta('uiEvent', 'paste').scrollIntoView());
}

function flowPastePlain(view, event) {
  const data = event.clipboardData;
  if (!data || data.types.includes('text/html') || data.types.includes('application/x-essay-block') || data.types.includes('application/x-essay-inline')) return false;
  const text = data.getData('text/plain');
  if (!text || !(/\n/.test(text.trim()) || FLOW_PLAIN_MARKS.some(([find]) => text.search(find) >= 0))) return false;
  const { $from } = view.state.selection;
  if ($from.parent.type.spec.code || $from.parent.type.name === 'codeBlock') return false;
  event.preventDefault();
  if (view.input.shiftKey) {
    flowPasteExact(view, text);
    return true;
  }
  const gap = (edge, side) => {
    const { selection } = view.state;
    if (edge.test(text) && selection.$from.parent.isTextblock && /\S/.test(side(selection.$from, selection.$to))) view.dispatch(view.state.tr.insertText(' '));
  };
  flowOneStep(() => {
    gap(/^[ \t]/, ($a) => $a.parent.textBetween(Math.max(0, $a.parentOffset - 1), $a.parentOffset, '', '.'));
    view.pasteHTML(flowPlainHtml(flowSmartText(text)));
    gap(/[ \t]$/, ($a) => $a.parent.textBetween($a.parentOffset, Math.min($a.parent.content.size, $a.parentOffset + 1), '', '.'));
  });
  return true;
}

function flowPasteFiles(event) {
  const all = [...((event.clipboardData && event.clipboardData.files) || [])];
  const files = all.filter((file) => file.type.startsWith('image/'));
  const tables = all.filter(tableFile);
  if (tables.length) {
    event.preventDefault();
    tableInsert(tables);
    return true;
  }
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

function flowPasteItems(view, slice) {
  const { $from } = view.state.selection;
  const item = $from.depth > 1 ? $from.node(-1) : null;
  if (!item || item.type.name !== 'listItem' || slice.content.childCount < 2) return false;
  const lines = [];
  slice.content.forEach((node) => lines.push(node));
  if (!lines.every((node) => node.type.name === 'paragraph')) return false;
  const list = $from.node(-2).type.create(null, lines.filter((node) => node.content.size).map((node) => item.type.create(null, node.type.create(null, node.content))));
  if (!list.childCount) return false;
  const tr = view.state.tr.replaceSelection(new TT.Slice(TT.Fragment.from(list), 3, 3));
  view.dispatch(tr.scrollIntoView().setMeta('paste', true).setMeta('uiEvent', 'paste'));
  return true;
}

function flowPasteLink(view, event) {
  const { selection } = view.state;
  const url = ((event.clipboardData && event.clipboardData.getData('text/plain')) || '').trim();
  if (view.input.shiftKey || selection.empty || !(selection instanceof TT.TextSelection) || !/^(?:https?:\/\/|mailto:)\S+$/i.test(url)) return false;
  if (!selection.$from.sameParent(selection.$to) || !selection.$from.parent.textBetween(selection.$from.parentOffset, selection.$to.parentOffset).trim()) return false;
  const { from, to } = selection;
  view.dispatch(view.state.tr.addMark(from, to, view.state.schema.marks.rlink.create({ url })).setMeta('uiEvent', 'paste').scrollIntoView());
  return true;
}

function flowPasteIntoList(view, slice) {
  if (flowPasteItems(view, slice)) return true;
  const tr = view.state.tr;
  if (!tr.selection.empty) tr.deleteSelection();
  const spot = flowListSplit(tr, slice);
  if (!spot) return false;
  tr.setSelection(TT.Selection.near(tr.doc.resolve(spot.to), 1));
  view.dispatch(tr.scrollIntoView().setMeta('paste', true).setMeta('uiEvent', 'paste'));
  return true;
}

async function flowInsertImages(files) {
  const back = flowReturn();
  const paths = await Promise.all(files.map((file) => upload(file).catch(() => null)));
  if (!back()) return;
  paths.filter(Boolean).forEach((path) => setTimeout(() => flowInsertBlocks([':::figure', `src: ${path}`, 'width: 70%', ':::'], 'figure'), 0));
}

function flowDropFiles(view, event) {
  const all = [...((event.dataTransfer && event.dataTransfer.files) || [])];
  const files = all.filter((file) => file.type.startsWith('image/'));
  const tables = all.filter(tableFile);
  if (!files.length && !tables.length) return false;
  event.preventDefault();
  const point = { x: event.clientX, y: event.clientY };
  const page = view.dom.getBoundingClientRect();
  const spot = view.posAtCoords({ left: Math.max(page.left + 1, Math.min(point.x, page.right - 1)), top: point.y });
  if (spot) FLOW.editor.commands.setTextSelection(spot.pos);
  if (files.length) flowInsertImages(files);
  if (tables.length) tableInsert(tables, point);
  return true;
}

function flowAlign(value) {
  if (sheetHere()) return alignColumns(value);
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
  if (sheetHere()) return sheetMarks();
  const { state } = FLOW.editor;
  const marks = state.selection.empty ? state.storedMarks || state.selection.$from.marks() : [];
  if (!state.selection.empty) {
    state.doc.nodesBetween(state.selection.from, state.selection.to, (node) => {
      if (flowStyled(node)) node.marks.forEach((mark) => marks.push(mark));
    });
  }
  const fmt = marks.find((mark) => mark.type.name === 'fmt');
  return fmt ? attrList(fmt.attrs.attrs) : [];
}

function flowStyled(node) {
  return node.isText || (node.type.name === 'chip' && node.attrs.kind !== 'note');
}

function flowSetFmt(key, value) {
  if (sheetHere()) return restyle({ key, value });
  const editor = FLOW.editor;
  const { state } = editor;
  const type = state.schema.marks.fmt;
  const merge = (list, block, at) => {
    const kept = list.filter((item) => item.key !== key && item.flag !== key);
    const want = typeof value === 'function' ? value(list, block, at) : value;
    if (want) kept.push(want === true ? { flag: key } : { key, value: want });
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
  state.doc.nodesBetween(from, to, (node, pos, parent) => {
    if (!flowStyled(node)) return true;
    const a = Math.max(from, pos);
    const b = Math.min(to, pos + node.nodeSize);
    const old = node.marks.filter((mark) => mark.type === type);
    const attrs = merge(old.length ? attrList(old.map((mark) => mark.attrs.attrs).join(' ')) : [], parent, state.doc.resolve(pos).before());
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
  const { state, view } = FLOW.editor;
  const { from, to, empty, $from } = state.selection;
  const kept = ['rlink', 'printed'];
  const tr = state.tr;
  if (empty) tr.setStoredMarks((state.storedMarks || $from.marks()).filter((mark) => kept.includes(mark.type.name)));
  else Object.values(state.schema.marks).filter((type) => !kept.includes(type.name)).forEach((type) => tr.removeMark(from, to, type));
  view.dispatch(tr);
  view.focus();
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
  const { from, to } = FLOW.editor.state.selection;
  let listed = false;
  let boxed = false;
  FLOW.editor.state.doc.nodesBetween(from, to, (node) => {
    listed = listed || flowIsList(node);
    boxed = boxed || node.type.name === 'callout';
  });
  if (listed && !boxed) chain.clearNodes();
  else if (now === 'quote' && value !== 'quote') chain.toggleBlockquote();
  if (value === 'p') chain.setParagraph();
  else if (value === 'quote') {
    if (now !== 'quote') chain.setParagraph().toggleBlockquote();
  } else chain.setNode('heading', { level: Number(value.slice(1)) });
  chain.run();
}

const FLOW_NEAR = 260;
const FLOW_CARD = { figure: 180, text: 120 };

function flowGripCalm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function flowHeadingHolds(pos) {
  const { doc } = FLOW.editor.state;
  const node = doc.nodeAt(pos);
  if (!node || node.type.name !== 'heading') return false;
  const next = doc.nodeAt(pos + node.nodeSize);
  return Boolean(next) && !flowIsBreak(next) && !srcGuarded(next) && !(next.type.name === 'heading' && next.attrs.level <= node.attrs.level);
}

function flowGripSpan(pos, alone) {
  const node = FLOW.editor.state.doc.nodeAt(pos);
  const picked = flowPickedSpan();
  if (picked && picked.many && pos >= picked.from && pos < picked.to) return { from: picked.from, to: picked.to };
  const section = !alone && flowHeadingHolds(pos) && flowSections().find((item) => item.offset === pos);
  return section ? { from: section.from, to: section.to, section } : { from: pos, to: pos + node.nodeSize };
}

function flowGripDown(event) {
  if (event.button !== 0 || FLOW.blockDrag) return;
  const pos = flowHandleAt();
  const view = FLOW.editor && FLOW.editor.view;
  const dom = pos == null || !view ? null : view.nodeDOM(pos);
  if (!dom || !dom.getBoundingClientRect) return;
  event.preventDefault();
  const tip = document.getElementById('tip');
  if (tip && !tip.hidden) conceal(tip);
  liftCapture(event);
  FLOW.blockDrag = { pos, known: view.state.doc, alone: event.altKey, touch: liftDirect(event), x: event.clientX, y: event.clientY, cx: event.clientX, cy: event.clientY, live: false };
  window.addEventListener('pointermove', flowGripMove);
  window.addEventListener('pointerup', flowGripUp);
  window.addEventListener('pointercancel', flowGripCancel);
  window.addEventListener('keydown', flowGripKey, true);
  window.addEventListener('keyup', flowGripKey, true);
}

function flowGripLay(drag) {
  if (drag.pos === null || drag.known !== FLOW.editor.state.doc || !drag.known.nodeAt(drag.pos)) return false;
  const span = flowGripSpan(drag.pos, drag.alone);
  const blocks = flowRows().map((row) => ({ ...row, shift: 0, anim: null, dim: null }));
  const first = blocks.findIndex((block) => block.offset >= span.from);
  let last = first;
  while (blocks[last + 1] && blocks[last + 1].end <= span.to) last += 1;
  if (first < 0 || !blocks.some((block) => block.offset === drag.pos)) return false;
  const heads = span.section && new Set(flowSections().map((item) => item.from));
  Object.assign(drag, { span, blocks, first, last, slot: null, level: 1, stale: false });
  drag.main = blocks.find((block) => block.offset === drag.pos);
  drag.slots = [...blocks.keys(), blocks.length].filter((slot) => {
    if (slot === first || slot === last + 1) return true;
    if (slot > first && slot <= last) return false;
    if (heads) return slot === blocks.length || heads.has(blocks[slot].offset);
    return !slot || !flowFloats(blocks[slot - 1].node);
  });
  return true;
}

function flowGripCard(drag) {
  const { dom, node } = drag.main;
  const { zoom } = drag;
  const heading = node.type.name === 'heading';
  const rect = dom.getBoundingClientRect();
  const sheet = FLOW.sheet.getBoundingClientRect();
  const more = drag.blocks.filter((block, index) => index >= drag.first && index <= drag.last && block !== drag.main && !(block.offset < drag.pos && drag.span.section)).length;
  const copy = dom.cloneNode(true);
  copy.removeAttribute('contenteditable');
  copy.removeAttribute('data-lift');
  copy.classList.remove('pg-lift', 'has-caret', 'focus-now', 'ProseMirror-selectednode');
  copy.querySelectorAll('.pg-gap, .fb-bar, .fb-size, .fb-cap').forEach((part) => part.remove());
  const page = h('div', { class: 'flow-doc flow-ghost-page' }, copy);
  const card = h('div', { class: `flow-ghost${more ? ' lift-stack' : ''}`, contenteditable: 'false', 'aria-hidden': 'true' }, page);
  if (more) card.dataset.more = `+${more}`;
  let { left, width } = rect;
  if (heading) {
    const words = document.createRange();
    words.selectNodeContents(dom);
    ({ left, width } = words.getBoundingClientRect());
  }
  const figure = node.type.name === 'figureBlock';
  const scale = figure ? Math.max(0.3, Math.min(1, FLOW_CARD.figure / dom.offsetHeight)) : 1;
  if (scale < 1) {
    copy.style.width = `${rect.width / zoom}px`;
    copy.style.zoom = scale;
  } else if (!figure && dom.offsetHeight > FLOW_CARD.text) page.classList.add('cut');
  card.style.width = `${Math.ceil((width * scale) / zoom) + (heading ? 1 : 0)}px`;
  drag.left = (Math.max(left, Math.min(drag.x - 24 * zoom, left + width * (1 - scale))) - sheet.left) / zoom;
  card.style.left = `${drag.left}px`;
  FLOW.sheet.append(card);
  if (drag.ghost) drag.ghost.remove();
  drag.ghost = card;
  drag.high = card.offsetHeight;
  drag.grab = Math.max(6, Math.min(drag.grab, drag.high - 14));
  drag.ghost.style.translate = `${drag.at.x.toFixed(2)}px ${drag.at.y.toFixed(2)}px`;
  requestAnimationFrame(() => card.classList.add('up'));
}

function flowGripStart(drag) {
  if (!flowGripLay(drag)) return false;
  const rect = drag.main.dom.getBoundingClientRect();
  const sheet = FLOW.sheet.getBoundingClientRect();
  drag.live = true;
  drag.zoom = flowSeenZoom();
  drag.home = flowTopOf(drag.pos);
  drag.top = sheet.top;
  drag.tall = FLOW.sheet.offsetHeight;
  drag.grab = (drag.y - rect.top) / drag.zoom;
  drag.at = { x: 0, y: (rect.top - sheet.top) / drag.zoom, vx: 0, vy: 0 };
  drag.goal = { x: 0, y: drag.at.y };
  drag.line = h('div', { class: 'iv-drop flow-drop' });
  FLOW.sheet.append(drag.line);
  flowGripCard(drag);
  document.body.classList.add('feel-dragging');
  grabCover(true);
  FLOW.handle.classList.remove('on');
  flowGripSpin(drag);
  return true;
}

function flowGripMeasure(drag) {
  const base = flowSheetTop(drag.main.dom) - drag.main.dom.offsetTop;
  drag.blocks.forEach((block) => {
    block.top = base + block.dom.offsetTop;
    block.bottom = block.top + block.dom.offsetHeight;
  });
  drag.pager = FLOW.pageInfo && S.pages.length && !tabsPageless() && !phoneReflow() ? flowSpillPager() : null;
}

function flowGripPage(drag, y) {
  return drag.pager ? drag.pager.at(y) : 0;
}

function flowGripNeed(drag, next) {
  let need = 0;
  for (const block of [...drag.blocks.slice(drag.first, drag.last + 1), next]) {
    if (!block) break;
    if (flowIsBreak(block.node)) continue;
    const tall = block.bottom - block.top;
    if (block.node.type.name !== 'heading') return need + (block.node.type.name === 'figureBlock' ? tall : Math.min(tall, (parseFloat(getComputedStyle(block.dom).lineHeight) || 24) * 2));
    need += tall;
  }
  return need;
}

function flowGripLand(drag, slot) {
  const { blocks, first, last, pager } = drag;
  const home = slot === first || slot === last + 1;
  const next = home ? blocks[first] : blocks[slot];
  const prev = slot === last + 1 ? blocks[first - 1] : blocks[slot - 1];
  if (!prev) return [next.top - 8];
  if (!next) return [prev.bottom + 8];
  const page = flowGripPage(drag, prev.bottom - 1);
  if (page === flowGripPage(drag, next.top + 1)) return [next.top > prev.bottom ? (next.top + prev.bottom) / 2 : next.top - 3];
  if (home || !pager) return [next.top - 8];
  const ends = [next.top - 8, prev.bottom + 8];
  if (flowOwnPage(drag.blocks[first].node) || flowOwnPage(drag.main.node)) return ends;
  const gone = first < slot ? blocks[last].bottom - blocks[first].top : 0;
  const room = pager.box(page).bottom - prev.bottom + gone;
  return flowGripNeed(drag, next) <= room ? ends.reverse() : ends;
}

function flowGripAim(drag) {
  const scroll = document.getElementById('scroll').getBoundingClientRect();
  const sheet = FLOW.sheet.getBoundingClientRect();
  const { blocks, first, last, zoom } = drag;
  flowGripMeasure(drag);
  drag.goal.x = ((drag.cx - drag.x) / zoom) * 0.18;
  const roof = (flowSeenTop() + 8 - sheet.top) / zoom + 6;
  drag.goal.y = Math.max(roof, Math.min((scroll.bottom - 8 - sheet.top) / zoom - drag.high, (drag.cy - sheet.top) / zoom - drag.grab));
  const y = (Math.max(scroll.top, Math.min(scroll.bottom, drag.cy)) - sheet.top) / zoom;
  const clear = (land) => sheet.top + land * zoom > flowSeenTop() + 4 && sheet.top + land * zoom < scroll.bottom - 4;
  const back = (slot) => slot === first || slot === last + 1;
  const places = drag.slots
    .map((slot) => {
      const low = slot < blocks.length ? blocks[slot].top : Infinity;
      const high = slot ? Math.min(blocks[slot - 1].bottom, low) : -Infinity;
      return { slot, off: Math.max(0, high - y, y - low) };
    })
    .filter((place) => place.off < scroll.height / zoom)
    .sort((a, b) => a.off - b.off);
  const { slot, off } = places.find((place) => !place.off || back(place.slot) || flowGripLand(drag, place.slot).some(clear)) || { slot: first };
  const home = back(slot);
  const lands = flowGripLand(drag, slot);
  let land = lands.find(clear) || (home || off ? lands[0] : Math.max(roof, Math.min(y, (scroll.bottom - 12 - sheet.top) / zoom)));
  const source = blocks[first];
  const page = flowGripPage(drag, source.top + 1);
  const tall = source.bottom - source.top;
  const after = blocks[first + 1];
  drag.gap = after && after.top > source.top && flowGripPage(drag, after.top + 1) === page ? after.top - source.top : tall;
  const hole = slot > first && !home ? land - drag.gap : land;
  const open = lands.includes(land) && clear(hole) && first === last && tall <= FLOW_NEAR && !flowFloats(source.node) && page === flowGripPage(drag, source.bottom - 1) && page === flowGripPage(drag, land);
  if (open) land = hole;
  const seen = clear(land);
  drag.slot = home || !seen ? null : slot;
  drag.land = land;
  drag.line.style.top = `${land}px`;
  drag.line.style.left = `${(FLOW.editor.view.dom.getBoundingClientRect().left - sheet.left) / zoom}px`;
  drag.line.style.width = `${FLOW.editor.view.dom.offsetWidth}px`;
  drag.line.classList.toggle('on', seen && (!home || page !== flowGripPage(drag, y)));
  flowGripRoom(drag, open && drag.slot !== null);
  flowGripDim(drag, drag.slot === null ? 0.4 : open ? 0 : 0.18);
}

function flowGripRoom(drag, near) {
  const calm = flowGripCalm() || drag.snap;
  drag.blocks.forEach((block, index) => {
    if (index >= drag.first && index <= drag.last) return;
    let shift = 0;
    if (near && index > drag.last && index < drag.slot) shift = -drag.gap;
    if (near && index < drag.first && index >= drag.slot) shift = drag.gap;
    if (shift === block.shift) return;
    const from = block.anim ? getComputedStyle(block.dom).transform : 'none';
    if (block.anim) block.anim.cancel();
    block.shift = shift;
    block.anim = block.dom.animate([{ transform: from === 'none' ? 'translateY(0px)' : from }, { transform: `translateY(${shift}px)` }], { duration: calm ? 1 : 260, easing: 'cubic-bezier(0.22, 1, 0.36, 1)', fill: 'forwards' });
  });
}

function flowGripDim(drag, level) {
  if (drag.level === level) return;
  drag.blocks.slice(drag.first, drag.last + 1).forEach((block) => {
    const from = block.dim ? getComputedStyle(block.dom).opacity : 1;
    if (block.dim) block.dim.cancel();
    block.dim = block.dom.animate([{ opacity: from }, { opacity: level }], { duration: flowGripCalm() ? 1 : 160, easing: 'ease-out', fill: 'forwards' });
  });
  drag.level = level;
}

function flowGripFollow(drag, dt) {
  const scroll = document.getElementById('scroll');
  const box = scroll.getBoundingClientRect();
  const up = drag.cy < box.top + box.height / 2;
  const step = up === drag.cy < drag.y - 8 && Math.abs(drag.cy - drag.y) > 8 ? edgeStep(scroll, up ? drag.cy - flowSeenTop() + box.top : drag.cy, 70, dt * 1000) : 0;
  if (step) scrollNudge(scroll, step);
  if (drag.stale && !flowGripAgain(drag)) return;
  const { top } = FLOW.sheet.getBoundingClientRect();
  const tall = FLOW.sheet.offsetHeight;
  if (top === drag.top && tall === drag.tall) return;
  drag.at.y += (drag.top - top) / drag.zoom;
  drag.top = top;
  drag.tall = tall;
  flowGripAim(drag);
}

function flowGripAgain(drag) {
  const moves = flowGripShown(drag);
  if (!flowGripLay(drag)) {
    flowGripCancel();
    return false;
  }
  flowGripClear(moves);
  drag.zoom = flowSeenZoom();
  drag.snap = true;
  flowGripAim(drag);
  drag.snap = false;
  return true;
}

function flowGripShown(drag) {
  return drag.blocks.flatMap((block) => [block.anim, block.dim]).filter(Boolean);
}

function flowGripClear(moves) {
  moves.forEach((move) => move.cancel());
}

function flowGripSpin(drag) {
  let last = performance.now();
  const step = (now) => {
    if (FLOW.blockDrag !== drag && !drag.settling) return;
    const dt = Math.min(1 / 30, Math.max(0.001, (now - last) / 1000));
    last = now;
    if (!drag.settling) flowGripFollow(drag, dt);
    const calm = flowGripCalm();
    const [k, z] = drag.settling ? [520, 0.8] : [1100, 0.9];
    const at = drag.at;
    if (calm) {
      at.x = drag.goal.x;
      at.y = drag.goal.y;
    } else springStep(at, drag.goal, k, z, dt);
    drag.ghost.style.translate = `${at.x.toFixed(2)}px ${at.y.toFixed(2)}px`;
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
  drag.cx = event.clientX;
  drag.cy = event.clientY;
  if (!drag.live) {
    if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 4) return;
    if (!flowGripStart(drag)) return flowGripEnd();
  }
  if (!drag.stale || flowGripAgain(drag)) flowGripAim(drag);
}

function flowGripAlone(drag, alone) {
  if (drag.alone === alone) return;
  drag.alone = alone;
  if (drag.live && flowGripAgain(drag)) flowGripCard(drag);
}

function flowGripKey(event) {
  const drag = FLOW.blockDrag;
  if (!drag || !['Escape', 'Alt'].includes(event.key)) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  if (event.key === 'Alt') flowGripAlone(drag, event.type === 'keydown');
  else if (event.type === 'keydown') flowGripCancel();
}

function flowGripEnd() {
  grabCover(false);
  window.removeEventListener('pointermove', flowGripMove);
  window.removeEventListener('pointerup', flowGripUp);
  window.removeEventListener('pointercancel', flowGripCancel);
  window.removeEventListener('keydown', flowGripKey, true);
  window.removeEventListener('keyup', flowGripKey, true);
  FLOW.blockDrag = null;
}

function flowGripRelease(drag) {
  flowGripClear(flowGripShown(drag));
  drag.ghost.remove();
  drag.line.remove();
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
  const source = drag.blocks.find((block) => block.offset === drag.pos);
  drag.slot = null;
  drag.line.classList.remove('on');
  drag.ghost.classList.remove('up');
  flowGripRoom(drag, false);
  flowGripDim(drag, 0.4);
  drag.goal = { x: 0, y: source ? source.top : drag.at.y };
  drag.settling = true;
  drag.done = () => {
    drag.settling = false;
    flowGripRelease(drag);
  };
}

function flowGripUp(event) {
  const drag = FLOW.blockDrag;
  if (drag && drag.live) {
    drag.cx = event.clientX;
    drag.cy = event.clientY;
    if (drag.stale && !flowGripAgain(drag)) return;
    flowGripAim(drag);
  }
  flowGripEnd();
  if (!drag || !drag.live) return;
  FLOW.blockDropped = performance.now();
  if (drag.slot === null) return flowGripBack(drag);
  const { view } = FLOW.editor;
  const { span, blocks, slot, zoom } = drag;
  const scroll = document.getElementById('scroll').getBoundingClientRect();
  const seen = new Map(blocks.map((block) => [block.dom, block.dom.getBoundingClientRect().top]));
  const card = drag.ghost.getBoundingClientRect();
  const top = Math.max(flowSeenTop() - scroll.top + 16, Math.min(scroll.height - 120, FLOW.sheet.getBoundingClientRect().top + (drag.land + 6) * zoom - scroll.top));
  const target = slot < blocks.length ? blocks[slot].offset : blocks[blocks.length - 1].end;
  const how = { top, home: drag.home, stay: drag.touch && !view.hasFocus() };
  flowGripRelease(drag);
  const at = span.section ? flowMoveSection(span.section, target, how) : flowMoveBlocks(span.from, span.to, target, { ...how, main: drag.pos });
  if (at !== null && !flowGripCalm()) requestAnimationFrame(() => FLOW.editor && FLOW.editor.view === view && flowGripLanding({ at, end: at + span.to - drag.pos, seen, card, zoom }));
}

function flowGripLanding({ at, end, seen, card, zoom }) {
  const { view } = FLOW.editor;
  const scroll = document.getElementById('scroll').getBoundingClientRect();
  const ease = 'cubic-bezier(0.22, 1, 0.36, 1)';
  const play = (dom, frames, duration) => dom.animate(frames, { duration, easing: ease });
  view.state.doc.forEach((node, offset) => {
    const dom = view.nodeDOM(offset);
    if (!dom || !dom.getBoundingClientRect) return;
    const rect = dom.getBoundingClientRect();
    if (rect.bottom < scroll.top - 200 || rect.top > scroll.bottom + 200) return;
    if (offset === at) {
      const landed = play(dom, [
        { transform: `translate(${(card.left - rect.left) / zoom + 14}px, ${(card.top - rect.top) / zoom + 6}px) scale(1.01)`, boxShadow: '0 18px 40px -14px rgb(0 0 0 / 0.35)', background: 'var(--sheet, #fff)' },
        { transform: 'translate(0px, 0px) scale(0.998)', boxShadow: '0 2px 6px -2px rgb(0 0 0 / 0.12)', background: 'var(--sheet, #fff)', offset: 0.7 },
        { transform: 'none', boxShadow: '0 0 0 rgb(0 0 0 / 0)', background: 'transparent' },
      ], 460);
      landed.onfinish = caretSoon;
      return;
    }
    if (offset > at && offset < end) {
      play(dom, [{ opacity: 0, transform: 'translateY(-10px)' }, { opacity: 1, transform: 'none' }], 340);
      return;
    }
    const was = seen.get(dom);
    const dy = was == null ? 0 : (was - rect.top) / zoom;
    if (Math.abs(dy) > 0.5 && Math.abs(dy) < 320) play(dom, [{ transform: `translateY(${dy}px)` }, { transform: 'none' }], 340);
  });
}
