import { layoutPages } from './pages.js';

const HERE = new URL('./', import.meta.url);
const PAGINATOR = new URL('paginator.js', HERE).href;
const HELPER = new URL('export.py', HERE).href;
const DOCX = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document';
const BRIDGE = '/export/bridge';
const PASSES = 8;
const SLIDE_W = 1280;
const SLIDE_H = 720;
const KEEP_DECKS = 4;
const SLIDE_DPI = 144;

const decode = (bytes) => new TextDecoder().decode(bytes || new Uint8Array());
const py = (value) => JSON.stringify(value);
const stemOf = (path) => path.split('/').pop().replace(/\.[^.]+$/, '');
const hidden = 'position:fixed;left:-20000px;top:0;border:0;opacity:0;pointer-events:none';

function hashOf(text) {
  let a = 0x811c9dc5;
  let b = 0;
  for (let i = 0; i < text.length; i += 1) {
    const c = text.charCodeAt(i);
    a = Math.imul(a ^ c, 0x01000193);
    b = (Math.imul(b, 31) + c) | 0;
  }
  return `${(a >>> 0).toString(16)}${(b >>> 0).toString(16)}`;
}

function loadImage(url) {
  const image = new Image();
  image.decoding = 'sync';
  return new Promise((resolve, reject) => {
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error('a picture did not load'));
    image.src = url;
  });
}

const clear = (color) => !color || color === 'transparent' || /rgba\([^)]*,\s*0\)$/.test(color);
const SIDES = ['Top', 'Right', 'Bottom', 'Left'];
const TEXT_STYLE = ['font-family', 'font-size', 'font-weight', 'font-style', 'fill', 'stroke', 'letter-spacing', 'text-anchor', 'dominant-baseline'];

function caseOf(text, transform) {
  if (transform === 'uppercase') return text.toUpperCase();
  if (transform === 'lowercase') return text.toLowerCase();
  if (transform === 'capitalize') return text.replace(/(^|\s)(\S)/g, (all, gap, c) => gap + c.toUpperCase());
  return text;
}

async function svgPicture(el, rect, scale, win) {
  const copy = el.cloneNode(true);
  const sources = [el, ...el.querySelectorAll('*')];
  const targets = [copy, ...copy.querySelectorAll('*')];
  sources.forEach((source, index) => {
    const cs = win.getComputedStyle(source);
    const target = targets[index];
    if (/^(text|tspan|textPath)$/.test(source.localName) || source === el) {
      const style = TEXT_STYLE.map((name) => `${name}:${cs.getPropertyValue(name)}`).join(';');
      target.setAttribute('style', `${style};${target.getAttribute('style') || ''}`);
    } else if (source.localName !== 'style') {
      const fill = cs.getPropertyValue('fill');
      const stroke = cs.getPropertyValue('stroke');
      if (fill && !target.hasAttribute('fill')) target.setAttribute('fill', fill);
      if (stroke && stroke !== 'none' && !target.hasAttribute('stroke')) target.setAttribute('stroke', stroke);
    }
  });
  copy.querySelectorAll('foreignObject').forEach((node) => node.remove());
  copy.setAttribute('xmlns', 'http://www.w3.org/2000/svg');
  if (!copy.hasAttribute('viewBox')) copy.setAttribute('viewBox', `0 0 ${rect.width} ${rect.height}`);
  copy.setAttribute('width', String(Math.max(1, Math.round(rect.width * scale))));
  copy.setAttribute('height', String(Math.max(1, Math.round(rect.height * scale))));
  copy.style.removeProperty('width');
  copy.style.removeProperty('height');
  const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(copy)], { type: 'image/svg+xml' }));
  try {
    return await loadImage(url);
  } catch (error) {
    return null;
  } finally {
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
}

function clean(doc, image) {
  const canvas = doc.createElement('canvas');
  canvas.width = 1;
  canvas.height = 1;
  const ctx = canvas.getContext('2d');
  try {
    ctx.drawImage(image, 0, 0, 1, 1);
    ctx.getImageData(0, 0, 1, 1);
    return true;
  } catch (error) {
    return false;
  }
}

