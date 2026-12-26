# Related work and where the results stand

*Literature search of 4 December 2026, repeated on 26 December 2026 (web search over arXiv, ACL Anthology, project
pages and repositories). The search is not exhaustive, see [Limits](#limits-of-the-search). For each number it is
noted how it was checked: **full text** (read in the paper), **abstract** (only the abstract page was read) or
**secondary** (only a third-party summary). Numbers of this study come from
[results/analysis/REPORT.md](../results/analysis/REPORT.md).*

## The question in the literature

"Does the entropy of the next-token distribution mark the positions that decide the outcome?" has split into two
parts.

- **How often a position forks.** Low entropy caps how much can be decided at a position at all. CreditFilter
  ([arXiv 2611.27227](https://arxiv.org/abs/2611.27227), Zhao et al., 20 November 2026, preprint) defines the forking
  value ν as the variance of the success probability over the next token and writes it as ν = C · κ, with the fork
  probability C = 1 − Σπ² and the fork consequence κ. It proves ν ≤ C/2 ≤ H. This study uses these quantities and
  CreditFilter's full-support instrument (head tokens up to 90 % of the mass plus tail draws).
- **How much a fork matters once it happens.** CreditFilter measures this with continuations per branch on
  mathematics problems with a boxed-answer grader (Qwen3-8B-Base): κ is roughly flat over the within-response entropy
  rank and rises at the head (about six times in the top 0.25 % of positions, about two times over ranks 0.5–2.5 %;
  full text; the abstract speaks of "an approximately flat fork consequence"). The top 20 % of the entropy rank carry
  68 % (correct responses) and 63 % (wrong responses) of the forking value (full text).

Earlier work that shaped the question:

| work | what it does | on entropy |
|---|---|---|
| Bigelow et al., Forking Paths, [2412.07961](https://arxiv.org/abs/2412.07961) | resamples alternatives at every position, 30 continuations each, tracks the outcome distribution (GPT-3.5, about 30 items per task) | change points correlate only "minimally" with the probability of the greedy token; no coefficient given (full text) |
| Wang et al., Beyond the 80/20 Rule, [2506.01939](https://arxiv.org/abs/2506.01939) | defines forking tokens as the top 20 % by entropy; RL on those tokens only beats RL on all tokens for 32B and 14B models, about equal for 8B | outcome relevance is assumed, not measured; no counterfactual continuations (full text) |
| Lin et al., Critical Tokens Matter, [2411.19943](https://arxiv.org/abs/2411.19943) | locates the token after which 64 continuations all fail | the critical token is not the human-annotated error token in 65 % (GSM8K) and 87 % (MATH500) of cases; entropy not studied (full text) |
| Ko et al., Cliff Tokens, [2606.25524](https://arxiv.org/abs/2606.25524) (v3, 28 September 2026) | 64 continuations at every position, finds drops of the success probability | 47.9 % of cliffs of Qwen3-8B and 9.0 % of Llama-3.2-1B are greedy tokens with H < 0.0561 nats; the same table gives 69.1 % and 74.3 % of *all* tokens in that class, so the class is under-represented among cliffs (full text, Table 1) |
| Bigelow et al., Forking Fast, [2608.19611](https://arxiv.org/abs/2608.19611) | estimates from few resamples are noisy; proposes a smoothing model | does not study entropy (full text) |

Work from September to December 2026 that compares entropy with rollout-based values at the level of reasoning steps
finds it a weak selector:

- Lei et al., Belief-Shift Branching ([2609.11061](https://arxiv.org/abs/2609.11061), 10 September 2026): value curves
  from 16 completions at every line boundary; choosing boundaries by entropy reconstructs the curve hardly better than
  choosing at random (error 4.100 against 4.168; oracle 2.874; full text).
- CA-VAL ([2612.23691](https://arxiv.org/abs/2612.23691), 15 December 2026): 512 continuations per candidate step; mean
  step entropy correlates with the rollout advantage at r = −0.061 [−0.14, +0.01] (full text; the abstract gives 0.246
  for the best signal tested).
- "Did That Step Matter?" ([2612.38375](https://arxiv.org/abs/2612.38375), December 2026): entropy-selected checkpoints
  hit pivotal steps with 44 % precision (full text via extraction).
- DATPO ([2609.08650](https://arxiv.org/abs/2609.08650)): forking a tree at token-entropy positions gives 61.3 against
  61.5 for random positions (MATH500; full text via extraction). TreeRL ([2506.11902](https://arxiv.org/abs/2506.11902))
  reports +2.1 and +1.0 points for its "entropy" (the surprisal of the sampled token) over random forking, without
  intervals.
- "From Candidate Tokens to Final Outcomes" ([2610.15412](https://arxiv.org/abs/2610.15412), 11 October 2026): the value
  of alternative tokens from 128 continuations per candidate, at positions from the top entropy percentiles only; the
  token log-probability ranks candidates at chance, hidden-state probes somewhat better (full text via extraction).
  Entropy is not related to the value gap there.

## Formal theorem proving in Lean

No published work was found that estimates, with sampled continuations, how much a single token or tactic changes the
probability that the Lean kernel accepts the proof. The closest:

- **Li et al., "Learning to Explore the Crux in Formal Theorem Proving"**
  ([EMNLP 2026](https://aclanthology.org/2026.emnlp-main.1932/), October 2026). Counts tokens with entropy above a
  threshold per tactic step and expands such steps first in a tree search (Entropy-Based Best-First Search). In an
  empirical study on failed proofs of DeepSeek-Prover-V2-7B on ProverBench, three LLM annotators label the root-cause
  step: 77.3 % of root causes lie before the Lean error position and 46.3 % in the first half of the proof; 63.5 % of
  root-cause steps are in the top 25 % of their proof by peak count, while mean entropy is not predictive (full text).
  The root cause is a model judgement, not a measured change of the acceptance probability.
- **Kim & Yun, Process-Verified RL** ([2606.20068](https://arxiv.org/abs/2606.20068)). Assumes that the value of a
  prefix collapses at the first error and does not estimate it; putting credit on high-entropy tokens does not beat
  credit on the first token of each tactic (full text via extraction).
- **Yeh & Ong, "Most of a Formal Proof is Forced"** ([ICML 2026 AI for Math workshop](https://icml.cc/virtual/2026/82495)).
  The abstract states that the next token is largely forced and the residual entropy sits at sparse decision points.
  The figures often quoted for this paper (88 % forced, 57.6 % of positions below 1e-4 nats) are secondary only; the
  full text could not be read.
- **Burton, Inference-Time Diversity** ([2601.16172](https://arxiv.org/abs/2601.16172)). Entropy of the first tactic
  only (median 0.27 bit, DeepSeek-Prover-V1.5-RL); fixed tactic skeletons help that model (36.7 → 49.0 of 244 theorems,
  mean of three seeds) and hurt Goedel-Prover; irrelevant Lean comments degrade it (full text via extraction; the
  abstract confirms the direction).
- **Hints and added context.** MathAdv ([2608.25449](https://arxiv.org/abs/2608.25449)): natural-language guidance
  "can hinder proof-specialized models" (abstract). Nabi et al. ([2609.34460](https://arxiv.org/abs/2609.34460)): no
  context mode improves the solve rate by more than 3 points (full text). "Repair, Retry, and the Cost of Hindsight"
  ([2610.22698](https://arxiv.org/abs/2610.22698)): no feedback condition beats a fresh sample (full text via
  extraction). No study was found that hands over the deciding step of a proof and compares it with matched control
  hints.
- **Benchmark.** miniF2F-Lean Revisited ([2511.03108](https://arxiv.org/abs/2511.03108)) provides the corrected
  statements (v2s, v2c) used here. Goedel-Prover-V2 ([2508.03613](https://arxiv.org/abs/2508.03613)) reports 84.6 % (8B)
  and 88.1 % (32B) at pass@32 on its own miniF2F version and describes no decontamination. Pythagoras-Prover
  ([2606.12594](https://arxiv.org/abs/2606.12594)) mutates statements and finds drops of a few points for all provers.
  No pure renaming test was found.
- **Current provers.** The strongest systems at the end of 2026 are agents around general models (PutnamBench is
  saturated on its leaderboard); none of their reports analyses token entropy. Whole-proof models such as
  Goedel-Prover-V2 remain the setting in which a per-token study is possible.

## Where the results of this study stand

| | result | closest published work | standing |
|---|---|---|---|
| A1 | κ does not grow with entropy (slope −0.014 κ per bit, 90 % CI [−0.038, 0.009]), for positions above about 0.5 bit | CreditFilter: κ roughly flat over the entropy rank, rising at the head | **replication** in a new domain with an exact verifier; the rise at the head is neither reproduced nor refuted (29 sites above 2 bit) |
| A2 | forking value sits at high entropy through C | CreditFilter; bound ν ≤ C/2 ≤ H | **replication**, partly by construction |
| A3 | decision tokens (tactic, lemma, term) +0.036 κ over naming and format, p = 0.022 | no rollout-based breakdown by token class found | **first measurement** of this kind; small, and not significant on 15 problems in either model |
| A4 | on confirmed steps 0 of 11 (valid) and 5 % of 53 (failed) lie at H < 0.1 bit | Cliff Tokens: 9–48 % of cliffs at near-zero entropy | **differs** from the usual reading of Cliff Tokens; other domain, temperature and threshold, few confirmed steps |
| A5 | 24 % of cliffs before, 50 % at, 26 % after the first Lean error | Li et al.: 77.3 % of root causes before the error (LLM judgement); Kim & Yun: value collapses at the first error (assumed) | **first rollout measurement** of this question; closer to Kim & Yun. Only single-token drops above 0.25 are seen, so a gradual earlier loss would be missed |
| B | cause 17.4 %, entropy 15.0 %, first line 14.8 %, random 13.4 %, none 13.5 %, placebo 12.3 %; cause against entropy p = 0.12 | no design with the deciding step against matched controls found; added text rarely helps specialised provers | **new design**; result within noise and in line with the literature |
| 32B | consistent with 8B, no hypothesis decided on 15 problems | no per-position comparison of two sizes of one prover family found | consistency check, not an independent test |
| renaming | solve rate within a few points, no problem lost | statement mutation (Pythagoras-Prover) | **new as a pure renaming test**; 8B only, says nothing about memorised proofs |

**What this study does not claim.**

- The quantities ν, C and κ, their decomposition and the instrument are CreditFilter's.
- Value curves over prefixes, the value of candidate tokens and the localisation of single critical tokens by
  continuations exist outside Lean.
- That entropy is a poor marker of outcome-relevant positions is not a new finding; step-level studies reported it
  from September 2026 on.
- Nothing is measured about κ at low entropy: forcing covers the alternatives within 90 % of the probability mass, and
  only 2 of 216 sites with κ lie below 0.5 bit.
- A4 concerns realised jumps along the sampled proof. Whether a forced alternative at a near-certain position would
  change much was not measured.

**What appears to be new** (as of the search date): the value of a proof prefix under a proof-assistant kernel at token
resolution; the regression of κ on absolute entropy with problem-level effects; the breakdown by Lean token class;
the comparison of the cliff with the first Lean error; the confirmation step for jumps at near-zero entropy; the
controlled hint comparison; the pure renaming test.

## Limits of the search

- OpenReview could not be searched automatically, so submissions without an arXiv version (ICLR 2027, workshops) may be
  missing, and the full text of Yeh & Ong is unread.
- Google Scholar was not accessible; citation lists were only partly walked. Lean Zulip was not searched.
- Many full texts were read through an extraction tool; numbers marked "via extraction" were not checked character by
  character. Several December 2026 preprints were read as abstracts only.
- CreditFilter, Cliff Tokens and the 80/20 paper have no independent replication known to us; CreditFilter is a
  preprint of November 2026.
- The field moves quickly. Any novelty statement above holds for 26 December 2026 and needs to be re-checked before it
  is used in a paper.
