"""Known cases for the grammar layer (layer 3) alone, on hand-tagged sentences: no tagger needed.

Each case gives the learner and the correction as word/TAG, the edit's token spans on each side,
and the expected CODE (with OPTIONS for an open code). Usage: python tests/test_layer3.py
"""
import os
import re
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pace_zh.zh.grammar import annotate  # noqa: E402

CASES = [
    # learner, correction, (o_start, o_end), (c_start, c_end), expected
    ("我/PRON 累/ADJ 很/ADV 。/PUNCT", "我/PRON 累/ADJ 得很/ADJ 。/PUNCT", (2, 3), (2, 3), "COMP:degree"),
    ("他/PRON 跑/VERB 的/PART 快/ADJ", "他/PRON 跑/VERB 得/PART 快/ADJ", (2, 3), (2, 3), "COMP:state"),
    ("他/PRON 洗/VERB 的/PART 干净/ADJ", "他/PRON 洗/VERB 得/PART 干净/ADJ", (2, 3), (2, 3), "?;OPTIONS=COMP:potential,COMP:state"),
    ("我/PRON 听不懂/VERB", "我/PRON 听得懂/VERB", (1, 2), (1, 2), "COMP:potential"),
    ("我/PRON 写完/VERB 了/AUX", "我/PRON 写好/VERB 了/AUX", (1, 2), (1, 2), "COMP:result"),
    ("这/PRON 是/AUX 我/PRON", "这/PRON 就是/AUX 我/PRON", (1, 2), (1, 2), "?;OPTIONS=SCOPE,ATT,LINK"),
    ("我/PRON 不想/VERB 去/VERB", "我/PRON 想/VERB 去/VERB", (1, 2), (1, 2), "NEG"),
    ("我/PRON 都/ADV 去/VERB", "我/PRON 都会/VERB 去/VERB", (1, 2), (1, 2), "MOD"),
    ("我/PRON 不能/AUX 去/VERB", "我/PRON 不会/AUX 去/VERB", (1, 2), (1, 2), "MOD"),
    ("你/PRON 看/VERB", "你/PRON 看看/VERB", (1, 2), (1, 2), "REDUP"),
    ("你/PRON 看看/VERB 天气/NOUN", "你/PRON 看/VERB 天气/NOUN", (1, 2), (1, 2), "REDUP"),
    ("我/PRON 看画/VERB", "我/PRON 画画/VERB", (1, 2), (1, 2), "none"),
    ("创造/VERB 电光/NOUN", "创造/VERB 电能/NOUN", (1, 2), (1, 2), "none"),
    ("他/PRON 有/VERB 才/ADV", "他/PRON 有/VERB 才能/NOUN", (2, 3), (2, 3), "none"),
    ("不但/ADV 欧洲/PROPN", "不仅/ADV 欧洲/PROPN", (0, 1), (0, 1), "LINK"),
    ("我/PRON 是/AUX 很/ADV 高兴/ADJ 的/PART 。/PUNCT", "我/PRON 很/ADV 高兴/ADJ 。/PUNCT", (4, 5), (3, 3), "SFP"),
    ("我/PRON 是/AUX 昨天/NOUN 来/VERB 。/PUNCT", "我/PRON 是/AUX 昨天/NOUN 来/VERB 的/PART 。/PUNCT", (4, 4), (4, 5), "SFP"),
    ("这/PRON 是/AUX 我/PRON 。/PUNCT", "这/PRON 是/AUX 我/PRON 的/PART 。/PUNCT", (3, 3), (3, 4), "STR"),
    ("我/PRON 去/VERB 中国/PROPN 了/AUX", "我/PRON 去/VERB 过/AUX 中国/PROPN", (2, 2), (2, 3), "ASP"),
    ("这/PRON 种/NOUN 书/NOUN", "这个/DET 书/NOUN", (0, 2), (0, 1), "CLF"),
    ("一个/DET 书/NOUN", "一本/DET 书/NOUN", (0, 1), (0, 1), "CLF"),
    ("十/NUM 个/NOUN 人/NOUN", "十/NUM 来/NUM 个/NOUN 人/NOUN", (1, 1), (1, 2), "NUM"),
    ("用/VERB 钱/NOUN 买/VERB", "用/VERB 钱/NOUN 来/SCONJ 买/VERB", (2, 2), (2, 3), "none"),
    ("爸爸/NOUN 或者/CCONJ 妈妈/NOUN", "爸爸/NOUN 还是/AUX 妈妈/NOUN", (1, 2), (1, 2), "LINK"),
    ("既/ADV 要是/AUX", "既然/ADP 要是/AUX", (0, 1), (0, 1), "LINK"),
]


def words(spec):
    return [SimpleNamespace(text=t, upos=u, xpos=None) for t, u in (x.split("/") for x in spec.split())]


def main():
    ok = 0
    for learner, correction, (o0, o1), (c0, c1), expected in CASES:
        S, T = words(learner), words(correction)
        op = "R" if o1 > o0 and c1 > c0 else "M" if c1 > c0 else "U"
        edit = SimpleNamespace(o_toks=S[o0:o1], c_toks=T[c0:c1], o_start=o0, o_end=o1, c_start=c0, c_end=c1,
                               S_words=S, T_words=T, type=f"{op}:X", comment="-NONE-")
        annotate(edit)
        code = re.search(r"CODE=([^;]+(;OPTIONS=[^;]+)?)", edit.comment).group(1)
        if code == expected:
            ok += 1
        else:
            print(f"FAIL {learner} -> {correction}\n   expected: {expected}\n   actual:   {edit.comment}")
    print(f"{ok}/{len(CASES)} layer-3 cases pass")


if __name__ == "__main__":
    main()
