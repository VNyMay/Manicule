const FLOW_NOTES_KEY = new TT.PluginKey('flowNotes');
const NOTE_PALETTE = [
  ['#eab308', 'Comment'],
  ['#22a06b', 'Good'],
  ['#3b82f6', 'Evidence'],
  ['#e8457c', 'Grammar'],
  ['#f97316', 'Clarity'],
  ['#8b5cf6', 'Structure'],
];
const NOTE_YELLOW = NOTE_PALETTE[0][0];
const NOTE_LINE = /^%%\s*comment\s*:\s*(\{.*\})\s*$/i;
const NOTE_NAMES_LINE = /^%%\s*comment-colours\s*:\s*(\{.*\})\s*$/i;
const NOTE_GAP = 10;
const NOTES = {
  all: [],
  names: {},
  header: null,
  sign: '',
  cards: new Map(),
  moving: new Set(),
  frame: 0,
  undo: [],
  writeTimer: 0,
  syncTimer: 0,
  filter: null,
  hot: null,
  fx: new Map(),
  fading: new Set(),
  missing: new Map(),
  rail: null,
  legend: null,
  legendSign: '',
  chip: null,
  style: null,
  bound: false,
};

Object.defineProperty(FLOW, 'notes', { configurable: true, get: () => notesOpen(), set: () => {} });

function notesOpen() {
  return NOTES.all.filter((note) => !note.done);
}

function noteById(id) {
  return NOTES.all.find((note) => note.id === id) || null;
}

function noteColour(note) {
  return /^#[0-9a-f]{6}$/i.test(note.color || '') ? note.color.toLowerCase() : NOTE_YELLOW;
}

function noteRgb(hex) {
  const value = parseInt(hex.slice(1), 16);
  return `${(value >> 16) & 255} ${(value >> 8) & 255} ${value & 255}`;
}

function noteName(hex) {
  if (Object.prototype.hasOwnProperty.call(NOTES.names, hex)) return NOTES.names[hex];
  const found = NOTE_PALETTE.find((item) => item[0] === hex);
  return found ? found[1] : '';
}

