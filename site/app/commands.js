const CMD = { open: false, items: [], shown: [], index: 0, root: null, input: null, list: null };

const CMD_WORDS = {
  quiz: 'question questions quiz test exam paper worksheet mcq multiple choice answer answers marks teacher assessment homework',
  table: 'spreadsheet grid rows columns',
  chart: 'graph bar pie line plot data',
  equation: 'maths math formula',
  image: 'picture photo upload',
  map: 'country geography atlas',
  molecule: 'chemistry smiles structure compound',
  pagebreak: 'new page',
  list: 'bullets numbers',
  quote: 'quotation',
  sources: 'references bibliography citation cite',
  bibliography: 'references works cited citation',
  heading: 'title section chapter',
  paragraph: 'text write',
  timeline: 'dates history',
  glossary: 'terms definitions',
  footnote: 'note bottom',
  venn: 'sets probability',
  circuit: 'physics electricity',
  fishbone: 'cause effect ishikawa',
  swot: 'business strengths weaknesses',
  supplydemand: 'economics curve',
};

function templateWords(template) {
  return `${template.label} ${template.group} ${template.id || ''} ${template.kind || ''} ${CMD_WORDS[template.id] || ''}`.toLowerCase();
}

function templateMatches(template, term) {
  const words = term.toLowerCase().split(/\s+/).filter(Boolean);
  const hay = templateWords(template).split(/[^a-z0-9]+/).filter(Boolean);
  return words.every((word) => hay.some((part) => part.startsWith(word)));
}

