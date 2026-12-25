const PAGER_EASE = 'cubic-bezier(0.25, 0.9, 0.3, 1)';

function pagerCalm() {
  return matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function pagerDone(animation, ms) {
  return Promise.race([animation.finished.catch(() => null), new Promise((resolve) => setTimeout(resolve, ms + 120))]);
}

function pagerMove(ghost, fresh, dir, kind, distance, rush) {
  const calm = pagerCalm();
  const runs = [];
  if (calm || kind === 'fade') {
    const ms = calm ? 160 : tierPace(260, 200);
    if (ghost) runs.push(pagerDone(ghost.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 100, easing: 'ease-out', fill: 'forwards' }), 100));
    if (fresh) runs.push(pagerDone(fresh.animate([{ opacity: 0 }, { opacity: 1 }], { duration: ms, delay: ghost ? 70 : 0, easing: 'ease-out', fill: 'backwards' }), ms + 70));
    return Promise.all(runs);
  }
  if (kind === 'far') {
    const ms = rush ? 200 : tierPace(340, 260);
    if (ghost) {
      ghost.style.zIndex = '0';
      runs.push(pagerDone(ghost.animate([{ opacity: 1, transform: 'scale(1)' }, { opacity: 0, transform: 'scale(0.97)' }], { duration: 100, easing: 'ease-out', fill: 'forwards' }), 100));
    }
    if (fresh) {
      fresh.style.zIndex = '1';
      runs.push(pagerDone(fresh.animate([{ opacity: 0, transform: tierRich() ? 'scale(1.05)' : 'scale(1.035)' }, { opacity: 1, transform: 'scale(1)' }], { duration: ms, delay: ghost ? 70 : 0, easing: PAGER_EASE, fill: 'backwards' }), ms + 70));
    }
    return Promise.all(runs).then(() => {
      if (fresh) fresh.style.zIndex = '';
    });
  }
  const ms = rush ? 220 : 300;
  const lean = fresh ? parseFloat(fresh.dataset.lean || '0') : 0;
  if (ghost) runs.push(pagerDone(ghost.animate([{ transform: `translateX(${lean}px)` }, { transform: `translateX(${-dir * distance}px)` }], { duration: ms, easing: PAGER_EASE, fill: 'forwards' }), ms));
  if (fresh) runs.push(pagerDone(fresh.animate([{ transform: `translateX(${dir * distance + lean}px)` }, { transform: 'translateX(0)' }], { duration: ms, easing: PAGER_EASE }), ms));
  return Promise.all(runs);
}

function pagerSwipe(box, turn, lean, allow) {
  const at = { sum: 0, locked: false, since: 0, low: 0, timer: 0 };
  const rest = () => {
    at.sum = 0;
    at.locked = false;
    if (lean) lean(0);
  };
  box.addEventListener(
    'wheel',
    (event) => {
      if (event.ctrlKey || (allow && !allow(event))) return;
      const unit = event.deltaMode === 1 ? 16 : event.deltaMode === 2 ? 400 : 1;
      const dx = event.deltaX * unit;
      const dy = event.deltaY * unit;
      if (Math.abs(dx) <= Math.abs(dy) * 1.2) {
        if (!at.locked && at.sum && Math.abs(dy) > 4) rest();
        return;
      }
      event.preventDefault();
      clearTimeout(at.timer);
      at.timer = setTimeout(rest, 190);
      const size = Math.abs(dx);
      const now = event.timeStamp;
      if (at.locked) {
        at.low = Math.min(at.low, size);
        if (now - at.since < 300 || size < at.low * 2.5 + 10) return;
        at.locked = false;
        at.sum = 0;
      }
      at.sum += dx;
      if (Math.abs(at.sum) < 56) {
        if (lean) lean(at.sum);
        return;
      }
      const dir = Math.sign(at.sum);
      at.sum = 0;
      at.locked = true;
      at.since = now;
      at.low = size;
      turn(dir);
    },
    { passive: false },
  );
}

