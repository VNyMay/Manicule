const FLOW_SPILL_TOL = 2;
const FLOW_SPILL_TEXT = 'p,h1,h2,h3,h4,h5,h6';
const FLOW_NOTE_GAP = 3;
let FLOW_SPILL_ID = 0;

function flowSpillPager() {
  const info = FLOW.pageInfo;
  const tops = new Map();
  const top = (p) => {
    if (!tops.has(p)) tops.set(p, flowPageTop(p));
    return tops.get(p);
  };
  const at = (y) => {
    let p = info.first;
    while (p < info.first + 999 && y >= top(p + 1)) p += 1;
    return p;
  };
  const box = (p) => {
    const page = flowSheetPage(p);
    const k = flowPageK(p) * FLOW_L;
    const margin = marginPt();
    const real = p <= info.last;
    const head = real && p in info.tops ? Math.min(margin, info.tops[p]) : margin;
    const open = real && p in info.ends ? Math.max(page.h - margin, info.ends[p]) : page.h - margin;
    const foot = real && page.notes ? Math.min(open, page.notes - FLOW_NOTE_GAP) : open;
    return { top: top(p) + head * k, bottom: top(p) + foot * k, start: top(p) + margin * k, end: top(p) + page.h * k };
  };
  return { top, at, box };
}

function flowSpillAt(pos) {
  const $pos = FLOW.editor.state.doc.resolve(pos);
  if (!$pos.parent.inlineContent) return { pos, block: true };
  if ($pos.parentOffset > 0) return { pos, block: false };
  let depth = $pos.depth;
  while (depth > 1 && $pos.index(depth - 1) === 0) depth -= 1;
  return { pos: $pos.before(depth), block: true };
}

function flowSpillUnits(el, offset, y) {
  const view = FLOW.editor.view;
  const whole = (dom, place, pad = 0) => {
    const rect = dom.getBoundingClientRect();
    return { top: y(rect.top) + pad, bottom: y(rect.bottom) - pad, place };
  };
  if (el.classList.contains('fb') || el.contentEditable === 'false') {
    const crop = el.querySelector('.fb-view > .fb-crop');
    return [whole(crop || el, () => ({ pos: offset, block: true }), crop ? 2 * FLOW_L : 0)];
  }
  const units = [];
  const empty = (dom) => !dom.textContent && !dom.closest('[contenteditable="false"]');
  const blocks = el.matches(FLOW_SPILL_TEXT) ? [el] : [...el.querySelectorAll(FLOW_SPILL_TEXT)];
  blocks.filter(empty).forEach((dom) => {
    if (dom === el) units.push(whole(dom, () => ({ pos: offset, block: true })));
    else units.push(whole(dom, () => flowSpillAt(view.posAtDOM(dom, 0))));
  });
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT, {
    acceptNode: (node) => {
      if (node.nodeType === 1) return node.classList.contains('pg-gap') || node.contentEditable === 'false' ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_SKIP;
      return node.textContent ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_REJECT;
    },
  });
  const range = document.createRange();
  let line = null;
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    range.selectNodeContents(node);
    for (const rect of range.getClientRects()) {
      if (!rect.width || !rect.height) continue;
      if (line && Math.min(line.b, rect.bottom) - Math.max(line.t, rect.top) > Math.min(rect.height, line.b - line.t) / 2) {
        line.t = Math.min(line.t, rect.top);
        line.b = Math.max(line.b, rect.bottom);
        continue;
      }
      const own = { t: rect.top, b: rect.bottom };
      const text = node;
      const top = rect.top;
      line = own;
      units.push(own);
      own.place = () => {
        const probe = document.createRange();
        let lo = 0;
        let hi = text.length;
        while (lo < hi) {
          const mid = (lo + hi) >> 1;
          probe.setStart(text, mid);
          probe.setEnd(text, mid + 1);
          const box = probe.getClientRects()[0] || probe.getBoundingClientRect();
          if (box.bottom <= top + 1) lo = mid + 1;
          else hi = mid;
        }
        try {
          return flowSpillAt(view.posAtDOM(text, lo));
        } catch (error) {
          return null;
        }
      };
    }
  }
  units.forEach((unit) => {
    if (!('t' in unit)) return;
    unit.top = y(unit.t);
    unit.bottom = y(unit.b);
  });
  if (!units.length && el.getBoundingClientRect().height) units.push(whole(el, () => ({ pos: offset, block: true })));
  return units.sort((a, b) => a.top - b.top);
}

function flowSpillHeight(el, height) {
  el.style.height = `${height}px`;
  el.style.display = height > 0.5 ? '' : 'none';
}

