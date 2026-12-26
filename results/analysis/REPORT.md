# Lean Forks — analysis (plan v2, frozen)

*16 December 2026. Goedel-Prover-V2-8B, T = 1, miniF2F-v2c. Core A: 60 problems × 2 parents (120 parents,
512 branch sites). Core B: 40 problems × 6 arms × 32 samples. Produced by `scripts/analyze.py` (commit in
`summary.json`); tables `core_a_sites.csv`, `core_b_arms.csv`, `a5_errors.json`.*

*Added 24 December: 32B replication (D-002). Added 25 December: contamination side check (D-003). With these the
frozen plan is complete. 26 December: `scripts/analyze.py` (all three data sets) and `scripts/contamination.py summary`
re-run from the raw data; all tables are identical, the summaries differ only in the recorded commit and, for the
variational Bayes check, in the seventh digit.*

Before the analysis: the token tagger was checked by hand on 200 seeded main-run positions (blind labels; agreement
0.96, Cohen's κ 0.95; `results/core-a-main/tagger-check/`). Analysis choices the plan left open are listed in the
docstring of `scripts/analyze.py`; they were committed before the first run. One change after the first run: A2 now
reports weighted means instead of top/rest ratios, because the ratios were undefined (see A2); A5 compares
the first visible character of the cliff token (the first run compared the token start, so a leading space put
every `sorry` cliff "before" its own `sorry`; 68 % → 24 %).

## Summary

| | Hypothesis | Result | Verdict |
|---|---|---|---|
| A1 | κ does not increase with H | slope −0.014 κ/bit, 90 % CI [−0.038, 0.009], inside ±0.05 | **supported** (for H ≳ 0.5 bit, see below) |
| A2 | ν concentrates at high H through C, not κ | 100 % of ν (heads) / 95 % [86, 99] (with tails) above the 80th H-percentile (0.24 bit); κ flat (A1) while C rises | **supported, partly by construction** |
| A3 | κ larger for decision than for naming/format tokens | +0.036 κ, 95 % CI [0.001, 0.072], one-sided p = 0.022 | **supported (weak)** |
| A4 | > 20 % of taste at H < 0.1 bit | valid 28 % [19, 37]; failed 12 % [4, 21]; on confirmed steps only 0 % and 5 % | **not supported on confirmed steps** |
| A5 | cliff precedes the first Lean error | 24 % [13, 38] of 50 located cliffs before, 50 % at, 26 % after the first error | **not supported** (the cliff is mostly the failing token itself) |
| B1 | cause hints > entropy hints | 17.4 % vs 15.0 %, log-odds +0.19 [−0.13, 0.51], one-sided p = 0.12 | **not supported** |
| B2 | cause > random, cause > opening; entropy not > random | +0.34 (p 0.030, Holm 0.089); +0.21 (p 0.079, Holm 0.16); entropy vs random +0.14 (p 0.26) | **not supported after Holm**; entropy ≯ random as predicted |
| B3 | bits per hint token highest for cause | cause 0.024 [−0.007, 0.053], entropy 0.012, opening −0.009, random −0.015, placebo −0.023 | ordering as predicted, CIs overlap |

In one sentence: **where a proof is decided is not where the model is unsure** — the consequence of a fork (κ) is
flat in entropy and entropy only marks how often a fork happens (C); but handing the decisive line over as a hint
helped only slightly more than handing over the most uncertain line, and the difference is within noise.

Replication and side check (sections below): the 32B model on 15 of the problems is consistent with this and decides
no hypothesis (A1 slope −0.019, 90 % CI [−0.058, 0.020]); renaming hypotheses and theorem names leaves the 8B solve
rate within a few points and loses no problem, so the solve rates do not rest on memorised statements.

## Core A — where does taste sit?

**Counts.** 120 parents, 512 branch sites (442 H-bin, 13 causes, 57 cliffs); 62 parents with at least one confirmed
single-token step (13 causes in valid, 57 cliffs in failed proofs — failed proofs fall off a cliff much more often
than valid ones climb one). κ is defined at 216 sites (at least two head alternatives after merging); 24 alternatives
were merged (same Lean lexeme) and 66 `sorry`/`admit` alternatives dropped.

**What κ can see.** Branching tries the alternatives that cover 90 % of the probability mass. Where the top token
alone has ≥ 90 % (H below roughly 0.5 bit), there is one head alternative, C = ν = 0 and no κ. So A1–A3 describe
positions with H ≳ 0.5 bit; only 2 sites with κ have H < 0.5. This is a property of the frozen design (CreditFilter's),
not a finding.

**A1.** Mixed model κ ~ H + rel_pos + (1 | problem), 208 sites, 58 problems (8 sites above the 99.75th H-percentile,
2.73 bit, excluded): slope −0.014 κ per bit, 90 % CI [−0.038, 0.009] — inside the SESOI of ±0.05, so κ does not
increase with entropy. Mean κ by H: 0.056 (0.5–1 bit, 81 sites), 0.048 (1–2, 96), 0.022 (≥ 2, 29). Sensitivity: H-bin
sites only +0.014 [0.003, 0.025] (inside SESOI); valid parents +0.008 [−0.017, 0.033] (model did not fully converge);
failed parents −0.032 [−0.071, 0.008]; without merging and `sorry` exclusion −0.061 [−0.092, −0.029] (raw κ even
falls with H).

**A2.** Weighted by inverse inclusion probability over the H-bin sites: all head-based ν lies above the 80th
percentile of open-position H (0.24 bit) — necessarily, since below it C = 0 (above). Exploratory, counting the rest
mass as one more alternative with the pooled tail rate: 95 % [86, 99] above the threshold. Mean C above the threshold
0.28, below 0; mean κ above 0.011 (weighted), below undefined. Together with A1 (κ flat over 0.5–2.7 bit) forking
value concentrates at high entropy because forks *happen* there, not because they matter more.

**A3.** κ ~ class group + H + (1 | problem), 216 sites: decision tokens (tactic, lemma, term; 98 sites) +0.036 κ
over naming/format tokens (68 sites), 95 % CI [0.001, 0.072], one-sided p = 0.022. Mean κ by class: lemma 0.079,
tactic 0.073, structure 0.050, term 0.043, naming 0.037, format 0.019. The order is the expected one; the effect is
small and its CI touches zero.

**A4.** Per-token taste contributions exist only for single-token steps found by bisection (68 in valid, 117 in failed
parents). Share of their positive log₂-ratio mass at H < 0.1 bit: valid 28 % [19, 37], failed 12 % [4, 21]. But most of
these steps are not confirmed (the change between neighbouring estimates is below 0.25 after topping up to n = 32,
i.e. mostly estimation noise). On confirmed steps only: valid 0 of 11 positive steps (0 %), failed 5 % [0, 15] of 53.
A confirmed jump at a position where the model is almost certain needs the sampled token to be one of the rare
alternatives; that hardly happens in 120 parents. A4 as stated (> 20 %) is therefore **not supported**; the primary
28 % is driven by unconfirmed steps.

**A5.** 60 failed parents: 28 failed through a `sorry` inside an attempt, 32 with a Lean error (positions from a
re-run of the REPL). 50 have a confirmed cliff. Compared at the first visible character of the cliff token: 12 cliffs
(24 %, 95 % CI [13, 38]) lie before the first error, 25 at it, 13 after it. For `sorry` parents (20) the cliff is the
`sorry` token itself in 18 cases — the model's decision to give up is the cliff. For parents with a Lean error (30):
10 before, 7 at, 13 after, half in the same line. Cliffs *after* the first error are possible because Lean reports
some errors (e.g. unsolved goals of a `have … := by` block) at the start of the block, before the tactic that
actually fails. A5 as stated is **not supported**: the value does not fall earlier than Lean complains; mostly it
falls at the failing token.

## Core B — can taste be handed over?

**Counts.** 40 problems; a cause was located on the source proof in 36, confirmed (n = 32) in 14; in 4 problems the
cause defaulted to the first line (cause = opening). Leaking hints (new numbers or a witness tactic): cause 8,
random 8, opening 6, entropy 4.

**Success rates.** none 13.5 %, placebo 12.3 %, random 13.4 %, opening 14.8 %, entropy 15.0 %, cause 17.4 %.

**B1/B2.** Logistic GLM with problem fixed effects and problem-clustered SEs (statsmodels has no frequentist mixed
logistic model; same within-problem contrast). B1 cause vs entropy: log-odds +0.19, 95 % CI [−0.13, 0.51], one-sided
p = 0.12 — not supported. B2 (Holm over three one-sided tests): cause vs random +0.34, p = 0.030 (Holm 0.089); cause vs
opening +0.21, p = 0.079 (Holm 0.16); entropy vs random +0.14, p = 0.26 (Holm 0.26). Bayesian random-intercept check
(variational, `BinomialBayesMixedGLM`): cause vs entropy +0.19 (posterior SD 0.08), opening −0.03 (0.08), random −0.15
(0.08); the variational SDs are known to be too small.

**Sensitivity.** With `leak` as a fixed effect: B1 +0.17 (p = 0.15), cause vs random +0.33 (Holm 0.094). Non-leaking
hints only: B1 +0.27 (p = 0.084), cause vs random +0.23 (Holm 0.26), entropy vs random −0.03. The cause advantage does
not come from leaked answers. Problems with a confirmed cause (14): rates cause 21.9 %, opening 19.0 %, entropy 17.9 %,
random 14.5 %; cause vs random +0.53 (Holm 0.034), B1 +0.27 (p = 0.17).

**B3.** Bits gained over no hint per hint token (Jeffreys-smoothed, mean over problems): cause 0.024 [−0.007, 0.053],
entropy 0.012 [−0.014, 0.038], opening −0.009, random −0.015, placebo −0.023. A hint of 12–24 tokens moves success by
less than half a bit even for cause hints; an irrelevant comment costs a quarter bit.

**Power.** The plan expected 80 % power for a 7-point difference at 40 problems. The observed cause–entropy difference
is 2.4 points; the experiment is not able to separate effects of that size.

## Reading

- The measurement side (A1–A3) agrees with CreditFilter and the Entropy Trail H3 result, now with a sound verifier:
  entropy is a good map of *where the model forks* and a poor map of *which forks matter*. Within the forks the
  model actually explores, a decision's weight does not depend on how uncertain the model was.
- The near-certain decisions predicted by A4 (and by the Cliff Tokens paper) did not show up among confirmed steps.
  In these proofs, value changes happen where the model has real alternatives.
- Failed proofs fall at one identifiable token, mostly the one Lean rejects or the `sorry` itself, not earlier (A5).
- Handing over the deciding line helps a little and in the predicted order (cause > entropy ≈ opening > random >
  placebo), but with 40 problems and 32 samples per arm the differences are not significant after correction. Taste,
  as measured here, is hard to hand over as a short hint.

Related work with sources, and which of these results replicate, differ from or add to it:
[docs/RELATED_WORK.md](../../docs/RELATED_WORK.md) (search of 26 December 2026). Two points from it: A5 differs from
Li et al. (EMNLP 2026), where LLM annotators place 77.3 % of root causes before the Lean error position, with the
caveat that only single-token drops above 0.25 are located here; and in the Cliff Tokens paper the near-zero-entropy
class holds 69–74 % of all tokens, so it is under-represented among its cliffs, which fits A4 on confirmed steps.

## 32B replication (D-002)

Goedel-Prover-V2-32B (bf16) traced the same 30 parents as the 8B run on the first 15 Core A main problems, after
re-scoring the 8B parents with the 32B model (validation: 8B self-rescore max |ΔH| 0.022 bit). The parents are
off-policy for 32B. Run 16–24 December; three interruptions (macOS update, a session end, a kernel panic from parallel
benchmarks) cost about 40 h but no data: each restart skipped finished parents and re-ran the interrupted one from its
seed. Results in `results/analysis-32b/`.

Because 15 problems give a quarter of the main run's positions, the 8B numbers are shown both for the full main run
and for the same 15 problems (`results/analysis-8b-matched15/`, exploratory, same analysis code, 8B data restricted via
`/Volumes/Data/lean-forks/core-a-main-matched15`).

| | 8B, 60 problems | 8B, same 15 | 32B, same 15 |
|---|---|---|---|
| sites / with κ / parents with confirmed step | 512 / 216 / 62 | 135 / 57 / 13 | 134 / 48 / 11 |
| A1 slope of κ on H (90 % CI) | −0.014 [−0.038, 0.009] supported | +0.026 [−0.007, 0.060] inconclusive | −0.019 [−0.058, 0.020] inconclusive |
| A2 tail-based ν share in top-20 % H | 0.95 [0.86, 0.99] | 0.98 [0.89, 1.00] | 1.00 [1.00, 1.00] |
| A3 decision − rest κ (95 % CI), one-sided p | +0.036 [0.001, 0.072], 0.022 | +0.022 [−0.022, 0.066], 0.16 | +0.012 [−0.038, 0.062], 0.32 |
| A4 low-H share, valid / failed (confirmed only) | 28 % / 12 % (0 / 5 %) | 39 % / 25 % (0 / 0 %) | 19 % / 7 % (0 / 0 %) |
| A5 cliffs evaluable, share before the error | 50, 24 % | 9, 22 % | 3, 2 of 3 |

Reading:

- No result changes direction in a way the data can distinguish. With 15 problems no hypothesis reaches its
  criterion in either model, including 8B, so the replication is a consistency check, not an independent test.
- The A1 slope stays near zero for 32B; its 90 % interval (±0.04) is just wider than the ±0.05 band allows.
- A4 stays unsupported: the 32B low-entropy shares are lower than 8B's, and no confirmed step lies at H < 0.1.
- A5 almost disappears for 32B: only 3 of 15 failed parents have a confirmed cliff (8B on the same parents: 9). The
  32B continuations from the failed 8B prefixes mostly fail before the `sorry` line already, so there is no single
  step where the value falls.
- At the 38 positions selected in both runs (exploratory), the two models agree closely on *how open* a fork is
  (Spearman ρ of C = 0.95, of H = 0.92) but only weakly on *how much it matters* (ρ of ν = 0.40, of κ = 0.22, n = 17).
  Part of this is estimation noise (16 rollouts per alternative), which was not separated here.

## Contamination side check (D-003)

Question: does the 8B prover solve the 60 Core A problems because it memorised the miniF2F statements? If so, renaming should cost a lot. Arms (variants fixed before generation, `/Volumes/Data/lean-forks/contamination/variants.json`): **orig**; **hyps**: hypothesis binders renamed to `hyp0`, `hyp1`, … (changes 36 of 60 statements; the other 24 have no named hypotheses and are the same statement resampled, a noise control); **hyps_name**: additionally the theorem renamed to a neutral `problem_<hash>` (an addition to the plan, D-003). No statement has a docstring, so the planned docstring arm does not exist. 8B, non-CoT, T = 1, 16 samples per problem and arm. Descriptive read-out; 95 % intervals from a problem bootstrap (`scripts/contamination.py summary`, `results/contamination/`).

| | rate | 95 % CI | problems solved |
|---|---|---|---|
| orig | 57.7 % | [52.6, 62.9] | 60/60 |
| hyps | 54.6 % | [49.1, 59.9] | 60/60 |
| hyps_name | 55.4 % | [51.0, 59.5] | 60/60 |
| screening run (same statements, earlier) | 57.1 % | | |

| paired difference to orig | all 60 | 36 with renamed hypotheses | 24 unchanged (noise control) |
|---|---|---|---|
| hyps | −3.1 pp [−7.4, +1.4] | −5.2 pp [−10.9, +0.3] | 0.0 pp [−6.8, +6.8] |
| hyps_name | −2.3 pp [−7.1, +2.7] | +0.5 pp [−6.1, +7.3] | −6.5 pp [−12.8, 0.0] |

Reading: no sign that success rests on memorised statements. No problem is lost in any arm (all 60 stay solved), every interval includes zero, and the pattern is not consistent: renaming the hypotheses costs up to ~5 pp, but renaming hypotheses *and* the theorem costs nothing on the same 36 problems, while the theorem name alone (24 problems) costs ~6 pp. A small sensitivity of a few points to surface form cannot be excluded; memorisation strong enough to explain the solve rates can. The check says nothing about contamination by proofs of related statements, and it was run for 8B only.

## Open

- Nothing from the pre-registered plan. Possible follow-ups: more problems for B (power), contamination check for 32B.
