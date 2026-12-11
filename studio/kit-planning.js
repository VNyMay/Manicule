const PLAN_MONEY = [
  { key: 'currency', label: 'Currency', type: 'text', placeholder: 'GBP, EUR, USD or $' },
  { key: 'locale', label: 'Number style', type: 'choice', choices: [['', 'Document language'], ['en', '1,234.50'], ['en-us', 'US'], ['en-in', 'India'], ['de', '1.234,50'], ['fr', '1 234,50'], ['de-ch', "1\u2019234.50"], ['nl', 'Dutch'], ['es', 'Spanish'], ['it', 'Italian'], ['pt', 'Portuguese'], ['pt-br', 'Brazilian'], ['sv', 'Swedish'], ['ja', 'Japanese']] },
];
const PLAN_STATUS = [['on track', 'On track'], ['at risk', 'At risk'], ['off track', 'Off track'], ['done', 'Done'], ['in progress', 'In progress'], ['not started', 'Not started'], ['on hold', 'On hold']];
const PLAN_SALE = (kind) => [
  { key: 'number', label: kind === 'invoice' ? 'Invoice no.' : kind === 'receipt' ? 'Receipt no.' : 'Quote no.', type: 'text', placeholder: 'INV-1001' },
  { key: 'date', label: 'Date', type: 'text', placeholder: 'today or 15 March 2027' },
  ...(kind === 'invoice' ? [{ key: 'due', label: 'Due', type: 'text', placeholder: '30 days' }, { key: 'paid', label: 'Already paid', type: 'text', placeholder: '0' }] : []),
  ...(kind === 'quotation' ? [{ key: 'valid', label: 'Valid for', type: 'text', placeholder: '30 days' }] : []),
  ...(kind === 'receipt' ? [{ key: 'method', label: 'Paid by', type: 'text', placeholder: 'Card' }] : []),
  { key: 'seller', label: 'From', type: 'text', placeholder: 'Your name or business' },
  { key: 'seller-address', label: 'Your address', type: 'text', placeholder: '4 Mill Lane, Leeds LS1 4AB' },
  { key: 'seller-details', label: 'Your details', type: 'text', placeholder: 'Tax number | email' },
  { key: 'buyer', label: kind === 'receipt' ? 'Received from' : 'To', type: 'text', placeholder: 'Customer' },
  { key: 'buyer-address', label: 'Their address', type: 'text', placeholder: '12 Quay Street, Bristol' },
  { key: 'tax', label: 'Tax rate', type: 'text', placeholder: '20%' },
  { key: 'tax-name', label: 'Tax name', type: 'text', placeholder: 'VAT, GST or Tax' },
  ...PLAN_MONEY,
  ...(kind === 'receipt' ? [] : [{ key: 'payment', label: 'Payment details', type: 'text', placeholder: 'Bank, account | reference' }]),
  { key: 'notes', label: 'Note', type: 'text', placeholder: 'Thank you' },
];

