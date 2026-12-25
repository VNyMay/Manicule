const fs = require('fs');
const path = require('path');
const katex = require('katex');
require('katex/dist/contrib/mhchem.js');

const { pathToFileURL } = require('url');

function pageRuns(list) {
  const seen = [...new Set(list.split(',').map((item) => item.trim()).filter((item) => item && item !== '00'))];
  if (!seen.length) return list.trim() ? '00' : '';
  if (!seen.every((item) => /^\d+$/.test(item))) return seen.join(', ');
  const numbers = seen.map(Number).sort((a, b) => a - b);
  const out = [];
  for (let i = 0; i < numbers.length; i += 1) {
    let j = i;
    while (j + 1 < numbers.length && numbers[j + 1] === numbers[j] + 1) j += 1;
    out.push(j - i >= 2 ? `${numbers[i]}\u2013${numbers[j]}` : numbers.slice(i, j + 1).join(', '));
    i = j;
  }
  return out.join(', ');
}

const PATTERNS = { en: 'en-us', 'en-us': 'en-us', 'en-gb': 'en-gb', 'en-au': 'en-gb', 'en-nz': 'en-gb', 'en-ie': 'en-gb', 'en-in': 'en-gb', de: 'de-1996', 'de-ch': 'de-ch-1901', el: 'el-monoton', no: 'nb', mn: 'mn-cyrl', sr: 'sr-cyrl', fil: null };
const HYPHENATORS = {};

function hyphenator(lang) {
  const code = String(lang || 'en').toLowerCase();
  const name = code in PATTERNS ? PATTERNS[code] : PATTERNS[code.split('-')[0]] !== undefined ? PATTERNS[code.split('-')[0]] : code.split('-')[0];
  if (!name) return null;
  if (HYPHENATORS[name] !== undefined) return HYPHENATORS[name];
  let split = null;
  try {
    const { hyphenateSync } = require(`hyphen/${name}`);
    const seen = new Map();
    split = (word) => {
      if (!seen.has(word)) {
        const parts = hyphenateSync(word, { hyphenChar: '|', minWordLength: 6 }).split('|');
        let out = '';
        let used = 0;
        parts.forEach((part, i) => {
          used += part.length;
          out += part;
          if (i < parts.length - 1 && used >= 2 && word.length - used >= 3) out += '\u00ad';
        });
        seen.set(word, out);
      }
      return seen.get(word);
    };
  } catch (error) {
    split = null;
  }
  HYPHENATORS[name] = split;
  return split;
}

