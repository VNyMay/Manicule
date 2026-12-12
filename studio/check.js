const CHECK = { open: false, root: null, body: null, data: null, seq: 0, timer: null, poll: null, seenSource: null, seenPages: -1, seenIssues: '', passed: false, failed: false, share: null, words: null, count: null };

const CHECK_GROUPS = [
  { level: 'error', title: 'Errors' },
  { level: 'warn', title: 'Warnings' },
  { level: 'ok', title: 'Passed' },
];

function checkOpenEssay() {
  return Boolean(S.name) && !document.documentElement.classList.contains('home');
}

function checkButton() {
  return document.getElementById('checkBtn');
}

function checkIssues() {
  return (S.issues || []).map((item) => `${item.level}:${item.text}`).join('|');
}

function checkWho() {
  return typeof whoAmI === 'function' ? whoAmI() : '';
}

function checkSave(body) {
  return api('/api/check_save', body).catch(() => {
    toast('Your ticks could not be saved', true);
    return null;
  });
}

function checkBuild() {
  if (CHECK.root) return CHECK.root;
  CHECK.body = h('div', { class: 'check-body' });
  CHECK.root = h(
    'aside',
    { id: 'checkSheet', hidden: true },
    h(
      'div',
      { class: 'panel-head' },
      h('span', { text: 'Check' }),
      h(
        'span',
        { class: 'check-head-tools' },
        h('button', { type: 'button', class: 'round check-again', title: 'Check again', html: icon('redo', 16), onclick: () => checkRefresh() }),
        h('button', { type: 'button', class: 'round', title: 'Close', html: icon('close', 16), onclick: () => checkClose() }),
      ),
    ),
    CHECK.body,
  );
  document.body.append(CHECK.root);
  return CHECK.root;
}

function checkOpen() {
  if (!checkOpenEssay()) return;
  if (typeof modeHome === 'function') modeHome();
  checkBuild();
  if (typeof closeSettings === 'function' && S.settingsOpen) closeSettings();
  if (S.panel && typeof closePanel === 'function') closePanel();
  const issues = document.getElementById('issueList');
  if (issues && typeof conceal === 'function') conceal(issues);
  CHECK.open = true;
  reveal(CHECK.root);
  const button = checkButton();
  if (button) button.classList.add('on');
  if (!CHECK.data) checkDraw();
  CHECK.seenSource = S.source;
  CHECK.seenPages = S.pages ? S.pages.length : 0;
  CHECK.seenIssues = checkIssues();
  clearInterval(CHECK.poll);
  CHECK.poll = setInterval(checkTick, 400);
  checkRefresh();
}

function checkClose() {
  CHECK.open = false;
  clearInterval(CHECK.poll);
  clearTimeout(CHECK.timer);
  CHECK.seq += 1;
  if (CHECK.root) {
    CHECK.root.classList.remove('busy');
    conceal(CHECK.root);
  }
  const button = checkButton();
  if (button) button.classList.remove('on');
}

function checkToggle() {
  if (CHECK.open) checkClose();
  else checkOpen();
}

function checkTick() {
  if (!CHECK.open) return;
  if (!checkOpenEssay()) {
    checkClose();
    CHECK.data = null;
    return;
  }
  const pages = S.pages ? S.pages.length : 0;
  const issues = checkIssues();
  if (S.source === CHECK.seenSource && pages === CHECK.seenPages && issues === CHECK.seenIssues) return;
  CHECK.seenSource = S.source;
  CHECK.seenPages = pages;
  CHECK.seenIssues = issues;
  clearTimeout(CHECK.timer);
  CHECK.timer = setTimeout(checkRefresh, 900);
}

function checkTurn() {
  const svg = CHECK.root && CHECK.root.querySelector('.check-again svg');
  if (!svg || motionCalm() || svg.getAnimations().length) return;
  svg.animate([{ rotate: '0deg' }, { rotate: '360deg' }], { duration: 620, easing: MOTION_EASE });
}

