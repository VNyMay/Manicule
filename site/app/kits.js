const CITE_STYLES = [
  { value: 'apa', label: 'APA 7' },
  { value: 'mla', label: 'MLA 9' },
  { value: 'harvard', label: 'Harvard' },
  { value: 'chicago-notes', label: 'Chicago notes' },
  { value: 'chicago', label: 'Chicago author-date' },
  { value: 'ieee', label: 'IEEE' },
];

function kitChoiceValue(choices, current) {
  const text = String(current ?? '').trim().toLowerCase();
  const same = choices.find((choice) => String(choice[0]).toLowerCase() === text);
  if (same) return same[0];
  const named = choices.find((choice) => choice[0] === '' && String(choice[1]).toLowerCase() === text);
  return named ? named[0] : current;
}

const KIT_RARE = new Set(['Decimal places', 'Before numbers', 'After numbers', 'Legend', 'Seed', 'Number style', 'Fields on top', 'Row height', 'Spacing', 'Thin frame', 'Grid', 'Number every', 'Print', 'Show', 'Square size (mm)', 'Compare with normal', 'Citation style', 'Shade', 'Mark']);

const KIT_FRONT = {
  memo: ['To', 'From', 'Date', 'Subject'],
  minutes: ['Meeting', 'Date', 'Present', 'Next meeting'],
  invoice: ['Invoice no.', 'Date', 'From', 'To', 'Tax rate', 'Currency'],
  quotation: ['Quote no.', 'Date', 'From', 'To', 'Tax rate', 'Currency'],
  receipt: ['Receipt no.', 'Date', 'From', 'Received from', 'Tax rate', 'Currency'],
  jobdesc: ['Job title', 'Reports to', 'Location', 'Hours', 'Salary'],
  persona: ['Name', 'Role', 'Age', 'Lives in', 'Image'],
  interview: ['Candidate', 'Role', 'Interviewer', 'Date'],
  bookcard: ['ISBN', 'Title', 'Author'],
  results: ['Measured', 'Mean'],
};

function kitFront(kit, options) {
  const named = KIT_FRONT[kit.kind];
  if (named) return new Set(options.filter((option) => named.includes(option.label)).map((option) => option.key));
  if (kit.hasBody === false && options.length <= 5) return new Set(options.map((option) => option.key));
  const most = Math.max(1, (kit.hasBody === false ? 7 : 4) - (kit.argTitle ? 1 : 0) - (kit.argWords ? kit.argWords.length : 0) - (kit.argNumber ? 1 : 0));
  return new Set(options.filter((option) => !KIT_RARE.has(option.label)).slice(0, most).map((option) => option.key));
}

function kitRoomy(choices) {
  return choices.length > 3 || choices.some((choice) => choice.label.length > 12) || choices.reduce((total, choice) => total + choice.label.length, 0) > 20;
}

