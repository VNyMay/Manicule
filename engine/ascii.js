((root, make) => {
  if (typeof module === 'object' && module.exports) {
    const base = require('asciimath2tex');
    module.exports = make(base.default || base);
  } else root.AsciiMath = make(root.AsciiMath);
})(typeof window === 'undefined' ? globalThis : window, (Base) => {
  const SIGN = /^(?:[=<>+:;!?.*]|\\(?:le|ge|ne|lt|gt|leq|geq|approx|equiv|sim|cong|propto|to|in|notin|subset|subseteq|supset|supseteq|cup|cap|cdot|times|div|pm|mp|ast|mid|Rightarrow|Leftrightarrow|leftarrow|rightarrow|implies|iff))$/;
  const WORDS = new Set(['gt', 'lt', 'ne', 'le', 'ge', 'in']);
  return class extends Base {
    other_constant(at = 0) {
      const found = super.other_constant(at);
      if (!found || !WORDS.has(this.source(found.pos, found.end))) return found;
      return /[\w)\]}'!]\s+$/.test(this.source(0, found.pos)) && /^\s+[^\s=<>]/.test(this.source(found.end)) ? found : undefined;
    }

    unary(at = 0) {
      const found = super.unary(at);
      if (!found) return found;
      const letter = /^[fg]$/.test(found.op.token);
      const { arg } = found;
      if (letter) return arg && (arg.bracket || /^\\left /.test(arg.tex)) ? found : undefined;
      if (!arg || !SIGN.test(arg.tex) || !found.tex.endsWith(`{${arg.tex}}`)) return found;
      return { ...found, tex: found.tex.slice(0, -arg.tex.length - 2), end: found.subsup ? found.subsup.end : found.op.end, arg: null };
    }
  };
});
