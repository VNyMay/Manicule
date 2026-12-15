function ctxOpen(event, items) {
  const listed = items.filter(Boolean);
  const shown = [...listed.filter((item) => !item.danger), ...listed.filter((item) => item.danger)];
  if (!shown.length) return;
  event.preventDefault();
  event.stopPropagation();
  closeMenu();
  if (typeof flowPopClose === 'function' && typeof FLOW !== 'undefined' && FLOW.pop) flowPopClose();
  const anchor = h('span', { class: 'ctx-anchor', style: `left:${event.clientX}px;top:${event.clientY}px` });
  document.body.append(anchor);
  showMenu(anchor, shown.map((item, at) => ({ value: String(at), label: item.label, hint: item.hint, icon: item.icon, disabled: item.disabled, rule: item.rule, danger: item.danger, style: item.strong ? 'font-weight:700' : '' })), '', (value) => shown[Number(value)].run());
  anchor.remove();
  const node = openMenu && openMenu.node;
  if (!node) return;
  node.style.animationName = 'none';
  node.style.maxHeight = '';
  node.classList.add('ctx-menu');
  node.querySelectorAll('.menu-list button.active').forEach((button) => button.classList.remove('active'));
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

function ctxEditor(event) {
  if (!FLOW.on || !FLOW.editor || event.target.closest('.fb-bar, .sheet, .fchip, input, textarea')) return null;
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
  const more = [
    picked && typeof flowNoteAdd === 'function' && { label: 'Comment', hint: 'Ctrl+Alt+M', run: () => flowNoteAdd() },
    picked && typeof flowLinkPop === 'function' && { label: 'Link', hint: 'Ctrl+K', run: () => flowLinkPop(flowCaretAnchor()) },
    picked && typeof quizCanConvert === 'function' && quizCanConvert() && { label: 'Turn into questions', run: () => quizFromSelection() },
  ].filter(Boolean);
  if (more.length) more[0] = { ...more[0], rule: true };
  return [
    ...(miss ? flowSpellMenu(miss) : []),
    { label: 'Cut', hint: 'Ctrl+X', rule: Boolean(miss), disabled: !picked, run: copy('cut') },
    { label: 'Copy', hint: 'Ctrl+C', disabled: !picked, run: copy('copy') },
    { label: 'Paste', hint: 'Ctrl+V', run: ctxPaste },
    ...more,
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

function ctxShape(event) {
  const thumb = event.target.closest('.sh-thumb');
  if (!thumb || typeof SHAPE === 'undefined') return null;
  const index = [...thumb.parentNode.querySelectorAll('.sh-thumb')].indexOf(thumb);
  const page = shapePages()[index];
  return [
    { label: 'View', run: () => shapeGo(index) },
    page && {
      label: 'Copy image',
      run: async () => {
        try {
          const blob = await (await fetch(page.url)).blob();
          const png = blob.type === 'image/png' ? blob : await ctxPng(page.url);
          await navigator.clipboard.write([new ClipboardItem({ 'image/png': png })]);
          toast('Copied', 'ok');
        } catch (error) {
          toast('Could not copy the image', true);
        }
      },
    },
    SHAPE.format === 'slides' && { label: 'Export slides', run: () => shapeExportSlides() },
  ];
}

function ctxPng(url) {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => {
      const canvas = h('canvas', { width: image.naturalWidth, height: image.naturalHeight });
      canvas.getContext('2d').drawImage(image, 0, 0);
      canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('empty'))), 'image/png');
    };
    image.onerror = reject;
    image.src = url;
  });
}

function ctxCard(event) {
  const card = event.target.closest('#recent button.sheet[data-path]');
  if (!card || card.classList.contains('renaming')) return null;
  return essayCardActions(card, card.dataset.path, S.startState || {}, true);
}

function ctxInit() {
  holdOn('#recent button.sheet[data-path]:not(.renaming), .tk-card, .sh-thumb, .ProseMirror .sp-miss');
  document.addEventListener('contextmenu', (event) => {
    if (event.shiftKey) return;
    const target = event.target;
    if (!target.closest) return;
    if (target.closest('input, textarea, [contenteditable=true]:not(.ProseMirror), .ProseMirror [contenteditable=true]')) return;
    const chosen = window.getSelection();
    if (!target.closest('.ProseMirror') && chosen && !chosen.isCollapsed && chosen.containsNode(target, true)) return;
    const items = (target.closest('#recent') && ctxCard(event)) || (target.closest('.tk-card') && ctxThink(event)) || (target.closest('.sh-thumb') && ctxShape(event)) || (target.closest('.ProseMirror') && ctxEditor(event));
    if (items) ctxOpen(event, items);
    else event.preventDefault();
  });
}

ctxInit();
