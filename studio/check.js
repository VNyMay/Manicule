const CHECK = { open: false, root: null, body: null, data: null, seq: 0, timer: null, poll: null, seenSource: null, seenPages: -1, seenIssues: '', passed: false, failed: false, share: null, words: null, count: null };

const CHECK_GROUPS = [
  { level: 'error', title: 'Errors', label: 'To fix' },
  { level: 'warn', title: 'Warnings', label: 'To check' },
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
  const unfolded = CHECK.passed;
  CHECK.passed = false;
  if (!CHECK.data || unfolded) checkDraw();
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
  const still = docStill();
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
  if (!still()) return;
  CHECK.failed = !data || Boolean(data.error) || !Array.isArray(data.findings);
  if (!CHECK.failed) CHECK.data = data;
  checkDraw();
  if (!CHECK.failed && typeof renderIssues === 'function') renderIssues();
}

function checkJump(line, text = '') {
  const missing = String(text).match(/^Link to a missing \w+: “([^”]+)”/);
  if (missing && typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor) {
    let at = null;
    FLOW.editor.state.doc.descendants((node, pos) => {
      if (at === null && node.type.name === 'chip' && node.attrs.kind === 'ref' && node.attrs.src.endsWith(`:${missing[1]}`)) at = pos;
    });
    const dom = at === null ? null : FLOW.editor.view.nodeDOM(at);
    if (dom && dom.scrollIntoView) {
      const scroll = document.getElementById('scroll');
      glideScroll(scroll, scrollAt(scroll, dom.getBoundingClientRect().top) - scroll.clientHeight / 2, dom);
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

const CHECK_SAID = [
  [/^this diagram is too wide\b[\s\S]*?about (\d+) pt[\s\S]*$/i, 'This diagram is too wide, so its text prints very small. Use shorter labels or fewer boxes in a row'],
  [/^this table is too wide\b[\s\S]*$/i, 'This table is too wide, so its text prints very small. Use fewer columns or a sideways page'],
  [/^(.+?) \(id '[^']*'\) is never mentioned\b.*$/i, '$1 is never mentioned in the text'],
  [/^(.+?) is never mentioned in the text; refer to it with .*$/i, '$1 is never mentioned in the text'],
  [/^source '([^']+)' is never cited\b.*$/i, (all, key) => `${srcName(key)} is in your sources but never cited`],
  [/^source '([^']+)' is not defined\b.*$/i, (all, key) => `A citation points to “${key}”, which is not in your sources`],
  [/^citations are used but there is no reference list\b.*$/i, 'There is no reference list yet. Open Sources to add it'],
  [/^@\w+:\S+ points to an? (.+?) without a number\b.*$/i, 'A reference in your text points to a $1 without a number'],
  [/^figure needs 'src\b.*$/i, 'This image block has no image yet'],
  [/^chart has no data\b.*$/i, 'This chart has no data yet'],
  [/^no title: .*$/i, 'No title'],
  [/^cannot read (?:this line: )?'([^']*)'.*$/i, (all, line) => (line ? `“${line}” could not be read` : 'Part of this block could not be read')],
  [/^.*(?::::|```|^stray |a line of ---|^unknown (?:block|option)).*$/i, 'Part of the page could not be read'],
  [/^(\w+) has no rows; use the options$/i, '$1 is empty'],
];

const CHECK_CODE = /'[\w-]+: |'[\w-]+:'|---|`|\bkey\b|\b(?:like|such as|e\.g\.) '/;

function checkSay(text) {
  let words = String(text);
  for (const [from, to] of CHECK_SAID) {
    if (!from.test(words)) continue;
    words = words.replace(from, to);
    break;
  }
  words = words
    .replace(/\s*\((?:write|use|add|give|try|known|got|or give)\b[^()]*(?:\([^()]*\)[^()]*)*\)/gi, '')
    .replace(/\[@([^\]]+)\]/g, (all, key) => `“${srcName(key.replace(/^@/, ''))}”`)
    .replace(/\[\^([^\]]+)\]/g, '“$1”');
  if (CHECK_CODE.test(words)) words = 'This block needs more details, or one of them does not fit';
  words = words.replace(/'([^']+)'/g, '“$1”').replace(/^[a-z]\w+(?= (?:needs|has|is|works)\b)/, (kind) => {
    const block = TEMPLATES.find((item) => item.kind === kind || item.id === kind);
    return block ? block.label : kind;
  });
  return /^[a-z][A-Z]/.test(words) ? words : words.charAt(0).toUpperCase() + words.slice(1);
}

function checkSourceAt(line) {
  const head = line && srcBlocks().some((block) => line > block.open + 1 && line <= block.close) && lines()[line - 1].trim().match(/^@?([A-Za-z][\w:.-]*)\s*:?$/);
  return head ? head[1] : '';
}

function checkAct(item) {
  const front = item.line && S.front && item.line >= S.front[0] && item.line <= S.front[1];
  if (front || /^No (title|research question)$/i.test(item.text)) {
    if (/\bwords?\b/i.test(item.text) && typeof flowStats === 'function') return { label: 'Word limit', run: () => flowStats() };
    return { label: 'Fill in', run: () => openCover() };
  }
  const source = checkSourceAt(item.line);
  if (source) return { label: 'Show', run: () => openSource(source) };
  return item.line ? { label: 'Show', run: () => checkJump(item.line, item.text) } : null;
}

