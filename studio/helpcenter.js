const HELP_MAIN = 8;

const HELP_QUESTIONS = [
  ['How do I cite a source?', 'Open Sources at the top and paste a link, DOI, ISBN or title. Then type @ in your text and pick it, or press Cite beside it.'],
  ['How do I add a chart, table or image?', 'Press Insert in the toolbar, or type / on an empty line. You can also drag an image onto the page.'],
  ['How do I change fonts, margins or the cover?', 'Press Design at the top. Page has the look, font and margins. Cover has the title page. Headings and Contents have their own places in the list.'],
  ['How is my word count worked out?', 'Only your main text. The cover, contents, captions, tables, code, footnotes, citations, references and appendices are not counted. The outline shows the count for each section. Click the word count for more.'],
  ['How do I check my document before I hand it in?', 'Press Check at the top. Problems come first, each with a button that takes you there. Below is a checklist you can tick.'],
  ['How do I save a PDF or a Word file?', 'Press Export, pick PDF or Word and press the button. For part of a PDF, click the pages you want.'],
  ['Can I get an older version back?', 'Click Saved at the bottom left to open Version history. Every version is kept and you can restore any of them.'],
  ['How can I show that I wrote it myself?', 'Open Proof at the top. It shows when and how you wrote. To share it, press Export and pick Review copy.'],
  ['How do I change a chart or table?', 'Click it. Tables are edited right on the page, everything else in the panel on the right.'],
  ['How do I add a footnote?', 'Press Ctrl+Alt+F, or press Insert and choose Footnote. Footnotes do not count toward your words. Click a footnote at the bottom of the page to edit it.'],
  ['How do I plan my argument?', 'Open Think at the top. Your main question is the big card. Select it and press Tab to add a claim, then add sources and quotes under each claim. Claims without evidence turn amber.'],
  ['How do I change the page numbers, header or footer?', 'Point at the top or bottom of a page and click. Type your text and add Page, Pages, Section, Title or Date. The # button sets where page numbers go and how they look.'],
  ['How do I change the citation style (APA, MLA, Harvard, Chicago, IEEE)?', 'Open Sources at the top and pick the Citation style. Every citation and the reference list change at once. Chicago notes turns every citation into a numbered footnote.'],
  ['Can the contents page show word counts?', 'Yes. Press Design, open Contents, then More, and set Word counts. To choose a single heading, open its text style menu and tick Word count in contents.'],
  ['How do tabs work?', 'Open the Outline with the button at the top left and press + to add a tab. A new tab prints after the one above it. For notes, open the \u22ee menu and turn off Print this tab. That tab then stays out of your PDF and word count. The same menu renames it, adds a subtab or picks an emoji. Drag a tab to move it, or drop it on another tab to make it a subtab.'],
  ['How do I refer to a figure or table?', 'Type @ and pick the figure or table. The number updates by itself when things move.'],
  ['Where is my reference list (bibliography or works cited)?', 'It is made for you from the sources you cite, under References at the end. If it is missing, open Sources and press Add reference list to the page.'],
  ['How do I add an appendix?', 'Add a heading at the end that starts with Appendix, for example Appendix A: Raw data. It is not numbered and not counted.'],
  ['How do I leave an appendix or a section out of the word count?', 'Start the heading with Appendix and it is left out automatically, like References. For any other section, open the heading text style menu and untick Counts toward the word limit.'],
  ['How do I change the colours or size of the app?', 'Press Design, then App settings at the bottom of the list. On Home, press the palette at the top right.'],
  ['Is what I see what prints?', 'Yes. The pages you write on are the pages of your PDF, with the same breaks, page numbers and footnotes. They settle a moment after you stop typing.'],
  ['Is my work saved?', 'Yes, as you type. Nothing is lost if the app closes.'],
  ['How do I make a backup?', 'On Home, find the line that says where your documents are kept. Press its button and pick a cloud folder like OneDrive, another drive or a backup file. A backup folder keeps up with your changes by itself.'],
  ['How do I restore a backup, or move to a new computer?', 'On Home, find the line that says where your documents are kept. Press its button, choose Restore a backup and pick your backup folder or file. Documents you already have stay as they are.'],
];

const HELP_ALSO = {
  mla: 'citation style', apa: 'citation style', harvard: 'citation style', chicago: 'citation style', ieee: 'citation style',
  referencing: 'cite citation', reference: 'reference', references: 'reference', bibliography: 'reference', 'works cited': 'reference',
  appendices: 'appendix', footnotes: 'footnote', pictures: 'image', picture: 'image', images: 'image', photo: 'image',
  graph: 'chart', graphs: 'chart', words: 'word', wordcount: 'word count', toc: 'contents', margin: 'margins', font: 'fonts',
  docx: 'word', pdf: 'export', sync: 'cloud', dropbox: 'cloud', google: 'cloud', icloud: 'cloud', usb: 'drive', undo: 'version', history: 'version', theme: 'colours', dark: 'colours', settings: 'design app',
};

