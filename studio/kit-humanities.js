const HM_ICONS = {
  extract: 'M6 4h12v16H6zM9 8h6M9 12h6M9 16h3',
  sourceanalysis: 'M4 5h16v14H4zM4 10h16M4 15h16M9 5v14',
  causechain: 'M3 7h5v4H3zM3 14h5v4H3zM10 10h4v4h-4zM16 6h5v4h-5zM16 14h5v4h-5zM8 9l2 2M8 16l2-2M14 11l2-2M14 13l2 2',
  timescale: 'M3 17h18M6 17v3M12 17v3M18 17v3M4 6h8v3H4zM10 11h10v3H10z',
  keypeople: 'M8 8a3 3 0 1 0 0-.01M3 19c0-3 2.2-5 5-5s5 2 5 5M15 9h6M15 13h6M15 17h4',
  historiography: 'M4 5h16v14H4zM4 9h16M10 9v10M15 9v10',
  perspectives: 'M8 9a2.5 2.5 0 1 0 0-.01M16 9a2.5 2.5 0 1 0 0-.01M3 18c0-2.5 2-4 5-4s5 1.5 5 4M11 18c0-2.5 2-4 5-4s5 1.5 5 4',
  climate: 'M4 20h16M6 20v-5M10 20v-8M14 20v-6M18 20v-9M5 9l4-3 4 2 6-4',
  transect: 'M3 18l5-7 4 3 4-6 5 4M3 21h18',
  longprofile: 'M3 5c3 0 4 6 8 9s6 3 10 4M3 21h18',
  windrose: 'M12 3l2 7 7 2-7 2-2 7-2-7-7-2 7-2z',
  kite: 'M3 6h18M3 12h18M3 18h18M5 6l4-2 4 2-4 2zM9 12l5-3 5 3-5 3z',
  ternary: 'M12 4l9 16H3zM7.5 12h9M10 16l4-8',
  hydrograph: 'M4 20h16M4 4v16M6 6v3M9 6v5M12 6v2M5 18c3 0 5-9 8-9s4 6 7 7',
  dtm: 'M3 20h18M4 6c4 0 5 1 7 6s4 6 9 6M4 8c2 0 3 5 6 7s6 2 10 2',
  spearman: 'M4 5h16v14H4zM4 10h16M10 5v14M15 5v14M6 17l2-4',
  conjugation: 'M4 5h16v14H4zM12 5v14M4 10h16M4 15h16M15 8h3M15 13h3',
  declension: 'M4 5h16v14H4zM9 5v14M4 9h16M4 13h16M4 17h16',
  motifs: 'M4 5h16v14H4zM4 10h16M9 5v14M12.5 13.5h.01M16.5 13.5h.01M12.5 16.5h.01',
  quotebank: 'M5 6h4v4H7l-2 3zM12 8h8M12 12h8M5 16h15',
  closereading: 'M4 6h.01M4 12h.01M4 18h.01M8 6h8M8 12h8M8 18h8M19 5v14',
  scansion: 'M5 10l2 3 2-3M13 9l2-2M17 10l2 3 2-3M4 17h17',
  ipa: 'M8 5l-4 14M16 5l4 14M10 12c0-2 1-3 2-3s2 1 2 3-1 3-2 3',
  translation: 'M4 5h7M7.5 5v2M5 11c2-1 4-3 5-6M6 7c1 2 3 4 5 5M13 19l3.5-8 3.5 8M14.5 16h4',
  chords: 'M6 4v16M10 4v16M14 4v16M18 4v16M6 8h12M6 12h12M6 16h12M10 10h.01M14 14h.01',
  chordsheet: 'M4 7h3M10 7h3M4 11h16M4 17h3M12 17h3M4 21h16',
  musicscale: 'M3 6h18M3 10h18M3 14h18M3 18h18M7 17a1.5 1.5 0 1 0 0-.01M12 13a1.5 1.5 0 1 0 0-.01M17 9a1.5 1.5 0 1 0 0-.01',
  piano: 'M3 5h18v14H3zM7.5 5v14M12 5v14M16.5 5v14M6 5v8M10.5 5v8M15 5v8',
  fifths: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10ZM12 3v4M21 12h-4M12 21v-4M3 12h4',
  setlist: 'M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01',
  artlabel: 'M4 4h16v10H4zM7 11l3-3 3 3 2-2 2 2M5 17h8M5 20h5',
  visualanalysis: 'M2 12s4-6 10-6 10 6 10 6-4 6-10 6S2 12 2 12zM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z',
  premises: 'M5 6h.01M5 11h.01M9 6h10M9 11h10M5 15h14M5 19h1M9 19h10',
};

const HM_ICON = (kind) => HM_ICONS[kind];

registerKit({
  group: 'History',
  kinds: [
    {
      kind: 'extract',
      label: 'Source extract',
      iconPath: HM_ICON('extract'),
      caption: false,
      layout: false,
      bodyTitle: 'Text of the source',
      mono: false,
      words: 'primary source document quotation provenance excerpt',
      hint: 'From Stettin in the Baltic to Trieste in the Adriatic...',
      options: [
        { key: 'label', label: 'Label', type: 'text', placeholder: 'Source A' },
        { key: 'from', label: 'From', type: 'text', placeholder: 'A speech by Winston Churchill' },
        { key: 'date', label: 'Date', type: 'text', placeholder: '5 March 1946' },
      ],
      template: [':::extract', 'label: Source A', 'from: From a speech by Winston Churchill at Fulton, Missouri', 'date: 5 March 1946', '---', 'From Stettin in the Baltic to Trieste in the Adriatic, an iron curtain has descended across the Continent.', ':::'],
    },
    {
      kind: 'sourceanalysis',
      label: 'Source analysis',
      iconPath: HM_ICON('sourceanalysis'),
      bodyTitle: 'Sources',
      words: 'origin purpose value limitation provenance evaluate opvl',
      hint: '# Source A: Speech by Churchill, 1946\nOrigin: ...\nPurpose: ...\nValue: ...\nLimitation: ...',
      layout: false,
      template: [':::sourceanalysis', 'caption: Analysis of Source A.', '---', '# Source A: Speech by Winston Churchill, Fulton, 1946', 'Origin: A public speech by the former British Prime Minister, given in the United States.', 'Purpose: To warn an American audience about Soviet expansion.', 'Value: Shows how a leading Western politician saw Europe a year after the war.', 'Limitation: Churchill wanted to persuade, so the speech may exaggerate the threat.', ':::'],
    },
    {
      kind: 'causechain',
      label: 'Causes and consequences of an event',
      iconPath: HM_ICON('causechain'),
      bodyTitle: 'Causes and consequences',
      words: 'cause effect consequence event long-term short-term trigger why',
      hint: 'Long-term causes: debt; taxes\nShort-term causes: bad harvests\nTrigger: storming of the Bastille\nConsequences: end of the monarchy',
      options: [{ key: 'event', label: 'Event', type: 'text', placeholder: 'The French Revolution (1789)' }],
      template: [':::causechain', 'caption: Causes and consequences of the French Revolution.', 'event: The French Revolution (1789)', '---', 'Long-term causes: Royal debt from foreign wars; Unfair taxation of the Third Estate', 'Short-term causes: Bad harvests and high bread prices', 'Trigger: Storming of the Bastille, 14 July 1789', 'Short-term consequences: End of feudal privileges', 'Long-term consequences: Spread of nationalism across Europe', ':::'],
    },
    {
      kind: 'timescale',
      label: 'Timeline to scale',
      iconPath: HM_ICON('timescale'),
      bodyTitle: 'Periods and events',
      words: 'timeline period era reign dynasty chronology dates scale',
      hint: '1485-1603: Tudors\n1588: Spanish Armada\n# Wars',
      options: [
        { key: 'from', label: 'From year', type: 'text', placeholder: '1480' },
        { key: 'to', label: 'To year', type: 'text', placeholder: '1630' },
      ],
      template: [':::timescale', 'caption: The Tudor monarchs.', '---', '1485-1509: Henry VII', '1509-1547: Henry VIII', '1547-1553: Edward VI', '1553-1558: Mary I', '1558-1603: Elizabeth I', '1534: Act of Supremacy', '1588: Spanish Armada', ':::'],
    },
    {
      kind: 'keypeople',
      label: 'Key people',
      iconPath: HM_ICON('keypeople'),
      caption: false,
      layout: false,
      bodyTitle: 'People',
      words: 'key figures people biography who dates characters cast',
      hint: 'Emmeline Pankhurst (1858-1928): founded the WSPU',
      options: [{ key: 'title', label: 'Title', type: 'text', placeholder: 'Key people' }],
      template: [':::keypeople', 'title: Key people', '---', 'Emmeline Pankhurst (1858-1928): Founded the Women’s Social and Political Union in 1903.', 'Millicent Fawcett (1847-1929): Led the constitutional suffragists.', 'David Lloyd George (1863-1945): Prime Minister when some women won the vote in 1918.', ':::'],
    },
    {
      kind: 'historiography',
      label: 'Historiography',
      iconPath: HM_ICON('historiography'),
      bodyTitle: 'Historians',
      words: 'historians interpretations debate schools of thought argument evidence',
      hint: '# Orthodox\nArthur Schlesinger (1967): argument | evidence',
      layout: false,
      template: [':::historiography', 'caption: Historians on the origins of the Cold War.', '---', '# Orthodox', 'Arthur Schlesinger (1967): Soviet expansion caused the Cold War | Soviet control of Eastern Europe after 1945', '# Revisionist', 'William Appleman Williams (1959): American economic expansion caused it | The Marshall Plan', '# Post-revisionist', 'John Lewis Gaddis (1972): Both sides misread each other | Archives opened after 1991', ':::'],
    },
    {
      kind: 'perspectives',
      label: 'Perspectives',
      iconPath: HM_ICON('perspectives'),
      bodyTitle: 'Perspectives',
      words: 'viewpoints stakeholders opinions groups views reasons definitions',
      hint: 'Residents: against the road | noise and lost green space',
      layout: false,
      template: [':::perspectives', 'caption: Views on a new bypass.', '---', 'Residents: Against, the road cuts through the common | Noise, loss of green space', 'Shop owners: For, more passing trade | Easier deliveries', 'Council: For, with conditions | Less traffic in the old town', ':::'],
    },
  ],
});