registerKit({
  group: 'Planning',
  words: 'plan planning project office work meeting schedule',
  kinds: [
    {
      kind: 'calendar',
      label: 'Month calendar',
      iconPath: 'M4 6h16v14H4zM4 10h16M8 3v5M16 3v5M8 14h.01M12 14h.01M16 14h.01',
      bodyTitle: 'Events',
      caption: false,
      layout: false,
      words: 'calendar month dates events diary planner year',
      hint: '12: Spring fair\n20-22: Conference',
      options: [
        { key: 'month', label: 'Month', type: 'text', placeholder: 'March 2027' },
        { key: 'start', label: 'Week starts', type: 'choice', choices: [['', 'Monday'], ['sunday', 'Sunday']] },
      ],
      template: [':::calendar', 'month: March 2027', '---', '3: Committee meeting', '12-14: Spring fair', '21: Clocks go forward', '28: Quiz night', ':::'],
    },
    {
      kind: 'timetable',
      label: 'Timetable',
      iconPath: 'M4 5h16v15H4zM4 9h16M9 5v15M14.5 5v15M10.5 11h2.5v5h-2.5z',
      bodyTitle: 'Sessions',
      caption: false,
      layout: false,
      words: 'timetable schedule rota shifts programme conference sessions rooms week grid classes',
      hint: 'Mon 09:00-10:30: Maths | Room 4',
      options: [
        { key: 'title', label: 'Title', type: 'text', placeholder: 'Open day' },
        { key: 'columns', label: 'Columns', type: 'text', placeholder: 'Mon, Tue, Wed or Hall, Room 2' },
        { key: 'step', label: 'Minutes a row', type: 'text', placeholder: 'auto' },
        { key: 'clock', label: 'Clock', type: 'choice', choices: [['', 'Auto'], ['24', '24 hour'], ['12', '12 hour']] },
      ],
      template: [':::timetable', 'title: Open day', '---', 'Hall 09:00-09:30: Welcome | Ana Silva', 'Hall 09:30-11:00: Keynote | Dr Lee', 'Room 2 09:30-10:30: Workshop A', 'Room 2 11:00-12:00: Workshop B | Raj', 'Hall 11:00-11:30: Coffee', 'Room 3 10:00-12:00: Advice clinic', ':::'],
    },
    {
      kind: 'agenda',
      label: 'Agenda',
      iconPath: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 7v5l3 2',
      bodyTitle: 'Items',
      caption: false,
      layout: false,
      words: 'agenda meeting programme order of business running order times',
      hint: 'Welcome | 5 | Chair',
      options: [
        { key: 'title', label: 'Title', type: 'text', placeholder: 'Committee meeting' },
        { key: 'date', label: 'Date', type: 'text', placeholder: '12 March 2027' },
        { key: 'start', label: 'Starts at', type: 'text', placeholder: '18:30' },
        { key: 'place', label: 'Place', type: 'text', placeholder: 'Village hall' },
      ],
      template: [':::agenda', 'title: Committee meeting', 'date: 12 March 2027', 'start: 18:30', 'place: Village hall', '---', 'Welcome and apologies | 5 | Chair', 'Minutes of the last meeting | 10', "Treasurer's report | 15 | Sam Lee", 'Break | 10', 'Summer fair | 20 | Raj Patel', 'Any other business | 10', ':::'],
    },
    {
      kind: 'milestones',
      label: 'Milestones',
      iconPath: 'M3 12h18M7 9l3 3-3 3-3-3zM17 9l3 3-3 3-3-3z',
      bodyTitle: 'Milestones',
      words: 'milestones key dates deadlines countdown progress timeline launch',
      hint: '2027-03-15: Pilot starts',
      options: [{ key: 'today', label: 'Today', type: 'text', placeholder: '2027-03-01' }],
      template: [':::milestones', 'caption: Key dates.', 'today: 2027-03-01', '---', '2027-01-15: Kick-off', '2027-02-20: Design signed off', '2027-04-10: Pilot opens', '2027-05-02: Feedback in', '2027-06-30: Launch', ':::'],
    },
    {
      kind: 'roadmap',
      label: 'Roadmap',
      iconPath: 'M4 6h9M8 12h12M4 18h7',
      bodyTitle: 'Lanes and items',
      words: 'roadmap quarters months product plan strategy lanes swimlanes',
      hint: '# Product\nMobile app: Q1-Q2',
      options: [{ key: 'periods', label: 'Periods', type: 'text', placeholder: 'Q1, Q2, Q3, Q4' }],
      template: [':::roadmap', 'caption: Roadmap for 2027.', '---', '# Product', 'Mobile app: Q1-Q2', 'Offline mode: Q3', 'Accessibility audit: Q2', '# Marketing', 'Brand refresh: Q1', 'Launch campaign: Q3-Q4', '# Support', 'Help centre: Q2-Q3', ':::'],
    },
    {
      kind: 'status',
      label: 'Project status',
      iconPath: 'M4 5h4v4H4zM11 7h9M6 13l2.3 4H3.7zM11 15h9',
      bodyTitle: 'Workstreams',
      layout: false,
      words: 'status report rag red amber green traffic light progress project health',
      hint: 'Website | on track | Design approved | Ana',
      template: [':::status', 'caption: Project status at 1 March.', '---', 'Website rebuild | on track | Design approved | Ana', 'Payments | at risk | Supplier two weeks late | Raj', 'Data migration | off track | Needs more testers | Lee', 'Training | done | | Sam', ':::'],
    },
    {
      kind: 'minutes',
      label: 'Meeting minutes',
      iconPath: 'M7 3h8l4 4v14H7zM10 11h6M10 15h6M15 3v4h4',
      bodyTitle: 'Items',
      caption: false,
      layout: false,
      words: 'minutes meeting notes record attendees apologies decisions actions committee board',
      hint: '# Summer fair\nDecision: Hire two marshals.\nAction: Raj | Book marshals | 30 March',
      options: [
        { key: 'title', label: 'Meeting', type: 'text', placeholder: 'Committee meeting' },
        { key: 'date', label: 'Date', type: 'text', placeholder: '12 March 2027' },
        { key: 'time', label: 'Time', type: 'text', placeholder: '18:30' },
        { key: 'place', label: 'Place', type: 'text', placeholder: 'Village hall' },
        { key: 'chair', label: 'Chair', type: 'text', placeholder: 'Name' },
        { key: 'present', label: 'Present', type: 'text', placeholder: 'Names, with commas' },
        { key: 'apologies', label: 'Apologies', type: 'text', placeholder: 'Names' },
        { key: 'next', label: 'Next meeting', type: 'text', placeholder: '9 April 2027, 18:30' },
      ],
      template: [':::minutes', 'title: Committee meeting', 'date: 12 March 2027', 'time: 18:30', 'place: Village hall', 'chair: Ana Silva', 'present: Ana Silva, Raj Patel, Lee Chen', 'apologies: Sam Okoro', '---', '# Minutes of the last meeting', 'Agreed as a true record.', '# Summer fair', 'Stalls are 80% booked. Parking needs a plan.', 'Decision: Hire two marshals for the day.', 'Action: Raj | Book marshals | 30 March 2027', ':::'],
    },
    {
      kind: 'actions',
      label: 'Action list',
      iconPath: 'M4 7l2 2 3-3M12 8h8M4 15l2 2 3-3M12 16h8',
      bodyTitle: 'Actions',
      layout: false,
      words: 'actions action items to do tasks owners due dates follow up tracker',
      hint: 'Book marshals | Raj | 30 March 2027 | done',
      options: [
        { key: 'as-of', label: 'Overdue as of', type: 'text', placeholder: '1 April 2027' },
        { key: 'sort', label: 'Order', type: 'choice', choices: [['', 'As written'], ['due', 'By due date'], ['owner', 'By owner']] },
      ],
      template: [':::actions', 'caption: Open actions.', 'as-of: 1 April 2027', '---', 'Book marshals | Raj | 30 March 2027 | done', 'Order banners | Lee | 15 April 2027', 'Draft budget | Ana | 20 March 2027', ':::'],
    },
    {
      kind: 'raci',
      label: 'RACI chart',
      icon: 'table',
      bodyTitle: 'Tasks',
      layout: false,
      words: 'raci responsibility responsible accountable consulted informed roles matrix chart',
      hint: 'Design | A | R | C | I',
      options: [{ key: 'roles', label: 'Roles', type: 'text', placeholder: 'Lead, Designer, Client' }],
      template: [':::raci', 'caption: Who does what.', 'roles: Lead, Designer, Developer, Client', '---', 'Brief | A | C | I | R', 'Design | A | R | C | C', 'Build | A | C | R | I', 'Sign-off | R | I | I | A', ':::'],
    },
    {
      kind: 'risks',
      label: 'Risk register',
      iconPath: 'M12 4 21 20H3zM12 10v4M12 17h.01',
      bodyTitle: 'Risks',
      layout: false,
      words: 'risk register log likelihood impact probability mitigation threats',
      hint: 'Supplier fails | 3 | 4 | Raj | Second supplier',
      options: [
        { key: 'scale', label: 'Scale', type: 'choice', choices: [['', '1 to 5'], ['3', '1 to 3']] },
        { key: 'sort', label: 'Highest first', type: 'switch' },
      ],
      template: [':::risks', 'caption: Risk register.', '---', 'Supplier fails to deliver | 3 | 4 | Raj | Second supplier on standby', 'Bad weather on the day | likely | moderate | Ana | Marquee booked', 'Low ticket sales | 2 | 3 | Lee | Early-bird offer', 'Key volunteer drops out | 4 | 5 | Ana | Train a deputy', ':::'],
    },
    {
      kind: 'riskmatrix',
      label: 'Risk matrix',
      iconPath: 'M4 4h16v16H4zM4 12h16M12 4v16M16 8h.01',
      bodyTitle: 'Risks',
      words: 'risk matrix heat map likelihood impact grid probability',
      hint: 'Supplier fails | 3 | 4',
      options: [{ key: 'scale', label: 'Scale', type: 'choice', choices: [['', '5 by 5'], ['3', '3 by 3']] }],
      template: [':::riskmatrix', 'caption: Risk matrix.', '---', 'Supplier fails to deliver | 3 | 4', 'Bad weather on the day | 4 | 3', 'Low ticket sales | 2 | 3', 'Key volunteer drops out | 4 | 5', ':::'],
    },
    {
      kind: 'issues',
      label: 'Issue log',
      iconPath: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 8v5M12 16h.01',
      bodyTitle: 'Issues',
      layout: false,
      words: 'issues issue log problems tracker bugs priority',
      hint: 'Venue double-booked | high | Ana | 2 March 2027 | open',
      template: [':::issues', 'caption: Issue log.', '---', 'Venue double-booked | high | Ana | 2 March 2027 | open', 'Printer quote too high | medium | Lee | 4 March 2027 | closed', 'Website form errors | low | Raj | 6 March 2027 | in progress', ':::'],
    },
    {
      kind: 'versions',
      label: 'Version history',
      iconPath: 'M4 12a8 8 0 1 0 2.3-5.6L4 9M4 4v5h5M12 8v4l2.5 2',
      bodyTitle: 'Versions',
      caption: false,
      layout: false,
      words: 'version history change log revisions document control amendments',
      hint: '1.1 | 3 February 2027 | Budget updated | Raj Patel',
      options: [{ key: 'title', label: 'Title', type: 'text', placeholder: 'Document history' }],
      template: [':::versions', '1.0 | 10 January 2027 | First issue | Ana Silva', '1.1 | 3 February 2027 | Budget updated after review | Raj Patel', ':::'],
    },
    {
      kind: 'decisions',
      label: 'Decision log',
      iconPath: 'M12 3v6M12 9l-6 6M12 9l6 6M6 15v5M18 15v5',
      bodyTitle: 'Decisions',
      layout: false,
      words: 'decision log record decisions made rationale governance',
      hint: '12 March 2027 | Hire two marshals | Committee | Safety advice',
      template: [':::decisions', 'caption: Decision log.', '---', '12 March 2027 | Hire two marshals | Committee | Safety advice from the council', '2 April 2027 | Move the fair to June | Chair | Venue only free then', ':::'],
    },
    {
      kind: 'okr',
      label: 'OKRs',
      iconPath: 'M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 7a5 5 0 1 0 0 10 5 5 0 0 0 0-10ZM12 11a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z',
      bodyTitle: 'Objectives and key results',
      caption: false,
      layout: false,
      words: 'okr okrs objectives key results goals targets progress',
      hint: '# Grow membership\nMembers | 120 | 150 | 138',
      options: [{ key: 'title', label: 'Title', type: 'text', placeholder: 'Goals for 2027' }],
      template: [':::okr', '# Grow membership', 'Members | 120 | 150 | 138', 'Retention | 70% | 85% | 80%', '# Better events', 'Average rating | 3.8 | 4.5 | 4.1', 'Events held | 0 | 10 | 10', ':::'],
    },
    {
      kind: 'kpi',
      label: 'KPIs',
      iconPath: 'M4 18l5-5 4 3 7-8M15 8h5v5',
      bodyTitle: 'Figures',
      caption: false,
      layout: false,
      words: 'kpi kpis key figures metrics highlights numbers change dashboard indicators performance',
      hint: 'Members | 138 | 120',
      options: [
        { key: 'period', label: 'Compared with', type: 'text', placeholder: 'on last year' },
        { key: 'title', label: 'Title', type: 'text', placeholder: '' },
      ],
      template: [':::kpi', 'period: on last year', '---', 'Members | 138 | 120', 'Revenue | \u00a312,400 | \u00a310,900', 'Complaints | 3 | 7 | lower', 'Retention | 80% | 78%', ':::'],
    },
  ],
});

