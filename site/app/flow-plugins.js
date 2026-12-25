const FLOW_FIND_KEY = new TT.PluginKey('flowFind');
const FLOW_NUM_KEY = new TT.PluginKey('flowNum');

function flowFindRx(term, caseSensitive, word = false, pattern = false) {
  if (!term) return null;
  let body = pattern ? term : term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  if (!pattern) body = body.replace(/['\u2018\u2019]/g, "['\u2018\u2019]").replace(/["\u201c\u201d]/g, '["\u201c\u201d]').replace(/(?<=\d)[-\u2013](?=\d)/g, '[-\u2013]');
  if (word) body = `(?<![\\p{L}\\p{N}_])(?:${body})(?![\\p{L}\\p{N}_])`;
  try {
    return new RegExp(body, caseSensitive ? 'gu' : 'giu');
  } catch (error) {
    return null;
  }
}

function flowFindAll(rx, text) {
  const out = [];
  if (!rx) return out;
  rx.lastIndex = 0;
  let hit = rx.exec(text);
  while (hit) {
    if (hit[0].length) out.push([hit.index, hit.index + hit[0].length, hit[0]]);
    else rx.lastIndex += 1;
    hit = rx.exec(text);
  }
  return out;
}

function flowChipFindText(node) {
  if (node.type.name !== 'chip') return '';
  const { kind, src, label } = node.attrs;
  if (kind === 'note') return src.startsWith('^[') ? src.slice(2, -1).replace(/\\\]/g, ']') : '';
  if (kind === 'cite' || kind === 'ref') return typeof flowChipLabel === 'function' ? flowChipLabel(kind, src, label) || '' : label || '';
  return '';
}

function flowFindMatches(doc, term, caseSensitive, word = false, pattern = false) {
  const out = [];
  const rx = flowFindRx(term, caseSensitive, word, pattern);
  if (!rx) return out;
  doc.descendants((node, pos) => {
    if (!node.isTextblock) return true;
    let text = '';
    const at = [];
    const chips = [];
    node.forEach((child, offset) => {
      if (child.isText) {
        for (let i = 0; i < child.text.length; i += 1) at.push(pos + 1 + offset + i);
        text += child.text;
      } else {
        at.push(pos + 1 + offset);
        text += '\ufffc';
        const inner = flowChipFindText(child);
        if (inner) chips.push([pos + 1 + offset, child.attrs.kind, inner]);
      }
    });
    const found = flowFindAll(rx, text).filter(([a, b, hit]) => !hit.includes('\ufffc')).map(([a, b]) => ({ from: at[a], to: at[b - 1] + 1 }));
    chips.forEach(([chipAt, kind, inner]) => flowFindAll(rx, inner).forEach(([a, b]) => found.push({ from: chipAt, to: chipAt + 1, chip: { kind, a, b } })));
    found.sort((x, y) => x.from - y.from || (x.chip ? x.chip.a : -1) - (y.chip ? y.chip.a : -1));
    out.push(...found);
    return false;
  });
  return out;
}

const FlowFind = () => TT.Extension.create({
  name: 'flowFind',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      key: FLOW_FIND_KEY,
      state: {
        init: () => ({ term: '', cs: false, word: false, rx: false, index: 0, matches: [], deco: TT.DecorationSet.empty }),
        apply(tr, old, _, state) {
          const meta = tr.getMeta(FLOW_FIND_KEY);
          if (!meta && !tr.docChanged) return old;
          const next = { ...old, ...(meta || {}) };
          const same = !tr.docChanged && ['term', 'cs', 'word', 'rx'].every((name) => next[name] === old[name]);
          if (!same) next.matches = flowFindMatches(state.doc, next.term, next.cs, next.word, next.rx);
          if (meta && typeof meta.from === 'number') {
            const ahead = next.matches.findIndex((match) => match.from >= meta.from);
            next.index = ahead >= 0 ? ahead : 0;
          }
          delete next.from;
          if (next.index >= next.matches.length) next.index = 0;
          const mark = (at) => {
            const match = next.matches[at];
            return (match.chip ? TT.Decoration.node : TT.Decoration.inline)(match.from, match.to, { class: `${at === next.index ? 'find-hit now' : 'find-hit'}${match.chip ? ' find-chip' : ''}` }, { at });
          };
          if (!same) next.deco = TT.DecorationSet.create(state.doc, next.matches.map((_, at) => mark(at)));
          else if (next.index !== old.index) {
            const turned = [old.index, next.index];
            next.deco = old.deco.remove(turned.flatMap((at) => old.deco.find(next.matches[at].from, next.matches[at].to, (spec) => spec.at === at))).add(state.doc, turned.map(mark));
          }
          return next;
        },
      },
      props: {
        decorations(state) {
          return FLOW_FIND_KEY.getState(state).deco;
        },
      },
    })];
  },
});

