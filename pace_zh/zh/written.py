"""The written-form test (layer 2): is an edit a matter of written form only?

Yes for punctuation or symbols only (punc), and for a replacement of a non-word by one word that
differs from it in one of these ways (the first that fits):
  variant  each changed character is a traditional or Japanese form of the new one (OpenCC), or
           its full-width or half-width form (３ -> 3, ＫＴＶ -> KTV);
  order    the same characters in another order (么什 -> 什么), unless the learner's string holds
           a dictionary word of two or more characters (不听懂 -> 听不懂 holds 听懂: grammar);
  phon     each changed character sounds like the new one (same toneless syllable, or differing
           only in zh/z, ch/c, sh/s, n/l or -ng/-n; any reading of the learner's character);
  shape    each changed character looks like the new one (shape.py);
  complex  each changed character is like the new one in sound or shape, and the edit is
           neither all phon nor all shape.
A word is a single simplified character (not a traditional or Japanese form) or a CC-CEDICT word,
so a real word replaced by another real word (做 -> 坐) is never a written-form error; nor is an
edit in which the learner wrote a dictionary word of two or more characters (太|不好 -> 不太好:
the two forms mean different things).
"""
import os
import unicodedata

from pypinyin import pinyin, Style

from pace_zh.zh.shape import similar_shape
from pace_zh.zh.words import WORDS, is_letters, is_punct

_DIR = os.path.dirname(os.path.abspath(__file__))

# Traditional and Japanese forms with their simplified forms (variants.txt, from OpenCC);
# OTHER_SCRIPT: the forms that are not also simplified characters in their own right
VARIANTS, OTHER_SCRIPT = {}, set()
with open(os.path.join(_DIR, "variants.txt"), encoding="utf-8") as _f:
    for _line in _f:
        if not _line.startswith("#"):
            _form, _simplified, _also = _line.rstrip("\n").split("\t")
            VARIANTS[_form] = set(_simplified.split())
            if not _also:
                OTHER_SCRIPT.add(_form)


def is_word(s):
    """A single simplified character (not a traditional or Japanese form), a CC-CEDICT word, or a
    run of letters or digits."""
    return s not in OTHER_SCRIPT if len(s) == 1 else s in WORDS or is_letters(s)


def mostly_other_script(text):
    """True when most Chinese characters of the text are traditional or Japanese forms. The
    dictionary holds simplified forms only, so such text is divided and labelled less reliably."""
    han = [c for c in text if "IDEOGRAPH" in unicodedata.name(c, "")]
    return bool(han) and sum(c in OTHER_SCRIPT for c in han) > len(han) / 2


def _alike_syllable(syl):
    for i in "zh ch sh b p m f d t n l g k h j q x r z c s y w".split():
        if syl.startswith(i):
            syl = {"zh": "z", "ch": "c", "sh": "s", "n": "l"}.get(i, i) + syl[len(i):]
            break
    return syl[:-1] if syl.endswith("ng") and len(syl) > 2 else syl


def similar_sound(a, b):
    """Same toneless syllable, or differing only in zh/z, ch/c, sh/s, n/l or -ng/-n."""
    return a == b or _alike_syllable(a) == _alike_syllable(b)


def changed_characters(s, t):
    """Positions where a same-length replacement s -> t differs."""
    return [k for k in range(len(s)) if s[k] != t[k]]


def _width(c):
    """The character with full-width and half-width forms made the same (NFKC)."""
    return unicodedata.normalize("NFKC", c)


def written_form(op, s, t, n_new, old_words=()):
    """The written-form subtype of an edit (s -> t, n_new words on the new side; old_words: the
    learner's words), or None."""
    if op == "R" and is_punct(s) and is_punct(t) or op == "M" and is_punct(t) or \
            op == "U" and is_punct(s):
        return "punc"
    if op == "R" and s != t and len(s) == len(t) and all(map(lambda a, b: _width(a) == _width(b), s, t)):
        return "variant"                                       # ３ -> 3, and 3 -> ３
    if op != "R" or is_word(s) or n_new != 1 or not is_word(t) or s == t:
        return None
    if any(len(w) > 1 and w in WORDS for w in old_words):      # a real word inside (太|不好)
        return None
    if len(s) != len(t):
        return None
    diffs = changed_characters(s, t)
    if all(t[k] in VARIANTS.get(s[k], ()) for k in diffs):
        return "variant"
    if sorted(s) == sorted(t):
        if any(s[i:j] in WORDS for i in range(len(s)) for j in range(i + 2, len(s) + 1)):
            return None                                        # 不听懂 -> 听不懂 (holds 听懂): grammar
        return "order"                                         # 么什 -> 什么, 一分二为 -> 一分为二
    ps = pinyin(s, style=Style.NORMAL, heteronym=True, errors=lambda x: [[c] for c in x])
    pt = [p[0] for p in pinyin(t, style=Style.NORMAL, errors=lambda x: [[c] for c in x])]
    sound = [len(ps) == len(s) and any(similar_sound(r, pt[k]) for r in ps[k]) for k in diffs]
    shape = [similar_shape(s[k], t[k]) for k in diffs]
    if not all(a or b for a, b in zip(sound, shape)):
        return None
    if all(sound) and not all(shape):
        return "phon"
    if all(shape) and not all(sound):
        return "shape"
    return "complex"
