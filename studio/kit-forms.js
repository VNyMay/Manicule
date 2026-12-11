const FORMS_ICONS = {
  boxfields: 'M3 5h18v14H3zM3 10h18M3 15h18M12 5v5M8 10v5',
  officeuse: 'M3 5h18v14H3zM3 9.5h18M7 14h10M7 17h6',
  charboxes: 'M3 8h18v8H3zM7.5 8v8M12 8v8M16.5 8v8',
  tickboxes: 'M4 4.5h5v5H4zM4 14.5h5v5H4zM12.5 7h7.5M12.5 17h7.5M5.3 7l1 1 1.6-1.8',
  surveyscale: 'M3 7h18M4.5 15.5a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0M10.5 15.5a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0M16.5 15.5a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0',
  selfcheck: 'M3 6h9M3 12h9M3 18h9M15.5 4h4.5v4h-4.5zM15.5 10h4.5v4h-4.5zM15.5 16h4.5v4h-4.5z',
  truefalse: 'M3 7h8M3 17h8M14.5 4.5h5v5h-5zM14.5 14.5h5v5h-5zM15.7 7.2l1.2 1.1 1.9-2.2M15.8 15.8l2.4 2.4M18.2 15.8l-2.4 2.4',
  replyslip: 'M3 8h2.5M8 8h2.5M13 8h2.5M18 8h3M4 12h16v8H4zM7 16h10',
  filltable: 'M3 5h18v14H3zM3 9h18M3 13h18M3 17h18M9 5v14',
  signin: 'M3 4h18v16H3zM3 8h18M7 4v16M10 15c1.2-2.2 2.3 1.8 3.5-.2s2.3 1.8 3.5-.2',
  lines: 'M4 7h16M4 11h16M4 15h16M4 19h11',
  answerbox: 'M3 5h18v14H3zM6 8.5h5',
  cloze: 'M3 10h5M10.5 12h6M19 10h2M3 16h9',
  matching: 'M4 6a1 1 0 1 0 2 0 1 1 0 1 0-2 0M4 18a1 1 0 1 0 2 0 1 1 0 1 0-2 0M18 6a1 1 0 1 0 2 0 1 1 0 1 0-2 0M18 18a1 1 0 1 0 2 0 1 1 0 1 0-2 0M6.5 6.8l11 10.4M6.5 17.2l11-10.4',
  ordering: 'M3.5 4.5h5v5h-5zM3.5 14.5h5v5h-5zM12 7h8.5M12 17h8.5M5 17h2',
  markgrid: 'M3 7h18v10H3zM3 12h18M8 7v10M13 7v10M17.5 7v10',
  rubric: 'M3 4h18v16H3zM3 9h18M3 14.5h18M8 4v16M13.5 4v16',
  cards: 'M3 4h8v7H3zM13 4h8v7h-8zM3 13h8v7H3zM13 13h8v7h-8z',
  flashcards: 'M8 3h13v10H8zM5 6.5v10.5h12.5M2 10v10.5h12',
  bingo: 'M4 4h16v16H4zM4 9.3h16M4 14.7h16M9.3 4v16M14.7 4v16',
  seating: 'M8 3h8v3H8zM3.5 10h6v4h-6zM14.5 10h6v4h-6zM3.5 17h6v4h-6zM14.5 17h6v4h-6z',
  arithmetic: 'M4 7h6M7 4v6M14 7h6M4 17h6M14 15.5h6M14 18.5h6',
  crossword: 'M3 9h6v6H3zM9 9h6v6H9zM15 9h6v6h-6zM9 3h6v6H9zM9 15h6v6H9z',
  wordsearch: 'M3 3h18v18H3zM8.5 9.5h7a2.5 2.5 0 0 1 0 5h-7a2.5 2.5 0 0 1 0-5z',
  scramble: 'M3 6h4v4H3zM10 6h4v4h-4zM17 6h4v4h-4zM4 17h16M8.5 13.5 12 17l3.5-3.5',
  sudoku: 'M3 3h18v18H3zM9 3v18M15 3v18M3 9h18M3 15h18',
  maze: 'M8 3h13v18H3V8M3 3h1M8 8h8v4M12 12v5h5M8 12v6',
  cryptogram: 'M3 15h4M10 15h4M17 15h4M4 6l1 4 1-4M11 10V6h2.2a1.3 1.3 0 0 1 0 2.6H11M17 6h3l-3 4h3',
  lined: 'M4 4h16v16H4zM4 8.5h16M4 12.5h16M4 16.5h16M8 4v16',
  squared: 'M4 4h16v16H4zM4 9.3h16M4 14.7h16M9.3 4v16M14.7 4v16',
  dotgrid: 'M6 6h.01M12 6h.01M18 6h.01M6 12h.01M12 12h.01M18 12h.01M6 18h.01M12 18h.01M18 18h.01',
  graphpaper: 'M4 4h16v16H4zM12 4v16M4 12h16M8 4v16M16 4v16M4 8h16M4 16h16',
  isometric: 'M4 3v18M12 3v18M20 3v18M4 7l16 9M4 15l16-9',
  hexpaper: 'M7 3h5l2.5 4.3L12 11.6H7L4.5 7.3zM14.5 7.3h5L22 11.6l-2.5 4.3h-5L12 11.6M7 11.6h5l2.5 4.3L12 20.2H7l-2.5-4.3z',
  polar: 'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M7.5 12a4.5 4.5 0 1 0 9 0 4.5 4.5 0 1 0-9 0M3 12h18M12 3v18',
  staves: 'M3 5h18M3 7.5h18M3 10h18M3 14h18M3 16.5h18M3 19h18',
  handwriting: 'M3 6h18M3 18h18M3 12h2M7 12h2M11 12h2M15 12h2M19 12h2',
  cornell: 'M4 3h16v18H4zM4 7h16M9.5 7v9M4 16h16',
  storyboard: 'M3 4h8v6H3zM13 4h8v6h-8zM3 13h8M13 13h8M3 16h8M13 16h8',
};

const FORMS_ANSWERS = { key: 'answers', label: 'Show answers', type: 'switch' };
const FORMS_SEED = { key: 'seed', label: 'Seed', type: 'text' };
const FORMS_TITLE = { key: 'title', label: 'Title', type: 'text' };
const FORMS_HEIGHT = { key: 'height', label: 'Height', type: 'text', placeholder: 'page or 80mm' };
const FORMS_FIELDS = { key: 'fields', label: 'Fields on top', type: 'text', placeholder: 'Name, Date' };
const FORMS_SCALES = [['agree', 'Disagree to agree'], ['agree4', 'Disagree to agree, no middle'], ['frequency', 'Never to always'], ['satisfaction', 'Dissatisfied to satisfied'], ['quality', 'Poor to excellent'], ['yes-no', 'Yes or no'], ['yes-no-unsure', 'Yes, no or not sure'], ['true-false', 'True or false'], ['1-5', '1 to 5'], ['1-10', '1 to 10']];
function formsTable(columns, rows, numbered) {
  return [
    { key: 'columns', label: 'Columns', type: 'text', placeholder: columns },
    { key: 'rows', label: 'Empty rows', type: 'number', min: 1, max: 200, value: rows },
    { key: 'numbers', label: 'Number the rows', type: 'switch', value: numbered },
    { key: 'height', label: 'Row height', type: 'text', placeholder: '9mm' },
    FORMS_TITLE,
    FORMS_FIELDS,
  ];
}

