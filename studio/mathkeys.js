const MATHKEYS = { wired: false };

function mathKeysBoard() {
  return document.querySelector('.ML__keyboard.is-visible');
}

function mathKeysHide() {
  const keyboard = window.mathVirtualKeyboard;
  if (keyboard && keyboard.visible) keyboard.hide({ animate: true });
}

function mathKeysClose() {
  const board = mathKeysBoard();
  if (!board) return;
  for (const bar of board.querySelectorAll('.MLK__toolbar')) {
    if (bar.querySelector('.mk-close')) continue;
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'mk-close';
    button.setAttribute('aria-label', 'Close keyboard');
    button.title = 'Close keyboard (Esc)';
    button.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>';
    button.addEventListener('pointerdown', (event) => event.preventDefault());
    button.addEventListener('click', mathKeysHide);
    bar.append(button);
  }
}

function mathKeysFieldFocused() {
  const active = document.activeElement;
  return Boolean(active && active.tagName === 'MATH-FIELD' && active.isConnected);
}

function mathKeysWire() {
  const keyboard = window.mathVirtualKeyboard;
  if (MATHKEYS.wired || !keyboard) return;
  MATHKEYS.wired = true;
  const watch = new MutationObserver(() => {
    if (keyboard.visible && !mathKeysFieldFocused() && !document.querySelector('math-field')) mathKeysHide();
  });
  const sync = () => {
    watch.disconnect();
    if (!keyboard.visible) return;
    watch.observe(document.body, { childList: true, subtree: true });
    requestAnimationFrame(mathKeysClose);
  };
  keyboard.addEventListener('virtual-keyboard-toggle', sync);
  keyboard.addEventListener('geometrychange', sync);
  window.addEventListener(
    'keydown',
    (event) => {
      if (event.key !== 'Escape' || !keyboard.visible) return;
      event.preventDefault();
      event.stopImmediatePropagation();
      mathKeysHide();
    },
    true,
  );
  document.addEventListener(
    'pointerdown',
    (event) => {
      if (!keyboard.visible) return;
      const path = event.composedPath();
      if (path.some((node) => node instanceof Element && (node.classList.contains('ML__keyboard') || node.classList.contains('mf-keys') || node.tagName === 'MATH-FIELD'))) return;
      mathKeysHide();
    },
    true,
  );
  document.addEventListener('focusout', (event) => {
    if (!keyboard.visible || event.target.tagName !== 'MATH-FIELD') return;
    setTimeout(() => {
      if (!mathKeysFieldFocused()) mathKeysHide();
    }, 120);
  });
}

document.addEventListener('focusin', (event) => {
  if (event.target && event.target.tagName === 'MATH-FIELD') mathKeysWire();
});

const mathBox = (x, y, size = 6.4) => `<rect class="ms-box" x="${x}" y="${y}" width="${size}" height="${size}" rx="1.4"/>`;

const MATH_COMMON = [
  { id: 'nroot', title: 'Root of any size', tex: '\\sqrt[#?]{#?}', look: `${mathBox(1.6, 2.6, 5.2)}<path d="M2.6 13.4h2.3l3.2 6.4L12 4.6h9.4"/>${mathBox(13.2, 9.6)}` },
  { id: 'bar', title: 'Bar above, for a mean', tex: '\\bar{#0}', over: true, look: '<path d="M6 4.6h12"/><path d="m7.4 9.4 9.2 10.2M16.6 9.4 7.4 19.6"/>' },
  { id: 'vector', title: 'Vector arrow', tex: '\\vec{#0}', over: true, look: '<path d="M5.4 5h13m-3.2-2.8L18.4 5l-3.2 2.8"/><path d="m7.4 11 4.6 9 4.6-9"/>' },
  { id: 'matrix', title: 'Matrix', tex: '\\begin{pmatrix}#? & #?\\\\ #? & #?\\end{pmatrix}', look: `<path d="M5.4 3.4c-3.2 5-3.2 12.2 0 17.2M18.6 3.4c3.2 5 3.2 12.2 0 17.2"/>${mathBox(6.6, 5.6, 4.6)}${mathBox(12.8, 5.6, 4.6)}${mathBox(6.6, 13.8, 4.6)}${mathBox(12.8, 13.8, 4.6)}` },
  { id: 'cases', title: 'Two cases', tex: '\\begin{cases}#? & #?\\\\ #? & #?\\end{cases}', look: `<path d="M8.4 3.2c-2.6 0-3 1.2-3 3v2.6c0 1.9-.7 3.2-2.4 3.2 1.7 0 2.4 1.3 2.4 3.2v2.6c0 1.8.4 3 3 3"/>${mathBox(11.4, 4.4, 5.4)}<path d="M19 7.1h2.6M19 16.9h2.6"/>${mathBox(11.4, 14.2, 5.4)}` },
  { id: '°', title: 'Degree (deg)', tex: '\\degree', look: '°' },
  { id: '≠', title: 'Not equal (!=)', tex: '\\ne', look: '≠' },
  { id: '≈', title: 'About equal (apr)', tex: '\\approx', look: '≈' },
];

