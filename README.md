# Lean Forks

Does the entropy of a language model mark the positions where a result is decided, when a strict checker
decides the outcome? A local prover model writes whole Lean 4 proofs. Along each proof we measure how likely it
still is that the proof can be completed, find the tokens where this probability jumps, and ask whether the
model's own uncertainty (entropy) points to them. Then we hand the decisive line of a proof to the model as a hint
and test whether it helps more than other lines of the same proof.

This is the follow-up to **[Entropy Trail](https://github.com/batmanvane/entropytrail)**, which asked the same
question for small HTML apps. There the answer was no: forcing a different token at a high-entropy position changed
the app no more than re-sampling did (H3). But apps can only be judged softly, by the distance between screenshots
and by raters. A proof either checks or it does not. If entropy marks decisions here but not there, uncertainty
marks where it matters only when a sharp checker exists.

|  | Entropy Trail | Lean Forks |
|---|---|---|
| model | Qwen3.5-9B | Goedel-Prover-V2-8B (32B for a replication) |
| output | a single-file HTML app | a Lean 4 proof of a miniF2F problem |
| judge | screenshot distance, rating agents | the Lean kernel: valid or not ([how Lean works](docs/HOW_LEAN_WORKS.md)) |
| question at a fork | does another token lead to a *different* app? | does another token change the *chance of a valid proof*? |
| result | high-entropy forks did not matter more than noise | the same: how much a fork matters does not grow with entropy; the deciding line helps as a hint, but not significantly (see [Results](#results)) |

## Results

*As of 26 December 2026. All parts of the frozen plan are run and analysed. Full report with every number, the
sensitivity checks and the limits: [results/analysis/REPORT.md](results/analysis/REPORT.md).*

**Core A, where does the decision sit?** Goedel-Prover-V2-8B, 60 problems, 120 proofs, 512 positions.

| | Hypothesis | Result | Verdict |
|---|---|---|---|
| A1 | how much a fork matters (κ) does not grow with entropy | slope −0.014 κ per bit, 90 % CI [−0.038, 0.009], inside ±0.05 | supported (for entropy above about 0.5 bit) |
| A2 | forking value sits at high entropy because forks happen there, not because they matter more | 95 % [86, 99] of the forking value above the 80th entropy percentile; κ flat | supported, partly by construction |
| A3 | tactic and lemma tokens matter more than naming and format | +0.036 κ, 95 % CI [0.001, 0.072], p = 0.022 | supported, weak |
| A4 | more than 20 % of the decision sits at near-zero entropy | 28 % (valid proofs) on all located steps, the planned measure, but 0 % and 5 % (valid, failed) on confirmed steps | not supported on confirmed steps |
| A5 | in failed proofs the value falls before the first Lean error | 24 % of 50 cliffs before, 50 % at, 26 % after the error | not supported |

**Core B, can the decision be handed over?** 40 harder problems, 6 hint arms, 32 samples each.

| hint | none | placebo | random line | first line | highest-entropy line | cause line |
|---|---|---|---|---|---|---|
| proofs that check | 13.5 % | 12.3 % | 13.4 % | 14.8 % | 15.0 % | 17.4 % |

The order is the predicted one, but cause against entropy (B1) is not significant (log-odds +0.19, 95 % CI
[−0.13, 0.51], one-sided p = 0.12), and cause against random or first line (B2) is not significant after Holm
correction. The experiment was planned for a difference of 7 points; the observed one is 2.4.

**In one sentence:** entropy shows where the model forks, not which forks matter, and the deciding line is hard to
hand over as a short hint.

**Replication with the 32B model (D-002).** Goedel-Prover-V2-32B on the same 30 proofs of 15 problems: the A1 slope
stays near zero (−0.019, 90 % CI [−0.058, 0.020]), A4 stays unsupported. With 15 problems no hypothesis reaches its
criterion in either model, so this is a consistency check, not an independent test.

**Contamination side check (D-003).** Renaming the hypotheses, or the hypotheses and the theorem, leaves the 8B
solve rate within a few points (57.7 % original, 54.6 % and 55.4 % renamed; every interval of the difference
includes zero) and no problem is lost: no sign that the model solves these problems from memorised statements.

**How this fits the literature** ([docs/RELATED_WORK.md](docs/RELATED_WORK.md), search of 26 December 2026). A1 and
A2 replicate CreditFilter ([arXiv 2611.27227](https://arxiv.org/abs/2611.27227)), whose quantities and instrument this
study uses, in a new domain and for the first time with an exact verifier. That entropy is a poor marker of the
positions that matter is therefore not a new finding. As far as the search shows, new are the measurement under the
Lean kernel at token resolution, the breakdown by Lean token class (A3), the comparison of the cliff with the first
Lean error (A5), the hint comparison with matched controls (Core B) and the pure renaming test. A5 differs from
Li et al. ([EMNLP 2026](https://aclanthology.org/2026.emnlp-main.1932/)), where LLM annotators place 77.3 % of root
causes before the Lean error; A4 differs from the usual reading of Cliff Tokens
([arXiv 2606.25524](https://arxiv.org/abs/2606.25524)).

**Limits.** Forks are measured among the alternatives that cover 90 % of the probability, so A1 to A3 describe
positions above about 0.5 bit. Two analysis choices were changed after the first run and are marked in the report
(A2 reports weighted means; A5 compares the first visible character of the token). The comparison of 8B on the same
15 problems is exploratory.

**Where things are.**

| | |
|---|---|
| [results/analysis/](results/analysis/) | report, `summary.json` and tables for the 8B main runs (Core A and B) |
| [results/analysis-32b/](results/analysis-32b/), [results/analysis-8b-matched15/](results/analysis-8b-matched15/) | 32B replication and 8B on the same 15 problems |
| [results/contamination/](results/contamination/) | contamination side check, per problem and summary |
| [results/core-a-main/tagger-check/](results/core-a-main/tagger-check/) | hand check of the token tagger (agreement 0.96) |
| [results/pilot-8b/](results/pilot-8b/), `results/Goedel-Prover-V2-8B-*` | pilot and screening of miniF2F-v2c |
| [docs/RELATED_WORK.md](docs/RELATED_WORK.md) | related work with sources, and which results replicate, differ or are new |
| [docs/PLAN.md](docs/PLAN.md) | plan v2, frozen on 7 December 2026 before any main-run data (tag `plan-v2-frozen`), with the numbered deviations D-001 to D-003 |

All tables are reproduced from the raw data by `scripts/analyze.py` and `scripts/contamination.py summary`
(re-run on 26 December 2026: identical).

## In one example

Problem `mathd_algebra_616` from miniF2F: *f(x) = x³ + 2x + 1 and g(x) = x − 1; show that f(g(1)) = 1.* In Lean the
model gets the statement and has to write everything after `by`:

```lean
theorem mathd_algebra_616 (f g : ℝ → ℝ) (h₀ : ∀ x, f x = x ^ 3 + 2 * x + 1)
  (h₁ : ∀ x, g x = x - 1) : f (g 1) = 1 := by
```

This is one proof the model wrote (temperature 1), and the Lean kernel accepts it:

```lean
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

**Step 1: the value of a half-written proof.** We cut the proof after some token, let the model finish it many
times from there, and count how many of the finished proofs Lean accepts. That fraction is the *value* v of the
prefix: the chance that the proof can still succeed from here.

| the model has written so far | finished proofs that check | v |
|---|---|---|
| nothing | 5 of 16 | 0.31 |
| `have h₂ : f (g 1) = f (1 - 1) := by` (line break) | 22 of 32 | 0.69 |
| … and the next token, `rw` | 32 of 32 | 1.00 |
| everything after that | 15 or 16 of 16 | ≈ 1.00 |

Most of the proof does not move v at all. It jumps at one token: once `rw` is written, the proof practically
always succeeds. Such a step is a *cause* of the success (in a failed proof the corresponding drop is a *cliff*).

**Step 2: was the model uncertain there?** At this position the model's next-token distribution had an entropy of
2.64 bits, so in the language of Entropy Trail it is a fork. We force each alternative and let the model finish
8 times:

| alternative | probability | proofs that check |
|---|---|---|
| `rw` (written) | 0.25 | 8 of 8 |
| `simp` | 0.24 | 8 of 8 |
| `sorry` (give up) | 0.18 | 0 of 8 |
| `have` | 0.14 | 7 of 8 |
| `--` (a comment) | 0.09 | 8 of 8 |
| `norm`(`_num`) | 0.06 | 7 of 8 |
| `<` | 0.01 | 0 of 8 |

**Step 3: what it means.** Here entropy and the decision coincide, but for a dull reason. Every real tactic the
model considered (`rw`, `simp`, `have`, `norm_num`) leads to a valid proof; the value drops only when the model
gives up with `sorry`. So this fork decides *whether the model tries*, not *which idea it uses*. That is why the plan
leaves `sorry` alternatives out when it measures how much a choice matters (κ below), and why one example says
little: the main run measures this at 512 positions in 120 proofs. In the pilot, at 43 positions drawn at
random among the open ones (all entropy levels, including high), the alternatives almost never changed the value
(41 of 43), which looks like Entropy Trail. The main run confirms this: how much a fork matters does not grow with
entropy ([Results](#results), A1).

**Step 4: handing the decision over (Core B).** For hard problems (success 1/16 to 30 %) we take a valid proof,
locate its cause in the same way, and give that line to the model as a comment `-- Hint: …` at the start of the
proof. As controls, other lines of the same proof of the same length (the highest-entropy line, a random line, the
first line), a placebo comment and no hint. If the cause line helps most, the decisive step is something that can
be passed on, a compact piece of *taste*; if the entropy line helps as much, entropy would be a cheap way to find
it.

## The question in terms of probabilities

The model defines a distribution over whole token sequences given a problem $k$ (the theorem statement):

```math
p_{\theta,T}(x \mid k) = \prod_t p_{\theta,T}(x_t \mid k, x_{\lt t}).
```

Every sequence $x$ is one random walk through the tree of prefixes. Most of what varies between walks is
noise: wording of the proof plan, names, the order of equivalent steps. What we care about is a coarse
property of the walk, here whether the Lean kernel accepts the proof. With $G$ the set of sequences that
contain a valid proof,

```math
p_G(k) = P(X \in G \mid k) = \sum_x p_{\theta,T}(x \mid k)\;\mathbf{1}[x \in G],
```

and the fraction of sampled proofs that check is an unbiased estimate of $p_G(k)$. In Entropy Trail the
corresponding set was "an app that works and is new"; its mass was about 1 % and could only be judged by a
rater. Lean replaces the rater by an exact checker, so $G$ is sharp and every walk can be labelled.

The fork question becomes a question about the **value of a prefix**: the probability that a walk continued
from prefix $`x_{\lt t}`$ ends in a valid proof,

```math
v(x_{\lt t}) = P(X \in G \mid k, x_{\lt t}).
```

Along one walk, $v$ starts at $p_G(k)$ and ends at 0 or 1. A position *decides* the proof if $v$ jumps there:
if putting a different token at $t$ changes $v$ more than re-sampling with the same token does. Same-token
continuations estimate $v(x_{\le t})$; alternative-token continuations estimate $v$ for the branches the model
did not take. Fork importance is the gap between the two, beyond sampling noise.

## What we expect

![What we expect: many forks, few decisions. Sampled proof walks keep their chance of success at most high-entropy forks; at a few tokens the chance jumps to a valid proof or drops to a dead end.](docs/figures/expectation.svg)

*Illustration, not data (drawn by [docs/figures/make_expectation.py](docs/figures/make_expectation.py)).* Every line is a proof the model could write; the height is the chance v that it can still be completed. At most forks (①) the model could write another token, but the chance stays the same. At a few tokens it jumps (②, ③). v is a chance, not a verdict (④): a proof at 85 % can still hit a cliff late, and one at 12 % can still be rescued; this is what the confirmed causes (in valid proofs) and cliffs (in failed ones) pick up. The strips below show the entropy of every token of every walk, with ▲ where the chance jumps; the bar charts show the next-token distribution at ①–③, each bar coloured by where that token leads. Core A measures where the jumps are in real proofs and whether entropy is high there.

- **Most of the walk is noise.** For most positions $v$ barely moves; a different token leads to a different
  but equally (un)successful proof. This was the picture for apps.
- **A few positions should carry the decision,** and here, unlike for apps, they may be sharp: the choice of a
  lemma, a tactic (`nlinarith` or `omega`), a case split or an induction variable can close or open the path to
  a valid proof in one token.
- **The open question is whether entropy finds them.** H is the model's own uncertainty about the next token.
  It is cheap and available at every step. If high-H positions are where $v$ jumps, entropy separates the
  useful branching points from the noise. If not, the model is uncertain about wording and certain about the
  steps that matter, as in Entropy Trail.
- **Why it matters: search without a checker.** With a checker, a sea of random walks is searched by sampling
  and filtering (best-of-n). Without one, which is the usual case for code, writing and ideas, something has to
  play the role of taste: an internal signal that says "this branch is worth exploring". Entropy and surprisal
  are candidates for such an aesthetic. Lean is the place to test this, because the checker gives the ground
  truth. The practical form of the test is Core B: does the line at the decisive position, given as a hint,
  help more than the line at the highest-entropy position or a random line of the same proof?

## Design in short

Full plan with hypotheses and criteria: [docs/PLAN.md](docs/PLAN.md).

- **Model:** Goedel-Prover-V2-8B (bf16, MLX, Mac Studio M2 Ultra), non-CoT, temperature 1.0, no truncation of the
  distribution; Goedel-Prover-V2-32B (bf16) for a replication on a subset.
- **Problems:** miniF2F-v2c (corrected statements), screened at T = 1 with 16 samples. Core A uses 60 problems
  with 15–85 % success, Core B 40 harder problems with 1/16–30 % success.
- **Core A, where does the decision sit?** Per problem one valid and one failed proof. The value v is estimated at
  every tactic-line boundary (16 continuations) and located to the token by bisection where it jumps by more than
  0.25; steps are confirmed with 32 continuations. At the confirmed causes and cliffs, and at one random open
  position per entropy bin, alternatives covering 90 % of the probability mass are forced (16 continuations each).
  This gives per position the forking value ν = C · κ: C is the chance that two draws differ (tied to entropy), κ
  how much the value differs when they do. Hypotheses: κ does not grow with entropy (A1); high-entropy positions
  carry forking value through C, not κ (A2); tactic and lemma tokens matter more than naming at equal entropy (A3);
  a large part of the decision sits at near-zero entropy (A4); in failed proofs the cliff comes before the first
  Lean error (A5).
- **Core B, can the decision be handed over?** Hint arms cause / entropy / random / opening / placebo / none,
  32 samples each; primary test: cause hints raise success more than entropy hints (B1). Hints that give away the
  answer (numbers or witnesses not in the statement) are flagged and analysed separately.
- **Outcome:** the Lean 4 kernel via the REPL (Mathlib at the Goedel-Prover-V2 commit): no errors, no `sorry`,
  standard axioms only, 120 s per proof.
- **Recorder:** the validated per-token recorder of Entropy Trail (entropy, surprisal, top-20), used as a library.

## Setup

```
uv sync          # expects ../entropytrail next to this repository
```

Lean toolchain: `brew install elan-init`; the Lean workspace (Mathlib at the Goedel-Prover-V2 commit, with the
REPL) lives outside the repository, see [docs/SETUP.md](docs/SETUP.md). Raw data:
`/Volumes/Data/lean-forks/`.

## License

MIT, see [LICENSE](LICENSE).
