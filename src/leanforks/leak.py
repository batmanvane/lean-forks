"""Answer-leak covariate for Core B hints.

A hint taken from a valid proof can hand over the answer itself (e.g. ``refine' ⟨4, -3, 5, …⟩`` in mathd_algebra_107)
rather than a decision. ``leak_features`` measures that from the hint text and the formal statement alone, so it is
deterministic and can be computed for every arm (also after the fact for existing runs):

    new_numbers  numeric literals in the hint, other than 0 and 1, that do not occur in the statement (witnesses,
                 intermediate constants)
    witness      the hint introduces an existential witness (``use``, ``exists``, ``refine/exact/constructor ⟨…⟩``)
    leak         new_numbers non-empty, or a witness tactic (the binary covariate used in the analysis)
"""
import re

_NUM = re.compile(r"(?<![\w.])\d+(?:\.\d+)?(?![\w])")
# a witness tactic must be followed by a term (``use 5``, ``use x,``, ``exists ⟨…``), so prose such as
# "use modular arithmetic" or "if there exists x such that" does not count
_WITNESS = re.compile(r"(?<![\w'])(?:use|exists|existsi)\s+(?:[-\d(⟨]|[\w'₀-₉]+\s*(?:[,;]|$))"
                      r"|(?:refine'?|exact|apply)\s*⟨")
TRIVIAL = {"0", "1"}  # ubiquitous constants (also "Case 1" comment numbering), never counted as leaks


def numbers(text: str) -> set[str]:
    return {m.group(0) for m in _NUM.finditer(text)}


def leak_features(hint: str | None, stmt: str) -> dict:
    if not hint:
        return {"new_numbers": [], "witness": False, "leak": False}
    body = stmt.split("theorem", 1)[-1]
    new = sorted(numbers(hint) - numbers(body) - TRIVIAL, key=lambda s: (float(s), s))
    witness = bool(_WITNESS.search(hint))
    return {"new_numbers": new, "witness": witness, "leak": bool(new) or witness}