const MATH_MET = new WeakSet();
const MATH_LONGER = [['integral', 4], ['limit', 1], ['product', 2]];

const MATH_HINT = 'Type your equation';

const MATH_WIDE = new Set(['extensible-symbol', 'operator', 'mop']);
const MATH_BARS = new Set(['|', ']', '\\vert', '\\rvert', '\\mid', '\\rbrack']);

function mathModel(field) {
  const inner = field && field._mathfield;
  return inner && inner.model ? inner.model : null;
}

function mathFlush(field) {
  const inner = field && field._mathfield;
  if (inner && inner.flushInlineShortcutBuffer) inner.flushInlineShortcutBuffer();
}

function mathHere(field) {
  const model = mathModel(field);
  if (!model) return null;
  const at = Math.max(model.position, model.anchor);
  const atom = model.at(at);
  if (!atom) return null;
  const blank = atom.type === 'placeholder' || (atom.type === 'first' && atom.isLastSibling);
  if (model.position !== model.anchor && !blank) return null;
  const script = atom.parentBranch === 'subscript' || atom.parentBranch === 'superscript';
  return { model, at, atom, blank, parent: atom.parent, branch: script ? atom.parentBranch : '', inside: Boolean(atom.parent && atom.parent !== model.root) };
}

function mathRow(atom) {
  const out = [];
  for (let node = atom; node && node.type !== 'first'; node = node.leftSibling) out.unshift(node);
  return out;
}

function mathPlain(spot) {
  const row = mathRow(spot.atom);
  if (!row.length) return false;
  if (row.every((atom) => atom.isDigit && atom.isDigit())) return true;
  if (row.length === 1) return row[0].type === 'leftright';
  return row[0].type === 'mopen' && row[row.length - 1].type === 'mclose' && row.filter((atom) => atom.type === 'mopen').length === 1;
}

function mathNamed(spot) {
  const base = spot.parent.type === 'subsup' ? spot.parent.leftSibling : spot.parent;
  return !base || (!MATH_WIDE.has(base.type) && !MATH_BARS.has(base.value));
}

function mathPick(field, model, at) {
  const atom = model.at(at);
  if (atom && atom.type === 'placeholder') field.selection = { ranges: [[at - 1, at]], direction: 'forward' };
  else field.position = at;
}

function mathSwap(field, spot) {
  field.executeCommand('moveToOpposite');
  const { model } = spot;
  const atom = model.at(Math.max(model.position, model.anchor));
  const next = atom && atom.type === 'first' && atom.rightSibling && atom.rightSibling.type === 'placeholder' ? model.offsetOf(atom.rightSibling) : 0;
  if (next) mathPick(field, model, next);
}

function mathGapIn(model, atom, branch) {
  const row = atom && atom.branch ? atom.branch(branch) : null;
  const gap = (row || []).find((item) => item.type === 'placeholder');
  return gap ? model.offsetOf(gap) : 0;
}

function mathNextGap(spot) {
  const { model, at, parent } = spot;
  if (spot.branch && MATH_WIDE.has(parent.type)) {
    for (let node = spot.atom.rightSibling; node; node = node.rightSibling) if (node.type === 'placeholder') return model.offsetOf(node);
    return spot.branch === 'subscript' ? mathGapIn(model, parent, 'superscript') : 0;
  }
  const last = parent && parent !== model.root ? model.offsetOf(parent) : model.lastOffset;
  for (let n = at + 1; n <= last; n += 1) if (model.at(n).type === 'placeholder') return n;
  return 0;
}

function mathLowFirst(field) {
  const spot = mathHere(field);
  if (!spot || !spot.blank || spot.branch !== 'superscript' || !MATH_WIDE.has(spot.parent.type) || MATH_MET.has(spot.parent)) return;
  MATH_MET.add(spot.parent);
  const low = mathGapIn(spot.model, spot.parent, 'subscript');
  if (low) mathPick(field, spot.model, low);
}