function notePalette() {
  const list = NOTE_PALETTE.map((item) => item[0]);
  Object.keys(NOTES.names).forEach((hex) => {
    if (/^#[0-9a-f]{6}$/.test(hex) && !list.includes(hex)) list.push(hex);
  });
  NOTES.all.forEach((note) => {
    const hex = noteColour(note);
    if (!list.includes(hex)) list.push(hex);
  });
  return list;
}

function noteWhen(ms) {
  if (!ms) return '';
  const gone = Date.now() - ms;
  if (gone < 60000) return 'now';
  if (gone < 3600000) return `${Math.floor(gone / 60000)}m`;
  if (gone < 86400000) return `${Math.floor(gone / 3600000)}h`;
  return new Date(ms).toLocaleDateString([], { day: 'numeric', month: 'short' });
}

function noteFrom(raw) {
  if (!raw || typeof raw.id !== 'string' || typeof raw.q !== 'string') return null;
  return {
    id: raw.id,
    quote: raw.q,
    prefix: typeof raw.p === 'string' ? raw.p : '',
    suffix: typeof raw.s === 'string' ? raw.s : '',
    text: typeof raw.t === 'string' ? raw.t : '',
    made: Number(raw.m) || 0,
    color: typeof raw.c === 'string' ? raw.c.toLowerCase() : '',
    replies: Array.isArray(raw.r) ? raw.r.filter((item) => item && typeof item.t === 'string').map((item) => ({ text: item.t, made: Number(item.m) || 0 })) : [],
    done: Number(raw.d) || 0,
    gone: Boolean(raw.g),
  };
}

function noteRaw(note) {
  const raw = { id: note.id, q: note.quote };
  if (note.prefix) raw.p = note.prefix;
  if (note.suffix) raw.s = note.suffix;
  raw.t = note.text || '';
  if (note.made) raw.m = note.made;
  if (note.color) raw.c = note.color;
  if (note.replies && note.replies.length) raw.r = note.replies.map((item) => ({ t: item.text, m: item.made }));
  if (note.done) raw.d = note.done;
  if (note.gone) raw.g = 1;
  return raw;
}

function notesLines() {
  const out = [];
  if (Object.keys(NOTES.names).length) out.push(`%% comment-colours: ${JSON.stringify(NOTES.names)}`);
  NOTES.all.forEach((note) => out.push(`%% comment: ${JSON.stringify(noteRaw(note))}`));
  return out;
}

function notesHeaderSign(header) {
  return (header || []).filter((line) => NOTE_LINE.test(line) || NOTE_NAMES_LINE.test(line)).join('\n');
}

function notesParse(header) {
  const all = [];
  let names = {};
  (header || []).forEach((line) => {
    let found = line.match(NOTE_LINE);
    if (found) {
      try {
        const note = noteFrom(JSON.parse(found[1]));
        if (note && !all.some((item) => item.id === note.id)) all.push(note);
      } catch (error) {
        return;
      }
      return;
    }
    found = line.match(NOTE_NAMES_LINE);
    if (found) {
      try {
        const parsed = JSON.parse(found[1]);
        names = {};
        Object.entries(parsed || {}).forEach(([hex, name]) => {
          if (/^#[0-9a-f]{6}$/i.test(hex) && typeof name === 'string') names[hex.toLowerCase()] = name;
        });
      } catch (error) {
        return;
      }
    }
  });
  return { all, names };
}

function flowNotesKey() {
  return `studio.notes.${S.name || 'essay'}`;
}

function flowNotesLoad() {
  clearTimeout(NOTES.writeTimer);
  NOTES.writeTimer = 0;
  NOTES.cards.forEach((card) => card.el.remove());
  NOTES.cards.clear();
  NOTES.moving.clear();
  NOTES.filter = null;
  NOTES.hot = null;
  NOTES.undo = [];
  NOTES.fx.clear();
  NOTES.fading.clear();
  NOTES.missing.clear();
  NOTES.legendSign = '';
  const { all, names } = notesParse(FLOW.header);
  NOTES.all = all;
  NOTES.names = names;
  NOTES.header = FLOW.header;
  NOTES.sign = notesHeaderSign(FLOW.header);
  notesMigrate();
  notesStyle();
}

function notesMigrate() {
  let old = null;
  try {
    old = JSON.parse(localStorage.getItem(flowNotesKey()) || 'null');
  } catch (error) {
    old = null;
  }
  if (!Array.isArray(old)) return;
  if (!NOTES.all.length && old.length) {
    NOTES.all = old.filter((item) => item && item.id && item.quote).map((item) => noteFrom({ id: String(item.id), q: item.quote, p: item.prefix, s: item.suffix, t: item.text, m: item.made }));
    notesWriteSoon(600);
  }
  localStorage.removeItem(flowNotesKey());
}

function notesHeaderCheck() {
  if (FLOW.header === NOTES.header || NOTES.writeTimer) return;
  NOTES.header = FLOW.header;
  const sign = notesHeaderSign(FLOW.header);
  if (sign === NOTES.sign) return;
  NOTES.sign = sign;
  const { all, names } = notesParse(FLOW.header);
  NOTES.all = all;
  NOTES.names = names;
  if (FLOW.noteOn && !notesOpen().some((note) => note.id === FLOW.noteOn)) FLOW.noteOn = null;
  notesDispatch({ anchor: true });
}

function notesWriteSoon(wait = 350) {
  clearTimeout(NOTES.writeTimer);
  NOTES.writeTimer = setTimeout(() => {
    notesWriteNow();
    saveShown();
  }, wait);
  saveShown();
}

function notesWriteNow() {
  clearTimeout(NOTES.writeTimer);
  NOTES.writeTimer = 0;
  if (!S.name || typeof S.source !== 'string') return;
  if (FLOW.loadedPath !== undefined && FLOW.loadedPath !== S.path) return;
  const all = S.source.split('\n');
  const fresh = notesLines();
  let cut = flowHeaderCut(all);
  let delta = 0;
  if (cut < 0) {
    if (!fresh.length) return;
    all.unshift('comments: on', ...fresh, '---', '');
    delta = fresh.length + 3;
    S.front = [1, fresh.length + 2];
  } else {
    if (all[cut].trim() !== '---') {
      if (!fresh.length) return;
      cut += 1;
      delta += 1;
      all.splice(cut, 0, '---');
    }
    let end = cut;
    for (let i = cut - 1; i >= 0; i -= 1) {
      if (NOTE_LINE.test(all[i]) || NOTE_NAMES_LINE.test(all[i])) {
        all.splice(i, 1);
        end -= 1;
        delta -= 1;
      }
    }
    all.splice(end, 0, ...fresh);
    delta += fresh.length;
    if (S.front) S.front = [S.front[0], S.front[1] + delta];
  }
  const source = all.join('\n');
  if (source === S.source) return;
  S.source = source;
  if (delta && S.ranges) S.ranges.forEach((range) => {
    range.start += delta;
    range.end += delta;
  });
  if (FLOW.editor) {
    const parts = flowSplit(S.source);
    FLOW.header = parts.header;
    FLOW.before = parts.before;
    FLOW.after = parts.after;
    FLOW.lastSource = S.source;
    FLOW.map = flowAlignedMap(S.source);
  }
  NOTES.header = FLOW.header;
  NOTES.sign = notesHeaderSign(FLOW.header);
  schedule(500);
}

function notesFlush(leaving = false) {
  if (leaving) NOTES.cards.forEach(notesReply);
  if (NOTES.writeTimer) notesWriteNow();
}

function flowNotesSave() {
  notesWriteSoon();
}

function flowTextIndex(doc) {
  let text = '';
  const at = [];
  doc.descendants((node, pos) => {
    if (node.isText) {
      const mark = typeof flowPrintBack === 'function' && node.marks.find((item) => item.type.name === 'printed');
      for (let i = 0; i < node.text.length; i += 1) {
        at.push(pos + i);
        text += (mark && flowPrintBack(mark.attrs.src, node.text[i])) || node.text[i];
      }
    } else if (node.isBlock && text && !text.endsWith('\n')) {
      at.push(pos);
      text += '\n';
    }
    return true;
  });
  return { text, at };
}

function notesIndexOf(at, pos) {
  let low = 0;
  let high = at.length;
  while (low < high) {
    const mid = (low + high) >> 1;
    if (at[mid] < pos) low = mid + 1;
    else high = mid;
  }
  return low;
}

function notesFold(text) {
  return String(text).replace(/[\u2018\u2019]/g, "'").replace(/[\u201c\u201d]/g, '"').replace(/\u2013/g, '-');
}

function notesFind(doc, list, strict, index = null) {
  const out = new Map();
  if (!list.length) return out;
  const { text: raw, at } = index || flowTextIndex(doc);
  let folded = null;
  list.forEach((note) => {
    if (!note.quote) return;
    let text = raw;
    if (!raw.includes(note.quote) && /[\u2018\u2019\u201c\u201d\u2013]/.test(note.quote)) {
      folded = folded || notesFold(raw);
      text = folded;
      note = { ...note, quote: notesFold(note.quote), prefix: note.prefix && notesFold(note.prefix), suffix: note.suffix && notesFold(note.suffix) };
    }
    let best = -1;
    let bestScore = -1;
    let count = 0;
    let found = text.indexOf(note.quote);
    while (found >= 0) {
      count += 1;
      const before = text.slice(Math.max(0, found - 24), found);
      const after = text.slice(found + note.quote.length, found + note.quote.length + 24);
      let score = 0;
      if (note.prefix && before.endsWith(note.prefix.slice(-12))) score += 2;
      if (note.suffix && after.startsWith(note.suffix.slice(0, 12))) score += 2;
      if (score > bestScore) {
        best = found;
        bestScore = score;
      }
      found = text.indexOf(note.quote, found + 1);
    }
    if (best < 0) return;
    if (strict && bestScore < 2 && !(count === 1 && note.quote.trim().length >= 6)) return;
    const from = at[best];
    const to = at[best + note.quote.length - 1] + 1;
    if (from != null && to > from) out.set(note.id, { from, to });
  });
  return out;
}

function flowNoteRanges(doc) {
  const state = FLOW.editor && FLOW_NOTES_KEY.getState(FLOW.editor.state);
  if (state && FLOW.editor.state.doc === doc) return [...state.ranges].map(([id, range]) => ({ id, ...range }));
  return [...notesFind(doc, notesOpen(), false)].map(([id, range]) => ({ id, ...range }));
}

function notesDecos(doc, ranges) {
  const out = [];
  const open = new Map(notesOpen().map((note) => [note.id, note]));
  ranges.forEach((range, id) => {
    const note = open.get(id);
    if (!note) return;
    const base = `--nc: ${noteRgb(noteColour(note))}`;
    if (NOTES.fx.get(id) !== 'paint') {
      out.push(TT.Decoration.inline(range.from, range.to, { class: 'note-mark', 'data-note': id, style: base }));
      return;
    }
    const total = Math.max(1, range.to - range.from);
    const span = Math.min(640, 300 + total * 3);
    let done = 0;
    doc.nodesBetween(range.from, range.to, (node, pos) => {
      if (!node.isText) return true;
      const a = Math.max(range.from, pos);
      const b = Math.min(range.to, pos + node.nodeSize);
      if (b <= a) return false;
      const delay = Math.round((done / total) * span);
      const length = Math.max(90, Math.round(((b - a) / total) * span));
      out.push(TT.Decoration.inline(a, b, { class: 'note-mark paint', 'data-note': id, style: `${base}; --nd: ${delay}ms; --nl: ${length}ms` }));
      done += b - a;
      return false;
    });
  });
  return TT.DecorationSet.create(doc, out);
}

const FlowNotes = () => TT.Extension.create({
  name: 'flowNotes',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      key: FLOW_NOTES_KEY,
      state: {
        init: () => ({ ranges: new Map(), deco: TT.DecorationSet.empty }),
        apply: (tr, value, _, state) => {
          const meta = tr.getMeta(FLOW_NOTES_KEY);
          if (!tr.docChanged && !meta) return value;
          const ranges = new Map();
          let lost = false;
          value.ranges.forEach((range, id) => {
            if (!tr.docChanged) {
              ranges.set(id, range);
              return;
            }
            const from = tr.mapping.map(range.from, 1);
            const to = tr.mapping.map(range.to, -1);
            const gone = to > from ? null : flowNodeMoved(tr, range.from);
            if (to > from) ranges.set(id, { from, to });
            else if (gone !== null) ranges.set(id, { from: range.from + gone, to: range.to + gone });
            else lost = true;
          });
          if (meta && meta.set) ranges.set(meta.set.id, { from: meta.set.from, to: meta.set.to });
          const open = notesOpen();
          const ids = new Set(open.map((note) => note.id));
          [...ranges.keys()].forEach((id) => {
            if (!ids.has(id)) ranges.delete(id);
          });
          const missing = open.filter((note) => !ranges.has(note.id));
          if (missing.length && ((meta && (meta.anchor || meta.revive)) || lost)) {
            notesFind(state.doc, missing, !(meta && meta.anchor)).forEach((range, id) => ranges.set(id, range));
          }
          return { ranges, deco: notesDecos(state.doc, ranges) };
        },
      },
      props: {
        decorations(state) {
          return FLOW_NOTES_KEY.getState(state).deco;
        },
        handleClick(view, pos, event) {
          const mark = event.target.closest && event.target.closest('.note-mark');
          if (!mark) {
            if (FLOW.noteOn) notesFocus(null);
            return false;
          }
          const inner = [...document.elementsFromPoint(event.clientX, event.clientY)].filter((el) => el.classList && el.classList.contains('note-mark'));
          flowNoteFocus((inner[0] || mark).dataset.note);
          return false;
        },
      },
      view: () => ({
        update: (view, before) => {
          if (view.state.doc !== before.doc) notesSyncSoon();
        },
      }),
    })];
  },
});

