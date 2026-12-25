const FLOW_REF_NAMES = { fig: 'Figure', tbl: 'Table', eq: 'Equation', sec: 'Section', code: 'Listing', def: 'Definition', thm: 'Theorem' };

const FLOW = {
  on: false,
  editor: null,
  root: null,
  sheet: null,
  marks: null,
  front: null,
  bar: null,
  header: [],
  before: [],
  after: [],
  lastSource: null,
  map: [],
  crops: new Map(),
  gone: new Map(),
  moves: [],
  doc: null,
  uid: 0,
  pulling: false,
  find: null,
  slash: null,
  pop: null,
  frontPages: [],
  sheetTop: null,
};

Object.assign(ICON_SET, {
  listOrdered: '<path d="M10 12h11" /> <path d="M10 18h11" /> <path d="M10 6h11" /> <path d="M4 10h2" /> <path d="M4 6h1v4" /> <path d="M6 18H4c0-1 2-2 2-3s-1-1.5-2-1" />',
  textColor: '<path d="M4 21h16" /> <path d="m6 16 6-13 6 13" /> <path d="M8.2 11.5h7.6" />',
  eraser: '<path d="m7 21-4.3-4.3c-1-1-1-2.5 0-3.4l9.6-9.6c1-1 2.5-1 3.4 0l5.6 5.6c1 1 1 2.5 0 3.4L13 21" /> <path d="M22 21H7" /> <path d="m5 11 9 9" />',
  footnote: '<path d="M12 6v12" /> <path d="M17.196 9 6.804 15" /> <path d="m6.804 9 10.392 6" />',
  note: '<path d="M22 17a2 2 0 0 1-2 2H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.71.71 0 0 1 2 21.286V5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2z" /> <path d="M12 8v6" /> <path d="M9 11h6" />',
});

