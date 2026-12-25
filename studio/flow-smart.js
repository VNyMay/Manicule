const SMART_KEY = 'studio.smart';
const SMART_FRACTIONS = { '1/2': '\u00bd', '1/3': '\u2153', '2/3': '\u2154', '1/4': '\u00bc', '3/4': '\u00be' };
const SMART_SWAPS = [
  [/(?:\u2014|-)>$/, '\u2192'],
  [/\u2190>$/, '\u2194'],
  [/\u2190-$/, '\u2190'],
  [/<-$/, '\u2190'],
  [/\u2264>$/, '\u21d4'],
  [/\u2264=$/, '\u21d0'],
  [/=+>$/, '\u21d2'],
  [/<=$/, '\u2264'],
  [/>=$/, '\u2265'],
  [/!=$/, '\u2260'],
  [/\+-$/, '\u00b1'],
  [/~=$/, '\u2248'],
  [/<<$/, '\u00ab'],
  [/>>$/, '\u00bb'],
  [/--$/, '\u2014'],
  [/\.\.\.$/, '\u2026'],
  [/\(tm\)$/i, '\u2122'],
  [/\(c\)$/i, (match, before) => (/\([ab]\)/i.test(before) ? null : '\u00a9')],
  [/\(r\)$/i, (match, before) => (/\([pq]\)/i.test(before) ? null : '\u00ae')],
  [/(\d) x (\d)$/, (match) => `${match[1]} \u00d7 ${match[2]}`],
  [/(^|[\s(])(1\/2|1\/3|2\/3|1\/4|3\/4)([\s.,;:!?)])$/, (match) => `${match[1]}${SMART_FRACTIONS[match[2]]}${match[3]}`],
  [/(^|[\s(\u2014])\u2018(\d\d)([s\s.,;:!?])$/, (match) => `${match[1]}\u2019${match[2]}${match[3]}`],
  [/(^|[\s(\u2014])\u2018(n\u2019|em|tis|twas|til|cause)([\s.,;:!?])$/i, (match) => `${match[1]}\u2019${match[2]}${match[3]}`],
  [/(^|[\s(])(\d{1,2})\u2019(\d{1,2}(?:\.\d+)?)"$/, (match) => `${match[1]}${match[2]}\u2032${match[3]}\u2033`],
  [/(^|[\s(])(\d{1,2})\u2019 $/, (match, before) => (flowSmartOpen(before, '\u2018', '\u2019') ? null : `${match[1]}${match[2]}\u2032 `)],
  [/(^|[\s(])(\d{1,3}(?:\.\d+)?)"$/, (match, before) => (flowSmartOpen(before, '\u201c', '\u201d') ? null : `${match[1]}${match[2]}\u2033`)],
  [/(^|[\s([{\u2014\u00ab\u2018\u201c])"$/, (match) => `${match[1]}\u201c`],
  [/"$/, '\u201d'],
  [/(^|[\s([{\u2014\u00ab\u2018\u201c])'$/, (match) => `${match[1]}\u2018`],
  [/'$/, '\u2019'],
];

const FLOW_TYPOS = Object.fromEntries(`teh the|hte the|adn and|nad and|taht that|thta that|tht that|waht what|wiht with|wtih with|fo of|ot to|nto not|cna can|jsut just|becuase because|becasue because|beacuse because|becuse because|recieve receive|recieved received|reciept receipt|beleive believe|belive believe|beleif belief|acheive achieve|acheived achieved|wierd weird|freind friend|freinds friends|thier their|theyre they're|youre you're|dont don't|doesnt doesn't|didnt didn't|isnt isn't|wasnt wasn't|wouldnt wouldn't|couldnt couldn't|shouldnt shouldn't|im I'm|ive I've|alot a lot|definately definitely|definatly definitely|seperate separate|seperately separately|occured occurred|occuring occurring|occurence occurrence|untill until|wich which|whcih which|begining beginning|beggining beginning|goverment government|enviroment environment|enviromental environmental|arguement argument|independant independent|existance existence|occassion occasion|neccessary necessary|necesary necessary|accomodate accommodate|acommodate accommodate|apparantly apparently|calender calendar|collegue colleague|concious conscious|embarass embarrass|foriegn foreign|gaurd guard|happend happened|immediatly immediately|knowlege knowledge|libary library|maintainance maintenance|noticable noticeable|persue pursue|posession possession|publically publicly|remeber remember|resistence resistance|responsability responsibility|succesful successful|sucessful successful|suprise surprise|tommorow tomorrow|tommorrow tomorrow|truely truly|writting writing|agian again|aslo also|alos also|abotu about|baout about|knwo know|konw know|liek like|mroe more|peopel people|poeple people|shoudl should|soem some|tehre there|thsi this|tihs this|whihc which|woudl would|yuo you|yoru your|thign thing|thigns things|tiem time|frmo from|frist first`.split('|').map((pair) => pair.split(' ')));

function flowSmartOpen(before, open, close) {
  const at = before.lastIndexOf(open);
  return at >= 0 && !before.slice(at + 1).includes(close);
}

function flowSmartCase(word, fix) {
  if (word === word.toUpperCase() && word.length > 1) return fix.toUpperCase();
  return word[0] === word[0].toUpperCase() ? fix[0].toUpperCase() + fix.slice(1) : fix;
}

function flowSmartFix(match, before) {
  const fix = FLOW_TYPOS[match[2].toLowerCase()];
  if (!fix || /[@#/\\\d_.]$/.test(before) || /[\d_]/.test(match[2])) return null;
  return `${match[1]}${flowSmartCase(match[2], flowSmartOn() ? fix.replace(/'/g, '\u2019') : fix)}${match[3]}`;
}

function flowSmartText(text, prev = '') {
  if (!flowSmartOn() || !/['"]/.test(text)) return text;
  const parts = String(text).split(/(\$[^$\n]*\$|`[^`\n]*`|https?:\/\/\S+)/);
  let last = prev.slice(-1);
  let seen = prev;
  return parts.map((part, index) => {
    if (index % 2) {
      seen += part;
      last = part.slice(-1);
      return part;
    }
    let out = '';
    for (let i = 0; i < part.length; i += 1) {
      const ch = part[i];
      const ahead = part.slice(i + 1, i + 8);
      const opener = !last || /[\s([{\u2014\u2013\u00ab\u2018\u201c-]/.test(last);
      const number = (seen + out).match(/(?:^|[\s(\u2032])(\d{1,3}(?:\.\d+)?)$/);
      let put = ch;
      if (ch === '"') {
        if (number && !flowSmartOpen(seen + out, '\u201c', '\u201d')) put = '\u2033';
        else put = opener ? '\u201c' : '\u201d';
      } else if (ch === "'") {
        if (opener && (/^\d\d(?:s|\b)/.test(ahead) || /^(?:n['\u2019]|em\b|tis\b|twas\b|til\b|cause\b)/i.test(ahead))) put = '\u2019';
        else if (number && number[1].length < 3 && /^(?:\d|\s)/.test(ahead) && !flowSmartOpen(seen + out, '\u2018', '\u2019')) put = '\u2032';
        else put = opener ? '\u2018' : '\u2019';
      }
      out += put;
      last = put;
    }
    seen += out;
    return out;
  }).join('');
}

function flowSmartOn() {
  return localStorage.getItem(SMART_KEY) !== '0';
}

function flowSmartToggle() {
  const on = !flowSmartOn();
  localStorage.setItem(SMART_KEY, on ? '1' : '0');
  if (typeof toast === 'function') toast(on ? 'Turn -> into arrows: On' : 'Turn -> into arrows: Off');
  return on;
}

function flowSmartSwap(swap, match, before, after = '') {
  if (!flowSmartOn()) return null;
  if (mathOpenAt(before + after, before.length)) return null;
  const word = before.split(/\s/).pop() || '';
  if (/:\/\/|^www\./i.test(word)) return null;
  return typeof swap === 'function' ? swap(match, before) : swap;
}

const FlowSmart = () => TT.Extension.create({
  name: 'flowSmart',
  addInputRules() {
    return [...SMART_SWAPS, [/(^|[^\p{L}\p{N}'\u2019@#/\\_-])(\p{L}{2,12})([\s.,;:!?])$/u, (match, before) => (typeof spellLang === 'function' && spellLang() !== 'en' ? null : flowSmartFix(match, before))]].map(([find, swap]) => new TT.InputRule({
      find,
      handler: ({ state, range, match }) => {
        const $from = state.doc.resolve(range.from);
        const before = $from.parent.textBetween(0, $from.parentOffset, undefined, '\ufffc');
        const after = $from.parent.textBetween($from.parentOffset, $from.parent.content.size, undefined, '\ufffc');
        const out = flowSmartSwap(swap, match, before, after);
        if (out === null || out === undefined) return null;
        state.tr.insertText(out, range.from, range.to);
        return undefined;
      },
    }));
  },
});

const FLOW_MARK_RULES = [
  ['bold', '\\*\\*', '*'],
  ['bold', '__', '_'],
  ['italic', '\\*', '*'],
  ['italic', '_', '_'],
  ['strike', '~~', '~'],
];
const FLOW_RULES_ON = ['heading', 'bulletList', 'blockquote', 'code', 'chip', 'flowSmart', 'flowMarkRules'];

const FlowMarkRules = () => TT.Extension.create({
  name: 'flowMarkRules',
  addInputRules() {
    const { marks, nodes } = this.editor.schema;
    return [
      ...FLOW_MARK_RULES.map(([name, wrap, char]) => TT.markInputRule({ find: new RegExp(`(?:^|\\s)(${wrap}(?![\\s${char}])([^${char}]*[^\\s${char}])${wrap})$`), type: marks[name] })),
      TT.wrappingInputRule({
        find: /^(\d{1,2})\.\s$/,
        type: nodes.orderedList,
        getAttributes: (match) => ({ start: Number(match[1]) }),
        joinPredicate: (match, node) => node.childCount + node.attrs.start === Number(match[1]),
      }),
    ];
  },
});

const FLOW_PRINT_KEY = new TT.PluginKey('flowPrint');
const FLOW_PRINT_OPENERS = new Set([...' \t\n\r\u00a0([{\u2014\u2013\u00ab\u2018\u201c\u2039/-']);
const FLOW_PRINT_ELIDED = /^(\d\ds?|tis|twas|em|cause|n)\b/i;
const FLOW_PRINT_RANGE = /(?<![\w.,/\-\u2212\u2013@#&:$\\\u0000])(\d{1,6})-(\d{1,6})(?![\w\-/:$\u0000]|[.,]\d)/g;
const FLOW_PRINT_URL = /(?<![\w/@])https?:\/\/[^\s\u0000<>]+/g;

const FLOW_PRINT_FORMS = { "'": '\u2018\u2019', '"': '\u201c\u201d', '-': '\u2013' };

function flowPrintBack(src, ch) {
  return (FLOW_PRINT_FORMS[src] || '').includes(ch) ? src : null;
}

const FlowPrinted = () => TT.Mark.create({
  name: 'printed',
  priority: 1,
  inclusive: false,
  excludes: '',
  spanning: false,
  addAttributes() {
    return { src: { default: "'", rendered: false, parseHTML: (el) => el.dataset.printed || "'" } };
  },
  parseHTML() {
    return [{ tag: 'span[data-printed]' }];
  },
  renderHTML({ mark }) {
    return ['span', { 'data-printed': mark.attrs.src }, 0];
  },
});

function flowPrintQuotesOn() {
  const header = (typeof FLOW !== 'undefined' && FLOW.header) || [];
  const line = header.find((item) => /^\s*smart-quotes\s*:/i.test(item));
  return !line || !/^\s*smart-quotes\s*:\s*(no|off|false|0)\s*$/i.test(line);
}

function flowPrintUnits(node, pos) {
  const units = [];
  node.forEach((child, offset) => {
    const start = pos + 1 + offset;
    if (child.isText) {
      const code = child.marks.some((mark) => mark.type.name === 'code');
      const printed = child.marks.find((mark) => mark.type.name === 'printed');
      for (let i = 0; i < child.text.length; i += 1) {
        const ch = child.text[i];
        units.push({ ch, at: start + i, held: code, src: printed ? flowPrintBack(printed.attrs.src, ch) : null, marked: Boolean(printed), marks: child.marks });
      }
    } else if (child.type.name === 'hardBreak') units.push({ ch: '\n', at: null, held: false, src: null });
    else units.push({ ch: '\u0000', at: null, held: true, src: null });
  });
  return units;
}

function flowPrintMath(src, held) {
  const plain = src.replace(/\u0000/g, '#');
  if (/\$/.test(plain) && typeof mathOpenAt === 'function') {
    for (let at = 0; at < plain.length; at += 1) {
      if (!held[at] && /['"\-]/.test(plain[at]) && mathOpenAt(plain, at)) held[at] = true;
    }
  }
  for (const [open, close] of [['\\(', '\\)'], ['\\[', '\\]']]) {
    let from = plain.indexOf(open);
    while (from >= 0) {
      const end = plain.indexOf(close, from + 2);
      const stop = end < 0 ? plain.length : end + 2;
      for (let i = from; i < stop; i += 1) held[i] = true;
      from = end < 0 ? -1 : plain.indexOf(open, stop);
    }
  }
}

function flowPrintSource(node) {
  let text = '';
  node.forEach((child) => {
    if (child.isText) {
      const printed = (mark) => mark.type.name === 'printed';
      const mark = child.marks.find(printed);
      for (const ch of child.text) text += (mark && flowPrintBack(mark.attrs.src, ch)) || ch;
    } else if (child.type.name === 'hardBreak') text += '\n';
    else text += child.type.name === 'chip' ? child.attrs.src : '';
  });
  return text;
}

function flowPrintSourceBetween(doc, from, to) {
  let text = '';
  doc.nodesBetween(from, to, (node, pos) => {
    if (!node.isText) return true;
    const mark = node.marks.find((item) => item.type.name === 'printed');
    const start = Math.max(from, pos) - pos;
    const end = Math.min(to, pos + node.nodeSize) - pos;
    for (const ch of node.text.slice(start, end)) text += (mark && flowPrintBack(mark.attrs.src, ch)) || ch;
    return false;
  });
  return text;
}

function flowPrintShown(units, quotes) {
  const src = units.map((unit) => (unit.src === null ? unit.ch : unit.src)).join('');
  const held = units.map((unit) => unit.held);
  FLOW_PRINT_URL.lastIndex = 0;
  for (const found of src.matchAll(FLOW_PRINT_URL)) {
    let url = found[0];
    while (url && ".,;:)]!?'\"".includes(url[url.length - 1])) url = url.slice(0, -1);
    for (let i = found.index; i < found.index + url.length; i += 1) held[i] = true;
  }
  flowPrintMath(src, held);
  const out = src.split('');
  if (quotes) {
    let before = '';
    for (let at = 0; at < src.length; at += 1) {
      if (held[at]) {
        before = 'a';
        continue;
      }
      const ch = src[at];
      if (ch === '"' || ch === "'") {
        const opening = before === '' || FLOW_PRINT_OPENERS.has(before);
        const following = src.slice(at + 1, at + 5);
        const starts = following.slice(0, 1) !== '' && following.slice(0, 1) !== ' ';
        if (ch === '"') out[at] = opening && starts ? '\u201c' : '\u201d';
        else if (opening && FLOW_PRINT_ELIDED.test(following) && (!/^\w+'/.test(src.slice(at + 1, at + 12)) || /^n'(?!\w)/i.test(following))) out[at] = '\u2019';
        else out[at] = opening && starts ? '\u2018' : '\u2019';
      }
      before = out[at];
    }
  }
  const flat = src.split('').map((ch, at) => (held[at] ? '\u0000' : ch)).join('');
  FLOW_PRINT_RANGE.lastIndex = 0;
  for (const found of flat.matchAll(FLOW_PRINT_RANGE)) out[found.index + found[1].length] = '\u2013';
  return { src, out };
}

function flowPrintEdits(node, pos, quotes, wait = -1) {
  const edits = [];
  if (!node.isTextblock || !/['"\-\u2018\u2019\u201c\u201d\u2013]/.test(node.textContent)) return edits;
  const { schema } = node.type;
  const type = schema.marks.printed;
  if (!type) return edits;
  const units = flowPrintUnits(node, pos);
  const { src, out } = flowPrintShown(units, quotes);
  units.forEach((unit, index) => {
    if (unit.at === null || (unit.held && !unit.marked) || (unit.at === wait && unit.src === null && !unit.marked)) return;
    const raw = src[index];
    const want = unit.held ? raw : out[index];
    const marked = want !== raw;
    if (unit.ch === want && unit.marked === marked && (!marked || unit.src === raw)) return;
    const marks = unit.marks.filter((mark) => mark.type !== type);
    edits.push([unit.at, schema.text(want, marked ? [...marks, type.create({ src: raw })] : marks)]);
  });
  return edits;
}

function flowPrintNode(node, quotes) {
  if (!node.isTextblock) {
    const inside = [];
    node.forEach((child) => inside.push(flowPrintNode(child, quotes)));
    return inside.some((child, index) => child !== node.child(index)) ? node.copy(TT.Fragment.fromArray(inside)) : node;
  }
  const edits = flowPrintEdits(node, -1, quotes);
  if (!edits.length) return node;
  const parts = [];
  let at = 0;
  edits.forEach(([spot, text]) => {
    node.content.cut(at, spot).forEach((part) => parts.push(part));
    parts.push(text);
    at = spot + 1;
  });
  node.content.cut(at).forEach((part) => parts.push(part));
  return node.copy(TT.Fragment.fromArray(parts));
}

function flowPrintDoc(doc) {
  const shown = flowPrintNode(doc, flowPrintQuotesOn());
  flowWriteOver(flowChildren(doc), flowChildren(shown));
  return shown;
}

function flowPrintTr(state, blocks, typing = false) {
  const tr = state.tr;
  const quotes = flowPrintQuotesOn();
  const head = state.selection.empty ? state.selection.head - 1 : -1;
  const wait = typing && quotes && flowSmartOn() && head >= 0 && /['"]/.test(state.doc.textBetween(head, head + 1)) ? head : -1;
  blocks.forEach(([node, pos]) => flowPrintEdits(node, pos, quotes, wait).forEach(([at, text]) => tr.replaceWith(at, at + 1, text)));
  if (!tr.docChanged) return null;
  return tr.setMeta(FLOW_PRINT_KEY, true).setMeta('addToHistory', false);
}

function flowPrintAll() {
  if (typeof FLOW === 'undefined' || !FLOW.editor) return;
  const state = FLOW.editor.state;
  const blocks = [];
  state.doc.descendants((node, pos) => {
    if (!node.isTextblock) return true;
    blocks.push([node, pos]);
    return false;
  });
  const tr = flowPrintTr(state, blocks);
  if (!tr) return;
  flowAside(() => FLOW.editor.view.dispatch(tr));
  flowWriteOver(flowChildren(state.doc), flowChildren(FLOW.editor.state.doc));
}

const FlowPrint = () => TT.Extension.create({
  name: 'flowPrint',
  addProseMirrorPlugins() {
    return [new TT.Plugin({
      key: FLOW_PRINT_KEY,
      appendTransaction(trs, _, state) {
        if (!trs.some((tr) => tr.docChanged && !tr.getMeta(FLOW_PRINT_KEY))) return null;
        const seen = new Map();
        trs.forEach((tr, k) => {
          if (!tr.docChanged) return;
          tr.mapping.maps.forEach((map, index) => {
            map.forEach((a, b, start, end) => {
              let from = start;
              let to = end;
              tr.mapping.maps.slice(index + 1).forEach((later) => {
                from = later.map(from, -1);
                to = later.map(to, 1);
              });
              trs.slice(k + 1).forEach((next) => {
                from = next.mapping.map(from, -1);
                to = next.mapping.map(to, 1);
              });
              const size = state.doc.content.size;
              from = Math.max(0, Math.min(from, size));
              to = Math.min(size, Math.max(to, from + 1));
              state.doc.nodesBetween(from, to, (node, pos) => {
                if (!node.isTextblock) return true;
                seen.set(pos, node);
                return false;
              });
            });
          });
        });
        return seen.size ? flowPrintTr(state, [...seen].map(([pos, node]) => [node, pos]), true) : null;
      },
    })];
  },
});