function notesDispatch(meta) {
  if (!FLOW.editor) return;
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.setMeta(FLOW_NOTES_KEY, meta).setMeta('addToHistory', false));
  notesPlaceSoon();
}

function flowNotesRefresh() {
  notesDispatch({ anchor: true });
}

function notesPlaceSoon() {
  if (NOTES.placeQueued) return;
  NOTES.placeQueued = true;
  requestAnimationFrame(() => {
    NOTES.placeQueued = false;
    flowNotesPlace();
  });
}

function notesSyncSoon() {
  clearTimeout(NOTES.syncTimer);
  NOTES.syncTimer = setTimeout(notesSync, 300);
}

function notesSync() {
  clearTimeout(NOTES.syncTimer);
  NOTES.syncTimer = 0;
  if (!FLOW.editor || !FLOW.on) return;
  notesHeaderCheck();
  const state = FLOW_NOTES_KEY.getState(FLOW.editor.state);
  if (!state || !NOTES.all.length) return;
  const doc = FLOW.editor.state.doc;
  const index = flowTextIndex(doc);
  const { text, at } = index;
  const now = Date.now();
  let changed = false;
  let later = false;
  const back = notesFind(doc, notesOpen().filter((note) => !state.ranges.has(note.id)), true, index);
  if (back.size) {
    back.forEach((range, id) => {
      NOTES.missing.delete(id);
      NOTES.fx.set(id, 'paint');
      notesFxClear(id);
    });
    notesDispatch({ revive: true });
  }
  notesOpen().forEach((note) => {
    if (back.has(note.id)) return;
    const range = state.ranges.get(note.id);
    if (range) {
      NOTES.missing.delete(note.id);
      const a = notesIndexOf(at, range.from);
      const b = notesIndexOf(at, range.to);
      const quote = text.slice(a, b);
      if (quote && quote !== note.quote) {
        note.quote = quote;
        note.prefix = text.slice(Math.max(0, a - 24), a);
        note.suffix = text.slice(b, b + 24);
        changed = true;
        const card = NOTES.cards.get(note.id);
        if (card) notesFill(card, note);
      }
      return;
    }
    const since = NOTES.missing.get(note.id);
    if (!since) {
      NOTES.missing.set(note.id, now);
      later = true;
    } else if (now - since >= 1400) {
      NOTES.missing.delete(note.id);
      note.done = now;
      note.gone = true;
      if (FLOW.noteOn === note.id) FLOW.noteOn = null;
      changed = true;
      const back = FLOW.editor.can().undo();
      toast('Comment removed with its text', false, back ? [{ label: 'Undo', run: () => FLOW.editor.chain().focus().undo().run() }] : []);
    } else later = true;
  });
  const gone = NOTES.all.filter((note) => note.done && note.gone);
  if (gone.length) {
    const found = notesFind(doc, gone, true, index);
    if (found.size) {
      found.forEach((range, id) => {
        const note = noteById(id);
        note.done = 0;
        note.gone = false;
        NOTES.fx.set(id, 'paint');
        notesFxClear(id);
      });
      changed = true;
      notesDispatch({ revive: true });
    }
  }
  if (later) NOTES.syncTimer = setTimeout(notesSync, 700);
  if (changed) {
    notesWriteSoon();
    notesPlaceSoon();
  }
}

function notesFxClear(id, wait = 900) {
  setTimeout(() => {
    if (!NOTES.fx.has(id)) return;
    NOTES.fx.delete(id);
    notesDispatch({});
  }, wait);
}

function notesSnap() {
  const snap = { all: JSON.stringify(NOTES.all.map(noteRaw)), names: JSON.stringify(NOTES.names), doc: FLOW.editor ? FLOW.editor.state.doc : null };
  NOTES.undo.push(snap);
  if (NOTES.undo.length > 40) NOTES.undo.shift();
  return snap;
}

function notesRestore(snap) {
  const index = NOTES.undo.indexOf(snap);
  if (index >= 0) NOTES.undo.splice(index, 1);
  const before = new Map(notesOpen().map((note) => [note.id, noteColour(note)]));
  NOTES.all = JSON.parse(snap.all).map(noteFrom).filter(Boolean);
  NOTES.names = JSON.parse(snap.names);
  notesOpen().forEach((note) => {
    if (before.get(note.id) === noteColour(note)) return;
    NOTES.fx.set(note.id, 'paint');
    notesFxClear(note.id);
  });
  if (FLOW.noteOn && !notesOpen().some((note) => note.id === FLOW.noteOn)) FLOW.noteOn = null;
  NOTES.cards.forEach((card) => {
    const note = noteById(card.id);
    if (note && !note.done) notesFill(card, note);
  });
  notesStyle();
  notesDispatch({ revive: true });
  notesWriteSoon(200);
}

function notesUndoKey(event) {
  if (!FLOW.on || !FLOW.editor || !(event.ctrlKey || event.metaKey) || event.shiftKey || event.altKey || event.key.toLowerCase() !== 'z') return;
  const snap = NOTES.undo[NOTES.undo.length - 1];
  if (!snap || snap.doc !== FLOW.editor.state.doc) return;
  const active = document.activeElement;
  if (active && active.closest && active.closest('.note-card [contenteditable], #noteLegend [contenteditable], input, textarea')) return;
  if (active && active !== document.body && !FLOW.root.contains(active)) return;
  event.preventDefault();
  event.stopPropagation();
  notesRestore(snap);
}

function notesJumpKey(event) {
  if (!FLOW.on || !event.altKey || event.ctrlKey || event.metaKey || (event.key !== 'PageDown' && event.key !== 'PageUp')) return;
  if (!notesOpen().length) return;
  event.preventDefault();
  event.stopPropagation();
  notesJump(event.key === 'PageDown' ? 1 : -1);
}

function notesOrdered() {
  const state = FLOW.editor && FLOW_NOTES_KEY.getState(FLOW.editor.state);
  if (!state) return [];
  return notesOpen()
    .filter((note) => state.ranges.has(note.id) && (!NOTES.filter || noteColour(note) === NOTES.filter))
    .map((note) => ({ note, range: state.ranges.get(note.id) }))
    .sort((a, b) => a.range.from - b.range.from || a.range.to - b.range.to);
}

function notesJump(step) {
  const list = notesOrdered();
  if (!list.length) return;
  let index = list.findIndex((item) => item.note.id === FLOW.noteOn);
  if (index < 0) {
    const caret = FLOW.editor.state.selection.from;
    index = step > 0 ? list.findIndex((item) => item.range.from > caret) : list.map((item) => item.range.from < caret).lastIndexOf(true);
    if (index < 0) index = step > 0 ? 0 : list.length - 1;
  } else index = (index + step + list.length) % list.length;
  notesReveal(list[index].note.id);
}