const HELP_LESSONS = {
  'How do I cite a source?': 'cite',
  'How do I add a chart, table or image?': 'insert',
  'How do I save a PDF or a Word file?': 'export',
  'Is what I see what prints?': 'print',
  'How do I plan my argument?': 'think',
  'How do I check my document before I hand it in?': 'check',
};

function helpShowMe(question) {
  const lesson = HELP_LESSONS[question];
  if (!lesson || typeof learnRun !== 'function') return null;
  const button = h('button', { type: 'button', class: 'pill soft small help-show', html: `${icon('learn', 15)}<span>Show me</span>` });
  button.addEventListener('click', (event) => {
    event.preventDefault();
    helpClose();
    learnRun(lesson);
  });
  return button;
}

function helpMatch(text, term) {
  const low = text.toLowerCase();
  if (low.includes(term)) return true;
  return term.split(/\s+/).filter(Boolean).every((word) => low.includes(word) || (HELP_ALSO[word] || '').split(' ').some((other) => other && low.includes(other)) || (word.length > 4 && low.includes(word.slice(0, -1))));
}

function helpClose() {
  conceal(document.querySelector('#helpSheet:not(.leaving)'), true);
}

function helpOpen(question) {
  if (document.querySelector('#helpSheet:not(.leaving)')) {
    helpClose();
    if (typeof question !== 'string') return;
  }
  const open = Boolean(S.name) && !document.documentElement.classList.contains('home');
  const action = (iconName, label, run, show = true) => {
    if (!show) return null;
    const button = h('button', { type: 'button', class: 'help-act list-row', html: `${icon(iconName, 17)}<span>${label}</span>` });
    button.addEventListener('click', () => {
      helpClose();
      run();
    });
    return button;
  };
  const actions = h(
    'div',
    { class: 'help-acts' },
    ...[
      action('learn', 'Learn Manicule', () => (typeof learnCourse === 'function' ? learnCourse() : startTour(true))),
      action('keyboard', 'Keyboard shortcuts', () => flowShortcuts(), typeof flowShortcuts === 'function'),
      action('box', 'What each block does', () => {
        reveal($('#palette'));
        const toggle = $('#palette .palette-help');
        if (toggle && !$('#palette').classList.contains('helping')) toggle.click();
      }, open),
      action('page', 'See the sample', () => openSample()),
      action('news', "What's new", () => whatsNew(true), typeof whatsNew === 'function'),
      action('warn', 'Report a problem', () => reportOpen(), typeof reportOpen === 'function'),
    ].filter(Boolean),
  );
  const search = h('input', { type: 'search', class: 'fpop-input help-search', placeholder: 'What do you want to do?', 'aria-label': 'Search help', spellcheck: 'false' });
  const list = h('div', { class: 'help-list' });
  let all = typeof question === 'string';
  const more = h('button', { type: 'button', class: 'help-all', html: `<span>All questions</span>${icon('chevron', 15)}` });
  more.addEventListener('click', () => {
    all = true;
    const known = new Set([...list.querySelectorAll('.help-q')].map((row) => row.dataset.key));
    draw();
    const fresh = [...list.querySelectorAll('.help-q')].filter((row) => !known.has(row.dataset.key));
    fresh.forEach((row) => typeof growIn === 'function' && growIn(row));
    if (fresh[0]) fresh[0].querySelector('summary').focus({ preventScroll: true });
  });
  const draw = () => {
    const term = search.value.trim().toLowerCase();
    const rows = HELP_QUESTIONS.filter(([q, a]) => !term || helpMatch(`${q} ${a}`, term))
      .map((row, order) => ({ row, order, top: term && helpMatch(row[0], term) ? 0 : 1 }))
      .sort((x, y) => x.top - y.top || x.order - y.order)
      .map((item) => item.row);
    if (term && typeof TEMPLATES !== 'undefined' && typeof HELP !== 'undefined') {
      TEMPLATES.forEach((template) => {
        const [what, how] = HELP[template.id] || HELP[template.kind] || [];
        if (!what) return;
        const text = `${template.label} ${template.group || ''} ${what} ${how || ''}`.toLowerCase();
        if (helpMatch(text, term)) rows.push([`${template.label} (block)`, `${what}${how ? ` ${how}` : ''} Add it with the Insert button.`]);
      });
    }
    const fill = () => {
      const short = !term && !all;
      list.replaceChildren(...rows.slice(0, short ? HELP_MAIN : 40).map(([q, a]) => h('details', { class: 'help-q', name: 'help-q', 'data-key': q }, helpAsk(q), h('p', { text: keyLabel(a) }), helpShowMe(q))));
      if (!rows.length) list.append(h('div', { class: 'fempty', text: 'Nothing found' }));
      if (short) list.append(more);
    };
    if (list.isConnected && !all) flipKeyed('#helpSheet .help-q', 'data-key', fill);
    else fill();
  };
  search.addEventListener('input', draw);
  search.addEventListener('keydown', (event) => event.stopPropagation());
  const step = (event) => {
    const rows = [search, ...list.querySelectorAll('.help-q > summary')];
    const at = rows.indexOf(document.activeElement);
    if (at < 0) return;
    let next = -1;
    if (event.key === 'ArrowDown') next = Math.min(rows.length - 1, at + 1);
    else if (event.key === 'ArrowUp') next = Math.max(0, at - 1);
    else if (event.key === 'Enter' && at === 0 && rows.length > 1) {
      rows[1].parentNode.open = true;
      next = 1;
    }
    if (next < 0) return;
    event.preventDefault();
    rows[next].focus({ preventScroll: true });
    if (typeof feelReveal === 'function') feelReveal(rows[next]);
    else rows[next].scrollIntoView({ block: 'nearest' });
  };
  search.addEventListener('keydown', step);
  list.addEventListener('keydown', step);
  draw();
  const back = h('div', { id: 'helpSheet', class: 'keys-back' });
  const card = h(
    'div',
    { class: 'keys-card help-sheet' },
    h('div', { class: 'keys-head' }, h('span', { text: 'Help' }), h('button', { type: 'button', class: 'round', html: icon('close', 16), title: 'Close', onclick: helpClose })),
    search,
    list,
    actions,
  );
  back.append(card);
  back.addEventListener('mousedown', (event) => {
    if (event.target === back) helpClose();
  });
  focusKeep(back);
  document.body.append(back);
  const asked = typeof question === 'string' && [...list.querySelectorAll('.help-q')].find((row) => row.dataset.key === question);
  if (asked) {
    asked.open = true;
    setTimeout(() => {
      const head = asked.querySelector('summary');
      head.focus({ preventScroll: true });
      if (typeof feelReveal === 'function') feelReveal(head);
      else head.scrollIntoView({ block: 'nearest' });
    }, 0);
    return;
  }
  setTimeout(() => search.focus({ preventScroll: true }), 0);
}

