const OPTION_COLUMNS = {
  sparklines: [', ', 'latest', [['latest', 'Latest'], ['first', 'First'], ['min', 'Lowest'], ['max', 'Highest'], ['average', 'Average']]],
  freqtable: [', ', 'tally', [['tally', 'Tally'], ['relative', 'Relative'], ['percent', 'Percent'], ['cumulative', 'Running total']]],
  planets: [' ', 'diameter mass distance period gravity', [['diameter', 'Diameter'], ['mass', 'Mass'], ['distance', 'Distance'], ['period', 'Year'], ['gravity', 'Gravity'], ['temperature', 'Temperature'], ['density', 'Density'], ['day', 'Day']]],
  constants: [', ', '', [['c', 'Speed of light'], ['h', 'Planck'], ['e', 'Charge of an electron'], ['me', 'Mass of an electron'], ['mp', 'Mass of a proton'], ['mn', 'Mass of a neutron'], ['u', 'Atomic mass unit'], ['na', 'Avogadro'], ['k', 'Boltzmann'], ['r', 'Gas constant'], ['f', 'Faraday'], ['g', 'Gravity, G'], ['gn', 'Gravity, g'], ['e0', 'Permittivity'], ['mu0', 'Permeability'], ['ke', 'Coulomb'], ['sigma', 'Stefan-Boltzmann'], ['b', 'Wien'], ['ev', 'Electronvolt'], ['vm', 'Molar volume']]],
  triggraph: [', ', 'amplitude, period, axis', [['amplitude', 'Amplitude'], ['period', 'Period'], ['axis', 'Middle line'], ['max', 'Highest points'], ['min', 'Lowest points']]],
  plot: [', ', '', [['roots', 'Roots'], ['y-intercept', 'y-intercept'], ['turning points', 'Turning points'], ['asymptotes', 'Asymptotes'], ['intersections', 'Crossing points']]],
  regression: [', ', 'equation, r', [['equation', 'Equation'], ['r', 'r'], ['r2', 'r²']]],
  binomial: [', ', '', [['mean', 'Mean and variance']]],
  poisson: [', ', '', [['mean', 'Mean and variance']]],
  argand: [', ', '', [['modulus', 'Modulus'], ['argument', 'Argument']]],
  riemann: [', ', 'sum, exact', [['sum', 'Sum'], ['exact', 'Exact area'], ['error', 'Error']]],
  cumfreq: [', ', 'median, quartiles', [['median', 'Median'], ['quartiles', 'Quartiles'], ['percentile 90', '90th percentile'], ['percentile 10', '10th percentile']]],
  summarystats: [', ', 'n, mean, median, mode, min, q1, q3, max, range, iqr, sd, sdp', [['n', 'Count'], ['mean', 'Mean'], ['median', 'Median'], ['mode', 'Mode'], ['min', 'Lowest'], ['q1', 'Lower quartile'], ['q3', 'Upper quartile'], ['max', 'Highest'], ['range', 'Range'], ['iqr', 'Quartile range'], ['sd', 'Sample SD'], ['sdp', 'Population SD'], ['var', 'Sample variance'], ['varp', 'Population variance'], ['sum', 'Sum']]],
  probdist: [', ', 'mean, variance', [['mean', 'Mean'], ['variance', 'Variance'], ['sd', 'Standard deviation']]],
  solid: [', ', 'volume, surface', [['volume', 'Volume'], ['surface', 'Surface area']]],
  periodictable: [' ', 'number symbol mass', [['number', 'Number'], ['symbol', 'Symbol'], ['name', 'Name'], ['mass', 'Mass'], ['en', 'Electronegativity']]],
  element: [' ', 'number symbol name mass', [['number', 'Number'], ['symbol', 'Symbol'], ['name', 'Name'], ['mass', 'Mass'], ['en', 'Electronegativity']]],
  projectile: [' ', 'range height components', [['range', 'Range'], ['height', 'Height'], ['components', 'Components'], ['time', 'Time']]],
  electrons: [' ', 'shells config', [['shells', 'Shells'], ['config', 'Configuration'], ['boxes', 'Boxes']]],
  seqplot: [', ', 'terms', [['terms', 'Terms'], ['sums', 'Sums'], ['limit', 'Limit']]],
  hazards: [', ', '', [['flammable', 'Flammable'], ['toxic', 'Toxic'], ['corrosive', 'Corrosive'], ['harmful', 'Harmful'], ['oxidising', 'Oxidising'], ['explosive', 'Explosive'], ['gas', 'Gas under pressure'], ['health', 'Health hazard'], ['environment', 'Environment']]],
};

