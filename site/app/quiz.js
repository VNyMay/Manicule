const QUIZ_RX = {
  ask: /^(\?{1,3}|\d+[.)])(?:\s+(.*))?$/,
  part: /^#(?:\s+(.*))?$/,
  pick: /^([(\[])([ xX*]?)[)\]](?:\s+(.*))?$/,
  written: /^=\s?(.*)$/,
  space: /^(lines|box)\s*:\s*(\d+)\s*$/i,
  worth: /\s*\[(\d+(?:\.\d+)?)(?:\s*(?:marks?|pts?|points?))?\]\s*$/i,
  more: /^\+\s+(.*)$/,
};
const QUIZ_MODES = [
  { value: 'choice', label: 'One answer' },
  { value: 'ticks', label: 'Several answers' },
  { value: 'written', label: 'Written answer' },
  { value: 'lines', label: 'Lines' },
  { value: 'box', label: 'Empty box' },
  { value: 'none', label: 'No answer space' },
];
const QUIZ_ROMAN = ['i', 'ii', 'iii', 'iv', 'v', 'vi', 'vii', 'viii', 'ix', 'x', 'xi', 'xii', 'xiii', 'xiv', 'xv', 'xvi'];
const QUIZ_ALPHA = 'abcdefghijklmnopqrstuvwxyz';

function quizAsk(depth, mode = 'lines') {
  const item = { kind: 'ask', depth, text: '', worth: '', picks: [], many: false, written: [], space: null, box: 0, mode: 'lines' };
  quizSetMode(item, mode, false);
  return item;
}

function quizHasKids(flow, index) {
  const next = flow[index + 1];
  return Boolean(next) && next.kind === 'ask' && next.depth > flow[index].depth;
}

function quizMode(item, kids) {
  if (item.picks.length) return item.many ? 'ticks' : 'choice';
  if (item.written.length) return 'written';
  if (item.box) return 'box';
  if (item.space === 0 || (kids && item.space === null)) return 'none';
  return 'lines';
}

function quizSetMode(item, mode, kids, size = 4) {
  item.mode = mode;
  if (mode === 'choice' || mode === 'ticks') {
    item.many = mode === 'ticks';
    if (!item.picks.length) item.picks = Array.from({ length: size }, () => ({ on: false, text: '' }));
    if (!item.many) {
      const first = item.picks.findIndex((pick) => pick.on);
      item.picks.forEach((pick, at) => {
        pick.on = at === first;
      });
    }
    item.written = [];
    item.space = null;
    item.box = 0;
    return;
  }
  item.picks = [];
  item.many = false;
  item.written = mode === 'written' ? (item.written.length ? item.written : ['']) : [];
  item.box = mode === 'box' ? item.box || 5 : 0;
  item.space = mode === 'lines' ? item.space || 3 : mode === 'none' && !kids ? 0 : null;
}