const RANGE = /(?<![\w.,/\-\u2212\u2013@#&:$\\\u0000])(\d{1,6})-(\d{1,6})(?![\w\-/:$\u0000]|[.,]\d)/g;
const LOOSE = /\S+/gu;
const WORD = /(?<![\p{L}\p{M}&#\\])\p{Ll}[\p{L}\p{M}]{5,}(?![\p{L}\p{M};])/gu;

function hyphenText(text, split) {
  return text.replace(LOOSE, (token) => (/[/@:\d_\\]|www\.|&[a-z]+;|@@/i.test(token) ? token : token.replace(WORD, (word) => split(word))));
}

function fitPages() {
  if (window.fitted) return;
  window.fitted = true;
  const root = document.documentElement;
  const { body } = document;
  const size = (name) => (parseFloat(getComputedStyle(root).getPropertyValue(name)) * 96) / 25.4;
  const padding = (style) => parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
  const scale = (el, box) => (el.offsetWidth ? box.width / el.offsetWidth : 1);
  let edge = 0;

  const spills = (el) => el.clientWidth > 0 && el.scrollWidth > el.clientWidth + 1;
  const past = (el) => {
    const box = el.getBoundingClientRect();
    if (box.right > edge + 1) return true;
    return getComputedStyle(el).overflowX === 'visible' && spills(el) && box.left + el.scrollWidth * scale(el, box) > edge + 1;
  };
  const room = (el) => {
    let outer = el.parentElement;
    while (getComputedStyle(outer).display.startsWith('inline')) outer = outer.parentElement;
    const box = outer.getBoundingClientRect();
    return box.width - padding(getComputedStyle(outer)) * scale(outer, box);
  };
  const shrink = (el, least) => {
    const wide = [el, ...el.querySelectorAll('.base')].map((part) => part.getBoundingClientRect().width);
    const box = el.getBoundingClientRect();
    const need = el.matches('.katex') ? Math.max(...wide.slice(1)) : Math.max(wide[0], el.scrollWidth * scale(el, box));
    const ratio = (room(el) / need) * 0.99;
    if (ratio < 1) el.style.zoom = Math.max(least, ratio);
    return ratio >= least;
  };
  const loosen = (el, over) => {
    el.style.overflowWrap = 'anywhere';
    if (getComputedStyle(el).whiteSpace === 'nowrap') el.style.whiteSpace = 'normal';
    if (over(el)) shrink(el, 0.1);
  };
  const fit = (el) => {
    if (el.matches('table')) {
      if (!shrink(el, 0.5)) el.querySelectorAll('th, td').forEach((cell) => Object.assign(cell.style, { overflowWrap: 'anywhere', whiteSpace: 'normal' }));
      return;
    }
    if (el.matches('.katex-display')) {
      el.querySelectorAll('.katex').forEach((math) => { math.style.whiteSpace = 'normal'; });
      if (past(el)) shrink(el, 0.1);
      return;
    }
    if (el.matches('.katex, img, svg')) {
      shrink(el, 0.1);
      return;
    }
    const over = [...el.children].filter(past);
    over.forEach((child) => { if (past(child)) fit(child); });
    const words = [...el.childNodes].some((child) => child.nodeType === 3 && child.data.trim());
    if (!over.length || (words && past(el))) loosen(el, past);
  };

  const pass = (blocks, side, hidden) => {
    const away = document.createElement('style');
    away.textContent = `${hidden} { display: none !important; }`;
    document.head.append(away);
    root.style.width = `${size(side) - 2 * size('--m')}px`;
    blocks.forEach((block) => {
      if (!spills(block)) return;
      const box = block.getBoundingClientRect();
      edge = box.left + block.clientWidth * scale(block, box);
      if (past(block)) fit(block);
    });
    body.querySelectorAll('[dir]').forEach((el) => { if (spills(el) && getComputedStyle(el).direction === 'rtl') loosen(el, spills); });
    root.style.width = '';
    away.remove();
  };
  pass([...body.children], '--page-w', '.cover, .km-plate, .land');
  const turned = [...body.querySelectorAll('.land')];
  if (turned.length) pass(turned, '--page-h', '.cover, .km-plate');
}

const DRAWN_MATHS = new Map();

const FIT = `<script>${fitPages};document.body.offsetWidth;document.fonts.ready.then(fitPages)</script>\n`;

function renderFile(input, output, mode, pagesFile) {
let html = fs.readFileSync(input, 'utf8');
const pages = (mode === 'final' || mode === 'both') && fs.existsSync(pagesFile)
  ? JSON.parse(fs.readFileSync(pagesFile, 'utf8'))
  : {};
const latexNumbers = /<meta name="numbers" content="latex"/.test(html);
const hyphenate = /<meta name="hyphenate" content="yes"/.test(html) ? hyphenator((html.match(/<html[^>]*\slang="([^"]+)"/) || [null, 'en'])[1]) : null;

let heading = 0;
html = html.replace(/<h([12])(\s[^>]*)?>/g, (tag, level, attrs = '') => {
  heading += 1;
  return /\sid="/.test(attrs) ? tag : `<h${level} id="section-${heading}"${attrs}>`;
});

const entries = [];
html.replace(/<h([12])[^>]*\sid="([^"]+)"[^>]*>([\s\S]*?)<\/h\1>/g, (whole, level, id, inner) => {
  if (id === 'contents' || /class="[^"]*notoc/.test(whole.slice(0, whole.indexOf('>')))) return;
  inner = inner.replace(/<span class="pn"[^>]*><\/span>|<span class="mk"[^>]*>[^<]*<\/span>/g, '');
  inner = inner.replace(/(?:<!--WC-SKIP-->)?<span class="hw">[\s\S]*?<\/span>(?:<!--\/WC-SKIP-->)?/g, '');
  const match = inner.match(/^<span class="num">([^<]*)<\/span>([\s\S]*)$/);
  const counted = whole.slice(0, whole.indexOf('>')).match(/\sdata-words="(\d+)"/);
  const short = whole.slice(0, whole.indexOf('>')).match(/\sdata-toc="([^"]*)"/);
  const own = short ? short[1].replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&') : null;
  entries.push({
    level,
    id,
    num: match ? match[1] : '',
    title: (own !== null ? own : match ? match[2] : inner).replace(/<sup class="fnr"[^>]*>[\s\S]*?<\/sup>/g, '').replace(/<\/?a\b[^>]*>/g, '').trim(),
    words: counted ? Number(counted[1]) : null,
  });
});

const start = entries.length && pages[entries[0].id] !== undefined ? pages[entries[0].id] : 1;
const continuous = /<meta name="page-numbering" content="continuous"/.test(html);
const labels = pages['@labels'];
const isPrivate = (id) => /^(?:fig|tbl|pn|ov)-/.test(id) && pages[`.${id}`] !== undefined;
const pageOf = (id) => (pages[id] === undefined ? '00' : labels ? labels[pages[id] - 1] || '' : continuous ? pages[id] : pages[id] - start + 1);

const toc = entries
  .map((e, i) => {
    const next = entries[i + 1];
    const kids = e.level === '1' && next && next.level !== '1';
    const last = e.level !== '1' && (!next || next.level === '1') && i > 0 && entries[i - 1].level !== '1';
    const cls = e.level === '1' ? `l1 b${kids ? ' has' : ''}` : `l2${last ? ' end' : ''}`;
    return `<a class="${cls}" href="#${e.id}"><span class="n">${e.num}</span>`
      + `<span class="t">${e.title}${e.words === null ? '' : ` <span class="w">(${e.words.toLocaleString('en')} ${e.words === 1 ? 'word' : 'words'})</span>`}</span>`
      + `<span class="lead"><span class="dots"><span class="fill"><span class="pg">${pageOf(e.id)}</span></span></span></span></a>`;
  })
  .join('\n');
html = html.replace('<!--TOC-->', `<nav class="toc${entries.some((e) => e.num) ? '' : ' unnumbered'}">\n${toc}\n</nav>`);

html = html.replace(/@PG:([\w-]+)@/g, (_, id) => pageOf(isPrivate(id) ? `.${id}` : id));
html = html.replace(/<span class="ixp">([^<]*)<\/span>/g, (_, list) => `<span class="ixp">${pageRuns(list)}</span>`);

if (mode === 'probe' || mode === 'both') {
  html = html.replace(/<span class="pn" id="((?:pn|ov)-[\w-]+)"><\/span>/g, (tag, id) => `<span class="pn" id="${id}"><span class="probe" dir="ltr">@@${id}@@</span></span>`);
  html = html.replace(/<h([12])[^>]*\sid="([^"]+)"[^>]*>/g, (tag, _, id) => `${tag}<span class="probe" dir="ltr">@@H${id}@@</span>`);
  html = html.replace(/<figure\b[^>]*\sid="((?:fig|tbl)-[\w-]+)"[^>]*>/g, (tag, id) => `${tag}<span class="probe" dir="ltr">@@${id}@@</span>`);
  html = html.replace(/<sup class="fnr" data-n="(\d+)">/g, (tag, n) => `${tag}<span class="probe" dir="ltr">@@FN${n}@@</span>`);
}