function notesReveal(id) {
  const state = FLOW_NOTES_KEY.getState(FLOW.editor.state);
  const range = state && state.ranges.get(id);
  if (!range) return;
  FLOW.editor.commands.setTextSelection(range.from);
  FLOW.editor.view.focus();
  notesFocus(id);
  const scroll = document.getElementById('scroll');
  let top = null;
  try {
    top = FLOW.editor.view.coordsAtPos(range.from).top;
  } catch (error) {
    top = null;
  }
  if (scroll && top !== null) glideScroll(scroll, scrollAt(scroll, top) - scroll.clientHeight * 0.32);
}

function flowWordAt($pos) {
  const parent = $pos.parent;
  if (!parent.isTextblock) return null;
  const text = parent.textBetween(0, parent.content.size, '\ufffc', '\ufffc');
  const word = (ch) => /[\p{L}\p{N}'\u2019-]/u.test(ch || '');
  let a = $pos.parentOffset;
  let b = a;
  while (a > 0 && word(text[a - 1])) a -= 1;
  while (b < text.length && word(text[b])) b += 1;
  if (a === b) return null;
  return { from: $pos.start() + a, to: $pos.start() + b };
}

function flowNoteAdd() {
  if (!FLOW.editor) return;
  const { state } = FLOW.editor;
  let { from, to, empty } = state.selection;
  if (empty) {
    const word = flowWordAt(state.selection.$from);
    if (!word) {
      toast('Select some text first');
      return;
    }
    ({ from, to } = word);
  }
  const { text, at } = flowTextIndex(state.doc);
  const start = notesIndexOf(at, from);
  const end = notesIndexOf(at, to);
  const quote = text.slice(start, end).replace(/\n+$/, '');
  if (!quote.trim()) {
    toast('Select some text first');
    return;
  }
  const last = (localStorage.getItem('studio.note-colour') || '').toLowerCase();
  const colour = /^#[0-9a-f]{6}$/.test(last) && last !== NOTE_YELLOW ? last : '';
  const note = { id: `n${Date.now().toString(36)}${Math.random().toString(36).slice(2, 5)}`, quote, prefix: text.slice(Math.max(0, start - 24), start), suffix: text.slice(start + quote.length, start + quote.length + 24), text: '', made: Date.now(), color: colour, replies: [], done: 0, gone: false, fresh: true };
  notesSnap();
  NOTES.all = [...NOTES.all, note];
  NOTES.fx.set(note.id, 'paint');
  notesFxClear(note.id);
  FLOW.noteOn = note.id;
  notesStyle();
  notesDispatch({ set: { id: note.id, from: at[start], to: at[start + quote.length - 1] + 1 } });
  notesWriteSoon();
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const card = NOTES.cards.get(note.id);
    if (!card) return;
    notesCaret(card.body);
    notesLift(card);
  }));
}

function notesLift(card) {
  const scroll = document.getElementById('scroll');
  const dock = document.getElementById('dock');
  if (!scroll || !dock || !dock.getClientRects().length || card.ty === undefined) return;
  const box = card.el.getBoundingClientRect();
  const under = dock.getBoundingClientRect();
  if (box.right < under.left || box.left > under.right) return;
  const bottom = FLOW.sheet.getBoundingClientRect().top + (card.ty + card.inner.offsetHeight) * (flowSeenZoom() || 1);
  const over = bottom + 14 - under.top;
  if (over > 0) glideScroll(scroll, scroll.scrollTop + scrollUnits(scroll, over));
}

function flowNoteFocus(id, edit = false) {
  notesFocus(id);
  if (!edit) return;
  requestAnimationFrame(() => {
    const card = NOTES.cards.get(id);
    if (!card) return;
    notesCaret(card.body);
    notesLift(card);
  });
}

function notesCaret(el) {
  el.focus({ preventScroll: true });
  const range = document.createRange();
  range.selectNodeContents(el);
  range.collapse(false);
  const sel = window.getSelection();
  sel.removeAllRanges();
  sel.addRange(range);
}

function notesFocus(id) {
  if (FLOW.noteOn === id) return;
  FLOW.noteOn = id;
  NOTES.cards.forEach((card) => {
    const on = card.id === id;
    card.el.classList.toggle('on', on);
    if (!on && card.picking) notesPickClose(card);
  });
  notesStyle();
  flowNotesPlace();
}

function notesStyle() {
  if (!NOTES.style) {
    NOTES.style = h('style', { id: 'noteState' });
    document.head.append(NOTES.style);
  }
  const rules = [];
  const sel = (id) => `.flow-doc .note-mark[data-note="${id}"]`;
  if (FLOW.noteOn) rules.push(`${sel(FLOW.noteOn)} { --nf: 1.75; }`);
  if (NOTES.hot && NOTES.hot !== FLOW.noteOn) rules.push(`${sel(NOTES.hot)} { --nf: 1.55; }`);
  if (NOTES.filter) notesOpen().filter((note) => noteColour(note) !== NOTES.filter).forEach((note) => rules.push(`${sel(note.id)} { --nf: 0; }`));
  NOTES.fading.forEach((id) => rules.push(`${sel(id)} { --nf: 0; }`));
  NOTES.style.textContent = rules.join('\n');
}

function notesHot(id) {
  if (NOTES.hot === id) return;
  NOTES.hot = id;
  NOTES.cards.forEach((card) => card.el.classList.toggle('hot', card.id === id));
  notesStyle();
}

function notesBind() {
  if (NOTES.bound || !FLOW.sheet) return;
  NOTES.bound = true;
  FLOW.sheet.addEventListener('mouseover', (event) => {
    const mark = event.target.closest && event.target.closest('.note-mark');
    const card = event.target.closest && event.target.closest('.note-card');
    notesHot(mark ? mark.dataset.note : card ? card.dataset.id : null);
  });
  FLOW.sheet.addEventListener('mouseleave', () => notesHot(null));
  FLOW.sheet.addEventListener('click', notesTap);
  window.addEventListener('keydown', notesUndoKey, true);
  window.addEventListener('keydown', notesJumpKey, true);
  window.addEventListener('resize', notesPlaceSoon);
  if (FLOW.editor) new ResizeObserver(notesPlaceSoon).observe(FLOW.editor.view.dom);
}

function notesTap(event) {
  if (document.documentElement.classList.contains('phone') || !event.target.closest || !event.target.closest('.flow-doc')) return;
  const picked = FLOW.editor && FLOW.editor.state.selection;
  if (picked && !picked.empty && !picked.node) return;
  const marks = document.elementsFromPoint(event.clientX, event.clientY).filter((el) => el.classList && el.classList.contains('note-mark') && FLOW.sheet.contains(el));
  if (marks.length && FLOW.noteOn !== marks[0].dataset.note) flowNoteFocus(marks[0].dataset.note);
}

function notesHost() {
  const root = document.documentElement.classList;
  if (!root.contains('notes-float') || root.contains('phone')) return FLOW.sheet;
  let host = document.getElementById('noteFloat');
  if (!host) {
    host = h('div', { id: 'noteFloat' });
    document.body.append(host);
  }
  return host;
}

function notesRail() {
  const host = notesHost();
  let rail = NOTES.rail;
  const from = rail && rail.parentElement;
  if (rail && from !== host && (from === FLOW.sheet || (from && from.id === 'noteFloat'))) host.append(rail);
  if (!rail || rail.parentElement !== host) {
    rail = (host === FLOW.sheet && FLOW.sheet.querySelector('.note-rail')) || h('div', { class: 'note-rail', contenteditable: 'false' });
    host.append(rail);
    NOTES.rail = rail;
    rail.style.setProperty('--doc-zoom', flowZoom());
  }
  return rail;
}

