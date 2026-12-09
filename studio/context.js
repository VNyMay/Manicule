function ctxOpen(event, items) {
  const shown = items.filter(Boolean);
  if (!shown.length) return;
  event.preventDefault();
  event.stopPropagation();
  closeMenu();
  if (typeof flowPopClose === 'function' && typeof FLOW !== 'undefined' && FLOW.pop) flowPopClose();
  const anchor = h('span', { class: 'ctx-anchor', style: `left:${event.clientX}px;top:${event.clientY}px` });
  document.body.append(anchor);
  showMenu(anchor, shown.map((item, at) => ({ value: String(at), label: item.label, style: item.danger ? 'color:var(--danger)' : '' })), '', (value) => shown[Number(value)].run());
  anchor.remove();
  const node = openMenu && openMenu.node;
  if (!node) return;
  node.classList.add('ctx-menu');
  node.querySelectorAll('.menu-list button.active').forEach((button) => button.classList.remove('active'));
  const k = UI.size || 1;
  const box = node.getBoundingClientRect();
  const left = event.clientX + box.width > innerWidth - 8 ? Math.max(8, event.clientX - box.width) : event.clientX;
  const top = event.clientY + box.height > innerHeight - 8 ? Math.max(8, event.clientY - box.height) : event.clientY;
  node.style.left = `${left / k}px`;
  node.style.top = `${top / k}px`;
  node.style.transformOrigin = `${(event.clientX - left) / k}px ${(event.clientY - top) / k}px`;
  node.tabIndex = -1;
  node.focus({ preventScroll: true });
}

async function ctxPaste() {
  const view = FLOW.editor.view;
  FLOW.editor.commands.focus();
  try {
    const items = navigator.clipboard.read ? await navigator.clipboard.read() : [];
    for (const item of items) {
      if (item.types.includes('text/html')) {
        const html = await (await item.getType('text/html')).text();
        if (view.pasteHTML(html)) return;
      }
    }
    const text = await navigator.clipboard.readText();
    if (text) view.pasteText(text);
  } catch (error) {
    toast('Press Ctrl+V to paste');
  }
}

function ctxEditor(event) {
  if (!FLOW.on || !FLOW.editor || event.target.closest('.fb-bar, .sheet, .fchip, input, textarea')) return null;
  const { view } = FLOW.editor;
  const { from, to, empty } = view.state.selection;
  const spot = view.posAtCoords({ left: event.clientX, top: event.clientY });
  const inside = spot && spot.pos >= from && spot.pos <= to;
  if (!empty && !inside && spot) FLOW.editor.chain().setTextSelection(spot.pos).run();
  else if (empty && spot) FLOW.editor.chain().setTextSelection(spot.pos).run();
  FLOW.editor.commands.focus(null, { scrollIntoView: false });
  const picked = !FLOW.editor.state.selection.empty;
  const copy = (kind) => () => {
    FLOW.editor.commands.focus(null, { scrollIntoView: false });
    document.execCommand(kind);
  };
  return [
    picked && { label: 'Cut', run: copy('cut') },
    picked && { label: 'Copy', run: copy('copy') },
    { label: 'Paste', run: ctxPaste },
    picked && typeof flowNoteAdd === 'function' && { label: 'Comment', run: () => flowNoteAdd() },
    picked && typeof flowLinkPop === 'function' && { label: 'Link', run: () => flowLinkPop(flowCaretAnchor()) },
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
          toast('Copied');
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
  return essayCardActions(card, card.dataset.path, S.startState || {});
}

function ctxInit() {
  document.addEventListener('contextmenu', (event) => {
    if (event.shiftKey) return;
    const target = event.target;
    if (!target.closest) return;
    if (target.closest('input, textarea, [contenteditable=true]:not(.ProseMirror), .ProseMirror [contenteditable=true]')) return;
    const items = (target.closest('#recent') && ctxCard(event)) || (target.closest('.tk-card') && ctxThink(event)) || (target.closest('.sh-thumb') && ctxShape(event)) || (target.closest('.ProseMirror') && ctxEditor(event));
    if (items) ctxOpen(event, items);
    else event.preventDefault();
  });
}

ctxInit();
