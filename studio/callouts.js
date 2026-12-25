const CALLOUT_TONES = [
  { kind: 'box', label: 'Note box', tone: '#141414' },
  { kind: 'tip', label: 'Tip', tone: '#2e7d32' },
  { kind: 'info', label: 'Info', tone: '#1f6fa5' },
  { kind: 'warning', label: 'Warning', tone: '#b26a00' },
  { kind: 'important', label: 'Important', tone: '#b00020' },
];
const CALLOUT_FORMAL = ['definition', 'theorem', 'lemma', 'proposition', 'corollary', 'example', 'remark', 'note', 'proof'];
const CALLOUT_KICK = new Set(['box', 'question', 'tip', 'info', 'warning', 'important', 'abstract', 'steps']);
const CALLOUT_LEAD = new Set(['definition', 'theorem', 'lemma', 'proposition', 'corollary', 'example', 'remark']);
const CALLOUT_DEFAULT = { tip: 'Tip', info: 'Info', warning: 'Warning', important: 'Important', abstract: 'Abstract' };

function calloutKinds(kind) {
  if (CALLOUT_FORMAL.includes(kind)) return CALLOUT_FORMAL.map((name) => ({ kind: name, label: prettyKey(name) }));
  if (kind === 'question' || CALLOUT_TONES.some((item) => item.kind === kind)) return CALLOUT_TONES;
  return [];
}

function calloutSplit(args) {
  const text = String(args || '');
  const found = text.match(/\s*(\{[^{}]*\})\s*$/);
  return found ? { title: text.slice(0, found.index).trim(), tail: found[1] } : { title: text.trim(), tail: '' };
}

function calloutJoin(title, tail) {
  return [String(title || '').replace(/\s+/g, ' ').trim(), tail].filter(Boolean).join(' ');
}

function calloutTitled(kind) {
  return CALLOUT_KICK.has(kind) || CALLOUT_LEAD.has(kind);
}

function calloutHeadGet(head, key) {
  const found = String(head || '').split('\n').find((item) => new RegExp(`^\\s*${key}\\s*:`, 'i').test(item));
  return found === undefined ? null : found.replace(/^[^:]*:\s*/, '').trim();
}

function calloutHeadSet(head, key, value) {
  const rows = head ? head.split('\n') : [];
  const at = rows.findIndex((item) => new RegExp(`^\\s*${key}\\s*:`, 'i').test(item));
  if (at >= 0) {
    if (value) rows[at] = `${key}: ${value}`;
    else rows.splice(at, 1);
  } else if (value) {
    rows.unshift(`${key}: ${value}`);
    if (!rows.some((item) => item.trim() === '---')) rows.push('---');
  }
  return rows.every((item) => item.trim() === '---') ? '' : rows.join('\n');
}

function calloutTitleOf(attrs) {
  const given = calloutHeadGet(attrs.head, 'title');
  return given === null ? calloutSplit(attrs.args).title : given;
}

function calloutWithTitle(attrs, text) {
  if (calloutHeadGet(attrs.head, 'title') !== null) return { ...attrs, head: calloutHeadSet(attrs.head, 'title', text.trim()) };
  return { ...attrs, args: calloutJoin(text, calloutSplit(attrs.args).tail) };
}

function calloutSlot(ph, label) {
  const slot = h('span', { class: 'fcall-title', spellcheck: 'false', role: 'textbox', 'aria-label': label, 'data-ph': ph });
  slot.contentEditable = 'plaintext-only';
  return slot;
}

function calloutEditable(slot, holder, { raw, save, leave }) {
  let before = '';
  slot.addEventListener('focus', () => {
    before = raw();
    if (before && inlinePlain(before) !== before) slot.textContent = before;
    holder.classList.remove('empty');
    holder.classList.add('editing');
    const range = document.createRange();
    range.selectNodeContents(slot);
    range.collapse(false);
    const sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  });
  slot.addEventListener('blur', () => {
    holder.classList.remove('editing');
    const typed = slot.textContent.replace(/\s+/g, ' ').trim();
    if (typed !== before && typed !== inlinePlain(before)) save(typed);
    else leave(false);
  });
  slot.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'a') {
      event.preventDefault();
      const range = document.createRange();
      range.selectNodeContents(slot);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
    } else if (event.key === 'Enter') {
      event.preventDefault();
      leave(true);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      slot.textContent = before;
      leave(true);
    }
  });
  slot.addEventListener('input', () => {
    if (slot.textContent.includes('\n')) slot.textContent = slot.textContent.replace(/\n/g, ' ');
  });
}