function flowNotesPlace() {
  if (!FLOW.root || !FLOW.sheet || !FLOW.editor) return;
  notesBind();
  notesHeaderCheck();
  const rail = notesRail();
  const open = notesOpen();
  if (NOTES.filter && !open.some((note) => noteColour(note) === NOTES.filter)) {
    NOTES.filter = null;
    notesStyle();
  }
  notesLegend(rail, open);
  notesCount();
  const sheetTop = FLOW.sheet.getBoundingClientRect().top;
  const zoom = flowSeenZoom() || 1;
  const items = [];
  const ids = new Set(open.map((note) => note.id));
  const ranges = FLOW_NOTES_KEY.getState(FLOW.editor.state).ranges;
  open.forEach((note) => {
    const mark = FLOW.sheet.querySelector(`.flow-doc .note-mark[data-note="${note.id}"]`);
    const own = !mark && ranges.get(note.id);
    const anchor = mark || (own && [...ranges].filter(([id, range]) => id !== note.id && range.from === own.from && range.to === own.to).map(([id]) => FLOW.sheet.querySelector(`.flow-doc .note-mark[data-note="${id}"]`)).find(Boolean));
    let card = NOTES.cards.get(note.id);
    const shown = anchor && (!NOTES.filter || noteColour(note) === NOTES.filter);
    if (!shown) {
      if (card) notesHide(card);
      return;
    }
    if (!card) card = notesMake(note, rail);
    else if (card.hidden) notesUnhide(card);
    card.el.classList.toggle('on', note.id === FLOW.noteOn);
    items.push({ card, y: (anchor.getBoundingClientRect().top - sheetTop) / zoom });
  });
  NOTES.cards.forEach((card, id) => {
    if (!ids.has(id)) notesDrop(card);
  });
  const occupied = open.length > 0 || Boolean(rail.querySelector('.note-going'));
  FLOW.sheet.classList.toggle('has-notes', occupied);
  if (occupied !== Boolean(FLOW.hadNotes)) {
    FLOW.hadNotes = occupied;
    if (FLOW.sideChanged) FLOW.sideChanged();
  }
  notesLayout(items);
}

function notesLegendTop() {
  const legend = NOTES.legend;
  if (!legend) return 0;
  const bar = document.getElementById('fbar');
  const scroll = document.getElementById('scroll');
  let top = 0;
  if (matchMedia('(pointer: coarse)').matches && legend.parentElement === FLOW.sheet.querySelector(':scope > .note-rail') && bar && bar.dataset.floating && bar.getClientRects().length && scroll) {
    const start = FLOW.sheet.getBoundingClientRect().top + scroll.scrollTop * scrollZoom(scroll);
    top = Math.max(0, Math.ceil((bar.getBoundingClientRect().bottom + 8 - start) / (flowZoom() || 1)));
  }
  const want = top ? `${top}px` : '';
  if (legend.style.marginTop !== want) legend.style.marginTop = want;
  return top;
}

function notesLayout(items) {
  items.sort((a, b) => a.y - b.y || a.card.order - b.card.order);
  const floor = NOTES.legend && NOTES.legend.childElementCount ? notesLegendTop() + NOTES.legend.offsetHeight + NOTE_GAP : 0;
  const goals = items.map((item) => Math.max(floor, item.y - 5));
  const heights = items.map((item) => item.card.inner.offsetHeight);
  const tops = new Array(items.length);
  const focus = items.findIndex((item) => item.card.id === FLOW.noteOn);
  if (focus < 0) {
    let low = floor;
    items.forEach((item, i) => {
      tops[i] = Math.max(goals[i], low);
      low = tops[i] + heights[i] + NOTE_GAP;
    });
  } else {
    tops[focus] = goals[focus];
    for (let i = focus + 1; i < items.length; i += 1) tops[i] = Math.max(goals[i], tops[i - 1] + heights[i - 1] + NOTE_GAP);
    for (let i = focus - 1; i >= 0; i -= 1) tops[i] = Math.min(goals[i], tops[i + 1] - NOTE_GAP - heights[i]);
  }
  items.forEach((item, i) => item.card.el.classList.toggle('level', Math.abs(tops[i] - goals[i]) < 3));
  const changed = items.some((item, i) => item.card.y === undefined || Math.abs(item.card.ty - tops[i]) >= 0.25 || Math.abs(item.card.th - heights[i]) >= 0.25);
  if (!changed) return;
  let far = 0;
  items.forEach((item, i) => {
    const card = item.card;
    if (card.y === undefined) return;
    far = Math.max(far, Math.abs(tops[i] - card.y), Math.abs(heights[i] - card.h));
  });
  const span = motionCalm() ? 0 : Math.min(520, Math.max(220, far * 16));
  const now = performance.now();
  items.forEach((item, i) => {
    const card = item.card;
    card.ty = tops[i];
    card.th = heights[i];
    if (card.y === undefined || !span) {
      card.y = tops[i];
      card.h = heights[i];
      NOTES.moving.delete(card);
      notesPaint(card);
      return;
    }
    card.y0 = card.y;
    card.h0 = card.h;
    card.t0 = now;
    card.span = span;
    if (Math.abs(card.y - card.ty) < 0.05 && Math.abs(card.h - card.th) < 0.05) NOTES.moving.delete(card);
    else NOTES.moving.add(card);
  });
  if (NOTES.moving.size) notesTick();
}

function notesTick() {
  if (NOTES.frame) return;
  const step = (now) => {
    NOTES.frame = 0;
    NOTES.moving.forEach((card) => {
      const p = Math.min(1, Math.max(0, (now - card.t0) / card.span));
      const e = 0.5 - Math.cos(Math.PI * p) / 2;
      card.y = card.y0 + (card.ty - card.y0) * e;
      card.h = card.h0 + (card.th - card.h0) * e;
      notesPaint(card);
      if (p >= 1) NOTES.moving.delete(card);
    });
    if (NOTES.moving.size) NOTES.frame = requestAnimationFrame(step);
  };
  NOTES.frame = requestAnimationFrame(step);
}

function notesPaint(card) {
  card.el.style.top = `${Math.round(card.y * 100) / 100}px`;
  card.el.style.height = `${Math.round(card.h * 100) / 100}px`;
}

