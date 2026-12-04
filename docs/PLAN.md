# Plan (draft, 2026-12-04; frozen before the 32B fork runs)

Working copy of the plan agreed with Robert on 2026-12-04 (8B pilot, then 32B main run). Status: **draft**.
Numbers marked "pilot" are fixed after phase 3.

## Hypotheses

| | Hypothesis | Measure | Counterpart in Entropy Trail |
|---|---|---|---|
| **L1** | High-entropy positions are decision points: an alternative token changes the proof's success probability more than re-sampling with the same token. | fork importance Δ (below), high-H vs random sites, ρ(H, Δ) | H3 (not supported for apps) |
| **L2** | The effect is larger when the continuation is greedy (no later sampling noise). | Δ greedy arm vs sampling arm, paired by site | new |
| **L3** | High surprisal of the chosen tokens in a parent proof predicts failure. | logit success ~ max S, mean S, problem random effect | H4 (secondary) |
| **L4** | Decision points sit in the Lean code (tactic/lemma choice), not in the natural-language plan. | Δ by section (plan, code: tactic name, argument, term) | section analysis of H3 |
| **L5** | Entropy-guided branching finds valid proofs more efficiently than random branching or fresh samples at an equal token budget. | valid proofs per million generated tokens: branch at high-H sites vs random sites vs new samples | new (practical "taste" test) |

Fork importance per site s with success rates estimated from continuations:

$$
\Delta_s = \frac{1}{3}\sum_{a=1}^{3} \left|\hat p_{\mathrm{alt},a} - \hat p_{\mathrm{same}}\right| - \mathbb{E}\left|\hat p'_{\mathrm{same}} - \hat p_{\mathrm{same}}\right|
$$

The second term is the noise floor, bootstrapped from the same-token continuations.

## Phases and gates

1. **Setup (½–1 day).** Lean 4.9 + Mathlib commit 2f65ba7 (Goedel-Prover-V2) with the REPL; both provers
   loadable in MLX; recorder adapter (prompt format, proof extraction from the Lean code block); recorder
   validation as in Entropy Trail D-021 for both models. *Gate:* known proofs check; validation passes.
2. **8B screening (~1 day, pilot).** miniF2F test (244) × k samples; k and max tokens set after measuring output
   length (the prover writes a plan first, up to 32k tokens). Measured: pass rate per problem, length,
   tokens/s, kernel time. *Gate:* ≥ 25 problems with pass rate 10–90 %; else add MOBench/ProofNet.
3. **8B fork pilot (~½ day).** 5 problems × 2 parent proofs × 7 sites, sampling and greedy arms. Measured:
   variance of same-token success, size of Δ, timeouts; number of continuations per site for the main run.
   *Gate:* pipeline end to end, noise floor estimable.
4. **Freeze the plan.** Hypotheses, models, problem rule, site rule, outcome, criteria, before any 32B fork data.
5. **32B screening (1–2 days).** Harder problems (MOBench, PutnamBench), ~40 with intermediate pass rate.
6. **Main runs (≈ 4–6 days).** 32B on its problems; 8B on its own intermediate problems (separates model from
   domain). Runs in a queue that yields to the Studio's other model services; kernel checks run on the CPU.
7. **Analysis and report (1–2 days),** including the comparison with Entropy Trail H3.

## Fixed choices

- Two model runs never at the same time on the Studio.
- Parent proofs at T = 0.7 unless the pilot shows too few successes; continuations at the parent's temperature
  (sampling arm) and T = 0 (greedy arm).
- Outcome: Lean kernel accepts the whole proof (no `sorry`, no errors), per-proof timeout fixed in the pilot.
- Raw data under `/Volumes/Data/lean-forks/`; only derived tables enter the repository.
