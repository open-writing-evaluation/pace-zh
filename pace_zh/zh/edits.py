"""Edits: what changed between the learner sentence and its correction, as token spans.

Unchanged words (same word, aligned character by character) are anchors, and an edit never
contains one. Between two anchors the words of the two sides are first lined up in order
(_ops): as few words as possible left unpaired, then as many pairs as possible that share a
character, with no weights. Then:
  1. words moved to or from another stretch in the same form form moved blocks (moves.py);
  2. punctuation is never paired with a word; neighbouring inserted (or deleted) punctuation
     marks form one edit;
  3. every closed-class word (words.kind: function words, pronouns, determiners, numerals,
     classifiers) is its own edit, never grouped with other words. A word is paired only with
     a word of its own kind (open-class words are one kind), unless the two share a character
     or the stretch is one word on each side;
  4. the other words: one word on each side is a replacement; words on one side only are one
     insertion or one deletion; with several words on both sides, a learner word is paired with
     a correction word only when it is part of it (喜 -> 很喜欢 is "insert 很" plus "replace 喜
     with 喜欢"; 打响 -> 吹响 stays one replacement), and the rest between pairs is one
     replacement;
  5. when the correction side of a stretch is one word, the learner words it replaces are one
     replacement if none of them is a closed-class word, or if together they misspell the
     correction word, by the written-form test of written.py (拉 圾 -> 垃圾, 发过 -> 发达, 名种名样
     -> 各种各样; not 生 了 -> 生下, where 了 is a word in place);
  6. a numeral or determiner and the classifier after it are one edit, as is a run of numerals
     (insert 一个, 十多个); a quantity phrase deleted and another inserted at the same place
     are one replacement (有的 -> 一个). The standard treats 数量短语 as one unit (point 1.23).
     Symbols such as % are punctuation and are never joined;
  7. an insertion never falls inside a replacement or deletion: it is placed before or after it,
     as in the correction.
The closed classes decide edits only; the word division (words.py) uses function words alone.
"""
from pace_zh.zh import moves
from pace_zh.zh.words import anchors, is_punct, regions, unchanged_pairs
from pace_zh.zh.written import written_form


def _ops(L, C, moved_l, moved_c, kl, kc):
    """The words of two token lists lined up in order: ('sub'|'del'|'ins'|'same', i, j). First as
    few words as possible are left unpaired, then as many pairs as possible share a character;
    no weights. Moved words are only deleted or inserted; punctuation pairs only with
    punctuation; a word pairs only with a word of its own kind (kl, kc: index -> kind of the
    closed-class words of L and C) or a word that shares a character with it, unless the stretch
    is one word on each side; the same word on both sides is no edit."""
    one_each = len([w for w in L if not is_punct(w)]) == 1 == len([w for w in C if not is_punct(w)])

    def pair(i, j):
        """(0, -1) for a pair that shares a character, (0, 0) for another pair, None if L[i] and
        C[j] cannot be paired."""
        a, b = L[i], C[j]
        if i in moved_l or j in moved_c or is_punct(a) != is_punct(b):
            return None
        shared = set(a) & set(b)
        if kl.get(i) != kc.get(j) and not shared and not one_each:
            return None
        return (0, -1) if shared else (0, 0)
    n, m = len(L), len(C)
    INF = (float("inf"), 0)
    add = lambda x, y: (x[0] + y[0], x[1] + y[1])
    D = [[INF] * (m + 1) for _ in range(n + 1)]
    D[0][0] = (0, 0)
    for i in range(n + 1):
        for j in range(m + 1):
            if i:
                D[i][j] = min(D[i][j], add(D[i - 1][j], (1, 0)))
            if j:
                D[i][j] = min(D[i][j], add(D[i][j - 1], (1, 0)))
            if i and j and (c := pair(i - 1, j - 1)) is not None:
                D[i][j] = min(D[i][j], add(D[i - 1][j - 1], c))
    out, i, j = [], n, m
    while i or j:
        c = pair(i - 1, j - 1) if i and j else None
        if c is not None and D[i][j] == add(D[i - 1][j - 1], c):
            out.append(("same" if L[i - 1] == C[j - 1] else "sub", i - 1, j - 1))
            i, j = i - 1, j - 1
        elif i and D[i][j] == add(D[i - 1][j], (1, 0)):
            out.append(("del", i - 1, j))
            i -= 1
        else:
            out.append(("ins", i, j - 1))
            j -= 1
    return out[::-1]