function formsKind(kind, label, extra) {
  return { kind, label, iconPath: FORMS_ICONS[kind], layout: false, caption: false, ...extra };
}

function formsPaper(kind, label, words, options, template) {
  return formsKind(kind, label, { hasBody: false, words, options: [FORMS_HEIGHT, ...options, FORMS_FIELDS], template });
}

registerKit({
  group: 'Forms',
  words: 'form forms printed fill in',
  kinds: [
    formsKind('boxfields', 'Form boxes', {
      words: 'form boxes fields boxed application registration details name address official cells',
      bodyTitle: 'Rows',
      hint: 'Surname *2 | First name | Title\nAddress: 3 lines',
      options: [FORMS_TITLE, { key: 'shade', label: 'Shade', type: 'switch' }],
      template: [':::boxfields', 'title: Your details', '---', 'Surname *2 | First name *2 | Title', 'Date of birth | Phone number *2', 'Address: 2 lines', 'Signature *3 | Date', ':::'],
    }),
    formsKind('officeuse', 'Office use box', {
      words: 'office use only official staff internal shaded box',
      bodyTitle: 'Rows',
      hint: 'Received by *2 | Date | Ref',
      options: [{ key: 'title', label: 'Title', type: 'text', placeholder: 'For office use only' }, { key: 'shade', label: 'Shade', type: 'switch', value: 'yes' }],
      template: [':::officeuse', 'Received by *2 | Date | Ref no.', 'Checked by *2 | Date | Paid', ':::'],
    }),
    formsKind('charboxes', 'Letter boxes', {
      words: 'character boxes comb field date of birth postcode code digits capitals block letters',
      bodyTitle: 'Fields',
      hint: 'Date of birth: DD/MM/YYYY\nPostcode: 8',
      template: [':::charboxes', 'Date of birth: DD/MM/YYYY', 'Postcode: 8', 'Member number: 4-4-4', ':::'],
    }),
    formsKind('tickboxes', 'Tick boxes', {
      words: 'tick boxes checkboxes options choose multiple choice other please specify radio',
      bodyTitle: 'Questions',
      hint: 'Title: Mr; Mrs; Ms; Other...',
      options: [
        { key: 'layout', label: 'Choices', type: 'choice', choices: [['row', 'In a row'], ['column', 'In a list']] },
        { key: 'shape', label: 'Shape', type: 'choice', choices: [['box', 'Boxes'], ['circle', 'Circles']] },
        { key: 'columns', label: 'List columns', type: 'number', min: 1, max: 6, value: '1' },
      ],
      template: [':::tickboxes', 'Title: Mr; Mrs; Ms; Dr; Other...', 'How did you hear about us? A friend; Online; Newspaper; Other...', ':::'],
    }),
    formsKind('surveyscale', 'Survey scale', {
      words: 'survey questionnaire likert rating scale agree disagree feedback evaluation yes no',
      bodyTitle: 'Statements',
      hint: 'One statement per line.',
      options: [
        { key: 'scale', label: 'Scale', type: 'choice', choices: FORMS_SCALES },
        { key: 'mark', label: 'Marks', type: 'choice', choices: [['circle', 'Circles'], ['box', 'Boxes']] },
        { key: 'numbers', label: 'Number them', type: 'switch' },
        { key: 'title', label: 'Heading', type: 'text' },
      ],
      template: [':::surveyscale', '---', 'The sessions were well organised.', 'The trainer explained things clearly.', 'I would recommend this course.', ':::'],
    }),
    formsKind('replyslip', 'Reply slip', {
      words: 'reply slip tear off cut line scissors permission consent letter return parents trip',
      bodyTitle: 'Slip',
      hint: 'A sentence\n[ ] Yes [ ] No\nName | Class\nComments: 2 lines',
      options: [FORMS_TITLE, { key: 'cut', label: 'Cut line', type: 'switch', value: 'yes' }],
      template: [':::replyslip', 'title: Reply slip', '---', 'I give permission for my child to go on the trip.', '[ ] Yes [ ] No', "Child's name *2 | Class", 'Signature *2 | Date', ':::'],
    }),
    formsKind('signin', 'Sign-in sheet', {
      words: 'sign in sheet attendance register visitors log names signatures numbered rows',
      bodyTitle: 'Filled rows',
      hint: 'Cells split by |',
      options: formsTable('Name *3, Signature *2, Time', '20', 'yes'),
      template: [':::signin', 'fields: Event, Date', 'rows: 6', ':::'],
    }),
    formsKind('filltable', 'Fill-in table', {
      words: 'blank table empty rows fill in log record vocabulary reading log timesheet order form',
      bodyTitle: 'Filled rows',
      hint: 'Cells split by |',
      options: formsTable('Word, Meaning *3', '10', 'no'),
      template: [':::filltable', 'columns: Word, Meaning *3', 'rows: 3', '---', 'photosynthesis', 'evaporation', ':::'],
    }),
  ],
});

