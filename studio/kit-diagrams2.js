const D2_WAY = [['', 'Down'], ['right', 'Across']];
const D2_LOOK = [['', 'Clean'], ['sketch', 'Sketch']];

registerKit({
  group: 'Diagrams',
  words: 'diagram figure',
  kinds: [
    {
      kind: 'orgchart',
      label: 'Organisation chart',
      iconPath: 'M9 3h6v4H9zM3 15h6v4H3zM15 15h6v4h-6zM12 7v4M6 15v-4h12v4',
      words: 'org chart organization structure team hierarchy tree reporting staff',
      bodyTitle: 'People',
      hint: 'Ana Ruiz: Director\n  Ben Cole: Sales\n  Kim Lee: Finance',
      options: [{ key: 'direction', label: 'Direction', type: 'choice', choices: D2_WAY }],
      template: [':::orgchart', 'caption: Organisation chart.', '---', 'Maria Lopez: Chief Executive', '  Sam Okafor: Finance', '    Priya Shah: Accounts', '    Tom Reed: Payroll', '  Lena Novak: Operations', '    Ali Hassan: Warehouse', '    Jo Park: Logistics', '  Dan Wu: Marketing', ':::'],
    },
    {
      kind: 'familytree',
      label: 'Family tree',
      iconPath: 'M3 4h7v4H3zM14 4h7v4h-7zM10 5.5h4M10 6.5h4M12 6v8M6 14h12M6 14v4M18 14v4M3 18h6v3H3zM15 18h6v3h-6z',
      words: 'genealogy ancestors descendants parents children family history lineage',
      bodyTitle: 'People',
      hint: 'Ann (1950) + Bob (1948)\n  Cara (1975) + Dev\n    Eli (2001)\n  Finn (1978)',
      options: [{ key: 'direction', label: 'Direction', type: 'choice', choices: D2_WAY }],
      template: [':::familytree', 'caption: Family tree.', '---', 'Arthur (1950) + Molly (1949)', '  Bill (1970) + Fleur (1977)', '    Victoire (2000)', '  Charlie (1972)', '  Ginny (1981) + Harry (1980)', '    James (2004)', '    Albus (2006)', ':::'],
    },
    {
      kind: 'argument',
      label: 'Argument map',
      iconPath: 'M7 3h10v5H7zM3 16h7v5H3zM14 16h7v5h-7zM6.5 16 10 8M17.5 16 14 8',
      words: 'argument claim reason objection rebuttal evidence debate logic reasoning premise',
      bodyTitle: 'Argument',
      hint: 'Claim: the main point\n  Because: a reason\n    Evidence: what shows it\n  But: an objection\n    However: a reply',
      options: [{ key: 'direction', label: 'Direction', type: 'choice', choices: D2_WAY }],
      template: [':::argument', 'caption: Argument map.', '---', 'Claim: Cities should close their centres to cars', '  Because: Cleaner air improves public health', '    Evidence: Pollution fell sharply where centres closed', '  But: Shops depend on drivers who visit', '    However: Footfall rose in most car-free streets', ':::'],
    },
    {
      kind: 'cycle',
      label: 'Cycle',
      iconPath: 'M20 12a8 8 0 0 1-13.7 5.6M4 12a8 8 0 0 1 13.7-5.6M17.7 2.5v4.1h-4.1M6.3 21.5v-4.1h4.1',
      words: 'cycle loop circular repeating stages life cycle water carbon',
      bodyTitle: 'Stages',
      hint: 'Evaporation: the sun heats water\nCondensation: clouds form',
      options: [{ key: 'centre', label: 'Centre', type: 'text', placeholder: 'Water cycle' }],
      template: [':::cycle', 'caption: The water cycle.', 'centre: Water cycle', '---', 'Evaporation: the sun heats water', 'Condensation: vapour forms clouds', 'Precipitation: rain and snow fall', 'Collection: water gathers in rivers and seas', ':::'],
    },
    {
      kind: 'process',
      label: 'Process',
      iconPath: 'M2 6h7l3 6-3 6H2l3-6zM12 6h7l3 6-3 6h-7l3-6z',
      words: 'process chevron arrows steps stages phases method pipeline workflow input output',
      bodyTitle: 'Steps',
      hint: 'Plan: set goals; gather data\nDo: carry it out',
      template: [':::process', 'caption: Design process.', '---', 'Empathise: interview users; observe', 'Define: write the problem', 'Ideate: sketch many ideas', 'Prototype: build cheap models', 'Test: try with users; refine', ':::'],
    },
    {
      kind: 'chain',
      label: 'Chain of effects',
      iconPath: 'M2 9h5v6H2zM17 9h5v6h-5zM7 12h10M13.5 9.5 16.5 12l-3 2.5',
      words: 'cause effect consequence chain sequence leads to because economics history',
      bodyTitle: 'Links',
      hint: 'Interest rates rise\n-> so\nBorrowing costs more',
      options: [{ key: 'link', label: 'Every arrow says', type: 'text', placeholder: 'leads to' }],
      template: [':::chain', 'caption: Chain of effects.', '---', 'Interest rates rise', '-> so', 'Borrowing costs more', 'Firms invest less', 'Fewer jobs are created', ':::'],
    },
    {
      kind: 'levels',
      label: 'Pyramid diagram',
      iconPath: 'M12 3 2 21h20zM8.5 9.5h7M5.5 15.5h13',
      words: 'pyramid levels layers hierarchy maslow needs triangle inverted stack tiers',
      bodyTitle: 'Levels, top first',
      hint: 'Self-actualisation: reaching potential\nEsteem: respect\nSafety: security',
      options: [{ key: 'shape', label: 'Shape', type: 'choice', choices: [['', 'Pyramid'], ['inverted', 'Upside down'], ['stack', 'Stack']] }],
      template: [':::levels', 'caption: Hierarchy of needs.', '---', 'Self-actualisation: reaching your potential', 'Esteem: respect and recognition', 'Love and belonging: friendship, family', 'Safety: security, health, a home', 'Physiological: food, water, sleep', ':::'],
    },
    {
      kind: 'concentric',
      label: 'Concentric circles',
      iconPath: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM12 7.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9z',
      words: 'concentric circles rings onion layers nested target bullseye spheres influence',
      bodyTitle: 'Rings, centre first',
      hint: 'Child\nFamily: parents, siblings\nCommunity: school, friends',
      template: [':::concentric', 'caption: Ecological systems.', '---', 'Child', 'Microsystem: family, school, friends', 'Mesosystem: links between them', 'Exosystem: work places, media', 'Macrosystem: culture and laws', ':::'],
    },
    {
      kind: 'hub',
      label: 'Hub and spoke',
      iconPath: 'M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6zM12 3v6M12 15v6M3 12h6M15 12h6M5.6 5.6l4.3 4.3M14.1 14.1l4.3 4.3',
      words: 'hub spoke radial centre center factors influences satellites around star',
      bodyTitle: 'Spokes',
      hint: 'Customers\nSuppliers\nGovernment: laws and taxes',
      options: [
        { key: 'centre', label: 'Centre', type: 'text', placeholder: 'Business' },
        { key: 'arrows', label: 'Arrows', type: 'choice', choices: [['', 'None'], ['in', 'Inward'], ['out', 'Outward'], ['both', 'Both ways']] },
      ],
      template: [':::hub', 'caption: Influences on a business.', 'centre: Business', 'arrows: in', '---', 'Customers', 'Suppliers', 'Competitors', 'Government: laws and taxes', 'Employees', 'Owners', ':::'],
    },
    {
      kind: 'quadrants',
      label: '2 by 2 matrix',
      iconPath: 'M4 20V4M4 20h16M8 4h12v12H8zM14 4v12M8 10h12',
      words: 'quadrant matrix two by two 2x2 grid eisenhower priority effort impact four boxes',
      bodyTitle: 'Boxes',
      hint: 'Do first: deadline tomorrow\nSchedule: exercise\nDelegate: emails\nDrop: scrolling',
      options: [
        { key: 'x-axis', label: 'Across', type: 'text', placeholder: 'Urgency' },
        { key: 'x-ends', label: 'Across ends', type: 'text', placeholder: 'Low, High' },
        { key: 'y-axis', label: 'Up', type: 'text', placeholder: 'Importance' },
        { key: 'y-ends', label: 'Up ends', type: 'text', placeholder: 'Low, High' },
      ],
      template: [':::quadrants', 'caption: Priority matrix.', 'x-axis: Urgency', 'x-ends: Urgent, Not urgent', 'y-axis: Importance', 'y-ends: Not important, Important', '---', 'Do first: Deadline tomorrow; Broken boiler', 'Schedule: Exercise; Budget plan', 'Delegate: Most emails; Some calls', 'Drop: Scrolling; Busywork', ':::'],
    },
    {
      kind: 'continuum',
      label: 'Spectrum line',
      iconPath: 'M3 12h18M6 9l-3 3 3 3M18 9l3 3-3 3M9 9v6M15 9v6',
      words: 'spectrum continuum scale line range between two poles opinion political positions',
      bodyTitle: 'Positions',
      hint: 'Socialism: 15\nLiberalism: 50\nConservatism: 70',
      options: [
        { key: 'left', label: 'Left end', type: 'text', placeholder: 'Left' },
        { key: 'right', label: 'Right end', type: 'text', placeholder: 'Right' },
        { key: 'middle', label: 'Middle', type: 'text', placeholder: 'Centre' },
      ],
      template: [':::continuum', 'caption: Political spectrum.', 'left: Left', 'right: Right', 'middle: Centre', '---', 'Socialism: 15', 'Social democracy: 32', 'Liberalism: 50', 'Conservatism: 70', 'Nationalism: 88', ':::'],
    },
    {
      kind: 'ladder',
      label: 'Step ladder',
      iconPath: 'M3 20h18M3 20v-4h5v-4h5V8h5V4h3',
      words: 'ladder staircase steps stairs progression levels career growth maturity',
      bodyTitle: 'Steps, lowest first',
      hint: 'Beginner: learns the basics\nExpert: teaches others',
      template: [':::ladder', 'caption: Career ladder.', '---', 'Apprentice: learns the basics', 'Technician: works alone', 'Engineer: designs systems', 'Lead engineer: leads a team', 'Director: sets the strategy', ':::'],
    },
    {
      kind: 'storyarc',
      label: 'Story arc',
      iconPath: 'M2 18h4l6-12 6 9h4',
      words: 'plot story arc narrative freytag pyramid climax exposition rising falling action resolution novel literature',
      bodyTitle: 'Stages',
      hint: 'Exposition: the setting\nClimax: the turning point\nResolution: the ending',
      template: [':::storyarc', 'caption: Plot of the novel.', '---', 'Exposition: Scout lives in Maycomb', 'Rising action: Atticus takes the case', 'Climax: The trial verdict', 'Falling action: Bob Ewell attacks', 'Resolution: Scout meets Boo', ':::'],
    },
    {
      kind: 'swimlane',
      label: 'Swimlane',
      iconPath: 'M3 4h18v16H3zM3 12h18M8 4v16M11 7h4M14 15h4M15 7v8',
      words: 'swimlane swim lane flowchart process roles who does what responsibilities cross functional',
      bodyTitle: 'Steps in order',
      hint: 'Customer: Place order\nShop: In stock?\nWarehouse: [yes] Pack and send',
      template: [':::swimlane', 'caption: Order process.', '---', 'Customer: Place order', 'Shop: In stock?', 'Warehouse: [yes] Pack and send', 'Customer: Receive parcel', 'In stock? -no-> Place order', ':::'],
    },
    {
      kind: 'tchart',
      label: 'T-chart',
      iconPath: 'M3 5h18M12 5v15M5 9h4M5 13h4M15 9h4M15 13h4',
      words: 't chart pros cons for against advantages disadvantages compare two columns before after',
      bodyTitle: 'Columns',
      hint: 'Pros:\n- cheap\nCons:\n- fragile',
      options: [{ key: 'arrow', label: 'Arrow between', type: 'switch' }],
      template: [':::tchart', 'caption: Pros and cons.', '---', 'Pros:', '- Cheap to run', '- Quick to set up', 'Cons:', '- Breaks easily', '- Needs training', ':::'],
    },
    {
      kind: 'kanban',
      label: 'Kanban board',
      iconPath: 'M3 4h5v16H3zM10 4h5v10h-5zM17 4h4v7h-4z',
      words: 'kanban board cards columns to do doing done tasks sprint project',
      bodyTitle: 'Columns',
      hint: 'To do:\n- write tests\nDone:\n- sign-up form',
      template: [':::kanban', 'caption: Sprint board.', '---', 'To do:', '- Write tests', '- Fix login', 'Doing:', '- New home page', 'Done:', '- Sign-up form', '- Password reset', ':::'],
    },
    {
      kind: 'flowchart',
      label: 'Flowchart with choices',
      iconPath: 'M9 2h6v4H9zM12 6v3M12 9l4 3-4 3-4-3zM12 15v3M9 18h6v4H9z',
      words: 'flowchart decision yes no outline algorithm instructions branches if then',
      bodyTitle: 'Steps',
      hint: 'Wake up\nIs it raining?\n  yes: Take an umbrella\n  no: Wear sunglasses\nLeave the house',
      options: [
        { key: 'direction', label: 'Direction', type: 'choice', choices: D2_WAY },
        { key: 'look', label: 'Look', type: 'choice', choices: D2_LOOK },
      ],
      template: [':::flowchart', 'caption: Getting ready.', '---', 'Wake up', 'Is it raining?', '  yes: Take an umbrella', '  no: Wear sunglasses', 'Leave the house', ':::'],
    },
    {
      kind: 'conceptmap',
      label: 'Concept map',
      iconPath: 'M6 4a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM18 4a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM12 16a2 2 0 1 1 0 4 2 2 0 0 1 0-4zM8 6h8M7 8l4 8M17 8l-4 8',
      words: 'concept map links relationships network nodes labelled connections ideas revision',
      bodyTitle: 'Links',
      hint: 'Plants -> Oxygen: release\nAnimals -> Plants: eat',
      options: [
        { key: 'direction', label: 'Direction', type: 'choice', choices: D2_WAY },
        { key: 'look', label: 'Look', type: 'choice', choices: D2_LOOK },
      ],
      template: [':::conceptmap', 'caption: Photosynthesis.', '---', 'Sun -> Plants: gives energy to', 'Plants -> Oxygen: release', 'Plants -> Glucose: make', 'Animals -> Plants: eat', 'Animals -> Oxygen: breathe', ':::'],
    },
    {
      kind: 'blockdiagram',
      label: 'Block diagram',
      iconPath: 'M2 5h8v14H2zM14 5h8v14h-8zM4 8h4v3H4zM16 8h4v3h-4zM8 9.5h8',
      words: 'block diagram system architecture components groups modules boxes arrows engineering',
      bodyTitle: 'Blocks and links',
      hint: 'Backend: API, Worker\nWeb app -> API: HTTPS',
      options: [
        { key: 'direction', label: 'Direction', type: 'choice', choices: [['', 'Across'], ['down', 'Down']] },
        { key: 'look', label: 'Look', type: 'choice', choices: D2_LOOK },
      ],
      template: [':::blockdiagram', 'caption: System blocks.', '---', 'Frontend: Web app, Mobile app', 'Backend: API, Worker', 'Data: Database', 'Web app -> API: HTTPS', 'Mobile app -> API', 'API -> Database', 'Worker -> Database', ':::'],
    },
    {
      kind: 'mermaid',
      label: 'Mermaid diagram',
      icon: 'code',
      words: 'mermaid code diagram source gitgraph c4 architecture kanban sankey timeline xychart pie block packet requirement',
      bodyTitle: 'Diagram',
      hint: 'flowchart LR\n  A --> B',
      options: [{ key: 'look', label: 'Look', type: 'choice', choices: D2_LOOK }],
      template: [':::mermaid', 'caption: Drafts of the report.', '---', 'gitGraph', '  commit id: "Outline"', '  branch draft', '  commit id: "First draft"', '  commit id: "Comments"', '  checkout main', '  merge draft id: "Final"', ':::'],
    },
  ],
});