function notesMake(note, rail) {
  const el = h('div', { class: 'note-card enter', 'data-id': note.id });
  const inner = h('div', { class: 'note-in' });
  const dot = h('button', { type: 'button', class: 'note-dot' });
  const quote = h('span', { class: 'note-quote' });
  const when = h('span', { class: 'note-when' });
  const done = h('button', { type: 'button', class: 'note-done round small', html: icon('check', 14), title: 'Resolve' });
  const drop = h('button', { type: 'button', class: 'note-del round small danger', html: icon('trash', 13), title: 'Delete' });
  const body = h('div', { class: 'note-body swipe-text', contenteditable: 'true', spellcheck: 'true', role: 'textbox', 'aria-multiline': 'true', 'aria-label': 'Comment', 'data-ph': 'Comment' });
  const replies = h('div', { class: 'note-replies' });
  const reply = h('div', { class: 'note-reply-box swipe-text', contenteditable: 'true', spellcheck: 'true', role: 'textbox', 'aria-label': 'Reply', 'data-ph': 'Reply' });
  const pick = h('div', { class: 'note-pick-slot' });
  inner.append(
    h('div', { class: 'note-top' }, dot, quote, when, drop, done),
    pick,
    h('div', { class: 'note-field' }, body),
    replies,
    h('div', { class: 'note-field note-reply-field' }, reply),
  );
  el.append(inner);
  const card = { id: note.id, el, inner, dot, quote, when, done, drop, body, replies, reply, pick, order: NOTES.all.indexOf(note), picking: false, hidden: false };
  NOTES.cards.set(note.id, card);
  notesFill(card, note);
  el.classList.toggle('on', FLOW.noteOn === note.id);
  el.addEventListener('animationend', (event) => {
    if (event.target === el) el.classList.remove('enter', 'back');
  });
  el.addEventListener('mousedown', (event) => {
    if (event.target.closest('button, [contenteditable]')) return;
    event.preventDefault();
    notesFocus(card.id);
    notesCaret(body);
  });
  body.addEventListener('focus', () => notesFocus(card.id));
  reply.addEventListener('focus', () => notesFocus(card.id));
  body.addEventListener('input', () => {
    const live = noteById(card.id);
    if (!live) return;
    live.text = notesPlain(body);
    if (live.text) delete live.fresh;
    notesWriteSoon();
    flowNotesPlace();
  });
  reply.addEventListener('input', () => flowNotesPlace());
  [body, reply].forEach((field) => {
    field.addEventListener('paste', (event) => {
      event.preventDefault();
      const text = (event.clipboardData && event.clipboardData.getData('text/plain')) || '';
      document.execCommand('insertText', false, text);
    });
    field.addEventListener('keydown', (event) => notesFieldKey(event, card, field));
    field.addEventListener('focusout', () => setTimeout(() => notesLeft(card), 0));
  });
  flowPress(dot, () => {
    notesFocus(card.id);
    if (card.picking) notesPickClose(card);
    else notesPickOpen(card);
  });
  flowPress(done, () => notesResolve(card.id));
  flowPress(drop, () => notesDelete(card.id));
  rail.append(el);
  return card;
}

function notesPlain(el) {
  return el.innerText.replace(/\r/g, '').replace(/\u00a0/g, ' ').replace(/\n+$/, '');
}

function notesFill(card, note) {
  const hex = noteColour(note);
  card.el.style.setProperty('--nc', noteRgb(hex));
  card.dot.title = noteName(hex) || 'Colour';
  card.quote.textContent = note.quote.replace(/\s+/g, ' ').slice(0, 90);
  card.quote.title = note.quote.length > 90 ? note.quote.slice(0, 400) : '';
  card.when.textContent = noteWhen(note.made);
  card.when.title = note.made ? new Date(note.made).toLocaleString() : '';
  if (document.activeElement !== card.body && notesPlain(card.body) !== note.text) card.body.textContent = note.text;
  const sign = JSON.stringify(note.replies);
  if (card.replySign !== sign) {
    const grew = card.replySign !== undefined && note.replies.length > JSON.parse(card.replySign).length;
    card.replySign = sign;
    card.replies.replaceChildren(...note.replies.map((item, index) => {
      const row = h('div', { class: `note-reply${grew && index === note.replies.length - 1 ? ' enter' : ''}` }, h('span', { class: 'note-reply-text', text: item.text }), h('span', { class: 'note-when', text: noteWhen(item.made), title: item.made ? new Date(item.made).toLocaleString() : '' }));
      return row;
    }));
  }
  if (card.picking) notesPickSync(card);
}

function notesFieldKey(event, card, field) {
  event.stopPropagation();
  const mod = event.ctrlKey || event.metaKey;
  if (mod && ['b', 'i', 'u'].includes(event.key.toLowerCase())) {
    event.preventDefault();
    return;
  }
  if (event.key === 'Escape' || (event.key === 'Enter' && mod)) {
    event.preventDefault();
    if (field === card.reply && notesPlain(card.reply).trim() && event.key === 'Enter') notesReply(card);
    notesClose(card);
    return;
  }
  if (event.key === 'Enter' && !event.shiftKey && field === card.reply) {
    event.preventDefault();
    notesReply(card);
    return;
  }
  if (event.key === 'Enter') {
    event.preventDefault();
    document.execCommand('insertLineBreak');
  }
}

function notesReply(card) {
  const note = noteById(card.id);
  const text = notesPlain(card.reply).trim();
  if (!note || !text) return;
  notesSnap();
  note.replies = [...note.replies, { text, made: Date.now() }];
  delete note.fresh;
  card.reply.textContent = '';
  notesFill(card, note);
  notesWriteSoon();
  flowNotesPlace();
}

function notesClose(card) {
  if (card.picking) notesPickClose(card);
  const active = document.activeElement;
  if (active && card.el.contains(active)) active.blur();
  notesFocus(null);
  const state = FLOW_NOTES_KEY.getState(FLOW.editor.state);
  const range = state && state.ranges.get(card.id);
  if (range) FLOW.editor.commands.setTextSelection(range.to);
  FLOW.editor.view.focus();
}

function notesLeft(card) {
  if (!document.hasFocus() || card.el.contains(document.activeElement)) return;
  const note = noteById(card.id);
  notesReply(card);
  if (note && note.fresh && !note.text && !note.replies.length && !note.done) {
    NOTES.all = NOTES.all.filter((item) => item !== note);
    NOTES.undo.pop();
    card.exit = 'delete';
    if (FLOW.noteOn === card.id) FLOW.noteOn = null;
    NOTES.fading.add(card.id);
    notesStyle();
    notesWriteSoon();
    flowNotesPlace();
    setTimeout(() => {
      NOTES.fading.delete(card.id);
      notesStyle();
      notesDispatch({});
    }, motionCalm() ? 0 : 300);
  }
}

function notesFinish(id, kind) {
  const note = noteById(id);
  if (!note) return null;
  const snap = notesSnap();
  const card = NOTES.cards.get(id);
  if (card) card.exit = kind;
  if (FLOW.noteOn === id) FLOW.noteOn = null;
  NOTES.fading.add(id);
  notesStyle();
  setTimeout(() => {
    NOTES.fading.delete(id);
    notesStyle();
    notesDispatch({});
  }, motionCalm() ? 0 : 300);
  return { note, snap };
}

function notesResolve(id) {
  const found = notesFinish(id, 'resolve');
  if (!found) return;
  found.note.done = Date.now();
  delete found.note.fresh;
  notesWriteSoon();
  flowNotesPlace();
  toast('Comment resolved', false, [{ label: 'Undo', run: () => notesRestore(found.snap) }]);
}

function notesDelete(id) {
  const found = notesFinish(id, 'delete');
  if (!found) return;
  NOTES.all = NOTES.all.filter((note) => note !== found.note);
  notesWriteSoon();
  flowNotesPlace();
  if (!found.note.fresh || found.note.text) toast('Comment deleted', false, [{ label: 'Undo', run: () => notesRestore(found.snap) }]);
}

function notesReopen(id) {
  const note = noteById(id);
  if (!note || !note.done || !FLOW.editor) return;
  const range = notesFind(FLOW.editor.state.doc, [note], false).get(id);
  if (!range) {
    toast('That text is no longer in the document');
    return;
  }
  notesSnap();
  note.done = 0;
  note.gone = false;
  NOTES.fx.set(id, 'paint');
  notesFxClear(id);
  notesDispatch({ set: { id, ...range } });
  notesWriteSoon();
  setTimeout(() => notesReveal(id), 30);
}