async function cleanImage(src) {
  try {
    const text = await (await fetch(src)).text();
    if (!/<svg[\s>]/i.test(text)) return null;
    const svg = text.replace(/<foreignObject[\s\S]*?<\/foreignObject>/gi, '');
    const url = URL.createObjectURL(new Blob([svg], { type: 'image/svg+xml' }));
    try {
      return await loadImage(url);
    } finally {
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }
  } catch (error) {
    return null;
  }
}

async function paint(doc, pageEl, size, item) {
  const win = doc.defaultView;
  const box = pageEl.getBoundingClientRect();
  const perPx = size[1] / box.height;
  const scale = (item.dpi / 72) * perPx;
  const [x0, y0, x1, y1] = item.clip;
  const view = { left: box.left + x0 / perPx, top: box.top + y0 / perPx, right: box.left + x1 / perPx, bottom: box.top + y1 / perPx };
  const meets = (r) => r.width > 0 && r.height > 0 && r.right >= view.left && r.left <= view.right && r.bottom >= view.top && r.top <= view.bottom;
  const canvas = doc.createElement('canvas');
  canvas.width = item.w;
  canvas.height = item.h;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = item.fill || '#fff';
  ctx.fillRect(0, 0, item.w, item.h);
  ctx.setTransform(scale, 0, 0, scale, -view.left * scale, -view.top * scale);
  const pictures = [];
  const skip = (el) => el.closest('.mk, script, style, noscript, svg svg');
  for (const el of [pageEl, ...pageEl.querySelectorAll('*')]) {
    if (el.closest('svg') && el.localName !== 'svg') continue;
    if (skip(el) && el !== pageEl) continue;
    const r = el.getBoundingClientRect();
    if (!meets(r)) continue;
    const cs = win.getComputedStyle(el);
    if (cs.visibility === 'hidden' || cs.display === 'none' || Number(cs.opacity) === 0) continue;
    ctx.globalAlpha = Math.max(0, Math.min(1, Number(cs.opacity) || 1));
    if (!clear(cs.backgroundColor) && el !== pageEl) {
      ctx.fillStyle = cs.backgroundColor;
      ctx.fillRect(r.left, r.top, r.width, r.height);
    }
    SIDES.forEach((side) => {
      const width = parseFloat(cs[`border${side}Width`]) || 0;
      const color = cs[`border${side}Color`];
      if (!width || cs[`border${side}Style`] === 'none' || clear(color)) return;
      ctx.fillStyle = color;
      if (side === 'Top') ctx.fillRect(r.left, r.top, r.width, width);
      if (side === 'Bottom') ctx.fillRect(r.left, r.bottom - width, r.width, width);
      if (side === 'Left') ctx.fillRect(r.left, r.top, width, r.height);
      if (side === 'Right') ctx.fillRect(r.right - width, r.top, width, r.height);
    });
    ['::before', '::after'].forEach((part) => {
      const ps = win.getComputedStyle(el, part);
      if (!ps || cs.position === 'static' || ps.content === 'none' || ps.position !== 'absolute' || clear(ps.backgroundColor)) return;
      const width = parseFloat(ps.width) || 0;
      const height = parseFloat(ps.height) || 0;
      if (!width || !height) return;
      const left = ps.left === 'auto' ? r.right - parseFloat(ps.right) - width : r.left + parseFloat(ps.left);
      const top = ps.top === 'auto' ? r.bottom - parseFloat(ps.bottom) - height : r.top + parseFloat(ps.top);
      if (Number.isNaN(left) || Number.isNaN(top)) return;
      ctx.fillStyle = ps.backgroundColor;
      ctx.fillRect(left, top, width, height);
    });
    ctx.globalAlpha = 1;
    if (el.localName === 'svg') pictures.push({ el, r, svg: true });
    else if (el.localName === 'img' || el.localName === 'canvas') pictures.push({ el, r });
  }
  for (const { el, r, svg } of pictures) {
    try {
      let image = svg ? await svgPicture(el, r, scale, win) : el;
      if (image && !clean(doc, image)) image = el.localName === 'img' ? await cleanImage(el.currentSrc || el.src) : null;
      if (image && clean(doc, image)) ctx.drawImage(image, r.left, r.top, r.width, r.height);
    } catch (error) {}
  }
  const walker = doc.createTreeWalker(pageEl, NodeFilter.SHOW_TEXT);
  const range = doc.createRange();
  while (walker.nextNode()) {
    const node = walker.currentNode;
    const parent = node.parentElement;
    if (!parent || !node.nodeValue.trim() || skip(parent) || (parent.closest('svg') && !parent.closest('foreignObject'))) continue;
    const cs = win.getComputedStyle(parent);
    if (cs.visibility === 'hidden' || Number(cs.opacity) === 0) continue;
    ctx.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    ctx.fillStyle = cs.color;
    ctx.textBaseline = 'alphabetic';
    const value = node.nodeValue;
    const pattern = /\S+/g;
    for (let found = pattern.exec(value); found; found = pattern.exec(value)) {
      range.setStart(node, found.index);
      range.setEnd(node, found.index + found[0].length);
      const rects = [...range.getClientRects()].filter((rect) => rect.width > 0);
      if (!rects.length || !rects.some(meets)) continue;
      const word = caseOf(found[0], cs.textTransform);
      if (rects.length === 1) {
        const rect = rects[0];
        const metrics = ctx.measureText(word);
        const ascent = metrics.fontBoundingBoxAscent || parseFloat(cs.fontSize) * 0.8;
        const descent = metrics.fontBoundingBoxDescent || parseFloat(cs.fontSize) * 0.2;
        const baseline = rect.top + (rect.height - ascent - descent) / 2 + ascent;
        ctx.save();
        ctx.translate(rect.left, baseline);
        if (metrics.width > 0) ctx.scale(rect.width / metrics.width, 1);
        ctx.fillText(word, 0, 0);
        ctx.restore();
        continue;
      }
      for (let i = 0; i < found[0].length; i += 1) {
        range.setStart(node, found.index + i);
        range.setEnd(node, found.index + i + 1);
        const rect = range.getBoundingClientRect();
        if (!rect.width) continue;
        const metrics = ctx.measureText(word[i]);
        const ascent = metrics.fontBoundingBoxAscent || parseFloat(cs.fontSize) * 0.8;
        const descent = metrics.fontBoundingBoxDescent || parseFloat(cs.fontSize) * 0.2;
        ctx.fillText(word[i], rect.left, rect.top + (rect.height - ascent - descent) / 2 + ascent);
      }
    }
  }
  const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'));
  if (!blob) throw new Error('a page picture could not be drawn');
  return blob.arrayBuffer();
}

