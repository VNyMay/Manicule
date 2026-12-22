const MATH_RUN = /(?<![\\$])\$(?=[^\s$])((?:\\.|[^$\\\n])+?)(?<=[^\s\\])\$(?!\d)/g;
const MATH_WORDS = new Set(['sin', 'cos', 'tan', 'sec', 'csc', 'cot', 'log', 'ln', 'exp', 'lim', 'max', 'min', 'sup', 'inf', 'det', 'gcd', 'arg', 'deg', 'dim', 'ker', 'Pr', 'arcsin', 'arccos', 'arctan', 'sinh', 'cosh', 'tanh', 'mod', 'bmod', 'pmod']);
const MATH_DROP = new Set(['left', 'right', 'big', 'Big', 'bigg', 'Bigg', 'bigl', 'bigr', 'Bigl', 'Bigr', 'displaystyle', 'textstyle', 'limits', 'nolimits', 'middle']);
const MATH_KEEP = new Set(['text', 'textrm', 'textbf', 'textit', 'mathrm', 'mathbf', 'mathit', 'mathsf', 'mathtt', 'operatorname', 'boldsymbol', 'bm', 'mbox', 'emph', 'hat', 'bar', 'vec', 'tilde', 'dot', 'ddot', 'overline', 'underline', 'widehat', 'widetilde']);
const MATH_SIGNS = {
  alpha: 'α', beta: 'β', gamma: 'γ', delta: 'δ', epsilon: 'ε', varepsilon: 'ε', zeta: 'ζ', eta: 'η', theta: 'θ', vartheta: 'ϑ', iota: 'ι', kappa: 'κ', lambda: 'λ', mu: 'μ', nu: 'ν', xi: 'ξ', pi: 'π', varpi: 'ϖ', rho: 'ρ', varrho: 'ϱ', sigma: 'σ', varsigma: 'ς', tau: 'τ', upsilon: 'υ', phi: 'ϕ', varphi: 'φ', chi: 'χ', psi: 'ψ', omega: 'ω',
  Gamma: 'Γ', Delta: 'Δ', Theta: 'Θ', Lambda: 'Λ', Xi: 'Ξ', Pi: 'Π', Sigma: 'Σ', Upsilon: 'Υ', Phi: 'Φ', Psi: 'Ψ', Omega: 'Ω',
  in: '∈', notin: '∉', ni: '∋', approx: '≈', sim: '∼', simeq: '≃', cong: '≅', equiv: '≡', neq: '≠', ne: '≠', leq: '≤', le: '≤', geq: '≥', ge: '≥', leqslant: '⩽', geqslant: '⩾', ll: '≪', gg: '≫', lt: '<', gt: '>', propto: '∝',
  times: '×', cdot: '·', div: '÷', pm: '±', mp: '∓', ast: '∗', star: '⋆', circ: '∘', bullet: '•', oplus: '⊕', otimes: '⊗',
  infty: '∞', to: '→', rightarrow: '→', leftarrow: '←', gets: '←', Rightarrow: '⇒', Leftarrow: '⇐', leftrightarrow: '↔', Leftrightarrow: '⇔', iff: '⇔', implies: '⇒', mapsto: '↦', longrightarrow: '⟶', uparrow: '↑', downarrow: '↓',
  sum: '∑', prod: '∏', int: '∫', iint: '∬', oint: '∮', partial: '∂', nabla: '∇', forall: '∀', exists: '∃', nexists: '∄', emptyset: '∅', varnothing: '∅',
  subset: '⊂', subseteq: '⊆', supset: '⊃', supseteq: '⊇', cup: '∪', cap: '∩', setminus: '∖', neg: '¬', lnot: '¬', land: '∧', wedge: '∧', lor: '∨', vee: '∨', perp: '⊥', parallel: '∥', mid: '∣', angle: '∠', triangle: '△', degree: '°', prime: '′',
  ldots: '…', cdots: '⋯', dots: '…', vdots: '⋮', ddots: '⋱', langle: '⟨', rangle: '⟩', lfloor: '⌊', rfloor: '⌋', lceil: '⌈', rceil: '⌉', vert: '|', Vert: '‖', lvert: '|', rvert: '|',
  ell: 'ℓ', hbar: 'ℏ', Re: 'ℜ', Im: 'ℑ', aleph: 'ℵ', quad: ' ', qquad: '  ', colon: ':', checkmark: '✓', therefore: '∴', because: '∵',
};
const MATH_BB = { R: 'ℝ', N: 'ℕ', Z: 'ℤ', Q: 'ℚ', C: 'ℂ', P: 'ℙ', E: '𝔼' };
const MATH_SUP = { 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹', '+': '⁺', '-': '⁻', '−': '⁻', '=': '⁼', '(': '⁽', ')': '⁾', a: 'ᵃ', b: 'ᵇ', c: 'ᶜ', d: 'ᵈ', e: 'ᵉ', f: 'ᶠ', g: 'ᵍ', h: 'ʰ', i: 'ⁱ', j: 'ʲ', k: 'ᵏ', l: 'ˡ', m: 'ᵐ', n: 'ⁿ', o: 'ᵒ', p: 'ᵖ', r: 'ʳ', s: 'ˢ', t: 'ᵗ', u: 'ᵘ', v: 'ᵛ', w: 'ʷ', x: 'ˣ', y: 'ʸ', z: 'ᶻ', T: 'ᵀ', '′': '′', '*': '*' };
const MATH_NAMES = [...Object.keys(MATH_SIGNS), ...MATH_WORDS, ...MATH_DROP, ...MATH_KEEP, 'frac', 'dfrac', 'tfrac', 'sqrt', 'mathbb', 'mathbbm', 'not'].sort((a, b) => b.length - a.length).join('|');
const MATH_BARE = new RegExp(`\\\\(?:${MATH_NAMES})(?![A-Za-z])|[_^]\\{`);
const MATH_PIECE = new RegExp(`(?:\\\\(?:${MATH_NAMES})(?![A-Za-z])|[_^](?:\\{[^{}]*\\}|\\\\?[A-Za-z0-9]))(?:\\{[^{}]*(?:\\{[^{}]*\\}[^{}]*)*\\})*`, 'g');
const MATH_SUB = { 0: '₀', 1: '₁', 2: '₂', 3: '₃', 4: '₄', 5: '₅', 6: '₆', 7: '₇', 8: '₈', 9: '₉', '+': '₊', '-': '₋', '−': '₋', '=': '₌', '(': '₍', ')': '₎', a: 'ₐ', e: 'ₑ', h: 'ₕ', i: 'ᵢ', j: 'ⱼ', k: 'ₖ', l: 'ₗ', m: 'ₘ', n: 'ₙ', o: 'ₒ', p: 'ₚ', r: 'ᵣ', s: 'ₛ', t: 'ₜ', u: 'ᵤ', v: 'ᵥ', x: 'ₓ' };

function mathRuns(text) {
  const source = String(text ?? '');
  const out = [];
  let last = 0;
  for (const found of source.matchAll(MATH_RUN)) {
    if (found.index > last) out.push({ text: source.slice(last, found.index) });
    out.push({ tex: found[1] });
    last = found.index + found[0].length;
  }
  if (last < source.length) out.push({ text: source.slice(last) });
  return out;
}

function mathHas(text) {
  return mathRuns(text).some((run) => run.tex) || MATH_BARE.test(String(text ?? ''));
}

function mathTex(tex) {
  const source = String(tex ?? '');
  let at = 0;
  const group = () => {
    if (source[at] === '{') {
      let depth = 0;
      const start = at + 1;
      for (; at < source.length; at += 1) {
        if (source[at] === '\\') {
          at += 1;
          continue;
        }
        if (source[at] === '{') depth += 1;
        else if (source[at] === '}' && --depth === 0) break;
      }
      const inner = source.slice(start, at);
      at += 1;
      return mathTex(inner);
    }
    if (source[at] === '\\') {
      const name = source.slice(at + 1).match(/^[A-Za-z]+|^./);
      const word = name ? name[0] : '';
      at += 1 + word.length;
      return command(word);
    }
    const char = source[at] || '';
    at += 1;
    return char;
  };
  const script = (value, table, mark) => {
    const plain = value.replace(/\s+/g, '');
    if (plain && [...plain].every((char) => table[char])) return [...plain].map((char) => table[char]).join('');
    return plain.length === 1 ? `${mark}${plain}` : `${mark}(${value.trim()})`;
  };
  const command = (word) => {
    if (MATH_SIGNS[word]) return MATH_SIGNS[word];
    if (MATH_WORDS.has(word)) return `${word} `;
    if (MATH_DROP.has(word)) return '';
    if (MATH_KEEP.has(word)) return group();
    if (word === 'mathbb' || word === 'mathbbm') {
      const inner = group();
      return [...inner].map((char) => MATH_BB[char] || char).join('');
    }
    if (word === 'frac' || word === 'dfrac' || word === 'tfrac') {
      const top = group().trim();
      const bottom = group().trim();
      const wrap = (value) => (/^[\w.′]+$/u.test(value) ? value : `(${value})`);
      return `${wrap(top)}/${wrap(bottom)}`;
    }
    if (word === 'sqrt') {
      if (source[at] === '[') {
        const end = source.indexOf(']', at);
        at = end < 0 ? source.length : end + 1;
      }
      const inner = group().trim();
      return /^[\w.]+$/u.test(inner) ? `√${inner}` : `√(${inner})`;
    }
    if (word === 'not') return `${group()}\u0338`;
    if ([',', ';', ':', ' ', '>'].includes(word)) return ' ';
    if (word === '!') return '';
    if (word === '\\') return ' ';
    if (word.length === 1) return word;
    return word;
  };
  let out = '';
  while (at < source.length) {
    const char = source[at];
    if (char === '^' || char === '_') {
      at += 1;
      while (source[at] === ' ') at += 1;
      out += script(group(), char === '^' ? MATH_SUP : MATH_SUB, char);
    } else if (char === '{' || char === '\\') out += group();
    else if (char === '}') at += 1;
    else if (char === '-') {
      out += '−';
      at += 1;
    } else if (char === '~') {
      out += ' ';
      at += 1;
    } else {
      out += char;
      at += 1;
    }
  }
  return out.replace(/ {2,}/g, ' ');
}

function mathFlat(text) {
  return mathRuns(text)
    .map((run) => (run.tex !== undefined ? mathTex(run.tex) : (MATH_BARE.test(run.text) ? mathBare(run.text) : run.text).replace(/\\\$/g, '$')))
    .join('');
}

function mathBare(text) {
  if (!MATH_BARE.test(String(text))) return String(text);
  return String(text).replace(MATH_PIECE, (piece) => mathTex(piece)).replace(/\\([{}])/g, '$1');
}

function mathHtmlOf(tex) {
  if (typeof katex === 'undefined') return null;
  try {
    return katex.renderToString(tex, { throwOnError: false, output: 'html', strict: 'ignore' });
  } catch (error) {
    return null;
  }
}

function mathFill(el, text) {
  if (!el) return el;
  const source = String(text ?? '');
  const runs = mathRuns(source);
  if (!runs.some((run) => run.tex) && !MATH_BARE.test(source)) {
    const shown = source.replace(/\\\$/g, '$');
    if (el.textContent !== shown || el.children.length) el.textContent = shown;
    el.classList.remove('has-math');
    delete el.dataset.flat;
    return el;
  }
  const parts = runs.map((run) => {
    if (run.tex === undefined) return document.createTextNode((MATH_BARE.test(run.text) ? mathBare(run.text) : run.text).replace(/\\\$/g, '$'));
    const html = mathHtmlOf(run.tex);
    if (!html) return document.createTextNode(mathTex(run.tex));
    const span = document.createElement('span');
    span.className = 'mt-math';
    span.dataset.tex = run.tex;
    span.innerHTML = html;
    return span;
  });
  el.replaceChildren(...parts);
  el.classList.add('has-math');
  el.dataset.flat = mathFlat(source);
  return el;
}

function mathSource(el) {
  if (!el) return '';
  let out = '';
  el.childNodes.forEach((node) => {
    if (node.nodeType === Node.TEXT_NODE) out += node.data;
    else if (node.classList && node.classList.contains('mt-math')) out += `$${node.dataset.tex}$`;
    else out += node.textContent;
  });
  return out;
}
