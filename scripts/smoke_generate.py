"""Smoke test: one miniF2F problem with the 8B prover in both modes; prints length, speed, and the proof."""
import json, sys, time
from pathlib import Path
import mlx.core as mx
from entropytrail.model import generate_recorded, tokenizer_io
from leanforks.model import load
from leanforks import prover

DS = "/Volumes/Data/lean-forks/vendor/Goedel-Prover-V2/dataset/minif2f.jsonl"
probs = [json.loads(l) for l in open(DS)]
p = next(x for x in probs if x["name"] == sys.argv[1]) if len(sys.argv) > 1 else probs[0]
model, tok = load("Goedel-LM/Goedel-Prover-V2-8B")
eos, texts = tokenizer_io(tok)
out = Path("/Volumes/Data/lean-forks/smoke")
for mode, maxt in (("noncot", 2048), ("cot", 16384)):
    ids = prover.prompt_ids(tok, p["formal_statement"], mode)
    r = generate_recorded(model, ids, seed=1, temperature=0.7, max_tokens=maxt, eos_ids=eos, token_texts=texts)
    n = len(r.tokens); H = [t.stats.H for t in r.tokens] if hasattr(r.tokens[0], "stats") else []
    code, why = prover.assemble(p["formal_statement"], r.text, mode)
    (out / f"{p['name']}-{mode}.txt").write_text(r.text)
    if code: (out / f"{p['name']}-{mode}.lean").write_text(code)
    print(json.dumps({"mode": mode, "tokens": n, "seconds": round(r.seconds, 1), "tok_s": round(n / r.seconds, 1),
                      "finish": r.finish_reason, "assembled": why,
                      "mean_H": round(sum(H) / len(H), 3) if H else None}), flush=True)