def _shared_pairs(L, C):
    """Pairs (i, j) in which the learner word is part of the correction word (喜 of 喜欢), in
    order, as many as possible. Words that only share a character are not paired."""
    n, m = len(L), len(C)
    F = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            F[i][j] = max(F[i + 1][j], F[i][j + 1], F[i + 1][j + 1] + 1 if L[i] in C[j] else 0)
    out, i, j = [], 0, 0
    while i < n and j < m:
        if L[i] in C[j] and F[i][j] == F[i + 1][j + 1] + 1:
            out.append((i, j))
            i, j = i + 1, j + 1
        elif F[i + 1][j] >= F[i][j + 1]:
            i += 1
        else:
            j += 1
    return out


def _words_run(L, C, i0, i1, j0, j1):
    """Edits for a run of plain words L[i0:i1], C[j0:j1] (rule 4)."""
    pairs = _shared_pairs(L[i0:i1], C[j0:j1]) if (i1 > i0 and j1 > j0 and i1 - i0 + j1 - j0 > 2) else []
    out, i, j = [], i0, j0
    for a, b in pairs + [(i1 - i0, j1 - j0)]:
        a, b = a + i0, b + j0
        if i < a or j < b:
            out.append([i, a, j, b])
        if a < i1 and b < j1:
            out.append([a, a + 1, b, b + 1])
        i, j = a + 1, b + 1
    return out


def split_region(L, C, moved_l, moved_c, kl, kc):
    """Edits [o_start, o_end, c_start, c_end] (relative to the stretch) for L -> C; moved_l and
    moved_c map the moved words to their block; kl and kc map the closed-class words to their
    kind."""
    out, run = [], None             # run: plain-word operations waiting for rule 4

    def flush():
        nonlocal run
        if run:
            out.extend(_words_run(L, C, *run))
        run = None
    for op, i, j in _ops(L, C, moved_l, moved_c, kl, kc):
        if op == "same":
            flush()
            continue
        span = [i, i + (op != "ins"), j, j + (op != "del")]
        words = L[span[0]:span[1]] + C[span[2]:span[3]]
        function = any(k in kl for k in range(span[0], span[1])) or any(k in kc for k in range(span[2], span[3]))
        block = moved_l.get(i) if op == "del" else moved_c.get(j) if op == "ins" else None
        if block is None and not function and not any(is_punct(w) for w in words):
            if run is None:
                run = [i, i, j, j]
            run[1], run[3] = span[1], span[3]
            continue
        flush()
        last = out[-1] if out else None
        joins = last is not None and op in ("ins", "del") and last[1] == span[0] and last[3] == span[2] and \
            (last[0] == last[1]) == (op == "ins") and (last[2] == last[3]) == (op == "del")
        if joins and block is not None:                          # the rest of a moved block
            joins = (moved_l.get(last[1] - 1) if op == "del" else moved_c.get(last[3] - 1)) == block
        elif joins:                                              # neighbouring punctuation marks
            joins = all(is_punct(w) for w in words + L[last[0]:last[1]] + C[last[2]:last[3]])
        if joins:
            last[1], last[3] = span[1], span[3]
        else:
            out.append(span)
    flush()
    # each side of a moved block is one edit
    for side, moved in ((0, moved_l), (2, moved_c)):
        for block in set(moved.values()):
            parts = [e for e in out if e[side] < e[side + 1] and moved.get(e[side]) == block]
            if len(parts) > 1:
                first = min(parts)
                merged = list(first)
                merged[side], merged[side + 1] = min(e[side] for e in parts), max(e[side + 1] for e in parts)
                out = [e for e in out if e not in parts] + [merged]
    # rule 5: one correction word replacing several learner words
    plain = [e for e in out if not any(is_punct(w) for w in L[e[0]:e[1]] + C[e[2]:e[3]])
             and not any(k in moved_l for k in range(e[0], e[1]))
             and not any(k in moved_c for k in range(e[2], e[3]))]
    if sum(e[3] - e[2] for e in plain) == 1 and len(plain) > 1:
        lo, hi = min(e[0] for e in plain), max(e[1] for e in plain)
        c = next(e for e in plain if e[3] > e[2])
        learner, new = "".join(L[lo:hi]), C[c[2]]
        # several learner words that together misspell the correction word (拉 圾 -> 垃圾, 或 着 -> 或者):
        # the joined string passes the written-form test, so it is not words in place (生 了 -> 生下)
        respelled = written_form("R", learner, new, 1, L[lo:hi]) not in (None, "punc")
        if sum(e[1] - e[0] for e in plain) == hi - lo and \
                (respelled or not any(k in kl for k in range(lo, hi))):
            out = [e for e in out if e not in plain] + [[lo, hi, c[2], c[3]]]
    return sorted(out, key=lambda e: (e[0], e[2]))


