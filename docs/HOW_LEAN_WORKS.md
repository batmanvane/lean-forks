# How Lean 4 works

In [Lean Forks](../README.md) the Lean 4 kernel is the judge: every proof a model writes either checks or it does not.
This note explains what happens between the text the model outputs and that yes-or-no verdict, without assuming a
background in type theory.

## Propositions as types, proofs as programs

Lean 4 is both a functional programming language and a proof assistant, built on **dependent type theory** (the
Calculus of Inductive Constructions). In a conventional programming language, types classify data: `3` has type `Nat`,
and `"hello"` has type `String`. In Lean, mathematical statements are also types, and a proof of a statement is a value
(a program) that has that type.

This is the **Curry–Howard correspondence**:

- A theorem statement `P : Prop` is a type.
- A proof `h : P` is a term of type `P`.
- An implication `P → Q` is a function type: a proof of `P → Q` is a function that takes a proof of `P` and returns a
  proof of `Q`.
- A universal statement `∀ x : ℝ, P x` is a dependent function: given any `x : ℝ`, it returns a proof of `P x`.
- An existential statement `∃ x : ℝ, P x` is a pair: a concrete witness `x` together with a proof of `P x`.

Checking whether a proof is valid therefore reduces to **type-checking**: does the term the user (or model) constructed
actually have the type claimed by the theorem?

## Tactics vs. the proof term

Nobody writes raw proof terms by hand for non-trivial mathematics. Instead, Lean provides **tactic mode**, started by
the keyword `by`. Look at the example from the [README](../README.md):

```lean
theorem mathd_algebra_616 (f g : ℝ → ℝ) (h₀ : ∀ x, f x = x ^ 3 + 2 * x + 1)
  (h₁ : ∀ x, g x = x - 1) : f (g 1) = 1 := by
  have h₂ : f (g 1) = f (1 - 1) := by
    rw [h₁]
  have h₃ : f (1 - 1) = f 0 := by norm_num
  have h₄ : f 0 = 1 := by
    rw [h₀]
    <;> norm_num
  have h₅ : f (g 1) = 1 := by
    rw [h₂, h₃, h₄]
  exact h₅
```

What happens when Lean processes this file splits cleanly into two stages:

1. **Elaboration (untrusted).** Lean runs the tactics (`have`, `rw`, `norm_num`, `exact`) step by step. Each tactic
   transforms the current list of open *goals* and silently constructs pieces of an underlying lambda-calculus
   expression — the **proof term**. Tactics can be complex, heuristic, or even written by users; they can search
   libraries (`Mathlib`), invoke decision procedures, or call external tools. None of this is trusted.
2. **Kernel verification (trusted).** Once all goals are closed, the finished proof term is handed to the **Lean
   kernel**, a small, standalone type-checker (a few thousand lines of C++). The kernel never sees the tactics, the
   model, or how the proof was found. It checks every single inference rule from the ground up against the axioms of
   dependent type theory. If one step is off, the kernel rejects the term.

This separation is known as the **de Bruijn criterion**. It is the reason a proof written by a language model — which
may hallucinate freely while searching — can still be accepted with mathematical certainty: the model only has to
produce a sequence of tactics that elaborates to a term the kernel accepts.

## What "the kernel accepts it" guarantees — and what it does not

In `lean-forks`, a sampled proof counts as valid only if:

1. Lean finishes with no errors within the timeout (120 s).
2. The proof contains no `sorry` (Lean's placeholder axiom for an unfinished proof) and no custom `axiom`.
3. Printing the theorem's axiom dependencies (`#print axioms`) shows at most Lean's three standard classical axioms:
   - `propext` (propositional extensionality: equivalent propositions are equal),
   - `Classical.choice` (the axiom of choice),
   - `Quot.sound` (quotient soundness).

Under those conditions, the statement really does follow logically from the foundations of mathematics, and no bug in
the tactic framework or hallucination by the model can smuggle in a false step.

There is, however, **one thing the kernel cannot check**: whether the formal statement in Lean matches the informal
mathematical question you had in mind. If a definition has a subtle edge case (for instance, natural-number subtraction
truncating `1 - 2` to `0`, or a missing non-degeneracy hypothesis), the kernel will happily certify a proof of the
wrong statement. That is why `lean-forks` uses `miniF2F-v2c` (which fixes known statement bugs in the original
benchmark), and why human review of *statements* remains essential even when *proofs* are machine-checked.

## Why Lean matters for this experiment

In [Entropy Trail](https://github.com/batmanvane/entropytrail), the output was a small HTML app, and judging whether
two branches differed meaningfully required screenshot distances and LLM raters — a noisy, soft judge.

Lean replaces that judge with a sharp binary wall:

- Every completed token sequence `x` either elaborates to a kernel-checked proof (`x ∈ G`) or it does not (`x ∉ G`).
- There is no rater drift, no partial credit, and no ambiguity about whether a forked branch succeeded.
- Because the checker is exact and deterministic, the prefix value `v(x_{<t}) = P(X ∈ G | k, x_{<t})` is a clean
  empirical quantity, and a jump in `v` marks a genuine decision in the proof rather than a stylistic change.

## Further reading

- [Theorem Proving in Lean 4](https://lean-lang.org/theorem_proving_in_lean4/) — the standard introduction to Lean's
  type theory and tactics.
- [Mathematics in Lean](https://leanprover-community.github.io/mathematics_in_lean/) — how `Mathlib` is used in
  practice.
- [docs/SETUP.md](SETUP.md) — how the local Lean 4 workspace and REPL are configured for this repository.
