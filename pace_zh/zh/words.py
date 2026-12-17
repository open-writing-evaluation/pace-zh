"""Words: the dictionary, function words, character alignment and word division (layer 1).

The tagger divides the learner sentence and its correction separately, so the same unchanged
words can be divided differently on the two sides. This file gives both sides one division
before edits are cut. It uses only the tagger's words and tags and the dictionary.

A word is a single simplified character or a CC-CEDICT word of two or more characters. A
function word is a word the tagger tags as an adposition, auxiliary, conjunction or particle, or
as a classifier (FUNCTION_TAGS): the words that mark grammar. They are kept apart when edits are
cut (edits.py, moves.py).

  1. punctuation and symbols are tokens of their own, also inside a number (3.5 -> 3|.|5);
  2. a run of letters or digits that are not Chinese characters is a token of its own and
     stays whole (KTV, 2010). In the correction, a token that is no word is divided into
     words, longest first (唱得 -> 唱|得). In the learner sentence it stays as the tagger gave
     it (真致), and is cut only by step 5, or by step 6 when it is unchanged;
  3. the two sentences are aligned character by character (identical characters, as many as
     possible, in as few stretches as possible);
  4. inside a stretch of aligned characters, the learner sentence takes the correction's
     division (the characters are the same);
  5. inside an edit, a word is cut only where
       a. it is no word at all, at the edges of its unchanged characters;
       b. two of its characters stay but are apart in the other sentence, in different words
          there (吸烟 -> 吸过烟 gives "insert 过"; 真的 -> 真实的 gives "replace 真 with 真实").
     A cut is kept only if it takes unchanged words out of an edit (做业 -> 作业 stays one
     replacement; 我吸 -> 我抽 gives "replace 吸 with 抽"; 真致 -> 甚至 stays one replacement). A word whose characters stay together is not cut, even when part of it
     changes (不想 -> 想 is "replace 不想 with 想"): layer 3 reads the change inside it;
  6. in a changed stretch, the learner's words are taken from the dictionary, longest first
     (中|文字 -> 中文|字), since the tagger divides learner forms least reliably, but two
     neighbouring tokens that the tagger tags as function words are not joined (都|会 stays two
     words, not 都会 "metropolis"); a token that is no word is left whole. In the correction, neighbouring single characters that form a
     word are joined when one of them is changed and neither is a function word (汉|字 -> 汉字).
     The words of a part shown as moved keep their division (我|小|时候 -> 小|时候|我). An
     unchanged token that is no word is divided into words, longest first, on both sides
     (完吗 -> 完|吗);
Steps 3 to 6 are repeated until the division no longer changes.
Moved words need no division of their own: moves are found by their characters (moves.py).
"""
import functools
import os
import unicodedata

from pace_zh.zh.parsers import CLASSIFIER_TAGS

_DIR = os.path.dirname(os.path.abspath(__file__))

# UD tags of the words that mark grammar (with classifiers, read from the tagger's own tag)
FUNCTION_TAGS = frozenset("ADP AUX CCONJ PART SCONJ".split())

# Marks that end a sentence, and marks that end a clause (、, quotation marks and brackets do not)
class _Marks(frozenset):
    """Marks that end a sentence or a clause. A token of several marks counts when each of its
    characters is such a mark (？？, ！？, 。。), except an ellipsis (..., ……), which ends a clause only."""
    def __contains__(self, text):
        if frozenset.__contains__(self, text):
            return True
        if not isinstance(text, str) or len(text) < 2 or set(text) <= set(".…．"):
            return False
        return all(frozenset.__contains__(self, c) for c in text)


SENTENCE_END = _Marks("。！？；.．!?;")
CLAUSE_END = _Marks(set(SENTENCE_END) | set("，：,:") | {"…", "……", "..."})


def _lines(name):
    with open(os.path.join(_DIR, name), encoding="utf-8") as f:
        return [line.rstrip("\n") for line in f if line.strip() and not line.startswith("#")]


# Dictionary words of two or more characters (CC-CEDICT, without entries listed only as variants)
WORDS = set(_lines("words.txt"))
_LONGEST = max(map(len, WORDS))


def is_punct(text):
    """Punctuation or symbols only."""
    return bool(text) and all(unicodedata.category(c)[0] in "PS" for c in text)


def is_han(c):
    """A Chinese character (not 。 or 、, whose Unicode names also hold "IDEOGRAPHIC")."""
    return "IDEOGRAPH" in unicodedata.name(c, "") and unicodedata.category(c) in ("Lo", "Nl")


