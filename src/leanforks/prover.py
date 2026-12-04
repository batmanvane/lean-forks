"""Prompts and proof extraction for Goedel-Prover-V2 (whole-proof generation).

Follows the prompt formats of the Goedel-Prover-V2 repository (src/utils.py): the chain-of-thought mode asks for
a proof plan and then the Lean code in a chat turn; the non-CoT mode is a plain completion of the statement.
"""
from __future__ import annotations

import re

COT_TEMPLATE = (
    "Complete the following Lean 4 code:\n\n```lean4\n{statement}```\n\n"
    "Before producing the Lean 4 code to formally prove the given theorem, provide a detailed proof plan "
    "outlining the main proof steps and strategies.\nThe plan should highlight key ideas, intermediate lemmas, "
    "and proof structures that will guide the construction of the final formal proof."
)


def cot_prompt(formal_statement: str) -> str:
    """User message for the CoT mode; the statement ends in ``:= by sorry``."""
    return COT_TEMPLATE.format(statement=formal_statement.split(":= by")[0] + ":= by sorry")


def noncot_prompt(formal_statement: str) -> str:
    """Plain completion prompt for the non-CoT mode (no chat template)."""
    return "Complete the following Lean 4 code:\n\n```lean4\n" + formal_statement.split(":= by")[0] + ":= by"


def prompt_ids(tokenizer, formal_statement: str, mode: str) -> list[int]:
    if mode == "cot":
        ids = tokenizer.apply_chat_template([{"role": "user", "content": cot_prompt(formal_statement)}],
                                            tokenize=True, add_generation_prompt=True)
        if isinstance(ids, dict) or hasattr(ids, "input_ids"):
            ids = ids["input_ids"]
        return list(ids)
    if mode == "noncot":
        return list(tokenizer.encode(noncot_prompt(formal_statement)))
    raise ValueError(f"unknown mode {mode!r}")


def _strip_comments(text: str) -> str:
    text = re.sub(r"/-.*?-/", "", text, flags=re.DOTALL)
    return re.sub(r"--.*", "", text)


def last_code_block(output: str) -> str | None:
    for pat in (r"```lean4\n(.*?)\n```", r"```lean4\n(.*?)```", r"```lean\n(.*?)```"):
        m = re.findall(pat, output, re.DOTALL)
        if m:
            return m[-1]
    return None


def proof_body(output: str, mode: str) -> str | None:
    """The tactic block the model wrote after ``:= by`` (None if there is none)."""
    if mode == "noncot":
        return output.split("```")[0]
    block = last_code_block(output)
    if block is None:
        return None
    m = re.search(r"(?:^|\s)theorem\s+.*?:=\s*by", _strip_comments(block), re.DOTALL)
    return None if m is None else _strip_comments(block)[m.end():]


def assemble(formal_statement: str, output: str, mode: str) -> tuple[str | None, str]:
    """Lean file to check, or (None, reason). Imports and the theorem statement always come from the dataset,
    never from the model, so a proof cannot pass by weakening the statement."""
    body = proof_body(output, mode)
    if body is None:
        return None, "no proof found"
    if re.search(r"\b(sorry|admit|native_decide|axiom|notation|infix|infixl|infixr|prefix|postfix|macro|macro_rules|syntax|elab|elab_rules|implemented_by|extern|unsafe|opaque)\b|apply\?|exact\?|set_option\s+maxHeartbeats", _strip_comments(body)):
        return None, "forbidden tactic"
    return formal_statement.split(":= by")[0] + ":= by" + body, "ok"
