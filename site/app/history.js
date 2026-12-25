const HIST = { root: null, items: [], picked: null, mode: 'changes', unfold: {}, texts: {}, naming: false, renaming: null, menu: null, seq: 0, shown: null, turning: false, again: false, rush: false, turns: 0, saving: false };

const HIST_SUGGEST = ['Sent for review', 'Before edits', 'First draft', 'Final draft'];
const HIST_GROUP = 15 * 60;

function histWordsOf(text) {
  const parts = text.split(/^---[ \t]*$/m);
  const body = parts.length > 1 ? parts.slice(1).join('---') : text;
  let inside = false;
  let count = 0;
  body.split('\n').forEach((line) => {
    const bare = line.trim();
    if (bare.startsWith(':::')) {
      inside = bare !== ':::';
      return;
    }
    if (/^(%%|\/\/|\$\$)/.test(bare) || (inside && /^[a-z][\w-]*:\s/.test(bare))) return;
    count += (line.match(/[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu) || []).length;
  });
  return count;
}

function histTokens(text) {
  return text.match(/\n|[^\S\n]+|[\p{L}\p{N}_]+(?:['’-][\p{L}\p{N}_]+)*|[^\s\p{L}\p{N}_]/gu) || [];
}

function histMyers(a, b, limit) {
  let start = 0;
  while (start < a.length && start < b.length && a[start] === b[start]) start += 1;
  let endA = a.length;
  let endB = b.length;
  while (endA > start && endB > start && a[endA - 1] === b[endB - 1]) {
    endA -= 1;
    endB -= 1;
  }
  const head = a.slice(0, start).map((v) => ({ t: '=', v }));
  const tail = a.slice(endA).map((v) => ({ t: '=', v }));
  const x0 = a.slice(start, endA);
  const y0 = b.slice(start, endB);
  const n = x0.length;
  const m = y0.length;
  if (!n || !m) return [...head, ...x0.map((v) => ({ t: '-', v })), ...y0.map((v) => ({ t: '+', v })), ...tail];
  const max = n + m;
  const off = max + 1;
  const v = new Int32Array(2 * max + 3);
  const trace = [];
  let found = -1;
  for (let d = 0; d <= Math.min(max, limit); d += 1) {
    trace.push(v.slice(off - d - 1, off + d + 2));
    for (let k = -d; k <= d; k += 2) {
      let x = k === -d || (k !== d && v[off + k - 1] < v[off + k + 1]) ? v[off + k + 1] : v[off + k - 1] + 1;
      let y = x - k;
      while (x < n && y < m && x0[x] === y0[y]) {
        x += 1;
        y += 1;
      }
      v[off + k] = x;
      if (x >= n && y >= m) {
        found = d;
        break;
      }
    }
    if (found >= 0) break;
  }
  if (found < 0) return [...head, ...x0.map((t) => ({ t: '-', v: t })), ...y0.map((t) => ({ t: '+', v: t })), ...tail];
  const ops = [];
  let x = n;
  let y = m;
  for (let d = found; d >= 0; d -= 1) {
    const row = trace[d];
    const at = (k) => row[k + d + 1];
    const k = x - y;
    const prevK = k === -d || (k !== d && at(k - 1) < at(k + 1)) ? k + 1 : k - 1;
    const prevX = d === 0 ? 0 : at(prevK);
    const prevY = prevX - prevK;
    while (x > prevX && y > prevY) {
      ops.push({ t: '=', v: x0[x - 1] });
      x -= 1;
      y -= 1;
    }
    if (d > 0) {
      if (x === prevX) ops.push({ t: '+', v: y0[y - 1] });
      else ops.push({ t: '-', v: x0[x - 1] });
    }
    x = prevX;
    y = prevY;
  }
  return [...head, ...ops.reverse(), ...tail];
}

function histTidy(ops) {
  const out = [];
  let dels = [];
  let adds = [];
  const flush = () => {
    if (dels.length) out.push({ t: '-', v: dels.join('') });
    if (adds.length) out.push({ t: '+', v: adds.join('') });
    dels = [];
    adds = [];
  };
  ops.forEach((op, index) => {
    if (op.t === '-') dels.push(op.v);
    else if (op.t === '+') adds.push(op.v);
    else {
      const next = ops[index + 1];
      if ((dels.length || adds.length) && /^[^\S\n]+$/.test(op.v) && next && next.t !== '=') {
        const toDel = dels.length > 0 || (next.t === '-' && !adds.length);
        const toAdd = adds.length > 0 || (next.t === '+' && !dels.length);
        if (toDel) dels.push(op.v);
        if (toAdd) adds.push(op.v);
        return;
      }
      flush();
      const last = out[out.length - 1];
      if (last && last.t === '=') last.v += op.v;
      else out.push({ t: '=', v: op.v });
    }
  });
  flush();
  return out;
}

function histDiff(before, after) {
  const a = before.split('\n').map((line) => `${line}\n`);
  const b = after.split('\n').map((line) => `${line}\n`);
  const lines = histMyers(a, b, 3000);
  const ops = [];
  let dels = [];
  let adds = [];
  const flush = () => {
    if (dels.length && adds.length) {
      histMyers(histTokens(dels.join('')), histTokens(adds.join('')), 2500).forEach((op) => ops.push(op));
    } else {
      dels.forEach((line) => histTokens(line).forEach((v) => ops.push({ t: '-', v })));
      adds.forEach((line) => histTokens(line).forEach((v) => ops.push({ t: '+', v })));
    }
    dels = [];
    adds = [];
  };
  lines.forEach((op) => {
    if (op.t === '-') dels.push(op.v);
    else if (op.t === '+') adds.push(op.v);
    else {
      flush();
      histTokens(op.v).forEach((v) => ops.push({ t: '=', v }));
    }
  });
  flush();
  return histTidy(ops);
}

function histTitles(text) {
  return text
    .split(/^([ \t]*(?:```|~~~).*)$/m)
    .map((part, at) => (at % 4 ? part : part.replace(/^#{1,6}[ \t]+(.*?)[ \t]*$(\n)?/gm, (line, title, end) => (!end || !title || /[.!?:;]["'\u201d\u2019)\]]*$/.test(title) ? `${title}${end || ''}` : `${title}.${end}`))))
    .join('');
}

function histFriendly(value) {
  const plain = value
    .replace(/\$\$[\s\S]*?\$\$(\s*\{[^{}]*\})?/g, '[Equation]')
    .replace(/\^\[([^\]]*)\]/g, '')
    .replace(/\s*\{#[\w:-]+\}/g, '')
    .replace(/\s*\{(?:nonumber|notoc|samepage|newpage|unnumbered)(?:\s+(?:nonumber|notoc|samepage|newpage|unnumbered))*\}/g, '');
  const lines = histTitles(plain)
    .replace(/^\s*(?:[-*+]|\d+[.)])\s+/gm, '')
    .replace(/^\s*>\s?/gm, '')
    .replace(/\s*\|\s*/g, '  ');
  return inlinePlain(lines, { cites: true, trim: false });
}

function histMarks(segments, side, ranges) {
  let la = 1;
  let lb = 1;
  const spans = segments.map((seg) => {
    const lines = (seg.v.match(/\n/g) || []).length;
    const span = { ...seg, a0: la, b0: lb };
    if (seg.t !== '-') la += lines;
    if (seg.t !== '+') lb += lines;
    span.a1 = seg.t !== '-' ? la : span.a0;
    span.b1 = seg.t !== '+' ? lb : span.b0;
    return span;
  });
  const shown = side === 'after' ? (span) => [span.a0, span.a1] : (span) => [span.b0, span.b1];
  const mine = side === 'after' ? '+' : '-';
  const marks = [];
  (ranges || []).forEach((range) => {
    if (!range || range.kind === 'raw') return;
    const touching = spans.filter((span) => {
      const [from, to] = shown(span);
      return from <= range.end && to >= range.start;
    });
    const kinds = new Set(touching.filter((span) => span.t !== '=' && span.v.trim()).map((span) => (span.t === mine ? 'new' : 'gone')));
    if (!kinds.size) return;
    marks.push({ id: range.id, kind: kinds.size > 1 ? 'both' : [...kinds][0], spans: touching });
  });
  return marks;
}

function histSnippet(spans) {
  const box = h('div', { class: 'hv-diff-text' });
  const changed = spans.map((span, at) => (span.t !== '=' && span.v.trim() ? at : -1)).filter((at) => at >= 0);
  const first = changed[0];
  const last = changed[changed.length - 1];
  const words = (text) => text.split(/(\s+)/);
  spans.forEach((span, at) => {
    let text = histFriendly(span.v).replace(/\s+/g, ' ');
    if (span.t === '=') {
      const parts = words(text);
      if (at < first) text = parts.length > 16 ? `…${parts.slice(-16).join('')}` : text;
      else if (at > last) text = parts.length > 16 ? `${parts.slice(0, 16).join('')}…` : text;
      else if (parts.length > 40) text = `${parts.slice(0, 16).join('')} … ${parts.slice(-16).join('')}`;
      box.append(text);
    } else box.append(h(span.t === '+' ? 'ins' : 'del', { text }));
  });
  return box;
}

function histDiffCard(mark, spans) {
  const scroller = mark.closest('.hv-scroll');
  if (!scroller) return;
  scroller.querySelectorAll('.hv-diff').forEach((old) => old !== mark.card && old.remove());
  if (mark.card && mark.card.isConnected) return;
  const card = h('div', { class: 'hv-diff' }, histSnippet(spans));
  mark.card = card;
  if (typeof docFont === 'function') card.style.fontFamily = docFont();
  scroller.append(card);
  const box = mark.getBoundingClientRect();
  const host = scroller.getBoundingClientRect();
  const width = Math.min(380, host.width - 32);
  card.style.width = `${width}px`;
  card.classList.toggle('long', card.scrollHeight > card.clientHeight + 2);
  const left = Math.min(host.width - width - 16, Math.max(16, box.right - host.left + 14));
  const room = box.right - host.left + 14 + width < host.width - 8;
  card.style.left = `${room ? left : Math.max(16, box.left - host.left + (box.width - width) / 2)}px`;
  card.style.top = `${scroller.scrollTop + (room ? box.top - host.top : box.bottom - host.top + 8)}px`;
  mark.addEventListener('mouseleave', () => {
    card.classList.add('leaving');
    setTimeout(() => card.remove(), 140);
    mark.card = null;
  }, { once: true });
}

function histSheets(data, marks) {
  const pages = data.pages || [];
  const wrap = h('div', { class: 'hv-pages' });
  const margin = typeof marginPt === 'function' ? marginPt() : 72;
  pages.forEach((page, index) => {
    wrap.append(h('div', { class: 'hv-pg', style: `aspect-ratio:${page.w} / ${page.h};--i:${Math.min(index, 6)}` }, h('img', { src: page.url, alt: '', draggable: 'false' })));
  });
  const regions = data.regions || {};
  marks.forEach((mark) => {
    (regions[String(mark.id)] || []).forEach((span) => {
      const sheet = wrap.children[span.page];
      const page = pages[span.page];
      if (!sheet || !page) return;
      const pad = Math.max(0, margin - 10);
      const el = h('i', {
        class: `hv-change ${mark.kind}`,
        style: `top:${((span.y0 - 2) / page.h) * 100}%;height:${((span.y1 - span.y0 + 4) / page.h) * 100}%;left:${(pad / page.w) * 100}%;right:${(pad / page.w) * 100}%`,
      });
      el.addEventListener('mouseenter', () => histDiffCard(el, mark.spans));
      sheet.append(el);
    });
  });
  return wrap;
}

async function histPagesOf(item) {
  if (item.current && !item.name) return { pages: S.pages, regions: S.regions, ranges: S.ranges };
  if (!HIST.pages) HIST.pages = {};
  const { pages } = HIST;
  if (!pages[item.name]) {
    const answer = await api('/api/version_pages', { name: item.name, dpi: S.dpi || 144 });
    if (answer.error) throw new Error(answer.error);
    pages[item.name] = answer;
  }
  return pages[item.name];
}

function histClock(seconds) {
  return dateText(new Date(seconds * 1000), { hour: 'numeric', minute: '2-digit' });
}

function histDay(seconds) {
  const date = new Date(seconds * 1000);
  const today = new Date();
  const start = new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime();
  const that = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  if (that === start) return 'Today';
  if (Math.round((start - that) / 86400000) === 1) return 'Yesterday';
  const options = { weekday: 'short', day: 'numeric', month: 'short' };
  if (date.getFullYear() !== today.getFullYear()) options.year = 'numeric';
  return dateText(date, options);
}

function histWhen(item) {
  return `${histDay(item.time)}, ${histClock(item.time)}`;
}

function histNote(item) {
  if (item.note && item.note.kind === 'before') return 'Before restore';
  if (item.note && item.note.kind === 'restored') return item.note.from ? `Restored from ${histWhen({ time: item.note.from })}` : 'Restored';
  if (item.first) return 'First version';
  return '';
}

function histGroups() {
  const groups = [];
  HIST.items.forEach((item) => {
    const group = groups[groups.length - 1];
    const solo = Boolean(item.current || item.label || item.note || item.first);
    const last = group && group.items[group.items.length - 1];
    if (group && !group.solo && !solo && histDay(last.time) === histDay(item.time) && last.time - item.time < HIST_GROUP) group.items.push(item);
    else groups.push({ items: [item], solo });
  });
  return groups;
}

function histMeta(words, added, removed) {
  const count = Number(words) || 0;
  const meta = h('span', { class: 'hv-meta' }, h('span', { text: `${count.toLocaleString()} ${count === 1 ? 'word' : 'words'}` }));
  if (added) meta.append(h('span', { class: 'hv-plus', text: `+${added.toLocaleString()}` }));
  if (removed) meta.append(h('span', { class: 'hv-minus', text: `−${removed.toLocaleString()}` }));
  return meta;
}

function histRow(item, group, child) {
  const key = item.name || 'current';
  const picked = HIST.picked === key;
  const row = h('div', { class: `hv-row${picked ? ' on' : ''}${child ? ' child' : ''}${item.label ? ' named' : ''}`, 'data-key': key });
  const sum = group && !child ? group.items.reduce((total, one) => [total[0] + (one.added || 0), total[1] + (one.removed || 0)], [0, 0]) : [item.added || 0, item.removed || 0];
  const main = h('button', { type: 'button', class: 'hv-main', onclick: () => histPick(key) });
  const top = h('span', { class: 'hv-top' });
  if (HIST.renaming === key) {
    const input = h('input', { type: 'text', class: 'hv-input', value: item.label || '', placeholder: 'Version name', maxlength: '80', spellcheck: 'false' });
    let done = false;
    const finish = (save) => {
      if (done || HIST.renaming !== key) return;
      done = true;
      HIST.renaming = null;
      if (save && input.value.trim() !== (item.label || '')) histSaveName(item, input.value);
      else histDraw();
    };
    input.addEventListener('keydown', (event) => {
      event.stopPropagation();
      if (event.key === 'Enter') finish(true);
      else if (event.key === 'Escape') finish(false);
    });
    input.addEventListener('blur', () => finish(true));
    row.append(h('div', { class: 'hv-edit' }, input));
    setTimeout(() => {
      input.focus();
      input.select();
    }, 0);
    return row;
  }
  if (item.label) {
    top.append(h('b', { class: 'hv-label', text: item.label }));
    top.append(h('span', { class: 'hv-time', text: histClock(item.time) }));
  } else {
    top.append(h('b', { class: 'hv-time', text: item.current ? 'Current version' : histClock(item.time) }));
    if (item.current && item.time) top.append(h('span', { class: 'hv-time', text: histClock(item.time) }));
  }
  main.append(top, histMeta(item.words, sum[0], sum[1]));
  const note = item.current && item.label ? 'Current version' : histNote(item);
  if (note) main.append(h('span', { class: 'hv-tag', text: note }));
  row.append(main);
  if (group && !child && group.items.length > 1) {
    const open = Boolean(HIST.unfold[key]);
    row.append(h('button', {
      type: 'button',
      class: `pill quiet small hv-fold${open ? ' open' : ''}`,
      title: open ? 'Hide saves' : 'Show saves',
      html: `<span>${group.items.length}</span>${icon('chevron', 14)}`,
      onclick: () => {
        HIST.unfold[key] = !open;
        histDraw();
      },
    }));
  }
  row.append(h('button', { type: 'button', class: 'round small hv-more', title: 'More', html: icon('more', 16), onclick: (event) => histMenu(item, event.currentTarget) }));
  return row;
}

function histMenu(item, anchor) {
  const again = HIST.menu && HIST.menu.parentNode === anchor.closest('.hv-row');
  histCloseMenu();
  if (again) return;
  const key = item.name || 'current';
  const menu = h('div', { class: 'hv-menu' });
  const add = (label, run) => menu.append(h('button', { type: 'button', class: 'list-row', text: label, onclick: () => {
    histCloseMenu();
    run();
  } }));
  add(item.label ? 'Rename' : 'Name this version', () => {
    if (item.current && !item.name) {
      histStartNaming();
      return;
    }
    HIST.renaming = key;
    histDraw();
  });
  if (item.label) add('Remove name', () => histSaveName(item, ''));
  if (!item.current) {
    add('Restore this version', () => histRestore(item));
    add('Make a copy', () => histCopy(item));
  }
  anchor.closest('.hv-row').append(menu);
  HIST.menu = menu;
  const list = HIST.root.querySelector('.hv-list');
  const over = menu.getBoundingClientRect().bottom - list.getBoundingClientRect().bottom;
  if (over > 0) {
    menu.classList.add('up');
  }
  menuGrow(menu, anchor);
}

function histCloseMenu() {
  if (HIST.menu) conceal(HIST.menu, true);
  HIST.menu = null;
}

function histStartNaming() {
  HIST.naming = true;
  histDraw();
}

function histNamer() {
  const input = h('input', { type: 'text', class: 'hv-input', placeholder: 'Version name', maxlength: '80', spellcheck: 'false' });
  const save = () => {
    const label = input.value.trim();
    if (!label) {
      input.focus();
      return;
    }
    histNameCurrent(label);
  };
  input.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Enter') save();
    else if (event.key === 'Escape') {
      HIST.naming = false;
      histDraw();
    }
  });
  const chips = h('div', { class: 'hv-chips' }, HIST_SUGGEST.map((label) => h('button', { type: 'button', class: 'pill soft small hv-chip', text: label, onclick: () => {
    input.value = label;
    input.focus();
  } })));
  const box = h(
    'div',
    { class: 'hv-namer' },
    input,
    chips,
    h('div', { class: 'hv-namer-actions' },
      h('button', { type: 'button', class: 'pill ghost small', text: 'Cancel', onclick: () => {
        HIST.naming = false;
        histDraw();
      } }),
      h('button', { type: 'button', class: 'pill solid small', text: 'Save', onclick: save })),
  );
  setTimeout(() => input.focus(), 0);
  return box;
}

async function histNaming(run) {
  if (HIST.saving) return null;
  HIST.saving = true;
  const button = HIST.root && HIST.root.querySelector('.hv-namer .pill.solid');
  if (button) button.classList.add('busy');
  try {
    return await run();
  } catch (error) {
    toast('The name could not be saved', true);
    return null;
  } finally {
    HIST.saving = false;
    if (button) button.classList.remove('busy');
  }
}

function histNameCurrent(label) {
  return histNaming(async () => {
    const { root } = HIST;
    const still = docStill();
    if (typeof saveNow === 'function') await saveNow();
    if (!still()) return;
    const answer = await api('/api/version_name', { label, current: S.source });
    if (HIST.root !== root) return;
    if (answer.error) {
      toast(answer.error, true);
      return;
    }
    HIST.naming = false;
    await histLoad(answer.versions);
    histDraw();
    histShow();
    toast('Version named');
  });
}

function histSaveName(item, label) {
  return histNaming(async () => {
    const { root } = HIST;
    const answer = await api('/api/version_name', { name: item.name, label });
    if (HIST.root !== root) return;
    if (answer.error) {
      toast(answer.error, true);
      return;
    }
    await histLoad(answer.versions);
    histDraw();
    histShow();
  });
}

function histDraw() {
  if (!HIST.root) return;
  const list = HIST.root.querySelector('.hv-list');
  const scroll = list.scrollTop;
  const old = list.querySelector('.hv-mark');
  const was = old ? { transform: old.style.transform, width: old.style.width, height: old.style.height } : null;
  list.replaceChildren(h('span', { class: 'hv-mark', 'aria-hidden': 'true' }));
  if (HIST.naming) list.append(histNamer());
  let day = null;
  histGroups().forEach((group) => {
    const head = group.items[0];
    const label = histDay(head.time);
    if (label !== day) {
      day = label;
      list.append(h('div', { class: 'hv-day', text: label }));
    }
    list.append(histRow(head, group, false));
    if (group.items.length > 1 && HIST.unfold[head.name || 'current']) {
      group.items.slice(1).forEach((item) => list.append(histRow(item, group, true)));
    }
  });
  if (!HIST.items.length) list.append(h('div', { class: 'hv-empty', text: 'No versions yet' }));
  list.scrollTop = scroll;
  const name = HIST.root.querySelector('.hv-name-now');
  if (name) name.hidden = HIST.naming;
  const mark = list.querySelector('.hv-mark');
  if (was && was.width) {
    mark.classList.add('snap');
    Object.assign(mark.style, was);
    mark.getBoundingClientRect();
    mark.classList.remove('snap');
  }
  histNav(Boolean(was && was.width));
}

function histOrder() {
  return HIST.root ? [...HIST.root.querySelectorAll('.hv-row')].map((row) => row.dataset.key) : [];
}

function histNav(glide) {
  if (!HIST.root) return;
  const list = HIST.root.querySelector('.hv-list');
  const mark = list.querySelector('.hv-mark');
  const row = [...list.querySelectorAll('.hv-row')].find((one) => one.dataset.key === HIST.picked);
  if (mark) {
    mark.hidden = !row;
    if (row) {
      const snap = !glide || pagerCalm();
      if (snap) mark.classList.add('snap');
      mark.style.width = `${row.offsetWidth}px`;
      mark.style.height = `${row.offsetHeight}px`;
      mark.style.transform = `translate(${row.offsetLeft}px, ${row.offsetTop}px)`;
      if (snap) {
        mark.getBoundingClientRect();
        mark.classList.remove('snap');
      }
    }
  }
  const order = histOrder();
  const at = Math.max(0, order.indexOf(HIST.picked));
  const view = HIST.root.querySelector('.hv-view');
  pagerEnds(view, at, order.length);
  const count = view && view.querySelector('.pg-count');
  if (count) {
    count.hidden = order.length < 2;
    pagerRoll(count, at, order.length);
  }
}

function histPick(key, reveal) {
  if (!HIST.root) return;
  HIST.picked = key;
  if (HIST.turning) HIST.rush = true;
  HIST.root.querySelectorAll('.hv-row').forEach((row) => row.classList.toggle('on', row.dataset.key === key));
  histNav(true);
  if (reveal) {
    const row = HIST.root.querySelector(`.hv-row[data-key="${CSS.escape(key)}"]`);
    if (row) row.scrollIntoView({ block: 'nearest', behavior: pagerCalm() ? 'instant' : 'smooth' });
  }
  histShow();
}

function histStep(dir) {
  const order = histOrder();
  const at = order.indexOf(HIST.picked);
  const next = order[at + dir];
  if (at < 0 || next === undefined) {
    histBump(dir);
    return;
  }
  histPick(next, true);
}

function histGoTo(index) {
  const order = histOrder();
  const next = order[Math.max(0, Math.min(order.length - 1, index))];
  if (next !== undefined && next !== HIST.picked) histPick(next, true);
}

function histPaper() {
  return HIST.root && HIST.root.querySelector('.hv-scroll:not(.hv-ghost)');
}

function histLean(px) {
  const paper = histPaper();
  if (!paper || HIST.turning) return;
  const order = histOrder();
  const at = order.indexOf(HIST.picked);
  const end = (px > 0 && at >= order.length - 1) || (px < 0 && at <= 0);
  const shift = pagerCalm() ? 0 : Math.max(-60, Math.min(60, -px * (end ? 0.14 : 0.32)));
  paper.classList.toggle('leaning', shift !== 0);
  paper.style.transform = shift ? `translateX(${shift}px)` : '';
  paper.dataset.lean = String(shift);
}

function histBump(dir) {
  const paper = histPaper();
  if (!paper || HIST.turning) return;
  const from = parseFloat(paper.dataset.lean || '0');
  paper.classList.remove('leaning');
  paper.style.transform = '';
  paper.dataset.lean = '0';
  if (pagerCalm()) return;
  paper.animate([{ transform: `translateX(${from}px)` }, { transform: `translateX(${-dir * 16}px)`, offset: 0.35 }, { transform: 'translateX(0)' }], { duration: 420, easing: 'ease-out' });
}

function histView() {
  const view = h('div', { class: 'hv-view' }, h('div', { class: 'hv-scroll' }));
  const arrows = pagerArrows(view, () => view.querySelector('.hv-scroll:not(.hv-ghost) .hv-pages'), histStep, ['Newer version', 'Older version']);
  view.append(...arrows, pagerCount(0, 1));
  pagerSwipe(view, histStep, histLean);
  return view;
}

async function histText(item) {
  if (item.current && !item.name) return S.source;
  const { texts } = HIST;
  if (texts[item.name] === undefined) {
    const answer = await api('/api/version', { name: item.name });
    if (answer.error) throw new Error(answer.error);
    texts[item.name] = answer.source;
  }
  return texts[item.name];
}

function histCount(segments, kind) {
  return segments.filter((s) => s.t === kind).reduce((total, s) => total + (s.v.match(/[\p{L}\p{N}]+(?:['’-][\p{L}\p{N}]+)*/gu) || []).length, 0);
}

async function histShow() {
  if (!HIST.root) return;
  if (HIST.turning) {
    HIST.again = true;
    return;
  }
  const stage = HIST.root.querySelector('.hv-stage');
  const view = stage.querySelector('.hv-view');
  const item = HIST.items.find((one) => (one.name || 'current') === HIST.picked);
  const seq = (HIST.seq += 1);
  if (!item) {
    stage.querySelectorAll('.hv-bar').forEach((bar) => bar.remove());
    view.querySelector('.hv-scroll:not(.hv-ghost)').replaceChildren();
    HIST.shown = null;
    return;
  }
  let text;
  try {
    text = await histText(item);
  } catch (error) {
    if (seq !== HIST.seq) return;
    stage.querySelectorAll('.hv-bar').forEach((bar) => bar.remove());
    stage.prepend(h('div', { class: 'hv-bar' }, h('div', { class: 'hv-title' }, h('b', { text: 'This version is no longer kept' }))));
    view.querySelector('.hv-scroll:not(.hv-ghost)').replaceChildren();
    HIST.shown = HIST.picked;
    return;
  }
  if (seq !== HIST.seq || !HIST.root) return;
  if (HIST.turning) {
    HIST.again = true;
    return;
  }
  const current = Boolean(item.current);
  const changes = !current && HIST.mode === 'changes';
  const segments = changes ? histDiff(text, S.source) : [{ t: '=', v: text }];
  const title = h('div', { class: 'hv-title' }, h('b', { text: item.label || (current ? 'Current version' : histWhen(item)) }), h('span', { text: item.label || current ? histWhen(item) : `${Number(item.words || 0).toLocaleString()} words` }));
  const bar = h('div', { class: 'hv-bar' }, title);
  if (!current) {
    const toggle = segmented([{ value: 'changes', label: 'Changes since' }, { value: 'plain', label: 'This version' }], HIST.mode, (mode) => {
      if (HIST.mode === mode) return;
      HIST.mode = mode;
      histShow();
    });
    toggle.classList.add('hv-toggle');
    bar.append(toggle);
    if (changes) {
      const added = histCount(segments, '+');
      const removed = histCount(segments, '-');
      bar.append(added || removed
        ? h('div', { class: 'hv-legend' }, added ? h('span', { class: 'hv-plus', text: `+${added.toLocaleString()}`, title: 'Added since' }) : null, removed ? h('span', { class: 'hv-minus', text: `−${removed.toLocaleString()}`, title: 'Removed since' }) : null)
        : h('div', { class: 'hv-legend' }, h('span', { text: 'Same as now' })));
    }
    bar.append(
      h('span', { class: 'hv-grow' }),
      h('button', { type: 'button', class: 'pill ghost', html: `${icon('copy', 15)}<span>Copy</span>`, title: 'Open as a copy', onclick: () => histCopy(item) }),
      h('button', { type: 'button', class: 'pill solid', html: `${icon('undo', 15)}<span>Restore</span>`, title: text === S.source ? 'Same as now' : 'Go back to this version', disabled: text === S.source, onclick: () => histRestore(item) }),
    );
  }
  let data = null;
  try {
    data = changes || current ? { pages: S.pages, regions: S.regions, ranges: S.ranges } : await histPagesOf(item);
  } catch (error) {
    data = null;
  }
  if (seq !== HIST.seq || !HIST.root) return;
  const marks = data && !current ? histMarks(changes ? segments : histDiff(text, S.source), changes ? 'after' : 'before', data.ranges) : [];
  const sheets = data ? histSheets(data, marks) : h('div', { class: 'hv-empty', text: 'This version could not be drawn' });
  const images = [...sheets.querySelectorAll('img')].map((img) => img.decode().catch(() => null));
  await Promise.race([Promise.all(images), new Promise((done) => setTimeout(done, 900))]);
  if (seq !== HIST.seq || !HIST.root) return;
  if (HIST.turning) {
    HIST.again = true;
    return;
  }
  const before = HIST.shown;
  const order = histOrder();
  const from = order.indexOf(before);
  const to = order.indexOf(HIST.picked);
  const old = view.querySelector('.hv-scroll:not(.hv-ghost)');
  const top = old.scrollTop;
  const filled = old.childElementCount > 0;
  const turn = filled && before !== null && before !== HIST.picked && from >= 0 && to >= 0;
  const scroller = h('div', { class: `hv-scroll${turn ? ' still' : ''}` }, sheets);
  stage.querySelectorAll('.hv-bar').forEach((one) => one.remove());
  stage.prepend(bar);
  view.querySelectorAll('.hv-ghost').forEach((one) => one.remove());
  old.replaceWith(scroller);
  HIST.shown = HIST.picked;
  const first = scroller.querySelector('.hv-change');
  if (first) scroller.scrollTop = Math.max(0, first.offsetTop + first.parentNode.offsetTop - 140);
  if (!turn) return;
  const dir = Math.sign(to - from);
  const rush = Boolean(HIST.rush);
  HIST.rush = false;
  HIST.turning = true;
  HIST.turns = (HIST.turns || 0) + 1;
  old.classList.add('hv-ghost');
  old.classList.remove('leaning');
  old.setAttribute('aria-hidden', 'true');
  old.querySelectorAll('.hv-diff').forEach((card) => card.remove());
  scroller.dataset.lean = old.dataset.lean || '0';
  old.style.transform = '';
  view.append(old);
  old.scrollTop = top;
  view.classList.add('turning');
  if (!pagerCalm()) title.animate([{ opacity: 0, transform: `translateX(${dir * 14}px)` }, { opacity: 1, transform: 'none' }], { duration: 280, easing: PAGER_EASE });
  try {
    await pagerMove(old, scroller, dir, Math.abs(to - from) > 1 ? 'far' : 'slide', view.clientWidth, rush);
  } finally {
    old.remove();
    scroller.dataset.lean = '0';
    view.classList.remove('turning');
    HIST.turning = false;
  }
  if (HIST.root && (HIST.again || HIST.shown !== HIST.picked)) {
    HIST.again = false;
    if (HIST.shown !== HIST.picked) HIST.rush = true;
    histShow();
  }
}

async function histRestore(item) {
  const still = docStill();
  if (typeof saveNow === 'function') await saveNow();
  if (!still()) return;
  const answer = await api('/api/version_restore', { name: item.name, current: S.source, page: PING_ID });
  if (!still()) return;
  if (answer.error || typeof answer.source !== 'string') {
    toast(answer.error || 'This version could not be restored', true);
    return;
  }
  closeHistory();
  if (typeof restoreSource === 'function') restoreSource(answer.source);
  else {
    S.source = answer.source;
    schedule(0);
  }
  toast('Version restored', false, [{ label: 'Undo', run: histUnrestore }]);
}

function histUnrestore() {
  if (!S.restored || S.restored.after !== S.source) return;
  const back = S.restored.before;
  restoreSource(back);
  S.restored = null;
}

async function histCopy(item) {
  const { root } = HIST;
  const still = docStill();
  const here = () => still() && HIST.root === root;
  if (typeof settle === 'function') await settle();
  if (!here()) return;
  const state = await api('/api/version_copy', { name: item.name });
  if (!here()) return;
  if (state.error) {
    toast(state.error, true);
    return;
  }
  closeHistory();
  libraryLost();
  load(state);
  toast('Copy opened');
}

async function histLoad(versions) {
  const { root } = HIST;
  const items = (versions || []).map((item) => ({ ...item }));
  if (items.length) {
    try {
      const latest = await histText(items[0]);
      if (latest === S.source) items[0].current = true;
    } catch (error) {
      items.shift();
    }
  }
  if (HIST.root !== root) return;
  if (!items.length || !items[0].current) items.unshift({ name: '', current: true, time: Date.now() / 1000, words: Number(S.words) || histWordsOf(S.source), added: 0, removed: 0 });
  HIST.items = items;
  if (!HIST.items.some((one) => (one.name || 'current') === HIST.picked)) {
    const older = HIST.items.find((one) => !one.current);
    HIST.picked = older ? older.name : HIST.items[0].name || 'current';
  }
}

function histKeys(event) {
  if (!HIST.root) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    event.stopPropagation();
    if (HIST.menu) histCloseMenu();
    else if (HIST.renaming) {
      HIST.renaming = null;
      histDraw();
    } else if (HIST.naming) {
      HIST.naming = false;
      histDraw();
    } else closeHistory();
  } else if (!['INPUT', 'TEXTAREA'].includes(event.target.tagName) && !HIST.renaming && !HIST.naming) {
    const move = pagerKey(event);
    if (!move) return;
    event.preventDefault();
    event.stopPropagation();
    if (move.step) histStep(move.step);
    else histGoTo(move.to === 0 ? 0 : histOrder().length - 1);
  }
}

function histOutside(event) {
  if (HIST.menu && !event.target.closest('.hv-menu, .hv-more')) histCloseMenu();
}

async function openHistory() {
  if (!S.name) return;
  if (S.settingsOpen && typeof closeSettings === 'function') closeSettings();
  if (typeof closeEditor === 'function' && S.edit) closeEditor(true);
  const { token } = MODE;
  const still = docStill();
  const here = () => still() && MODE.token === token;
  if (typeof saveNow === 'function') await saveNow();
  const answer = here() ? await api('/api/versions') : null;
  if (!here()) return;
  if (answer.error) {
    toast(answer.error, true);
    return;
  }
  HIST.texts = {};
  HIST.pages = {};
  HIST.naming = false;
  HIST.renaming = null;
  HIST.shown = null;
  HIST.turning = false;
  HIST.again = false;
  await histLoad(answer.versions);
  if (!here()) return;
  if (!HIST.root) {
    HIST.mode = 'changes';
    HIST.root = h(
      'div',
      { id: 'history' },
      h('section', { class: 'hv-stage' }, histView()),
      h(
        'aside',
        { class: 'hv-sheet' },
        h('div', { class: 'hv-head' }, h('span', { text: 'Version history' }), h('button', { type: 'button', class: 'round', title: 'Close', html: icon('close', 16), onclick: closeHistory })),
        h('div', { class: 'hv-actions' }, h('button', { type: 'button', class: 'pill ghost small hv-name-now', html: `${icon('pin', 15)}<span>Name current version</span>`, onclick: histStartNaming })),
        h('div', { class: 'hv-list' }),
      ),
    );
    document.body.append(HIST.root);
    document.addEventListener('keydown', histKeys, true);
    document.addEventListener('mousedown', histOutside, true);
  }
  histDraw();
  histShow();
}

function closeHistory() {
  if (!HIST.root) return;
  histCloseMenu();
  conceal(HIST.root, true);
  HIST.root = null;
  HIST.seq += 1;
  document.removeEventListener('keydown', histKeys, true);
  document.removeEventListener('mousedown', histOutside, true);
}