registerKit({
  group: 'Geography',
  kinds: [
    {
      kind: 'climate',
      label: 'Climate graph',
      iconPath: HM_ICON('climate'),
      bodyTitle: 'Months',
      words: 'climate graph rainfall temperature precipitation weather months',
      hint: 'Jan: 5.2, 55\nFeb: 5.3, 41',
      options: [
        { key: 'units', label: 'Units', type: 'choice', choices: [['', '°C and mm'], ['imperial', '°F and in']] },
        { key: 'totals', label: 'Totals', type: 'switch', value: 'yes' },
      ],
      template: [':::climate', 'caption: Climate graph.', '---', 'Jan: 5.2, 55', 'Feb: 5.3, 41', 'Mar: 7.6, 42', 'Apr: 9.9, 44', 'May: 13.3, 49', 'Jun: 16.5, 45', 'Jul: 18.7, 45', 'Aug: 18.5, 50', 'Sep: 15.7, 49', 'Oct: 12.0, 69', 'Nov: 8.0, 59', 'Dec: 5.5, 55', ':::'],
    },
    {
      kind: 'transect',
      label: 'Cross-section',
      iconPath: HM_ICON('transect'),
      bodyTitle: 'Distance and height',
      words: 'cross section transect profile relief contour terrain topography',
      hint: '0: 120\n400: 160 | Hill fort',
      options: [
        { key: 'x', label: 'Across', type: 'text', placeholder: 'Distance (m)' },
        { key: 'y', label: 'Up', type: 'text', placeholder: 'Height (m)' },
        { key: 'smooth', label: 'Smooth line', type: 'switch', value: 'yes' },
      ],
      template: [':::transect', 'caption: Cross-section from A to B.', '---', '0: 120', '200: 135', '400: 160 | Hill fort', '600: 140', '800: 95', '1000: 60 | River', '1200: 70', '1400: 110 | Village', '1600: 118', ':::'],
    },
    {
      kind: 'longprofile',
      label: 'River long profile',
      iconPath: HM_ICON('longprofile'),
      bodyTitle: 'Distance and height',
      words: 'river long profile source mouth gradient',
      hint: '0: 610 | Source\n70: 5 | Mouth',
      options: [
        { key: 'x', label: 'Across', type: 'text', placeholder: 'Distance from source (km)' },
        { key: 'y', label: 'Up', type: 'text', placeholder: 'Height above sea level (m)' },
      ],
      template: [':::longprofile', 'caption: Long profile of a river.', '---', '0: 610 | Source', '5: 420 | Waterfall', '10: 300', '20: 180', '35: 95', '50: 40', '70: 5 | Mouth', ':::'],
    },
    {
      kind: 'windrose',
      label: 'Wind rose',
      iconPath: HM_ICON('windrose'),
      bodyTitle: 'Directions',
      words: 'wind rose direction speed compass weather',
      hint: 'N: 3, 2, 1\nSW: 10, 9, 6',
      options: [
        { key: 'calm', label: 'Calm', type: 'text', placeholder: '4' },
        { key: 'bands', label: 'Speed bands', type: 'text', placeholder: '1-10 km/h, 11-20 km/h, over 20 km/h' },
      ],
      template: [':::windrose', 'caption: Wind direction over one month.', 'calm: 4', 'bands: 1-10 km/h, 11-20 km/h, over 20 km/h', '---', 'N: 3, 2, 1', 'NE: 2, 2, 0', 'E: 4, 3, 1', 'SE: 5, 4, 2', 'S: 6, 5, 3', 'SW: 10, 9, 6', 'W: 8, 7, 4', 'NW: 4, 3, 2', ':::'],
    },
    {
      kind: 'kite',
      label: 'Kite diagram',
      iconPath: HM_ICON('kite'),
      bodyTitle: 'Species and cover',
      words: 'kite diagram vegetation transect species cover ecology sand dune',
      hint: 'Marram grass: 0, 20, 60, 70, 30',
      options: [
        { key: 'at', label: 'Sample points', type: 'text', placeholder: '0, 10, 20, 30' },
        { key: 'x', label: 'Across', type: 'text', placeholder: 'Distance along transect (m)' },
      ],
      template: [':::kite', 'caption: Plant cover along a sand dune transect.', 'at: 0, 10, 20, 30, 40, 50, 60', '---', 'Sea couch grass: 30, 50, 20, 5, 0, 0, 0', 'Marram grass: 0, 20, 60, 70, 30, 10, 0', 'Heather: 0, 0, 0, 10, 40, 60, 50', 'Moss: 0, 0, 5, 20, 30, 40, 60', ':::'],
    },
    {
      kind: 'ternary',
      label: 'Triangular graph',
      iconPath: HM_ICON('ternary'),
      bodyTitle: 'Points',
      words: 'ternary triangular graph soil texture sand silt clay employment sectors',
      hint: 'Sample 1: 20, 60, 20',
      options: [
        { key: 'a', label: 'Top corner', type: 'text', placeholder: 'Clay' },
        { key: 'b', label: 'Left corner', type: 'text', placeholder: 'Sand' },
        { key: 'c', label: 'Right corner', type: 'text', placeholder: 'Silt' },
      ],
      template: [':::ternary', 'caption: Soil samples.', 'a: Clay', 'b: Sand', 'c: Silt', '---', 'Sample 1: 20, 60, 20', 'Sample 2: 45, 25, 30', 'Sample 3: 10, 30, 60', ':::'],
    },
    {
      kind: 'hydrograph',
      label: 'Storm hydrograph',
      iconPath: HM_ICON('hydrograph'),
      bodyTitle: 'Time, rainfall, discharge',
      words: 'hydrograph storm river discharge rainfall lag time flood',
      hint: '0: 0, 4\n6: 14, 5\n18: 0, 23',
      options: [
        { key: 'time', label: 'Time axis', type: 'text', placeholder: 'Time from start of storm (hours)' },
        { key: 'labels', label: 'Peaks and lag time', type: 'switch', value: 'yes' },
      ],
      template: [':::hydrograph', 'caption: Storm hydrograph.', '---', '0: 0, 4', '3: 6, 4', '6: 14, 5', '9: 9, 7', '12: 3, 12', '15: 0, 19', '18: 0, 23', '21: 0, 20', '24: 0, 15', '30: 0, 10', '36: 0, 7', '48: 0, 4.5', ':::'],
    },
    {
      kind: 'dtm',
      label: 'Demographic transition',
      iconPath: HM_ICON('dtm'),
      bodyTitle: 'Places and stages',
      words: 'demographic transition model dtm birth rate death rate population stages',
      hint: 'Niger: 2\nJapan: 5',
      options: [
        { key: 'mark', label: 'Shade stage', type: 'number', value: '0', min: 0, max: 5 },
        { key: 'stages', label: 'Stages', type: 'choice', choices: [['', '5'], ['4', '4']] },
      ],
      template: [':::dtm', 'caption: The demographic transition model.', '---', 'Niger: 2', 'India: 3', 'United Kingdom: 4', 'Japan: 5', ':::'],
    },
    {
      kind: 'spearman',
      label: 'Spearman’s rank',
      iconPath: HM_ICON('spearman'),
      bodyTitle: 'Sites and values',
      words: 'spearman rank correlation coefficient statistics fieldwork',
      hint: 'Site 1: 50, 820',
      layout: false,
      options: [
        { key: 'x', label: 'First value', type: 'text', placeholder: 'Distance (m)' },
        { key: 'y', label: 'Second value', type: 'text', placeholder: 'Land value' },
      ],
      template: [':::spearman', 'caption: Distance from the centre and land value.', 'x: Distance (m)', 'y: Land value', '---', 'Site 1: 50, 820', 'Site 2: 150, 640', 'Site 3: 300, 660', 'Site 4: 450, 410', 'Site 5: 600, 380', 'Site 6: 800, 300', ':::'],
    },
  ],
});