async function checkRefresh() {
  if (!CHECK.open) return;
  clearTimeout(CHECK.timer);
  const seq = ++CHECK.seq;
  CHECK.root.classList.add('busy');
  checkTurn();
  let data = null;
  try {
    data = await api('/api/check', {
      source: S.source,
      pages: S.pages ? S.pages.length : 0,
      who: checkWho(),
      issues: (S.issues || []).map((item) => ({ level: item.level, text: item.text, line: item.line })),
    });
  } catch (error) {
    data = null;
  }
  if (seq !== CHECK.seq || !CHECK.open) return;
  CHECK.root.classList.remove('busy');
  CHECK.failed = !data || Boolean(data.error) || !Array.isArray(data.findings);
  if (!CHECK.failed) CHECK.data = data;
  checkDraw();
  if (!CHECK.failed && typeof renderIssues === 'function') renderIssues();
}

function checkJump(line, text = '') {
  const missing = String(text).match(/called “([^”]+)” that doesn't exist/);
  if (missing && typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor) {
    let at = null;
    FLOW.editor.state.doc.descendants((node, pos) => {
      if (at === null && node.type.name === 'chip' && node.attrs.kind === 'ref' && node.attrs.src.endsWith(`:${missing[1]}`)) at = pos;
    });
    const dom = at === null ? null : FLOW.editor.view.nodeDOM(at);
    if (dom && dom.scrollIntoView) {
      const scroll = document.getElementById('scroll');
      glideScroll(scroll, scroll.scrollTop + dom.getBoundingClientRect().top - scroll.getBoundingClientRect().top - scroll.clientHeight / 2, dom);
      setTimeout(() => flowChipPop(dom, at), 420);
      return;
    }
  }
  if (!line) return;
  scrollToRange({ start: line, end: line, kind: 'para' });
}

function checkKey(item) {
  return `${item.level}:${item.line || ''}:${String(item.text).replace(/[\d.,]+/g, '#')}`;
}

function checkRow(item) {
  const mark = item.level === 'ok' ? icon('check', 14) : item.level === 'error' ? icon('close', 13) : '';
  const row = h(
    item.line ? 'button' : 'div',
    { class: `check-row ${item.level}${item.line ? ' jump' : ''}`, type: item.line ? 'button' : undefined, 'data-key': checkKey(item) },
    h('span', { class: 'check-mark', html: mark }),
    h('span', { class: 'check-text', text: item.text }),
    item.line ? h('span', { class: 'check-line', text: lineWhere(item.line) }) : null,
  );
  if (item.line) row.addEventListener('click', () => checkJump(item.line, item.text));
  return row;
}

function checkScore(findings) {
  const errors = findings.filter((item) => item.level === 'error').length;
  const warns = findings.filter((item) => item.level === 'warn').length;
  const passed = findings.filter((item) => item.level === 'ok').length;
  const state = errors ? 'bad' : warns ? 'warn' : 'good';
  const count = errors || warns;
  const label = errors ? 'to fix' : warns ? 'to check' : 'Nothing to fix';
  const tally = [errors && warns ? `${warns} to check` : '', `${passed} automatic ${passed === 1 ? 'check' : 'checks'} passed`].filter(Boolean).join(' · ');
  const num = count ? h('b', { class: 'check-score-num', text: String(count) }) : null;
  const was = CHECK.count;
  CHECK.count = count;
  if (num && was) requestAnimationFrame(() => countText(num, was, count));
  return h(
    'div',
    { class: `check-score ${state}`, role: 'status' },
    h('div', { class: 'check-score-line' }, num, h('span', { class: 'check-score-label', text: label })),
    h('div', { class: 'check-tally', text: tally }),
  );
}

function checkMeter(data) {
  if (!data.limit) {
    CHECK.share = null;
    return null;
  }
  const share = Math.min(1, data.words / data.limit);
  const over = data.words > data.limit;
  const from = CHECK.share === null || motionCalm() ? share : CHECK.share;
  const words = CHECK.words;
  CHECK.share = share;
  CHECK.words = data.words;
  const fill = h('div', { class: 'check-fill', style: `width:${(from * 100).toFixed(1)}%` });
  const num = h('span', { class: 'check-meter-num', text: `${Number(data.words).toLocaleString()} / ${Number(data.limit).toLocaleString()}` });
  requestAnimationFrame(() => {
    fill.style.width = `${(share * 100).toFixed(1)}%`;
    if (Number.isFinite(words)) countText(num, words, data.words);
  });
  return h(
    'div',
    { class: `check-meter${over ? ' over' : ''}` },
    h('div', { class: 'check-meter-head' }, h('span', { text: 'Words' }), num),
    h('div', { class: 'check-rule' }, fill),
  );
}

function checkGroup(title, count, kids, extra) {
  return h(
    'section',
    { class: 'check-group', 'data-group': title },
    h('div', { class: 'check-group-title' }, h('span', { text: title }), count !== null ? h('span', { class: 'check-count', text: String(count) }) : null, extra || null),
    ...kids,
  );
}

function checkOwn(data) {
  const own = (data.own || []).slice();
  const ticks = new Set(data.ownTicks || []);
  const store = () => {
    data.own = own;
    data.ownTicks = [...ticks];
    checkSave({ own, ticks: { task: 'own', items: [...ticks] } });
  };
  const count = h('span', { class: 'check-crit-count' });
  const paint = () => {
    const done = own.filter((item) => ticks.has(item.id)).length;
    count.textContent = own.length ? `${done}/${own.length}` : '';
    count.classList.toggle('full', own.length > 0 && done === own.length);
  };
  const list = h('div', { class: 'check-own-list' });
  const row = (item) => {
    const box = h('input', { type: 'checkbox' });
    box.checked = ticks.has(item.id);
    box.addEventListener('change', () => {
      if (box.checked) ticks.add(item.id);
      else ticks.delete(item.id);
      paint();
      store();
    });
    const drop = h('button', { type: 'button', class: 'round small danger check-own-drop', html: icon('close', 13), title: 'Remove', 'aria-label': `Remove ${item.text}` });
    const line = h('div', { class: 'check-own-row' }, h('label', { class: 'check-tick' }, box, h('span', { class: 'check-box', html: icon('check', 13) }), h('span', { class: 'check-tick-text', text: item.text })), drop);
    drop.addEventListener('click', () => {
      const at = own.findIndex((entry) => entry.id === item.id);
      if (at >= 0) own.splice(at, 1);
      ticks.delete(item.id);
      line.style.pointerEvents = 'none';
      growOut(line, () => line.remove());
      paint();
      store();
    });
    return line;
  };
  own.forEach((item) => list.append(row(item)));
  const input = h('input', { type: 'text', class: 'check-own-input', placeholder: 'Add an item', spellcheck: 'true', 'aria-label': 'Add an item' });
  input.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key !== 'Enter' || !input.value.trim()) return;
    event.preventDefault();
    const item = { id: `own-${Date.now().toString(36)}`, text: input.value.trim() };
    own.push(item);
    const line = row(item);
    list.append(line);
    growIn(line);
    input.value = '';
    paint();
    store();
  });
  paint();
  return checkGroup('Your list', null, [h('div', { class: 'check-crit check-own' }, list, input)], count);
}