function mathOn(field) {
  const spot = mathHere(field);
  if (!spot) return false;
  const gap = mathNextGap(spot);
  if (gap) mathPick(field, spot.model, gap);
  else if (spot.inside) field.executeCommand('moveAfterParent');
  else return false;
  mathFlush(field);
  return true;
}

function mathWave(field, key) {
  const model = mathModel(field);
  if (!model || (key !== '~' && key !== '=')) return false;
  const last = model.position === model.anchor && model.at(model.position);
  const wave = Boolean(last && last.command === '\\sim');
  if (key === '=' && !wave) return false;
  if (!wave) mathType(field, '≈');
  else field.executeCommand('deleteBackward');
  field.insert(wave ? '\\approx' : '\\sim', { focus: true, format: 'latex', selectionMode: 'after' });
  return true;
}

function mathLonger(field, key) {
  field.mathRun = /^[a-z]$/i.test(key) ? (field.mathRun || '') + key : '';
  const word = MATH_LONGER.find(([whole]) => field.mathRun.endsWith(whole));
  if (!word) return false;
  field.mathRun = '';
  for (let n = word[1]; n > 0; n -= 1) field.executeCommand('deleteBackward');
  field.insert('#?', { focus: true, format: 'latex', selectionMode: 'placeholder' });
  return true;
}

function mathTimes(field, key) {
  const model = key === '*' && mathModel(field);
  const last = model && model.position === model.anchor && model.at(model.position);
  if (!last || !last.isDigit || !last.isDigit()) return false;
  mathType(field, '×');
  field.insert('\\times', { focus: true, format: 'latex', selectionMode: 'after' });
  return true;
}

function mathType(field, key) {
  if (mathLonger(field, key) || mathWave(field, key) || mathTimes(field, key)) return true;
  const spot = mathHere(field);
  if (!spot || !spot.branch) return false;
  const want = { '^': 'superscript', _: 'subscript' }[key];
  if (want === spot.branch && spot.blank) return true;
  if (!spot.atom.isLastSibling) return false;
  if (want) {
    if (spot.branch !== want) mathSwap(field, spot);
    else field.insert(`#@${key}{#?}`, { focus: true, format: 'latex' });
    return true;
  }
  if (spot.blank || field.mathWalked || !mathNamed(spot)) return false;
  const plain = mathPlain(spot);
  const leave = /^[=<>≤≥≈≠→]$/.test(key) || (key === '!' && spot.branch === 'subscript') || (/^[-+*/×÷−±]$/.test(key) && plain) || (key === '(' && (plain || spot.branch === 'subscript'));
  if (leave) field.executeCommand('moveAfterParent');
  return false;
}

function mathWire(field) {
  if (field.mathWired) return;
  field.mathWired = true;
  field.mathWalked = false;
  field.addEventListener(
    'keydown',
    (event) => {
      if (/^(Arrow|Home|End)/.test(event.key)) field.mathWalked = true;
      if (/^(Arrow|Home|End|Tab|Backspace|Delete| )/.test(event.key)) field.mathRun = '';
      if (event.key === '^' || event.key === '_') field.mathWalked = false;
      field.mathSeen = '';
      const typed = event.key.length === 1 && !event.metaKey && event.ctrlKey === event.altKey;
      if (!typed && (event.key !== 'Tab' || event.shiftKey || event.ctrlKey || event.altKey || event.metaKey)) return;
      if (typed) field.mathSeen = event.key;
      mathLowFirst(field);
      const handled = event.key === 'Tab' || event.key === ' ' ? mathOn(field) : mathType(field, event.key);
      if (handled) event.preventDefault();
      if (handled || event.key === 'Tab') event.stopPropagation();
    },
    true,
  );
  field.addEventListener('input', () => mathLowFirst(field));
  field.addEventListener('pointerdown', () => {
    field.mathWalked = true;
    field.mathRun = '';
  });
  field.addEventListener(
    'beforeinput',
    (event) => {
      if (event.inputType !== 'insertText' || !event.data || event.data.length !== 1 || event.data === field.mathSeen) return;
      const handled = event.data === ' ' ? mathOn(field) : mathType(field, event.data);
      if (!handled) return;
      event.preventDefault();
      event.stopPropagation();
    },
    true,
  );
}