function checkRow(item) {
  const passed = item.level === 'ok';
  const act = passed ? null : checkAct(item);
  const mark = passed ? icon('check', 14) : item.level === 'error' ? icon('close', 13) : '';
  const row = h(
    act ? 'button' : 'div',
    { class: `check-row ${item.level}${act ? ' jump' : ''}`, type: act ? 'button' : undefined, title: act && item.line && act.label === 'Show' ? lineWhere(item.line) : undefined, 'data-key': checkKey(item) },
    h('span', { class: 'check-mark', html: mark }),
    h('span', { class: 'check-text', text: checkSay(item.text) }),
    act ? h('span', { class: 'check-go', text: act.label }) : null,
  );
  if (act) row.addEventListener('click', act.run);
  return row;
}

function checkTicks(data) {
  if (!data) return { done: 0, all: 0 };
  const ticks = new Set(data.ticks || []);
  const own = new Set(data.ownTicks || []);
  const listed = data.tasks && data.tasks.length && data.task && data.task !== 'none' ? (data.criteria || []).flatMap((criterion) => criterion.items) : [];
  const mine = data.own || [];
  return { done: listed.filter((item) => ticks.has(item.id)).length + mine.filter((item) => own.has(item.id)).length, all: listed.length + mine.length };
}

function checkScorePaint() {
  const old = CHECK.body && CHECK.body.querySelector('.check-score');
  if (!old || !CHECK.data) return;
  old.replaceWith(checkScore(CHECK.data.findings || []));
}

function checkScore(findings) {
  const errors = findings.filter((item) => item.level === 'error').length;
  const warns = findings.filter((item) => item.level === 'warn').length;
  const passed = findings.filter((item) => item.level === 'ok');
  const ticked = checkTicks(CHECK.data);
  const open = ticked.all - ticked.done;
  const state = errors ? 'bad' : warns ? 'warn' : open ? 'todo' : 'good';
  const count = errors || warns || open;
  const label = errors ? 'to fix' : warns ? 'to check' : open ? 'to tick' : 'Nothing to fix';
  const num = count ? h('b', { class: 'check-score-num', text: String(count) }) : null;
  const was = CHECK.count;
  CHECK.count = count;
  if (num && was) requestAnimationFrame(() => countText(num, was, count));
  const list = h('div', { class: 'check-passed-list', id: 'checkPassed' }, ...passed.map(checkRow));
  list.hidden = !CHECK.passed;
  const pill = h('button', { type: 'button', class: `check-passed${CHECK.passed ? ' open' : ''}`, 'aria-expanded': String(CHECK.passed), 'aria-controls': 'checkPassed', html: `${icon('check', 14)}<span>${passed.length} passed</span>${icon('chevron', 14)}` });
  pill.addEventListener('click', () => {
    CHECK.passed = !CHECK.passed;
    pill.classList.toggle('open', CHECK.passed);
    pill.setAttribute('aria-expanded', String(CHECK.passed));
    foldTo(list, CHECK.passed);
  });
  return h(
    'div',
    { class: `check-score ${state}` },
    state === 'good' && typeof blankArt === 'function' ? blankArt('check') : null,
    h('div', { class: 'check-score-line' }, h('span', { class: 'check-score-say', role: 'status' }, num, h('span', { class: 'check-score-label', text: label })), passed.length ? pill : null),
    passed.length ? list : null,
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

const CHECK_MENTION = / is never mentioned\b/;

function checkMentionsOff() {
  return h('button', {
    type: 'button',
    class: 'pill quiet small check-mute',
    text: 'Do not show again',
    onclick: () => {
      setHeader('figure-mentions', 'no');
      checkRefresh();
    },
  });
}

function checkGroup(title, count, kids, extra, label = title) {
  return h(
    'section',
    { class: 'check-group', 'data-group': title, 'aria-label': label },
    label ? h('div', { class: 'check-group-title' }, h('span', { text: label }), count !== null ? h('span', { class: 'check-count', text: String(count) }) : null, extra || null) : null,
    ...kids,
  );
}

function checkOwn(data) {
  const own = (data.own || []).slice();
  const ticks = new Set(data.ownTicks || []);
  const store = () => {
    data.own = own;
    data.ownTicks = [...ticks];
    checkScorePaint();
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
  const input = h('input', { type: 'text', class: 'check-own-input', placeholder: 'Add your own', spellcheck: 'true', 'aria-label': 'Add your own' });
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
  const save = () => {
    data.ticks = [...ticks];
    checkScorePaint();
    checkSave({ ticks: { task: data.task, items: [...ticks] } });
  };
  const kids = [];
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
  return checkGroup('Checklist', null, kids, picker);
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
    if (!before.has(row.dataset.key)) growIn(row);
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
    if (CHECK.body.querySelector(`.check-group[data-group="${name}"]`) || !node.querySelector('.check-row')) return;
    const ref = order.slice(order.indexOf(name) + 1).map((later) => CHECK.body.querySelector(`.check-group[data-group="${later}"]`)).find(Boolean);
    node.removeAttribute('data-group');
    node.classList.add('gone');
    CHECK.body.insertBefore(node, ref || null);
    fade(node, [...node.querySelectorAll('.check-row')]);
  });
  before.forEach((old, key) => {
    if (now.has(key)) return;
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
  const parts = [CHECK.failed ? checkFail() : null, checkScore(findings)];
  let first = true;
  CHECK_GROUPS.forEach((group) => {
    const rows = findings.filter((item) => item.level === group.level);
    if (!rows.length) return;
    const last = rows.findLastIndex((item) => CHECK_MENTION.test(item.text));
    const kids = rows.flatMap((item, index) => (index === last ? [checkRow(item), checkMentionsOff()] : [checkRow(item)]));
    parts.push(checkGroup(group.title, first ? null : rows.length, kids, null, first ? '' : group.label));
    first = false;
  });
  parts.push(checkMeter(data));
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
