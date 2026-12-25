function ctxOpen(event, items) {
  const listed = items.filter(Boolean);
  const shown = [...listed.filter((item) => !item.danger), ...listed.filter((item) => item.danger)];
  if (!shown.length) return;
  event.preventDefault();
  event.stopPropagation();
  const from = event.type !== 'contextmenu' && event.target && event.target.closest ? event.target.closest('button') : null;
  if (from && menuAgain(from)) return;
  closeMenu();
  if (typeof flowPopClose === 'function' && typeof FLOW !== 'undefined' && FLOW.pop) flowPopClose();
  const anchor = h('span', { class: 'ctx-anchor', style: `left:${event.clientX}px;top:${event.clientY}px` });
  document.body.append(anchor);
  showMenu(anchor, shown.map((item, at) => ({ value: String(at), label: item.label, hint: item.hint, icon: item.icon, disabled: item.disabled, rule: item.rule, danger: item.danger, tool: item.tool, on: item.on, swatch: item.swatch, style: item.strong ? 'font-weight:700' : '' })), '', (value) => shown[Number(value)].run());
  anchor.remove();
  const node = openMenu && openMenu.node;
  if (!node) return;
  if (from) {
    openMenu.from = from;
    popState(from, true);
  }
  node.style.animationName = 'none';
  node.style.maxHeight = `${(innerHeight - 16) / (UI.size || 1)}px`;
  node.classList.add('ctx-menu');
  node.querySelectorAll('.menu-list button.active').forEach((button) => button.classList.remove('active'));
  menuWhole(node);
  const k = UI.size || 1;
  const box = node.getBoundingClientRect();
  const left = event.clientX + box.width > innerWidth - 8 ? Math.max(8, event.clientX - box.width) : event.clientX;
  const top = event.clientY + box.height > innerHeight - 8 ? Math.max(8, event.clientY - box.height) : event.clientY;
  node.style.left = `${left / k}px`;
  node.style.top = `${top / k}px`;
  menuGrow(node, { left: event.clientX, top: event.clientY });
  node.style.transformOrigin = `${(event.clientX - left) / k}px ${(event.clientY - top) / k}px`;
  node.tabIndex = -1;
  node.focus({ preventScroll: true });
  if (!event.target.closest || !event.target.closest('.ProseMirror') || typeof FLOW === 'undefined' || !FLOW.editor) return;
  const back = () => {
    if (openMenu && openMenu.node === node) {
      requestAnimationFrame(back);
      return;
    }
    const now = document.activeElement;
    if (FLOW.on && FLOW.editor && (!now || now === document.body || node.contains(now))) FLOW.editor.commands.focus(null, { scrollIntoView: false });
  };
  requestAnimationFrame(back);
}

async function ctxPaste() {
  const view = FLOW.editor.view;
  FLOW.editor.commands.focus();
  const note = (text) => {
    if (typeof proofPasting === 'function' && !noted) proofPasting(text);
    noted = true;
  };
  let noted = false;
  try {
    const items = navigator.clipboard.read ? await navigator.clipboard.read() : [];
    for (const item of items) {
      if (item.types.includes('text/html')) {
        const html = await (await item.getType('text/html')).text();
        note(item.types.includes('text/plain') ? await (await item.getType('text/plain')).text() : new DOMParser().parseFromString(html, 'text/html').body.textContent);
        if (view.pasteHTML(html)) return;
      }
    }
    const text = await navigator.clipboard.readText();
    if (text) note(text);
    if (text) view.pasteText(text);
  } catch (error) {
    toast(pasteHint());
  }
}

