function flowPlainBreaks(content) {
  const { schema } = FLOW.editor;
  const out = [];
  content.forEach((node) => out.push(node.type.name === 'hardBreak' ? schema.text(' ') : node));
  return TT.Fragment.from(out);
}

function flowNoBreakHere() {
  const { $from } = FLOW.editor.state.selection;
  return $from.parent.type.name === 'heading' || ($from.depth > 1 && $from.node(1).type.name === 'callout' && $from.node(1).attrs.kind === 'steps');
}

function flowShell(doc, pos) {
  let $pos = doc.resolve(pos);
  let from = pos;
  let to = pos + $pos.nodeAfter.nodeSize;
  while ($pos.depth && $pos.parent.childCount === 1) {
    from = $pos.before();
    to = $pos.after();
    $pos = doc.resolve(from);
  }
  return [from, to];
}

function flowJoinText(end, next) {
  const { state, view } = FLOW.editor;
  const $end = state.doc.resolve(end);
  const $next = state.doc.resolve(next);
  const words = $next.nodeAfter.content;
  const alone = !$end.parent.content.size && !($end.node(-1).type.name === 'listItem' && $end.node(-1).childCount > 1);
  let tr = state.tr;
  if (alone) {
    const [from, to] = flowShell(state.doc, $end.before());
    tr = tr.delete(from, to);
    tr = tr.setSelection(TT.TextSelection.create(tr.doc, tr.mapping.map(next + 1)));
  } else {
    let [from, to] = flowShell(state.doc, next);
    let kids = TT.Fragment.empty;
    if ($next.parent.type.name === 'listItem' && !$next.index() && $next.parent.childCount > 1) {
      kids = $next.parent.content.cut($next.nodeAfter.nodeSize);
      [from, to] = flowShell(state.doc, $next.before());
    }
    let depth = $end.depth;
    while (depth > 1 && !['listItem', 'callout'].includes($end.node(depth - 1).type.name)) depth -= 1;
    tr = tr.delete(from, to);
    if (kids.size) tr = tr.insert($end.after(depth), kids);
    if (words.size) tr = tr.insert(end, $end.parent.type.name === 'heading' ? flowPlainBreaks(words) : words);
    tr = tr.setSelection(TT.TextSelection.create(tr.doc, end));
  }
  view.dispatch(tr.scrollIntoView());
  return true;
}

function flowCaretTo(pos) {
  const { state, view } = FLOW.editor;
  view.dispatch(state.tr.setSelection(TT.TextSelection.create(state.doc, pos)).scrollIntoView());
  return true;
}

function flowJoinBack() {
  const { state } = FLOW.editor;
  const { $from, empty } = state.selection;
  if (!empty || !$from.depth || !$from.parent.isTextblock || $from.parentOffset) return false;
  const boxed = $from.depth === 2 && $from.node(1).type.name === 'callout' && !$from.index(1);
  if ($from.depth !== 1 && !boxed) return false;
  let end = $from.before(1);
  let node = state.doc.resolve(end).nodeBefore;
  if (!node) return boxed;
  if (!boxed && node.isTextblock) return false;
  while (node && !node.isTextblock) {
    if (node.isAtom) return false;
    end -= 1;
    node = node.lastChild;
  }
  if (!node) return false;
  if (boxed && node.content.size) return flowCaretTo(end - 1);
  return flowJoinText(end - 1, $from.before());
}

function flowJoinOn() {
  const { state } = FLOW.editor;
  const { $from, empty } = state.selection;
  if (!empty || !$from.depth || !$from.parent.isTextblock || $from.parentOffset !== $from.parent.content.size) return false;
  let next = $from.after();
  let $next = state.doc.resolve(next);
  while (!$next.nodeAfter && $next.depth) {
    next = $next.after();
    $next = state.doc.resolve(next);
  }
  let node = $next.nodeAfter;
  if (!node) return true;
  let boxed = false;
  while (node && !node.isTextblock) {
    if (node.isAtom) return false;
    boxed = boxed || node.type.name === 'callout';
    next += 1;
    node = node.firstChild;
  }
  if (!node) return false;
  const bare = !$from.parent.content.size;
  if (boxed ? !bare : bare && $from.node(-1).type.name === 'callout' && $from.node(-1).childCount === 1) return flowCaretTo(next + 1);
  return flowJoinText($from.pos, next);
}