function notesHide(card) {
  if (card.hidden) return;
  card.hidden = true;
  NOTES.moving.delete(card);
  if (card.picking) notesPickClose(card, true);
  card.el.classList.remove('enter', 'back');
  if (motionCalm()) {
    card.el.classList.add('away');
    return;
  }
  const run = card.el.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateX(10px) scale(0.94)' }], { duration: 200, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' });
  run.onfinish = () => {
    if (card.hidden) card.el.classList.add('away');
    run.cancel();
  };
}

function notesUnhide(card) {
  card.hidden = false;
  card.el.getAnimations().forEach((run) => run.cancel());
  card.el.classList.remove('away', 'back');
  void card.el.offsetWidth;
  card.el.classList.add('back');
}

function notesDrop(card) {
  NOTES.cards.delete(card.id);
  NOTES.moving.delete(card);
  const el = card.el;
  el.classList.add('note-going');
  el.style.pointerEvents = 'none';
  if (motionCalm() || card.hidden) {
    el.remove();
    return;
  }
  const height = el.offsetHeight;
  const frames = card.exit === 'resolve'
    ? [
      { opacity: 1, transform: 'none', height: `${height}px`, offset: 0 },
      { opacity: 1, transform: 'translateX(-2px) scale(1.015)', height: `${height}px`, offset: 0.22 },
      { opacity: 0, transform: 'translateX(22px) scale(0.9)', height: `${Math.min(height, 24)}px`, offset: 1 },
    ]
    : card.exit === 'delete'
      ? [
        { opacity: 1, transform: 'none', filter: 'blur(0)' },
        { opacity: 0, transform: 'scale(0.86)', filter: 'blur(2px)' },
      ]
      : [
        { opacity: 1, transform: 'none' },
        { opacity: 0, transform: 'translateX(-14px) scale(0.92)' },
      ];
  if (card.exit === 'resolve') card.done.classList.add('ticked');
  const run = el.animate(frames, { duration: card.exit === 'resolve' ? 380 : 240, easing: 'cubic-bezier(0.4, 0, 0.2, 1)', fill: 'forwards' });
  run.onfinish = () => {
    el.remove();
    if (!NOTES.cards.size) notesPlaceSoon();
  };
}

function notesPickOpen(card) {
  const note = noteById(card.id);
  if (!note) return;
  card.picking = true;
  card.dot.classList.add('open');
  const box = h('div', { class: 'note-pick' });
  const row = h('div', { class: 'note-dots' });
  const name = h('span', { class: 'note-meaning swipe-text', contenteditable: 'true', spellcheck: 'false', role: 'textbox', 'aria-label': 'Colour meaning', 'data-ph': 'Name' });
  box.append(row, h('div', { class: 'note-field note-meaning-field' }, name));
  card.pickBox = box;
  card.pickRow = row;
  card.pickName = name;
  notesPickSync(card, true);
  notesNameField(name, () => noteColour(noteById(card.id) || note));
  card.pick.replaceChildren(box);
  flowNotesPlace();
}

function notesPickSync(card, fresh = false) {
  const note = noteById(card.id);
  if (!note || !card.pickRow) return;
  const hex = noteColour(note);
  const list = notePalette();
  if (fresh || card.pickRow.childElementCount !== list.length + 1) {
    card.pickRow.replaceChildren(...list.map((value, index) => {
      const button = h('button', { type: 'button', class: 'fdot note-swatch', title: noteName(value) || value, 'data-c': value });
      button.style.setProperty('--dot', value);
      button.style.setProperty('--i', index);
      flowPress(button, () => notesColour(card.id, value));
      return button;
    }), notesPlus(card, list.length));
  }
  [...card.pickRow.querySelectorAll('.note-swatch')].forEach((button) => {
    button.classList.toggle('on', button.dataset.c === hex);
    button.title = noteName(button.dataset.c) || button.dataset.c;
  });
  if (document.activeElement !== card.pickName) card.pickName.textContent = noteName(hex);
  card.pickName.style.setProperty('--nc', noteRgb(hex));
}

function notesPlus(card, index) {
  const plus = h('button', { type: 'button', class: 'fdot note-swatch-add', title: 'Custom colour', html: icon('plus', 13) });
  plus.style.setProperty('--i', index);
  flowPress(plus, () => {
    const note = noteById(card.id);
    if (!note) return;
    let custom = null;
    openColourPop(plus, noteColour(note), (value) => {
      const hex = value.toLowerCase();
      if (!/^#[0-9a-f]{6}$/.test(hex)) return;
      if (custom === hex) return;
      if (custom && !NOTE_PALETTE.some((item) => item[0] === custom)) {
        const kept = NOTES.names[custom] || '';
        delete NOTES.names[custom];
        NOTES.names[hex] = kept;
      } else if (!(hex in NOTES.names) && !NOTE_PALETTE.some((item) => item[0] === hex)) NOTES.names[hex] = '';
      notesColour(card.id, hex, custom !== null);
      custom = hex;
    });
  });
  return plus;
}

function notesColour(id, hex, quiet = false) {
  const note = noteById(id);
  if (!note) return;
  const was = noteColour(note);
  if (!quiet) notesSnap();
  const custom = quiet && !NOTE_PALETTE.some((entry) => entry[0] === was);
  NOTES.all.forEach((item) => {
    if (item === note || (custom && noteColour(item) === was)) item.color = hex;
  });
  if (!quiet && was !== hex) {
    NOTES.fx.set(id, 'paint');
    notesFxClear(id);
  }
  localStorage.setItem('studio.note-colour', hex);
  NOTES.cards.forEach((card) => {
    const live = noteById(card.id);
    if (live) notesFill(card, live);
  });
  notesWriteSoon();
  notesDispatch({});
}

function notesPickClose(card, now = false) {
  if (!card.picking) return;
  card.picking = false;
  card.dot.classList.remove('open');
  const box = card.pickBox;
  card.pickBox = null;
  card.pickRow = null;
  card.pickName = null;
  if (!box) return;
  const drop = () => {
    box.remove();
    notesPlaceSoon();
  };
  if (now || motionCalm()) {
    drop();
    return;
  }
  box.style.pointerEvents = 'none';
  const run = box.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'scale(0.6)' }], { duration: 150, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' });
  run.onfinish = drop;
}

function notesNameField(el, hexOf) {
  let before = '';
  el.addEventListener('focus', () => {
    before = el.textContent;
  });
  el.addEventListener('input', () => {
    const hex = hexOf();
    const text = el.textContent.replace(/\s+/g, ' ').trim().slice(0, 40);
    const builtIn = NOTE_PALETTE.find((item) => item[0] === hex);
    if (builtIn && text === builtIn[1]) delete NOTES.names[hex];
    else NOTES.names[hex] = text;
    NOTES.cards.forEach((card) => {
      const live = noteById(card.id);
      if (live) card.dot.title = noteName(noteColour(live)) || 'Colour';
      if (card.pickRow && card.pickName !== el) notesPickSync(card);
    });
    notesWriteSoon();
    notesLegendSync(el);
  });
  el.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Enter' || event.key === 'Tab') {
      event.preventDefault();
      el.blur();
    } else if (event.key === 'Escape') {
      event.preventDefault();
      el.textContent = before;
      el.dispatchEvent(new Event('input'));
      el.blur();
    }
  });
  el.addEventListener('paste', (event) => {
    event.preventDefault();
    const text = ((event.clipboardData && event.clipboardData.getData('text/plain')) || '').replace(/\s+/g, ' ');
    document.execCommand('insertText', false, text);
  });
  el.addEventListener('blur', () => {
    const hex = hexOf();
    if (!el.textContent.trim()) el.textContent = noteName(hex);
    window.getSelection().removeAllRanges();
  });
}

