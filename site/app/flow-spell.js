const FLOW_SPELL_KEY = new TT.PluginKey('flowSpell');
const FLOW_SPELL_CURLY = String.fromCharCode(0x2019);
const FLOW_SPELL_WORD = new RegExp(`\\p{L}[\\p{L}\\p{M}'${FLOW_SPELL_CURLY}-]*`, 'gu');
const FLOW_SPELL_TAIL = new RegExp(`['${FLOW_SPELL_CURLY}-]+$`);
const FLOW_SPELL_SEEN = new WeakMap();
const FLOW_SPELL = { frame: 0 };

function flowSpellTokens(node) {
  let found = FLOW_SPELL_SEEN.get(node);
  if (found) return found;
  found = [];
  FLOW_SPELL_SEEN.set(node, found);
  const leaf = String.fromCharCode(0xfffc);
  const text = node.textBetween(0, node.content.size, leaf, leaf);
  const coded = [];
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
    const lead = /(^|[.!?:]['")\]]*\s+|^['"(\[]+)$/.test(text.slice(Math.max(0, a - 6), a)) || !text.slice(0, a).trim();
    const named = word[0] !== word[0].toLowerCase() && !lead;
    if (word.length > 2 && !joined && !shouted && !coded.some(([from, to]) => a < to && b > from)) found.push({ a, b, word, named });
    match = FLOW_SPELL_WORD.exec(text);
  }
  return found;
}

function flowSpellBuild(state, fresh) {
  if (!spellOn()) return TT.DecorationSet.empty;
  const seen = [];
  const used = new Set();
  let gb = 0;
  let us = 0;
  state.doc.descendants((node, pos) => {
    if (!node.isTextblock) return true;
    flowSpellTokens(node).forEach((token) => {
      if (token.named) {
        used.add(spellBase(token.word));
        return;
      }
      if (pos + 1 + token.b === fresh) return;
      const verdict = SPELL.known.get(token.word);
      if (!verdict) {
        spellAsk(token.word);
        return;
      }
      if (verdict.ok === 3) return;
      if (verdict.ok === 1) gb += 1;
      else if (verdict.ok === 2) us += 1;
      seen.push([pos + 1 + token.a, pos + 1 + token.b, token.word]);
    });
    return false;
  });
  SPELL.used = used;
  SPELL.variant = us > gb ? 'en-US' : gb > us ? 'en-GB' : spellHome();
  const out = [];
  seen.forEach(([from, to, word]) => {
    if (spellBad(word)) out.push(TT.Decoration.inline(from, to, { class: 'sp-miss' }, { word }));
  });
  return TT.DecorationSet.create(state.doc, out);
}

function flowSpellAt(pos) {
  if (!FLOW.editor) return null;
  const held = FLOW_SPELL_KEY.getState(FLOW.editor.state);
  const hit = held ? held.deco.find(pos, pos)[0] : null;
  return hit ? { from: hit.from, to: hit.to, word: hit.spec.word } : null;
}

function flowSpellSwap(miss, word) {
  const { view } = FLOW.editor;
  view.dispatch(view.state.tr.insertText(word, miss.from, miss.to));
  FLOW.editor.commands.focus(null, { scrollIntoView: false });
}

function flowSpellNative() {
  if (!FLOW.editor) return;
  const want = spellOn() ? 'false' : 'true';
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
  const fixes = spellFixes(miss.word);
  return [
    ...fixes.map((word) => ({ label: word, strong: true, run: () => flowSpellSwap(miss, word) })),
    !fixes.length && { label: 'No suggestions', disabled: true },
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
        init: (_, state) => ({ deco: flowSpellBuild(state, -1), fresh: -1 }),
        apply(tr, old, before, state) {
          const typed = tr.docChanged && state.selection.empty ? state.selection.from : -1;
          const moved = !tr.docChanged && old.fresh !== -1 && !before.selection.eq(state.selection);
          if (!tr.docChanged && !moved && tr.getMeta(FLOW_SPELL_KEY) !== 'fresh') return old;
          const fresh = tr.docChanged ? typed : moved ? -1 : old.fresh;
          return { deco: flowSpellBuild(state, fresh), fresh };
        },
      },
      props: {
        decorations(state) {
          return FLOW_SPELL_KEY.getState(state).deco;
        },
      },
      view() {
        flowSpellNative();
        return { update: flowSpellNative };
      },
    })];
  },
});
