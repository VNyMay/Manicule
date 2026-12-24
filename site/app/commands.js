const CMD = { open: false, items: [], docs: [], here: [], shown: [], index: 0, root: null, input: null, list: null, head: null, family: null, seq: 0 };

const CMD_MOST = { docs: 4, here: 4, acts: 6, help: 3, recent: 5 };

const CMD_FIRST = {
  open: ['Export', 'Add source', 'Design', 'Check', 'Find and replace', 'Files'],
  home: ['New document', 'New document from a template', 'Files', 'All documents', 'Learn Manicule'],
};

const CMD_WORDS = {
  quiz: 'question questions quiz test exam paper worksheet mcq multiple choice answer answers marks teacher assessment homework',
  table: 'spreadsheet grid rows columns csv excel xlsx',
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

const CMD_KEYS = {
  'New document': 'Ctrl+N',
  'New document from a template': 'Ctrl+Shift+N',
  Files: 'Ctrl+O',
  Home: 'Ctrl+W',
  Help: 'F1',
  'Keyboard shortcuts': 'Ctrl+/',
  Export: 'Ctrl+E',
  'New page': 'Ctrl+Enter',
  'Find and replace': 'Ctrl+H',
  'Focus mode': 'Ctrl+Shift+F',
  'Print view': 'Ctrl+Shift+P',
  Undo: 'Ctrl+Z',
  Redo: 'Ctrl+Y',
  Think: 'Ctrl+1',
  Write: 'Ctrl+2',
  Proof: 'Ctrl+3',
};

function keySaid(keys) {
  return KEYS_APPLE ? keyLabel(keys) : keys.replace(/\+/g, ' ');
}

function cmdPress(id) {
  const button = document.getElementById(id);
  if (!button) return;
  ['mousedown', 'mouseup', 'click'].forEach((kind) => button.dispatchEvent(new MouseEvent(kind, { bubbles: true, cancelable: true })));
}

function cmdYes(key) {
  return /^(no|off|false)$/i.test(headerValue(key)) ? 'no' : 'yes';
}

function cmdZoomNow() {
  return S.zoom === 'fit' || S.zoom === 'page' ? S.zoom : Math.round(S.zoom * 1000);
}

function cmdAllDocuments() {
  const list = async () => {
    if (!(await homeLibrary())) return;
    S.showAll = true;
    homeSwap(() => showStart(S.startState));
  };
  if (document.documentElement.classList.contains('home')) return list();
  S.showAll = true;
  return goHome();
}

function cmdFamily(label, group, words, iconName, now, values) {
  return { label, group, words: `${label} ${words}`.toLowerCase(), icon: iconName, now, values: values.map(([name, value, run, more = '']) => ({ label: `${label}: ${name}`, name, value, group, run, words: `${label} ${name} ${more}`.toLowerCase(), icon: iconName })) };
}

function cmdItems() {
  const items = [];
  const open = Boolean(S.name) && !document.documentElement.classList.contains('home');
  const add = (label, group, run, words = '', iconName = 'arrow') => items.push({ label, group, run, words: `${label} ${group} ${words}`.toLowerCase(), icon: iconName });
  const fold = (...args) => items.push(cmdFamily(...args));
  add('New document', 'Start', () => (typeof stackBlank === 'function' ? stackBlank() : createFrom({ id: '', name: 'Blank' })), 'create blank essay start page', 'newFile');
  if (typeof openGallery === 'function') add('New document from a template', 'Start', () => openGallery(), 'templates gallery subject ia ee tok essay report letter worksheet', 'columns');
  add('All documents', 'Start', cmdAllDocuments, 'list library every file browse essay', 'file');
  if (!open) {
    if (typeof welcomeSheet === 'function') add('What I write', 'Start', () => welcomeSheet(), 'i write for who am i school ib university teaching work templates audience', 'home');
    if (typeof openSample === 'function') add('Open the sample', 'Help', () => openSample(), 'sample document example finished demo essay', 'bibliography');
    if (typeof aiOpen === 'function') {
      add('Draft with AI', 'Start', () => aiOpen(), 'ai help chatgpt claude gemini prompt guide assistant write draft stuck', 'chat');
      add("Paste an AI's answer", 'Start', () => aiOpen(null, 'paste'), 'ai chatgpt claude gemini reply answer paste import', 'paste');
    }
  } else {
    add('Home', 'Go', () => goHome(), 'back start menu', 'home');
    add('Think', 'Go', () => modeSet('think'), 'plan ideas board map argument claims', 'mindmap');
    add('Write', 'Go', () => modeSet('write'), 'edit page text', 'paragraph');
    if (typeof openProof === 'function') add('Proof', 'Go', () => openProof(), 'writing record share review manicule eb verification code sessions typed pasted how i wrote this', 'proofShield');
    add('Export', 'Document', () => exportPdf(), 'pdf save download print png svg map review copy idea board range pages', 'export');
    add('Export Word', 'Document', () => exportDocx(), 'docx microsoft word document save download teacher comments', 'export');
    add('Review copy', 'Document', () => xpOpen($('#export'), 'eb'), 'share teacher send manicule file writing history sealed', 'proofShield');
    add('Design', 'Document', () => openDesign(), 'font paper margins look headings contents cover page colour spacing layout', 'palette');
    add('Cover page', 'Document', () => openCover(), 'cover designer title page front', 'cover');
    add('Edit cover on the page', 'Document', () => openCoverFree(), 'design own cover word count fields custom', 'shapes');
    add('App settings', 'Document', () => openAppSettings(), 'settings preferences theme colours appearance animations motion glow spelling storage mani record size', 'gear');
    if (typeof checkOpen === 'function') add('Check', 'Document', () => checkOpen(), 'before submitting submit hand in criteria word count errors warnings review proofread ready', 'checklist');
    if (typeof flowStats === 'function') add('Word limit', 'Document', () => flowStats(), 'word count goal deadline words statistics readability', 'gauge');
    add('Version history', 'Document', () => openVersions(), 'previous versions history restore backup version name named', 'clock');
    add('Make a copy', 'Document', () => makeCopy(), 'duplicate', 'copy');
    add('Show in folder', 'Document', () => api('/api/reveal', {}), 'file location open explorer finder where', 'folder');
    if (typeof aiOpen === 'function') {
      add('Draft with AI', 'Document', () => aiOpen(), 'ai help chatgpt claude gemini prompt guide assistant write draft stuck', 'chat');
      add("Paste an AI's answer", 'Document', () => aiOpen(null, 'paste'), 'ai chatgpt claude gemini reply answer paste import new', 'paste');
    }
    add('New page', 'Document', () => addPageAfter(pageInView()), 'blank page add break', 'newFile');
    add('Outline', 'View', () => toggleOutline(), 'headings navigation contents tabs', 'list');
    add('Quick tour', 'Help', () => startTour(true), 'show the tour guide tutorial help how start basics', 'signpost');
    if (typeof openSourcesPanel === 'function') {
      add('Sources', 'References', () => srcHomeShow('list'), 'references bibliography citation cite works cited', 'sources');
      add('Add source', 'References', () => openSourceLookup(), 'doi isbn link url website book article video cite citation reference lookup find', 'sources');
      add('Paste a list of sources', 'References', () => srcManyOpen(), 'bibtex ris zotero mendeley import references', 'sources');
    }
    add('Undo', 'Edit', () => undo(-1), 'back', 'undo');
    add('Redo', 'Edit', () => undo(1), 'forward', 'redo');
    const style = [['APA', 'apa'], ['MLA', 'mla'], ['Harvard', 'harvard'], ['Chicago author-date', 'chicago'], ['Chicago notes', 'chicago-notes', 'footnotes'], ['IEEE', 'ieee']];
    fold('Citation style', 'References', 'references bibliography works cited sources cite', 'bibliography', () => headerValue('citations').toLowerCase() || 'apa', style.map(([name, value, more]) => [name, value, () => setCitationStyle(value), more]));
    const zoom = [['Fit width', 'fit'], ['Fit page', 'page'], ...[75, 100, 125, 150, 200].map((share) => [`${share}%`, (share / 100) * (96 / 72)])];
    fold('Zoom', 'View', 'size magnify bigger smaller', 'search', cmdZoomNow, zoom.map(([name, value]) => [name, typeof value === 'number' ? Math.round(value * 1000) : value, () => setZoom(value)]));
    fold('Paper', 'Page', 'page size', 'page', () => headerValue('paper') || 'A4', ['A4', 'Letter', 'A5', 'Legal'].map((paper) => [paper, paper, () => setHeader('paper', paper)]));
    fold('Font size', 'Page', 'text size letters', 'textIcon', () => headerValue('font-size') || '11', ['10', '11', '12', '13', '14'].map((size) => [size, size, () => setHeader('font-size', size)]));
    const spacing = [['Single', '1', '1'], ['1.15', '1.15'], ['1.5', '1.5', 'one and a half'], ['Double', '2', '2']];
    fold('Line spacing', 'Page', 'spacing lines gap', 'alignJustify', () => headerValue('line-spacing'), spacing.map(([name, value, more]) => [name, value, () => setHeader('line-spacing', value), more]));
    const shown = (key) => [['On', 'yes', () => setHeader(key, 'yes'), 'show add'], ['Off', 'no', () => setHeader(key, 'no'), 'hide remove']];
    fold('Contents page', 'Page', 'table of contents toc', 'list', () => cmdYes('contents'), shown('contents'));
    fold('Cover page on or off', 'Page', 'title page front', 'cover', () => cmdYes('cover'), shown('cover'));
    if (typeof classicDesign === 'function') add('Classic look', 'Page', () => setLookPick('classic'), 'design plain simple office default calibri classic standard', 'page');
    headingList().forEach((item) => items.push({ label: item.text, group: 'Go to', words: item.text.toLowerCase(), icon: 'heading', run: () => cmdJump(() => scrollToRange(item.range)) }));
    if (typeof thinkOn === 'function' && thinkOn()) items.push(...thinkFindItems());
    TEMPLATES.forEach((template) => {
      add(template.label, `Insert · ${template.group}`, () => insertTemplate(template), `${template.id} ${CMD_WORDS[template.id] || ''}`, template.icon);
      items[items.length - 1].alias = CMD_WORDS[template.id];
    });
  }
  if (!open) add('App settings', 'Look', () => openAppSettings(), 'settings preferences options theme colours appearance animations motion glow spelling storage mani record size', 'gear');
  add('Back up', open ? 'Document' : 'Start', () => backupCommand(), 'backup copy safe cloud onedrive google drive dropbox icloud usb stick disk folder', 'cloud');
  add('Restore a backup', open ? 'Document' : 'Start', () => backupRestore(), 'backup bring back lost deleted new laptop computer', 'cloud');
  fold('Theme', 'Look', 'colour colours appearance app', 'palette', () => UI.theme, THEMES.map((theme) => [theme.name, theme.id, () => {
    UI.theme = theme.id;
    applyAppearance();
  }, ['dark', 'ink'].includes(theme.id) ? 'dark night' : 'light bright']));
  fold('Interface size', 'Look', 'bigger smaller text everything', 'eye', () => UI.size, [['Small', 1], ['Medium', 1.12], ['Large', 1.25], ['Extra large', 1.4]].map(([name, value]) => [name, value, () => tweenSize(value)]));
  return items;
}

function cmdPlain(text) {
  return ` ${String(text || '').toLowerCase().replace(/[^\p{L}\p{N}%.+]+/gu, ' ').trim()}`;
}

function cmdReady(item) {
  item.low = item.label.toLowerCase();
  item.plain = cmdPlain(item.label);
  item.hay = cmdPlain(item.words);
  (item.values || []).forEach(cmdReady);
  return item;
}

function cmdScore(item, term, words) {
  const later = item.group.startsWith('Insert') ? 1.5 : 0;
  if (item.low === term) return -0.5;
  if (item.low.startsWith(term)) return later;
  if (item.alias && item.alias.split(' ').includes(term)) return 1.2;
  if (words.every((word) => item.plain.includes(` ${word}`))) return 1 + (item.name ? 0.7 : later / 3);
  if (words.every((word) => word.length > 2 && item.low.includes(word))) return 2;
  if (words.every((word) => item.hay.includes(` ${word}`) || item.plain.includes(` ${word}`))) return 4;
  if (words.every((word) => word.length > 2 && item.hay.includes(word))) return 6;
  return null;
}

function cmdDocs() {
  const state = S.startState || {};
  const home = document.documentElement.classList.contains('home');
  const known = CMD.known || S.library || (state.recent || []).map((path) => ({ path, ...essayInfo(state, path) }));
  const seen = new Set();
  return known
    .filter((item) => (home || item.path !== S.path) && !seen.has(item.path) && seen.add(item.path))
    .map((item) => ({ ...item, at: Number(peekRead(item.path).seen) || Number(item.modified) || 0 }))
    .sort((a, b) => b.at - a.at)
    .map((item) => {
      const file = String(item.path).split(/[\\/]/).pop().replace(/\.(txt|pdf)$/i, '');
      const title = item.title || (essayInfo(state, item.path) || {}).title;
      const { at } = item;
      const when = at && typeof homeWhenCap === 'function' ? homeWhenCap(at) : '';
      return cmdReady({ label: title ? mathFlat(title) : file, group: 'Documents', words: `${file} ${item.folder || ''}`, icon: 'page', hint: when, path: item.path, run: () => cmdOpenDoc(item.path) });
    });
}

async function cmdOpenDoc(path) {
  try {
    if (S.name && !document.documentElement.classList.contains('home') && typeof settle === 'function') await settle();
    await openPath(path);
  } catch (error) {
    openFailed(error);
  }
}

function cmdLines() {
  if (typeof FLOW === 'undefined' || !FLOW.editor || document.documentElement.classList.contains('home') || !S.name) return [];
  const out = [];
  let block = -1;
  FLOW.editor.state.doc.forEach((node, offset) => {
    const drawn = typeof flowNodeLines === 'function' && FLOW.lastRects && flowNodeLines(node).length;
    if (drawn) block += 1;
    const rects = drawn ? FLOW.lastRects[block] : null;
    const page = rects && rects.length ? rects[0].page : null;
    const take = (part, pos) => {
      const text = part.textBetween(0, part.content.size, ' ', '\ufffc');
      if (text.trim()) out.push({ text, low: text.toLowerCase(), pos, page, part, head: part.type.name === 'heading' });
    };
    if (node.isTextblock) {
      take(node, offset + 1);
      return;
    }
    node.descendants((child, at) => {
      if (!child.isTextblock) return true;
      take(child, offset + at + 2);
      return false;
    });
  });
  return out;
}

function cmdShown(line, at) {
  if (!line.text.includes('\ufffc')) return [line.text, at];
  let shown = '';
  let moved = at;
  line.part.descendants((node, offset) => {
    if (node.isText) shown += node.text;
    else if (node.isInline && node.isLeaf) {
      const drawn = FLOW.editor.view.nodeDOM(line.pos + offset);
      const words = (node.type.name === 'hardBreak' ? ' ' : (drawn && drawn.textContent) || '').replace(/\s+/g, ' ');
      if (offset < at) moved += words.length - 1;
      shown += words;
    }
    return true;
  });
  return [shown, moved];
}

function cmdSnip(text, at, size) {
  const from = at > 32 ? text.indexOf(' ', at - 28) + 1 || at : 0;
  const start = from > at ? at : from;
  return { label: `${start ? '…' : ''}${text.slice(start, at + size + 90).trim()}`, at: at - start + (start ? 1 : 0) };
}

function cmdIndex() {
  if (!CMD.lines) CMD.lines = cmdLines();
  return CMD.lines;
}

function cmdPage(line) {
  if (!line || line.page === null) return '';
  return `Page ${(S.pages[line.page] || {}).label || line.page + 1}`;
}

function cmdHeads(items, term, words) {
  const found = cmdBest(items, term, words).slice(0, CMD_MOST.here);
  found.forEach((item) => {
    if (item.hint === undefined) item.hint = cmdPage(cmdIndex().find((line) => line.head && line.low.trim() === item.low.trim()));
  });
  return found;
}

function cmdFound(term, room) {
  if (term.length < 2 || room < 1) return [];
  const found = [];
  for (const line of cmdIndex()) {
    const at = line.head ? -1 : line.low.indexOf(term);
    if (at < 0) continue;
    const inside = at > 0 && /[\p{L}\p{N}]/u.test(line.low[at - 1]);
    found.push({ line, at, late: inside ? 1 : 0 });
    if (found.length > 60) break;
  }
  return found
    .sort((a, b) => a.late - b.late)
    .filter((entry, index, all) => entry.late === all[0].late)
    .slice(0, room)
    .map(({ line, at }) => {
      const snip = cmdSnip(...cmdShown(line, at), term.length);
      return { label: snip.label, group: 'Go to', icon: 'paragraph', score: 3, mark: [snip.at, snip.at + term.length], hint: cmdPage(line), run: () => cmdJump(() => cmdShow(line.pos + at, line.pos + at + term.length)) };
    });
}

async function cmdJump(run) {
  if (typeof modeNow === 'function' && modeNow() !== 'write') await modeSet('write');
  if (!FLOW.on) {
    flowShow(true);
    for (let tries = 0; tries < 40 && !FLOW.on; tries += 1) await sleep(25);
  }
  run();
}

function cmdShow(from, to) {
  const doc = FLOW.editor.state.doc;
  if (to > doc.content.size) return;
  FLOW.editor.chain().setTextSelection({ from, to }).focus(null, { scrollIntoView: false }).run();
  const scroll = $('#scroll');
  const at = FLOW.editor.view.coordsAtPos(from);
  const box = scroll.getBoundingClientRect();
  glideScroll(scroll, scrollAt(scroll, at.top) - (box.height * 0.36) / scrollZoom(scroll));
}

const CMD_ICON_SWAP = { sparkle: { View: 'gauge', Help: 'news' }, textIcon: { Help: 'keyboard' } };

function cmdIcon(item) {
  const swap = CMD_ICON_SWAP[item.icon];
  return (swap && swap[item.group]) || item.icon;
}

function cmdRecent() {
  try {
    const list = JSON.parse(localStorage.getItem('studio.cmdRecent') || '[]');
    return Array.isArray(list) ? list.filter((label) => typeof label === 'string').slice(0, CMD_MOST.recent) : [];
  } catch (error) {
    return [];
  }
}

function cmdRemember(item) {
  if (item.path || item.answer || item.group === 'Go to') return;
  const list = [item.label, ...cmdRecent().filter((label) => label !== item.label)].slice(0, CMD_MOST.recent);
  localStorage.setItem('studio.cmdRecent', JSON.stringify(list));
}

function cmdKind(item) {
  if (item.group === 'Help') return 'help';
  return item.group === 'Go to' ? 'here' : 'acts';
}

function cmdBest(items, term, words) {
  return items
    .map((item, order) => ({ item, order, score: cmdScore(item, term, words) }))
    .filter((entry) => entry.score !== null)
    .sort((a, b) => a.score - b.score || a.order - b.order)
    .filter((entry, index, all) => (entry.score !== 2 && entry.score !== 6) || all[0].score === entry.score)
    .map((entry) => Object.assign(entry.item, { score: entry.score }));
}

function cmdActs(items, term, words) {
  const open = [];
  const said = (item) => words.every((word) => item.plain.includes(` ${word}`));
  items.forEach((item) => {
    if (!item.values || said(item) || (cmdScore(item, term, words) !== null && !item.values.some(said))) open.push(item);
    else open.push(...item.values);
  });
  return cmdBest(open, term, words);
}

function cmdRest() {
  const every = CMD.items.flatMap((item) => [item, ...(item.values || [])]);
  const named = (label) => every.find((item) => item.label === label && !item.answer && item.group !== 'Go to');
  const first = CMD_FIRST[document.documentElement.classList.contains('home') ? 'home' : 'open'];
  const acts = [...new Set([...cmdRecent(), ...first].map(named).filter(Boolean))].slice(0, CMD_MOST.recent);
  return [
    { title: 'Recent documents', items: CMD.docs.slice(0, CMD_MOST.recent) },
    { title: 'Actions', items: acts },
  ];
}

function cmdGroups(term) {
  const words = term.split(/\s+/).filter(Boolean);
  if (CMD.family) {
    const values = CMD.family.values;
    return [{ title: '', items: words.length ? values.filter((item) => words.every((word) => cmdPlain(item.words).includes(word))) : values }];
  }
  if (!words.length) return cmdRest();
  const kinds = { here: [], acts: [], help: [] };
  CMD.items.forEach((item) => kinds[cmdKind(item)].push(item));
  const heads = cmdHeads(kinds.here, term, words);
  return [
    { title: 'Documents', items: cmdBest(CMD.docs, term, words).slice(0, CMD_MOST.docs) },
    { title: 'In this document', items: [...heads, ...cmdFound(term, CMD_MOST.here - heads.length)] },
    { title: 'Actions', items: cmdActs(kinds.acts, term, words).slice(0, CMD_MOST.acts) },
    { title: 'Help', items: cmdBest(kinds.help, term, words).slice(0, CMD_MOST.help) },
  ];
}

function cmdRank(item) {
  return (item.score || 0) + (item.answer ? 9 : 0);
}

function cmdFilter(keep = '') {
  const term = CMD.input.value.toLowerCase().replace(/\s+/g, ' ').trim();
  CMD.groups = cmdGroups(term).filter((group) => group.items.length);
  CMD.shown = CMD.groups.flatMap((group) => group.items);
  const held = keep ? CMD.shown.findIndex((item) => cmdName(item) === keep) : -1;
  const now = CMD.family ? CMD.shown.findIndex((item) => item.value === CMD.family.now()) : -1;
  const best = term ? CMD.shown.reduce((top, item, index) => (cmdRank(item) < cmdRank(CMD.shown[top]) ? index : top), 0) : 0;
  CMD.index = held >= 0 ? held : term ? best : Math.max(0, now);
  const from = CMD.list.childElementCount ? CMD.list.offsetHeight : 0;
  cmdDraw(term);
  if (!from) return;
  const to = CMD.list.offsetHeight;
  CMD.list.scrollTop = 0;
  if (Math.abs(from - to) > 1 && !motionCalm()) {
    if (CMD.sizing) CMD.sizing.cancel();
    CMD.list.classList.add('sizing');
    CMD.sizing = CMD.list.animate([{ height: `${from}px` }, { height: `${to}px` }], { duration: 180, easing: MOTION_EASE });
    CMD.sizing.onfinish = () => cmdSized();
    return;
  }
  cmdSized();
}

function cmdSized() {
  if (!CMD.list) return;
  CMD.sizing = null;
  CMD.list.classList.remove('sizing');
  if (typeof scrollersEdges === 'function') scrollersEdges(CMD.list);
}

function cmdName(item) {
  return item ? item.path || `${item.group}|${item.label}` : '';
}

function cmdMarks(item, text, term) {
  if (item.mark) return [item.mark];
  const low = text.toLowerCase();
  const spans = [];
  term.split(' ').filter(Boolean).forEach((word) => {
    let at = low.startsWith(word) ? 0 : -1;
    for (let from = low.indexOf(word); at < 0 && from >= 0; from = low.indexOf(word, from + 1)) if (!/[\p{L}\p{N}]/u.test(low[from - 1])) at = from;
    if (at < 0 && word.length > 2) at = low.indexOf(word);
    if (at >= 0) spans.push([at, at + word.length]);
  });
  return spans.sort((a, b) => a[0] - b[0]).reduce((out, span) => {
    const last = out[out.length - 1];
    if (last && span[0] <= last[1]) last[1] = Math.max(last[1], span[1]);
    else out.push(span);
    return out;
  }, []);
}

function cmdLabel(item, term) {
  const text = CMD.family ? item.name : item.label;
  const label = h('span', { class: 'cmd-label' });
  let at = 0;
  (term ? cmdMarks(item, text, term) : []).forEach(([from, to]) => {
    label.append(text.slice(at, from), h('b', { text: text.slice(from, to) }));
    at = to;
  });
  label.append(text.slice(at));
  return label;
}

function cmdHint(item) {
  if (item.values) {
    const now = item.values.find((value) => value.value === item.now());
    return [h('span', { class: 'cmd-hint', text: now ? now.name : '' }), h('span', { class: 'cmd-more', html: icon('chevron', 14) })];
  }
  if (CMD.family) return item.value === CMD.family.now() ? [h('span', { class: 'cmd-more here', html: icon('check', 16) })] : [];
  if (item.hint) return [h('span', { class: 'cmd-hint', text: item.hint })];
  const keys = CMD_KEYS[item.label];
  if (keys && !matchMedia('(pointer: coarse)').matches) return [h('span', { class: 'cmd-hint', text: keySaid(keys) })];
  return item.group.startsWith('Insert') ? [h('span', { class: 'cmd-hint', text: 'Insert' })] : [];
}

function cmdRow(item, index, term) {
  return h(
    'button',
    {
      type: 'button',
      class: `cmd-row${index === CMD.index ? ' on' : ''}`,
      id: `cmdRow${index}`,
      role: 'option',
      tabindex: '-1',
      'aria-selected': String(index === CMD.index),
      'data-i': index,
      onmousemove: () => {
        if (CMD.index === index) return;
        CMD.index = index;
        cmdMark(false);
      },
      onclick: () => cmdRun(index),
    },
    CMD.family ? null : h('span', { class: 'cmd-icon', html: icon(cmdIcon(item), 16) }),
    cmdLabel(item, term),
    ...cmdHint(item),
  );
}

function cmdDraw(term = '') {
  let index = 0;
  const kids = CMD.groups.flatMap((group) => [group.title ? h('div', { class: 'cmd-title', role: 'presentation', text: group.title }) : null, ...group.items.map((item) => cmdRow(item, index++, term))]).filter(Boolean);
  if (!CMD.shown.length) kids.push(h('div', { class: 'cmd-empty', text: 'Nothing found' }));
  CMD.list.replaceChildren(CMD.glow, ...kids);
  CMD.input.setAttribute('aria-activedescendant', CMD.shown.length ? `cmdRow${CMD.index}` : '');
  cmdGlow(false);
}

function cmdGlow(moving) {
  const row = CMD.list.querySelector('.cmd-row.on');
  CMD.glow.hidden = !row;
  if (!row) return;
  CMD.glow.classList.toggle('snap', !moving);
  CMD.glow.style.width = `${row.offsetWidth}px`;
  CMD.glow.style.height = `${row.offsetHeight}px`;
  CMD.glow.style.transform = `translate(${row.offsetLeft}px, ${row.offsetTop}px)`;
}

function cmdMark(reveal = true) {
  CMD.list.querySelectorAll('.cmd-row').forEach((row, index) => {
    row.classList.toggle('on', index === CMD.index);
    row.setAttribute('aria-selected', String(index === CMD.index));
  });
  cmdGlow(true);
  const row = CMD.list.querySelector('.cmd-row.on');
  CMD.input.setAttribute('aria-activedescendant', row ? row.id : '');
  if (!row || !reveal) return;
  if (!CMD.index) CMD.list.scrollTop = 0;
  else if (typeof feelReveal === 'function') feelReveal(row);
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

function cmdFold(family) {
  const back = CMD.family;
  if (family) CMD.was = CMD.input.value;
  CMD.family = family;
  CMD.input.value = family ? '' : CMD.was || '';
  CMD.input.placeholder = family ? family.label : 'Search';
  CMD.input.setAttribute('aria-label', family ? family.label : 'Search');
  CMD.root.classList.toggle('in-family', Boolean(family));
  CMD.mark.innerHTML = icon(family ? 'arrowLeft' : 'search', 18);
  CMD.mark.title = family ? 'Back' : '';
  CMD.mark.setAttribute('aria-label', family ? 'Back' : 'Search');
  cmdFilter(family ? '' : cmdName(back));
  CMD.input.focus();
  if (motionCalm()) return;
  const side = family ? 14 : -14;
  CMD.mark.firstElementChild.animate([{ opacity: 0, translate: `${side / 2}px 0` }, { opacity: 1, translate: '0 0' }], { duration: 200, easing: MOTION_EASE });
  [...CMD.list.querySelectorAll('.cmd-row, .cmd-title')].forEach((row) => row.animate([{ opacity: 0, translate: `${side}px 0` }, { opacity: 1, translate: '0 0' }], { duration: 200, easing: MOTION_EASE }));
}

function cmdRun(index) {
  const item = CMD.shown[index];
  if (!item) return;
  if (item.values) {
    cmdFold(item);
    return;
  }
  cmdRemember(item);
  cmdClose();
  setTimeout(() => item.run(), 30);
}

function cmdClose() {
  if (!CMD.open) return;
  CMD.open = false;
  CMD.seq += 1;
  CMD.lines = null;
  CMD.family = null;
  conceal(CMD.root, true);
  CMD.root = null;
}

function cmdLibrary() {
  const seq = CMD.seq;
  api('/api/library')
    .then((answer) => {
      CMD.known = answer.items || [];
      if (!CMD.open || seq !== CMD.seq) return;
      const had = CMD.docs.map((item) => item.path + item.label).join();
      CMD.docs = cmdDocs();
      if (CMD.family || CMD.docs.map((item) => item.path + item.label).join() === had) return;
      cmdFilter(CMD.index ? cmdName(CMD.shown[CMD.index]) : '');
    })
    .catch(() => null);
}

function cmdKeys(event) {
  const moves = ['ArrowDown', 'ArrowUp'].includes(event.key) || (['Home', 'End'].includes(event.key) && event.ctrlKey);
  if (moves || (['Home', 'End'].includes(event.key) && !CMD.input.value)) {
    event.preventDefault();
    cmdStep(event.key);
  } else if (event.key === 'Enter') {
    event.preventDefault();
    cmdRun(CMD.index);
  } else if (event.key === 'Backspace' && CMD.family && !CMD.input.value) {
    event.preventDefault();
    cmdFold(null);
  } else if (event.key === 'Escape') {
    event.preventDefault();
    event.stopPropagation();
    if (CMD.family) cmdFold(null);
    else cmdClose();
  }
}

function cmdOpen() {
  if (CMD.open) {
    cmdClose();
    return;
  }
  if (typeof closeMenu === 'function') closeMenu();
  CMD.open = true;
  CMD.family = null;
  CMD.was = '';
  CMD.lines = null;
  CMD.items = cmdItems().map(cmdReady);
  CMD.docs = cmdDocs();
  CMD.input = h('input', { type: 'text', class: 'cmd-input', spellcheck: 'false', autocomplete: 'off', role: 'combobox', 'aria-expanded': 'true', 'aria-controls': 'cmdList', 'aria-label': 'Search', placeholder: 'Search' });
  CMD.list = h('div', { class: 'cmd-list', id: 'cmdList', role: 'listbox', 'aria-label': 'Results' });
  CMD.glow = h('div', { class: 'cmd-glow snap', 'aria-hidden': 'true' });
  CMD.mark = h('button', { type: 'button', class: 'cmd-mark', tabindex: '-1', 'aria-label': 'Search', html: icon('search', 18), onclick: () => (CMD.family ? cmdFold(null) : CMD.input.focus()) });
  CMD.root = h('div', { class: 'cmd-back' }, h('div', { class: 'cmd-box', role: 'dialog', 'aria-label': 'Search' }, h('div', { class: 'cmd-head' }, CMD.mark, CMD.input), CMD.list));
  CMD.root.addEventListener('mousedown', (event) => {
    if (event.target === CMD.root) cmdClose();
    else if (!event.target.closest('.cmd-input, .cmd-row')) event.preventDefault();
  });
  CMD.input.addEventListener('input', () => cmdFilter());
  CMD.input.addEventListener('keydown', cmdKeys);
  focusKeep(CMD.root);
  document.body.append(CMD.root);
  cmdFilter();
  CMD.input.focus();
  cmdLibrary();
}

document.addEventListener(
  'keydown',
  (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      event.stopPropagation();
      const writing = !event.shiftKey && typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor && (FLOW.editor.view.hasFocus() || (sheetHere() && SHEET.root.contains(document.activeElement)));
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
