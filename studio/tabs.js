const TAB_LINE = /^%%\s*tab\s*:\s*(.*?)\s*(?:\{([^{}]*)\})?\s*$/i;
const TAB_EMOJI = ['📄', '📝', '📚', '📖', '🔖', '📌', '📎', '🗂️', '📊', '📈', '🧪', '🔬', '🧮', '🌍', '🏛️', '⚖️', '💡', '❓', '✅', '⭐', '🎯', '🧠', '💬', '✏️', '🔍', '🧩', '🎨', '🎵', '💻', '⚙️', '🕰️', '🌱'];
const TABS = { index: 0, where: {}, closed: new Set(), drag: null, renaming: false, cache: null };

Object.assign(ICON_SET, {
  eyeOff: '<path d="M10.733 5.076a10.744 10.744 0 0 1 11.205 6.575 1 1 0 0 1 0 .696 10.747 10.747 0 0 1-1.444 2.49" /> <path d="M14.084 14.158a3 3 0 0 1-4.242-4.242" /> <path d="M17.479 17.499a10.75 10.75 0 0 1-15.417-5.151 1 1 0 0 1 0-.696 10.75 10.75 0 0 1 4.446-5.143" /> <path d="m2 2 20 20" />',
  smile: '<circle cx="12" cy="12" r="10" /> <path d="M8 14s1.5 2 4 2 4-2 4-2" /> <line x1="9" x2="9.01" y1="9" y2="9" /> <line x1="15" x2="15.01" y1="9" y2="9" />',
  pencil: '<path d="M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z" /> <path d="m15 5 4 4" />',
  printer: '<path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2" /> <path d="M6 9V3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v6" /> <rect x="6" y="14" width="12" height="8" rx="1" />',
  subtab: '<polyline points="15 10 20 15 15 20" /> <path d="M4 4v7a4 4 0 0 0 4 4h12" />',
});

function tabOptions(text) {
  const found = {};
  String(text || '').split(/\s+/).filter(Boolean).forEach((token) => {
    const [key, ...rest] = token.split('=');
    found[key.toLowerCase()] = rest.join('=');
  });
  return {
    level: Math.max(1, Math.min(3, parseInt(found.level, 10) || 1)),
    print: !/^(no|off|false|0)$/i.test(found.print || ''),
    icon: found.icon || '',
    fresh: /^new$/i.test(found.page || ''),
  };
}

function tabLine(tab) {
  const opts = [];
  if (tab.level > 1) opts.push(`level=${tab.level}`);
  if (!tab.print) opts.push('print=no');
  if (tab.icon) opts.push(`icon=${tab.icon}`);
  if (tab.fresh) opts.push('page=new');
  return `%% tab: ${tab.name}${opts.length ? ` {${opts.join(' ')}}` : ''}`;
}

function tabsFrom(all, cut) {
  const tabs = [];
  for (let i = cut + 1; i < all.length; i += 1) {
    const match = all[i].match(TAB_LINE);
    if (match) tabs.push({ line: i, name: match[1].trim() || 'Untitled tab', ...tabOptions(match[2]) });
  }
  let level = 0;
  tabs.forEach((tab, i) => {
    tab.index = i;
    tab.from = tab.line + 1;
    tab.to = i + 1 < tabs.length ? tabs[i + 1].line : all.length;
    tab.level = Math.min(tab.level, level + 1);
    level = tab.level;
  });
  return tabs;
}

function tabsList(source = S.source) {
  const text = source || '';
  if (TABS.cache && TABS.cache.text === text) return TABS.cache.info;
  const all = flowLines(text);
  const cut = flowHeaderCut(all);
  const info = { all, cut, tabs: tabsFrom(all, cut) };
  TABS.cache = { text, info };
  return info;
}

function tabsClamp(count) {
  TABS.index = Math.max(0, Math.min(TABS.index, count - 1));
  return TABS.index;
}

