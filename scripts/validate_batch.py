"""Validation of batched generation (plan v2 phase 0): speed vs single-sequence generation, and recorded H/S of
batched rows vs teacher forcing (chunk=1, single sequence). Batched kernels are not bitwise identical to
single-sequence ones, so the tolerance is the bf16 noise level (Entropy Trail D-021), not 1e-5.

    uv run python scripts/validate_batch.py [n] [tokens]
"""
import json, sys, time
from pathlib import Path
from entropytrail.model import tokenizer_io
from entropytrail.teacher_forcing import validate_recording
from leanforks import datasets, prover
from leanforks.generate import generate, generate_batch
from leanforks.model import load

n = int(sys.argv[1]) if len(sys.argv) > 1 else 16
T = int(sys.argv[2]) if len(sys.argv) > 2 else 300
repo = "Goedel-LM/Goedel-Prover-V2-8B"
p = datasets.load("minif2f-v2c")[0]
model, tok = load(repo)
eos, tt = tokenizer_io(tok)
ids = prover.prompt_ids(tok, p["formal_statement"], "noncot")
t = time.monotonic()
single = generate(model, tok, ids, seed=1, temperature=1.0, max_tokens=T, eos_ids=eos, token_texts=tt)
ts = time.monotonic() - t
t = time.monotonic()
recs = generate_batch(model, tok, ids, n, seed=1, temperature=1.0, max_tokens=T, eos_ids=eos, token_texts=tt,
                      forced_first=[None] * (n - 1) + [single.tokens[0].token_id])
tb = time.monotonic() - t
toks = sum(len(r.tokens) for r in recs)
res = {"n": n, "single_tok_s": len(single.tokens) / ts, "batch_tok_s": toks / tb, "speedup": (toks / tb) / (len(single.tokens) / ts),
       "rows": []}
for r in recs[:2] + recs[-1:]:
    v = validate_recording(model, r, chunk=1)
    res["rows"].append({"len": len(r.tokens), "chunk1": v["bookkeeping_chunk1"], "chunk1_ok_1e-5": v["ok"]})
res["forced_ok"] = recs[-1].tokens[0].token_id == single.tokens[0].token_id
out = Path("/Volumes/Data/lean-forks/_validation"); out.mkdir(parents=True, exist_ok=True)
(out / "batch-8b.json").write_text(json.dumps(res, indent=2, default=float))
print(json.dumps(res, indent=1, default=float))