const FLOW_UNITS_KEY = new TT.PluginKey('flowUnits');
const FLOW_UNIT_RX = new RegExp(String.raw`(?<![\p{L}\p{N}_.,])\d+(?:[.,]\d+)* (?:%|°C|°F|°|K|nm|µm|μm|mm|cm|m|km|mg|g|kg|µg|μg|ms|s|min|h|mL|ml|L|dm³|cm³|m³|m²|cm²|km²|mol|mmol|M|mM|J|kJ|MJ|W|kW|MW|N|kN|Pa|kPa|atm|Hz|kHz|MHz|GHz|V|mV|mA|Ω|kΩ|dB|ppm|KB|MB|GB|TB|kB|bit|bits|bytes|px|USD|EUR|GBP)(?![\p{L}\p{N}_²³])`, 'gu');

const FLOW_POWER_RX = /(?<=[A-Za-z0-9)°])\^(-?\d+(?:\.\d+)?)(?![\w^]|\.\d)/g;

function flowUnitDecos(node, pos) {
  const out = [];
  node.forEach((child, offset) => {
    if (!child.isText || !/\d |\^/.test(child.text)) return;
    FLOW_UNIT_RX.lastIndex = 0;
    let match = FLOW_UNIT_RX.exec(child.text);
    while (match) {
      const from = pos + 1 + offset + match.index;
      out.push(TT.Decoration.inline(from, from + match[0].length, { class: 'unit-keep' }));
      match = FLOW_UNIT_RX.exec(child.text);
    }
    FLOW_POWER_RX.lastIndex = 0;
    match = FLOW_POWER_RX.exec(child.text);
    while (match) {
      const from = pos + 1 + offset + match.index;
      out.push(TT.Decoration.inline(from, from + 1, { class: 'pow-hat' }));
      out.push(TT.Decoration.inline(from + 1, from + match[0].length, { nodeName: 'sup', class: 'pow' }));
      match = FLOW_POWER_RX.exec(child.text);
    }
  });
  return out;
}

function flowUnitsAll(doc) {
  const out = [];
  doc.descendants((node, pos) => {
    if (!node.isTextblock) return true;
    out.push(...flowUnitDecos(node, pos));
    return false;
  });
  return TT.DecorationSet.create(doc, out);
}

const FlowUnits = () => TT.Extension.create({
  name: 'flowUnits',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      key: FLOW_UNITS_KEY,
      state: {
        init: (_, state) => flowUnitsAll(state.doc),
        apply(tr, old, _, state) {
          if (!tr.docChanged) return old;
          if (tr.steps.length > 6) return flowUnitsAll(state.doc);
          let set = old.map(tr.mapping, tr.doc);
          const ranges = [];
          tr.mapping.maps.forEach((map, index) => {
            map.forEach((oldStart, oldEnd, newStart, newEnd) => {
              let from = newStart;
              let to = newEnd;
              tr.mapping.maps.slice(index + 1).forEach((later) => {
                from = later.map(from, -1);
                to = later.map(to, 1);
              });
              ranges.push([from, to]);
            });
          });
          ranges.forEach(([from, to]) => {
            state.doc.nodesBetween(Math.max(0, from), Math.min(state.doc.content.size, to), (node, pos) => {
              if (!node.isTextblock) return true;
              const end = pos + node.nodeSize;
              set = set.remove(set.find(pos, end)).add(state.doc, flowUnitDecos(node, pos));
              return false;
            });
          });
          return set;
        },
      },
      props: {
        decorations(state) {
          return FLOW_UNITS_KEY.getState(state);
        },
      },
    })];
  },
});

const FLOW_PAGES_KEY = new TT.PluginKey('flowPages');