registerKit({
  group: 'Money',
  words: 'money finance accounts amount total currency price cost',
  kinds: [
    {
      kind: 'budget',
      label: 'Budget',
      iconPath: 'M5 4h14v16H5zM8 8h8M8 12h8M8 16h4',
      bodyTitle: 'Lines',
      layout: false,
      words: 'budget plan spending income costs actual variance forecast household event project',
      hint: '# Income\nTicket sales | 4500 | 4820\n# Costs\nVenue | 1200 | 1350',
      options: [...PLAN_MONEY, { key: 'columns', label: 'Column names', type: 'text', placeholder: 'Budget, Actual' }],
      template: [':::budget', 'caption: Summer fair budget.', 'currency: GBP', '---', '# Income', 'Ticket sales | 4500 | 4820', 'Stall fees | 1200 | 1080', 'Grant | 1500 | 1500', '# Costs', 'Venue hire | 1200 | 1350', 'Catering | 1800 | 1640', 'Printing | 300 | 4 x 85', ':::'],
    },
    {
      kind: 'invoice',
      label: 'Invoice',
      iconPath: 'M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6M9 16h3',
      bodyTitle: 'Lines',
      caption: false,
      layout: false,
      words: 'invoice bill billing tax vat gst sales freelance client payment due',
      hint: 'Design work | 2 days | 450',
      options: PLAN_SALE('invoice'),
      template: [':::invoice', 'number: INV-1042', 'date: 15 March 2027', 'due: 30 days', 'currency: GBP', 'tax: 20%', 'tax-name: VAT', 'seller: Ada Studio', 'seller-address: 4 Mill Lane, Leeds LS1 4AB', 'buyer: Northwind Ltd', 'buyer-address: 12 Quay Street, Bristol BS1 4DJ', 'payment: Sort code 20-00-00, account 12345678 | Reference INV-1042', '---', 'Brand workshop | 2 days | 450', 'Logo artwork | 1 | 1200', 'Printed samples | 50 | 1.80', ':::'],
    },
    {
      kind: 'quotation',
      label: 'Quotation',
      iconPath: 'M7 3h8l4 4v14H7zM10 12h6M10 16h4M15 3v4h4',
      bodyTitle: 'Lines',
      caption: false,
      layout: false,
      words: 'quotation quote estimate proposal price offer tender',
      hint: 'Garden design | 1 | 900',
      options: PLAN_SALE('quotation'),
      template: [':::quotation', 'number: Q-207', 'date: 2 April 2027', 'valid: 30 days', 'currency: EUR', 'locale: nl', 'tax: 21%', 'tax-name: VAT', 'seller: Groen Gardens', 'buyer: Mr and Mrs Visser', '---', 'Garden design | 1 | 900', 'Paving | 24 m\u00b2 | 65', 'Planting | 1 | 1450', ':::'],
    },
    {
      kind: 'receipt',
      label: 'Receipt',
      iconPath: 'M6 3h12v18l-3-2-3 2-3-2-3 2zM9 10l2 2 4-4',
      bodyTitle: 'Lines',
      caption: false,
      layout: false,
      words: 'receipt paid payment proof purchase donation membership fee',
      hint: 'Annual membership | 1 | 40',
      options: PLAN_SALE('receipt'),
      template: [':::receipt', 'number: R-0091', 'date: 3 March 2027', 'method: Card', 'currency: USD', 'seller: Hilltop Running Club', 'buyer: Jo Bloggs', '---', 'Annual membership | 1 | 40', 'Club vest | 1 | 18', ':::'],
    },
    {
      kind: 'pricelist',
      label: 'Price list',
      iconPath: 'M3 12V4h8l10 10-8 8zM7.5 7.5h.01',
      bodyTitle: 'Prices',
      caption: false,
      layout: false,
      words: 'price list menu rates tariff services fees charges',
      hint: '# Haircuts\nCut and finish | 35',
      options: [
        { key: 'title', label: 'Title', type: 'text', placeholder: 'Prices' },
        { key: 'columns', label: 'Columns', type: 'choice', choices: [['', 'One'], ['2', 'Two']] },
        ...PLAN_MONEY,
      ],
      template: [':::pricelist', 'title: Prices', 'currency: GBP', '---', '# Haircuts', 'Cut and finish | 35', 'Children under 12 | 18 | Weekdays only', '# Colour', 'Full head | 70-95', 'Highlights | from 60', ':::'],
    },
    {
      kind: 'expenses',
      label: 'Expense claim',
      iconPath: 'M4 7h16v11H4zM4 11h16M15 15h2',
      bodyTitle: 'Expenses',
      caption: false,
      layout: false,
      words: 'expenses expense claim reimbursement mileage travel receipts',
      hint: '2 March 2027 | Train to Leeds | Travel | 46.80',
      options: [
        { key: 'name', label: 'Claimant', type: 'text', placeholder: 'Your name' },
        { key: 'period', label: 'Period', type: 'text', placeholder: 'March 2027' },
        { key: 'mileage', label: 'Mileage rate', type: 'text', placeholder: '0.45' },
        { key: 'unit', label: 'Distance in', type: 'choice', choices: [['', 'Miles'], ['km', 'Kilometres']] },
        { key: 'advance', label: 'Advance paid', type: 'text', placeholder: '0' },
        ...PLAN_MONEY,
      ],
      template: [':::expenses', 'name: Ana Silva', 'period: March 2027', 'currency: GBP', 'mileage: 0.45', '---', '2 March 2027 | Train to Leeds | Travel | 46.80', '5 March 2027 | Client lunch | Meals | 32.50', '9 March 2027 | Drive to the venue | Mileage | 84', ':::'],
    },
    {
      kind: 'pnl',
      label: 'Profit and loss',
      iconPath: 'M4 20V10M10 20V4M16 20v-8M3 20h18',
      bodyTitle: 'Lines',
      layout: false,
      words: 'profit loss income statement p&l accounts revenue gross operating net',
      hint: '# Revenue\nSales | 120000 | 98000',
      options: [...PLAN_MONEY, { key: 'years', label: 'Years', type: 'text', placeholder: '2026, 2025' }],
      template: [':::pnl', 'caption: Profit and loss account.', 'currency: GBP', 'years: 2026, 2025', '---', '# Revenue', 'Sales | 120000 | 98000', '# Cost of sales', 'Materials | 42000 | 35000', '# Expenses', 'Wages | 38000 | 33000', 'Rent | 12000 | 12000', '# Finance costs', 'Interest | 1500 | 1800', '# Tax', 'Corporation tax | 5000 | 3500', ':::'],
    },
    {
      kind: 'balancesheet',
      label: 'Balance sheet',
      iconPath: 'M12 4v16M5 20h14M6 8h12M6 8l-3 6h6zM18 8l-3 6h6z',
      bodyTitle: 'Lines',
      layout: false,
      words: 'balance sheet assets liabilities equity statement of financial position accounts',
      hint: '# Current assets\nCash | 12500 | 7200',
      options: [...PLAN_MONEY, { key: 'years', label: 'Years', type: 'text', placeholder: '2026, 2025' }],
      template: [':::balancesheet', 'caption: Balance sheet at 31 December.', 'currency: GBP', 'years: 2026, 2025', '---', '# Non-current assets', 'Equipment | 24000 | 28000', '# Current assets', 'Stock | 8000 | 6500', 'Cash | 18000 | 12000', '# Current liabilities', 'Creditors | 6000 | 5400', '# Non-current liabilities', 'Bank loan | 10000 | 12000', '# Equity', 'Share capital | 20000 | 20000', 'Retained profit | 14000 | 9100', ':::'],
    },
    {
      kind: 'loan',
      label: 'Loan repayments',
      iconPath: 'M3 10l9-6 9 6M5 10v8M9.5 10v8M14.5 10v8M19 10v8M3 20h18',
      hasBody: false,
      layout: false,
      words: 'loan mortgage repayment schedule amortisation amortization interest monthly payments car',
      options: [
        { key: 'amount', label: 'Amount', type: 'text', placeholder: '15000' },
        { key: 'rate', label: 'Interest a year %', type: 'text', placeholder: '6.5' },
        { key: 'term', label: 'Term', type: 'text', placeholder: '3 years or 36 months' },
        { key: 'frequency', label: 'Payments', type: 'choice', choices: [['', 'Monthly'], ['weekly', 'Weekly'], ['fortnightly', 'Fortnightly'], ['quarterly', 'Quarterly'], ['yearly', 'Yearly']] },
        { key: 'start', label: 'First payment', type: 'text', placeholder: 'January 2027' },
        { key: 'show', label: 'Show', type: 'choice', choices: [['', 'Auto'], ['all', 'Every payment'], ['yearly', 'Year by year']] },
        ...PLAN_MONEY,
      ],
      template: [':::loan', 'caption: Car loan repayments.', 'amount: 15000', 'rate: 6.5', 'term: 2 years', 'start: January 2027', 'currency: GBP', ':::'],
    },
  ],
});

