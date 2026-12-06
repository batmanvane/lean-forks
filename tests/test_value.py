import random

from leanforks.value import ValueTracer, forking_value

PARENT = [1, 2, 3, 4, 5, 7, 9, 9, 9, 9, 9, 9]     # valid: token 7 at index 5 decides


def make(parent=PARENT, p7=0.3):
    def sample(prefix, forced, seed):
        rng = random.Random(seed)
        rows = []
        for f in forced:
            out = list(prefix)
            if f is not None:
                out.append(f)
            while len(out) < len(parent):
                if len(out) == 5:
                    out.append(7 if rng.random() < p7 else 8)
                else:
                    out.append(9)
            rows.append(out)
        return rows

    def assemble(ids):
        return "ok" if ids[5] == 7 else "bad"

    return ValueTracer(sample=sample, check=lambda files: [f == "ok" for f in files], assemble=assemble,
                       parent_ids=parent, key="t", n=40, jump=0.25)


def test_trace_bisects_to_the_deciding_token():
    vt = make()
    est = vt.trace(boundaries=[0, 4, 8], outcome_ok=True)
    v = {e.pos: e.v for e in est}
    assert v[6] == 1.0 and v[8] == 1.0          # token 7 fixed in the prefix -> always valid
    assert 0.1 < v[5] < 0.5 and 0.1 < v[4] < 0.5  # before it: about p7
    assert 5 in v and 6 in v                    # bisection reached the single token step 5 -> 6
    assert 7 not in v                           # no refinement where v does not move


def test_branch_measures_the_fork():
    vt = make()
    b = vt.branch(5, topk_ids=[8, 7, 3], topk_p=[0.7, 0.3, 0.0], mass=0.9, tail=0, j=10)
    rates = {a["token"]: a["k"] / a["n"] for a in b["alts"]}
    assert rates == {8: 0.0, 7: 1.0}
    f = forking_value(b["alts"])
    assert abs(f["C"] - (1 - 0.7**2 - 0.3**2)) < 1e-9
    assert abs(f["nu"] - 0.21) < 1e-9 and abs(f["kappa"] - 0.5) < 1e-9   # var of Bernoulli(0.3); kappa = (1-0)^2/2


def test_confirm_tops_up_and_keeps_real_steps():
    vt = make()
    vt.n = 8
    vt.trace(boundaries=[0, 4, 8], outcome_ok=True)
    steps = vt.confirm(32)
    assert steps == [5]
    assert vt.cache[5].n == 32 and vt.cache[6].n == 32
