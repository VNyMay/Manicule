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
      template: [':::argument', 'caption: Argument map.', '---', 'Claim: Homework should be limited in primary school', '  Because: It adds stress for young children', '    Evidence: Surveys show most pupils feel anxious about it', '  But: It reinforces what was learned in class', '    However: Studies find little benefit before age 11', ':::'],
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
      bodyTitle: 'Quadrants, in reading order',
      hint: 'Do first: exam tomorrow\nSchedule: exercise\nDelegate: emails\nDrop: scrolling',
      options: [
        { key: 'x-axis', label: 'Across', type: 'text', placeholder: 'Urgency' },
        { key: 'x-ends', label: 'Across ends', type: 'text', placeholder: 'Low, High' },
        { key: 'y-axis', label: 'Up', type: 'text', placeholder: 'Importance' },
        { key: 'y-ends', label: 'Up ends', type: 'text', placeholder: 'Low, High' },
      ],
      template: [':::quadrants', 'caption: Priority matrix.', 'x-axis: Urgency', 'x-ends: Urgent, Not urgent', 'y-axis: Importance', 'y-ends: Not important, Important', '---', 'Do first: Exam tomorrow; Broken boiler', 'Schedule: Exercise; Revision plan', 'Delegate: Most emails; Some calls', 'Drop: Scrolling; Busywork', ':::'],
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
      label: 'Mermaid code',
      icon: 'code',
      words: 'mermaid code diagram source gitgraph c4 architecture kanban sankey timeline xychart pie block packet requirement',
      bodyTitle: 'Mermaid code',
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
    process: named('Step', 'Notes; more notes', 'Step', { type: 'item', name: 'Launch', detail: 'release to everyone' }),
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
      extraTypes: { link: { cls: 'arrow', fields: [{ key: 'label', placeholder: 'so', grow: 1 }] } },
      readExtra: (line) => (/^\s*(->|=>)/.test(line) ? { type: 'link', label: line.trim().replace(/^(->|=>)\s*/, '') } : null),
      writeExtra: (item) => `-> ${item.label.trim()}`.trimEnd(),
    }),
    quadrants: boxKind({ inline: true, titlePlaceholder: 'Do first', pointPlaceholder: 'Point', addBox: 'Box', sample: [{ type: 'point', depth: 1, text: 'Inbox zero', mark: '- ' }] }),
    swimlane: regexKind({
      fields: [{ key: 'lane', placeholder: 'Who', grow: 1, label: 'Lane' }, { key: 'step', placeholder: 'Step', grow: 2, label: 'Step' }],
      pattern: (text) => {
        const at = text.indexOf(':');
        return at > 0 ? { lane: text.slice(0, at).trim(), step: text.slice(at + 1).trim() } : null;
      },
      build: (item) => `${item.lane.trim()}: ${item.step.trim()}`,
      add: [{ type: 'item', label: 'Step' }, { type: 'link', label: 'Extra arrow' }],
      sample: { type: 'item', lane: 'Customer', step: 'Leave a review' },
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
    orgchart: ['An organisation chart of people and the teams under them.', 'Write each person as Name: Role, and indent their team under them.'],
    familytree: ['A family tree of couples and their children.', 'Write a couple as Ann (1950) + Bob, then indent their children under them.'],
    argument: ['An argument map: a claim with its reasons, objections and evidence.', 'Write the claim, then indent Because:, But:, However: and Evidence: lines under the point they answer.'],
    cycle: ['Stages that repeat in a loop, with arrows round a circle.', 'Write one stage per line, like Evaporation: the sun heats water.'],
    process: ['Steps in order as joined arrows, with notes under each.', 'Write one step per line, like Plan: set goals; gather data.'],
    chain: ['A chain of causes and effects that wraps onto new rows.', 'Write one step per line. A line like -> so labels the next arrow.'],
    levels: ['A pyramid, upside-down pyramid or stack of levels.', 'Write one level per line, top first, like Esteem: respect.'],
    concentric: ['Circles inside circles, from the centre outwards.', 'Write the centre first, then each ring, like Family: parents, siblings.'],
    hub: ['A centre with spokes to the things around it.', 'Set the centre, then write one spoke per line.'],
    quadrants: ['A 2 by 2 matrix with two axes and four titled boxes.', 'Write the four boxes in reading order, like Do first: exam; boiler.'],
    continuum: ['Positions placed along a line between two ends.', 'Name the ends, then write each item with a position from 0 to 100.'],
    ladder: ['Steps that rise like a staircase.', 'Write one step per line, lowest first, like Beginner: learns the basics.'],
    storyarc: ['The arc of a plot, rising to a climax and falling.', 'Write one stage per line, like Climax: the trial verdict.'],
    swimlane: ['A process split into lanes by who does each step.', 'Write each step as Lane: Step, in order.'],
    tchart: ['Two to four columns of points side by side, like pros and cons.', 'Write each column title ending in a colon, with points under it.'],
    kanban: ['A board of task cards in columns.', 'Write each column title ending in a colon, with a card per line.'],
    flowchart: ['A flowchart written as an outline, with yes and no branches.', 'Write one step per line and indent the answers under a question.'],
    conceptmap: ['Ideas joined by labelled links.', 'Write one link per line, like Plants -> Oxygen: release.'],
    blockdiagram: ['Blocks in named groups, joined by arrows.', 'Write groups like Backend: API, Worker, then links like API -> Database.'],
    mermaid: ['Any diagram written in Mermaid code.', 'Type Mermaid code, like flowchart LR then A --> B.'],
  });
}