function notesUsed(open) {
  const counts = new Map();
  open.forEach((note) => counts.set(noteColour(note), (counts.get(noteColour(note)) || 0) + 1));
  return notePalette().filter((hex) => counts.has(hex)).map((hex) => ({ hex, count: counts.get(hex) }));
}

function notesLegend(rail, open) {
  if (!NOTES.legend || NOTES.legend.parentElement !== rail) {
    NOTES.legend = h('div', { class: 'note-legend', id: 'noteLegend' });
    rail.prepend(NOTES.legend);
    NOTES.legendSign = '';
  }
  const used = notesUsed(open);
  const sign = JSON.stringify([used, NOTES.filter]);
  if (sign === NOTES.legendSign) return;
  const editing = NOTES.legend.contains(document.activeElement);
  if (editing) return;
  NOTES.legendSign = sign;
  notesChips(NOTES.legend, used);
}

function notesChips(box, used) {
  const old = new Map([...box.children].map((chip) => [chip.dataset.c, chip]));
  const chips = used.map(({ hex, count }, index) => {
    let chip = old.get(hex);
    if (!chip) {
      const name = h('span', { class: 'note-chip-name swipe-text', contenteditable: 'true', spellcheck: 'false', role: 'textbox', 'aria-label': 'Colour meaning', 'data-ph': 'Name' });
      const dot = h('button', { type: 'button', class: 'note-chip-dot', title: 'Show only these' });
      const num = h('button', { type: 'button', class: 'note-chip-n' });
      chip = h('span', { class: 'note-chip enter', 'data-c': hex }, dot, h('span', { class: 'note-field' }, name), num);
      chip.style.setProperty('--nc', noteRgb(hex));
      chip.style.setProperty('--i', index);
      chip.addEventListener('animationend', () => chip.classList.remove('enter'));
      [dot, num].forEach((button) => flowPress(button, () => notesFilter(chip.dataset.c)));
      notesNameField(name, () => chip.dataset.c);
      chip.nameEl = name;
      chip.numEl = num;
    }
    if (document.activeElement !== chip.nameEl) chip.nameEl.textContent = noteName(hex);
    chip.numEl.textContent = String(count);
    chip.numEl.title = 'Show only these';
    chip.classList.toggle('on', NOTES.filter === hex);
    chip.classList.toggle('off', Boolean(NOTES.filter) && NOTES.filter !== hex);
    return chip;
  });
  box.replaceChildren(...chips);
}

function notesLegendSync(except) {
  document.querySelectorAll('.note-chip').forEach((chip) => {
    if (chip.nameEl && chip.nameEl !== except && document.activeElement !== chip.nameEl) chip.nameEl.textContent = noteName(chip.dataset.c);
  });
  NOTES.legendSign = '';
}

function notesFilter(hex) {
  NOTES.filter = NOTES.filter === hex ? null : hex;
  if (FLOW.noteOn) {
    const note = noteById(FLOW.noteOn);
    if (note && NOTES.filter && noteColour(note) !== NOTES.filter) FLOW.noteOn = null;
  }
  notesStyle();
  NOTES.legendSign = '';
  flowNotesPlace();
  if (FLOW.pop && FLOW.pop.classList.contains('note-list')) notesListFill(FLOW.pop);
}

function notesCount() {
  const dock = document.getElementById('dock');
  if (!NOTES.chip) {
    NOTES.chip = h('button', { type: 'button', id: 'noteCount', class: 'pill quiet small', hidden: true, title: 'Comments (Alt+PgDn)' });
    NOTES.chipSep = h('span', { class: 'sep note-count-sep', hidden: true });
    flowPress(NOTES.chip, () => notesListOpen(NOTES.chip));
  }
  if (dock && NOTES.chip.parentElement !== dock) dock.prepend(NOTES.chip, NOTES.chipSep);
  const chip = NOTES.chip;
  const open = notesOpen().length;
  const show = Boolean(S.name) && FLOW.on && NOTES.all.length > 0;
  if (chip.hidden === show) {
    chip.hidden = !show;
    NOTES.chipSep.hidden = !show;
    if (show) {
      chip.classList.remove('enter');
      void chip.offsetWidth;
      chip.classList.add('enter');
    }
  }
  if (!show) return;
  const was = chip.dataset.n;
  chip.dataset.n = String(open);
  if (!chip.firstChild) chip.innerHTML = `${icon('note', 16)}<span class="note-count-n"></span>`;
  const num = chip.querySelector('.note-count-n');
  if (was !== undefined && Number(was) !== open && typeof countText === 'function') countText(num, Number(was), open);
  else num.textContent = String(open);
}

function notesListOpen(anchor) {
  if (FLOW.pop && FLOW.pop.classList.contains('note-list')) {
    flowPopClose();
    return;
  }
  flowPopClose();
  const box = h('div', { class: 'fmenu note-list' });
  notesListFill(box);
  flowPlacePop(box, anchor);
}

function notesListFill(box) {
  const open = notesOpen();
  const done = NOTES.all.filter((note) => note.done).sort((a, b) => b.done - a.done);
  const parts = [];
  const used = notesUsed(open);
  if (used.length > 1 || NOTES.filter) {
    const legend = h('div', { class: 'note-list-legend' });
    notesChips(legend, used);
    parts.push(legend);
  }
  const order = new Map(notesOrdered().map((item, index) => [item.note.id, index]));
  const shown = open.filter((note) => !NOTES.filter || noteColour(note) === NOTES.filter).sort((a, b) => (order.get(a.id) ?? 1e9) - (order.get(b.id) ?? 1e9));
  shown.forEach((note, index) => {
    const row = h('button', { type: 'button', class: 'frow note-row' }, h('span', { class: 'note-row-dot' }), h('span', { class: 'note-row-main' }, h('span', { class: 'note-row-quote', text: note.quote.replace(/\s+/g, ' ').slice(0, 60) }), h('span', { class: 'note-row-text', text: note.text || ' ' })), h('span', { class: 'frow-hint', text: noteWhen(note.made) }));
    row.style.setProperty('--nc', noteRgb(noteColour(note)));
    row.style.setProperty('--i', index);
    row.addEventListener('mousedown', (event) => {
      event.preventDefault();
      flowPopClose();
      notesReveal(note.id);
    });
    parts.push(row);
  });
  if (!shown.length) parts.push(h('div', { class: 'note-list-empty', text: 'No open comments' }));
  if (done.length) {
    parts.push(h('div', { class: 'note-list-head', text: 'Resolved' }));
    done.slice(0, 30).forEach((note) => {
      const back = h('span', { class: 'note-row-back', html: icon('undo', 14), title: note.gone ? 'The text is gone' : 'Reopen' });
      const row = h('button', { type: 'button', class: `frow note-row done${note.gone ? ' gone' : ''}` }, h('span', { class: 'note-row-dot' }), h('span', { class: 'note-row-main' }, h('span', { class: 'note-row-quote', text: note.quote.replace(/\s+/g, ' ').slice(0, 60) }), h('span', { class: 'note-row-text', text: note.text || ' ' })), back);
      row.style.setProperty('--nc', noteRgb(noteColour(note)));
      row.addEventListener('mousedown', (event) => {
        event.preventDefault();
        if (note.gone && !notesFind(FLOW.editor.state.doc, [note], false).size) {
          toast('That text is no longer in the document');
          return;
        }
        flowPopClose();
        notesReopen(note.id);
      });
      parts.push(row);
    });
  }
  box.replaceChildren(...parts);
}
