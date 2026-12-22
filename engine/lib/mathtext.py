import re

WORDS = {"sin", "cos", "tan", "sec", "csc", "cot", "log", "ln", "exp", "lim", "max", "min", "sup", "inf", "det", "gcd", "arg", "deg", "dim", "ker", "Pr", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "mod", "bmod", "pmod"}
DROP = {"left", "right", "big", "Big", "bigg", "Bigg", "bigl", "bigr", "Bigl", "Bigr", "displaystyle", "textstyle", "limits", "nolimits", "middle"}
KEEP = {"text", "textrm", "textbf", "textit", "mathrm", "mathbf", "mathit", "mathsf", "mathtt", "operatorname", "boldsymbol", "bm", "mbox", "emph", "hat", "bar", "vec", "tilde", "dot", "ddot", "overline", "underline", "widehat", "widetilde"}
SIGNS = {
    "alpha": "α", "beta": "β", "gamma": "γ", "delta": "δ", "epsilon": "ε", "varepsilon": "ε", "zeta": "ζ", "eta": "η", "theta": "θ", "vartheta": "ϑ", "iota": "ι", "kappa": "κ", "lambda": "λ", "mu": "μ", "nu": "ν", "xi": "ξ", "pi": "π", "varpi": "ϖ", "rho": "ρ", "varrho": "ϱ", "sigma": "σ", "varsigma": "ς", "tau": "τ", "upsilon": "υ", "phi": "ϕ", "varphi": "φ", "chi": "χ", "psi": "ψ", "omega": "ω",
    "Gamma": "Γ", "Delta": "Δ", "Theta": "Θ", "Lambda": "Λ", "Xi": "Ξ", "Pi": "Π", "Sigma": "Σ", "Upsilon": "Υ", "Phi": "Φ", "Psi": "Ψ", "Omega": "Ω",
    "in": "∈", "notin": "∉", "ni": "∋", "approx": "≈", "sim": "∼", "simeq": "≃", "cong": "≅", "equiv": "≡", "neq": "≠", "ne": "≠", "leq": "≤", "le": "≤", "geq": "≥", "ge": "≥", "leqslant": "⩽", "geqslant": "⩾", "ll": "≪", "gg": "≫", "lt": "<", "gt": ">", "propto": "∝",
    "times": "×", "cdot": "·", "div": "÷", "pm": "±", "mp": "∓", "ast": "∗", "star": "⋆", "circ": "∘", "bullet": "•", "oplus": "⊕", "otimes": "⊗",
    "infty": "∞", "to": "→", "rightarrow": "→", "leftarrow": "←", "gets": "←", "Rightarrow": "⇒", "Leftarrow": "⇐", "leftrightarrow": "↔", "Leftrightarrow": "⇔", "iff": "⇔", "implies": "⇒", "mapsto": "↦", "longrightarrow": "⟶", "uparrow": "↑", "downarrow": "↓",
    "sum": "∑", "prod": "∏", "int": "∫", "iint": "∬", "oint": "∮", "partial": "∂", "nabla": "∇", "forall": "∀", "exists": "∃", "nexists": "∄", "emptyset": "∅", "varnothing": "∅",
    "subset": "⊂", "subseteq": "⊆", "supset": "⊃", "supseteq": "⊇", "cup": "∪", "cap": "∩", "setminus": "∖", "neg": "¬", "lnot": "¬", "land": "∧", "wedge": "∧", "lor": "∨", "vee": "∨", "perp": "⊥", "parallel": "∥", "mid": "∣", "angle": "∠", "triangle": "△", "degree": "°", "prime": "′",
    "ldots": "…", "cdots": "⋯", "dots": "…", "vdots": "⋮", "ddots": "⋱", "langle": "⟨", "rangle": "⟩", "lfloor": "⌊", "rfloor": "⌋", "lceil": "⌈", "rceil": "⌉", "vert": "|", "Vert": "‖", "lvert": "|", "rvert": "|",
    "ell": "ℓ", "hbar": "ℏ", "Re": "ℜ", "Im": "ℑ", "aleph": "ℵ", "quad": " ", "qquad": "  ", "colon": ":", "checkmark": "✓", "therefore": "∴", "because": "∵",
}
BB = {"R": "ℝ", "N": "ℕ", "Z": "ℤ", "Q": "ℚ", "C": "ℂ", "P": "ℙ", "E": "𝔼"}
SUP = dict(zip("0123456789+-−=()abcdefghijklmnoprstuvwxyzT′*", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁻⁼⁽⁾ᵃᵇᶜᵈᵉᶠᵍʰⁱʲᵏˡᵐⁿᵒᵖʳˢᵗᵘᵛʷˣʸᶻᵀ′*"))
SUB = dict(zip("0123456789+-−=()aehijklmnoprstuvx", "₀₁₂₃₄₅₆₇₈₉₊₋₋₌₍₎ₐₑₕᵢⱼₖₗₘₙₒₚᵣₛₜᵤᵥₓ"))
NAMES = "|".join(sorted([*SIGNS, *WORDS, *DROP, *KEEP, "frac", "dfrac", "tfrac", "sqrt", "mathbb", "mathbbm", "not"], key=len, reverse=True))
BARE = re.compile(rf"\\(?:{NAMES})(?![A-Za-z])|[_^]\{{")
PIECE = re.compile(rf"(?:\\(?:{NAMES})(?![A-Za-z])|[_^](?:\{{[^{{}}]*\}}|\\?[A-Za-z0-9]))(?:\{{[^{{}}]*(?:\{{[^{{}}]*\}}[^{{}}]*)*\}})*")


def tex_text(tex):
    source = str(tex or "")
    state = {"at": 0}

    def group():
        at = state["at"]
        if at < len(source) and source[at] == "{":
            depth, start = 0, at + 1
            while at < len(source):
                if source[at] == "\\":
                    at += 2
                    continue
                if source[at] == "{":
                    depth += 1
                elif source[at] == "}":
                    depth -= 1
                    if depth == 0:
                        break
                at += 1
            state["at"] = at + 1
            return tex_text(source[start:at])
        if at < len(source) and source[at] == "\\":
            found = re.match(r"[A-Za-z]+|.", source[at + 1 :])
            word = found.group(0) if found else ""
            state["at"] = at + 1 + len(word)
            return command(word)
        state["at"] = at + 1
        return source[at] if at < len(source) else ""

    def script(value, table, mark):
        bare = re.sub(r"\s+", "", value)
        if bare and all(char in table for char in bare):
            return "".join(table[char] for char in bare)
        return f"{mark}{bare}" if len(bare) == 1 else f"{mark}({value.strip()})"

    def command(word):
        if word in SIGNS:
            return SIGNS[word]
        if word in WORDS:
            return f"{word} "
        if word in DROP:
            return ""
        if word in KEEP:
            return group()
        if word in {"mathbb", "mathbbm"}:
            return "".join(BB.get(char, char) for char in group())
        if word in {"frac", "dfrac", "tfrac"}:
            top, bottom = group().strip(), group().strip()

            def wrap(value):
                return value if re.fullmatch(r"[\w.′]+", value) else f"({value})"

            return f"{wrap(top)}/{wrap(bottom)}"
        if word == "sqrt":
            if source[state["at"] : state["at"] + 1] == "[":
                end = source.find("]", state["at"])
                state["at"] = len(source) if end < 0 else end + 1
            inner = group().strip()
            return f"√{inner}" if re.fullmatch(r"[\w.]+", inner) else f"√({inner})"
        if word == "not":
            return f"{group()}\u0338"
        if word in {",", ";", ":", " ", ">", "\\"}:
            return " "
        if word == "!":
            return ""
        return word

    out = []
    while state["at"] < len(source):
        char = source[state["at"]]
        if char in "^_":
            state["at"] += 1
            while source[state["at"] : state["at"] + 1] == " ":
                state["at"] += 1
            out.append(script(group(), SUP if char == "^" else SUB, char))
        elif char in "{\\":
            out.append(group())
        elif char == "}":
            state["at"] += 1
        else:
            out.append({"-": "−", "~": " "}.get(char, char))
            state["at"] += 1
    return re.sub(r" {2,}", " ", "".join(out))


def bare_text(text):
    if not BARE.search(text):
        return text
    return re.sub(r"\\([{}])", r"\1", PIECE.sub(lambda match: tex_text(match.group(0)), text))