function cmdItems() {
  const items = [];
  const open = Boolean(S.name) && !document.documentElement.classList.contains('home');
  const add = (label, group, run, words = '', iconName = 'arrow') => items.push({ label, group, run, words: `${label} ${group} ${words}`.toLowerCase(), icon: iconName });
  if (!open) {
    add('New document', 'Start', () => $('#newEssay').click(), 'create blank essay', 'newFile');
    add('Open document', 'Start', () => $('#openEssay').click(), 'file browse essay', 'folder');
    if (typeof openGallery === 'function') add('Templates', 'Start', () => openGallery(), 'new template gallery subject ia ee tok', 'newFile');
    if (typeof welcomeSheet === 'function') add('I write for', 'Start', () => welcomeSheet(), 'who am i school ib university teaching work templates audience', 'home');
    if (typeof openSample === 'function') add('Sample document', 'Start', () => openSample(), 'example finished demo essay', 'page');
    if (typeof aiOpen === 'function') {
      add('AI help', 'Start', () => aiOpen(), 'ai chatgpt claude gemini prompt guide assistant write stuck', 'chat');
      add('Paste from AI', 'Start', () => aiOpen(null, 'paste'), 'ai chatgpt claude gemini reply answer import', 'paste');
    }
    const state = S.startState || {};
    const paths = S.library ? S.library.map((item) => item.path) : state.recent || [];
    paths.slice(0, 200).forEach((path) => {
      const info = typeof essayInfo === 'function' ? essayInfo(state, path) : {};
      const file = String(path).split(/[\\/]/).pop().replace(/\.(txt|pdf)$/i, '');
      add(info.title || file, 'Documents', () => openPath(path), `open document ${file}`, 'page');
    });
  } else {
    add('Export PDF', 'Document', () => $('#export').click(), 'save download print', 'export');
    add('Export Word', 'Document', () => exportDocx(), 'docx microsoft word document save download teacher comments', 'export');
    add('Cover designer', 'Document', () => openCover(), 'title page front', 'cover');
    add('Edit cover on the page', 'Document', () => openCoverFree(), 'design own cover word count fields custom', 'shapes');
    add('Settings', 'Document', () => openSettings(), 'font paper margins accent contents theme appearance motion glow spelling storage', 'gear');
    if (typeof checkOpen === 'function') add('Check before submitting', 'Document', () => checkOpen(), 'check submit hand in criteria word count errors warnings review proofread ready', 'checklist');
    if (typeof openShape === 'function') add('Shape', 'Document', () => openShape(), 'slides deck presentation formats export pdf word preview theme', 'shapeView');
    if (typeof openProof === 'function') add('Proof', 'Document', () => openProof(), 'writing record share review manicule eb sealed check code sessions typed pasted', 'checklist');
    add('Previous versions', 'Document', () => openVersions(), 'history restore backup version name named', 'clock');
    add('Make a copy', 'Document', () => makeCopy(), 'duplicate', 'copy');
    if (typeof aiOpen === 'function') {
      add('AI help', 'Document', () => aiOpen(), 'ai chatgpt claude gemini prompt guide assistant write stuck', 'chat');
      add('Paste from AI', 'Document', () => aiOpen(null, 'paste'), 'ai chatgpt claude gemini reply answer import new', 'paste');
    }
    add('All documents', 'Document', () => goHome(), 'home back menu', 'home');
    add('New page', 'Document', () => addPageAfter(pageInView()), 'blank page add break', 'newFile');
    add('Outline', 'View', () => toggleOutline(), 'headings navigation contents', 'list');
    add('Show the tour', 'Help', () => startTour(true), 'guide tutorial help how start basics', 'signpost');
    if (typeof openSourceLookup === 'function') {
      const target = sourceTarget();
      add('Add source', 'References', () => openSourceLookup(target), 'doi isbn link url website book article video cite citation reference lookup find', 'sources');
    }
    [['APA', 'apa'], ['MLA', 'mla'], ['Harvard', 'harvard'], ['Chicago', 'chicago'], ['Chicago footnotes', 'chicago-notes'], ['IEEE', 'ieee']].forEach(([label, value]) => add(`Citation style ${label}`, 'References', () => setCitationStyle(value), 'references bibliography works cited sources cite', 'bibliography'));
    add('Undo', 'Edit', () => undo(-1), 'back', 'undo');
    add('Redo', 'Edit', () => undo(1), 'forward', 'redo');
    [['Fit width', 'fit'], ['Fit page', 'page'], ['75%', 0.75 * (96 / 72)], ['100%', 96 / 72], ['125%', 1.25 * (96 / 72)], ['150%', 1.5 * (96 / 72)], ['200%', 2 * (96 / 72)]].forEach(([label, value]) => {
      add(`Zoom ${label}`, 'View', () => setZoom(value), 'size magnify', 'search');
    });
    ['A4', 'Letter', 'A5', 'Legal'].forEach((paper) => add(`Paper ${paper}`, 'Page', () => setHeader('paper', paper), 'page size', 'page'));
    ['10', '11', '12', '13', '14'].forEach((size) => add(`Font size ${size}`, 'Page', () => setHeader('font-size', size), 'text size', 'textIcon'));
    [['1', 'single'], ['1.15', ''], ['1.5', 'one and a half'], ['2', 'double']].forEach(([value, words]) => add(`Line spacing ${value}`, 'Page', () => setHeader('line-spacing', value), `spacing lines gap ${words}`, 'textIcon'));
    add('Contents page on', 'Page', () => setHeader('contents', 'yes'), 'table of contents toc', 'list');
    add('Contents page off', 'Page', () => setHeader('contents', 'no'), 'table of contents toc remove', 'list');
    add('Cover page on', 'Page', () => setHeader('cover', 'yes'), 'title page', 'cover');
    add('Cover page off', 'Page', () => setHeader('cover', 'no'), 'title page remove', 'cover');
    if (typeof classicDesign === 'function') add(classicDesignLabel(), 'Page', () => classicDesign(), 'look design plain simple office default calibri classic standard', 'page');
    headingList().forEach((item) => add(item.text, 'Go to', () => scrollToRange(item.range), 'jump heading section', 'heading'));
    TEMPLATES.forEach((template) => add(template.label, `Insert · ${template.group}`, () => insertTemplate(template), `${template.id} ${CMD_WORDS[template.id] || ''}`, template.icon));
  }
  THEMES.forEach((theme) => add(`Theme ${theme.label || theme.name || theme.value}`, 'Look', () => {
    UI.theme = theme.value || theme.id || theme.name;
    applyAppearance();
  }, 'colour appearance dark light', 'palette'));
  [['Small', 1], ['Medium', 1.12], ['Large', 1.25], ['Extra large', 1.4]].forEach(([label, value]) => add(`Interface size ${label}`, 'Look', () => tweenSize(value), 'bigger smaller text zoom', 'eye'));
  return items;
}

