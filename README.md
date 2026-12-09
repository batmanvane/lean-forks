# Lean Forks

Does the entropy of a language model mark the positions where a result is decided, when a strict checker
decides the outcome? A local prover model writes whole Lean 4 proofs; at high-entropy and at random positions
we force alternative tokens and re-sample with the same token, and the Lean kernel says whether each
continuation still proves the theorem.

This is the follow-up to [Entropy Trail](https://github.com/batmanvane/entropytrail), where the answer for
small HTML apps was no: forcing a different token at a high-entropy position changed the app no more than
re-sampling did (H3). Apps are judged by a soft distance between screenshots; a proof either checks or it does
not. If entropy marks decisions here but not there, uncertainty marks where it matters only when a sharp
checker exists.

**Status:** plan v2 frozen on 2026-12-07 before any main-run data (tag `plan-v2-frozen`, [docs/PLAN.md](docs/PLAN.md)); Core A main run in progress. Deviations after freezing are listed in the plan (D-001 …).

## The question in terms of probabilities

The model defines a distribution over whole token sequences given a problem $k$ (the theorem statement):

$$
p_{\theta,T}(x \mid k) = \prod_t p_{\theta,T}(x_t \mid k, x_{<t}).
$$

Every sequence $x$ is one random walk through the tree of prefixes. Most of what varies between walks is
noise: wording of the proof plan, names, the order of equivalent steps. What we care about is a coarse
property of the walk, here whether the Lean kernel accepts the proof. With $G$ the set of sequences that
contain a valid proof,

$$
p_G(k) = P(X \in G \mid k) = \sum_x p_{\theta,T}(x \mid k)\,\mathbf{1}[x \in G],
$$

and the fraction of sampled proofs that check is an unbiased estimate of $p_G(k)$. In Entropy Trail the
corresponding set was "an app that works and is new"; its mass was about 1 % and could only be judged by a
rater. Lean replaces the rater by an exact checker, so $G$ is sharp and every walk can be labelled.

The fork question becomes a question about the **value of a prefix**: the probability that a walk continued
from prefix $x_{<t}$ ends in a valid proof,

$$
v(x_{<t}) = P(X \in G \mid k, x_{<t}).
$$

Along one walk, $v$ starts at $p_G(k)$ and ends at 0 or 1. A position *decides* the proof if $v$ jumps there:
if putting a different token at $t$ changes $v$ more than re-sampling with the same token does. Same-token
continuations estimate $v(x_{\le t})$; alternative-token continuations estimate $v$ for the branches the model
did not take. Fork importance is the gap between the two, beyond sampling noise.

## What we expect

- **Most of the walk is noise.** For most positions $v$ barely moves; a different token leads to a different
  but equally (un)successful proof. This was the picture for apps.
- **A few positions should carry the decision,** and here, unlike for apps, they may be sharp: the choice of a
  lemma, a tactic (`nlinarith` or `omega`), a case split or an induction variable can close or open the path to
  a valid proof in one token. The proof is written in two phases (a natural-language plan, then Lean code); we
  expect the plan to behave like the apps (diffuse) and the code to contain the sharp forks.
- **The open question is whether entropy finds them.** H is the model's own uncertainty about the next token.
  It is cheap and available at every step. If high-H positions are where $v$ jumps, entropy separates the
  useful branching points from the noise. If not, the model is uncertain about wording and certain about the
  steps that matter, as in Entropy Trail.
- **Why it matters: search without a checker.** With a checker, a sea of random walks is searched by sampling
  and filtering (best-of-n). Without one, which is the usual case for code, writing and ideas, something has to
  play the role of taste: an internal signal that says "this branch is worth exploring". Entropy and surprisal
  are candidates for such an aesthetic. Lean is the place to test this, because the checker gives the ground
  truth. The practical form of the test: at an equal token budget, does branching at high-entropy positions
  find more valid proofs than branching at random positions, or than simply starting new samples?

## Design in short

- **Models:** Goedel-Prover-V2-8B (pilot and comparison arm) and Goedel-Prover-V2-32B (main run, 8-bit), both
  Qwen3-based, run locally with MLX on a Mac Studio (M2 Ultra, 128 GB).
- **Problems:** miniF2F (Lean 4 version of the Goedel-Prover-V2 repository) for the 8B; harder problems
  (MOBench/PutnamBench) for the 32B. Only problems with an intermediate pass rate (10–90 %) enter the fork runs.
- **Forks:** per parent proof the 5 highest-entropy positions and 2 random controls; 3 alternative tokens with
  several sampled continuations each, plus same-token continuations as the noise baseline; a second arm
  continues greedily after the fork.
- **Outcome:** the Lean 4 kernel (Lean 4.9 with the Mathlib commit used by Goedel-Prover-V2) accepts the proof
  or not.
- **Recorder:** the validated per-token recorder of Entropy Trail (entropy, surprisal, top-20), used as a
  library.

The plan, hypotheses and criteria are frozen in `docs/` before the main-run data exist.

## Setup

```
uv sync          # expects ../entropytrail next to this repository
```

Lean toolchain: `brew install elan-init`; the Lean workspace (Mathlib at the Goedel-Prover-V2 commit, with the
REPL) lives outside the repository, see [docs/SETUP.md](docs/SETUP.md). Raw data:
`/Volumes/Data/lean-forks/`.

## License

MIT, see [LICENSE](LICENSE).
