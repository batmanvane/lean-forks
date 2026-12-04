"""Token-level structure of a generated Lean proof: tactic-line boundaries and token classes (plan v2, phase 0).

Both work on the per-token texts of a recording (``TokenRecord.text``), so positions line up with the recorded
entropies. A token's class is the class of the Lean lexeme its first non-blank character falls into.

Classes:
    tactic      a tactic name (linarith, norm_num, rcases, ...)
    lemma       a constant / lemma reference (sq_nonneg, Nat.succ_le_iff, mul_pos, Finset.sum_range_succ, ...)
    naming      a hypothesis or bound-variable name (h₀, h, hx, ih, k, ...): naming choices, not mathematics
    term        numerals, operators, brackets and other expression material
    structure   proof-structure keywords and punctuation (have, show, from, fun, at, with, :=, by, ·, <;>, ←, :)
    format      whitespace, newlines, indentation, comment text
"""
from __future__ import annotations

import re

TACTICS = set("""
abel absurd ac_rfl aesop all_goals any_goals apply apply_fun assumption by_cases by_contra by_contra! calc cases
cases' change choose clear congr congr! constructor contradiction contrapose contrapose! conv decide exact exact_mod_cast
exacts exfalso ext field_simp filter_upwards first focus funext gcongr generalize induction induction' interval_cases
intro intros left linarith linear_combination match native_decide nlinarith nofun nomatch norm_cast norm_num nth_rewrite
nth_rw obtain omega positivity push_cast push_neg rcases refine refine' rel rename_i repeat revert rfl right ring
ring_nf rintro rw rwa set show_term simp simp_all simp_arith simp_rw simpa skip specialize split split_ifs subst
swap symm tauto trans trivial try unfold use zify qify lift norm_num1 bound mono nlinarith! linarith! decide!
""".split())
STRUCTURE = {"have", "show", "from", "fun", "at", "with", "by", "this", "λ", "in", "then", "else", "if", "let",
             "suffices", "using", "only", "case", "next", "<;>", ":=", "·", "←", "→", "↦", "=>", ":", "|", ",", "⟨",
             "⟩", ";", "[", "]", "<|", "|>", "$", "@", "?_", "_"}

_LEXEME = re.compile(
    r"--[^\n]*"                                   # line comment
    r"|/-.*?-/"                                   # block comment
    r"|\s+"                                       # blanks
    r"|<;>|:=|=>|<\||\|>|\?_|←|→|↦|⟨|⟩|·|λ"       # multi-char / unicode punctuation
    r"|[A-Za-z_Ͱ-Ͽᴀ-ᶿ₀-ₜ℀-⅏][\w'!?.Ͱ-Ͽ₀-ₜ℀-⅏₀-₉]*"
    r"|\d+(?:\.\d+)?"
    r"|.",                                        # any other single character
    re.S)
_NAMING = re.compile(r"^(h|H|ih|IH|hx|hy|hz|hn|hm|hk|ha|hb|hc|hd|hp|hq|this)[\w']*$|^[a-z][₀-₉0-9']*$|^h\w{0,3}[₀-₉0-9']*$")


def classify_lexeme(lex: str) -> str:
    if lex.strip() == "" or lex.startswith("--") or lex.startswith("/-"):
        return "format"
    if lex in STRUCTURE:
        return "structure"
    if lex in TACTICS:
        return "tactic"
    if re.match(r"^\d", lex):
        return "term"
    if re.match(r"^[A-Za-z_Ͱ-Ͽ]", lex):
        if _NAMING.match(lex):
            return "naming"
        if "." in lex.strip(".") or "_" in lex or lex[:1].isupper():
            return "lemma"
        return "naming" if len(lex) <= 2 else "lemma"
    return "term"


def lexemes(text: str) -> list[tuple[int, int, str]]:
    """(start, end, class) spans covering ``text``."""
    return [(m.start(), m.end(), classify_lexeme(m.group())) for m in _LEXEME.finditer(text)]


def token_classes(texts: list[str]) -> list[str]:
    """Class per token: the class of the lexeme containing the token's first non-blank character
    (``format`` for all-blank tokens). Tokens with empty text are byte pieces of a multi-byte character (e.g. ₀)
    and take the class of the next token with text."""
    full = "".join(texts)
    spans = lexemes(full)
    out, off, j = [], 0, 0
    for t in texts:
        k = len(t) - len(t.lstrip())
        if t == "":
            out.append(None)
        elif t.strip() == "":
            out.append("format")
        else:
            pos = off + k
            while j < len(spans) and spans[j][1] <= pos:
                j += 1
            out.append(spans[j][2] if j < len(spans) else "term")
        off += len(t)
    nxt = "term"
    for i in range(len(out) - 1, -1, -1):
        if out[i] is None:
            out[i] = nxt
        else:
            nxt = out[i]
    return out


def tactic_boundaries(texts: list[str]) -> list[int]:
    """Token indices that start a new proof line: the first token with a non-blank character after a newline
    (plus index 0). v is estimated *before* these tokens, i.e. on the prefix texts[:i]."""
    out, seen_nl = [0], False
    for i, t in enumerate(texts):
        if i > 0 and seen_nl and t.strip():
            if not t.lstrip().startswith("```"):
                out.append(i)
            seen_nl = False
        if "\n" in t:
            # the token may end a line and start the next one ("\n  have")
            after = t.rsplit("\n", 1)[1]
            seen_nl = after.strip() == ""
            if after.strip() and i > 0:
                out.append(i)
    return sorted(set(out))