registerKit({
  group: 'Business',
  kinds: [
    {
      kind: 'bmc',
      label: 'Business model canvas',
      iconPath: 'M3 5h18v14H3zM3 15h18M7.5 5v10M12 5v10M16.5 5v10M7.5 10h9',
      bodyTitle: 'Boxes',
      words: 'business model canvas bmc startup value proposition partners segments revenue',
      hint: 'Key partners: Flour mill; Local farms',
      template: [':::bmc', 'caption: Business model canvas.', '---', 'Key partners: Flour mill; Local farms', 'Key activities: Baking; Wholesale orders', 'Key resources: Ovens; Head baker', 'Value propositions: Bread baked before 7am; Cakes to order', 'Customer relationships: Loyalty card', 'Channels: Shop; Market stall', 'Customer segments: Local families; Cafes', 'Cost structure: Ingredients; Rent; Wages', 'Revenue streams: Shop sales; Wholesale', ':::'],
    },
    {
      kind: 'leancanvas',
      label: 'Lean canvas',
      iconPath: 'M3 5h18v14H3zM3 15h18M7.5 5v10M12 5v10M16.5 5v10M3 10h4.5M16.5 10H21',
      bodyTitle: 'Boxes',
      words: 'lean canvas startup problem solution unfair advantage metrics',
      hint: 'Problem: Paper forms get lost',
      template: [':::leancanvas', 'caption: Lean canvas.', '---', 'Problem: Clubs lose track of members; Paper forms get lost', 'Solution: One shared member list; Online renewals', 'Key metrics: Renewal rate', 'Unique value proposition: Run your club in ten minutes a week', 'Unfair advantage: Built with club secretaries', 'Channels: Sports associations', 'Customer segments: Volunteer-run clubs', 'Cost structure: Hosting; Support', 'Revenue streams: Yearly plan per club', ':::'],
    },
    {
      kind: 'eisenhower',
      label: 'Eisenhower matrix',
      iconPath: 'M4 4h16v16H4zM4 12h16M12 4v16',
      bodyTitle: 'Tasks',
      words: 'eisenhower matrix urgent important priorities do schedule delegate time management',
      hint: 'Do first: Finish the grant bid',
      template: [':::eisenhower', 'caption: This week.', '---', 'Do first: Finish the grant bid; Pay the venue deposit', 'Schedule: Plan the summer fair; Update the website', 'Delegate: Order raffle prizes', "Don't do: Redesign the logo", ':::'],
    },
    {
      kind: 'moscow',
      label: 'MoSCoW list',
      iconPath: 'M3 5h18v14H3zM7.5 5v14M12 5v14M16.5 5v14',
      bodyTitle: 'Groups',
      words: 'moscow must should could wont requirements priorities scope',
      hint: 'Must have: Pay online',
      template: [':::moscow', 'caption: Requirements.', '---', 'Must have: Book a pitch; Pay online; Email confirmation', 'Should have: Cancel and refund', 'Could have: Waiting list; Calendar export', "Won't have: Mobile app", ':::'],
    },
    {
      kind: 'persona',
      label: 'Persona',
      iconPath: 'M12 4a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM5 20a7 7 0 0 1 14 0',
      bodyTitle: 'Groups',
      caption: false,
      layout: false,
      words: 'persona user profile customer audience goals frustrations needs',
      hint: 'Goals: Spend less time on admin',
      options: [
        { key: 'name', label: 'Name', type: 'text', placeholder: 'Maya Patel' },
        { key: 'role', label: 'Role', type: 'text', placeholder: 'Club secretary' },
        { key: 'age', label: 'Age', type: 'text', placeholder: '42' },
        { key: 'location', label: 'Lives in', type: 'text', placeholder: 'Leeds' },
        { key: 'quote', label: 'Quote', type: 'text', placeholder: 'In their own words' },
        { key: 'photo', label: 'Photo', type: 'text', placeholder: 'images/maya.jpg' },
      ],
      template: [':::persona', 'name: Maya Patel', 'role: Club secretary', 'age: 42', 'location: Leeds', 'quote: I spend my Sunday evenings chasing renewals.', '---', 'Goals: Spend less time on admin; Keep members informed', 'Frustrations: Paper forms; Three different spreadsheets', 'Behaviours: Uses her phone for most tasks', 'Needs: One place for the member list', ':::'],
    },
    {
      kind: 'journeymap',
      label: 'Customer journey',
      iconPath: 'M3 17c3-6 6 2 9-4s6-2 9-6M3 21h18',
      bodyTitle: 'Rows',
      words: 'customer journey map experience stages touchpoints feelings pain points service design',
      hint: 'Doing: Sees a poster; Fills in the form\nFeeling: 1; -1',
      options: [{ key: 'stages', label: 'Stages', type: 'text', placeholder: 'Discover, Sign up, Use, Renew' }],
      template: [':::journeymap', 'caption: Joining the club.', 'stages: Discover, Sign up, First session, Renew', '---', 'Doing: Sees a poster; Fills in the form; Comes to a session; Pays again', 'Thinking: Is this for me?; Too many questions; Friendly people; Worth it', 'Feeling: 1; -1; 2; 1', 'Pain points: ; Long form; ; Price went up', 'Opportunities: Clearer poster; Shorter form; Buddy scheme; Loyalty discount', ':::'],
    },
    {
      kind: 'comparison',
      label: 'Feature comparison',
      iconPath: 'M4 7l2 2 3-3M4 16h5M14 7l2 2 3-3M14 16l2 2 3-3',
      bodyTitle: 'Features',
      layout: false,
      words: 'comparison compare competitors features ticks options products versus alternatives',
      hint: 'Offline mode | yes | no | partly',
      options: [
        { key: 'columns', label: 'Columns', type: 'text', placeholder: 'Us, Rival A, Rival B' },
        { key: 'highlight', label: 'Highlight', type: 'text', placeholder: 'Us' },
      ],
      template: [':::comparison', 'caption: How the options compare.', 'columns: Us, Rival A, Rival B', 'highlight: Us', '---', 'Price per month | \u00a39 | \u00a312 | \u00a37', 'Offline mode | yes | no | partly', 'Phone support | yes | yes | no', 'Free trial | 30 days | 14 days | no', ':::'],
    },
    {
      kind: 'pricing',
      label: 'Pricing table',
      iconPath: 'M12 3v18M16 7h-6a3 3 0 0 0 0 6h4a3 3 0 0 1 0 6H8',
      bodyTitle: 'Rows',
      caption: false,
      layout: false,
      words: 'pricing plans tiers packages subscription price table proposal',
      hint: 'Price | 9 | 29 | 79\nShared calendar | no | yes | yes',
      options: [
        { key: 'plans', label: 'Plans', type: 'text', placeholder: 'Basic, Standard, Premium' },
        { key: 'highlight', label: 'Highlight', type: 'text', placeholder: 'Standard' },
        { key: 'per', label: 'Price per', type: 'text', placeholder: 'month' },
        ...PLAN_MONEY,
      ],
      template: [':::pricing', 'plans: Solo, Team, Business', 'highlight: Team', 'per: month', 'currency: USD', '---', 'Price | 9 | 29 | 79', 'For | One person | Up to 5 people | Whole company', 'Projects | 3 | Unlimited | Unlimited', 'Shared calendar | no | yes | yes', 'Priority support | no | partly | yes', ':::'],
    },
    {
      kind: 'proscons',
      label: 'Pros and cons',
      iconPath: 'M4 9h6M7 6v6M14 15h6M12 3v18',
      bodyTitle: 'Points',
      caption: false,
      layout: false,
      words: 'pros cons advantages disadvantages for against weigh decision',
      hint: '+ Car park | 2\n- Higher rent | 3',
      options: [{ key: 'title', label: 'Question', type: 'text', placeholder: 'Move to the bigger hall?' }],
      template: [':::proscons', 'title: Move to the bigger hall?', '---', '+ Room for 200 people | 3', '+ Car park | 2', '- Rent is 40% higher | 3', '- Further from the station | 1', ':::'],
    },
    {
      kind: 'decisionmatrix',
      label: 'Decision matrix',
      iconPath: 'M3 5h18v14H3zM3 10h18M9 5v14M14 14l2 2 3-3',
      bodyTitle: 'Criteria',
      layout: false,
      words: 'decision matrix weighted scoring criteria options choose selection grid pugh',
      hint: 'Cost | 3 | 3 | 4 | 2',
      options: [
        { key: 'options', label: 'Options', type: 'text', placeholder: 'Town hall, School, Barn' },
        { key: 'scale', label: 'Scores out of', type: 'text', placeholder: '5' },
      ],
      template: [':::decisionmatrix', 'caption: Choosing a venue.', 'options: Town hall, School, Barn', 'scale: 5', '---', 'Cost | 3 | 3 | 4 | 2', 'Capacity | 2 | 4 | 3 | 5', 'Parking | 1 | 2 | 5 | 4', ':::'],
    },
    {
      kind: 'forcefield',
      label: 'Force-field analysis',
      iconPath: 'M3 8h7M8 6l2 2-2 2M21 16h-7M16 14l-2 2 2 2M12 3v18',
      bodyTitle: 'Forces',
      words: 'force field analysis lewin change driving restraining forces',
      hint: '+ Staff wellbeing | 4\n- Cost of extra staff | 2',
      options: [{ key: 'change', label: 'Change', type: 'text', placeholder: 'Move to a four-day week' }],
      template: [':::forcefield', 'caption: Force-field analysis.', 'change: Move to a four-day week', '---', '+ Staff wellbeing | 4', '+ Easier hiring | 3', '+ Lower energy bills | 2', '- Customer cover on Fridays | 4', '- Cost of extra staff | 2', ':::'],
    },
    {
      kind: 'scorecard',
      label: 'Balanced scorecard',
      iconPath: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
      bodyTitle: 'Objectives',
      layout: false,
      words: 'balanced scorecard perspectives financial customer internal learning growth measures targets',
      hint: '# Financial\nGrow revenue | Revenue growth | 10% | Online shop',
      template: [':::scorecard', 'caption: Balanced scorecard.', '---', '# Financial', 'Grow revenue | Revenue growth | 10% | Launch online shop', '# Customer', 'Keep customers | Repeat purchase rate | 60% | Loyalty card', '# Internal process', 'Faster delivery | Days from order to door | 2 | New courier', '# Learning and growth', 'Skilled team | Training hours a year | 20 | Monthly workshops', ':::'],
    },
  ],
});

