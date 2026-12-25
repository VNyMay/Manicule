const SPILL = {
  off: 32,
  pad: 3,
  gap: 6,
  ease: 'cubic-bezier(0.16, 1, 0.3, 1)',
  last: null,
};

function spillMemory() {
  if (!SPILL.last) {
    try {
      SPILL.last = JSON.parse(localStorage.getItem('studio.sections') || '{}') || {};
    } catch (error) {
      SPILL.last = {};
    }
  }
  return SPILL.last;
}

function spillRemember(key, id) {
  if (!key) return;
  spillMemory()[key] = id;
  try {
    localStorage.setItem('studio.sections', JSON.stringify(SPILL.last));
  } catch (error) {
    return;
  }
}

function spillCalm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function pillWall(thumb, x, y, width, height) {
  const box = thumb.parentElement;
  const was = thumb.glideAt;
  const now = y === undefined ? { at: x, size: width, all: box.clientWidth } : { at: y, size: height || thumb.offsetHeight, all: box.clientHeight };
  if (was === now.at) return;
  thumb.glideAt = now.at;
  if (was === undefined) return;
  const room = now.at > was ? now.all - now.at - now.size : now.at;
  thumb.classList.toggle('at-end', Math.abs(now.at - was) * 0.1 > room);
}

function pillGlide(thumb, x, y, width, height) {
  const first = !thumb.style.width;
  if (thumb.parentElement) pillWall(thumb, x, y, width, height);
  if (first) thumb.classList.add('snap');
  thumb.style.width = `${width}px`;
  if (height !== undefined) thumb.style.height = `${height}px`;
  thumb.style.transform = y === undefined ? `translateX(${x}px)` : `translate(${x}px, ${y}px)`;
  if (first) requestAnimationFrame(() => requestAnimationFrame(() => thumb.classList.remove('snap')));
}

function pillSpot(el, box) {
  const outer = box.getBoundingClientRect();
  const inner = el.getBoundingClientRect();
  const scale = box.offsetWidth ? outer.width / box.offsetWidth : 1;
  const width = el.offsetWidth;
  const height = el.offsetHeight;
  return {
    x: (inner.left + inner.width / 2 - outer.left) / scale - box.clientLeft - width / 2,
    y: (inner.top + inner.height / 2 - outer.top) / scale - box.clientTop - height / 2,
    width,
    height,
  };
}

function spillSettle(stage) {
  stage.getAnimations().forEach((anim) => anim.cancel());
  stage.classList.remove('moving');
  stage.querySelectorAll(':scope > .spill-page').forEach((page) => {
    page.getAnimations().forEach((anim) => anim.cancel());
    if (page.classList.contains('out')) {
      page.classList.remove('out');
      page.hidden = true;
    }
  });
}