function tabsPart(all, cut) {
  const tabs = tabsFrom(all, cut);
  if (!tabs.length) return null;
  return tabs[Math.max(0, Math.min(TABS.index, tabs.length - 1))];
}

function tabsAt(line) {
  const { tabs } = tabsList();
  return tabs.find((tab) => line - 1 >= tab.line && line - 1 < tab.to) || null;
}

function tabsUnique(name, chunks, self) {
  let out = name;
  let number = 2;
  while (chunks.some((chunk) => chunk !== self && chunk.name.toLowerCase() === out.toLowerCase())) {
    out = `${name} (${number})`;
    number += 1;
  }
  return out;
}

function tabsDocText(doc) {
  const out = [];
  doc.forEach((node) => {
    const lines = flowNodeLines(node);
    if (lines.length) out.push(lines.join('\n'));
  });
  return out.join('\n\n');
}

function tabsCounters() {
  const { all, tabs } = tabsList();
  const key = `${S.source}|${TABS.index}|${(S.settings || {})['heading-numbers']}|${(S.settings || {}).citations}`;
  if (TABS.counted && TABS.counted.key === key) return TABS.counted.value;
  const value = { h1: 0, h2: 0, numbered: false, notes: 0 };
  if (tabs.length) {
    const at = Math.max(0, Math.min(TABS.index, tabs.length - 1));
    const on = !/^(no|off|false)$/i.test(String((S.settings || {})['heading-numbers'] || 'yes'));
    const notes = String((S.settings || {}).citations || '').toLowerCase() === 'chicago-notes';
    tabs.slice(0, at).filter((tab) => tab.print).forEach((tab) => {
      all.slice(tab.from, tab.to).forEach((line) => {
        if (FLOW_COMMENT.test(line)) return;
        value.notes += (line.match(/\^\[/g) || []).length + (line.match(/\[\^[\w-]+\](?!:)/g) || []).length;
        if (notes) value.notes += (line.match(/\[[^\]]*@[\w:-][^\]]*\]/g) || []).length + (line.match(/(?:^|[\s(])@[A-Za-z][\w:-]*/g) || []).length;
        const head = line.match(/^(#{1,2})\s+(.+?)\s*$/);
        if (!head) return;
        const flags = (head[2].match(/\{([^{}]*)\}\s*$/) || ['', ''])[1];
        const title = inlinePlain(head[2]).toLowerCase();
        const skip = /nonumber|unnumbered/.test(flags);
        if (head[1].length === 1) {
          value.numbered = on && !FLOW_END.some((word) => title.startsWith(word)) && !FLOW_FRONT.has(title) && !skip;
          if (value.numbered) {
            value.h1 += 1;
            value.h2 = 0;
          }
        } else if (value.numbered && !skip) value.h2 += 1;
      });
    });
  }
  TABS.counted = { key, value };
  return value;
}

function tabsActive() {
  const { tabs } = tabsList();
  return tabs.length ? tabs[tabsClamp(tabs.length)] : null;
}

function tabsPageless() {
  const tab = tabsActive();
  return Boolean(tab && !tab.print);
}

function tabsEdges() {
  const { tabs } = tabsList();
  if (!tabs.length) return { first: true, last: true };
  const at = tabsClamp(tabs.length);
  return { first: !tabs.slice(0, at).some((tab) => tab.print), last: !tabs.slice(at + 1).some((tab) => tab.print) };
}

function tabsPick() {
  const saved = S.path && flowWhereAll()[S.path];
  TABS.index = saved && Number.isInteger(saved.tab) ? saved.tab : 0;
  TABS.where = {};
  TABS.states = {};
  TABS.renaming = false;
}

function tabsPaintPageless() {
  const view = FLOW.editor.view;
  if (FLOW.gaps) view.dispatch(view.state.tr.setMeta(FLOW_PAGES_KEY, TT.DecorationSet.empty).setMeta('addToHistory', false));
  FLOW.gaps = null;
  FLOW.pageSign = null;
  FLOW.pageInfo = null;
  FLOW.paintSign = null;
  FLOW.front.replaceChildren();
  FLOW.front.hidden = true;
  FLOW.sheet.classList.remove('paged');
  FLOW.sheet.classList.add('pageless');
  FLOW.sheet.style.paddingTop = '';
  const tag = h('button', { type: 'button', class: 'tab-off-tag', html: `${icon('eyeOff', 13)}<span>Not printed</span>`, title: 'This tab is not in the PDF. Click to print it' });
  tag.addEventListener('click', () => tabsSetPrint(TABS.index, true));
  FLOW.marks.replaceChildren(tag);
}

function tabsReload() {
  closePanel();
  flowPopClose();
  if (typeof flowSlashClose === 'function') flowSlashClose();
  FLOW.lastRects = null;
  FLOW.pageInfo = null;
  FLOW.gaps = null;
  FLOW.paintSign = null;
  FLOW.pageSign = null;
  FLOW.pageNodes = null;
  FLOW.marks.replaceChildren();
  FLOW.sheet.classList.remove('paged', 'pageless');
  FLOW.sheet.style.paddingTop = '';
  FLOW.front.replaceChildren();
  const tab = tabsActive();
  flowLoad((tab && TABS.states && TABS.states[tab.name]) || null);
  const restored = FLOW.cameBack;
  if (S.lastSent !== undefined) flowAfterRender(S.lastSent);
  else flowMarkers();
  flowFindSend({ from: 0 });
  renderOutline();
  return restored;
}

function tabsShown(change, way) {
  if (motionCalm() || document.documentElement.classList.contains('lite')) return change();
  let out;
  flipKeyed('#outline .tab-row', 'data-key', () => {
    out = change();
  });
  if (!way || !FLOW.sheet) return out;
  const host = FLOW.sheet.querySelector('.flow-host');
  const before = FLOW.sheet.getAnimations().find((anim) => anim.id === 'tab-turn');
  const frames = [{ transform: `translateX(${way * 28}px)`, easing: MOTION_EASE }, { transform: 'none' }];
  if (before) {
    frames.unshift({ transform: getComputedStyle(FLOW.sheet).transform, easing: 'ease-in-out' });
    frames[1].offset = 0.32;
    before.cancel();
  }
  const timing = { duration: 360, easing: MOTION_EASE };
  FLOW.sheet.getAnimations().filter((anim) => anim.animationName === 'fade-in').forEach((anim) => anim.finish());
  FLOW.sheet.animate(frames, { duration: timing.duration, id: 'tab-turn' });
  if (host) host.animate([{ opacity: 0.78 }, { opacity: 1 }], timing);
  document.querySelectorAll('#outline .tabs-box .ol').forEach((row, index) => row.animate([{ opacity: 0, translate: '-6px 0' }, { opacity: 1, translate: '0 0' }], { duration: 260, delay: Math.min(index, 10) * 16, easing: MOTION_EASE, fill: 'backwards' }));
  return out;
}

function tabsKeep() {
  const tab = tabsActive();
  if (!tab || !FLOW.editor) return;
  TABS.states[tab.name] = FLOW.editor.state;
  TABS.where[tab.name] = { pos: FLOW.editor.state.selection.from, top: $('#scroll').scrollTop };
}

function tabsOpen(index) {
  const { tabs } = tabsList();
  if (!FLOW.editor || !tabs.length) return;
  const target = Math.max(0, Math.min(index, tabs.length - 1));
  if (target === TABS.index) {
    if (!TABS.renaming) FLOW.editor.commands.focus(null, { scrollIntoView: false });
    return;
  }
  flowCommit();
  tabsKeep();
  const way = target > TABS.index ? 1 : -1;
  TABS.index = target;
  const restored = tabsShown(() => tabsReload(), way);
  const keep = TABS.where[tabs[target].name];
  if (keep) {
    if (!restored) FLOW.editor.commands.setTextSelection(Math.min(keep.pos, FLOW.editor.state.doc.content.size - 1));
    FLOW.editor.commands.focus(null, { scrollIntoView: false });
    $('#scroll').scrollTop = keep.top;
  } else flowFocusStart();
  flowRemember();
}

function tabsRevealCaret() {
  const until = Date.now() + 8000;
  const tick = () => {
    if (FLOW.pageInfo && FLOW.lastRects && FLOW.editor) {
      try {
        const scroll = $('#scroll');
        const at = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from).top;
        const box = scroll.getBoundingClientRect();
        if (at < box.top + 40 || at > box.bottom - 40) glideScroll(scroll, scroll.scrollTop + at - box.top - 170);
      } catch (error) {
        return;
      }
      return;
    }
    if (Date.now() < until) setTimeout(tick, 200);
  };
  setTimeout(tick, 200);
}

function tabsShowLine(line) {
  const { tabs } = tabsList();
  const at = tabs.findIndex((tab) => line - 1 >= tab.line && line - 1 < tab.to);
  if (at >= 0 && at !== TABS.index) tabsOpen(at);
}

function tabsTrim(lines) {
  let start = 0;
  let end = lines.length;
  while (start < end && !lines[start].trim()) start += 1;
  while (end > start && !lines[end - 1].trim()) end -= 1;
  return lines.slice(start, end);
}

function tabsModel() {
  flowCommit();
  const { all, cut, tabs } = tabsList();
  if (!tabs.length) {
    const pre = cut >= 0 ? all.slice(0, cut + 1) : [];
    const chunks = [{ name: 'Main', level: 1, print: true, icon: '', body: tabsTrim(all.slice(cut + 1)) }];
    TABS.index = 0;
    return { pre, chunks, open: chunks[0] };
  }
  const pre = all.slice(0, tabs[0].line);
  while (pre.length && !pre[pre.length - 1].trim()) pre.pop();
  const chunks = tabs.map((tab) => ({ name: tab.name, level: tab.level, print: tab.print, icon: tab.icon, fresh: tab.fresh, body: tabsTrim(all.slice(tab.from, tab.to)) }));
  return { pre, chunks, open: chunks[tabsClamp(chunks.length)] };
}

function tabsSubtreeEnd(chunks, index) {
  let end = index + 1;
  while (end < chunks.length && chunks[end].level > chunks[index].level) end += 1;
  return end;
}

function tabsWrite(model, active, undo) {
  tabsKeep();
  const lines = [...model.pre];
  const single = model.chunks.length === 1 && model.chunks[0].name === 'Main' && model.chunks[0].print && !model.chunks[0].icon;
  if (single) {
    if (lines.length && model.chunks[0].body.length) lines.push('');
    lines.push(...model.chunks[0].body);
  } else {
    model.chunks.forEach((chunk) => {
      if (lines.length) lines.push('');
      lines.push(tabLine(chunk));
      if (chunk.body.length) lines.push('', ...chunk.body);
    });
  }
  const look = () => {
    const edges = tabsEdges();
    return `${tabsPageless()}|${edges.first}|${edges.last}`;
  };
  flowHeaderHold(lines, tabsList().cut + 1);
  const wasLook = look();
  const kept = model.chunks.indexOf(active);
  const same = kept >= 0 && active === model.open;
  const way = Math.max(0, kept) < TABS.index ? -1 : 1;
  S.source = `${lines.join('\n')}\n`;
  TABS.index = Math.max(0, kept);
  if (same) {
    schedule(300);
    if (look() !== wasLook) {
      FLOW.lastRects = null;
      FLOW.pageInfo = null;
      FLOW.paintSign = null;
      FLOW.pageSign = null;
      FLOW.marks.replaceChildren();
      FLOW.front.replaceChildren();
      flowMarkers();
    }
    tabsShown(() => renderOutline(), 0);
  } else {
    tabsShown(() => tabsReload(), way);
    schedule(300);
    flowFocusStart();
  }
  flowRemember();
  if (undo) toast(undo.text, false, [{ label: 'Undo', run: undo.run }]);
}

function tabsCurrent(model) {
  return model.open;
}

function tabsAdd(parent = null) {
  const model = tabsModel();
  const names = new Set(model.chunks.map((chunk) => chunk.name.toLowerCase()));
  let number = model.chunks.length + 1;
  while (names.has(`tab ${number}`)) number += 1;
  const chunk = { name: `Tab ${number}`, level: 1, print: true, icon: '', fresh: true, body: [] };
  chunk.name = tabsUnique(chunk.name, model.chunks, chunk);
  let at = model.chunks.length;
  if (parent !== null && model.chunks[parent]) {
    const owner = model.chunks[parent];
    chunk.level = Math.min(3, owner.level + 1);
    chunk.print = owner.print;
    at = tabsSubtreeEnd(model.chunks, parent);
    TABS.closed.delete(owner.name);
  }
  model.chunks.splice(at, 0, chunk);
  if (localStorage.getItem('studio.outline') !== '1') localStorage.setItem('studio.outline', '1');
  tabsWrite(model, chunk);
  requestAnimationFrame(() => tabsRename(at));
}

function tabsDuplicate(index) {
  const model = tabsModel();
  const from = model.chunks[index];
  if (!from) return;
  const copy = { ...from, body: [...from.body] };
  copy.name = tabsUnique(`Copy of ${from.name}`, model.chunks, copy);
  model.chunks.splice(tabsSubtreeEnd(model.chunks, index), 0, copy);
  tabsWrite(model, copy);
}

function tabsDelete(index) {
  const model = tabsModel();
  const end = tabsSubtreeEnd(model.chunks, index);
  if (!model.chunks[index]) return;
  if (end - index >= model.chunks.length) {
    toast('A document needs at least one tab');
    return;
  }
  const name = model.chunks[index].name;
  let active = tabsCurrent(model);
  const gone = model.chunks.slice(index, end);
  const wasOpen = gone.includes(active);
  model.chunks.splice(index, end - index);
  if (wasOpen) active = model.chunks[Math.max(0, index - 1)];
  const restore = () => {
    const now = tabsModel();
    now.chunks.splice(Math.min(index, now.chunks.length), 0, ...gone);
    tabsWrite(now, wasOpen ? gone[0] : now.open);
  };
  tabsWrite(model, active, { text: `Deleted "${name}"${end - index > 1 ? ' and its subtabs' : ''}`, run: restore });
}

function tabsChange(index, change) {
  const model = tabsModel();
  const chunk = model.chunks[index];
  if (!chunk) return;
  change(chunk);
  tabsWrite(model, tabsCurrent(model));
}

function tabsSetPrint(index, on) {
  tabsChange(index, (chunk) => {
    if (chunk.print !== on) chunk.fresh = on && index > 0;
    chunk.print = on;
  });
  toast(on ? 'Tab is printed' : 'Tab is not printed');
  if (on && index === TABS.index) tabsRevealCaret();
}

function tabsSetFresh(index, on) {
  tabsChange(index, (chunk) => {
    chunk.fresh = on;
  });
  FLOW.lastRects = null;
  FLOW.pageSign = null;
}

function tabsSetIcon(index, value) {
  tabsChange(index, (chunk) => {
    chunk.icon = value;
  });
}

function tabsRenameTo(index, name) {
  const model = tabsModel();
  const chunk = model.chunks[index];
  if (!chunk) return;
  const fresh = tabsUnique(name, model.chunks, chunk);
  [TABS.where, TABS.states].forEach((store) => {
    if (store[chunk.name]) {
      store[fresh] = store[chunk.name];
      delete store[chunk.name];
    }
  });
  if (TABS.closed.delete(chunk.name)) TABS.closed.add(fresh);
  chunk.name = fresh;
  tabsWrite(model, model.open);
}

function tabsMove(from, target, mode) {
  const model = tabsModel();
  const chunks = model.chunks;
  const end = tabsSubtreeEnd(chunks, from);
  if (!chunks[from] || !chunks[target] || (target >= from && target < end)) return;
  const active = tabsCurrent(model);
  const moving = chunks.slice(from, end);
  const anchor = chunks[target];
  const rest = chunks.filter((chunk, i) => i < from || i >= end);
  let at = rest.indexOf(anchor);
  let level = anchor.level;
  if (mode === 'after') at = tabsSubtreeEnd(rest, at);
  if (mode === 'inside') {
    at = tabsSubtreeEnd(rest, at);
    level = anchor.level + 1;
    TABS.closed.delete(anchor.name);
  }
  const shift = level - moving[0].level;
  if (Math.max(...moving.map((chunk) => chunk.level)) + shift > 3) {
    toast('Tabs can only go three levels deep');
    return;
  }
  moving.forEach((chunk) => {
    chunk.level = Math.max(1, chunk.level + shift);
  });
  rest.splice(at, 0, ...moving);
  model.chunks = rest;
  tabsWrite(model, active);
}

function tabsRename(index) {
  const row = $('#outline').querySelector(`.tab-row[data-i="${index}"]`);
  const name = row && row.querySelector('.tab-name');
  if (!name) return;
  const old = name.textContent;
  const input = h('input', { class: 'tab-rename', maxlength: '80', spellcheck: 'false' });
  input.value = old;
  name.replaceWith(input);
  TABS.renaming = true;
  input.focus();
  input.select();
  let done = false;
  const finish = (save) => {
    if (done) return;
    done = true;
    TABS.renaming = false;
    const at = tabsSeat(old, index);
    TABS.settle = { index: at, until: performance.now() + 900 };
    const value = input.value.replace(/[{}\r\n]/g, '').replace(/\s+/g, ' ').trim();
    if (save && value && value !== old && at >= 0) tabsRenameTo(at, value);
    else renderOutline();
  };
  input.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Enter') {
      event.preventDefault();
      finish(true);
      FLOW.editor.commands.focus(null, { scrollIntoView: false });
    } else if (event.key === 'Escape') {
      event.preventDefault();
      finish(false);
      FLOW.editor.commands.focus(null, { scrollIntoView: false });
    }
  });
  ['mousedown', 'click', 'dblclick'].forEach((type) => input.addEventListener(type, (event) => event.stopPropagation()));
  input.addEventListener('blur', () => finish(true));
}