registerKit({
  group: 'Worksheets',
  words: 'worksheet exercise class teacher students',
  kinds: [
    formsKind('lines', 'Answer lines', {
      hasBody: false,
      words: 'answer lines ruled lines writing space spelling test dotted',
      options: [
        { key: 'count', label: 'Lines', type: 'number', min: 1, max: 120, value: '4' },
        { key: 'spacing', label: 'Spacing', type: 'text', placeholder: '8mm' },
        { key: 'style', label: 'Style', type: 'choice', choices: [['solid', 'Solid'], ['dotted', 'Dotted'], ['dashed', 'Dashed']] },
        { key: 'label', label: 'Label', type: 'text', placeholder: 'Answer:' },
        { key: 'numbers', label: 'Number them', type: 'switch' },
        { key: 'margin', label: 'Margin line', type: 'switch' },
        { key: 'page', label: 'Fill a page', type: 'switch' },
        FORMS_FIELDS,
      ],
      template: [':::lines', 'count: 4', 'label: Answer:', ':::'],
    }),
    formsKind('answerbox', 'Answer box', {
      hasBody: false,
      words: 'answer box working space frame squared grid dotted maths',
      options: [
        { key: 'height', label: 'Height', type: 'text', placeholder: '6 lines or 50mm' },
        { key: 'label', label: 'Label', type: 'text', placeholder: 'Show your working' },
        { key: 'fill', label: 'Inside', type: 'choice', choices: [['blank', 'Blank'], ['lines', 'Lines'], ['squares', 'Squares'], ['dots', 'Dots']] },
        { key: 'spacing', label: 'Spacing', type: 'text', placeholder: '5mm' },
        { key: 'marks', label: 'Marks', type: 'text' },
      ],
      template: [':::answerbox', 'height: 5', 'label: Show your working', 'fill: squares', 'marks: 4', ':::'],
    }),
    formsKind('cloze', 'Fill in the blanks', {
      words: 'fill in the blanks gaps cloze missing words word bank sentence completion',
      bodyTitle: 'Sentences',
      hint: 'Plants need [light] to grow.',
      options: [
        FORMS_TITLE,
        { key: 'bank', label: 'Word bank', type: 'switch', value: 'yes' },
        { key: 'extra', label: 'Extra words', type: 'text', placeholder: 'oxygen, roots' },
        { key: 'gaps', label: 'Gaps', type: 'choice', choices: [['equal', 'Same length'], ['fit', 'Fit each word']] },
        { key: 'numbers', label: 'Number the gaps', type: 'switch' },
        FORMS_ANSWERS,
        FORMS_SEED,
      ],
      template: [':::cloze', 'title: Fill in the gaps', '---', 'Plants make their own food by [photosynthesis].', 'They take in [carbon dioxide] through their [leaves].', ':::'],
    }),
    formsKind('matching', 'Matching', {
      words: 'matching match pairs draw lines connect two columns link',
      bodyTitle: 'Pairs',
      hint: 'Paris = France',
      options: [
        FORMS_TITLE,
        { key: 'write', label: 'Answer by', type: 'choice', choices: [['lines', 'Drawing lines'], ['letters', 'Writing letters']] },
        { key: 'extra', label: 'Extra choices', type: 'text', placeholder: 'Germany' },
        FORMS_ANSWERS,
        FORMS_SEED,
      ],
      template: [':::matching', 'title: Match each capital to its country', '---', 'Paris = France', 'Rome = Italy', 'Madrid = Spain', 'Lisbon = Portugal', ':::'],
    }),
    formsKind('truefalse', 'True or false', {
      words: 'true false statements quiz check yes no',
      bodyTitle: 'Statements',
      hint: '[T] The Sun is a star.\n[F] Bats are birds.',
      options: [
        { key: 'scale', label: 'Answers', type: 'choice', choices: [['true-false', 'True or false'], ['yes-no', 'Yes or no']] },
        { key: 'numbers', label: 'Number them', type: 'switch', value: 'yes' },
        { key: 'mark', label: 'Marks', type: 'choice', choices: [['box', 'Boxes'], ['circle', 'Circles']] },
        FORMS_ANSWERS,
      ],
      template: [':::truefalse', '---', '[T] The Sun is a star.', '[F] Bats are birds.', '[T] Water boils at 100 degrees at sea level.', ':::'],
    }),
    formsKind('ordering', 'Put in order', {
      words: 'put in order sequence ordering steps number the boxes sort events',
      bodyTitle: 'Items in the right order',
      hint: 'One item per line, in the right order.',
      options: [FORMS_TITLE, FORMS_ANSWERS, FORMS_SEED],
      template: [':::ordering', 'title: Put the steps in order', '---', 'Fill the kettle', 'Boil the water', 'Pour it over the tea bag', 'Wait three minutes', ':::'],
    }),
    formsKind('selfcheck', 'Self-assessment', {
      words: 'self assessment success criteria i can tick traffic light reflection learning goals',
      bodyTitle: 'Statements',
      hint: 'explain what a food chain shows',
      options: [
        { key: 'title', label: 'Heading', type: 'text', placeholder: 'I can...' },
        { key: 'scale', label: 'Columns', type: 'text', placeholder: 'Not yet, Nearly, Got it' },
        { key: 'mark', label: 'Marks', type: 'choice', choices: [['box', 'Boxes'], ['circle', 'Circles']] },
        { key: 'numbers', label: 'Number them', type: 'switch' },
      ],
      template: [':::selfcheck', 'title: I can...', '---', 'explain what a food chain shows', 'name a producer and a consumer', ':::'],
    }),
    formsKind('markgrid', 'Marks grid', {
      words: 'marks grid examiner total score table front cover exam paper',
      bodyTitle: 'Questions',
      hint: '1: 6\n2: 8',
      options: [
        FORMS_TITLE,
        { key: 'questions', label: 'Questions', type: 'number', min: 0, max: 40, value: '0' },
        { key: 'layout', label: 'Layout', type: 'choice', choices: [['auto', 'Auto'], ['across', 'Across'], ['down', 'Down']] },
      ],
      template: [':::markgrid', 'title: For examiner\u2019s use', '---', '1: 6', '2: 8', '3: 10', '4: 6', ':::'],
    }),
    formsKind('rubric', 'Marking rubric', {
      words: 'rubric marking criteria levels descriptors assessment grading scheme',
      bodyTitle: 'Criteria',
      hint: 'Research: Few sources; Some sources; A good range',
      options: [
        { key: 'levels', label: 'Levels', type: 'text', placeholder: 'Beginning (1), Developing (2), Secure (3)' },
        { key: 'score', label: 'Score column', type: 'switch' },
        { key: 'title', label: 'Heading', type: 'text', placeholder: 'Criteria' },
      ],
      template: [':::rubric', 'levels: Beginning (1), Developing (2), Secure (3)', 'score: yes', '---', 'Research: Few sources; Some relevant sources; A wide, well chosen range', 'Structure: Hard to follow; Some order; Clear and persuasive', ':::'],
    }),
    formsKind('cards', 'Cut-out cards', {
      words: 'cut out cards exit ticket task cards name cards place cards cut lines grid',
      bodyTitle: 'Cards',
      hint: 'One card per line. | starts a new line on the card.',
      options: [
        { key: 'columns', label: 'Across', type: 'number', min: 1, max: 5, value: '2' },
        { key: 'height', label: 'Height', type: 'text', placeholder: '55mm' },
        { key: 'lines', label: 'Lines', type: 'number', min: 0, max: 20, value: '0' },
        { key: 'repeat', label: 'Copies', type: 'number', min: 1, max: 60, value: '1' },
        { key: 'align', label: 'Text', type: 'choice', choices: [['top', 'At the top'], ['center', 'In the middle']] },
        { key: 'size', label: 'Size', type: 'choice', choices: [['normal', 'Normal'], ['large', 'Large']] },
      ],
      template: [':::cards', 'height: 45mm', 'lines: 2', 'repeat: 2', '---', 'Exit ticket | One thing I learned today:', ':::'],
    }),
    formsKind('flashcards', 'Flashcards', {
      words: 'flashcards flash cards revision study front back double sided duplex vocabulary',
      bodyTitle: 'Cards',
      hint: 'Front: back',
      options: [
        { key: 'columns', label: 'Across', type: 'number', min: 1, max: 4, value: '2' },
        { key: 'rows', label: 'Down', type: 'number', min: 1, max: 8, value: '4' },
        { key: 'backs', label: 'Backs page', type: 'switch', value: 'yes' },
      ],
      template: [':::flashcards', 'rows: 2', 'backs: no', '---', 'Photosynthesis: How plants make food from light.', 'Respiration: How cells release energy.', ':::'],
    }),
    formsKind('bingo', 'Bingo cards', {
      words: 'bingo cards game vocabulary random free space',
      bodyTitle: 'Words',
      hint: 'One word per line, or separated by commas.',
      options: [
        FORMS_TITLE,
        { key: 'size', label: 'Grid', type: 'number', min: 3, max: 6, value: '5' },
        { key: 'count', label: 'Cards', type: 'number', min: 1, max: 60, value: '4' },
        { key: 'free', label: 'Free middle', type: 'switch', value: 'yes' },
        FORMS_SEED,
      ],
      template: [':::bingo', 'title: Fruit bingo', 'size: 3', 'count: 2', '---', 'apple, banana, cherry, grape, kiwi, lemon, mango, melon, orange, peach, pear, plum', ':::'],
    }),
    formsKind('seating', 'Seating plan', {
      words: 'seating plan desks classroom chart seats room layout',
      bodyTitle: 'Names',
      hint: 'Names in order, front row first. - leaves a desk empty.',
      options: [
        { key: 'rows', label: 'Rows', type: 'number', min: 1, max: 12, value: '5' },
        { key: 'columns', label: 'Desks across', type: 'number', min: 1, max: 12, value: '6' },
        { key: 'group', label: 'Desks together', type: 'number', min: 1, max: 12, value: '2' },
        { key: 'front', label: 'Front label', type: 'text', placeholder: 'Front' },
        { key: 'numbers', label: 'Number desks', type: 'switch' },
      ],
      template: [':::seating', 'rows: 2', 'columns: 6', '---', 'Ana, Ben, Cara, Dev, Eli, Fay', 'Gus, Hana, -, Ivo', ':::'],
    }),
    formsKind('arithmetic', 'Arithmetic practice', {
      hasBody: false,
      words: 'arithmetic sums maths drill practice addition subtraction multiplication division times tables mental',
      options: [
        { key: 'ops', label: 'Operations', type: 'text', placeholder: '+ - x \u00f7' },
        { key: 'range', label: 'Numbers', type: 'text', placeholder: '1-10' },
        { key: 'count', label: 'Questions', type: 'number', min: 1, max: 200, value: '20' },
        { key: 'columns', label: 'Across', type: 'number', min: 1, max: 6, value: '4' },
        { key: 'layout', label: 'Layout', type: 'choice', choices: [['across', 'In a line'], ['stacked', 'Stacked']] },
        { key: 'missing', label: 'Missing numbers', type: 'switch' },
        { key: 'negatives', label: 'Negative answers', type: 'switch' },
        FORMS_TITLE,
        FORMS_ANSWERS,
        FORMS_SEED,
      ],
      template: [':::arithmetic', 'ops: + -', 'range: 1-20', 'count: 8', ':::'],
    }),
  ],
});