function flowPagesSpot(tr, deco) {
  const stay = tr.mapping.mapResult(deco.from, -1);
  const next = tr.mapping.mapResult(deco.from, 1);
  if (!stay.deleted && (!deco.spec.holds || next.pos === stay.pos)) return null;
  if (!next.deleted) {
    const at = tr.doc.resolve(next.pos);
    return (deco.spec.holds ? !at.depth : at.parent.inlineContent) ? next.pos : null;
  }
  const was = tr.before.resolve(deco.from);
  if (deco.spec.holds || !was.depth) return null;
  const start = tr.mapping.map(was.before(1), -1);
  const node = tr.doc.nodeAt(start);
  const at = start + deco.from - was.before(1);
  if (!node || node.type !== was.node(1).type || at >= start + node.nodeSize - 1 || tr.mapping.map(was.after(1), 1) <= start) return null;
  return tr.doc.resolve(at).parent.inlineContent ? at : null;
}

function flowPagesFollow(tr, old) {
  const set = old.map(tr.mapping, tr.doc);
  let whole = false;
  tr.mapping.maps.forEach((map, index) => map.forEach((start) => {
    if (!tr.docs[index].resolve(start).depth) whole = true;
  }));
  if (!whole) return set;
  const left = [];
  const moved = [];
  old.find(undefined, undefined, (spec) => spec.gapId && spec.side < 0).forEach((deco) => {
    const spot = flowPagesSpot(tr, deco);
    if (spot === null) return;
    left.push(...set.find(undefined, undefined, (spec) => spec.gapId === deco.spec.gapId));
    moved.push(TT.Decoration.widget(spot, deco.type.toDOM, deco.spec));
  });
  return moved.length ? set.remove(left).add(tr.doc, moved) : set;
}

const FlowPages = () => TT.Extension.create({
  name: 'flowPages',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      key: FLOW_PAGES_KEY,
      state: {
        init: () => TT.DecorationSet.empty,
        apply: (tr, old) => tr.getMeta(FLOW_PAGES_KEY) || flowPagesFollow(tr, old),
      },
      props: {
        decorations(state) {
          return FLOW_PAGES_KEY.getState(state);
        },
      },
    })];
  },
});

const FLOW_RTL = /[֐-ࣿיִ-﷿ﹰ-﻿]/;
const FLOW_STRONG = /[A-Za-zÀ-ɏͰ-ϿЀ-ӿ]|[֐-ࣿיִ-﷿ﹰ-﻿]/;

function flowOnlyChanged(was, now) {
  if (was.childCount !== now.childCount) return null;
  let at = -1;
  for (let i = 0; i < now.childCount; i += 1) {
    if (was.child(i) === now.child(i)) continue;
    if (at >= 0) return null;
    at = i;
  }
  return at;
}

function flowTypedIn(tr) {
  const at = flowOnlyChanged(tr.before, tr.doc);
  if (at === null || at < 0) return null;
  const node = tr.doc.child(at);
  return node.type.name === 'paragraph' && tr.before.child(at).type === node.type ? { at, node } : null;
}

function flowDirDeco(doc) {
  if (!FLOW_RTL.test(doc.textContent)) return TT.DecorationSet.empty;
  const deco = [];
  let last = '';
  doc.forEach((node, offset) => {
    if (!node.isBlock || node.type.name === 'figureBlock') return;
    const first = node.textContent ? (node.textContent.match(FLOW_STRONG) || [''])[0] : last;
    last = first;
    if (first && FLOW_RTL.test(first)) deco.push(TT.Decoration.node(offset, offset + node.nodeSize, { dir: 'rtl' }));
  });
  return TT.DecorationSet.create(doc, deco);
}

const FlowDir = () => TT.Extension.create({
  name: 'flowDir',
  addProseMirrorPlugins() {
    const key = new TT.PluginKey('flowDir');
    return [new TT.Plugin({
      key,
      state: {
        init: (_, state) => flowDirDeco(state.doc),
        apply(tr, old) {
          if (!tr.docChanged) return old;
          const typed = old === TT.DecorationSet.empty ? flowTypedIn(tr) : null;
          return typed && !FLOW_RTL.test(typed.node.textContent) ? old : flowDirDeco(tr.doc);
        },
      },
      props: {
        decorations: (state) => key.getState(state),
      },
    })];
  },
});

