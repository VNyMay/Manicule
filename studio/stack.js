const STACK = {
  world: ['#scroll', '#dock', '#statusbar', '#statusPill', '#edges'],
  sides: [
    { sel: '#outline', close: () => toggleOutline() },
    { sel: '#panel', close: () => (S.settingsOpen ? closeSettings() : closePanel()) },
  ],
  shown: new Map(),
  tick: 0,
  watched: new WeakSet(),
};

function stackWorld() {
  const home = document.documentElement.classList.contains('home');
  STACK.world.forEach((sel) => {
    const node = document.querySelector(sel);
    if (node && node.inert !== home) node.inert = home;
  });
  const start = document.getElementById('start');
  if (start && start.inert === home) start.inert = !home;
}

function stackOpen(side) {
  const node = document.querySelector(side.sel);
  return node && !shut(node) && node.getBoundingClientRect().width > 0 ? node : null;
}

function stackTop() {
  return STACK.sides
    .map((side) => ({ side, node: stackOpen(side) }))
    .filter((item) => item.node)
    .sort((a, b) => (STACK.shown.get(b.side.sel) || 0) - (STACK.shown.get(a.side.sel) || 0))[0];
}

function stackOverlap(a, b) {
  const one = a.getBoundingClientRect();
  const two = b.getBoundingClientRect();
  const wide = Math.min(one.right, two.right) - Math.max(one.left, two.left);
  const tall = Math.min(one.bottom, two.bottom) - Math.max(one.top, two.top);
  return wide > 24 && tall > 24;
}

function stackSettle() {
  STACK.sides.forEach((side) => {
    const node = stackOpen(side);
    if (!node) STACK.shown.delete(side.sel);
    else if (!STACK.shown.has(side.sel)) STACK.shown.set(side.sel, ++STACK.tick);
  });
  const fresh = stackTop();
  if (!fresh) return;
  STACK.sides.forEach((side) => {
    if (side === fresh.side) return;
    const node = stackOpen(side);
    if (node && stackOverlap(node, fresh.node)) {
      STACK.shown.delete(side.sel);
      side.close(node);
    }
  });
}

const STACK_AGAIN = 'Press Ctrl+N again for a new document';

function stackWatch() {
  STACK.sides.forEach((side) => {
    const node = document.querySelector(side.sel);
    if (!node || STACK.watched.has(node)) return;
    STACK.watched.add(node);
    new MutationObserver(() => requestAnimationFrame(stackSettle)).observe(node, { attributes: true, attributeFilter: ['hidden', 'class'] });
  });
}

function stackBusy() {
  if (typeof FLOW !== 'undefined' && (FLOW.slash || FLOW.pop)) return true;
  if (typeof openMenu !== 'undefined' && openMenu) return true;
  if ((typeof CHECK !== 'undefined' && CHECK.open) || (typeof PEEK !== 'undefined' && PEEK.root)) return true;
  const root = document.documentElement.classList;
  if (root.contains('focus-mode') || root.contains('home')) return true;
  return Boolean(document.querySelector('.menu:not([hidden]):not(.leaving), .cpop:not(.leaving), .fmenu:not([hidden]):not(.leaving), .cmd-back:not(.leaving), .keys-back:not(.leaving), #keysSheet:not(.leaving), #statsSheet:not(.leaving), .welcome:not(.leaving)'));
}

function stackEscape(event) {
  if (event.key !== 'Escape' || event.defaultPrevented || event.repeat) return;
  const active = document.activeElement;
  if (!active || !active.closest || !active.closest('.ProseMirror') || stackBusy()) return;
  const top = stackTop();
  if (!top || top.side.sel === '#panel') return;
  event.preventDefault();
  event.stopPropagation();
  STACK.shown.delete(top.side.sel);
  top.side.close(top.node);
}

async function stackNew(event) {
  const mod = event.ctrlKey || event.metaKey;
  if (!mod || event.altKey || event.repeat || String(event.key).toLowerCase() !== 'n') return;
  if (typeof FV !== 'undefined' && FV.node) {
    if (!event.shiftKey && typeof fvNewDoc === 'function') {
      event.preventDefault();
      fvNewDoc();
    }
    return;
  }
  if (document.querySelector('.welcome:not(.leaving), .tour') || (typeof FP !== 'undefined' && FP.node)) return;
  event.preventDefault();
  event.stopPropagation();
  if (event.shiftKey) {
    if (typeof openGallery === 'function' && !(typeof galleryOpen === 'function' && galleryOpen())) openGallery();
    return;
  }
  if (stackWriting() && !stackAsked()) {
    toast(STACK_AGAIN, false, [], 4000);
    return;
  }
  stackBlank();
}

function stackWriting() {
  if (!S.name || document.documentElement.classList.contains('home')) return false;
  return !(typeof galleryOpen === 'function' && galleryOpen());
}

function stackAsked() {
  const node = document.getElementById('toast');
  const said = node && !node.hidden && !node.classList.contains('leaving') && node.querySelector('.toast-text');
  if (!said || said.textContent !== keyLabel(STACK_AGAIN)) return false;
  conceal(node);
  return true;
}

async function stackBlank() {
  if (typeof createFrom !== 'function' || (typeof GALLERY !== 'undefined' && GALLERY.busy)) return;
  if (S.name && typeof settle === 'function') await settle();
  if (typeof closeMenu === 'function') closeMenu();
  createFrom({ id: '', name: 'Blank' });
}

function stackNewButton() {
  const files = document.getElementById('filesBtn');
  if (!files || document.getElementById('newDocBtn')) return;
  const button = h('button', { id: 'newDocBtn', type: 'button', class: 'round', title: 'New document (Ctrl+N)', 'aria-label': 'New document', html: icon('plus', 18) });
  button.addEventListener('click', () => stackBlank());
  files.after(button);
}

function stackInit() {
  stackWorld();
  new MutationObserver(stackWorld).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
  stackWatch();
  new MutationObserver(stackWatch).observe(document.body, { childList: true });
  window.addEventListener('keydown', stackEscape, true);
  window.addEventListener('keydown', stackNew, true);
  stackNewButton();
  setTimeout(stackNewButton, 0);
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', stackInit);
else stackInit();
