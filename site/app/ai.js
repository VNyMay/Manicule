const AIHUB = { node: null, kinds: null, files: false, kind: localStorage.getItem('studio.aiKind') || 'general', made: {}, tab: 'ask', checked: null, seq: 0, timer: 0, anchor: null, drag: null };
const AI_ROWS = '.ai-tabs, .ai-kinds > button, .ai-card, .ai-reply, .ai-foot';
const AI_ICONS = { general: 'sparkle', essay: 'paragraph', report: 'chart', research: 'bibliography', science: 'flask', maths: 'equation', code: 'code', letter: 'page', worksheet: 'checklist', plan: 'gantt', everything: 'stack' };
const AI_OLD_NAMES = { Everything: 'Full guide' };

function aiNode() {
  if (AIHUB.node) return AIHUB.node;
  const node = h('div', { id: 'aiHub', role: 'dialog', 'aria-label': 'AI help', hidden: true });
  document.body.append(node);
  document.addEventListener('mousedown', (event) => {
    if (node.hidden || node.classList.contains('leaving')) return;
    if (event.target.closest('#aiHub, .fp-back, .fp, #toast') || (AIHUB.anchor && AIHUB.anchor.contains && AIHUB.anchor.contains(event.target))) return;
    aiClose();
  });
  layer(() => !node.hidden && !node.classList.contains('leaving'), aiClose);
  AIHUB.node = node;
  return node;
}

function aiPhone() {
  return typeof phoneOn === 'function' && phoneOn();
}

function aiShown() {
  return Boolean(AIHUB.node) && !AIHUB.node.hidden && !AIHUB.node.classList.contains('leaving');
}

async function aiOpen(anchor = null, tab = 'ask') {
  const node = aiNode();
  if (aiShown()) {
    if (AIHUB.tab === tab && AIHUB.anchor === anchor) return aiClose();
    AIHUB.tab = tab;
    aiRender();
    return;
  }
  AIHUB.anchor = anchor;
  AIHUB.tab = tab;
  if (!AIHUB.kinds) aiKinds();
  if (anchor && anchor.classList) anchor.classList.add('open');
  aiRender();
  node.style.zIndex = String(popLayer(anchor && anchor.nodeType ? anchor : document.body, 70));
  if (aiPhone()) {
    ['left', 'top', 'bottom', 'animation-name'].forEach((key) => node.style.removeProperty(key));
    node.dataset.side = 'up';
    reveal(node);
  } else {
    node.style.animationName = 'none';
    reveal(node);
    aiPlace();
    menuGrow(node, anchor && anchor.getBoundingClientRect ? anchor : null, AI_ROWS);
  }
  if (AIHUB.tab === 'ask') aiPick(AIHUB.kind, false);
  else aiFocusReply();
}

function aiClose() {
  if (!AIHUB.node) return;
  clearTimeout(AIHUB.timer);
  if (AIHUB.anchor && AIHUB.anchor.classList) AIHUB.anchor.classList.remove('open');
  conceal(AIHUB.node);
}

function aiPlace() {
  const node = AIHUB.node;
  const k = UI.size || 1;
  const box = node.getBoundingClientRect();
  const anchor = AIHUB.anchor && AIHUB.anchor.isConnected && AIHUB.anchor.getBoundingClientRect ? AIHUB.anchor.getBoundingClientRect() : null;
  const tall = 560 * k;
  let left = (window.innerWidth - box.width) / 2;
  let top = Math.max(16, window.innerHeight * 0.12);
  let bottom = null;
  if (anchor && anchor.width) {
    left = anchor.left + anchor.width / 2 - box.width / 2;
    if (window.innerHeight - anchor.bottom >= tall || window.innerHeight - anchor.bottom > anchor.top) top = anchor.bottom + 10;
    else bottom = Math.max(12, window.innerHeight - anchor.top + 10);
  }
  left = Math.max(12, Math.min(left, window.innerWidth - box.width - 12));
  node.style.left = `${left / k}px`;
  node.style.top = bottom === null ? `${Math.max(12, Math.min(top, window.innerHeight - box.height - 12)) / k}px` : 'auto';
  node.style.bottom = bottom === null ? 'auto' : `${bottom / k}px`;
  node.dataset.side = bottom === null ? 'down' : 'up';
}

