Object.assign(ICON_SET, {
  aiPaste: '<rect x="8" y="3" width="8" height="4" rx="1.2"/><path d="M8 5H6.5A2.5 2.5 0 0 0 4 7.5v11A2.5 2.5 0 0 0 6.5 21h11a2.5 2.5 0 0 0 2.5-2.5v-11A2.5 2.5 0 0 0 17.5 5H16"/><path d="M9 13h6M9 17h4"/>',
});

const AIHUB = { node: null, kinds: null, files: false, kind: localStorage.getItem('studio.aiKind') || 'general', made: {}, checked: null, seq: 0, timer: 0, anchor: null, drag: null, picked: false, copied: false };
const AI_ROWS = '.ai-step, .ai-kinds > button, .ai-card, .ai-paste, .ai-foot';
const AI_ICONS = { general: 'sparkle', essay: 'paragraph', report: 'chart', research: 'bibliography', science: 'flask', maths: 'equation', code: 'code', letter: 'page', worksheet: 'checklist', plan: 'gantt', everything: 'stack' };
const AI_OLD_NAMES = { Everything: 'Full guide' };
const AI_HINTS = {
  general: 'Any document',
  essay: 'Argued, cited',
  report: 'Tables and charts',
  research: 'Methods, references',
  science: 'Method, data, graphs',
  maths: 'Equations, workings',
  code: 'Code, explained',
  letter: 'Letters, CVs',
  worksheet: 'Questions, answers',
  plan: 'Timelines, budgets',
  everything: 'Every feature',
};
const AI_TITLE = 'Draft with AI';
const AI_PURPOSE = 'Get a draft from any AI, formatted here.';