function ctxWordPart(ch) {
  return Boolean(ch) && (/[\p{L}\p{N}_'-]/u.test(ch) || ch.charCodeAt(0) === 0x2019);
}

function ctxWordEdge(ch) {
  return ch === "'" || ch === '-' || ch.charCodeAt(0) === 0x2019;
}

function ctxWord(doc, pos) {
  const spot = doc.resolve(pos);
  const block = spot.parent;
  if (!block.isTextblock) return null;
  const leaf = String.fromCharCode(0xfffc);
  const text = block.textBetween(0, block.content.size, leaf, leaf);
  let a = spot.parentOffset;
  let b = spot.parentOffset;
  while (a > 0 && ctxWordPart(text[a - 1])) a -= 1;
  while (b < text.length && ctxWordPart(text[b])) b += 1;
  while (a < b && ctxWordEdge(text[a])) a += 1;
  while (b > a && ctxWordEdge(text[b - 1])) b -= 1;
  if (a === b) return null;
  return { from: spot.start() + a, to: spot.start() + b };
}

function ctxFigure(event) {
  const dom = event.target.closest('.ProseMirror .fb');
  if (!dom || !FLOW.on || !FLOW.editor || event.target.closest('.fb-bar, .fb-cap, .sheet')) return null;
  let pos = null;
  FLOW.editor.state.doc.forEach((item, offset) => {
    if (pos === null && FLOW.editor.view.nodeDOM(offset) === dom) pos = offset;
  });
  const node = pos === null ? null : FLOW.editor.state.doc.nodeAt(pos);
  if (!node || node.type.name !== 'figureBlock') return null;
  FLOW.editor.chain().setNodeSelection(pos).run();
  const act = (run) => () => {
    const now = flowSpotOf(node.attrs.uid);
    if (now !== null) run(now);
  };
  return [
    typeof annotateCan === 'function' && annotateCan(node) && { label: 'Mark up', run: act(annotateFigure) },
    { label: 'Make a copy', run: act(flowDuplicate) },
    { label: 'Delete', danger: true, run: act(flowDelete) },
  ];
}

function ctxTools() {
  const editor = FLOW.editor;
  const mark = floatbarStored('bg').toLowerCase();
  const lit = floatbarText('bg');
  return [
    { label: 'Bold', hint: 'Ctrl+B', icon: 'bold', on: editor.isActive('bold'), run: () => editor.chain().focus().toggleBold().run() },
    { label: 'Italic', hint: 'Ctrl+I', icon: 'italic', on: editor.isActive('italic'), run: () => editor.chain().focus().toggleItalic().run() },
    { label: 'Underline', hint: 'Ctrl+U', icon: 'underline', on: editor.isActive('underline'), run: () => editor.chain().focus().toggleUnderline().run() },
    { label: 'Highlight', hint: 'Ctrl+Shift+H', icon: 'fbMark', swatch: mark, on: lit.length > 0 && lit.every((item) => item === mark), run: () => floatbarApply('bg') },
    { label: 'Link', hint: 'Ctrl+K', icon: 'link', on: editor.isActive('rlink'), run: () => flowLinkPop(flowCaretAnchor()) },
    { label: 'Comment', hint: 'Ctrl+Alt+M', icon: 'note', run: () => flowNoteAdd() },
  ].map((item) => ({ ...item, tool: true }));
}

function ctxCite() {
  const editor = FLOW.editor;
  const { doc, selection } = editor.state;
  const end = TT.TextSelection.near(doc.resolve(selection.to), -1).$head;
  const said = end.parent.textBetween(0, end.parentOffset, '', String.fromCharCode(0xfffc));
  const at = end.pos - (said.length - said.trimEnd().length);
  editor.view.focus();
  editor.commands.setTextSelection(Math.max(end.start(), at));
  flowCitePop(flowCaretAnchor());
}

function ctxEditor(event) {
  if (!FLOW.on || !FLOW.editor || event.target.closest('.fb-bar, .sheet, .fchip, input, textarea')) return null;
  const figure = ctxFigure(event);
  if (figure) return figure;
  const { view } = FLOW.editor;
  const { from, to, empty } = view.state.selection;
  const spot = view.posAtCoords({ left: event.clientX, top: event.clientY });
  const inside = !empty && spot && spot.pos >= from && spot.pos <= to;
  const miss = spot && typeof flowSpellAt === 'function' ? flowSpellAt(spot.pos) : null;
  if (miss) FLOW.editor.chain().setTextSelection({ from: miss.from, to: miss.to }).run();
  else if (spot && !inside) FLOW.editor.chain().setTextSelection(ctxWord(view.state.doc, spot.pos) || spot.pos).run();
  FLOW.editor.commands.focus(null, { scrollIntoView: false });
  const picked = !FLOW.editor.state.selection.empty;
  const copy = (kind) => () => {
    FLOW.editor.commands.focus(null, { scrollIntoView: false });
    document.execCommand(kind);
  };
  return [
    ...(miss ? flowSpellMenu(miss) : []),
    ...(picked ? ctxTools() : []),
    { label: 'Cut', hint: 'Ctrl+X', disabled: !picked, run: copy('cut') },
    { label: 'Copy', hint: 'Ctrl+C', disabled: !picked, run: copy('copy') },
    { label: 'Paste', hint: 'Ctrl+V', run: ctxPaste },
    { label: 'Cite', run: ctxCite },
    picked && typeof quizCanConvert === 'function' && quizCanConvert() && { label: 'Turn into questions', run: () => quizFromSelection() },
  ];
}

function ctxThink(event) {
  const card = event.target.closest('.tk-card');
  if (!card || typeof THINK === 'undefined' || !THINK.board) return null;
  const node = thinkNode(card.dataset.id);
  if (!node) return null;
  const group = thinkPickedIds();
  const ids = group.length > 1 && group.includes(node.id) ? group : [node.id];
  if (ids.length === 1) thinkPick(ids, node.id);
  return [
    { label: 'Edit', run: () => thinkEdit(node.id) },
    ids.some((id) => thinkNode(id).kind !== 'thesis') && { label: 'Delete', danger: true, run: () => thinkDeleteMany(ids) },
  ];
}

function ctxFill(event) {
  const spot = FLOW.on && FLOW.editor && event.target.closest('.ProseMirror .sp-miss') ? FLOW.editor.view.posAtCoords({ left: event.clientX, top: event.clientY }) : null;
  const miss = spot && flowSpellAt(spot.pos);
  const shown = openMenu;
  if (!miss || miss.grammar || !shown || !spellLate(miss.word)) return;
  spellWhenReady(miss.word, () => openMenu === shown && event.target.isConnected && ctxOpen(event, ctxEditor(event)));
}

const CTX_CARDS = '#recent button.sheet[data-path], #classicHome .ch-card[data-path], #homeHero[data-path]';

function ctxCard(event) {
  const card = event.target.closest(CTX_CARDS);
  if (!card || card.classList.contains('renaming')) return null;
  return essayCardActions(card, card.dataset.path, S.startState || {}, true);
}

function ctxInit() {
  holdOn(`${CTX_CARDS}, .tk-card, .ProseMirror .sp-miss, .ProseMirror .gr-miss`);
  document.addEventListener('contextmenu', (event) => {
    if (event.shiftKey) return;
    const target = event.target;
    if (!target.closest) return;
    if (target.closest('input, textarea, [contenteditable=true]:not(.ProseMirror), .ProseMirror [contenteditable=true]')) return;
    const chosen = window.getSelection();
    if (!target.closest('.ProseMirror') && chosen && !chosen.isCollapsed && chosen.containsNode(target, true)) return;
    const items = ctxCard(event) || (target.closest('.tk-card') && ctxThink(event)) || (target.closest('.ProseMirror') && ctxEditor(event));
    if (items) ctxOpen(event, items);
    else event.preventDefault();
    ctxFill(event);
  });
}

ctxInit();