function calloutView(node, getPos) {
  let current = node;
  let preview = null;
  const dom = h('div', { class: 'fcall fc-v' });
  const body = h('div', { class: 'fcall-body' });
  const title = calloutSlot('Title', 'Title');
  const word = h('b', { class: 'fcall-word' });
  const paren = h('span', { class: 'fcall-paren' }, h('span', { text: ' (' }), title, h('span', { text: ')' }));
  const head = h('div', { class: 'fcall-head', contenteditable: 'false' });
  const words = calloutSlot('Keywords', 'Keywords');
  const foot = h('div', { class: 'fcall-foot', contenteditable: 'false' }, h('b', { text: 'Keywords:' }), h('span', { text: ' ' }), words);
  const kindBtn = h('button', { type: 'button', tabindex: '-1', class: 'fb-btn fb-kind round small square', html: icon('palette', 15), title: 'Kind' });
  const bar = h(
    'div',
    { class: 'fb-bar', contenteditable: 'false' },
    h('span', { class: 'fb-grip', html: icon('grip', 15), title: 'Drag to move' }),
    kindBtn,
    h('button', { type: 'button', tabindex: '-1', class: 'fb-btn round small square', html: icon('up', 15), title: 'Move up', onmousedown: (event) => flowBtn(event, () => flowMoveNode(getPos(), -1)) }),
    h('button', { type: 'button', tabindex: '-1', class: 'fb-btn round small square', html: icon('down', 15), title: 'Move down', onmousedown: (event) => flowBtn(event, () => flowMoveNode(getPos(), 1)) }),
    h('button', { type: 'button', tabindex: '-1', class: 'fb-btn round small square', html: icon('copy', 15), title: 'Make a copy', onmousedown: (event) => flowBtn(event, () => flowDuplicate(getPos())) }),
    h('button', { type: 'button', tabindex: '-1', class: 'fb-btn round small square danger', html: icon('trash', 15), title: 'Delete', onmousedown: (event) => flowBtn(event, () => flowDelete(getPos())) }),
  );
  bar.querySelector('.fb-grip').addEventListener('pointerdown', (event) => {
    FLOW.handlePos = getPos();
    flowGripDown(event);
  });
  kindBtn.addEventListener('mousedown', (event) => {
    event.preventDefault();
    event.stopPropagation();
    calloutKindPop(kindBtn, { getPos, dom, set: (kind) => {
      preview = kind;
      paint();
    } });
  });
  dom.append(head, body, foot, bar);
  const live = () => {
    const pos = getPos();
    const found = pos == null ? null : FLOW.editor.state.doc.nodeAt(pos);
    return found && found.type.name === 'callout' ? { pos, node: found } : null;
  };
  const put = (attrs) => {
    const hit = live();
    if (hit) FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(hit.pos, null, { ...hit.node.attrs, ...attrs }));
  };
  const toBody = () => {
    const pos = getPos();
    if (pos == null) return;
    const { state } = FLOW.editor;
    FLOW.editor.view.dispatch(state.tr.setSelection(TT.TextSelection.near(state.doc.resolve(pos + 1))));
    FLOW.editor.commands.focus();
  };
  const leave = (move) => {
    paint();
    if (move) toBody();
  };
  const paint = () => {
    const kind = preview || current.attrs.kind;
    const text = calloutTitleOf(current.attrs);
    const keywords = calloutHeadGet(current.attrs.head, 'keywords') || '';
    dom.className = `fcall fc-v fcall-${kind}${preview ? ' previewing' : ''}${dom.classList.contains('has-caret') ? ' has-caret' : ''}`;
    dom.dataset.kind = kind;
    const lead = CALLOUT_LEAD.has(kind);
    const kick = CALLOUT_KICK.has(kind);
    head.hidden = !lead && !kick;
    const busy = document.activeElement === title;
    head.className = `fcall-head ${lead ? 'lead' : 'kick'}${busy ? ' editing' : ''}`;
    if (lead) {
      if (word.parentNode !== head) head.replaceChildren(word, paren, h('span', { class: 'fcall-dot', text: '.' }));
      word.textContent = prettyKey(kind);
    } else if (title.parentNode !== head) head.replaceChildren(title);
    if (!busy) title.textContent = text ? inlinePlain(text) : '';
    title.dataset.ph = CALLOUT_DEFAULT[kind] || 'Title';
    head.classList.toggle('empty', !text && !busy);
    head.classList.toggle('stock', !text && Boolean(CALLOUT_DEFAULT[kind]));
    foot.hidden = kind !== 'abstract';
    kindBtn.hidden = !calloutKinds(current.attrs.kind).length;
    const typing = document.activeElement === words;
    if (!typing) words.textContent = keywords;
    foot.classList.toggle('empty', !keywords && !typing);
  };
  calloutEditable(title, head, {
    raw: () => calloutTitleOf(current.attrs),
    save: (typed) => {
      const hit = live();
      if (!hit) return;
      FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(hit.pos, null, calloutWithTitle(hit.node.attrs, typed)));
      leave(false);
    },
    leave,
  });
  calloutEditable(words, foot, {
    raw: () => calloutHeadGet(current.attrs.head, 'keywords') || '',
    save: (typed) => {
      const hit = live();
      if (hit) put({ head: calloutHeadSet(hit.node.attrs.head, 'keywords', typed) });
      leave(false);
    },
    leave,
  });
  head.addEventListener('mousedown', (event) => {
    if (event.target === title) return;
    event.preventDefault();
    if (!head.classList.contains('lead') || event.target.closest('.fcall-word, .fcall-paren')) title.focus();
  });
  foot.addEventListener('mousedown', (event) => {
    if (event.target === words) return;
    event.preventDefault();
    words.focus();
  });
  paint();
  return {
    dom,
    contentDOM: body,
    update(next) {
      if (next.type !== current.type) return false;
      current = next;
      preview = null;
      paint();
      return true;
    },
    stopEvent: (event) => Boolean(event.target && event.target.closest && event.target.closest('.fcall-head, .fcall-foot, .fb-bar')),
    ignoreMutation: (mutation) => !body.contains(mutation.target),
  };
}