function tabsEmoji(index, anchor) {
  const { name } = tabsList().tabs[index] || {};
  const mark = (value) => {
    const at = tabsSeat(name, index);
    if (at >= 0) tabsSetIcon(at, value);
  };
  const grid = h('div', { class: 'fmenu tab-emoji' });
  TAB_EMOJI.forEach((emoji) => {
    const cell = h('button', { type: 'button', class: 'tab-emo', text: emoji });
    cell.addEventListener('mousedown', (event) => {
      event.preventDefault();
      flowPopClose();
      mark(emoji);
    });
    grid.append(cell);
  });
  const clear = h('button', { type: 'button', class: 'frow tab-emo-clear', text: 'Use the page icon' });
  clear.addEventListener('mousedown', (event) => {
    event.preventDefault();
    flowPopClose();
    mark('');
  });
  grid.append(clear);
  flowPlacePop(grid, anchor);
}

function tabsSeat(name, index) {
  const { tabs } = tabsList();
  return tabs.length ? tabs.findIndex((tab) => tab.name === name) : index;
}

function tabsMenu(index, anchor) {
  const { tabs } = tabsList();
  const tab = tabs[index] || { level: 1, print: true, icon: '' };
  const act = (run) => () => {
    const at = tabsSeat(tab.name, index);
    if (at >= 0) run(at);
  };
  flowMenu(anchor, [
    { label: 'Rename', icon: 'pencil', run: act((at) => requestAnimationFrame(() => tabsRename(at))) },
    { label: tab.icon ? 'Change emoji' : 'Choose emoji', icon: 'smile', run: act((at) => requestAnimationFrame(() => tabsEmoji(at, anchor))) },
    ...(tab.level < 3 ? [{ label: 'Add subtab', icon: 'subtab', run: act((at) => tabsAdd(at)) }] : []),
    { label: 'Make a copy', icon: 'copy', run: act(tabsDuplicate) },
    { label: 'Print this tab', icon: 'printer', cls: 'sep-top', check: tab.print, run: act((at) => tabsSetPrint(at, !tab.print)) },
    ...(tab.print && index > 0 ? [{ label: 'Start on a new page', icon: 'pagebreak', check: Boolean(tab.fresh), run: act((at) => tabsSetFresh(at, !tab.fresh)) }] : []),
    { label: 'Delete', icon: 'trash', danger: true, run: act(tabsDelete) },
  ]);
}