function quizRead(lines) {
  const quiz = { intro: [], flow: [] };
  let item = null;
  let deep = -1;
  let last = '';
  lines.forEach((raw) => {
    const text = raw.trim();
    if (!text) {
      last = '';
      return;
    }
    let found = text.match(QUIZ_RX.part);
    if (found) {
      quiz.flow.push({ kind: 'part', text: found[1] || '', notes: [] });
      item = null;
      deep = -1;
      last = '';
      return;
    }
    found = text.match(QUIZ_RX.ask);
    if (found) {
      let ask = found[2] || '';
      const worth = ask.match(QUIZ_RX.worth);
      if (worth) ask = ask.slice(0, worth.index);
      const depth = Math.min(found[1].startsWith('?') ? found[1].length - 1 : 0, deep + 1);
      item = { kind: 'ask', depth, text: ask, worth: worth ? worth[1] : '', picks: [], many: false, written: [], space: null, box: 0, mode: 'lines' };
      quiz.flow.push(item);
      deep = depth;
      last = 'ask';
      return;
    }
    if (!item) {
      const tail = quiz.flow[quiz.flow.length - 1];
      (tail ? tail.notes : quiz.intro).push(text);
      return;
    }
    found = text.match(QUIZ_RX.more);
    if (found) {
      let extra = found[1];
      const worth = extra.match(QUIZ_RX.worth);
      if (worth && !item.worth) {
        item.worth = worth[1];
        extra = extra.slice(0, worth.index);
      }
      item.text += `\n${extra}`;
      last = 'ask';
      return;
    }
    found = text.match(QUIZ_RX.pick);
    if (found) {
      item.picks.push({ on: found[2].trim() !== '', text: found[3] || '' });
      if (found[1] === '[') item.many = true;
      last = 'pick';
      return;
    }
    found = text.match(QUIZ_RX.space);
    if (found) {
      item[found[1].toLowerCase() === 'lines' ? 'space' : 'box'] = Math.min(40, Number(found[2]));
      last = '';
      return;
    }
    found = text.match(QUIZ_RX.written);
    if (found) {
      item.written.push(found[1]);
      last = 'written';
      return;
    }
    if (last === 'pick') item.picks[item.picks.length - 1].text += ` ${text}`;
    else if (last === 'written') item.written[item.written.length - 1] += ` ${text}`;
    else {
      item.text = `${item.text} ${text}`.trim();
      last = 'ask';
    }
  });
  quiz.flow.forEach((entry, index) => {
    if (entry.kind === 'ask') entry.mode = quizMode(entry, quizHasKids(quiz.flow, index));
  });
  return quiz;
}

function quizTidy(flow) {
  let deep = -1;
  flow.forEach((item) => {
    if (item.kind === 'part') {
      deep = -1;
      return;
    }
    item.depth = Math.max(0, Math.min(item.depth, deep + 1, 2));
    deep = item.depth;
  });
}

function quizWrite(quiz) {
  const out = quiz.intro.map((text) => text.trim()).filter(Boolean);
  quizTidy(quiz.flow);
  quiz.flow.forEach((item, index) => {
    if (item.kind === 'ask' && item.mode === 'none') item.space = quizHasKids(quiz.flow, index) ? null : 0;
    if (item.kind === 'part') {
      if (out.length) out.push('');
      out.push(`# ${item.text.trim()}`.trimEnd());
      item.notes.map((text) => text.trim()).filter(Boolean).forEach((text) => out.push(text));
      return;
    }
    if (out.length && !item.depth) out.push('');
    const said = item.text.split('\n').map((text) => text.trim());
    out.push(`${'?'.repeat(item.depth + 1)} ${said[0]}${item.worth ? ` [${item.worth}]` : ''}`.trimEnd());
    said.slice(1).filter(Boolean).forEach((text) => out.push(`+ ${text}`));
    item.picks.forEach((pick) => out.push(`${item.many ? '[' : '('}${pick.on ? 'x' : ' '}${item.many ? ']' : ')'} ${pick.text.trim()}`.trimEnd()));
    item.written.forEach((text) => out.push(`= ${text.trim()}`.trimEnd()));
    if (item.space !== null) out.push(`lines: ${item.space}`);
    if (item.box) out.push(`box: ${item.box}`);
  });
  return out;
}

function quizLabels(flow, start) {
  const count = [start - 1, 0, 0];
  return flow.map((item) => {
    if (item.kind === 'part') return '';
    count[item.depth] += 1;
    for (let depth = item.depth + 1; depth < 3; depth += 1) count[depth] = 0;
    if (!item.depth) return String(count[0]);
    return item.depth === 1 ? QUIZ_ALPHA[(count[1] - 1) % 26] : QUIZ_ROMAN[(count[2] - 1) % QUIZ_ROMAN.length];
  });
}

function quizSpan(flow, index) {
  const item = flow[index];
  let end = index + 1;
  if (item.kind === 'ask') while (end < flow.length && flow[end].kind === 'ask' && flow[end].depth > item.depth) end += 1;
  return end;
}