function aiKinds() {
  AIHUB.kindsLoad = AIHUB.kindsLoad || api('/api/ai_kinds')
    .then((answer) => {
      AIHUB.kinds = answer.items || [];
      AIHUB.files = Boolean(answer.files);
    })
    .catch(() => {
      AIHUB.kinds = [];
      AIHUB.kindsLoad = null;
    })
    .then(() => {
      if (!AIHUB.kinds.some((item) => item.id === AIHUB.kind)) AIHUB.kind = 'general';
      if (!aiShown()) return;
      aiRender();
      if (!aiPhone()) aiPlace();
      if (AIHUB.tab === 'ask') aiPick(AIHUB.kind, false);
    });
  return AIHUB.kindsLoad;
}

function aiWarm() {
  if (!AIHUB.kinds) aiKinds();
  const ident = AIHUB.kind;
  AIHUB.loading = AIHUB.loading || {};
  if (AIHUB.made[ident] || AIHUB.loading[ident]) return;
  AIHUB.loading[ident] = api('/api/ai_prompt', { id: ident })
    .then((made) => {
      if (!made.error) AIHUB.made[ident] = made;
    })
    .catch(() => null)
    .finally(() => delete AIHUB.loading[ident]);
}

window.addEventListener('load', () => setTimeout(() => (window.requestIdleCallback || setTimeout)(() => aiWarm()), 2500));

function aiRender() {
  const node = aiNode();
  const tabs = segmented(
    [
      { value: 'ask', label: 'Ask an AI' },
      { value: 'paste', label: 'Paste reply' },
    ],
    AIHUB.tab,
    (value) => {
      AIHUB.tab = value;
      aiBody();
    },
  );
  tabs.classList.add('ai-tabs');
  node.replaceChildren(
    h('div', { class: 'ai-head' }, h('span', { class: 'ai-title', html: `${icon('sparkle', 17)}<span>AI help</span>` }), h('button', { type: 'button', class: 'round small ai-close', title: 'Close', 'aria-label': 'Close', html: icon('close', 16), onclick: aiClose })),
    tabs,
    h('div', { class: 'ai-body' }),
  );
  aiBody(false);
}

function aiBody(animate = true) {
  const body = AIHUB.node.querySelector('.ai-body');
  const before = body.offsetHeight;
  body.replaceChildren(...(AIHUB.tab === 'ask' ? aiAskPane() : aiPastePane()));
  body.dataset.tab = AIHUB.tab;
  if (animate && AIHUB.tab === 'ask') aiPick(AIHUB.kind, false);
  else if (animate) aiFocusReply();
  if (!animate || motionCalm()) return;
  const after = body.offsetHeight;
  if (before && after && before !== after) body.animate([{ height: `${before}px` }, { height: `${after}px` }], { duration: 260, easing: MOTION_EASE });
  body.querySelectorAll(AI_ROWS.replace('.ai-tabs, ', '')).forEach((row, index) => row.animate([{ opacity: 0, transform: 'translateY(6px) scale(0.97)' }, { opacity: 1, transform: 'none' }], { duration: 280, delay: Math.min(index, 8) * 14, easing: MOTION_EASE, fill: 'backwards' }));
}