function sectionPill(sections, { key = '', label = 'Sections' } = {}) {
  const list = sections.filter((section) => section && section.kids.some((kid) => kid !== null && kid !== undefined && kid !== ''));
  const pill = h('div', { class: 'tk-modes spill mode-snap', role: 'tablist', 'aria-label': label });
  const thumb = h('span', { class: 'mode-thumb', 'aria-hidden': 'true' });
  const stage = h('div', { class: 'spill-stage' });
  pill.append(thumb);
  const ids = list.map((section) => section.id || section.label.toLowerCase());
  const remembered = spillMemory()[key];
  let current = ids.includes(remembered) ? remembered : ids[0];
  const buttons = new Map();
  const pages = new Map();
  list.forEach((section, index) => {
    const id = ids[index];
    const button = h('button', {
      type: 'button',
      class: 'tk-mode',
      role: 'tab',
      id: `spill-${key || 'x'}-${id}`.replace(/[^\w-]/g, '-'),
      'data-section': id,
      title: section.label,
      'aria-label': section.label,
      html: `${icon(section.icon, 16)}<span>${section.label}</span>`,
    });
    const page = h('div', { class: 'spill-page', role: 'tabpanel', 'data-section': id, 'aria-labelledby': button.id }, ...section.kids);
    page.hidden = id !== current;
    buttons.set(id, button);
    pages.set(id, page);
    pill.append(button);
    stage.append(page);
  });
  const measure = () => {
    const widths = [...buttons.values()].map((button) => Math.ceil(button.querySelector('span').scrollWidth));
    if (widths.some((width) => !width)) return false;
    [...buttons.values()].forEach((button, index) => {
      button.style.setProperty('--label-w', `${widths[index]}px`);
      button.style.setProperty('--on-w', `${widths[index] + 16 + SPILL.gap + 26}px`);
    });
    return true;
  };
  const glide = () => {
    const button = buttons.get(current);
    if (!button || !pill.isConnected || !pill.offsetWidth) return;
    const index = ids.indexOf(current);
    const width = parseFloat(button.style.getPropertyValue('--on-w')) || button.offsetWidth;
    pillGlide(thumb, SPILL.pad + index * SPILL.off, undefined, width);
  };
  const paint = () => {
    buttons.forEach((button, id) => {
      const on = id === current;
      button.classList.toggle('on', on);
      button.setAttribute('aria-selected', String(on));
      button.tabIndex = on ? 0 : -1;
      if (on) {
        button.removeAttribute('title');
        delete button.dataset.tip;
      } else button.title = button.getAttribute('aria-label');
    });
    glide();
  };
  const show = (id, animate = true) => {
    if (!pages.has(id) || id === current) return;
    const dir = ids.indexOf(id) > ids.indexOf(current) ? 1 : -1;
    const from = pages.get(current);
    const next = pages.get(id);
    current = id;
    spillRemember(key, id);
    paint();
    const moving = animate && !spillCalm() && stage.isConnected && stage.getClientRects().length;
    const before = moving ? stage.getBoundingClientRect().height : 0;
    const was = moving ? getComputedStyle(from) : null;
    const start = was ? { opacity: was.opacity, transform: was.transform === 'none' ? 'translateX(0px)' : was.transform } : null;
    spillSettle(stage);
    if (!moving) {
      pages.forEach((page, name) => {
        page.hidden = name !== id;
      });
      return;
    }
    pages.forEach((page, name) => {
      if (page !== from) page.hidden = name !== id;
    });
    from.hidden = false;
    from.classList.add('out');
    stage.classList.add('moving');
    const after = next.getBoundingClientRect().height;
    const body = stage.closest('.panel-body, .cvs-side');
    if (body && body.scrollTop) body.scrollTo({ top: 0, behavior: 'smooth' });
    const shift = 26 * dir;
    const height = stage.animate([{ height: `${before}px` }, { height: `${after}px` }], { duration: 380, easing: SPILL.ease });
    next.animate(
      [
        { opacity: 0, transform: `translateX(${shift}px)`, easing: SPILL.ease },
        { opacity: 0, offset: 0.38, easing: 'cubic-bezier(0.2, 0.7, 0.3, 1)' },
        { opacity: 1, transform: 'translateX(0px)' },
      ],
      { duration: 380 },
    );
    const leave = from.animate(
      [
        { ...start, easing: SPILL.ease },
        { opacity: 0, offset: 0.5 },
        { opacity: 0, transform: `translateX(${-shift}px)` },
      ],
      { duration: 380, fill: 'forwards' },
    );
    leave.onfinish = () => {
      if (!from.classList.contains('out')) return;
      from.classList.remove('out');
      from.hidden = true;
      leave.cancel();
    };
    height.onfinish = () => stage.classList.remove('moving');
  };
  const step = (by) => {
    const index = (ids.indexOf(current) + by + ids.length) % ids.length;
    show(ids[index]);
    return buttons.get(ids[index]);
  };
  pill.addEventListener('pointerdown', (event) => {
    const button = event.target.closest('.tk-mode');
    if (!button || event.button !== 0 || event.pointerType !== 'mouse') return;
    show(button.dataset.section);
  });
  pill.addEventListener('mousedown', (event) => {
    if (event.target.closest('.tk-mode')) event.preventDefault();
  });
  pill.addEventListener('click', (event) => {
    const button = event.target.closest('.tk-mode');
    if (button) show(button.dataset.section);
  });
  let measured = false;
  let seen = -1;
  const settle = () => {
    if (!pill.isConnected || !pill.offsetWidth || !measure()) return;
    glide();
    if (measured) return;
    measured = true;
    requestAnimationFrame(() => requestAnimationFrame(() => pill.classList.remove('mode-snap')));
  };
  const watch = new ResizeObserver((entries) => {
    const wide = Math.round(entries[entries.length - 1].contentRect.width);
    if (wide === seen) return;
    seen = wide;
    requestAnimationFrame(settle);
  });
  watch.observe(pill);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => requestAnimationFrame(settle));
  stage.pill = pill;
  pill.stage = stage;
  pill.show = show;
  pill.step = step;
  pill.ends = (last) => {
    const id = ids[last ? ids.length - 1 : 0];
    show(id);
    return buttons.get(id);
  };
  paint();
  return pill;
}

