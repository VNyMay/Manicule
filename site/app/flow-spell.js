const FLOW_SPELL_KEY = new TT.PluginKey('flowSpell');
const FLOW_SPELL_CURLY = String.fromCharCode(0x2019);
const FLOW_SPELL_WORD = new RegExp(`\\p{L}[\\p{L}\\p{M}'${FLOW_SPELL_CURLY}-]*`, 'gu');
const FLOW_SPELL_TAIL = new RegExp(`['${FLOW_SPELL_CURLY}-]+$`);
const FLOW_SPELL_SEEN = new WeakMap();
const FLOW_SPELL = { frame: 0 };
const FLOW_SPELL_SHORT = /(?:^|[\s(\u201c])(?:St|Mt|Ft|Dr|Mr|Mrs|Ms|Prof|Rev|Gen|Capt|Lt|Sgt|Fr|\p{Lu})\.\s+$/u;
const FLOW_SPELL_LATIN = /\p{Script=Latin}/u;

function flowSpellTokens(node) {
  let found = FLOW_SPELL_SEEN.get(node);
  if (found) return found;
  found = [];
  FLOW_SPELL_SEEN.set(node, found);
  const leaf = String.fromCharCode(0xfffc);
  const text = node.textBetween(0, node.content.size, leaf, leaf);
  const coded = flowUrlSpots(text);
  node.forEach((child, offset) => {
    if (child.isText && child.marks.some((mark) => mark.type.name === 'code')) coded.push([offset, offset + child.nodeSize]);
  });
  FLOW_SPELL_WORD.lastIndex = 0;
  let match = FLOW_SPELL_WORD.exec(text);
  while (match) {
    const word = match[0].replace(FLOW_SPELL_TAIL, '');
    const a = match.index;
    const b = a + word.length;
    const before = text[a - 1] || '';
    const after = text[b] || '';
    const joined = /[@/\\_#\d]/.test(before) || /[@/\\_\d]/.test(after) || (after === '.' && /\p{L}/u.test(text[b + 1] || '')) || (before === '.' && /\p{L}/u.test(text[a - 2] || ''));
    const shouted = word.slice(1) !== word.slice(1).toLowerCase();
    const lead = !FLOW_SPELL_SHORT.test(text.slice(Math.max(0, a - 8), a)) && (/(^|[.!?:]['")\]]*\s+|^['"(\[]+)$/.test(text.slice(Math.max(0, a - 6), a)) || !text.slice(0, a).trim());
    const named = word[0] !== word[0].toLowerCase() && !lead;
    if (word.length > 2 && !joined && !shouted && !coded.some(([from, to]) => a < to && b > from)) found.push({ a, b, word, named });
    match = FLOW_SPELL_WORD.exec(text);
  }
  return found;
}

const FLOW_GRAMMAR_TWICE = new Set(['had', 'that', 'is', 'do', 'bye', 'no', 'very', 'so', 'ha', 'la', 'na', 'yeah', 'blah', 'knock', 'tut', 'chop', 'pooh', 'boo', 'bang', 'dum', 'there', 'you']);

const FLOW_GRAMMAR_SEEN = new WeakMap();

function flowGrammarHits(node) {
  const held = FLOW_GRAMMAR_SEEN.get(node);
  if (held) return held;
  const found = flowGrammarFind(node);
  FLOW_GRAMMAR_SEEN.set(node, found);
  return found;
}

function flowGrammarFind(node) {
  const leaf = String.fromCharCode(0xfffc);
  const text = node.textBetween(0, node.content.size, leaf, leaf);
  const coded = [];
  node.forEach((child, offset) => {
    if (child.isText && child.marks.some((mark) => mark.type.name === 'code')) coded.push([offset, offset + child.nodeSize]);
  });
  const out = [];
  const add = (a, b, fix, word) => {
    if (!coded.some(([from, to]) => a < to && b > from)) out.push({ a, b, fix, word });
  };
  let match;
  const twice = /(?<![\p{L}\p{N}'\u2019-])(\p{L}+)(\s+)(\1)(?![\p{L}\p{N}'\u2019-])/giu;
  while ((match = twice.exec(text))) {
    const word = match[1];
    if (!FLOW_GRAMMAR_TWICE.has(word.toLowerCase()) && match[3].toLowerCase() === word.toLowerCase()) add(match.index, match.index + match[0].length, word, match[0]);
    twice.lastIndex = match.index + word.length;
  }
  const article = /(?<![\p{L}\p{N}'\u2019.-])(a|an|A|An)\s+([\p{L}][\p{L}'\u2019-]*)/gu;
  while ((match = article.exec(text))) {
    const [all, art, next] = match;
    const low = next.toLowerCase();
    const letter = (low.match(/^([a-z])-/) || [])[1];
    if (letter) {
      const fixed = /[aefhilmnorsx]/.test(letter) ? `${art[0]}n` : art[0];
      if (fixed !== art) add(match.index, match.index + art.length, fixed, art);
      continue;
    }
    if (next.length < 2 || next === next.toUpperCase() || /^(u|h|y|one\b|once|eu|ewe|uni|use|usu|uti|ou)/i.test(low) || /^(is|are|was|were|and|or|of|in|on|at|it|if|as|an|equals|implies|into|onto|only|is not|its)$/.test(low)) continue;
    const vowel = /^[aeio]/.test(low);
    const wrong = art.toLowerCase() === 'a' ? vowel : !vowel;
    if (!wrong) continue;
    const fixed = art.toLowerCase() === 'a' ? `${art}n` : art.slice(0, 1);
    add(match.index, match.index + art.length, fixed, art);
  }
  const of = /(?<![\p{L}])(could|would|should|must|might|may)\s+(of)(?![\p{L}])/giu;
  while ((match = of.exec(text))) {
    const at = match.index + match[0].length - 2;
    add(at, at + 2, match[2] === 'OF' ? 'HAVE' : 'have', match[2]);
  }
  return out;
}

function flowSpellBlock(node, pos, fresh, stats) {
  const seen = [];
  const out = [];
  flowSpellTokens(node).forEach((token) => {
    if (!FLOW_SPELL_LATIN.test(token.word)) return;
    if (token.named) {
      if (stats) stats.used.add(spellBase(token.word));
      return;
    }
    if (fresh > pos + 1 + token.a && fresh <= pos + 1 + token.b) return;
    const verdict = SPELL.known.get(token.word);
    if (!verdict) {
      spellAsk(token.word);
      return;
    }
    if (verdict.ok === 3) return;
    if (stats && verdict.ok === 1) stats.gb += 1;
    else if (stats && verdict.ok === 2) stats.us += 1;
    seen.push([pos + 1 + token.a, pos + 1 + token.b, token.word]);
  });
  if (SPELL.lang === 'en') flowGrammarHits(node).forEach((hit) => {
    if (pos + 1 + hit.b === fresh || SPELL.skipped.has(`grammar:${hit.word.toLowerCase()}`)) return;
    out.push(TT.Decoration.inline(pos + 1 + hit.a, pos + 1 + hit.b, { class: 'gr-miss' }, { word: hit.word, fix: hit.fix, grammar: true }));
  });
  return { seen, out };
}

function flowSpellStats(doc) {
  const stats = { used: new Set(), gb: 0, us: 0 };
  doc.descendants((node) => {
    if (!node.isTextblock) return true;
    flowSpellTokens(node).forEach((token) => {
      if (!FLOW_SPELL_LATIN.test(token.word)) return;
      if (token.named) {
        stats.used.add(spellBase(token.word));
        return;
      }
      const verdict = SPELL.known.get(token.word);
      if (verdict && verdict.ok === 1) stats.gb += 1;
      else if (verdict && verdict.ok === 2) stats.us += 1;
    });
    return false;
  });
  return stats;
}

function flowSpellKeep(stats) {
  const variant = stats.us > stats.gb ? 'en-US' : stats.gb > stats.us ? 'en-GB' : spellHome();
  const before = SPELL.used;
  const same = variant === SPELL.variant && before && before.size === stats.used.size && [...stats.used].every((word) => before.has(word));
  SPELL.used = stats.used;
  SPELL.variant = variant;
  return same;
}

function flowSpellLater() {
  clearTimeout(FLOW_SPELL.stats);
  FLOW_SPELL.stats = setTimeout(() => {
    if (!FLOW.editor || FLOW.editor.isDestroyed || !spellOn()) return;
    if (!flowSpellKeep(flowSpellStats(FLOW.editor.state.doc))) flowSpellRefresh();
  }, 450);
}

function flowSpellBuild(state, fresh) {
  spellSync();
  if (!spellOn()) return TT.DecorationSet.empty;
  const stats = { used: new Set(), gb: 0, us: 0 };
  const parts = [];
  state.doc.descendants((node, pos) => {
    if (!node.isTextblock) return true;
    parts.push(flowSpellBlock(node, pos, fresh, stats));
    return false;
  });
  flowSpellKeep(stats);
  const out = [];
  parts.forEach(({ seen, out: grammar }) => {
    out.push(...grammar);
    seen.forEach(([from, to, word]) => {
      if (spellBad(word)) out.push(TT.Decoration.inline(from, to, { class: 'sp-miss' }, { word }));
    });
  });
  return TT.DecorationSet.create(state.doc, out);
}

function flowSpellPatch(old, tr, state, fresh) {
  spellSync();
  if (!spellOn()) return TT.DecorationSet.empty;
  let deco = old.deco.map(tr.mapping, state.doc);
  const size = state.doc.content.size;
  const ranges = [];
  const maps = tr.mapping.maps;
  maps.forEach((map, index) => {
    map.forEach((start, end, from, to) => {
      let a = from;
      let b = to;
      for (let next = index + 1; next < maps.length; next += 1) {
        a = maps[next].map(a, -1);
        b = maps[next].map(b, 1);
      }
      ranges.push([a, b]);
    });
  });
  if (old.fresh >= 0) {
    const at = tr.mapping.map(old.fresh);
    ranges.push([at, at]);
  }
  if (fresh >= 0) ranges.push([fresh, fresh]);
  const blocks = new Map();
  ranges.forEach(([a, b]) => {
    state.doc.nodesBetween(Math.max(0, Math.min(a, b) - 1), Math.min(size, Math.max(a, b) + 1), (node, pos) => {
      if (!node.isTextblock) return true;
      blocks.set(pos, node);
      return false;
    });
  });
  blocks.forEach((node, pos) => {
    const stale = deco.find(pos, pos + node.nodeSize);
    if (stale.length) deco = deco.remove(stale);
    const { seen, out } = flowSpellBlock(node, pos, fresh, null);
    seen.forEach(([from, to, word]) => {
      if (spellBad(word)) out.push(TT.Decoration.inline(from, to, { class: 'sp-miss' }, { word }));
    });
    if (out.length) deco = deco.add(state.doc, out);
  });
  if (tr.docChanged) flowSpellLater();
  return deco;
}

function flowSpellAt(pos) {
  if (!FLOW.editor) return null;
  const held = FLOW_SPELL_KEY.getState(FLOW.editor.state);
  const hit = held ? held.deco.find(pos, pos)[0] : null;
  return hit ? { from: hit.from, to: hit.to, word: hit.spec.word, fix: hit.spec.fix, grammar: hit.spec.grammar } : null;
}

function flowSpellSwap(held, word) {
  const { view } = FLOW.editor;
  if (held.from === null || held.from === held.to) return;
  view.dispatch(view.state.tr.insertText(word, held.from, held.to));
  FLOW.editor.commands.focus(null, { scrollIntoView: false });
}

function flowSpellNative() {
  if (!FLOW.editor) return;
  const want = spellOn() || spellLang() !== 'en' ? 'false' : 'true';
  const node = FLOW.editor.view.dom;
  if (node.getAttribute('spellcheck') !== want) node.setAttribute('spellcheck', want);
}

function flowSpellRefresh() {
  if (FLOW_SPELL.frame) return;
  FLOW_SPELL.frame = requestAnimationFrame(() => {
    FLOW_SPELL.frame = 0;
    if (!FLOW.editor || FLOW.editor.isDestroyed) return;
    flowSpellNative();
    FLOW.editor.view.dispatch(FLOW.editor.state.tr.setMeta(FLOW_SPELL_KEY, 'fresh').setMeta('addToHistory', false));
  });
}

function flowSpellMenu(miss) {
  const held = flowHold(miss.from, miss.to);
  if (miss.grammar) {
    return [
      { label: miss.fix, strong: true, run: () => flowSpellSwap(held, miss.fix) },
      { label: 'Ignore', rule: true, run: () => spellSkip(`grammar:${miss.word}`) },
    ];
  }
  const fixes = spellFixes(miss.word);
  return [
    ...fixes.map((word) => ({ label: word, strong: true, run: () => flowSpellSwap(held, word) })),
    !fixes.length && { label: spellLate(miss.word) ? 'Suggestions' : 'No suggestions', disabled: true },
    { label: 'Add to dictionary', rule: true, run: () => spellLearn(miss.word) },
    { label: 'Ignore', run: () => spellSkip(miss.word) },
  ];
}

const FlowSpell = () => TT.Extension.create({
  name: 'flowSpell',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      key: FLOW_SPELL_KEY,
      state: {
        init: (_, state) => {
          if (!FLOW.spellLater) return { deco: flowSpellBuild(state, -1), fresh: -1 };
          flowSpellRefresh();
          return { deco: TT.DecorationSet.empty, fresh: -1 };
        },
        apply(tr, old, before, state) {
          const typed = tr.docChanged && state.selection.empty ? state.selection.from : -1;
          const moved = !tr.docChanged && old.fresh !== -1 && !before.selection.eq(state.selection);
          if (!tr.docChanged && !moved && tr.getMeta(FLOW_SPELL_KEY) !== 'fresh') return old;
          const fresh = tr.docChanged ? typed : moved ? -1 : old.fresh;
          if (tr.getMeta(FLOW_SPELL_KEY) === 'fresh' || !old.deco) return { deco: flowSpellBuild(state, fresh), fresh };
          return { deco: flowSpellPatch(old, tr, state, fresh), fresh };
        },
      },
      props: {
        decorations(state) {
          return FLOW_SPELL_KEY.getState(state).deco;
        },
      },
      view() {
        flowSpellNative();
        return {
          update(view, before) {
            flowSpellNative();
            if (before.selection.eq(view.state.selection)) return;
            const miss = flowSpellAt(view.state.selection.from);
            if (miss && !miss.grammar) spellAhead(miss.word, 200);
          },
        };
      },
    })];
  },
});