function aiAskPane() {
  const kinds = h(
    'div',
    { class: 'ai-kinds', role: 'radiogroup', 'aria-label': 'What are you making?' },
    (AIHUB.kinds || []).map((item) =>
      h(
        'button',
        {
          type: 'button',
          class: `list-row${item.id === AIHUB.kind ? ' on' : ''}`,
          role: 'radio',
          'aria-checked': String(item.id === AIHUB.kind),
          'data-kind': item.id,
          html: icon(AI_ICONS[item.id] || 'page', 16),
          onclick: () => aiPick(item.id),
        },
        h('span', { text: AI_OLD_NAMES[item.name] || item.name }),
      ),
    ),
  );
  return [h('div', { class: 'group-title', text: 'What are you making?' }), kinds, aiCard()];
}

function aiCard() {
  const made = AIHUB.made[AIHUB.kind];
  const name = h('b', { class: 'ai-name', text: made ? made.file : '' });
  const meta = h('span', { class: 'ai-meta', text: made ? `${made.words.toLocaleString()} words` : '' });
  const copyText = h('button', { type: 'button', class: 'pill soft small ai-copy-text', html: `${icon('copy', 15)}<span>Copy text</span>`, onclick: () => aiCopyText(copyText) });
  const copyFile = h('button', { type: 'button', class: 'pill soft small ai-copy-file', html: `${icon('file', 15)}<span>Copy file</span>`, hidden: !AIHUB.files, onclick: () => aiCopyFile(copyFile) });
  const card = h(
    'div',
    { class: `ai-card${made ? '' : ' busy'}`, title: 'Drag into a chat', 'data-kind': AIHUB.kind },
    h('span', { class: 'ai-grip', html: icon('grip', 15) }),
    h('span', { class: 'ai-doc', html: `${icon('file', 22)}<i>TXT</i>` }),
    h('span', { class: 'ai-label' }, name, meta),
    h('span', { class: 'ai-actions' }, copyText, copyFile),
  );
  aiDraggable(card);
  return card;
}

async function aiPick(ident, user = true) {
  if (!AIHUB.node) return;
  AIHUB.kind = ident;
  localStorage.setItem('studio.aiKind', ident);
  AIHUB.node.querySelectorAll('.ai-kinds > button').forEach((button) => {
    const on = button.dataset.kind === ident;
    button.classList.toggle('on', on);
    button.setAttribute('aria-checked', String(on));
  });
  const swap = () => {
    const old = AIHUB.node.querySelector('.ai-card');
    if (!old) return;
    const next = aiCard();
    old.replaceWith(next);
    if (user && !motionCalm()) next.animate([{ opacity: 0.4, transform: 'scale(0.985)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: MOTION_EASE });
  };
  if (AIHUB.made[ident]) return swap();
  swap();
  AIHUB.loading = AIHUB.loading || {};
  if (!AIHUB.loading[ident])
    AIHUB.loading[ident] = api('/api/ai_prompt', { id: ident })
      .then((made) => {
        if (made.error) throw new Error(made.error);
        AIHUB.made[ident] = made;
      })
      .catch(() => toast('Could not load the guide', true))
      .finally(() => delete AIHUB.loading[ident]);
  await AIHUB.loading[ident];
  if (AIHUB.made[ident] && AIHUB.kind === ident && AIHUB.tab === 'ask') swap();
}

function aiCopied(button, label) {
  if (!button.idle) button.idle = button.innerHTML;
  const swap = (html) => {
    button.innerHTML = html;
    if (!motionCalm()) [...button.children].forEach((child) => child.animate([{ opacity: 0, transform: 'translateY(3px)' }, { opacity: 1, transform: 'none' }], { duration: 200, easing: MOTION_EASE }));
  };
  button.classList.add('done');
  swap(`${icon('check', 15)}<span>${label}</span>`);
  clearTimeout(button.doneTimer);
  button.doneTimer = setTimeout(() => {
    button.classList.remove('done');
    swap(button.idle);
    button.idle = '';
  }, 1500);
}

async function aiWriteText(text) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch (error) {
    const area = h('textarea', { style: 'position:fixed;opacity:0;pointer-events:none' });
    area.value = text;
    document.body.append(area);
    area.select();
    const done = document.execCommand('copy');
    area.remove();
    return done;
  }
}

async function aiCopyText(button) {
  const made = AIHUB.made[AIHUB.kind];
  if (!made) return;
  if (await aiWriteText(made.text)) aiCopied(button, 'Copied');
  else toast('Could not copy', true);
}

async function aiCopyFile(button) {
  const made = AIHUB.made[AIHUB.kind];
  if (!made || button.classList.contains('busy')) return;
  button.classList.add('busy');
  try {
    const answer = await api('/api/ai_copy_file', { id: made.id });
    if (answer.error) throw new Error(answer.error);
    aiCopied(button, 'Copied');
  } catch (error) {
    toast(error.message || 'Could not copy', true);
  } finally {
    button.classList.remove('busy');
  }
}

function aiNative() {
  return Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api.drag_files === 'function');
}

function aiDraggable(card) {
  card.draggable = !aiNative() && !aiPhone();
  card.addEventListener('dragstart', (event) => {
    const made = AIHUB.made[AIHUB.kind];
    if (!made || aiNative()) {
      event.preventDefault();
      return;
    }
    event.dataTransfer.effectAllowed = 'copy';
    event.dataTransfer.setData('DownloadURL', `text/plain:${made.file}:${location.origin}/api/ai_file?id=${encodeURIComponent(made.id)}`);
    event.dataTransfer.setData('text/plain', made.text);
    card.classList.add('dragging');
  });
  card.addEventListener('dragend', () => card.classList.remove('dragging'));
  card.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || event.target.closest('button') || !aiNative()) return;
    AIHUB.drag = { x: event.clientX, y: event.clientY, card };
  });
}