function quizMove(flow, index, step) {
  const item = flow[index];
  const end = quizSpan(flow, index);
  if (step < 0) {
    if (!index) return index;
    let before = index - 1;
    if (item.kind === 'ask') while (before > 0 && flow[before].kind === 'ask' && flow[before].depth > item.depth) before -= 1;
    flow.splice(before, 0, ...flow.splice(index, end - index));
    return before;
  }
  if (end >= flow.length) return index;
  const next = flow[end];
  const after = item.kind === 'ask' && next.kind === 'ask' && next.depth >= item.depth ? quizSpan(flow, end) : end + 1;
  flow.splice(index + after - end, 0, ...flow.splice(index, end - index));
  return index + after - end;
}

function quizShift(flow, index, step) {
  const end = quizSpan(flow, index);
  for (let at = index; at < end; at += 1) flow[at].depth = Math.max(0, Math.min(2, flow[at].depth + step));
}

function quizRoom(item) {
  if (item.space) return item.space;
  const size = item.written.reduce((sum, text) => sum + text.length, 0);
  return Math.max(2, Math.min(12, Math.ceil(size / 80)));
}

function quizGuess(entries) {
  const flow = [];
  const optionLists = new Set();
  let item = null;
  entries.forEach((entry) => {
    let text = entry.text.replace(/[\u200b\ufeff]/g, '').replace(/\s+/g, ' ').trim();
    if (!text) return;
    if (entry.listed && entry.ordered && !entry.nested && !optionLists.has(entry.group) && item && !item.listed && !item.picks.length) optionLists.add(entry.group);
    const choice = entry.listed && (entry.nested || !entry.ordered || optionLists.has(entry.group));
    const lettered = text.match(/^\(?([A-Ha-h])[.)]\s+(.+)$/);
    const boxed = text.match(/^([\u2610\u2611\u2612\u25cb\u25cf\u25a1\u25a0\u25ef])\s*(.+)$/);
    if (item && (lettered || boxed || choice)) {
      let said = lettered ? lettered[2] : boxed ? boxed[2] : text;
      const ticked = Boolean(boxed && /[\u2611\u2612\u25cf\u25a0]/.test(boxed[1])) || /\s[\u2713\u2714]$/.test(said);
      said = said.replace(/\s[\u2713\u2714]$/, '');
      item.picks.push({ on: ticked, lit: entry.lit, strong: entry.bold, text: said });
      return;
    }
    const worth = text.match(/\s*(?:\[(\d{1,3}(?:\.\d+)?)(?:\s*(?:marks?|pts?|points?))?\]|\((\d{1,3}(?:\.\d+)?)\s*(?:marks?|pts?|points?)\))\s*$/i);
    if (worth) text = text.slice(0, worth.index);
    text = text.replace(/^(?:Q(?:uestion)?\s*)?\d{1,3}\s*[.):]\s*/i, '');
    item = { kind: 'ask', depth: 0, text, worth: worth ? worth[1] || worth[2] : '', picks: [], many: false, written: [], space: null, box: 0, mode: 'lines', listed: Boolean(entry.listed) };
    flow.push(item);
  });
  flow.forEach((ask) => {
    delete ask.listed;
    if (!ask.picks.length) {
      quizSetMode(ask, 'lines', false);
      return;
    }
    const lit = ask.picks.filter((pick) => pick.lit).length;
    const strong = ask.picks.filter((pick) => pick.strong).length;
    ask.picks.forEach((pick) => {
      if (lit && lit < ask.picks.length) pick.on = pick.on || pick.lit;
      else if (!lit && strong && strong < ask.picks.length) pick.on = pick.on || pick.strong;
    });
    ask.picks = ask.picks.map((pick) => ({ on: pick.on, text: pick.text }));
    ask.many = ask.picks.filter((pick) => pick.on).length > 1;
    ask.mode = ask.many ? 'ticks' : 'choice';
  });
  let title = '';
  const rest = flow.slice(1);
  if (rest.length > 1 && !flow[0].picks.length && rest.filter((ask) => ask.picks.length).length > rest.length / 2) title = flow.shift().text;
  return { title, flow };
}