registerKit({
  group: 'Puzzles',
  words: 'puzzle puzzles game generated',
  kinds: [
    formsKind('crossword', 'Crossword', {
      words: 'crossword clues across down puzzle vocabulary',
      bodyTitle: 'Answers and clues',
      hint: 'planet: A large body that orbits a star',
      options: [FORMS_TITLE, { key: 'lengths', label: 'Letter counts', type: 'switch', value: 'yes' }, { key: 'cell', label: 'Square size (mm)', type: 'number', min: 5, max: 14, value: '8' }, FORMS_ANSWERS, FORMS_SEED],
      template: [':::crossword', '---', 'planet: A large body that orbits a star', 'comet: A ball of ice and dust with a tail', 'orbit: The path one body takes around another', 'galaxy: A huge group of stars', 'moon: Earth\u2019s natural satellite', ':::'],
    }),
    formsKind('wordsearch', 'Word search', {
      words: 'word search find words grid hidden wordsearch',
      bodyTitle: 'Words',
      hint: 'Separate words with commas, spaces or new lines.',
      options: [
        FORMS_TITLE,
        { key: 'file', label: 'Words from a file', type: 'file', accept: '.txt', choose: 'Choose file' },
        { key: 'shape', label: 'Shape', type: 'choice', choices: [['square', 'Square'], ['circle', 'Circle'], ['diamond', 'Diamond'], ['heart', 'Heart']] },
        { key: 'message', label: 'Hidden message', type: 'text' },
        { key: 'right', label: 'Across', type: 'switch', value: 'yes' },
        { key: 'down', label: 'Down', type: 'switch', value: 'yes' },
        { key: 'down-right', label: 'Diagonal down', type: 'switch', value: 'yes' },
        { key: 'up-right', label: 'Diagonal up', type: 'switch', value: 'yes' },
        { key: 'left', label: 'Backwards', type: 'switch' },
        { key: 'up', label: 'Upwards', type: 'switch' },
        { key: 'down-left', label: 'Backwards diagonal down', type: 'switch' },
        { key: 'up-left', label: 'Backwards diagonal up', type: 'switch' },
        { key: 'size', label: 'Grid size', type: 'text', placeholder: 'Fits the words' },
        { key: 'list', label: 'Word list', type: 'switch', value: 'yes' },
        FORMS_ANSWERS,
        FORMS_SEED,
      ],
      template: [':::wordsearch', '---', 'planet, comet, orbit, galaxy, meteor, moon, star', ':::'],
    }),
    formsKind('scramble', 'Word scramble', {
      words: 'word scramble anagram jumbled letters unscramble',
      bodyTitle: 'Words',
      hint: 'planet\ncomet: a hint',
      options: [FORMS_TITLE, FORMS_ANSWERS, FORMS_SEED],
      template: [':::scramble', '---', 'planet', 'galaxy', 'comet: a ball of ice that orbits the Sun', ':::'],
    }),
    formsKind('sudoku', 'Sudoku', {
      hasBody: false,
      words: 'sudoku number puzzle logic grid',
      options: [
        { key: 'level', label: 'Level', type: 'choice', choices: [['easy', 'Easy'], ['medium', 'Medium'], ['hard', 'Hard']] },
        { key: 'size', label: 'Grid', type: 'choice', choices: [['9', '9 by 9'], ['6', '6 by 6'], ['4', '4 by 4']] },
        { key: 'count', label: 'Puzzles', type: 'number', min: 1, max: 6, value: '1' },
        FORMS_ANSWERS,
        FORMS_SEED,
      ],
      template: [':::sudoku', 'level: easy', 'size: 6', 'count: 2', ':::'],
    }),
    formsKind('maze', 'Maze', {
      hasBody: false,
      words: 'maze labyrinth puzzle path children',
      options: [
        { key: 'size', label: 'Width', type: 'number', min: 4, max: 60, value: '15' },
        { key: 'rows', label: 'Height', type: 'number', min: 4, max: 80, value: '15' },
        { key: 'labels', label: 'Start and finish', type: 'switch', value: 'yes' },
        FORMS_ANSWERS,
        FORMS_SEED,
      ],
      template: [':::maze', 'size: 12', 'rows: 8', ':::'],
    }),
    formsKind('cryptogram', 'Cryptogram', {
      words: 'cryptogram code cipher secret message quote decode',
      bodyTitle: 'Message',
      hint: 'A sentence or quotation to encode.',
      options: [
        FORMS_TITLE,
        { key: 'hints', label: 'Letters given', type: 'number', min: 0, max: 20, value: '2' },
        { key: 'key', label: 'Key table', type: 'switch', value: 'yes' },
        FORMS_ANSWERS,
        FORMS_SEED,
      ],
      template: [':::cryptogram', 'key: no', '---', 'The best way to predict the future is to create it.', ':::'],
    }),
  ],
});