function checkTasks(data) {
  const ib = checkWho() === 'ib';
  const tasks = (data.tasks || []).filter((task) => ib || !task.ib || task.id === data.task);
  return [{ value: 'none', label: 'None' }, ...tasks.map((task) => ({ value: task.id, label: task.name }))];
}

function checkCriteria(data) {
  const picker = dropdown({
    choices: checkTasks(data),
    value: data.task || 'none',
    className: 'check-task',
    onPick: async (value) => {
      await checkSave({ task: value });
      checkRefresh();
    },
  });
  const ticks = new Set(data.ticks || []);
  const save = () => checkSave({ ticks: { task: data.task, items: [...ticks] } });
  const kids = [h('div', { class: 'check-task-row' }, picker)];
  (data.criteria || []).forEach((criterion) => {
    const count = h('span', { class: 'check-crit-count' });
    const paint = () => {
      const done = criterion.items.filter((item) => ticks.has(item.id)).length;
      count.textContent = `${done}/${criterion.items.length}`;
      count.classList.toggle('full', done === criterion.items.length);
    };
    const items = criterion.items.map((item) => {
      const box = h('input', { type: 'checkbox' });
      box.checked = ticks.has(item.id);
      box.addEventListener('change', () => {
        if (box.checked) ticks.add(item.id);
        else ticks.delete(item.id);
        paint();
        save();
      });
      return h('label', { class: 'check-tick' }, box, h('span', { class: 'check-box', html: icon('check', 13) }), h('span', { class: 'check-tick-text', text: item.text }));
    });
    paint();
    kids.push(h('div', { class: 'check-crit' }, h('div', { class: 'check-crit-head' }, h('span', { class: 'check-crit-code', text: criterion.id }), h('span', { class: 'check-crit-name', text: criterion.name }), count), ...items));
  });
  return checkGroup('Checklist', null, kids);
}

