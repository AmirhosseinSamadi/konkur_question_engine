"""Limited static TeX profile, not a complete MathJax compiler or semantic validator."""

import re
from difflib import SequenceMatcher

DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
COMMANDS = set(
    """
frac dfrac tfrac sqrt root of pi rho lambda circ alpha beta gamma delta epsilon varepsilon
zeta eta theta vartheta iota kappa mu nu xi omicron sigma varsigma tau upsilon phi varphi chi
psi omega Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega
left right middle big Big bigg Bigg bigl bigr Bigl Bigr biggl biggr Biggl Biggr
begin end text textrm textbf textit mathrm mathbf mathit mathsf mathtt mathcal mathbb mathfrak
operatorname boldsymbol bm overline underline bar hat widehat tilde widetilde vec dot ddot
sum prod int iint iiint oint lim min max sup inf sin cos tan cot sec csc arcsin arccos arctan
sinh cosh tanh log ln exp det gcd mod bmod pmod Pr forall exists in notin ni subset supset
subseteq supseteq cup cap setminus emptyset varnothing neg land lor wedge vee implies iff
to mapsto rightarrow leftarrow leftrightarrow Rightarrow Leftarrow Leftrightarrow
longrightarrow longleftarrow Longrightarrow Longleftarrow Longleftrightarrow
uparrow downarrow times cdot div pm mp le leq ge geq ne neq approx sim simeq equiv propto
infty partial nabla ell hbar imath jmath Re Im angle triangle degree perp parallel mid nmid
vert Vert lvert rvert lVert rVert langle rangle lceil rceil lfloor rfloor lbrace rbrace
ldots cdots vdots ddots dots top bot ast star bullet oplus otimes oslash bigcup bigcap
quad qquad enspace thinspace medspace thickspace displaystyle textstyle scriptstyle
scriptscriptstyle limits nolimits nonumber notag hphantom vphantom phantom underbrace
overbrace overset underset stackrel binom dbinom tbinom substack cases array aligned
""".split()
)
DANGEROUS = set(
    "input include require href url def gdef edef let newcommand renewcommand "
    "write catcode htmlClass htmlStyle htmlId style cssId class".split()
)
COMMAND_RE = re.compile(r"\\([A-Za-z]+)")
TOKEN_RE = re.compile(r"\\[A-Za-z]+|\d+(?:\.\d+)?|[A-Za-z]|[^\s]", re.UNICODE)
EQUATION = re.compile(
    r"(?<![A-Za-z])([A-Za-z](?:_\{[^{}]{1,30}\}|_[A-Za-z0-9]+)?"
    r"(?:\([^)]{0,40}\))?(?:\^\{?\d+\}?)?)\s*="
)


def control_hazards(text):
    return [
        {"offset": i, "codepoint": f"U+{ord(char):04X}"}
        for i, char in enumerate(text)
        if (
            ord(char) < 32
            and char not in ("\n", "\t")
            and not (char == "\r" and i + 1 < len(text) and text[i + 1] == "\n")
        )
    ]


def comparison_text(text, slot=None):
    """Comparison-only normalization; never written back to extraction text."""
    value = text.translate(DIGITS)
    value = value.translate(str.maketrans({"π": "\\pi ", "ρ": "\\rho ", "λ": "\\lambda "}))
    value = re.sub(
        r"\\(?:left|right|displaystyle|textstyle|mathrm|mathbf|mathit|mathsf|mathtt)\b",
        "",
        value,
    )
    value = re.sub(r"\\[\[\](){}]", " ", value)
    value = re.sub(r"([_^])\{([A-Za-z0-9])\}", r"\1\2", value)
    if slot in (1, 2, 3, 4):
        value = re.sub(r"^\s*\(?" + str(slot) + r"\)\s*", "", value)
        value = re.sub(r"\s*\(" + str(slot) + r"\s*$", "", value)
    return value