registerKit({
  group: 'People',
  kinds: [
    {
      kind: 'contact',
      label: 'Contact card',
      iconPath: 'M4 5h16v14H4zM9 9.5a2 2 0 1 0 0 .01M6 16a3 3 0 0 1 6 0M14 10h4M14 14h4',
      hasBody: false,
      caption: false,
      layout: false,
      words: 'contact card details address phone email business card',
      options: [
        { key: 'name', label: 'Name', type: 'text', placeholder: 'Ana Silva' },
        { key: 'role', label: 'Role', type: 'text', placeholder: 'Events secretary' },
        { key: 'organisation', label: 'Organisation', type: 'text', placeholder: '' },
        { key: 'address', label: 'Address', type: 'text', placeholder: '4 Mill Lane | Leeds LS1 4AB' },
        { key: 'phone', label: 'Phone', type: 'text', placeholder: '' },
        { key: 'email', label: 'Email', type: 'text', placeholder: '' },
        { key: 'web', label: 'Website', type: 'text', placeholder: '' },
      ],
      template: [':::contact', 'name: Ana Silva', 'role: Events secretary', 'organisation: Hilltop Running Club', 'address: 4 Mill Lane | Leeds LS1 4AB', 'phone: 0113 496 0000', 'email: events@hilltop.example', ':::'],
    },
    {
      kind: 'team',
      label: 'Team list',
      iconPath: 'M9 8a3 3 0 1 0 0 .01M3 19a6 6 0 0 1 12 0M17 9a2.5 2.5 0 1 0 0 .01M16 14a5 5 0 0 1 5 5',
      bodyTitle: 'People',
      caption: false,
      layout: false,
      words: 'team list people staff roles committee members who is who contacts',
      hint: 'Ana Silva | Chair | ana@example.org',
      options: [{ key: 'columns', label: 'Columns', type: 'choice', choices: [['', 'Two'], ['1', 'One'], ['3', 'Three']] }],
      template: [':::team', 'Ana Silva | Chair | ana@hilltop.example', 'Raj Patel | Treasurer | raj@hilltop.example', 'Lee Chen | Secretary | lee@hilltop.example', 'Sam Okoro | Volunteers', ':::'],
    },
    {
      kind: 'jobdesc',
      label: 'Job description',
      iconPath: 'M4 8h16v11H4zM9 8V5h6v3M4 13h16',
      bodyTitle: 'Sections',
      caption: false,
      layout: false,
      words: 'job description role vacancy advert person specification recruitment hiring',
      hint: '# What you will do\n- Plan the events calendar',
      options: [
        { key: 'title', label: 'Job title', type: 'text', placeholder: 'Events coordinator' },
        { key: 'reports-to', label: 'Reports to', type: 'text', placeholder: '' },
        { key: 'location', label: 'Location', type: 'text', placeholder: '' },
        { key: 'hours', label: 'Hours', type: 'text', placeholder: '30 hours a week' },
        { key: 'contract', label: 'Contract', type: 'text', placeholder: 'Permanent' },
        { key: 'salary', label: 'Salary', type: 'text', placeholder: '' },
        { key: 'closing', label: 'Closing date', type: 'text', placeholder: '30 April 2027' },
      ],
      template: [':::jobdesc', 'title: Events coordinator', 'reports-to: Head of operations', 'location: Leeds', 'hours: 30 hours a week', 'closing: 30 April 2027', '---', '# About the role', 'You will plan and run our community events.', '# What you will do', '- Plan a yearly events calendar', '- Manage budgets and suppliers', '# What you bring', '- Two years running events', ':::'],
    },
    {
      kind: 'interview',
      label: 'Interview scorecard',
      iconPath: 'M4 5h16v11H9l-4 4v-4H4zM8 9h8M8 12h5',
      bodyTitle: 'Criteria',
      caption: false,
      layout: false,
      words: 'interview scorecard hiring candidate assessment criteria marks panel recruitment',
      hint: 'Communication | 2 | 4 | Clear and calm',
      options: [
        { key: 'candidate', label: 'Candidate', type: 'text', placeholder: 'Leave empty to fill in by hand' },
        { key: 'role', label: 'Role', type: 'text', placeholder: '' },
        { key: 'interviewer', label: 'Interviewer', type: 'text', placeholder: '' },
        { key: 'date', label: 'Date', type: 'text', placeholder: '' },
        { key: 'scale', label: 'Scores out of', type: 'number', min: 2, max: 10, value: '5' },
      ],
      template: [':::interview', 'role: Events coordinator', '---', 'Communication | 2', 'Planning and organisation | 2', 'Teamwork | 1', 'Knowledge of the sector | 1', ':::'],
    },
  ],
});