const FlowCaretLine = () => TT.Extension.create({
  name: 'flowCaretLine',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      props: {
        decorations(state) {
          const { $from } = state.selection;
          if (!$from.depth) return null;
          const start = $from.before(1);
          return TT.DecorationSet.create(state.doc, [TT.Decoration.node(start, start + $from.node(1).nodeSize, { class: 'has-caret' })]);
        },
      },
    })];
  },
});

const FlowFocus = () => TT.Extension.create({
  name: 'flowFocus',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      props: {
        handleScrollToSelection() {
          if (!document.documentElement.classList.contains('focus-mode') || typeof focusTypewriter !== 'function') return false;
          focusTypewriter();
          return true;
        },
        decorations(state) {
          if (!document.documentElement.classList.contains('focus-mode')) return null;
          const { $from } = state.selection;
          if (!$from.depth) return null;
          const start = $from.before(1);
          return TT.DecorationSet.create(state.doc, [TT.Decoration.node(start, start + $from.node(1).nodeSize, { class: 'focus-now' })]);
        },
      },
    })];
  },
});

function flowHeadingNumbers(doc) {
  const set = S.settings || {};
  const on = !/^(no|off|false)$/i.test(String(set['heading-numbers'] || 'yes'));
  const out = [];
  const start = tabsCounters();
  FLOW.counted = start;
  let h1 = start.h1;
  let h2 = start.h2;
  let numbered = start.numbered;
  const counters = `fdef fthm flem fprop fcor fex frem fnote ${start.notes}`;
  if (FLOW.editor && FLOW.editor.view.dom.flowCounters !== counters) {
    FLOW.editor.view.dom.style.counterReset = counters;
    FLOW.editor.view.dom.flowCounters = counters;
  }
  doc.forEach((node, offset) => {
    if (node.type.name !== 'heading' || node.attrs.level === 3) return;
    const title = node.textContent.trim().toLowerCase();
    const flags = node.attrs.tail || '';
    const skip = /nonumber|unnumbered/.test(flags);
    if (node.attrs.level === 1) {
      const end = FLOW_END.some((word) => title.startsWith(word));
      numbered = on && !end && !FLOW_FRONT.has(title) && !skip;
      if (numbered) {
        h1 += 1;
        h2 = 0;
        out.push({ pos: offset + 1, text: String(h1) });
      }
    } else if (numbered && !skip) {
      h2 += 1;
      out.push({ pos: offset + 1, text: `${h1}.${h2}` });
    }
  });
  return out;
}

const FlowNumbers = () => TT.Extension.create({
  name: 'flowNumbers',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      key: FLOW_NUM_KEY,
      state: {
        init: (_, state) => flowNumberDeco(state.doc),
        apply(tr, old, _, state) {
          if (tr.getMeta(FLOW_NUM_KEY)) return flowNumberDeco(state.doc);
          if (!tr.docChanged) return old;
          const typed = flowTypedIn(tr);
          return typed && !FLOW.wordsShown && !flowInReferences(state.doc, typed.at) ? old.map(tr.mapping, state.doc) : flowNumberDeco(state.doc);
        },
      },
      props: {
        decorations(state) {
          return FLOW_NUM_KEY.getState(state);
        },
      },
    })];
  },
});

const FLOW_REF_HEAD = /^\s*(references|bibliography|works cited|sources)/i;
const FLOW_REF_YEAR = /\b(?:1[5-9]\d\d|20\d\d)[a-z]?\b|\bn\.\s?d\./i;

function flowReferenceDecos(doc) {
  const out = [];
  let on = false;
  doc.forEach((node, offset) => {
    if (node.type.name === 'heading' && node.attrs.level === 1) on = FLOW_REF_HEAD.test(node.textContent);
    else if (on && node.type.name === 'paragraph' && !(node.attrs.opts || []).length && FLOW_REF_YEAR.test(node.textContent)) out.push(TT.Decoration.node(offset, offset + node.nodeSize, { class: 'ref-entry' }));
  });
  return out;
}

function flowInReferences(doc, index) {
  for (let at = index - 1; at >= 0; at -= 1) {
    const node = doc.child(at);
    if (node.type.name === 'heading' && node.attrs.level === 1) return FLOW_REF_HEAD.test(node.textContent);
  }
  return false;
}