function pageReader(laid, fileBytes) {
  const doc = laid.frame.contentDocument;
  const pageEls = [...doc.querySelectorAll('.mp-page')];

  async function pix(item) {
    const data = await paint(doc, pageEls[item.page], laid.sizes[item.page], item);
    return { path: `${BRIDGE}/${item.key}.png`, data };
  }

  function find(item) {
    const hits = [];
    const pageEl = pageEls[item.page];
    const needle = String(item.text).replace(/\s+/g, ' ').trim().toLowerCase();
    if (pageEl && needle) {
      const box = pageEl.getBoundingClientRect();
      const scale = laid.sizes[item.page][1] / box.height;
      const chars = [];
      let text = '';
      const walker = doc.createTreeWalker(pageEl, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const node = walker.currentNode;
        if (node.parentElement && node.parentElement.closest('.mk, script, style')) continue;
        const value = node.nodeValue;
        for (let i = 0; i < value.length; i += 1) {
          const c = /\s/.test(value[i]) ? ' ' : value[i].toLowerCase();
          if (c === ' ' && (!text || text.endsWith(' '))) continue;
          chars.push([node, i]);
          text += c;
        }
      }
      for (let at = text.indexOf(needle); at >= 0; at = text.indexOf(needle, at + 1)) {
        const range = doc.createRange();
        const [startNode, startAt] = chars[at];
        const [endNode, endAt] = chars[at + needle.length - 1];
        range.setStart(startNode, startAt);
        range.setEnd(endNode, endAt + 1);
        for (const rect of range.getClientRects()) {
          const hit = [(rect.left - box.left) * scale, (rect.top - box.top) * scale, (rect.right - box.left) * scale, (rect.bottom - box.top) * scale];
          if (hit[2] - hit[0] < 0.5) continue;
          if (item.clip && (hit[2] < item.clip[0] || hit[0] > item.clip[2] || hit[3] < item.clip[1] || hit[1] > item.clip[3])) continue;
          hits.push(hit);
        }
      }
    }
    return { path: `${BRIDGE}/${item.key}.json`, data: JSON.stringify(hits) };
  }

  function words(item) {
    const found = [];
    const pageEl = pageEls[item.page];
    if (pageEl) {
      const box = pageEl.getBoundingClientRect();
      const scale = laid.sizes[item.page][1] / box.height;
      const blocks = new Map();
      const range = doc.createRange();
      const walker = doc.createTreeWalker(pageEl, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) {
        const node = walker.currentNode;
        const parent = node.parentElement;
        if (!parent || parent.closest('.mk, script, style')) continue;
        let block = parent;
        while (block !== pageEl && doc.defaultView.getComputedStyle(block).display.startsWith('inline')) block = block.parentElement;
        if (!blocks.has(block)) blocks.set(block, blocks.size);
        for (const part of node.nodeValue.matchAll(/\S+/g)) {
          range.setStart(node, part.index);
          range.setEnd(node, part.index + part[0].length);
          for (const rect of range.getClientRects()) {
            const at = [(rect.left - box.left) * scale, (rect.top - box.top) * scale, (rect.right - box.left) * scale, (rect.bottom - box.top) * scale];
            if (at[2] - at[0] < 0.1 || at[2] < item.clip[0] || at[0] > item.clip[2] || at[3] < item.clip[1] || at[1] > item.clip[3]) continue;
            found.push([...at, part[0], blocks.get(block), 0, found.length]);
          }
        }
      }
    }
    return { path: `${BRIDGE}/${item.key}.json`, data: JSON.stringify(found) };
  }

  const wide = {};
  function widths(item) {
    const ctx = doc.createElement('canvas').getContext('2d');
    const body = doc.querySelector('.mp-page p, .mp-page td') || pageEls[0] || doc.body;
    ctx.font = `100px ${doc.defaultView.getComputedStyle(body).fontFamily}`;
    for (const text of item.texts) wide[text] = ctx.measureText(text).width / 100;
    return { path: `${BRIDGE}/widths.json`, data: JSON.stringify(wide) };
  }

  async function svg(item) {
    const answer = (data) => ({ path: `${BRIDGE}/${item.key}.png`, data });
    try {
      const root = new DOMParser().parseFromString(new TextDecoder().decode(await fileBytes(item.path)), 'image/svg+xml').documentElement;
      if (!root.hasAttribute('viewBox') && parseFloat(root.getAttribute('width')) && parseFloat(root.getAttribute('height'))) root.setAttribute('viewBox', `0 0 ${parseFloat(root.getAttribute('width'))} ${parseFloat(root.getAttribute('height'))}`);
      root.setAttribute('width', String(item.w));
      root.setAttribute('height', String(item.h));
      const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(root)], { type: 'image/svg+xml' }));
      try {
        const image = await loadImage(url);
        const canvas = document.createElement('canvas');
        canvas.width = item.w;
        canvas.height = item.h;
        canvas.getContext('2d').drawImage(image, 0, 0, item.w, item.h);
        return answer(await (await new Promise((resolve) => canvas.toBlob(resolve, 'image/png'))).arrayBuffer());
      } finally {
        URL.revokeObjectURL(url);
      }
    } catch (error) {
      return answer(new ArrayBuffer(0));
    }
  }

  const answers = { pix, find, words, widths, svg };
  return {
    answer: (item) => answers[item.kind](item),
    close() {},
  };
}