const OPTION_SPAN = { as: 'span', join: ' to ' };
const OPTION_DASH = { as: 'span', join: '-' };
const OPTION_MM = { as: 'unit', units: ['mm'] };
const OPTION_PAPER = { as: 'unit', units: ['mm', 'page'], names: { page: 'Whole page' } };
const OPTION_MEASURE = { as: 'measure' };
const OPTION_FIELDS_TOP = { as: 'boxes', sep: ',' };
const OPTION_IMAGE = { as: 'image' };
const OPTION_CURRENCY = { as: 'suggest', list: ['£', '€', '$', 'GBP', 'EUR', 'USD', 'EGP', 'SAR', 'AED', 'INR', 'JPY', 'CAD', 'AUD', 'CHF'] };
const chipsOf = (add, more = {}) => ({ as: 'chips', sep: ',', add, ...more });
const pairOf = (...names) => ({ as: 'pair', names, join: ', ' });
const picksOf = (kind) => ({ as: 'picks', join: OPTION_COLUMNS[kind][0], start: OPTION_COLUMNS[kind][1], list: OPTION_COLUMNS[kind][2] });
const namesOf = (from, many = false) => ({ as: 'names', from, many });

const OPTION_FORMS = {
  ...Object.fromEntries(Object.keys(OPTION_COLUMNS).map((kind) => [`${kind}.show`, picksOf(kind)])),
  'incline.forces': { as: 'picks', join: ' ', start: 'weight normal friction', list: [['weight', 'Weight'], ['normal', 'Normal'], ['friction', 'Friction'], ['push', 'Push']] },
  'motiongraphs.graphs': { as: 'picks', join: ' ', start: 's v a', list: [['s', 'Displacement'], ['v', 'Velocity'], ['a', 'Acceleration']] },
  'arithmetic.ops': { as: 'picks', join: ' ', start: '+', list: [['+', '+'], ['-', '−'], ['x', '×'], ['÷', '÷']] },
  'shortcuts.platforms': { as: 'picks', join: ', ', start: '', list: [['Windows', 'Windows'], ['Mac', 'Mac'], ['Linux', 'Linux']] },
  'abstract.keywords': chipsOf('Keyword'),
  'cloze.extra': chipsOf('Word'),
  'matching.extra': chipsOf('Choice'),
  'selfcheck.scale': chipsOf('Column'),
  'riskassessment.columns': chipsOf('Column'),
  'timetable.columns': chipsOf('Column'),
  'motifs.parts': chipsOf('Part', { redraw: true }),
  'roadmap.periods': chipsOf('Period'),
  'venn.sets': chipsOf('Set'),
  'confusion.labels': chipsOf('Name'),
  'kmap.vars': chipsOf('Variable'),
  'codons.highlight': chipsOf('Codon'),
  'periodictable.highlight': chipsOf('Element or group'),
  'element.element': chipsOf('Element'),
  'gauge.bands': chipsOf('Mark'),
  'boltzmann.temperatures': chipsOf('Temperature'),
  'energylevels.transitions': chipsOf('3 to 2', { arrows: true }),
  'transformation.shape': chipsOf('Point', { sep: '()' }),
  'punnett.traits': { as: 'letters', from: 'cross', start: 'Tt' },
  'cellcycle.durations': { as: 'named', list: [['G1', '11'], ['S', '8'], ['G2', '4'], ['M', '1']] },
  'minutes.present': chipsOf('Person'),
  'minutes.apologies': chipsOf('Person'),
  'pnl.years': chipsOf('Year'),
  'balancesheet.years': chipsOf('Year'),
  'metrics.lower': namesOf('columns', true),
  'combo.line': namesOf('columns', true),
  'compare.best': namesOf('columns'),
  'comparison.highlight': namesOf('columns'),
  'pricing.highlight': namesOf('columns'),
  'slope.highlight': namesOf('rows'),
  'complexity.highlight': namesOf('rows'),
  'filetree.highlight': namesOf('rows'),
  'trie.highlight': namesOf('rows'),
  'budget.columns': pairOf('Budget', 'Actual'),
  'beforeafter.labels': pairOf('Before', 'After'),
  'samplespace.labels': pairOf('First die', 'Second die'),
  'quadrants.x-ends': pairOf('Low', 'High'),
  'quadrants.y-ends': pairOf('Low', 'High'),
  'refraction.media': pairOf('air', 'glass'),
  'punnett.cross': { as: 'pair', names: ['Tt', 'Tt'], join: ' x ', word: '×' },
  'triangle.vertices': pairOf('A', 'B', 'C'),
  'samplespace.rows': OPTION_DASH,
  'samplespace.columns': OPTION_DASH,
  'arithmetic.range': OPTION_DASH,
  'numberline.range': OPTION_SPAN,
  'normal.shade': OPTION_SPAN,
  'riemann.from': OPTION_SPAN,
  'parametric.t': OPTION_SPAN,
  'polarplot.theta': OPTION_SPAN,
  'seqplot.n': OPTION_SPAN,
  'bearings.find': OPTION_SPAN,
  ...Object.fromEntries(['valuetable', 'piecewise', 'slopefield', 'plot', 'triggraph', 'region', 'coordplane'].flatMap((kind) => [[`${kind}.x`, OPTION_SPAN], [`${kind}.y`, OPTION_SPAN]])),
  'binomial.shade': { as: 'compare', name: 'X' },
  'poisson.shade': { as: 'compare', name: 'X' },
  'chisquare.shade': { as: 'compare', name: 'x' },
  ...Object.fromEntries(['lined', 'squared', 'dotgrid', 'graphpaper', 'isometric', 'hexpaper', 'staves', 'handwriting'].map((kind) => [`${kind}.height`, OPTION_PAPER])),
  'answerbox.height': { as: 'unit', units: ['lines', 'mm'], plain: 'lines', names: { lines: 'Lines' } },
  ...Object.fromEntries(['columns.gap', 'cards.height', 'signin.height', 'filltable.height', 'graphpaper.major', 'graphpaper.size', 'hexpaper.size', 'isometric.size', 'dotgrid.size', 'squared.size', 'staves.size', 'handwriting.size', 'polar.size', 'cornell.spacing', 'cornell.summary', 'answerbox.spacing', 'lines.spacing', 'lined.spacing'].map((name) => [name, OPTION_MM])),
  'sidebar.width': { as: 'unit', units: ['%'], max: 90, step: 2 },
  'ppc.growth': { as: 'unit', units: ['%'], max: 90, step: 5 },
  ...Object.fromEntries(['invoice.tax', 'quotation.tax', 'receipt.tax'].map((name) => [name, { as: 'unit', units: ['%'], min: 0, max: 99 }])),
  ...Object.fromEntries(['wave.wavelength', 'wave.amplitude', 'wave.period', 'incline.mass', 'projectile.speed', 'projectile.height', 'energyprofile.ea', 'energyprofile.dh', 'heatingcurve.mass', 'heatingcurve.power', 'dilution.stock', 'dilution.volume', 'chromatogram.front', 'raydiagram.focal', 'raydiagram.object', 'standingwave.length', 'standingwave.speed', 'halflife.halflife', 'halflife.initial', 'circuit.battery'].map((name) => [name, OPTION_MEASURE])),
  'invoice.due': { as: 'measure', words: ['days', 'weeks'] },
  'quotation.valid': { as: 'measure', words: ['days', 'weeks'] },
  'loan.term': { as: 'measure', words: ['years', 'months'] },
  'pyramid.unit': { as: 'power' },
  'uncertainty.unit': { as: 'power' },
  'parliament.colors': { as: 'colours' },
  'closing.signature': OPTION_IMAGE,
  'bio.photo': OPTION_IMAGE,
  'persona.photo': OPTION_IMAGE,
  'letterhead.logo': OPTION_IMAGE,
  'sql.data': { as: 'image', accept: '.csv,.db,.sqlite' },
  'contact.address': { as: 'lines' },
  ...Object.fromEntries(['invoice', 'quotation', 'receipt'].flatMap((kind) => [[`${kind}.seller-details`, { as: 'lines' }], [`${kind}.payment`, { as: 'lines' }], [`${kind}.date`, { as: 'suggest', list: ['today'] }], [`${kind}.tax-name`, { as: 'suggest', list: ['VAT', 'GST', 'Tax'] }]])),
  'letter.date': { as: 'suggest', list: ['today'] },
  'memo.date': { as: 'suggest', list: ['today'] },
  'storyboard.ratio': { as: 'choice', list: [['', '16:9'], ['4:3', '4:3'], ['1:1', '1:1'], ['9:16', '9:16'], ['3:4', '3:4']] },
  'gantt.unit': { as: 'choice', list: [['day', 'Day'], ['week', 'Week'], ['month', 'Month'], ['quarter', 'Quarter']] },
  'userstory.priority': { as: 'choice', list: [['', 'None'], ['must', 'Must'], ['should', 'Should'], ['could', 'Could'], ["won't", "Won't"]] },
  'numbergrid.shade': { as: 'suggest', list: ['multiples of 2', 'multiples of 3', 'multiples of 5', 'even', 'odd', 'primes', 'squares'] },
  'samplespace.shade': { as: 'suggest', list: ['7', '> 8', 'even', 'odd', 'doubles'] },
  'titration.indicator': { as: 'suggest', list: ['phenolphthalein', 'methyl orange', 'litmus', 'bromothymol blue'] },
  'osi.highlight': { as: 'suggest', list: ['application', 'presentation', 'session', 'transport', 'network', 'data link', 'physical'] },
  'milestones.today': { as: 'day' },
  'eventqr.start': { as: 'moment' },
};