function registerKit(spec) {
  spec.kinds.forEach((kit) => {
    const options = kit.options || [];
    const keys = { ...SHARED, ...(kit.keys || {}) };
    options.forEach((option) => {
      if (option.type === 'header') return;
      keys[option.key] = option.type === 'switch' ? 'y' : option.type === 'number' ? 'n' : option.type === 'file' ? 'f' : option.type === 'choice' ? option.choices.map((choice) => choice[0]) : 't';
    });
    if (kit.caption === false) delete keys.id;
    BLOCKS[kit.kind] = { label: kit.label, keys, body: kit.bodyLabel || 'Content', nocap: kit.caption === false };
    if (kit.iconPath) ICONS[kit.kind] = kit.iconPath;
    TEMPLATES.push({ group: spec.group, id: kit.kind, label: kit.label, icon: kit.iconPath ? kit.kind : kit.icon || 'diagram', kind: kit.kind, lines: kit.template, starter: kit.starter, words: [kit.words, kit.keywords, spec.words].flat().filter(Boolean).join(' ') });
    PANELS[kit.kind] = (model, body, range) => {
      if (CALLOUT_TONES.some((item) => item.kind === kit.kind)) body.append(calloutKindSection(model, range), section(null, calloutTitleLine(model)));
      if (kit.hasBody !== false) {
        if (isProse(range) && !range.uid) body.append(section(null, proseHint()));
        else body.append(blockData(model, kit.kind, kit.bodyTitle || 'Content'));
      }
      const caption = kit.caption !== false ? captionSection(model) : null;
      const held = new Set(kit.hasBody === false ? [] : dataHeld(kit.kind));
      const open = options.filter((option) => !held.has(option.key) && !optionOff(kit.kind, option, model));
      const front = kitFront(kit, open);
      const rare = [];
      const rows = [];
      const place = (option, node) => (front.has(option.key) ? rows : rare).push(node);
      open.forEach((option) => place(option, (() => {
        const current = rowGet(model, option.key, option.value ?? '');
        if (option.type === 'header') {
          const choices = option.choices.map((choice) => ({ value: choice[0], label: choice[1] }));
          const picked = (headerValue(option.key) || option.value || '').toLowerCase();
          const pick = (value) => (option.key === 'citations' ? setCitationStyle(value) : setHeader(option.key, value));
          return choices.length > 3 ? line(option.label, cards(choices, picked, pick, 2)) : stackLine(option.label, segmented(choices, picked, pick));
        }
        if (option.type === 'switch') {
          return line(option.label, switchField(['yes', 'true', 'on'].includes(String(current).toLowerCase()), (on) => {
            rowSet(model, option.key, on ? 'yes' : 'no');
            commitPanel(150);
          }));
        }
        if (option.type === 'choice') {
          const choices = option.choices.map((choice) => ({ value: choice[0], label: choice[1] }));
          const picked = String(current ?? '').trim() ? kitChoiceValue(option.choices, current) : (choices.find((choice) => choice.value === '') || choices[0]).value;
          const pick = (value) => {
            rowSet(model, option.key, value);
            optionPicked(kit.kind, option, model);
            commitPanel(150);
          };
          if (kitRoomy(choices)) {
            if (!choices.some((choice) => choice.value === picked)) choices.push({ value: picked, label: picked });
            return line(option.label, h('div', { class: 'field' }, dropdown({ choices, value: picked, onPick: pick })));
          }
          return stackLine(option.label, segmented(choices, picked, pick));
        }
        if (option.type === 'file') {
          return stackLine(option.label, fileChooser({ value: current, accept: option.accept || '', label: option.choose || 'Choose file', onPick: (path) => {
            rowSet(model, option.key, path);
            commitPanel(150);
            renderPanel();
          } }));
        }
        if (option.type === 'number') {
          return line(option.label, stepper({ value: Number(current) || Number(option.value) || 0, min: option.min ?? 0, max: option.max ?? 99, onChange: (value) => {
            rowSet(model, option.key, String(value));
            commitPanel(250);
          } }));
        }
        return optionField(kit.kind, option, model) || line(option.label, plainInput(current, (value) => {
          rowSet(model, option.key, value);
          commitPanel(500);
        }, option.placeholder || ''));
      })()));
      if (kit.argTitle) {
        rows.unshift(line('Title', plainInput(model.args || '', (value) => {
          model.args = value.trim();
          commitPanel(600);
        }, kit.argTitle)));
      }
      if (kit.argWords) {
        const sets = kit.argWords.map((group) => group.choices.map((choice) => choice[0]).filter(Boolean));
        const words = () => String(model.args || '').split(/\s+/).filter(Boolean);
        const picks = () => sets.map((set) => words().find((word) => set.includes(word)) || '');
        kit.argWords.slice().reverse().forEach((group, back) => {
          const index = kit.argWords.length - 1 - back;
          rows.unshift(line(group.label, h('div', { class: 'field' }, dropdown({
            choices: group.choices.map(([value, label]) => ({ value, label })),
            value: picks()[index],
            onPick: (value) => {
              const chosen = picks();
              chosen[index] = value;
              const others = words().filter((word) => !sets.some((set) => set.includes(word)));
              model.args = [chosen[0], ...others, ...chosen.slice(1)].filter(Boolean).join(' ');
              commitPanel(150);
            },
          }))));
        });
      }
      if (kit.argNumber) {
        const spec = kit.argNumber;
        rows.unshift(line(spec.label, stepper({ value: Number(String(model.args || '').trim()) || spec.min, min: spec.min, max: spec.max, onChange: (value) => {
          model.args = String(value);
          commitPanel(250);
        } })));
      }
      const settings = rows.length ? section('Options', ...rows) : null;
      if (settings && kit.hasBody === false) settings.dataset.tab = 'content';
      body.append(...[settings, rare.length ? onTab(section('Options', ...rare), 'more') : null, caption].filter(Boolean));
      if (kit.layout !== false) body.append(layoutSection(model, 'diagram', range));
      moreSection(body, model, kit.kind, ['caption', 'source', 'width', 'align', 'wrap', ...options.map((option) => option.key)]);
    };
  });
}