function cmdScore(item, words) {
  let score = 0;
  for (const word of words) {
    const at = item.words.indexOf(word);
    if (at < 0) return -1;
    score += at === 0 ? 0 : item.label.toLowerCase().includes(word) ? 2 : 6;
  }
  return score;
}

const CMD_ICON_SWAP = { sparkle: { View: 'gauge', Help: 'news' }, textIcon: { Help: 'keyboard' } };

function cmdIcon(item) {
  const swap = CMD_ICON_SWAP[item.icon];
  return (swap && swap[item.group]) || item.icon;
}

function cmdRecent() {
  try {
    const list = JSON.parse(localStorage.getItem('studio.cmdRecent') || '[]');
    return Array.isArray(list) ? list.filter((label) => typeof label === 'string').slice(0, 5) : [];
  } catch (error) {
    return [];
  }
}

function cmdRemember(item) {
  const list = [item.label, ...cmdRecent().filter((label) => label !== item.label)].slice(0, 5);
  localStorage.setItem('studio.cmdRecent', JSON.stringify(list));
}

function cmdFilter() {
  const words = CMD.input.value.toLowerCase().split(/\s+/).filter(Boolean);
  const recent = words.length ? [] : cmdRecent();
  const rank = (item) => {
    const at = recent.indexOf(item.label);
    return at < 0 ? recent.length : at;
  };
  const scored = CMD.items
    .map((item, order) => ({ item, order, score: words.length ? cmdScore(item, words) : rank(item) }))
    .filter((entry) => entry.score >= 0)
    .sort((a, b) => a.score - b.score || a.order - b.order);
  CMD.shown = scored.slice(0, 40).map((entry) => entry.item);
  CMD.index = 0;
  const from = CMD.list.isConnected ? CMD.list.offsetHeight : 0;
  cmdDraw();
  const to = CMD.list.offsetHeight;
  if (from && to && Math.abs(from - to) > 1 && !motionCalm()) {
    CMD.list.getAnimations().forEach((anim) => anim.cancel());
    CMD.list.animate([{ height: `${from}px` }, { height: `${to}px` }], { duration: 220, easing: MOTION_EASE });
  }
}

function cmdDraw() {
  CMD.list.replaceChildren(
    ...CMD.shown.map((item, index) => h('button', {
      type: 'button',
      class: `cmd-row list-row${index === CMD.index ? ' on' : ''}`,
      id: `cmdRow${index}`,
      role: 'option',
      tabindex: '-1',
      'aria-selected': String(index === CMD.index),
      'data-i': index,
      html: `<span class="cmd-icon">${icon(cmdIcon(item), 16)}</span><span class="cmd-label"></span><span class="cmd-group"></span>`,
      onmousemove: () => {
        if (CMD.index !== index) {
          CMD.index = index;
          cmdMark(false);
        }
      },
      onclick: () => cmdRun(index),
    })),
  );
  CMD.list.querySelectorAll('.cmd-row').forEach((row, index) => {
    row.querySelector('.cmd-label').textContent = CMD.shown[index].label;
    row.querySelector('.cmd-group').textContent = CMD.shown[index].group;
  });
  if (!CMD.shown.length) CMD.list.append(h('div', { class: 'cmd-empty', text: 'Nothing found' }));
  CMD.input.setAttribute('aria-activedescendant', CMD.shown.length ? `cmdRow${CMD.index}` : '');
}

