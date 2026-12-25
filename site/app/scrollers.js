const SCROLLERS = {
  idle: new WeakMap(),
  looks: new WeakMap(),
  known: new WeakSet(),
  calm: window.matchMedia('(prefers-reduced-motion: reduce)'),
};

const SCROLLERS_BARE = '#scroll, #pages, .ProseMirror, .flow-doc, .tk-canvas, textarea, input';
const SCROLLERS_DRAWN = '#scroll, #start';

function scrollersLook(el) {
  const style = getComputedStyle(el);
  const look = {
    down: /auto|scroll|overlay/.test(style.overflowY),
    across: /auto|scroll|overlay/.test(style.overflowX),
    clear: style.backgroundColor === 'rgba(0, 0, 0, 0)' && style.backgroundImage === 'none' && style.boxShadow === 'none',
  };
  SCROLLERS.looks.set(el, look);
  return look;
}

function scrollersAxes(el, going) {
  const { down, across, clear } = (going && SCROLLERS.looks.get(el)) || scrollersLook(el);
  return { x: across && el.scrollWidth > el.clientWidth + 1, y: down && el.scrollHeight > el.clientHeight + 1, clear };
}

function scrollersEdges(el, going = false) {
  if (!(el instanceof Element) || el === document.body || el === document.documentElement) return false;
  const { x, y, clear } = scrollersAxes(el, going);
  const masked = clear && !el.matches(SCROLLERS_BARE) && (x || y);
  el.classList.toggle('sc-mask', masked);
  el.classList.toggle('sc-up', masked && y && el.scrollTop > 1);
  el.classList.toggle('sc-down', masked && y && el.scrollTop + el.clientHeight < el.scrollHeight - 1);
  el.classList.toggle('sc-left', masked && !y && x && el.scrollLeft > 1);
  el.classList.toggle('sc-right', masked && !y && x && el.scrollLeft + el.clientWidth < el.scrollWidth - 1);
  return x || y;
}

function scrollersFade(el) {
  if (el.matches(SCROLLERS_DRAWN) || !el.classList.contains('sc-on') || el.matches(':hover')) return;
  const from = getComputedStyle(el).scrollbarColor;
  el.classList.remove('sc-on');
  if (SCROLLERS.calm.matches || !el.animate) return;
  el.animate([{ scrollbarColor: from }, { scrollbarColor: 'transparent transparent' }], { duration: 520, easing: 'ease-out' });
}

function scrollersShow(el) {
  if (el.matches(SCROLLERS_DRAWN)) return;
  el.getAnimations().forEach((animation) => {
    if (animation.effect && animation.effect.getKeyframes().some((frame) => 'scrollbarColor' in frame)) animation.cancel();
  });
  el.classList.add('sc-on');
  if (SCROLLERS.known.has(el)) return;
  SCROLLERS.known.add(el);
  el.addEventListener('pointerleave', () => {
    clearTimeout(SCROLLERS.idle.get(el));
    SCROLLERS.idle.set(el, setTimeout(() => scrollersFade(el), 260));
  });
}

function scrollersScan(root) {
  if (!(root instanceof Element) || root.closest('.ProseMirror')) return;
  [root, ...root.querySelectorAll('*')].slice(0, 1500).forEach((el) => {
    if (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1) scrollersEdges(el);
  });
}

function scrollersStart() {
  document.addEventListener(
    'scroll',
    (event) => {
      const el = event.target instanceof Element ? event.target : null;
      if (!el || el === document.documentElement) return;
      scrollersEdges(el, true);
      scrollersShow(el);
      clearTimeout(SCROLLERS.idle.get(el));
      SCROLLERS.idle.set(el, setTimeout(() => {
        SCROLLERS.looks.delete(el);
        scrollersFade(el);
      }, 900));
    },
    { capture: true, passive: true },
  );
  document.addEventListener(
    'pointerover',
    (event) => {
      for (let el = event.target instanceof Element ? event.target : null; el && el !== document.body; el = el.parentElement) {
        if (el.scrollHeight <= el.clientHeight + 1 && el.scrollWidth <= el.clientWidth + 1) continue;
        if (el.classList.contains('ProseMirror') || !scrollersEdges(el)) continue;
        clearTimeout(SCROLLERS.idle.get(el));
        scrollersShow(el);
      }
    },
    { passive: true },
  );
  new MutationObserver((records) => {
    records.forEach((record) => record.addedNodes.forEach((node) => node.nodeType === 1 && requestAnimationFrame(() => scrollersScan(node))));
  }).observe(document.body, { childList: true });
  window.addEventListener('resize', () => document.querySelectorAll('.sc-mask').forEach((el) => scrollersEdges(el)));
  document.addEventListener('animationend', (event) => {
    const el = event.target.closest('.sc-mask');
    if (el) scrollersEdges(el);
  });
}

scrollersStart();