function tabsRow(tab, index, active, kids, closed, box) {
  const settle = TABS.settle && TABS.settle.index === index && performance.now() < TABS.settle.until;
  const row = h('div', { class: `tab-row${index === active ? ' now' : ''}${tab.print ? '' : ' off'}${settle ? ' settle' : ''}`, 'data-i': String(index), 'data-key': tab.name, 'data-level': String(tab.level), role: 'button', tabindex: '0' });
  row.style.paddingLeft = `${10 + (tab.level - 1) * 18}px`;
  const turn = TABS.turned && TABS.turned.path === S.path && TABS.turned.name === tab.name && TABS.turned.closed === closed ? performance.now() - TABS.turned.at : -1;
  const turned = turn >= 0 && turn < 400;
  const twist = h('button', { type: 'button', class: `tab-twist${kids ? '' : ' none'}${closed ? ' closed' : ''}${turned ? (closed ? ' turn-shut' : ' turn-open') : ''}`, tabindex: '-1', html: kids ? icon('chevron', 14) : '' });
  if (turned && turn > 0) twist.style.animationDelay = `${-turn}ms`;
  twist.addEventListener('click', (event) => {
    event.stopPropagation();
    if (!kids) return;
    if (closed) TABS.closed.delete(tab.name);
    else TABS.closed.add(tab.name);
    TABS.turned = { path: S.path, name: tab.name, closed: !closed, at: performance.now() };
    renderOutline();
  });
  const mark = h('span', { class: 'tab-icon' });
  if (tab.icon) mark.textContent = tab.icon;
  else mark.innerHTML = icon('file', 16);
  const name = h('span', { class: 'tab-name', text: tab.name });
  row.append(twist, mark, name);
  if (!tab.print) {
    const off = h('button', { type: 'button', class: 'tab-off round', html: icon('eyeOff', 13), title: 'Not printed. Click to print it', tabindex: '-1' });
    off.addEventListener('click', (event) => {
      event.stopPropagation();
      tabsSetPrint(index, true);
    });
    row.append(off);
  }
  const more = h('button', { type: 'button', class: 'tab-more round', html: icon('more', 16), 'aria-label': 'Tab options', tabindex: '-1' });
  more.addEventListener('mousedown', (event) => {
    event.preventDefault();
    event.stopPropagation();
    tabsMenu(index, more);
  });
  more.addEventListener('click', (event) => event.stopPropagation());
  row.append(more);
  row.addEventListener('click', (event) => {
    if (event.detail > 1 || TABS.renaming) return;
    tabsGo(index, box);
  });
  row.addEventListener('mousedown', (event) => {
    if (event.detail !== 2 || event.button !== 0 || event.target.closest('button, input')) return;
    event.preventDefault();
    tabsFlush();
    requestAnimationFrame(() => tabsRename(index));
  });
  row.addEventListener('keydown', (event) => {
    if (event.target !== row || TABS.renaming) return;
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      tabsGo(index, box);
    } else if (event.key === 'F2') {
      event.preventDefault();
      tabsRename(index);
    } else if (event.key === 'ContextMenu' || (event.shiftKey && event.key === 'F10')) {
      event.preventDefault();
      tabsMenu(index, more);
    }
  });
  if (!tab.implicit) {
    liftPress(row, (event) => {
      if (event.target.closest('button')) return;
      return liftDown(event, row, {
        rows: () => [...box.querySelectorAll('.tab-row')],
        scroller: () => flowScrollParent(box),
        nest: (el, part) => part > 0.3 && part < 0.7 && Number(el.dataset.level) < 3,
        onDrop: ({ from, slot, into }) => {
          const rows = [...box.querySelectorAll('.tab-row')].map((el) => tabsSeat(el.dataset.key, Number(el.dataset.i)));
          const source = rows[from];
          if (into != null) return tabsMove(source, rows[into], 'inside');
          if (slot < rows.length) return tabsMove(source, rows[slot], 'before');
          tabsMove(source, rows[rows.length - 1], 'after');
        },
      });
    });
  }
  return row;
}