function mathWords(field) {
  if (!field._mathfield) {
    field.addEventListener('mount', () => mathWords(field), { once: true });
    return;
  }
  const known = field.inlineShortcuts;
  const same = (names, value) => value && Object.fromEntries(names.map((name) => [name, value]));
  field.inlineShortcuts = {
    ...known,
    ...same(['inf', 'infi', 'infin', 'infini', 'infinit'], '\\infty'),
    ...same(['degree', 'degrees'], known.deg),
    ...same(['root'], known.sqrt),
    ...same(['apr', 'approx', 'approximate', 'approximately'], '\\approx'),
    neq: '\\ne',
    therefore: '\\therefore',
    because: '\\because',
    propto: '\\propto',
    angle: '\\angle',
    triangle: '\\triangle',
    perp: '\\perp',
    parallel: '\\parallel',
    partial: '\\partial',
    cdot: '\\cdot',
    xbar: '\\bar{x}',
    ybar: '\\bar{y}',
  };
  field.placeholder = `\\text{${MATH_HINT}}`;
  const plain = document.createElement('style');
  plain.textContent = '.ML__content-placeholder .ML__text { background: none !important; }';
  field.shadowRoot.append(plain);
}

function mathSign(field, item) {
  field.focus();
  field.mathWalked = false;
  const model = mathModel(field);
  if (item.over) {
    const last = model && model.position === model.anchor && model.at(model.position);
    if (last && last.type === 'mord' && /^[A-Za-z]$/.test(last.value || '')) field.selection = { ranges: [[model.position - 1, model.position]], direction: 'forward' };
  } else mathType(field, item.look);
  field.insert(item.tex, { focus: true, format: 'latex', selectionMode: /#/.test(item.tex) ? 'placeholder' : 'after' });
  mathFlush(field);
}

function mathShapes() {
  const box = document.createElement('div');
  box.className = 'mf-keys';
  box.dataset.tips = 'above';
  const row = document.createElement('div');
  row.className = 'mf-shapes';
  let field = null;
  const press = (button, run) => {
    button.addEventListener('pointerdown', (event) => event.preventDefault());
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('click', () => field && run());
    return button;
  };
  const make = (id, title, look, run) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'mf-shape round small square';
    button.dataset.shape = id;
    button.title = title;
    button.setAttribute('aria-label', title);
    button.innerHTML = look.startsWith('<') ? `<svg viewBox="0 0 24 24" aria-hidden="true">${look}</svg>` : `<span>${look}</span>`;
    return press(button, run);
  };
  const board = '<rect x="2.6" y="5.4" width="18.8" height="13.2" rx="2.6"/><path d="M6.6 9.4h.01M10.2 9.4h.01M13.8 9.4h.01M17.4 9.4h.01M6.6 12.4h.01M10.2 12.4h.01M13.8 12.4h.01M17.4 12.4h.01M8.6 15.4h6.8"/>';
  const next = document.createElement('button');
  next.type = 'button';
  next.className = 'mf-next';
  next.innerHTML = '<kbd>Space</kbd><span>moves on</span>';
  press(next, () => {
    field.focus();
    mathOn(field);
  });
  row.append(
    ...MATH_COMMON.map((item) => make(item.id, item.title, item.look, () => mathSign(field, item))),
    next,
    make('more', 'Maths keyboard', board, () => {
      field.focus();
      field.executeCommand('toggleVirtualKeyboard');
    }),
  );
  box.append(row);
  const show = () => {
    const spot = mathHere(field);
    const on = Boolean(spot && (spot.inside || mathNextGap(spot)));
    next.classList.toggle('on', on);
    next.inert = !on;
  };
  next.inert = true;
  box.attach = (node) => {
    field = node;
    field.classList.add('has-shapes');
    mathWire(field);
    mathWords(field);
    ['selection-change', 'input', 'focus'].forEach((name) => field.addEventListener(name, show));
    show();
  };
  return box;
}

function mathNoticed(event) {
  if (event.inputType !== 'insertText' || !event.target.closest || !event.target.closest('.ProseMirror') || typeof learnTip !== 'function') return;
  if (learnState().tips.equation) return;
  setTimeout(() => {
    if (typeof FLOW === 'undefined' || !FLOW.on || !FLOW.editor || !FLOW.editor.state.selection.empty) return;
    const { $from } = FLOW.editor.state.selection;
    const near = $from.parent.textBetween(Math.max(0, $from.parentOffset - 4), $from.parentOffset, ' ', ' ');
    if (!/(?:[A-Za-z0-9)]\^|(?:^|[\s(=+-])[A-Za-z]_)[A-Za-z0-9(]$/.test(near)) return;
    LEARN_TIPS.equation = 'Equations go here, or press Ctrl+M.';
    learnTip('equation', document.querySelector('#fbar .fbtn[data-cmd="equation"]'));
  }, 60);
}

document.addEventListener('input', mathNoticed);