function flowSpillBad(units, pager) {
  for (const [index, unit] of units.entries()) {
    const page = pager.at(unit.top);
    const box = pager.box(page);
    if (unit.top >= box.top - FLOW_SPILL_TOL && unit.bottom <= box.bottom + FLOW_SPILL_TOL) continue;
    const goal = unit.top < box.top - FLOW_SPILL_TOL ? box : pager.box(page + 1);
    if (unit.bottom - unit.top > goal.bottom - goal.start + FLOW_SPILL_TOL) continue;
    return { unit, index, goal, shift: goal.start - unit.top };
  }
  return null;
}

function flowSpillAdd(place) {
  const view = FLOW.editor.view;
  FLOW_SPILL_ID += 1;
  const el = h(place.block ? 'div' : 'span', { class: `pg-gap page-push${place.block ? '' : ' inline'}`, contenteditable: 'false' });
  flowSpillHeight(el, 0);
  const deco = TT.Decoration.widget(place.pos, el, { side: -2, key: `sp${FLOW_SPILL_ID}`, ignoreSelection: true, spill: true, block: place.block, el });
  const set = FLOW_PAGES_KEY.getState(view.state).add(view.state.doc, [deco]);
  view.dispatch(view.state.tr.setMeta(FLOW_PAGES_KEY, set).setMeta('addToHistory', false));
  return { from: place.pos, el, block: place.block };
}

function flowSpill() {
  const info = FLOW.pageInfo;
  if (!info || !FLOW.gaps || !FLOW.editor || !FLOW.sheet) return;
  const view = FLOW.editor.view;
  const zoom = flowSeenZoom();
  const y = (value) => (value - FLOW.sheet.getBoundingClientRect().top) / zoom;
  const pager = flowSpillPager();
  const renderer = new Map(FLOW.gaps.filter((gap) => gap.kind !== 'end').map((gap) => [gap.el, gap]));
  let spills = FLOW_PAGES_KEY.getState(view.state).find(undefined, undefined, (spec) => spec.spill).map((deco) => ({ from: deco.from, el: deco.spec.el, block: deco.spec.block }));
  const used = new Set();
  const seen = [...(FLOW.spillSeen || [])];
  const lost = seen.filter((el) => !spills.some((spill) => spill.el === el) && parseFloat(el.style.height) > 0.5);
  let dirty = lost.length > 0 || seen.length > 0 || spills.length > 0;
  let changed = lost.length > 0;
  const before = new Map(spills.map((spill) => [spill.el, parseFloat(spill.el.style.height) || 0]));
  spills.forEach((spill) => {
    if (before.get(spill.el) > 0.5) flowSpillHeight(spill.el, 0);
  });
  const later = new Map();
  const leads = new Set();
  FLOW.gaps.forEach((gap) => {
    if (!gap.skip || !gap.el.isConnected) return;
    let left = gap.skip;
    for (let next = gap.el.nextElementSibling; next && left > 0; next = next.nextElementSibling) {
      if (!next.classList.contains('fb')) continue;
      leads.add(next);
      left -= 1;
    }
  });
  const refit = (el) => {
    const around = [];
    for (let prev = el.previousElementSibling; prev && prev.classList.contains('pg-gap'); prev = prev.previousElementSibling) around.unshift(prev);
    [...around, ...el.querySelectorAll('.pg-gap')].forEach((gapEl) => {
      const gap = renderer.get(gapEl);
      if (!gap || !gap.el.isConnected) return;
      flowFitGap(gap);
      if (!gap.skip) return;
      let next = gap.el.nextElementSibling;
      for (let left = gap.skip; next && left > 0; next = next.nextElementSibling) if (next.classList.contains('fb')) left -= 1;
      if (next) later.set(next, gap);
    });
  };
  const nodes = [];
  view.state.doc.forEach((node, offset) => nodes.push([node, offset]));
  nodes.forEach(([node, offset]) => {
    let el = view.nodeDOM(offset);
    if (!el || el.nodeType !== 1) return;
    const mine = spills.filter((spill) => spill.from >= offset && spill.from < offset + node.nodeSize);
    if (later.has(el)) flowFitGap(later.get(el));
    if (dirty) refit(el);
    for (let guard = 0; guard < 60 && !leads.has(el); guard += 1) {
      if (!mine.some((spill) => used.has(spill.el))) {
        const rect = el.getBoundingClientRect();
        const box = pager.box(pager.at(y(rect.top)));
        if (y(rect.top) >= box.top - FLOW_SPILL_TOL && y(rect.bottom) <= box.bottom + FLOW_SPILL_TOL) break;
      }
      const bad = flowSpillBad(flowSpillUnits(el, offset, y), pager);
      if (!bad) break;
      const place = bad.unit.place();
      if (!place) break;
      let spill = mine.find((item) => item.from === place.pos && item.block === place.block);
      if (!spill) {
        spill = flowSpillAdd(place);
        mine.push(spill);
        spills.push(spill);
        el = view.nodeDOM(offset);
        if (!el || el.nodeType !== 1) break;
      }
      let height = Math.max(0, (parseFloat(spill.el.style.height) || 0) + bad.shift);
      flowSpillHeight(spill.el, height);
      for (let fix = 0; fix < 2; fix += 1) {
        const again = flowSpillUnits(el, offset, y)[bad.index];
        const miss = again ? bad.goal.start - again.top : 0;
        if (Math.abs(miss) <= 0.5) break;
        height = Math.max(0, height + miss);
        flowSpillHeight(spill.el, height);
      }
      used.add(spill.el);
      refit(el);
    }
    mine.forEach((spill) => {
      const now = used.has(spill.el) ? parseFloat(spill.el.style.height) || 0 : 0;
      if (Math.abs(now - (before.get(spill.el) || 0)) > 0.5) {
        dirty = true;
        changed = true;
      }
    });
  });
  FLOW.spillSeen = used;
  const stale = FLOW_PAGES_KEY.getState(view.state).find(undefined, undefined, (spec) => spec.spill && !used.has(spec.el));
  if (stale.length) view.dispatch(view.state.tr.setMeta(FLOW_PAGES_KEY, FLOW_PAGES_KEY.getState(view.state).remove(stale)).setMeta('addToHistory', false));
  const end = FLOW.gaps.find((gap) => gap.kind === 'end');
  const was = FLOW.spillLast || 0;
  if (end && end.el.isConnected) {
    const reach = pager.at(y(end.el.getBoundingClientRect().top) - 1);
    if (dirty || was || reach > end.page) {
      end.el.style.height = '0px';
      const top = y(end.el.getBoundingClientRect().top);
      const page = Math.max(end.page, pager.at(top - 1));
      end.el.style.height = `${Math.max(24, pager.box(page).end - top)}px`;
      FLOW.spillLast = page > info.last ? page : 0;
    }
  }
  if (changed || was !== (FLOW.spillLast || 0)) {
    if (FLOW.notes && FLOW.notes.length) flowNotesPlace();
    flowSpillFollow();
  }
}