const VOID = new Set(['img', 'br', 'hr', 'meta', 'link', 'col', 'source', 'input', 'wbr']);
const BOLD = new Set(['h1', 'h2', 'h3', 'h4', 'strong', 'b', 'th']);
const ITALIC = new Set(['em', 'i']);
const SKIP = new Set(['head', 'style', 'script', 'pre', 'code', 'svg']);
const NUMBER = '(?<![\\w.#&\\\\-])(\\d+(?:\\.\\d+)?)(?=(?:st|nd|rd|th)\\b|[^\\w]|$)';
const MATH = new RegExp(
  `\\$\\$([\\s\\S]+?)\\$\\$|([(\\[]?)(?:\\$([^$]+?)\\$${latexNumbers ? `|${NUMBER}` : '()'})([.,;:!?)\\]]*)`,
  'g',
);

let count = 0;
const AsciiMath = require('./ascii.js');

const ascii = new AsciiMath();
const PLAIN = '\uE000';
const UNICODE = {
  '²': '^2', '³': '^3', '¹': '^1', '⁰': '^0', '⁴': '^4', '⁵': '^5', '⁶': '^6', '⁷': '^7', '⁸': '^8', '⁹': '^9',
  '√': ' sqrt ', '×': ' xx ', '÷': ' -: ', '≤': ' <= ', '≥': ' >= ', '≠': ' != ', '∞': ' oo ', '±': ' +- ',
  '→': ' -> ', '⇒': ' => ', '·': ' * ', '−': '-', '∑': ' sum ', '∫': ' int ', '∈': ' in ', '∉': ' !in ',
  '⊂': ' subset ', '∪': ' cup ', '∩': ' cap ', '≈': ' ~~ ', '°': '^@',
};
const RELATIONS = ['\\le', '\\ge', '\\ne', '\\approx', '\\equiv', '\\sim', '\\to', '\\Rightarrow', '\\in', '='];