function aiNode() {
  if (AIHUB.node) return AIHUB.node;
  const node = h('div', { id: 'aiHub', role: 'dialog', 'aria-label': AI_TITLE, hidden: true });
  document.body.append(node);
  document.addEventListener('mousedown', (event) => {
    if (node.hidden || node.classList.contains('leaving')) return;
    if (event.target.closest('#aiHub, .fp-back, .fp, #toast, .learn-card, [class^="mani"], [id^="mani"]') || (AIHUB.anchor && AIHUB.anchor.contains && AIHUB.anchor.contains(event.target))) return;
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
  if (tab === 'paste') AIHUB.copied = true;
  if (aiShown()) {
    if (AIHUB.anchor === anchor && tab !== 'paste') return aiClose();
    aiSteps();
    if (tab === 'paste') aiFocusReply();
    return;
  }
  AIHUB.anchor = anchor;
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
  aiPick(AIHUB.kind, false);
  if (tab === 'paste') aiFocusReply();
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
  const left = Math.max(12, (window.innerWidth - box.width) / 2);
  const top = Math.max(12, Math.min((window.innerHeight - box.height) * 0.42, window.innerHeight - box.height - 12));
  node.style.left = `${left / k}px`;
  node.style.top = `${top / k}px`;
  node.style.bottom = 'auto';
  node.dataset.side = 'down';
}

window.addEventListener('resize', () => {
  if (aiShown() && !aiPhone()) aiPlace();
});

window.addEventListener('focus', () => {
  if (aiShown() && AIHUB.copied && !(AIHUB.reply || '').trim()) aiFocusReply();
});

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
      const reply = AIHUB.node.querySelector('.ai-reply');
      if (reply) AIHUB.reply = reply.value;
      aiRender();
      if (!aiPhone()) aiPlace();
      aiPick(AIHUB.kind, false);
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

function aiStepHead(number, title) {
  return h('div', { class: 'ai-step-head' }, h('span', { class: 'ai-num', 'aria-hidden': 'true', html: `<b>${number}</b>${icon('check', 14)}` }), h('h3', { text: title }));
}

function aiRender() {
  const node = aiNode();
  const close = h('button', { type: 'button', class: 'round small ai-close', title: 'Close', 'aria-label': 'Close', html: icon('close', 16), onclick: aiClose });
  const head = h('div', { class: 'ai-head' }, h('div', { class: 'ai-heading' }, h('h2', { class: 'ai-title', text: AI_TITLE }), h('p', { class: 'ai-purpose', text: AI_PURPOSE })), close);
  const one = h('section', { class: 'ai-step', 'data-step': '1' }, aiStepHead(1, 'Pick a type'), aiKindGrid());
  const two = h('section', { class: 'ai-step', 'data-step': '2' }, aiStepHead(2, 'Copy the prompt'), h('p', { class: 'ai-sub', text: 'Works with any AI chat' }), aiCard());
  const three = h('section', { class: 'ai-step', 'data-step': '3' }, aiStepHead(3, 'Paste the answer'), ...aiPastePane());
  node.replaceChildren(head, h('div', { class: 'ai-body' }, one, h('div', { class: 'ai-side' }, two, three)));
  aiSteps();
}

function aiSteps() {
  if (!AIHUB.node) return;
  const reply = (AIHUB.reply || '').trim();
  const now = reply || AIHUB.copied ? 3 : AIHUB.picked ? 2 : 1;
  AIHUB.node.querySelectorAll('.ai-step').forEach((step) => {
    const number = Number(step.dataset.step);
    step.classList.toggle('on', number === now);
    step.classList.toggle('done', number < now);
    if (number === now) step.setAttribute('aria-current', 'step');
    else step.removeAttribute('aria-current');
  });
}

function aiKindGrid() {
  const kinds = h(
    'div',
    { class: 'ai-kinds', role: 'radiogroup', 'aria-label': "What you're making" },
    (AIHUB.kinds || []).map((item) =>
      h(
        'button',
        {
          type: 'button',
          class: `list-row${item.id === AIHUB.kind ? ' on' : ''}`,
          role: 'radio',
          tabindex: item.id === AIHUB.kind ? '0' : '-1',
          'aria-checked': String(item.id === AIHUB.kind),
          'data-kind': item.id,
          html: icon(AI_ICONS[item.id] || 'page', 18),
          onclick: () => aiPick(item.id),
        },
        h('span', { class: 'ai-kind-text' }, h('b', { text: AI_OLD_NAMES[item.name] || item.name }), h('small', { text: AI_HINTS[item.id] || '' })),
      ),
    ),
  );
  if (!AIHUB.kinds) kinds.classList.add('busy');
  kinds.addEventListener('keydown', aiKindKeys);
  return kinds;
}

function aiKindKeys(event) {
  const buttons = [...event.currentTarget.querySelectorAll(':scope > button')];
  const at = buttons.indexOf(document.activeElement);
  if (at < 0) return;
  const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: 2, ArrowUp: -2 }[event.key];
  let next = step === undefined ? (event.key === 'Home' ? 0 : event.key === 'End' ? buttons.length - 1 : -1) : at + step;
  if (next === -1 && step === undefined) return;
  event.preventDefault();
  next = Math.max(0, Math.min(buttons.length - 1, next));
  buttons[next].focus();
  aiPick(buttons[next].dataset.kind);
}

function aiKindName(ident) {
  const item = (AIHUB.kinds || []).find((entry) => entry.id === ident);
  const name = item ? AI_OLD_NAMES[item.name] || item.name : '';
  if (!name || ident === 'general') return 'Prompt for any document';
  if (ident === 'everything') return 'Full guide prompt';
  return `${name} prompt`;
}

function aiCard() {
  const made = AIHUB.made[AIHUB.kind];
  const name = h('b', { class: 'ai-name', text: aiKindName(AIHUB.kind) });
  const copyText = h('button', { type: 'button', class: 'pill solid ai-copy-text', disabled: !made, html: `${icon('copy', 16)}<span>Copy prompt</span>`, onclick: () => aiCopyText(copyText) });
  const copyFile = h('button', { type: 'button', class: 'pill soft ai-copy-file', disabled: !made, html: `${icon('file', 16)}<span>Copy as file</span>`, hidden: !AIHUB.files, onclick: () => aiCopyFile(copyFile) });
  const card = h(
    'div',
    { class: `ai-card${made ? '' : ' busy'}`, title: 'Drag into a chat', 'data-kind': AIHUB.kind },
    h('div', { class: 'ai-card-top' }, h('span', { class: 'ai-doc', html: `${icon('file', 22)}<i>TXT</i>` }), h('span', { class: 'ai-label' }, name), h('span', { class: 'ai-grip', html: icon('grip', 15) })),
    h('span', { class: 'ai-actions' }, copyText, copyFile),
  );
  aiDraggable(card);
  return card;
}

async function aiPick(ident, user = true) {
  if (!AIHUB.node) return;
  AIHUB.kind = ident;
  if (user) AIHUB.picked = true;
  localStorage.setItem('studio.aiKind', ident);
  AIHUB.node.querySelectorAll('.ai-kinds > button').forEach((button) => {
    const on = button.dataset.kind === ident;
    button.classList.toggle('on', on);
    button.setAttribute('aria-checked', String(on));
    button.tabIndex = on ? 0 : -1;
  });
  aiSteps();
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
      .catch(() => toast('Could not load the prompt', true))
      .finally(() => delete AIHUB.loading[ident]);
  await AIHUB.loading[ident];
  if (AIHUB.made[ident] && AIHUB.kind === ident) swap();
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
  if (await aiWriteText(made.text)) aiCopiedStep(button);
  else toast('Could not copy', true);
}

function aiCopiedStep(button) {
  aiCopied(button, 'Copied');
  AIHUB.copied = true;
  aiSteps();
}

async function aiCopyFile(button) {
  const made = AIHUB.made[AIHUB.kind];
  if (!made || button.classList.contains('busy')) return;
  button.classList.add('busy');
  try {
    const answer = await api('/api/ai_copy_file', { id: made.id });
    if (answer.error) throw new Error(answer.error);
    aiCopiedStep(button);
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
  const reply = h('textarea', { class: 'ai-reply', spellcheck: 'false', 'aria-label': "The AI's answer", placeholder: 'Paste here (Ctrl+V)' });
  reply.value = AIHUB.reply || '';
  const grab = h('button', { type: 'button', class: 'pill soft small ai-grab', html: `${icon('aiPaste', 15)}<span>Paste</span>`, onclick: () => aiPasteClip(reply) });
  const field = h('div', { class: `ai-paste${reply.value.trim() ? ' filled' : ''}` }, reply, grab);
  reply.addEventListener('input', () => {
    AIHUB.reply = reply.value;
    field.classList.toggle('filled', Boolean(reply.value.trim()));
    aiSteps();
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
    field.classList.add('over');
  });
  reply.addEventListener('dragleave', () => field.classList.remove('over'));
  reply.addEventListener('drop', async (event) => {
    const file = [...(event.dataTransfer.files || [])].find((item) => /\.(txt|md|manicule)$/i.test(item.name) || item.type.startsWith('text/'));
    field.classList.remove('over');
    if (!file) return;
    event.preventDefault();
    event.stopPropagation();
    aiSetReply(reply, await file.text());
  });
  const state = h('div', { class: 'ai-state', 'aria-live': 'polite' });
  const issues = h('ul', { class: 'ai-issues' });
  const fixes = h('button', { type: 'button', class: 'pill ghost ai-fixes', html: `${icon('copy', 15)}<span>Copy fixes for the AI</span>`, hidden: true, onclick: () => aiCopyFixes(fixes) });
  const create = h('button', { type: 'button', class: 'pill solid ai-create', html: '<span>Create document</span>', disabled: true, onclick: aiCreate });
  if (AIHUB.checked && AIHUB.checked.reply === reply.value) setTimeout(() => aiShow(AIHUB.checked), 0);
  else if (reply.value.trim()) aiSchedule(0);
  return [field, state, issues, h('div', { class: 'ai-foot' }, fixes, create)];
}

function aiSetReply(reply, text) {
  reply.value = text;
  AIHUB.reply = text;
  reply.closest('.ai-paste').classList.toggle('filled', Boolean(text.trim()));
  aiSteps();
  aiSchedule(0);
}

async function aiPasteClip(reply) {
  try {
    const text = await navigator.clipboard.readText();
    if (text && text.trim()) return aiSetReply(reply, text);
    toast('The clipboard is empty', true);
  } catch (error) {
    reply.focus();
    toast('Press Ctrl+V to paste', 'ok');
  }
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
  const label = create.querySelector('span');
  if (!checked || checked.error) {
    state.replaceChildren(...(checked ? [h('span', { class: 'ai-chip bad', html: icon('warn', 14) }, h('span', { text: plainError(checked.error) }))] : []));
    issues.replaceChildren();
    fixes.hidden = true;
    create.disabled = true;
    label.textContent = 'Create document';
    return;
  }
  const chips = [];
  const errors = checked.errors || 0;
  chips.push(h('span', { class: 'ai-chip ai-what' }, h('b', { text: checked.title || 'Untitled document' }), h('span', { text: `${(checked.words || 0).toLocaleString()} ${checked.words === 1 ? 'word' : 'words'}` })));
  chips.push(errors ? h('span', { class: 'ai-chip bad', html: `${icon('warn', 14)}<span>${errors} ${errors === 1 ? 'problem' : 'problems'}</span>` }) : h('span', { class: 'ai-chip ok', html: `${icon('check', 14)}<span>Ready</span>` }));
  if (checked.fixes.length) chips.push(h('span', { class: 'ai-chip', html: `${icon('sparkle', 14)}<span>${checked.fixes.length} fixed</span>` }));
  if (checked.slots.length) chips.push(h('span', { class: 'ai-chip', html: `${icon('image', 14)}<span>${checked.slots.length} ${checked.slots.length === 1 ? 'picture' : 'pictures'} to add</span>` }));
  state.replaceChildren(...chips);
  const shown = checked.problems.slice(0, 4);
  issues.replaceChildren(...shown.map((item) => h('li', { class: item.kind }, h('b', { text: item.line ? `Line ${item.line}` : 'File' }), h('span', { text: item.message.replace(/\s*\(write the (student|writer)'s own text there, or delete the block\)/, '') }))));
  if (checked.problems.length > shown.length) issues.append(h('li', { class: 'more', text: `${checked.problems.length - shown.length} more` }));
  fixes.hidden = !checked.message;
  create.disabled = false;
  label.textContent = errors ? 'Create anyway' : 'Create document';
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
    AIHUB.copied = false;
    AIHUB.picked = false;
    aiClose();
    if (typeof galleryNode === 'function' && document.getElementById('gallery')) conceal(document.getElementById('gallery'));
    load(state);
  } catch (error) {
    toast(error.message || 'Could not create the document', true);
  } finally {
    create.classList.remove('busy');
  }
}


function aiLesson() {
  if (typeof LEARN_LESSONS === 'undefined' || LEARN_LESSONS.some((lesson) => lesson.id === 'ai')) return;
  LEARN_LESSONS.push({
    id: 'ai',
    title: 'Draft with AI',
    time: '1 min',
    end: 'Your draft opens as a normal document',
    steps: [
      {
        id: 'kind',
        guide: () => ({ at: 'aiKind', text: 'Pick what you are making' }),
        done: () => Boolean(AIHUB.picked),
        said: '',
        show: async (hand) => {
          await hand.point('aiKind', 'Pick what you are making');
          await aiPick(document.querySelector('#aiHub .ai-kinds > button').dataset.kind);
        },
      },
      {
        id: 'copy',
        guide: () => ({ at: 'aiCopy', text: 'Copy the prompt and paste it into any AI chat' }),
        done: () => Boolean(AIHUB.copied),
        said: 'Prompt copied',
        show: async (hand) => {
          await hand.press('aiCopy');
        },
      },
      {
        id: 'paste',
        guide: () => ({ at: 'aiPaste', text: 'Copy the answer and paste it here' }),
        done: () => Boolean((AIHUB.reply || '').trim()),
        said: '',
      },
    ],
  });
  if (typeof learnHomePaint === 'function') learnHomePaint();
}

window.addEventListener('load', aiLesson);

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
