const FLOW_OWN_MARKS = new Set(['sup', 'sub', 'underline', 'strike', 'bold', 'italic']);

const FlowFmt = () => TT.Mark.create({
  name: 'fmt',
  excludes: '',
  addAttributes() {
    return { attrs: { default: '' } };
  },
  parseHTML() {
    return [{
      tag: 'span.fmt',
      getAttrs: (el) => {
        const all = attrList(el.dataset.attrs || '');
        const kept = all.filter((item) => !FLOW_OWN_MARKS.has(item.flag));
        if (all.length && !kept.length) return false;
        return { attrs: kept.length === all.length ? el.dataset.attrs || '' : attrString(kept) };
      },
    }];
  },
  renderHTML({ mark }) {
    return ['span', { class: 'fmt', 'data-attrs': mark.attrs.attrs, style: fmtStyle(attrList(mark.attrs.attrs)) }, 0];
  },
});

const FlowLink = () => TT.Mark.create({
  name: 'rlink',
  inclusive: false,
  addAttributes() {
    return { url: { default: '' }, title: { default: '' } };
  },
  parseHTML() {
    return [{ tag: 'span.rlink', getAttrs: (el) => ({ url: el.dataset.url || '', title: el.dataset.title || '' }) }, { tag: 'a[href]', getAttrs: (el) => ({ url: el.getAttribute('href') || '' }) }];
  },
  renderHTML({ mark }) {
    return ['span', { class: 'rlink', 'data-url': mark.attrs.url, ...(mark.attrs.title ? { 'data-title': mark.attrs.title } : {}), 'data-tip': mark.attrs.url }, 0];
  },
});

function flowChipLabel(kind, src, label) {
  if (kind === 'ref') {
    const match = src.match(/^@([a-z]+):(.+)$/);
    const known = match && S.labels && S.labels[`${match[1]}:${match[2]}`];
    if (known) return known;
    const raw = String(label || '');
    if (match && !/\d/.test(raw)) return `${FLOW_REF_NAMES[match[1]] || 'Reference'} …`;
    return raw;
  }
  if (kind === 'cite') {
    return (S.cites && S.cites[src]) || label;
  }
  return label;
}

const FlowChip = () => TT.Node.create({
  name: 'chip',
  group: 'inline',
  inline: true,
  atom: true,
  selectable: true,
  addAttributes() {
    return { kind: { default: 'math' }, src: { default: '' }, label: { default: '' } };
  },
  parseHTML() {
    return [{
      tag: 'span.chip',
      getAttrs: (el) => ({ kind: ['math', 'note', 'cite', 'ref'].find((name) => el.classList.contains(name)) || 'math', src: el.dataset.src || '', label: el.textContent || '' }),
    }];
  },
  renderHTML({ node }) {
    return ['span', { class: `chip ${node.attrs.kind}`, 'data-src': node.attrs.src }, node.attrs.label || node.attrs.src];
  },
  renderText({ node }) {
    if (node.attrs.kind === 'note') return '';
    if (node.attrs.kind === 'math') return node.attrs.src.replace(/^\$+|\$+$/g, '');
    return flowChipLabel(node.attrs.kind, node.attrs.src, node.attrs.label) || node.attrs.src;
  },
  addInputRules() {
    return [new TT.InputRule({
      find: MATH_TYPED,
      handler: ({ state, range, match }) => {
        const body = match[1];
        const end = range.to;
        const full = end - body.length - 2;
        const typed = full >= 0 && state.doc.textBetween(full, end, '￼') === `$${body}$`;
        const start = typed ? full : end - body.length - 1;
        const $start = state.doc.resolve(start);
        if (!mathTyped(`${$start.parent.textBetween(0, $start.parentOffset, undefined, '￼')}$${body}$`)) return null;
        state.tr.replaceWith(start, end, this.type.create({ kind: 'math', src: `$${body}$`, label: body }, null, flowChipKeeps(state.doc.resolve(start + 1).marks())));
      },
    })];
  },
  addNodeView() {
    return ({ node, getPos }) => {
      const dom = chip(node.attrs.kind, node.attrs.src, flowChipLabel(node.attrs.kind, node.attrs.src, node.attrs.label));
      dom.classList.add('fchip');
      if (node.attrs.kind === 'cite') flowCitePaint(dom, flowChipLabel(node.attrs.kind, node.attrs.src, node.attrs.label));
      if (node.attrs.kind === 'note') {
        dom.title = node.attrs.src.startsWith('[^') ? 'Footnote' : node.attrs.src.slice(2, -1);
        dom.textContent = '\u2060';
        dom.classList.add('fnum');
      }
      dom.addEventListener('mousedown', (event) => {
        event.preventDefault();
        const pos = getPos();
        FLOW.editor.chain().setNodeSelection(pos).run();
        flowChipPop(dom, pos);
      });
      return { dom, ignoreMutation: () => true, stopEvent: (event) => event.type === 'mousedown' };
    };
  },
});

