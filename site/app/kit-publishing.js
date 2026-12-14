const PUB_PROSE = { layout: false, caption: false, mono: false };
const PUB_PLAIN = { layout: false, caption: false };

registerKit({
  group: 'Book',
  words: 'book novel typesetting',
  kinds: [
    {
      ...PUB_PROSE,
      kind: 'dropcap',
      label: 'Drop cap',
      iconPath: 'M4 5h7v7H4zM14 6h6M14 10h6M4 15h16M4 19h12',
      words: 'initial capital first letter opening paragraph small caps',
      bodyTitle: 'Text',
      hint: 'The opening paragraph. Its first letter drops into the text.',
      options: [
        { key: 'lines', label: 'Lines tall', type: 'choice', value: '3', choices: [['2', '2'], ['3', '3'], ['4', '4']] },
        { key: 'smallcaps', label: 'Small caps', type: 'choice', value: 'line', choices: [['line', 'First line'], ['none', 'None'], ['3', 'First 3 words']] },
        { key: 'color', label: 'Colour', type: 'choice', value: 'ink', choices: [['ink', 'Ink'], ['accent', 'Accent']] },
      ],
      template: [':::dropcap', 'The storm came in from the west on a Tuesday, the way the old keepers had always said it would, low and grey over the water before anyone in the village thought to look up. By noon the boats were in.', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'ornament',
      label: 'Section ornament',
      iconPath: 'M12 4v5M9.8 5.2l4.4 2.6M14.2 5.2l-4.4 2.6M7 13v5M4.8 14.2l4.4 2.6M9.2 14.2l-4.4 2.6M17 13v5M14.8 14.2l4.4 2.6M19.2 14.2l-4.4 2.6',
      words: 'scene break asterism dinkus fleuron hedera stars separator divider',
      hasBody: false,
      options: [{ key: 'mark', label: 'Mark', type: 'choice', value: 'asterism', choices: [['asterism', 'Asterism'], ['dinkus', 'Three stars'], ['hedera', 'Leaf'], ['dots', 'Dots']] }],
      template: [':::ornament', 'mark: hedera', ':::'],
      starter: [':::ornament', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'chapter',
      label: 'Chapter opener',
      iconPath: 'M9 5h6M6 10h12M4 15h16M4 19h16',
      words: 'chapter part opener book heading new chapter',
      hasBody: false,
      argTitle: 'Chapter title',
      options: [
        { key: 'look', label: 'Style', type: 'choice', value: 'classic', choices: [['classic', 'Classic'], ['numeral', 'Large number'], ['part', 'Part page']] },
        { key: 'label', label: 'Word', type: 'text', placeholder: 'Chapter' },
        { key: 'numbers', label: 'Numbers', type: 'choice', value: 'digits', choices: [['digits', '1, 2, 3'], ['words', 'One, Two'], ['roman', 'I, II, III']] },
        { key: 'number', label: 'Number', type: 'text', placeholder: 'Automatic' },
      ],
      template: [':::chapter The Storm', ':::'],
      starter: [':::chapter', ':::'],
    },
    {
      ...PUB_PROSE,
      kind: 'dedication',
      label: 'Dedication',
      iconPath: 'M6 3h12v18H6zM9 9h6M10 12h4',
      words: 'dedicate for my front matter book page',
      bodyTitle: 'Dedication',
      hint: 'For my mother,\nwho kept the light on.',
      options: [{ key: 'folio', label: 'Page number', type: 'switch' }],
      template: [':::dedication', 'For my mother,', 'who kept the light on.', ':::'],
    },
    {
      ...PUB_PROSE,
      kind: 'copyright',
      label: 'Copyright page',
      iconPath: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM15 9.5a3.5 3.5 0 1 0 0 5',
      words: 'copyright edition rights reserved isbn colophon imprint publisher',
      bodyTitle: 'Notice',
      hint: 'One line per line. A blank line adds space.',
      options: [
        { key: 'place', label: 'Place', type: 'choice', value: 'bottom', choices: [['bottom', 'Page foot'], ['top', 'Page top'], ['here', 'In the text']] },
        { key: 'folio', label: 'Page number', type: 'switch' },
      ],
      template: [':::copyright', 'place: here', '---', 'Copyright \u00a9 2026 Mara Ellis. All rights reserved.', '', 'First edition, 2026', 'Set in Cambria.', ':::'],
      starter: [':::copyright', ':::'],
    },
    {
      ...PUB_PROSE,
      kind: 'bio',
      label: 'About the author',
      iconPath: 'M12 4a3.5 3.5 0 1 1 0 7 3.5 3.5 0 0 1 0-7zM5 20c1-4 4-6 7-6s6 2 7 6',
      words: 'biography author note contributor portrait photo bio',
      bodyTitle: 'Text',
      hint: 'writes about the sea and lives on the coast.',
      argTitle: 'About the author',
      options: [
        { key: 'name', label: 'Name', type: 'text' },
        { key: 'photo', label: 'Photo', type: 'text', placeholder: 'images/portrait.jpg' },
      ],
      template: [':::bio About the author', 'name: Mara Ellis', '---', 'kept the light at Whitby for eleven years. This is her first book.', ':::'],
    },
  ],
});

registerKit({
  group: 'Letters and CVs',
  words: 'letter cv resume',
  kinds: [
    {
      ...PUB_PLAIN,
      kind: 'letterhead',
      label: 'Letterhead',
      iconPath: 'M7 5h10M5 9h14M4 12h16M4 16h12M4 19h9',
      words: 'letter heading name address contact details cv header',
      bodyTitle: 'Details',
      hint: 'Address | phone | email',
      argTitle: 'Name',
      options: [
        { key: 'layout', label: 'Layout', type: 'choice', value: 'centered', choices: [['centered', 'Centred'], ['left', 'Left'], ['split', 'Split']] },
        { key: 'logo', label: 'Logo', type: 'text', placeholder: 'images/logo.png' },
        { key: 'rule', label: 'Line below', type: 'switch', value: 'yes' },
      ],
      template: [':::letterhead Northern Press', '12 Harbour Street | Whitby YO21 3PU', '01947 600 123 | editor@northernpress.example', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'closing',
      label: 'Letter closing',
      iconPath: 'M4 6h10M4 15c2-3 3-3 4 0s2 3 4 0 2-2 3 0M4 19h8',
      words: 'yours sincerely faithfully sign off signature enclosures cc copies',
      hasBody: false,
      options: [
        { key: 'close', label: 'Closing', type: 'text', placeholder: 'Yours sincerely,' },
        { key: 'name', label: 'Name', type: 'text' },
        { key: 'role', label: 'Role', type: 'text' },
        { key: 'signature', label: 'Signature image', type: 'text', placeholder: 'images/signature.png' },
        { key: 'enclosures', label: 'Enclosures', type: 'text' },
        { key: 'copies', label: 'Copies to', type: 'text' },
        { key: 'align', label: 'Side', type: 'choice', value: 'left', choices: [['left', 'Left'], ['right', 'Right']] },
      ],
      template: [':::closing', 'close: Yours sincerely,', 'name: Thomas Reed', 'role: Senior Editor', 'enclosures: Draft contract', ':::'],
      starter: [':::closing', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'experience',
      label: 'Experience',
      iconPath: 'M4 8h16v11H4zM9 8V5h6v3M4 13h16',
      words: 'cv resume job work history employment role',
      bodyTitle: 'Jobs',
      hint: 'Role | Organisation | 2019 - now\n- What you did',
      template: [':::experience', 'Senior editor | Northern Press, Whitby | 2019 - now', '- Led a team of six editors', '- Cut production time by a third', 'Copy editor | Harbour Books, York | 2014 - 2019', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'education',
      label: 'Education',
      iconPath: 'M2 9l10-5 10 5-10 5zM6 11v5c2 2 10 2 12 0v-5',
      words: 'cv resume degree school university qualification',
      bodyTitle: 'Courses',
      hint: 'Degree | School | 2012 - 2015',
      template: [':::education', 'MA English Literature | University of York | 2012 - 2013', 'BA History | University of Leeds | 2009 - 2012', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'skills',
      label: 'Skills',
      iconPath: 'M4 6h5M12 6h8M4 12h5M12 12h8M4 18h5M12 18h8',
      words: 'cv resume languages software abilities',
      bodyTitle: 'Skills',
      hint: 'Languages: English, French',
      template: [':::skills', 'Languages: English (native), French (fluent)', 'Software: InDesign, Word, Google Docs', ':::'],
    },
  ],
});

registerKit({
  group: 'Papers and reports',
  words: 'paper report journal article',
  kinds: [
    {
      ...PUB_PLAIN,
      kind: 'titleblock',
      label: 'Paper title and authors',
      iconPath: 'M5 5h14M8 9h8M9 13h6M6 17h12',
      words: 'authors affiliations journal article title block byline university',
      bodyTitle: 'Authors',
      hint: 'Name | Affiliation; Affiliation | email',
      argTitle: 'Title',
      options: [
        { key: 'subtitle', label: 'Subtitle', type: 'text' },
        { key: 'date', label: 'Date line', type: 'text' },
        { key: 'align', label: 'Align', type: 'choice', value: 'center', choices: [['center', 'Centre'], ['left', 'Left']] },
      ],
      template: [':::titleblock Tidal Range in Six Estuaries', 'Ada Lovelace | University of London; Royal Society | ada@example.org', 'Mary Somerville | Royal Society', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'keypoints',
      label: 'Key points',
      iconPath: 'M4 5h3v3H4zM4 11h3v3H4zM4 17h3v3H4zM10 6.5h10M10 12.5h10M10 18.5h10',
      words: 'summary takeaways highlights executive summary at a glance',
      bodyTitle: 'Points',
      hint: 'One point per line.',
      argTitle: 'Key points',
      template: [':::keypoints', 'Tidal range varies more between estuaries than between seasons.', 'Two of the six sites could meet local demand.', ':::'],
    },
    {
      ...PUB_PROSE,
      kind: 'paragraphs',
      label: 'Numbered paragraphs',
      iconPath: 'M4 6h2M4 13h2M10 6h10M10 9h8M10 13h10M10 16h8M10 19h6',
      words: 'legal policy clauses numbered sections contract 1.1',
      bodyTitle: 'Paragraphs',
      hint: 'A blank line starts the next paragraph. Indent by two spaces for 1.1.',
      options: [
        { key: 'style', label: 'Numbers', type: 'choice', value: 'decimal', choices: [['decimal', '1, 1.1'], ['legal', '1, (a), (i)']] },
        { key: 'start', label: 'Start at', type: 'text', placeholder: 'Continue' },
      ],
      template: [':::paragraphs', 'The Council asked for a review of tidal energy in the region.', '', '  The review covered six estuaries.', '', 'The recommendations follow.', ':::'],
    },
    {
      ...PUB_PROSE,
      kind: 'passage',
      label: 'Line-numbered passage',
      iconPath: 'M4 6h1M4 12h1M4 18h1M8 6h12M8 9h12M8 12h12M8 15h12M8 18h12',
      words: 'line numbers extract source text exam comprehension',
      bodyTitle: 'Passage',
      hint: 'The text. Numbers follow the printed lines.',
      argTitle: 'None',
      options: [
        { key: 'every', label: 'Number every', type: 'number', value: '5', min: 1, max: 20 },
        { key: 'start', label: 'First line', type: 'number', value: '1', min: 1, max: 9999 },
      ],
      template: [':::passage', 'The wind backed to the south-west in the afternoon and freshened, and by six the sea was running high against the harbour wall. The keeper lit the lamp at a quarter past four, an hour before the usual time, on account of the darkness. The schooner Mary Ellen came in under reefed sails at dusk and was made fast without damage. At nine the glass was still falling.', ':::'],
    },
    {
      ...PUB_PROSE,
      kind: 'sidebar',
      label: 'Sidebar',
      iconPath: 'M3 5h9M3 9h9M3 13h9M3 17h18M15 5h6v8h-6z',
      words: 'aside box beside text float margin panel',
      bodyTitle: 'Text',
      hint: 'Text set in a narrow column beside the page text.',
      argTitle: 'None',
      options: [
        { key: 'side', label: 'Side', type: 'choice', value: 'right', choices: [['right', 'Right'], ['left', 'Left']] },
        { key: 'width', label: 'Width', type: 'text', value: '38%' },
      ],
      template: [':::sidebar Why the Severn matters', 'The Severn estuary has the second highest tidal range in the world, about 14 metres at spring tides.', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'interlinear',
      label: 'Glossed example',
      iconPath: 'M4 7h4M10 7h4M16 7h4M4 11h4M10 11h4M16 11h4M4 17h16',
      words: 'linguistics interlinear gloss leipzig numbered example language translation',
      bodyTitle: 'Examples',
      hint: 'Words\nGloss for each word\nTranslation\n\nA blank line starts the next example.',
      template: [':::interlinear', '[Turkish]', 'Ev-ler-imiz-de otur-uyor-uz.', 'house-PL-1PL.POSS-LOC sit-PROG-1PL', 'We are sitting in our houses.', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'abbreviations',
      label: 'List of abbreviations',
      iconPath: 'M4 9l2.5-5 2.5 5M5 7.5h3M12 7h8M12 12h8M4 17h16',
      words: 'acronyms abbreviations list front matter',
      bodyTitle: 'Extra abbreviations',
      hint: 'Found in your text, like World Health Organization (WHO). Add others as ABBR: meaning',
      options: [{ key: 'auto', label: 'Find in text', type: 'switch', value: 'yes' }],
      template: [':::abbreviations', 'MW: megawatt', 'RNLI: Royal National Lifeboat Institution', ':::'],
      starter: [':::abbreviations', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'index',
      label: 'Index',
      iconPath: 'M4 5h7M4 9h5M4 13h7M4 17h5M14 5h6M14 9h4M14 13h6M14 17h4',
      words: 'index back of book terms page numbers concordance',
      bodyTitle: 'Terms',
      hint: 'One term per line. term: other spellings. Indent for a sub-entry. term: see other term',
      options: [
        { key: 'columns', label: 'Columns', type: 'number', value: '2', min: 1, max: 3 },
        { key: 'letters', label: 'Letter headings', type: 'switch', value: 'yes' },
      ],
      template: [':::index', 'harbour: harbor', 'keeper: keepers', '  logbook: logbooks', 'beacon: see harbour', ':::'],
      starter: [':::index', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'facts',
      label: 'Fact box',
      iconPath: 'M3 5h18v14H3zM3 10h18M3 15h18M10 5v14',
      words: 'document control details key facts at a glance metadata version owner',
      bodyTitle: 'Facts',
      hint: 'Label: value',
      argTitle: 'None',
      template: [':::facts Document control', 'Reference: TE-2026-014', 'Version: 1.2', 'Owner: Coastal Energy Group', ':::'],
    },
    {
      ...PUB_PROSE,
      kind: 'notice',
      label: 'Small print notice',
      iconPath: 'M4 6h16M4 10h16M4 13h16M4 16h16M4 19h11',
      words: 'disclaimer confidential legal notice fine print terms',
      bodyTitle: 'Text',
      hint: 'The notice, set in small type.',
      argTitle: 'Confidential',
      template: [':::notice Confidential', 'This report is for the Council and its advisers and may not be shared without written permission.', ':::'],
    },
  ],
});

registerKit({
  group: 'News',
  words: 'newsletter magazine newspaper',
  kinds: [
    {
      ...PUB_PLAIN,
      kind: 'masthead',
      label: 'Masthead',
      iconPath: 'M4 6h16M4 11h16M4 13h16M6 17h4M14 17h4',
      words: 'newsletter nameplate title issue volume newspaper',
      hasBody: false,
      argTitle: 'Name',
      options: [
        { key: 'tagline', label: 'Tagline', type: 'text' },
        { key: 'issue', label: 'Issue', type: 'text', placeholder: 'Issue 1' },
        { key: 'date', label: 'Date', type: 'text' },
        { key: 'price', label: 'Right side', type: 'text', placeholder: 'Free' },
      ],
      template: [':::masthead The Harbour Gazette', 'tagline: News from the north-east coast', 'issue: Issue 12', 'date: December 2026', ':::'],
      starter: [':::masthead', ':::'],
    },
    {
      ...PUB_PROSE,
      kind: 'headline',
      label: 'Headline',
      iconPath: 'M4 5h16M4 9h16M4 14h11M4 18h11',
      words: 'news story article standfirst byline dateline kicker',
      bodyTitle: 'Standfirst',
      hint: 'One or two sentences that sum up the story.',
      argTitle: 'Headline',
      options: [
        { key: 'kicker', label: 'Section', type: 'text' },
        { key: 'byline', label: 'Byline', type: 'text', placeholder: 'By Anna Hale' },
        { key: 'dateline', label: 'Dateline', type: 'text' },
      ],
      template: [':::headline Storm closes harbour for three days', 'kicker: Weather', 'byline: By Anna Hale', '---', 'Fishing boats stayed in port as the worst storm in a decade brought waves over the harbour wall.', ':::'],
    },
  ],
});

registerKit({
  group: 'Scripts',
  words: 'script dialogue drama',
  kinds: [
    {
      ...PUB_PLAIN,
      kind: 'screenplay',
      label: 'Screenplay',
      iconPath: 'M4 9h16v10H4zM4 9l3-4h13l-3 4M9 5l-2 4M14 5l-2 4',
      words: 'film script fountain scene heading character dialogue movie',
      bodyTitle: 'Script',
      hint: 'INT. KITCHEN - NIGHT\n\nAction.\n\nCHARACTER\n(quietly)\nDialogue.',
      options: [{ key: 'font', label: 'Font', type: 'choice', value: 'courier', choices: [['courier', 'Courier'], ['document', 'Document']] }],
      template: [':::screenplay', 'INT. LIGHTHOUSE LAMP ROOM - NIGHT', '', 'Rain lashes the glass. MARA trims the wick.', '', 'MARA', '(to herself)', 'Hold on. Just hold on.', '', 'CUT TO:', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'play',
      label: 'Stage play',
      iconPath: 'M5 5h14v6a7 7 0 0 1-14 0zM9 9h.01M15 9h.01M9 14c2 1.5 4 1.5 6 0',
      words: 'theatre drama script act scene stage directions',
      bodyTitle: 'Script',
      hint: '# Act One\n## Scene 1\n(Stage direction.)\nName: What they say.',
      options: [{ key: 'names', label: 'Names', type: 'choice', value: 'beside', choices: [['beside', 'Beside'], ['above', 'Above']] }],
      template: [':::play', '## Scene 1', '(The lamp room. Night.)', 'Mara: Hold on. Just hold on.', 'Thomas: (off) Mara? Open up.', ':::'],
    },
    {
      ...PUB_PLAIN,
      kind: 'transcript',
      label: 'Transcript',
      iconPath: 'M4 5h16v10H9l-4 4v-4H4z',
      words: 'interview q and a dialogue speakers timestamps conversation',
      bodyTitle: 'Turns',
      hint: '[00:01:23] Name: What they said',
      options: [{ key: 'style', label: 'Style', type: 'choice', value: 'transcript', choices: [['transcript', 'Transcript'], ['interview', 'Interview']] }],
      template: [':::transcript', '[00:00:04] Anna: When did you first see the storm coming?', '[00:00:09] Mara: On the Tuesday morning. The glass had been falling all night.', ':::'],
    },
    {
      ...PUB_PROSE,
      kind: 'parallel',
      label: 'Parallel text',
      iconPath: 'M4 5h6M4 9h6M4 13h6M4 17h6M14 5h6M14 9h6M14 13h6M14 17h6M12 3v18',
      words: 'translation bilingual side by side two languages original',
      bodyTitle: 'Text',
      hint: 'The original, then a line with ===, then the translation.',
      options: [
        { key: 'left', label: 'Left heading', type: 'text' },
        { key: 'right', label: 'Right heading', type: 'text' },
      ],
      template: [':::parallel', 'left: English', 'right: Fran\u00e7ais', '---', 'The storm came in from the west on a Tuesday.', '===', "La temp\u00eate arriva de l'ouest un mardi.", ':::'],
    },
  ],
});

if (typeof ROW_KINDS !== 'undefined' && typeof regexKind === 'function') {
  const pubEntry = (what, where) => regexKind({
    fields: [{ key: 'what', placeholder: what, grow: 3 }, { key: 'where', placeholder: where, grow: 3, optional: true }, { key: 'when', placeholder: '2019 - now', size: 'm', optional: true }],
    pattern: (text) => {
      const parts = text.split('|').map((part) => part.trim());
      return parts[0] ? { what: parts[0], where: parts[1] || '', when: parts.slice(2).join(' | ') } : null;
    },
    build: (item) => [item.what, item.where, item.when].map((part) => part.trim()).join(' | ').replace(/(\s\|\s*)+$/, ''),
    add: [{ type: 'item', label: 'Entry' }, { type: 'point', label: 'Point' }],
    sample: { type: 'item', what: 'Intern', where: 'Coast Radio', when: '2013' },
    extraTypes: { point: { cls: 'sub', fields: [{ key: 'text', placeholder: 'What you did', grow: 1 }], make: () => ({ type: 'point', text: '' }) } },
    readExtra: (line) => (/^[-*+]\s+/.test(line) ? { type: 'point', text: line.replace(/^[-*+]\s+/, '').trim() } : null),
    writeExtra: (item) => `- ${item.text}`,
  });
  Object.assign(ROW_KINDS, {
    experience: pubEntry('Role', 'Organisation'),
    education: pubEntry('Course', 'School'),
    skills: pairKind({ left: { placeholder: 'Area', grow: 2 }, right: { placeholder: 'Skills', grow: 5 }, add: [{ type: 'item', label: 'Skill area' }], sample: { type: 'item', a: 'Tools', b: 'Excel' }, glue: true }),
    facts: pairKind({ left: { placeholder: 'Label', grow: 2 }, right: { placeholder: 'Value', grow: 4 }, add: [{ type: 'item', label: 'Fact' }], sample: { type: 'item', a: 'Status', b: 'Final' }, glue: true }),
    abbreviations: pairKind({ left: { placeholder: 'ABBR', grow: 1 }, right: { placeholder: 'What it stands for', grow: 4 }, add: [{ type: 'item', label: 'Abbreviation' }], sample: { type: 'item', a: 'UN', b: 'United Nations' } }),
    keypoints: listKind({ placeholder: 'Point', add: [{ type: 'item', label: 'Point' }], sample: { type: 'item', text: 'Costs fell by a fifth.' } }),
    letterhead: listKind({ placeholder: 'Address | phone | email', add: [{ type: 'item', label: 'Line' }], sample: { type: 'item', text: 'northernpress.example' } }),
    titleblock: regexKind({
      fields: [{ key: 'name', placeholder: 'Name', grow: 2 }, { key: 'places', placeholder: 'Affiliation; another', grow: 3, optional: true }, { key: 'mail', placeholder: 'Email', grow: 2, optional: true }],
      pattern: (text) => {
        const parts = text.split('|').map((part) => part.trim());
        return parts[0] ? { name: parts[0], places: parts[1] || '', mail: parts.slice(2).join(' ') } : null;
      },
      build: (item) => [item.name, item.places, item.mail].map((part) => part.trim()).join(' | ').replace(/(\s\|\s*)+$/, ''),
      add: [{ type: 'item', label: 'Author' }],
      sample: { type: 'item', name: 'Charles Babbage', places: 'University of London', mail: '' },
    }),
    transcript: regexKind({
      fields: [{ key: 'time', placeholder: '00:01:23', size: 'm', optional: true }, { key: 'who', placeholder: 'Speaker', size: 'm' }, { key: 'text', placeholder: 'What they said', grow: 4, line: true }],
      pattern: (text) => {
        const match = text.match(/^(?:\[([0-9:.]+)\]\s*)?([^:[\]]{1,40}?):\s*(.*)$/);
        return match ? { time: match[1] || '', who: match[2], text: match[3] } : null;
      },
      build: (item) => `${item.time.trim() ? `[${item.time.trim()}] ` : ''}${item.who.trim()}: ${item.text}`,
      add: [{ type: 'item', label: 'Turn' }],
      sample: { type: 'item', time: '00:00:30', who: 'Anna', text: 'And then?' },
    }),
    index: outlineKind({
      fields: [{ key: 'term', placeholder: 'Term', grow: 2 }, { key: 'more', placeholder: 'Other spellings, or see term', grow: 3, optional: true }],
      parse: (text) => {
        const at = text.indexOf(':');
        return at > 0 ? { term: text.slice(0, at).trim(), more: text.slice(at + 1).trim() } : { term: text, more: '' };
      },
      format: (item) => (item.more.trim() ? `${item.term}: ${item.more.trim()}` : item.term),
      add: [{ type: 'item', label: 'Term' }],
      sample: { type: 'item', depth: 0, term: 'tide', more: 'tides' },
    }),
  });
  Object.assign(ROW_HEADS, {
    experience: ['Role', 'Organisation', 'Dates'],
    education: ['Course', 'School', 'Dates'],
    skills: ['Area', 'Skills'],
    facts: ['Label', 'Value'],
    abbreviations: ['Abbreviation', 'Meaning'],
    titleblock: ['Name', 'Affiliations', 'Email'],
    transcript: ['Time', 'Speaker', 'Words'],
    index: ['Term', 'Also matches'],
  });
  ['experience', 'education', 'skills', 'facts', 'abbreviations', 'titleblock', 'transcript', 'index'].forEach((kind) => {
    const fields = ROW_KINDS[kind].types.item.fields.filter((field) => !field.sep);
    ROW_HEADS[kind].forEach((head, index) => {
      if (fields[index]) fields[index].label = head;
    });
  });
}

if (typeof HELP !== 'undefined') {
  Object.assign(HELP, {
    dropcap: ['An opening paragraph with a large first letter, the first line in small capitals.', 'Type the paragraph. Choose how many lines the letter drops.'],
    ornament: ['A small printed mark between scenes or sections.', 'Choose the mark: asterism, three stars, a leaf or dots.'],
    chapter: ['A chapter or part opening, lower on its page, listed in the contents.', 'Type the title. The number counts up by itself.'],
    dedication: ['A short dedication on a page of its own.', 'Type the lines. Each line prints on its own.'],
    copyright: ['The copyright and edition notice, set small at the foot of its own page.', 'Type one line per line. A blank line adds space.'],
    bio: ['A note about the author, with an optional photo.', 'Type the name and the text. The name runs into the first line.'],
    letterhead: ['A name with address and contact details at the top of a letter or CV.', 'Type the name, then one line of details per row. Separate items with |.'],
    closing: ['The end of a letter: closing words, space to sign, name, role, enclosures and copies.', 'Fill in the fields in the panel.'],
    experience: ['Jobs for a CV: role, organisation, dates and what you did.', 'Write Role | Organisation | Dates, then a line starting with - for each point.'],
    education: ['Courses and schools for a CV, with dates.', 'Write Course | School | Dates, one per line.'],
    skills: ['Skills grouped by area for a CV.', 'Write one area per line, like Languages: English, French.'],
    titleblock: ['A paper title with authors and their numbered affiliations.', 'Write Name | Affiliation | email, one author per line. Separate two affiliations with ;'],
    keypoints: ['A short list of the main points, set between rules.', 'Write one point per line.'],
    paragraphs: ['Numbered paragraphs for legal and policy writing: 1, 1.1, 1.1.1.', 'Leave a blank line between paragraphs. Indent by two spaces for a sub-paragraph.'],
    passage: ['A passage with a line number beside every fifth printed line.', 'Paste the text. The numbers follow the printed lines.'],
    sidebar: ['A narrow box of text beside the main text.', 'Type the text and choose the side.'],
    interlinear: ['Numbered language examples with a word-by-word gloss and a translation.', 'Write the example, the gloss with one item per word, then the translation.'],
    abbreviations: ['A sorted list of the abbreviations in your text.', 'Write each one in full once, like World Health Organization (WHO). Add others as ABBR: meaning.'],
    index: ['An index with the pages where each term appears, found for you.', 'Place it after your text. Write one term per line; indent for a sub-entry.'],
    facts: ['Labelled facts set as a ruled list, like document control details.', 'Write one fact per line, like Version: 1.2.'],
    notice: ['A disclaimer or confidentiality notice in small print.', 'Type the notice. The title runs into the first line.'],
    masthead: ['The name of a newsletter with its issue line.', 'Type the name, then the issue, date and the right side.'],
    headline: ['A story headline with section, standfirst, byline and dateline.', 'Type the headline and the standfirst.'],
    screenplay: ['A film script in standard screenplay layout.', 'Write as plain text: INT. PLACE - NIGHT, action, a NAME in capitals, then the lines.'],
    play: ['A stage play with names, speeches and stage directions.', 'Write Name: speech. Put directions in brackets on their own line.'],
    transcript: ['A transcript or interview with speakers and optional times.', 'Write [00:01:23] Name: what they said, one turn per line.'],
    parallel: ['Two languages side by side, paragraph by paragraph.', 'Type the original, a line with ===, then the translation.'],
  });
}

if (typeof GUIDE !== 'undefined') {
  Object.assign(GUIDE, {
    dropcap: { intro: 'Type the opening paragraph. Its first letter drops into the lines beside it.', items: [['Lines tall', 'How many lines the letter spans.'], ['Small caps', 'The first line, the first few words, or none.'], ['Colour', 'Ink or your accent colour.']], tips: ['An opening quotation mark drops with the letter.'], example: 'The storm came in from the west on a Tuesday, the way the old keepers had always said it would.' },
    chapter: { intro: 'Type the chapter title. The block starts a new page, lower down, and adds the title to the contents.', items: [['Classic', 'A centred label and title.'], ['Large number', 'A big number in your accent colour.'], ['Part page', 'A whole page for a part, with its own count.'], ['Word', 'The word before the number, or none.'], ['Number', 'A number to start from, or none.']] },
    paragraphs: { intro: 'Leave a blank line between paragraphs. Each one is numbered, and the count carries on across the document.', items: [['No indent', '1, 2, 3'], ['Two spaces', '1.1, 1.2 (or (a), (b) in legal style)'], ['Four spaces', '1.1.1 (or (i), (ii))'], ['Start at', 'Restart the count from a number.']], example: 'The review covered six sites.\n\n  Each site was visited twice.\n\nThe findings follow.' },
    interlinear: { intro: 'Write each example as lines: the words, the gloss with one item per word, then the translation. A blank line starts the next example in the same number.', items: [['[Turkish]', 'A first line in brackets names the language.'], ['house-PL', 'Capital labels print in small capitals.'], ['*Ben geldin', 'Start with * or ? to mark a judgement.']], links: [['Leipzig glossing rules', 'https://www.eva.mpg.de/lingua/resources/glossing-rules.php']], example: '[Turkish]\nEv-ler-imiz-de otur-uyor-uz.\nhouse-PL-1PL.POSS-LOC sit-PROG-1PL\nWe are sitting in our houses.' },
    index: { intro: 'List the terms. The page numbers come from the finished pages, so place the index after the text it covers.', items: [['harbour', 'Every page where harbour or harbours appears.'], ['harbour: harbor, port', 'Other words that count as the same entry.'], ['  logbook', 'Indented: a sub-entry under the line above.'], ['beacon: see lighthouse', 'A cross reference instead of pages.']], tips: ['Terms with capitals match only with the same capitals.'], example: 'harbour: harbor\nkeeper: keepers\n  logbook: logbooks\nbeacon: see harbour' },
    screenplay: { intro: 'Write the script as plain text, the way the Fountain format does.', items: [['INT. KITCHEN - NIGHT', 'A scene heading. Starts with INT. or EXT., or with a full stop.'], ['MARA', 'A name in capitals on its own line, then the dialogue below.'], ['(quietly)', 'A direction inside the dialogue.'], ['CUT TO:', 'A transition, set to the right.'], ['> THE END <', 'Centred text.'], ['===', 'A page break.']], links: [['Fountain syntax', 'https://fountain.io/syntax']] },
    play: { intro: 'Write one speech per line as Name: speech.', items: [['# Act One', 'An act heading.'], ['## Scene 1', 'A scene heading.'], ['(The lamp room.)', 'A stage direction on its own line.'], ['Mara: (quietly) Hold on.', 'Brackets inside a speech print in italics.']] },
    abbreviations: { intro: 'Abbreviations written in full once, like World Health Organization (WHO), are found and listed for you.', items: [['MW: megawatt', 'Add one the text does not spell out.'], ['Find in text', 'Turn off to list only your own lines.']] },
  });
}