function quizSelected() {
  const { state } = FLOW.editor;
  const { from, to, empty } = state.selection;
  const found = { entries: [], first: null, last: null, odd: false };
  if (empty) return found;
  const fmt = state.schema.marks.fmt;
  const bold = state.schema.marks.bold;
  const read = (block, where = {}) => {
    let size = 0;
    let lit = 0;
    let strong = 0;
    block.forEach((child) => {
      if (!child.isText) return;
      const length = child.text.replace(/[\u200b\ufeff\s]/g, '').length;
      size += length;
      if (child.marks.some((mark) => mark.type === fmt && attrList(mark.attrs.attrs).some((part) => part.key === 'bg' || part.key === 'highlight' || part.flag === 'highlight'))) lit += length;
      if (bold && child.marks.some((mark) => mark.type === bold)) strong += length;
    });
    found.entries.push({ text: block.textContent, lit: size > 0 && lit / size > 0.6, bold: size > 0 && strong / size > 0.6, ...where });
  };
  const walk = (list, depth, group) => list.forEach((entry) => entry.forEach((child) => {
    if (child.isTextblock) read(child, { listed: true, ordered: /ordered/i.test(list.type.name), nested: depth > 0, group });
    else if (/list/i.test(child.type.name)) walk(child, depth + 1, group);
  }));
  state.doc.forEach((node, offset) => {
    const end = offset + node.nodeSize;
    if (end <= from || offset >= to) return;
    if (found.first === null) found.first = offset;
    found.last = end;
    if (node.isTextblock) read(node);
    else if (/list/i.test(node.type.name)) walk(node, 0, offset);
    else found.odd = true;
  });
  return found;
}

function quizCanConvert() {
  if (typeof FLOW === 'undefined' || !FLOW.on || !FLOW.editor) return false;
  const found = quizSelected();
  return !found.odd && found.entries.filter((entry) => entry.text.trim()).length > 1;
}

function quizFromSelection() {
  const found = quizSelected();
  if (found.odd || !found.entries.some((entry) => entry.text.trim())) {
    if (typeof toast === 'function') toast('Select the typed questions first', true);
    return false;
  }
  const quiz = quizGuess(found.entries);
  const plain = (text) => (typeof SPECIAL_CHARS !== 'undefined' ? text.replace(SPECIAL_CHARS, '\\$&') : text);
  quiz.flow.forEach((ask) => {
    ask.text = plain(ask.text);
    ask.picks.forEach((pick) => {
      pick.text = plain(pick.text);
    });
  });
  const lines = [':::quiz', ...(quiz.title ? [`title: ${plain(quiz.title)}`, '---'] : []), ...quizWrite({ intro: [], flow: quiz.flow }), ':::'];
  const { state, view } = FLOW.editor;
  const nodes = [];
  flowDocFrom(flowBlocks(flowWithId(lines), 0)).forEach((node) => nodes.push(node.type.name === 'figureBlock' ? node.type.create({ ...node.attrs, uid: flowNextUid() }) : node));
  if (!nodes.length) return false;
  let tr = state.tr.replaceWith(found.first, found.last, nodes);
  const after = found.first + nodes.reduce((sum, node) => sum + node.nodeSize, 0);
  if (after >= tr.doc.content.size) tr = tr.insert(after, state.schema.nodes.paragraph.create());
  tr = tr.setSelection(TT.NodeSelection.create(tr.doc, found.first));
  FLOW.reveal = { uid: nodes[0].attrs.uid, until: Date.now() + 8000 };
  FLOW.openNext = true;
  view.dispatch(tr.scrollIntoView());
  FLOW.editor.commands.focus();
  flowGlow(found.first);
  return true;
}