const FLOW_NO_BODY = new Set(['pagebreak', 'blank', 'numbering', 'spacer', 'wc-start', 'wc-end', 'list-of-figures', 'list-of-tables', 'contents', 'landscape-start', 'landscape-end', 'tabstart', 'include']);
const FLOW_RULES = new Set(['---', '***', '___']);
const FLOW_DIRECTIVE = /^:::\s*([A-Za-z][\w-]*)\s*(.*?)\s*$/;
const FLOW_HEADING = /^(#{1,6})\s+(.+?)(?:\s+(?=##)\1)?\s*$/;
const FLOW_ITEM = /^(\s*)([-*+]|\p{Nd}+[.)])\s+(.*)$/u;
const FLOW_NOTE = /^\[\^([\p{L}\p{N}_-]+)\]:\s*(.*)$/u;
const FLOW_IMAGE = IMAGE_LINE;
const FLOW_CAPTION = /^Table:\s*\S/;
const FLOW_ATTRS = /\s*(?<!\\)\{((?:\s*(?:#[\p{L}\p{N}_:-]+(?![\p{L}\p{N}_:-])|\.[\p{L}\p{N}_-]+(?![\p{L}\p{N}_-])|[\p{L}\p{N}_-]+=(?:"[^"]*"|'[^']*'|[^\s{}"']+(?![^\s{}"']))|[\p{L}\p{N}_-]+(?![\p{L}\p{N}_-])))+\s*)\}\s*$/u;
const FLOW_STYLED_END = /\]\{[^{}]*\}\s*$/;
const FLOW_GUARDED = /^\\(?=\p{Nd}+[.)](?:\s|$)|:::|%%|\/\/(?:\s|$)|Table:\s)/u;
const FLOW_ODD_BREAKS = /[\v\f\x1c-\x1e\x85\u2028\u2029]/g;
const FLOW_COMMENT = /^\s*(%%|\/\/(\s|$))/;
const FLOW_TEXT_KEYS = new Set(['page', 'size', 'align', 'style', 'indent', 'font', 'color', 'bg', 'spacing', 'line', 'weight']);
const FLOW_END = ['references', 'bibliography', 'works cited', 'sources', 'appendix', 'appendices', 'bibliographie', 'références', 'annexe', 'annexes', 'المراجع', 'المصادر', 'قائمة المراجع', 'الملاحق', 'ملحق'];
const FLOW_SETTINGS = new Set([
  'accent', 'assets', 'author', 'candidate', 'caption-label', 'caption-side', 'caption-size', 'caption-style', 'category', 'citations', 'code-font',
  'code-size', 'comments', 'contents', 'contents-depth', 'contents-dots', 'contents-numbers', 'contents-title', 'contents-words', 'course', 'cover',
  'cover-align', 'cover-box', 'cover-color', 'cover-credit', 'cover-image', 'cover-line', 'cover-logo', 'cover-style', 'cover-text', 'date',
  'deadline', 'embed-project', 'equation-numbers', 'figure-mentions', 'font', 'font-size', 'footer', 'footer-on-first', 'h2-size', 'h3-size', 'header',
  'header-on-first', 'heading-align', 'heading-case', 'heading-color', 'heading-font', 'heading-numbers', 'heading-size', 'heading-style',
  'heading-words', 'hyphenation', 'image-width', 'justify', 'language', 'line-spacing', 'list-of-figures', 'list-of-tables', 'look', 'margins',
  'math-input', 'notes', 'numbers', 'orientation', 'page-number-format', 'page-number-position', 'page-number-start', 'page-numbering', 'page-numbers',
  'paper', 'paragraph-indent', 'paragraph-spacing', 'question', 'school', 'section-breaks', 'session', 'smart-quotes', 'sources', 'subject',
  'subtitle', 'supervisor', 'table-size', 'title', 'watermark', 'word-count', 'word-count-label', 'word-limit',
]);
const FLOW_FRONT = new Set(['abstract', 'acknowledgements', 'acknowledgments', 'preface', 'declaration', 'foreword', 'contents']);
const FLOW_COLORS = ['#141414', '#5d5d58', '#b3261e', '#c2410c', '#a16207', '#15803d', '#0f766e', '#1d4ed8', '#1f4e79', '#7e22ce', '#be185d'];
const FLOW_MARKS = ['#fff3a3', '#d9f99d', '#bae6fd', '#fbcfe8', '#fed7aa'];
const FLOW_SIZES = ['8', '9', '10', '11', '12', '14', '16', '18', '20', '24', '28', '32', '36'];

function flowLines(text) {
  return text.split('\n');
}

function flowHeaderFirst(all) {
  let i = 0;
  while (i < all.length && (!all[i].trim() || FLOW_COMMENT.test(all[i]))) i += 1;
  return i;
}

function flowHeaderCut(all) {
  const first = flowHeaderFirst(all);
  const key = (all[first] || '').replace(/^\ufeff/, '').match(/^([A-Za-z][\w-]*)\s*:/);
  if (!key || !FLOW_SETTINGS.has(optionKey(key))) return -1;
  for (let j = first; j < all.length; j += 1) {
    const s = all[j].trim();
    if (s === '---') return j;
    if (FLOW_HEADING.test(s) || FLOW_DIRECTIVE.test(s)) break;
  }
  let end = first;
  while (end < all.length && /^([A-Za-z][\w-]*\s*:|\s+\S)/.test(all[end])) end += 1;
  return end - 1;
}

const FLOW_LITERAL = /(`+)[\s\S]+?(?<!`)\1(?!`)|\$\$[\s\S]+?\$\$|\$(?=[^\s$])(?:\\[\s\S]|[^$\\])+?(?<=[^\s\\])\$(?!\d)/g;

function flowFixNested(source) {
  if (flowMend(source) === source) return source;
  const all = flowLines(source);
  const from = flowHeaderCut(all) + 1;
  const mend = (text) => {
    const held = [];
    return flowMend(text.replace(FLOW_LITERAL, (literal) => `\x00${held.push(literal) - 1}\x00`)).replace(/\x00(\d+)\x00/g, (mark, at) => held[at] ?? mark);
  };
  flowBlocks(all.slice(from), from).forEach((block) => {
    const at = block.start - 1;
    if (['table', 'pipetable'].includes(block.kind)) block.lines.forEach((line, i) => (all[at + i] = line.trim().startsWith('|') ? mend(line) : line));
    else if (['para', 'heading', 'list', 'quote'].includes(block.kind) || flowCalloutParts(block) || (block.kind === 'text' && flowTextOptions(block.lines))) all.splice(at, block.lines.length, ...flowLines(mend(block.lines.join('\n'))));
  });
  return all.join('\n');
}

function flowMend(source) {
  let text = source;
  let before = null;
  while (before !== text) {
    before = text;
    text = text
      .replace(/\[\[([^[\]\\\n]*)\]\{(sup|sub|underline|strike|bold|italic)\}\]\{\2\}/g, '[$1]{$2}')
      .replace(/\[\[\\\[([^[\]\\\n]*)\]\{(sup|sub|underline|strike|bold|italic)\}\]\{\2\}\\\]\{\2\}/g, '[$1]{$2}')
      .replace(FLOW_BROKEN_NEST, flowMendNest);
  }
  return text;
}

const FLOW_STYLE_LIST = /^\s*(?:[A-Za-z][\w-]*(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s"']+))?\s*)+$/;
const FLOW_BROKEN_NEST = /\[((?:\\\[)+)([^[\]\\\n]*)\]\{([^{}\n]*)\}((?:\\\]\{[^{}\n]*\})+)/g;

function flowMendNest(whole, opens, inner, first, tails) {
  const outer = tails.split('\\]').slice(1);
  if (outer.length !== opens.length / 2 || ![`{${first}}`, ...outer].every((item) => FLOW_STYLE_LIST.test(item.slice(1, -1)))) return whole;
  return `${'['.repeat(outer.length)}[${inner}]{${first}}${outer.map((item) => `]${item}`).join('')}`;
}

function flowSplit(source) {
  const all = flowLines(source);
  const cut = flowHeaderCut(all);
  const header = cut >= 0 ? all.slice(0, cut + 1) : [];
  const tab = tabsPart(all, cut);
  const before = tab ? all.slice(0, tab.from) : header;
  const after = tab ? all.slice(tab.to) : [];
  const blocks = flowBlocks(all.slice(before.length, all.length - after.length), before.length);
  return { header, before, after, blocks: Object.assign(blocks, { whole: true }) };
}

function flowTabs(text) {
  if (!text.includes('\t')) return text;
  let out = '';
  for (const char of text) out += char === '\t' ? ' '.repeat(4 - (out.length % 4)) : char;
  return out;
}

function flowNumber(text) {
  return Number([...text].map((char) => {
    const code = char.codePointAt(0);
    let zero = code;
    while (code - zero < 9 && /\p{Nd}/u.test(String.fromCodePoint(zero - 1))) zero -= 1;
    return code - zero;
  }).join(''));
}

function flowSilent(text, top) {
  return FLOW_COMMENT.test(text) || (top && FLOW_RULES.has(text.trim()));
}

function flowCaptioned(lines, at) {
  if (!FLOW_CAPTION.test(lines[at].trim())) return -1;
  let ahead = at + 1;
  while (ahead < lines.length && !lines[ahead].trim()) ahead += 1;
  return ahead < lines.length && lines[ahead].trim().startsWith('|') ? ahead : -1;
}

function flowStarts(text) {
  const s = text.trim();
  if (!s) return true;
  return (
    FLOW_DIRECTIVE.test(s) || s === ':::' || FENCE_LINE.test(s) || s.startsWith('$$') || FLOW_HEADING.test(s) || FLOW_IMAGE.test(s)
    || s.startsWith('|') || s.startsWith('>') || FLOW_ITEM.test(flowTabs(text)) || FLOW_COMMENT.test(text) || FLOW_NOTE.test(s)
  );
}

function flowBlocks(lines, offset, top = true) {
  const out = [];
  let last = 0;
  const push = (kind, from, to, more) => {
    const gap = lines.slice(last, from);
    if (out.length) out[out.length - 1].gap = gap;
    else out.lead = gap;
    last = to;
    out.push({ kind, lines: lines.slice(from, to), start: offset + from + 1, end: offset + to, gap: null, ...more });
  };
  let i = 0;
  while (i < lines.length) {
    const text = lines[i];
    const s = text.trim();
    if (!s) {
      i += 1;
      continue;
    }
    if (flowSilent(text, top) || s === ':::') {
      push('raw', i, i + 1);
      i += 1;
      continue;
    }
    if (FLOW_NOTE.test(s)) {
      let j = i + 1;
      while (j < lines.length && lines[j].trim() && /^\s/.test(lines[j])) j += 1;
      push('notedef', i, j);
      i = j;
      continue;
    }
    const directive = s.match(FLOW_DIRECTIVE);
    if (directive) {
      const name = directive[1].toLowerCase();
      if (FLOW_NO_BODY.has(name)) {
        let j = i + 1;
        if (j < lines.length && lines[j].trim() === ':::') j += 1;
        push(name, i, j);
        i = j;
        continue;
      }
      let j = i + 1;
      while (j < lines.length && lines[j].trim() !== ':::') j += 1;
      push(name, i, Math.min(j + 1, lines.length));
      i = j + 1;
      continue;
    }
    const fence = s.match(FENCE_LINE);
    if (fence) {
      let j = i + 1;
      while (j < lines.length && !lines[j].trim().startsWith(fence[1])) j += 1;
      push('fence', i, Math.min(j + 1, lines.length));
      i = j + 1;
      continue;
    }
    if (s.startsWith('$$')) {
      if (/^\$\$(.+?)\$\$\s*(\{[^{}]*\})?$/.test(s)) {
        push('math', i, i + 1);
        i += 1;
        continue;
      }
      if (s === '$$' || !/\$\$/.test(s.slice(2))) {
        let j = i + 1;
        while (j < lines.length && lines[j].trim() && !/\$\$\s*(\{[^{}]*\})?$/.test(lines[j].trim())) j += 1;
        const end = j < lines.length && lines[j].trim() ? j + 1 : j;
        push('math', i, end);
        i = end;
        continue;
      }
    }
    if (FLOW_HEADING.test(s)) {
      push('heading', i, i + 1);
      i += 1;
      continue;
    }
    if (FLOW_IMAGE.test(s)) {
      push('image', i, i + 1);
      i += 1;
      continue;
    }
    const caption = flowCaptioned(lines, i);
    if (s.startsWith('|') || caption >= 0) {
      let j = caption >= 0 ? caption : i;
      while (j < lines.length && lines[j].trim().startsWith('|')) j += 1;
      push('pipetable', i, j);
      i = j;
      continue;
    }
    if (s.startsWith('>')) {
      let j = i;
      while (j < lines.length && lines[j].trim().startsWith('>')) j += 1;
      push('quote', i, j);
      i = j;
      continue;
    }
    if (FLOW_ITEM.test(flowTabs(text))) {
      let j = i + 1;
      while (j < lines.length) {
        const raw = flowTabs(lines[j]);
        if (FLOW_ITEM.test(raw) || (raw.trim() && /^\s/.test(raw))) j += 1;
        else break;
      }
      push('list', i, j);
      i = j;
      continue;
    }
    let end = i + 1;
    for (let j = end; j < lines.length && lines[j].trim(); j += 1) {
      if (flowSilent(lines[j], top)) continue;
      if (flowStarts(lines[j]) || flowCaptioned(lines, j) >= 0) break;
      end = j + 1;
    }
    const words = lines.slice(i, end).filter((line) => !flowSilent(line, top));
    const hush = lines.slice(i, end).filter((line) => FLOW_COMMENT.test(line));
    const alone = flowJoin(words).match(MATH_ALONE);
    if (alone && !hush.length && !alone[1].includes(BREAK)) push('math', i, end, { src: `$$ ${alone[1].trim()} $$${alone[2] ? ` ${alone[2].trim()}` : ''}` });
    else push('para', i, end, { words, hush });
    i = end;
  }
  out.tail = lines.slice(last);
  return out;
}

function flowSource(block) {
  return block.src || block.lines.join('\n');
}

function flowJoin(lines) {
  let text = '';
  lines.forEach((line) => {
    const piece = line.replace(FLOW_ODD_BREAKS, ' ').trim().replace(FLOW_GUARDED, '');
    if (piece.endsWith('\\\\')) text += piece.slice(0, -2).trimEnd() + BREAK;
    else text += `${piece} `;
  });
  return text.replace(/^[ \t]+|[ \t]+$/g, '');
}

function flowTextOptions(lines) {
  if (!/^:::\s*text$/i.test(lines[0].trim()) || lines.length < 2 || lines[lines.length - 1].trim() !== ':::') return null;
  const { head, body } = splitDirective('text', lines.slice(1, -1), FLOW_TEXT_KEYS);
  const rows = parseRows(head);
  if (rows.some((row) => !FLOW_TEXT_KEYS.has(row.key))) return null;
  const rest = flowBlocks(body, 0, false);
  if (rest.length > 1 || (rest[0] && (rest[0].kind !== 'para' || rest[0].hush.length))) return null;
  return { opts: rows.map((row) => `${row.key}: ${row.value}`), text: rest[0] ? flowJoin(rest[0].words) : '' };
}

const FLOW_CALLOUTS = {
  box: '',
  question: '',
  note: 'Note.',
  proof: 'Proof.',
  definition: 'Definition',
  theorem: 'Theorem',
  lemma: 'Lemma',
  proposition: 'Proposition',
  corollary: 'Corollary',
  example: 'Example',
  remark: 'Remark',
  tip: 'Tip',
  warning: 'Warning',
  info: 'Info',
  important: 'Important',
  abstract: 'Abstract',
  steps: '',
};

const FLOW_CALLOUT_HEAD = { abstract: /^\s*(keywords|title)\s*:/i };

function flowCalloutParts(block) {
  if (!(block.kind in FLOW_CALLOUTS)) return null;
  const head = block.lines[0].trim().match(FLOW_DIRECTIVE);
  if (!head || block.lines.length < 2 || block.lines[block.lines.length - 1].trim() !== ':::') return null;
  let body = block.lines.slice(1, -1);
  let lead = [];
  const keys = FLOW_CALLOUT_HEAD[block.kind];
  if (keys) {
    let n = 0;
    while (n < body.length && keys.test(body[n])) n += 1;
    if (n < body.length && body[n].trim() === '---') n += 1;
    lead = body.slice(0, n);
    body = body.slice(n);
    if (body.some((line) => line.trim() === '---')) return null;
  }
  const parts = [];
  for (const part of flowBlocks(body, 0, false)) {
    if (part.kind === 'para' && !part.hush.length) parts.push({ list: false, text: flowJoin(part.words) });
    else if (part.kind === 'list') parts.push({ list: true, items: flowItems(part.lines) });
    else return null;
  }
  if (block.kind === 'steps' && !parts.length) parts.push({ list: true, items: [{ depth: 0, ordered: true, number: 1, text: '' }] });
  const filled = body.filter((line) => line.trim());
  if (block.kind === 'steps' && filled.length) {
    const items = parts.length === 1 && parts[0].list ? parts[0].items : null;
    if (!items || items.length !== filled.length) return null;
    if (items.some((item, index) => item.depth || filled[index] !== `${item.ordered ? `${index + 1}.` : '-'} ${item.text}`)) return null;
  }
  return { kind: block.kind, args: head[2] || '', head: lead.join('\n'), parts: parts.length ? parts : [{ list: false, text: '' }] };
}

function flowItems(lines) {
  const items = [];
  const widths = [];
  lines.forEach((line) => {
    const raw = flowTabs(line);
    const match = raw.match(FLOW_ITEM);
    if (match) {
      const indent = match[1].length;
      while (widths.length && indent < widths[widths.length - 1]) widths.pop();
      if (!widths.length || indent > widths[widths.length - 1]) widths.push(indent);
      const ordered = !/^[-*+]$/.test(match[2]);
      items.push({ depth: widths.length - 1, ordered, number: ordered ? flowNumber(match[2].slice(0, -1)) : 1, lines: [match[3]] });
    } else if (raw.trim() && items.length) items[items.length - 1].lines.push(raw);
  });
  return items.map(({ lines: words, ...item }) => ({ ...item, text: flowJoin(words) }));
}

function flowListDom(items) {
  const root = document.createDocumentFragment();
  const stack = [];
  items.forEach((item) => {
    const tag = item.ordered ? 'OL' : 'UL';
    while (stack.length && stack[stack.length - 1].depth > item.depth) stack.pop();
    let top = stack[stack.length - 1];
    if (top && top.depth === item.depth && top.list.tagName !== tag) {
      stack.pop();
      top = stack[stack.length - 1];
    }
    if (!top || top.depth < item.depth) {
      const list = document.createElement(tag);
      if (tag === 'OL' && item.number !== 1) list.setAttribute('start', item.number);
      const parentItem = top && top.list.lastElementChild;
      if (parentItem) parentItem.append(list);
      else root.append(list);
      stack.push({ depth: item.depth, list });
      top = stack[stack.length - 1];
    }
    const li = document.createElement('li');
    const p = document.createElement('p');
    p.append(inlineNodes(item.text, true));
    li.append(p);
    top.list.append(li);
  });
  return root;
}

function flowBlockDom(block) {
  const kind = block.kind;
  if (kind === 'heading') {
    const match = block.lines[0].trim().match(FLOW_HEADING);
    const found = FLOW_STYLED_END.test(match[2]) ? null : match[2].match(FLOW_ATTRS);
    const text = found ? match[2].slice(0, found.index).trimEnd() : match[2];
    const tail = found ? found[0].trim() : '';
    const el = document.createElement(`h${Math.min(3, match[1].length)}`);
    el.dataset.tail = tail;
    el.append(inlineNodes(text, true));
    return el;
  }
  if (kind === 'para') {
    const p = document.createElement('p');
    p.append(inlineNodes(flowJoin(block.words), true));
    if (block.hush.length) p.dataset.hush = block.hush.join('\n');
    return p;
  }
  if (kind === 'text') {
    const parsed = flowTextOptions(block.lines);
    if (parsed) {
      const p = document.createElement('p');
      p.dataset.opts = JSON.stringify(parsed.opts);
      p.append(inlineNodes(parsed.text, true));
      return p;
    }
  }
  const callout = flowCalloutParts(block);
  if (callout) {
    const box = document.createElement('div');
    box.className = 'fcall';
    box.dataset.kind = callout.kind;
    box.dataset.args = callout.args;
    box.dataset.head = callout.head;
    callout.parts.forEach((part) => {
      if (part.list) {
        box.append(flowListDom(part.items));
        return;
      }
      const p = document.createElement('p');
      p.append(inlineNodes(part.text, true));
      box.append(p);
    });
    return box;
  }
  if (kind === 'list') return flowListDom(flowItems(block.lines));
  if (kind === 'quote') {
    const quote = document.createElement('blockquote');
    const paragraphs = [];
    let current = [];
    block.lines.forEach((line) => {
      const piece = line.trim().slice(1).trim();
      if (piece) current.push(piece);
      else if (current.length) {
        paragraphs.push(flowJoin(current));
        current = [];
      }
    });
    if (current.length) paragraphs.push(flowJoin(current));
    (paragraphs.length ? paragraphs : ['']).forEach((text) => {
      const p = document.createElement('p');
      p.append(inlineNodes(text, true));
      quote.append(p);
    });
    return quote;
  }
  const el = document.createElement('div');
  el.setAttribute('data-fb', '');
  el.dataset.kind = kind;
  el.dataset.src = flowSource(block);
  return el;
}

function flowDocDom(blocks) {
  const box = document.createElement('div');
  blocks.forEach((block) => box.append(flowBlockDom(block)));
  if (!box.childNodes.length) box.append(document.createElement('p'));
  return box;
}

function flowDocFrom(blocks) {
  const schema = FLOW.editor.schema;
  const doc = TT.DOMParser.fromSchema(schema).parse(flowDocDom(blocks), { preserveWhitespace: true });
  flowWrite(doc, blocks);
  return doc;
}

const FLOW_WRITTEN = new WeakMap();

function flowParts(block) {
  if (block.kind !== 'list') return [{ lines: block.lines, gap: block.gap }];
  const parts = [];
  let ordered = null;
  let deep = 0;
  const items = flowItems(block.lines);
  let at = -1;
  block.lines.forEach((line) => {
    if (FLOW_ITEM.test(flowTabs(line))) {
      at += 1;
      deep = items[at].depth;
      if (deep === 0 && items[at].ordered !== ordered) {
        ordered = items[at].ordered;
        parts.push({ lines: [], gap: [] });
      }
    }
    parts[parts.length - 1].lines.push(line);
  });
  parts[parts.length - 1].gap = block.gap;
  return parts;
}

function flowWrite(doc, blocks) {
  const parts = blocks.flatMap(flowParts);
  if (!parts.length || parts.length !== doc.childCount) return;
  if (blocks.whole) {
    parts[0].lead = blocks.lead;
    parts[parts.length - 1].tail = blocks.tail;
  }
  parts.forEach((part) => {
    part.seat = {};
  });
  parts.forEach((part, index) => {
    part.next = index + 1 < parts.length ? parts[index + 1].seat : null;
    FLOW_WRITTEN.set(doc.child(index), part);
  });
}

function flowWriteOver(was, now) {
  if (was.length !== now.length) return;
  was.forEach((node, index) => {
    if (node !== now[index] && FLOW_WRITTEN.has(node)) FLOW_WRITTEN.set(now[index], FLOW_WRITTEN.get(node));
  });
}

function flowWriteBack(doc, undone = false) {
  const was = FLOW.doc;
  FLOW.doc = doc;
  if (!was || was === doc) return;
  const most = Math.min(was.childCount, doc.childCount);
  let head = 0;
  while (head < most && was.child(head) === doc.child(head)) head += 1;
  let tail = 0;
  while (tail < most - head && was.child(was.childCount - 1 - tail) === doc.child(doc.childCount - 1 - tail)) tail += 1;
  const span = (from) => flowChildren(from).slice(head, from.childCount - tail).map((node) => ({ own: flowOwnLines(node).join('\n'), part: FLOW_WRITTEN.get(node) }));
  const gone = span(was);
  const came = span(doc);
  gone.forEach(({ own, part }) => {
    if (part && part.lines && own) FLOW.gone.set(own, [...(FLOW.gone.get(own) || []).filter((item) => item.seat !== part.seat), part]);
  });
  const back = flowMoveBack(was, doc, undone);
  came.forEach(({ own }, at) => {
    const node = doc.child(head + at);
    if (FLOW_WRITTEN.has(node)) return;
    const seat = was.childCount === doc.childCount && gone[at].part;
    const part = back ? FLOW_WRITTEN.get(back.child(head + at)) : seat && ((FLOW.gone.get(own) || []).find((item) => item.seat === seat.seat) || { ...seat, lines: null });
    if (part) FLOW_WRITTEN.set(node, part);
  });
}

function flowMoveBack(was, doc, undone) {
  const grew = was.childCount !== doc.childCount;
  if (!undone) {
    if (grew) FLOW.moves = [...FLOW.moves.slice(-199), was];
    return null;
  }
  const lines = (node) => flowOwnLines(node).join('\n');
  const at = FLOW.moves.findLastIndex((old) => old.childCount === doc.childCount && flowChildren(old).every((node, index) => node === doc.child(index) || lines(node) === lines(doc.child(index))));
  if (at < 0) {
    if (grew) FLOW.moves = [];
    return null;
  }
  const old = FLOW.moves[at];
  FLOW.moves = FLOW.moves.slice(0, at);
  return old;
}

function flowChildren(doc, live = false) {
  const out = [];
  doc.forEach((node) => {
    if (!live || flowNodeLines(node).length) out.push(node);
  });
  return out;
}

function flowInlineMd(node) {
  const box = document.createElement('div');
  box.append(TT.DOMSerializer.fromSchema(FLOW.editor.schema).serializeFragment(node.content));
  return bodyMd(box, true).replace(/\\\\$/, '[\\\\]{}');
}

function flowGuard(text) {
  const md = text.trimStart();
  if (/^(#{1,6}\s|[-*+]\s|\p{Nd}+[.)](\s|$)|>|\||:::|```|%%|\/\/(\s|$)|!\[|---$|\[\^[\p{L}\p{N}_-]+\]:|Table:\s)/u.test(md)) return `${text.slice(0, text.length - md.length)}\\${md}`;
  return text;
}

function flowOneLine(md) {
  return md.replace(/\\\\\n/g, ' ').replace(/\n/g, ' ');
}

function flowInOrder(items) {
  const out = [];
  items.forEach((item) => {
    let part = [];
    item.forEach((child) => {
      if (child.type.name === 'paragraph' && part.length && part[part.length - 1].type.name !== 'paragraph') {
        out.push(item.copy(TT.Fragment.from(part)));
        part = [];
      }
      part.push(child);
    });
    out.push(part.length === item.childCount ? item : item.copy(TT.Fragment.from(part)));
  });
  return out;
}

function flowListLines(list, depth, out, flat = false) {
  const ordered = list.type.name === 'orderedList';
  let number = ordered ? list.attrs.start ?? 1 : 1;
  flowInOrder(list.content).forEach((item) => {
    const marker = ordered ? `${number}.` : '-';
    number += 1;
    const texts = [];
    const nested = [];
    item.forEach((child) => {
      if (child.type.name === 'paragraph') texts.push(flowInlineMd(child));
      else if (child.type.name === 'bulletList' || child.type.name === 'orderedList') nested.push(child);
    });
    const indent = '   '.repeat(depth);
    const [first, ...more] = flowLines(flat ? flowOneLine(texts.join(' ')).trim() : texts.filter((text) => text.trim()).join('\\\\\n'));
    out.push(`${indent}${marker} ${first.trim()}`, ...more.map((line) => `${indent}  ${flowGuard(line.trim()).replace(/^(\d+[.)]|[-*+])$/, '\\$1')}`));
    nested.forEach((child) => flowListLines(child, depth + 1, out, flat));
  });
  return out;
}

const FLOW_LINES = new WeakMap();

function flowBareLines(node) {
  if (node.attrs.src !== undefined) return flowLines(String(node.attrs.src));
  const text = node.textBetween(0, node.content.size, '\n\n', (leaf) => leaf.attrs.src || '\n');
  return text.trim() ? flowLines(text).map(flowGuard) : [];
}

function flowOwnLines(node) {
  let lines = FLOW_LINES.get(node);
  if (!lines) {
    try {
      lines = flowNodeLinesFresh(node);
    } catch (error) {
      reportError(error);
      lines = flowBareLines(node);
    }
    FLOW_LINES.set(node, lines);
  }
  return lines;
}

function flowNodeLines(node) {
  const part = FLOW_WRITTEN.get(node);
  return ((part && part.lines) || flowOwnLines(node)).slice();
}

function flowEndLine(node, lines) {
  if (node.type.name !== 'figureBlock') return [];
  const first = lines[0].trim();
  const end = lines.length > 1 ? lines[lines.length - 1].trim() : '';
  const fence = first.match(FENCE_LINE);
  if (fence) return end.startsWith(fence[1]) ? [] : [fence[1]];
  const found = first.match(FLOW_DIRECTIVE);
  return !found || FLOW_NO_BODY.has(found[1].toLowerCase()) || end === ':::' ? [] : [':::'];
}

function flowNodeLinesFresh(node) {
  const name = node.type.name;
  if (name === 'paragraph') {
    const md = flowInlineMd(node);
    const opts = node.attrs.opts;
    const hush = node.attrs.hush ? node.attrs.hush.split('\n') : [];
    if (opts && opts.length) return md.trim() ? [...hush, ':::text', ...opts, '---', ...flowLines(md).map(flowGuard), ':::'] : hush;
    if (!md.trim()) return hush;
    return [...hush, ...flowLines(md).map(flowGuard)];
  }
  if (name === 'heading') {
    let md = flowOneLine(flowInlineMd(node)).trim();
    if (!md) return [];
    if (!node.attrs.tail && FLOW_ATTRS.test(md) && !FLOW_STYLED_END.test(md)) md = md.replace(/\{([^{}]*)\}$/, '\\{$1}');
    if (node.attrs.level > 1 && !node.attrs.tail) md = md.replace(/(\s)(#+)$/, '$1\\$2');
    return [`${'#'.repeat(node.attrs.level)} ${md}${node.attrs.tail ? ` ${node.attrs.tail}` : ''}`];
  }
  if (name === 'bulletList' || name === 'orderedList') return flowListLines(node, 0, []);
  if (name === 'blockquote') {
    const out = [];
    node.forEach((child) => {
      const md = flowInlineMd(child).trim();
      if (!md) return;
      if (out.length) out.push('>');
      out.push(...flowLines(md).map((line) => `> ${line}`));
    });
    return out;
  }
  if (name === 'callout') {
    const out = [`:::${node.attrs.kind}${node.attrs.args ? ` ${node.attrs.args}` : ''}`, ...(node.attrs.head ? node.attrs.head.split('\n') : [])];
    let first = true;
    node.forEach((child) => {
      const list = child.type.name === 'bulletList' || child.type.name === 'orderedList';
      const piece = list ? flowListLines(child, 0, [], node.attrs.kind === 'steps').filter((item) => !/^\s*(?:\d+[.)]|[-*+])\s*$/.test(item)) : flowLines(flowInlineMd(child)).map(flowGuard);
      if (!piece.join('').trim()) return;
      if (!first) out.push('');
      first = false;
      out.push(...piece);
    });
    out.push(':::');
    return out;
  }
  if (name === 'figureBlock') return flowLines(node.attrs.src);
  return [];
}

function flowCalloutPlain(args) {
  return inlinePlain(String(args || '').replace(/\{[^{}]*\}\s*$/, ''));
}

const FlowCallout = () => TT.Node.create({
  name: 'callout',
  group: 'block',
  content: '(paragraph|bulletList|orderedList)+',
  defining: true,
  addAttributes() {
    return { kind: { default: 'box' }, args: { default: '' }, head: { default: '' }, uid: { default: null, rendered: false } };
  },
  parseHTML() {
    return [{ tag: 'div.fcall', getAttrs: (el) => ({ kind: el.dataset.kind || 'box', args: el.dataset.args || '', head: el.dataset.head || '', uid: flowNextUid() }) }];
  },
  renderHTML({ node }) {
    const kind = node.attrs.kind;
    const title = flowCalloutPlain(node.attrs.args);
    const word = FLOW_CALLOUTS[kind] || '';
    const adm = ['tip', 'warning', 'info', 'important'].includes(kind);
    const attrs = { class: `fcall fcall-${kind}`, 'data-kind': kind, 'data-args': node.attrs.args, 'data-head': node.attrs.head };
    if (adm) attrs['data-label'] = title || word;
    else if (word) attrs.style = `--ttl:"${title ? ` (${title.replace(/"/g, "'")})` : ''}"`;
    return ['div', attrs, 0];
  },
  addNodeView() {
    return ({ node, getPos }) => calloutView(node, getPos);
  },
});

function flowHeaderHold(text, held = FLOW.header.length) {
  if (held) {
    if (flowHeaderCut(text) === held - 1) return 0;
    text.splice(held, 0, '---');
    return 1;
  }
  const quiet = tabsFrom(text, -1).filter((tab) => !tab.print);
  const read = quiet.length ? text.map((line, at) => (quiet.some((tab) => at >= tab.from && at < tab.to) ? '' : line)) : text;
  new Set([text, read]).forEach((lines) => {
    if (flowHeaderCut(lines) < 0) return;
    const first = flowHeaderFirst(lines);
    text[first] = `[]{}${text[first].replace(/^\[\]\{\}/, '')}`;
  });
  return 0;
}

function flowSerialize() {
  const doc = FLOW.editor.state.doc;
  const live = [];
  doc.forEach((node, offset, index) => {
    const lines = flowNodeLines(node);
    live.push(lines.length ? { node, lines, part: FLOW_WRITTEN.get(node), index, offset } : null);
  });
  const shown = live.filter(Boolean);
  const first = shown[0] && shown[0].part;
  const last = shown.length ? shown[shown.length - 1].part : null;
  const text = [...FLOW.before, ...((first && first.lead) || (FLOW.before.length ? [''] : []))];
  shown.forEach((item, at) => {
    item.start = text.length + 1;
    text.push(...item.lines);
    const next = shown[at + 1];
    if (!next) return;
    const beside = item.part && next.part && item.part.next && item.part.next === next.part.seat;
    const written = beside && item.part.lines && next.part.lines;
    if (!written) text.push(...flowEndLine(item.node, item.lines));
    item.end = text.length;
    text.push(...(written || (beside && item.part.gap.length) ? item.part.gap : ['']));
  });
  if (shown.length) shown[shown.length - 1].end = text.length;
  text.push(...((last && last.tail) || ['']), ...FLOW.after);
  const grown = flowHeaderHold(text);
  const map = live.map((item) => item && { start: item.start + grown, end: item.end + grown, kind: item.node.type.name === 'figureBlock' ? item.node.attrs.kind : item.node.type.name, uid: item.node.attrs.uid, index: item.index, offset: item.offset });
  const source = text.join('\n');
  return { source: source.endsWith('\n') ? source : `${source}\n`, map };
}

function flowTry(work, other) {
  try {
    return work();
  } catch (error) {
    reportError(error);
    return other;
  }
}

function flowSerializeBare() {
  const { doc } = FLOW.editor.state;
  Object.assign(FLOW, { doc, gone: new Map(), moves: [] });
  const text = [...FLOW.before];
  const map = [];
  doc.forEach((node, offset, index) => {
    FLOW_WRITTEN.delete(node);
    const lines = flowOwnLines(node);
    map.push(null);
    if (!lines.length) return;
    if (text.length) text.push('');
    const start = text.length + 1;
    text.push(...lines, ...flowTry(() => flowEndLine(node, lines), []));
    map[index] = { start, end: text.length, kind: node.type.name === 'figureBlock' ? node.attrs.kind : node.type.name, uid: node.attrs.uid, index, offset };
  });
  if (FLOW.after.length) text.push('', ...FLOW.after);
  const grown = flowTry(() => flowHeaderHold(text), 0);
  map.forEach((item) => item && Object.assign(item, { start: item.start + grown, end: item.end + grown }));
  return { source: `${text.join('\n').trimEnd()}\n`, map };
}

function flowMade() {
  return flowTry(flowSerialize, null) || flowSerializeBare();
}

function flowBlockNodes(block) {
  if (block.kind !== 'list') return 1;
  let count = 0;
  let last = null;
  flowItems(block.lines).forEach((item) => {
    if (item.depth !== 0) return;
    if (last === null || last !== item.ordered) count += 1;
    last = item.ordered;
  });
  return Math.max(1, count);
}

function flowAlignedMap(source) {
  const made = flowMade();
  if (made.source.trimEnd() === source.trimEnd()) return made.map;
  const { blocks } = flowSplit(source);
  const doc = FLOW.editor.state.doc;
  const nodes = [];
  doc.forEach((node, offset, index) => nodes.push({ node, offset, index, live: flowNodeLines(node).length > 0 }));
  const counts = blocks.map(flowBlockNodes);
  if (counts.reduce((sum, value) => sum + value, 0) !== nodes.filter((item) => item.live).length) return made.map;
  const map = [];
  let k = 0;
  let used = 0;
  nodes.forEach(({ node, offset, index, live }) => {
    if (!live) {
      map.push(null);
      return;
    }
    const block = blocks[k];
    map.push({ start: block.start, end: block.end, kind: node.type.name === 'figureBlock' ? node.attrs.kind : node.type.name, uid: node.attrs.uid, index, offset });
    used += 1;
    if (used >= counts[k]) {
      k += 1;
      used = 0;
    }
  });
  return map;
}

function flowRangeFor(entry) {
  return { id: `f${entry.start}`, start: entry.start, end: entry.end, kind: entry.kind, uid: entry.uid };
}

function flowCommit(undone = false) {
  if (FLOW.pulling) return;
  if (FLOW.loadedPath !== undefined && FLOW.loadedPath !== S.path) return;
  flowTry(() => flowWriteBack(FLOW.editor.state.doc, undone));
  const { source, map } = flowMade();
  FLOW.map = map;
  if (S.panel && S.panel.range && S.panel.range.uid) {
    const entry = map.find((item) => item && item.uid === S.panel.range.uid);
    if (entry) Object.assign(S.panel.range, { start: entry.start, end: entry.end });
    else flowTry(closePanel);
  }
  if (source === S.source) return flowRefitSoon();
  S.source = source;
  FLOW.lastSource = source;
  schedule(drawPause());
  const now = tabsCounters();
  if (!FLOW.counted || Object.keys(now).some((key) => now[key] !== FLOW.counted[key])) flowRenumber();
}

function flowRefitSoon() {
  clearTimeout(FLOW.refitting);
  const scroll = $('#scroll');
  const leave = () => (FLOW.strayed = true);
  FLOW.strayed = false;
  scroll.removeEventListener('wheel', FLOW.straying);
  FLOW.straying = leave;
  scroll.addEventListener('wheel', leave, { once: true, passive: true });
  FLOW.refitting = setTimeout(() => {
    scroll.removeEventListener('wheel', leave);
    if (!FLOW.on || FLOW.rectsSource !== S.source) return;
    const reading = flowReading();
    flowMarkers();
    if (reading) flowReadBack(reading);
    if (reading && !FLOW.strayed && reading.pos === FLOW.editor.state.selection.from) flowSpillFollow();
  }, 800);
}

function flowNextUid() {
  FLOW.uid += 1;
  return `b${FLOW.uid}`;
}

function flowRepair() {
  flowPrintAll();
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.setMeta(FLOW_HYPH_KEY, 'all').setMeta('addToHistory', false));
  flowSpellRefresh();
}

function flowAside(work) {
  const was = FLOW.pulling;
  FLOW.pulling = true;
  try {
    return work();
  } finally {
    FLOW.pulling = was;
  }
}

function flowLoad(kept = null) {
  const { header, before, after, blocks } = flowSplit(S.source);
  FLOW.header = header;
  FLOW.before = before;
  FLOW.after = after;
  const doc = flowPrintDoc(flowDocFrom(blocks));
  FLOW.cameBack = Boolean(kept) && tabsDocText(kept.doc) === tabsDocText(doc);
  FLOW.spellLater = true;
  let fresh;
  try {
    fresh = FLOW.cameBack ? kept : FLOW.editor.state.constructor.create({ doc, plugins: FLOW.editor.state.plugins });
  } finally {
    FLOW.spellLater = false;
  }
  flowAside(() => {
    FLOW.editor.view.updateState(fresh);
    flowHoldsDrop();
    if (FLOW.cameBack) flowRepair();
  });
  FLOW.spillRange = null;
  FLOW.fitHeld = null;
  FLOW.pageSign = null;
  FLOW.moved = null;
  FLOW.pin = null;
  FLOW.gone = new Map();
  FLOW.moves = [];
  FLOW.map = flowAlignedMap(S.source);
  FLOW.lastSource = S.source;
  FLOW.loadedPath = S.path;
  FLOW.doc = FLOW.editor.state.doc;
  if (typeof flowCiteDots === 'function') flowCiteDots();
  flowRenumber();
  flowStyle();
}

function flowWeave(nodes, fresh) {
  const { state, view } = FLOW.editor;
  const key = (node) => `${node.type.name}\n${flowNodeLines(node).join('\n')}`;
  const ends = (item) => (item ? item.offset + item.node.nodeSize : 0);
  const hunks = [];
  let old = 0;
  let next = 0;
  let open = null;
  histMyers(nodes.map((item) => key(item.node)), fresh.map(key), 400).forEach((op) => {
    if (op.t === '=') open = null;
    else if (!open) hunks.push((open = { old, next, cut: 0, put: 0 }));
    if (op.t !== '+') old += 1;
    if (op.t !== '-') next += 1;
    if (op.t === '-') open.cut += 1;
    if (op.t === '+') open.put += 1;
  });
  const tr = state.tr.setMeta('addToHistory', false);
  hunks.reverse().forEach((hunk) => {
    hunk.from = hunk.cut ? nodes[hunk.old].offset : ends(nodes[hunk.old - 1]);
    hunk.to = hunk.cut ? ends(nodes[hunk.old + hunk.cut - 1]) : hunk.from;
    tr.replaceWith(hunk.from, hunk.to, fresh.slice(hunk.next, hunk.next + hunk.put));
  });
  const follow = (pos) => {
    const hunk = hunks.find((item) => pos > item.from && pos < item.to);
    if (!hunk || !hunk.put) return tr.mapping.map(pos, -1);
    const at = nodes.slice(hunk.old, hunk.old + hunk.cut).filter((item) => item.offset <= pos).length - 1;
    const row = Math.max(0, Math.min(at, hunk.put - 1));
    const start = fresh.slice(hunk.next, hunk.next + row).reduce((sum, node) => sum + node.nodeSize, tr.mapping.map(hunk.from, -1));
    return start + Math.max(1, Math.min(pos - nodes[hunk.old + Math.max(0, at)].offset, fresh[hunk.next + row].nodeSize - 1));
  };
  const { selection } = state;
  if (selection.empty && hunks.some((hunk) => selection.from > hunk.from && selection.from < hunk.to)) tr.setSelection(TT.TextSelection.near(tr.doc.resolve(Math.min(follow(selection.from), tr.doc.content.size))));
  if (FLOW.keep) FLOW.keep = { from: follow(FLOW.keep.from), to: follow(FLOW.keep.to) };
  if (tr.docChanged) view.dispatch(tr.setMeta(FLOW_FOLLOW, follow));
  return follow;
}

function flowPullOne() {
  const uid = S.panel && S.panel.range && S.panel.range.uid;
  const entry = uid && FLOW.map ? FLOW.map.find((item) => item && item.uid === uid) : null;
  const node = entry && entry.offset < FLOW.editor.state.doc.content.size ? FLOW.editor.state.doc.nodeAt(entry.offset) : null;
  if (!node || node.type.name !== 'figureBlock' || node.attrs.uid !== uid || !(FLOW_WRITTEN.get(node) || {}).seat) return false;
  const was = FLOW.lastSource.split('\n');
  const now = S.source.split('\n');
  const from = entry.start - 1;
  const to = entry.end + now.length - was.length;
  const lines = now.slice(from, Math.max(from, to));
  if (lines.length < 2 || !FLOW_DIRECTIVE.test(lines[0].trim()) || lines[lines.length - 1].trim() !== ':::') return false;
  if (was.slice(0, from).join('\n') !== now.slice(0, from).join('\n') || was.slice(entry.end).join('\n') !== now.slice(to).join('\n')) return false;
  const blocks = flowBlocks(lines, from);
  if (blocks.length !== 1 || blocks[0].lines.length !== lines.length) return false;
  const made = flowDocFrom(blocks);
  if (made.childCount !== 1 || made.firstChild.type.name !== 'figureBlock') return false;
  const { src, kind } = made.firstChild.attrs;
  if (src !== node.attrs.src || kind !== node.attrs.kind) flowAside(() => FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(entry.offset, null, { ...node.attrs, src, kind })));
  FLOW_WRITTEN.set(FLOW.editor.state.doc.nodeAt(entry.offset), { ...FLOW_WRITTEN.get(node), lines });
  const { source, map } = flowSerialize();
  if (source.trimEnd() !== S.source.trimEnd()) return false;
  Object.assign(FLOW, { doc: FLOW.editor.state.doc, map, lastSource: S.source });
  flowRenumber();
  return true;
}

function flowPull(outside = false) {
  if (!FLOW.editor || S.source === FLOW.lastSource) return;
  try {
    return flowPullNow(outside);
  } catch (error) {
    FLOW.pulling = false;
    reportError(error);
    const at = FLOW.editor.state.selection.from;
    flowLoad();
    FLOW.editor.commands.setTextSelection(Math.min(at, Math.max(1, FLOW.editor.state.doc.content.size - 1)));
  }
}

function flowPullNow(outside) {
  if (!outside && flowPullOne()) return;
  FLOW.moves = [];
  const { header, before, after, blocks } = flowSplit(S.source);
  FLOW.header = header;
  FLOW.before = before;
  FLOW.after = after;
  const doc = FLOW.editor.state.doc;
  const nodes = [];
  doc.forEach((node, offset) => {
    if (flowNodeLines(node).length) nodes.push({ node, offset });
  });
  const fresh = flowDocFrom(blocks);
  const freshNodes = [];
  fresh.forEach((node) => freshNodes.push(node));
  FLOW.pulling = true;
  let follow = null;
  if (outside && nodes.length && freshNodes.length) follow = flowWeave(nodes, freshNodes);
  else if (nodes.length === freshNodes.length) {
    let tr = FLOW.editor.state.tr;
    const replaced = [];
    for (let i = nodes.length - 1; i >= 0; i -= 1) {
      const { node, offset } = nodes[i];
      const next = freshNodes[i];
      if (node.type.name === 'figureBlock' && next.type.name === 'figureBlock') {
        if (node.attrs.src !== next.attrs.src || node.attrs.kind !== next.attrs.kind) tr = tr.setNodeMarkup(offset, null, { ...node.attrs, src: next.attrs.src, kind: next.attrs.kind });
      } else if (!node.eq(next) && flowNodeLines(node).join('\n') !== flowNodeLines(next).join('\n')) {
        tr = tr.replaceWith(offset, offset + node.nodeSize, next);
        replaced.push({ offset, size: node.nodeSize, next });
      }
    }
    if (tr.docChanged) {
      const remap = (pos) => {
        const hit = replaced.find((item) => pos > item.offset && pos < item.offset + item.size);
        if (!hit) return tr.mapping.map(pos, -1);
        return tr.mapping.map(hit.offset, -1) + Math.min(pos - hit.offset, hit.next.nodeSize - 1);
      };
      if (FLOW.keep) FLOW.keep = { from: remap(FLOW.keep.from), to: remap(FLOW.keep.to) };
      const sel = FLOW.editor.state.selection;
      const caret = sel.empty && replaced.some((item) => sel.from > item.offset && sel.from < item.offset + item.size) ? remap(sel.from) : null;
      if (caret !== null) tr = tr.setSelection(TT.TextSelection.create(tr.doc, Math.max(1, Math.min(caret, tr.doc.content.size - 1))));
      FLOW.editor.view.dispatch(tr.setMeta(FLOW_FOLLOW, remap));
    }
  } else {
    const same = (node, next) => {
      if (node.type !== next.type) return false;
      if (node.type.name === 'figureBlock') return node.attrs.src === next.attrs.src && node.attrs.kind === next.attrs.kind;
      return node.eq(next) || flowNodeLines(node).join('\n') === flowNodeLines(next).join('\n');
    };
    const most = Math.min(nodes.length, freshNodes.length);
    let head = 0;
    while (head < most && same(nodes[head].node, freshNodes[head])) head += 1;
    let tail = 0;
    while (tail < most - head && same(nodes[nodes.length - 1 - tail].node, freshNodes[freshNodes.length - 1 - tail])) tail += 1;
    const ends = (item) => (item ? item.offset + item.node.nodeSize : 0);
    const cut = nodes.slice(head, nodes.length - tail);
    const from = cut.length ? cut[0].offset : ends(nodes[head - 1]);
    const to = cut.length ? ends(cut[cut.length - 1]) : from;
    const put = freshNodes.slice(head, freshNodes.length - tail);
    if (nodes.length && (head || tail) && (put.length || doc.childCount > cut.length)) {
      const tr = FLOW.editor.state.tr.replaceWith(from, to, put);
      if (FLOW.keep) FLOW.keep = { from: tr.mapping.map(FLOW.keep.from, -1), to: tr.mapping.map(FLOW.keep.to, -1) };
      FLOW.editor.view.dispatch(tr);
    } else {
      const keep = FLOW.editor.state.selection.from;
      FLOW.editor.commands.setContent(fresh.toJSON(), { emitUpdate: false });
      const size = FLOW.editor.state.doc.content.size;
      FLOW.editor.commands.setTextSelection(Math.min(keep, Math.max(1, size - 1)));
      if (FLOW.keep) FLOW.keep = { from: FLOW.editor.state.selection.from, to: FLOW.editor.state.selection.to };
    }
  }
  FLOW.pulling = false;
  flowWriteOver(freshNodes, flowChildren(FLOW.editor.state.doc, true));
  if (typeof flowPrintAll === 'function') flowPrintAll();
  FLOW.doc = FLOW.editor.state.doc;
  FLOW.map = flowAlignedMap(S.source);
  FLOW.lastSource = S.source;
  flowRenumber();
  return follow;
}