function pagerArrows(host, frameOf, go, labels = ['Previous', 'Next']) {
  const make = (dir) => {
    const button = h('button', { type: 'button', class: `pg-arrow round large ${dir < 0 ? 'prev' : 'next'}`, title: labels[dir < 0 ? 0 : 1], 'aria-label': labels[dir < 0 ? 0 : 1], html: icon('chevron', 20) });
    button.addEventListener('click', (event) => {
      event.stopPropagation();
      go(dir);
    });
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('pointerdown', (event) => button.setPointerCapture(event.pointerId));
    return button;
  };
  const prev = make(-1);
  const next = make(1);
  const near = (event) => {
    const frame = frameOf();
    if (!frame) return;
    const box = frame.getBoundingClientRect();
    const reach = Math.max(90, Math.min(160, box.width * 0.22));
    const inside = event.clientY > box.top - 40 && event.clientY < box.bottom + 40;
    host.classList.toggle('pg-near-l', inside && event.clientX < box.left + reach && event.clientX > box.left - 120);
    host.classList.toggle('pg-near-r', inside && event.clientX > box.right - reach && event.clientX < box.right + 120);
  };
  host.addEventListener('pointermove', near);
  host.addEventListener('pointerleave', () => host.classList.remove('pg-near-l', 'pg-near-r'));
  return [prev, next];
}

function pagerEnds(host, at, count) {
  if (!host) return;
  const prev = host.querySelector('.pg-arrow.prev');
  const next = host.querySelector('.pg-arrow.next');
  if (prev) prev.disabled = at <= 0;
  if (next) next.disabled = at >= count - 1;
}

function pagerCount(at, count) {
  const now = h('span', { class: 'pg-at' }, h('span', { text: String(at + 1) }));
  const box = h('span', { class: 'pg-count', 'aria-live': 'polite' }, now, h('span', { class: 'pg-of', text: ` / ${count}` }));
  box.dataset.at = String(at);
  return box;
}

function pagerRoll(box, at, count) {
  if (!box) return;
  const of = box.querySelector('.pg-of');
  if (of && of.textContent !== ` / ${count}`) of.textContent = ` / ${count}`;
  const was = Number(box.dataset.at);
  if (was === at) return;
  box.dataset.at = String(at);
  const slot = box.querySelector('.pg-at');
  const fresh = h('span', { text: String(at + 1) });
  const olds = [...slot.children];
  olds.forEach((old) => old.classList.add('out'));
  slot.append(fresh);
  if (pagerCalm()) {
    olds.forEach((old) => old.remove());
    fresh.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'ease' });
    return;
  }
  const dir = at > was ? 1 : -1;
  fresh.animate([{ transform: `translateY(${dir * 100}%)`, opacity: 0 }, { transform: 'translateY(0)', opacity: 1 }], { duration: 260, easing: PAGER_EASE });
  olds.forEach((old) => {
    const anim = old.animate([{ transform: 'translateY(0)', opacity: 1 }, { transform: `translateY(${-dir * 100}%)`, opacity: 0 }], { duration: 260, easing: PAGER_EASE, fill: 'forwards' });
    pagerDone(anim, 260).then(() => old.remove());
  });
}

function pagerKey(event) {
  const moves = { ArrowLeft: -1, ArrowUp: -1, ArrowRight: 1, ArrowDown: 1, PageUp: -1, PageDown: 1 };
  if (event.ctrlKey || event.altKey || event.metaKey) return null;
  if (event.key in moves) return { step: moves[event.key] };
  if (event.key === 'Home') return { to: 0 };
  if (event.key === 'End') return { to: Infinity };
  return null;
}

const PAGE_NAV = { box: null, target: null, timer: 0, settle: 0, frame: 0, hover: false, near: false, turns: 0 };

function pageNavPages() {
  const box = document.getElementById('pages');
  return box ? [...box.children].filter((el) => el.classList.contains('page')) : [];
}