def is_letters(text):
    """Letters or digits only, none of them a Chinese character (KTV, 2010, ３)."""
    return bool(text) and all(unicodedata.category(c)[0] in "LN" and not is_han(c) for c in text)


def is_word(text):
    """For word division: a single character, a dictionary word, or a run of letters or digits."""
    return len(text) == 1 or text in WORDS or is_letters(text)


# Closed classes: each closed-class word is an edit of its own (edits.py). Function words are
# one kind; pronouns, determiners, numerals and classifiers are each a kind of their own.
CLOSED_TAGS = frozenset("PRON DET NUM".split())


def kind(word):
    """The closed class of a word (with .upos and .xpos): "function", "CLF", "PRON", "DET" or
    "NUM"; None for an open-class word."""
    if getattr(word, "xpos", None) in CLASSIFIER_TAGS:
        return "CLF"
    if word.upos in FUNCTION_TAGS:
        return "function"
    return word.upos if word.upos in CLOSED_TAGS else None


def is_function(word):
    """A word (with .upos and .xpos) that the tagger tags as a function word."""
    return word.upos in FUNCTION_TAGS or getattr(word, "xpos", None) in CLASSIFIER_TAGS


def offsets(tokens):
    out, pos = [], 0
    for tok in tokens:
        out.append((pos, pos + len(tok)))
        pos += len(tok)
    return out


def _cut(tokens, cuts):
    """Tokens divided at the given character offsets."""
    text, out, last = "".join(tokens), [], 0
    for b in sorted({b for _, b in offsets(tokens)[:-1]} | set(cuts)) + [len(text)]:
        if b > last:
            out.append(text[last:b])
            last = b
    return out


# ---------------------------------------------------------------- steps 1 and 2
def split_punct(tokens):
    """Punctuation and symbols are tokens of their own (哈尔滨,黑龙 -> 哈尔滨|,|黑龙)."""
    out = []
    for tok in tokens:
        piece = tok[0]
        for a, b in zip(tok, tok[1:]):
            if is_punct(a) != is_punct(b):
                out.append(piece)
                piece = ""
            piece += b
        out.append(piece)
    return out


def _longest_first(text):
    """Text divided into dictionary words, longest first; a run of letters or digits stays whole;
    other characters stand alone."""
    out, i = [], 0
    while i < len(text):
        if is_letters(text[i]):
            j = i + 1
            while j < len(text) and is_letters(text[j]):
                j += 1
            out.append(text[i:j])
            i = j
            continue
        j = next((j for j in range(min(len(text), i + _LONGEST), i + 1, -1) if text[i:j] in WORDS), i + 1)
        out.append(text[i:j])
        i = j
    return out


def clean(tokens, divide_nonwords=False):
    """Step 2: runs of letters or digits split off as tokens of their own (KTV包厢 -> KTV|包厢);
    with divide_nonwords (the correction), other tokens that are no word divided into words,
    longest first."""
    out = []
    for tok in tokens:
        if is_word(tok) or is_punct(tok):
            out.append(tok)
            continue
        if divide_nonwords:
            out += _longest_first(tok)
            continue
        if not any(is_letters(c) for c in tok):
            out.append(tok)
            continue
        piece = tok[0]
        for a, b in zip(tok, tok[1:]):
            if is_letters(a) != is_letters(b):
                out.append(piece)
                piece = ""
            piece += b
        out.append(piece)
    return out


def _join_singles(cut, changed=None, function=frozenset()):
    """Neighbouring single characters that together form a dictionary word, joined, unless one
    of them is a function word (indices in `function`); with `changed`, only where at least one
    of them is changed."""
    out, k = [], 0
    while k < len(cut):
        n = 1
        if len(cut[k]) == 1:
            for m in range(min(_LONGEST, len(cut) - k), 1, -1):
                span = range(k, k + m)
                if all(len(cut[x]) == 1 and x not in function for x in span) and \
                        "".join(cut[k:k + m]) in WORDS and (changed is None or any(x in changed for x in span)):
                    n = m
                    break
        out.append("".join(cut[k:k + n]))
        k += n
    return out


# ---------------------------------------------------------------- step 3: character alignment
# Scores are compared in order: identical characters aligned (more is better), then stretches of
# identical characters (fewer is better), then characters at the same place in identical words
# (more is better).
_NEW = (0, -1, 0)           # starting a new stretch


def _add(x, y):
    return (x[0] + y[0], x[1] + y[1], x[2] + y[2])


def _token_positions(tokens):
    return [(tok, k) for tok in tokens for k in range(len(tok))]


def anchors(s, t, S=None, T=None):
    """Identical characters in order, as (i, j): as many as possible, then in as few unbroken
    stretches as possible, then preferring characters at the same place in identical words."""
    return dict(_anchors(s, t, tuple(S) if S else None, tuple(T) if T else None))


