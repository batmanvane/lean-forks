# Plan v2 (draft, 2026-12-04; frozen before the main runs)

v1 (8B pilot, then 32B fork runs at top-3 forced alternatives) is in the git history. v2 follows the 8B screening,
the fork pilot (`results/pilot-8b/NOTES.md`) and the literature review (Robert's notes, "Entropie und Weichen in
Beweisen", 2026-12-04). Status: **draft for Robert's approval**. Numbers marked *pilot* are fixed after phase 2.

## The picture

Generating is cheap; choosing is the art. A prover writes many different valid proofs (89 % of the valid 8B
screening proofs have distinct tactic sequences) and many more invalid ones. Entropy Trail found the same for apps:
plenty of output, few apps that work and are new, and high-entropy forks did not decide which (H3). What is needed is
someone who knows what to look for — taste. This study measures taste in a setting with a perfect judge of validity,
the Lean kernel: **where in a proof it sits, whether entropy marks it, and how compactly it can be handed over.**

## Framework

A proof x = (x₁ … x_T) for prompt k has probability p(x | k) = ∏ₜ p(xₜ | k, x<t). G is the set of proofs the kernel
accepts (no `sorry`, standard axioms only). Then

- **success probability** P(G | k) = Σ_{x∈G} p(x | k) (what screening estimates);
- **value of a prefix** v(x<t) = P(G | k, x<t), with v(x<t) = Σₐ p(a | x<t) v(x<t, a) (a martingale along a sample);
- **forking value** νₜ = Var_{a∼p}[v(x<t, a)] = Cₜ · κₜ, with fork probability Cₜ = 1 − Σₐ p(a)² (mechanically
  tied to entropy, Cₜ ≤ Hₜ) and **fork consequence κₜ** = νₜ / Cₜ (half the expected squared value difference
  given that two draws differ); Σₜ E[νₜ] = P(G | k)(1 − P(G | k)) — the outcome uncertainty is spent exactly at the positions;
- **taste in bits**: selecting successes turns p(· | k) into p(· | k, G); the information needed is
  KL(p(· | k, G) ‖ p(· | k)) = −log₂ P(G | k). Along a valid proof x* it splits exactly into per-token
  contributions: −log₂ P(G | k) = Σₜ log₂[v(x*≤t) / v(x*<t)] — the **causes** of the success. For a failed proof the
  same with 1 − v (the **cliffs**).

Entropy Hₜ measures freedom of choice; κₜ and the per-token taste contributions measure what the choice is worth.
Literature (CreditFilter 2611.27227 on math: κ flat in entropy rank except the top 0.25 %; Cliff Tokens 2606.25524:
9–48 % of cliffs at near-zero entropy; our 8B pilot: unweighted effect flat in H) suggests that entropy tracks C, not
κ. None of this has been measured with a sound verifier, by token class, or turned into an intervention.

## Hypotheses

**Core A — where does taste sit?** (forward, measurement)

| | Hypothesis | Measure | Test |
|---|---|---|---|
| A1 | κ does not increase with entropy (outside the extreme top). | κₜ at branch positions vs Hₜ | mixed model κ ~ H + position + (1\|problem); slope CI inside ±SESOI (*pilot*) → supported |
| A2 | Forking value concentrates at high H through C, not κ. | share of Σν in the top 20 % of H; split into C and κ | descriptive, problem-cluster bootstrap CI |
| A3 | At equal H, κ is larger for decision tokens (tactic name, lemma/constant, term) than for naming/format tokens. | κ by token class | mixed model κ ~ class + H + (1\|problem) |
| A4 | A substantial part of taste sits at near-zero-entropy positions (H < 0.1 bit). | share of Σ log₂ v-ratios on valid proofs (and cliff mass on failed ones) at H < 0.1 | descriptive, CI; > 20 % counts as substantial |
| A5 | In failed proofs the cliff precedes the first Lean error. | position of largest v-drop vs first-error tactic | share with CI |

**Core B — can taste be handed over?** (inverse, intervention)

On problems with low success probability, a short hint h is added to the prompt (a Lean comment before the
theorem) and P(G | k, h) is measured. Hint length per problem: L = token length of the whole cause line, capped at
24 tokens (tactic lines in valid T = 1 proofs: median 8, p75 18, p90 27 tokens), so the cause is never cut; all other
arms get exactly L tokens; L is a covariate. Pilot length controls: cause and random as fixed 12- and 24-token
windows. Hint arms, all of equal length:

- **cause**: the tactic line at the largest taste contribution of a valid proof of that problem (from Core A's method);
- **entropy**: the tactic line at the highest-entropy position of the same proof;
- **random**: the tactic line at a seeded random position of the same proof;
- **opening**: the first tactic line of the same proof;
- **generic**: a strategy skeleton from a fixed list (Burton 2601.16172 style), seeded draw;
- **placebo**: an irrelevant comment; **none**: no hint (baseline).

cause/entropy/random/opening come from the same valid proof and have the same length, so leaked proof text is
equal across them; what differs is *which* decision is handed over.

Answer-leak covariate: the decisive line often contains the answer itself (pilot 2: `refine' ⟨4, -3, 5, …⟩` in
mathd_algebra_107, 18/32 vs 4/32 without hint). Each hint gets `leak` = it contains numbers (other than 0/1) absent from
the statement, or a witness tactic (`use`, `exists`, `refine/exact ⟨…⟩`) (`leanforks.leak`, deterministic from text).
B1/B2 are additionally reported with `leak` as a fixed effect and restricted to non-leaking hints (sensitivity
analysis); a cause effect that only survives through leaking hints counts as answer transfer, not decision transfer.

| | Hypothesis | Measure | Test |
|---|---|---|---|
| B1 (primary) | Cause hints raise success more than entropy hints. | P(G \| k, h) | mixed logistic success ~ arm + (1\|problem), cause vs entropy, one-sided |
| B2 | Cause hints beat random and opening hints; entropy hints do not beat random. | same | same model, Holm-corrected |
| B3 | Taste transfer efficiency: bits gained per hint token, log₂ P(G\|k,h) − log₂ P(G\|k), is highest for cause hints. | bits per token | descriptive, CI |

**Side checks** (not hypotheses): contamination — success with renamed hypotheses and without docstring vs
original (16 samples each, Core A problems); replication of A1–A4 with Goedel-Prover-V2-32B (bf16) on a subset;
RL contrast (DeepSeek-Prover-V1.5-SFT vs -RL, if both weights are public and run in our Lean) exploratory only.

## Design

- **Model:** Goedel-Prover-V2-8B (bf16, MLX, recorder validated). 32B in bf16 (≈ 65 GB) for the replication; no
  quantisation (it would change the entropies under study).
- **Mode:** non-CoT completion (our prompt variant; Goedel's official prompt asks for a plan first — stated as
  such). CoT is out of scope for v2.
- **Distribution:** entropy and all continuations from the same distribution: **T = 1.0, top-p 1** (Goedel's own
  pipeline samples at T = 1.0). The T = 0.7 screening and pilot are pilot data only.
- **Problems:** miniF2F test with corrected statements (miniF2F-v2c, arXiv 2511.03108) plus a set formalised after
  Goedel-V2's release (Aug 2025), *pilot* decides which (e.g. USAMO 2026 if public). Re-screening at T = 1, 16
  samples per problem. Core A: problems with 15–85 % success, 60 drawn (seeded). Core B: problems with 2–30 %
  success that have a valid proof among ≤ 64 samples, 40 drawn; disjoint from Core A.
- **Value estimation (Core A):** per problem 1 valid + 1 failed parent. v at every tactic-line boundary
  (n = 8 continuations, *pilot*); where v changes by more than a threshold between boundaries, bisection down to the
  token (n = 8 per step). Taste contributions and cliffs from these estimates (Jeffreys-smoothed for logs).
- **Branching (Core A):** at the located cause/cliff positions plus positions stratified by H (bins < 0.1, 0.1–0.5,
  0.5–1, 1–2, ≥ 2 bit), alternatives covering 90 % of the probability mass plus 2 tail draws (CreditFilter design),
  8 continuations each; ν, C, κ per position; covered mass reported; alternatives that normalise to the same tactic
  merged; `sorry`/`admit` alternatives excluded from κ.
- **Token classes:** rule-based tagger on the Lean text (tactic name, lemma/constant, term/arithmetic, hypothesis
  naming, structural keyword, whitespace/format), checked by hand on 200 positions (*pilot*).
- **Also logged per position:** surprisal of the sampled token, top-1 − top-2 margin, position (relative), tactic
  index, proof state length.
- **Outcome:** kernel acceptance via the REPL batch checker: no errors, no `sorry`, only propext /
  Classical.choice / Quot.sound (`#print axioms`), `native_decide` forbidden, 12 GB memory guard, timeout *pilot*;
  `axiom`, `notation`, `macro`, `syntax`, `elab`, `unsafe`, `opaque`, `extern`, `set_option maxHeartbeats` forbidden in
  the proof body; statement always from the dataset.
- **Unit of inference:** the problem (mixed models with problem random effect; cluster bootstrap).

## Power and cost (estimates; recomputed after phase 2)

- Core B: with 32 samples per arm and problem, a 10-point difference between two arms has ≈ 80 % power at 18
  problems (per-problem SD of the paired difference ≈ 0.15); 40 problems give ≈ 80 % power for 7 points.
- Core A: 60 problems × 2 parents × ≈ 10 branch positions ≈ 1,200 positions (precision of the κ slope computed in
  phase 2 from the pilot's variance; CreditFilter used ≈ 23k positions at J = 8 on one model).
- Compute at ≈ 30 tok/s and ≈ 5 s per continuation (8B): re-screening ≈ 11 h; Core A ≈ 95 h; Core B ≈ 33 h;
  32B replication (15 problems) ≈ 80 h. Total ≈ 9–10 days of Studio time, yielding to Ollama. Batched rollouts with a
  shared prefix cache could cut this 3–5× (phase 0 option).

## Phases and gates

0. **Instruments (1–2 days):** T = 1 recording; tactic-boundary parser; token-class tagger; v-estimation with
   bisection; mass-covering branching; hint prompts; checker additions. *Gate:* unit tests, recorder validation at
   T = 1.
1. **Re-screening at T = 1 (≈ ½ day):** miniF2F-v2c + fresh set, 16 samples. *Gate:* ≥ 60 problems for Core A and
   ≥ 40 for Core B.
2. **Pilot of the new instruments (≈ 1 day):** 5 problems Core A, 5 problems Core B. Fixes SESOI, n per boundary,
   bisection threshold, hint length, timeout. *Gate:* pipeline end to end; noise floor of κ estimable; hints parse.
3. **Freeze** this plan (hypotheses, problem rule, arms, n, analysis) with Robert, before any main-run data.
4. **Core A main run (8B).** 5. **Core B main run (8B).** 6. **32B replication, side checks.**
7. **Analysis and report**, incl. the comparison with Entropy Trail H3 and the taste-in-bits picture for both.

## Decisions during phase 0

- **P-001 (2026-12-05) batched generation.** All samples of a prompt (screening) and all continuations of a prefix
  (core A/B) are generated as one batch (`generate_batch`), 6–9× faster. Batched kernels are not bitwise equal to
  single-sequence ones: recorded H/S differ from single-sequence teacher forcing by max 0.036 / 0.18 bit (p99 0.024 /
  0.055, `_validation/batch-8b.json`), the bf16 noise level of Entropy Trail D-021. Tolerance for batched recordings:
  max |ΔH| ≤ 0.05 bit. The first ~60 samples of the T = 1 screening were generated singly (meta `generator`).

## Fixed choices

- Two model runs never at once on the Studio; runs yield to the Studio's other model services.
- Raw data under `/Volumes/Data/lean-forks/`; only derived tables in the repository.
- Deviations after freezing are recorded as numbered decisions with reason, like Entropy Trail's DECISIONS.md.
