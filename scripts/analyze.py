"""Analysis of the frozen plan v2: Core A (A1-A5) and Core B (B1-B3), with D-001 and D-002.

    uv run --group analysis python scripts/analyze.py                       # 8B main runs
    uv run --group analysis python scripts/analyze.py --core-a core-a-32b \\
        --scores-run Goedel-Prover-V2-32B-rescored-core-a --no-core-b --out results/analysis-32b   # D-002

Writes <out>/summary.json, <out>/core_a_sites.csv, <out>/core_b_arms.csv and <out>/a5_errors.json.

Implementation choices the plan leaves open (fixed here before looking at outcome tables, reported in REPORT.md):
- κ needs at least two head alternatives after merging (C > 0); positions with one head have ν = 0 and no κ.
- Merging: head alternatives whose continuations start with the same Lean lexeme (mode over their j rollouts)
  are one alternative (p, k, n summed); alternatives whose lexeme is `sorry`/`admit` are dropped before κ.
- A1 "outside the extreme top": positions above the 99.75th percentile of H over all parent proof tokens are left
  out (CreditFilter's top 0.25 %).
- A2: only the H-bin sites (seeded uniform draws among open positions) estimate sums over positions; each is
  weighted by its number of candidates (inverse inclusion probability). Top 20 % of H = above the 80th percentile
  of H over all open positions.
- A4: per-token taste contributions exist only for single-token steps (bisection); share = their positive mass at
  H < 0.1 over their total positive mass (valid: log2 v ratios, failed: log2 (1 - v) ratios, Jeffreys-smoothed).
- A5: cliff = confirmed single-token step with the largest drop of v; first error = position of the first error
  message of the Lean REPL (re-run with positions), or of the first `sorry`/`admit` outside comments for parents
  failed for a `sorry` inside an attempt. "Precedes" = the cliff token starts before the error position.
- B1/B2: statsmodels has no frequentist mixed logistic model; the arm contrasts are estimated with a logistic GLM
  with problem fixed effects (the same within-problem contrast) and problem-clustered standard errors; a Bayesian
  random-intercept logistic model (BinomialBayesMixedGLM) is reported as a check.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import core_a  # noqa: E402

from leanforks import datasets, lean, prover  # noqa: E402
from leanforks.tokens import _LEXEME  # noqa: E402
from leanforks.value import forking_value  # noqa: E402

ROOT = core_a.ROOT
REPO = core_a.REPO
SESOI = 0.05
B = 2000
DECISION = {"tactic", "lemma", "term"}
NAMEFMT = {"naming", "format"}


def jeff(k, n):
    return (k + 0.5) / (n + 1.0)


def first_lexeme(text: str) -> str:
    m = _LEXEME.search(text.lstrip())
    return m.group() if m else ""


# ---------------------------------------------------------------- Core A loading


def load_core_a(tag: str, scores_run: str | None, tok):
    plan = json.loads((ROOT / tag / "plan.json").read_text())
    sites, parents, all_H, open_H = [], [], [], []
    for problem, ps in plan:
        for parent, ok in ps:
            d = ROOT / tag / problem / parent
            if not (d / "done").exists():
                continue
            trace = json.loads((d / "trace.json").read_text())
            meta, est = trace["meta"], trace["estimates"]
            ptok = pd.read_parquet(ROOT / (scores_run or core_a.RUN) / problem / parent / "tokens.parquet")
            texts = list(ptok["text"])
            fence = meta["fence"]
            H = [float(h) for h in ptok["H"]]
            all_H += H[:fence]
            opened = core_a.open_positions(est, fence)
            open_H += [H[i] for i in opened]
            rolls = defaultdict(list)
            with open(d / "rollouts.jsonl") as f:
                for line in f:
                    r = json.loads(line)
                    if r["tag"] == "branch":
                        rolls[(r["pos"], r["forced"])].append(r["ids"])
            branches = json.loads((d / "branches.json").read_text())
            site_pos = {b["pos"] for b in branches if not b["kind"].startswith("H")}
            n_cand = {}
            for lo, hi in core_a.BINS:
                n_cand[f"H{lo:g}-{hi:g}"] = len([i for i in opened if lo <= H[i] < hi and i not in site_pos])
            for b in branches:
                heads = []
                for a in b["alts"]:
                    if a["kind"] != "head":
                        continue
                    lex = Counter(first_lexeme(tok.decode(ids)) for ids in rolls[(b["pos"], a["token"])])
                    heads.append(dict(a, lex=lex.most_common(1)[0][0] if lex else ""))
                kept = [a for a in heads if a["lex"] not in ("sorry", "admit")]
                merged: dict[str, dict] = {}
                for a in kept:
                    m = merged.setdefault(a["lex"], {"kind": "head", "p": 0.0, "k": 0, "n": 0})
                    m["p"] += a["p"]
                    m["k"] += a["k"]
                    m["n"] += a["n"]
                fv = forking_value(list(merged.values())) if merged else {"nu": math.nan, "C": math.nan,
                                                                           "kappa": math.nan}
                # exploratory: the rest mass (1 - covered) as one more alternative with the mean tail rate
                tails = [a for a in b["alts"] if a["kind"] == "tail"]
                nu_tail = math.nan
                if merged and tails:
                    rest = max(1.0 - b["covered_mass"], 0.0)
                    items = [dict(m) for m in merged.values()]
                    scale = sum(m["p"] for m in items)
                    for m in items:
                        m["p"] = m["p"] / scale * (1.0 - rest)
                    items.append({"kind": "head", "p": rest, "k": sum(a["k"] for a in tails),
                                  "n": sum(a["n"] for a in tails)})
                    nu_tail = forking_value(items)["nu"]
                sites.append({"problem": problem, "nu_tail": nu_tail, "parent": parent, "parent_ok": ok, "pos": b["pos"],
                              "kind": b["kind"], "site": "bin" if b["kind"].startswith("H") else b["kind"],
                              "H": H[b["pos"]], "cls": b["cls"], "rel_pos": b["rel_pos"],
                              "covered_mass": b["covered_mass"], "n_heads": len(heads), "n_merged": len(merged),
                              "dropped_sorry": len(heads) - len(kept), "nu": fv["nu"], "C": fv["C"],
                              "kappa": fv["kappa"], "nu_raw": b["nu"], "kappa_raw": b["kappa"],
                              "weight": n_cand.get(b["kind"], math.nan), "text": texts[b["pos"]]})
            parents.append({"problem": problem, "parent": parent, "ok": ok, "fence": fence, "est": est,
                            "confirmed": meta["confirmed"], "H": H, "texts": texts,
                            "char_offset": [int(c) for c in ptok["char_offset"]]})
    return pd.DataFrame(sites), parents, np.array(all_H), np.array(open_H)


# ---------------------------------------------------------------- helpers


def cluster_boot(df: pd.DataFrame, stat, b: int = B, seed: int = 0):
    probs = df["problem"].unique()
    groups = {p: g for p, g in df.groupby("problem")}
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(b):
        pick = rng.choice(probs, len(probs), replace=True)
        v = stat(pd.concat([groups[p] for p in pick], ignore_index=True))
        if v is not None and np.isfinite(v):
            vals.append(v)
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))] if vals else [math.nan, math.nan]


def mixed(formula: str, d: pd.DataFrame, term: str, level: float = 0.90):
    import statsmodels.formula.api as smf
    from scipy.stats import norm

    fit = smf.mixedlm(formula, d, groups=d["problem"]).fit(reml=True)
    z = norm.ppf(0.5 + level / 2)
    est, se = float(fit.params[term]), float(fit.bse[term])
    return {"estimate": est, "se": se, f"ci{int(level * 100)}": [est - z * se, est + z * se],
            "p_two_sided": float(fit.pvalues[term]), "n_positions": int(len(d)),
            "n_problems": int(d["problem"].nunique()), "converged": bool(fit.converged)}


# ---------------------------------------------------------------- Core A hypotheses


def a1(sites: pd.DataFrame, all_H: np.ndarray) -> dict:
    top = float(np.percentile(all_H, 99.75))
    d = sites[(sites["C"] > 0) & sites["kappa"].notna() & (sites["H"] <= top)].copy()
    out = {"H_cut_99.75": top, "excluded_top": int(((sites["C"] > 0) & (sites["H"] > top)).sum())}
    out["primary"] = mixed("kappa ~ H + rel_pos", d, "H")
    ci = out["primary"]["ci90"]
    out["verdict"] = ("supported" if -SESOI <= ci[0] and ci[1] <= SESOI else
                      "refuted" if ci[0] > SESOI else "inconclusive")
    out["bins_only"] = mixed("kappa ~ H + rel_pos", d[d["site"] == "bin"], "H")
    out["valid_parents"] = mixed("kappa ~ H + rel_pos", d[d["parent_ok"]], "H")
    out["failed_parents"] = mixed("kappa ~ H + rel_pos", d[~d["parent_ok"]], "H")
    out["unmerged_kappa"] = mixed("kappa_raw ~ H + rel_pos",
                                  sites[sites["kappa_raw"].notna() & (sites["H"] <= top)], "H")
    out["mean_kappa_by_bin"] = {k: [float(g["kappa"].mean()), int(len(g))]
                                for k, g in d.groupby(pd.cut(d["H"], [0, .1, .5, 1, 2, 99], right=False),
                                                      observed=True)}
    out["mean_kappa_by_bin"] = {str(k): v for k, v in out["mean_kappa_by_bin"].items()}
    return out


def a2(sites: pd.DataFrame, open_H: np.ndarray) -> dict:
    thr = float(np.percentile(open_H, 80))
    d = sites[(sites["site"] == "bin") & sites["nu"].notna()].copy()

    def share(col):
        def f(x):
            x = x[x[col].notna()]
            tot = (x["weight"] * x[col]).sum()
            return float((x["weight"] * x[col])[x["H"] >= thr].sum() / tot) if tot > 0 else None
        return f

    def wmean(x, col, top):
        y = x[x[col].notna() & ((x["H"] >= thr) if top else (x["H"] < thr))]
        return float(np.average(y[col], weights=y["weight"])) if y["weight"].sum() > 0 else None

    dk = d.copy()
    dk.loc[~(dk["C"] > 0), "kappa"] = np.nan
    return {"H_top20_threshold": thr, "n_sites": int(len(d)),
            "n_sites_top": int((d["H"] >= thr).sum()), "n_sites_rest": int((d["H"] < thr).sum()),
            "share_nu_top20": share("nu")(d), "share_nu_top20_ci95": cluster_boot(d, share("nu")),
            "mean_C_top": wmean(d, "C", True), "mean_C_rest": wmean(d, "C", False),
            "mean_kappa_top": wmean(dk, "kappa", True), "mean_kappa_rest": wmean(dk, "kappa", False),
            "n_kappa_rest": int((dk["kappa"].notna() & (dk["H"] < thr)).sum()),
            "exploratory_tail_nu": {"share_top20": share("nu_tail")(d),
                                    "ci95": cluster_boot(d, share("nu_tail")),
                                    "note": "rest mass as one alternative with the pooled tail rate"},
            "note": "weighted (inverse inclusion probability) over H-bin sites; head alternatives cover 90 % of "
                    "the mass, so where the top token alone has >= 0.9, C = ν = 0 by construction"}


def a3(sites: pd.DataFrame) -> dict:
    d = sites[(sites["C"] > 0) & sites["kappa"].notna()].copy()
    d["grp"] = np.where(d["cls"].isin(DECISION), "decision", np.where(d["cls"].isin(NAMEFMT), "namefmt",
                                                                     "structure"))
    out = {"counts": d["grp"].value_counts().to_dict(),
           "mean_kappa_by_class": {k: [float(g["kappa"].mean()), int(len(g))] for k, g in d.groupby("cls")}}
    out["primary"] = mixed("kappa ~ C(grp, Treatment('namefmt')) + H", d.rename(columns={"C": "C_fork"}),
                           "C(grp, Treatment('namefmt'))[T.decision]", level=0.95)
    out["primary"]["p_one_sided"] = (out["primary"]["p_two_sided"] / 2 if out["primary"]["estimate"] > 0
                                     else 1 - out["primary"]["p_two_sided"] / 2)
    return out


def a4(parents: list[dict], confirmed_only: bool = False) -> dict:
    rows = []
    for p in parents:
        est = sorted(p["est"], key=lambda e: e["pos"])
        conf = set(p["confirmed"])
        total = 0.0
        for e1, e2 in zip(est, est[1:]):
            v1, v2 = jeff(e1["k"], e1["n"]), jeff(e2["k"], e2["n"])
            c = math.log2(v2 / v1) if p["ok"] else math.log2((1 - v2) / (1 - v1))
            total += c
            if e2["pos"] - e1["pos"] == 1 and (not confirmed_only or e1["pos"] in conf):
                rows.append({"problem": p["problem"], "parent": p["parent"], "ok": p["ok"], "pos": e1["pos"],
                             "H": p["H"][e1["pos"]], "c": c})
    d = pd.DataFrame(rows)
    out = {}
    for name, sub in (("valid", d[d["ok"]] if len(d) else d), ("failed", d[~d["ok"]] if len(d) else d)):
        if len(sub) == 0:
            out[name] = None
            continue

        def share(x):
            pos = x[x["c"] > 0]
            return float(pos[pos["H"] < 0.1]["c"].sum() / pos["c"].sum()) if pos["c"].sum() > 0 else None

        out[name] = {"share_low_H": share(sub), "ci95": cluster_boot(sub, share), "n_steps": int(len(sub)),
                     "n_positive": int((sub["c"] > 0).sum()), "n_parents": int(sub["parent"].count() and
                                                                               sub.groupby(["problem", "parent"]).ngroups)}
        out[name]["substantial"] = bool(out[name]["share_low_H"] is not None and out[name]["share_low_H"] > 0.2)
    return out


def body_mask_comments(s: str) -> str:
    return re.sub(r"--[^\n]*|/-.*?-/", lambda m: " " * len(m.group()), s, flags=re.S)


def first_error_offsets(parents: list[dict], cache: Path) -> dict:
    """Char offset (in output.txt) of the first error for each failed parent; cached in a5_errors.json."""
    out = json.loads(cache.read_text()) if cache.exists() else {}
    stmts = {p["name"]: p["formal_statement"] for p in datasets.load("minif2f-v2c")}
    todo = []
    for p in parents:
        if p["ok"] or f"{p['problem']}/{p['parent']}" in out:
            continue
        output = (ROOT / core_a.RUN / p["problem"] / p["parent"] / "output.txt").read_text()
        body = prover.proof_body(output, "noncot")
        masked = body_mask_comments(body)
        m = re.search(r"\b(sorry|admit)\b", masked)
        code, why = prover.assemble(stmts[p["problem"]], output, "noncot")
        if code is None:
            out[f"{p['problem']}/{p['parent']}"] = {"kind": "sorry", "offset": m.start() if m else None,
                                                    "reason": why}
            continue
        todo.append((p, code))
    for p, code in todo:
        header, cmd = lean.file_header(code), lean.split_header(code)[1]
        cmds = [json.dumps({"cmd": header}), json.dumps({"cmd": cmd, "env": 0}, ensure_ascii=False)]
        with tempfile.TemporaryFile("w+") as fin:
            fin.write("\n\n".join(cmds) + "\n\n")
            fin.seek(0)
            r = subprocess.run([lean.LAKE, "exe", "repl"], cwd=str(lean.WORKSPACE), stdin=fin,
                               capture_output=True, text=True, timeout=300)
        res = lean._parse(r.stdout)
        msgs = [m for m in res[1].get("messages", []) if m.get("severity") == "error"] if len(res) > 1 else []
        key = f"{p['problem']}/{p['parent']}"
        if not msgs:
            out[key] = {"kind": "no_error_message", "offset": None}
            continue
        first = min(msgs, key=lambda m: (m["pos"]["line"], m["pos"]["column"]))
        lines = cmd.split("\n")
        off = sum(len(x) + 1 for x in lines[:first["pos"]["line"] - 1]) + first["pos"]["column"]
        body_start = cmd.index(":= by") + len(":= by")
        out[key] = {"kind": "error", "offset": off - body_start, "message": first["data"][:200],
                    "line": first["pos"]["line"], "column": first["pos"]["column"]}
    cache.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    return out


def a5(parents: list[dict], errors: dict) -> dict:
    rows = []
    for p in parents:
        if p["ok"]:
            continue
        key = f"{p['problem']}/{p['parent']}"
        est = {e["pos"]: e for e in p["est"]}
        drops = [(jeff(est[c]["k"], est[c]["n"]) - jeff(est[c + 1]["k"], est[c + 1]["n"]), c)
                 for c in p["confirmed"] if c in est and c + 1 in est]
        drops = [x for x in drops if x[0] > 0]
        err = errors.get(key, {})
        row = {"problem": p["problem"], "parent": p["parent"], "error_kind": err.get("kind"),
               "error_offset": err.get("offset"), "cliff": None}
        if drops:
            c = max(drops)[1]
            t = p["texts"][c]
            start = p["char_offset"][c] + len(t) - len(t.lstrip())  # first visible character of the token
            row.update(cliff=c, cliff_offset=start, cliff_text=t)
            if row["error_offset"] is not None:
                eo = row["error_offset"]
                full = "".join(p["texts"])
                line_of = lambda o: full[:max(o, 0)].count("\n")  # noqa: E731
                row["where"] = "before" if start < eo else "at" if start == eo else "after"
                row["precedes"] = start < eo
                row["same_line"] = line_of(start) == line_of(eo)
        rows.append(row)
    d = pd.DataFrame(rows)
    located = d[d["cliff"].notna() & d["error_offset"].notna()] if len(d) else d
    out = {"n_failed": int(len(d)), "n_with_cliff": int(d["cliff"].notna().sum()) if len(d) else 0,
           "n_evaluable": int(len(located)), "rows": rows}
    from scipy.stats import beta

    def cp(k, n):
        return [float(beta.ppf(0.025, k, n - k + 1)) if k else 0.0, float(beta.ppf(0.975, k + 1, n - k)) if k < n else 1.0]

    for name, sub in (("all", located), ("lean_error", located[located["error_kind"] == "error"] if len(located) else located),
                      ("sorry", located[located["error_kind"] == "sorry"] if len(located) else located)):
        if len(sub):
            k, n = int(sub["precedes"].sum()), len(sub)
            out[name] = {"n": n, "share_precedes": k / n, "ci95": cp(k, n),
                         "where": sub["where"].value_counts().to_dict(),
                         "share_same_line": float(sub["same_line"].mean())}
    return out


# ---------------------------------------------------------------- Core B


def load_core_b(tag: str) -> pd.DataFrame:
    base = ROOT / tag
    probs = json.loads((base / "plan.json").read_text())
    rows = []
    for p in probs:
        src = json.loads((base / p / "source.json").read_text())
        for arm in ("none", "placebo", "cause", "entropy", "random", "opening"):
            f = base / p / ("none.jsonl" if arm == "none" else f"in_proof/{arm}.jsonl")
            if not f.exists():
                continue
            ok = [json.loads(x)["ok"] for x in f.read_text().splitlines()]
            rows.append({"problem": p, "arm": arm, "k": sum(ok), "n": len(ok), "L": src["hint_tokens"],
                         "leak": bool(src["leak"][arm]["leak"]), "cause_found": src["cause_found"],
                         "cause_confirmed": src["cause_confirmed"],
                         "cause_is_opening": src["positions"]["cause"] == src["positions"]["opening"],
                         "H_at": src["H_at"].get(arm)})
    return pd.DataFrame(rows)


def b_tests(arms: pd.DataFrame, label: str, leak_effect: bool = False) -> dict:
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    from scipy.stats import norm
    from statsmodels.stats.multitest import multipletests

    long = arms.loc[arms.index.repeat(arms["n"])].copy()
    long["y"] = np.concatenate([[1] * k + [0] * (n - k) for k, n in zip(arms["k"], arms["n"])])
    terms = "C(arm, Treatment('entropy')) + C(problem)" + (" + leak" if leak_effect else "")
    fit = smf.glm(f"y ~ {terms}", long, family=sm.families.Binomial()).fit(
        cov_type="cluster", cov_kwds={"groups": pd.factorize(long["problem"])[0]})

    def contrast(a: str, b: str):
        name = lambda x: f"C(arm, Treatment('entropy'))[T.{x}]"  # noqa: E731
        vec = np.zeros(len(fit.params))
        if a != "entropy":
            vec[list(fit.params.index).index(name(a))] += 1
        if b != "entropy":
            vec[list(fit.params.index).index(name(b))] -= 1
        t = fit.t_test(vec)
        est, se = float(np.squeeze(t.effect)), float(np.squeeze(t.sd))
        return {"log_odds": est, "se": se, "ci95": [est - 1.96 * se, est + 1.96 * se],
                "p_one_sided": float(norm.sf(est / se))}

    out = {"label": label, "n_problems": int(arms["problem"].nunique()),
           "rates": {a: float(g["k"].sum() / g["n"].sum()) for a, g in arms.groupby("arm")}}
    out["B1_cause_vs_entropy"] = contrast("cause", "entropy")
    b2 = {"cause_vs_random": contrast("cause", "random"), "cause_vs_opening": contrast("cause", "opening"),
          "entropy_vs_random": contrast("entropy", "random")}
    holm = multipletests([v["p_one_sided"] for v in b2.values()], method="holm")[1]
    for (k, v), ph in zip(b2.items(), holm):
        v["p_holm"] = float(ph)
    out["B2"] = b2
    return out


def b_bayes(arms: pd.DataFrame) -> dict:
    from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM

    long = arms.loc[arms.index.repeat(arms["n"])].copy()
    long["y"] = np.concatenate([[1] * k + [0] * (n - k) for k, n in zip(arms["k"], arms["n"])])
    m = BinomialBayesMixedGLM.from_formula("y ~ C(arm, Treatment('entropy'))", {"problem": "0 + C(problem)"}, long)
    r = m.fit_vb()
    names = m.exog_names
    return {n: {"mean": float(r.fe_mean[i]), "sd": float(r.fe_sd[i])} for i, n in enumerate(names)}


def b3(arms: pd.DataFrame) -> dict:
    none = arms[arms["arm"] == "none"].set_index("problem")
    d = arms[arms["arm"] != "none"].copy()
    d["bits"] = [math.log2(jeff(k, n)) - math.log2(jeff(none.loc[p, "k"], none.loc[p, "n"]))
                 for p, k, n in zip(d["problem"], d["k"], d["n"])]
    d["bits_per_token"] = d["bits"] / d["L"]
    out = {}
    for a, g in d.groupby("arm"):
        out[a] = {"bits_per_token": float(g["bits_per_token"].mean()), "bits": float(g["bits"].mean()),
                  "ci95": cluster_boot(g, lambda x: x["bits_per_token"].mean())}
    return out


# ---------------------------------------------------------------- main


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--core-a", default="core-a-main")
    ap.add_argument("--scores-run", default=None)
    ap.add_argument("--core-b", default="core-b-main")
    ap.add_argument("--no-core-b", action="store_true")
    ap.add_argument("--out", default="results/analysis")
    a = ap.parse_args()
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    from transformers import AutoTokenizer

    tok = AutoTokenizer.from_pretrained(core_a.MODEL)
    out = REPO / a.out
    out.mkdir(parents=True, exist_ok=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=REPO).stdout.strip()
    summary = {"git_commit": commit, "core_a": a.core_a, "scores_run": a.scores_run or core_a.RUN}

    sites, parents, all_H, open_H = load_core_a(a.core_a, a.scores_run, tok)
    sites.to_csv(out / "core_a_sites.csv", index=False)
    summary["core_a_counts"] = {"parents": len(parents), "sites": int(len(sites)),
                                "sites_with_kappa": int(((sites["C"] > 0) & sites["kappa"].notna()).sum()),
                                "sites_by_kind": sites["site"].value_counts().to_dict(),
                                "parents_with_confirmed_step": int(sum(bool(p["confirmed"]) for p in parents)),
                                "alternatives_merged": int((sites["n_heads"] - sites["n_merged"]
                                                            - sites["dropped_sorry"]).sum()),
                                "sorry_alternatives_dropped": int(sites["dropped_sorry"].sum())}
    summary["A1"] = a1(sites, all_H)
    summary["A2"] = a2(sites, open_H)
    summary["A3"] = a3(sites)
    summary["A4"] = a4(parents)
    summary["A4_confirmed_only"] = a4(parents, confirmed_only=True)
    errors = first_error_offsets(parents, out / "a5_errors.json")
    summary["A5"] = a5(parents, errors)

    if not a.no_core_b:
        arms = load_core_b(a.core_b)
        arms.to_csv(out / "core_b_arms.csv", index=False)
        hinted = arms[arms["arm"].isin(["cause", "entropy", "random", "opening"])]
        summary["core_b_counts"] = {"problems": int(arms["problem"].nunique()),
                                    "cause_found": int(arms.groupby("problem")["cause_found"].first().sum()),
                                    "cause_confirmed": int(arms.groupby("problem")["cause_confirmed"].first().sum()),
                                    "cause_is_opening": int(arms.groupby("problem")["cause_is_opening"].first().sum()),
                                    "leaking_hints_by_arm": hinted.groupby("arm")["leak"].sum().to_dict()}
        main_arms = arms[arms["arm"].isin(["cause", "entropy", "random", "opening"])]
        summary["B_primary"] = b_tests(main_arms, "all 40 problems, 4 hint arms")
        summary["B_leak_effect"] = b_tests(main_arms, "with leak as fixed effect", leak_effect=True)
        summary["B_non_leaking"] = b_tests(main_arms[~main_arms["leak"]], "non-leaking hints only")
        conf = arms[arms["cause_confirmed"]]["problem"].unique()
        if len(conf) >= 5:
            summary["B_cause_confirmed"] = b_tests(main_arms[main_arms["problem"].isin(conf)],
                                                   "problems with a confirmed cause")
        summary["B_bayes_mixed"] = b_bayes(main_arms)
        summary["B3"] = b3(arms)
        summary["B_rates_all_arms"] = {k: float(g["k"].sum() / g["n"].sum()) for k, g in arms.groupby("arm")}

    (out / "summary.json").write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({k: v for k, v in summary.items() if k != "A5"}, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
