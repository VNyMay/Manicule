const FLOW_LANGS = { english: 'en', french: 'fr', francais: 'fr', français: 'fr', arabic: 'ar', عربي: 'ar', العربية: 'ar', spanish: 'es', español: 'es', german: 'de', deutsch: 'de', italian: 'it', portuguese: 'pt', chinese: 'zh', mandarin: 'zh', japanese: 'ja', korean: 'ko', russian: 'ru', hindi: 'hi', dutch: 'nl', turkish: 'tr' };

function flowLang(value) {
  const text = String(value || '').trim().toLowerCase();
  if (/^[a-z]{2}(-[a-z]{2})?$/.test(text)) return text;
  return FLOW_LANGS[text] || 'en';
}

function flowPaper(size) {
  const mm = Math.round(size / (72 / 25.4)) * (72 / 25.4);
  const inch = Math.round(size / 18) * 18;
  const best = Math.abs(mm - size) <= Math.abs(inch - size) ? mm : inch;
  return Math.abs(best - size) < 1 ? best : size;
}

function flowStyle() {
  if (!FLOW.root) return;
  const set = S.settings || {};
  const page = S.pages[0] || flowLastPage() || { w: 595.28, h: 841.89 };
  const margin = marginPt();
  const size = parseFloat(set['font-size']) || 11;
  const zoom = size / 12;
  const scale = FLOW_L;
  const root = FLOW.root;
  const lang = flowLang(set.language);
  if (FLOW.editor && FLOW.editor.view.dom.lang !== lang) FLOW.editor.view.dom.lang = lang;
  if (typeof flowHyphSync === 'function') flowHyphSync();
  const heading = String(set['heading-font'] || '').trim();
  const vars = {
    '--pt': `${scale}px`,
    '--u': `${scale * zoom}px`,
    '--sheet-w': `${flowPaper(page.w) * scale}px`,
    '--sheet-h': `${page.h * scale}px`,
    '--pad': `${margin * scale}px`,
    '--doc-font': docFont(),
    '--lh': String(parseFloat(set['line-spacing']) || 1.8),
    '--flow-accent': set.accent || '#1f4e79',
    '--head-font': heading ? `"${heading.split(',')[0].trim()}",${docFont()}` : docFont(),
  };
  Object.entries(vars).forEach(([name, value]) => {
    if (root.style.getPropertyValue(name) !== value) root.style.setProperty(name, value);
  });
  const notes = /^(chicago-notes|chicago-nb|chicago-notes-bibliography|notes|footnotes)$/i.test(String(set.citations || '').trim());
  if (root.classList.contains('cite-notes') !== notes) root.classList.toggle('cite-notes', notes);
  let tag = document.getElementById('flow-look');
  if (!tag) {
    tag = h('style', { id: 'flow-look' });
    document.head.append(tag);
  }
  const look = flowLookCss(set, zoom);
  if (tag.textContent !== look) tag.textContent = look;
  FLOW.sizes = null;
  if (FLOW.holding) flowPaintSoon();
  else flowPaintBar();
}

async function flowRestyle() {
  if (!FLOW.on || !FLOW.editor || FLOW.restyling) return;
  FLOW.restyling = true;
  await afterPaint();
  FLOW.restyling = false;
  if (!FLOW.on || !S.name) return;
  const reading = flowSeen() && !FLOW.holding && !FLOW.resuming ? flowReading() : null;
  flowStyle();
  flowRenumber();
  flowFitPages();
  if (reading) flowReadBack(reading);
}