function sectionPanel(sections, options = {}) {
  const pill = sectionPill(sections, options);
  const wrap = h('div', { class: 'spill-wrap' }, h('div', { class: 'spill-bar' }, pill), pill.stage);
  if (options.pinned) wrap.append(h('div', { class: 'spill-pin' }, ...[].concat(options.pinned)));
  wrap.pill = pill;
  return wrap;
}

const BLOCK_RARE = new Set(['Layout', 'Uncertainty', 'Shape', 'Show', 'Detail']);
const BLOCK_OWN = new Set(['sources', 'quiz']);

function blockRare(node) {
  if (node.dataset.tab) return ['more', 'layout'].includes(node.dataset.tab);
  if (node.classList.contains('more')) return true;
  const title = node.querySelector(':scope > .group-title');
  return Boolean(title && BLOCK_RARE.has(title.textContent.trim()));
}

function blockFlat(node) {
  if (node.classList.contains('more')) {
    const inner = node.querySelector(':scope > .more-body');
    return inner ? [...inner.children] : [];
  }
  if (!node.classList.contains('sec') || node.classList.contains('cap-sec') || node.classList.contains('data-sec')) return [node];
  const title = node.querySelector(':scope > .group-title');
  if (!title) return [node];
  const loose = [...node.children].filter((kid) => kid !== title && !kid.matches('.line, .layout-live, .stackcol:empty, .stackcol:has(> .line)'));
  const lead = [...node.children].find((kid) => kid !== title);
  if (loose.length) {
    const row = h('div', { class: 'line made' }, h('label', { text: title.textContent.trim() }));
    loose[0].before(row);
    row.append(h('div', { class: 'made-ctl' }, ...loose));
  } else if (lead && lead.matches('.line') && !lead.querySelector(':scope > label')) {
    lead.prepend(h('label', { text: title.textContent.trim() }));
  }
  title.remove();
  return [node];
}

function blockSplit(kids) {
  const main = [];
  const rare = [];
  kids.forEach((node) => (blockRare(node) ? rare : main).push(...blockFlat(node)));
  main.flatMap((node) => [...node.querySelectorAll('.line[data-rare]')]).forEach((row) => rare.unshift(row));
  main.sort((a, b) => a.classList.contains('cap-sec') - b.classList.contains('cap-sec'));
  return { main, rare };
}

function blockMore(kind, rare) {
  const key = `more-${kind}`;
  const open = spillMemory()[key] === 'open';
  const content = h('div', { class: 'more-body rows-more-body' }, ...rare);
  content.hidden = !open;
  const head = h('button', {
    type: 'button',
    class: `list-row more-head${open ? ' open' : ''}`,
    'aria-expanded': String(open),
    html: `<span>More</span>${icon('chevron', 16)}`,
  });
  head.addEventListener('click', () => {
    const next = content.hidden;
    foldTo(content, next);
    head.classList.toggle('open', next);
    head.setAttribute('aria-expanded', String(next));
    spillRemember(key, next ? 'open' : 'shut');
  });
  return h('div', { class: 'more rows-more' }, head, content);
}

