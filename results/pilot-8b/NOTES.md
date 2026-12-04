# 8B fork pilot (phase 3), 2026-12-04

5 miniF2F problems (25–75 % screening pass rate) × 2 parents (1 valid, 1 failed) × 7 sites (5 highest-H, 2 random)
× {same token, 3 most probable alternatives}; sampling arm T = 0.7 (8 same, 4 per alternative), greedy arm (1 each).
1680 continuations, all checked (724 valid, 476 with `sorry`, 0 memout, 0 timeout). Numbers: `summary.json`,
per site: `sites.csv`; script `scripts/pilot_summary.py`.

**Gate (pipeline end to end, noise floor estimable): passed.** Floor mean 0.08 (high-H sites) / 0.05 (random);
SD of p_same at n = 8 ≈ 0.06; alternatives at n = 4 are the noisy part.

## Findings that matter for freezing the plan

1. **The prover is sharp.** Only 8 of 50 "high" sites reach H ≥ 2 bits (median 1.39, max 2.55). The Entropy Trail
   site rule (H ≥ 2 bits) would leave few sites per proof.
2. **Random sites have H ≈ 0** (median 0.0003 bit): their "alternatives" carry practically no probability mass
   (median 0.0000). Forcing them is a perturbation the model would never make, not a fork.
3. **Unweighted Δ (as in Entropy Trail H3) does not separate high-H from random sites**: 0.17 vs 0.14 (median 0.084 vs
   0.045), Mann-Whitney p = 0.26; ρ(H, Δ) = −0.01. Forced alternatives change the outcome about as often anywhere.
   Without `sorry`/`admit` alternatives (16 % of high sites) the same: 0.16 vs 0.14.
4. **Weighted by the model's own probability of the alternative**, I = Σ_a p(a)|p_a − p_same|: median 0.053 vs 0.000,
   mean 0.12 vs 0.002, p = 0.001, ρ(H, I) = 0.37 (p = 0.002). But this is partly mechanical: the alternatives' mass
   grows with H. Entropy says *where the model actually branches*; whether a branch, once taken, matters more at
   high H is what finding 3 answers — not in the pilot.
5. **Greedy arm tracks the sampling arm** (ρ = 0.74 between greedy flip rate and sampling Δ): a cheap proxy.
   Flip rate 0.33 (high) vs 0.20 (random).
6. Δ is larger below valid parents (0.20) than below failed ones (0.13): failed parents mostly stay failed.

## Proposals for the frozen plan (need Robert's decision)

- Sites stratified by H over the whole range (e.g. bins < 0.1, 0.1–0.5, 0.5–1, 1–2, ≥ 2 bits) instead of top-5 + random,
  so L1 is a dose–response over H and not a comparison against near-deterministic positions.
- Primary L1 measure: unweighted Δ (comparable to H3) against H across strata; probability-weighted I as secondary,
  labelled as partly mechanical.
- Alternatives `sorry`/`admit` excluded from the primary measure.
- Continuations: 16 same, 8 per alternative (SD of an alternative's rate ≤ 0.18), greedy arm kept.