@functools.lru_cache(maxsize=4096)
def _anchors(s, t, S, T):
    m, n = len(s), len(t)
    ps = _token_positions(S) if S else [None] * m
    pt = _token_positions(T) if T else [None] * n
    NEG = (float("-inf"),) * 3
    A = [[NEG] * (n + 1) for _ in range(m + 1)]     # best score ending in a match
    B = [[NEG] * (n + 1) for _ in range(m + 1)]     # best score not ending in a match
    B[0][0] = (0, 0, 0)
    for i in range(m + 1):
        for j in range(n + 1):
            if i and j and s[i - 1] == t[j - 1]:
                gain = (1, 0, 1 if ps[i - 1] is not None and ps[i - 1] == pt[j - 1] else 0)
                A[i][j] = max(_add(A[i - 1][j - 1], gain), _add(_add(B[i - 1][j - 1], gain), _NEW))
            if i:
                B[i][j] = max(B[i][j], A[i - 1][j], B[i - 1][j])
            if j:
                B[i][j] = max(B[i][j], A[i][j - 1], B[i][j - 1])
    pairs, i, j = [], m, n
    state = "A" if A[m][n] >= B[m][n] else "B"
    while i or j:
        if state == "A":
            pairs.append((i - 1, j - 1))
            state = "A" if A[i - 1][j - 1] >= _add(B[i - 1][j - 1], _NEW) else "B"
            i, j = i - 1, j - 1
            continue
        steps = ([(A[i - 1][j], "A", i - 1, j), (B[i - 1][j], "B", i - 1, j)] if i else []) + \
                ([(A[i][j - 1], "A", i, j - 1), (B[i][j - 1], "B", i, j - 1)] if j else [])
        for val, st, ni, nj in steps:
            if val == B[i][j]:
                state, i, j = st, ni, nj
                break
    return tuple(pairs[::-1])


# ---------------------------------------------------------------- unchanged words and regions
def unchanged_pairs(S, T, amap):
    """(learner token, correction token) pairs that are the same word, aligned character by
    character; in order."""
    t_start = {c: m for m, (c, _) in enumerate(offsets(T))}
    t_off = offsets(T)
    out = []
    for k, (a, b) in enumerate(offsets(S)):
        m = t_start.get(amap.get(a))
        if m is None:
            continue
        c, d = t_off[m]
        if d - c == b - a and all(amap.get(a + x) == c + x for x in range(b - a)):
            out.append((k, m))
    return out


def regions(S, T, pairs):
    """Stretches between unchanged words, as (k0, k1, m0, m1) token ranges; one side may be
    empty."""
    bounds = [(-1, -1)] + list(pairs) + [(len(S), len(T))]
    return [(k0 + 1, k1, m0 + 1, m1) for (k0, m0), (k1, m1) in zip(bounds, bounds[1:])
            if k1 - k0 > 1 or m1 - m0 > 1]


# ---------------------------------------------------------------- steps 4 and 5
def _adopt(S, T, amap):
    """Inside a stretch of aligned characters, the learner sentence takes the correction's
    division."""
    t_bounds = {a for a, _ in offsets(T)}
    s_bounds = {a for a, _ in offsets(S)}
    for i in range(1, len("".join(S))):
        j0, j1 = amap.get(i - 1), amap.get(i)
        if j0 is not None and j1 == j0 + 1:
            (s_bounds.add if j1 in t_bounds else s_bounds.discard)(i)
    return _cut(["".join(S)], s_bounds - {0})


def _cuts(X, Y, xmap):
    """Cuts allowed inside the words of X (one sentence) against Y (the other), by step 5. xmap
    maps the aligned characters of X to Y. A word that is no word at all may be cut anywhere a
    changed part begins or ends; any word, between two unchanged characters whose partners are
    in different words of Y."""
    y_bounds = {a for a, _ in offsets(Y)} | {len("".join(Y))}
    out = set()
    for tok, (a, b) in zip(X, offsets(X)):
        if len(tok) < 2:
            continue
        soft = not is_word(tok)
        for p in range(a + 1, b):
            left, right = xmap.get(p - 1), xmap.get(p)
            if left is not None and right is not None and right == left + 1:
                continue                                   # inside an unchanged stretch
            apart = left is not None and right is not None and any(left < y <= right for y in y_bounds)
            if soft or apart:
                out.add(p)
    return out


