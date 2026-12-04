"""Phase-3 pilot summary: success rates per site and token, fork importance with noise floor, arms compared.

    uv run python scripts/pilot_summary.py          # writes results/pilot-8b/{sites.csv,summary.json}

Delta per site (sampling arm, PLAN.md): mean over alternatives of |p_alt - p_same| minus the noise floor
E|p'_same - p_same|, where p'_same is the success rate of n_alt continuations drawn with replacement from the
same-token ones (so the floor matches the alternatives' sample size). "no_sorry": alternatives whose token is
`sorry`/`admit` (an immediate give-up) left out. Greedy arm: share of alternatives whose single greedy
continuation has a different outcome than the greedy same-token one.
"""
import collections
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, spearmanr

ROOT = Path("/Volumes/Data/lean-forks/pilot-8b")
OUT = Path(__file__).parent.parent / "results" / "pilot-8b"


def main() -> None:
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained("Goedel-LM/Goedel-Prover-V2-8B")
    rows = []
    for f in ROOT.rglob("meta.json"):
        m, c = json.loads(f.read_text()), json.loads((f.parent / "check.json").read_text())
        rows.append({**{k: m[k] for k in ("problem", "parent", "parent_ok", "pos", "site_kind", "site_H", "arm",
                                          "role", "token", "token_logp2", "rep")},
                     "ok": c["ok"], "memout": c.get("memout", False), "timeout": c.get("timeout", False),
                     "assembled": m["assembled"]})
    d = pd.DataFrame(rows)
    d["giveup"] = d["token"].map(lambda t: tok.decode([t]).strip() in ("sorry", "admit"))
    rng = np.random.default_rng(0)
    sites = []
    for key, g in d.groupby(["problem", "parent", "pos"]):
        s = g[g.arm == "sample"]
        same = s[s.role == "same"].ok.to_numpy(float)
        alts = {r: x for r, x in s[s.role != "same"].groupby("role")}
        n_alt = max(len(x) for x in alts.values())
        floor = np.mean([abs(rng.choice(same, n_alt).mean() - same.mean()) for _ in range(4000)])
        diffs = {r: abs(x.ok.mean() - same.mean()) for r, x in alts.items()}
        diffs_ns = [v for r, v in diffs.items() if not alts[r].giveup.iloc[0]]
        gr = g[g.arm == "greedy"]
        g_same = gr[gr.role == "same"].ok.iloc[0]
        g_alt = gr[gr.role != "same"]
        sites.append({"problem": key[0], "parent": key[1], "pos": key[2], "parent_ok": g.parent_ok.iloc[0],
                      "kind": g.site_kind.iloc[0], "H": g.site_H.iloc[0], "p_same": same.mean(),
                      "p_alt_mean": s[s.role != "same"].ok.mean(), "floor": floor,
                      "imp": np.mean(list(diffs.values())), "delta": np.mean(list(diffs.values())) - floor,
                      "delta_no_sorry": (np.mean(diffs_ns) - floor) if diffs_ns else np.nan,
                      "has_sorry_alt": len(diffs_ns) < len(diffs),
                      "greedy_same_ok": bool(g_same), "greedy_flip": float((g_alt.ok != g_same).mean()),
                      "greedy_flip_no_sorry": float((g_alt[~g_alt.giveup].ok != g_same).mean())
                      if (~g_alt.giveup).any() else np.nan})
    S = pd.DataFrame(sites)
    OUT.mkdir(parents=True, exist_ok=True)
    S.to_csv(OUT / "sites.csv", index=False)

    def by(col):
        return {k: {"n": int(len(x)), "mean": float(x[col].mean()), "median": float(x[col].median())}
                for k, x in S.groupby("kind")}

    hi, ra = S[S.kind == "high"], S[S.kind == "random"]
    summ = {
        "rollouts": int(len(d)), "sites": int(len(S)), "problems": sorted(S.problem.unique()),
        "rollout_outcomes": {"ok": int(d.ok.sum()), "memout": int(d.memout.sum()), "timeout": int(d.timeout.sum()),
                             "forbidden": int((d.assembled == "forbidden tactic").sum())},
        "sample_same_sd_of_p_same_per_site": float(S.p_same.apply(lambda p: np.sqrt(p * (1 - p) / 8)).mean()),
        "floor": by("floor"), "imp": by("imp"), "delta": by("delta"), "delta_no_sorry": by("delta_no_sorry"),
        "greedy_flip": by("greedy_flip"), "greedy_flip_no_sorry": by("greedy_flip_no_sorry"),
        "share_sites_with_sorry_alt": by("has_sorry_alt"),
        "mw_delta_high_vs_random_p": float(mannwhitneyu(hi.delta, ra.delta, alternative="greater").pvalue),
        "mw_delta_no_sorry_high_vs_random_p": float(mannwhitneyu(hi.delta_no_sorry.dropna(), ra.delta_no_sorry.dropna(),
                                                                 alternative="greater").pvalue),
        "spearman_H_delta": [float(v) for v in spearmanr(S.H, S.delta)],
        "spearman_H_delta_no_sorry": [float(v) for v in spearmanr(S.H, S.delta_no_sorry, nan_policy="omit")],
        "spearman_delta_sample_vs_greedy_flip": [float(v) for v in spearmanr(S.delta, S.greedy_flip)],
        "by_parent_ok": {str(k): {"delta": float(x.delta.mean()), "p_same": float(x.p_same.mean())}
                         for k, x in S.groupby("parent_ok")},
        "H_high_sites": {"min": float(hi.H.min()), "median": float(hi.H.median()), "max": float(hi.H.max())},
        "H_random_sites_median": float(ra.H.median()),
    }
    (OUT / "summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