function blockPress(event) {
  const field = event.target.closest && event.target.closest('.rowsview input[type=text], .rowsview input[type=number], .rowsview textarea');
  if (!field || document.activeElement === field) return;
  const box = field.getBoundingClientRect();
  field.style.setProperty('--fx', `${Math.round(((event.clientX - box.left) / box.width) * 100)}%`);
  field.style.setProperty('--fy', `${Math.round(((event.clientY - box.top) / box.height) * 100)}%`);
}

document.addEventListener('pointerdown', blockPress, true);
document.addEventListener('focusin', (event) => {
  const field = event.target.closest && event.target.closest('.rowsview input[type=text], .rowsview input[type=number], .rowsview textarea');
  if (field && !field.style.getPropertyValue('--fx')) field.style.setProperty('--fx', '0%');
}, true);

function blockRowsPanel() {
  const body = document.querySelector('#panel .panel-body[data-rid]');
  if (!body || !S.panel || body.classList.contains('rowsview') || S.panel.model.kind === 'raw' || BLOCK_OWN.has(S.panel.range.kind)) return;
  const kind = S.panel.range.kind;
  const { main, rare } = blockSplit([...body.children]);
  body.replaceChildren();
  body.classList.add('rowsview');
  const face = h('div', { class: 'rows-face rows-main' }, ...main);
  face.querySelectorAll('.chooser .pill:not(.table-edit-data), .km-find').forEach((button) => {
    const text = button.textContent.trim();
    if (!text) return;
    button.title = button.title || text;
    button.setAttribute('aria-label', text);
    button.classList.add('only-icon');
  });
  if (rare.length) face.append(blockMore(kind, rare));
  body.append(face);
  const fresh = blockRowsPanel.seen !== S.panel.range;
  blockRowsPanel.seen = S.panel.range;
  if (!fresh || (typeof motionCalm === 'function' && motionCalm())) return;
  [...face.children].forEach((row, index) => {
    row.animate([{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }], { duration: 420, delay: Math.min(index, 8) * 28, easing: 'cubic-bezier(0.16, 1, 0.3, 1)', fill: 'backwards' });
  });
}

function spillActive() {
  const shown = [...document.querySelectorAll('.spill:not(.vert)')].filter((pill) => pill.isConnected && pill.getClientRects().length && !pill.closest('.leaving, [inert], [hidden]'));
  const focus = document.activeElement;
  return shown.find((pill) => focus && (pill.contains(focus) || (pill.stage && pill.stage.contains(focus)))) || shown[shown.length - 1] || null;
}

function spillArrows(event) {
  const focus = document.activeElement;
  const pill = focus && focus.closest && focus.closest('.spill:not(.vert)');
  if (!pill || event.ctrlKey || event.altKey || event.metaKey) return false;
  const by = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[event.key];
  const end = { Home: false, End: true }[event.key];
  if (!by && end === undefined) return false;
  event.preventDefault();
  event.stopPropagation();
  (by ? pill.step(by) : pill.ends(end)).focus();
  return true;
}

function spillKeys(event) {
  if (spillArrows(event)) return;
  if (event.key !== 'Tab' || !event.ctrlKey || event.altKey || event.metaKey) return;
  const pill = spillActive();
  if (!pill) return;
  event.preventDefault();
  event.stopPropagation();
  const inside = pill.contains(document.activeElement);
  const button = pill.step(event.shiftKey ? -1 : 1);
  if (inside) button.focus();
}

function spillInit() {
  const base = renderPanel;
  renderPanel = function () {
    const out = base.apply(this, arguments);
    blockRowsPanel();
    return out;
  };
}

window.addEventListener('keydown', spillKeys, true);
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', spillInit);
else spillInit();