function pageNavLive() {
  const root = document.documentElement;
  if (typeof FLOW === 'undefined' || FLOW.on || !S.name) return false;
  if (['home', 'proof-open', 'think-mode'].some((name) => root.classList.contains(name))) return false;
  if ((typeof HIST !== 'undefined' && HIST.root) || (typeof galleryOpen === 'function' && galleryOpen()) || S.settingsOpen) return false;
  return pageNavPages().length > 1;
}

function pageNavAt() {
  const scroll = document.getElementById('scroll');
  const line = scroll.getBoundingClientRect().top + scroll.clientHeight * 0.4;
  let at = 0;
  pageNavPages().forEach((page, index) => {
    if (page.getBoundingClientRect().top <= line) at = index;
  });
  return at;
}

function pageNavBox() {
  if (PAGE_NAV.box) return PAGE_NAV.box;
  const make = (dir) => {
    const button = h('button', { type: 'button', class: `pg-step round small ${dir < 0 ? 'prev' : 'next'}`, title: dir < 0 ? 'Previous page' : 'Next page', 'aria-label': dir < 0 ? 'Previous page' : 'Next page', html: icon('chevron', 16) });
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('pointerdown', (event) => button.setPointerCapture(event.pointerId));
    button.addEventListener('click', () => pageNavStep(dir));
    return button;
  };
  const box = h('div', { id: 'pageNav', class: 'page-nav' }, make(-1), pagerCount(0, 1), make(1));
  box.addEventListener('pointerenter', () => {
    PAGE_NAV.hover = true;
    clearTimeout(PAGE_NAV.timer);
  });
  box.addEventListener('pointerleave', () => {
    PAGE_NAV.hover = false;
    pageNavLater();
  });
  box.addEventListener('focusin', () => clearTimeout(PAGE_NAV.timer));
  box.addEventListener('focusout', () => pageNavLater());
  document.body.append(box);
  PAGE_NAV.box = box;
  return box;
}

function pageNavLater(wait = 1600) {
  clearTimeout(PAGE_NAV.timer);
  PAGE_NAV.timer = setTimeout(() => {
    if (!PAGE_NAV.hover && PAGE_NAV.box && !PAGE_NAV.box.contains(document.activeElement)) PAGE_NAV.box.classList.remove('on');
  }, wait);
}

function pageNavShow(at) {
  if (!pageNavLive()) {
    if (PAGE_NAV.box) PAGE_NAV.box.classList.remove('on');
    return;
  }
  const count = pageNavPages().length;
  const box = pageNavBox();
  const index = Math.max(0, Math.min(count - 1, at === undefined ? pageNavAt() : at));
  pagerRoll(box.querySelector('.pg-count'), index, count);
  box.querySelector('.pg-step.prev').disabled = index <= 0;
  box.querySelector('.pg-step.next').disabled = index >= count - 1;
  box.classList.add('on');
  pageNavLater();
}

function pageNavGo(index) {
  const pages = pageNavPages();
  if (!pages.length) return false;
  const next = Math.max(0, Math.min(pages.length - 1, index));
  const scroll = document.getElementById('scroll');
  const top = scroll.scrollTop + pages[next].getBoundingClientRect().top - scroll.getBoundingClientRect().top - 24;
  PAGE_NAV.target = next;
  PAGE_NAV.turns += 1;
  scroll.scrollTo({ top: Math.max(0, top), behavior: pagerCalm() ? 'instant' : 'smooth' });
  pageNavShow(next);
  clearTimeout(PAGE_NAV.settle);
  PAGE_NAV.settle = setTimeout(() => {
    PAGE_NAV.target = null;
  }, 900);
  return true;
}

function pageNavStep(dir) {
  const from = PAGE_NAV.target === null ? pageNavAt() : PAGE_NAV.target;
  const count = pageNavPages().length;
  if (from + dir < 0 || from + dir >= count) {
    pageNavShow(from);
    return;
  }
  pageNavGo(from + dir);
}