function flowNumberDeco(doc) {
  const words = flowHeadingWordDecos(doc);
  FLOW.wordsShown = words.length > 0;
  return TT.DecorationSet.create(doc, flowHeadingNumbers(doc).map((item) => {
    const parent = doc.resolve(item.pos).parent;
    const first = parent && parent.firstChild;
    const mark = first && first.marks.find((entry) => entry.type.name === 'fmt');
    const style = mark ? fmtStyle(attrList(mark.attrs.attrs)) : '';
    const size = (style.match(/font-size:[^;]+/) || [''])[0];
    return TT.Decoration.widget(item.pos, () => {
      const span = document.createElement('span');
      span.className = 'hnum';
      span.contentEditable = 'false';
      span.textContent = item.text;
      if (size) span.style.cssText = size;
      return span;
    }, { side: -1, key: `n${item.text}${size}` });
  }).concat(words, flowReferenceDecos(doc)));
}

function flowHeadingWordDecos(doc) {
  if (typeof flowSections !== 'function' || !FLOW.editor) return [];
  const mode = String((S.settings || {})['heading-words'] || '').toLowerCase();
  const all = mode === 'all';
  const sections = ['sections', 'yes', 'on', 'true'].includes(mode);
  if (!all && !sections) {
    let asked = false;
    doc.forEach((node) => {
      if (!asked && node.type.name === 'heading' && /(^|[\s{])showwords(?=[\s}])/.test(node.attrs.tail || '')) asked = true;
    });
    if (!asked) return [];
  }
  const out = [];
  flowSections(doc).forEach((item) => {
    const node = doc.nodeAt(item.offset);
    if (!node || node.type.name !== 'heading' || item.level > 2) return;
    const tail = node.attrs.tail || '';
    const has = (flag) => new RegExp(`(^|[\\s{])${flag}(?=[\\s}])`).test(tail);
    const show = has('showwords') || (!item.out && !has('hidewords') && (all || (sections && item.level === 1)));
    if (!show) return;
    const count = Number(item.words) || 0;
    const text = ` - ${count.toLocaleString('en')} ${count === 1 ? 'word' : 'words'}`;
    out.push(TT.Decoration.widget(item.offset + node.nodeSize - 1, () => {
      const span = document.createElement('span');
      span.className = 'hwords';
      span.contentEditable = 'false';
      span.textContent = text;
      return span;
    }, { side: 1, key: `w${item.offset}${text}` }));
  });
  return out;
}

function flowRenumber() {
  if (!FLOW.editor) return;
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.setMeta(FLOW_NUM_KEY, true).setMeta('addToHistory', false));
}

const FLOW_CLOSE_HISTORY = 'closeHistory$';

const FlowUndoSteps = () => TT.Extension.create({
  name: 'flowUndoSteps',
  priority: 1000,
  addProseMirrorPlugins() {
    let words = 0;
    let ended = false;
    const close = (view) => {
      words = 0;
      ended = false;
      view.dispatch(view.state.tr.setMeta(FLOW_CLOSE_HISTORY, true));
    };
    return [new TT.Plugin({
      props: {
        handleKeyDown(view, event) {
          const name = String(event.key || '').toLowerCase();
          if ((event.ctrlKey || event.metaKey) && !event.altKey && (name === 'z' || name === 'y')) {
            flowUndo(name === 'y' || event.shiftKey ? 'redo' : 'undo');
            return true;
          }
          if (event.ctrlKey || event.metaKey || event.altKey || event.isComposing) return false;
          if (event.key === 'Enter' || event.key === '/') close(view);
          else if (event.key === ' ') {
            words += 1;
            if (ended || words >= 5) close(view);
          } else if (event.key.length === 1) ended = /[.!?]/.test(event.key);
          return false;
        },
      },
    })];
  },
});

