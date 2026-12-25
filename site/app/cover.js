const COVER_NONE = 'none';

const COVER_NAMES = { formal: 'Formal', modern: 'Modern', minimal: 'Minimal', banner: 'Banner', split: 'Split', image: 'Image', free: 'Your own' };

function coverName(style) {
  if (style === 'classic') return typeof whoIB === 'function' && whoIB() ? 'IB standard' : 'Standard';
  return COVER_NAMES[style] || style;
}

const coverPics = () => [
  { value: COVER_NONE, label: 'None', art: setSheet(`<text class="sp-serif" x="8" y="15">Title</text>${setLines(8, 22, 44, 9, 5, [1, 0.94, 1, 0.7])}`) },
  {
    value: 'classic',
    label: coverName('classic'),
    art: setSheet(`<rect class="sp-text" x="14" y="26" width="32" height="2.6" rx="1.3"/><rect class="sp-accent" x="18" y="34" width="24" height="1.8" rx="0.9"/>${setLines(21, 60, 18, 2, 5)}`),
  },
  { value: 'formal', label: coverName('formal'), art: setSheet(`<path class="sp-rule" d="M7 7h46v62H7z"/><path class="sp-rule" d="M10 10h40v56H10z"/><rect class="sp-text" x="16" y="28" width="28" height="2.6" rx="1.3"/>${setLines(21, 37, 18, 1, 5)}${setLines(22, 56, 16, 1, 5)}`) },
  { value: 'modern', label: coverName('modern'), art: setSheet(`<rect class="sp-accent" x="8" y="12" width="3" height="52" rx="1.5"/><rect class="sp-text" x="16" y="24" width="32" height="3" rx="1.5"/><rect class="sp-text" x="16" y="30" width="22" height="3" rx="1.5"/>${setLines(16, 56, 18, 2, 5)}`) },
  { value: 'minimal', label: coverName('minimal'), art: setSheet(`<rect class="sp-text" x="9" y="12" width="26" height="2.6" rx="1.3"/>${setLines(9, 62, 16, 1, 5)}`) },
  { value: 'banner', label: coverName('banner'), art: setSheet(`<rect class="sp-accent" width="60" height="29"/><rect class="sp-paper" x="10" y="13" width="32" height="3" rx="1.5"/>${setLines(10, 40, 26, 1, 5)}${setLines(10, 58, 18, 2, 5)}`) },
  { value: 'split', label: coverName('split'), art: setSheet(`<rect class="sp-accent" width="22" height="76"/><rect class="sp-text" x="28" y="26" width="25" height="2.8" rx="1.4"/><rect class="sp-text" x="28" y="32" width="17" height="2.8" rx="1.4"/>${setLines(28, 58, 16, 2, 5)}`) },
  { value: 'image', label: coverName('image'), art: setSheet(`<rect class="sp-soft" width="60" height="42"/><circle class="sp-sun" cx="44" cy="13" r="4.5"/><path class="sp-hill" d="M0 42V34l15-14 12 11 9-8 24 19z"/><rect class="sp-text" x="9" y="50" width="32" height="2.8" rx="1.4"/>${setLines(9, 58, 20, 1, 5)}`) },
  { value: 'free', label: coverName('free'), art: setSheet(`<rect class="sp-soft" x="9" y="10" width="24" height="18" rx="2"/><circle class="sp-accent" cx="44" cy="40" r="7"/><rect class="sp-text" x="9" y="38" width="22" height="2.8" rx="1.4"/><path class="sp-pen" d="M9 58h30"/>${setLines(9, 64, 16, 1, 5)}`) },
];

function coverText(label, key, placeholder = '') {
  let value = headerValue(key);
  if (key === 'session' && !value) {
    const found = String(S.source || '').split(/\n---/)[0].match(/^cover-line\s*:\s*session\s*:\s*(.+)$/im);
    if (found) value = found[1].trim();
  }
  return settingRow(label, h('div', { class: 'field' }, wrapText(value, (text) => setHeader(key, text), placeholder)));
}

function coverCredit() {
  const row = coverText('Credit', 'cover-credit');
  row.classList.add('line');
  return row;
}