globalThis.diagrams2RowKinds = () => {
  const named = (name, detail, add, sample, number = false) => regexKind({
    fields: [
      { key: 'name', placeholder: name, grow: 2, label: name },
      { key: 'detail', placeholder: detail, grow: number ? 1 : 3, optional: true, label: detail, ...(number ? { kind: 'number', size: 's' } : {}) },
    ],
    pattern: (text) => {
      const at = text.indexOf(':');
      return at > 0 ? { name: text.slice(0, at).trim(), detail: text.slice(at + 1).trim() } : { name: text, detail: '' };
    },
    build: (item) => (String(item.detail).trim() ? `${item.name.trim()}: ${String(item.detail).trim()}` : item.name.trim()),
    add: [{ type: 'item', label: add }],
    sample,
  });
  const columns = (title, point, add, sample) => boxKind({ titlePlaceholder: title, pointPlaceholder: point, addBox: add, sample });
  const ARROWED = /^(.+?)\s+(<->|->|--)\s+(.+?)(?:\s*:\s*(.*))?$/;
  return {
    orgchart: outlineKind({
      fields: [{ key: 'name', placeholder: 'Name', grow: 2, label: 'Name' }, { key: 'role', placeholder: 'Role', grow: 2, optional: true, label: 'Role' }],
      parse: (text) => {
        const at = text.indexOf(':');
        return at > 0 ? { name: text.slice(0, at).trim(), role: text.slice(at + 1).trim() } : { name: text, role: '' };
      },
      format: (item) => (item.role.trim() ? `${item.name.trim()}: ${item.role.trim()}` : item.name.trim()),
      add: [{ type: 'item', label: 'Person' }],
      sample: { type: 'item', depth: 1, name: 'Kim Lee', role: 'Design' },
    }),
    familytree: outlineKind({
      fields: [{ key: 'text', placeholder: 'Ann (1950) + Bob (1948)', grow: 1, label: 'Person or couple' }],
      parse: (text) => ({ text }),
      format: (item) => item.text,
      add: [{ type: 'item', label: 'Person' }],
      sample: { type: 'item', depth: 1, text: 'Ron (1980)' },
    }),
    argument: outlineKind({
      fields: [
        { key: 'role', kind: 'choice', choices: [['Claim', 'Claim'], ['Because', 'Reason'], ['But', 'Objection'], ['However', 'Rebuttal'], ['Evidence', 'Evidence']], size: 'm', label: 'Kind' },
        { key: 'text', placeholder: 'Point', grow: 1, label: 'Point' },
      ],
      parse: (text) => {
        const match = text.match(/^(claim|because|but|however|evidence)\s*:\s*(.*)$/i);
        return match ? { role: match[1].charAt(0).toUpperCase() + match[1].slice(1).toLowerCase(), text: match[2] } : null;
      },
      format: (item) => `${item.role}: ${item.text.trim()}`,
      add: [{ type: 'item', label: 'Point' }],
      sample: { type: 'item', depth: 1, role: 'But', text: 'It takes family time' },
    }),
    cycle: named('Stage', 'Note', 'Stage', { type: 'item', name: 'Runoff', detail: 'water flows downhill' }),
    process: named('Step', 'Notes', 'Step', { type: 'item', name: 'Launch', detail: 'release to everyone' }),
    levels: named('Level', 'Note', 'Level', { type: 'item', name: 'Base', detail: 'the foundation' }),
    concentric: named('Ring', 'Note', 'Ring', { type: 'item', name: 'World', detail: 'global events' }),
    hub: named('Spoke', 'Note', 'Spoke', { type: 'item', name: 'Banks', detail: 'loans' }),
    ladder: named('Step', 'Note', 'Step', { type: 'item', name: 'Chief', detail: 'leads the firm' }),
    storyarc: named('Stage', 'What happens', 'Stage', { type: 'item', name: 'Epilogue', detail: 'years later' }),
    continuum: named('Item', 'Position', 'Item', { type: 'item', name: 'Anarchism', detail: '5' }, true),
    chain: regexKind({
      fields: [{ key: 'text', placeholder: 'Cause or effect', grow: 1, label: 'Step' }],
      pattern: (text) => ({ text }),
      build: (item) => item.text.trim(),
      add: [{ type: 'item', label: 'Step' }, { type: 'link', label: 'Arrow word' }],
      sample: { type: 'item', text: 'Prices fall' },
      extraTypes: { link: { cls: 'arrow', fields: [{ sep: 'Arrow says' }, { key: 'label', placeholder: 'so', grow: 1 }] } },
      readExtra: (line) => (/^\s*(->|=>)/.test(line) ? { type: 'link', label: line.trim().replace(/^(->|=>)\s*/, '') } : null),
      writeExtra: (item) => `-> ${item.label.trim()}`.trimEnd(),
    }),
    quadrants: boxKind({ inline: true, titlePlaceholder: 'Do first', pointPlaceholder: 'Point', addBox: 'Box', sample: [{ type: 'point', depth: 1, text: 'Inbox zero', mark: '- ' }] }),
    swimlane: regexKind({
      fields: [{ key: 'lane', placeholder: 'Who', grow: 1, label: 'Lane' }, { key: 'step', placeholder: 'Step', grow: 2, label: 'Step' }, { key: 'answer', placeholder: 'yes', grow: 1, label: 'Answer', optional: true }],
      pattern: (text) => {
        const at = text.indexOf(':');
        const found = text.slice(at + 1).trim().match(/^(?:\[([^\]]+)\]\s*)?(.*)$/);
        return at > 0 ? { lane: text.slice(0, at).trim(), step: found[2], answer: (found[1] || '').trim() } : null;
      },
      build: (item) => `${item.lane.trim()}: ${item.answer.trim() ? `[${item.answer.trim()}] ` : ''}${item.step.trim()}`,
      add: [{ type: 'item', label: 'Step' }, { type: 'link', label: 'Extra arrow' }],
      sample: { type: 'item', lane: 'Customer', step: 'Leave a review', answer: '' },
      extraTypes: { link: { fields: [{ key: 'from', placeholder: 'From step', grow: 2 }, { key: 'label', placeholder: 'label', size: 's', optional: true }, { sep: '\u2192' }, { key: 'to', placeholder: 'To step', grow: 2 }] } },
      readExtra: (line) => {
        const match = line.trim().match(/^(.+?)\s+-(?:([^>]*?)-)?>\s+(.+)$/);
        return match ? { type: 'link', from: match[1], label: (match[2] || '').trim(), to: match[3] } : null;
      },
      writeExtra: (item) => (item.label.trim() ? `${item.from.trim()} -${item.label.trim()}-> ${item.to.trim()}` : `${item.from.trim()} -> ${item.to.trim()}`),
    }),
    tchart: columns('Pros', 'Point', 'Column', [{ type: 'box', title: 'Maybe' }, { type: 'point', depth: 1, text: 'Costs time', mark: '- ' }]),
    kanban: columns('To do', 'Card', 'Column', [{ type: 'box', title: 'Blocked' }, { type: 'point', depth: 1, text: 'Payments', mark: '- ' }]),
    flowchart: outlineKind({
      fields: [{ key: 'text', placeholder: 'Step, a question?, or yes: step', grow: 1, label: 'Step' }],
      parse: (text) => ({ text }),
      format: (item) => item.text,
      add: [{ type: 'item', label: 'Step' }],
      sample: { type: 'item', depth: 0, text: 'Lock the door' },
    }),
    conceptmap: regexKind({
      fields: [{ key: 'from', placeholder: 'Idea', grow: 2, label: 'From' }, { sep: '\u2192' }, { key: 'to', placeholder: 'Idea', grow: 2, label: 'To' }, { key: 'label', placeholder: 'link words', grow: 2, optional: true, label: 'Link' }],
      pattern: (text) => {
        const match = text.match(/^(.+?)\s+->\s+(.+?)(?:\s*:\s*(.*))?$/);
        return match ? { from: match[1], to: match[2], label: match[3] || '' } : null;
      },
      build: (item) => `${item.from.trim()} -> ${item.to.trim()}${item.label.trim() ? `: ${item.label.trim()}` : ''}`,
      add: [{ type: 'item', label: 'Link' }],
      sample: { type: 'item', from: 'Fungi', to: 'Soil', label: 'enrich' },
    }),
    blockdiagram: regexKind({
      fields: [
        { key: 'from', placeholder: 'Block', grow: 2, label: 'From' },
        { key: 'way', kind: 'choice', choices: [['->', '\u2192'], ['<->', '\u2194'], ['--', '\u2500']], size: 'xs', label: '' },
        { key: 'to', placeholder: 'Block', grow: 2, label: 'To' },
        { key: 'label', placeholder: 'label', grow: 1, optional: true, label: 'Label' },
      ],
      pattern: (text) => {
        const match = text.match(ARROWED);
        return match ? { from: match[1], way: match[2], to: match[3], label: match[4] || '' } : null;
      },
      build: (item) => `${item.from.trim()} ${item.way} ${item.to.trim()}${item.label.trim() ? `: ${item.label.trim()}` : ''}`,
      add: [{ type: 'group', label: 'Group' }, { type: 'item', label: 'Link' }],
      sample: [{ type: 'group', name: 'Cache', members: 'Redis' }, { type: 'item', from: 'API', way: '->', to: 'Redis', label: '' }],
      extraTypes: { group: { cls: 'heading', fields: [{ key: 'name', placeholder: 'Group', grow: 1 }, { key: 'members', placeholder: 'Block, Block', grow: 3 }] } },
      readExtra: (line) => {
        if (ARROWED.test(line.trim()) || /^\s/.test(line)) return null;
        const at = line.indexOf(':');
        return at > 0 ? { type: 'group', name: line.slice(0, at).trim(), members: line.slice(at + 1).trim() } : null;
      },
      writeExtra: (item) => `${item.name.trim()}: ${item.members.trim()}`,
    }),
  };
};