const OPTION_KEYS = {
  fields: OPTION_FIELDS_TOP,
  currency: OPTION_CURRENCY,
  decimals: { as: 'choice', list: [['', 'Auto'], ['0', '0'], ['1', '1'], ['2', '2'], ['3', '3'], ['4', '4']] },
  seed: { as: 'seed' },
  lang: { as: 'suggest', list: ['python', 'javascript', 'java', 'c', 'cpp', 'csharp', 'html', 'css', 'sql', 'php', 'ruby', 'go', 'rust', 'bash', 'json'] },
};

const SOLID_PARTS = {
  cube: ['side'],
  cuboid: ['length', 'depth', 'height'],
  cylinder: ['radius', 'height'],
  cone: ['radius', 'height'],
  sphere: ['radius'],
  hemisphere: ['radius'],
  pyramid: ['base', 'height'],
  prism: ['base', 'height', 'length'],
  tetrahedron: ['side'],
};

const SOLID_SIZES = ['length', 'depth', 'height', 'radius', 'side', 'base'];

const DP_SIZES = { capacity: 'knapsack', amount: 'coins' };

function optionOff(kind, option, model) {
  if (kind === 'dptable' && DP_SIZES[option.key]) return rowGet(model, 'problem') !== DP_SIZES[option.key];
  if (!['solid', 'net'].includes(kind) || !SOLID_SIZES.includes(option.key)) return false;
  const needed = SOLID_PARTS[rowGet(model, 'type', kind === 'net' ? 'cube' : 'cuboid').toLowerCase()];
  return Boolean(needed) && !needed.includes(option.key);
}