function flowLookCss(set, zoom) {
  const rules = [];
  const at = (value) => `calc(${value} * var(--u))`;
  const style = String(set['heading-style'] || 'rule').toLowerCase();
  const off = (value) => /^(no|off|false)$/i.test(String(value || ''));
  if (off(set.justify)) rules.push('.flow-doc p,.flow-doc li{text-align:start}');
  if (style === 'underline') rules.push(`.flow-doc h1,.flow-doc h2{font-weight:400;border-bottom:0;padding-bottom:0;text-decoration:underline;text-underline-offset:${at(3.5)}}.flow-doc h1{font-size:${at(17 / zoom)};margin-bottom:${at(14)}}.flow-doc h2{font-size:${at(14 / zoom)}}`);
  else if (style === 'plain') rules.push(`.flow-doc h1,.flow-doc h2{border-bottom:0;padding-bottom:0}.flow-doc h1{font-size:${at(17 / zoom)};margin-bottom:${at(12)}}`);
  else if (style === 'accent') rules.push(`.flow-doc h1,.flow-doc h2,.flow-doc h3{color:var(--flow-accent)}.flow-doc h1{border-bottom:0;padding-bottom:0;margin:${at(20)} 0 ${at(6)};font-size:${at(15 / zoom)};line-height:1.3}.flow-doc h2{margin:${at(14)} 0 ${at(4)};font-size:${at(12.5 / zoom)}}.flow-doc h3{margin:${at(10)} 0 ${at(2)}}`);
  else if (style === 'bold') rules.push(`.flow-doc h1,.flow-doc h2,.flow-doc h3{border-bottom:0;padding-bottom:0;font-weight:700;font-style:normal}.flow-doc h1{margin:${at(18)} 0 ${at(6)};font-size:${at(16 / zoom)}}.flow-doc h2{margin:${at(14)} 0 ${at(4)};font-size:${at(13 / zoom)}}.flow-doc h3{margin:${at(12)} 0 ${at(2)};font-size:${at(11.5 / zoom)}}`);
  const big = parseFloat(set['heading-size']);
  if (big) rules.push(`.flow-doc h1{font-size:${at(big / zoom)}}.flow-doc h2{font-size:${at((big * 0.85) / zoom)}}`);
  const colour = String(set['heading-color'] || '').trim();
  if (/^(#[0-9a-f]{3,8}|[a-z]+)$/i.test(colour)) rules.push(`.flow-doc h1,.flow-doc h2,.flow-doc h3{color:${colour}}`);
  const align = String(set['heading-align'] || '').trim().toLowerCase();
  if (['center', 'centre', 'right'].includes(align)) rules.push(`.flow-doc h1,.flow-doc h2{text-align:${align === 'right' ? 'right' : 'center'}}`);
  if (/^(upper|caps|uppercase)$/i.test(String(set['heading-case'] || '').trim())) rules.push('.flow-doc h1,.flow-doc h2{text-transform:uppercase;letter-spacing:0.04em}');
  [['h2-size', 'h2'], ['h3-size', 'h3']].forEach(([key, tag]) => {
    const value = parseFloat(set[key]);
    if (value) rules.push(`.flow-doc ${tag}{font-size:${at(value / zoom)}}`);
  });
  const indent = String(set['paragraph-indent'] || '').trim();
  if (indent && !/^(no|none|0)$/i.test(indent)) rules.push(`.flow-doc > p{text-indent:${/^[\d.]+$/.test(indent) ? at(indent) : indent}}`);
  const spacing = parseFloat(set['paragraph-spacing']);
  if (spacing >= 0 && String(set['paragraph-spacing'] || '').trim()) rules.push(`.flow-doc p{margin-bottom:${at(spacing)}}`);
  return rules.join('\n');
}


function flowChipify() {
  const state = FLOW.editor.state;
  const type = state.schema.nodes.chip;
  const caret = state.selection.empty ? state.selection.from : -1;
  const found = [];
  state.doc.descendants((node, pos) => {
    if (!node.isText || node.marks.some((mark) => mark.type.name === 'code')) return;
    const pattern = /(^|[^\w@/.[\\-])(@[A-Za-z][\w-]*\d[\w-]*(?: ?\[[^\]@;]+\](?![({]))?)/g;
    let match = pattern.exec(node.text);
    while (match) {
      const key = match[2].replace(/ ?\[([^\]]+)\]$/, ' [$1]');
      if (S.cites && S.cites[key]) {
        const from = pos + match.index + match[1].length;
        found.push({ from, to: from + match[2].length, kind: 'cite', src: key, label: S.cites[key], marks: node.marks });
      }
      match = pattern.exec(node.text);
    }
    const refs = /(^|[^\w@/.])@(fig|tbl|eq|sec|code|def|thm):([\w.-]*\w)/g;
    let ref = refs.exec(node.text);
    while (ref) {
      const from = pos + ref.index + ref[1].length;
      const to = from + ref[0].length - ref[1].length;
      const key = `${ref[2]}:${ref[3]}`;
      if (to !== caret) found.push({ from, to, kind: 'ref', src: `@${key}`, label: (S.labels && S.labels[key]) || `${FLOW_REF_NAMES[ref[2]]} ?`, marks: node.marks });
      ref = refs.exec(node.text);
    }
  });
  if (!found.length) return;
  const past = FLOW.editor.can().undo();
  const typed = ({ from }) => past && !(FLOW_WRITTEN.get(state.doc.resolve(from).node(1)) || {}).lines;
  let moved = null;
  [found.filter((item) => !typed(item)), found.filter(typed)].forEach((items, own) => {
    if (!items.length) return;
    const at = (pos, side) => (moved ? moved.map(pos, side) : pos);
    const { tr } = FLOW.editor.state;
    items.sort((a, b) => b.from - a.from).forEach((item) => tr.replaceWith(at(item.from, 1), at(item.to, -1), type.create({ kind: item.kind, src: item.src, label: item.label }, null, flowChipKeeps(item.marks))));
    flowAside(() => FLOW.editor.view.dispatch(tr.setMeta(own ? FLOW_CLOSE_HISTORY : 'addToHistory', Boolean(own))));
    if (own) FLOW.turned = FLOW.editor.state.doc;
    moved = tr.mapping;
  });
  flowWriteOver(flowChildren(state.doc), flowChildren(FLOW.editor.state.doc));
  FLOW.doc = FLOW.editor.state.doc;
  FLOW.map = flowAlignedMap(S.source);
}

function flowAfterRender(sent) {
  if (!FLOW.editor || sent === undefined) return;
  flowChipify();
  const { blocks } = flowSplit(sent);
  const pages = S.pages.map((page) => ({ ...page }));
  const byStart = new Map(S.ranges.map((range) => [range.start, range]));
  const rectsOf = [];
  blocks.forEach((block) => {
    const range = byStart.get(block.start);
    const rects = range ? S.regions[String(range.id)] || [] : [];
    rectsOf.push(rects, ...Array(flowBlockNodes(block) - 1).fill([]));
    if (!['heading', 'para', 'list', 'quote'].includes(block.kind) && !(block.kind === 'text' && flowTextOptions(block.lines)) && !flowCalloutParts(block)) FLOW.crops.set(flowSource(block), { rects, pages });
  });
  FLOW.root.querySelectorAll('.fb').forEach((dom) => dom.flowRepaint && dom.flowRepaint());
  FLOW.root.querySelectorAll('.fchip.ref, .fchip.cite').forEach((dom) => {
    const kind = dom.classList.contains('ref') ? 'ref' : 'cite';
    const label = flowChipLabel(kind, dom.dataset.src, dom.textContent);
    if (kind === 'cite') flowCitePaint(dom, label);
    else if (label && dom.textContent !== label) dom.textContent = label;
    if (kind === 'ref') {
      const missing = !(S.labels && S.labels[String(dom.dataset.src || '').replace(/^@/, '')]);
      dom.classList.toggle('missing', missing);
      dom.title = missing ? 'Missing figure or table' : '';
    }
  });
  flowStyle();
  flowRenumber();
  FLOW.lastRects = sent === S.source ? rectsOf : null;
  FLOW.rectsSource = sent;
  flowFrontPages(blocks, rectsOf);
  flowMarkers();
  flowRevealInserted();
}

function flowRevealInserted() {
  const want = FLOW.reveal;
  if (!want || Date.now() > want.until) {
    FLOW.reveal = null;
    return;
  }
  const sel = FLOW.editor.state.selection;
  if (!(sel instanceof TT.NodeSelection && sel.node.attrs.uid === want.uid)) {
    FLOW.reveal = null;
    return;
  }
  const dom = flowDomFor(want.uid);
  if (!dom || !dom.querySelector('.fb-crop')) return;
  FLOW.reveal = null;
  requestAnimationFrame(() => {
    const scroll = $('#scroll');
    const box = scroll.getBoundingClientRect();
    const rect = dom.getBoundingClientRect();
    let shift = 0;
    if (rect.bottom > box.bottom - 16) shift = Math.min(rect.bottom - box.bottom + 32, rect.top - box.top - 24);
    else if (rect.top < box.top + 16) shift = rect.top - box.top - 40;
    if (Math.abs(shift) > 4) scroll.scrollBy({ top: shift, behavior: motionCalm() ? 'auto' : 'smooth' });
  });
}

const FLOW_GAP = 28;
const FLOW_L = 96 / 72;

function flowZoom() {
  return (S.scale || FLOW_L) / FLOW_L;
}

function flowSeenZoom() {
  if (FLOW.seenZoom) return FLOW.seenZoom;
  const width = FLOW.zoomer ? parseFloat(getComputedStyle(FLOW.zoomer).width) : 0;
  const seen = width > 0 ? FLOW.zoomer.getBoundingClientRect().width / width : 0;
  FLOW.seenZoom = seen > 0 ? seen : flowZoom();
  queueMicrotask(() => {
    FLOW.seenZoom = 0;
  });
  return FLOW.seenZoom;
}

function flowPrintGrid() {
  const ratio = window.devicePixelRatio || 1;
  if (FLOW.ratio !== ratio) {
    FLOW.ratio = ratio;
    matchMedia(`(resolution: ${ratio}dppx)`).addEventListener('change', flowNewScreen, { once: true });
  }
  return /Windows/.test(navigator.userAgent) && 'currentCSSZoom' in FLOW.zoomer ? 1 / ratio : 1;
}

function flowNewScreen() {
  if (!FLOW.zoomer || window.devicePixelRatio === FLOW.ratio) return;
  flowZoomBox();
  if (FLOW.on) flowMarkers();
}

function flowZoomSay(zoom) {
  [typeof SHEET !== 'undefined' && SHEET.root, typeof NOTES !== 'undefined' && NOTES.rail].forEach((node) => node && node.style.setProperty('--doc-zoom', zoom));
  clearTimeout(FLOW.zoomSaid);
  if (TOUCH_SIDE.matches) FLOW.zoomSaid = setTimeout(() => FLOW.zoomer.style.setProperty('--doc-zoom', flowZoom()), FLOW.zoomer.style.getPropertyValue('--doc-zoom') ? 140 : 0);
}

function flowZoomBox() {
  if (!FLOW.zoomer) return;
  FLOW.seenZoom = 0;
  const zoom = flowZoom();
  const grid = flowPrintGrid();
  FLOW.zoomer.style.zoom = grid === 1 ? '' : grid;
  FLOW.zoomer.style.transform = zoom === grid ? '' : `scale(${zoom / grid})`;
  flowZoomSay(zoom);
  FLOW.zoomBox.style.width = `${FLOW.zoomer.offsetWidth * zoom}px`;
  if (FLOW.bar) FLOW.bar.style.setProperty('--page-w', `${FLOW.zoomer.offsetWidth * zoom}px`);
  FLOW.zoomBox.style.height = `${FLOW.zoomer.offsetHeight * zoom}px`;
  flowRoom();
  if (FLOW.replace) FLOW.replace();
  swipeFlowSoon();
}

function flowLastPage(path = S.path) {
  try {
    const kept = JSON.parse(localStorage.getItem(`manicule.front:${path}`) || 'null');
    return kept && kept.w > 0 && kept.h > 0 ? kept : null;
  } catch (error) {
    return null;
  }
}

function flowKeepPage(count) {
  if (!S.path || !S.pages[0]) return;
  try {
    localStorage.setItem(`manicule.front:${S.path}`, JSON.stringify({ front: tabsEdges().first ? count : 0, w: S.pages[0].w, h: S.pages[0].h }));
  } catch (error) {
    return;
  }
}

function flowFrontWait() {
  if (!FLOW.front || tabsPageless() || !tabsEdges().first) return;
  const kept = flowLastPage();
  const page = kept || { w: 595.28, h: 841.89 };
  const count = kept ? kept.front : (typeof coverIsOn === 'function' && coverIsOn() ? 1 : 0) + (frontContentsOn() ? 1 : 0);
  const sheets = Array.from({ length: count }, () => {
    const sheet = h('div', { class: 'flow-page-sheet waiting' });
    sheet.style.width = `${page.w * FLOW_L}px`;
    sheet.style.height = `${page.h * FLOW_L}px`;
    return sheet;
  });
  FLOW.front.replaceChildren(...sheets);
  FLOW.front.hidden = !sheets.length;
}

function flowFrontPages(blocks, rectsOf) {
  const firstBody = rectsOf.reduce((low, rects) => (rects.length ? Math.min(low, rects[0].page) : low), Infinity);
  const count = Number.isFinite(firstBody) ? firstBody : 0;
  FLOW.frontCount = count;
  flowKeepPage(count);
  if (tabsPageless() || !tabsEdges().first) {
    FLOW.front.replaceChildren();
    FLOW.front.hidden = true;
    flowCoverToggle(false, null);
    return;
  }
  const items = [];
  const coverOn = typeof coverIsOn === 'function' && coverIsOn();
  const contentsOn = frontContentsOn();
  for (let i = 0; i < count; i += 1) {
    const page = S.pages[i];
    if (!page) continue;
    const isCover = coverOn && i === 0;
    const label = isCover ? 'Design the cover' : i === (coverOn ? 1 : 0) && contentsOn ? 'Contents settings' : 'Settings';
    const sheet = h('div', { class: 'flow-page-sheet' });
    sheet.style.width = `${page.w * FLOW_L}px`;
    sheet.style.height = `${page.h * FLOW_L}px`;
    const picture = h('img', { alt: '', draggable: 'false' });
    shotShow(sheet, page.url, () => (picture.src = page.url));
    sheet.append(picture, h('span', { class: 'flow-page-tag', html: `${icon(isCover ? 'shapes' : 'gear', 14)}<span>${label}</span>` }));
    sheet.addEventListener('click', () => {
      if (isCover) {
        if (typeof cvEnterPage === 'function') afterPaint().then(() => cvEnterPage());
        else if (typeof openCover === 'function') openCover();
      } else openSettings(label === 'Contents settings' ? 'contents' : 'page');
    });
    items.push(sheet);
  }
  shotsDrop((node) => FLOW.front.contains(node));
  FLOW.front.replaceChildren(...items);
  FLOW.front.hidden = !items.length;
  flowCoverToggle(coverOn, items[0] || FLOW.sheet, contentsOn);
  if (FLOW.replace) FLOW.replace();
}

function flowCoverToggle(on, host, contents = frontContentsOn()) {
  document.querySelectorAll('.flow-page-switches').forEach((node) => node.remove());
  if (!host) return;
  host.append(frontSwitches(on, contents, true));
}

function frontContentsOn() {
  return !/^(no|off|false)$/i.test(String((S.settings && S.settings.contents) || 'no').trim());
}

function frontSwitches(cover, contents, write = false) {
  return h('div', { class: `page-switches${write ? ' flow-page-switches' : ''}`, contenteditable: 'false' }, frontSwitch('cover', cover, write), frontSwitch('contents', contents, write));
}

function frontSwitch(key, on, write) {
  const name = key === 'cover' ? 'Cover' : 'Contents';
  const what = key === 'cover' ? 'cover' : 'contents page';
  const button = h('button', {
    type: 'button',
    role: 'switch',
    'aria-checked': String(on),
    class: `cover-toggle${key === 'contents' ? ' contents-toggle' : ''}${write ? ` flow-${key}-toggle` : ''}${on ? ' on' : ''}`,
    contenteditable: 'false',
    title: on ? `Turn the ${what} off` : `Turn the ${what} on`,
    html: `<span class="switch"><i></i></span><span>${name}</span>`,
  });
  if (write) {
    button.addEventListener('mousedown', (event) => {
      event.preventDefault();
      event.stopPropagation();
    });
  }
  let timer = null;
  button.addEventListener('click', (event) => {
    event.stopPropagation();
    const want = button.classList.toggle('on');
    button.setAttribute('aria-checked', String(want));
    clearTimeout(timer);
    timer = setTimeout(() => {
      if (want === on) return;
      commitHistory();
      if (key === 'contents') setHeader('contents', want ? 'yes' : 'no');
      else if (!want) setHeader('cover', 'no');
      else {
        setHeader('cover', 'yes');
        if (!headerValue('cover-style')) setHeader('cover-style', 'classic');
      }
      commitHistory();
    }, 180);
  });
  return button;
}

function flowGapAt(gap) {
  return gap.page * 100000 + (gap.y0 || 0);
}

function flowFloats(node) {
  return node.type.name === 'figureBlock' && Boolean(flowWraps(node.attrs.src));
}

const FLOW_BESIDE = new Set(['paragraph', 'bulletList', 'orderedList', 'blockquote']);

const FLOW_BETWEEN = new Set(['pagebreak', 'blank', 'overlay', 'numbering']);

function flowBetween(node) {
  return node.type.name === 'figureBlock' && FLOW_BETWEEN.has(((node.attrs.src || '').match(/^\s*:::\s*([\w-]+)/) || [])[1]);
}

const FLOW_BARE_BOXES = new Set(['note', 'remark']);

function flowPageLayout() {
  const rectsOf = FLOW.lastRects;
  if (!rectsOf || FLOW.rectsSource !== S.source || !S.pages.length) return null;
  const doc = FLOW.editor.state.doc;
  const entries = [];
  let k = 0;
  doc.forEach((node, offset) => {
    if (!flowNodeLines(node).length) return;
    let rects = (rectsOf[k] || []).filter((rect, i) => i === 0 || node.type.name === 'figureBlock' || rect.y1 - rect.y0 >= 6);
    if (node.type.name === 'heading' && rects.length > 1) rects = [rects.reduce((best, rect) => (rect.y1 - rect.y0 > best.y1 - best.y0 ? rect : best))];
    if (rects.length && node.type.name !== 'figureBlock') {
      const inset = node.type.name === 'callout' && FLOW_BARE_BOXES.has(node.attrs.kind) ? (8 * flowBaseSize()) / 12 : 0;
      const top = rects[0].top === undefined ? rects[0].y0 : rects[0].top;
      if (inset || top !== rects[0].y0) rects = [{ ...rects[0], y0: top - inset }, ...rects.slice(1)];
    }
    entries.push({ offset, node, rects });
    k += 1;
  });
  const first = FLOW.frontCount || 0;
  const breaks = [];
  const seen = new Set();
  const ends = {};
  const tops = {};
  const lifts = [];
  const where = (rect) => rect.page * 100000 + rect.y0;
  let fence = null;
  entries.forEach((entry) => {
    const rect = entry.rects[0];
    if (!rect) return;
    if (entry.node.type.name === 'figureBlock' && !flowFloats(entry.node)) {
      fence = fence === null ? where(rect) : Math.min(fence, where(rect));
      return;
    }
    if (fence !== null && entry.node.type.name !== 'figureBlock' && where(rect) < fence - 1) {
      entry.lifted = true;
      lifts.push({ offset: entry.offset, next: entry.offset + entry.node.nodeSize, page: rect.page, y0: rect.y0 });
      return;
    }
    fence = null;
  });
  let firstTop = null;
  entries.forEach((entry, index) => {
    entry.rects.forEach((rect, i) => {
      ends[rect.page] = Math.max(ends[rect.page] || 0, rect.y1);
      tops[rect.page] = Math.min(rect.page in tops ? tops[rect.page] : Infinity, rect.y0);
      if (entry.lifted) {
        if (i > 0 && rect.page > entry.rects[i - 1].page) breaks.push({ page: rect.page, offset: entry.offset, node: entry.node, part: i, rects: entry.rects, y0: rect.y0, skip: 0, apart: true });
        return;
      }
      if (rect.page === first && firstTop === null) firstTop = rect.y0;
      if (rect.page > first && !seen.has(rect.page)) {
        let lead = index;
        while (i === 0 && lead > 0 && !entries[lead - 1].rects.length && flowBetween(entries[lead - 1].node)) lead -= 1;
        breaks.push({ page: rect.page, offset: entries[lead].offset, node: entry.node, part: i, rects: entry.rects, y0: rect.y0, skip: index - lead });
      }
      seen.add(rect.page);
    });
  });
  const nudges = [];
  const firsts = new Set();
  let prev = null;
  entries.forEach((entry) => {
    const rect = entry.rects[0];
    if (!rect || entry.lifted) return;
    const last = prev && prev.rects[prev.rects.length - 1];
    if (!firsts.has(rect.page)) {
      firsts.add(rect.page);
      if (rect.page === first && !flowFloats(entry.node)) nudges.push({ offset: entry.offset, page: rect.page, y0: rect.y0 });
    } else if (last && last.page === rect.page && rect.y0 > last.y0 && !flowFloats(entry.node) && !flowFloats(prev.node)) nudges.push({ offset: entry.offset, page: rect.page, y0: rect.y0, room: Math.max(0, rect.y0 - last.y1) });
    entry.rects.forEach((item) => firsts.add(item.page));
    prev = entry;
  });
  const edges = tabsEdges();
  const used = entries.flatMap((entry) => entry.rects.map((rect) => rect.page));
  const last = edges.last || !used.length ? S.pages.length - 1 : Math.max(...used);
  return { first, last, breaks, nudges, lifts, ends, tops, firstTop: firstTop === null ? marginPt() : firstTop, cutTop: !edges.first, cutBottom: !edges.last };
}

function flowSheetPage(index) {
  return S.pages[index] || S.pages[S.pages.length - 1];
}

function flowPageK(index) {
  const page = flowSheetPage(index);
  const base = S.pages[FLOW.frontCount || 0] || S.pages[0];
  if (!page || !base || page.w <= base.w + 1) return 1;
  return base.w / page.w;
}

function flowPageTop(page) {
  const first = FLOW.frontCount || 0;
  const held = FLOW.pageTops;
  const tops = held && held.pages === S.pages && held.first === first ? held.tops : [0];
  if (!held || held.tops !== tops) FLOW.pageTops = { pages: S.pages, first, tops };
  for (let at = tops.length; at <= page - first; at += 1) {
    const p = first + at - 1;
    tops.push(tops[at - 1] + (flowSheetPage(p) ? flowSheetPage(p).h * flowPageK(p) : 842) * FLOW_L + FLOW_GAP);
  }
  return tops[Math.max(0, page - first)];
}

function flowSplitPos(item) {
  const view = FLOW.editor.view;
  const dom = view.nodeDOM(item.offset);
  if (!dom || !dom.getBoundingClientRect) return null;
  const before = item.rects.slice(0, item.part).reduce((sum, rect) => sum + Math.max(0, rect.y1 - rect.y0), 0) * FLOW_L;
  const top = dom.getBoundingClientRect().top;
  const zoom = flowSeenZoom();
  const walker = document.createTreeWalker(dom, NodeFilter.SHOW_TEXT);
  let best = null;
  let node = walker.nextNode();
  while (node) {
    if (!node.parentElement.closest('.hnum, [contenteditable="false"]')) {
      const range = document.createRange();
      range.selectNodeContents(node);
      [...range.getClientRects()].forEach((rect) => {
        if (!rect.width) return;
        const line = (rect.top - top) / zoom;
        if (line >= before - (rect.height / zoom) * 0.45 && (!best || rect.top < best.top - 1 || (Math.abs(rect.top - best.top) <= 1 && rect.left < best.left))) best = rect;
      });
    }
    node = walker.nextNode();
  }
  if (!best) return null;
  const spot = view.posAtCoords({ left: best.left + 1, top: best.top + best.height / 2 });
  if (!spot) return null;
  const $pos = view.state.doc.resolve(spot.pos);
  if ($pos.parentOffset === 0 && $pos.depth >= 2 && $pos.node($pos.depth - 1).type.name === 'listItem' && $pos.index($pos.depth - 1) === 0) return $pos.before($pos.depth - 1);
  return spot.pos;
}

const FLOW_MOVES = ['transform', 'translate', 'scale', 'rotate'];

function flowStill(work) {
  const dom = FLOW.editor && FLOW.editor.view.dom;
  if (!dom || FLOW.still || !dom.getAnimations) return work();
  const held = [];
  dom.getAnimations({ subtree: true }).forEach((move) => {
    const effect = move.effect;
    if (!effect || effect.target === dom || !effect.setKeyframes || move instanceof CSSTransition) return;
    const frames = effect.getKeyframes();
    if (frames.some((frame) => FLOW_MOVES.some((name) => name in frame))) held.push([effect, frames]);
  });
  if (!held.length) return work();
  FLOW.still = true;
  held.forEach(([effect]) => effect.setKeyframes([]));
  try {
    return work();
  } finally {
    held.forEach(([effect, frames]) => effect.setKeyframes(frames));
    FLOW.still = false;
  }
}

function flowMarkers() {
  return flowStill(flowMarkersNow);
}

function flowMarkersNow() {
  if (!FLOW.marks || !FLOW.editor || !FLOW.on) return;
  if (tabsPageless()) return tabsPaintPageless();
  FLOW.sheet.classList.remove('pageless');
  const layout = flowPageLayout();
  if (!layout) {
    flowFitPages();
    return;
  }
  const view = FLOW.editor.view;
  const indexOf = new Map();
  view.state.doc.forEach((node, offset, index) => indexOf.set(offset, index));
  const sign = `${layout.breaks.map((item) => `${indexOf.get(item.offset)}:${item.page}:${item.part}:${item.skip}`).join(',')}|${layout.nudges.map((item) => indexOf.get(item.offset)).join(',')}|${layout.lifts.map((item) => indexOf.get(item.offset)).join(',')}|${FLOW_L}|${S.pages.length}`;
  const sameText = Boolean(FLOW.pageNodes) && layout.breaks.every((item, i) => item.part === 0 || item.node.type.name === 'figureBlock' || FLOW.pageNodes[i] === item.node);
  FLOW.pageInfo = layout;
  FLOW.lifts = layout.lifts;
  FLOW.pageNodes = layout.breaks.map((item) => item.node);
  const alive = FLOW.gaps && FLOW.gaps.every((gap) => gap.kind === 'piece' || gap.el.isConnected);
  if (sign === FLOW.pageSign && sameText && alive) {
    FLOW.gaps.forEach((gap) => {
      if (gap.kind === 'end') {
        gap.page = layout.last;
        return;
      }
      const item = gap.kind === 'nudge' ? layout.nudges[gap.ni] : layout.breaks[gap.bi];
      if (!item) return;
      gap.page = item.page;
      gap.y0 = item.y0;
      gap.room = item.room || 0;
    });
  } else {
    FLOW.pageSign = sign;
    flowPagesRebuild(layout);
  }
  flowFitPages();
}

const FLOW_NODE_IDS = new WeakMap();
const FLOW_SPLIT_CACHE = new WeakMap();
let FLOW_NODE_NEXT = 0;
let FLOW_GAP_NEXT = 0;

function flowNodeId(node) {
  let id = FLOW_NODE_IDS.get(node);
  if (!id) {
    FLOW_NODE_NEXT += 1;
    id = FLOW_NODE_NEXT;
    FLOW_NODE_IDS.set(node, id);
  }
  return id;
}

function flowSplitCached(item, measure, width) {
  const view = FLOW.editor.view;
  const before = item.rects.slice(0, item.part).reduce((sum, rect) => sum + Math.max(0, rect.y1 - rect.y0), 0);
  const prev = view.state.doc.resolve(item.offset).nodeBefore;
  const stamp = [item.part, before.toFixed(2), width(), typeof FLOW_HYPH !== 'undefined' ? FLOW_HYPH.name : '', document.fonts.status, prev ? prev.type.name : ''].join('|');
  let known = FLOW_SPLIT_CACHE.get(item.node);
  if (known && known.has(stamp)) {
    const rel = known.get(stamp);
    return rel === null ? null : item.offset + rel;
  }
  measure();
  const pos = flowSplitPos(item);
  if (!known) {
    known = new Map();
    FLOW_SPLIT_CACHE.set(item.node, known);
  }
  known.set(stamp, pos === null ? null : pos - item.offset);
  return pos;
}

function flowPagesRebuild(layout) {
  const view = FLOW.editor.view;
  const doc = view.state.doc;
  const old = new Map();
  const pieces = new Map();
  (FLOW.gaps || []).forEach((gap) => {
    if (gap.kind === 'piece') pieces.set(`${gap.uid}:${gap.part}`, gap);
    else if (gap.ident && gap.gapId && gap.el.isConnected && !old.has(gap.ident)) old.set(gap.ident, gap);
  });
  const keep = new Set();
  const add = [];
  const gaps = [];
  const set = FLOW_PAGES_KEY.getState(view.state);
  const placed = new Map(set.find(undefined, undefined, (spec) => spec.gapId).map((deco) => [deco.spec.gapId, deco.from]));
  const names = new Map();
  const seen = new Map();
  doc.forEach((node, offset) => {
    const id = flowNodeId(node);
    const count = seen.get(id) || 0;
    seen.set(id, count + 1);
    names.set(offset, `${id}.${count}`);
  });
  const name = (offset) => names.get(offset) || `@${offset}`;
  const take = (ident, make, fields, pos) => {
    const was = old.get(ident);
    if (was && !keep.has(was.gapId) && placed.get(was.gapId) === pos) {
      keep.add(was.gapId);
      old.delete(ident);
      Object.assign(was, fields);
      gaps.push(was);
      return;
    }
    FLOW_GAP_NEXT += 1;
    const gapId = `g${FLOW_GAP_NEXT}`;
    const made = make(gapId);
    add.push(made.deco);
    gaps.push(Object.assign({ el: made.el, ident, gapId }, fields));
  };
  const widget = (tag, cls, pos, side) => (gapId) => {
    const el = h(tag, { class: cls, contenteditable: 'false' });
    return { el, deco: TT.Decoration.widget(pos, () => el, { side, key: gapId, gapId, holds: side < 0 && tag === 'div', ignoreSelection: true }) };
  };
  let measuring = false;
  let known = null;
  const width = () => {
    if (known === null) known = view.dom.clientWidth;
    return known;
  };
  const measure = () => {
    if (measuring) return;
    measuring = true;
    view.dom.classList.add('pg-measuring');
  };
  try {
    layout.breaks.forEach((item, bi) => {
      if (item.part > 0 && item.node.type.name === 'figureBlock') {
        const was = pieces.get(`${item.node.attrs.uid}:${item.part}`);
        pieces.delete(`${item.node.attrs.uid}:${item.part}`);
        gaps.push(Object.assign(was || { el: h('div', { class: 'pg-gap piece', contenteditable: 'false' }) }, { page: item.page, y0: item.y0, kind: 'piece', uid: item.node.attrs.uid, part: item.part, bi }));
        return;
      }
      if (item.part === 0) {
        take(`b:${name(item.offset)}:${item.skip}`, widget('div', 'pg-gap', item.offset, -1), { page: item.page, y0: item.y0, kind: 'block', bi, skip: item.skip }, item.offset);
        return;
      }
      const pos = flowSplitCached(item, measure, width);
      if (pos === null && item.apart) return;
      if (pos === null) {
        const next = item.offset + item.node.nodeSize;
        if (next >= doc.content.size) return;
        take(`a:${name(item.offset)}:${item.part}`, widget('div', 'pg-gap', next, -1), { page: item.page, y0: item.y0, kind: 'block', bi, skip: 0 }, next);
        return;
      }
      take(`i:${name(item.offset)}:${item.part}:${pos - item.offset}`, widget('span', 'pg-gap inline', pos, -1), { page: item.page, y0: item.y0, kind: 'inline', bi }, pos);
    });
  } finally {
    if (measuring) view.dom.classList.remove('pg-measuring');
  }
  layout.nudges.forEach((item, ni) => {
    const beside = FLOW_BESIDE.has((doc.nodeAt(item.offset) || doc).type.name);
    take(`n:${name(item.offset)}`, widget('div', `pg-gap nudge${beside ? ' beside' : ''}`, item.offset, -1), { page: item.page, y0: item.y0, room: item.room || 0, kind: 'nudge', ni }, item.offset);
  });
  pieces.forEach((gap) => gap.el.remove());
  const lifts = [];
  layout.lifts.forEach((item, li) => {
    const node = doc.nodeAt(item.offset);
    if (node) lifts.push(TT.Decoration.node(item.offset, item.offset + node.nodeSize, { class: 'pg-lift', 'data-lift': String(li) }, { lift: true }));
  });
  gaps.sort((a, b) => flowGapAt(a) - flowGapAt(b));
  take('end', widget('div', 'pg-gap end', doc.content.size, 1), { page: layout.last, kind: 'end' }, doc.content.size);
  const drop = set.find(undefined, undefined, (spec) => spec.lift || (spec.gapId && !keep.has(spec.gapId)));
  FLOW.gaps = gaps;
  if (!drop.length && !add.length && !lifts.length) return;
  view.dispatch(view.state.tr.setMeta(FLOW_PAGES_KEY, set.remove(drop).add(doc, [...add, ...lifts])).setMeta('addToHistory', false));
}

function flowFitEdges() {
  const { state } = FLOW.editor;
  const { doc } = state;
  const caret = state.selection.from;
  const span = FLOW.spillRange || { from: caret, to: caret };
  const $from = doc.resolve(Math.max(0, Math.min(span.from, doc.content.size)));
  const first = $from.depth ? $from.before(1) : $from.pos;
  const spots = new Map();
  doc.forEach((node, offset) => node.attrs.uid && spots.set(node.attrs.uid, offset));
  FLOW_PAGES_KEY.getState(state).find(undefined, undefined, (spec) => spec.gapId).forEach((deco) => spots.set(deco.spec.gapId, deco.from));
  const real = FLOW.gaps.filter((gap) => gap.kind !== 'end' && gap.kind !== 'nudge' && gap.el.isConnected);
  const spot = (gap) => spots.get(gap.kind === 'piece' ? gap.uid : gap.gapId);
  return { above: new Set(real.filter((gap) => spot(gap) < first)), last: real.find((gap) => spot(gap) >= span.to) };
}

function flowLiftLost() {
  const lifts = FLOW.lifts || [];
  if (!lifts.length) return false;
  const seen = new Set([...FLOW.editor.view.dom.getElementsByClassName('pg-lift')].map((el) => Number(el.dataset.lift)));
  const lost = lifts.filter((lift, li) => !lift.down && !seen.has(li));
  lost.forEach((lift) => {
    lift.down = true;
  });
  return lost.length > 0;
}

function flowFitSpot() {
  const { view, state } = FLOW.editor;
  const { $from } = state.selection;
  const el = $from.depth ? view.nodeDOM($from.before(1)) : null;
  if (!el || !el.getBoundingClientRect) return null;
  return { el, doc: state.doc, height: el.getBoundingClientRect().height, whole: view.dom.getBoundingClientRect().height, about: [FLOW.gaps, FLOW.pageInfo, S.pages, S.scale] };
}

function flowFitHolds() {
  const was = FLOW.fitHeld;
  const now = was && FLOW.editor ? flowFitSpot() : null;
  if (!now || now.el !== was.el || flowOnlyChanged(was.doc, now.doc) === null || now.el.querySelector('.pg-gap')) return false;
  if (Math.abs(now.height - was.height) > 0.1 || Math.abs(now.whole - was.whole) > 0.1 || now.about.some((item, at) => item !== was.about[at])) return false;
  was.doc = now.doc;
  return true;
}

function flowFitPages(typing = false, grown = null) {
  if (typing && flowFitHolds()) return;
  const near = typing && FLOW.editor && !flowLiftLost();
  flowStill(() => flowFitPagesNow(near, grown) === false && flowFitPagesNow(false, null));
  FLOW.fitHeld = FLOW.on && FLOW.editor && FLOW.gaps && !FLOW.spillRange ? flowFitSpot() : null;
}

function flowFitLater() {
  if (FLOW.fitQueued) return;
  FLOW.fitQueued = true;
  requestAnimationFrame(() => {
    FLOW.fitQueued = false;
    flowFitPages(true);
  });
}

function flowFindDom(dom) {
  let found = null;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (!found && FLOW.editor.view.nodeDOM(offset) === dom) found = { from: offset, to: offset + node.nodeSize };
  });
  return found;
}

function flowGrown() {
  const host = typeof SHEET !== 'undefined' && SHEET.root && SHEET.root.isConnected ? SHEET.root.closest('.fb') : null;
  if (!host || !FLOW.editor || host.parentNode !== FLOW.editor.view.dom || !FLOW.spillTops || !FLOW.spillTops.has(host)) return null;
  const top = (host.getBoundingClientRect().top - FLOW.sheet.getBoundingClientRect().top) / flowSeenZoom();
  return Math.abs(top - FLOW.spillTops.get(host)) < 0.5 ? host : null;
}

function flowFitGrown(host = flowGrown()) {
  const node = host ? flowFindDom(host) : null;
  if (!node) return flowFitPages();
  flowSpillTouch(node.from, node.to);
  flowFitSettle();
  return flowFitPages(false, host);
}

function flowFitSettle(wait = 200) {
  clearTimeout(FLOW.settleTimer);
  FLOW.settleTimer = setTimeout(() => {
    if (!FLOW.fitLoose || !FLOW.on || !FLOW.editor) return;
    if (FLOW.fitQueued) flowFitSettle();
    else if (S.dirty || S.lastSent !== S.source) flowFitSettle(1000);
    else flowFitPages();
  }, wait);
}

function flowFitPagesNow(typing, grown) {
  const info = FLOW.pageInfo;
  if (!info || !FLOW.gaps || !FLOW.sheet || !FLOW.on || !S.pages.length || !S.pages[info.last] || !flowSeen()) return;
  const scale = FLOW_L;
  const zoom = flowSeenZoom();
  FLOW.sheet.style.paddingTop = `${Math.max(0, info.firstTop) * scale}px`;
  flowMoved();
  const at = (value) => value / zoom;
  const { above, last } = typing ? flowFitEdges() : { above: new Set(), last: null };
  let ending = null;
  const batch = [];
  FLOW.gaps.forEach((gap) => {
    const el = gap.el;
    if (gap.kind === 'piece') {
      const host = flowDomFor(gap.uid);
      const piece = host ? host.querySelectorAll('.fb-view > .fb-crop')[gap.part] : null;
      if (!piece) {
        el.remove();
        return;
      }
      if (el.nextElementSibling !== piece) piece.before(el);
    }
    if (!el.isConnected || above.has(gap)) return;
    if (grown && !(grown.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING)) return;
    if (gap.kind === 'nudge' && typing) return;
    if (gap.kind === 'end') {
      ending = () => {
        const top = at(el.getBoundingClientRect().top - flowSheetY());
        const page = S.pages[gap.page] || S.pages[S.pages.length - 1];
        const room = Math.max(24, flowPageTop(gap.page) + page.h * scale * flowPageK(gap.page) - top);
        if (Math.abs(room - (parseFloat(el.style.height) || 0)) > 0.01) el.style.height = `${room}px`;
        flowMoved();
      };
      return;
    }
    batch.push(gap);
  });
  if (!typing && !grown && FLOW.editor) {
    const pre = new Map();
    FLOW_PAGES_KEY.getState(FLOW.editor.state).find(undefined, undefined, (spec) => spec.spill).forEach((deco) => {
      const height = parseFloat(deco.spec.el.style.height) || 0;
      pre.set(deco.spec.el, height);
      if (height > 0.5) flowSpillHeight(deco.spec.el, 0);
    });
    FLOW.spillPre = pre;
    batch.forEach((gap) => {
      if (gap.kind === 'piece' && gap.el.style.paddingTop) gap.el.style.paddingTop = '';
    });
  }
  if (!typing) flowPlaceLifts();
  const { shifted, settled } = flowFitBatch(batch, typing || grown ? { from: last } : null);
  if (!typing) flowFitApart();
  if (ending && !settled) ending();
  const range = typing || grown ? FLOW.spillRange : null;
  FLOW.spillRange = null;
  flowSpill(range, !settled);
  const dropped = flowLandLifts();
  if (typing && dropped) return false;
  if (dropped) {
    flowFitBatch(batch);
    flowSpill(range);
    flowFitApart();
    flowPlaceLifts();
  }
  if (typing && shifted) flowSpillFollow();
  const sign = JSON.stringify([info.first, info.last, FLOW.spillLast, info.tops, info.ends, FLOW_L, S.pages.slice(info.first, info.last + 1).map((page) => [page.url, page.w, page.h])]);
  if (sign !== FLOW.paintSign || !FLOW.marks.childElementCount) {
    FLOW.paintSign = sign;
    flowPaintPages();
  }
  const dom = FLOW.editor && FLOW.editor.view.dom;
  FLOW.fitSize = dom ? `${dom.offsetWidth}x${dom.offsetHeight}` : null;
  FLOW.fitLoose = Boolean(typing || grown);
  return true;
}

function flowLifted(el) {
  if (!el.classList.contains('pg-lift')) return false;
  const lift = (FLOW.lifts || [])[Number(el.dataset.lift)];
  return Boolean(lift) && !lift.down;
}

function flowFitApart() {
  const own = FLOW.gaps.filter((gap) => gap.kind === 'inline' && gap.el.isConnected && flowApart(gap.el));
  if (!own.length) return false;
  flowPlaceLifts();
  return flowFitBatch(own).shifted;
}

function flowLandLifts() {
  if (flowFitApart()) flowPlaceLifts();
  return flowPlaceLifts(true);
}

function flowApart(el) {
  const host = el.closest('.pg-lift');
  return Boolean(host) && flowLifted(host);
}

function flowPlaceLifts(last = false) {
  let dropped = false;
  const lifts = FLOW.lifts || [];
  const view = FLOW.editor && FLOW.editor.view;
  const rules = [];
  if (lifts.length && view && FLOW.sheet) {
    const zoom = flowSeenZoom();
    flowMoved();
    const sheetTop = flowSheetY();
    const y = (value) => (value - sheetTop) / zoom;
    let below = -Infinity;
    const pager = flowSpillPager();
    const lifted = new Map([...view.dom.getElementsByClassName('pg-lift')].map((el) => [Number(el.dataset.lift), el]));
    lifts.forEach((lift, li) => {
      const led = lifts[li - 1];
      if (led && led.down && led.next === lift.offset) lift.down = true;
      const el = lifted.get(li);
      if (lift.down || !el || !el.offsetParent) return;
      const hostTop = y(el.offsetParent.getBoundingClientRect().top);
      let before = el.previousElementSibling;
      while (before && (before.classList.contains('pg-gap') || flowLifted(before) || before.classList.contains('fb'))) before = before.previousElementSibling;
      const target = flowGapTarget(lift);
      let floor = before ? Math.max(below, y(before.getBoundingClientRect().bottom)) : below;
      if (before && floor > target + FLOW_PUSHED) floor += parseFloat(getComputedStyle(before).marginBottom) || 0;
      const want = Math.max(target, floor);
      const ends = want + el.getBoundingClientRect().height / zoom;
      let after = before ? before.nextElementSibling : null;
      while (after && (after.classList.contains('pg-gap') || flowLifted(after))) after = after.nextElementSibling;
      const foot = pager.at(el.querySelector('.pg-gap.inline') ? ends - 1 : want);
      const roof = Math.min(pager.box(foot).bottom, after ? y(after.getBoundingClientRect().top) : Infinity);
      if (last && want > target + 1 && ends > roof + FLOW_SPILL_TOL) {
        lift.down = true;
        dropped = true;
        return;
      }
      rules.push(`.flow-doc > [data-lift="${li}"]{position:absolute;left:0;right:0;margin:0;top:${(want - hostTop).toFixed(2)}px}`);
      below = ends;
    });
  }
  let tag = document.getElementById('flow-lifts');
  if (!tag) {
    tag = h('style', { id: 'flow-lifts' });
    document.head.append(tag);
  }
  const text = rules.join('\n');
  if (tag.textContent !== text) tag.textContent = text;
  flowMoved();
  return dropped;
}

function flowLineTop(y) {
  const edge = marginPt();
  return y < edge && y > edge - 9 ? edge : y;
}

function flowGapTarget(gap) {
  const top = gap.kind === 'piece' ? gap.y0 - 2 : gap.kind === 'inline' ? flowLineTop(gap.y0) : gap.y0;
  return flowPageTop(gap.page) + top * FLOW_L * flowPageK(gap.page);
}

function flowSheetY() {
  if (FLOW.sheetTop === null) FLOW.sheetTop = FLOW.sheet.getBoundingClientRect().top;
  return FLOW.sheetTop;
}

function flowMoved() {
  FLOW.sheetTop = null;
}

function flowSeen() {
  return Boolean(FLOW.sheet && !FLOW.root.hidden && FLOW.sheet.getClientRects().length);
}

function flowNear(el, side) {
  let near = el[side];
  while (near && (flowLifted(near) || !near.getClientRects().length)) near = near[side];
  return near;
}

function flowGapFollower(gap) {
  const el = gap.el;
  const top = flowSheetY();
  const zoom = flowSeenZoom();
  if (gap.kind === 'inline') return (el.getBoundingClientRect().bottom - top) / zoom;
  let next = flowNear(el, 'nextElementSibling');
  for (let left = gap.skip || 0; next && left > 0; next = flowNear(next, 'nextElementSibling')) if (next.classList.contains('fb')) left -= 1;
  const held = next ? parseFloat(next.dataset.sheetRoom) || 0 : 0;
  return ((next ? next.getBoundingClientRect().top : el.getBoundingClientRect().bottom) - top) / zoom - held;
}

function flowFloorOf(gap, prev) {
  const floor = prev.getBoundingClientRect().bottom;
  if (gap.classList.contains('beside')) return floor;
  for (let el = prev, left = 12; el && left > 0; el = el.previousElementSibling, left -= 1) {
    if (el.classList.contains('wraps')) return Math.max(floor, el.getBoundingClientRect().bottom + (parseFloat(getComputedStyle(el).marginBottom) || 0) * flowSeenZoom());
  }
  return floor;
}

const FLOW_PUSHED = 6;
const FLOW_FAR = 48;
const FLOW_TIGHT = 0.6;

function flowPushing() {
  const open = FLOW.sheet.querySelector('.fb > .sheet');
  if (!open) return () => false;
  const after = (one, other) => Boolean(one.compareDocumentPosition(other) & Node.DOCUMENT_POSITION_FOLLOWING);
  const stop = FLOW.gaps.find((gap) => gap.kind !== 'nudge' && gap.el.isConnected && after(open, gap.el) && (parseFloat(gap.el.style.height) || 0) > 0.5);
  return (gap) => after(open, gap.el) && (!stop || after(gap.el, stop.el));
}

function flowFitBatch(list, calm = null) {
  const done = { shifted: false, settled: false };
  if (!flowSeen()) return done;
  const zoom = flowSeenZoom();
  const size = (el) => (parseFloat(el.style.height) || 0) + (parseFloat(el.style.marginTop) || 0) + (parseFloat(el.style.marginBottom) || 0);
  const plan = list.filter((gap) => gap.el.isConnected && (gap.kind !== 'nudge' || FLOW.rectsSource === S.source)).map((gap) => ({ gap, apart: gap.kind === 'inline' && flowApart(gap.el) }));
  let sure = 0;
  for (let pass = 0; pass < 4 && plan.length; pass += 1) {
    flowMoved();
    const top = flowSheetY();
    let run = 0;
    let moved = false;
    let reached = !calm || calm.from === null;
    let end = plan.length;
    const pushing = flowPushing();
    done.settled = false;
    for (let index = 0; index < end; index += 1) {
      const item = plan[index];
      const nudge = item.gap.kind === 'nudge';
      const prev = nudge ? flowNear(item.gap.el, 'previousElementSibling') : null;
      item.old = size(item.gap.el);
      if (item.first === undefined) item.first = item.old;
      item.follow = flowGapFollower(item.gap);
      item.floor = prev ? (flowFloorOf(item.gap.el, prev) - top) / zoom : -Infinity;
      const shift = item.apart ? 0 : run;
      const target = flowGapTarget(item.gap);
      const over = item.floor + shift - target;
      const pushed = nudge && (over > FLOW_FAR || (over > FLOW_PUSHED && pushing(item.gap)));
      const keep = nudge ? Math.max(0, Math.min(item.follow - item.floor - item.old, (item.gap.room || 0) * FLOW_L * flowPageK(item.gap.page))) * FLOW_TIGHT : 0;
      const want = Math.max(target, item.floor + shift + keep);
      let next = pushed ? 0 : item.old + want - (item.follow + shift);
      if (!nudge) next = Math.max(0, next);
      item.next = next;
      if (!item.apart) run += next - item.old;
      if (Math.abs(next - item.old) > 0.5) moved = true;
      if (!calm) continue;
      if (item.gap === calm.from) reached = true;
      if (reached && !nudge && !item.apart && next > 0.5 && item.first > 0.5 && index + 1 >= sure) {
        done.settled = true;
        end = index + 1;
      }
    }
    sure = Math.max(sure, end);
    if (!moved) return done;
    done.shifted = true;
    plan.slice(0, end).forEach((item) => {
      if (Math.abs(item.next - item.old) <= 0.01) return;
      const el = item.gap.el;
      el.style.height = `${Math.max(0, item.next)}px`;
      if (item.gap.kind === 'nudge') el.style[el.classList.contains('beside') ? 'marginTop' : 'marginBottom'] = `${Math.min(0, item.next)}px`;
    });
  }
  return done;
}

function flowFitGap(gap) {
  flowFitBatch([gap]);
}

function flowPaintPages() {
  const info = FLOW.pageInfo;
  if (!info || !FLOW.marks) return;
  const scale = FLOW_L;
  const sheets = [];
  const end = Math.max(info.last, FLOW.spillLast || 0);
  for (let p = info.first; p <= end; p += 1) {
    const page = flowSheetPage(p);
    if (!page) continue;
    const top = flowPageTop(p);
    const k = flowPageK(p);
    const sheet = h('div', { class: `pg-sheet${k < 1 ? ' wide' : ''}` });
    sheet.style.top = `${top}px`;
    sheet.dataset.page = p;
    sheet.style.height = `${page.h * scale * k}px`;
    sheet.style.width = `${page.w * scale * k}px`;
    if (p > info.last) {
      sheet.classList.add('spare');
      sheets.push(sheet);
      continue;
    }
    const fullHead = Math.max(0, ((p in info.tops ? info.tops[p] : marginPt()) - 3) * scale * k);
    const fullFoot = (p in info.ends ? info.ends[p] + 3 : page.h - marginPt()) * scale * k;
    let head = fullHead;
    let foot = fullFoot;
    if (info.cutTop && p === info.first) head = Math.min(head, Math.max(0, marginPt() - 3) * scale * k);
    if (info.cutBottom && p === info.last) foot = Math.max(foot, (page.h - marginPt()) * scale * k);
    const paint = (y, height, other = false) => {
      if (height <= 1) return;
      const band = h('div', { class: `pg-band${other ? ' other' : ''}` });
      band.style.top = `${y}px`;
      band.style.height = `${height}px`;
      shotShow(band, page.url, () => (band.style.backgroundImage = `url("${page.url}")`));
      band.style.backgroundSize = `${page.w * scale * k}px ${page.h * scale * k}px`;
      band.style.backgroundPosition = `0 ${-y}px`;
      sheet.append(band);
    };
    paint(0, head);
    paint(head, fullHead - head, true);
    paint(fullFoot, foot - fullFoot, true);
    paint(foot, page.h * scale * k - foot);
    sheets.push(sheet);
  }
  shotsDrop((node) => FLOW.marks.contains(node));
  FLOW.marks.replaceChildren(...sheets);
  if (FLOW.sheet) FLOW.sheet.classList.toggle('paged', sheets.length > 0);
  if (FLOW.notes && FLOW.notes.length) flowNotesPlace();
  if (typeof furnPaint === 'function') furnPaint();
}
