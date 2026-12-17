"""What each layer adds to an edit, on hand-tagged sentences: no tagger needed.

For one edit of each kind (a grammar word, a content word, a spelling error, a punctuation mark,
an open code) the M2 type and comment field are checked with layers 1 to N written, for N = 1 to
4. Each layer only adds to the ones below. Usage: python tests/test_layers.py
"""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pace_zh.zh import classifier  # noqa: E402

CASES = [
    # learner, correction, (o_start, o_end), (c_start, c_end), expected "type|||comment" for layers 1, 2, 3, 4
    ("从/ADP 电力/NOUN 的/PART 发明/NOUN", "电力/NOUN 的/PART 发明/NOUN", (0, 1), (0, 0),
     ["U|||-NONE-", "U:ADP|||-NONE-", "U:ADP|||CLASS=PREP;CODE=PREP",
      "U:ADP|||CLASS=PREP;CODE=PREP;GPOINT=1.15,2.24;GLEVEL=1;VLEVEL_ORIG=1"]),
    ("我/PRON 吃/VERB 饭/NOUN", "我/PRON 吃/VERB 面条/NOUN", (2, 3), (2, 3),
     ["R|||-NONE-", "R:NOUN|||-NONE-", "R:NOUN|||CLASS=NOUN;CODE=none",
      "R:NOUN|||CLASS=NOUN;CODE=none;VLEVEL_ORIG=1;VLEVEL_COR=1"]),
    ("我/PRON 一燕/NOUN 高/ADJ", "我/PRON 一样/ADJ 高/ADJ", (1, 2), (1, 2),
     ["R|||-NONE-", "R:ORTH:phon|||-NONE-", "R:ORTH:phon|||-NONE-",
      "R:ORTH:phon|||VLEVEL_COR=1;CLEVEL=1"]),
    ("我/PRON 去/VERB", "我/PRON 去/VERB 。/PUNCT", (2, 2), (2, 3),
     ["M|||-NONE-", "M:ORTH:punc|||-NONE-", "M:ORTH:punc|||-NONE-", "M:ORTH:punc|||-NONE-"]),
    ("他/PRON 洗/VERB 的/PART 干净/ADJ", "他/PRON 洗/VERB 得/PART 干净/ADJ", (2, 3), (2, 3),
     ["R|||-NONE-", "R:PART|||-NONE-", "R:PART|||CLASS=PART;CODE=?;OPTIONS=COMP:potential,COMP:state",
      "R:PART|||CLASS=PART;CODE=?;OPTIONS=COMP:potential,COMP:state;GPOINT=3.48,2.51;GLEVEL=2;VLEVEL_ORIG=1;VLEVEL_COR=2"]),
]


def words(spec):
    return [SimpleNamespace(text=t, upos=u, xpos=None) for t, u in (x.split("/") for x in spec.split())]


def main():
    ok = n = 0
    for learner, correction, (o0, o1), (c0, c1), expected in CASES:
        for layers, want in enumerate(expected, 1):
            S, T = words(learner), words(correction)
            edit = SimpleNamespace(o_toks=S[o0:o1], c_toks=T[c0:c1], o_start=o0, o_end=o1, c_start=c0,
                                   c_end=c1, S_words=S, T_words=T, type="NA", comment="-NONE-")
            classifier.LAYERS = layers
            classifier.classify(edit)
            got = f"{edit.type}|||{edit.comment}"
            n += 1
            if got == want:
                ok += 1
            else:
                print(f"FAIL layers={layers} {learner} -> {correction}\n   expected: {want}\n   actual:   {got}")
    classifier.LAYERS = 4
    print(f"{ok}/{n} layer cases pass")
    return ok == n


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
