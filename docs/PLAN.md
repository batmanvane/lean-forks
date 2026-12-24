# Plan v2 (frozen 2026-12-07, tag `plan-v2-frozen`)

v1 (8B pilot, then 32B fork runs at top-3 forced alternatives) is in the git history. v2 follows the 8B screening,
the fork pilot (`results/pilot-8b/NOTES.md`) and the literature review (Robert's notes, "Entropie und Weichen in
Beweisen", 2026-12-04). Status: **frozen by Robert on 2026-12-07** after the phase-2 pilots
(decisions P-002 below). Deviations from here on are numbered decisions (D-001 …) with reason.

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
| A1 | κ does not increase with entropy (outside the extreme top). | κₜ at branch positions vs Hₜ | mixed model κ ~ H + position + (1\|problem); 90 % CI of the slope inside ±0.05 κ per bit (SESOI) → supported |
| A2 | Forking value concentrates at high H through C, not κ. | share of Σν in the top 20 % of H; split into C and κ | descriptive, problem-cluster bootstrap CI |
| A3 | At equal H, κ is larger for decision tokens (tactic name, lemma/constant, term) than for naming/format tokens. | κ by token class | mixed model κ ~ class + H + (1\|problem) |
| A4 | A substantial part of taste sits at near-zero-entropy positions (H < 0.1 bit). | share of Σ log₂ v-ratios on valid proofs (and cliff mass on failed ones) at H < 0.1 | descriptive, CI; > 20 % counts as substantial |
| A5 | In failed proofs the cliff precedes the first Lean error. | position of largest v-drop vs first-error tactic | share with CI |

**Core B — can taste be handed over?** (inverse, intervention)

On problems with low success probability, a short hint h is added as a Lean comment `-- Hint: …` on the first line
of the proof (directly after `:= by`; the model writes such comments itself) and P(G | k, h) is measured. (Pilot 2:
a hint before `theorem` lowered success in every arm alike, while inside the proof the arms separated.) Hint length per
problem: L = token length of the whole cause line, clamped to [12, 24] tokens (tactic lines in valid T = 1 proofs:
median 8, p75 18, p90 27 tokens; below 12 tokens pilot 1 hints carried almost nothing); all other arms get exactly
L tokens (windows from the start of their tactic line, line breaks as " ; "); L is a covariate. Hint arms, all of
equal length:

- **cause**: the tactic line at the largest taste contribution of a valid proof of that problem (from Core A's method);
- **entropy**: the tactic line at the highest-entropy position of the same proof;
- **random**: the tactic line at a seeded random position of the same proof;
- **opening**: the first tactic line of the same proof;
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
- **Problems:** miniF2F test with corrected statements (miniF2F-v2c, arXiv 2511.03108), re-screened at T = 1 with
  16 samples (pass@1 0.258). A post-Aug-2025 set was not found in time; contamination is handled by the side check
  (renamed hypotheses) and stated as a limitation. Pools from the screening: Core A = 15–85 % success without the
  15–30 % band (164 problems, 150 with both a valid and a failed parent), 60 drawn (seeded); Core B = 1/16–30 % success without the 15–85 % band (48 problems),
  40 drawn (seeded); disjoint by construction. The overlap band (45 problems) is not used.
- **Value estimation (Core A):** per problem 1 valid + 1 failed parent (seeded; failed = Lean error or `sorry`
  inside an attempt; bare-`sorry` give-ups, memouts, timeouts and parents < 20 tokens excluded). v at every
  tactic-line boundary (n = 16 continuations); where |Δv| > 0.25 between estimates, bisection down to the token
  (n = 16 per point). **Confirmation:** both ends of every single-token step with |Δv| > 0.25 are topped up to
  n = 32; only steps still above 0.25 count as causes/cliffs (pilot 1 at n = 8: most located causes were noise;
  pilot 2: 5 of 10 parents have a confirmed step). Taste contributions and cliffs from these estimates
  (Jeffreys-smoothed for logs).
- **Branching (Core A):** at the up to 3 largest confirmed cause/cliff positions plus 1 seeded position per H bin
  (< 0.1, 0.1–0.5, 0.5–1, 1–2, ≥ 2 bit) drawn among **open positions** (latest estimate before the position with
  0.1 ≤ v ≤ 0.9; at saturated v, ν is 0 by construction — pilot 1: ~80 % of sites), alternatives covering 90 % of
  the probability mass plus 2 tail draws (CreditFilter design), **j = 16** continuations each (pilot 2 at j = 8:
  binomial SE ≈ 0.18 per alternative, noise-corrected κ differences below ≈ 0.3 vanish); ν, C, κ per position
  (binomial-noise corrected); covered mass reported; alternatives that normalise to the same tactic merged;
  `sorry`/`admit` alternatives excluded from κ.
- **Token classes:** rule-based tagger on the Lean text (tactic name, lemma/constant, term/arithmetic, hypothesis
  naming, structural keyword, whitespace/format), checked by hand on 200 main-run positions before the analysis
  (agreement reported; the tagger is fixed now and not changed after seeing outcomes).
- **Also logged per position:** surprisal of the sampled token, top-1 − top-2 margin, position (relative), tactic
  index, proof state length.
- **Outcome:** kernel acceptance via the REPL batch checker: no errors, no `sorry`, only propext /
  Classical.choice / Quot.sound (`#print axioms`), `native_decide` forbidden, 12 GB memory guard, 120 s per proof;
  `axiom`, `notation`, `macro`, `syntax`, `elab`, `unsafe`, `opaque`, `extern`, `set_option maxHeartbeats` forbidden in
  the proof body; statement always from the dataset.
- **Unit of inference:** the problem (mixed models with problem random effect; cluster bootstrap).

## Power and cost (after the phase-2 pilots)

- Core B: with 32 samples per arm and problem, a 10-point difference between two arms has ≈ 80 % power at 18
  problems (per-problem SD of the paired difference ≈ 0.15); 40 problems give ≈ 80 % power for 7 points.
- Core A: 60 problems × 2 parents × ≈ 5 branch positions ≈ 600 positions, of them ≈ 60 confirmed causes/cliffs
  (pilot 2: 5 per 10 parents). SESOI 0.05 κ per bit over the H range 0–3 bit = 0.15 κ, about the effect size of a
  cause site vs a random site in pilot 2.
- Compute (8B, batched, pilot 2 measured): Core A ≈ 400 rollouts / 22 min per parent at j = 8, ≈ 28 min at j = 16 →
  ≈ 56 h for 120 parents. Core B: locating the cause on the source proof ≈ 1,070 rollouts / ≈ 2 h per problem (long
  proofs, 190–760 tokens), arms ≈ 2.5 min each → ≈ 90 h at n = 16; Core B therefore locates the cause at n = 8 (same n = 32 confirmation, so located causes
  stay confirmed; a real cause is missed more often) → ≈ 50 h for 40 problems.
  32B replication (15 problems) ≈ 80 h. Total ≈ 8 days of Studio time, yielding to Ollama.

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

- **P-002 (2026-12-07) phase-2 pilots.** Pilot 1 (n = 8, 2026-12-06) and pilot 2 (n = 16, confirmation, open
  positions, hint placement; 5 problems each core, `/Volumes/Data/lean-forks/core-{a,b}-pilot2`) fixed: n = 16,
  n_confirm = 32, jump 0.25, j = 16 (Core B: cause located at n = 8, confirmed at 32), open positions 0.1–0.9, up to 3 causes + 1 site per H bin; hints inside the proof,
  L clamped to [12, 24], arms none/placebo/cause/entropy/random/opening (generic dropped: it measures prompt
  engineering, not taste; length controls were pilot-only); answer-leak covariate; timeout 120 s; SESOI 0.05 κ/bit.
  Pilot observations (not results): Core B inside the proof, 5 problems × 32 samples: none 0.24, placebo 0.11,
  random 0.18, entropy 0.19, cause 0.29 — without the one leaking cause hint (mathd_algebra_107) cause 0.22 vs none
  0.27. Core A: ν clearly > 0 at 4 of 5 confirmed cause/cliff sites (0.05–0.25), ≈ 0 at 41 of 43 random open sites,
  including H 1–2.6 bit. The main runs take the next 60 (A) and 40 (B) problems of the same seeded orders after the
  5 pilot problems of each core, so pilot problems are not reused.

## Deviations after freezing

- **D-001 (2026-12-07, Robert) long failed parents.** Core A main run after 10 of 120 parents: ≈ 57 min per parent
  instead of 28 (main-run parents average 267 tokens, pilot 135; one 456-token parent took 3.4 h), extrapolated
  120–180 h. Failed parents longer than 768 tokens (before the closing fence) or cut off at the generation limit
  (`finish_reason == "length"`: no cliff, the proof just stops) are no longer eligible; the seeded draw then picks
  among the remaining failed samples. Valid parents are unaffected (none is longer than 768 tokens). Effect: 13 failed
  parents replaced, one problem (algebra_amgm_sumasqdivbsqgeqsumbdiva) without an eligible failed parent replaced by
  the next in the seeded order (mathd_algebra_329). One finished parent (amc12a_2008_p8/004) drops out; its data stay
  on disk but are not analysed (the analysis reads `plan.json`; the old plan is `plan-before-D001.json`). Reported as
  a selection restriction: cliffs in long failed proofs are not covered.
- **D-002 (2026-12-16, Robert) parents of the 32B replication.** The plan left open whose proofs the 32B
  replication traces. Decision: the **same 8B parents** — the first 15 problems of the Core A main run (seeded order
  after the 5 pilots, both parents each, 30 parents). Their next-token statistics (H, S, varentropy, margin, top-k)
  are recomputed under Goedel-Prover-V2-32B (bf16, float32 head) by teacher forcing
  (`scripts/rescore_parents.py`, run `Goedel-Prover-V2-32B-rescored-core-a`); continuations, bisection and branching
  are then sampled from 32B with the main-run settings (`core_a.py --tag 32b --model … --scores-run …`). Reason: a
  paired 8B/32B comparison on identical tokens, no 32B screening needed. The tokenizers are identical (sha256 of
  tokenizer.json). Check: re-scoring with 8B itself reproduces the recordings (max |ΔH| 0.022 bit, P-001 tolerance
  0.05). The parents are off-policy for 32B; stated as such. `--max-batch 24` instead of 40 for memory (65 GB of
  weights); batching changes speed and bf16 noise only. Weights in `~/mlx-models/Goedel-Prover-V2-32B` (internal SSD;
  `/Volumes/Models` had 61 GB free).
- **D-003 (2026-12-24) arms of the contamination side check.** The plan names "renamed hypotheses and without
  docstring vs original (16 samples each, Core A problems)". No miniF2F-v2c statement among the 60 Core A main
  problems has a docstring, so that arm does not apply. Arms: `orig` (statement as is), `hyps` (hypothesis binder
  names → hyp0, hyp1, …; 36 of 60 problems have hypotheses, the other 24 are identical to `orig`), and `hyps_name`
  (as `hyps`, plus the theorem name → `problem_<sha256[:6]>`; added because the miniF2F theorem name is the
  strongest memorisation cue). Goedel-Prover-V2-8B, non-CoT, T = 1, 16 samples per problem and arm in one batch
  (seeded), same assembly and Lean check as the screening (`scripts/contamination.py`). All 120 renamed and original
  statements were checked to elaborate (with `sorry`) before the run. Read-out (descriptive, not a hypothesis):
  success rate per arm and the paired per-problem difference to `orig` with a problem bootstrap.

## Fixed choices

- Two model runs never at once on the Studio; runs yield to the Studio's other model services.
- Raw data under `/Volumes/Data/lean-forks/`; only derived tables in the repository.
- Deviations after freezing are recorded as numbered decisions with reason, like Entropy Trail's DECISIONS.md.