function coverPicture(label, key) {
  const value = headerValue(key);
  const again = () => {
    const page = document.querySelector('#panel .set-page[data-section="cover"]');
    if (page) page.redraw();
  };
  const box = h('div', { class: 'cover-picture' }, fileChooser({
    value,
    accept: 'image/*',
    label: 'Choose',
    onPick: (path) => {
      setHeader(key, path);
      again();
    },
  }));
  if (value) {
    box.append(h('button', {
      type: 'button',
      class: 'round small danger',
      html: icon('trash', 14),
      title: 'Remove',
      'aria-label': 'Remove',
      onclick: () => {
        setHeader(key, '');
        again();
      },
    }));
  }
  return settingRow(label, h('div', { class: 'field' }, box));
}

function coverDate() {
  const input = h('input', { type: 'text', spellcheck: 'false', 'aria-label': 'Date' });
  input.value = headerValue('date');
  input.addEventListener('input', () => setHeader('date', input.value));
  const today = h('button', {
    type: 'button',
    class: 'set-today',
    text: 'Today',
    onclick: () => {
      input.value = 'today';
      setHeader('date', 'today');
    },
  });
  return settingRow('Date', h('div', { class: 'field cover-date' }, input, today));
}

function coverWanted() {
  return !/^(no|off|false)$/i.test(headerValue('cover') || S.settings.cover || 'yes');
}

function coverPick(value) {
  if (value === COVER_NONE) return setHeader('cover', 'no');
  if (!coverWanted()) setHeader('cover', 'yes');
  if (value === 'free') return afterPaint().then(() => openCoverFree());
  return setHeader('cover-style', value === 'classic' ? '' : value);
}

function settingsCover() {
  const on = coverWanted();
  const style = headerValue('cover-style') || 'classic';
  const ib = typeof whoIB === 'function' && whoIB();
  const plain = style === 'classic';
  const pics = setPics('Cover', coverPics(), on ? style : COVER_NONE, (value) => {
    coverPick(value);
    if (value !== 'free') pics.closest('.set-page').redraw();
  }, 3);
  const wordCount = /^(no|off|false|none)$/i.test(headerValue('word-count'));
  if (!on) return { label: 'Cover', icon: 'cover', kids: [pics, coverText('Title', 'title'), coverText('Subject', 'subject')] };
  const edit = h('button', { type: 'button', class: 'pill ghost set-wide', html: `${icon('shapes', 16)}<span>Edit on the page</span>`, onclick: () => afterPaint().then(() => openCoverFree(style === 'free' ? null : style)) });
  const colours = [
    settingRow('Colour', h('div', { class: 'field' }, colourButton(headerValue('cover-color'), (value) => setHeader('cover-color', value)))),
    settingRow('Text colour', h('div', { class: 'field' }, colourButton(headerValue('cover-text'), (value) => setHeader('cover-text', value)))),
  ];
  const align = settingRow('Align', h('div', { class: 'field' }, segmented([
    { value: 'left', icon: 'alignLeft', title: 'Left' },
    { value: 'center', icon: 'alignCenter', title: 'Centre' },
    { value: 'right', icon: 'alignRight', title: 'Right' },
  ], headerValue('cover-align') || 'center', (value) => setHeader('cover-align', value === 'center' ? '' : value))));
  const picture = coverPicture('Image', 'cover-image');
  const front = plain
    ? [coverText('Title', 'title'), coverText('Question', 'question'), coverText('Subject', 'subject')]
    : [style === 'image' ? picture : null, coverText('Title', 'title'), coverText('Subtitle', 'subtitle'), coverText('Author', 'author'), coverDate()];
  const more = [
    ...(plain ? [] : [coverText('Question', 'question'), coverText('Subject', 'subject')]),
    ...(ib ? [coverText('Category', 'category', 'Category 1'), coverText('Session', 'session', 'May 2027')] : []),
    ...(plain ? [] : [...(ib ? [coverText('Candidate', 'candidate', 'Candidate number'), coverText('Supervisor', 'supervisor')] : []), coverText('School', 'school'), coverText('Course', 'course')]),
    ...colours,
    align,
    style === 'image' ? null : picture,
    headerValue('cover-image') && !['classic', 'banner', 'split'].includes(style) ? coverCredit() : null,
    coverPicture('Logo', 'cover-logo'),
    settingRow('Word count', setSwitch(!wordCount, (yes) => setHeader('word-count', yes ? '' : 'off'), 'Word count')),
  ];
  return { label: 'Cover', icon: 'cover', kids: [pics, edit, ...front, setMore('cover', more)] };
}