function flowHushKept(trs, was, now) {
  const { doc, schema } = now;
  const most = Math.min(was.childCount, doc.childCount);
  let head = 0;
  let at = 0;
  while (head < most && was.child(head) === doc.child(head)) {
    at += was.child(head).nodeSize;
    head += 1;
  }
  let tail = 0;
  while (tail < most - head && was.child(was.childCount - 1 - tail) === doc.child(doc.childCount - 1 - tail)) tail += 1;
  const lost = [];
  for (let i = head, from = at; i < was.childCount - tail; i += 1) {
    const node = was.child(i);
    if (node.attrs.hush) lost.push({ hush: node.attrs.hush, words: node.textContent, from, to: from + node.nodeSize });
    from += node.nodeSize;
  }
  if (!lost.length) return null;
  const had = new Set(lost.map((item) => item.hush));
  const tr = now.tr;
  const put = [];
  for (let i = head, from = at; i < doc.childCount - tail; i += 1) {
    const node = doc.child(i);
    const kept = lost.findIndex((item) => item.hush === (node.attrs.hush || node.attrs.src));
    if (kept >= 0) lost.splice(kept, 1);
    else if (node.attrs.hush && had.has(node.attrs.hush)) tr.setNodeMarkup(from, null, { ...node.attrs, hush: null });
    const inside = from + 1;
    put.push({ from, words: node.textContent });
    node.descendants((child, pos) => {
      if (child.attrs.hush) tr.setNodeMarkup(inside + pos, null, { ...child.attrs, hush: null });
    });
    from += node.nodeSize;
  }
  const map = (pos, side) => trs.reduce((spot, one) => one.mapping.map(spot, side), pos);
  lost.reverse().forEach(({ hush, words, from, to }) => {
    const spot = map(from, -1);
    const cut = map(to, 1) <= spot;
    const home = cut && words ? put.find((item) => item.words.includes(words)) : null;
    if (cut && !home && was.childCount - tail - head > 1) return;
    const $spot = doc.resolve(home ? home.from : spot);
    tr.insert(tr.mapping.map($spot.depth ? $spot.before(1) : $spot.pos, -1), schema.nodes.figureBlock.create({ kind: 'raw', src: hush, uid: flowNextUid() }));
  });
  return tr.docChanged ? tr : null;
}

const FlowHush = () => TT.Extension.create({
  name: 'flowHush',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      appendTransaction: (trs, was, now) => (FLOW.pulling || was.doc === now.doc ? null : flowHushKept(trs, was.doc, now)),
    })];
  },
});

function flowExtensions() {
  return [
    TT.StarterKit.configure({
      heading: false,
      paragraph: false,
      blockquote: false,
      code: false,
      codeBlock: false,
      horizontalRule: false,
      link: false,
      listItem: false,
      trailingNode: false,
      dropcursor: { color: 'var(--flow-accent, #1f7a3d)', width: 3 },
    }),
    FlowUndoSteps(),
    FlowHush(),
    FlowCaret(),
    FlowCode(),
    FlowListItem(),
    FlowParagraph(),
    FlowHeading(),
    FlowQuote(),
    TT.Superscript,
    TT.Subscript,
    FlowFmt(),
    FlowLink(),
    FlowChip(),
    FlowChipText(),
    FlowFigure(),
    FlowSources(),
    FlowCallout(),
    FlowKeys(),
    FlowFind(),
    FlowUnits(),
    FlowNumbers(),
    FlowFocus(),
    FlowCaretLine(),
    FlowDir(),
    FlowNotes(),
    FlowPages(),
    FlowSwipe(),
    FlowSmart(),
    FlowMarkRules(),
    FlowPrinted(),
    FlowPrint(),
    FlowSpell(),
    FlowHyphen(),
    TT.Placeholder.configure({
      placeholder: ({ node, editor }) => {
        if (node.type.name === 'heading') return 'Heading';
        if (editor.state.doc.childCount === 1) return 'Start writing';
        return '';
      },
      showOnlyCurrent: true,
    }),
  ];
}

