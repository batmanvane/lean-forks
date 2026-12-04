"""Slow tests with the 8B prover (need the weights): stop string and forced tokens."""
import json

import pytest

DS = "/Volumes/Data/lean-forks/vendor/Goedel-Prover-V2/dataset/minif2f.jsonl"


@pytest.mark.slow
def test_stop_and_forcing():
    from entropytrail.model import tokenizer_io
    from leanforks import prover
    from leanforks.generate import generate
    from leanforks.model import load

    p = json.loads(open(DS).readline())
    m, tok = load("Goedel-LM/Goedel-Prover-V2-8B")
    eos, tt = tokenizer_io(tok)
    ids = prover.prompt_ids(tok, p["formal_statement"], "noncot")
    r = generate(m, tok, ids, seed=1, temperature=0.7, max_tokens=1024, eos_ids=eos, token_texts=tt, stop="```")
    assert r.finish_reason in ("stop", "eos") and r.text.rstrip().endswith("```")
    forced = [t.token_id for t in r.tokens[:5]]
    r2 = generate(m, tok, ids, seed=99, temperature=0.7, max_tokens=8, eos_ids=eos, token_texts=tt, forced=forced)
    assert [t.token_id for t in r2.tokens[:5]] == forced
    # same prefix, same position: the recorded entropy does not depend on how the token was chosen
    assert abs(r2.tokens[3].stats.H - r.tokens[3].stats.H) < 1e-3