_QUANTITY = {("NUM", "CLF"), ("DET", "CLF"), ("NUM", "NUM")}


def _join_quantities(spans, S, T, ks, kt, moved):
    """Rule 6: neighbouring edits joined where a numeral or determiner meets a classifier, or a
    numeral meets a numeral, on either side; then a deleted and an inserted quantity phrase at
    the same place."""
    def seam(last, e):
        return (last[1] > last[0] and e[1] > e[0] and (ks.get(last[1] - 1), ks.get(e[0])) in _QUANTITY) or \
               (last[3] > last[2] and e[3] > e[2] and (kt.get(last[3] - 1), kt.get(e[2])) in _QUANTITY)

    def quantity(e):
        words = [ks.get(k) for k in range(e[0], e[1])] + [kt.get(m) for m in range(e[2], e[3])]
        return bool(words) and all(w in ("NUM", "DET", "CLF") for w in words)

    def swapped(last, e):
        one_side = lambda x: (x[0] == x[1]) != (x[2] == x[3])
        return one_side(last) and one_side(e) and (last[0] == last[1]) != (e[0] == e[1]) and \
            quantity(last) and quantity(e)
    out = []
    for e in sorted(spans, key=lambda e: (e[0], e[2])):
        last = out[-1] if out else None
        if last is not None and last[1] == e[0] and last[3] == e[2] and \
                not moved(last) and not moved(e) and (seam(last, e) or swapped(last, e)):
            last[1], last[3] = e[1], e[3]
            continue
        out.append(list(e))
    return out


def _place_insertions(spans):
    """Rule 7: an insertion that falls inside, or at the start of, a replacement or deletion
    whose new words come before it is placed after it; one inside it, otherwise, before it."""
    for e in spans:
        if e[0] != e[1]:
            continue
        for r in spans:
            if r[0] <= e[0] < r[1]:
                if e[2] >= r[3]:
                    e[0] = e[1] = r[1]
                elif e[0] > r[0]:
                    e[0] = e[1] = r[0]
    return sorted(spans, key=lambda e: (e[0], e[1] != e[0], e[2]))


def extract(S, T, S_kind, T_kind):
    """Edits as [o_start, o_end, c_start, c_end] and moves as (deletion index, insertion index).
    S_kind, T_kind: for each word, its closed class (words.kind) or None."""
    ks = {k: x for k, x in enumerate(S_kind) if x}
    kt = {m: x for m, x in enumerate(T_kind) if x}
    fs = {k for k, x in ks.items() if x in ("function", "CLF")}           # function words
    amap = anchors("".join(S), "".join(T), S, T)
    pairs = moves.apply_swaps(S, T, unchanged_pairs(S, T, amap), lambda k: k in fs)
    regs = regions(S, T, pairs)
    blocks = moves.find_moves(S, T, regs)
    moved_l = {k: n for n, (l0, l1, _, _) in enumerate(blocks) for k in range(l0, l1)}
    moved_c = {m: n for n, (_, _, c0, c1) in enumerate(blocks) for m in range(c0, c1)}
    spans = []
    for k0, k1, m0, m1 in regs:
        ml = {k - k0: b for k, b in moved_l.items() if k0 <= k < k1}
        mc = {m - m0: b for m, b in moved_c.items() if m0 <= m < m1}
        kl = {k - k0: x for k, x in ks.items() if k0 <= k < k1}
        kc = {m - m0: x for m, x in kt.items() if m0 <= m < m1}
        spans += [[a + k0, b + k0, c + m0, d + m0]
                  for a, b, c, d in split_region(S[k0:k1], T[m0:m1], ml, mc, kl, kc)]
    moved = lambda e: any(k in moved_l for k in range(e[0], e[1])) or any(m in moved_c for m in range(e[2], e[3]))
    spans = _place_insertions(_join_quantities(spans, S, T, ks, kt, moved))
    links = []
    for l0, l1, c0, c1 in blocks:
        d = next(n for n, e in enumerate(spans) if e[0] == l0 and e[1] == l1 and e[2] == e[3])
        i = next(n for n, e in enumerate(spans) if e[2] == c0 and e[3] == c1 and e[0] == e[1])
        links.append((d, i))
    return spans, links