function flowMount() {
  if (FLOW.root && FLOW.editor) return;
  if (FLOW.root) FLOW.root.remove();
  FLOW.root = h('div', { id: 'flow', hidden: true });
  FLOW.front = h('div', { class: 'flow-front' });
  FLOW.sheet = h('div', { class: 'flow-sheet' });
  FLOW.marks = h('div', { class: 'flow-marks' });
  const host = h('div', { class: 'flow-host' });
  FLOW.sheet.append(FLOW.marks, host);
  FLOW.zoomer = h('div', { class: 'flow-zoomer' }, FLOW.front, FLOW.sheet);
  FLOW.zoomBox = h('div', { class: 'flow-zoom', style: 'align-self: safe center' }, FLOW.zoomer);
  FLOW.root.append(FLOW.zoomBox);
  new ResizeObserver(() => flowZoomBox()).observe(FLOW.zoomer);
  $('#scroll').append(FLOW.root);
  FLOW.editor = new TT.Editor({
    element: host,
    extensions: flowExtensions(),
    content: '<p></p>',
    enableInputRules: FLOW_RULES_ON,
    enablePasteRules: false,
    editorProps: {
      attributes: { spellcheck: 'true', lang: 'en', class: 'flow-doc' },
      scrollThreshold: { top: 72, bottom: 96, left: 0, right: 0 },
      scrollMargin: { top: 72, bottom: 96, left: 5, right: 5 },
      handleKeyDown: (view, event) => flowSlashKey(event) || flowCiteKey(event),
      handleDOMEvents: {
        mousedown: (view, event) => {
          if (event.button !== 0 || event.shiftKey || event.detail > 1 || !FLOW.gaps) return false;
          if (event.target.closest && event.target.closest('.pg-gap.end')) {
            event.preventDefault();
            flowCaretNear(event.clientX, event.clientY);
            return true;
          }
          return flowGapClick(view, event);
        },
      },
      handleClick: (view, pos, event) => {
        const link = event.target.closest && event.target.closest('.rlink');
        if (!link || event.shiftKey) return false;
        if (event.ctrlKey || event.metaKey) {
          const url = link.dataset.url || '';
          flowLinkOpen(url);
          return true;
        }
        setTimeout(() => flowLinkMenu(link), 0);
        return false;
      },
      handlePaste: (view, event, slice) => flowStepAside(view) || flowPasteLink(view, event) || flowPasteFiles(event) || flowPasteRich(view, event) || flowPastePlain(view, event) || flowPasteIntoList(view, slice),
      transformPastedText: (text, plain, view) => (view && view.state.selection.$from.parent.type.spec.code ? text : flowSmartText(text)),
      transformPasted: (slice, view) => flowPastedLists(view && view.dragging ? slice : flowPastedIds(slice)),
      transformPastedHTML: (html) => flowPasteCode(flowPasteTables(flowWordLists(flowPasteClean(html))))
        .replace(/<(\/?)h[4-6]\b/gi, '<$1h3')
        .replace(/<a\b([^>]*)>([\s\S]*?)<\/a>/gi, (whole, attrs, inner) => `<a${attrs.replace(/text-decoration(-line)?\s*:\s*underline[^;"']*;?/gi, '')}>${inner.replace(/text-decoration(-line)?\s*:\s*underline[^;"']*;?/gi, '').replace(/<\/?u>/gi, '')}</a>`)
        .replace(/color\s*:\s*(#1155cc|rgb\(17,\s*85,\s*204\)|#0563c1)\s*;?/gi, ''),
      handleDrop: (view, event) => flowDropFiles(view, event),
    },
    onUpdate: ({ transaction }) => {
      const past = transaction && transaction.getMeta('history$');
      flowCommit(Boolean(past && !past.redo));
      if (FLOW.handlePos != null && transaction) FLOW.handlePos = transaction.mapping.map(FLOW.handlePos, 1);
      flowSpillMark(transaction);
      swipeFlowSoon(true);
      flowSlashCheck(transaction);
      flowFindCount();
      if (typeof flowCiteDots === 'function') flowCiteDots();
      if (FLOW.outlineSoon) FLOW.outlineSoon();
      if (FLOW.notes && FLOW.notes.length) requestAnimationFrame(() => flowStill(flowNotesPlace));
      flowFitLater();
    },
    onTransaction: ({ transaction, appendedTransactions = [] }) => {
      [transaction, ...appendedTransactions].forEach(flowHoldsFollow);
      flowMoveFollow(transaction);
      if (typeof caretSoon === 'function') caretSoon();
      flowPaintSoon();
    },
    onSelectionUpdate: ({ transaction }) => {
      if (FLOW.on) requestAnimationFrame(flowOutlineActive);
      if (FLOW.on) flowDuckSoon();
      flowSelectionChanged();
      flowSlashCheck(transaction);
      flowFocusPaint();
      swipeFlowSoon(true);
    },
  });
  const look = document.querySelector('style[data-tiptap-style]');
  if (look) look.textContent = look.textContent.replace(/\.ProseMirror-hideselection[^}]*}/g, '');
  swipeFlowMount(host);
  FLOW.bar = flowToolbar();
  (document.getElementById('bar') || document.body.lastChild).after(FLOW.bar);
  flowHandleMount();
  ['keydown', 'copy', 'cut', 'paste'].forEach((name) => FLOW.root.addEventListener(name, (event) => {
    if (name === 'keydown' && (event.ctrlKey || event.metaKey) && !event.shiftKey && !event.altKey && event.key.toLowerCase() === 'z' && S.restored && S.restored.after === S.source && !FLOW.editor.can().undo()) {
      event.preventDefault();
      const back = S.restored.before;
      restoreSource(back);
      S.restored = null;
      toast('Restore undone');
    }
    if (name === 'keydown' && event.key === 'Escape') {
      if (FLOW.slash) flowSlashClose();
      else if (FLOW.pop) flowPopClose();
      else if (S.settingsOpen) closeSettings();
      else if (S.panel) closePanel();
    }
    event.stopPropagation();
  }));
  FLOW.root.addEventListener('mousedown', (event) => {
    if (event.button !== 0 || ![FLOW.root, FLOW.zoomBox, FLOW.zoomer, FLOW.sheet].includes(event.target)) return;
    event.preventDefault();
    flowMarginDown(event);
  });
}