const decode = (text) => text.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');

function relationAt(tex) {
  let depth = 0;
  for (let i = 0; i < tex.length; i += 1) {
    const c = tex[i];
    if (c === '{') depth += 1;
    else if (c === '}') depth -= 1;
    else if (depth === 0) {
      const hit = RELATIONS.find((r) => tex.startsWith(r, i) && !/[A-Za-z]/.test(tex[i + r.length] || ''));
      if (hit) return i;
    }
  }
  return -1;
}

function fromPlain(source) {
  const lines = decode(source)
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => ascii.parse(line.replace(/[²³¹⁰⁴⁵⁶⁷⁸⁹√×÷≤≥≠∞±→⇒·−∑∫∈∉⊂∪∩≈°]/g, (c) => UNICODE[c])));
  if (lines.length < 2) return lines[0] || '';
  const rows = lines.map((line) => {
    const at = relationAt(line);
    return at <= 0 ? `&${line}` : `${line.slice(0, at)}&${line.slice(at)}`;
  });
  return `\\begin{aligned}${rows.join(' \\\\[3pt] ')}\\end{aligned}`;
}

const problems = [];
const shown = (text) => text.replace(/&(?!(?:[a-z]+|#\d+|#x[\da-f]+);)/gi, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

const latexNumber = (number, state) => {
  count += 1;
  const style = state.italic && !state.bold ? ' style="font-style:italic"' : '';
  return `<span class="tex-num"${style}>${number}</span>`;
};

const tex = (source, display, state) => {
  const key = `${display}|${state.bold}|${source}`;
  const known = DRAWN_MATHS.get(key);
  if (known !== undefined) {
    count += 1;
    return known;
  }
  let s = source.trim();
  try {
    if (s.startsWith(PLAIN)) s = fromPlain(s.slice(1));
    if (s.includes('\\ce{')) s = s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
    if (state.bold) s = `\\boldsymbol{${s}}`;
    count += 1;
    const label = shown(decode(source.trim().replace(new RegExp(PLAIN, 'g'), '')).replace(/\s+/g, ' '));
    const drawn = katex.renderToString(s, {
      displayMode: display,
      throwOnError: true,
      strict: 'ignore',
      output: 'html',
    }).replace(/^<span class="katex(-display)?"/, (open) => `${open} role="img" aria-label="${label}"`).replace('<span class="katex-html" aria-hidden="true">', '<span class="katex-html">');
    if (DRAWN_MATHS.size >= 4000) DRAWN_MATHS.clear();
    DRAWN_MATHS.set(key, drawn);
    return drawn;
  } catch (error) {
    const message = String((error && error.message) || error).replace(/^KaTeX parse error:\s*/, '').replace(/\s+/g, ' ').trim();
    const raw = source.trim().replace(new RegExp(PLAIN, 'g'), '');
    problems.push({ tex: decode(raw), display, message });
    const mark = display ? '$$' : '$';
    return `<span class="math-error${display ? ' block' : ''}" title="${shown(message)}">${mark}${shown(decode(raw))}${mark}</span>`;
  }
};

const FLOWING = new Set(['p', 'li', 'blockquote', 'dd']);
const RIGID = new Set(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'figcaption', 'caption', 'code', 'pre', 'sup', 'sub', 'th', 'td', 'nav', 'cite', 'svg', 'kbd', 'abbr', 'button', 'small']);
const RIGID_CLASS = /\b(?:url|nonum|nw|cite|cv[\w-]*|cover|toc|bib[\w-]*|ref[\w-]*|cap[\w-]*|title|byline|author|probe|pn|nohy)\b/;
const stack = [{ name: '', bold: false, italic: false, skip: false, flow: false, rigid: false }];

const openTag = (tag) => {
  const name = tag.match(/^<([a-zA-Z0-9]+)/)[1].toLowerCase();
  if (VOID.has(name) || tag.endsWith('/>')) return;
  const classes = (tag.match(/\bclass="([^"]*)"/) || [null, ''])[1].split(/\s+/);
  const top = stack[stack.length - 1];
  stack.push({
    name,
    bold: top.bold || BOLD.has(name) || classes.includes('b'),
    italic: top.italic || ITALIC.has(name),
    skip: top.skip || SKIP.has(name) || classes.includes('nonum') || classes.includes('url'),
    flow: top.flow || FLOWING.has(name),
    rigid: top.rigid || RIGID.has(name) || RIGID_CLASS.test(classes.join(' ')),
  });
};

const closeTag = (tag) => {
  const name = tag.slice(2, -1).trim().toLowerCase();
  for (let i = stack.length - 1; i > 0; i -= 1) {
    if (stack[i].name === name) {
      stack.length = i;
      return;
    }
  }
};

const text = (part) => {
  const state = stack[stack.length - 1];
  if (state.skip) return part;
  const soft = hyphenate && state.flow && !state.rigid;
  const prose = (piece) => {
    const ranged = piece.replace(RANGE, '<span class="nw">$1\u2013$2</span>');
    return soft ? ranged.split(/(<[^>]+>)/).map((bit) => (bit.startsWith('<') ? bit : hyphenText(bit, hyphenate))).join('') : ranged;
  };
  if (soft || /\d-\d/.test(part)) {
    let out = '';
    let last = 0;
    for (const found of part.matchAll(MATH)) {
      const whole = found[0];
      const kept = found[1] !== undefined || found[3] !== undefined;
      if (!kept) continue;
      out += prose(part.slice(last, found.index)) + whole;
      last = found.index + whole.length;
    }
    part = out + prose(part.slice(last));
  }
  return part.replace(MATH, (match, display, open, inline, number, close) => {
    if (display !== undefined) return tex(display, true, state);
    if (inline === undefined && !number) return match;
    const math = inline !== undefined ? tex(inline, false, state) : latexNumber(number, state);
    return open || close ? `<span class="nw">${open}${math}${close}</span>` : math;
  });
};

html = html
  .split(/(<[^>]+>)/)
  .map((part) => {
    if (!part.startsWith('<')) return text(part);
    if (part.startsWith('</')) closeTag(part);
    else if (/^<[a-zA-Z]/.test(part)) openTag(part);
    return part;
  })
  .join('');

if (mode === 'check') return JSON.stringify(problems);

const dist = path.join(__dirname, 'node_modules', 'katex', 'dist');
const css = fs
  .readFileSync(path.join(dist, 'katex.min.css'), 'utf8')
  .replace(/,url\(fonts\/[^)]+\.(?:woff|ttf)\) format\("(?:woff|truetype)"\)/g, '')
  .replace(/url\(fonts\/([^)]+\.woff2)\)/g, (_, font) => {
    if (mode === 'both') return `url(${pathToFileURL(path.join(dist, 'fonts', font)).href})`;
    const data = fs.readFileSync(path.join(dist, 'fonts', font)).toString('base64');
    return `url(data:font/woff2;base64,${data})`;
  });
