const PT = 72 / 25.4;
const MARK = /@@B(\d+)@@/;
const FONT_TYPES = { woff2: 'font/woff2', woff: 'font/woff', ttf: 'font/ttf', otf: 'font/otf' };
const inlined = new Map();
const shots = new Map();
let generation = 0;
let kept = null;
const NEST = typeof navigator !== 'undefined' && /AppleWebKit/.test(navigator.userAgent) && !/(Chrome|Chromium|Edg)\//.test(navigator.userAgent);

function dataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(reader.result);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

async function inline(url) {
  if (!url || url.startsWith('data:')) return url;
  if (!inlined.has(url)) {
    inlined.set(url, (async () => {
      try {
        const response = await fetch(url);
        if (!response.ok) return url;
        const blob = await response.blob();
        if (/^text\/html/i.test(blob.type)) return url;
        const ext = url.split(/[?#]/)[0].split('.').pop().toLowerCase();
        const typed = !blob.type && FONT_TYPES[ext] ? new Blob([blob], { type: FONT_TYPES[ext] }) : blob;
        return await dataUrl(typed);
      } catch (error) {
        return url;
      }
    })());
  }
  return inlined.get(url);
}

function ranges(text) {
  return String(text || 'U+0-10FFFF')
    .toUpperCase()
    .split(',')
    .map((part) => part.trim().replace(/^U\+/, ''))
    .filter(Boolean)
    .map((part) => {
      if (part.includes('?')) return [parseInt(part.replace(/\?/g, '0'), 16), parseInt(part.replace(/\?/g, 'F'), 16)];
      const [low, high = low] = part.split('-');
      return [parseInt(low, 16), parseInt(high, 16)];
    })
    .map(([low, high]) => `${low}-${high}`)
    .join(',');
}

const weightOf = (value) => ({ normal: '400', bold: '700' })[String(value || 'normal').trim()] || String(value).trim().split(/\s+/)[0];
const styleOf = (value) => (String(value || 'normal').trim().startsWith('italic') || String(value).trim().startsWith('oblique') ? 'italic' : 'normal');
const familyOf = (value) => String(value || '').trim().replace(/^["']|["']$/g, '').toLowerCase();

function loadedFaces(doc) {
  const keys = new Set();
  for (const face of doc.fonts) {
    if (face.status === 'loaded') keys.add(`${familyOf(face.family)}|${weightOf(face.weight)}|${styleOf(face.style)}|${ranges(face.unicodeRange)}`);
  }
  return keys;
}

function absolute(url, base) {
  try {
    return new URL(url, base).href;
  } catch (error) {
    return url;
  }
}

function fragmentOf(url, base) {
  if (/^\s*#/.test(url)) return url.trim();
  const full = absolute(url, base);
  const at = full.indexOf('#');
  return at > 0 && full.slice(0, at) === String(base).split('#')[0] ? full.slice(at) : null;
}

async function swapUrls(text, base, page) {
  const found = [...text.matchAll(/url\(\s*(['"]?)([^'")]+)\1\s*\)/g)].filter((match) => !/^\s*(data:|about:)/i.test(match[2]));
  if (!found.length) return text;
  const swapped = await Promise.all(found.map((match) => fragmentOf(match[2], page) || inline(absolute(match[2], base))));
  let out = '';
  let last = 0;
  found.forEach((match, index) => {
    out += `${text.slice(last, match.index)}url("${swapped[index]}")`;
    last = match.index + match[0].length;
  });
  return out + text.slice(last);
}

function rootSelectors(selector) {
  return selector
    .split(',')
    .map((part) => part.replace(/(^|[\s>+~(])(:root|html)(?=$|[\s.#:[>+~),])/g, '$1.x-html').replace(/(^|[\s>+~(])body(?=$|[\s.#:[>+~),])/g, '$1.x-body'))
    .join(',');
}

async function ruleText(rule, base, faces, page) {
  if (rule.type === CSSRule.FONT_FACE_RULE) {
    const key = `${familyOf(rule.style.getPropertyValue('font-family'))}|${weightOf(rule.style.getPropertyValue('font-weight'))}|${styleOf(rule.style.getPropertyValue('font-style'))}|${ranges(rule.style.getPropertyValue('unicode-range'))}`;
    if (!faces.has(key)) return '';
    const first = /url\(\s*(['"]?)([^'")]+)\1\s*\)(\s*format\([^)]*\))?/.exec(rule.style.getPropertyValue('src'));
    if (!first) return '';
    const kept = [...rule.style].filter((name) => name !== 'src').map((name) => `${name}:${rule.style.getPropertyValue(name)};`).join('');
    return `@font-face{${kept}src:url("${await inline(absolute(first[2], base))}")${first[3] || ''};}`;
  }
  if (rule.type === CSSRule.STYLE_RULE) {
    const body = rule.cssText.slice(rule.selectorText.length);
    const text = `${rootSelectors(rule.selectorText)}${body}`;
    return text.includes('url(') ? swapUrls(text, base, page) : text;
  }
  if (rule.type === CSSRule.MEDIA_RULE) {
    if (/\bprint\b/.test(rule.conditionText || rule.media.mediaText) && !/\bscreen\b/.test(rule.conditionText || rule.media.mediaText)) return '';
    const inner = await Promise.all([...rule.cssRules].map((child) => ruleText(child, base, faces, page)));
    return `@media ${rule.conditionText || rule.media.mediaText}{${inner.join('\n')}}`;
  }
  if (rule.type === CSSRule.PAGE_RULE || rule.type === CSSRule.IMPORT_RULE) return '';
  return rule.cssText.includes('url(') ? swapUrls(rule.cssText, base, page) : rule.cssText;
}

async function sheetText(doc) {
  const faces = loadedFaces(doc);
  const parts = [];
  for (const sheet of doc.styleSheets) {
    let rules;
    try {
      rules = sheet.cssRules;
    } catch (error) {
      continue;
    }
    const base = sheet.href || doc.baseURI;
    parts.push(...(await Promise.all([...rules].map((rule) => ruleText(rule, base, faces, doc.baseURI)))));
  }
  return parts.filter(Boolean).join('\n');
}

async function inlineImages(node) {
  const jobs = [];
  node.querySelectorAll('img').forEach((img) => {
    const src = img.currentSrc || img.src;
    if (src && !src.startsWith('data:')) jobs.push(inline(src).then((url) => img.setAttribute('src', url)));
    img.removeAttribute('srcset');
    img.removeAttribute('loading');
  });
  node.querySelectorAll('image').forEach((image) => {
    const src = image.getAttribute('href') || image.getAttribute('xlink:href');
    if (src && !src.startsWith('data:')) jobs.push(inline(absolute(src, node.ownerDocument.baseURI)).then((url) => image.setAttribute('href', url)));
  });
  await Promise.all(jobs);
}

function hash(text) {
  let a = 0x811c9dc5;
  let b = 0;
  for (let i = 0; i < text.length; i += 1) {
    const c = text.charCodeAt(i);
    a = Math.imul(a ^ c, 0x01000193);
    b = (Math.imul(b, 31) + c) | 0;
  }
  return `${(a >>> 0).toString(36)}${(b >>> 0).toString(36)}${text.length.toString(36)}`;
}

function partsOf(html) {
  const open = /<body[\s>]/i.exec(html);
  return open ? { head: html.slice(0, open.index), html } : null;
}

function swapBody(frame, parts) {
  const doc = frame.contentDocument;
  const parsed = new frame.contentWindow.DOMParser().parseFromString(parts.html, 'text/html');
  const body = doc.body;
  for (const name of body.getAttributeNames()) if (!parsed.body.hasAttribute(name)) body.removeAttribute(name);
  for (const name of parsed.body.getAttributeNames()) if (body.getAttribute(name) !== parsed.body.getAttribute(name)) body.setAttribute(name, parsed.body.getAttribute(name));
  return parsed.body;
}

function frameFor(html, paginator) {
  const frame = document.createElement('iframe');
  frame.setAttribute('aria-hidden', 'true');
  frame.tabIndex = -1;
  frame.style.cssText = 'position:fixed;left:-20000px;top:0;width:1100px;height:1400px;border:0;opacity:0;pointer-events:none;zoom:1;transform:none';
  const page = html.replace(/<head([^>]*)>/i, `<head$1><script src="${paginator}"></script>`);
  return new Promise((resolve, reject) => {
    frame.onload = () => resolve(frame);
    frame.onerror = () => reject(new Error('the page frame did not load'));
    frame.srcdoc = page;
    document.body.append(frame);
  });
}

function holdsBlocks(node) {
  const view = node.ownerDocument.defaultView;
  const kids = [...node.children];
  if (kids.some((kid) => kid.classList.contains('mk')) && kids.some((kid) => !kid.classList.contains('mk') && !view.getComputedStyle(kid).display.startsWith('inline'))) return true;
  return node.querySelectorAll('.mk').length > 1 && kids.some((kid) => !kid.classList.contains('mk') && kid.querySelector('.mk'));
}

function spotsOf(pageEl, flow, scale) {
  const top = pageEl.getBoundingClientRect().top;
  const spots = [];
  const visit = (parent) => {
    for (const child of parent.children) {
      if (child.classList.contains('mk')) continue;
      if (holdsBlocks(child)) {
        visit(child);
        continue;
      }
      const rect = child.getBoundingClientRect();
      if (rect.height <= 0) continue;
      spots.push([(rect.top - top) * scale, (rect.bottom - top) * scale]);
    }
  };
  if (flow) visit(flow);
  return spots;
}

function regionsOf(doc, sizes) {
  const pages = [...doc.querySelectorAll('.mp-page')];
  const found = [];
  const boxes = [];
  const notes = [];
  pages.forEach((pageEl, number) => {
    const rect = pageEl.getBoundingClientRect();
    const scale = sizes[number][1] / rect.height;
    pageEl.querySelectorAll('.mk').forEach((mark) => {
      const match = MARK.exec(mark.textContent);
      if (match) found.push([Number(match[1]), number, (mark.getBoundingClientRect().top - rect.top) * scale]);
    });
    boxes.push(spotsOf(pageEl, pageEl.querySelector('.mp-flow'), scale));
    const holder = pageEl.querySelector('.mp-notes');
    const box = holder && holder.getBoundingClientRect();
    notes.push(box && box.height > 1 ? (box.top - rect.top) * scale : null);
  });
  found.sort((a, b) => a[1] - b[1] || a[2] - b[2]);
  const height = (number) => sizes[number][1];
  const regions = {};
  found.forEach(([ident, number, y0], index) => {
    const following = found[index + 1];
    const spans = [];
    if (!following) {
      spans.push({ page: number, y0, y1: height(number) });
      for (let after = number + 1; after < sizes.length; after += 1) if (boxes[after].length) spans.push({ page: after, y0: 0, y1: height(after) });
    } else if (following[1] === number) {
      spans.push({ page: number, y0, y1: following[2] });
    } else {
      spans.push({ page: number, y0, y1: height(number) });
      for (let between = number + 1; between < following[1]; between += 1) spans.push({ page: between, y0: 0, y1: height(between) });
      spans.push({ page: following[1], y0: 0, y1: following[2] });
    }
    spans[0].t = y0;
    for (const span of spans) {
      const bottom = span.y1 >= height(span.page) - 1;
      const start = span.y0 === 0;
      if (!bottom && !start) continue;
      const ends = !bottom && start;
      const inside = boxes[span.page].filter((b) => b[1] >= span.y0 - 1 && b[0] <= span.y1 + 1 && !(ends && b[1] > span.y1 + 1));
      if (!inside.length) {
        span.y1 = start ? span.y0 : span.y0 + 8;
        continue;
      }
      if (start) span.y0 = Math.max(0, Math.min(...inside.map((b) => b[0])) - 3);
      if (bottom) span.y1 = Math.min(span.y1, Math.max(...inside.map((b) => b[1])) + 3);
    }
    for (const span of spans) {
      if (span.y1 < height(span.page) - 1 && span.y1 - span.y0 > 4) {
        const own = boxes[span.page].filter((b) => b[0] >= span.y0 - 3 && b[0] < span.y1 - 0.5);
        if (own.length) span.y1 = Math.min(span.y1, Math.max(...own.map((b) => b[1])) + 2);
      }
      const rule = notes[span.page];
      if (rule !== null && span.y0 < rule) span.y1 = Math.min(span.y1, rule - 2);
    }
    regions[String(ident)] = spans.filter((span) => span.y1 - span.y0 > 4);
  });
  return regions;
}

function wrapperAttrs(doc) {
  const html = doc.documentElement;
  const body = doc.body;
  const cs = doc.defaultView.getComputedStyle(body);
  const zoom = parseFloat(cs.zoom) || 1;
  return {
    zoom,
    html: `class="x-html ${html.className}" lang="${html.lang || 'en'}"`,
    body: `class="x-body ${body.className}" style="margin:0;padding:0;background:none;${zoom !== 1 ? `zoom:${zoom};` : ''}"`,
  };
}

function pageBox(pageEl, size, zoom) {
  if (size && size[0] > 0 && size[1] > 0) return [(size[0] * 4) / 3, (size[1] * 4) / 3];
  return [pageEl.offsetWidth * zoom, pageEl.offsetHeight * zoom];
}

async function pageSvg(pageEl, css, attrs, cssKey, size) {
  const [boxW, boxH] = pageBox(pageEl, size, attrs.zoom || 1);
  const copy = pageEl.cloneNode(true);
  copy.style.margin = '0';
  copy.style.boxShadow = 'none';
  copy.style.transform = 'none';
  const holder = pageEl.ownerDocument.createElement('div');
  holder.append(copy);
  await inlineImages(holder);
  const xml = new XMLSerializer().serializeToString(copy);
  const w = Math.round(boxW * 100) / 100;
  const h = Math.round(boxH * 100) / 100;
  const parts = [
    `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><foreignObject x="0" y="0" width="${w}" height="${h}">`,
    `<div xmlns="http://www.w3.org/1999/xhtml" ${attrs.html}><style>`,
    css.replace(/<\/style/gi, '<\\/style'),
    `</style><div ${attrs.body}><div class="mp-book" style="display:block;padding:0;margin:0;gap:0;background:none;width:${Math.round((w / (attrs.zoom || 1)) * 100) / 100}px">`,
    xml,
    '</div></div></div></foreignObject></svg>',
  ];
  return {
    key: hash(`${w}x${h}|${css.length}|${cssKey}|${attrs.html}|${attrs.body}|${xml}`),
    parts: NEST ? await nested(parts, w, h) : parts,
  };
}

async function nested(parts, w, h) {
  const inner = await dataUrl(new Blob(parts, { type: 'image/svg+xml' }));
  return [
    `<svg xmlns="http://www.w3.org/2000/svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}"><image x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" href="`,
    inner,
    '"/></svg>',
  ];
}

function keepShot(key, parts) {
  const known = shots.get(key);
  if (known) {
    known.seen = generation;
    return known.url;
  }
  const url = URL.createObjectURL(new Blob(parts, { type: 'image/svg+xml' }));
  shots.set(key, { url, seen: generation });
  return url;
}

function sweep() {
  for (const [key, shot] of shots) {
    if (generation - shot.seen > 3) {
      URL.revokeObjectURL(shot.url);
      shots.delete(key);
    }
  }
}

export function dropFrame() {
  if (kept && kept.frame) kept.frame.remove();
  kept = null;
}

export function keptFrame() {
  return kept;
}

async function frameOf(html, paginator, reuse) {
  const parts = reuse ? partsOf(html) : null;
  if (parts && kept && kept.busy) return { frame: await frameFor(html, paginator), reused: false };
  if (parts && kept && kept.frame.isConnected && kept.head === parts.head && kept.paginator === paginator) {
    const pristine = swapBody(kept.frame, parts);
    return { frame: kept.frame, reused: true, pristine };
  }
  const frame = await frameFor(html, paginator);
  if (parts && !(kept && kept.busy)) {
    if (kept) kept.frame.remove();
    kept = { frame, head: parts.head, paginator, busy: false, css: null };
  }
  return { frame, reused: false };
}

export async function layoutPages(html, { paginator, images = true, reuse = images, print = !images } = {}) {
  const begin = performance.now();
  const { frame, reused, pristine } = await frameOf(html, paginator, reuse);
  const owned = Boolean(kept && kept.frame === frame);
  if (owned) {
    kept.busy = true;
    kept.html = html;
  }
  const loaded = performance.now();
  const win = frame.contentWindow;
  const doc = frame.contentDocument;
  let book;
  try {
    book = await win.ManiculePaginator.paginate({ print, keepSource: !print, pristine, swap: Boolean(pristine) });
  } catch (error) {
    if (owned) dropFrame();
    else frame.remove();
    throw error;
  } finally {
    if (owned && kept) kept.busy = false;
  }
  const laid = performance.now();
  const sizes = book.sizes.map(([w, h]) => [w * PT, h * PT]);
  const ms = { frame: Math.round(loaded - begin), ready: book.totalMs - book.layoutMs, prepare: book.prepareMs, passes: book.passes.map((pass) => [pass.ms, pass.measures, pass.clock.fits, pass.clock.lines]), steps: book.steps, book: book.totalMs, paginate: Math.round(laid - begin) };
  ms.reused = reused;
  if (book.fallback) ms.fallback = book.fallback;
  ms.patched = book.patched;
  const first = book.passes[0] || {};
  if (first.made !== undefined) ms.incremental = { made: first.made, kept: first.kept, verified: first.verified, relaxed: first.relaxed, regions: first.regions, windows: first.windows };
  const out = { frame, book, sizes, ms, owned };
  if (!images) return out;
  generation += 1;
  const regions = regionsOf(doc, sizes);
  const t1 = performance.now();
  const faces = [...loadedFaces(doc)].sort().join(';');
  let css;
  if (owned && kept.css && kept.css.faces === faces) css = kept.css.text;
  else {
    css = await sheetText(doc);
    if (owned && kept) kept.css = { faces, text: css, hash: hash(css) };
  }
  const t2 = performance.now();
  const attrs = wrapperAttrs(doc);
  const pageEls = [...doc.querySelectorAll('.mp-page')];
  const cssKey = owned && kept && kept.css ? kept.css.hash : hash(css);
  const stamp = `${cssKey}|${attrs.html}|${attrs.body}`;
  const prior = owned && kept.shots && kept.shots.stamp === stamp ? kept.shots.keys : null;
  const htmls = pageEls.map((pageEl) => pageEl.outerHTML);
  const svgs = await Promise.all(pageEls.map((pageEl, index) => {
    const known = prior && prior.get(htmls[index]);
    return known && shots.has(known) ? { key: known, parts: null } : pageSvg(pageEl, css, attrs, cssKey, sizes[index]);
  }));
  if (owned) kept.shots = { stamp, keys: new Map(htmls.map((text, index) => [text, svgs[index].key])) };
  ms.redrawn = svgs.filter((svg) => svg.parts).length;
  out.pages = svgs.map((svg, index) => ({ url: keepShot(svg.key, svg.parts), w: sizes[index][0], h: sizes[index][1] }));
  out.regions = regions;
  ms.regions = Math.round(t1 - laid);
  ms.css = Math.round(t2 - t1);
  ms.svg = Math.round(performance.now() - t2);
  ms.images = Math.round(performance.now() - laid);
  sweep();
  return out;
}

export async function thumbPng(page, width = 320) {
  const image = new Image();
  image.decoding = 'sync';
  await new Promise((resolve, reject) => {
    image.onload = resolve;
    image.onerror = () => reject(new Error('thumb image failed'));
    image.src = page.url;
  });
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = Math.round((width * page.h) / page.w);
  const context = canvas.getContext('2d');
  context.fillStyle = '#fff';
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
  return blob ? new Uint8Array(await blob.arrayBuffer()) : null;
}
