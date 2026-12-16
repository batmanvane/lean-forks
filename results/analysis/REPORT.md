# Lean Forks — analysis of the 8B main runs (plan v2, frozen)

*16 December 2026. Goedel-Prover-V2-8B, T = 1, miniF2F-v2c. Core A: 60 problems × 2 parents (120 parents,
512 branch sites). Core B: 40 problems × 6 arms × 32 samples. Produced by `scripts/analyze.py` (commit in
`summary.json`); tables `core_a_sites.csv`, `core_b_arms.csv`, `a5_errors.json`. The 32B replication (D-002) and the
contamination side check are still running or pending; this report covers the 8B data only.*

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

## Open

- 32B replication of A1–A4 on the same parents (D-002), running since 16 December.
- Contamination side check (renamed hypotheses, no docstring), after the 32B run (no two model runs at once).