function flowSpillFollow() {
  const view = FLOW.editor.view;
  if (FLOW.resuming || !view.hasFocus() || !view.state.selection.empty) return;
  const scroll = $('#scroll');
  if (!scroll) return;
  let caret = null;
  try {
    caret = view.coordsAtPos(view.state.selection.head);
  } catch (error) {
    return;
  }
  const box = scroll.getBoundingClientRect();
  if (caret.top > box.bottom + box.height || caret.bottom < box.top - box.height) return;
  if (caret.bottom > box.bottom - 96) glideScroll(scroll, scroll.scrollTop + caret.top - box.top - box.height * 0.55);
  else if (caret.top < box.top + 72) glideScroll(scroll, scroll.scrollTop + caret.top - box.top - box.height * 0.4);
}

function flowGapClick(view, event) {
  const spills = FLOW_PAGES_KEY.getState(view.state).find(undefined, undefined, (spec) => spec.spill).map((deco) => ({ el: deco.spec.el, kind: deco.spec.block ? 'block' : 'inline' }));
  const gap = [...FLOW.gaps, ...spills].find((item) => {
    if (item.kind === 'end' || item.kind === 'piece' || !item.el.isConnected) return false;
    const rect = item.el.getBoundingClientRect();
    return rect.height > 6 && event.clientY >= rect.top && event.clientY <= rect.bottom;
  });
  if (!gap) return false;
  let at = null;
  try {
    at = view.posAtDOM(gap.el, 0);
  } catch (error) {
    return false;
  }
  event.preventDefault();
  const { doc } = view.state;
  const $at = doc.resolve(Math.max(0, Math.min(at, doc.content.size)));
  const rect = gap.el.getBoundingClientRect();
  const sheet = [...FLOW.marks.querySelectorAll('.pg-sheet')].map((item) => item.getBoundingClientRect()).find((item) => item.top > rect.top + 1 && item.top <= rect.bottom + 1);
  const ahead = Boolean(sheet) && event.clientY >= sheet.top - (FLOW_GAP * flowZoom()) / 2;
  if (!ahead && $at.nodeBefore && $at.nodeBefore.type.name === 'figureBlock') {
    flowAddLine($at.pos);
    return true;
  }
  let selection = TT.Selection.near($at, ahead ? 1 : -1);
  if (!ahead && $at.parent.inlineContent && $at.parentOffset > 0) selection = TT.TextSelection.create(doc, $at.pos - 1);
  view.dispatch(view.state.tr.setSelection(selection));
  view.focus();
  return true;
}