if (typeof GUIDE !== 'undefined') {
  Object.assign(GUIDE, {
    orgchart: {
      intro: 'Write one person per line as Name: Role. Indent a team under its leader.',
      items: [
        ['Maria Lopez: Chief Executive', 'A person and their role.'],
        ['  Sam Okafor: Finance', 'Indented: reports to the line above.'],
        ['Direction', 'Down, or Across for a left-to-right tree.'],
      ],
      tips: ['Long teams hang in a column under their leader so the chart fits the page.', 'Leave out the role for a plain hierarchy.'],
      example: 'Maria Lopez: Chief Executive\n  Sam Okafor: Finance\n    Priya Shah: Accounts\n  Lena Novak: Operations',
    },
    familytree: {
      intro: 'Write a person or a couple per line. Indent children under their parents.',
      items: [
        ['Ann (1950) + Bob (1948)', 'A couple, joined by a double line. Dates go in brackets.'],
        ['  Cara (1975)', 'A child of the couple above.'],
        ['  Cara (1975) + Dev', 'A child and their partner. Put the family member first.'],
      ],
      example: 'Ann (1950) + Bob (1948)\n  Cara (1975) + Dev\n    Eli (2001)\n  Finn (1978)',
    },
    argument: {
      intro: 'Write the claim first. Indent each reason or objection under the point it answers.',
      items: [
        ['Claim: ...', 'The main point.'],
        ['Because: ...', 'A reason that supports the line above (or + ...).'],
        ['But: ...', 'An objection to the line above (or - ...).'],
        ['However: ...', 'A rebuttal of an objection.'],
        ['Evidence: ...', 'Facts, data or a source behind a reason.'],
      ],
      tips: ['Reasons are green, objections red and rebuttals amber, with their names printed, so the map reads in black and white too.'],
      example: 'Claim: Cities should ban cars from the centre\n  Because: Air quality improves\n    Evidence: Madrid cut NO2 by a fifth\n  But: Shops lose customers\n    However: Footfall rose in most trials',
    },
    cycle: {
      intro: 'Write one stage per line in order. The last stage leads back to the first.',
      items: [
        ['Evaporation: the sun heats water', 'A stage with a short note.'],
        ['Centre', 'Text printed in the middle of the circle.'],
      ],
      example: 'Evaporation: the sun heats water\nCondensation: vapour forms clouds\nPrecipitation: rain falls\nCollection: water gathers in seas',
    },
    process: {
      intro: 'Write one step per line in order, with notes after a colon separated by ;',
      items: [['Plan: set goals; gather data', 'A step and two notes printed under it.']],
      tips: ['Two to eight steps fit across the page.'],
      example: 'Plan: set goals\nDo: carry it out\nCheck: measure results\nAct: improve',
    },
    chain: {
      intro: 'Write one cause or effect per line in order. Rows wrap to fit the page.',
      items: [
        ['-> so', 'A line starting with -> puts a word on the next arrow.'],
        ['Every arrow says', 'One word for every arrow, like leads to.'],
      ],
      example: 'Interest rates rise\n-> so\nBorrowing costs more\nFirms invest less',
    },
    levels: {
      intro: 'Write one level per line, top first. Notes after a colon print beside the level.',
      items: [
        ['Esteem: respect and recognition', 'A level and its note.'],
        ['Shape', 'Pyramid, Upside down (like the inverted pyramid of news writing) or Stack.'],
      ],
      tips: ['A name too wide for the narrow top is printed beside it.'],
      example: 'Self-actualisation: reaching potential\nEsteem: respect\nLove and belonging: friendship\nSafety: security\nPhysiological: food, water',
    },
    concentric: {
      intro: 'Write the centre first, then each ring outwards. Notes after a colon print beside the circles.',
      items: [['Family: parents, siblings', 'A ring and its note.']],
      example: 'Child\nFamily: parents, siblings\nSchool: teachers, friends\nSociety: culture and laws',
    },
    hub: {
      intro: 'Set the centre, then write one spoke per line.',
      items: [
        ['Government: laws and taxes', 'A spoke with a short note.'],
        ['Arrows', 'None, Inward (influences), Outward (effects) or Both ways.'],
      ],
      example: 'Customers\nSuppliers\nGovernment: laws and taxes',
    },
    quadrants: {
      intro: 'Write the four boxes in reading order: top left, top right, bottom left, bottom right. Points after a colon are separated by ;',
      items: [
        ['Do first: exam; boiler', 'A box title and its points.'],
        ['Across  /  Up', 'The axis names.'],
        ['Across ends  /  Up ends', 'The words at each end, like Low, High.'],
      ],
      example: 'Quick wins: new menu\nBig bets: new branch\nFill-ins: tidy store\nMoney pits: own farm',
    },
    continuum: {
      intro: 'Name the two ends, then write each item with its position from 0 (left) to 100 (right).',
      items: [
        ['Liberalism: 50', 'An item half way along.'],
        ['Liberalism', 'Leave out every number to space the items evenly in order.'],
        ['Range', 'In More options: another scale, like 1, 10.'],
      ],
      example: 'Socialism: 15\nLiberalism: 50\nConservatism: 70',
    },
    ladder: {
      intro: 'Write one step per line, lowest first, with a note after a colon.',
      items: [['Engineer: designs systems', 'A step and its note.']],
      example: 'Beginner: learns the basics\nPractitioner: works alone\nExpert: teaches others',
    },
    storyarc: {
      intro: 'Write one stage per line in order. Notes after a colon print under the arc.',
      items: [
        ['Climax: the trial verdict', 'The peak. Turning point, crisis and peak also mark it.'],
        ['peak: Stage name', 'In More options: choose another stage as the peak.'],
      ],
      example: 'Exposition: the setting\nRising action: trouble starts\nClimax: the turning point\nFalling action: the fallout\nResolution: the ending',
    },
    swimlane: {
      intro: 'Write each step as Lane: Step, in order. Each step follows the one before.',
      items: [
        ['Shop: In stock?', 'A question is drawn with pointed ends.'],
        ['Warehouse: [yes] Pack and send', 'Words in square brackets label the arrow into the step.'],
        ['In stock? -no-> Place order', 'An extra arrow between two steps, with a label.'],
      ],
      example: 'Customer: Place order\nShop: In stock?\nWarehouse: [yes] Pack and send\nCustomer: Receive parcel',
    },
    tchart: {
      intro: 'Write each column title ending in a colon, then one point per line under it.',
      items: [
        ['Pros:', 'A column title.'],
        ['- Cheap to run', 'A point in that column.'],
        ['Arrow between (switch)', 'An arrow from the first column to the second, for before and after.'],
      ],
      example: 'Pros:\n- Cheap\n- Fast\nCons:\n- Fragile',
    },
    kanban: {
      intro: 'Write each column title ending in a colon, then one card per line under it.',
      items: [['To do:', 'A column. Its card count prints beside the title.']],
      example: 'To do:\n- Write tests\nDoing:\n- New home page\nDone:\n- Sign-up form',
    },
    flowchart: {
      intro: 'Write one step per line. Under a question ending in ?, indent each answer with the step it leads to.',
      items: [
        ['Is it raining?', 'A question, drawn as a diamond.'],
        ['  yes: Take an umbrella', 'An answer and the step it leads to.'],
        ['  no: -> Wake up', 'An answer that jumps back to an earlier step.'],
        ['End', 'Start, End and Stop are drawn rounded.'],
      ],
      tips: ['Branches join again at the next unindented step.'],
      example: 'Wake up\nIs it raining?\n  yes: Take an umbrella\n  no: Wear sunglasses\nLeave the house',
    },
    conceptmap: {
      intro: 'Write one link per line: the first idea, an arrow, the second idea and what joins them.',
      items: [
        ['Plants -> Oxygen: release', 'A labelled arrow.'],
        ['Plants -release-> Oxygen', 'The same link written another way.'],
        ['Sun -- Earth', 'A line with no arrow head.'],
      ],
      example: 'Sun -> Plants: gives energy to\nPlants -> Oxygen: release\nAnimals -> Plants: eat',
    },
    blockdiagram: {
      intro: 'Write each group with its blocks, then the links between blocks or groups.',
      items: [
        ['Backend: API, Worker', 'A group of blocks.'],
        ['Web app -> API: HTTPS', 'A labelled arrow.'],
        ['API <-> Cache', 'Arrows both ways.'],
      ],
      example: 'Frontend: Web app\nBackend: API, Worker\nWeb app -> API: HTTPS',
    },
    mermaid: {
      intro: 'Type any Mermaid diagram. It is drawn in the document font and colours.',
      items: [
        ['flowchart LR', 'Flowcharts, also sequenceDiagram, gitGraph, timeline, mindmap, C4Context, architecture-beta, block-beta, kanban, sankey-beta, xychart-beta, packet-beta and more.'],
        ['Look', 'Clean, or Sketch for a hand-drawn look where the diagram type has one.'],
      ],
      example: 'flowchart LR\n  A[Idea] --> B{Good?}\n  B -->|yes| C[Build]\n  B -->|no| A',
      links: [['Mermaid syntax', 'https://mermaid.js.org/intro/syntax-reference.html']],
    },
  });
}