function cmdMark(reveal = true) {
  CMD.list.querySelectorAll('.cmd-row').forEach((row, index) => {
    row.classList.toggle('on', index === CMD.index);
    row.setAttribute('aria-selected', String(index === CMD.index));
  });
  const row = CMD.list.querySelector('.cmd-row.on');
  CMD.input.setAttribute('aria-activedescendant', row ? row.id : '');
  if (!row || !reveal) return;
  if (typeof feelReveal === 'function') feelReveal(row);
  else row.scrollIntoView({ block: 'nearest' });
}

function cmdStep(key) {
  const last = CMD.shown.length - 1;
  if (last < 0) return;
  if (key === 'ArrowDown') CMD.index = CMD.index >= last ? 0 : CMD.index + 1;
  else if (key === 'ArrowUp') CMD.index = CMD.index <= 0 ? last : CMD.index - 1;
  else if (key === 'Home') CMD.index = 0;
  else if (key === 'End') CMD.index = last;
  cmdMark();
}

function cmdRun(index) {
  const item = CMD.shown[index];
  if (!item) return;
  cmdRemember(item);
  cmdClose();
  setTimeout(() => item.run(), 30);
}

function cmdClose() {
  if (!CMD.open) return;
  CMD.open = false;
  conceal(CMD.root, true);
  CMD.root = null;
}

function cmdOpen() {
  if (CMD.open) {
    cmdClose();
    return;
  }
  if (typeof closeMenu === 'function') closeMenu();
  CMD.open = true;
  CMD.items = cmdItems();
  if (document.documentElement.classList.contains('home') && !S.library) {
    api('/api/library').then((answer) => {
      S.library = S.library || answer.items || [];
      if (!CMD.open) return;
      CMD.items = cmdItems();
      cmdFilter();
    });
  }
  CMD.input = h('input', { type: 'text', class: 'cmd-input', spellcheck: 'false', autocomplete: 'off', role: 'combobox', 'aria-expanded': 'true', 'aria-controls': 'cmdList', 'aria-label': 'Search actions', placeholder: 'Search actions, blocks and headings' });
  CMD.list = h('div', { class: 'cmd-list', id: 'cmdList', role: 'listbox', 'aria-label': 'Actions' });
  CMD.root = h(
    'div',
    { class: 'cmd-back' },
    h('div', { class: 'cmd-box', role: 'dialog', 'aria-label': 'Search actions' }, h('div', { class: 'cmd-head', html: icon('search', 18) }, CMD.input), CMD.list),
  );
  CMD.root.addEventListener('mousedown', (event) => {
    if (event.target === CMD.root) cmdClose();
  });
  CMD.input.addEventListener('input', cmdFilter);
  CMD.input.addEventListener('keydown', (event) => {
    const moves = ['ArrowDown', 'ArrowUp'].includes(event.key) || (['Home', 'End'].includes(event.key) && event.ctrlKey);
    if (moves || (['Home', 'End'].includes(event.key) && !CMD.input.value)) {
      event.preventDefault();
      cmdStep(event.key);
    } else if (event.key === 'Enter') {
      event.preventDefault();
      cmdRun(CMD.index);
    } else if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      cmdClose();
    }
  });
  focusKeep(CMD.root);
  document.body.append(CMD.root);
  cmdFilter();
  CMD.input.focus();
}

document.addEventListener(
  'keydown',
  (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      event.stopPropagation();
      const writing = !event.shiftKey && typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor && FLOW.editor.view.hasFocus();
      if (writing) flowLinkPop(flowCaretAnchor());
      else cmdOpen();
    }
  },
  true,
);

window.addEventListener('DOMContentLoaded', () => {
  const button = document.getElementById('searchBtn');
  if (!button) return;
  button.innerHTML = icon('search', 18);
  button.onclick = cmdOpen;
});