if (typeof ROW_KINDS !== 'undefined') Object.assign(ROW_KINDS, globalThis.diagrams2RowKinds());

if (typeof HELP !== 'undefined') {
  Object.assign(HELP, {
    orgchart: ['An organisation chart of people and the teams under them.', 'Press + Person. Tab moves someone under their leader.'],
    familytree: ['A family tree of couples and their children.', 'Press + Person. Tab moves a child under its parents.'],
    argument: ['An argument map: a claim with its reasons, objections and evidence.', 'Type the claim, then press + Point and pick reason, objection or evidence.'],
    cycle: ['Stages that repeat in a loop, with arrows round a circle.', 'Press + Stage for each stage, in order.'],
    process: ['Steps in order as joined arrows, with notes under each.', 'Press + Step and add notes under it.'],
    chain: ['A chain of causes and effects that wraps onto new rows.', 'Press + Step for each step, and + Arrow word to name an arrow.'],
    levels: ['A pyramid, upside-down pyramid or stack of levels.', 'Press + Level, starting at the top.'],
    concentric: ['Circles inside circles, from the centre outwards.', 'Press + Ring, starting in the centre.'],
    hub: ['A centre with spokes to the things around it.', 'Type the centre, then press + Spoke.'],
    quadrants: ['A 2 by 2 matrix with two axes and four titled boxes.', 'Type the title of each box and press + Point under it.'],
    continuum: ['Positions placed along a line between two ends.', 'Name the two ends, then press + Item and place it from 0 to 100.'],
    ladder: ['Steps that rise like a staircase.', 'Press + Step, starting at the bottom.'],
    storyarc: ['The arc of a plot, rising to a climax and falling.', 'Press + Stage and pick which part of the story it is.'],
    swimlane: ['A process split into lanes by who does each step.', 'Press + Step and say who does it.'],
    tchart: ['Two to four columns of points side by side, like pros and cons.', 'Name each column, then press + Point under it.'],
    kanban: ['A board of task cards in columns.', 'Name each column, then press + Card under it.'],
    flowchart: ['A flowchart written as an outline, with yes and no branches.', 'Press + Step, or + Answer under a question.'],
    conceptmap: ['Ideas joined by labelled links.', 'Press + Link and say how the two ideas are joined.'],
    blockdiagram: ['Blocks in named groups, joined by arrows.', 'Press + Group and list its blocks, then + Link to join them.'],
    mermaid: ['A diagram drawn from a short script.', 'Pick one from Examples, then change the words.'],
  });
}