registerKit({
  group: 'Languages',
  kinds: [
    {
      kind: 'conjugation',
      label: 'Verb table',
      iconPath: HM_ICON('conjugation'),
      bodyTitle: 'Forms',
      words: 'conjugation verb tense grammar endings french spanish german',
      hint: '# Present\nje parle\ntu parles',
      layout: false,
      options: [
        { key: 'verb', label: 'Verb', type: 'text', placeholder: 'parler (to speak)' },
        { key: 'endings', label: 'Mark endings', type: 'switch', value: 'yes' },
      ],
      template: [':::conjugation', 'caption: The verb parler.', 'verb: parler', '---', '# Present', 'je parle', 'tu parles', 'il/elle parle', 'nous parlons', 'vous parlez', 'ils/elles parlent', '# Imperfect', 'je parlais', 'tu parlais', 'il/elle parlait', 'nous parlions', 'vous parliez', 'ils/elles parlaient', ':::'],
    },
    {
      kind: 'declension',
      label: 'Declension table',
      iconPath: HM_ICON('declension'),
      bodyTitle: 'Cases',
      words: 'declension cases nouns adjectives grammar german latin russian',
      hint: 'Nominative: der Mann | die Männer',
      layout: false,
      options: [{ key: 'columns', label: 'Columns', type: 'text', placeholder: 'Singular, Plural' }],
      template: [':::declension', 'caption: der Mann (the man).', 'columns: Singular, Plural', '---', 'Nominative: der Mann | die Männer', 'Accusative: den Mann | die Männer', 'Dative: dem Mann | den Männern', 'Genitive: des Mannes | der Männer', ':::'],
    },
    {
      kind: 'ipa',
      label: 'Pronunciation',
      iconPath: HM_ICON('ipa'),
      bodyTitle: 'Words',
      words: 'ipa phonetic transcription pronunciation phonemes linguistics x-sampa',
      hint: 'thought: θɔːt | idea',
      layout: false,
      options: [
        { key: 'brackets', label: 'Brackets', type: 'choice', choices: [['', '/ /'], ['square', '[ ]'], ['none', 'None']] },
        { key: 'input', label: 'Typed as', type: 'choice', choices: [['', 'IPA'], ['xsampa', 'X-SAMPA']] },
      ],
      template: [':::ipa', 'caption: Vowel sounds.', '---', 'thought: θɔːt | idea', 'cat: kæt | small animal', 'ship: ʃɪp | boat', 'sheep: ʃiːp | farm animal', ':::'],
    },
    {
      kind: 'translation',
      label: 'Literal and idiomatic translation',
      iconPath: HM_ICON('translation'),
      bodyTitle: 'Phrases',
      words: 'translation literal idiomatic meaning idiom phrase',
      hint: 'Il pleut des cordes | It rains ropes | It is pouring',
      layout: false,
      template: [':::translation', 'caption: French idioms.', '---', 'Il pleut des cordes | It is raining ropes | It is pouring', 'Avoir le cafard | To have the cockroach | To feel low', 'Poser un lapin | To put down a rabbit | To stand someone up', ':::'],
    },
  ],
});

registerKit({
  group: 'Literature',
  kinds: [
    {
      kind: 'closereading',
      label: 'Annotated passage',
      iconPath: HM_ICON('closereading'),
      caption: false,
      layout: false,
      bodyTitle: 'Passage, notes after ||',
      mono: false,
      rows: 12,
      words: 'close reading annotation passage poem line numbers margin notes commentary',
      hint: 'Shall I compare thee to a summer’s day? || question to the beloved',
      options: [
        { key: 'numbers', label: 'Number every', type: 'number', value: '5', min: 0, max: 20 },
        { key: 'by', label: 'Author', type: 'text', placeholder: 'William Shakespeare' },
      ],
      template: [':::closereading', 'numbers: 2', 'by: William Shakespeare, Sonnet 18', '---', 'Shall I compare thee to a summer’s day? || rhetorical question', 'Thou art more lovely and more temperate: || turn to praise', 'Rough winds do shake the darling buds of May, || nature is unstable', 'And summer’s lease hath all too short a date; || legal metaphor', ':::'],
    },
    {
      kind: 'scansion',
      label: 'Scansion',
      iconPath: HM_ICON('scansion'),
      caption: false,
      layout: false,
      bodyTitle: 'Lines, syllables split with -',
      mono: false,
      words: 'scansion metre meter stress iambic pentameter feet syllables rhyme poetry',
      hint: 'Shall I com-pare thee to a sum-mer’s day?',
      options: [
        { key: 'meter', label: 'Metre', type: 'choice', choices: [['', 'Iambic'], ['trochaic', 'Trochaic'], ['anapestic', 'Anapestic'], ['dactylic', 'Dactylic'], ['spondaic', 'Spondaic'], ['none', 'Marks only']] },
        { key: 'rhyme', label: 'Rhyme scheme', type: 'text', placeholder: 'ABAB' },
        { key: 'feet', label: 'Foot bars', type: 'switch', value: 'yes' },
      ],
      template: [':::scansion', 'rhyme: ABAB', '---', 'Shall I com-pare thee to a sum-mer’s day?', 'Thou art more love-ly and more tem-per-ate:', 'Rough winds do shake the dar-ling buds of May,', 'And sum-mer’s lease hath all too short a date;', ':::'],
    },
    {
      kind: 'motifs',
      label: 'Theme tracker',
      iconPath: HM_ICON('motifs'),
      bodyTitle: 'Themes',
      words: 'motif theme tracker chapters acts symbols literature',
      hint: 'Ambition: 1, 2, 5+ | strongest in Act 1',
      layout: false,
      options: [{ key: 'parts', label: 'Parts', type: 'text', placeholder: 'Act 1, Act 2, Act 3, Act 4, Act 5' }],
      template: [':::motifs', 'caption: Themes across Macbeth.', 'parts: Act 1, Act 2, Act 3, Act 4, Act 5', '---', 'Ambition: 1+, 2, 3, 5', 'Guilt: 2+, 3, 5+', 'Appearance and reality: 1+, 2, 3, 4', 'The supernatural: 1+, 2, 3, 4+', ':::'],
    },
    {
      kind: 'quotebank',
      label: 'Quotation bank',
      iconPath: HM_ICON('quotebank'),
      bodyTitle: 'Quotations',
      words: 'quotations quotes evidence technique effect analysis revision',
      hint: '“Fair is foul” | Act 1 | Paradox | Sets a mood of confusion',
      layout: false,
      template: [':::quotebank', 'caption: Key quotations from Macbeth.', '---', '“Fair is foul, and foul is fair” | 1.1 | Paradox | Sets a mood of moral confusion', '“Look like th’ innocent flower, / But be the serpent under’t” | 1.5 | Imagery | Deception behind a calm face', '“Out, damned spot!” | 5.1 | Exclamation | Guilt she cannot wash away', ':::'],
    },
  ],
});