function calloutKindPop(anchor, { getPos, dom, set }) {
  const pos = getPos();
  const live = pos == null ? null : FLOW.editor.state.doc.nodeAt(pos);
  if (!live) return;
  flowPopClose();
  const now = live.attrs.kind === 'question' ? 'box' : live.attrs.kind;
  const menu = h('div', { class: 'fmenu fkind' });
  calloutKinds(now).forEach((item) => {
    const row = h(
      'button',
      { type: 'button', class: `frow${item.kind === now ? ' on' : ''}`, 'data-kind': item.kind },
      item.tone ? h('span', { class: 'fkind-dot', style: `--tone:${item.tone}` }) : null,
      h('span', { class: 'frow-main', text: item.label }),
    );
    row.addEventListener('mouseenter', () => set(item.kind));
    row.addEventListener('mousedown', (event) => {
      event.preventDefault();
      set(null);
      flowPopClose();
      calloutSetKind(getPos(), item.kind);
    });
    menu.append(row);
  });
  menu.addEventListener('mouseleave', () => set(null));
  flowPlacePop(menu, anchor);
  if (FLOW.pop !== menu) return;
  dom.classList.add('picking');
  FLOW.popSave = () => {
    dom.classList.remove('picking');
    set(null);
  };
}

function calloutSetKind(pos, kind) {
  const live = pos == null ? null : FLOW.editor.state.doc.nodeAt(pos);
  if (!live || live.attrs.kind === kind) return;
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(pos, null, { ...live.attrs, kind }));
}

