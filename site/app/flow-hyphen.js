const FLOW_HYPH_KEY = new TT.PluginKey('flowHyphen');
const FLOW_HYPH_PATTERNS = { en: 'en-us', 'en-us': 'en-us', 'en-gb': 'en-gb', 'en-au': 'en-gb', 'en-nz': 'en-gb', 'en-ie': 'en-gb', 'en-in': 'en-gb', de: 'de-1996', 'de-ch': 'de-ch-1901', el: 'el-monoton', no: 'nb', mn: 'mn-cyrl', sr: 'sr-cyrl', fil: null };
const FLOW_HYPH_LOOSE = /\S+/gu;
const FLOW_HYPH_WORD = /(?<![\p{L}\p{M}&#\\])\p{Ll}[\p{L}\p{M}]{5,}(?![\p{L}\p{M};])/gu;
const FLOW_HYPH_SKIP = /[/@:\d_\\&<>]|www\.|@@/i;
const FLOW_HYPH_RANGE = /(?<![\w.,/\-\u2212\u2013@#&:$\\])(\d{1,6})-(\d{1,6})(?![\w\-/:$]|[.,]\d)/g;
const FLOW_HYPH_RIGID = new Set(['sup', 'sub', 'nohy', 'nw', 'nowrap', 'url', 'kbd', 'small', 'smallcaps']);
const FLOW_TEX_NUMBER = /(?<![\w.#&\\-])\d+(?:\.\d+)?(?=(?:st|nd|rd|th)\b|\W|$)/g;
const FLOW_HYPH = { name: undefined, split: null, digits: false, loads: new Map(), seen: new Map() };

function flowHyphName() {
  const set = S.settings || {};
  const wanted = (typeof headerValue === 'function' && headerValue('hyphenation')) || set.hyphenation || 'no';
  if (!['yes', 'on', 'true', '1'].includes(String(wanted).trim().toLowerCase())) return null;
  const code = flowLang(set.language);
  if (code in FLOW_HYPH_PATTERNS) return FLOW_HYPH_PATTERNS[code];
  const base = code.split('-')[0];
  return base in FLOW_HYPH_PATTERNS ? FLOW_HYPH_PATTERNS[base] : base;
}

function flowHyphScript(src) {
  return new Promise((resolve, reject) => {
    const tag = document.createElement('script');
    tag.src = src;
    tag.onload = resolve;
    tag.onerror = reject;
    document.head.append(tag);
  });
}

function flowHyphLoad(name) {
  if (!FLOW_HYPH.loads.has(name)) {
    const global = `hyphenationPatterns${name.split('-').map((part) => part[0].toUpperCase() + part.slice(1)).join('')}`;
    const ready = (typeof createHyphenator === 'function' ? Promise.resolve() : flowHyphScript('/Manicule/app/vendor/hyphen/hyphen.js'))
      .then(() => window[global] || flowHyphScript(`/Manicule/app/vendor/hyphen/patterns/${name}.js`))
      .then(() => (window[global] ? createHyphenator(window[global]) : null))
      .catch(() => null);
    FLOW_HYPH.loads.set(name, ready);
  }
  return FLOW_HYPH.loads.get(name);
}

function flowHyphSync() {
  const name = flowHyphName();
  const digits = headerValue('numbers').trim().toLowerCase() === 'latex';
  const turned = digits !== FLOW_HYPH.digits;
  FLOW_HYPH.digits = digits;
  FLOW.root.classList.toggle('tex-digits', digits);
  if (name === FLOW_HYPH.name) {
    if (turned && FLOW.editor) FLOW.editor.view.dispatch(FLOW.editor.state.tr.setMeta(FLOW_HYPH_KEY, 'all').setMeta('addToHistory', false));
    return;
  }
  FLOW_HYPH.name = name;
  FLOW_HYPH.split = null;
  FLOW_HYPH.seen = new Map();
  const apply = () => {
    if (FLOW.editor && FLOW_HYPH.name === name) FLOW.editor.view.dispatch(FLOW.editor.state.tr.setMeta(FLOW_HYPH_KEY, 'all').setMeta('addToHistory', false));
  };
  if (!name) return apply();
  flowHyphLoad(name).then((hyphenate) => {
    if (FLOW_HYPH.name !== name) return;
    FLOW_HYPH.split = hyphenate;
    apply();
  });
}

function flowHyphPoints(word) {
  if (!FLOW_HYPH.seen.has(word)) {
    let parts = [word];
    try {
      parts = FLOW_HYPH.split(word, { hyphenChar: '|', minWordLength: 6 }).split('|');
    } catch (error) {
      parts = [word];
    }
    const points = [];
    let used = 0;
    parts.forEach((part, i) => {
      used += part.length;
      if (i < parts.length - 1 && used >= 2 && word.length - used >= 3) points.push(used);
    });
    FLOW_HYPH.seen.set(word, points);
  }
  return FLOW_HYPH.seen.get(word);
}

function flowHyphRigid(node) {
  return node.marks.some((mark) => mark.type.name === 'code' || (mark.type.name === 'fmt' && attrList(mark.attrs.attrs).some((item) => FLOW_HYPH_RIGID.has(item.flag))));
}

function flowUrlSpots(text) {
  if (!text.includes('://')) return [];
  return [...text.matchAll(FLOW_PRINT_URL)].map((url) => [url.index, url.index + url[0].replace(/[.,;:)\]!?'"\u2019\u201d]+$/, '').length]);
}

function flowMathTight(block, index) {
  const chip = block.child(index);
  const marks = (node) => node.marks.filter((mark) => mark.type.name !== 'printed').map((mark) => mark.type.name + JSON.stringify(mark.attrs)).join();
  const beside = (at, edge) => {
    const node = at >= 0 && at < block.childCount ? block.child(at) : null;
    return Boolean(node && node.isText && edge.test(node.text) && marks(node) === marks(chip));
  };
  return beside(index - 1, /[([]$/) || beside(index + 1, /^[.,;:!?)\]]/);
}

function flowHyphBlock(block, start, out, soft) {
  block.forEach((child, offset, index) => {
    if (child.type.name === 'chip' && child.attrs.kind === 'math' && flowMathTight(block, index)) out.push(TT.Decoration.node(start + 1 + offset, start + 2 + offset, { class: 'nw' }));
    if (!child.isText || child.marks.some((mark) => mark.type.name === 'code')) return;
    const base = start + 1 + offset;
    const held = flowUrlSpots(child.text);
    if (!child.marks.some((mark) => mark.type.name === 'rlink')) held.forEach(([from, to]) => out.push(TT.Decoration.inline(base + from, base + to, { class: 'web-url' })));
    if (FLOW_HYPH.digits) {
      for (const number of child.text.matchAll(FLOW_TEX_NUMBER)) {
        if (!held.some(([from, to]) => number.index >= from && number.index < to)) out.push(TT.Decoration.inline(base + number.index, base + number.index + number[0].length, { class: 'tex-num' }));
      }
    }
    for (const range of child.text.matchAll(FLOW_HYPH_RANGE)) {
      const at = base + range.index;
      const dash = at + range[1].length;
      out.push(TT.Decoration.inline(at, at + range[0].length, { class: 'nw' }));
      out.push(TT.Decoration.inline(at, dash, { class: 'dash-after' }));
      out.push(TT.Decoration.inline(dash, dash + 1, { class: 'dash-hide' }));
    }
    if (!soft || flowHyphRigid(child)) return;
    for (const token of child.text.matchAll(FLOW_HYPH_LOOSE)) {
      if (FLOW_HYPH_SKIP.test(token[0])) continue;
      for (const word of token[0].matchAll(FLOW_HYPH_WORD)) {
        const at = base + token.index + word.index;
        let from = 0;
        flowHyphPoints(word[0]).forEach((point, i) => {
          out.push(TT.Decoration.inline(at + from, at + point, { class: 'shy', 'data-h': String(i % 2) }));
          from = point;
        });
      }
    }
  });
}

function flowHyphRange(doc, from, to, out) {
  doc.nodesBetween(from, to, (node, pos) => {
    if (node.type.name === 'figureBlock') return false;
    if (node.type.name === 'paragraph' || node.type.name === 'heading') {
      flowHyphBlock(node, pos, out, Boolean(FLOW_HYPH.split) && node.type.name === 'paragraph');
      return false;
    }
    return true;
  });
}

function flowHyphAll(doc) {
  const out = [];
  flowHyphRange(doc, 0, doc.content.size, out);
  return TT.DecorationSet.create(doc, out);
}

function flowHyphApply(tr, set) {
  if (tr.getMeta(FLOW_HYPH_KEY) === 'all') return flowHyphAll(tr.doc);
  if (!tr.docChanged) return set;
  let next = set.map(tr.mapping, tr.doc);
  const size = tr.doc.content.size;
  tr.mapping.maps.forEach((map, index) => {
    const rest = tr.mapping.slice(index + 1);
    map.forEach((oldStart, oldEnd, newStart, newEnd) => {
      const lo = Math.max(0, Math.min(rest.map(newStart, -1), size));
      const hi = Math.max(lo, Math.min(rest.map(newEnd, 1), size));
      const $lo = tr.doc.resolve(lo);
      const $hi = tr.doc.resolve(hi);
      const start = $lo.depth ? $lo.before(1) : lo;
      const end = $hi.depth ? $hi.after(1) : hi;
      next = next.remove(next.find(start, end));
      const out = [];
      flowHyphRange(tr.doc, start, end, out);
      next = next.add(tr.doc, out);
    });
  });
  return next;
}

const FlowHyphen = () => TT.Extension.create({
  name: 'flowHyphen',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      key: FLOW_HYPH_KEY,
      state: {
        init: (config, state) => flowHyphAll(state.doc),
        apply: flowHyphApply,
      },
      props: {
        decorations: (state) => FLOW_HYPH_KEY.getState(state),
      },
    })];
  },
});