registerKit({
  group: 'Music',
  kinds: [
    {
      kind: 'chords',
      label: 'Chord diagrams',
      iconPath: HM_ICON('chords'),
      bodyTitle: 'Chords',
      words: 'chord diagrams guitar ukulele fingering frets boxes',
      hint: 'C G Am F\nE7: 020100',
      options: [{ key: 'instrument', label: 'Instrument', type: 'choice', choices: [['', 'Guitar'], ['ukulele', 'Ukulele']] }],
      template: [':::chords', 'caption: Four chords.', '---', 'C G Am F', ':::'],
    },
    {
      kind: 'chordsheet',
      label: 'Lyrics with chords',
      iconPath: HM_ICON('chordsheet'),
      caption: false,
      layout: false,
      bodyTitle: 'Lyrics, chords in [ ]',
      mono: false,
      rows: 12,
      words: 'chord chart lyrics song lead sheet chordpro singalong',
      hint: '# Verse\n[C]Twinkle, twinkle, [F]little [C]star',
      options: [
        { key: 'title', label: 'Title', type: 'text' },
        { key: 'key', label: 'Key', type: 'text', placeholder: 'C' },
        { key: 'capo', label: 'Capo', type: 'text', placeholder: '2' },
      ],
      template: [':::chordsheet', 'title: Twinkle, Twinkle, Little Star', 'key: C', '---', '# Verse', '[C]Twinkle, twinkle, [F]little [C]star,', '[F]How I [C]wonder [G]what you [C]are.', ':::'],
    },
    {
      kind: 'musicscale',
      label: 'Musical scale',
      iconPath: HM_ICON('musicscale'),
      bodyTitle: 'Scales, one per line',
      words: 'scale music staff notes major minor mode pentatonic blues key signature',
      hint: 'D major\nA harmonic minor',
      options: [
        { key: 'clef', label: 'Clef', type: 'choice', choices: [['', 'Treble'], ['bass', 'Bass'], ['alto', 'Alto']] },
        { key: 'direction', label: 'Direction', type: 'choice', choices: [['', 'Up'], ['both', 'Up and down']] },
        { key: 'degrees', label: 'Degree numbers', type: 'switch' },
      ],
      template: [':::musicscale', 'caption: Two scales.', '---', 'D major', 'A harmonic minor', ':::'],
    },
    {
      kind: 'piano',
      label: 'Piano keyboard',
      iconPath: HM_ICON('piano'),
      bodyTitle: 'Keys to mark',
      words: 'piano keyboard keys notes chord marked',
      hint: 'C major: C4 E4 G4',
      options: [
        { key: 'names', label: 'Note names', type: 'switch', value: 'yes' },
        { key: 'from', label: 'From', type: 'text', placeholder: 'C4' },
        { key: 'to', label: 'To', type: 'text', placeholder: 'B5' },
      ],
      template: [':::piano', 'caption: Two chords.', '---', 'C major: C4 E4 G4', 'D minor: D4 F4 A4', ':::'],
    },
    {
      kind: 'fifths',
      label: 'Circle of fifths',
      iconPath: HM_ICON('fifths'),
      hasBody: false,
      words: 'circle of fifths keys key signatures relative minor',
      options: [
        { key: 'key', label: 'Mark key', type: 'text', placeholder: 'G' },
        { key: 'related', label: 'Mark neighbours', type: 'switch' },
        { key: 'minor', label: 'Minor keys', type: 'switch', value: 'yes' },
      ],
      template: [':::fifths', 'caption: The circle of fifths.', 'key: G', ':::'],
    },
    {
      kind: 'setlist',
      label: 'Set list',
      iconPath: HM_ICON('setlist'),
      bodyTitle: 'Songs',
      words: 'set list programme concert songs running order duration',
      hint: 'Blue Moon | G | 92 | 3:10',
      layout: false,
      template: [':::setlist', 'caption: Spring concert.', '---', '# First half', 'Blue Moon | G | 92 | 3:10', 'Autumn Leaves | Em | 120 | 4:05', '# Second half', 'Fly Me to the Moon | C | 118 | 2:30', ':::'],
    },
  ],
});

registerKit({
  group: 'Art and ideas',
  kinds: [
    {
      kind: 'artlabel',
      label: 'Artwork label',
      iconPath: HM_ICON('artlabel'),
      caption: false,
      bodyTitle: 'Text about the work',
      mono: false,
      rows: 5,
      words: 'artwork label museum caption painting artist medium dimensions collection',
      options: [
        { key: 'artist', label: 'Artist', type: 'text' },
        { key: 'life', label: 'Life', type: 'text', placeholder: 'Italian, 1593-1656' },
        { key: 'title', label: 'Title', type: 'text' },
        { key: 'date', label: 'Date', type: 'text' },
        { key: 'medium', label: 'Medium', type: 'text', placeholder: 'Oil on canvas' },
        { key: 'size', label: 'Size', type: 'text', placeholder: '199 × 162 cm' },
        { key: 'collection', label: 'Collection', type: 'text' },
      ],
      template: [':::artlabel', 'artist: Artemisia Gentileschi', 'life: Italian, 1593-1656', 'title: Judith Slaying Holofernes', 'date: about 1620', 'medium: Oil on canvas', 'size: 199 × 162.5 cm', 'collection: Uffizi Galleries, Florence', ':::'],
    },
    {
      kind: 'visualanalysis',
      label: 'Visual analysis',
      iconPath: HM_ICON('visualanalysis'),
      bodyTitle: 'Elements',
      words: 'visual analysis formal elements principles line colour composition art design',
      hint: 'Colour: warm reds against a dark ground',
      layout: false,
      template: [':::visualanalysis', 'caption: Formal analysis.', '---', '# Elements', 'Line: Strong diagonals of the arms lead to the centre', 'Colour: Warm reds and golds against a dark ground', 'Light: A single hard light from the left', '# Principles', 'Composition: A tight triangle of three figures', 'Contrast: Deep shadow sets off the lit faces', ':::'],
    },
  ],
});

registerKit({
  group: 'Art and ideas',
  kinds: [
    {
      kind: 'premises',
      label: 'Argument in standard form',
      iconPath: HM_ICON('premises'),
      caption: false,
      layout: false,
      bodyTitle: 'Premises, then C: conclusion',
      mono: false,
      words: 'argument premises conclusion syllogism logic standard form philosophy',
      hint: 'All humans are mortal.\nSocrates is a human.\nC: Socrates is mortal. | from 1 and 2',
      options: [{ key: 'therefore', label: 'Conclusion mark', type: 'choice', choices: [['', '∴'], ['word', 'Therefore'], ['none', 'None']] }],
      template: [':::premises', '---', 'All humans are mortal.', 'Socrates is a human.', 'C: Socrates is mortal. | from 1 and 2', ':::'],
    },
  ],
});