document.addEventListener('keydown', (event) => {
  const sheet = [...document.querySelectorAll('.keys-back:not(.leaving)')].pop();
  if (!sheet || sheet.contains(event.target) || event.key === 'Escape' || event.key === 'F1') return;
  const field = sheet.querySelector('input:not([type=checkbox]):not([type=radio]), textarea');
  if (field && event.key === 'Tab') return;
  event.preventDefault();
  event.stopPropagation();
  if (!field) return;
  field.focus({ preventScroll: true });
  if (event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
    field.setRangeText(event.key, field.selectionStart, field.selectionEnd, 'end');
    field.dispatchEvent(new Event('input', { bubbles: true }));
  }
}, true);

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && document.querySelector('#helpSheet:not(.leaving)')) {
    event.preventDefault();
    event.stopPropagation();
    helpClose();
  } else if (event.key === 'F1') {
    event.preventDefault();
    helpOpen();
  }
}, true);

function helpAsk(question) {
  const row = h('summary', { html: icon('chevron', 16) });
  row.prepend(h('span', { text: question }));
  return row;
}

function helpButton(id) {
  const button = h('button', { id, type: 'button', class: 'round help-btn', title: 'Help (F1)', 'aria-label': 'Help', text: '?' });
  button.addEventListener('click', () => helpOpen());
  return button;
}

window.addEventListener('DOMContentLoaded', () => {
  const dock = document.getElementById('dock');
  if (dock) dock.append(helpButton('helpBtn'));
  const search = document.getElementById('searchBtn');
  if (search) {
    search.title = 'Search (Ctrl+Shift+K)';
    search.setAttribute('aria-label', 'Search');
  }
  if (typeof cmdItems !== 'function') return;
  const base = cmdItems;
  cmdItems = function () {
    const items = base.apply(this, arguments);
    HELP_QUESTIONS.forEach(([q, a]) => items.push({ label: q, group: 'Help', run: () => helpOpen(q), words: `${q} help ${a}`.toLowerCase(), icon: 'info', answer: true }));
    return items;
  };
});

async function openSample() {
  const state = await api('/api/sample').catch(() => ({ error: 'Could not open the sample' }));
  if (state.error) return toast(state.error, true);
  load(state);
  setTimeout(() => S.sample && toast('Sample. Changes here are not kept.', false, [{ label: 'Keep a copy', run: keepSample }]), 900);
}

async function keepSample() {
  if (!S.sample) return;
  if (typeof settle === 'function') await settle();
  const state = await api('/api/sample_keep').catch(() => ({ error: 'Could not keep a copy' }));
  if (state.error) return toast(state.error, true);
  load(state);
  toast('Kept in your documents', 'ok');
}