function flowBackKey() {
  return flowCalloutUnwrap() || flowFigureEdge(-1) || flowJoinBack();
}

function flowDeleteKey() {
  return flowFigureEdge(1) || flowJoinOn();
}

function flowPickedEnd() {
  const { doc, selection } = FLOW.editor.state;
  let { to } = selection;
  while (to > selection.from && /\s/.test(doc.textBetween(to - 1, to))) to -= 1;
  return to;
}

function flowAfterPaste(transactions, old, state) {
  const paste = transactions.find((tr) => tr.docChanged && tr.getMeta('uiEvent') === 'paste');
  if (!paste) return null;
  let end = 0;
  paste.mapping.maps.forEach((map, i) => map.forEach((a, b, c, to) => {
    end = Math.max(end, paste.mapping.slice(i + 1).map(to, -1));
  }));
  const $end = state.doc.resolve(Math.min(end, state.doc.content.size));
  const { $to } = old.selection;
  if ($end.depth || !$end.nodeBefore || $end.nodeBefore.type.name !== 'figureBlock') return null;
  if (!(state.selection instanceof TT.NodeSelection) && ($to.depth > 1 || $to.parentOffset < $to.parent.content.size)) return null;
  const next = $end.nodeAfter;
  const tr = state.tr;
  if (!next || next.type.name !== 'paragraph' || next.content.size) tr.insert(end, state.schema.nodes.paragraph.create());
  return tr.setSelection(TT.TextSelection.create(tr.doc, end + 1));
}

function flowBesidePicked(view) {
  const { selection, schema } = view.state;
  if (!(selection instanceof TT.NodeSelection)) return null;
  const tr = view.state.tr;
  if (selection.node.isInline) return tr.setSelection(TT.TextSelection.create(tr.doc, selection.to));
  const { nodeAfter } = selection.$to;
  if (!(nodeAfter && nodeAfter.type.name === 'paragraph' && !nodeAfter.content.size)) tr.insert(selection.to, schema.nodes.paragraph.create());
  return tr.setSelection(TT.TextSelection.create(tr.doc, selection.to + 1));
}

function flowStepAside(view) {
  const tr = flowBesidePicked(view);
  if (tr) view.dispatch(tr.scrollIntoView());
  return false;
}

function flowChipOpen() {
  const { state, view } = FLOW.editor;
  if (!(state.selection instanceof TT.NodeSelection) || state.selection.node.type.name !== 'chip') return false;
  flowChipPop(view.nodeDOM(state.selection.from), state.selection.from);
  return true;
}

function flowTypeBeside(view, text) {
  const tr = flowBesidePicked(view);
  if (!tr) return false;
  if (text.trim() || view.state.selection.node.isInline) tr.insertText(text);
  view.dispatch(tr.setMeta(FLOW_CLOSE_HISTORY, true).scrollIntoView());
  return true;
}

function flowChipPast(view, event) {
  const { selection } = view.state;
  const right = event.key === 'ArrowRight';
  const $head = selection.$head;
  if (selection instanceof TT.NodeSelection && selection.node.type.name === 'chip') {
    const rtl = getComputedStyle(view.nodeDOM(selection.from).parentElement).direction === 'rtl';
    return flowCaretTo(right === rtl ? selection.from : selection.to);
  }
  if (!selection.empty || !$head.parent.isTextblock || $head.textOffset) return false;
  if (![$head.nodeBefore, $head.nodeAfter].some((node) => node && node.type.name === 'chip')) return false;
  const rtl = getComputedStyle(view.domAtPos($head.start()).node).direction === 'rtl';
  const ahead = right !== rtl;
  const node = ahead ? $head.nodeAfter : $head.nodeBefore;
  if (!node || node.type.name !== 'chip') return false;
  return flowCaretTo($head.pos + (ahead ? 1 : -1));
}

