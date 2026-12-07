from leanforks.leak import leak_features

STMT = ("import Mathlib\nset_option maxHeartbeats 400000\ntheorem t (x y : ℝ) (h₀ : x ^ 2 + 8 * x + y ^ 2 - 6 * y = 0) :\n"
        "  ∃ a b r:ℝ, 0 < r ∧ (x + a) ^ 2 + (y + b) ^ 2 = r ^ 2 ∧ r = 5 := by")


def test_witness_with_new_numbers():
    f = leak_features("refine' ⟨4, -3, 5, by norm_num, _, _⟩", STMT)
    assert f == {"new_numbers": ["3", "4"], "witness": True, "leak": True}


def test_statement_numbers_and_names_are_not_leaks():
    f = leak_features("have h₂ : x = 5 ∨ y = 8 := by ; nlinarith [sq_nonneg (x - 6)]", STMT)
    assert f == {"new_numbers": [], "witness": False, "leak": False}


def test_header_numbers_do_not_count_and_none_is_clean():
    assert leak_features("norm_num at h400000", STMT)["leak"] is False
    assert leak_features("linarith [400000]", STMT)["new_numbers"] == ["400000"]
    assert leak_features(None, STMT)["leak"] is False


def test_use_tactic_is_a_witness():
    assert leak_features("use 5 ; constructor", STMT)["witness"] is True
    assert leak_features("use x, y", STMT)["witness"] is True
    assert leak_features("simp_all [usefulLemma]", STMT)["witness"] is False
    assert leak_features("use modular arithmetic:", STMT)["witness"] is False
    assert leak_features("-- if there exists x such that 2x", STMT)["leak"] is False
    assert leak_features("-- Case 1: x = 5", STMT)["leak"] is False