function tabsLight(box, target) {
  const rows = [...box.querySelectorAll('.tab-row')];
  const lit = rows.filter((row) => Number(row.dataset.i) <= target).pop();
  rows.forEach((row) => {
    const on = row === lit;
    if (on === row.classList.contains('now')) return;
    row.classList.remove('arrive', 'leave');
    row.style.transition = 'none';
    row.classList.toggle('now', on);
    void row.offsetWidth;
    row.style.transition = '';
  });
}

function tabsGo(index, box) {
  const { tabs } = tabsList();
  const target = Math.max(0, Math.min(index, tabs.length - 1));
  if (!FLOW.editor || !tabs.length || target === TABS.index) {
    if (TABS.going != null) tabsLight(box, target);
    TABS.going = null;
    TABS.lit = null;
    tabsOpen(index);
    return;
  }
  tabsLight(box, target);
  TABS.lit = { path: S.path, index: target, at: performance.now() };
  TABS.going = tabs[target].name;
  requestAnimationFrame(() => setTimeout(tabsFlush));
}

function tabsFlush() {
  const target = TABS.going == null ? -1 : tabsSeat(TABS.going, 0);
  TABS.going = null;
  if (target >= 0) tabsOpen(target);
}

function tabsPanel(headings) {
  const { tabs } = tabsList();
  const shown = tabs.length ? tabs : [{ index: 0, name: 'Main', level: 1, print: true, icon: '', implicit: true }];
  const active = tabs.length ? tabsClamp(tabs.length) : 0;
  const was = TABS.was && TABS.was.path === S.path ? TABS.was.index : undefined;
  TABS.was = { path: S.path, index: active };
  const lit = Boolean(TABS.lit && TABS.lit.path === S.path && TABS.lit.index === active && performance.now() - TABS.lit.at < 1500);
  if (lit) TABS.lit = null;
  const box = h('div', { class: 'outline-list tabs-box' });
  if (shown.length < 2 && shown[0].print) {
    box.append(headings || h('div', { class: 'empty', text: 'No headings yet' }));
    return box;
  }
  let hideBelow = Infinity;
  let holder = null;
  shown.forEach((tab, index) => {
    if (tab.level > hideBelow) {
      if (index === active && holder) holder.classList.add('now');
      return;
    }
    hideBelow = Infinity;
    const kids = index + 1 < shown.length && shown[index + 1].level > tab.level;
    const closed = kids && TABS.closed.has(tab.name);
    const row = tabsRow(tab, index, active, kids, closed, box);
    if (!lit && was !== undefined && was !== active && (index === active || index === was)) row.classList.add(index === active ? 'arrive' : 'leave');
    if (closed) {
      hideBelow = tab.level;
      holder = row;
    }
    box.append(row);
    if (index === active && headings) box.append(headings);
  });
  return box;
}

function tabsFindElsewhere(term) {
  const { all, tabs } = tabsList();
  const at = Math.max(0, Math.min(TABS.index, tabs.length - 1));
  const want = flowFindRx(term, FLOW.find.cs, FLOW.find.word, FLOW.find.rx);
  return tabs.find((tab, index) => index !== at && flowFindAll(want, all.slice(tab.from, tab.to).join(' ')).length) || null;
}