registerKit({
  group: 'Paper',
  words: 'paper printable sheet template',
  kinds: [
    formsPaper('lined', 'Lined paper', 'lined ruled paper notebook writing lines margin', [{ key: 'spacing', label: 'Spacing', type: 'text', placeholder: '8mm' }, { key: 'margin', label: 'Margin line', type: 'switch', value: 'yes' }], [':::lined', 'height: 50mm', ':::']),
    formsPaper('squared', 'Squared paper', 'squared paper grid squares maths 5mm 1cm', [{ key: 'size', label: 'Square', type: 'text', placeholder: '5mm' }], [':::squared', 'height: 50mm', ':::']),
    formsPaper('dotgrid', 'Dot grid', 'dot grid dotted paper bullet journal', [{ key: 'size', label: 'Spacing', type: 'text', placeholder: '5mm' }], [':::dotgrid', 'height: 50mm', ':::']),
    formsPaper('graphpaper', 'Graph paper', 'graph paper millimetre grid plotting major minor', [{ key: 'size', label: 'Small square', type: 'text', placeholder: '2mm' }, { key: 'major', label: 'Heavy lines every', type: 'text', placeholder: '10mm' }], [':::graphpaper', 'height: 50mm', ':::']),
    formsPaper('isometric', 'Isometric paper', 'isometric paper dots triangles 3d drawing', [{ key: 'size', label: 'Spacing', type: 'text', placeholder: '10mm' }, { key: 'style', label: 'Style', type: 'choice', choices: [['dots', 'Dots'], ['lines', 'Lines']] }], [':::isometric', 'height: 50mm', 'style: lines', ':::']),
    formsPaper('hexpaper', 'Hexagon paper', 'hexagon hex paper honeycomb grid', [{ key: 'size', label: 'Side', type: 'text', placeholder: '5mm' }], [':::hexpaper', 'height: 50mm', ':::']),
    formsKind('polar', 'Polar graph paper', {
      hasBody: false,
      words: 'polar graph paper circles angles degrees radial',
      options: [
        { key: 'rings', label: 'Rings', type: 'number', min: 2, max: 30, value: '10' },
        { key: 'step', label: 'Degrees between lines', type: 'number', min: 5, max: 90, value: '15' },
        { key: 'size', label: 'Size', type: 'text', placeholder: '150mm' },
        { key: 'labels', label: 'Angles', type: 'switch', value: 'yes' },
      ],
      template: [':::polar', 'size: 90mm', ':::'],
    }),
    formsPaper('staves', 'Music staves', 'music staves stave staff manuscript paper', [{ key: 'size', label: 'Staff height', type: 'text', placeholder: '8mm' }, { key: 'count', label: 'Staves', type: 'text', placeholder: 'Fills the height' }], [':::staves', 'height: 50mm', ':::']),
    formsPaper('handwriting', 'Handwriting lines', 'handwriting practice lines midline dashed letters children', [{ key: 'size', label: 'Letter height', type: 'text', placeholder: '10mm' }, { key: 'descenders', label: 'Tail line', type: 'switch', value: 'yes' }], [':::handwriting', 'height: 50mm', ':::']),
    formsKind('cornell', 'Cornell notes', {
      hasBody: false,
      words: 'cornell notes note taking page cues summary study',
      options: [
        { key: 'fields', label: 'Fields on top', type: 'text', placeholder: 'Topic *3, Date' },
        { key: 'spacing', label: 'Line spacing', type: 'text', placeholder: '8mm' },
        { key: 'summary', label: 'Summary height', type: 'text', placeholder: '55mm' },
      ],
      template: [':::cornell', ':::'],
    }),
    formsKind('storyboard', 'Storyboard', {
      words: 'storyboard frames comic film video planning panels',
      bodyTitle: 'Captions',
      hint: 'One caption per frame.',
      options: [
        { key: 'columns', label: 'Across', type: 'number', min: 1, max: 5, value: '3' },
        { key: 'rows', label: 'Down', type: 'number', min: 1, max: 12, value: '2' },
        { key: 'ratio', label: 'Frame shape', type: 'text', placeholder: '16:9' },
        { key: 'lines', label: 'Lines under', type: 'number', min: 0, max: 8, value: '2' },
        { key: 'numbers', label: 'Number frames', type: 'switch', value: 'yes' },
      ],
      template: [':::storyboard', 'rows: 1', '---', 'Opening shot', ':::'],
    }),
  ],
});