function calloutKindSection(model, range) {
  const now = model.name === 'question' ? 'box' : model.name;
  const list = calloutKinds(now);
  const pick = (kind) => {
    if (kind === model.name) return;
    model.name = kind;
    range.kind = kind;
    commitPanel(150);
    renderPanel();
  };
  if (list === CALLOUT_TONES) {
    return section('Kind', h('div', { class: 'kind-swatches' }, ...list.map((item) => h('button', {
      type: 'button',
      class: `kind-swatch${item.kind === now ? ' on' : ''}`,
      style: `--tone:${item.tone}`,
      title: item.label,
      'aria-label': item.label,
      onclick: () => pick(item.kind),
    }, h('i'), h('span', { text: item.label })))));
  }
  return section(null, line('Kind', h('div', { class: 'field' }, dropdown({ choices: list.map((item) => ({ value: item.kind, label: item.label })), value: now, onPick: pick }))));
}

function calloutTitleLine(model) {
  const split = calloutSplit(model.args);
  return line('Title', plainInput(split.title, (value) => {
    model.args = calloutJoin(value, calloutSplit(model.args).tail);
    commitPanel(600);
  }, CALLOUT_DEFAULT[model.name] || ''));
}

const CAPTION_ABOVE = new Set(['table', 'pipetable', 'code', 'fence', 'run']);
const CAPTION_MEASURE = document.createElement('canvas').getContext('2d');

function captionable(kind) {
  const schema = schemaOf(kind);
  return Boolean(schema && schema.keys && 'caption' in schema.keys && !schema.nocap);
}

function captionModel(src, kind) {
  const model = parseBlock(kind, flowLines(src));
  return model.kind === 'raw' ? null : model;
}

function captionHeight(text, source, width, inset = true) {
  const zoom = Math.max(0.5, Math.min(2, (Number(S.settings && S.settings['font-size']) || 11) / 12));
  const given = Number(S.settings && S.settings['caption-size']);
  const cap = given || 10.5 * zoom;
  const room = Math.max(inset ? 60 : 30, width - (inset ? 2 * 11.34 * zoom : 0));
  const count = (words, size) => {
    CAPTION_MEASURE.font = `${size}pt ${docFont()}`;
    return Math.max(1, Math.ceil((CAPTION_MEASURE.measureText(words).width * 72) / 96 / room));
  };
  let height = count(text, cap) * cap * 1.5;
  if (source) height += 3 + count(`Source: ${inlinePlain(source)}`, cap - 1) * (cap - 1) * 1.4;
  return height;
}

function captionZone(dom, node, getPos) {
  const old = dom.querySelector(':scope > .fb-cap');
  const open = old && FLOW.popAnchor === old;
  if (old) old.remove();
  const kind = node.attrs.kind;
  const crop = dom.querySelector('.fb-crop');
  if (!captionable(kind) || !crop) return;
  const model = captionModel(node.attrs.src, kind);
  if (!model || !captionOn(model)) return;
  const text = rowGet(model, 'caption');
  const source = rowGet(model, 'source');
  const bare = ['figure', 'image', 'code', 'fence', 'run'].includes(kind) && !text;
  const side = captionZoneSide(model, bare);
  const above = side === 'above';
  const beside = side === 'left' || side === 'right';
  const zone = h('div', { class: `fb-cap${bare ? ' empty' : ''}${above ? ' above' : ''}${beside ? ` side side-${side}` : ''}`, contenteditable: 'false', title: 'Caption', 'data-ph': 'Caption', 'data-side': side });
  const k = typeof flowPageK === 'function' ? flowPageK(0) : 1;
  const drawn = document.documentElement.classList.contains('phone') ? 0 : parseFloat(crop.style.width);
  const width = (drawn || crop.offsetWidth) / (FLOW_L * k) || 400;
  const named = typeof captionLabelled !== 'function' || captionLabelled(model);
  const label = `${named ? `${CAPTION_ABOVE.has(kind) && kind !== 'code' && kind !== 'fence' && kind !== 'run' ? 'Table' : 'Figure'} 1: ` : ''}${inlinePlain(text) || 'Caption'}`;
  const tall = bare ? 16 : beside ? captionHeight(label, source, width * CAPTION_COLUMN, false) + 2 : captionHeight(label, source, width);
  zone.style.setProperty('--cap-h', `${Math.max(tall, 14) * FLOW_L * k}px`);
  if (beside && crop.style.width) zone.style.setProperty('--crop-w', crop.style.width);
  zone.addEventListener('mousedown', (event) => {
    event.preventDefault();
    event.stopPropagation();
    captionEdit(getPos(), zone);
  });
  dom.append(zone);
  if (open) {
    zone.classList.add('editing', 'popped');
    FLOW.popAnchor = zone;
    if (FLOW.popFollow) FLOW.popFollow.anchor = zone;
  }
}