window.addEventListener('pointermove', (event) => {
  const drag = AIHUB.drag;
  if (!drag || !(event.buttons & 1)) {
    AIHUB.drag = null;
    return;
  }
  if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) < 6) return;
  AIHUB.drag = null;
  const made = AIHUB.made[AIHUB.kind];
  if (!made || !aiNative()) return;
  drag.card.classList.add('dragging');
  Promise.resolve(window.pywebview.api.drag_files([made.path]))
    .catch(() => null)
    .finally(() => drag.card.classList.remove('dragging'));
});

window.addEventListener('pointerup', () => (AIHUB.drag = null));

function aiPastePane() {
  const reply = h('textarea', { class: 'ai-reply', spellcheck: 'false', placeholder: "Paste the AI's reply" });
  reply.value = AIHUB.reply || '';
  reply.addEventListener('input', () => {
    AIHUB.reply = reply.value;
    aiSchedule();
  });
  reply.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      aiCreate();
    }
  });
  reply.addEventListener('dragover', (event) => {
    if (![...event.dataTransfer.types].includes('Files')) return;
    event.preventDefault();
    reply.classList.add('over');
  });
  reply.addEventListener('dragleave', () => reply.classList.remove('over'));
  reply.addEventListener('drop', async (event) => {
    const file = [...(event.dataTransfer.files || [])].find((item) => /\.(txt|md|manicule)$/i.test(item.name) || item.type.startsWith('text/'));
    reply.classList.remove('over');
    if (!file) return;
    event.preventDefault();
    event.stopPropagation();
    reply.value = await file.text();
    AIHUB.reply = reply.value;
    aiSchedule(0);
  });
  const state = h('div', { class: 'ai-state', 'aria-live': 'polite' });
  const issues = h('ul', { class: 'ai-issues' });
  const fixes = h('button', { type: 'button', class: 'pill ghost small ai-fixes', html: `${icon('copy', 15)}<span>Copy fixes for the AI</span>`, hidden: true, onclick: () => aiCopyFixes(fixes) });
  const create = h('button', { type: 'button', class: 'pill solid ai-create', html: '<span>Create</span>', disabled: true, onclick: aiCreate });
  const pane = [reply, state, issues, h('div', { class: 'ai-foot' }, fixes, create)];
  if (AIHUB.checked && AIHUB.checked.reply === reply.value) setTimeout(() => aiShow(AIHUB.checked), 0);
  else if (reply.value.trim()) aiSchedule(0);
  return pane;
}