function quizArea(value, onInput, hint) {
  const area = h('textarea', { class: 'wrap-text', rows: '1', spellcheck: 'true', placeholder: hint });
  area.value = value;
  const grows = typeof CSS !== 'undefined' && CSS.supports && CSS.supports('field-sizing', 'content');
  const fit = () => {
    if (grows || !area.isConnected || !area.clientWidth) return;
    area.style.height = 'auto';
    area.style.height = `${area.scrollHeight + 2}px`;
  };
  area.addEventListener('input', () => {
    fit();
    onInput(area.value);
  });
  if (!grows) new ResizeObserver(fit).observe(area);
  return area;
}

function quizPanel(model, body) {
  const quiz = quizRead(model.body);
  const list = h('div', { class: 'qz-list' });
  const save = (delay = 450) => {
    model.body = quizWrite(quiz);
    commitPanel(delay);
  };
  const option = (key, value, delay = 150) => {
    rowSet(model, key, value);
    commitPanel(delay);
  };
  const words = (key, hint) => plainInput(rowGet(model, key), (value) => option(key, value.trim(), 500), hint);
  const tool = (name, title, run, off) => h('button', { type: 'button', class: 'qz-tool', title, 'aria-label': title, disabled: off ? '' : null, html: icon(name, 15), onclick: run });
  const count = (label, value, min, max, onChange) => h('div', { class: 'qz-row' }, h('label', { text: label }), stepper({ value, min, max, onChange }));
  let draw = null;
  const change = (focus, fresh) => {
    draw(focus, fresh);
    save(150);
  };

  const tools = (index) => {
    const item = quiz.flow[index];
    const prev = quiz.flow[index - 1];
    const asks = item.kind === 'ask';
    const bar = h('div', { class: 'qz-tools' });
    if (asks) {
      bar.append(
        tool('qzOut', 'Move out', () => {
          quizShift(quiz.flow, index, -1);
          change(`[data-q="${index}"] .qz-ask`);
        }, !item.depth),
        tool('qzIn', 'Make a part', () => {
          quizShift(quiz.flow, index, 1);
          change(`[data-q="${index}"] .qz-ask`);
        }, !prev || prev.kind !== 'ask' || item.depth > prev.depth || item.depth > 1),
      );
    }
    bar.append(
      tool('up', 'Move up', () => {
        const at = quizMove(quiz.flow, index, -1);
        change(`[data-q="${at}"] .qz-ask`);
      }, !index),
      tool('down', 'Move down', () => {
        const at = quizMove(quiz.flow, index, 1);
        change(`[data-q="${at}"] .qz-ask`);
      }, quizSpan(quiz.flow, index) >= quiz.flow.length),
      tool('trash', 'Delete', () => {
        quiz.flow.splice(index, 1);
        change();
      }),
    );
    return bar;
  };

  const picks = (item, index) => {
    const box = h('div', { class: 'qz-picks' });
    const marks = [];
    const paint = () => marks.forEach((mark, at) => {
      mark.classList.toggle('on', item.picks[at].on);
      mark.setAttribute('aria-pressed', String(item.picks[at].on));
    });
    item.picks.forEach((pick, at) => {
      const mark = h('button', { type: 'button', class: `qz-on${item.many ? ' many' : ''}`, title: 'Correct answer', 'aria-label': 'Correct answer', onclick: () => {
        const now = !pick.on;
        if (!item.many) item.picks.forEach((other) => {
          other.on = false;
        });
        pick.on = now;
        paint();
        save(150);
      } });
      marks.push(mark);
      const input = h('input', { type: 'text', class: 'qz-pick', spellcheck: 'false', placeholder: 'Option' });
      input.value = pick.text;
      input.addEventListener('input', () => {
        pick.text = input.value;
        save();
      });
      input.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') {
          event.preventDefault();
          item.picks.splice(at + 1, 0, { on: false, text: '' });
          change(`[data-q="${index}"] .qz-picks > :nth-child(${at + 2}) .qz-pick`);
        } else if (event.key === 'Backspace' && !input.value && item.picks.length > 1) {
          event.preventDefault();
          item.picks.splice(at, 1);
          change(`[data-q="${index}"] .qz-picks > :nth-child(${Math.max(1, at)}) .qz-pick`);
        }
      });
      box.append(h('div', { class: 'qz-pick-row' }, mark, input, h('button', { type: 'button', class: 'qz-x', title: 'Remove', 'aria-label': 'Remove', html: icon('close', 13), onclick: () => {
        item.picks.splice(at, 1);
        change();
      } })));
    });
    paint();
    const more = h('button', { type: 'button', class: 'qz-more', html: `${icon('plus', 13)}<span>Option</span>`, onclick: () => {
      item.picks.push({ on: false, text: '' });
      change(`[data-q="${index}"] .qz-picks > :nth-child(${item.picks.length}) .qz-pick`);
    } });
    return [box, more];
  };

  const askCard = (item, index, label) => {
    const kids = quizHasKids(quiz.flow, index);
    const worth = h('input', { type: 'text', class: 'qz-worth', inputmode: 'decimal', spellcheck: 'false', placeholder: '0', title: 'Marks', 'aria-label': 'Marks' });
    worth.value = item.worth;
    worth.addEventListener('input', () => {
      const clean = worth.value.replace(',', '.').match(/\d+(?:\.\d+)?/);
      item.worth = clean ? clean[0] : '';
      save();
    });
    const ask = quizArea(item.text, (value) => {
      item.text = value;
      save();
    }, item.depth ? 'Part' : 'Question');
    ask.classList.add('qz-ask');
    const kind = dropdown({ choices: QUIZ_MODES, value: item.mode, onPick: (value) => {
      quizSetMode(item, value, kids);
      change();
    } });
    const card = h('div', { class: `qz-card d${item.depth}`, 'data-q': String(index) },
      h('div', { class: 'qz-head' }, h('span', { class: 'qz-mark', text: item.depth ? `(${label})` : `${label}.` }), h('div', { class: 'field qz-kind' }, kind), h('label', { class: 'qz-score' }, worth, h('span', { text: 'marks' }))),
      h('div', { class: 'field' }, ask),
    );
    if (item.mode === 'choice' || item.mode === 'ticks') card.append(...picks(item, index));
    if (item.mode === 'written') {
      card.append(
        h('div', { class: 'field' }, wrapText(item.written.join(' '), (value) => {
          item.written = [value];
          save();
        }, 'Answer')),
        count('Lines', quizRoom(item), 1, 40, (value) => {
          item.space = value;
          save(250);
        }),
      );
    }
    if (item.mode === 'lines') {
      card.append(count('Lines', item.space || 3, 1, 40, (value) => {
        item.space = value;
        save(250);
      }));
    }
    if (item.mode === 'box') {
      card.append(count('Height', item.box || 5, 1, 40, (value) => {
        item.box = value;
        save(250);
      }));
    }
    card.append(tools(index));
    return card;
  };

  const partCard = (item, index) => {
    const name = h('input', { type: 'text', class: 'qz-ask', spellcheck: 'false', placeholder: 'Section' });
    name.value = item.text;
    name.addEventListener('input', () => {
      item.text = name.value;
      save();
    });
    const notes = quizArea(item.notes.join('\n'), (value) => {
      item.notes = value.split('\n');
      save();
    }, 'Instructions');
    return h('div', { class: 'qz-card part', 'data-q': String(index) }, h('div', { class: 'field' }, name), h('div', { class: 'field' }, notes), tools(index));
  };

  draw = (focus, fresh) => {
    quizTidy(quiz.flow);
    const labels = quizLabels(quiz.flow, Number(rowGet(model, 'start', '1')) || 1);
    list.replaceChildren(...quiz.flow.map((item, index) => (item.kind === 'part' ? partCard(item, index) : askCard(item, index, labels[index]))));
    if (fresh !== undefined && list.children[fresh]) list.children[fresh].classList.add('fresh');
    const target = focus ? list.querySelector(focus) : null;
    if (!target) return;
    target.focus({ preventScroll: true });
    (target.closest('.qz-card') || target).scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  };

  const push = (item) => {
    quiz.flow.push(item);
    change(`[data-q="${quiz.flow.length - 1}"] .qz-ask`, quiz.flow.length - 1);
  };
  const adder = (label, run) => h('button', { type: 'button', class: 'qz-add', html: `${icon('plus', 13)}<span>${label}</span>`, onclick: run });
  const lastAsk = () => [...quiz.flow].reverse().find((item) => item.kind === 'ask');
  const like = (depth) => {
    const before = lastAsk();
    const item = quizAsk(depth, 'lines');
    if (before && before.mode !== 'none') quizSetMode(item, before.mode, false, before.picks.length || 4);
    else if (!before) quizSetMode(item, 'choice', false);
    return item;
  };
  const intro = quizArea(quiz.intro.join('\n'), (value) => {
    quiz.intro = value.split('\n');
    save();
  }, 'Instructions');
  const style = rowGet(model, 'style', 'worksheet').trim().toLowerCase() === 'exam' ? 'exam' : 'worksheet';
  const letters = rowGet(model, 'letters', 'A').trim();
  const marked = !['no', 'false', 'off', '0'].includes(rowGet(model, 'marks', 'yes').trim().toLowerCase());
  body.append(
    section(
      null,
      stackLine('', segmented([{ value: 'worksheet', label: 'Worksheet' }, { value: 'exam', label: 'Exam' }], style, (value) => option('style', value === 'worksheet' ? '' : value))),
      line('Show answers', switchField(rowGet(model, 'show', 'answers').trim().toLowerCase() !== 'blank', (on) => option('show', on ? '' : 'blank'))),
    ),
    section('Header', line('Title', words('title', '')), line('Subtitle', words('subtitle', '')), line('Time', words('time', '')), line('Blanks', words('fields', 'Name, Class, Date')), h('div', { class: 'field' }, intro)),
    section('Questions', list, h('div', { class: 'qz-adds' },
      adder('Question', () => push(like(0))),
      adder('Part', () => {
        const before = lastAsk();
        push(like(before ? Math.max(1, before.depth) : 0));
      }),
      adder('Section', () => {
        quiz.flow.push({ kind: 'part', text: '', notes: [] });
        change(`[data-q="${quiz.flow.length - 1}"] .qz-ask`, quiz.flow.length - 1);
      }),
    )),
    section(
      'Options',
      stackLine('Option labels', segmented([{ value: 'A', label: 'A B C' }, { value: 'a', label: 'a b c' }, { value: '1', label: '1 2 3' }, { value: 'none', label: 'None' }], ['A', 'a', '1', 'none'].includes(letters) ? letters : 'A', (value) => option('letters', value === 'A' ? '' : value))),
      line('Columns', stepper({ value: Number(rowGet(model, 'columns', '1')) || 1, min: 1, max: 4, onChange: (value) => option('columns', value === 1 ? '' : String(value), 250) })),
      line('Marks', switchField(marked, (on) => option('marks', on ? '' : 'no'))),
      line('First number', stepper({ value: Number(rowGet(model, 'start', '1')) || 1, min: 1, max: 999, onChange: (value) => {
        option('start', value === 1 ? '' : String(value), 250);
        draw();
      } })),
      line('Colour', colourButton(rowGet(model, 'colour') || rowGet(model, 'color'), (value) => {
        rowSet(model, 'color', '');
        option('colour', value, 250);
      })),
      line('Answer colour', colourButton(rowGet(model, 'answer'), (value) => option('answer', value, 250))),
    ),
  );
  draw();
}
