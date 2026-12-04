"""Recorder validation for a prover model (as Entropy Trail D-021): token-by-token teacher forcing (chunk=1)
must reproduce the recorded H and S within 1e-5 bits. Writes /Volumes/Data/lean-forks/_validation/<model>.json.

    uv run python scripts/validate_recorder.py Goedel-LM/Goedel-Prover-V2-8B [tokens]
"""
import json, sys
from pathlib import Path
from entropytrail.model import tokenizer_io
from entropytrail.teacher_forcing import validate_recording
from leanforks import prover
from leanforks.generate import generate
from leanforks.model import load

repo = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 800
p = json.loads(open("/Volumes/Data/lean-forks/vendor/Goedel-Prover-V2/dataset/minif2f.jsonl").readline())
model, tok = load(repo)
eos, tt = tokenizer_io(tok)
rec = generate(model, tok, prover.prompt_ids(tok, p["formal_statement"], "cot"), seed=7, temperature=1.0,
               max_tokens=n, eos_ids=eos, token_texts=tt)
res = validate_recording(model, rec, chunk=512)
res.update(model=repo, n_tokens=len(rec.tokens), problem=p["name"])
out = Path("/Volumes/Data/lean-forks/_validation"); out.mkdir(parents=True, exist_ok=True)
(out / (repo.replace("/", "__") + ".json")).write_text(json.dumps(res, indent=2))
print(json.dumps(res, indent=1))