function formsRowKinds() {
  const asked = /^(.*?[:?])\s+(.+)$/;
  return {
    boxfields: listKind({ placeholder: 'Surname *2 | First name | Title', add: [{ type: 'item', label: 'Row' }], sample: { type: 'item', text: 'Email *2 | Phone' } }),
    officeuse: listKind({ placeholder: 'Received by | Date', add: [{ type: 'item', label: 'Row' }], sample: { type: 'item', text: 'Approved by | Date' } }),
    charboxes: pairKind({ left: { placeholder: 'Label', label: 'Label', grow: 3 }, right: { placeholder: 'DD/MM/YYYY or 8', label: 'Boxes', grow: 2 }, add: [{ type: 'item', label: 'Field' }], sample: { type: 'item', a: 'Initials', b: '3' } }),
    tickboxes: regexKind({
      fields: [{ key: 'q', placeholder: 'Question', label: 'Question', grow: 2, optional: true }, { key: 'opts', placeholder: 'Yes; No; Other...', label: 'Choices', grow: 3 }],
      pattern: (text) => {
        const found = text.match(asked);
        return found ? { q: found[1].replace(/:$/, ''), opts: found[2] } : { q: '', opts: text };
      },
      build: (item) => (item.q.trim() ? `${item.q.trim()}${/[?:]$/.test(item.q.trim()) ? '' : ':'} ${item.opts}` : item.opts),
      add: [{ type: 'item', label: 'Question' }],
      sample: { type: 'item', q: 'Diet', opts: 'Vegetarian; Vegan; None' },
    }),
    surveyscale: listKind({ placeholder: 'Statement', add: [{ type: 'item', label: 'Statement' }], sample: { type: 'item', text: 'The room was comfortable.' } }),
    selfcheck: listKind({ placeholder: 'I can...', add: [{ type: 'item', label: 'Statement' }], sample: { type: 'item', text: 'label the parts of a plant' } }),
    truefalse: regexKind({
      fields: [{ key: 'mark', kind: 'choice', choices: [['', '\u2013'], ['T', 'True'], ['F', 'False']], label: 'Answer', size: 'm' }, { key: 'text', placeholder: 'Statement', label: 'Statement', grow: 1 }],
      pattern: (text) => {
        const found = text.match(/^\[\s*([^\]]*?)\s*\]\s*(.*)$/);
        return found ? { mark: found[1].toUpperCase().slice(0, 1), text: found[2] } : { mark: '', text };
      },
      build: (item) => (item.mark ? `[${item.mark}] ${item.text}` : item.text),
      add: [{ type: 'item', label: 'Statement' }],
      sample: { type: 'item', mark: 'F', text: 'Spiders are insects.' },
    }),
    replyslip: listKind({ placeholder: 'A sentence, Name | Class, or [ ] Yes [ ] No', add: [{ type: 'item', label: 'Line' }], sample: { type: 'item', text: 'Emergency phone | Relationship' } }),
    signin: listKind({ placeholder: 'Cells split by |', add: [{ type: 'item', label: 'Row' }], sample: { type: 'item', text: 'Sam Lee' } }),
    filltable: listKind({ placeholder: 'Cells split by |', add: [{ type: 'item', label: 'Row' }], sample: { type: 'item', text: 'condensation' } }),
    cloze: listKind({ placeholder: 'Plants need [light] to grow.', add: [{ type: 'item', label: 'Sentence' }], sample: { type: 'item', text: 'Roots take in [water].' } }),
    matching: pairKind({ left: { placeholder: 'Left', label: 'Left', grow: 2 }, right: { placeholder: 'Its match', label: 'Match', grow: 3 }, sep: '=', join: ' = ', add: [{ type: 'item', label: 'Pair' }], sample: { type: 'item', a: 'Berlin', b: 'Germany' } }),
    ordering: listKind({ placeholder: 'Item', add: [{ type: 'item', label: 'Item' }], sample: { type: 'item', text: 'Drink the tea' } }),
    markgrid: pairKind({ left: { placeholder: '1', label: 'Question', grow: 1 }, right: { placeholder: '6', label: 'Marks', kind: 'number', grow: 1 }, add: [{ type: 'item', label: 'Question' }], sample: { type: 'item', a: '5', b: '12' } }),
    rubric: pairKind({ left: { placeholder: 'Criterion', label: 'Criterion', grow: 2 }, right: { placeholder: 'Level 1; Level 2; Level 3', label: 'Descriptions', grow: 5 }, add: [{ type: 'item', label: 'Criterion' }], sample: { type: 'item', a: 'Spelling', b: 'Many errors; Some errors; Few errors' } }),
    cards: listKind({ placeholder: 'Card text', add: [{ type: 'item', label: 'Card' }], sample: { type: 'item', text: 'Name | Class' } }),
    flashcards: pairKind({ left: { placeholder: 'Front', label: 'Front', grow: 2 }, right: { placeholder: 'Back', label: 'Back', grow: 4 }, add: [{ type: 'item', label: 'Card' }], sample: { type: 'item', a: 'Osmosis', b: 'Water moving across a membrane.' } }),
    bingo: listKind({ placeholder: 'Word', add: [{ type: 'item', label: 'Word' }], sample: { type: 'item', text: 'apricot' } }),
    seating: listKind({ placeholder: 'Name', add: [{ type: 'item', label: 'Name' }], sample: { type: 'item', text: 'Jo' } }),
    crossword: pairKind({ left: { placeholder: 'Answer', label: 'Answer', grow: 2 }, right: { placeholder: 'Clue', label: 'Clue', grow: 5 }, add: [{ type: 'item', label: 'Word' }], sample: { type: 'item', a: 'star', b: 'The Sun is one' } }),
    wordsearch: listKind({ placeholder: 'Word', add: [{ type: 'item', label: 'Word' }], sample: { type: 'item', text: 'nebula' } }),
    scramble: regexKind({
      fields: [{ key: 'word', placeholder: 'Word', label: 'Word', grow: 2 }, { key: 'hint', placeholder: 'Hint', label: 'Hint', grow: 4, optional: true }],
      pattern: (text) => {
        const at = text.indexOf(':');
        return at < 0 ? { word: text, hint: '' } : { word: text.slice(0, at).trim(), hint: text.slice(at + 1).trim() };
      },
      build: (item) => (item.hint.trim() ? `${item.word}: ${item.hint.trim()}` : item.word),
      add: [{ type: 'item', label: 'Word' }],
      sample: { type: 'item', word: 'meteor', hint: '' },
    }),
    storyboard: listKind({ placeholder: 'Caption', add: [{ type: 'item', label: 'Caption' }], sample: { type: 'item', text: 'Close up' } }),
  };
}

if (typeof ROW_KINDS !== 'undefined' && typeof pairKind === 'function') Object.assign(ROW_KINDS, formsRowKinds());

if (typeof HELP !== 'undefined') {
  Object.assign(HELP, {
    boxfields: ['Labelled boxes in rows, like an official form.', 'Write one row per line with | between boxes. *2 makes a box twice as wide.'],
    officeuse: ['A shaded box of fields for the office to fill in.', 'Write one row per line with | between boxes.'],
    charboxes: ['One box per letter or digit, for dates, codes and postcodes.', 'Write Label: 8 for eight boxes, or Label: DD/MM/YYYY.'],
    tickboxes: ['Questions with boxes to tick.', 'Write Question: choice; choice. End a choice with ... to add a line to write on.'],
    surveyscale: ['Statements rated on a scale, for surveys and feedback forms.', 'Write one statement per line and pick the scale.'],
    replyslip: ['A tear-off slip under a cut line, to return to you.', 'Write sentences, Name | Class fields, [ ] Yes [ ] No ticks and Label: 2 lines.'],
    signin: ['A numbered sign-in sheet.', 'Set the columns and how many rows to print.'],
    filltable: ['A table with empty rows to fill in by hand.', 'Set the columns. Lines in the body fill the first rows.'],
    lines: ['Ruled lines to write an answer on.', 'Set how many lines and how far apart.'],
    answerbox: ['A box to write or work in, blank, lined, squared or dotted.', 'Set the height in lines or millimetres.'],
    cloze: ['Sentences with gaps to fill, with an optional word bank.', 'Put each missing word in square brackets, like Plants need [light].'],
    matching: ['Two columns to match, with the right side shuffled.', 'Write one pair per line, like Paris = France.'],
    truefalse: ['Statements to mark true or false.', 'Write one statement per line. Start with [T] or [F] to record the answer.'],
    ordering: ['Items shuffled, with a box to number each one.', 'Write the items in the right order; they print shuffled.'],
    selfcheck: ['I can statements with columns to tick.', 'Write one statement per line.'],
    markgrid: ['A marks grid with the total, for the front of a paper.', 'Write one question per line with its marks, like 3: 6.'],
    rubric: ['A marking rubric with levels and descriptions.', 'Name the levels, then write Criterion: level 1; level 2; level 3.'],
    cards: ['Cards on a grid with dashed cut lines, like exit tickets or name cards.', 'Write one card per line. Copies repeats them.'],
    flashcards: ['Flashcards with a page of fronts and a mirrored page of backs.', 'Write Front: back. Print both pages double-sided.'],
    bingo: ['Bingo cards, each one shuffled differently.', 'List the words, then set the grid size and how many cards.'],
    seating: ['A seating plan of desks facing the front.', 'Set the rows and desks across, then write the names in order.'],
    arithmetic: ['Sums made for you, with an answer key.', 'Pick the operations, the numbers and how many questions.'],
    crossword: ['A crossword built from your words, with numbered clues.', 'Write one answer per line with its clue, like planet: A body that orbits a star.'],
    wordsearch: ['A word search with your words hidden in a grid.', 'Type or paste up to about 100 words, or pick a text file of words. Switch on the directions words may run in.'],
    scramble: ['Words with their letters jumbled.', 'Write one word per line, with an optional hint after a colon.'],
    sudoku: ['A sudoku with one solution, at the level you pick.', 'Choose the level and size. Show answers prints the solution.'],
    maze: ['A maze with one way through.', 'Set the width and height. Show answers draws the path.'],
    cryptogram: ['A message in a letter code to crack.', 'Write the message. A few letters are given as hints.'],
    lined: ['A page or panel of lined paper.', 'Leave the height as page for a full sheet.'],
    squared: ['Squared paper, 5 mm by default.', 'Set the square size and the height.'],
    dotgrid: ['Dot grid paper.', 'Set the dot spacing and the height.'],
    graphpaper: ['Graph paper with heavier lines every centimetre.', 'Set the small square and the heavy line spacing.'],
    isometric: ['Isometric dot or line paper for 3D drawing.', 'Pick dots or lines and the spacing.'],
    hexpaper: ['Hexagon paper.', 'Set the side length and the height.'],
    polar: ['Polar graph paper with rings and angle lines.', 'Set the rings and the degrees between lines.'],
    staves: ['Music manuscript paper.', 'Set the staff height; a full page fits as many as it can.'],
    handwriting: ['Handwriting lines with a dashed middle line.', 'Set the letter height.'],
    cornell: ['A Cornell notes page with cues, notes and a summary.', 'Insert it where a new page should start.'],
    storyboard: ['Frames with lines underneath, for planning a film or comic.', 'Set the frames across and down. Captions fill the first lines.'],
  });
}

