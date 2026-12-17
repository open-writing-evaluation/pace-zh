"""Similarity of two Chinese characters in shape, as defined in the annotation guideline.

Two characters are similar in shape when
  - their strokes are the same or differ by one stroke, inserted, deleted or changed
    (strokes.txt: 未/末, 人/入, 已/己, 拨/拔, 侯/候; a character missing from strokes.txt
    takes the strokes of its two parts in decomp.txt);
  - one is the other with one component added (decomp.txt: 州/洲, 包/抱, 另/别, 太/态); or
  - the two have the same structure and the same second part and differ only in the first
    part, which is a radical in both (根/跟, 他/她, 清/请, 级/极).
A radical here is a character that Unicode lists as a radical or a radical form (radicals.txt:
亻, 木, 氵, 讠, 艹, ...). Sharing only a radical is not enough (谈/说, 结/络, 饥/饿). The sources
of the three files are given in their first lines.
"""
import os

_DIR = os.path.dirname(os.path.abspath(__file__))


def _rows(name):
    with open(os.path.join(_DIR, name), encoding="utf-8") as f:
        return [line.rstrip("\n").split("\t") for line in f if not line.startswith("#")]


STROKES = dict(_rows("strokes.txt"))
DECOMP = {c: (op, a, b) for c, op, a, b in _rows("decomp.txt")}


# CJK stroke characters (U+31C0 to U+31E3), which decomp.txt uses as parts, in the five
# classes of strokes.txt: h 横 (with 提), s 竖 (with 竖钩), p 撇, n 点 (with 捺), z 折
# (T 提 is h; SP 竖撇 is p; N 捺 and TN 提捺 are n; SG 竖钩 is s)
STROKES.update(zip((chr(c) for c in range(0x31C0, 0x31E4)), "hzzzzzzzzzzzzzznhsppnzzzzzszznzzzzzz"))


def _fill(c, seen=()):
    """Strokes of a character missing from strokes.txt, built from its two parts."""
    if c in STROKES:
        return STROKES[c]
    if c not in DECOMP or c in seen:
        return None
    _, a, b = DECOMP[c]
    sa, sb = _fill(a, seen + (c,)), _fill(b, seen + (c,))
    return sa + sb if sa and sb else None


for _c in list(DECOMP):
    if _c not in STROKES and (_s := _fill(_c)):
        STROKES[_c] = _s
RADICALS = {c for row in _rows("radicals.txt") for c in row[0] + row[1]}   # ideographs and radical characters


def _within_one_stroke(a, b):
    """The two stroke sequences are equal or one insertion, deletion or change apart."""
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) <= 1
    short, long_ = sorted((a, b), key=len)
    return any(long_[:k] + long_[k + 1:] == short for k in range(len(long_)))


def _plus_one(a, b):
    """b is a with one component added."""
    return b in DECOMP and a in DECOMP[b][1:]


def _other_radical(a, b):
    """Same structure and second part; different first parts, both radicals."""
    if a not in DECOMP or b not in DECOMP:
        return False
    (op1, x1, y1), (op2, x2, y2) = DECOMP[a], DECOMP[b]
    return op1 == op2 and op1 in ("a", "d") and y1 == y2 and x1 != x2 and \
        x1 in RADICALS and x2 in RADICALS


def similar_shape(a, b):
    if a == b:
        return True
    if a in STROKES and b in STROKES and _within_one_stroke(STROKES[a], STROKES[b]):
        return True
    return _plus_one(a, b) or _plus_one(b, a) or _other_radical(a, b)