function optionPicked(kind, option, model) {
  if (kind === 'dptable' && option.key === 'problem') setTimeout(() => S.panel && S.panel.model === model && renderPanel(), 0);
  if (!['solid', 'net'].includes(kind) || option.key !== 'type') return;
  (SOLID_PARTS[rowGet(model, 'type')] || []).forEach((key, index) => {
    if (!rowGet(model, key)) rowSet(model, key, String(5 - index));
  });
  setTimeout(() => S.panel && S.panel.model === model && renderPanel(), 0);
}

const OPTION_WIDE = new Set(['letters', 'chips', 'picks', 'boxes', 'image', 'lines']);

if (typeof ICONS === 'object' && !ICONS.shuffle) ICONS.shuffle = '<path d="M16 3h5v5"/><path d="M4 20 21 3"/><path d="M21 16v5h-5"/><path d="m15 15 6 6"/><path d="m4 4 5 5"/>';

function optionForm(kind, option) {
  if (option.type !== 'text' && option.type) return null;
  return OPTION_FORMS[`${kind}.${option.key}`] || OPTION_KEYS[option.key] || null;
}

function optionInput(props, onInput) {
  const input = h('input', { type: 'text', spellcheck: 'false', autocomplete: 'off', ...props });
  input.addEventListener('input', () => onInput(input.value));
  return input;
}