if (typeof GUIDE !== 'undefined') {
  const answers = ['Show answers', 'Prints the answer key. Copy the block with the same seed to put a key at the end.'];
  const seed = ['Seed', 'Any number. The same seed always prints the same puzzle; change it for a new one.'];
  const height = ['Height', 'page fills a new page; a length like 80mm draws a panel.'];
  const fields = ['Fields on top', 'Writing lines above, like Name, Date.'];
  Object.assign(GUIDE, {
    boxfields: { intro: 'Write one row of boxes per line, with | between boxes.', items: [['Surname *2 | Title', 'A box twice as wide as the next.'], ['Address: 3 lines', 'A taller box.'], ['Title', 'A heading band on top.'], ['Shade', 'Grey background.']], example: 'Surname *2 | First name *2 | Title\nAddress: 3 lines\nSignature *3 | Date' },
    officeuse: { intro: 'The same boxes as Form boxes, shaded, with For office use only on top.', items: [['Received by *2 | Date', 'One row of boxes.']], example: 'Received by *2 | Date | Ref no.' },
    charboxes: { intro: 'Write one field per line: the label, a colon, then the boxes.', items: [['Postcode: 8', 'Eight empty boxes.'], ['Date of birth: DD/MM/YYYY', 'Faint letters in each box, with the slashes printed.'], ['Number: 4-4-4', 'Groups of boxes split by a dash.']], example: 'Date of birth: DD/MM/YYYY\nPostcode: 8' },
    tickboxes: { intro: 'Write one question per line: the question, a colon or question mark, then the choices split by ;', items: [['Title: Mr; Mrs; Ms', 'Three boxes in a row.'], ['Other...', 'A choice with a line to write on.'], ['I agree to the terms', 'A single box with no question.'], ['Choices', 'In a row, or in a list with columns.']], example: 'Title: Mr; Mrs; Ms; Other...\nHow did you hear about us? A friend; Online; Other...' },
    surveyscale: { intro: 'Write one statement per line. Each gets a row of circles under the scale.', items: [['Scale', 'Disagree to agree, never to always, yes or no, 1 to 5, and more.'], ['scale: Never, Sometimes, Often', 'Your own words, in More options.'], ['Number them', 'Numbers each statement.']], example: 'The sessions were well organised.\nI would recommend this course.' },
    replyslip: { intro: 'Write the slip line by line. A dashed cut line with scissors goes above it.', items: [['I give permission for...', 'A sentence.'], ['[ ] Yes [ ] No', 'Boxes to tick.'], ['Name *2 | Class', 'Lines to write on, side by side.'], ['Comments: 2 lines', 'A label with ruled lines.']], example: 'I give permission for my child to go on the trip.\n[ ] Yes [ ] No\nName *2 | Class\nSignature *2 | Date' },
    signin: { intro: 'A numbered table with empty rows to sign. Change the columns or the rows in the panel.', items: [['Columns', 'Split by commas. *2 makes a column twice as wide.'], ['Empty rows', 'How many rows to print.'], fields], example: '' },
    filltable: { intro: 'Name the columns, then set how many empty rows to print. Lines in the body fill the first rows, with | between cells.', items: [['Columns', 'Like Word, Meaning *3.'], ['photosynthesis', 'Fills the first cell of a row.'], ['Number the rows', 'Adds a number column.'], ['Row height', 'Like 9mm.']], example: 'photosynthesis\nevaporation' },
    lines: { intro: 'Ruled lines with nothing else.', items: [['Lines', 'How many.'], ['Spacing', 'The gap, like 8mm.'], ['Label', 'Words at the start of the first line, like Answer:'], ['Fill a page', 'Starts a new page and fills it.']] },
    answerbox: { intro: 'A framed space to answer in.', items: [['Height', '6 means six lines high; 50mm is exact.'], ['Inside', 'Blank, lines, squares or dots.'], ['Marks', 'Printed under the box, like [4].']] },
    cloze: { intro: 'Write sentences and put each missing word in square brackets.', items: [['Plants need [light].', 'One gap.'], ['Word bank', 'The missing words in a box, shuffled.'], ['Extra words', 'Wrong words to add to the bank.'], ['Gaps', 'All the same length, so the gap does not give the word away.'], answers, seed], example: 'Plants make their own food by [photosynthesis].' },
    matching: { intro: 'Write one pair per line with = between them. The right side prints shuffled and lettered.', items: [['Paris = France', 'One pair.'], ['Answer by', 'Drawing lines between dots, or writing letters in boxes.'], ['Extra choices', 'Wrong answers to add on the right.'], answers, seed], example: 'Paris = France\nRome = Italy' },
    truefalse: { intro: 'Write one statement per line. [T] or [F] at the start records the answer.', items: [['[T] The Sun is a star.', 'True.'], ['[F] Bats are birds.', 'False.'], answers], example: '[T] The Sun is a star.\n[F] Bats are birds.' },
    ordering: { intro: 'Write the items in the right order. They print shuffled with a box to number each one.', items: [answers, seed], example: 'Fill the kettle\nBoil the water\nPour' },
    selfcheck: { intro: 'Write one statement per line. Each gets a box under every column.', items: [['Heading', 'Over the statements, like I can...'], ['Columns', 'Like Not yet, Nearly, Got it.']], example: 'explain what a food chain shows' },
    markgrid: { intro: 'Write one question per line with its marks. The total is added for you.', items: [['3: 6', 'Question 3 is out of 6.'], ['Questions', 'Without lines, numbers 1 to this with no marks.'], ['Layout', 'Across for a few questions, down for many.']], example: '1: 6\n2: 8\n3: 10' },
    rubric: { intro: 'Name the levels, then write one criterion per line with its descriptions split by ;', items: [['Levels', 'Like Beginning (1), Developing (2), Secure (3).'], ['Research: few; some; many', 'One description per level.'], ['Score column', 'An empty column to write the score.']], example: 'Research: Few sources; Some relevant sources; A wide range' },
    cards: { intro: 'Write one card per line. | starts a new line on the card.', items: [['Across', 'Cards in each row.'], ['Height', 'Each card, like 55mm.'], ['Lines', 'Ruled lines at the bottom of each card.'], ['Copies', 'Repeats every card, for exit tickets.']], example: 'Exit ticket | One thing I learned today:' },
    flashcards: { intro: 'Write Front: back. A page of fronts is followed by a page of backs, mirrored so they line up when printed on both sides.', items: [['Across  /  Down', 'Cards on each page.'], ['Backs page', 'Off prints the fronts only.']], tips: ['Print double-sided, flipping on the long edge.'], example: 'Osmosis: Water moving across a membrane.' },
    bingo: { intro: 'List the words. Each card takes a different shuffle.', items: [['Grid', '3 to 6 squares across.'], ['Cards', 'How many to print.'], ['Free middle', 'On odd grids only.'], seed], example: 'apple, banana, cherry, grape' },
    seating: { intro: 'Write the names in seat order, front row first, left to right. A - leaves a desk empty.', items: [['Rows  /  Desks across', 'The room.'], ['Desks together', 'Pairs or groups with an aisle between.'], ['Front label', 'The box at the front; no removes it.']], example: 'Ana, Ben, Cara, Dev' },
    arithmetic: { intro: 'Sums are made for you from the numbers you choose.', items: [['Operations', '+ - x \u00f7, any mix.'], ['Numbers', 'Like 1-12. Division always comes out whole.'], ['Stacked', 'Written in columns.'], ['Missing numbers', 'Leaves a gap anywhere in the sum.'], answers, seed] },
    crossword: { intro: 'Write one answer per line, a colon, then its clue. The grid is built for you.', items: [['planet: A body that orbits a star', 'One answer.'], ['ice cream: A cold dessert', 'Spaces are dropped from the grid; the clue shows (3,5).'], ['Letter counts', 'Shows the length after each clue.'], answers, seed], tips: ['Words that cannot cross any other are reported.'], example: 'planet: A large body that orbits a star\ncomet: A ball of ice and dust' },
    wordsearch: {
      intro: 'Type or paste the words. Commas, spaces and new lines all separate them, so a list copied from anywhere works.',
      items: [
        ['ice cream', 'A phrase stays together on its own line or between commas. Its space is dropped in the grid.'],
        ['Words from a file', 'Pick a .txt file that holds the words, split the same way. They are added to any words typed here.'],
        ['Across, Down, Diagonal', 'Each switch lets words run that way, starting from their first letter. Backwards and Upwards read right to left and bottom to top. The small compass on the page shows the solver which ways are in play.'],
        ['Shape', 'The grid can be a square, a circle, a diamond or a heart.'],
        ['Hidden message', 'The letters left over after every word is found spell it out, read row by row.'],
        ['Grid size', 'Left empty, it fits the words. The largest grid is 40 by 40, enough for about 100 words.'],
        ['Word list', 'Prints the words under the grid.'],
        answers,
        seed,
      ],
      tips: ['More directions fit more words into a smaller grid.'],
      example: 'planet, comet, orbit',
    },
    scramble: { intro: 'Write one word per line. A hint can follow a colon.', items: [['comet: orbits the Sun', 'A word with a hint.'], answers, seed], example: 'planet\ncomet: orbits the Sun' },
    sudoku: { intro: 'A new sudoku with exactly one solution.', items: [['Level', 'Easy gives more numbers.'], ['Grid', '9 by 9, 6 by 6 or 4 by 4.'], ['Puzzles', 'Up to six, two across.'], answers, seed] },
    maze: { intro: 'A maze with exactly one path from start to finish.', items: [['Width  /  Height', 'In squares.'], answers, seed] },
    cryptogram: { intro: 'Write the message. Every letter is swapped for another, the same way each time.', items: [['Letters given', 'How many letters are filled in to start.'], ['Key table', 'A row of A to Z to fill in.'], answers, seed], example: 'The best way to predict the future is to create it.' },
    lined: { intro: 'Lined paper.', items: [height, ['Spacing', 'Like 8mm.'], ['Margin line', 'A red line down the left.'], fields] },
    squared: { intro: 'Squared paper, exact to the millimetre when printed at 100%.', items: [height, ['Square', 'Like 5mm or 1cm.'], fields] },
    dotgrid: { intro: 'Dot grid paper.', items: [height, ['Spacing', 'Like 5mm.'], fields] },
    graphpaper: { intro: 'Graph paper with fine squares and heavier lines.', items: [height, ['Small square', 'Like 1mm or 2mm.'], ['Heavy lines every', 'Like 10mm.'], fields] },
    isometric: { intro: 'Isometric paper for drawing shapes in 3D.', items: [height, ['Style', 'Dots or lines.'], ['Spacing', 'Like 10mm.'], fields] },
    hexpaper: { intro: 'Hexagon paper.', items: [height, ['Side', 'Like 5mm.'], fields] },
    polar: { intro: 'Polar graph paper.', items: [['Rings', 'Circles out from the centre.'], ['Degrees between lines', 'Like 15.'], ['Angles', 'Prints 0\u00b0 to 330\u00b0 around the edge.']] },
    staves: { intro: 'Music manuscript paper.', items: [height, ['Staff height', 'From the bottom line to the top, like 8mm.'], ['Staves', 'A set number instead of filling the height.'], fields] },
    handwriting: { intro: 'Handwriting practice lines: a top line, a dashed middle, a baseline in your accent colour and a tail line.', items: [height, ['Letter height', 'From the baseline to the top line.'], ['Tail line', 'The line below for g, j, p and y.'], fields] },
    cornell: { intro: 'A full Cornell notes page: cues on the left, ruled notes on the right and a summary at the bottom.', items: [['Fields on top', 'Like Topic *3, Date; no removes them.'], ['Summary height', 'Like 55mm.']] },
    storyboard: { intro: 'Frames with lines under each one. Captions fill the first lines in order.', items: [['Across  /  Down', 'How many frames.'], ['Frame shape', 'Like 16:9, 4:3 or 1:1.'], ['Lines under', 'Lines to write on.']], example: 'Opening shot\nClose up' },
  });
}