function pageNavKeys(event) {
  if (event.defaultPrevented || event.ctrlKey || event.altKey || event.metaKey || !pageNavLive() || S.edit) return;
  const target = event.target;
  if (target && target.closest && target.closest('input, textarea, select, [contenteditable="true"], [contenteditable="plaintext-only"], #panel')) return;
  if (typeof CMD !== 'undefined' && CMD.open) return;
  if (document.querySelector('.help-view, .keys-back, #conflictSheet, #welcomeSheet')) return;
  const moves = { PageUp: -1, PageDown: 1 };
  if (event.key in moves) {
    event.preventDefault();
    pageNavStep(moves[event.key]);
  } else if (event.key === 'Home' || event.key === 'End') {
    event.preventDefault();
    pageNavGo(event.key === 'Home' ? 0 : pageNavPages().length - 1);
  }
}

function pageNavInit() {
  const scroll = document.getElementById('scroll');
  if (!scroll) return;
  scroll.addEventListener(
    'scroll',
    () => {
      if (PAGE_NAV.frame) return;
      PAGE_NAV.frame = requestAnimationFrame(() => {
        PAGE_NAV.frame = 0;
        if (PAGE_NAV.target === null) pageNavShow();
      });
    },
    { passive: true },
  );
  scroll.addEventListener('scrollend', () => {
    const stepped = PAGE_NAV.target !== null;
    clearTimeout(PAGE_NAV.settle);
    PAGE_NAV.target = null;
    if (stepped) return;
    requestAnimationFrame(() => {
      if (PAGE_NAV.box && PAGE_NAV.box.classList.contains('on') && !PAGE_NAV.hover && !PAGE_NAV.near) pageNavLater(420);
    });
  });
  scroll.addEventListener('pointerleave', () => {
    PAGE_NAV.near = false;
  });
  scroll.addEventListener('pointermove', (event) => {
    const box = scroll.getBoundingClientRect();
    PAGE_NAV.near = event.clientY > box.bottom - 110 && Math.abs(event.clientX - (box.left + box.width / 2)) < 220;
    if (PAGE_NAV.near) pageNavShow();
  });
  pagerSwipe(scroll, pageNavStep, null, () => pageNavLive() && !S.edit && scroll.scrollWidth <= scroll.clientWidth + 1);
  document.addEventListener('keydown', pageNavKeys);
}

const PAGE_VIEW = { mode: null, name: null };

function pageViewArrive(surface) {
  if (!surface || surface.hidden || !surface.animate) return [];
  const calm = pagerCalm();
  const view = surface.parentElement.getBoundingClientRect();
  const inks = [...surface.querySelectorAll(surface.id === 'pages' ? '.page > img' : '.flow-host .ProseMirror > *, .flow-front img, .pg-band')].filter((el) => {
    const box = el.getBoundingClientRect();
    return box.bottom > view.top && box.top < view.bottom && box.width;
  });
  return inks.map((el) => el.animate([{ opacity: calm ? 0.6 : 0.3 }, { opacity: 1 }], { duration: calm ? 180 : 280, easing: 'cubic-bezier(0.22, 1, 0.36, 1)' }));
}

function pageViewWatch() {
  const root = document.documentElement;
  PAGE_VIEW.mode = root.classList.contains('flow-mode');
  new MutationObserver(() => {
    const mode = root.classList.contains('flow-mode');
    if (mode === PAGE_VIEW.mode) return;
    const name = typeof S !== 'undefined' ? S.name || '' : '';
    const swap = Boolean(name) && name === PAGE_VIEW.name && !root.classList.contains('home');
    PAGE_VIEW.mode = mode;
    PAGE_VIEW.name = name;
    if (swap) pageViewArrive(document.getElementById(mode ? 'flow' : 'pages'));
  }).observe(root, { attributes: true, attributeFilter: ['class'] });
}

pageNavInit();
pageViewWatch();
