from leanforks.tokens import classify_lexeme, tactic_boundaries, token_classes


def test_lexeme_classes():
    assert classify_lexeme("nlinarith") == "tactic"
    assert classify_lexeme("sq_nonneg") == "lemma"
    assert classify_lexeme("Nat.succ_le_iff") == "lemma"
    assert classify_lexeme("h₀") == "naming"
    assert classify_lexeme("hx") == "naming"
    assert classify_lexeme("x") == "naming"
    assert classify_lexeme(":=") == "structure"
    assert classify_lexeme("have") == "structure"
    assert classify_lexeme("42") == "term"
    assert classify_lexeme("+") == "term"
    assert classify_lexeme("\n  ") == "format"


def test_token_classes_and_boundaries():
    texts = ["\n", "  have", " h", "₂", " :", " x", " +", " 1", " ≠", " ", "0", " :=", " by", "\n", "    ",
             "lin", "arith", "\n", "  nlinarith", " [", "sq", "_nonneg", " (", "x", " -", " 1", ")]", "\n", "```"]
    cls = token_classes(texts)
    assert cls[1] == "structure" and cls[2] == "naming" and cls[5] == "naming" and cls[7] == "term"
    assert cls[15] == "tactic" and cls[16] == "tactic"          # "lin"+"arith" is one lexeme
    assert cls[18] == "tactic" and cls[20] == "lemma" and cls[21] == "lemma"
    assert cls[13] == "format" and cls[14] == "format"
    assert tactic_boundaries(texts) == [0, 1, 15, 18]


def test_empty_byte_tokens_take_next_class():
    assert token_classes([" h", "", "₀", " :="]) == ["naming", "naming", "naming", "structure"]