def _refine(S, T):
    """Step 5, repeated until no new cut is allowed; cuts that do not take unchanged words out
    of an edit are then undone."""
    s, t = "".join(S), "".join(T)
    S2, T2 = S, T
    while True:                                 # cuts are only added, so this ends
        amap = anchors(s, t, S2, T2)
        S3 = _cut(S2, _cuts(S2, T2, amap))
        tmap = {j: i for i, j in anchors(s, t, S3, T2).items()}
        T3 = _cut(T2, _cuts(T2, S3, tmap))
        if (S3, T3) == (S2, T2):
            break
        S2, T2 = S3, T3
    if (S2, T2) == (S, T):
        return S, T
    amap2 = anchors(s, t, S2, T2)
    pairs = unchanged_pairs(S2, T2, amap2)
    kept_s, kept_t = {k for k, _ in pairs}, {m for _, m in pairs}
    return _rejoin(S, S2, kept_s), _rejoin(T, T2, kept_t)


def _rejoin(old, new, kept):
    """Neighbouring pieces of one old token are joined again unless one of them became an
    unchanged word."""
    out, prev_owner, prev_kept = [], None, True
    o_off = offsets(old)
    for k, (tok, (a, b)) in enumerate(zip(new, offsets(new))):
        own = next(n for n, (x, y) in enumerate(o_off) if x <= a < y)
        if out and own == prev_owner and not prev_kept and k not in kept:
            out[-1] += tok
        else:
            out.append(tok)
        prev_owner, prev_kept = own, k in kept
    return out


# ---------------------------------------------------------------- step 6
def _changed_stretches(S, T, fs, ft):
    """Step 6, on both sides of each changed stretch. The words of a part shown as moved
    (moves.py) keep their division."""
    from pace_zh.zh.moves import apply_swaps
    amap = anchors("".join(S), "".join(T), S, T)
    s_off = offsets(S)
    same = unchanged_pairs(S, T, amap)
    pairs = apply_swaps(S, T, same, lambda k: s_off[k] in fs)
    moved_s = {k for k, _ in same} - {k for k, _ in pairs}          # the part shown as moved
    moved_t = {m for _, m in same} - {m for _, m in pairs}
    regs = regions(S, T, pairs)
    S_out, s_last = [], 0
    for k0, k1, m0, m1 in regs:
        if k1 > k0:
            S_out += S[s_last:k0]
            run = []                                   # the words between punctuation marks
            for k in list(range(k0, k1)) + [None]:
                x = S[k] if k is not None else None
                # two neighbouring function words of the tagger are not joined (都|会 is not 都会)
                ok = x is not None and not is_punct(x) and is_word(x) and k not in moved_s
                both = ok and bool(run) and s_off[k] in fs and s_off[k - 1] in fs
                if ok and not both:
                    run.append(x)
                    continue
                S_out += _longest_first("".join(run)) if run else []
                if both:
                    run = [x]
                    continue
                S_out += [x] if x is not None else []
                run = []
            s_last = k1
    changed_t = {m for _, _, m0, m1 in regs for m in range(m0, m1)} - moved_t
    function_t = {m for m, span in enumerate(offsets(T)) if span in ft}
    S_out, T_out = S_out + S[s_last:], _join_singles(T, changed_t, function_t)
    return _split_unchanged(S_out, T_out)


def _split_unchanged(S, T):
    """An unchanged token that is no word (the same on both sides) divided into words, longest
    first, on both sides (完吗 -> 完|吗)."""
    pairs = unchanged_pairs(S, T, anchors("".join(S), "".join(T), S, T))
    cut_s = {k for k, _ in pairs if not is_word(S[k]) and not is_punct(S[k])}
    cut_t = {m for k, m in pairs if k in cut_s}
    split = lambda X, ks: [w for k, x in enumerate(X) for w in (_longest_first(x) if k in ks else [x])]
    return split(S, cut_s), split(T, cut_t)


# ---------------------------------------------------------------- all steps
def divide(S, T, S_function=None, T_function=None):
    """The learner and correction tokens, divided as described at the top of this file.
    S_function, T_function: for each of the tagger's tokens, whether it is a function word."""
    spans = lambda toks, flags: {span for span, f in zip(offsets(toks), flags or []) if f}
    fs, ft = spans(S, S_function), spans(T, T_function)
    S, T = clean(split_punct(S)), clean(split_punct(T), divide_nonwords=True)
    seen = set()
    while (tuple(S), tuple(T)) not in seen:     # until the division no longer changes (or repeats)
        seen.add((tuple(S), tuple(T)))
        amap = anchors("".join(S), "".join(T), S, T)
        S_new = _adopt(S, T, amap)
        S_new, T_new = _refine(S_new, T)
        S, T = _changed_stretches(S_new, T_new, fs, ft)
    return S, T