function checkFail() {
  return h('div', { class: 'check-fail', role: 'alert' }, h('span', { text: 'Could not check' }), h('button', { type: 'button', class: 'pill ghost small', text: 'Try again', onclick: () => checkRefresh() }));
}

function checkCollapse(node) {
  const style = getComputedStyle(node);
  const anim = node.animate(
    [
      { height: `${node.offsetHeight}px`, minHeight: '0px', flexShrink: 0, paddingTop: style.paddingTop, paddingBottom: style.paddingBottom, opacity: 1, overflow: 'hidden' },
      { height: '0px', minHeight: '0px', flexShrink: 0, paddingTop: '0px', paddingBottom: '0px', opacity: 0, overflow: 'hidden' },
    ],
    { duration: 260, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' },
  );
  anim.finished.then(() => node.remove(), () => node.remove());
}

function checkSettle(before, sections) {
  if (!sections.size || motionCalm()) return;
  const live = () => [...CHECK.body.querySelectorAll('.check-group[data-group] > .check-row:not(.gone)')];
  const now = new Set(live().map((row) => row.dataset.key));
  live().forEach((row) => {
    if (!before.has(row.dataset.key) && row.closest('.check-group').dataset.group !== 'Passed') growIn(row);
  });
  const fade = (box, rows) => {
    rows.forEach((row) => {
      row.classList.add('gone');
      row.inert = true;
    });
    setTimeout(() => checkCollapse(box), 320);
  };
  const order = [...CHECK_GROUPS.map((group) => group.title), 'Checklist', 'Your list'];
  sections.forEach((node, name) => {
    if (name === 'Passed' || CHECK.body.querySelector(`.check-group[data-group="${name}"]`) || !node.querySelector('.check-row')) return;
    const ref = order.slice(order.indexOf(name) + 1).map((later) => CHECK.body.querySelector(`.check-group[data-group="${later}"]`)).find(Boolean);
    node.removeAttribute('data-group');
    node.classList.add('gone');
    CHECK.body.insertBefore(node, ref || null);
    fade(node, [...node.querySelectorAll('.check-row')]);
  });
  before.forEach((old, key) => {
    if (now.has(key) || old.group === 'Passed') return;
    const host = CHECK.body.querySelector(`.check-group[data-group="${old.group}"]`);
    if (!host) return;
    const rows = [...host.querySelectorAll(':scope > .check-row:not(.gone)')];
    host.insertBefore(old.node, rows[old.index] || null);
    fade(old.node, [old.node]);
  });
}

function checkDraw() {
  if (!CHECK.body) return;
  const data = CHECK.data;
  const top = CHECK.body.scrollTop;
  CHECK.body.classList.toggle('stale', Boolean(CHECK.failed && data));
  if (!data) {
    const glide = CHECK.body.querySelector(':scope > .menu-hl');
    CHECK.body.replaceChildren(...(glide ? [glide] : []), CHECK.failed ? checkFail() : h('div', { class: 'check-wait', text: 'Checking' }));
    return;
  }
  const findings = data.findings || [];
  const parts = [CHECK.failed ? checkFail() : null, checkScore(findings), checkMeter(data)];
  CHECK_GROUPS.forEach((group) => {
    const rows = findings.filter((item) => item.level === group.level);
    if (!rows.length) return;
    if (group.level === 'ok') {
      const toggle = h('button', { type: 'button', class: 'pill quiet small check-fold', text: CHECK.passed ? 'Hide' : 'Show', onclick: () => {
        CHECK.passed = !CHECK.passed;
        const group = toggle.closest('.check-group');
        const rows = () => [...(toggle.closest('.check-group') || document).querySelectorAll('.check-row')];
        const done = () => {
          checkDraw();
          const fresh = [...CHECK.body.querySelectorAll('.check-group')].find((item) => item.querySelector('.check-fold'));
          if (CHECK.passed && fresh) fresh.querySelectorAll('.check-row').forEach((row) => growIn(row));
        };
        if (!CHECK.passed && group && rows().length) {
          rows().forEach((row) => growOut(row, () => {}));
          setTimeout(done, motionCalm() ? 0 : 200);
        } else done();
      } });
      parts.push(checkGroup(group.title, rows.length, CHECK.passed ? rows.map(checkRow) : [], toggle));
      return;
    }
    parts.push(checkGroup(group.title, rows.length, rows.map(checkRow)));
  });
  if (data.tasks && data.tasks.length) parts.push(checkCriteria(data));
  parts.push(checkOwn(data));
  const counts = new Map([...CHECK.body.querySelectorAll('.check-group-title')].map((title) => [title.firstChild.textContent, Number((title.querySelector('.check-count') || {}).textContent)]));
  const before = new Map();
  const sections = new Map();
  CHECK.body.querySelectorAll('.check-group[data-group]').forEach((group) => {
    const name = group.dataset.group;
    sections.set(name, group);
    [...group.querySelectorAll(':scope > .check-row:not(.gone)')].forEach((row, index) => before.set(row.dataset.key, { node: row, group: name, index }));
  });
  const glide = CHECK.body.querySelector(':scope > .menu-hl');
  CHECK.body.replaceChildren(...(glide ? [glide] : []), ...parts.filter(Boolean));
  CHECK.body.scrollTop = top;
  CHECK.body.querySelectorAll('.check-group-title').forEach((node) => {
    const count = node.querySelector('.check-count');
    const was = counts.get(node.firstChild.textContent);
    if (count && Number.isFinite(was)) countText(count, was, Number(count.textContent));
  });
  checkSettle(before, sections);
}

window.addEventListener('DOMContentLoaded', () => {
  const button = checkButton();
  if (button) {
    button.innerHTML = `${icon('checklist', 17)}<span>Check</span>`;
    button.addEventListener('click', checkToggle);
  }
  const panel = document.getElementById('panel');
  if (panel) {
    new MutationObserver(() => {
      if (CHECK.open && !panel.hidden && !panel.classList.contains('leaving')) checkClose();
    }).observe(panel, { attributes: true, attributeFilter: ['hidden'] });
  }
  document.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape' || !CHECK.open || document.querySelector('.menu, .cmd-back, .fmenu, .keys-back, #ffind:not([hidden])')) return;
    if (typeof FLOW !== 'undefined' && (FLOW.slash || FLOW.pop)) return;
    event.preventDefault();
    event.stopPropagation();
    checkClose();
  }, true);
});