function flowReach(view, to, extend, scroll = true) {
  const { state } = view;
  const at = Math.max(0, Math.min(state.doc.content.size, to));
  const tr = state.tr.setSelection(extend ? TT.TextSelection.between(state.doc.resolve(state.selection.anchor), state.doc.resolve(at)) : TT.TextSelection.create(state.doc, at));
  view.dispatch(scroll ? tr.scrollIntoView() : tr);
  return true;
}

function flowParagraphStep(view, dir, extend) {
  const { doc, selection } = view.state;
  const $head = selection instanceof TT.NodeSelection ? (dir < 0 ? selection.$from : selection.$to) : selection.$head;
  const inside = $head.parent.isTextblock;
  if (dir < 0 && inside && $head.parentOffset) return flowReach(view, $head.start(), extend);
  const from = doc.resolve(inside ? (dir < 0 ? $head.before() : $head.after()) : $head.pos);
  const found = TT.Selection.findFrom(from, dir, true);
  if (found) return flowReach(view, found.$head.start(), extend);
  return inside ? flowReach(view, dir < 0 ? $head.start() : $head.end(), extend) : true;
}

function flowTextSpot(view, x, y) {
  const box = view.dom.getBoundingClientRect();
  return view.posAtCoords({ left: Math.max(box.left + 2, Math.min(x, box.right - 2)), top: Math.max(box.top + 1, Math.min(y, box.bottom - 1)) });
}

function flowPageStep(view, dir, extend) {
  const scroll = $('#scroll');
  const box = scroll.getBoundingClientRect();
  const { selection } = view.state;
  const head = selection.head;
  const was = view.coordsAtPos(head);
  const held = FLOW.pageStep && FLOW.pageStep.head === head;
  const x = held ? FLOW.pageStep.x : was.left;
  const seen = was.top >= box.top && was.bottom <= box.bottom;
  const y = held ? FLOW.pageStep.y : seen ? (was.top + was.bottom) / 2 : box.top + box.height / 2;
  const before = scroll.scrollTop;
  scroll.scrollBy({ top: dir * Math.max(80, box.height - 120), behavior: 'instant' });
  const moved = Math.abs(scroll.scrollTop - before) > 1;
  const { doc } = view.state;
  const reach = (level) => {
    const spot = flowTextSpot(view, x, level);
    const $spot = spot && doc.resolve(spot.pos);
    const found = $spot && (TT.Selection.findFrom($spot, dir, true) || TT.Selection.findFrom($spot, -dir, true));
    return found && (dir < 0 ? found.head < head : found.head > head) ? found.head : null;
  };
  let to = dir < 0 ? TT.Selection.atStart(doc).head : TT.Selection.atEnd(doc).head;
  if (moved) to = reach(y) ?? reach(dir < 0 ? box.top + 60 : box.bottom - 60) ?? head;
  const goal = view.coordsAtPos(to);
  flowReach(view, to, extend, goal.top < box.top || goal.bottom > box.bottom);
  FLOW.pageStep = { head: view.state.selection.head, x, y };
  return true;
}

function flowCaretKey(view, event) {
  if (event.keyCode === 229) return flowStepAside(view);
  if (event.isComposing || event.altKey || event.metaKey) return false;
  const { key, shiftKey, ctrlKey } = event;
  if ((key === 'ArrowLeft' || key === 'ArrowRight') && !shiftKey) return flowChipPast(view, event);
  if (key === 'PageUp' || key === 'PageDown') return !ctrlKey && flowPageStep(view, key === 'PageUp' ? -1 : 1, shiftKey);
  if ((key === 'ArrowUp' || key === 'ArrowDown') && ctrlKey && !KEYS_APPLE) return flowParagraphStep(view, key === 'ArrowUp' ? -1 : 1, shiftKey);
  return false;
}