function aiFocusReply() {
  const reply = AIHUB.node && AIHUB.node.querySelector('.ai-reply');
  if (reply) requestAnimationFrame(() => reply.focus({ preventScroll: true }));
}

function aiSchedule(delay = 260) {
  clearTimeout(AIHUB.timer);
  AIHUB.timer = setTimeout(aiCheck, delay);
}

async function aiCheck() {
  const reply = AIHUB.reply || '';
  const seq = ++AIHUB.seq;
  if (!reply.trim()) {
    AIHUB.checked = null;
    aiShow(null);
    return;
  }
  let answer;
  try {
    answer = await api('/api/ai_check', { text: reply });
  } catch (error) {
    answer = { error: 'Could not read the reply' };
  }
  if (seq !== AIHUB.seq) return;
  AIHUB.checked = { ...answer, reply };
  aiShow(AIHUB.checked);
}

function aiShow(checked) {
  if (!AIHUB.node) return;
  const state = AIHUB.node.querySelector('.ai-state');
  const issues = AIHUB.node.querySelector('.ai-issues');
  const fixes = AIHUB.node.querySelector('.ai-fixes');
  const create = AIHUB.node.querySelector('.ai-create');
  if (!state) return;
  if (!checked || checked.error) {
    state.replaceChildren(...(checked ? [h('span', { class: 'ai-chip bad', html: icon('warn', 14) }, h('span', { text: plainError(checked.error) }))] : []));
    issues.replaceChildren();
    fixes.hidden = true;
    create.disabled = true;
    return;
  }
  const chips = [];
  const errors = checked.errors || 0;
  chips.push(errors ? h('span', { class: 'ai-chip bad', html: `${icon('warn', 14)}<span>${errors} ${errors === 1 ? 'problem' : 'problems'}</span>` }) : h('span', { class: 'ai-chip ok', html: `${icon('check', 14)}<span>Ready</span>` }));
  if (checked.fixes.length) chips.push(h('span', { class: 'ai-chip', html: `${icon('sparkle', 14)}<span>${checked.fixes.length} fixed</span>` }));
  if (checked.slots.length) chips.push(h('span', { class: 'ai-chip', html: `${icon('image', 14)}<span>${checked.slots.length} ${checked.slots.length === 1 ? 'picture' : 'pictures'} to add</span>` }));
  state.replaceChildren(...chips);
  const shown = checked.problems.slice(0, 4);
  issues.replaceChildren(...shown.map((item) => h('li', { class: item.kind }, h('b', { text: item.line ? `Line ${item.line}` : 'File' }), h('span', { text: item.message.replace(/\s*\(write the (student|writer)'s own text there, or delete the block\)/, '') }))));
  if (checked.problems.length > shown.length) issues.append(h('li', { class: 'more', text: `${checked.problems.length - shown.length} more` }));
  fixes.hidden = !checked.message;
  create.disabled = false;
  if (!motionCalm()) [...state.children, ...issues.children].forEach((row, index) => row.animate([{ opacity: 0, transform: 'translateY(4px)' }, { opacity: 1, transform: 'none' }], { duration: 240, delay: index * 22, easing: MOTION_EASE, fill: 'backwards' }));
}

async function aiCopyFixes(button) {
  const checked = AIHUB.checked;
  if (!checked || !checked.message) return;
  if (await aiWriteText(checked.message)) aiCopied(button, 'Copied');
  else toast('Could not copy', true);
}

async function aiCreate() {
  const create = AIHUB.node && AIHUB.node.querySelector('.ai-create');
  const reply = AIHUB.reply || '';
  if (!create || create.disabled || !reply.trim() || create.classList.contains('busy')) return;
  create.classList.add('busy');
  try {
    const state = await api('/api/ai_open', { text: reply });
    if (state.error) throw new Error(state.error.replace(/^\w+: /, ''));
    AIHUB.reply = '';
    AIHUB.checked = null;
    aiClose();
    if (typeof galleryNode === 'function' && document.getElementById('gallery')) conceal(document.getElementById('gallery'));
    load(state);
  } catch (error) {
    toast(error.message || 'Could not create the document', true);
  } finally {
    create.classList.remove('busy');
  }
}

function aiSlotName(src) {
  const line = flowLines(src).find((item) => /^\s*slot\s*:/i.test(item));
  const has = flowLines(src).some((item) => /^\s*(src|file|path)\s*:\s*\S/i.test(item));
  return line && !has ? line.replace(/^\s*slot\s*:\s*/i, '').trim() : '';
}

function aiSlotPaint(view, node, getPos) {
  if (node.attrs.kind !== 'figure') return;
  const name = aiSlotName(node.attrs.src);
  if (!name) return;
  const piece = view.querySelector('.fb-crop');
  const width = Math.max(10, Math.min(100, typeof flowWidthOf === 'function' ? flowWidthOf(node.attrs.src) : 86));
  const slot = h(
    'div',
    { class: `ai-slot${piece ? ' over-crop' : ''}`, role: 'button', tabindex: '-1', title: 'Drop a picture or click to choose', contenteditable: 'false' },
    h('span', { class: 'ai-slot-icon', html: icon('image', 22) }),
    h('b', { text: name }),
    h('span', { class: 'ai-slot-hint', text: 'Drop the picture here' }),
  );
  slot.style.setProperty('--w', `${width}%`);
  view.classList.add('has-slot');
  if (piece) {
    piece.classList.add('slot-crop');
    piece.append(slot);
  } else {
    view.classList.remove('fb-wait', 'fb-info', 'fb-starter');
    view.replaceChildren(slot);
  }
  const fill = async (file) => {
    if (!file || !String(file.type || '').startsWith('image/')) {
      toast('Choose a picture', true);
      return;
    }
    slot.classList.add('busy');
    await aiSlotFill(getPos, file);
    slot.classList.remove('busy');
  };
  slot.addEventListener('mousedown', (event) => {
    event.preventDefault();
    event.stopPropagation();
  });
  slot.addEventListener('click', async (event) => {
    event.preventDefault();
    event.stopPropagation();
    const [file] = (await chooseFiles({ accept: 'image/*', title: name, action: 'Insert', bytes: true })) || [];
    if (file) fill(file);
  });
  slot.addEventListener('dragenter', (event) => {
    if (![...event.dataTransfer.types].includes('Files')) return;
    event.preventDefault();
    slot.classList.add('over');
  });
  slot.addEventListener('dragover', (event) => {
    if (![...event.dataTransfer.types].includes('Files')) return;
    event.preventDefault();
    event.stopPropagation();
    event.dataTransfer.dropEffect = 'copy';
    slot.classList.add('over');
  });
  slot.addEventListener('dragleave', (event) => {
    if (!slot.contains(event.relatedTarget)) slot.classList.remove('over');
  });
  slot.addEventListener('drop', (event) => {
    event.preventDefault();
    event.stopPropagation();
    slot.classList.remove('over');
    fill([...(event.dataTransfer.files || [])].find((file) => file.type.startsWith('image/')));
  });
}

async function aiSlotFill(getPos, file) {
  const path = await upload(file);
  if (!path) return false;
  const pos = getPos();
  const node = typeof pos === 'number' ? FLOW.editor.state.doc.nodeAt(pos) : null;
  if (!node || node.type.name !== 'figureBlock' || !aiSlotName(node.attrs.src)) return false;
  const lines = flowLines(node.attrs.src).map((line) => (/^\s*slot\s*:/i.test(line) ? `src: ${path}` : line));
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(pos, null, { ...node.attrs, src: lines.join('\n') }));
  return true;
}