function planPipeKind({ fields, add, sample, section = '', lead = '' }) {
  const keyed = fields.filter((field) => field.key);
  const types = { item: lead ? { depth: 1, fields } : { fields } };
  if (section) types.section = lead ? { cls: 'heading', group: true, child: 'item', childLabel: lead, enter: 'item', fields: [{ key: 'name', placeholder: section, grow: 1 }] } : { cls: 'heading', fields: [{ key: 'name', placeholder: section, grow: 1 }] };
  return {
    ...(lead ? { lead: 'section' } : {}),
    types,
    add,
    sample,
    blank(type) {
      if (type === 'section') return { type: 'section', name: '' };
      const item = { type: 'item' };
      keyed.forEach((field) => {
        item[field.key] = field.kind === 'choice' ? field.choices[0][0] : '';
      });
      return item;
    },
    read(lines) {
      return lines.filter((line) => line.trim()).map((line) => {
        if (rowComment(line) || /^\s/.test(line)) return rowRaw(line);
        if (section && /^#/.test(line.trim())) return { type: 'section', name: line.trim().replace(/^#+\s*/, '') };
        const parts = line.split('|').map((part) => part.trim());
        if (parts.length > keyed.length || !parts[0]) return rowRaw(line);
        const item = { type: 'item' };
        keyed.forEach((field, index) => {
          item[field.key] = parts[field.at ?? index] ?? '';
        });
        return item;
      });
    },
    write(items) {
      return items.map((item) => {
        if (item.type === 'section') return `# ${item.name.trim()}`;
        if (item.type !== 'item') return rowWriteRaw(item);
        const values = [];
        keyed.forEach((field, index) => {
          values[field.at ?? index] = String(item[field.key] ?? '').trim();
        });
        while (values.length > 1 && !values[values.length - 1]) values.pop();
        return values.join(' | ');
      });
    },
  };
}

function planSignKind(placeholder, weight) {
  return regexKind({
    fields: [
      { key: 'sign', kind: 'choice', choices: [['+', '+'], ['-', '\u2212']], size: 'xs', label: '' },
      { key: 'text', placeholder, grow: 4, label: 'Point' },
      { key: 'weight', placeholder: '1 to 5', size: 's', optional: true, label: weight },
    ],
    pattern: (text) => {
      const match = text.match(/^([+-])\s*([^|]*?)\s*(?:\|\s*(.*))?$/);
      return match ? { sign: match[1], text: match[2], weight: match[3] || '' } : null;
    },
    build: (item) => `${item.sign} ${item.text}${String(item.weight).trim() ? ` | ${String(item.weight).trim()}` : ''}`,
    add: [{ type: 'item', label: 'Point' }],
    sample: { type: 'item', sign: '-', text: 'Longer walk', weight: '1' },
  });
}

function planMinutesKind() {
  const read = (line) => {
    const text = line.trim();
    if (/^#/.test(text)) return { type: 'section', name: text.replace(/^#+\s*/, '') };
    const decision = text.match(/^decision\s*:\s*(.*)$/i);
    if (decision) return { type: 'decision', text: decision[1] };
    const action = text.match(/^action\s*:\s*(.*)$/i);
    if (action) {
      const parts = action[1].split('|').map((part) => part.trim());
      if (parts.length === 1) return { type: 'action', owner: '', task: parts[0], due: '' };
      if (parts.length <= 3) return { type: 'action', owner: parts[0], task: parts[1] || '', due: parts[2] || '' };
      return null;
    }
    return { type: 'text', text };
  };
  return {
    types: {
      section: { cls: 'heading', fields: [{ key: 'name', placeholder: 'Agenda item', grow: 1 }] },
      text: { fields: [{ key: 'text', placeholder: 'What was said', grow: 1 }] },
      decision: { fields: [{ sep: 'Decision' }, { key: 'text', placeholder: 'What was decided', grow: 1 }] },
      action: { fields: [{ sep: 'Action' }, { key: 'owner', placeholder: 'Who', size: 'm' }, { key: 'task', placeholder: 'What', line: true }, { key: 'due', placeholder: 'By when', size: 'm', optional: true }] },
    },
    add: [{ type: 'section', label: 'Item' }, { type: 'text', label: 'Note' }, { type: 'decision', label: 'Decision' }, { type: 'action', label: 'Action' }],
    sample: [{ type: 'section', name: 'Any other business' }, { type: 'decision', text: 'Meet monthly' }, { type: 'action', owner: 'Sam', task: 'Send the dates', due: '1 May' }],
    blank: (type) => (type === 'action' ? { type, owner: '', task: '', due: '' } : type === 'section' ? { type, name: '' } : { type, text: '' }),
    read(lines) {
      return lines.filter((line) => line.trim()).map((line) => (rowComment(line) ? rowRaw(line) : read(line) || rowRaw(line)));
    },
    write(items) {
      return items.map((item) => {
        if (item.type === 'section') return `# ${item.name.trim()}`;
        if (item.type === 'text') return item.text.trim();
        if (item.type === 'decision') return `Decision: ${item.text.trim()}`;
        if (item.type === 'action') {
          const parts = [item.owner, item.task, item.due].map((part) => String(part || '').trim());
          if (!parts[2]) parts.pop();
          return `Action: ${parts[0] ? parts.join(' | ') : parts[1]}`;
        }
        return rowWriteRaw(item);
      });
    },
  };
}

function planJobKind() {
  return {
    types: {
      section: { cls: 'heading', fields: [{ key: 'name', placeholder: 'Section', grow: 1 }] },
      point: { fields: [{ sep: '\u2022' }, { key: 'text', placeholder: 'Point', grow: 1 }] },
      text: { fields: [{ key: 'text', placeholder: 'Paragraph', grow: 1 }] },
    },
    add: [{ type: 'section', label: 'Section' }, { type: 'point', label: 'Point' }, { type: 'text', label: 'Paragraph' }],
    sample: [{ type: 'section', name: 'Benefits' }, { type: 'point', text: 'Flexible hours' }],
    blank: (type) => (type === 'section' ? { type, name: '' } : { type, text: '' }),
    read(lines) {
      return lines.filter((line) => line.trim()).map((line) => {
        const text = line.trim();
        if (rowComment(line)) return rowRaw(line);
        if (/^#/.test(text)) return { type: 'section', name: text.replace(/^#+\s*/, '') };
        const bullet = text.match(/^[-*\u2022]\s+(.*)$/);
        return bullet ? { type: 'point', text: bullet[1] } : { type: 'text', text };
      });
    },
    write(items) {
      return items.map((item) => {
        if (item.type === 'section') return `# ${item.name.trim()}`;
        if (item.type === 'point') return `- ${item.text.trim()}`;
        if (item.type === 'text') return item.text.trim();
        return rowWriteRaw(item);
      });
    },
  };
}

function planTimeKind() {
  return regexKind({
    fields: [
      { key: 'col', placeholder: 'Mon or Room 2', grow: 2, label: 'Column' },
      { key: 'from', placeholder: '09:00', size: 's', label: 'From' },
      { key: 'to', placeholder: '10:30', size: 's', label: 'To' },
      { key: 'what', placeholder: 'Session', line: true },
      { key: 'note', placeholder: 'Room or leader', optional: true, line: true },
    ],
    pattern: (text) => {
      const match = text.match(/^(.+?)\s+(\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm)?)\s*(?:-|\u2013|to)\s*(\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm)?)\s*:\s*([^|]*?)\s*(?:\|\s*(.*))?$/i);
      return match ? { col: match[1], from: match[2], to: match[3], what: match[4], note: match[5] || '' } : null;
    },
    build: (item) => `${item.col.trim()} ${item.from.trim()}-${item.to.trim()}: ${item.what.trim()}${String(item.note).trim() ? ` | ${String(item.note).trim()}` : ''}`,
    add: [{ type: 'item', label: 'Session' }],
    sample: { type: 'item', col: 'Hall', from: '12:00', to: '13:00', what: 'Lunch', note: '' },
  });
}

function planRowKinds() {
  const text = (key, placeholder, label, more = {}) => ({ key, placeholder, label, ...more });
  const optional = { optional: true };
  const value = (key, label) => text(key, label, label, { size: 'm', optional: true });
  const choice = (key, label, choices) => ({ key, kind: 'choice', choices, label, size: 'm', optional: true });
  const values = (count, label) => Array.from({ length: count }, (_, index) => text(`v${index + 1}`, label, '', { size: 'xs', optional: true }));
  const status = [['', 'Open'], ['done', 'Done'], ['in progress', 'In progress'], ['on hold', 'On hold']];
  return {
    calendar: pairKind({ left: { placeholder: '12 or 12-14', size: 'm', grow: 0, label: 'Day' }, right: { placeholder: 'Event', label: 'Event' }, add: [{ type: 'item', label: 'Event' }], sample: { type: 'item', a: '30', b: 'Planning day' } }),
    timetable: planTimeKind(),
    agenda: planPipeKind({ fields: [text('item', 'Item', 'Item', { grow: 3 }), text('minutes', 'Min', 'Minutes', { size: 'xs', optional: true }), text('lead', 'Who', 'Lead', { size: 'm', optional: true })], add: [{ type: 'item', label: 'Item' }], sample: { type: 'item', item: 'Close', minutes: '5', lead: '' } }),
    milestones: pairKind({ left: { placeholder: '2027-03-15', size: 'm', grow: 0, label: 'Date' }, right: { placeholder: 'Milestone', label: 'Milestone' }, add: [{ type: 'item', label: 'Milestone' }], sample: { type: 'item', a: '2027-07-30', b: 'Review' } }),
    roadmap: pairKind({
      left: { placeholder: 'Item', grow: 3, label: 'Item' },
      right: { placeholder: 'Q1-Q2', grow: 1, label: 'When' },
      add: [{ type: 'item', label: 'Item' }, { type: 'section', label: 'Lane' }],
      sample: { type: 'item', a: 'Pricing page', b: 'Q4' },
      extraTypes: { section: { cls: 'heading', fields: [{ key: 'name', placeholder: 'Lane', grow: 1 }], make: () => ({ type: 'section', name: '' }) } },
      readExtra: (line) => (/^\s*#/.test(line) ? { type: 'section', name: line.trim().replace(/^#+\s*/, '') } : null),
      writeExtra: (item) => `# ${item.name}`,
    }),
    status: planPipeKind({ fields: [text('name', 'Workstream', 'Workstream', { grow: 2 }), { ...choice('status', 'Status', PLAN_STATUS), optional: false }, { ...value('owner', 'Owner'), at: 3 }, text('notes', 'Notes', 'Notes', { line: true, optional: true, at: 2 })], add: [{ type: 'item', label: 'Workstream' }], sample: { type: 'item', name: 'Launch', status: 'at risk', notes: 'Date may slip', owner: 'Ana' } }),
    minutes: planMinutesKind(),
    actions: planPipeKind({ fields: [text('action', 'Action', 'Action', { line: true }), value('owner', 'Owner'), value('due', 'Due'), choice('status', 'Status', status)], add: [{ type: 'item', label: 'Action' }], sample: { type: 'item', action: 'Send the report', owner: 'Lee', due: '1 May 2027', status: '' } }),
    raci: planPipeKind({ fields: [text('task', 'Task', 'Task', { line: true }), ...values(6, 'R')], add: [{ type: 'item', label: 'Task' }], sample: { type: 'item', task: 'Launch', v1: 'A', v2: 'R', v3: 'C', v4: 'I' } }),
    risks: planPipeKind({ fields: [text('risk', 'Risk', 'Risk', { line: true }), text('chance', '1-5', 'Likely', { size: 'xs', optional: true }), text('impact', '1-5', 'Impact', { size: 'xs', optional: true }), value('owner', 'Owner'), text('plan', 'Response', 'Response', { line: true, optional: true })], add: [{ type: 'item', label: 'Risk' }], sample: { type: 'item', risk: 'Power cut', chance: '1', impact: '4', owner: 'Raj', plan: 'Generator' } }),
    riskmatrix: planPipeKind({ fields: [text('risk', 'Risk', 'Risk', { grow: 3 }), text('chance', '1-5', 'Likely', { size: 'xs', optional: true }), text('impact', '1-5', 'Impact', { size: 'xs', optional: true })], add: [{ type: 'item', label: 'Risk' }], sample: { type: 'item', risk: 'Power cut', chance: '1', impact: '4' } }),
    issues: planPipeKind({ fields: [text('issue', 'Issue', 'Issue', { line: true }), choice('priority', 'Priority', [['', 'None'], ['high', 'High'], ['medium', 'Medium'], ['low', 'Low']]), value('owner', 'Owner'), value('raised', 'Raised'), choice('status', 'Status', [['', 'Open'], ['in progress', 'In progress'], ['on hold', 'On hold'], ['closed', 'Closed']])], add: [{ type: 'item', label: 'Issue' }], sample: { type: 'item', issue: 'Wrong date on poster', priority: 'low', owner: 'Lee', raised: '8 March 2027', status: '' } }),
    versions: planPipeKind({ fields: [text('version', '1.0', 'Version', { size: 's' }), value('date', 'Date'), { ...value('by', 'By'), at: 3 }, text('changes', 'Changes', 'Changes', { line: true, optional: true, at: 2 })], add: [{ type: 'item', label: 'Version' }], sample: { type: 'item', version: '1.2', date: '1 March 2027', changes: 'New risks', by: 'Lee' } }),
    decisions: planPipeKind({ fields: [text('date', 'Date', 'Date', { grow: 1 }), text('decision', 'Decision', 'Decision', { line: true }), value('by', 'Made by'), text('reason', 'Reason', 'Reason', { line: true, optional: true })], add: [{ type: 'item', label: 'Decision' }], sample: { type: 'item', date: '1 May 2027', decision: 'Close the waiting list', by: 'Chair', reason: '' } }),
    okr: planPipeKind({ section: 'Objective', lead: 'Key result', fields: [text('kr', 'Key result', 'Key result', { grow: 3 }), text('start', 'Start or %', 'Start', { size: 'xs', optional: true }), text('target', 'Target', 'Target', { size: 'xs', optional: true }), text('now', 'Now', 'Now', { size: 'xs', optional: true })], add: [{ type: 'section', label: 'Objective' }], sample: [{ type: 'section', name: 'Grow the team' }, { type: 'item', kr: 'Volunteers', start: '10', target: '25', now: '18' }] }),
    kpi: planPipeKind({ fields: [text('name', 'Name', 'Name', { grow: 2 }), text('value', 'Value', 'Value', { size: 's' }), text('before', 'Before', 'Before', { size: 's', optional: true }), choice('better', 'Better when', [['', 'Higher'], ['lower', 'Lower']])], add: [{ type: 'item', label: 'Figure' }], sample: { type: 'item', name: 'Volunteers', value: '25', before: '18', better: '' } }),
    budget: planPipeKind({ section: 'Group', fields: [text('item', 'Item', 'Item', { grow: 3 }), text('plan', 'Amount', 'Budget', { size: 's' }), text('actual', 'Actual', 'Actual', { size: 's', optional: true })], add: [{ type: 'item', label: 'Line' }, { type: 'section', label: 'Group' }], sample: { type: 'item', item: 'Raffle', plan: '200', actual: '' } }),
    invoice: planPipeKind({ fields: [text('item', 'Description', 'Description', { grow: 3 }), text('qty', '1', 'Qty', { size: 'xs' }), text('price', 'Price', 'Price', { size: 's', optional: true }), text('tax', '%', 'Tax', { size: 'xs', optional: true })], add: [{ type: 'item', label: 'Line' }], sample: { type: 'item', item: 'Delivery', qty: '1', price: '15', tax: '' } }),
    pricelist: planPipeKind({ section: 'Section', fields: [text('name', 'Name', 'Name', { grow: 3 }), text('price', '35 or 70-95', 'Price', { size: 's', optional: true }), text('note', 'Note', 'Note', { line: true, optional: true })], add: [{ type: 'item', label: 'Price' }, { type: 'section', label: 'Section' }], sample: { type: 'item', name: 'Fringe trim', price: '8', note: '' } }),
    expenses: planPipeKind({ fields: [text('date', 'Date', 'Date', { grow: 1 }), text('what', 'Description', 'Description', { line: true, optional: true }), text('kind', 'Travel', 'Category', { size: 'm', optional: true, suggest: ['Travel', 'Meals', 'Mileage', 'Hotel', 'Supplies', 'Other'] }), text('amount', 'Amount', 'Amount', { size: 's', optional: true })], add: [{ type: 'item', label: 'Expense' }], sample: { type: 'item', date: '12 March 2027', what: 'Parking', kind: 'Travel', amount: '6' } }),
    pnl: planPipeKind({ section: 'Group', lead: 'Line', fields: [text('item', 'Item', 'Item', { grow: 3 }), text('a', 'This year', 'This year', { size: 's' }), text('b', 'Last year', 'Last year', { size: 's', optional: true })], add: [{ type: 'section', label: 'Group' }], sample: [{ type: 'section', name: 'Other income' }, { type: 'item', item: 'Insurance claim', a: '900', b: '850' }] }),
    balancesheet: planPipeKind({ section: 'Group', lead: 'Line', fields: [text('item', 'Item', 'Item', { grow: 3 }), text('a', 'This year', 'This year', { size: 's' }), text('b', 'Last year', 'Last year', { size: 's', optional: true })], add: [{ type: 'section', label: 'Group' }], sample: [{ type: 'section', name: 'Current assets' }, { type: 'item', item: 'Prepayments', a: '500', b: '500' }] }),
    bmc: boxKind({ titles: ['Key partners', 'Key activities', 'Key resources', 'Value propositions', 'Customer relationships', 'Channels', 'Customer segments', 'Cost structure', 'Revenue streams'], inline: true, addBox: 'Box', sample: [{ type: 'point', depth: 1, text: 'Pop-up shop', mark: '- ' }] }),
    leancanvas: boxKind({ titles: ['Problem', 'Solution', 'Key metrics', 'Unique value proposition', 'Unfair advantage', 'Channels', 'Customer segments', 'Cost structure', 'Revenue streams'], inline: true, addBox: 'Box', sample: [{ type: 'point', depth: 1, text: 'Referrals', mark: '- ' }] }),
    eisenhower: boxKind({ titles: ['Do first', 'Schedule', 'Delegate', "Don't do"], inline: true, addBox: 'Box', pointPlaceholder: 'Task', sample: [{ type: 'point', depth: 1, text: 'Reply to Sam', mark: '- ' }] }),
    moscow: boxKind({ titles: ['Must have', 'Should have', 'Could have', "Won't have"], inline: true, addBox: 'Group', pointPlaceholder: 'Requirement', sample: [{ type: 'point', depth: 1, text: 'Dark mode', mark: '- ' }] }),
    persona: boxKind({ titles: ['Goals', 'Frustrations', 'Behaviours', 'Needs', 'Motivations'], inline: true, addBox: 'Group', sample: [{ type: 'point', depth: 1, text: 'Reads on the bus', mark: '- ' }] }),
    journeymap: pairKind({ left: { placeholder: 'Row', grow: 1, label: 'Row', suggest: ['Doing', 'Thinking', 'Feeling', 'Pain points', 'Opportunities', 'Touchpoints'] }, right: { placeholder: 'Stage one; stage two; stage three', grow: 4, label: 'One part per stage, split by ;' }, add: [{ type: 'item', label: 'Row' }], sample: { type: 'item', a: 'Touchpoints', b: 'Poster; Website; Hall; Email' } }),
    comparison: planPipeKind({ fields: [text('name', 'Feature', 'Feature', { line: true }), ...values(6, 'yes')], add: [{ type: 'item', label: 'Feature' }], sample: { type: 'item', name: 'Export to PDF', v1: 'yes', v2: 'no', v3: 'yes' } }),
    pricing: planPipeKind({ fields: [text('name', 'Price, For or a feature', 'Row', { line: true }), ...values(6, '')], add: [{ type: 'item', label: 'Row' }], sample: { type: 'item', name: 'API access', v1: 'no', v2: 'no', v3: 'yes' } }),
    proscons: planSignKind('Pro or con', 'Weight'),
    decisionmatrix: planPipeKind({ fields: [text('name', 'Criterion', 'Criterion', { line: true }), text('weight', '1', 'Weight', { size: 'xs' }), ...values(6, '0')], add: [{ type: 'item', label: 'Criterion' }], sample: { type: 'item', name: 'Access', weight: '2', v1: '3', v2: '5', v3: '1' } }),
    forcefield: planSignKind('Force', 'Strength'),
    scorecard: planPipeKind({ section: 'Perspective', fields: [text('objective', 'Objective', 'Objective', { grow: 2 }), text('measure', 'Measure', 'Measure', { grow: 2, optional: true }), text('target', 'Target', 'Target', { size: 's', optional: true }), text('initiative', 'Initiative', 'Initiative', { line: true, optional: true })], add: [{ type: 'item', label: 'Objective' }, { type: 'section', label: 'Perspective' }], sample: { type: 'item', objective: 'Fewer returns', measure: 'Return rate', target: '3%', initiative: 'Better photos' } }),
    team: planPipeKind({ fields: [text('name', 'Name', 'Name', { grow: 2 }), value('role', 'Role'), text('email', 'Email', 'Email', { grow: 2, optional: true }), value('phone', 'Phone')], add: [{ type: 'item', label: 'Person' }], sample: { type: 'item', name: 'Jo Bloggs', role: 'Coach', email: '', phone: '' } }),
    jobdesc: planJobKind(),
    interview: planPipeKind({ fields: [text('name', 'Criterion', 'Criterion', { grow: 3 }), text('weight', '1', 'Weight', { size: 'xs', optional: true }), text('score', '', 'Score', { size: 'xs', optional: true }), text('note', 'Note', 'Notes', { line: true, optional: true })], add: [{ type: 'item', label: 'Criterion' }], sample: { type: 'item', name: 'Problem solving', weight: '1', score: '', note: '' } }),
  };
}

if (typeof ROW_KINDS !== 'undefined' && typeof pairKind === 'function') {
  const made = planRowKinds();
  made.quotation = made.invoice;
  made.receipt = made.invoice;
  Object.assign(ROW_KINDS, made);
}

if (typeof HELP !== 'undefined') {
  Object.assign(HELP, {
    calendar: ['A month on one page with your events in the days.', 'Set the month, then add days like 12 or 12-14 with what happens.'],
    timetable: ['A grid of sessions by day or room and time.', 'Add sessions with a column, a start and end time and what it is.'],
    agenda: ['A meeting agenda with each item\u2019s start time worked out.', 'Set the start time, then add items with their minutes and who leads them.'],
    milestones: ['Key dates on a real time scale, done and still to come.', 'Add dates with what happens. Set Today to mark what is done.'],
    roadmap: ['Work planned by quarter or month, in lanes.', 'Add lanes, then items with the periods they run, like Q1-Q2.'],
    status: ['Where each part of a project stands, readable in black and white.', 'Add workstreams with on track, at risk, off track or done.'],
    minutes: ['Meeting minutes with decisions and an action table at the end.', 'Fill in who was there, then add items, notes, decisions and actions.'],
    actions: ['Actions with owners and due dates, overdue ones marked.', 'Add each action with its owner and due date. Set a date to see what is overdue.'],
    raci: ['Who is Responsible, Accountable, Consulted and Informed for each task.', 'Name the roles, then give each task a letter for every role.'],
    risks: ['A risk register with scores and ratings worked out.', 'Add each risk with its likelihood and impact from 1 to 5, an owner and a response.'],
    riskmatrix: ['Risks placed on a likelihood by impact grid.', 'Add each risk with its likelihood and impact from 1 to 5.'],
    issues: ['A log of open and closed issues.', 'Add each issue with a priority, owner, date raised and status.'],
    versions: ['A version history for the front of a document.', 'Add each version with its date, what changed and who changed it.'],
    decisions: ['A numbered log of decisions and why they were made.', 'Add the date, the decision, who made it and the reason.'],
    okr: ['Objectives with key results and progress worked out.', 'Add an objective, then key results with start, target and where you are now.'],
    kpi: ['A row of key figures with the change since last time.', 'Add each figure with its value now and before.'],
    budget: ['A budget with group totals, actuals and variances worked out.', 'Add groups such as Income and Costs, then lines with the budget and the actual.'],
    invoice: ['An invoice with line totals, tax and the amount due worked out.', 'Fill in who it is from and to, then add lines with quantity and price.'],
    quotation: ['A quotation with totals and the date it is valid until.', 'Fill in who it is for, then add lines with quantity and price.'],
    receipt: ['A receipt for a payment.', 'Fill in who paid and how, then add what was paid for.'],
    pricelist: ['A price list with dotted leaders, sections and notes.', 'Add sections and items with prices. Ranges like 70-95 work.'],
    expenses: ['An expense claim with totals and mileage worked out.', 'Add each expense with its date, category and amount. Mileage lines take a distance.'],
    pnl: ['A profit and loss account with gross, operating and net profit worked out.', 'Add groups such as Revenue, Cost of sales and Expenses, then lines with figures for each year.'],
    balancesheet: ['A balance sheet that totals itself and checks that it balances.', 'Add groups such as Current assets and Equity, then lines with figures for each year.'],
    loan: ['A repayment schedule worked out from the amount, rate and term.', 'Set the amount, the yearly interest rate and the term.'],
    bmc: ['The nine boxes of a business model canvas.', 'Add each box with its points separated by semicolons.'],
    leancanvas: ['A lean canvas for a new idea.', 'Add each box with its points separated by semicolons.'],
    eisenhower: ['Tasks sorted by urgent and important.', 'Add tasks to Do first, Schedule, Delegate and Don\u2019t do.'],
    moscow: ['Requirements sorted into must, should, could and won\u2019t have.', 'Add each group with its points separated by semicolons.'],
    persona: ['A profile of a typical user or customer.', 'Fill in who they are, then add groups such as Goals and Frustrations.'],
    journeymap: ['A customer journey across stages, with a line for how they feel.', 'Name the stages, then add rows with one part per stage. Feeling takes -2 to 2.'],
    comparison: ['Options side by side with ticks, dashes and half marks.', 'Name the columns, then add features with yes, no, partly or text.'],
    pricing: ['Plans side by side with their prices and what they include.', 'Name the plans, add a Price row, then features with yes or no.'],
    proscons: ['Pros and cons side by side, with weights added up.', 'Start pros with + and cons with -. A weight after | is optional.'],
    decisionmatrix: ['Options scored against weighted criteria, totals and ranks worked out.', 'Name the options, then add criteria with a weight and a score for each option.'],
    forcefield: ['Forces for and against a change, drawn to their strength.', 'Start forces for the change with + and against it with -, with a strength from 1 to 5.'],
    scorecard: ['Objectives, measures, targets and initiatives by perspective.', 'Add perspectives such as Financial, then objectives under each.'],
    contact: ['A contact card with name, role and how to get in touch.', 'Fill in the details you want to show.'],
    team: ['People and their roles, in columns.', 'Add each person with their role and contact details.'],
    jobdesc: ['A job description with the key facts and sections of points.', 'Fill in the job facts, then add sections with points.'],
    interview: ['An interview scorecard, blank to fill in by hand or scored with totals.', 'Add criteria with weights. Add scores to total them, or leave them empty for a paper form.'],
  });
}

if (typeof GUIDE !== 'undefined') {
  Object.assign(GUIDE, {
    invoice: {
      intro: 'Fill in the details in Options, then add one line for each item.',
      items: [
        ['Brand workshop | 2 days | 450', 'Description, quantity (a unit is fine) and unit price.'],
        ['Logo artwork | 1200', 'Description and amount, when there is no quantity.'],
        ['Delivery | 1 | 15 | 0', 'A fourth part sets the tax rate for that line.'],
      ],
      tips: ['Amounts can be sums like 4 x 85.', 'Due takes a date or a number of days, like 30 days.', 'Already paid adds the amount still due.'],
      example: 'Brand workshop | 2 days | 450\nLogo artwork | 1 | 1200\nPrinted samples | 50 | 1.80',
    },
    budget: {
      intro: 'Add groups with # and lines with the budget and, when you know it, the actual.',
      items: [
        ['# Income', 'A group. Income, revenue, sales, grants and similar names count as money in.'],
        ['Ticket sales | 4500 | 4820', 'Budget, then actual. Variance is worked out and marked F or A.'],
      ],
      tips: ['With income and cost groups, the last line is the surplus or deficit.', 'Amounts can be sums like 4 x 85.'],
      example: '# Income\nTicket sales | 4500 | 4820\n# Costs\nVenue hire | 1200 | 1350',
    },
    timetable: {
      intro: 'One line for each session: the column, the start and end time, then what it is.',
      items: [
        ['Mon 09:00-10:30: Maths | Room 4', 'Column, times, the session and a note.'],
        ['Mon, Wed 11:00-12:00: Lab', 'One session in two columns.'],
      ],
      tips: ['Columns are sorted Monday to Sunday when they are days.', 'Set Columns to choose the order yourself.'],
      example: 'Hall 09:00-09:30: Welcome\nHall 09:30-11:00: Keynote | Dr Lee\nRoom 2 09:30-10:30: Workshop A',
    },
    minutes: {
      intro: 'Fill in the meeting details, then add each agenda item with # and what happened under it.',
      items: [
        ['# Summer fair', 'A numbered item.'],
        ['Decision: Hire two marshals.', 'A decision, marked in the minutes.'],
        ['Action: Raj | Book marshals | 30 March', 'An action with owner and due date, also listed at the end.'],
      ],
      example: '# Summer fair\nStalls are 80% booked.\nDecision: Hire two marshals.\nAction: Raj | Book marshals | 30 March 2027',
    },
    risks: {
      intro: 'One line for each risk: likelihood and impact from 1 to 5, then an owner and a response.',
      items: [
        ['Supplier fails | 3 | 4 | Raj | Second supplier', 'Score 12, rated High.'],
        ['Bad weather | likely | moderate', 'Words work too: rare to almost certain, negligible to severe.'],
      ],
      tips: ['Low 1 to 4, Medium 5 to 9, High 10 to 16, Very high 20 to 25.'],
      example: 'Supplier fails to deliver | 3 | 4 | Raj | Second supplier on standby\nBad weather on the day | 4 | 3 | Ana | Marquee booked',
    },
    loan: {
      intro: 'Set the amount, the yearly interest rate and how long the loan runs.',
      items: [['Term', 'Like 3 years or 36 months.'], ['First payment', 'Adds a date to each payment.'], ['Show', 'Long loans are shown year by year.']],
      tips: ['Payments are rounded to the cent and the last payment clears what is left.'],
    },
    pnl: {
      intro: 'Add groups with # and lines with one figure for each year.',
      items: [
        ['# Revenue', 'Also Cost of sales, Other income, Expenses, Finance costs and Tax.'],
        ['Sales | 120000 | 98000', 'This year, then last year.'],
      ],
      tips: ['Costs are shown in brackets. Gross, operating and net profit are worked out.'],
      example: '# Revenue\nSales | 120000 | 98000\n# Cost of sales\nMaterials | 42000 | 35000\n# Expenses\nWages | 38000 | 33000',
    },
    balancesheet: {
      intro: 'Add groups with # and lines with one figure for each year.',
      items: [
        ['# Non-current assets', 'Also Current assets, Current liabilities, Non-current liabilities and Equity.'],
        ['Cash | 12500 | 7200', 'This year, then last year.'],
      ],
      tips: ['Net assets must equal total equity; you are told if they do not.'],
      example: '# Current assets\nCash | 12500 | 7200\n# Current liabilities\nCreditors | 6000 | 5400\n# Equity\nShare capital | 6500 | 1800',
    },
  });
}