function flowMarginDrag(anchor, event) {
  const { view } = FLOW.editor;
  const scroll = $('#scroll');
  const start = { x: event.clientX, y: event.clientY };
  let last = null;
  let frame = 0;
  const paint = () => {
    frame = 0;
    const box = scroll.getBoundingClientRect();
    const edge = last.y < box.top + 30 ? -1 : last.y > box.bottom - 30 ? 1 : 0;
    if (edge) {
      scroll.scrollBy({ top: edge * 16, behavior: 'instant' });
      frame = requestAnimationFrame(paint);
    }
    const spot = flowTextSpot(view, last.x, Math.max(box.top + 4, Math.min(last.y, box.bottom - 4)));
    if (!spot) return;
    const { doc } = view.state;
    view.dispatch(view.state.tr.setSelection(TT.TextSelection.between(doc.resolve(Math.min(anchor, doc.content.size)), doc.resolve(spot.pos))));
  };
  const up = () => {
    cancelAnimationFrame(frame);
    window.removeEventListener('mousemove', move);
    window.removeEventListener('mouseup', up);
  };
  const move = (moveEvent) => {
    if (!(moveEvent.buttons & 1)) return up();
    if (!last && Math.hypot(moveEvent.clientX - start.x, moveEvent.clientY - start.y) < 4) return undefined;
    last = { x: moveEvent.clientX, y: moveEvent.clientY };
    if (!frame) frame = requestAnimationFrame(paint);
    return undefined;
  };
  window.addEventListener('mousemove', move);
  window.addEventListener('mouseup', up);
}

function flowMarginDown(event) {
  const { view } = FLOW.editor;
  if (event.shiftKey || event.detail > 1) {
    const spot = flowTextSpot(view, event.clientX, event.clientY);
    const found = spot && TT.Selection.findFrom(view.state.doc.resolve(spot.pos), 1, true);
    if (!found) return;
    if (event.shiftKey) flowReach(view, spot.pos, true, false);
    else view.dispatch(view.state.tr.setSelection(TT.TextSelection.create(view.state.doc, found.$head.start(), found.$head.end())));
    view.focus();
  } else flowCaretNear(event.clientX, event.clientY);
  flowMarginDrag(view.state.selection.anchor, event);
}

function flowOneStep(run, first = true) {
  if (FLOW.glue) return run();
  FLOW.glue = first || true;
  try {
    return run();
  } finally {
    FLOW.glue = null;
  }
}

function flowGlue(tr) {
  const glue = FLOW.glue || (FLOW.slash && FLOW.slash.step);
  if (!glue || tr.getMeta('history$') || tr.getMeta('addToHistory') === false) return true;
  tr.setMeta(FLOW_CLOSE_HISTORY, glue === true && tr.docChanged);
  if (glue !== true) tr.setMeta('appendedTransaction', glue);
  else if (tr.docChanged) FLOW.glue = tr;
  return true;
}

function flowUndo(step) {
  if (step === 'undo' && FLOW.turned === FLOW.editor.state.doc) FLOW.editor.commands.undo();
  const { doc } = FLOW.editor.state;
  do FLOW.editor.chain().focus()[step]().run();
  while (FLOW.editor.state.doc.eq(doc) && FLOW.editor.can()[step]());
}

const FlowCaret = () => TT.Extension.create({
  name: 'flowCaret',
  priority: 1100,
  addProseMirrorPlugins() {
    const base = TT.DOMSerializer.fromSchema(this.editor.schema);
    return [new TT.Plugin({
      filterTransaction: flowGlue,
      appendTransaction: flowAfterPaste,
      props: {
        clipboardTextSerializer: flowCopyText,
        clipboardSerializer: new TT.DOMSerializer({ ...base.nodes, figureBlock: flowCopyDom }, base.marks),
        handleTextInput: (view, from, to, text) => flowTypeBeside(view, text),
        handleKeyDown: flowCaretKey,
      },
    })];
  },
});