function hmSection(label) {
  return {
    extraTypes: { section: { cls: 'heading', fields: [{ key: 'name', placeholder: label, grow: 1 }], make: () => ({ type: 'section', name: '' }) } },
    readExtra: (line) => (/^\s*#/.test(line) ? { type: 'section', name: line.trim().replace(/^#+\s*/, '') } : null),
    writeExtra: (item) => `# ${item.name}`,
  };
}

function hmCells({ keys, labels, holders, colon = false, add, sample, section, numbers = [] }) {
  const head = colon ? 1 : 0;
  return regexKind({
    fields: keys.map((key, index) => ({ key, label: labels[index], placeholder: holders[index], grow: index === 0 ? 2 : 3, optional: index > 0, ...(numbers.includes(key) ? { kind: 'number', size: 'm', grow: 0 } : {}) })),
    pattern: (text) => {
      const found = {};
      let rest = text;
      if (colon) {
        const parts = rowSplit(text, ':');
        if (!parts || !parts[0]) return null;
        found[keys[0]] = parts[0];
        rest = parts[1];
      }
      const cells = rest.split('|').map((cell) => cell.trim());
      if (cells.length > keys.length - head) return null;
      keys.slice(head).forEach((key, index) => {
        found[key] = cells[index] || '';
      });
      return found;
    },
    build: (item) => {
      const tail = keys.slice(head).map((key) => String(item[key] ?? '').trim());
      while (tail.length > 1 && !tail[tail.length - 1]) tail.pop();
      return colon ? `${item[keys[0]]}: ${tail.join(' | ')}` : tail.join(' | ');
    },
    add: [{ type: 'item', label: add }, ...(section ? [{ type: 'section', label: section }] : [])],
    sample,
    ...(section ? hmSection(section) : {}),
  });
}

function hmNumbers({ keys, labels, holders, add, sample, extra = null }) {
  const count = keys.length - 1;
  return regexKind({
    fields: keys.map((key, index) => (index === 0 ? { key, label: labels[0], placeholder: holders[0], grow: 2 } : { key, label: labels[index], placeholder: holders[index], kind: 'number', size: 'm' })).concat(extra ? [{ key: extra.key, label: extra.label, placeholder: extra.holder, grow: 2, optional: true }] : []),
    pattern: (text) => {
      const parts = rowSplit(text, ':');
      if (!parts || !parts[0]) return null;
      const [values, note] = extra ? (parts[1].includes('|') ? [parts[1].slice(0, parts[1].indexOf('|')), parts[1].slice(parts[1].indexOf('|') + 1).trim()] : [parts[1], '']) : [parts[1], ''];
      const numbers = values.split(',').map((value) => value.trim()).filter(Boolean);
      if (numbers.length !== count) return null;
      const found = { [keys[0]]: parts[0] };
      keys.slice(1).forEach((key, index) => {
        found[key] = numbers[index];
      });
      if (extra) found[extra.key] = note;
      return found;
    },
    build: (item) => `${item[keys[0]]}: ${keys.slice(1).map((key) => String(item[key] ?? '').trim()).join(', ')}${extra && String(item[extra.key] || '').trim() ? ` | ${String(item[extra.key]).trim()}` : ''}`,
    add: [{ type: 'item', label: add }],
    sample,
  });
}

function humanitiesRowKinds() {
  const pair = (left, right, add, sample, section) => pairKind({ left: { placeholder: left[1], label: left[0], grow: 2 }, right: { placeholder: right[1], label: right[0], grow: 4 }, add: [{ type: 'item', label: add }, ...(section ? [{ type: 'section', label: section }] : [])], sample: { type: 'item', a: sample[0], b: sample[1] }, ...(section ? hmSection(section) : {}) });
  const kinds = humanitiesKinds(pair);
  kinds.longprofile = kinds.transect;
  return kinds;
}

function humanitiesKinds(pair) {
  return {
    sourceanalysis: pair(['Aspect', 'Origin'], ['Analysis', 'Who made it, when and why'], 'Aspect', ['Context', 'Written a year after the war'], 'Source'),
    causechain: boxKind({ titles: ['Long-term causes', 'Short-term causes', 'Trigger', 'Short-term consequences', 'Long-term consequences'], inline: true, addBox: 'Group', pointPlaceholder: 'Cause or consequence', sample: [{ type: 'point', depth: 1, text: 'Rising prices', mark: '- ' }] }),
    timescale: pair(['When', '1485-1603'], ['What', 'Tudors'], 'Date', ['1603', 'Union of the Crowns'], 'Group'),
    keypeople: regexKind({
      fields: [{ key: 'name', label: 'Name', placeholder: 'Name', grow: 2 }, { key: 'dates', label: 'Dates', placeholder: '1858-1928', size: 'm', optional: true }, { key: 'about', label: 'About', placeholder: 'Why they matter', grow: 4, optional: true }],
      pattern: (text) => {
        const match = text.match(/^(.*?)\s*(?:\(([^()]*)\))?\s*:\s*(.*)$/);
        return match && match[1] ? { name: match[1], dates: match[2] || '', about: match[3] } : null;
      },
      build: (item) => `${item.name}${String(item.dates).trim() ? ` (${String(item.dates).trim()})` : ''}: ${item.about}`,
      add: [{ type: 'item', label: 'Person' }, { type: 'section', label: 'Group' }],
      sample: { type: 'item', name: 'Christabel Pankhurst', dates: '1880-1958', about: 'Led the WSPU campaign of direct action.' },
      ...hmSection('Group'),
    }),
    historiography: hmCells({ keys: ['who', 'view', 'evidence'], labels: ['Historian', 'Argument', 'Evidence'], holders: ['Name (year)', 'Argument', 'Evidence'], colon: true, add: 'Historian', section: 'School', sample: { type: 'item', who: 'Melvyn Leffler (1992)', view: 'US security fears drove policy', evidence: 'Defence planning papers' } }),
    perspectives: hmCells({ keys: ['who', 'view', 'why'], labels: ['Perspective', 'View', 'Reason'], holders: ['Group', 'View', 'Reason'], colon: true, add: 'Perspective', section: 'Group', sample: { type: 'item', who: 'Cyclists', view: 'For, if a cycle lane is added', why: 'Safer routes' } }),
    climate: hmNumbers({ keys: ['month', 'temp', 'rain'], labels: ['Month', 'Temperature', 'Rainfall'], holders: ['Jan', '5.2', '55'], add: 'Month', sample: { type: 'item', month: 'Dec', temp: '6', rain: '50' } }),
    transect: regexKind({
      fields: [{ key: 'x', label: 'Distance', placeholder: '0', kind: 'number', size: 'm' }, { key: 'y', label: 'Height', placeholder: '120', kind: 'number', size: 'm' }, { key: 'label', label: 'Label', placeholder: 'Village', grow: 2, optional: true }],
      pattern: (text) => {
        const match = text.match(/^(-?[\d.,]+)\s*:\s*(-?[\d.,]+)\s*(?:\|\s*(.*))?$/);
        return match ? { x: match[1], y: match[2], label: match[3] || '' } : null;
      },
      build: (item) => `${item.x}: ${item.y}${String(item.label).trim() ? ` | ${String(item.label).trim()}` : ''}`,
      add: [{ type: 'item', label: 'Point' }],
      sample: { type: 'item', x: '1800', y: '125', label: '' },
    }),
    windrose: pairKind({ left: { kind: 'choice', label: 'Direction', choices: ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'].map((name) => [name, name]), custom: true, grow: 1 }, right: { label: 'Frequency by speed band', placeholder: '3, 2, 1', grow: 4 }, add: [{ type: 'item', label: 'Direction' }], sample: { type: 'item', a: 'NNW', b: '1, 1, 0' } }),
    kite: pair(['Species', 'Marram grass'], ['Cover at each point', '0, 20, 60, 70'], 'Species', ['Sea holly', '0, 5, 15, 10, 5, 0, 0']),
    ternary: hmNumbers({ keys: ['name', 'a', 'b', 'c'], labels: ['Point', 'Top', 'Left', 'Right'], holders: ['Sample 1', '20', '60', '20'], add: 'Point', sample: { type: 'item', name: 'Sample 4', a: '30', b: '40', c: '30' } }),
    hydrograph: hmNumbers({ keys: ['time', 'rain', 'flow'], labels: ['Time', 'Rainfall', 'Discharge'], holders: ['6', '14', '5'], add: 'Reading', sample: { type: 'item', time: '54', rain: '0', flow: '4.2' } }),
    dtm: pair(['Place', 'Niger'], ['Stage', '2'], 'Place', ['Chad', '2']),
    spearman: hmNumbers({ keys: ['site', 'x', 'y'], labels: ['Site', 'First value', 'Second value'], holders: ['Site 1', '50', '820'], add: 'Site', sample: { type: 'item', site: 'Site 7', x: '1000', y: '220' } }),
    conjugation: regexKind({
      fields: [{ key: 'text', label: 'Form', placeholder: 'je parle', grow: 1 }],
      pattern: (text) => ({ text }),
      build: (item) => item.text,
      add: [{ type: 'item', label: 'Form' }, { type: 'section', label: 'Tense' }],
      sample: { type: 'item', text: 'on parle' },
      ...hmSection('Tense'),
    }),
    declension: pair(['Case', 'Nominative'], ['Forms', 'der Mann | die Männer'], 'Case', ['Vocative', 'Mann | Männer']),
    ipa: hmCells({ keys: ['word', 'sound', 'meaning'], labels: ['Word', 'Pronunciation', 'Meaning'], holders: ['cat', 'kæt', 'Meaning'], colon: true, add: 'Word', section: 'Group', sample: { type: 'item', word: 'thin', sound: 'θɪn', meaning: 'not thick' } }),
    translation: hmCells({ keys: ['original', 'literal', 'idiomatic'], labels: ['Original', 'Literal', 'Idiomatic'], holders: ['Original', 'Word for word', 'Natural English'], add: 'Phrase', section: 'Group', sample: { type: 'item', original: 'Coup de foudre', literal: 'Strike of lightning', idiomatic: 'Love at first sight' } }),
    motifs: pair(['Theme', 'Ambition'], ['Where it appears', '1, 3, 5+ | note'], 'Theme', ['Sleep', '2, 3, 5'], 'Group'),
    quotebank: hmCells({ keys: ['quote', 'where', 'technique', 'effect'], labels: ['Quotation', 'Where', 'Technique', 'Effect'], holders: ['“Quotation”', '1.1', 'Technique', 'Effect'], add: 'Quotation', section: 'Group', sample: { type: 'item', quote: '“Sleep no more!”', where: '2.2', technique: 'Exclamation', effect: 'Murder destroys peace' } }),
    chords: regexKind({
      fields: [{ key: 'name', label: 'Chord', placeholder: 'C or C G Am F', grow: 2 }, { key: 'shape', label: 'Shape', placeholder: 'x32010', size: 'l', optional: true }, { key: 'fingers', label: 'Fingers', placeholder: '032010', size: 'l', optional: true }],
      pattern: (text) => {
        const match = text.match(/^([^:|]+?)\s*(?::\s*([^|]*?))?\s*(?:\|\s*(.*))?$/);
        return match ? { name: match[1], shape: match[2] || '', fingers: match[3] || '' } : null;
      },
      build: (item) => `${item.name}${String(item.shape).trim() ? `: ${String(item.shape).trim()}` : ''}${String(item.fingers).trim() ? ` | ${String(item.fingers).trim()}` : ''}`,
      add: [{ type: 'item', label: 'Chord' }],
      sample: { type: 'item', name: 'Em', shape: '', fingers: '' },
    }),
    musicscale: listKind({ placeholder: 'D major', add: [{ type: 'item', label: 'Scale' }], sample: { type: 'item', text: 'E natural minor' } }),
    piano: regexKind({
      fields: [{ key: 'name', label: 'Name', placeholder: 'C major', grow: 2, optional: true }, { key: 'notes', label: 'Notes', placeholder: 'C4 E4 G4', grow: 3 }],
      pattern: (text) => {
        const parts = rowSplit(text, ':');
        return parts ? { name: parts[0], notes: parts[1] } : { name: '', notes: text };
      },
      build: (item) => (String(item.name).trim() ? `${String(item.name).trim()}: ${item.notes}` : item.notes),
      add: [{ type: 'item', label: 'Keyboard' }],
      sample: { type: 'item', name: 'G major', notes: 'G4 B4 D5' },
    }),
    setlist: hmCells({ keys: ['title', 'key', 'tempo', 'length'], labels: ['Title', 'Key', 'Tempo', 'Length'], holders: ['Song', 'G', '92', '3:10'], add: 'Song', section: 'Set', sample: { type: 'item', title: 'Moon River', key: 'F', tempo: '80', length: '2:45' } }),
    visualanalysis: pair(['Element', 'Colour'], ['Observation', 'What you see and its effect'], 'Element', ['Texture', 'Smooth glazes, no visible brushwork'], 'Group'),
    premises: hmCells({ keys: ['claim', 'why'], labels: ['Claim', 'Reason'], holders: ['Premise, or C: conclusion', 'from 1 and 2'], add: 'Line', sample: { type: 'item', claim: 'C: So Socrates will die.', why: 'from 3' } }),
  };
}

if (typeof ROW_KINDS !== 'undefined' && typeof regexKind === 'function') Object.assign(ROW_KINDS, humanitiesRowKinds());

if (typeof HELP !== 'undefined') {
  Object.assign(HELP, {
    extract: ['A source quoted in full with its label, origin and date.', 'Set the label and where it is from, then type the text.'],
    sourceanalysis: ['Origin, purpose, value and limitation of one or more sources.', 'Start each source with # and its name, then one aspect per line.'],
    causechain: ['Causes on the left, the event in the middle, consequences on the right.', 'Name the event, then write each group with its points separated by ;'],
    timescale: ['Periods as bars and events as dates on a true time scale.', 'Write 1485-1603: Tudors for a period or 1588: Armada for an event.'],
    keypeople: ['Key people with their dates and why they matter.', 'Write Name (1858-1928): what they did.'],
    historiography: ['What historians argue and the evidence they use.', 'Write Historian (year): argument | evidence, grouped by # school.'],
    perspectives: ['Different groups, their views and their reasons.', 'Write Group: view | reason.'],
    climate: ['Rainfall bars under a temperature line for twelve months.', 'Write each month with its temperature and rainfall, like Jan: 5.2, 55.'],
    transect: ['A cross-section of the land from distances and heights.', 'Write distance: height, with | and a label for places.'],
    longprofile: ['The long profile of a river from source to mouth.', 'Write distance from the source: height, with | and a label.'],
    windrose: ['How often the wind blows from each direction.', 'Write each compass point with its frequency, or one number per speed band.'],
    kite: ['Species cover along a transect as kite shapes.', 'Set the sample points, then write each species with its cover at each point.'],
    ternary: ['Points that are three parts of 100, on a triangle.', 'Name the three corners, then write Sample: 20, 60, 20.'],
    hydrograph: ['Rainfall and river discharge after a storm, with the lag time.', 'Write time: rainfall, discharge, one reading per line.'],
    dtm: ['The demographic transition model with its five stages.', 'Add places with their stage, like Niger: 2.'],
    spearman: ['Spearman’s rank correlation worked out in a table.', 'Write each site with its two values, like Site 1: 50, 820.'],
    conjugation: ['A verb table with the endings marked.', 'Write one form per line, starting each tense with #.'],
    declension: ['The forms of a word in each case.', 'Write Case: singular | plural.'],
    ipa: ['Words with their pronunciation in the phonetic alphabet.', 'Write word: transcription | meaning.'],
    translation: ['Original, literal and natural translations side by side.', 'Write original | literal | idiomatic.'],
    closereading: ['A passage with line numbers and notes in the margin.', 'Type each line, then || and a note.'],
    scansion: ['Verse with stress marks over each syllable and bars between feet.', 'Split syllables with -, pick the metre, or add a line of x and / under a verse line.'],
    motifs: ['Where each theme appears across chapters or acts.', 'List the parts, then write Theme: 1, 3, 5+ (+ for strong).'],
    quotebank: ['Quotations with where they are, the technique and the effect.', 'Write quotation | where | technique | effect.'],
    chords: ['Chord boxes for guitar or ukulele.', 'Type chord names like C G Am F, or a shape like C: x32010.'],
    chordsheet: ['Lyrics with the chords set above the words.', 'Put each chord in brackets before its word, like [C]Twinkle.'],
    musicscale: ['A scale written out on a staff.', 'Write a scale per line, like D major or A harmonic minor.'],
    piano: ['A keyboard with the chosen keys marked.', 'Write the notes, like C major: C4 E4 G4.'],
    fifths: ['The circle of fifths with major and minor keys.', 'Type a key to mark it.'],
    setlist: ['Songs in order with key, tempo and length, and the total time.', 'Write title | key | tempo | 3:10.'],
    artlabel: ['A museum label for an artwork.', 'Fill in the artist, title, date, medium, size and collection.'],
    visualanalysis: ['Formal elements of an image and what they do.', 'Write Element: observation, grouped by #.'],
    premises: ['An argument with numbered premises and its conclusion.', 'Write one premise per line, then C: and the conclusion.'],
    datamap: ['A world map with countries shaded by your numbers.', 'Type each country and its value in the table.'],
    locationmap: ['A map of a place with a scale bar and north arrow.', 'Pick the country or area, then add points.'],
  });
}

if (typeof GUIDE !== 'undefined') {
  Object.assign(GUIDE, {
    extract: {
      intro: 'The label and origin print above the text, so readers know what the source is before they read it.',
      items: [['Label', 'Like Source A.'], ['From', 'Who made it and where.'], ['Date', 'When it was made.']],
      example: 'label: Source A\nfrom: From a speech by Winston Churchill at Fulton, Missouri\ndate: 5 March 1946\n---\nFrom Stettin in the Baltic to Trieste in the Adriatic, an iron curtain has descended across the Continent.',
    },
    sourceanalysis: {
      intro: 'One source prints as a two-column table. Two or three sources print side by side.',
      items: [['# Source A: Speech, 1946', 'Starts a source.'], ['Origin: ...', 'Any aspect works, like Content or Context.']],
      example: '# Source A: Churchill, 1946\nOrigin: Public speech in Fulton, Missouri.\nPurpose: To warn the United States about Soviet power.\nValue: A senior Western view a year after the war.\nLimitation: Written to persuade.',
    },
    causechain: {
      intro: 'Groups with cause, trigger or background in the name go on the left; consequence, effect, result or impact go on the right.',
      items: [['Event', 'The box in the middle.'], ['Long-term causes: a; b', 'A group with two points.'], ['Consequences: c', 'A group on the right.']],
      example: 'Long-term causes: Royal debt; Unfair taxes\nShort-term causes: Bad harvests\nTrigger: Storming of the Bastille\nConsequences: End of the monarchy',
    },
    timescale: {
      intro: 'Periods are bars above the line; single dates are marked below it. Overlapping periods get their own rows.',
      items: [['1485-1603: Tudors', 'A period.'], ['1588: Spanish Armada', 'An event.'], ['500 BC-27 BC: Roman Republic', 'Dates before year 1.'], ['1945-now: United Nations', 'A period that has not ended.'], ['# Wars', 'Puts the periods below it in their own rows, with a label.']],
      example: '# Monarchs\n1485-1509: Henry VII\n1509-1547: Henry VIII\n1558-1603: Elizabeth I\n1588: Spanish Armada',
    },
    keypeople: {
      intro: 'Dates in brackets after a name print under it.',
      items: [['Name (1858-1928): what they did', 'One person.'], ['# Suffragettes', 'A group heading.']],
      example: 'Emmeline Pankhurst (1858-1928): Founded the WSPU in 1903.\nMillicent Fawcett (1847-1929): Led the constitutional suffragists.',
    },
    historiography: {
      intro: 'Group historians by school with # lines.',
      items: [['Name (year): argument | evidence', 'One historian.'], ['Headings', 'Rename the columns, like Historian, View, Source.']],
      example: '# Orthodox\nArthur Schlesinger (1967): Soviet expansion caused the Cold War | Soviet control of Eastern Europe\n# Revisionist\nWilliam Appleman Williams (1959): American economic expansion caused it | The Marshall Plan',
    },
    perspectives: {
      intro: 'One group per line.',
      items: [['Group: view | reason', 'One perspective.'], ['Headings', 'Rename the columns, like Thinker, Definition, Source.']],
      example: 'Residents: Against | Noise, loss of green space\nShop owners: For | More passing trade',
    },
    climate: {
      intro: 'Temperature reads on the left axis and rainfall on the right. The two scales share the same grid lines.',
      items: [['Jan: 5.2, 55', 'A month: temperature, then rainfall.'], ['Rainfall: 55, 41, ...', 'All twelve months on one line.'], ['Max: ... and Min: ...', 'Two temperature lines with the range shaded.'], ['Units', 'Celsius and millimetres, or Fahrenheit and inches.'], ['Totals (switch)', 'Prints the total rainfall, mean temperature and range.']],
      example: 'Jan: 5.2, 55\nFeb: 5.3, 41\nMar: 7.6, 42\nApr: 9.9, 44\nMay: 13.3, 49\nJun: 16.5, 45\nJul: 18.7, 45\nAug: 18.5, 50\nSep: 15.7, 49\nOct: 12.0, 69\nNov: 8.0, 59\nDec: 5.5, 55',
    },
    transect: {
      intro: 'Write the points in any order; they are sorted by distance. When both axes have units in brackets, the vertical exaggeration is worked out.',
      items: [['400: 160 | Hill fort', 'A point with a label.'], ['Across  /  Up', 'Axis titles, like Distance (m).'], ['Smooth line (switch)', 'A curve through the points instead of straight lines.']],
      example: '0: 120\n400: 160 | Hill fort\n800: 95\n1000: 60 | River\n1400: 110 | Village',
    },
    longprofile: {
      intro: 'The same drawing as a cross-section, with river axis titles.',
      items: [['0: 610 | Source', 'Distance from the source, then height.']],
      example: '0: 610 | Source\n5: 420 | Waterfall\n20: 180\n70: 5 | Mouth',
    },
    windrose: {
      intro: 'Use 4, 8 or 16 compass points. Several numbers on a line stack as speed bands, lightest first.',
      items: [['SW: 10', 'How often the wind came from the south-west.'], ['SW: 10, 9, 6', 'The same split into speed bands.'], ['Calm', 'Printed in the centre.'], ['Speed bands', 'Names for the bands, like 1-10 km/h.']],
      example: 'N: 3, 2, 1\nE: 4, 3, 1\nS: 6, 5, 3\nW: 8, 7, 4',
    },
    kite: {
      intro: 'Each species is one row; the kite is widest where the cover is highest.',
      items: [['Sample points', 'The distances along the transect, one per number in a line.'], ['Marram grass: 0, 20, 60', 'Cover at each sample point.']],
      example: 'Marram grass: 0, 20, 60, 70, 30, 10, 0\nHeather: 0, 0, 0, 10, 40, 60, 50',
    },
    ternary: {
      intro: 'Each point is three shares that add up to 100. Shares that do not are scaled to 100.',
      items: [['Top, left and right corners', 'The three parts, like Clay, Sand and Silt.'], ['Sample 1: 20, 60, 20', 'Top, left, right.']],
      example: 'Sample 1: 20, 60, 20\nSample 2: 45, 25, 30',
    },
    hydrograph: {
      intro: 'Rainfall reads on the right axis, discharge on the left. The peaks and the lag time between them are marked.',
      items: [['6: 14, 5', 'At hour 6: 14 mm of rain, discharge 5.'], ['Time axis', 'Like Time from start of storm (hours).']],
      example: '0: 0, 4\n3: 6, 4\n6: 14, 5\n12: 3, 12\n18: 0, 23\n24: 0, 15\n36: 0, 7',
    },
    dtm: {
      intro: 'The curves are drawn for you. Add places to show which stage they are in.',
      items: [['Niger: 2', 'Prints Niger under stage 2.'], ['Shade stage', 'Shades one stage, or 0 for none.'], ['Stages', 'Five stages, or the older four-stage model.']],
      example: 'Niger: 2\nIndia: 3\nJapan: 5',
    },
    spearman: {
      intro: 'Ranks, differences and rₛ are worked out. Rank 1 is the highest value; tied values share a rank.',
      items: [['Site 1: 50, 820', 'A site and its two values.'], ['First value  /  Second value', 'Column names.']],
      example: 'Site 1: 50, 820\nSite 2: 150, 640\nSite 3: 300, 660\nSite 4: 450, 410',
    },
    conjugation: {
      intro: 'Each # line starts a tense; tenses print side by side. The part all forms share is the stem, and the rest is marked as the ending.',
      items: [['je parle', 'Pronoun, then the form.'], ['nous | avons parlé', 'Use | when the form has more than one word.'], ['Mark endings (switch)', 'Bold endings in the accent colour.']],
      example: '# Present\nje parle\ntu parles\nil/elle parle\nnous parlons\nvous parlez\nils/elles parlent',
    },
    declension: {
      intro: 'One case per line, with a form for each column.',
      items: [['Nominative: der Mann | die Männer', 'Two forms.'], ['Columns', 'Like Singular, Plural or Masculine, Feminine, Neuter.']],
      example: 'Nominative: der Mann | die Männer\nAccusative: den Mann | die Männer',
    },
    ipa: {
      intro: 'Type IPA symbols, or switch Typed as to X-SAMPA and type plain letters.',
      items: [['cat: kæt | small animal', 'A word, its sound and meaning.'], ['X-SAMPA k{t', 'Becomes kæt.'], ['Brackets', 'Slashes for sounds, square brackets for exact speech.']],
      example: 'thought: θɔːt | idea\ncat: kæt | small animal',
    },
    translation: {
      intro: 'Three columns: the original, a word-for-word version and a natural one.',
      items: [['original | literal | idiomatic', 'One phrase.']],
      example: 'Il pleut des cordes | It is raining ropes | It is pouring',
    },
    closereading: {
      intro: 'Each line of the block is a line of the passage. Notes after || print in the margin beside that line.',
      items: [['Line of text || note', 'A line with a note.'], ['Blank line', 'A gap between stanzas or paragraphs.'], ['Number every', 'Line numbers every 5 lines, or 0 for none.'], ['[words]{highlight}', 'Highlights words in the passage.']],
      example: 'Shall I compare thee to a summer’s day? || question\nThou art more lovely and more temperate: || turn to praise',
    },
    scansion: {
      intro: 'Split words into syllables with -. Marks follow the metre unless you add your own line of marks under a verse line.',
      items: [['com-pare', 'Two syllables.'], ['x / x / x /', 'Your own marks: x unstressed, / stressed.'], ['| and ||', 'Your own foot bar and caesura.'], ['Rhyme scheme', 'Letters printed at the end of each line, like ABAB.']],
      example: 'Shall I com-pare thee to a sum-mer’s day?\nThou art more love-ly and more tem-per-ate:',
    },
    motifs: {
      intro: 'Columns come from Parts. Each theme lists the parts it appears in.',
      items: [['Ambition: 1, 3, 5', 'Appears in parts 1, 3 and 5.'], ['5+', 'A strong appearance, drawn larger.'], ['| note', 'A note at the end of the row.']],
      example: 'Ambition: 1+, 2, 3, 5\nGuilt: 2+, 3, 5+',
    },
    quotebank: {
      intro: 'One quotation per line, parts separated by |.',
      items: [['quotation | where | technique | effect', 'A full row. Leave off parts you do not need.']],
      example: '“Fair is foul, and foul is fair” | 1.1 | Paradox | Sets a mood of moral confusion',
    },
    chords: {
      intro: 'Common chords are built in. For others, write the frets from the lowest string, x for a string not played.',
      items: [['C G Am F', 'Built-in chords.'], ['E7: 020100', 'A shape.'], ['F: 133211 | 134211', 'A shape with fingers.'], ['x 10 12 12 12 10', 'Spaces for frets above 9.'], ['Instrument', 'Guitar or ukulele.']],
      example: 'C G Am F\nE7: 020100',
    },
    chordsheet: {
      intro: 'Put each chord in square brackets just before the syllable it falls on.',
      items: [['[C]Twinkle, twinkle', 'A chord over a word.'], ['# Chorus', 'A section label.'], ['Blank line', 'A gap between sections.']],
      example: '# Verse\n[C]Twinkle, twinkle, [F]little [C]star,\n[F]How I [C]wonder [G]what you [C]are.',
    },
    musicscale: {
      intro: 'Each line is a scale: a key note, then the kind.',
      items: [['D major', 'Major.'], ['A harmonic minor', 'Also natural and melodic minor.'], ['E dorian', 'Modes: dorian, phrygian, lydian, mixolydian, locrian.'], ['G major pentatonic', 'Also minor pentatonic, blues, whole tone and chromatic.'], ['Direction', 'Up, or up and down.'], ['Degree numbers (switch)', 'Prints 1 to 8 under the notes instead of names.']],
      example: 'D major\nA harmonic minor',
    },
    piano: {
      intro: 'Notes are a letter, an optional # or b, and an octave number; C4 is middle C.',
      items: [['C major: C4 E4 G4', 'A keyboard with three keys marked.'], ['From  /  To', 'The range of keys, like C3 to B5.']],
      example: 'C major: C4 E4 G4\nD minor: D4 F4 A4',
    },
    fifths: {
      intro: 'Major keys are outside, their relative minors inside, and the number of sharps or flats around the edge.',
      items: [['Mark key', 'Like G, Bb or Em.'], ['Mark neighbours (switch)', 'Also shades the keys either side.']],
    },
    setlist: {
      intro: 'The total running time is added from the lengths.',
      items: [['title | key | tempo | 3:10', 'One song.'], ['# Second half', 'A heading between sets.']],
      example: 'Blue Moon | G | 92 | 3:10\nAutumn Leaves | Em | 120 | 4:05',
    },
    artlabel: {
      intro: 'Printed in the order a museum label uses. Text in the box prints under the details.',
      items: [['Artist  /  Life', 'Name, then nationality and dates.'], ['Title  /  Date', 'The title prints in italics.'], ['Medium  /  Size  /  Collection', 'Like Oil on canvas, 199 × 162 cm.']],
    },
    visualanalysis: {
      intro: 'One element or principle per line, grouped with # lines.',
      items: [['Colour: warm reds against a dark ground', 'One row.']],
      example: '# Elements\nLine: Strong diagonals lead to the centre\n# Principles\nContrast: Deep shadow sets off the lit faces',
    },
    premises: {
      intro: 'Lines are numbered in order. A line starting with C: is a conclusion and gets a rule above it.',
      items: [['All humans are mortal.', 'A premise.'], ['C: Socrates is mortal.', 'The conclusion.'], ['| from 1 and 2', 'A reason printed on the right.'], ['Conclusion mark', '∴, Therefore, or nothing.']],
      example: 'All humans are mortal.\nSocrates is a human.\nC: Socrates is mortal. | from 1 and 2',
    },
  });
}

if (typeof BLOCKS !== 'undefined' && BLOCKS.map) {
  TEMPLATES.push(
    {
      group: 'Geography', id: 'datamap', label: 'Data map', icon: 'map', kind: 'map', words: 'choropleth shaded map countries data world',
      lines: [':::map', 'focus: world', 'shade: here | value=Value legend="Value"', 'caption: Data map.', '---', '| Country | Value |', '|---|---|', '| Brazil | 94 |', '| India | 76 |', '| Niger | 37 |', ':::'],
      starter: [':::map', 'focus: world', 'shade: here | value=Value', '---', '| Country | Value |', '|---|---|', '|  |  |', ':::'],
    },
    {
      group: 'Geography', id: 'locationmap', label: 'Location map', icon: 'map', kind: 'map', words: 'location map scale bar north arrow place study area',
      lines: [':::map', 'focus: Iceland', 'point: Reykjavik | Reykjavik | shape=star', 'scale: yes', 'north: yes', 'caption: Location map.', ':::'],
      starter: [':::map', 'scale: yes', 'north: yes', ':::'],
    },
  );
}