function flowKindLabel(kind) {
  const schema = typeof schemaOf === 'function' ? schemaOf(kind) : null;
  const template = TEMPLATES.find((item) => item.kind === kind || item.id === kind);
  return (schema && schema.label) || (template && template.label) || prettyKey(kind);
}

function flowKindIcon(kind) {
  const template = TEMPLATES.find((item) => item.kind === kind || item.id === kind);
  if (template && template.icon) return template.icon;
  return ICON_SET[kind] ? kind : 'box';
}

function flowCropFor(src) {
  if (tabsPageless()) return { rects: [], pages: [] };
  return FLOW.crops.get(src) || null;
}

function flowMathMark(src) {
  const tail = (String(src || '').match(/\$\$\s*\{([^{}]*)\}\s*$/) || [])[1] || '';
  const tag = tail.match(/(?:^|\s)(?:tag|cite)=(?:"([^"]*)"|'([^']*)'|(\S+))/);
  if (tag) return tag[1] || tag[2] || tag[3] || '';
  const id = (tail.match(/(?:^|\s)#([\w:.-]+)/) || [])[1];
  const known = id && S.labels && S.labels[`eq:${id}`];
  return known ? known.replace(/^\S+\s+/, '') : '';
}

function flowDrawView(view, node) {
  const kind = node.attrs.kind;
  const src = node.attrs.src;
  if (view.childElementCount) shotsDrop((piece) => view.contains(piece));
  view.replaceChildren();
  if (view.classList.contains('fb-space')) view.style.height = '';
  view.className = 'fb-view';
  if (kind === 'math') {
    const body = src.replace(/^\s*\$\$/, '').replace(/\$\$\s*(\{[^{}]*\})?\s*$/, '').trim();
    const html = mathHtml(body, true);
    if (!body) {
      view.classList.add('fb-info', 'fb-starter');
      view.append(h('span', { class: 'fb-info-icon', html: icon(flowKindIcon(kind), 20) }), h('span', { class: 'fb-info-text' }, h('b', { text: flowKindLabel(kind) })));
      return;
    }
    view.classList.add('fb-math');
    view.innerHTML = html || '';
    if (!html) {
      view.classList.add('fb-math-miss');
      view.append(h('span', { class: 'fb-math-icon', html: icon('equation', 18) }), h('span', { text: body ? 'This equation needs a fix' : 'Empty equation' }));
    }
    const mark = html && flowMathMark(src);
    if (mark) view.append(h('span', { class: 'fb-math-mark', text: mark }));
    return;
  }
  if (kind === 'pagebreak' || kind === 'blank') {
    view.classList.add('fb-break');
    view.append(h('span', { text: kind === 'blank' ? 'Blank page' : 'Page break' }));
    return;
  }
  if (kind === 'notedef') {
    const found = src.match(/^\[\^([\w-]+)\]:\s*([\s\S]*)$/);
    view.classList.add('fb-notedef');
    view.append(h('span', { class: 'fb-notedef-mark', text: 'Footnote' }), h('span', { text: found ? found[2].replace(/\s*\n\s*/g, ' ') : src }));
    view.title = found ? found[2].replace(/\s*\n\s*/g, ' ') : src;
    return;
  }
  if (kind === 'spacer') {
    const [, size, unit] = src.match(/^\s*:::\s*spacer\s+(\d+(?:\.\d+)?)\s*(mm|cm|in|pt|px)\b/i) || ['', '10', 'mm'];
    view.classList.add('fb-space');
    view.style.height = `calc(${Number(size) * { mm: 72 / 25.4, cm: 72 / 2.54, in: 72, pt: 1, px: 0.75 }[unit.toLowerCase()]} * var(--u))`;
    view.append(h('span', { class: 'fb-space-name', text: 'Space' }));
    return;
  }
  if (kind === 'raw' || kind === 'numbering' || kind === 'wc-start' || kind === 'wc-end') {
    view.classList.add('fb-raw');
    const words = { 'wc-start': 'Word count starts', 'wc-end': 'Word count ends', numbering: 'Page numbering' };
    view.textContent = words[kind] || (FLOW_COMMENT.test(src) ? 'Comment' : src);
    view.title = src;
    return;
  }
  if (kind === 'sources') return;
  let crop = flowCropFor(src);
  const owner = `${node.attrs.uid || ''}|${kind}`;
  if (view.cropOwner !== owner) {
    view.lastCrop = null;
    view.cropOwner = owner;
  }
  if ((!crop || !crop.rects.length) && view.lastCrop && view.lastCrop.rects.length && !tabsPageless()) crop = { ...view.lastCrop, stale: true };
  else if (crop && crop.rects.length) view.lastCrop = crop;
  if (crop && !crop.rects.length) {
    view.classList.add('fb-info');
    const lines = flowLines(src).slice(1, -1);
    let summary = '';
    if (kind === 'overlay' || kind === 'design') {
      const texts = lines.filter((line) => /^\s*box\s*:\s*text\b/i.test(line)).map((line) => inlinePlain(line.split('|').slice(2).join('|').replace(/\\n/g, ' '))).filter(Boolean);
      summary = texts.length ? texts.slice(0, 3).join(' · ') : '';
    } else {
      const said = lines.find((line) => line.replace(/[|:\s-]/g, '') && !/^\s*[\w-]+\s*:/.test(line)) || '';
      summary = said.split('|').map((part) => inlinePlain(part.trim())).filter(Boolean).join(' · ');
    }
    if (!summary) view.classList.add('fb-starter');
    view.append(h('span', { class: 'fb-info-icon', html: icon(flowKindIcon(kind), 20) }), h('span', { class: 'fb-info-text' }, h('b', { text: flowKindLabel(kind) }), h('span', { text: summary })));
    return;
  }
  if (!crop && kind === 'bibliography') {
    view.classList.add('fb-soon');
    return;
  }
  if (!crop) {
    view.classList.add('fb-wait');
    view.append(h('span', { class: 'fb-wait-icon', html: icon(flowKindIcon(kind), 22) }), h('span', { text: flowKindLabel(kind) }));
    return;
  }
  const scale = FLOW_L;
  const margin = marginPt();
  crop.rects.forEach((rect) => {
    const page = S.pages[rect.page] || crop.pages[rect.page];
    if (!page) return;
    const piece = h('div', { class: 'fb-crop' });
    const k = typeof flowPageK === 'function' ? flowPageK(rect.page) : 1;
    const bleed = kind === 'fullpage';
    const left = bleed ? 0 : rect.x0 === undefined ? margin : rect.x0;
    const inner = (bleed ? page.w : rect.x0 === undefined ? page.w - 2 * margin : rect.x1 - rect.x0) * scale * k;
    piece.style.width = `${inner}px`;
    const below = page.notes ? Math.max(0, Math.min(2, page.notes - FLOW_NOTE_GAP - rect.y1)) : 2;
    piece.style.height = `${Math.max(8, (rect.y1 - rect.y0 + 2 + below) * scale * k)}px`;
    shotShow(piece, page.url, () => (piece.style.backgroundImage = `url("${page.url}")`));
    piece.style.backgroundSize = `${page.w * scale * k}px ${page.h * scale * k}px`;
    piece.style.backgroundPosition = `${-left * scale * k}px ${-(rect.y0 - 2) * scale * k}px`;
    piece.style.margin = `${-2 * scale * k}px 0 ${-below * scale * k}px`;
    if (k < 1) piece.style.alignSelf = 'flex-start';
    if (rect.map) {
      piece.classList.add('fb-map');
      piece.mapFrame = { ...rect.map, left, top: rect.y0 - 2, scale: scale * k };
    }
    view.append(piece);
  });
  if (crop.stale) view.classList.add('fb-stale');
}

function flowFigureKey(node, view) {
  const crop = flowCropFor(node.attrs.src);
  const rects = crop ? crop.rects : null;
  const pages = (rects || []).map((rect) => {
    const page = S.pages[rect.page] || crop.pages[rect.page];
    return page ? [page.url, page.w, page.h, page.notes || 0, typeof flowPageK === 'function' ? flowPageK(rect.page) : 1] : 0;
  });
  const phone = document.documentElement.classList.contains('phone');
  const mark = node.attrs.kind === 'math' ? flowMathMark(node.attrs.src) : typeof annotateCan === 'function' && annotateCan(node);
  return JSON.stringify([node.attrs.kind, node.attrs.src, rects, pages, view.lastCrop && !(rects && rects.length) ? 1 : 0, marginPt(), FLOW_L, tabsPageless(), phone, mark]);
}

function flowCaptionMoves(view, node) {
  const kind = node.attrs.kind;
  const model = captionable(kind) ? captionModel(node.attrs.src, kind) : null;
  const on = Boolean(model && captionOn(model));
  return Boolean(view.capMove) || (view.capOn !== undefined && view.capOn !== on);
}

function flowCaptionEase(view, node, before) {
  const kind = node.attrs.kind;
  const model = captionable(kind) ? captionModel(node.attrs.src, kind) : null;
  const on = Boolean(model && captionOn(model));
  if (view.capOn !== undefined && view.capOn !== on) view.capMove = true;
  view.capOn = on;
  if (!view.capMove || view.classList.contains('fb-stale') || !view.querySelector('.fb-crop')) return;
  view.capMove = false;
  const after = view.offsetHeight;
  if (!before || Math.abs(after - before) < 2 || motionCalm()) return;
  const root = getComputedStyle(document.documentElement);
  view.getAnimations().forEach((anim) => anim.cancel());
  view.animate([{ height: `${before}px`, overflow: 'hidden' }, { height: `${after}px`, overflow: 'hidden' }], {
    duration: parseFloat(root.getPropertyValue('--slow')) || 280,
    easing: root.getPropertyValue('--ease').trim() || 'ease-out',
  });
}

function flowWrapPaint(dom, view, src) {
  const side = flowWraps(src);
  dom.classList.toggle('wraps', Boolean(side));
  dom.classList.toggle('wraps-left', side === 'left');
  if (!side) {
    dom.style.removeProperty('--wrap-w');
    return;
  }
  const crop = view.querySelector('.fb-crop');
  dom.style.setProperty('--wrap-w', crop ? crop.style.width : `${flowWidthOf(src)}%`);
  dom.style.setProperty('--wrap-grow', String(Math.max(1, Math.min(1.6, 100 / flowWidthOf(src)))));
}

const FlowFigure = () => TT.Node.create({
  name: 'figureBlock',
  group: 'block',
  atom: true,
  selectable: true,
  draggable: false,
  addAttributes() {
    return { kind: { default: 'figure' }, src: { default: '' }, uid: { default: null, rendered: false } };
  },
  parseHTML() {
    return [{ tag: 'div[data-fb]', getAttrs: (el) => ({ kind: el.dataset.kind || 'figure', src: el.dataset.src || '', uid: flowNextUid() }) }];
  },
  renderHTML({ node }) {
    return ['div', { 'data-fb': '', 'data-kind': node.attrs.kind, 'data-src': node.attrs.src }];
  },
  addNodeView() {
    return ({ node, getPos }) => {
      let current = node;
      const dom = h('div', { class: 'fb', 'data-kind': node.attrs.kind });
      const view = h('div', { class: 'fb-view' });
      const label = h('span', { class: 'fb-name' });
      const bar = h(
        'div',
        { class: 'fb-bar', contenteditable: 'false' },
        h('span', { class: 'fb-grip', html: icon('grip', 15), title: 'Drag to move' }),
        label,
        h('button', { type: 'button', tabindex: '-1', class: 'fb-btn round small square', html: icon('up', 15), title: 'Move up', onmousedown: (event) => flowBtn(event, () => flowMoveNode(getPos(), -1)) }),
        h('button', { type: 'button', tabindex: '-1', class: 'fb-btn round small square', html: icon('down', 15), title: 'Move down', onmousedown: (event) => flowBtn(event, () => flowMoveNode(getPos(), 1)) }),
        h('button', { type: 'button', tabindex: '-1', class: 'fb-btn round small square fb-mark', hidden: true, html: anIcon('<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>'), title: 'Mark up', onmousedown: (event) => flowBtn(event, () => annotateFigure(getPos())) }),
        h('button', { type: 'button', tabindex: '-1', class: 'fb-btn round small square', html: icon('copy', 15), title: 'Make a copy', onmousedown: (event) => flowBtn(event, () => flowDuplicate(getPos())) }),
        h('button', { type: 'button', tabindex: '-1', class: 'fb-btn round small square danger', html: icon('trash', 15), title: 'Delete', onmousedown: (event) => flowBtn(event, () => flowDelete(getPos())) }),
      );
      bar.querySelector('.fb-grip').addEventListener('pointerdown', (event) => {
        FLOW.handlePos = getPos();
        flowGripDown(event);
      });
      dom.append(view, bar);
      if (flowResizable(node.attrs.kind)) {
        ['left', 'right'].forEach((side) => {
          const grip = h('span', { class: `fb-size ${side}`, contenteditable: 'false', title: 'Drag to resize' });
          grip.addEventListener('pointerdown', (event) => flowResizeStart(event, dom, getPos, side));
          dom.append(grip);
        });
      }
      const paint = () => {
        const key = flowFigureKey(current, view);
        if (key === dom.drawnKey && dom.isConnected) return;
        dom.drawnKey = key;
        label.replaceChildren(h('span', { html: icon(flowKindIcon(current.attrs.kind), 14) }), h('span', { text: flowKindLabel(current.attrs.kind) }));
        bar.querySelector('.fb-grip').title = `${flowKindLabel(current.attrs.kind)}: drag to move`;
        dom.dataset.kind = current.attrs.kind;
        bar.querySelector('.fb-mark').hidden = !annotateCan(current);
        const before = view.isConnected && flowCaptionMoves(view, current) ? view.offsetHeight : 0;
        flowDrawView(view, current);
        flowWrapPaint(dom, view, current.attrs.src);
        if (typeof aiSlotPaint === 'function') aiSlotPaint(view, current, getPos);
        captionZone(dom, current, getPos);
        flowCaptionEase(view, current, before);
      };
      paint();
      dom.addEventListener('mousedown', (event) => {
        if (event.target.closest('.fb-bar, .sheet, .fb-size, .fb-cap')) return;
        event.preventDefault();
        FLOW.blockPress = true;
        try {
          FLOW.editor.chain().focus().setNodeSelection(getPos()).run();
        } finally {
          FLOW.blockPress = false;
        }
        flowPanelLater();
      });
      dom.addEventListener('dblclick', (event) => {
        if (event.target.closest('.fb-bar, .sheet, .fb-size, .fb-cap')) return;
        const zone = dom.querySelector(':scope > .fb-cap');
        if (!zone) return;
        event.preventDefault();
        captionEdit(getPos(), zone);
      });
      dom.flowRepaint = paint;
      return {
        dom,
        update(next) {
          if (next.type !== current.type) return false;
          const changed = next.attrs.src !== current.attrs.src || next.attrs.kind !== current.attrs.kind;
          current = next;
          if (changed) paint();
          return true;
        },
        selectNode() {
          dom.classList.add('on');
        },
        deselectNode() {
          dom.classList.remove('on');
        },
        stopEvent: (event) => Boolean(event.target.closest && event.target.closest('.fb-bar, .sheet, .fb-size, .fb-cap, .ai-slot')),
        ignoreMutation: () => true,
      };
    };
  },
});

function flowResizable(kind) {
  const schema = typeof schemaOf === 'function' ? schemaOf(kind) : null;
  return Boolean(schema && schema.keys && 'width' in schema.keys) && !['table', 'pipetable', 'code'].includes(kind);
}

function flowWraps(src) {
  const found = /^\s*(?:wrap|float)\s*:\s*(left|right)\b/im.exec(src || '');
  return found ? found[1].toLowerCase() : '';
}

function flowWidthOf(src) {
  const line = flowLines(src).find((item) => /^\s*width\s*:/i.test(item));
  const value = line ? line.replace(/^\s*width\s*:\s*/i, '').trim().toLowerCase() : '';
  const pct = value.match(/^([\d.]+)\s*%$/);
  if (pct) return Number(pct[1]);
  return { full: 100, large: 86, wide: 100, medium: 70, small: 50, half: 50 }[value] || (flowWraps(src) ? (/^\s*:::\s*(?:figure|image)\b/i.test(src) ? 36 : 40) : 86);
}

function flowWithWidth(src, pct) {
  const lines = flowLines(src);
  const value = `width: ${Math.round(pct)}%`;
  const at = lines.findIndex((item) => /^\s*width\s*:/i.test(item));
  if (at >= 0) lines[at] = value;
  else {
    const end = lines.findIndex((item, index) => index > 0 && (item.trim() === '---' || item.trim() === ':::'));
    lines.splice(end > 0 ? end : 1, 0, value);
  }
  return lines.join('\n');
}

function flowResizeStart(event, dom, getPos, side) {
  event.preventDefault();
  event.stopPropagation();
  liftCapture(event);
  const pos = getPos();
  const node = FLOW.editor.state.doc.nodeAt(pos);
  if (!node) return;
  const view = dom.querySelector('.fb-view');
  const beside = Boolean(flowWraps(node.attrs.src));
  const full = (beside ? dom.parentElement : view).getBoundingClientRect().width;
  const start = flowWidthOf(node.attrs.src);
  const reach = beside || /^\s*align\s*:\s*(?:left|right)\b/im.test(node.attrs.src) ? 1 : 2;
  const x0 = event.clientX;
  const frame = h('div', { class: 'fb-frame' }, h('span', { class: 'fb-badge' }));
  dom.append(frame);
  dom.classList.add('sizing');
  let pct = start;
  const paint = () => {
    frame.style.width = `${((pct / 100) * full) / flowZoom()}px`;
    frame.firstChild.textContent = `${Math.round(pct)}%`;
  };
  paint();
  const move = (moveEvent) => {
    const delta = ((moveEvent.clientX - x0) * (side === 'right' ? reach : -reach)) / full * 100;
    pct = Math.max(15, Math.min(100, Math.round((start + delta) / 5) * 5));
    paint();
  };
  const end = (keep) => {
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    window.removeEventListener('pointercancel', cancel);
    window.removeEventListener('blur', cancel);
    frame.remove();
    dom.classList.remove('sizing');
    return keep;
  };
  const cancel = () => end(false);
  const up = () => {
    if (!end(true) || pct === start) return;
    const now = flowSpotOf(node.attrs.uid);
    if (now === null) return;
    const current = FLOW.editor.state.doc.nodeAt(now);
    const src = flowWithWidth(current.attrs.src, pct);
    const old = FLOW.crops.get(current.attrs.src);
    if (old) FLOW.crops.set(src, { ...old, stale: true });
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(now, null, { ...current.attrs, src }));
    if (S.panel && S.panel.range && S.panel.range.uid === current.attrs.uid) openPanel(flowRangeFor(FLOW.map.find((item) => item && item.uid === current.attrs.uid)));
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
  window.addEventListener('pointercancel', cancel);
  window.addEventListener('blur', cancel);
}

function flowBtn(event, run) {
  event.preventDefault();
  event.stopPropagation();
  run();
}

const FlowParagraph = () => TT.Paragraph.extend({
  addAttributes() {
    return {
      opts: {
        default: null,
        parseHTML: (el) => {
          try {
            return el.dataset.opts ? JSON.parse(el.dataset.opts) : null;
          } catch (error) {
            return null;
          }
        },
        renderHTML: (attrs) => (attrs.opts && attrs.opts.length ? { 'data-opts': JSON.stringify(attrs.opts), style: flowOptsStyle(attrs.opts) } : {}),
      },
      hush: { default: null, rendered: false, keepOnSplit: false, parseHTML: (el) => el.dataset.hush || null },
    };
  },
});

const FlowHeading = () => TT.Heading.extend({
  addAttributes() {
    return {
      ...this.parent?.(),
      tail: { default: '', parseHTML: (el) => el.dataset.tail || '', renderHTML: (attrs) => (attrs.tail ? { 'data-tail': attrs.tail } : {}) },
    };
  },
}).configure({ levels: [1, 2, 3] });

const FlowCode = () => TT.StarterKit.config.addExtensions.call({ options: {} }).find((item) => item.name === 'code').extend({ excludes: '', priority: 2 });

const FlowQuote = () => TT.Blockquote.extend({ content: 'paragraph+' });

const FlowListItem = () => TT.Node.create({
  name: 'listItem',
  content: 'paragraph (paragraph | bulletList | orderedList)*',
  defining: true,
  parseHTML() {
    return [{ tag: 'li' }];
  },
  renderHTML({ HTMLAttributes }) {
    return ['li', HTMLAttributes, 0];
  },
  addKeyboardShortcuts() {
    return {
      Enter: () => this.editor.commands.splitListItem(this.name),
      Tab: () => this.editor.commands.sinkListItem(this.name),
      'Shift-Tab': () => this.editor.commands.liftListItem(this.name),
    };
  },
});

function flowOptValue(opts, key) {
  const found = (opts || []).find((line) => line.toLowerCase().startsWith(`${key}:`));
  return found ? found.slice(key.length + 1).trim() : '';
}

const FLOW_POINTS = { pt: 1, px: 0.75, in: 72, cm: 72 / 2.54, mm: 7.2 / 2.54 };

function flowOptLength(value, bare) {
  const found = value.match(/^(\d+(?:\.\d+)?)\s*(%|cm|mm|in|pt|px|em)?$/);
  if (!found) return '';
  const unit = found[2] || bare;
  return FLOW_POINTS[unit] ? `calc(${Number((found[1] * FLOW_POINTS[unit]).toFixed(2))} * var(--pt))` : `${found[1]}${unit}`;
}

function flowOptsStyle(opts) {
  const css = [];
  const align = flowOptValue(opts, 'align').toLowerCase();
  if (align) css.push(`text-align:${align === 'centre' ? 'center' : align}`);
  const size = flowOptValue(opts, 'size');
  if (size) css.push(`font-size:${flowOptLength(size, 'pt') || size}`);
  const look = flowOptValue(opts, 'style').toLowerCase();
  if (look.includes('bold')) css.push('font-weight:700');
  if (look.includes('italic')) css.push('font-style:italic');
  const indent = flowOptLength(flowOptValue(opts, 'indent'), '%');
  if (indent) css.push(`padding-left:${indent}`);
  const font = flowOptValue(opts, 'font');
  if (font) css.push(`font-family:"${font}",var(--doc-font)`);
  css.push(fmtStyle(['color', 'bg', 'spacing', 'line', 'weight'].map((key) => ({ key, value: flowOptValue(opts, key) })).filter((item) => item.value)));
  return css.filter(Boolean).join(';');
}

const FlowKeys = () => TT.Extension.create({
  name: 'flowKeys',
  priority: 1000,
  addKeyboardShortcuts() {
    return {
      'Mod-Shift-l': () => flowAlign('left'),
      'Mod-Shift-e': () => flowAlign('center'),
      'Mod-Shift-r': () => flowAlign('right'),
      'Mod-Shift-j': () => flowAlign('justify'),
      'Mod-Alt-0': () => this.editor.chain().focus().setParagraph().run(),
      'Mod-m': () => {
        flowNewChip('math');
        return true;
      },
      'Mod-k': () => false,
      'Shift-Enter': () => flowNoBreakHere() && this.editor.commands.first(({ commands }) => [() => commands.splitListItem('listItem'), () => commands.splitBlock()]),
      'Mod-Enter': () => flowPageBreak(),
      'Mod-Shift-Enter': () => flowPageBreak(),
      'Mod-Alt-m': () => {
        flowNoteAdd();
        return true;
      },
      'Mod-Alt-f': () => {
        flowNewChip('note');
        return true;
      },
      'Mod-\\': () => {
        flowClearFormat();
        return true;
      },
      'Mod-Space': () => {
        flowClearFormat();
        return true;
      },
      'Mod-z': () => this.editor.commands.undoInputRule(),
      Enter: () => {
        if (flowFigureSelected()) {
          flowSelectionChanged(true);
          return true;
        }
        return flowChipOpen() || flowCalloutExit() || flowHeadingExit();
      },
      Backspace: flowBackKey,
      'Mod-Backspace': flowBackKey,
      'Shift-Backspace': flowBackKey,
      Delete: flowDeleteKey,
      'Mod-Delete': flowDeleteKey,
      Tab: () => {
        const { $from } = this.editor.state.selection;
        for (let d = $from.depth; d > 0; d -= 1) if ($from.node(d).type.name === 'listItem') return false;
        return true;
      },
      'Shift-Tab': () => {
        const { $from } = this.editor.state.selection;
        for (let d = $from.depth; d > 0; d -= 1) if ($from.node(d).type.name === 'listItem') return false;
        return true;
      },
      'Alt-ArrowUp': () => flowMoveCurrent(-1),
      'Alt-ArrowDown': () => flowMoveCurrent(1),
      'Alt-Shift-ArrowUp': () => flowMoveSectionAtCaret(-1),
      'Alt-Shift-ArrowDown': () => flowMoveSectionAtCaret(1),
    };
  },
});

function flowPageBreak() {
  const found = TEMPLATES.find((item) => item.label === 'Page break');
  if (!found) return false;
  const { state } = FLOW.editor;
  const { $from, empty } = state.selection;
  if (!empty || $from.depth !== 1 || !$from.parent.isTextblock) {
    flowInsertTemplate(found);
    return true;
  }
  let made = null;
  flowDocFrom(flowBlocks(flowWithId(found.lines), 0)).forEach((node) => {
    if (!made && node.type.name === 'figureBlock') made = node.type.create({ ...node.attrs, uid: flowNextUid() });
  });
  if (!made) return false;
  let tr = state.tr;
  let caret;
  if ($from.parentOffset === 0) {
    const at = $from.before(1);
    tr = tr.insert(at, made);
    caret = $from.pos + made.nodeSize;
  } else {
    const atEnd = $from.parentOffset === $from.parent.content.size;
    tr = tr.split($from.pos, 1, atEnd ? [{ type: state.schema.nodes.paragraph }] : undefined);
    const between = $from.pos + 1;
    tr = tr.insert(between, made);
    caret = between + made.nodeSize + 1;
  }
  tr = tr.setSelection(TT.TextSelection.create(tr.doc, caret)).scrollIntoView();
  FLOW.editor.view.dispatch(tr);
  FLOW.editor.commands.focus();
  return true;
}

function flowHeadingExit() {
  const { editor } = FLOW;
  const { selection, storedMarks } = editor.state;
  const { $from, empty } = selection;
  if (!empty || $from.parent.type.name !== 'heading' || !$from.parentOffset || $from.parentOffset !== $from.parent.content.size) return false;
  const font = (storedMarks || $from.marks()).filter((mark) => mark.type.name === 'fmt').flatMap((mark) => attrList(mark.attrs.attrs)).filter((item) => item.key === 'font');
  return editor.chain().splitBlock({ keepMarks: false }).command(({ tr, state }) => {
    if (font.length) tr.setStoredMarks([state.schema.marks.fmt.create({ attrs: attrString(font) })]);
    return true;
  }).run();
}

function flowCalloutExit() {
  const { state } = FLOW.editor;
  const { $from, empty } = state.selection;
  if (!empty || $from.depth !== 2) return false;
  const box = $from.node(1);
  if (box.type.name !== 'callout') return false;
  const para = $from.parent;
  if (para.content.size || $from.index(1) !== box.childCount - 1 || box.childCount < 2) return false;
  const start = $from.before(2);
  let tr = state.tr.delete(start, start + para.nodeSize);
  const after = tr.mapping.map($from.after(1));
  tr = tr.insert(after, state.schema.nodes.paragraph.create());
  tr = tr.setSelection(TT.TextSelection.create(tr.doc, after + 1));
  FLOW.editor.view.dispatch(tr.scrollIntoView());
  return true;
}

function flowFigureEdge(dir) {
  const { state } = FLOW.editor;
  const { $from, empty } = state.selection;
  if (!empty || $from.depth < 1 || !$from.parent.isTextblock) return false;
  for (let d = $from.depth; d > 1; d -= 1) {
    const last = $from.node(d - 1).childCount - 1;
    if ($from.index(d - 1) !== (dir < 0 ? 0 : last)) return false;
  }
  if (dir < 0 ? $from.parentOffset !== 0 : $from.parentOffset !== $from.parent.content.size) return false;
  const top = $from.before(1);
  const node = $from.node(1);
  const near = dir < 0 ? state.doc.resolve(top).nodeBefore : state.doc.resolve(top + node.nodeSize).nodeAfter;
  if (!near || near.type.name !== 'figureBlock') return false;
  const blank = node.type.name === 'paragraph' && !node.content.size;
  let tr = state.tr;
  let at = dir < 0 ? top - near.nodeSize : top + node.nodeSize;
  if (blank) {
    tr = tr.delete(top, top + node.nodeSize);
    if (dir > 0) at = top;
  }
  FLOW.editor.view.dispatch(tr.setSelection(TT.NodeSelection.create(tr.doc, at)).scrollIntoView());
  return true;
}

function flowCalloutUnwrap() {
  const { state } = FLOW.editor;
  const { $from, empty } = state.selection;
  if (!empty || $from.depth !== 2 || $from.parentOffset) return false;
  const box = $from.node(1);
  if (box.type.name !== 'callout' || $from.index(1) !== 0) return false;
  if (box.textContent.trim()) return false;
  const start = $from.before(1);
  const tr = state.tr.replaceWith(start, start + box.nodeSize, state.schema.nodes.paragraph.create());
  FLOW.editor.view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, start + 1)));
  return true;
}