function deckFrame(html) {
  const frame = document.createElement('iframe');
  frame.setAttribute('aria-hidden', 'true');
  frame.tabIndex = -1;
  frame.style.cssText = `${hidden};width:${SLIDE_W}px;height:${SLIDE_H}px`;
  return new Promise((resolve, reject) => {
    frame.onload = async () => {
      try {
        await frame.contentWindow.deckReady;
      } catch (error) {}
      resolve(frame);
    };
    frame.onerror = () => reject(new Error('the slides frame did not load'));
    frame.srcdoc = html;
    document.body.append(frame);
  });
}

export const fixFirst = (count) => `Fix ${count === 1 ? 'this problem' : `these ${count} problems`} first`;

export function installExports(engine) {
  let helper = null;
  const decks = new Map();
  const hooks = {
    print(frame) {
      frame.contentWindow.focus();
      frame.contentWindow.print();
    },
  };

  function ready() {
    if (!helper) {
      helper = (async () => {
        await engine.start();
        const text = await (await fetch(HELPER)).text();
        await engine.client.files([{ path: '/bridge/ipad_export.py', data: text }]);
        await engine.client.python('import sys\nsys.modules.pop("ipad_export", None)\nimport ipad_export\n1');
      })().catch((error) => {
        helper = null;
        throw error;
      });
    }
    return helper;
  }

  async function prepare(ctx) {
    await ready();
    const source = decode(await ctx.store.read(ctx.path));
    await engine.sync(ctx.store, ctx.path, source);
    return source;
  }

  async function clean() {
    await engine.client.python(`import shutil\nshutil.rmtree(${py(BRIDGE)}, ignore_errors=True)\n1`).catch(() => null);
  }

  async function exportDocx(body, ctx) {
    if (!ctx.path) return { error: 'Open a document first.' };
    const essay = ctx.path;
    const source = await prepare(ctx);
    const made = await engine.client.compile(essay, source.replace(/^watermark\s*:.*$/gim, '%%'), true);
    if (made.errors && made.errors.length) return { error: fixFirst(made.errors.length), problems: made.errors.length };
    const laid = await layoutPages(made.html, { paginator: PAGINATOR, settle: engine.settleOf(made) });
    const reader = pageReader(laid, (path) => engine.client.bytes(path));
    const name = `${stemOf(essay)}.docx`;
    const out = `/export/${name}`;
    try {
      const result = { errors: [], warnings: made.warnings || [], title: made.title, words: made.words, pages: laid.pages.length, regions: laid.regions, sizes: laid.sizes };
      await engine.client.files([{ path: `${BRIDGE}/result.json`, data: JSON.stringify(result) }]);
      const code = `import ipad_export\nipad_export.docx(${py(essay)}, ${py(out)}, ${py(`${BRIDGE}/result.json`)}, ${body.comments === false ? 'False' : 'True'})`;
      for (let pass = 0; pass < PASSES; pass += 1) {
        const reply = JSON.parse(await engine.client.python(code));
        if (reply.packages) {
          await engine.client.packages(reply.packages);
          continue;
        }
        if (reply.need) {
          await engine.client.files(await Promise.all(reply.need.map((item) => reader.answer(item))));
          continue;
        }
        if (reply.error) return { error: reply.error };
        const bytes = await engine.client.bytes(out);
        const job = ctx.api.setExport(name, bytes, DOCX);
        await engine.client.files([], [out]);
        return { name, job, essay, pages: laid.pages.length, words: made.words };
      }
      return { error: 'No Word document was made. Try again' };
    } finally {
      reader.close();
      laid.frame.remove();
      await clean();
    }
  }

  async function drawings(pending) {
    const client = engine.client;
    const answers = await Promise.all(pending.map(async ([key, kind, input]) => {
      try {
        const runner = client.runners[kind];
        if (!runner) throw new Error(`no page runner for '${kind}'`);
        const sent = kind === 'dom' ? { ...input, html: input.html.replace(/file:\/\/\/engine\//g, `${client.base}engine/`) } : input;
        return [key, true, JSON.stringify(await runner(sent))];
      } catch (error) {
        return [key, false, String((error && error.message) || error)];
      }
    }));
    await client.files([{ path: '/export/answers.json', data: JSON.stringify(answers) }]);
    await client.python(`import ipad_export\nipad_export.answer('/export/answers.json')`);
  }

  async function deck(body, ctx) {
    if (!ctx.path) return { error: 'Open a document first.' };
    const essay = ctx.path;
    const source = await prepare(ctx);
    const out = '/export/deck.print.html';
    const code = `import ipad_export\nipad_export.slides(${py(essay)}, ${py(String(body.theme || 'midnight'))}, ${py(String(body.density || 'balanced'))}, ${py(out)})`;
    for (let pass = 0; pass < PASSES; pass += 1) {
      const reply = JSON.parse(await engine.client.python(code));
      if (reply.packages) {
        await engine.client.packages(reply.packages);
        continue;
      }
      if (reply.pending) {
        await drawings(reply.pending);
        continue;
      }
      if (reply.error) return { error: reply.error };
      const page = await engine.client.page(out);
      const frame = await deckFrame(page.html);
      return { ...reply, frame, key: hashOf(`${essay}|${source}|${reply.theme}|${reply.density}`) };
    }
    return { error: 'No slides were made. Try again' };
  }

  const outlineOf = (made) => made.outline.map((line, index) => String(line).slice(0, 120) || `Slide ${index + 1}`);

  async function exportSlides(body, ctx) {
    const made = await deck(body, ctx);
    if (made.error) return made;
    const doc = made.frame.contentDocument;
    const count = doc.querySelectorAll('.slide').length;
    doc.title = `${made.title}`;
    hooks.print(made.frame, { slides: count, outline: outlineOf(made), notes: made.notes });
    setTimeout(() => made.frame.remove(), 60000);
    return { ok: true, printed: true, slides: count, outline: outlineOf(made) };
  }

  async function slidesPreview(body, ctx) {
    const made = await deck(body, ctx);
    if (made.error) return made;
    try {
      const known = decks.get(made.key);
      if (known) return known;
      const doc = made.frame.contentDocument;
      const fill = doc.defaultView.getComputedStyle(doc.body).backgroundColor;
      const size = [(SLIDE_W * 72) / 96, (SLIDE_H * 72) / 96];
      const pages = [];
      for (const slide of doc.querySelectorAll('.slide')) {
        const data = await paint(doc, slide, size, { dpi: SLIDE_DPI, clip: [0, 0, ...size], w: Math.round((size[0] * SLIDE_DPI) / 72), h: Math.round((size[1] * SLIDE_DPI) / 72), fill });
        pages.push({ url: URL.createObjectURL(new Blob([data], { type: 'image/png' })), w: size[0], h: size[1] });
      }
      const found = { key: made.key, theme: made.theme, density: made.density, slides: pages.length, pages, outline: outlineOf(made) };
      decks.set(made.key, found);
      while (decks.size > KEEP_DECKS) {
        const [oldest, old] = decks.entries().next().value;
        old.pages.forEach((item) => URL.revokeObjectURL(item.url));
        decks.delete(oldest);
      }
      return found;
    } finally {
      made.frame.remove();
    }
  }

  const guard = (handler) => async (body, ctx) => {
    try {
      return await handler(body || {}, ctx);
    } catch (error) {
      console.error(error);
      return { error: 'Could not export. Try again' };
    }
  };

  engine.register('/api/export_docx', guard(exportDocx));
  engine.register('/api/export_slides', guard(exportSlides));
  engine.register('/api/slides_preview', guard(slidesPreview));
  return { hooks, decks };
}