const quiet = mode === 'both' ? '<style>.probe{color:transparent !important;position:absolute;left:45%;top:3px !important;font-size:2px;line-height:1;white-space:nowrap;text-transform:none !important;letter-spacing:0 !important}.fnr .probe{left:auto;top:auto !important;font-size:.7pt}</style>' : '';
html = html.replace('</head>', `<style>${css}</style>\n<style>.katex{font-size:1.06em;direction:ltr;unicode-bidi:isolate}.katex .vlist-t2{margin-right:0}.katex .vlist-s{min-width:0;width:0}.tex-num{font-family:KaTeX_Main,'Times New Roman',serif;font-size:1.06em;line-height:0}.math-error{color:#c8102e;font-family:Consolas,'Courier New',monospace;font-size:.9em;background:#fdecee;border-radius:2px;padding:0 2px}.math-error.block{display:block;text-align:center;padding:4pt}</style>${quiet}\n</head>`);

const end = html.lastIndexOf('</body>');
if (end >= 0) html = html.slice(0, end) + FIT + html.slice(end);

fs.writeFileSync(output, html);
return `${mode}: ${entries.length} headings, ${count} formulas`;
}

module.exports = { renderFile };

if (require.main === module) {
  const [input, output, mode, pagesFile] = process.argv.slice(2);
  console.log(renderFile(input, output, mode, pagesFile));
}