function flowAddLine(pos) {
  const { view } = FLOW.editor;
  const tr = view.state.tr.insert(pos, view.state.schema.nodes.paragraph.create());
  view.dispatch(tr.setSelection(TT.TextSelection.create(tr.doc, pos + 1)).scrollIntoView());
  view.focus();
  flowMarkers();
}

function flowCaretNear(x, y) {
  const { view } = FLOW.editor;
  const { doc } = view.state;
  const box = view.dom.getBoundingClientRect();
  let end = doc.content.size;
  let last = doc.lastChild;
  while (last && end > last.nodeSize && srcGuarded(last)) {
    end -= last.nodeSize;
    last = doc.resolve(end).nodeBefore;
  }
  const lastDom = last ? view.nodeDOM(end - last.nodeSize) : null;
  const floor = lastDom && lastDom.getBoundingClientRect ? lastDom.getBoundingClientRect().bottom : box.bottom;
  if (y >= floor) {
    if (last && last.type.name === 'figureBlock') return flowAddLine(end);
    view.dispatch(view.state.tr.setSelection(TT.Selection.findFrom(doc.resolve(end), -1) || TT.Selection.atEnd(doc)));
    view.focus();
    return;
  }
  const spot = view.posAtCoords({ left: Math.max(box.left + 2, Math.min(x, box.right - 2)), top: Math.max(box.top + 1, Math.min(y, floor - 1)) });
  if (!spot) return;
  view.dispatch(view.state.tr.setSelection(TT.Selection.near(doc.resolve(spot.pos))));
  view.focus();
}

function flowSelectedWords() {
  if (!FLOW.on || !FLOW.editor) return 0;
  const { from, to, empty } = FLOW.editor.state.selection;
  if (empty) return 0;
  const doc = FLOW.editor.state.doc;
  const count = (text) => (text.match(/\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d,])|[\p{L}\p{N}][\p{L}\p{N}'’-]*/gu) || []).length;
  let words = 0;
  let ending = false;
  doc.forEach((node, offset) => {
    if (node.type.name === 'heading' && node.attrs.level === 1) ending = FLOW_END.some((word) => node.textContent.trim().toLowerCase().startsWith(word));
    if (ending || node.type.name === 'figureBlock' || offset + node.nodeSize <= from || offset >= to) return;
    let text = '';
    node.descendants((child, pos) => {
      if (child.isBlock && text) text += ' ';
      if (!child.isText) return true;
      const at = offset + 1 + pos;
      const a = Math.max(from, at);
      const b = Math.min(to, at + child.text.length);
      if (b > a) text += child.text.slice(a - at, b - at);
      return false;
    });
    words += count(text);
  });
  return words;
}

const FlowChipText = () => TT.Extension.create({
  name: 'flowChipText',
  extendNodeSchema(extension) {
    if (extension.name !== 'chip') return {};
    return {
      leafText: (node) => {
        if (node.attrs.kind === 'note') return '';
        if (node.attrs.kind === 'math') return node.attrs.src.replace(/^\$+|\$+$/g, '');
        return flowChipLabel(node.attrs.kind, node.attrs.src, node.attrs.label) || node.attrs.src;
      },
    };
  },
});