def math_tokens(text, slot=None):
    if control_hazards(text):
        return []
    value = comparison_text(text, slot)
    if not re.search(r"\\[A-Za-z]+|[=^_]", value):
        return []
    value = re.sub(r"[\u0600-\u06ff\u200c]+", " ", value)
    return TOKEN_RE.findall(value)


def equations(text):
    if control_hazards(text):
        return {}
    value = comparison_text(text)
    found = {}
    for match in EQUATION.finditer(value):
        tail = value[match.end() :]
        stop = re.search(r"[\u0600-\u06ff\u200c\n]", tail)
        rhs = tail[: stop.start()] if stop else tail
        rhs = rhs.split("\\text", 1)[0].strip().rstrip(",.;")
        if len(rhs) <= 1500 and rhs:
            lhs = "".join(TOKEN_RE.findall(match.group(1)))
            found.setdefault(lhs, []).append(TOKEN_RE.findall(rhs))
    return found


def changes(left, right):
    """Conservative structural alignment; disagreement is not a chosen truth."""
    if not left or not right or max(len(left), len(right)) > 1500:
        return []
    matcher = SequenceMatcher(None, left, right, autojunk=False)
    if matcher.ratio() < 0.65:
        return []
    return [
        {"left": left[a:b], "right": right[c:d]}
        for op, a, b, c, d in matcher.get_opcodes()
        if op != "equal"
        and b - a <= 3
        and d - c <= 3
        and any(
            re.fullmatch(r"\\[A-Za-z]+|\d+(?:\.\d+)?|[A-Za-z]|[+\-*/^_=<>]", token)
            for token in left[a:b] + right[c:d]
        )
    ]


def syntax_issues(text, raw_math=False):
    result = []
    hazards = control_hazards(text)
    if hazards:
        result.append(
            (
                "CONTROL_CHARACTER_TEXT",
                "high",
                {
                    "characters": hazards,
                    "note": "Possible JSON escape corruption; no command reconstructed.",
                },
            )
        )
    commands = set(COMMAND_RE.findall(text))
    dangerous = sorted(commands & DANGEROUS)
    unknown = sorted(commands - COMMANDS - DANGEROUS)
    if dangerous:
        result.append(("DISALLOWED_TEX_COMMAND", "high", {"commands": dangerous}))
    if unknown:
        result.append(("COMMAND_OUTSIDE_PROFILE", "medium", {"commands": unknown}))
    tokens = math_tokens(text)
    repetitive = False
    for size in range(1, 5):
        for start in range(max(0, len(tokens) - size * 12 + 1)):
            part = tokens[start : start + size]
            if part * 12 == tokens[start : start + size * 12]:
                result.append(
                    (
                        "REPETITIVE_MATH_SEQUENCE",
                        "medium",
                        {"sequence": part, "minimum_repetitions": 12},
                    )
                )
                repetitive = True
                break
        if repetitive:
            break
    if "root" in commands and "of" not in commands:
        result.append(("INCOMPLETE_ROOT_SYNTAX", "high", {"command": "root", "missing": "of"}))
    if commands:
        braces = re.sub(r"\\[{}]", "", text)
        depth = 0
        bad = False
        for char in braces:
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                bad |= depth < 0
        if depth or bad:
            result.append(("UNBALANCED_TEX_BRACES", "high", {"balance": depth}))
    delimiters = re.findall(r"(?<!\\)\\([()[\]])", text)
    stack = []
    bad = False
    for token in delimiters:
        if token in ("(", "["):
            stack.append(token)
        elif not stack or stack.pop() != {")": "(", "]": "["}[token]:
            bad = True
    if stack or bad:
        result.append(("UNBALANCED_MATH_DELIMITERS", "medium", {}))
    if commands and not raw_math and not delimiters:
        result.append(("MATH_OUTSIDE_DELIMITERS", "info", {}))
    if delimiters and re.search(r"\([1-4]\s*\\\]", text.translate(DIGITS)):
        result.append(("OPTION_MARKER_INSIDE_MATH", "medium", {}))
    return result