const CAPTION_COLUMN = 0.28;

function captionZoneSide(model, bare) {
  const side = typeof captionSideOf === 'function' ? captionSideOf(model) : CAPTION_ABOVE.has(model.kind) ? 'above' : 'below';
  if (side !== 'left' && side !== 'right') return side;
  const wrap = rowGet(model, 'wrap').toLowerCase();
  const full = typeof parseWidth === 'function' && parseWidth(rowGet(model, 'width')) >= 100;
  if (bare || ['code', 'fence', 'run'].includes(model.kind) || full || wrap === 'left' || wrap === 'right' || rowGet(model, 'float')) return 'below';
  return side;
}

function captionSaid(uid) {
  const pos = flowSpotOf(uid);
  const live = pos === null ? null : FLOW.editor.state.doc.nodeAt(pos);
  const model = live && captionModel(live.attrs.src, live.attrs.kind);
  return model ? rowGet(model, 'caption') : null;
}

function captionSet(uid, typed) {
  const pos = flowSpotOf(uid);
  const now = pos === null ? null : FLOW.editor.state.doc.nodeAt(pos);
  if (!now || now.type.name !== 'figureBlock') return;
  const fresh = captionModel(now.attrs.src, now.attrs.kind);
  if (!fresh) return;
  const clean = typed.replace(/\s+/g, ' ').trim();
  if (clean === rowGet(fresh, 'caption')) return;
  rowSet(fresh, 'caption', clean);
  const src = serializeBlock(fresh).join('\n');
  const old = FLOW.crops.get(now.attrs.src);
  if (old) FLOW.crops.set(src, { ...old, stale: true });
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(pos, null, { ...now.attrs, src }));
  if (S.panel && S.panel.range && S.panel.range.uid === now.attrs.uid) {
    const entry = FLOW.map.find((item) => item && item.uid === now.attrs.uid);
    if (entry) openPanel(flowRangeFor(entry));
  }
}

function captionHost(uid) {
  const anchor = () => {
    const dom = flowDomFor(uid);
    return dom ? dom.querySelector(':scope > .fb-cap') || dom : flowCaretAnchor();
  };
  return { place: 'caption', anchor, get: () => captionSaid(uid), set: (text) => captionSet(uid, text), open: (text, caret) => captionEdit(flowSpotOf(uid), anchor(), text, caret) };
}

function captionEdit(pos, anchor, text = null, caret = null) {
  const live = pos == null ? null : FLOW.editor.state.doc.nodeAt(pos);
  if (!live || live.type.name !== 'figureBlock') return;
  const model = captionModel(live.attrs.src, live.attrs.kind);
  if (!model) return;
  const { uid } = live.attrs;
  const value = text === null ? rowGet(model, 'caption') : text;
  const calm = () => {
    if (FLOW.root) FLOW.root.querySelectorAll('.fb-cap.editing').forEach((zone) => zone.classList.remove('editing'));
  };
  anchor.classList.add('editing');
  flowInputPop(anchor, {
    value,
    placeholder: 'Caption',
    multiline: true,
    low: true,
    marks: true,
    caret: caret === null ? value.length : caret,
    preview: flowNotePreview,
    away: () => true,
    cite: (typed, at) => flowFieldCite(captionHost(uid), typed, at),
    citeEdit: (typed, at, src) => flowFieldForm(captionHost(uid), typed, at, src),
    onDone: (typed) => {
      calm();
      captionSet(uid, typed);
      FLOW.editor.view.focus();
    },
  });
  if (FLOW.popAnchor !== anchor) {
    calm();
    return;
  }
  const save = FLOW.popSave;
  FLOW.popSave = () => {
    calm();
    if (save) save();
  };
}