const POWER_UP = { '-': '⁻', 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹' };
const POWER_DOWN = Object.fromEntries(Object.entries(POWER_UP).map(([plain, raised]) => [raised, plain]));

function powerShow(text) {
  return String(text || '').replace(/\^([-0-9]+)/g, (whole, digits) => [...digits].map((digit) => POWER_UP[digit] || digit).join(''));
}

function powerWrite(text) {
  return String(text || '').replace(/[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+/g, (raised) => `^${[...raised].map((digit) => POWER_DOWN[digit]).join('')}`);
}

function duoField(parts) {
  return h('div', { class: 'field duo' }, ...parts);
}

function optionNames(kind, model, from) {
  const made = dataKnown(kind) ? dataOpen(kind, model) : null;
  if (!made) return [];
  const { editor, state } = made;
  let names = [];
  if (editor.view === 'grid') names = from === 'columns' ? state.rows[0].slice(1) : state.rows.slice(1).filter((row) => !row.note && !row.section).map((row) => row[0]);
  else if (editor.view === 'list') {
    names = state.filter((item) => item.type !== 'raw').map((item) => {
      const field = rowsShape(editor.spec, item).fields.find((one) => one.key && !one.kind);
      return field ? item[field.key] : '';
    });
  }
  return [...new Set(names.map((name) => String(name || '').trim().replace(/\/$/, '')).filter(Boolean))];
}

const OPTION_VIEWS = {
  chips(current, set, form, model) {
    const show = form.arrows ? (text) => text.replace(/\s*->\s*/g, ' → ') : (text) => text;
    const write = form.arrows ? (text) => text.replace(/\s*(?:→|->|>|\bto\b)\s*/g, ' -> ') : (text) => text;
    const item = { value: show(current) };
    return h('div', { class: 'opt-chips' }, chipsField(item, { key: 'value', sep: form.sep, add: form.add }, { model, changed: (structural) => {
      set(write(item.value), structural ? 200 : 500);
      if (structural && form.redraw) renderPanel();
    } }));
  },
  picks(current, set, form) {
    const box = h('div', { class: 'opt-picks' });
    const split = (text) => String(text || '').split(form.join === ' ' ? /[\s,]+/ : /\s*[,;]\s*/).map((part) => part.trim()).filter(Boolean);
    const known = form.list.map(([value]) => value.toLowerCase());
    let on = split(current || form.start);
    const write = () => set([...form.list.map(([value]) => value).filter((value) => on.some((part) => part.toLowerCase() === value.toLowerCase())), ...on.filter((part) => !known.includes(part.toLowerCase()))].join(form.join), 200);
    const all = [...form.list, ...on.filter((part) => !known.includes(part.toLowerCase())).map((part) => [part, part])];
    all.forEach(([value, label]) => {
      const button = h('button', { type: 'button', class: 'dot-one', text: label });
      const lit = () => on.some((part) => part.toLowerCase() === value.toLowerCase());
      const paint = () => {
        button.dataset.on = lit() ? '2' : '0';
        button.setAttribute('aria-pressed', String(lit()));
      };
      button.addEventListener('click', () => {
        if (lit()) {
          if (on.length === 1 && form.start) return;
          on = on.filter((part) => part.toLowerCase() !== value.toLowerCase());
        } else on.push(value);
        paint();
        write();
      });
      paint();
      box.append(button);
    });
    return box;
  },
  span(current, set, form, model, option) {
    const cut = form.join === '-' ? /^\s*(-?[^-\s]+)\s*(?:-|to)\s*(-?\S+)\s*$/ : /^\s*(.+?)\s+to\s+(.+?)\s*$/;
    const found = current.match(cut);
    if (current.trim() && !found) return null;
    const hint = String(option.placeholder || '').match(cut) || ['', option.placeholder || '', option.placeholder || ''];
    const values = found ? [found[1], found[2]] : ['', ''];
    const inputs = values.map((value, index) => {
      const input = optionInput({ placeholder: hint[index + 1], 'aria-label': index ? 'To' : 'From' }, (text) => {
        values[index] = text.trim();
        if (values.every(Boolean)) set(values.join(form.join));
        else if (values.every((one) => !one)) set('');
      });
      input.value = value;
      return input;
    });
    return duoField([inputs[0], h('span', { class: 'duo-word', text: 'to' }), inputs[1]]);
  },
  pair(current, set, form) {
    const parts = current.trim() ? current.split(form.join.trim() === 'x' ? /\s+[x×]\s+/i : /\s*,\s*/) : [];
    if (parts.length > form.names.length) return null;
    const values = form.names.map((name, index) => (parts[index] || '').trim());
    const inputs = values.map((value, index) => {
      const input = optionInput({ placeholder: form.names[index], 'aria-label': form.names[index] }, (text) => {
        values[index] = text.replace(/,/g, ' ').trim();
        if (values.every(Boolean)) set(values.join(form.join));
        else if (values.every((one) => !one)) set('');
        else set(values.map((one, at) => one || form.names[at]).join(form.join));
        document.querySelectorAll('#panel .opt-letters').forEach((el) => el.refill());
      });
      input.value = value;
      return input;
    });
    return duoField(form.word ? inputs.flatMap((input, index) => (index ? [h('span', { class: 'duo-word', text: form.word }), input] : [input])) : inputs);
  },
  letters(current, set, form, model) {
    const parts = current.split(/\s*[,;]\s*/).filter(Boolean).map((part) => part.match(/^([A-Za-z])\s*[=:]\s*(.+)$/));
    if (parts.includes(null)) return null;
    const words = Object.fromEntries(parts.map((part) => [part[1], part[2]]));
    const box = h('div', { class: 'opt-named opt-letters' });
    box.refill = () => {
      const crossed = String(rowGet(model, form.from, '') || form.start).replace(/\s+(?:x|cross)\s+/gi, '').replace(/[^A-Za-z]/g, '');
      const letters = [...new Set([...crossed, ...Object.keys(words).filter((letter) => words[letter])])];
      if (letters.join('') === box.dataset.letters) return;
      box.dataset.letters = letters.join('');
      box.replaceChildren(...letters.map((letter) => {
        const input = optionInput({ 'aria-label': letter }, (text) => {
          words[letter] = text.replace(/\s*[,;]\s*/g, ' ').trim();
          set(Object.keys(words).filter((one) => words[one]).map((one) => `${one} = ${words[one]}`).join(', '));
        });
        input.value = words[letter] || '';
        return h('label', { class: 'field' }, h('span', { text: letter }), input);
      }));
    };
    box.refill();
    return box;
  },
  named(current, set, form) {
    const parts = current.split(/\s*[,;]\s*/).filter(Boolean).map((part) => part.match(/^(.+?)\s*:\s*([\d.]+)$/));
    if (parts.includes(null) || parts.length && parts.some((part) => !form.list.some(([name]) => name.toLowerCase() === part[1].toLowerCase()))) return null;
    const values = form.list.map(([name]) => (parts.find((part) => part[1].toLowerCase() === name.toLowerCase()) || ['', '', ''])[2]);
    return h('div', { class: 'opt-named' }, ...form.list.map(([name, usual], index) => {
      const input = optionInput({ placeholder: usual, inputmode: 'decimal', 'aria-label': name }, (text) => {
        values[index] = text.trim();
        set(values.some(Boolean) ? form.list.map(([one, start], at) => `${one}: ${values[at] || start}`).join(', ') : '');
      });
      input.value = values[index];
      return h('label', { class: 'field' }, h('span', { text: name }), input);
    }));
  },
  unit(current, set, form, model, option) {
    const read = (text) => {
      const found = String(text || '').trim().match(/^([\d.]+)?\s*([a-z%]+)?$/i);
      if (!found) return null;
      const unit = found[2] ? form.units.find((one) => one === found[2].toLowerCase() || one === `${found[2].toLowerCase()}s`) : form.plain || form.units[0];
      return unit ? { amount: found[1] || '', unit } : null;
    };
    const now = read(current);
    if (!now) return null;
    const hint = String(option.placeholder || option.value || '').match(/[\d.]+/);
    const write = () => {
      if (now.unit === 'page') set('page');
      else set(now.amount === '' ? '' : `${now.amount}${now.unit === form.plain ? '' : now.unit}`, 300);
    };
    const step = form.step || (now.unit === 'mm' && Number(now.amount || (hint ? hint[0] : 0)) > 24 ? 5 : 1);
    const number = stepper({ value: now.amount, min: form.min ?? 1, max: form.max || 400, step, onChange: (value) => {
      now.amount = String(value);
      write();
    } });
    number.step = form.step ? 'any' : String(step);
    if (hint) number.placeholder = hint[0];
    number.addEventListener('change', () => {
      if (number.value === '' && now.amount !== '') {
        now.amount = '';
        write();
      }
    });
    const row = h('div', { class: 'inline-row unit-row' });
    const draw = () => row.replaceChildren(...[now.unit === 'page' ? null : number.closest('.nf-num') || number, form.units.length > 1 ? dropdown({ choices: form.units.map((value) => ({ value, label: (form.names || {})[value] || value })), value: now.unit, onPick: (unit) => {
      now.unit = unit;
      if (unit !== 'page' && !now.amount) now.amount = unit === 'mm' ? '50' : '5';
      number.value = now.amount;
      draw();
      write();
    } }) : h('span', { class: 'unit-note', text: now.unit })].filter(Boolean));
    draw();
    return row;
  },
  measure(current, set, form, model, option) {
    const cut = /^\s*([-+−]?[\d.,]+(?:\s*[x×]\s*10\^-?\d+)?)\s*(.*?)\s*$/;
    const found = current.match(cut);
    if (current.trim() && !found) return null;
    const hint = String(option.placeholder || '').match(cut) || ['', '', ''];
    const values = found ? [found[1], found[2]] : ['', ''];
    const write = () => set(values[0] ? `${values[0]} ${powerWrite(values[1])}`.trim() : '');
    const number = optionInput({ placeholder: hint[1], inputmode: 'decimal', class: 'duo-num', 'aria-label': 'Amount' }, (text) => {
      values[0] = text.trim();
      if (values[0] && !values[1] && !found) {
        values[1] = hint[2];
        if (unit.setValue) unit.setValue(hint[2]);
        else unit.value = powerShow(hint[2]);
      }
      write();
    });
    number.value = values[0];
    let unit;
    if (form.words) {
      const list = form.words.map((word) => ({ value: word, label: prettyKey(word) }));
      if (values[1] && !form.words.includes(values[1])) list.push({ value: values[1], label: values[1] });
      unit = dropdown({ choices: list, value: values[1] || form.words[0], onPick: (word) => {
        values[1] = word;
        write();
      } });
    } else {
      unit = optionInput({ placeholder: powerShow(hint[2]) || 'Unit', class: 'duo-unit', 'aria-label': 'Unit' }, (text) => {
        values[1] = text.trim();
        write();
      });
      unit.value = powerShow(values[1]);
    }
    return duoField([number, unit]);
  },
  power(current, set, form, model, option) {
    const input = optionInput({ placeholder: powerShow(option.placeholder), 'aria-label': option.label }, (text) => set(powerWrite(text)));
    input.value = powerShow(current);
    return h('div', { class: 'field' }, input);
  },
  compare(current, set, form, model, option) {
    const cut = new RegExp(`^\\s*${form.name}\\s*(<=|>=|<|>|=)\\s*(-?[\\d.]+)\\s*$`, 'i');
    const found = current.match(cut);
    if (current.trim() && !found) return null;
    const hint = String(option.placeholder || '').match(cut) || ['', '<=', ''];
    const values = found ? [found[1], found[2]] : ['', ''];
    const input = optionInput({ placeholder: hint[2], inputmode: 'decimal', 'aria-label': 'Value' }, (text) => {
      values[1] = text.trim();
      if (values[1] && !values[0]) {
        values[0] = hint[1];
        pick.setValue(hint[1]);
      }
      write();
    });
    input.value = values[1];
    const write = () => set(values[0] && values[1] ? `${form.name} ${values[0]} ${values[1]}` : '');
    const pick = dropdown({ choices: [{ value: '', label: 'None' }, { value: '<=', label: 'At most' }, { value: '>=', label: 'At least' }, { value: '=', label: 'Exactly' }, { value: '<', label: 'Less than' }, { value: '>', label: 'More than' }], value: values[0], now: () => values[0], onPick: (sign) => {
      values[0] = sign;
      if (sign && !values[1]) {
        values[1] = hint[2];
        input.value = hint[2];
      }
      write();
    } });
    return duoField([pick, input]);
  },
  names(current, set, form, model, option, kind) {
    const list = () => optionNames(kind, model, form.from);
    if (form.many) {
      const names = list();
      const box = h('div', { class: 'opt-many' });
      const draw = () => box.replaceChildren(OPTION_VIEWS.picks(rowGet(model, option.key), set, { join: ', ', start: '', list: list().map((name) => [name, name]) }));
      if (!names.length && !current) return null;
      let seen = names.join('|');
      box.addEventListener('pointerenter', () => {
        const next = list().join('|');
        if (next === seen) return;
        seen = next;
        draw();
      });
      draw();
      return box;
    }
    const choices = [];
    const fill = () => {
      const names = list();
      const value = rowGet(model, option.key).trim();
      choices.splice(0, choices.length, { value: '', label: 'None' }, ...names.map((name) => ({ value: name, label: name })), ...(value && !names.some((name) => name.toLowerCase() === value.toLowerCase()) ? [{ value, label: value }] : []));
      return choices.find((choice) => choice.value.toLowerCase() === value.toLowerCase());
    };
    const pick = dropdown({ choices, value: (fill() || { value: '' }).value, onPick: (value) => set(value, 150) });
    pick.addEventListener('pointerdown', fill, true);
    pick.addEventListener('keydown', fill, true);
    return h('div', { class: 'field' }, pick);
  },
  boxes(current, set, form, model) {
    const item = { value: current };
    return h('div', { class: 'opt-chips' }, boxesField(item, { key: 'value', sep: form.sep, under: true }, { model, changed: (structural) => set(item.value, structural ? 200 : 500) }));
  },
  image(current, set, form) {
    return fileChooser({ value: current, accept: form.accept || 'image/*', label: form.accept ? 'Choose file' : 'Choose image', onPick: (path) => {
      set(path, 150);
      renderPanel();
    } });
  },
  lines(current, set) {
    const area = growArea({ class: 'opt-lines', placeholder: '' }, current.split(/\s*\|\s*/).join('\n'));
    area.addEventListener('input', () => set(area.value.split('\n').map((part) => part.trim()).join(' | ').replace(/(?:\s\|\s*)+$/, '')));
    return h('div', { class: 'field' }, area);
  },
  suggest(current, set, form, model, option) {
    rowsListId += 1;
    const list = h('datalist', { id: `opt-list-${rowsListId}` }, form.list.map((text) => h('option', { value: text })));
    const input = optionInput({ placeholder: String(option.placeholder || '').replace(/^.*\bor\s+/, ''), list: list.id, 'aria-label': option.label }, set);
    input.value = current;
    return h('div', { class: 'field' }, input, list);
  },
  choice(current, set, form) {
    const choices = form.list.map(([value, label]) => ({ value, label }));
    const at = choices.find((choice) => choice.value.toLowerCase() === current.trim().toLowerCase() || choice.label.toLowerCase() === current.trim().toLowerCase());
    if (!at && current.trim()) choices.push({ value: current, label: current });
    return h('div', { class: 'field' }, dropdown({ choices, value: at ? at.value : current.trim() ? current : choices[0].value, onPick: (value) => set(value, 150) }));
  },
  seed(current, set) {
    const button = h('button', { type: 'button', class: 'pill ghost small opt-again', html: `${icon('shuffle', 15)}<span>Shuffle</span>`, onclick: () => {
      set(String(1 + Math.floor(Math.random() * 9998)), 60);
      const art = button.querySelector('svg');
      if (!rowsCalm()) art.animate([{ transform: 'rotate(0)' }, { transform: 'rotate(180deg)' }], { duration: 300, easing: dataEase() });
    } });
    return button;
  },
  day(current, set) {
    if (current.trim() && !/^\d{4}-\d\d-\d\d$/.test(current.trim())) return null;
    const input = h('input', { type: 'date', 'aria-label': 'Date' });
    input.value = current.trim();
    input.addEventListener('change', () => set(input.value, 150));
    return h('div', { class: 'field' }, input);
  },
  moment(current, set) {
    const found = current.trim().match(/^(\d{4}-\d\d-\d\d)(?:[ T](\d\d:\d\d))?$/);
    if (current.trim() && !found) return null;
    const date = h('input', { type: 'date', 'aria-label': 'Date' });
    const time = optionInput({ placeholder: '19:00', 'aria-label': 'Time', class: 'duo-time' }, () => write());
    date.value = found ? found[1] : '';
    time.value = found && found[2] ? found[2] : '';
    const write = () => {
      const clock = time.value.trim().match(/^(\d{1,2}):?(\d\d)$/);
      if (date.value) set(`${date.value}${clock ? ` ${clock[1].padStart(2, '0')}:${clock[2]}` : ''}`);
      else set('');
    };
    date.addEventListener('change', write);
    return duoField([date, time]);
  },
  colours(current, set) {
    const list = current.split(',').map((part) => part.trim()).filter(Boolean);
    const box = h('div', { class: 'opt-colours' });
    const save = () => set(list.join(', '), 200);
    const draw = () => box.replaceChildren(...list.map((colour, index) => {
      const dot = h('button', { type: 'button', class: 'swatch-dot', style: `background:${colour}`, 'aria-label': `Colour ${index + 1}`, onclick: () => openColourPop(dot, colour, (next) => {
        if (!next) return;
        list[index] = next;
        dot.style.background = next;
        save();
      }) });
      return h('span', { class: 'chip-one opt-colour' }, dot, h('button', { type: 'button', class: 'chip-cut', tabindex: '-1', title: 'Remove', 'aria-label': 'Remove', html: icon('close', 9), onclick: () => {
        list.splice(index, 1);
        draw();
        save();
      } }));
    }), h('button', { type: 'button', class: 'swatch-dot custom', title: 'Add a colour', 'aria-label': 'Add a colour', html: icon('plus', 12), onclick: (event) => {
      event.stopPropagation();
      list.push(SWATCHES[list.length % SWATCHES.length]);
      draw();
      save();
      const dots = box.querySelectorAll('.opt-colour .swatch-dot');
      if (!rowsCalm()) dots[dots.length - 1].animate([{ scale: 0.4, opacity: 0 }, { scale: 1, opacity: 1 }], { duration: 240, easing: dataEase() });
    } }));
    draw();
    return box;
  },
};

function optionField(kind, option, model) {
  const form = optionForm(kind, option);
  if (!form) return null;
  const current = String(rowGet(model, option.key, option.value ?? '') ?? '');
  const set = (value, delay = 500) => {
    rowSet(model, option.key, value);
    commitPanel(delay);
  };
  const made = OPTION_VIEWS[form.as](current, set, form, model, option, kind);
  if (!made) return null;
  const label = form.as === 'seed' ? 'Order' : option.label;
  return OPTION_WIDE.has(form.as) || form.many ? stackLine(label, made) : line(label, made);
}
